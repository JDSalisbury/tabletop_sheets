<template>
  <div class="encounter-launch">
    <v-btn block large color="red darken-2" dark @click="openEncounter">
      <v-icon left>flash_on</v-icon>
      {{
        state.active
          ? `Resume encounter · round ${state.round}`
          : "Start encounter"
      }}
    </v-btn>
    <RollResult :entry="saveError || ended" />

    <v-dialog
      v-model="dialog"
      :fullscreen="$vuetify.breakpoint.smAndDown"
      max-width="1150"
      scrollable
    >
      <v-card class="encounter">
        <v-toolbar dark dense color="red darken-3" class="encounter-bar">
          <v-btn
            icon
            title="Close (the encounter keeps going)"
            @click="dialog = false"
          >
            <v-icon>close</v-icon>
          </v-btn>
          <v-toolbar-title>
            {{ char.name }} · Round {{ state.round }}
          </v-toolbar-title>
          <v-spacer></v-spacer>
          <v-btn flat :disabled="busy()" @click="openEnd">End encounter</v-btn>
        </v-toolbar>
        <RollResult :entry="saveError" />

        <v-card-text class="encounter-body">
          <div class="encounter-grid">
            <div class="encounter-side">
              <!-- Initiative (p.17) -->
              <section class="panel initiative">
                <div>
                  <div class="caption">Initiative</div>
                  <div class="big">{{ state.initiative.total }}</div>
                  <div class="caption">
                    d20 {{ state.initiative.roll }} +
                    {{ state.initiative.mod }}
                  </div>
                </div>
                <v-btn small flat @click="rollInitiative">
                  <v-icon left small>casino</v-icon>Reroll
                </v-btn>
              </section>

              <!-- Turn and actions (p.18), surprise (p.83) -->
              <section
                class="panel turn"
                :class="{ active: state.myTurn }"
                @click.capture="mark('turn')"
              >
                <RollResult
                  v-for="e in resultsFor('turn')"
                  :key="e.id"
                  :entry="e"
                />
                <template v-if="state.myTurn">
                  <h4>
                    {{ state.surpriseRound ? "Surprise round" : "Your turn" }}
                  </h4>
                  <div class="pips">
                    <span
                      v-for="slot in ['standard', 'move', 'minor']"
                      :key="slot"
                      class="pip"
                      :class="{ spent: state.spent[slot] || effects.noActions }"
                      >{{ slot }}</span
                    >
                  </div>
                  <p v-if="effects.noActions" class="caption warn">
                    You can't take actions ({{ blockers }}).
                  </p>
                  <p v-else-if="effects.dazed" class="caption warn">
                    Dazed: only one action this turn (p.85).
                  </p>
                  <p class="caption">
                    End of turn: saving throws are rolled for "save ends"
                    effects{{
                      hpState === "dying" ? " and your death save" : ""
                    }}.
                  </p>
                  <v-btn
                    block
                    color="red darken-2"
                    dark
                    :disabled="busy()"
                    @click="endTurn"
                  >
                    End turn
                  </v-btn>
                </template>
                <template v-else>
                  <h4>Waiting for your turn</h4>
                  <div class="pips">
                    <span
                      class="pip"
                      :class="{
                        spent:
                          state.immediateUsed ||
                          effects.dazed ||
                          effects.noActions,
                      }"
                      >immediate</span
                    >
                    <span
                      class="pip"
                      :class="{
                        spent:
                          state.opportunityUsed ||
                          effects.dazed ||
                          effects.noActions,
                      }"
                      >opportunity</span
                    >
                  </div>
                  <v-btn
                    v-if="state.opportunityUsed"
                    small
                    flat
                    title="You get one opportunity action on each enemy's turn (p.17)"
                    @click="state.opportunityUsed = false"
                  >
                    Next enemy turn
                  </v-btn>
                  <p class="caption">
                    Start of turn: ongoing damage is applied automatically.
                  </p>
                  <v-btn
                    block
                    color="light-blue darken-3"
                    :dark="!busy()"
                    :disabled="busy()"
                    @click="startTurn"
                  >
                    Start my turn
                  </v-btn>
                  <div v-if="!state.turnsTaken" class="surprise">
                    <v-btn
                      small
                      flat
                      @click="surpriseRound"
                      title="Your side noticed them first: one standard action before initiative (p.83)"
                    >
                      We have surprise
                    </v-btn>
                    <v-btn
                      small
                      flat
                      @click="addCondition('surprised', 'startMine')"
                      title="You can't act until your first turn and grant combat advantage (p.83)"
                    >
                      I'm surprised
                    </v-btn>
                  </div>
                </template>
              </section>

              <!-- Hit points (p.23-24) -->
              <section
                class="panel hp"
                :class="hpState"
                @click.capture="mark('hp')"
              >
                <RollResult
                  v-for="e in resultsFor('hp')"
                  :key="e.id"
                  :entry="e"
                />
                <div class="hp-line">
                  <div>
                    <div class="caption">Hit points</div>
                    <span class="big">{{ char.hp }}</span>
                    <span> / {{ max }}</span>
                    <span v-if="Number(char.temp) > 0" class="temp">
                      +{{ char.temp }} temp</span
                    >
                  </div>
                  <span v-if="hpState !== 'ok'" class="hp-flag">{{
                    hpState
                  }}</span>
                </div>
                <v-progress-linear
                  :value="(Math.max(0, char.hp) / max) * 100"
                  :color="hpState === 'ok' ? 'green' : 'red'"
                  height="8"
                ></v-progress-linear>
                <div class="hp-controls">
                  <input
                    v-model.number="amount"
                    type="number"
                    min="0"
                    placeholder="0"
                  />
                  <select
                    v-model="damageType"
                    title="Damage type, for resistances (p.25)"
                  >
                    <option value="">untyped</option>
                    <option v-for="t in damageTypes" :key="t" :value="t">
                      {{ t }}
                    </option>
                  </select>
                  <select
                    v-if="needsAttackKind"
                    v-model="attackKind"
                    title="Your traits treat these attack types differently"
                  >
                    <option value="">attack type…</option>
                    <option
                      v-for="k in ['melee', 'ranged', 'close', 'area']"
                      :key="k"
                      :value="k"
                    >
                      {{ k }}
                    </option>
                  </select>
                </div>
                <div class="hp-controls">
                  <v-btn
                    small
                    color="red darken-2"
                    :dark="!!amount && !busy()"
                    :disabled="!amount || busy()"
                    @click="damage"
                  >
                    Damage
                  </v-btn>
                  <v-btn
                    small
                    color="green darken-2"
                    :dark="!!amount && !busy()"
                    :disabled="!amount || busy()"
                    @click="healBy"
                  >
                    Heal
                  </v-btn>
                  <v-btn
                    small
                    flat
                    :disabled="!amount || busy()"
                    @click="setTemp"
                    >Temp</v-btn
                  >
                </div>
                <div
                  v-if="hpState === 'dying' || char.death_fails"
                  class="death"
                >
                  <span>Death saves failed:</span>
                  <span
                    v-for="n in 3"
                    :key="n"
                    class="death-pip"
                    :class="{ failed: char.death_fails >= n }"
                  ></span>
                </div>
                <div class="caption">
                  Bloodied at {{ bloodiedAt }} · Second wind
                  {{ state.secondWindUsed ? "used" : "available" }}
                </div>
              </section>

              <!-- Defenses (+2 from second wind, conditions) -->
              <section class="panel defenses">
                <div
                  v-for="(value, name) in defenseScores"
                  :key="name"
                  class="defense"
                >
                  <div class="big">{{ value }}</div>
                  <div class="caption">{{ name }}</div>
                </div>
                <div class="defense">
                  <div class="big">{{ speed }}</div>
                  <div class="caption">Speed</div>
                </div>
                <div v-if="state.secondWindActive" class="caption full good">
                  +2 to all defenses from second wind until your next turn
                </div>
                <div v-if="effects.grantsCA" class="caption full warn">
                  You grant combat advantage (+2 to attacks against you)
                </div>
                <div v-if="effects.modifier" class="caption full warn">
                  {{ effects.modifier }} to your attack rolls
                  {{ state.running ? "(running)" : "" }}
                </div>
                <div v-if="effects.halfDamage" class="caption full warn">
                  Weakened: your attacks deal half damage
                </div>
              </section>

              <!-- Situations origin traits care about -->
              <section
                v-if="
                  rules.situations.length ||
                  rules.notes.length ||
                  needsChosenResist
                "
                class="panel situations"
              >
                <h4>Your traits</h4>
                <label
                  v-for="sit in rules.situations"
                  :key="sit"
                  class="situation"
                >
                  <input
                    v-model="state.situations"
                    type="checkbox"
                    :value="sit"
                  />
                  {{ situationNames[sit] }}
                </label>
                <div v-if="needsChosenResist" class="add-condition">
                  <span class="caption">Resist 10 this encounter:</span>
                  <select v-model="state.chosenResist">
                    <option value="">choose…</option>
                    <option v-for="t in damageTypes" :key="t" :value="t">
                      {{ t }}
                    </option>
                  </select>
                </div>
                <div v-for="note in rules.notes" :key="note" class="caption">
                  {{ note }}
                </div>
              </section>
              <section v-if="state.invisible || startCAActive" class="panel">
                <div v-if="state.invisible" class="caption good">
                  Invisible until you attack: total concealment and combat
                  advantage (p.20)
                </div>
                <div v-if="startCAActive" class="caption good">
                  Your origin: combat advantage against all targets until the
                  end of your first turn
                </div>
              </section>

              <!-- Conditions and ongoing damage (p.28, 85-86) -->
              <section
                class="panel conditions"
                @click.capture="mark('conditions')"
              >
                <h4>Conditions</h4>
                <RollResult
                  v-for="e in resultsFor('conditions')"
                  :key="e.id"
                  :entry="e"
                />
                <div
                  v-if="!state.conditions.length && !state.ongoing.length"
                  class="caption"
                >
                  None
                </div>
                <div
                  v-for="c in state.conditions"
                  :key="c.id"
                  class="condition"
                  :title="conditionText(c.name)"
                >
                  <b>{{ c.name }}</b>
                  <span class="caption">{{ durationLabel(c.duration) }}</span>
                  <v-btn icon small @click="removeCondition(c.id)"
                    ><v-icon small>close</v-icon></v-btn
                  >
                </div>
                <div
                  v-for="o in state.ongoing"
                  :key="o.id"
                  class="condition ongoing"
                >
                  <b>Ongoing {{ o.amount }} {{ o.type }}</b>
                  <span class="caption">save ends</span>
                  <v-btn icon small @click="removeOngoing(o.id)"
                    ><v-icon small>close</v-icon></v-btn
                  >
                </div>
                <div class="add-condition">
                  <select v-model="newCondition">
                    <option value="">Add condition…</option>
                    <option
                      v-for="(c, name) in conditionList"
                      :key="name"
                      :value="name"
                    >
                      {{ name }}
                    </option>
                  </select>
                  <select v-model="newDuration">
                    <option value="save">save ends</option>
                    <option value="endMine">end of my next turn</option>
                    <option value="manual">until removed</option>
                  </select>
                  <v-btn
                    small
                    flat
                    :disabled="!newCondition"
                    @click="addCondition(newCondition, newDuration)"
                    >Add</v-btn
                  >
                </div>
                <div class="add-condition">
                  <input
                    v-model.number="newOngoing"
                    type="number"
                    min="1"
                    placeholder="Ongoing"
                  />
                  <select v-model="newOngoingType">
                    <option v-for="t in damageTypes" :key="t" :value="t">
                      {{ t }}
                    </option>
                  </select>
                  <v-btn small flat :disabled="!newOngoing" @click="addOngoing"
                    >Add</v-btn
                  >
                </div>
                <div class="caption">
                  Saving throws: d20{{ saveBonus ? ` +${saveBonus}` : "" }}, 10
                  or higher ends the effect.
                </div>
              </section>
            </div>

            <div class="encounter-main">
              <section v-if="state.log.length" class="log">
                <div
                  v-for="(entry, i) in state.log.slice(0, 6)"
                  :key="entry.id"
                  class="log-entry"
                  :class="[entry.kind, { latest: i === 0 }]"
                >
                  <span class="caption">R{{ entry.round }}</span>
                  {{ entry.text }}
                </div>
              </section>

              <section @click.capture="mark('alpha')">
                <h3>Alpha Mutations · {{ alphaSlots }} readied</h3>
                <RollResult
                  v-for="e in resultsFor('alpha')"
                  :key="e.id"
                  :entry="e"
                />
                <p class="caption">
                  {{ alphaSlots }} card{{ alphaSlots > 1 ? "s" : "" }}, drawn
                  from your own deck if it has at least 7, otherwise the GM's.
                  Each power works once this encounter; the cards are discarded
                  and redrawn when it ends. On a natural 1, press Alpha flux on
                  one card to swap it for a GM draw (p.68).
                </p>
                <AlphaMutations :char="char" @save="emitSave" @log="log" />
              </section>

              <section @click.capture="mark('omega')">
                <h3>Omega Tech</h3>
                <RollResult
                  v-for="e in resultsFor('omega')"
                  :key="e.id"
                  :entry="e"
                />
                <OmegaTech :char="char" @save="emitSave" @log="log" />
              </section>

              <section @click.capture="mark('actions')">
                <h3>Actions</h3>
                <RollResult
                  v-for="e in resultsFor('actions')"
                  :key="e.id"
                  :entry="e"
                />
                <EncounterActions
                  :char="char"
                  :state="state"
                  :effects="effects"
                  :advantage="startCAActive || state.invisible"
                  @use="use"
                  @log="log"
                />
              </section>
            </div>
          </div>
        </v-card-text>
      </v-card>
    </v-dialog>

    <v-dialog v-model="confirmEnd" max-width="480">
      <v-card class="encounter-end">
        <v-card-title class="headline">End the encounter?</v-card-title>
        <v-card-text class="text-xs-left">
          <p>
            Alpha Mutation cards are discarded and new ones drawn, temporary hit
            points are lost, conditions end and encounter powers recharge. A
            short rest (about 5 minutes) also restores all your hit points and
            resets death saves.
          </p>
          <div v-if="charges.length">
            <h4>Omega Charge checks (p.69)</h4>
            <div v-if="uber" class="add-condition">
              <span class="caption"
                >Uber feature, succeeds without a roll:</span
              >
              <select
                v-model="uberPick"
                :disabled="charges.some((c) => c.result)"
              >
                <option
                  v-for="c in charges"
                  :key="c.index"
                  :value="c.index"
                  :selected="c.index === uberPick"
                >
                  {{ c.name }}
                </option>
              </select>
            </div>
            <div v-for="c in charges" :key="c.index">
              {{ c.name }}:
              <template v-if="c.result">
                <b>{{ c.result.total }}</b> →
                <b :class="c.result.kept ? 'good' : 'warn'">{{
                  c.result.kept ? "stays readied" : "discharged"
                }}</b>
              </template>
              <span v-else-if="c.index === uberPick" class="good">
                stays readied
              </span>
              <span v-else class="caption">not checked yet</span>
            </div>
            <v-btn
              v-if="unchecked.length"
              small
              :disabled="busy()"
              @click="rollCharges"
            >
              <v-icon left small>casino</v-icon>Roll charge checks
            </v-btn>
          </div>
          <RollResult :entry="saveError" />
          <p v-if="state.ammoUses > 1" class="warn">
            You used ammunition {{ state.ammoUses }} times: you're out of ammo
            (p.75).
          </p>
        </v-card-text>
        <v-card-actions>
          <v-btn flat @click="confirmEnd = false">Keep fighting</v-btn>
          <v-spacer></v-spacer>
          <v-btn
            flat
            :disabled="busy() || !!unchecked.length"
            @click="endEncounter(false)"
            >End</v-btn
          >
          <v-btn
            color="green darken-2"
            :dark="!unchecked.length"
            :disabled="busy() || !!unchecked.length"
            @click="endEncounter(true)"
          >
            End + short rest
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>

