migrate((app) => {
  const allowAll = "";

  const travelPlans = new Collection({
    type: "base",
    name: "travel_plans",
    listRule: allowAll,
    viewRule: allowAll,
    createRule: allowAll,
    updateRule: allowAll,
    deleteRule: allowAll,
    fields: [
      {
        type: "text",
        name: "title",
        required: true,
        max: 80,
      },
      {
        type: "text",
        name: "invite_code",
        required: true,
        max: 32,
      },
      {
        type: "text",
        name: "owner_id",
        required: true,
      },
      {
        type: "json",
        name: "member_ids",
        required: true,
      },
      {
        type: "json",
        name: "content",
      },
    ],
    indexes: [
      "CREATE UNIQUE INDEX idx_travel_plans_invite_code ON travel_plans (invite_code)",
      "CREATE INDEX idx_travel_plans_owner_id ON travel_plans (owner_id)",
    ],
  });

  const travelAvailabilities = new Collection({
    type: "base",
    name: "travel_availabilities",
    listRule: allowAll,
    viewRule: allowAll,
    createRule: allowAll,
    updateRule: allowAll,
    deleteRule: allowAll,
    fields: [
      {
        type: "text",
        name: "plan_id",
        required: true,
      },
      {
        type: "text",
        name: "user_id",
        required: true,
      },
      {
        type: "text",
        name: "available_date",
        required: true,
      },
      {
        type: "select",
        name: "time_period",
        required: true,
        values: ["morning", "afternoon", "evening"],
        maxSelect: 1,
      },
      {
        type: "number",
        name: "longitude",
        required: true,
        min: -180,
        max: 180,
      },
      {
        type: "number",
        name: "latitude",
        required: true,
        min: -90,
        max: 90,
      },
      {
        type: "select",
        name: "transportation",
        required: true,
        values: ["driving", "public_transport", "walking", "cycling"],
        maxSelect: 1,
      },
      {
        type: "text",
        name: "note",
        max: 300,
      },
    ],
    indexes: [
      "CREATE INDEX idx_travel_availabilities_plan_id ON travel_availabilities (plan_id)",
      "CREATE INDEX idx_travel_availabilities_user_id ON travel_availabilities (user_id)",
      "CREATE INDEX idx_travel_availabilities_slot ON travel_availabilities (plan_id, available_date, time_period)",
    ],
  });

  app.save(travelPlans);
  app.save(travelAvailabilities);
}, (app) => {
  try {
    const travelAvailabilities = app.findCollectionByNameOrId("travel_availabilities");
    app.delete(travelAvailabilities);
  } catch (_) {
    // Collection may not exist when rolling back a partially applied local migration.
  }

  try {
    const travelPlans = app.findCollectionByNameOrId("travel_plans");
    app.delete(travelPlans);
  } catch (_) {
    // Collection may not exist when rolling back a partially applied local migration.
  }
});
