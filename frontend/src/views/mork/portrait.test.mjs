import test from "node:test";
import assert from "node:assert/strict";
import { portraitPrompt } from "./portrait.js";

test("the portrait prompt tracks the sheet", () => {
  const prompt = portraitPrompt(
    {
      name: "Grimrik",
      description: "Lost an eye to a rat",
      traits: { terrible: ["Cowardly"] },
    },
    "Gutterborn Scum"
  );
  assert.match(prompt, /Grimrik, a Gutterborn Scum/);
  assert.match(prompt, /Lost an eye to a rat/);
  assert.match(prompt, /Cowardly/);
  assert.doesNotMatch(portraitPrompt({}, "Classless"), /Classless/);
});
