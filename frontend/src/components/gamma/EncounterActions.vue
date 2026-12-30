<template>
  <div class="encounter-actions">
    <div v-for="group in groups" :key="group.action" class="action-group">
      <h4>
        {{ group.label }}
        <span class="caption">{{ group.hint }}</span>
      </h4>
      <div
        v-for="item in group.items"
        :key="item.key"
        class="action-row"
        :class="{ unavailable: !!reason(item) }"
      >
        <div class="action-row__main">
          <PowerCard
            v-if="item.powerText"
            :char="char"
            :text="item.powerText"
            :source="item.source"
            compact
          />
          <template v-else>
            <div>
              <span class="action-name">{{ item.name }}</span>
              <span class="tag" :class="item.source.toLowerCase()">{{
                item.source
              }}</span>
              <span v-if="item.frequency === 'encounter'" class="tag"
                >Encounter</span
              >
            </div>
            <div class="action-numbers">
              <span v-if="item.attackBonus !== undefined">
                {{ signed(item.attackBonus) }} vs {{ item.vs }}
              </span>
              <span v-if="item.damage">
                · {{ item.damage.dice.count }}d{{ item.damage.dice.sides
                }}{{ item.damage.flat ? signed(item.damage.flat) : "" }}
              </span>
            </div>
            <div class="action-text">{{ item.text }}</div>
          </template>
          <AttackRoller
            v-if="item.attackBonus !== undefined"
            :ref="`roll-${item.key}`"
            :char="char"
            :item="item"
            :modifier="effects.modifier"
            :weakened="effects.halfDamage"
            :force-advantage="advantage"
            :bonus-dice="state.surpriseRound ? rules.surpriseDice || '' : ''"
            external
            @log="(text, kind) => $emit('log', text, kind)"
          />
        </div>
        <div class="action-row__use">
          <v-btn
            small
            :color="
              item.attackBonus !== undefined
                ? 'red darken-2'
                : 'light-blue darken-3'
            "
            :dark="!reason(item) && !busy()"
            :disabled="!!reason(item) || busy()"
            @click="activate(item)"
          >
            {{ item.attackBonus !== undefined ? "Roll" : "Use" }}
          </v-btn>
          <div v-if="reason(item)" class="caption">{{ reason(item) }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import PowerCard from "./PowerCard";
import AttackRoller from "./AttackRoller";
import {
  parsePower,
  powerNumbers,
  basicAttacks,
  payFor,
  speedOf,
  traits,
} from "../../config/encounter.js";

const GROUPS = [
  { action: "standard", label: "Standard actions", hint: "1 per turn" },
  {
    action: "move",
    label: "Move actions",
    hint: "1 per turn, or use your standard",
  },
  {
    action: "minor",
    label: "Minor actions",
    hint: "1 per turn, or trade down",
  },
  {
    action: "immediate",
    label: "Immediate actions",
    hint: "1 per round, not on your turn",
  },
  {
    action: "opportunity",
    label: "Opportunity actions",
    hint: "1 per enemy turn",
  },
  { action: "free", label: "Free actions", hint: "any time" },
];

export default {
  props: ["char", "state", "effects", "advantage"],
  inject: ["busy"],
  components: { PowerCard, AttackRoller },
  computed: {
    rules() {
      return traits(this.char).rules;
    },
    items() {
      const speed = speedOf(
        this.char,
        this.state.conditions.map((c) => c.name),
        this.state.situations
      );
      const prone = this.state.conditions.some((c) => c.name === "prone");
      const powers = ((this.char.derived || {}).powers || [])
        .filter((p) => p.kind !== "Critical")
        .map((p) => this.fromText(p.text, p.kind));
      const alpha = (this.char.alpha_mutations || [])
        .map((card, i) => ({ card, i }))
        .filter(({ card }) => card.name)
        .map(({ card, i }) => ({
          ...this.fromText(card.text || card.name, "Alpha"),
          name: card.name,
          key: `alpha-${i}`,
          powerText: card.text || "",
          cardIndex: i,
          frequency: "encounter",
        }));
      // readied Omega Tech works once per encounter (p.70)
      const omega = (this.char.omega_tech || [])
        .map((card, i) => ({ card, i }))
        .filter(({ card }) => card.name)
        .map(({ card, i }) => ({
          ...this.fromText(card.text || card.name, "Omega"),
          name: card.name,
          key: `omega-${i}`,
          powerText: card.text || "",
          cardIndex: i,
          frequency: "encounter",
        }));
      const basic = basicAttacks(this.char).map((b) => ({
        ...b,
        key: b.name,
        source: "Basic",
      }));
      const core = [
        {
          key: "walk",
          name: `Walk ${speed} squares`,
          action: "move",
          source: "Move",
          text: "Move up to your speed.",
        },
        {
          key: "shift",
          name: "Shift 1 square",
          action: "move",
          source: "Move",
          text: "Shift 1 square. Shifting doesn't provoke opportunity attacks.",
        },
        {
          key: "run",
          name: `Run ${speed + this.runSpeed()} squares`,
          action: "move",
          source: "Move",
          text: `Move up to your speed + ${this.runSpeed()}. Until the start of your next turn you grant combat advantage and take a -5 penalty to attack rolls.`,
        },
        prone
          ? {
              key: "stand",
              name: "Stand up",
              action: "move",
              source: "Move",
              special: "stand",
              text: "Stand up from prone (p.86).",
            }
          : {
              key: "drop",
              name: "Drop prone",
              action: "minor",
              source: "Move",
              text: "Drop prone: +2 to defenses vs ranged attacks from nonadjacent enemies, but grant combat advantage to melee attackers (p.86).",
            },
        {
          key: "second-wind",
          name: "Second wind",
          action: "minor",
          source: "Heal",
          frequency: "encounter",
          special: "secondWind",
          text: "Once per encounter: regain hit points equal to your bloodied value and gain +2 to all defenses until the start of your next turn.",
        },
        {
          key: "opportunity",
          name: "Opportunity attack",
          action: "opportunity",
          source: "Basic",
          ...this.opportunity(),
          text: "When an adjacent enemy moves away, or uses a ranged or area attack, make a melee basic attack.",
        },
        {
          key: "save",
          name: "Saving throw",
          action: "free",
          source: "Save",
          special: "save",
          text: "At the end of your turn, roll a d20 for each effect a save can end: 10 or higher ends it.",
        },
      ];
      return [...basic, ...powers, ...alpha, ...omega, ...core];
    },
    groups() {
      return GROUPS.map((g) => ({
        ...g,
        items: this.items.filter((i) => i.action === g.action),
      })).filter((g) => g.items.length);
    },
  },
  methods: {
    runSpeed() {
      return this.rules.runSpeed || 2;
    },
    // spend the action, then roll the attack on this row
    activate(item) {
      this.$emit("use", item);
      const roller = this.$refs[`roll-${item.key}`];
      if (roller && roller[0]) roller[0].roll();
    },
    fromText(text, source) {
      const power = parsePower(text);
      return {
        key: `${source}-${power.name}`,
        source,
        powerText: text,
        ...power,
        ...powerNumbers(this.char, power),
        vs: power.attack ? power.attack.vs : undefined,
      };
    },
    opportunity() {
      const [melee] = basicAttacks(this.char);
      // Prescient: +2 to opportunity attack rolls
      return {
        attackBonus: melee.attackBonus + (this.rules.opportunity || 0),
        vs: "AC",
        damage: melee.damage,
      };
    },
    // why an action can't be used right now (empty string = usable)
    reason(item) {
      const s = this.state;
      if (item.special === "secondWind" && s.secondWindUsed)
        return "Used this encounter";
      if (item.cardIndex !== undefined) {
        const list =
          item.source === "Omega"
            ? this.char.omega_tech
            : this.char.alpha_mutations;
        const card = list[item.cardIndex] || {};
        if (card.discharged) return "Discharged";
        if (card.used) return "Used this encounter";
      }
      if (item.gun && !this.char.has_ammo) return "Out of ammo";
      if (this.effects.noActions && item.action !== "free")
        return "Can't take actions";
      // A.I. stunned: one standard action only
      if (
        this.effects.standardOnly &&
        item.action !== "standard" &&
        item.action !== "free"
      )
        return "Stunned: standard only";
      if (item.frequency === "encounter" && s.usedPowers.includes(item.key))
        return "Used this encounter";
      if (["standard", "move", "minor"].includes(item.action)) {
        if (!s.myTurn) return "On your turn";
        if (!payFor(item.action, s.spent, { dazed: this.effects.dazed }))
          return "No action left";
      }
      if (
        this.effects.dazed &&
        ["immediate", "opportunity"].includes(item.action)
      )
        return "Dazed";
      if (item.action === "immediate") {
        if (s.myTurn) return "Not on your turn";
        if (s.immediateUsed) return "Used this round";
      }
      if (item.action === "opportunity") {
        if (s.myTurn) return "Not on your turn";
        if (s.opportunityUsed) return "Used this enemy turn";
      }
      return "";
    },
    signed: (n) => (n >= 0 ? `+${n}` : `${n}`),
  },
};
</script>

<style>
.encounter-actions {
  text-align: left;
}
.action-group {
  margin-bottom: 16px;
}
.action-group h4 {
  color: #0277bd;
  border-bottom: 2px solid #b3e5fc;
  margin-bottom: 4px;
}
.action-row {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid #eee;
}
/* dim the description of an unavailable action, not its roll result */
.action-row.unavailable .action-row__main > :not(.roller) {
  opacity: 0.75;
}
.action-row__main {
  flex: 1;
  min-width: 0;
}
.action-row__use {
  text-align: center;
  min-width: 90px;
}
.action-row__use .v-btn {
  margin: 0;
}
.action-name {
  font-size: 15px;
  font-weight: 800;
  color: #1a237e;
  margin-right: 6px;
}
.action-numbers {
  font-size: 13px;
  color: #c62828;
  font-weight: bold;
}
.action-text {
  font-size: 13px;
  color: #455a64;
  white-space: pre-wrap;
  margin-top: 4px;
}
.tag {
  display: inline-block;
  font-size: 10px;
  text-transform: uppercase;
  padding: 0 6px;
  margin-right: 4px;
  border-radius: 8px;
  background: #eceff1;
  color: #455a64;
}
.tag.alpha {
  background: #ede7f6;
  color: #4527a0;
}
.tag.expert,
.tag.utility {
  background: #e1f5fe;
  color: #01579b;
}
</style>
