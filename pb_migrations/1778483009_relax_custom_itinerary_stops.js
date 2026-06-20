migrate((app) => {
  const collection = app.findCollectionByNameOrId("custom_itinerary_drafts");
  const stops = collection.fields.getByName("stops");

  if (stops) {
    stops.required = false;
  }

  app.save(collection);
}, (app) => {
  const collection = app.findCollectionByNameOrId("custom_itinerary_drafts");
  const stops = collection.fields.getByName("stops");

  if (stops) {
    stops.required = true;
  }

  app.save(collection);
});
