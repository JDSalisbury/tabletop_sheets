// The games the app knows: route prefixes, look, where the look is saved,
// and the nav tabs. Plain data, no Vue, so node can test it.
// Tabs are a list, so a later resource (e.g. campaigns) is just another tab.
// Order matters: gameFor() takes the first entry whose prefix matches.
export const GAMES = [
  {
    id: "mork",
    look: "mork",
    lookKey: "mb-theme",
    prefixes: ["/mork-borg"],
    tabs: [
      { to: "/mork-borg/characters", label: "Mörk Borg" },
      { to: "/mork-borg/new", label: "Create" },
    ],
  },
  {
    id: "arc",
    look: "arc",
    lookKey: "arc-theme",
    prefixes: ["/arc"],
    tabs: [
      { to: "/arc/heroes", label: "ARC" },
      { to: "/arc/new", label: "Create" },
    ],
  },
  {
    id: "gamma",
    look: "gamma",
    lookKey: "gw-theme",
    prefixes: ["/characters", "/create"],
    tabs: [
      { to: "/characters", label: "Gamma World" },
      { to: "/create", label: "Create" },
    ],
  },
];

// the game a path belongs to; shared pages (Home, About) keep lastGame
export function gameFor(path, lastGame) {
  const g = GAMES.find((g) => g.prefixes.some((p) => path.startsWith(p)));
  return g ? g.id : lastGame;
}
