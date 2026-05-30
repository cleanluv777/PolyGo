migrate((app) => {
  const allowAll = "";

  const createBaseCollection = (name, fields, indexes = []) => new Collection({
    type: "base",
    name,
    listRule: allowAll,
    viewRule: allowAll,
    createRule: allowAll,
    updateRule: allowAll,
    deleteRule: allowAll,
    fields: [
      ...fields,
      new AutodateField({
        name: "created",
        onCreate: true,
        onUpdate: false,
      }),
      new AutodateField({
        name: "updated",
        onCreate: true,
        onUpdate: true,
      }),
    ],
    indexes,
  });

  const sessions = createBaseCollection(
    "location_recommendation_sessions",
    [
      {
        type: "text",
        name: "source_type",
        required: true,
        max: 40,
      },
      {
        type: "text",
        name: "source_id",
        max: 80,
      },
      {
        type: "text",
        name: "status",
        required: true,
        max: 60,
      },
      {
        type: "text",
        name: "city",
        required: true,
        max: 60,
      },
      {
        type: "text",
        name: "activity_type",
        required: true,
        max: 60,
      },
      {
        type: "text",
        name: "target_date",
        max: 40,
      },
      {
        type: "text",
        name: "created_by",
        required: true,
      },
      {
        type: "json",
        name: "participant_ids",
        required: true,
      },
      {
        type: "json",
        name: "weather",
      },
      {
        type: "text",
        name: "selected_region_id",
      },
      {
        type: "text",
        name: "selected_itinerary_id",
      },
    ],
    [
      "CREATE INDEX idx_location_sessions_source ON location_recommendation_sessions (source_type, source_id)",
      "CREATE INDEX idx_location_sessions_created_by ON location_recommendation_sessions (created_by)",
    ],
  );

  const participants = createBaseCollection(
    "location_recommendation_participants",
    [
      {
        type: "text",
        name: "session_id",
        required: true,
      },
      {
        type: "text",
        name: "user_id",
        required: true,
      },
      {
        type: "text",
        name: "location_name",
        required: true,
        max: 120,
      },
      {
        type: "number",
        name: "longitude",
        required: true,
        min: -180,
        max: 180,
      },
      {
        type: "number",
        name: "latitude",
        required: true,
        min: -90,
        max: 90,
      },
      {
        type: "text",
        name: "transportation",
        required: true,
        max: 40,
      },
    ],
    [
      "CREATE INDEX idx_location_participants_session ON location_recommendation_participants (session_id)",
      "CREATE INDEX idx_location_participants_user ON location_recommendation_participants (user_id)",
    ],
  );

  const regions = createBaseCollection(
    "location_recommendation_regions",
    [
      {
        type: "text",
        name: "session_id",
        required: true,
      },
      {
        type: "text",
        name: "name",
        required: true,
        max: 120,
      },
      {
        type: "json",
        name: "center",
        required: true,
      },
      {
        type: "number",
        name: "radius_meters",
        required: true,
        min: 0,
      },
      {
        type: "text",
        name: "source",
        required: true,
        max: 40,
      },
      {
        type: "json",
        name: "scores",
        required: true,
      },
      {
        type: "json",
        name: "reasons",
        required: true,
      },
      {
        type: "text",
        name: "data_quality",
        required: true,
        max: 40,
      },
      {
        type: "json",
        name: "weather",
      },
    ],
    [
      "CREATE INDEX idx_location_regions_session ON location_recommendation_regions (session_id)",
    ],
  );

  const votes = createBaseCollection(
    "location_recommendation_region_votes",
    [
      {
        type: "text",
        name: "session_id",
        required: true,
      },
      {
        type: "text",
        name: "user_id",
        required: true,
      },
      {
        type: "text",
        name: "region_id",
        required: true,
      },
      {
        type: "text",
        name: "vote",
        required: true,
        max: 20,
      },
      {
        type: "text",
        name: "reason",
        max: 300,
      },
    ],
    [
      "CREATE UNIQUE INDEX idx_location_votes_one_per_user ON location_recommendation_region_votes (session_id, user_id)",
      "CREATE INDEX idx_location_votes_region ON location_recommendation_region_votes (session_id, region_id)",
    ],
  );

  const itineraries = createBaseCollection(
    "location_recommendation_itineraries",
    [
      {
        type: "text",
        name: "session_id",
        required: true,
      },
      {
        type: "text",
        name: "region_id",
        required: true,
      },
      {
        type: "text",
        name: "title",
        required: true,
        max: 120,
      },
      {
        type: "text",
        name: "summary",
        required: true,
        max: 300,
      },
      {
        type: "json",
        name: "poi_sequence",
        required: true,
      },
      {
        type: "json",
        name: "scores",
        required: true,
      },
      {
        type: "json",
        name: "reasons",
        required: true,
      },
      {
        type: "text",
        name: "data_quality",
        required: true,
        max: 40,
      },
    ],
    [
      "CREATE INDEX idx_location_itineraries_session ON location_recommendation_itineraries (session_id)",
      "CREATE INDEX idx_location_itineraries_region ON location_recommendation_itineraries (region_id)",
    ],
  );

  const questions = createBaseCollection(
    "location_recommendation_clarification_questions",
    [
      {
        type: "text",
        name: "session_id",
        required: true,
      },
      {
        type: "text",
        name: "scope",
        required: true,
        max: 40,
      },
      {
        type: "text",
        name: "question_type",
        required: true,
        max: 40,
      },
      {
        type: "text",
        name: "question",
        required: true,
        max: 300,
      },
      {
        type: "json",
        name: "options",
        required: true,
      },
      {
        type: "text",
        name: "target_id",
      },
    ],
    [
      "CREATE INDEX idx_location_questions_session ON location_recommendation_clarification_questions (session_id)",
    ],
  );

  const answers = createBaseCollection(
    "location_recommendation_clarification_answers",
    [
      {
        type: "text",
        name: "session_id",
        required: true,
      },
      {
        type: "text",
        name: "question_id",
        required: true,
      },
      {
        type: "text",
        name: "user_id",
        required: true,
      },
      {
        type: "text",
        name: "answer",
        required: true,
        max: 300,
      },
    ],
    [
      "CREATE UNIQUE INDEX idx_location_answers_one_per_question ON location_recommendation_clarification_answers (session_id, question_id, user_id)",
      "CREATE INDEX idx_location_answers_session ON location_recommendation_clarification_answers (session_id)",
    ],
  );

  for (const collection of [sessions, participants, regions, votes, itineraries, questions, answers]) {
    app.save(collection);
  }
}, (app) => {
  for (const collectionName of [
    "location_recommendation_clarification_answers",
    "location_recommendation_clarification_questions",
    "location_recommendation_itineraries",
    "location_recommendation_region_votes",
    "location_recommendation_regions",
    "location_recommendation_participants",
    "location_recommendation_sessions",
  ]) {
    try {
      const collection = app.findCollectionByNameOrId(collectionName);
      app.delete(collection);
    } catch (_) {
      // Collection may not exist when rolling back a partially applied local migration.
    }
  }
});
