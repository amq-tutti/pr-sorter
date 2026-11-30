import type { AppConfig } from "../src/app/types";

export const config = {
  localStoragePrefix: "2026-fall-ops",
  title: "2026 Fall OPs",
  description: "Party rank sorter for all 2026 Fall anime openings",
  tags: ["Seasonal"],
  deadline: new Date("2026-12-27T04:00:00Z"),
  googleSheets: {
    clientId: "601853881036-d54ok384qlquqv7h6arh4j5h4e2d1vm5.apps.googleusercontent.com",
    appId: "601853881036",
    rankColumnHeader: "Rank",
    scoreColumnHeader: "Score (optional)",
  },
} satisfies AppConfig;
