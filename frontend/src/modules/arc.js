import gameStore from "../lib/gameStore.js";

// ARC: the book's reference data and the player's characters.
export default gameStore({
  path: "arc",
  name: "Arc",
  ref: { powers: "powers", items: "items", rules: "rules" },
  logKey: "arc-log",
});
