"""FastAPI routes for the lightweight travel decision agent."""
from fastapi import APIRouter, Depends

from .agent_manager import TravelAgentManager
from .agent_models import TravelAgentRequest, TravelAgentResponse
from .routes import get_current_user


router = APIRouter(prefix="/plans", tags=["travel-agent"])


@router.post(
    "/{plan_id}/agent/recommendations",
    response_model=TravelAgentResponse,
    summary="基于已确认区域生成 AI 出行助手推荐",
)
async def create_agent_recommendations(
    plan_id: str,
    request: TravelAgentRequest,
    user_id: str = Depends(get_current_user),
) -> TravelAgentResponse:
    return TravelAgentManager().recommend(user_id, plan_id, request.message)
