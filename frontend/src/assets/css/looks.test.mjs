// Static checks on the looks: reads the CSS and .vue sources as text, renders nothing.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";

const here = new URL(".", import.meta.url).pathname;
const src = join(here, "../..");
const looks = ["gamma", "mork", "arc"]; // the <look>-theme.css files
const css = Object.fromEntries(
  looks.map((l) => [l, readFileSync(join(here, `${l}-theme.css`), "utf8")])
);

// [{ selectors: [...], body }] for every style rule, @media contents included
function rules(text) {
  const out = [];
  const s = text.replace(/\/\*[\s\S]*?\*\//g, "");
  let i = 0;
  while (i < s.length) {
    const open = s.indexOf("{", i);
    if (open < 0) break;
    const head = s.slice(i, open).trim();
    let depth = 1;
    let j = open + 1;
    while (depth && j < s.length) depth += { "{": 1, "}": -1 }[s[j++]] || 0;
    const body = s.slice(open + 1, j - 1);
    if (head.startsWith("@")) out.push(...rules(body));
    else out.push({ selectors: head.split(",").map((x) => x.trim()), body });
    i = j;
  }
  return out;
}

const scoped = (sel) =>
  /^(\.theme-[a-z]+\b|html\.theme-[a-z]+-page\b|:root$)/.test(sel);

// pins current behavior: these rules sit outside any .theme-* scope, so they
// apply in every look. Drop an entry when its rule gets scoped.
const unscopedToday = {
  gamma: [],
  mork: [".mork-page", ".mork-page h1", ".mork-card__noimg"],
  arc: [
    ".arc-page",
    ".arc-page h1",
    ".arc-page h4",
    ".arc-panel",
    ".arc-btn.v-btn",
    ".arc-btn--ember.v-btn",
    ".arc-ghost.v-btn",
    ".arc-num",
    ".arc-page select",
    ".arc-ring",
    ".arc-pip",
    ".arc-pip.on",
    ".arc-roll .roll-result",
    ".arc-roll .roll-result.success",
    ".arc-roll .roll-result.flawless",
    ".arc-roll .roll-result.fail",
    ".arc-roll .roll-result.harm",
  ],
};

for (const look of looks) {
  test(`every ${look}-theme.css rule is scoped to a look or :root`, () => {
    const loose = rules(css[look])
      .flatMap((r) => r.selectors)
      .filter((sel) => !scoped(sel));
    assert.deepEqual(loose, unscopedToday[look]);
  });
}

// custom properties a selector declares, across all theme files
const declared = (selector, prefix) =>
  new Set(
    looks.flatMap((l) =>
      rules(css[l])
        .filter((r) => r.selectors.includes(selector))
        .flatMap((r) => [...r.body.matchAll(/(--[a-z-]+)\s*:/g)].map((m) => m[1]))
        .filter((v) => v.startsWith(prefix))
    )
  );

function vueFiles(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory()
      ? vueFiles(join(dir, e.name))
      : e.name.endsWith(".vue")
      ? [join(dir, e.name)]
      : []
  );
}

test("every --mb-* / --arc-* used in views and components is defined in :root", () => {
  const used = new Set(
    [...vueFiles(join(src, "views")), ...vueFiles(join(src, "components"))]
      .map((f) => readFileSync(f, "utf8"))
      .flatMap((t) => [...t.matchAll(/var\(\s*(--(?:mb|arc)-[a-z-]+)/g)].map((m) => m[1]))
  );
  const root = new Set([...declared(":root", "--mb-"), ...declared(":root", "--arc-")]);
  assert.deepEqual([...used].filter((v) => !root.has(v)), []);
});

// Which looks override which game's variables today, so each game reads in
// every look. A missing entry means a game's colors fall back to its own look.
const overrides = {
  "--mb-": {
    gamma: ["--mb-yellow", "--mb-pink", "--mb-bone", "--mb-box"],
    clean: ["--mb-yellow", "--mb-pink", "--mb-bone", "--mb-box"],
  },
  "--arc-": {
    gamma: ["--arc-box", "--arc-ink", "--arc-gold", "--arc-pale", "--arc-teal", "--arc-ember", "--arc-line"],
    clean: ["--arc-box", "--arc-ink", "--arc-gold", "--arc-pale", "--arc-teal", "--arc-ember", "--arc-line"],
    mork: [
      "--arc-box", "--arc-ink", "--arc-gold", "--arc-pale", "--arc-pale-ink", "--arc-teal",
      "--arc-ember", "--arc-line", "--arc-display", "--arc-body", "--arc-label",
    ],
  },
};

for (const [prefix, byLook] of Object.entries(overrides)) {
  for (const [look, vars] of Object.entries(byLook)) {
    test(`the ${look} look still overrides ${vars.length} ${prefix}* variables`, () => {
      const have = declared(`.theme-${look}`, prefix);
      assert.deepEqual(vars.filter((v) => !have.has(v)), []);
    });
  }
}