<script>
import RollResult from "../RollResult";
import AlphaMutations from "./AlphaMutations";
import OmegaTech from "./OmegaTech";
import EncounterActions from "./EncounterActions";
import { mapActions, mapGetters } from "vuex";
import {
  d20,
  initiativeMod,
  defenses,
  payFor,
  takeDamage,
  heal,
  hpState,
  speedOf,
  traits,
  adjustDamage,
  attackEffects,
  ongoingTotal,
  CONDITIONS,
  DAMAGE_TYPES,
  SITUATIONS,
  activeConditional,
} from "../../config/encounter.js";

const fresh = () => ({
  active: false,
  round: 1,
  turnsTaken: 0,
  myTurn: false,
  surpriseRound: false,
  initiative: { roll: 0, mod: 0, total: 0 },
  spent: {},
  immediateUsed: false,
  opportunityUsed: false, // one per enemy turn (p.17)
  savesRolled: false, // this turn's "save ends" throws are done
  usedPowers: [],
  secondWindUsed: false,
  secondWindActive: false,
  running: false,
  ammoUses: 0,
  conditions: [], // { id, name, duration: save | endMine | startMine | manual }
  ongoing: [], // { id, amount, type } always save ends (p.28)
  situations: [], // trait situations that hold right now (flying, outdoors...)
  chosenResist: "", // Lepidoptoid's resistance for this encounter
  invisible: false, // Gelatinous: invisible until you attack
  healPenaltyUntil: -1, // Entropic: -2 defenses until the end of this turn count
  log: [],
});
const uid = () => Date.now() + Math.random();

