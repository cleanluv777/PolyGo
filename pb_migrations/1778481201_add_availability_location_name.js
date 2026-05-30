migrate((app) => {
  const collection = app.findCollectionByNameOrId("travel_availabilities");

  collection.fields.add(new TextField({
    name: "location_name",
    required: false,
    max: 120,
  }));

  app.save(collection);
}, (app) => {
  const collection = app.findCollectionByNameOrId("travel_availabilities");

  collection.fields.removeByName("location_name");

  app.save(collection);
});
