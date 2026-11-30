import type { AppConfig } from "../src/app/types";

export const config = {
  localStoragePrefix: "2026-fall-eds",
  title: "2026 Fall EDs",
  description: "Party rank sorter for all 2026 Fall anime endings",
  tags: ["Seasonal"],
  deadline: new Date("2026-12-27T04:00:00Z"),
  googleSheets: {
    clientId: "601853881036-d54ok384qlquqv7h6arh4j5h4e2d1vm5.apps.googleusercontent.com",
    appId: "601853881036",
    rankColumnHeader: "Rank",
    scoreColumnHeader: "Score (optional)",
  },
} satisfies AppConfig;