export default {
  props: ["char", "saveError"],
  inject: { sheetRun: { from: "run" }, busy: { from: "busy" } },
  // what the cards and buttons in here refuse shows in the dialog
  provide() {
    return { run: this.run };
  },
  components: { AlphaMutations, OmegaTech, EncounterActions, RollResult },
  data() {
    return {
      dialog: false,
      confirmEnd: false,
      charges: [],
      uberPick: null, // the card the Uber feature keeps without a roll
      ended: null, // the Alpha redraw after the last encounter
      amount: null,
      damageType: "",
      attackKind: "",
      situationNames: SITUATIONS,
      damageTypes: DAMAGE_TYPES,
      conditionList: CONDITIONS,
      newCondition: "",
      newDuration: "save",
      newOngoing: null,
      newOngoingType: "fire",
      state: fresh(),
      where: "", // the panel last clicked
      click: 0,
    };
  },
  computed: {
    ...mapGetters(["gammaRules"]),
    // ponytail: encounter state lives in localStorage per character, so a
    // refresh or closing the modal mid-fight doesn't lose it
    storageKey() {
      return `gw-encounter-${this.char.id}`;
    },
    max() {
      return (this.char.derived || {}).max_hp;
    },
    bloodiedAt() {
      return (this.char.derived || {}).bloodied;
    },
    hpState() {
      return hpState(this.char);
    },
    rules() {
      return traits(this.char).rules;
    },
    // conditions in effect, including unconscious while dying (p.85) unless
    // a trait keeps you conscious until your first failed death save (Mythic)
    conditionNames() {
      const names = this.state.conditions.map((c) => c.name);
      const awake = this.rules.dyingConscious && !Number(this.char.death_fails);
      if (this.hpState === "dead" || (this.hpState === "dying" && !awake))
        names.push("unconscious");
      return [...new Set(names)];
    },
    effects() {
      return attackEffects(this.conditionNames, {
        running: this.state.running,
        char: this.char,
        situations: this.state.situations,
      });
    },
    healPenalty() {
      return this.state.healPenaltyUntil >= this.state.turnsTaken
        ? this.rules.healPenalty || 0
        : 0;
    },
    // Lagomorph: combat advantage until the end of your first turn
    startCAActive() {
      return !!this.rules.startCA && this.state.turnsTaken === 0;
    },
    needsAttackKind() {
      const t = traits(this.char);
      return [...t.resist, ...t.vulnerable].some(
        (e) => e.when && e.when !== "bloodied"
      );
    },
    needsChosenResist() {
      return traits(this.char).resist.some((e) => e.type === "chosen");
    },
    blockers() {
      return this.conditionNames
        .filter((n) => CONDITIONS[n].noActions)
        .join(", ");
    },
    defenseScores() {
      return defenses(this.char, {
        secondWind: this.state.secondWindActive,
        conditions: this.conditionNames,
        situations: this.state.situations,
        healPenalty: this.healPenalty,
      });
    },
    speed() {
      return speedOf(this.char, this.conditionNames, this.state.situations);
    },
    // global save bonus + situational ones (Weather Witch outdoors)
    saveBonus() {
      return (
        traits(this.char).saves +
        activeConditional(this.char, {
          situations: this.state.situations,
        }).reduce((sum, c) => sum + (c.saves || 0), 0)
      );
    },
    alphaSlots() {
      const rows = (this.gammaRules || {}).ADVANCEMENT || [];
      const row = rows.find((r) => r.level === Number(this.char.lvl));
      return row ? row.alpha : 1;
    },
    // the Uber feature: one automatic Omega Charge success (p.33)
    uber() {
      const auto = ((this.gammaRules || {}).UBER_FEATURES || [])[1];
      return !!auto && this.char.uber_feature === auto;
    },
    unchecked() {
      return this.charges.filter((c) => !c.result && c.index !== this.uberPick);
    },
  },
  watch: {
    "char.id": {
      immediate: true,
      handler(id) {
        if (!id) return;
        const saved = localStorage.getItem(this.storageKey);
        this.state = saved ? { ...fresh(), ...JSON.parse(saved) } : fresh();
      },
    },
    state: {
      deep: true,
      handler(state) {
        if (!this.char.id) return;
        if (state.active)
          localStorage.setItem(this.storageKey, JSON.stringify(state));
        else localStorage.removeItem(this.storageKey);
      },
    },
  },
  created() {
    this.fetchGammaRules();
  },
  methods: {
    ...mapActions(["fetchGammaRules"]),
    run(command, body) {
      return this.sheetRun(command, body, "encounter");
    },
    logLines(lines) {
      lines.forEach((l) => this.log(l.text, l.kind));
    },
    emitSave(patch) {
      this.$emit("save", patch);
    },
    // a click inside a panel: what it logs shows in that panel too
    mark(section) {
      this.where = section;
      this.click += 1;
    },
    // every line the panel's latest click logged, oldest first
    resultsFor(section) {
      const top = this.state.log.find((e) => e.section === section);
      return top
        ? this.state.log
            .filter((e) => e.section === section && e.click === top.click)
            .reverse()
        : [];
    },
    log(text, kind = "") {
      this.state.log.unshift({
        id: uid(),
        round: this.state.round,
        text,
        kind,
        section: this.where,
        click: this.click,
      });
      this.state.log.splice(40);
    },
    async openEncounter() {
      this.ended = null;
      this.dialog = true;
      if (!this.state.active) {
        this.where = "";
        this.state = {
          ...fresh(),
          active: true,
          invisible: !!this.rules.startInvisible,
        };
        await this.drawAlphaCards();
        if (this.rules.startCA)
          this.log(
            "Your origin gives you combat advantage against all targets until the end of your first turn.",
            "heal"
          );
        if (this.rules.startInvisible)
          this.log("You're invisible until you attack.", "heal");
        this.rollInitiative();
      }
    },
    // start of an encounter: any empty Alpha slot gets a draw (p.68)
    async drawAlphaCards() {
      const cards = this.char.alpha_mutations || [];
      const empty = Array.from(
        { length: this.alphaSlots },
        (_, i) => cards[i] || {}
      ).some((c) => !c.name && !c.discarded);
      const r = empty && (await this.run("alpha-fills", {}));
      this.log(`Encounter started.${r && r.ok ? ` ${r.log.text}` : ""}`);
    },
    rollInitiative() {
      const roll = d20();
      const mod = initiativeMod(this.char);
      this.state.initiative = { roll, mod, total: roll + mod };
      this.log(`Initiative ${roll + mod} (d20 ${roll} + ${mod})`, "roll");
      if (roll === 1) this.alphaFlux();
    },
    alphaFlux() {
      this.log(
        "Natural 1: Alpha flux! After this action, press Alpha flux on one readied card to swap it for a GM draw (p.68).",
        "flux"
      );
    },
    // Surprise (p.83): your side takes one standard action before initiative.
    surpriseRound() {
      // Scorpionoid also gets a move action
      Object.assign(this.state, {
        myTurn: true,
        surpriseRound: true,
        spent: this.rules.surpriseMove
          ? { minor: true }
          : { move: true, minor: true },
      });
      this.log(
        `Surprise round: you get one standard action${
          this.rules.surpriseMove ? " and a move action" : ""
        }.`
      );
    },
    startTurn() {
      const s = this.state;
      Object.assign(s, {
        myTurn: true,
        surpriseRound: false,
        spent: {},
        opportunityUsed: false,
        secondWindActive: false, // until the start of your next turn (p.23)
        running: false, // run penalties last until the start of your next turn (p.21)
        conditions: s.conditions.filter((c) => c.duration !== "startMine"),
      });
      this.log("Your turn: standard, move and minor actions ready.");
      // ongoing damage at the start of your turn (p.28)
      ongoingTotal(s.ongoing).forEach((o) =>
        this.applyDamage(o.amount, o.type, "ongoing")
      );
      // Reanimated / regeneration: heal at the start of your turn with 1+ HP
      if (this.rules.startHeal && Number(this.char.hp) >= 1) {
        const n =
          this.rules.startHeal === "level"
            ? Number(this.char.lvl)
            : this.rules.startHeal;
        this.healBy(n, "start of turn");
      }
    },
    // a saving throw against each "save ends" effect (p.18); true if rolled
    async rollSaves(effects) {
      const r = await this.run("turn-end-saves", {
        effects: effects.map((e) => e.what),
        situations: this.state.situations,
      });
      if (!r.ok) return false;
      this.logLines(r.result.lines);
      r.result.effects.forEach((e, i) => e.ends && effects[i].end());
      return true;
    },
    async deathSave() {
      const r = await this.run("death-saves", {
        situations: this.state.situations,
      });
      if (!r.ok) return false;
      this.logLines(r.result.lines);
      if (r.result.heal_penalty)
        this.state.healPenaltyUntil =
          this.state.turnsTaken + (this.state.myTurn ? 1 : 0);
      return true;
    },
    async endTurn() {
      const s = this.state;
      const effects = [
        ...s.conditions
          .filter((c) => c.duration === "save")
          .map((c) => ({
            what: c.name,
            end: () => this.removeCondition(c.id),
          })),
        ...s.ongoing.map((o) => ({
          what: `ongoing ${o.amount} ${o.type}`,
          end: () => this.removeOngoing(o.id),
        })),
      ];
      if (effects.length && !s.savesRolled) {
        if (!(await this.rollSaves(effects))) return;
        s.savesRolled = true;
      }
      if (this.hpState === "dying" && !(await this.deathSave())) return;
      // effects that last until the end of your next turn
      s.conditions = s.conditions.filter((c) => c.duration !== "endMine");
      if (s.healPenaltyUntil === s.turnsTaken) s.healPenaltyUntil = -1;
      const surprise = s.surpriseRound; // the surprise round comes before round 1
      Object.assign(s, {
        myTurn: false,
        surpriseRound: false,
        turnsTaken: s.turnsTaken + 1,
        round: surprise ? s.round : s.round + 1,
        immediateUsed: false,
        opportunityUsed: false,
        savesRolled: false,
      });
      this.log(
        surprise ? "Surprise round over: roll on to round 1." : "Turn ended."
      );
    },
    saveAgainst(what, onSuccess, extra = 0, onFail = () => {}) {
      const roll = d20();
      const bonus = this.saveBonus + extra;
      const total = roll + bonus;
      const ok = total >= 10;
      this.log(
        `Saving throw vs ${what}: ${total}${
          bonus ? ` (d20 ${roll} +${bonus})` : ""
        }, ${ok ? "it ends" : "it continues"}.`,
        ok ? "heal" : "roll"
      );
      if (ok) onSuccess();
      else onFail();
      if (roll === 1) this.alphaFlux();
    },
    use(item) {
      const s = this.state;
      if (["standard", "move", "minor"].includes(item.action)) {
        const slot = payFor(item.action, s.spent, {
          dazed: this.effects.dazed,
        });
        this.$set(s.spent, slot, true);
        if (this.effects.dazed)
          ["standard", "move", "minor"].forEach((a) =>
            this.$set(s.spent, a, true)
          );
        else if (slot !== item.action)
          this.log(`Used your ${slot} action as a ${item.action} action.`);
      }
      if (item.action === "immediate") s.immediateUsed = true;
      if (item.action === "opportunity") s.opportunityUsed = true;
      if (item.key === "run") s.running = true;
      if (item.gun) s.ammoUses += 1;
      // attacking ends Gelatinous invisibility
      if (item.attackBonus !== undefined && s.invisible) {
        s.invisible = false;
        this.log("You attacked: no longer invisible.");
      }
      if (item.cardIndex !== undefined) {
        const list = item.source === "Omega" ? "omega_tech" : "alpha_mutations";
        const cards = this.char[list].map((c, i) =>
          i === item.cardIndex ? { ...c, used: true } : c
        );
        this.emitSave({ [list]: cards });
      } else if (item.frequency === "encounter" && !item.special) {
        s.usedPowers.push(item.key);
      }

      if (item.special === "secondWind") return this.secondWind();
      if (item.special === "save")
        return this.rollSaves([{ what: "an effect", end: () => {} }]);
      if (item.special === "stand") return this.removeConditionByName("prone");
      if (item.key === "drop") return this.addCondition("prone", "manual");
      if (item.attackBonus !== undefined) return; // the row's roller logs it
      this.log(
        item.key === "run"
          ? "Running: -5 to attack rolls and you grant combat advantage until your next turn."
          : `${item.name}.`
      );
    },
    secondWind() {
      Object.assign(this.state, {
        secondWindUsed: true,
        secondWindActive: true,
      });
      this.healBy(this.bloodiedAt, "second wind, +2 to all defenses");
    },
    applyDamage(amount, type, source = "") {
      const adjusted = adjustDamage(this.char, amount, type, {
        bloodied: ["bloodied", "dying"].includes(this.hpState),
        attackKind: source ? "" : this.attackKind,
        chosen: this.state.chosenResist,
      });
      const { hp, temp } = takeDamage(
        this.char.hp,
        this.char.temp,
        adjusted.amount
      );
      this.emitSave({ hp, temp: temp ? String(temp) : "" });
      const notes = [
        adjusted.resist && `resist ${adjusted.resist}`,
        adjusted.vulnerable && `vulnerable ${adjusted.vulnerable}`,
      ].filter(Boolean);
      this.log(
        `Took ${adjusted.amount}${type ? ` ${type}` : ""}${
          source ? ` ${source}` : ""
        } damage${
          notes.length ? ` (${amount}, ${notes.join(", ")})` : ""
        }: ${hp} HP left.`,
        "crit"
      );
      if (hp <= -this.bloodiedAt) this.log("Your character dies.", "crit");
      // Vampire: fire/radiation/radiant damage forces a save or you're dazed
      if (adjusted.amount && (this.rules.dazeOn || []).includes(type))
        this.saveAgainst(
          `being dazed by ${type}`,
          () => {},
          0,
          () => this.addCondition("dazed", "endMine")
        );
    },
    damage() {
      this.applyDamage(this.amount, this.damageType);
      this.amount = null;
    },
    healBy(amount = this.amount, reason = "") {
      // heal() caps at the sheet's raw max, which the server may refuse
      const hp = Math.min(heal(this.char, amount), this.max);
      this.emitSave({ hp });
      this.log(
        `Healed ${amount}${reason ? ` (${reason})` : ""}: ${hp} HP.`,
        "heal"
      );
      // Entropic: -2 to all defenses until the end of your next turn
      if (this.rules.healPenalty) {
        this.state.healPenaltyUntil =
          this.state.turnsTaken + (this.state.myTurn ? 1 : 0);
        this.log(
          `Your origin: -${this.rules.healPenalty} to all defenses until the end of your next turn.`,
          "crit"
        );
      }
      this.amount = null;
    },
    // temporary hit points stack (user ruling Q14)
    async setTemp() {
      const amount = this.amount;
      this.amount = null;
      const r = await this.run("heals", { amount, temporary: true });
      if (r.ok) this.logLines(r.result.lines);
    },
    addCondition(name, duration) {
      if (this.rules.immune.includes(name)) {
        this.log(`Your origin makes you immune: you can't be ${name}.`, "heal");
        this.newCondition = "";
        return;
      }
      // a condition is on or off; keep the longest duration (p.85)
      const rank = { endMine: 0, startMine: 0, save: 1, manual: 2 };
      const existing = this.state.conditions.find((c) => c.name === name);
      if (existing) {
        if (rank[duration] > rank[existing.duration])
          existing.duration = duration;
      } else this.state.conditions.push({ id: uid(), name, duration });
      this.log(
        `${name} (${this.durationLabel(duration)}): ${CONDITIONS[name].text}`
      );
      this.newCondition = "";
    },
    removeCondition(id) {
      this.state.conditions = this.state.conditions.filter((c) => c.id !== id);
    },
    removeConditionByName(name) {
      this.state.conditions = this.state.conditions.filter(
        (c) => c.name !== name
      );
      this.log(`You stand up.`);
    },
    addOngoing() {
      this.state.ongoing.push({
        id: uid(),
        amount: this.newOngoing,
        type: this.newOngoingType,
      });
      this.log(
        `Ongoing ${this.newOngoing} ${this.newOngoingType} damage (save ends).`,
        "crit"
      );
      this.newOngoing = null;
    },
    removeOngoing(id) {
      this.state.ongoing = this.state.ongoing.filter((o) => o.id !== id);
    },
    conditionText(name) {
      return CONDITIONS[name].text;
    },
    durationLabel(d) {
      return {
        save: "save ends",
        endMine: "until end of my next turn",
        startMine: "until my turn",
        manual: "until removed",
      }[d];
    },
    // Omega Charge checks for used tech, at the end of the encounter (p.69)
    openEnd() {
      this.charges = (this.char.omega_tech || [])
        .map((c, index) => ({ ...c, index }))
        .filter((c) => c.name && c.used && !c.salvaged && !c.discharged)
        .map((c) => ({ index: c.index, name: c.name, result: null }));
      this.uberPick =
        this.uber && this.charges.length ? this.charges[0].index : null;
      this.confirmEnd = true;
    },
    async rollCharges() {
      for (const charge of this.unchecked) {
        const r = await this.run("omega-charge-checks", {
          index: charge.index,
        });
        if (!r.ok) break;
        charge.result = r.result;
        this.log(r.log.text, r.log.kind);
      }
    },
    async endEncounter(shortRest) {
      const omega = (this.char.omega_tech || []).map((c) => ({
        ...c,
        used: false,
      }));
      this.$emit("save", {
        temp: "",
        omega_tech: omega,
        ...(this.state.ammoUses > 1 ? { has_ammo: false } : {}),
        ...(shortRest ? { hp: this.max, death_fails: 0 } : {}),
      });
      this.state = fresh();
      this.charges = [];
      this.confirmEnd = false;
      this.dialog = false;
      // discard and redraw the Alpha cards (p.67); runs after the save above
      const r = await this.run("alpha-refreshes", {});
      if (r.ok) this.ended = r.log;
    },
  },
};
</script>

