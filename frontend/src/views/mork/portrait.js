// Image-AI prompt for the character's picture; it follows the sheet as the
// character changes (a lost eye, new armor, ...).
export function portraitPrompt(char = {}, className = "") {
  const t = char.traits || {};
  const line = (label, v) => (v ? `${label}: ${v}` : "");
  const armor = char.armor && char.armor.tier ? char.armor.name : "";
  return [
    `Character portrait for a MÖRK BORG tabletop game: ${
      char.name || "a nameless wretch"
    }${className && className !== "Classless" ? `, a ${className}` : ""}.`,
    line(
      "Appearance",
      [t.body, (char.description || "").trim()].filter(Boolean).join(" ")
    ),
    line(
      "Personality to show in the expression",
      (t.terrible || []).join(", ")
    ),
    line("Habit to hint at", t.habit),
    line("Their troubling past, for mood", t.tale),
    line(
      "Wearing and wielding",
      [
        armor,
        char.shield && "a battered shield",
        ...(char.weapons || [])
          .filter((w) => w.name !== "Bite")
          .map((w) => w.name),
      ]
        .filter(Boolean)
        .join(", ")
    ),
    line(
      "Also carrying (show a few)",
      (char.equipment || []).map((e) => e.name).join(", ")
    ),
    "Setting: the dying world of MÖRK BORG; a doomed, rotting medieval land of black skies, ruins, gallows and cults, days before the apocalypse.",
    "Style: grim black ink and scratchy woodcut illustration, harsh contrast with acid yellow and hot pink accents, head-and-shoulders portrait, square format, no text or lettering.",
  ]
    .filter(Boolean)
    .join("\n");
}
