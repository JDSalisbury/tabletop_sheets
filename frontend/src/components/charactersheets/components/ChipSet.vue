<template>
  <div>
    <Chip
      v-for="(value, label) in stats"
      :key="label"
      color="deep-purple"
      textColor="white"
      avatarClassColor="deep-purple darken-4"
      :text="label"
      :avatar="value"
    />
    <div v-if="notes.length" class="trait-notes">
      <span v-for="note in notes" :key="note">{{ note }}</span>
    </div>
  </div>
</template>

<script>
import Chip from "../../vuetify/chip";
import {
  defenses,
  initiativeMod,
  speedOf,
  traits,
  armorOf,
  SITUATIONS,
  carrying,
} from "../../../config/encounter.js";

export default {
  props: ["char"],
  components: {
    Chip,
  },
  computed: {
    // numbers from origin traits and armor that aren't chips
    notes() {
      const t = traits(this.char);
      const armor = armorOf(this.char);
      const signed = (n) => (n >= 0 ? `+${n}` : `${n}`);
      const describe = (c) =>
        [
          c.attack && `${signed(c.attack)} attack`,
          ...Object.entries(c.defenses || {}).map(
            ([k, v]) => `${signed(v)} ${k}`
          ),
          c.saves && `${signed(c.saves)} saves`,
        ]
          .filter(Boolean)
          .join(", ") + " while";
      return [
        armor.name &&
          `${armor.name} +${armor.armor}${
            armor.type === "heavy" ? " (heavy)" : ""
          }`,
        armor.shield && `Shield +${armor.shield}`,
        t.saves && `Saving throws ${signed(t.saves)}`,
        ...t.resist.map(
          (r) => `Resist ${r.amount} ${r.type}${r.when ? ` (${r.when})` : ""}`
        ),
        ...t.vulnerable.map(
          (v) =>
            `Vulnerable ${v.amount} ${v.type}${v.when ? ` (${v.when})` : ""}`
        ),
        // situational trait bonuses (applied in the encounter when toggled)
        ...t.rules.conditional
          .filter((c) => SITUATIONS[c.when])
          .map((c) => `${describe(c)} ${SITUATIONS[c.when].toLowerCase()}`),
        ...t.rules.notes,
        // p.77: more than your normal load slows you
        carrying(this.char).status !== "ok" &&
          !t.ignoreHeavy &&
          `Heavy load (${carrying(this.char).total} lb): slowed`,
      ].filter(Boolean);
    },
    stats() {
      return {
        ...defenses(this.char),
        Speed: speedOf(this.char),
        Initiative: initiativeMod(this.char),
      };
    },
  },
};
</script>

<style>
.trait-notes {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 6px;
  margin-top: 4px;
}
.trait-notes span {
  font-size: 12px;
  font-weight: bold;
  padding: 1px 8px;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.85);
  color: #311b92;
}
</style>
