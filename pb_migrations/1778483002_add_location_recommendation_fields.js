migrate((app) => {
  const addFields = (collectionName, fields) => {
    const collection = app.findCollectionByNameOrId(collectionName);

    for (const field of fields) {
      try {
        collection.fields.getByName(field.name);
      } catch (_) {
        collection.fields.add(field);
      }
    }

    app.save(collection);
  };

  addFields("location_recommendation_sessions", [
    new TextField({ name: "source_type", required: true, max: 40 }),
    new TextField({ name: "source_id", max: 80 }),
    new TextField({ name: "status", required: true, max: 60 }),
    new TextField({ name: "city", required: true, max: 60 }),
    new TextField({ name: "activity_type", required: true, max: 60 }),
    new TextField({ name: "target_date", max: 40 }),
    new TextField({ name: "created_by", required: true }),
    new JSONField({ name: "participant_ids", required: true }),
    new JSONField({ name: "weather" }),
    new TextField({ name: "selected_region_id" }),
    new TextField({ name: "selected_itinerary_id" }),
  ]);

  addFields("location_recommendation_participants", [
    new TextField({ name: "session_id", required: true }),
    new TextField({ name: "user_id", required: true }),
    new TextField({ name: "location_name", required: true, max: 120 }),
    new NumberField({ name: "longitude", required: true, min: -180, max: 180 }),
    new NumberField({ name: "latitude", required: true, min: -90, max: 90 }),
    new TextField({ name: "transportation", required: true, max: 40 }),
  ]);

  addFields("location_recommendation_regions", [
    new TextField({ name: "session_id", required: true }),
    new TextField({ name: "name", required: true, max: 120 }),
    new JSONField({ name: "center", required: true }),
    new NumberField({ name: "radius_meters", required: true, min: 0 }),
    new TextField({ name: "source", required: true, max: 40 }),
    new JSONField({ name: "scores", required: true }),
    new JSONField({ name: "reasons", required: true }),
    new TextField({ name: "data_quality", required: true, max: 40 }),
    new JSONField({ name: "weather" }),
  ]);

  addFields("location_recommendation_region_votes", [
    new TextField({ name: "session_id", required: true }),
    new TextField({ name: "user_id", required: true }),
    new TextField({ name: "region_id", required: true }),
    new TextField({ name: "vote", required: true, max: 20 }),
    new TextField({ name: "reason", max: 300 }),
  ]);

  addFields("location_recommendation_itineraries", [
    new TextField({ name: "session_id", required: true }),
    new TextField({ name: "region_id", required: true }),
    new TextField({ name: "title", required: true, max: 120 }),
    new TextField({ name: "summary", required: true, max: 300 }),
    new JSONField({ name: "poi_sequence", required: true }),
    new JSONField({ name: "scores", required: true }),
    new JSONField({ name: "reasons", required: true }),
    new TextField({ name: "data_quality", required: true, max: 40 }),
  ]);

  addFields("location_recommendation_clarification_questions", [
    new TextField({ name: "session_id", required: true }),
    new TextField({ name: "scope", required: true, max: 40 }),
    new TextField({ name: "question_type", required: true, max: 40 }),
    new TextField({ name: "question", required: true, max: 300 }),
    new JSONField({ name: "options", required: true }),
    new TextField({ name: "target_id" }),
  ]);

  addFields("location_recommendation_clarification_answers", [
    new TextField({ name: "session_id", required: true }),
    new TextField({ name: "question_id", required: true }),
    new TextField({ name: "user_id", required: true }),
    new TextField({ name: "answer", required: true, max: 300 }),
  ]);
}, (app) => {
  const removeFields = (collectionName, names) => {
    const collection = app.findCollectionByNameOrId(collectionName);

    for (const name of names) {
      try {
        collection.fields.removeByName(name);
      } catch (_) {
        // Field may not exist when rolling back a partially applied local migration.
      }
    }

    app.save(collection);
  };

  removeFields("location_recommendation_sessions", [
    "source_type",
    "source_id",
    "status",
    "city",
    "activity_type",
    "target_date",
    "created_by",
    "participant_ids",
    "weather",
    "selected_region_id",
    "selected_itinerary_id",
  ]);
  removeFields("location_recommendation_participants", [
    "session_id",
    "user_id",
    "location_name",
    "longitude",
    "latitude",
    "transportation",
  ]);
  removeFields("location_recommendation_regions", [
    "session_id",
    "name",
    "center",
    "radius_meters",
    "source",
    "scores",
    "reasons",
    "data_quality",
    "weather",
  ]);
  removeFields("location_recommendation_region_votes", [
    "session_id",
    "user_id",
    "region_id",
    "vote",
    "reason",
  ]);
  removeFields("location_recommendation_itineraries", [
    "session_id",
    "region_id",
    "title",
    "summary",
    "poi_sequence",
    "scores",
    "reasons",
    "data_quality",
  ]);
  removeFields("location_recommendation_clarification_questions", [
    "session_id",
    "scope",
    "question_type",
    "question",
    "options",
    "target_id",
  ]);
  removeFields("location_recommendation_clarification_answers", [
    "session_id",
    "question_id",
    "user_id",
    "answer",
  ]);
});
