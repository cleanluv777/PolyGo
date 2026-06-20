migrate((app) => {
  const collection = app.findCollectionByNameOrId("custom_itinerary_drafts");

  collection.listRule = "";
  collection.viewRule = "";
  collection.createRule = "";
  collection.updateRule = "";
  collection.deleteRule = "";

  app.save(collection);
}, (app) => {
  const collection = app.findCollectionByNameOrId("custom_itinerary_drafts");

  collection.listRule = null;
  collection.viewRule = null;
  collection.createRule = null;
  collection.updateRule = null;
  collection.deleteRule = null;

  app.save(collection);
});