<style>
.encounter-launch {
  margin-bottom: 4px;
}
/* the long Resume encounter label wraps instead of clipping */
.encounter-launch .v-btn {
  margin: 0;
  height: auto;
  min-height: 44px;
}
.encounter-launch .v-btn__content {
  white-space: normal;
  text-align: center;
}
.encounter-body {
  background: #f5f7f9;
  color: #263238;
}
.encounter-grid {
  display: grid;
  grid-template-columns: 300px 1fr;
  gap: 16px;
  align-items: start;
}
.encounter-side {
  display: flex;
  flex-direction: column;
  gap: 12px;
  position: sticky;
  top: 0;
}
.encounter-main section {
  background: white;
  border-radius: 6px;
  padding: 12px;
  margin-bottom: 12px;
  text-align: left;
  color: #263238;
}
.encounter-main h3 {
  color: #b71c1c;
}
.panel {
  background: white;
  border-radius: 6px;
  padding: 12px;
  text-align: left;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.12);
  color: #263238;
}
.panel h4 {
  margin-bottom: 6px;
}
.panel .big {
  font-size: 28px;
  font-weight: bold;
  line-height: 1.1;
}
.panel.initiative {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.panel.turn.active {
  border-left: 4px solid #c62828;
}
.pips {
  display: flex;
  gap: 6px;
  margin-bottom: 6px;
}
.pip {
  flex: 1;
  text-align: center;
  font-size: 11px;
  text-transform: uppercase;
  padding: 4px 0;
  border-radius: 4px;
  background: #0277bd;
  color: white;
}
.pip.spent {
  background: #cfd8dc;
  color: #78909c;
  text-decoration: line-through;
}
.panel.hp.bloodied,
.panel.hp.dying,
.panel.hp.dead {
  border-left: 4px solid #c62828;
}
.hp-line {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
}
.hp-line .temp {
  color: #0277bd;
  font-weight: bold;
}
.hp-flag {
  text-transform: capitalize;
}
.hp-controls {
  display: flex;
  align-items: center;
  gap: 4px;
  margin: 8px 0 4px;
}
.hp-controls input {
  width: 56px;
  padding: 4px 6px;
  border: 1px solid #b0bec5;
  border-radius: 4px;
}
.hp-controls .v-btn {
  margin: 0;
  min-width: 0;
  padding: 0 8px;
}
.death {
  display: flex;
  align-items: center;
  gap: 6px;
}
.death-pip {
  width: 14px;
  height: 14px;
  border-radius: 50%;
  border: 2px solid #c62828;
}
.death-pip.failed {
  background: #c62828;
}
.panel.defenses {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  text-align: center;
}
.panel.defenses .big {
  font-size: 22px;
  color: #4527a0;
}
.panel.defenses .full {
  grid-column: 1 / -1;
  color: #2e7d32;
}
.log-entry {
  padding: 4px 8px;
  border-left: 3px solid #b0bec5;
  margin-bottom: 4px;
  font-size: 13px;
}
.log-entry.latest {
  font-size: 16px;
  font-weight: bold;
}
.log-entry.roll {
  border-color: #0277bd;
}
.log-entry.crit {
  border-color: #c62828;
}
.log-entry.heal {
  border-color: #2e7d32;
}
.encounter .roll-result.roll {
  border-color: #0277bd;
}
.encounter .roll-result.crit {
  border-color: #c62828;
}
.encounter .roll-result.heal {
  border-color: #2e7d32;
}
.encounter .roll-result.flux {
  border-color: #6a1b9a;
}
.log-entry.flux {
  border-color: #6a1b9a;
  background: #f3e5f5;
  color: #263238;
}
@media (max-width: 760px) {
  .encounter-grid {
    grid-template-columns: 1fr;
  }
  .encounter-side {
    position: static;
  }
}
</style>
<style>
/* --enc-*: the dark looks set them where this sits on a dark card */
.warn {
  color: var(--enc-warn, #c62828) !important;
}
.good {
  color: var(--enc-good, #2e7d32) !important;
}
/* small text on the pale boxes isn't faded: unavailable actions already
   have a disabled button and "On your turn" */
.encounter .encounter-body .caption,
.encounter .action-row.unavailable .action-row__main > :not(.roller) {
  opacity: 1;
}
/* the Omega and Alpha cards: a darker top stop, spent cards desaturate
   instead of fading to white, and the hint text stays legible */
.encounter .omega-card:not(.salvaged):not(.add) {
  background: linear-gradient(160deg, #00796b, #004d40);
}
.encounter .omega-card.used,
.encounter .alpha-card.used {
  opacity: 1;
  filter: saturate(0.3);
}
.encounter .omega-card ::placeholder,
.encounter .alpha-card ::placeholder {
  opacity: 0.85;
}
.encounter .encounter-body .v-btn.v-btn--disabled:not(.v-btn--icon) {
  color: #37474f !important;
}
/* icon buttons (the Omega card discard) keep their own color.
   no grey fill to mark these off, so a lighter ink */
.encounter
  .encounter-body
  .v-btn.v-btn--flat.v-btn--disabled:not(.v-btn--icon) {
  color: #5c6970 !important;
}
.encounter .encounter-body .v-btn.v-btn--disabled:not(.v-btn--icon) .v-icon {
  color: inherit !important;
}
/* white on Vuetify's green darken-2 is 4.1:1; the gamma look's own wins */
.encounter-end .green.darken-2 {
  background-color: #2e7d32 !important;
}
.situation {
  display: block;
  font-size: 13px;
  cursor: pointer;
}
.surprise {
  display: flex;
  justify-content: space-between;
  margin-top: 6px;
}
.surprise .v-btn {
  margin: 0;
  padding: 0 6px;
  font-size: 11px;
}
.hp-controls select,
.add-condition select,
.add-condition input {
  padding: 4px 6px;
  border: 1px solid #b0bec5;
  border-radius: 4px;
  background: white;
  font-size: 13px;
  color: #263238;
}
.add-condition {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 6px;
}
.add-condition select,
.add-condition input {
  min-width: 0;
}
.add-condition input {
  width: 7em;
}
.add-condition .v-btn {
  margin: 0;
  min-width: 0;
}
.condition {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 2px 0 2px 8px;
  border-left: 3px solid #c62828;
  margin-bottom: 4px;
  text-transform: capitalize;
}
.condition.ongoing {
  border-color: #ef6c00;
}
.condition .v-btn {
  margin: 0 0 0 auto;
}
</style>
