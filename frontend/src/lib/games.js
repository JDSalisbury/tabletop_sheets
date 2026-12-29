// The games the app knows: slug, look, where the look is saved, nav tabs,
// route names and old URLs. Plain data, no Vue, so node can test it.
// Every game lives at /<slug>/characters, /<slug>/characters/new and
// /<slug>/characters/:id. Tabs are a list, so a later resource (e.g.
// /<slug>/campaigns) is just another tab and routes entry.
export const GAMES = [
  {
    id: "mork",
    slug: "mork-borg",
    look: "mork",
    lookKey: "mb-theme",
    names: { list: "mork", new: "mork-new", sheet: "mork-sheet" },
    // old URL -> new URL (:id kept)
    old: { "/mork-borg/new": "/mork-borg/characters/new" },
    tabs: [
      { to: "/mork-borg/characters", label: "Mörk Borg" },
      { to: "/mork-borg/characters/new", label: "Create", exact: true },
    ],
  },
  {
    id: "arc",
    slug: "arc",
    look: "arc",
    lookKey: "arc-theme",
    names: { list: "arc", new: "arc-new", sheet: "arc-sheet" },
    old: {
      "/arc/heroes": "/arc/characters",
      "/arc/heroes/:id": "/arc/characters/:id",
      "/arc/new": "/arc/characters/new",
    },
    tabs: [
      { to: "/arc/characters", label: "ARC" },
      { to: "/arc/characters/new", label: "Create", exact: true },
    ],
  },
  {
    id: "gamma",
    slug: "gamma-world",
    look: "gamma",
    lookKey: "gw-theme",
    names: { list: "characters", new: "cgwc", sheet: "play" },
    old: {
      "/characters": "/gamma-world/characters",
      "/characters/:id": "/gamma-world/characters/:id",
      "/create": "/gamma-world/characters/new",
      "/play/:id": "/gamma-world/characters/:id",
    },
    tabs: [
      { to: "/gamma-world/characters", label: "Gamma World" },
      { to: "/gamma-world/characters/new", label: "Create", exact: true },
    ],
  },
];

// Routes in declaration order: `new` before `:id`.
export const ROUTES = GAMES.flatMap((g) => [
  { path: `/${g.slug}/characters`, name: g.names.list },
  { path: `/${g.slug}/characters/new`, name: g.names.new },
  { path: `/${g.slug}/characters/:id`, name: g.names.sheet },
]);

// Every old URL and /<slug> itself -> its new URL.
export const REDIRECTS = GAMES.flatMap((g) => [
  { from: `/${g.slug}`, to: `/${g.slug}/characters` },
  ...Object.entries(g.old).map(([from, to]) => ({ from, to })),
]);

// the game a path belongs to; shared pages (Home, About) keep lastGame.
// Match the slug exactly or as a parent: /arc is not /archive.
export function gameFor(path, lastGame) {
  const g = GAMES.find(
    (g) => path === `/${g.slug}` || path.startsWith(`/${g.slug}/`)
  );
  return g ? g.id : lastGame;
}

// Should this tab match its path exactly? Create always does. The list tab
// does too while on a sibling exact tab's page (/new), so only that one
// lights; on sheet pages it stays a prefix match and stays lit.
export function tabExact(game, tab, path) {
  return !!tab.exact || game.tabs.some((t) => t.exact && t.to === path);
}
