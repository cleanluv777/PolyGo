migrate((app) => {
  const collection = new Collection({
    type: "base",
    name: "custom_itinerary_drafts",
    listRule: "",
    viewRule: "",
    createRule: "",
    updateRule: "",
    deleteRule: "",
    fields: [
      new TextField({ name: "plan_id", required: true }),
      new TextField({ name: "created_by", required: true }),
      new TextField({ name: "status", required: true, max: 40 }),
      new JSONField({ name: "stops", required: true }),
      new NumberField({ name: "total_duration_minutes", min: 0 }),
      new NumberField({ name: "estimated_walking_meters", min: 0 }),
      new TextField({ name: "summary", max: 1000 }),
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
    indexes: [
      "CREATE UNIQUE INDEX idx_custom_itinerary_plan ON custom_itinerary_drafts (plan_id)",
      "CREATE INDEX idx_custom_itinerary_created_by ON custom_itinerary_drafts (created_by)",
    ],
  });

  app.save(collection);
}, (app) => {
  try {
    app.delete(app.findCollectionByNameOrId("custom_itinerary_drafts"));
  } catch (_) {
    // Collection may not exist when rolling back a partially applied local migration.
  }
});
