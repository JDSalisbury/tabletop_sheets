import gameStore from "../lib/gameStore.js";

// MÖRK BORG: the book's reference data and the player's characters.
export default gameStore({
  path: "mb",
  name: "Mb",
  ref: { classes: "class", items: "item", scrolls: "scroll", tables: "table" },
  logKey: "mb-log",
});
