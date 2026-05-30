migrate((app) => {
  for (const collectionName of [
    "location_recommendation_sessions",
    "location_recommendation_participants",
    "location_recommendation_regions",
    "location_recommendation_region_votes",
    "location_recommendation_itineraries",
    "location_recommendation_clarification_questions",
    "location_recommendation_clarification_answers",
  ]) {
    const collection = app.findCollectionByNameOrId(collectionName);

    collection.listRule = "";
    collection.viewRule = "";
    collection.createRule = "";
    collection.updateRule = "";
    collection.deleteRule = "";

    app.save(collection);
  }
}, (app) => {
  for (const collectionName of [
    "location_recommendation_sessions",
    "location_recommendation_participants",
    "location_recommendation_regions",
    "location_recommendation_region_votes",
    "location_recommendation_itineraries",
    "location_recommendation_clarification_questions",
    "location_recommendation_clarification_answers",
  ]) {
    const collection = app.findCollectionByNameOrId(collectionName);

    collection.listRule = null;
    collection.viewRule = null;
    collection.createRule = null;
    collection.updateRule = null;
    collection.deleteRule = null;

    app.save(collection);
  }
});
