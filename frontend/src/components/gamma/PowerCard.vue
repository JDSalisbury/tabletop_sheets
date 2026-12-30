<template>
  <div class="power-card" :class="{ compact }">
    <div v-if="p.plain" class="power-card__plain">{{ text }}</div>
    <template v-else>
      <div class="power-card__head">
        <span class="power-card__name">{{ p.name }}</span>
        <span class="pc-tag" :class="p.frequency">{{ frequencyLabel }}</span>
        <span v-if="source" class="pc-tag source">{{ source }}</span>
      </div>
      <div class="power-card__meta">
        <b v-if="p.actionLabel">{{ p.actionLabel }}</b>
        <span v-if="p.range"> · {{ p.range }}</span>
        <span v-if="p.keywords.length" class="keywords">
          · {{ p.keywords.join(", ") }}</span
        >
      </div>
      <div
        v-if="p.attackBonus !== undefined || p.damage"
        class="power-card__summary"
      >
        <span v-if="p.attackBonus !== undefined">
          Attack <b>d20 {{ signed(p.attackBonus) }}</b>
          <span v-if="p.attack"> vs {{ p.attack.vs }}</span>
        </span>
        <span v-if="p.damage">
          · Hit
          <b
            >{{ p.damage.dice.count }}d{{ p.damage.dice.sides
            }}{{ p.damage.flat ? ` ${signed(p.damage.flat)}` : "" }}</b
          >
          damage
        </span>
      </div>
      <dl class="power-card__sections">
        <div v-for="(section, i) in p.sections" :key="i" class="pc-section">
          <dt>{{ section.label }}</dt>
          <dd>
            <template v-for="(part, j) in section.parts">
              <span
                v-if="part.label"
                :key="j"
                class="pc-num"
                :title="`${part.text} = ${part.value}`"
                >{{ part.label }}
                <b>{{ part.signed ? signed(part.value) : part.value }}</b></span
              >
              <template v-else>{{ part.text }}</template>
            </template>
          </dd>
        </div>
      </dl>
      <AttackRoller
        v-if="rollable && p.attackBonus !== undefined && index >= 0"
        :char="char"
        :item="rollItem"
      />
    </template>
  </div>
</template>

<script>
import { describePower } from "../../config/encounter.js";
import AttackRoller from "./AttackRoller";

export default {
  components: { AttackRoller },
  props: {
    char: { type: [Object, Array], required: true },
    text: { type: String, default: "" },
    source: { type: String, default: "" },
    compact: { type: Boolean, default: false },
    rollable: { type: Boolean, default: false },
  },
  computed: {
    p() {
      return describePower(this.char, this.text);
    },
    // its place among the powers the server lets you roll
    index() {
      return ((this.char.derived || {}).powers || [])
        .filter((p) => p.kind !== "Critical")
        .findIndex((p) => p.text === this.text);
    },
    rollItem() {
      return {
        ...this.p,
        vs: this.p.attack && this.p.attack.vs,
        command: { source: "power", index: this.index },
      };
    },
    frequencyLabel() {
      return { "at-will": "At-Will", encounter: "Encounter", daily: "Daily" }[
        this.p.frequency
      ];
    },
  },
  methods: {
    signed: (n) => (n >= 0 ? `+${n}` : `${n}`),
  },
};
</script>

<style>
/* --gw-* colors: the dark looks set them where this sits on a dark card */
.power-card {
  text-align: left;
  color: var(--gw-ink, rgba(0, 0, 0, 0.87));
  font-size: 14px;
  line-height: 1.45;
}
.power-card__plain {
  font-size: 15px;
}
.power-card__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}
.power-card__name {
  font-size: 17px;
  font-weight: 800;
  letter-spacing: 0.3px;
  color: var(--gw-title, #1a237e);
}
.compact .power-card__name {
  font-size: 15px;
}
.pc-tag {
  font-size: 11px;
  font-weight: bold;
  text-transform: uppercase;
  padding: 1px 8px;
  border-radius: 10px;
  background: #eceff1;
  color: #455a64;
}
.pc-tag.at-will {
  background: #2e7d32;
  color: white;
}
.pc-tag.encounter {
  background: #c62828;
  color: white;
}
.pc-tag.daily {
  background: #000;
  color: white;
}
.pc-tag.source {
  background: #e1f5fe;
  color: #01579b;
}
.power-card__meta {
  color: var(--gw-muted, #546e7a);
  font-size: 13px;
  margin: 2px 0 4px;
}
.power-card__summary {
  display: inline-block;
  background: #fff3e0;
  border-left: 3px solid #ef6c00;
  padding: 2px 8px;
  margin-bottom: 6px;
  color: #bf360c;
}
.power-card__sections {
  margin: 0;
}
.pc-section {
  display: grid;
  grid-template-columns: 82px 1fr;
  gap: 8px;
  padding: 3px 0;
  border-top: 1px solid var(--gw-line, #eceff1);
}
.pc-section dt {
  font-size: 11px;
  font-weight: bold;
  text-transform: uppercase;
  color: var(--gw-label, #0277bd);
  padding-top: 2px;
}
.pc-section dd {
  margin: 0;
}
.pc-num {
  display: inline-block;
  padding: 0 5px;
  border-radius: 4px;
  background: #ede7f6;
  color: #4527a0;
  font-size: 12px;
  white-space: nowrap;
}
.pc-num b {
  font-size: 13px;
}
</style>
