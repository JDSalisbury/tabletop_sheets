<template>
  <div class="arc-page arc-sheet">
    <p v-if="!c" class="caption">Loading…</p>
    <template v-else>
      <!-- header: name, pronouns, portrait -->
      <div class="arc-sheet__head">
        <div class="arc-sheet__who">
          <span class="arc-sheet__rises"
            >A hero rises to save the world, thus named:</span
          >
          <input
            class="arc-sheet__name"
            :value="c.name"
            placeholder="Nameless"
            @change="(e) => save({ name: e.target.value })"
          />
          <input
            class="arc-sheet__pronouns"
            :value="c.pronouns"
            placeholder="Pronouns"
            @change="(e) => save({ pronouns: e.target.value })"
          />
          <p v-if="c.dead" class="arc-sheet__dead">Fallen for good.</p>
        </div>
        <div class="arc-sheet__portrait">
          <img v-if="c.image" :src="c.image" alt="" />
          <PictureInput
            :value="c.image || ''"
            label="Picture URL"
            @input="(image) => save({ image })"
          />
        </div>
      </div>

      <div class="arc-sheet__grid">
        <div class="arc-sheet__main">
          <!-- Blood & Guts -->
          <section class="arc-panel">
            <h3>Blood &amp; Guts</h3>
            <div class="arc-roll"><RollResult :entry="latest.health" /></div>
            <div v-for="t in tracks" :key="t" class="arc-track">
              <b class="arc-track__name">{{ t }}</b>
              <span class="arc-track__die">2d6</span>+
              <input
                type="number"
                class="arc-num"
                title="Modifier"
                :value="c[`${t}_mod`]"
                @change="(e) => save({ [`${t}_mod`]: int(e.target.value) })"
              />
              = max
              <input
                type="number"
                class="arc-num"
                :value="c[`${t}_max`]"
                @change="(e) => save({ [`${t}_max`]: int(e.target.value) })"
              />
              <span class="arc-track__current" :class="{ low: c[t] <= 0 }">
                <input
                  type="number"
                  class="arc-num"
                  :value="c[t]"
                  @change="(e) => save({ [t]: int(e.target.value) })"
                />
                current
              </span>
            </div>
            <div class="arc-sheet__row">
              <input
                v-model.number="amount"
                type="number"
                min="1"
                class="arc-num"
                placeholder="dmg"
              />
              <v-btn
                small
                class="arc-btn--ember arc-btn"
                @click="hurt('blood')"
              >
                Blood damage
              </v-btn>
              <v-btn small class="arc-btn--ember arc-btn" @click="hurt('guts')">
                Guts damage
              </v-btn>
              <v-btn small flat class="arc-ghost" @click="heal">Heal</v-btn>
            </div>
            <div class="arc-sheet__row">
              <v-btn small flat class="arc-ghost" @click="shortRest">
                Short rest (1d6 each)
              </v-btn>
              <v-btn small flat class="arc-ghost" @click="longRestRoll">
                Long rest: reroll 2d6 + mod
              </v-btn>
              <v-btn small flat class="arc-ghost" @click="longRestHeal">
                Long rest: heal 7
              </v-btn>
            </div>
            <p class="caption">
              At 0 or less, the next hit to that track comes off your Approaches
              (p.80). Rest only somewhere safe (p.81).
            </p>
          </section>

          <!-- Approaches -->
          <section class="arc-panel">
            <h3>Approaches</h3>
            <p v-if="pendingHarm" class="arc-harm">
              Take {{ pendingHarm }} from your Approaches: use the − buttons.
              <a href="#" @click.prevent="pendingHarm = 0">Done</a>
            </p>
            <div class="arc-sheet__rings">
              <div v-for="a in approaches" :key="a" class="arc-sheet__ring">
                <div class="arc-ring">{{ signed(c.approaches[a] || 0) }}</div>
                <div class="arc-sheet__ring-name">{{ a }}</div>
                <div>
                  <v-btn small icon flat title="Harm" @click="lowerApproach(a)">
                    <v-icon>remove</v-icon>
                  </v-btn>
                  <v-btn
                    small
                    icon
                    flat
                    :disabled="(c.healthy_approaches[a] || 0) >= maxRank"
                    :title="`Raise for ${cost.approach(
                      c.healthy_approaches[a] || 0
                    )} XP`"
                    @click="raiseApproach(a)"
                  >
                    <v-icon>add</v-icon>
                  </v-btn>
                </div>
              </div>
            </div>
            <div v-if="isFallen && !c.dead" class="arc-fallen">
              <h4>Your hero falls (p.80)</h4>
              <p>
                Live: revive after an in-story hour with your Approaches back,
                and roll a lasting consequence. Or die: your allies gain XP and
                the Doomsday Clock takes a Moment.
              </p>
              <v-btn small class="arc-btn" @click="live">Live</v-btn>
              <v-btn small class="arc-btn--ember arc-btn" @click="die"
                >Die</v-btn
              >
            </div>
            <ul v-if="c.consequences.length" class="arc-sheet__cons">
              <li v-for="n in c.consequences" :key="n">
                {{ fallenText[n - 1] }}
              </li>
            </ul>
          </section>

          <!-- Skill checks -->
          <section class="arc-panel">
            <h3>Skills</h3>
            <div class="arc-roll"><RollResult :entry="latest.check" /></div>
            <div class="arc-checker">
              <label>
                Approach
                <select v-model="approach">
                  <option
                    v-for="a in approaches"
                    :key="a"
                    :value="a"
                    :selected="a === approach"
                  >
                    {{ a }} {{ signed(c.approaches[a] || 0) }}
                  </option>
                </select>
              </label>
              <label>
                Difficulty
                <select v-model.number="difficulty">
                  <option
                    v-for="[n, label] in difficulties"
                    :key="n"
                    :value="n"
                    :selected="n === difficulty"
                  >
                    {{ signed(n) }} {{ label }}
                  </option>
                </select>
              </label>
              <label title="An assisting hero's major levels of Bond (p.70)">
                Assist +
                <input
                  v-model.number="assist"
                  type="number"
                  min="0"
                  class="arc-num"
                />
              </label>
              <label>
                <input v-model="attacking" type="checkbox" /> Attack
              </label>
              <template v-if="attacking">
                <label title="The target's defense lowers your TN (p.74)">
                  Target defense
                  <input
                    v-model.number="defense"
                    type="number"
                    min="0"
                    class="arc-num"
                  />
                </label>
              </template>
            </div>
            <p class="caption">
              Click a skill to roll 1d6 under TN = skill + approach + modifiers.
              Attacks: Physique or Weaponry harm Blood, Insight or Impose harm
              Guts.
            </p>
            <div class="arc-skills">
              <div
                v-for="(list, g) in groups"
                :key="g"
                class="arc-skills__group"
              >
                <h4 :title="verbs(g)">{{ g }}</h4>
                <div v-for="s in list" :key="s" class="arc-skill">
                  <button
                    type="button"
                    class="arc-skill__roll"
                    @click="check(s)"
                  >
                    {{ s }}
                    <span class="caption">TN {{ tnFor(s) }}</span>
                  </button>
                  <span>
                    <button
                      v-for="n in 3"
                      :key="n"
                      type="button"
                      class="arc-pip"
                      :class="{ on: (c.skills[s] || 0) >= n }"
                      :title="
                        n === (c.skills[s] || 0) + 1
                          ? `Raise for ${cost.skill(c.skills[s] || 0)} XP`
                          : `${s} +${n}`
                      "
                      @click="raiseSkill(s, n)"
                    ></button>
                  </span>
                </div>
              </div>
            </div>
            <div v-if="canUpgrade(last)" class="arc-sheet__row">
              <v-btn small flat class="arc-ghost" @click="upgrade('blood')">
                Spend 3 Blood to upgrade
              </v-btn>
              <v-btn small flat class="arc-ghost" @click="upgrade('guts')">
                Spend 3 Guts to upgrade
              </v-btn>
            </div>
          </section>

          <!-- Spells & Techniques -->
          <section class="arc-panel">
            <h3>Spells &amp; Techniques</h3>
            <div class="arc-roll"><RollResult :entry="latest.powers" /></div>
            <p v-if="!c.powers.length" class="caption">
              None. They are very rare.
            </p>
            <div v-for="p in c.powers" :key="p.name" class="arc-power">
              <div class="arc-power__head">
                <b>{{ p.name }}</b>
                <span class="caption">
                  {{ p.kind }} {{ "†".repeat(info(p).complexity || 0) }}
                </span>
                <span class="arc-power__count">
                  <span
                    v-for="n in p.max"
                    :key="n"
                    class="arc-pip"
                    :class="{ on: n <= p.have }"
                  ></span>
                </span>
              </div>
              <div v-if="info(p).effect" class="arc-power__line">
                <b>Base.</b> {{ info(p).effect }}
              </div>
              <div v-if="info(p).enhanced" class="arc-power__line">
                <b>Enhanced</b>
                ({{ info(p).guts ? `${info(p).guts} Guts + ` : ""
                }}{{ powerSkill(p) }}).
                {{ info(p).enhanced }}
              </div>
              <div class="arc-power__line caption">
                <b>Ritual{{ info(p).as_player ? " (as player)" : "" }}.</b>
                {{ info(p).ritual }}
              </div>
              <div class="arc-sheet__row">
                <v-btn
                  v-if="info(p).effect"
                  small
                  class="arc-btn"
                  :disabled="!p.have || resting(p) > 0"
                  @click="castBase(p)"
                >
                  Perform
                </v-btn>
                <v-btn
                  v-if="info(p).enhanced"
                  small
                  class="arc-btn--ember arc-btn"
                  :disabled="
                    !p.have || c.guts < (info(p).guts || 0) || resting(p) > 0
                  "
                  @click="castEnhanced(p)"
                >
                  Enhanced
                </v-btn>
                <span v-if="resting(p)" class="caption">
                  Resting: ready in {{ Math.ceil(resting(p) / 60000) }} min
                </span>
                <v-btn small flat class="arc-ghost" @click="ritual(p)">
                  Ritual done
                </v-btn>
                <v-btn small flat class="arc-ghost" @click="removePower(p)">
                  Remove
                </v-btn>
              </div>
            </div>
            <div class="arc-sheet__row">
              <select v-model="learn">
                <option :value="null" :selected="learn === null">
                  Learn or gain an instance…
                </option>
                <option
                  v-for="p in ref ? ref.powers : []"
                  :key="p.id"
                  :value="p"
                  :selected="learn === p"
                >
                  {{ p.name }} ({{ p.kind }}, {{ "†".repeat(p.complexity) }})
                </option>
              </select>
              <v-btn
                small
                flat
                class="arc-ghost"
                :disabled="!learn"
                @click="addPower"
              >
                Add
              </v-btn>
            </div>
            <p class="caption">
              Enhanced versions roll {{ approach }} + Arcana or Focus and use an
              instance even on a failure (p.86). Holding concentration when hit:
              roll under 6, then 5, 4… (p.76).
              <a href="#" @click.prevent="concentrate">Roll concentration</a>
              (attack #{{ hits + 1 }})
            </p>
          </section>
        </div>

        <div class="arc-sheet__side">
          <!-- the Doomsday Clock and Omens (p.30-33) -->
          <section class="arc-panel arc-doom">
            <h3>Doomsday Clock</h3>
            <template v-if="!doom.moments">
              <p class="caption">Build it from how long you'll play (p.32).</p>
              <div class="arc-sheet__row">
                <label>
                  Sessions
                  <input
                    v-model.number="plan.sessions"
                    type="number"
                    min="1"
                    class="arc-num"
                  />
                </label>
                <label>
                  Hours each
                  <input
                    v-model.number="plan.hours"
                    type="number"
                    min="1"
                    class="arc-num"
                  />
                </label>
                <v-btn small class="arc-btn" @click="buildClock">Build</v-btn>
              </div>
            </template>
            <template v-else>
              <div class="arc-doom__moments">
                <button
                  v-for="n in doom.moments"
                  :key="n"
                  type="button"
                  class="arc-pip"
                  :class="{ on: n <= doom.used }"
                  :title="`Moment ${n}`"
                  :aria-label="`Moment ${n}`"
                  @click="saveDoom({ used: n === doom.used ? n - 1 : n })"
                ></button>
              </div>
              <p v-if="doom.used >= doom.moments" class="arc-doom__end">
                The Doom arrives.
              </p>
              <p v-else class="caption">
                {{ doom.moments - doom.used }} of {{ doom.moments }} moments
                left. It advances every {{ doom.every }}.
              </p>
              <div class="arc-roll"><RollResult :entry="latest.doom" /></div>
              <div class="arc-sheet__row">
                <v-btn
                  small
                  class="arc-btn--ember arc-btn"
                  :disabled="doom.used >= doom.moments"
                  @click="advance"
                >
                  Advance
                </v-btn>
                <label class="caption" title="At most one extra moment (p.33)">
                  <input
                    type="checkbox"
                    :checked="doom.softer"
                    @change="(e) => saveDoom({ softer: e.target.checked })"
                  />
                  Softer risks
                </label>
                <v-btn small flat class="arc-ghost" @click="newClock">
                  New clock
                </v-btn>
              </div>
            </template>
            <h4>Omens</h4>
            <div
              v-for="(o, i) in doom.omens"
              :key="i"
              class="arc-doom__omen"
              :class="{ resolved: o.resolved }"
            >
              <input
                type="checkbox"
                :checked="o.resolved"
                title="Resolved"
                :aria-label="`Omen ${i + 1} resolved`"
                @change="(e) => setOmen(i, { resolved: e.target.checked })"
              />
              <input
                class="arc-doom__text"
                :value="o.text"
                placeholder="An Omen…"
                @change="(e) => setOmen(i, { text: e.target.value })"
              />
              <button
                type="button"
                title="Remove this Omen"
                :aria-label="`Remove Omen ${i + 1}`"
                @click="removeOmen(i)"
              >
                <v-icon small>close</v-icon>
              </button>
            </div>
            <a href="#" @click.prevent="addOmen">Add an Omen</a>
            <p class="caption">
              Each advance uses a moment, then rolls a d6 per open Omen: every 5
              or 6 uses one more (p.33).
            </p>
          </section>

          <!-- Inventory -->
          <section class="arc-panel">
            <h3>Inventory</h3>
            <p class="caption">
              Best bonuses: Blood {{ signed(bonus("blood", "damage")) }} dmg /
              {{ signed(bonus("blood", "defense")) }} def · Guts
              {{ signed(bonus("guts", "damage")) }} dmg /
              {{ signed(bonus("guts", "defense")) }} def
            </p>
            <ul class="arc-sheet__items">
              <li v-for="(item, i) in c.inventory" :key="i">
                <span>
                  {{ item.name }}
                  <span
                    v-for="(b, j) in item.bonuses || []"
                    :key="j"
                    class="caption"
                  >
                    +{{ b.bonus }} {{ b.track }} {{ b.kind }}
                  </span>
                </span>
                <button type="button" class="arc-x" @click="removeItem(i)">
                  ×
                </button>
              </li>
            </ul>
            <div class="arc-sheet__row">
              <input
                v-model="newItem"
                class="arc-sheet__text"
                placeholder="New item"
              />
              <v-btn
                small
                flat
                class="arc-ghost"
                :disabled="!newItem"
                @click="addItem"
              >
                Add
              </v-btn>
            </div>
          </section>

          <!-- Bonds -->
          <section class="arc-panel">
            <h3>Bonds</h3>
            <div class="arc-roll"><RollResult :entry="latest.bonds" /></div>
            <div v-for="(b, i) in c.bonds" :key="i" class="arc-sheet__bond">
              <div class="arc-sheet__row">
                <input
                  class="arc-sheet__text"
                  :value="b.name"
                  placeholder="Another hero"
                  @change="(e) => setBond(i, { name: e.target.value })"
                />
                <BondBoxes
                  :value="b.minor"
                  @input="(minor) => setBond(i, { minor })"
                />
                <button type="button" class="arc-x" @click="removeBond(i)">
                  ×
                </button>
              </div>
              <div class="arc-sheet__gains">
                <button
                  v-for="[label, n, box] in gains"
                  :key="label"
                  type="button"
                  :title="label"
                  @click="gain(i, n, box)"
                >
                  +{{ n }}
                </button>
                <button
                  type="button"
                  title="Sacrifice a minor level for a reroll (p.70)"
                  :disabled="!b.minor"
                  @click="sacrifice(i)"
                >
                  Sacrifice
                </button>
                <span class="caption">{{ major(b.minor) }} major</span>
              </div>
            </div>
            <v-btn small flat class="arc-ghost" @click="addBond">
              <v-icon left small>add</v-icon>Bond
            </v-btn>
          </section>

          <!-- XP -->
          <section class="arc-panel">
            <h3>XP</h3>
            <div class="arc-sheet__row">
              <label>
                Total
                <input
                  type="number"
                  class="arc-num"
                  :value="c.xp_total"
                  @change="(e) => save({ xp_total: int(e.target.value) })"
                />
              </label>
              <label>
                Unspent
                <input
                  type="number"
                  class="arc-num"
                  :value="c.xp_unspent"
                  @change="(e) => save({ xp_unspent: int(e.target.value) })"
                />
              </label>
              <v-btn small flat class="arc-ghost" @click="award(3)">+3</v-btn>
              <v-btn small flat class="arc-ghost" @click="award(12)">+12</v-btn>
            </div>
            <p class="caption">
              {{ xpAwards }} Spend with the + buttons on Approaches and skill
              pips: Approach 3× its new value, skill 2×.
            </p>
            <div v-for="t in tracks" :key="t" class="arc-sheet__row">
              <v-btn small flat class="arc-ghost" @click="raiseMod(t)">
                {{ t }} modifier +1 ({{ cost.mod(c[`${t}_mod`]) }} XP)
              </v-btn>
            </div>
          </section>

          <!-- Questions -->
          <section class="arc-panel">
            <h3>Who they are</h3>
            <v-textarea
              v-for="[k, q] in questions"
              :key="k"
              :value="c.answers[k] || ''"
              :label="q"
              rows="1"
              auto-grow
              @change="(v) => save({ answers: { ...c.answers, [k]: v } })"
            ></v-textarea>
            <v-textarea
              :value="c.notes || ''"
              label="Notes"
              rows="2"
              auto-grow
              @change="(notes) => save({ notes })"
            ></v-textarea>
          </section>

          <section class="arc-panel">
            <h3>Rolls</h3>
            <div v-if="!log.length" class="caption">Nothing rolled yet.</div>
            <div v-for="e in log" :key="e.id" class="arc-log" :class="e.kind">
              {{ e.text }}
            </div>
          </section>

          <section class="arc-panel">
            <PortraitPrompt :prompt="prompt" />
            <p class="caption">
              Initiative (p.77): {{ initiative.join(" → ") }}.
            </p>
          </section>
        </div>
      </div>
    </template>
  </div>
</template>

<script>
import { mapActions, mapGetters } from "vuex";
import * as arc from "../../config/arc.js";
import BondBoxes from "./BondBoxes.vue";
import PictureInput from "../../components/charactersheets/components/PictureInput";
import PortraitPrompt from "../../components/charactersheets/components/PortraitPrompt";
import RollResult from "../../components/RollResult";

const ATTACK = {
  physique: "blood",
  weaponry: "blood",
  insight: "guts",
  impose: "guts",
};

export default {
  name: "ArcSheet",
  components: { BondBoxes, PictureInput, PortraitPrompt, RollResult },
  data() {
    return {
      ref: null,
      approach: "creative",
      difficulty: 0,
      assist: 0,
      attacking: false,
      defense: 0,
      amount: null,
      pendingHarm: 0,
      hits: 0, // attacks taken while holding a Spell or Technique
      last: null, // the last skill check, for upgrading
      learn: null,
      now: Date.now(), // ticks so resting Spells & Techniques count down
      plan: { sessions: 1, hours: 3 },
      newItem: "",
      // the rolls survive a reload (this browser only)
      log: JSON.parse(
        localStorage.getItem(`arc-log-${this.$route.params.id}`) || "[]"
      ),
      tracks: ["blood", "guts"],
      approaches: arc.APPROACHES,
      groups: arc.SKILL_GROUPS,
      difficulties: arc.DIFFICULTY,
      questions: arc.QUESTIONS,
      gains: arc.BOND_GAINS,
      fallenText: arc.FALLEN,
      initiative: arc.INITIATIVE,
      xpAwards: arc.XP_AWARDS,
      maxRank: arc.MAX_RANK,
      cost: {
        approach: arc.approachCost,
        skill: arc.skillCost,
        mod: arc.modCost,
      },
    };
  },
  computed: {
    ...mapGetters(["arcCharacter"]),
    // the saved hero with every list and map filled in
    c() {
      const c = this.arcCharacter;
      if (!c) return null;
      return {
        ...c,
        approaches: c.approaches || {},
        skills: c.skills || {},
        inventory: c.inventory || [],
        powers: c.powers || [],
        bonds: c.bonds || [],
        answers: c.answers || {},
        consequences: c.consequences || [],
      };
    },
    doom() {
      return { ...arc.blankDoom(), ...(this.c.doom || {}) };
    },
    isFallen() {
      return arc.fallen(this.c.approaches);
    },
    latest() {
      const out = {};
      for (const e of this.log)
        if (e.section && !out[e.section]) out[e.section] = e;
      return out;
    },
    prompt() {
      return arc.portraitPrompt(this.c);
    },
  },
  watch: {
    log(log) {
      localStorage.setItem(
        `arc-log-${this.$route.params.id}`,
        JSON.stringify(log)
      );
    },
  },
  async created() {
    const [ref] = await Promise.all([
      this.fetchArcRef(),
      this.fetchArcCharacter(this.$route.params.id),
    ]);
    this.ref = ref;
  },
  mounted() {
    this.timer = setInterval(() => (this.now = Date.now()), 15000);
  },
  beforeDestroy() {
    clearInterval(this.timer);
  },
  methods: {
    ...mapActions(["fetchArcRef", "fetchArcCharacter", "saveArcCharacter"]),
    signed: arc.signed,
    major: arc.majorLevels,
    int: (v) => Number(v) || 0,
    async save(patch) {
      const ok = await this.saveArcCharacter(patch);
      if (!ok) this.note("", "Couldn't save that change.", "fail");
    },
    // every roll goes in the log, and shows in its own section too
    note(section, text, kind = "") {
      this.log.unshift({ id: Date.now() + Math.random(), section, text, kind });
      this.log.splice(30);
    },
    verbs(g) {
      return arc.APPROACHES.map(
        (a, i) => `${a}: ${arc.APPROACH_VERBS[g][i]}`
      ).join("\n");
    },
    tnFor(skill) {
      const t = arc.tn({
        skill: this.c.skills[skill] || 0,
        approach: this.c.approaches[this.approach] || 0,
        difficulty: this.difficulty,
        assist: this.assist || 0,
      });
      return this.attacking ? arc.attackTn(t, this.defense || 0) : t;
    },
    canUpgrade: arc.canUpgrade,
    bonus(track, kind) {
      return arc.bestBonus(this.c.inventory, track, kind);
    },

    // ---- skill checks and attacks (p.68-75)
    check(skill) {
      const target = this.tnFor(skill);
      const r = arc.skillCheck(target, (this.c.skills[skill] || 0) > 0);
      const dice = r.second ? `${r.roll}, then ${r.second}` : r.roll;
      let text = `${this.approach} ${skill}: rolled ${dice} vs TN ${target}. ${
        arc.RESULT_TEXT[r.result]
      }.`;
      const track = ATTACK[skill];
      let hit = null;
      if (this.attacking) {
        const dmg = arc.attackDamage(
          target,
          track ? this.bonus(track, "damage") : 0
        );
        hit = `for ${dmg}${track ? ` ${track}` : ""} damage.`;
      }
      // kept on the check so an upgrade can show it (p.72)
      this.last = { ...r, hit };
      text += this.hitText(r.result);
      this.note("check", text, r.result);
    },
    // a tie may be taken as success with a Consequence: still a hit (p.71, p.74)
    hitText(result) {
      const hit = this.last && this.last.hit;
      if (!hit || !["tie", "success", "flawless"].includes(result)) return "";
      return result === "tie"
        ? ` If you take the success: hit ${hit}`
        : ` Hit ${hit}`;
    },
    upgrade(track) {
      if (this.c[track] < arc.UPGRADE_COST) {
        this.note("check", `Not enough ${track} to upgrade.`, "fail");
        return;
      }
      const result = arc.upgrade(this.last.result);
      this.save({ [track]: this.c[track] - arc.UPGRADE_COST });
      this.last = { ...this.last, result, upgraded: true };
      this.note(
        "check",
        `Spent ${arc.UPGRADE_COST} ${track}: now ${
          arc.RESULT_TEXT[result]
        }.${this.hitText(result)}`,
        result
      );
    },

    // ---- harm and healing (p.80-81)
    hurt(track) {
      const n = this.amount || 0;
      if (n <= 0) return;
      const { value, toApproaches } = arc.takeDamage(this.c[track], n);
      if (toApproaches) {
        this.pendingHarm += toApproaches;
        this.note(
          "health",
          `${n} ${track} damage goes to your Approaches.`,
          "harm"
        );
      } else {
        this.save({ [track]: value });
        this.note(
          "health",
          `Took ${n} ${track} damage (now ${value}).`,
          "harm"
        );
      }
      this.amount = null;
    },
    heal() {
      const n = this.amount || 0;
      if (n <= 0) return;
      this.save({
        blood: Math.min(this.c.blood_max, this.c.blood + n),
        guts: Math.min(this.c.guts_max, this.c.guts + n),
      });
      this.note("health", `Healed ${n} Blood and ${n} Guts.`, "success");
      this.amount = null;
    },
    shortRest() {
      const r = arc.shortRest(this.c);
      this.save({ blood: r.blood, guts: r.guts });
      this.note(
        "health",
        `Short rest: +${r.rolled[0]} Blood, +${r.rolled[1]} Guts.`,
        "success"
      );
    },
    longRestRoll() {
      const r = arc.rollHealth(this.c);
      this.save(r);
      this.note(
        "health",
        `Long rest: today's Blood ${r.blood}, Guts ${r.guts}.`,
        "success"
      );
    },
    longRestHeal() {
      const b = prompt(
        `Long rest: split ${arc.LONG_REST_HEAL} points. How many to Blood?`,
        String(Math.ceil(arc.LONG_REST_HEAL / 2))
      );
      if (b === null) return;
      const blood = Math.max(0, Math.min(arc.LONG_REST_HEAL, Number(b) || 0));
      const guts = arc.LONG_REST_HEAL - blood;
      this.save({
        blood: Math.min(this.c.blood_max, this.c.blood + blood),
        guts: Math.min(this.c.guts_max, this.c.guts + guts),
      });
      this.note(
        "health",
        `Long rest: +${blood} Blood, +${guts} Guts.`,
        "success"
      );
    },
    lowerApproach(a) {
      const v = this.c.approaches[a] || 0;
      if (v <= 0) return;
      this.save({ approaches: { ...this.c.approaches, [a]: v - 1 } });
      if (this.pendingHarm) this.pendingHarm--;
    },
    live() {
      const n = arc.rollConsequence(this.c.consequences);
      const consequences = [...this.c.consequences, n].sort();
      const dead = consequences.length >= arc.FALLEN.length;
      this.save({
        approaches: { ...this.c.healthy_approaches },
        consequences,
        dead,
      });
      this.note(
        "health",
        dead
          ? "The sixth consequence: your hero dies."
          : `Revived. Rolled ${n}: ${arc.FALLEN[n - 1]}.`,
        dead ? "fail" : "harm"
      );
    },
    die() {
      if (
        confirm(
          "Your hero dies. Each ally gains XP equal to 3× their minor bond levels with you."
        )
      )
        this.save({ dead: true });
    },

    // ---- XP (p.81)
    spend(cost) {
      if (this.c.xp_unspent < cost) {
        this.note(
          "",
          `Needs ${cost} XP; you have ${this.c.xp_unspent}.`,
          "fail"
        );
        return false;
      }
      return true;
    },
    raiseApproach(a) {
      // cost and cap use the healthy score, not a damaged one (p.80-81)
      const h = this.c.healthy_approaches;
      const v = h[a] || 0;
      const cost = arc.approachCost(v);
      if (v >= arc.MAX_RANK || !this.spend(cost)) return;
      this.save({
        approaches: {
          ...this.c.approaches,
          [a]: (this.c.approaches[a] || 0) + 1,
        },
        healthy_approaches: { ...h, [a]: v + 1 },
        xp_unspent: this.c.xp_unspent - cost,
      });
    },
    raiseSkill(s, n) {
      const v = this.c.skills[s] || 0;
      if (n !== v + 1) return; // only the next pip, bought with XP
      const cost = arc.skillCost(v);
      if (!this.spend(cost) || !confirm(`Raise ${s} to +${n} for ${cost} XP?`))
        return;
      this.save({
        skills: { ...this.c.skills, [s]: n },
        xp_unspent: this.c.xp_unspent - cost,
      });
    },
    raiseMod(t) {
      const key = `${t}_mod`;
      const cost = arc.modCost(this.c[key]);
      if (!this.spend(cost)) return;
      this.save({
        [key]: this.c[key] + 1,
        xp_unspent: this.c.xp_unspent - cost,
      });
    },
    award(n) {
      this.save({
        xp_total: this.c.xp_total + n,
        xp_unspent: this.c.xp_unspent + n,
      });
    },

    // ---- the Doomsday Clock and Omens (p.30-33)
    saveDoom(patch) {
      this.save({ doom: { ...this.doom, ...patch } });
    },
    buildClock() {
      const { sessions, hours } = this.plan;
      this.saveDoom({
        ...arc.buildClock(Math.max(1, sessions), Math.max(1, hours)),
        used: 0,
      });
    },
    advance() {
      const r = arc.advanceClock(this.doom);
      this.saveDoom({ used: r.used });
      const dice = r.dice.length ? ` Omen dice: ${r.dice.join(" ")}.` : "";
      const more = r.extra ? ` ${r.extra} more consumed.` : "";
      this.note(
        "doom",
        `The clock advances.${dice}${more} ${
          r.doomed
            ? "Every moment is gone: the Doom arrives."
            : `${this.doom.moments - r.used} moments left.`
        }`,
        r.doomed ? "fail" : r.extra ? "harm" : ""
      );
    },
    newClock() {
      if (confirm("Start a new Doomsday Clock and Omens?"))
        this.save({ doom: arc.blankDoom() });
    },
    setOmen(i, patch) {
      this.saveDoom({
        omens: this.doom.omens.map((o, j) =>
          j === i ? { ...o, ...patch } : o
        ),
      });
    },
    addOmen() {
      this.saveDoom({
        omens: [...this.doom.omens, { text: "", resolved: false }],
      });
    },
    removeOmen(i) {
      this.saveDoom({ omens: this.doom.omens.filter((_, j) => j !== i) });
    },

    // ---- Spells & Techniques (p.86-87)
    resting(p) {
      return arc.restingMs(p, this.now);
    },
    info(p) {
      return (this.ref && this.ref.powers.find((r) => r.name === p.name)) || {};
    },
    powerSkill(p) {
      return p.kind === "spell" ? "Arcana" : "Focus";
    },
    setPowers(fn) {
      this.save({ powers: this.c.powers.map((p) => fn(p) || p) });
    },
    castBase(p) {
      this.setPowers((q) => q.name === p.name && { ...q, have: q.have - 1 });
      this.hits = 0;
      this.note("powers", `${p.name}: performed.`, "success");
    },
    castEnhanced(p) {
      const skill = this.powerSkill(p).toLowerCase();
      const guts = this.info(p).guts || 0;
      const target = arc.tn({
        skill: this.c.skills[skill] || 0,
        approach: this.c.approaches[this.approach] || 0,
        difficulty: this.difficulty,
      });
      const r = arc.skillCheck(target, (this.c.skills[skill] || 0) > 0);
      this.now = Date.now();
      const rest_until = this.now + arc.ENHANCED_REST_MS; // p.86
      this.save({
        guts: this.c.guts - guts,
        powers: this.c.powers.map((q) =>
          q.name === p.name
            ? { ...q, have: q.have - 1, rest_until: rest_until }
            : q
        ),
      });
      this.hits = 0;
      const ok = r.result !== "fail";
      this.note(
        "powers",
        `${p.name} enhanced: spent ${guts} Guts, rolled ${
          r.roll
        } vs TN ${target}. ${
          ok ? arc.RESULT_TEXT[r.result] : "It fizzles; the instance is used"
        }. Not again for 15 real-time minutes.`,
        r.result
      );
    },
    ritual(p) {
      this.setPowers((q) => q.name === p.name && { ...q, have: q.max });
      this.note(
        "powers",
        `${p.name}: ritual done, all ${p.max} restored.`,
        "success"
      );
    },
    removePower(p) {
      if (confirm(`Remove ${p.name}?`))
        this.save({ powers: this.c.powers.filter((q) => q.name !== p.name) });
    },
    addPower() {
      this.save({ powers: arc.addPower(this.c.powers, this.learn) });
      this.learn = null;
    },
    concentrate() {
      this.hits++;
      const target = arc.concentrationTn(this.hits);
      const roll = arc.d6();
      const ok = roll < target;
      this.note(
        "powers",
        `Concentration (attack #${
          this.hits
        }): rolled ${roll} vs TN ${target}. ${
          ok ? "Held." : "Lost; no instance used."
        }`,
        ok ? "success" : "fail"
      );
    },

    // ---- inventory and bonds
    addItem() {
      this.save({
        inventory: [...this.c.inventory, { name: this.newItem, bonuses: [] }],
      });
      this.newItem = "";
    },
    removeItem(i) {
      this.save({ inventory: this.c.inventory.filter((_, j) => j !== i) });
    },
    setBond(i, patch) {
      this.save({
        bonds: this.c.bonds.map((b, j) => (j === i ? { ...b, ...patch } : b)),
      });
    },
    addBond() {
      this.save({ bonds: [...this.c.bonds, { name: "", minor: 0 }] });
    },
    removeBond(i) {
      this.save({ bonds: this.c.bonds.filter((_, j) => j !== i) });
    },
    gain(i, levels, box) {
      const b = this.c.bonds[i];
      this.setBond(i, { minor: arc.gainBond(b.minor, levels, box) });
    },
    sacrifice(i) {
      const b = this.c.bonds[i];
      this.setBond(i, { minor: b.minor - 1 });
      this.note(
        "bonds",
        `Sacrificed a bond level with ${b.name || "an ally"}: reroll.`
      );
    },
  },
};
</script>

