migrate((app) => {
  const addFields = (collectionName, fields) => {
    const collection = app.findCollectionByNameOrId(collectionName);

    for (const field of fields) {
      if (!collection.fields.getByName(field.name)) {
        collection.fields.add(field);
      }
    }

    app.save(collection);
  };

  addFields("location_recommendation_regions", [
    new JSONField({ name: "representative_pois" }),
    new JSONField({ name: "poi_category_summary" }),
    new TextField({ name: "generation_method", max: 80 }),
  ]);

  addFields("location_recommendation_itineraries", [
    new TextField({ name: "route_type", max: 80 }),
    new NumberField({ name: "total_duration_minutes", min: 0 }),
    new NumberField({ name: "estimated_walking_meters", min: 0 }),
    new TextField({ name: "preference_summary", max: 200 }),
  ]);
}, (app) => {
  // Keep rollback intentionally non-destructive for local data safety.
});
