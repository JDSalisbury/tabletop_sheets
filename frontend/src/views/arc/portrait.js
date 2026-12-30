const APPROACHES = ["creative", "careful", "concerted"]; // p.43

export function portraitPrompt(c = {}) {
  const best = APPROACHES.reduce(
    (a, b) => ((c.approaches || {})[b] > (c.approaches || {})[a] ? b : a),
    APPROACHES[0]
  );
  const gear = (c.inventory || []).map((i) => i.name).slice(0, 4);
  return [
    `Character portrait for ARC, a tabletop RPG about heroes racing a doomsday clock: ${
      c.name || "a nameless hero"
    }${
      c.pronouns ? ` (${c.pronouns})` : ""
    }, who solves problems in a ${best} way.`,
    (c.answers || {}).different
      ? `What sets them apart: ${c.answers.different}`
      : "",
    gear.length ? `Carrying: ${gear.join(", ")}.` : "",
    "Painterly, moody teal and ember light, folkloric Southeast Asian-inspired fantasy.",
  ]
    .filter(Boolean)
    .join("\n");
}
