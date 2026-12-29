import gameStore from "../lib/gameStore.js";

// MÖRK BORG: the book's reference data and the player's characters.
export default gameStore({
  path: "mork-borg",
  name: "Mb",
  ref: {
    classes: "classes",
    items: "items",
    scrolls: "scrolls",
    tables: "tables",
  },
  logKey: "mb-log",
});
