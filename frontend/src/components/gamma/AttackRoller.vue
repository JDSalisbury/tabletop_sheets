<template>
  <div class="roller">
    <div class="roller__controls">
      <label class="roller__ca" title="+2 to attack rolls (Rulebook p.19)">
        <input v-model="advantage" type="checkbox" />
        Combat advantage +2
      </label>
      <label
        v-if="rules.vsBloodied"
        class="roller__ca"
        title="Your origin gives a bonus against bloodied targets"
      >
        <input v-model="vsBloodied" type="checkbox" />
        Target bloodied +{{ rules.vsBloodied }}
      </label>
      <label
        v-if="multi"
        class="roller__ca"
        title="Close and area powers: one attack roll per target, one damage roll (p.26)"
      >
        Targets
        <input
          v-model.number="targets"
          type="number"
          min="1"
          max="12"
          class="roller__targets"
        />
      </label>
      <span v-if="modifier" class="roller__mod"
        >{{ signed(modifier) }} from conditions</span
      >
      <v-btn
        v-if="!external"
        small
        color="red darken-2"
        :dark="!busy()"
        :disabled="busy()"
        @click="roll"
      >
        <v-icon left small>casino</v-icon>Roll attack{{
          multi && targets > 1 ? "s" : ""
        }}
      </v-btn>
    </div>
    <RollResult :entry="error" />

    <div
      v-if="attacks.length"
      class="roller__result"
      :class="{ crit: anyCrit, fumble: anyFumble }"
    >
      <div v-for="(a, i) in attacks" :key="i" class="roller__attack">
        <span v-if="attacks.length > 1" class="caption"
          >Target {{ i + 1 }}</span
        >
        <span class="die" :class="{ nat20: a.crit, nat1: a.fumble }">{{
          a.die
        }}</span>
        <span>
          {{ signed(a.bonus) }} = <b class="total">{{ a.total }}</b> vs
          {{ item.vs || "AC" }}
        </span>
        <span v-if="a.crit" class="flag crit">Critical hit!</span>
        <span v-else-if="a.fumble" class="flag fumble">Natural 1</span>
      </div>
      <div v-if="anyFumble" class="caption">
        Alpha flux: after this action, discard one readied Alpha Mutation card
        and draw a new one (p.68).
      </div>

      <v-btn
        v-if="item.damage && !damage"
        small
        color="green darken-2"
        :dark="!busy()"
        :disabled="busy()"
        class="mt-2"
        @click="rollDamage"
      >
        Roll damage
      </v-btn>

      <div v-if="damage" class="roller__damage">
        <div>
          <span class="caption">On a hit:</span>
          {{ damage.hit.dice.count }}d{{ damage.hit.dice.sides }}
          <span class="rolls">[{{ damage.hit.rolls.join(", ") }}]</span>
          {{ signed(damage.hit.flat) }}
          <template v-for="(extra, i) in damage.hit.extra">
            <span :key="i">
              + {{ extra.dice.count }}d{{ extra.dice.sides }}
              <span class="rolls">[{{ extra.rolls.join(", ") }}]</span>
            </span>
          </template>
          {{ damage.hit.weakened ? " ÷ 2 weakened" : "" }} =
          <b class="total">{{ damage.hit.total }}</b> damage
        </div>
        <div v-if="damage.crit">
          <span class="caption">Critical hit:</span>
          max {{ damage.crit.dice.count * damage.crit.dice.sides }}
          {{ signed(damage.crit.flat) }}
          <template v-for="(extra, i) in damage.crit.extra">
            <span :key="i">
              + {{ extra.dice.count }}d{{ extra.dice.sides }} extra
              <span class="rolls">[{{ extra.rolls.join(", ") }}]</span>
            </span>
          </template>
          {{ damage.crit.weakened ? " ÷ 2 weakened" : "" }} =
          <b class="total">{{ damage.crit.total }}</b> damage
          <div class="caption">
            <span v-for="(c, i) in critEffects" :key="i">{{ c }} </span>
          </div>
        </div>
        <div v-if="damage.miss">
          <span class="caption">On a miss (half damage):</span>
          <b class="total">{{ damage.miss.total }}</b> damage
        </div>
        <div v-if="attacks.length > 1" class="caption">
          One damage roll applies to every target you hit (p.26).
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import RollResult from "../RollResult";

