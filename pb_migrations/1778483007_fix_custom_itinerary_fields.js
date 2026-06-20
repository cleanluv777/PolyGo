migrate((app) => {
  const collection = app.findCollectionByNameOrId("custom_itinerary_drafts");

  const addField = (field) => {
    if (!collection.fields.getByName(field.name)) {
      collection.fields.add(field);
    }
  };

  addField(new TextField({ name: "plan_id", required: true }));
  addField(new TextField({ name: "created_by", required: true }));
  addField(new TextField({ name: "status", required: true, max: 40 }));
  addField(new JSONField({ name: "stops", required: true }));
  addField(new NumberField({ name: "total_duration_minutes", min: 0 }));
  addField(new NumberField({ name: "estimated_walking_meters", min: 0 }));
  addField(new TextField({ name: "summary", max: 1000 }));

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
}, (app) => {
  // Keep rollback intentionally non-destructive for local data safety.
});
