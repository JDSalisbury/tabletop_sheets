// Roleplaying and personality (Rulebook pp.65-66). All optional: the book
// suggests answering two or three personality questions.

export const PERSONALITY = [
  {
    key: "trust",
    question: "How trusting are you?",
    answers: [
      "Gullible",
      "Open-minded",
      "Skeptical",
      "Suspicious",
      "Obstinate",
    ],
  },
  {
    key: "outlook",
    question: "What is your outlook at the start of each day?",
    answers: [
      "Hopeful",
      "Enthusiastic",
      "Self-assured",
      "Grim",
      "Self-doubting",
    ],
  },
  {
    key: "decisions",
    question: "What kind of decision maker are you?",
    answers: ["Forceful", "Adaptable", "Timid", "Easygoing", "Impatient"],
  },
  {
    key: "rules",
    question: "How conscientious are you about following rules?",
    answers: ["Scrupulous", "Pragmatic", "Dutiful", "Flexible", "Scofflaw"],
  },
  {
    key: "empathy",
    question: "How empathetic are you?",
    answers: ["Kind", "Hard-hearted", "Charitable", "Oblivious", "Thieving"],
  },
  {
    key: "courage",
    question: "How courageous are you while under fire?",
    answers: ["Cautious", "Daring", "Fearful", "Reckless", "Fierce"],
  },
];

export const BACKGROUND = [
  {
    key: "trade",
    question:
      "What trade or occupation did your family follow when you were young?",
  },
  {
    key: "worst",
    question: "What's the worst event of your life up until now?",
  },
  {
    key: "best",
    question: "What's the best thing that's ever happened to you?",
  },
  {
    key: "family",
    question:
      "Do you stay in contact with your family? What do they think of you?",
  },
];

// Mannerism examples from p.66, used as placeholder ideas
export const MANNERISM_IDEAS =
  "e.g. chomping on an unlit cigar stub, flipping a coin, humming a favorite tune";

// Answers two or three personality questions at random, as the book suggests.
export function randomPersonality(random = Math.random) {
  const shuffled = [...PERSONALITY].sort(() => random() - 0.5);
  const count = 2 + Math.floor(random() * 2);
  return Object.fromEntries(
    shuffled
      .slice(0, count)
      .map((q) => [q.key, q.answers[Math.floor(random() * q.answers.length)]])
  );
}

// A prompt for an image model (or any LLM) to draw the character's portrait.
// Built from the origins (which set the look, p.66), the player's appearance
// notes, mannerism, personality and visible gear.
export function portraitPrompt({
  name = "",
  origins = [],
  appearance = "",
  mannerism = "",
  personality = [],
  gear = [],
  carrying = [],
  background = {},
} = {}) {
  const who = origins.filter(Boolean).join(" ");
  const line = (label, v) => (v ? `${label}: ${v}` : "");
  return [
    `Character portrait for a D&D Gamma World tabletop game: ${
      name || "a wasteland hero"
    }, ${/^[aeiou]/i.test(who) ? "an" : "a"} ${
      who || "mutant"
    } (both origins should show in their look).`,
    line("Appearance", appearance.trim()),
    line("Mannerism to capture", mannerism.trim()),
    line(
      "Personality to show in the expression and pose",
      personality.join(", ")
    ),
    line("Wearing and wielding", gear.filter(Boolean).join(", ")),
    line(
      "Also carrying (show a few of these on them)",
      carrying.filter(Boolean).join(", ")
    ),
    line(
      "Background, for mood and small details",
      BACKGROUND.filter((q) => (background[q.key] || "").trim())
        .map((q) => `${q.question} ${background[q.key].trim()}`)
        .join(" ")
    ),
    "Setting: Gamma Terra, a post-apocalyptic world where many realities collided; overgrown ruins, scavenged junk-tech and strange mutant wildlife in the background.",
    "Style: gritty, colorful pulp illustration, head-and-shoulders portrait, square format, dramatic lighting, no text or lettering.",
  ]
    .filter(Boolean)
    .join("\n");
}

// The same prompt for a saved character sheet, so it tracks the character:
// equipped gear and weapons are worn, everything else is carried.
export function sheetPortraitPrompt(char = {}) {
  const rp = char.roleplay || {};
  const held = [...(char.gear || []), ...(char.weapons || [])];
  const qty = (i) => (i.quantity > 1 ? `${i.name} ×${i.quantity}` : i.name);
  return portraitPrompt({
    name: char.name,
    origins: [char.origin1_first, char.origin2_second],
    appearance: rp.appearance || "",
    mannerism: rp.mannerism || "",
    personality: Object.values(rp.personality || {}),
    gear: held.filter((g) => g.equipped).map((g) => g.name),
    carrying: [
      ...held.filter((g) => !g.equipped).map((g) => g.name),
      ...(char.inventory_items || []).map(qty),
    ],
    background: rp.background || {},
  });
}
