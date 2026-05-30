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

    if (!collection.fields.getByName("created")) {
      collection.fields.add(new AutodateField({
        name: "created",
        onCreate: true,
        onUpdate: false,
      }));
    }

    if (!collection.fields.getByName("updated")) {
      collection.fields.add(new AutodateField({
        name: "updated",
        onCreate: true,
        onUpdate: true,
      }));
    }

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

    for (const fieldName of ["created", "updated"]) {
      try {
        collection.fields.removeByName(fieldName);
      } catch (_) {
        // Field may not exist when rolling back a partially applied local migration.
      }
    }

    app.save(collection);
  }
});
