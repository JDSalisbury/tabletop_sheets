<template>
  <div class="arc-page arc-create">
    <h1>A hero rises</h1>
    <p class="caption">
      Six steps, each assigned or rolled, the way the book lays them out
      (p.41-62). Blood &amp; Guts for the first day are rolled when you save.
    </p>

    <div class="arc-create__name">
      <v-text-field
        v-model="draft.name"
        label="A hero rises to save the world, thus named"
        hide-details
      ></v-text-field>
      <v-text-field
        v-model="draft.pronouns"
        label="Pronouns"
        hide-details
      ></v-text-field>
    </div>

    <!-- 1 -->
    <section class="arc-panel arc-step">
      <header>
        <span class="arc-step__n">step 1</span>
        <h3>Approach scores</h3>
        <v-btn
          small
          flat
          class="arc-ghost"
          :disabled="busy"
          @click="rollApproaches"
        >
          <v-icon left small>casino</v-icon>Roll 1d6 points
        </v-btn>
      </header>
      <p class="caption">
        <template v-if="approachPool === null">
          Give +0, +1 and +2, one to each (p.44).
        </template>
        <template v-else>
          Rolled {{ approachPool }} point{{ approachPool === 1 ? "" : "s" }}:
          spread them, up to +{{ maxRank }} each.
          <a href="#" @click.prevent="approachPool = null">Assign instead</a>
        </template>
      </p>
      <p v-if="failed.step === 1" class="arc-check">{{ failed.text }}</p>
      <div class="arc-create__rings">
        <div v-for="a in approaches" :key="a" class="arc-create__ring">
          <div class="arc-ring">{{ signed(draft.approaches[a]) }}</div>
          <div class="arc-create__ring-name">{{ a }}</div>
          <div>
            <v-btn small icon flat @click="bump(draft.approaches, a, -1)">
              <v-icon>remove</v-icon>
            </v-btn>
            <v-btn small icon flat @click="bump(draft.approaches, a, 1)">
              <v-icon>add</v-icon>
            </v-btn>
          </div>
        </div>
      </div>
      <p class="arc-check" :class="{ ok: stepOk(1) }">
        {{ stepNote(1) }}
      </p>
    </section>

    <!-- 2 -->
    <section class="arc-panel arc-step">
      <header>
        <span class="arc-step__n">step 2</span>
        <h3>Blood &amp; Guts modifiers</h3>
        <v-btn small flat class="arc-ghost" :disabled="busy" @click="rollMods">
          <v-icon left small>casino</v-icon>Roll 1d6 each
        </v-btn>
      </header>
      <p class="caption">
        Each day starts with 2d6 plus its modifier.
        <template v-if="!modsRolled">Split 6 between them (p.46).</template>
        <template v-else>
          Rolled.
          <a href="#" @click.prevent="modsRolled = false">Assign instead</a>
        </template>
      </p>
      <p v-if="failed.step === 2" class="arc-check">{{ failed.text }}</p>
      <div class="arc-create__mods">
        <label v-for="m in ['blood_mod', 'guts_mod']" :key="m">
          <b>{{ m === "blood_mod" ? "Blood" : "Guts" }}</b> 2d6 +
          <input
            type="number"
            min="0"
            class="arc-num"
            :value="draft[m]"
            :disabled="modsRolled"
            @change="(e) => setMod(m, e.target.value)"
          />
        </label>
      </div>
      <p class="arc-check" :class="{ ok: stepOk(2) }">
        {{ stepNote(2) }}
      </p>
    </section>

    <!-- 3 -->
    <section class="arc-panel arc-step">
      <header>
        <span class="arc-step__n">step 3</span>
        <h3>Skill ranks</h3>
        <v-btn
          small
          flat
          class="arc-ghost"
          :disabled="busy"
          @click="rollSkills"
        >
          <v-icon left small>casino</v-icon>Roll 2d6 on the table
        </v-btn>
      </header>
      <p class="caption">
        <template v-if="skillPool === null">
          Two skills at +2 and three at +1 (p.50). Click a pip to set a rank.
        </template>
        <template v-else>
          Rolled {{ skillPool }} ranks (p.51); move them around if you like, up
          to +{{ maxRank }} each.
          <a href="#" @click.prevent="skillPool = null">Assign instead</a>
        </template>
      </p>
      <p v-if="failed.step === 3" class="arc-check">{{ failed.text }}</p>
      <div class="arc-skills">
        <div v-for="(list, g) in groups" :key="g" class="arc-skills__group">
          <h4>{{ g }}</h4>
          <div v-for="s in list" :key="s" class="arc-skill">
            <span>{{ s }}</span>
            <span>
              <button
                v-for="n in 3"
                :key="n"
                type="button"
                class="arc-pip"
                :class="{ on: (draft.skills[s] || 0) >= n }"
                :title="`${s} +${n}`"
                @click="setSkill(s, n)"
              ></button>
            </span>
          </div>
        </div>
      </div>
      <p class="arc-check" :class="{ ok: stepOk(3) }">
        {{ stepNote(3) }}
      </p>
    </section>

    <!-- 4 -->
    <section class="arc-panel arc-step">
      <header>
        <span class="arc-step__n">step 4</span>
        <h3>Inventory</h3>
        <span class="arc-step__mode">
          <button
            type="button"
            :class="{ on: invMode === 'points' }"
            :disabled="busy"
            @click="setInvMode('points')"
          >
            Spend points
          </button>
          <button
            type="button"
            :class="{ on: invMode === 'dice' }"
            :disabled="busy"
            @click="setInvMode('dice')"
          >
            Roll dice
          </button>
        </span>
      </header>
      <p class="caption">
        <template v-if="budget === null">
          No budget until the hero is checked.
        </template>
        <template v-else-if="invMode === 'points'">
          Up to {{ budget }} points; an item costs its number (p.52).
        </template>
        <template v-else>
          Roll 1d6, 2d6 or 3d6 on any list until you've used {{ budget }} dice.
          21 and 24 can only be bought with points.
        </template>
        <span v-if="extras">
          Includes {{ extras }} extra share{{ extras > 1 ? "s" : "" }} for a
          modest hero (p.53).
        </span>
      </p>
      <p v-if="failed.step === 4" class="arc-check">{{ failed.text }}</p>
      <div class="arc-inv">
        <div class="arc-inv__lists">
          <div class="arc-inv__tabs">
            <button
              v-for="(label, i) in listNames"
              :key="i"
              type="button"
              :class="{ on: list === i + 1 }"
              @click="list = i + 1"
            >
              {{ i + 1 }}. {{ label }}
            </button>
          </div>
          <div v-if="invMode === 'dice'" class="arc-inv__dice">
            <v-btn
              v-for="n in 3"
              :key="n"
              small
              class="arc-btn"
              :disabled="busy || left < n"
              @click="rollList(n)"
            >
              Roll {{ n }}d6
            </v-btn>
          </div>
          <ul class="arc-inv__entries">
            <li v-for="e in entries" :key="e.name">
              <button
                v-if="invMode === 'points'"
                type="button"
                class="arc-inv__add"
                :disabled="!canBuy(e)"
                :title="buyTitle(e)"
                @click="pick(e, e.points)"
              >
                +
              </button>
              <span class="arc-inv__cost">{{ e.points }}</span>
              <span>
                <b>{{ e.name }}</b>
                <span v-if="e.bonuses && e.bonuses.length" class="caption">
                  {{ bonusText(e) }}</span
                >
                <span v-if="e.kind" class="caption">
                  {{ "†".repeat(e.complexity) }}
                  {{ e.effect || e.enhanced }}</span
                >
              </span>
            </li>
          </ul>
        </div>
        <div class="arc-inv__mine">
          <h4>
            Taken
            <template v-if="budget !== null">
              · {{ left }} {{ invMode }} left
            </template>
          </h4>
          <p v-if="!picks.length" class="caption">Nothing yet.</p>
          <ul>
            <li v-for="(p, i) in picks" :key="i">
              <span class="arc-inv__cost">{{
                invMode === "points" ? p.cost : `${p.cost}d6`
              }}</span>
              {{ p.entry.name }}
              <span v-if="p.rolled" class="caption"
                >(rolled {{ p.rolled }})</span
              >
              <button type="button" class="arc-x" @click="picks.splice(i, 1)">
                ×
              </button>
            </li>
          </ul>
        </div>
      </div>
      <p class="arc-check" :class="{ ok: stepOk(4) && left >= 0 }">
        {{ stepNote(4, "✓ Within budget") }}
      </p>
    </section>

    <!-- 5 -->
    <section class="arc-panel arc-step">
      <header>
        <span class="arc-step__n">step 5</span>
        <h3>Character-building questions</h3>
      </header>
      <v-textarea
        v-for="[k, q] in questions"
        :key="k"
        v-model="draft.answers[k]"
        :label="q"
        rows="1"
        auto-grow
      ></v-textarea>
    </section>

    <!-- 6 -->
    <section class="arc-panel arc-step">
      <header>
        <span class="arc-step__n">step 6</span>
        <h3>Bonds</h3>
        <v-btn small flat class="arc-ghost" :disabled="busy" @click="rollBonds">
          <v-icon left small>casino</v-icon>Roll 3d6
        </v-btn>
      </header>
      <p class="caption">
        <template v-if="bondPool === null">
          One hero at 6 minor levels and another at 3 (p.61).
        </template>
        <template v-else>
          Rolled {{ bondPool }} levels to share among your allies.
        </template>
        Four minor levels fill a box, a major level.
      </p>
      <p v-if="failed.step === 6" class="arc-check">{{ failed.text }}</p>
      <div v-for="(b, i) in draft.bonds" :key="i" class="arc-bond-row">
        <input
          v-model="b.name"
          maxlength="120"
          class="arc-bond-row__name"
          placeholder="Another hero"
        />
        <BondBoxes v-model="b.minor" :max-box="2" />
        <button type="button" class="arc-x" @click="draft.bonds.splice(i, 1)">
          ×
        </button>
      </div>
      <v-btn small flat class="arc-ghost" @click="addBond">
        <v-icon left small>add</v-icon>Bond
      </v-btn>
    </section>

    <section class="arc-panel arc-step arc-create__finish">
      <div>
        <h4>Portrait</h4>
        <PictureInput v-model="draft.image" label="Picture URL (optional)" />
        <PortraitPrompt :prompt="prompt" />
      </div>
      <div>
        <h4>Stronger heroes? (p.62)</h4>
        <select v-model.number="draft.xp_total">
          <option :value="0" :selected="draft.xp_total === 0">
            Beginning (0 XP)
          </option>
          <option :value="15" :selected="draft.xp_total === 15">
            Experienced (15 XP)
          </option>
          <option :value="30" :selected="draft.xp_total === 30">
            Veteran (30 XP)
          </option>
        </select>
        <ul v-if="problems.length" class="arc-problems">
          <li v-for="p in problems" :key="p">{{ p }}</li>
        </ul>
        <p v-if="check && check.unchecked">
          <a href="#" @click.prevent="recheck">Check again</a>
        </p>
        <v-alert :value="!!error" type="error" color="red">{{ error }}</v-alert>
        <v-btn
          class="arc-btn"
          large
          block
          :disabled="!check || problems.length > 0"
          :loading="saving"
          @click="create"
        >
          And done!
        </v-btn>
      </div>
    </section>
  </div>