<style>
.arc-sheet__head {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 260px;
  gap: 24px;
  align-items: end;
  margin-bottom: 18px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--arc-gold);
}
.arc-sheet__rises {
  font-family: var(--arc-display);
  font-size: 15px;
  letter-spacing: 2px;
  text-transform: uppercase;
  color: var(--arc-gold);
}
.arc-sheet__name {
  display: block;
  width: 100%;
  font-family: var(--arc-display);
  font-size: 52px;
  line-height: 1.1;
  color: var(--arc-ink);
}
.arc-sheet__pronouns {
  font-family: var(--arc-label);
  letter-spacing: 2px;
  color: var(--arc-ink);
}
.arc-sheet__dead {
  margin-top: 6px;
  color: var(--arc-ember);
  font-style: italic;
}
.arc-sheet__portrait img {
  display: block;
  width: 140px;
  height: 140px;
  margin: 0 auto 6px;
  object-fit: cover;
  border-radius: 50%;
  border: 2px solid var(--arc-gold);
}
/* the round portrait above already shows it */
.arc-sheet__portrait .picture-input__uploaded img {
  display: none;
}
.arc-sheet__grid {
  display: grid;
  grid-template-columns: minmax(0, 3fr) minmax(0, 2fr);
  gap: 16px;
}
@media (max-width: 900px) {
  .arc-sheet__grid,
  .arc-sheet__head {
    grid-template-columns: minmax(0, 1fr);
  }
}
.arc-sheet__main,
.arc-sheet__side {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.arc-sheet h3 {
  margin-bottom: 6px;
  font-size: 24px;
}
.arc-sheet__row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
}
.arc-sheet__row .v-btn {
  margin: 0;
}
.arc-track {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
}
.arc-track__name {
  width: 3.5em;
  font-family: var(--arc-display);
  font-size: 20px;
  font-weight: 400;
  text-transform: capitalize;
}
.arc-track__die {
  padding: 1px 8px;
  border-radius: 10px;
  background: var(--arc-line);
  font-family: var(--arc-display);
}
.arc-track__current {
  margin-left: auto;
  font-family: var(--arc-label);
  font-size: 12px;
  letter-spacing: 1px;
  text-transform: uppercase;
}
.arc-track__current input {
  font-size: 22px;
  border-color: var(--arc-gold);
}
.arc-track__current.low input {
  border-color: var(--arc-ember);
  color: var(--arc-ember);
}
.arc-sheet__rings {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-around;
  gap: 16px;
}
.arc-sheet__ring {
  display: flex;
  flex-direction: column;
  align-items: center;
}
.arc-sheet__ring-name {
  margin-top: 4px;
  font-family: var(--arc-display);
  letter-spacing: 3px;
  text-transform: uppercase;
}
.arc-harm,
.arc-fallen {
  margin-bottom: 8px;
  padding: 8px 10px;
  border-left: 3px solid var(--arc-ember);
}
.arc-fallen .v-btn {
  margin: 6px 8px 0 0;
}
.arc-sheet__cons {
  margin: 8px 0 0 18px;
  font-style: italic;
}
.arc-checker {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 16px;
  align-items: center;
  font-family: var(--arc-label);
  font-size: 12px;
  letter-spacing: 1px;
}
.arc-checker select {
  text-transform: capitalize;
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
.arc-skill__roll {
  color: var(--arc-ink);
  font: inherit;
  text-align: left;
  text-transform: capitalize;
}
.arc-skill__roll:hover {
  color: var(--arc-teal);
  text-decoration: underline;
}
.arc-doom h4 {
  margin-top: 14px;
}
.arc-doom__moments {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin: 6px 0;
}
.arc-doom__end {
  font-family: var(--arc-display);
  font-size: 24px;
  color: var(--arc-ember);
}
.arc-doom__omen {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 4px 0;
}
.arc-doom__omen.resolved .arc-doom__text {
  text-decoration: line-through;
  opacity: 0.6;
}
.arc-doom__text {
  flex: 1;
  min-width: 0;
  padding: 2px 4px;
  border-bottom: 1px solid var(--arc-line);
  color: var(--arc-ink);
  font: inherit;
}
.arc-doom__omen .v-icon {
  color: var(--arc-ink) !important;
}
.arc-power {
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--arc-line);
}
.arc-power__head {
  display: flex;
  align-items: baseline;
  gap: 8px;
}
.arc-power__head b {
  font-family: var(--arc-display);
  font-size: 19px;
  font-weight: 400;
}
.arc-power__count {
  margin-left: auto;
}
.arc-power__count .arc-pip {
  cursor: default;
}
.arc-power__line {
  margin-top: 2px;
  font-size: 15px;
}
.arc-sheet__items {
  list-style: none;
}
.arc-sheet__items li {
  display: flex;
  align-items: baseline;
  gap: 8px;
  padding: 4px 0;
  border-bottom: 1px solid var(--arc-line);
}
.arc-sheet__text {
  flex: 1 1 140px;
  min-width: 0;
  padding: 3px 6px;
  border-bottom: 1px solid var(--arc-line);
  color: var(--arc-ink);
  font: inherit;
}
.arc-sheet__bond {
  margin-bottom: 8px;
}
.arc-sheet__gains {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 4px;
}
.arc-sheet__gains button {
  padding: 1px 8px;
  border: 1px solid var(--arc-line);
  font-family: var(--arc-label);
  font-size: 11px;
  color: var(--arc-ink);
}
.arc-sheet__gains button:disabled {
  opacity: 0.4;
}
.arc-log {
  padding: 3px 0 3px 8px;
  border-left: 3px solid var(--arc-line);
  font-size: 14px;
}
.arc-log.success,
.arc-log.flawless {
  border-left-color: var(--arc-teal);
}
.arc-log.fail,
.arc-log.harm {
  border-left-color: var(--arc-ember);
}
.arc-log.tie {
  border-left-color: var(--arc-gold);
}
</style>
