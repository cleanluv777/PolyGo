migrate((app) => {
  for (const collectionName of ["travel_plans", "travel_availabilities"]) {
    const collection = app.findCollectionByNameOrId(collectionName);

    collection.fields.add(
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
    );

    app.save(collection);
  }
}, (app) => {
  for (const collectionName of ["travel_plans", "travel_availabilities"]) {
    const collection = app.findCollectionByNameOrId(collectionName);

    collection.fields.removeByName("created");
    collection.fields.removeByName("updated");

    app.save(collection);
  }
});