</template>

<script>
import { mapActions, mapGetters } from "vuex";
import BondBoxes from "./BondBoxes.vue";
import PictureInput from "../../components/PictureInput";
import PortraitPrompt from "../../components/PortraitPrompt";
import { signed } from "../../lib/format.js";
import { portraitPrompt } from "./portrait.js";
import { budgetOf, failedCheck } from "./check.js";

export default {
  name: "ArcCreate",
  components: { BondBoxes, PictureInput, PortraitPrompt },
  data() {
    return {
      draft: {
        name: "",
        pronouns: "",
        approaches: { creative: 0, careful: 0, concerted: 0 },
        blood_mod: 3,
        guts_mod: 3,
        skills: {},
        bonds: [],
        answers: { different: "", rumors: "", lesson: "" },
        notes: "",
        image: "",
        xp_total: 0,
      },
      approachPool: null, // null = assign +0/+1/+2; a number = rolled points
      modsRolled: false,
      skillPool: null,
      bondPool: null,
      invMode: "points",
      list: 1,
      picks: [], // [{ entry, cost, rolled }]
      check: null, // the server's answer on the draft as it stands
      checkSeq: 0,
      busy: false, // a roll is in flight
      failed: {}, // { step, text } of the last roll that didn't go through
      saving: false,
      error: "",
      listNames: [
        "Damage & Defense",
        "Supplies & Sundries",
        "Oddities & Valuables",
        "Spells",
        "Techniques",
      ],
    };
  },
  computed: {
    ...mapGetters(["arcRef"]),
    rules() {
      return this.arcRef ? this.arcRef.rules : {};
    },
    approaches() {
      return this.rules.APPROACHES || [];
    },
    groups() {
      return this.rules.SKILL_GROUPS || {};
    },
    questions() {
      return this.rules.QUESTIONS || [];
    },
    maxRank() {
      return this.rules.MAX_RANK;
    },
    extras() {
      return this.check ? this.check.extra_shares : 0;
    },
    budget() {
      return budgetOf(this.check, this.invMode);
    },
    spent() {
      return this.picks.reduce((a, p) => a + p.cost, 0);
    },
    left() {
      return this.budget === null ? 0 : this.budget - this.spent;
    },
    entries() {
      if (!this.arcRef) return [];
      if (this.list <= 3)
        return this.arcRef.items.filter((i) => i.list_no === this.list);
      const kind = this.list === 4 ? "spell" : "technique";
      return this.arcRef.powers.filter((p) => p.kind === kind);
    },
    // what Create sends; the server checks it and rolls the rest
    hero() {
      const inventory = [];
      const powers = {};
      for (const { entry } of this.picks) {
        const { name, kind, bonuses } = entry;
        if (!kind) inventory.push({ name, bonuses });
        else if (powers[name]) {
          powers[name].have++;
          powers[name].max++;
        } else powers[name] = { name, kind, have: 1, max: 1 };
      }
      const hero = {
        ...this.draft,
        inventory,
        powers: Object.values(powers),
        mods_rolled: this.modsRolled,
        inv_mode: this.invMode,
      };
      if (this.approachPool !== null) hero.approach_pool = this.approachPool;
      if (this.skillPool !== null) hero.skill_pool = this.skillPool;
      if (this.invMode === "dice") hero.dice_spent = this.spent;
      return hero;
    },
    // the parts of the hero the server checks: a change asks again
    checked() {
      // eslint-disable-next-line no-unused-vars
      const { name, pronouns, answers, notes, image, bonds, ...rules } =
        this.hero;
      return JSON.stringify(rules);
    },
    problems() {
      return this.check ? this.check.problems : [];
    },
    prompt() {
      return portraitPrompt(this.hero);
    },
  },
  watch: {
    checked: "recheck",
  },
  created() {
    this.recheck();
  },
  methods: {
    ...mapActions(["fetchArcRef", "arcCommand", "createArcCharacter"]),
    signed,
    async recheck() {
      const seq = ++this.checkSeq;
      // the rules load first; "Check again" retries them too
      const r = await this.fetchArcRef().then(
        () => this.arcCommand({ command: "drafts", body: this.hero }),
        () => ({
          problems: ["Couldn't load the rules. Is the backend running?"],
        })
      );
      if (seq !== this.checkSeq) return; // a newer draft is being checked
      this.check = r.ok ? r : failedCheck(r.problems);
    },
    stepProblems(n) {
      return this.problems.filter((p) => p.startsWith(`Step ${n}:`));
    },
    stepOk(n) {
      const c = this.check;
      return !!c && !c.unchecked && !this.stepProblems(n).length;
    },
    stepNote(n, done = "✓ Done") {
      if (!this.check) return "Checking…";
      if (this.check.unchecked) return "Not checked";
      return this.stepProblems(n).join(" ") || done;
    },
    // the server's roll, or null with the reason shown under `step`
    async roll(step, body) {
      this.busy = true;
      this.failed = {};
      const r = await this.arcCommand({ command: "rolls", body });
      this.busy = false;
      if (r.ok) return r.result;
      this.failed = {
        step,
        text: r.problems.join(" ") || "The roll didn't go through.",
      };
      return null;
    },
    total(o) {
      return Object.values(o).reduce((a, b) => a + b, 0);
    },
    bump(obj, key, by) {
      obj[key] = Math.max(0, Math.min(this.maxRank, obj[key] + by));
    },
    async rollApproaches() {
      const result = await this.roll(1, { kind: "approaches" });
      if (!result) return;
      this.draft.approaches = result;
      this.approachPool = this.total(result);
    },
    setMod(m, v) {
      this.draft[m] = Math.max(0, Number(v) || 0);
    },
    async rollMods() {
      const result = await this.roll(2, { kind: "mods" });
      if (!result) return;
      Object.assign(this.draft, result);
      this.modsRolled = true;
    },
    // clicking the top lit pip turns it off
    setSkill(s, n) {
      const v = (this.draft.skills[s] || 0) === n ? n - 1 : n;
      this.$set(this.draft.skills, s, v);
    },
    async rollSkills() {
      const result = await this.roll(3, { kind: "skills" });
      if (!result) return;
      this.draft.skills = result;
      this.skillPool = this.total(result);
    },
    setInvMode(mode) {
      if (mode === this.invMode) return;
      if (this.picks.length && !confirm("Switching clears your inventory."))
        return;
      this.invMode = mode;
      this.picks = [];
    },
    bonusText(e) {
      return e.bonuses
        .map((b) => `+${b.bonus} ${b.track} ${b.kind}`)
        .join(", ");
    },
    // a second Guts item is for the server to refuse (p.54)
    canBuy(e) {
      return e.points <= this.left;
    },
    buyTitle(e) {
      if (this.budget === null) return "Not checked yet";
      return this.canBuy(e) ? "Take it" : "Not enough points";
    },
    pick(entry, cost, rolled) {
      this.picks.push({ entry, cost, rolled });
    },
    async rollList(dice) {
      const e = await this.roll(4, {
        kind: "list",
        list: this.list,
        dice,
        owned: this.picks.map((p) => p.entry.name),
      });
      if (e) this.pick(e, dice, e.points);
    },
    addBond() {
      this.draft.bonds.push({ name: "", minor: 0 });
    },
    async rollBonds() {
      const result = await this.roll(6, { kind: "bonds" });
      if (!result) return;
      this.bondPool = result;
      if (!this.draft.bonds.length) this.addBond();
    },
    async create() {
      this.saving = true;
      this.error = "";
      try {
        const c = await this.createArcCharacter(this.hero);
        this.$router.push(`/arc/characters/${c.id}`);
      } catch (e) {
        const data = e.response && e.response.data;
        const why =
          data && data.problems
            ? data.problems.join(" ")
            : JSON.stringify(data || "").slice(0, 300);
        this.error = data
          ? `Couldn't save: ${why}`
          : "Couldn't reach the server. Is the backend running?";
      } finally {
        this.saving = false;
      }
    },
  },
};
</script>

