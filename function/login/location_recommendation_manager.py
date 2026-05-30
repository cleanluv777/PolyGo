"""Persistence and orchestration for Guangzhou location recommendation sessions."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Protocol
import uuid

from fastapi import HTTPException, status
from pocketbase.client import ClientResponseError

from .availability_manager import AvailabilityManager
from .database import get_pb
from .location_recommendation_engine import (
    generate_itineraries,
    generate_region_candidates,
    get_mock_weather,
    rerank_itineraries,
    rerank_regions,
)
from .location_recommendation_llm import ClarificationService
from .location_recommendation_models import (
    ClarificationAnswerResponse,
    ClarificationQuestionResponse,
    ClarificationScope,
    LocationRecommendationBundleResponse,
    RecommendationParticipant,
    RecommendationSessionCreateRequest,
    RecommendationSessionResponse,
    RecommendedItineraryResponse,
    RecommendedRegionResponse,
    RegionVoteResponse,
    RegionVoteValue,
)
from .plan_manager import PlanManager


class LocationRecommendationStore(Protocol):
    def find_session_by_source(self, source_type: str, source_id: str) -> dict[str, Any] | None: ...
    def create_session(self, payload: dict[str, Any]) -> dict[str, Any]: ...
    def get_session(self, session_id: str) -> dict[str, Any]: ...
    def update_session(self, session_id: str, payload: dict[str, Any]) -> dict[str, Any]: ...
    def list_participants(self, session_id: str) -> list[dict[str, Any]]: ...
    def replace_participants(self, session_id: str, participants: list[RecommendationParticipant]) -> None: ...
    def list_regions(self, session_id: str) -> list[dict[str, Any]]: ...
    def replace_regions(self, session_id: str, regions: list[RecommendedRegionResponse]) -> None: ...
    def list_votes(self, session_id: str) -> list[dict[str, Any]]: ...
    def upsert_vote(self, session_id: str, vote: RegionVoteResponse) -> dict[str, Any]: ...
    def list_itineraries(self, session_id: str) -> list[dict[str, Any]]: ...
    def replace_itineraries(self, session_id: str, itineraries: list[RecommendedItineraryResponse]) -> None: ...
    def list_questions(self, session_id: str) -> list[dict[str, Any]]: ...
    def upsert_questions(self, session_id: str, questions: list[ClarificationQuestionResponse]) -> None: ...
    def list_answers(self, session_id: str) -> list[dict[str, Any]]: ...
    def upsert_answer(self, session_id: str, answer: ClarificationAnswerResponse) -> dict[str, Any]: ...


class InMemoryLocationRecommendationStore:
    """Small deterministic store for unit tests and monkeypatched integrations."""

    def __init__(self) -> None:
        self.sessions: dict[str, dict[str, Any]] = {}
        self.participants: dict[str, list[dict[str, Any]]] = {}
        self.regions: dict[str, list[dict[str, Any]]] = {}
        self.votes: dict[str, list[dict[str, Any]]] = {}
        self.itineraries: dict[str, list[dict[str, Any]]] = {}
        self.questions: dict[str, list[dict[str, Any]]] = {}
        self.answers: dict[str, list[dict[str, Any]]] = {}

    def find_session_by_source(self, source_type: str, source_id: str) -> dict[str, Any] | None:
        return next(
            (
                session
                for session in self.sessions.values()
                if session.get("source_type") == source_type and session.get("source_id") == source_id
            ),
            None,
        )

    def create_session(self, payload: dict[str, Any]) -> dict[str, Any]:
        session_id = payload.get("id") or _new_id("session")
        now = _now()
        row = {**payload, "id": session_id, "created": now, "updated": now}
        self.sessions[session_id] = row
        return row

    def get_session(self, session_id: str) -> dict[str, Any]:
        try:
            return self.sessions[session_id]
        except KeyError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="位置推荐会话不存在") from exc

    def update_session(self, session_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        row = {**self.get_session(session_id), **payload, "updated": _now()}
        self.sessions[session_id] = row
        return row

    def list_participants(self, session_id: str) -> list[dict[str, Any]]:
        return list(self.participants.get(session_id, []))

    def replace_participants(self, session_id: str, participants: list[RecommendationParticipant]) -> None:
        self.participants[session_id] = [participant.model_dump() for participant in participants]

    def list_regions(self, session_id: str) -> list[dict[str, Any]]:
        return list(self.regions.get(session_id, []))

    def replace_regions(self, session_id: str, regions: list[RecommendedRegionResponse]) -> None:
        self.regions[session_id] = [_dump_model(region, session_id=session_id) for region in regions]

    def list_votes(self, session_id: str) -> list[dict[str, Any]]:
        return list(self.votes.get(session_id, []))

    def upsert_vote(self, session_id: str, vote: RegionVoteResponse) -> dict[str, Any]:
        rows = [row for row in self.votes.get(session_id, []) if row["user_id"] != vote.user_id]
        row = vote.model_dump()
        row.update({"session_id": session_id, "created": vote.created or _now()})
        rows.append(row)
        self.votes[session_id] = rows
        return row

    def list_itineraries(self, session_id: str) -> list[dict[str, Any]]:
        return list(self.itineraries.get(session_id, []))

    def replace_itineraries(self, session_id: str, itineraries: list[RecommendedItineraryResponse]) -> None:
        self.itineraries[session_id] = [_dump_model(itinerary, session_id=session_id) for itinerary in itineraries]

    def list_questions(self, session_id: str) -> list[dict[str, Any]]:
        return list(self.questions.get(session_id, []))

    def upsert_questions(self, session_id: str, questions: list[ClarificationQuestionResponse]) -> None:
        existing = {row["id"]: row for row in self.questions.get(session_id, [])}
        for question in questions:
            row = question.model_dump()
            row["session_id"] = session_id
            existing[question.id] = row
        self.questions[session_id] = list(existing.values())

    def list_answers(self, session_id: str) -> list[dict[str, Any]]:
        return list(self.answers.get(session_id, []))

    def upsert_answer(self, session_id: str, answer: ClarificationAnswerResponse) -> dict[str, Any]:
        rows = [
            row
            for row in self.answers.get(session_id, [])
            if not (row["question_id"] == answer.question_id and row["user_id"] == answer.user_id)
        ]
        row = answer.model_dump()
        row.update({"session_id": session_id, "created": answer.created or _now()})
        rows.append(row)
        self.answers[session_id] = rows
        return row


class PocketBaseLocationRecommendationStore:
    SESSIONS = "location_recommendation_sessions"
    PARTICIPANTS = "location_recommendation_participants"
    REGIONS = "location_recommendation_regions"
    VOTES = "location_recommendation_region_votes"
    ITINERARIES = "location_recommendation_itineraries"
    QUESTIONS = "location_recommendation_clarification_questions"
    ANSWERS = "location_recommendation_clarification_answers"

    def find_session_by_source(self, source_type: str, source_id: str) -> dict[str, Any] | None:
        result = self._get_list(
            self.SESSIONS,
            {"filter": f'source_type = {_filter_value(source_type)} && source_id = {_filter_value(source_id)}'},
            "查询位置推荐会话失败",
        )
        return self._record_to_dict(result.items[0]) if result.total_items else None

    def create_session(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._create(self.SESSIONS, payload, "创建位置推荐会话失败")

    def get_session(self, session_id: str) -> dict[str, Any]:
        try:
            return self._record_to_dict(get_pb().collection(self.SESSIONS).get_one(session_id))
        except ClientResponseError as exc:
            if exc.status == 404:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="位置推荐会话不存在") from exc
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="获取位置推荐会话失败") from exc

    def update_session(self, session_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._update(self.SESSIONS, session_id, payload, "更新位置推荐会话失败")

    def list_participants(self, session_id: str) -> list[dict[str, Any]]:
        return self._list_rows(self.PARTICIPANTS, session_id)

    def replace_participants(self, session_id: str, participants: list[RecommendationParticipant]) -> None:
        self._replace_rows(self.PARTICIPANTS, session_id, [participant.model_dump() for participant in participants])

    def list_regions(self, session_id: str) -> list[dict[str, Any]]:
        return self._list_rows(self.REGIONS, session_id)

    def replace_regions(self, session_id: str, regions: list[RecommendedRegionResponse]) -> None:
        self._replace_rows(
            self.REGIONS,
            session_id,
            [_dump_model(region, session_id=session_id, id=None) for region in regions],
        )

    def list_votes(self, session_id: str) -> list[dict[str, Any]]:
        return self._list_rows(self.VOTES, session_id)

    def upsert_vote(self, session_id: str, vote: RegionVoteResponse) -> dict[str, Any]:
        existing = self._get_list(
            self.VOTES,
            {"filter": f'session_id = {_filter_value(session_id)} && user_id = {_filter_value(vote.user_id)}'},
            "查询区域投票失败",
        )
        payload = vote.model_dump()
        payload.update({"session_id": session_id})
        if existing.total_items:
            return self._update(self.VOTES, existing.items[0].id, payload, "保存区域投票失败")
        return self._create(self.VOTES, payload, "保存区域投票失败")

    def list_itineraries(self, session_id: str) -> list[dict[str, Any]]:
        return self._list_rows(self.ITINERARIES, session_id)

    def replace_itineraries(self, session_id: str, itineraries: list[RecommendedItineraryResponse]) -> None:
        self._replace_rows(
            self.ITINERARIES,
            session_id,
            [_dump_model(itinerary, session_id=session_id, id=None) for itinerary in itineraries],
        )

    def list_questions(self, session_id: str) -> list[dict[str, Any]]:
        return self._list_rows(self.QUESTIONS, session_id)

    def upsert_questions(self, session_id: str, questions: list[ClarificationQuestionResponse]) -> None:
        for question in questions:
            payload = question.model_dump()
            payload.pop("id", None)
            payload.update({"session_id": session_id})
            existing = self._get_list(
                self.QUESTIONS,
                {"filter": f'session_id = {_filter_value(session_id)} && question = {_filter_value(question.question)}'},
                "查询澄清问题失败",
            )
            if existing.total_items:
                self._update(self.QUESTIONS, existing.items[0].id, payload, "保存澄清问题失败")
            else:
                self._create(self.QUESTIONS, payload, "保存澄清问题失败")

    def list_answers(self, session_id: str) -> list[dict[str, Any]]:
        return self._list_rows(self.ANSWERS, session_id)

    def upsert_answer(self, session_id: str, answer: ClarificationAnswerResponse) -> dict[str, Any]:
        existing = self._get_list(
            self.ANSWERS,
            {"filter": f'session_id = {_filter_value(session_id)} && question_id = {_filter_value(answer.question_id)} && user_id = {_filter_value(answer.user_id)}'},
            "查询澄清回答失败",
        )
        payload = answer.model_dump()
        payload.update({"session_id": session_id})
        if existing.total_items:
            return self._update(self.ANSWERS, existing.items[0].id, payload, "保存澄清回答失败")
        return self._create(self.ANSWERS, payload, "保存澄清回答失败")

    def _list_rows(self, collection: str, session_id: str) -> list[dict[str, Any]]:
        result = self._get_list(
            collection,
            {
                "filter": f'session_id = {_filter_value(session_id)}',
                "perPage": 200,
            },
            "读取位置推荐数据失败",
        )
        return [self._record_to_dict(record) for record in result.items]

    def _replace_rows(self, collection: str, session_id: str, rows: list[dict[str, Any]]) -> None:
        for row in self._list_rows(collection, session_id):
            get_pb().collection(collection).delete(row["id"])
        for row in rows:
            payload = {**row, "session_id": session_id}
            self._create(collection, payload, "保存位置推荐数据失败")

    def _get_list(self, collection: str, query_params: dict[str, Any], error_detail: str) -> Any:
        try:
            return get_pb().collection(collection).get_list(1, 200, query_params=query_params)
        except ClientResponseError as exc:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=error_detail) from exc

    def _create(self, collection: str, payload: dict[str, Any], error_detail: str) -> dict[str, Any]:
        try:
            return self._record_to_dict(get_pb().collection(collection).create(_jsonable(payload)))
        except ClientResponseError as exc:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=error_detail) from exc

    def _update(self, collection: str, record_id: str, payload: dict[str, Any], error_detail: str) -> dict[str, Any]:
        try:
            return self._record_to_dict(get_pb().collection(collection).update(record_id, _jsonable(payload)))
        except ClientResponseError as exc:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=error_detail) from exc

    @staticmethod
    def _record_to_dict(record: Any) -> dict[str, Any]:
        data = dict(getattr(record, "__dict__", {}) or {})
        data["id"] = getattr(record, "id", data.get("id", ""))
        data.pop("collection_id", None)
        data.pop("collection_name", None)
        if data.get("created") == "":
            data.pop("created", None)
        if data.get("updated") == "":
            data.pop("updated", None)
        return data


class LocationRecommendationManager:
    """Application service for recommendation sessions, voting, clarifications, and finalization."""

    def __init__(
        self,
        store: LocationRecommendationStore | None = None,
        clarification_service: ClarificationService | None = None,
    ) -> None:
        self.store = store or PocketBaseLocationRecommendationStore()
        self.clarification_service = clarification_service or ClarificationService()

    def create_from_input(self, request: RecommendationSessionCreateRequest) -> LocationRecommendationBundleResponse:
        self._require_guangzhou(request.city)
        participants = self._valid_participants(request.participants)
        created_by = request.created_by or (participants[0].user_id if participants else "")
        if not participants:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="创建位置推荐需要至少一位成员提供有效出发坐标")
        session = self.store.create_session(
            {
                "source_type": request.source_type,
                "source_id": request.source_id,
                "status": "region_voting",
                "city": "广州",
                "activity_type": request.activity_type,
                "target_date": request.target_date,
                "created_by": created_by,
                "participant_ids": [participant.user_id for participant in participants],
                "weather": get_mock_weather("广州", request.target_date or ""),
            }
        )
        self.store.replace_participants(session["id"], participants)
        self._generate_and_store_regions(session["id"], session, participants, request.answers)
        return self.get_bundle(created_by, session["id"])

    def create_or_restore_from_plan(
        self,
        user_id: str,
        plan_id: str,
        activity_type: str,
        target_date: str | None = None,
    ) -> LocationRecommendationBundleResponse:
        plan = PlanManager.get_plan_for_member(user_id, plan_id)
        existing = self.store.find_session_by_source("plan", plan_id)
        if existing is not None:
            self._require_member(user_id, existing)
            return self.get_bundle(user_id, existing["id"])

        availabilities = AvailabilityManager.list_availabilities(user_id, plan_id)
        participants = self._participants_from_availabilities(plan.member_ids, availabilities)
        if not participants:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="创建位置推荐需要至少一位成员提供有效出发坐标")
        session = self.store.create_session(
            {
                "source_type": "plan",
                "source_id": plan_id,
                "status": "region_voting",
                "city": "广州",
                "activity_type": activity_type,
                "target_date": target_date,
                "created_by": plan.owner_id,
                "participant_ids": [participant.user_id for participant in participants],
                "weather": get_mock_weather("广州", target_date or ""),
            }
        )
        self.store.replace_participants(session["id"], participants)
        self._generate_and_store_regions(session["id"], session, participants, [])
        return self.get_bundle(user_id, session["id"])

    def generate_and_persist_regions(self, user_id: str, session_id: str) -> LocationRecommendationBundleResponse:
        session = self.store.get_session(session_id)
        self._require_member(user_id, session)
        participants = [RecommendationParticipant.model_validate(row) for row in self.store.list_participants(session_id)]
        if not participants:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="创建位置推荐需要至少一位成员提供有效出发坐标")
        self._generate_and_store_regions(session_id, session, participants, self._answers(session_id))
        self.store.update_session(session_id, {"status": "region_voting", "selected_region_id": None})
        return self.get_bundle(user_id, session_id)

    def vote_region(
        self,
        user_id: str,
        session_id: str,
        region_id: str,
        vote: RegionVoteValue,
        reason: str | None = None,
    ) -> LocationRecommendationBundleResponse:
        session = self.store.get_session(session_id)
        self._require_member(user_id, session)
        self._get_region(session_id, region_id)
        self.store.upsert_vote(
            session_id,
            RegionVoteResponse(user_id=user_id, region_id=region_id, vote=vote, reason=reason, created=_now()),
        )
        updated = self._apply_voting_transition(session_id, session)
        return self.get_bundle(user_id, updated["id"])

    def owner_select_region(self, user_id: str, session_id: str, region_id: str) -> LocationRecommendationBundleResponse:
        session = self.store.get_session(session_id)
        self._require_owner(user_id, session)
        self._get_region(session_id, region_id)
        self.store.update_session(
            session_id,
            {"status": "region_selected", "selected_region_id": region_id},
        )
        return self.get_bundle(user_id, session_id)

    def generate_and_persist_itineraries(self, user_id: str, session_id: str) -> LocationRecommendationBundleResponse:
        session = self.store.get_session(session_id)
        self._require_member(user_id, session)
        selected_region_id = session.get("selected_region_id")
        if not selected_region_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先选择推荐区域")
        region = self._get_region(session_id, selected_region_id)
        answers = self._answers(session_id)
        itineraries = generate_itineraries(
            region,
            session.get("activity_type", "dinner"),
            session.get("weather") or get_mock_weather("广州", session.get("target_date") or ""),
            answers,
        )
        self.store.replace_itineraries(session_id, itineraries)
        self.store.update_session(session_id, {"status": "itineraries_generated"})
        return self.get_bundle(user_id, session_id)

    def generate_clarification_questions(
        self,
        user_id: str,
        session_id: str,
        scope: ClarificationScope,
        target_id: str | None = None,
    ) -> LocationRecommendationBundleResponse:
        session = self.store.get_session(session_id)
        self._require_member(user_id, session)
        data = self.get_bundle(user_id, session_id).model_dump()
        questions = self.clarification_service.generate_questions(data, scope, session_id, target_id)
        self.store.upsert_questions(session_id, questions)
        self.store.update_session(session_id, {"status": "clarifying"})
        return self.get_bundle(user_id, session_id)

    def save_clarification_answer(
        self,
        user_id: str,
        session_id: str,
        question_id: str,
        answer: str,
    ) -> LocationRecommendationBundleResponse:
        session = self.store.get_session(session_id)
        self._require_member(user_id, session)
        if not any(question["id"] == question_id for question in self.store.list_questions(session_id)):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="澄清问题不存在")
        self.store.upsert_answer(
            session_id,
            ClarificationAnswerResponse(question_id=question_id, user_id=user_id, answer=answer, created=_now()),
        )
        self._rerank_saved_recommendations(session_id)
        return self.get_bundle(user_id, session_id)

    def finalize_itinerary(self, user_id: str, session_id: str, itinerary_id: str) -> LocationRecommendationBundleResponse:
        session = self.store.get_session(session_id)
        self._require_owner(user_id, session)
        if not any(itinerary["id"] == itinerary_id for itinerary in self.store.list_itineraries(session_id)):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="推荐行程不存在")
        self.store.update_session(
            session_id,
            {"status": "finalized", "selected_itinerary_id": itinerary_id},
        )
        return self.get_bundle(user_id, session_id)

    def get_bundle(self, user_id: str, session_id: str) -> LocationRecommendationBundleResponse:
        session = self.store.get_session(session_id)
        self._require_member(user_id, session)
        participants = [RecommendationParticipant.model_validate(row) for row in self.store.list_participants(session_id)]
        votes = [RegionVoteResponse.model_validate(row) for row in self.store.list_votes(session_id)]
        regions = [RecommendedRegionResponse.model_validate(row) for row in self.store.list_regions(session_id)]
        regions = [region.model_copy(update={"votes": [vote for vote in votes if vote.region_id == region.id]}) for region in regions]
        itineraries = [RecommendedItineraryResponse.model_validate(row) for row in self.store.list_itineraries(session_id)]
        answers = [ClarificationAnswerResponse.model_validate(row) for row in self.store.list_answers(session_id)]
        questions = []
        for row in self.store.list_questions(session_id):
            question = ClarificationQuestionResponse.model_validate(row)
            questions.append(
                question.model_copy(
                    update={"answers": [answer for answer in answers if answer.question_id == question.id]}
                )
            )
        session_response = RecommendationSessionResponse.model_validate(session)
        return LocationRecommendationBundleResponse(
            session=session_response,
            participants=participants,
            regions=regions,
            selected_region=next((region for region in regions if region.id == session_response.selected_region_id), None),
            itineraries=itineraries,
            selected_itinerary=next((item for item in itineraries if item.id == session_response.selected_itinerary_id), None),
            clarification_questions=questions,
        )

    def _generate_and_store_regions(
        self,
        session_id: str,
        session: dict[str, Any],
        participants: list[RecommendationParticipant],
        answers: list[ClarificationAnswerResponse],
    ) -> None:
        regions = generate_region_candidates(
            city="广州",
            participants=participants,
            activity_type=session.get("activity_type", "dinner"),
            target_date=session.get("target_date") or "",
            answers=answers,
        )
        self.store.replace_regions(session_id, regions)

    def _apply_voting_transition(self, session_id: str, session: dict[str, Any]) -> dict[str, Any]:
        participant_count = len(session.get("participant_ids") or [])
        votes = [RegionVoteResponse.model_validate(row) for row in self.store.list_votes(session_id)]
        positive_votes = [vote for vote in votes if vote.vote == "up"]
        if len(votes) < max(1, (participant_count // 2) + 1):
            return self.store.update_session(session_id, {"status": "needs_owner_confirmation", "selected_region_id": None})
        counts: dict[str, int] = {}
        for vote in positive_votes:
            counts[vote.region_id] = counts.get(vote.region_id, 0) + 1
        if not counts:
            return self.store.update_session(session_id, {"status": "needs_owner_confirmation", "selected_region_id": None})
        ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
        if len(ordered) > 1 and ordered[0][1] == ordered[1][1]:
            return self.store.update_session(session_id, {"status": "needs_owner_confirmation", "selected_region_id": None})
        return self.store.update_session(session_id, {"status": "region_selected", "selected_region_id": ordered[0][0]})

    def _rerank_saved_recommendations(self, session_id: str) -> None:
        answers = self._answers(session_id)
        regions = [RecommendedRegionResponse.model_validate(row) for row in self.store.list_regions(session_id)]
        if regions:
            self.store.replace_regions(session_id, rerank_regions(regions, answers))
        itineraries = [RecommendedItineraryResponse.model_validate(row) for row in self.store.list_itineraries(session_id)]
        if itineraries:
            self.store.replace_itineraries(session_id, rerank_itineraries(itineraries, answers))

    def _answers(self, session_id: str) -> list[ClarificationAnswerResponse]:
        return [ClarificationAnswerResponse.model_validate(row) for row in self.store.list_answers(session_id)]

    def _get_region(self, session_id: str, region_id: str) -> RecommendedRegionResponse:
        for row in self.store.list_regions(session_id):
            if row["id"] == region_id:
                return RecommendedRegionResponse.model_validate(row)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="推荐区域不存在")

    def _require_member(self, user_id: str, session: dict[str, Any]) -> None:
        if user_id != session.get("created_by") and user_id not in (session.get("participant_ids") or []):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="您不是该推荐会话成员")

    def _require_owner(self, user_id: str, session: dict[str, Any]) -> None:
        if user_id != session.get("created_by"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只有计划创建者可以确认推荐结果")

    @staticmethod
    def _require_guangzhou(city: str) -> None:
        if "广州" not in city and "guangzhou" not in city.lower():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="位置推荐 v1 仅支持广州")

    @staticmethod
    def _valid_participants(participants: list[RecommendationParticipant]) -> list[RecommendationParticipant]:
        return [participant for participant in participants if _has_coordinates(participant.longitude, participant.latitude)]

    @staticmethod
    def _participants_from_availabilities(member_ids: list[str], availabilities: list[Any]) -> list[RecommendationParticipant]:
        by_user: dict[str, RecommendationParticipant] = {}
        for availability in availabilities:
            if availability.user_id not in member_ids:
                continue
            if not _has_coordinates(availability.longitude, availability.latitude):
                continue
            by_user.setdefault(
                availability.user_id,
                RecommendationParticipant(
                    user_id=availability.user_id,
                    location_name=availability.location_name,
                    longitude=availability.longitude,
                    latitude=availability.latitude,
                    transportation=availability.transportation,
                ),
            )
        return [by_user[user_id] for user_id in member_ids if user_id in by_user]


def _filter_value(value: str) -> str:
    return '"' + value.replace('\\', '\\\\').replace('"', '\\"') + '"'


def _has_coordinates(longitude: float | None, latitude: float | None) -> bool:
    return longitude is not None and latitude is not None and not (longitude == 0 and latitude == 0)


def _dump_model(model: Any, **extra: Any) -> dict[str, Any]:
    result = {**model.model_dump(), **extra}
    if result.get("id") is None:
        result.pop("id", None)
    return result


def _jsonable(payload: dict[str, Any]) -> dict[str, Any]:
    result = {}
    for key, value in payload.items():
        if isinstance(value, datetime):
            result[key] = value.isoformat()
        elif hasattr(value, "model_dump"):
            result[key] = value.model_dump()
        elif isinstance(value, list):
            result[key] = [item.model_dump() if hasattr(item, "model_dump") else item for item in value]
        else:
            result[key] = value
    return result


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _now() -> datetime:
    return datetime.now(timezone.utc)