export default {
  components: { RollResult },
  // the sheet's, or in an encounter the dialog's: the server rolls
  inject: ["run", "busy"],
  props: {
    char: { type: [Object, Array], required: true },
    // `command` says what the server is to roll: { source, index }
    item: { type: Object, required: true },
    // the encounter rolls through its own action buttons
    external: { type: Boolean, default: false },
    // what holds in the encounter; none of it outside one
    modifier: { type: Number, default: 0 },
    conditions: { type: Array, default: () => [] },
    situations: { type: Array, default: () => [] },
    running: { type: Boolean, default: false },
    invisible: { type: Boolean, default: false },
    surpriseRound: { type: Boolean, default: false },
    // combat advantage from your origin at the start of an encounter, or invisibility
    forceAdvantage: { type: Boolean, default: false },
  },
  data() {
    return {
      advantage: this.forceAdvantage,
      vsBloodied: false,
      targets: 1,
      attacks: [],
      damage: null,
      error: null,
    };
  },
  watch: {
    forceAdvantage(on) {
      this.advantage = on;
    },
  },
  computed: {
    rules() {
      return ((this.char.derived || {}).traits || {}).rules || {};
    },
    // close and area powers attack each target separately (p.26)
    multi() {
      return (
        /^(close|area)\b/i.test(this.item.range || "") ||
        /\b(close|area) (burst|blast|wall)/i.test(this.item.text || "")
      );
    },
    anyCrit() {
      return this.attacks.some((a) => a.crit);
    },
    anyFumble() {
      return this.attacks.some((a) => a.fumble);
    },
    // every critical benefit applies on a crit (p.34)
    critEffects() {
      return ((this.char.derived || {}).powers || [])
        .filter((p) => p.kind === "Critical")
        .map((p) => p.text);
    },
  },
  methods: {
    // the reply, so the encounter knows whether to spend the action
    async command(name, body) {
      this.error = null;
      const r = await this.run(
        name,
        {
          ...this.item.command,
          conditions: this.conditions,
          ...body,
        },
        // no tab or dialog shows this one: the refusal shows here only
        "roller"
      );
      if (r.ok)
        r.result.lines.forEach((l) => this.$emit("log", l.text, l.kind));
      else
        this.error = {
          id: Date.now(),
          kind: "save-error",
          text: r.problems.join(" ") || "Couldn't reach the server.",
        };
      return r;
    },
    async roll() {
      const n = this.multi ? Math.max(1, Math.min(12, this.targets || 1)) : 1;
      const r = await this.command("attacks", {
        targets: n,
        advantage: this.advantage,
        invisible: this.invisible,
        target_bloodied: this.vsBloodied,
        running: this.running,
        situations: this.situations,
      });
      if (r.ok) {
        this.attacks = r.result.attacks;
        this.damage = null;
      }
      return r;
    },
    // one damage roll for all targets (p.26); crit targets take the maximum
    async rollDamage() {
      const r = await this.command("damage-rolls", {
        crit: this.anyCrit,
        surprise_round: this.surpriseRound,
      });
      if (r.ok) this.damage = r.result;
    },
    signed: (n) => (n >= 0 ? `+${n}` : `${n}`),
  },
};
</script>

<style>
.roller {
  margin-top: 6px;
  text-align: left;
}
.roller__controls {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.roller__controls .v-btn {
  margin: 0;
}
.roller__ca {
  font-size: 13px;
  color: #455a64;
  cursor: pointer;
}
.roller__targets {
  width: 44px;
  padding: 2px 4px;
  border: 1px solid #b0bec5;
  border-radius: 4px;
}
.roller__mod {
  font-size: 13px;
  font-weight: bold;
  color: #c62828;
}
.roller__result {
  margin-top: 8px;
  padding: 8px 10px;
  border-radius: 6px;
  background: #f1f8e9;
  border-left: 4px solid #558b2f;
  color: #263238;
}
.roller__result.crit {
  background: #fff8e1;
  border-color: #ff8f00;
  color: #263238;
}
.roller__result.fumble {
  background: #f3e5f5;
  border-color: #6a1b9a;
  color: #263238;
}
.roller__attack {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 15px;
  margin-bottom: 4px;
}
.roller .die {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border-radius: 6px;
  background: #263238;
  color: white;
  font-weight: bold;
  font-size: 16px;
}
.roller .die.nat20 {
  background: #ff8f00;
}
.roller .die.nat1 {
  background: #6a1b9a;
}
.roller .total {
  font-size: 20px;
}
.roller .flag {
  font-weight: bold;
  text-transform: uppercase;
  font-size: 12px;
}
.roller .flag.crit {
  color: #e65100;
}
.roller .flag.fumble {
  color: #6a1b9a;
}
.roller .v-btn.mt-2 {
  margin-left: 0;
}
.roller__damage {
  margin-top: 6px;
  font-size: 15px;
}
.roller__damage > div {
  margin-bottom: 4px;
}
.roller .rolls {
  color: #78909c;
  font-size: 13px;
}
</style>