<style>
.arc-create__name {
  display: grid;
  grid-template-columns: minmax(0, 3fr) minmax(0, 1fr);
  gap: 16px;
  margin: 16px 0;
}
.arc-step {
  margin-top: 16px;
}
.arc-step header {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 4px 14px;
}
.arc-step header h3 {
  font-size: 26px;
}
.arc-step header .v-btn {
  margin: 0 0 0 auto;
}
.arc-step__n {
  font-family: var(--arc-display);
  font-size: 22px;
  color: var(--arc-teal);
}
.arc-step__mode {
  margin-left: auto;
}
.arc-step__mode button,
.arc-inv__tabs button {
  padding: 4px 10px;
  border: 1px solid var(--arc-line);
  font-family: var(--arc-label);
  font-size: 12px;
  letter-spacing: 1px;
  color: var(--arc-ink);
}
.arc-step__mode button.on,
.arc-inv__tabs button.on {
  border-color: var(--arc-gold);
  background: var(--arc-pale);
  color: var(--arc-pale-ink);
}
.arc-check {
  margin-top: 8px;
  font-family: var(--arc-label);
  font-size: 12px;
  letter-spacing: 1px;
  color: var(--arc-ember);
}
.arc-check.ok {
  color: var(--arc-teal);
}
.arc-create__rings {
  display: flex;
  flex-wrap: wrap;
  gap: 28px;
  margin-top: 10px;
}
.arc-create__ring {
  display: flex;
  flex-direction: column;
  align-items: center;
}
.arc-create__ring-name {
  margin-top: 4px;
  font-family: var(--arc-display);
  font-size: 15px;
  letter-spacing: 3px;
  text-transform: uppercase;
}
.arc-create__mods {
  display: flex;
  gap: 28px;
  flex-wrap: wrap;
  margin-top: 8px;
}
.arc-skills {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(190px, 1fr));
  gap: 12px 24px;
  margin-top: 8px;
}
.arc-skill {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 2px 0;
  text-transform: capitalize;
}
.arc-inv {
  display: grid;
  grid-template-columns: minmax(0, 3fr) minmax(0, 2fr);
  gap: 20px;
  margin-top: 10px;
}
@media (max-width: 860px) {
  .arc-inv,
  .arc-create__name,
  .arc-create__finish {
    grid-template-columns: minmax(0, 1fr) !important;
  }
}
.arc-inv__tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.arc-inv__dice {
  margin-top: 8px;
}
.arc-inv__dice .v-btn {
  margin: 0 8px 0 0;
}
.arc-inv__entries,
.arc-inv__mine ul {
  max-height: 340px;
  overflow-y: auto;
  margin-top: 8px;
  list-style: none;
}
.arc-inv__entries li,
.arc-inv__mine li {
  display: flex;
  align-items: baseline;
  gap: 8px;
  padding: 3px 0;
  border-bottom: 1px solid var(--arc-line);
}
.arc-inv__cost {
  flex: none;
  min-width: 2.2em;
  font-family: var(--arc-label);
  font-size: 12px;
  color: var(--arc-gold);
}
.arc-inv__add,
.arc-x {
  flex: none;
  width: 22px;
  height: 22px;
  border: 1px solid var(--arc-gold);
  border-radius: 50%;
  line-height: 18px;
  color: var(--arc-ink);
}
.arc-inv__add:disabled {
  opacity: 0.3;
}
.arc-x {
  margin-left: auto;
  border-color: var(--arc-ember);
}
.arc-bond-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 8px;
}
.arc-bond-row__name {
  flex: 0 1 220px;
  padding: 3px 6px;
  border-bottom: 1px solid var(--arc-line);
  color: var(--arc-ink);
  font: inherit;
}
.arc-create__finish {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 24px;
}
.arc-create__finish select {
  margin: 6px 0 12px;
}
.arc-problems {
  margin: 8px 0 12px 18px;
  color: var(--arc-ember);
}
</style>
