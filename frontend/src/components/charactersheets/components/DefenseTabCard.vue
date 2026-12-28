<template>
  <v-card-text class="defense-tab">
    <!-- The four defenses (p.28, 32) -->
    <div class="defense-tiles">
      <div v-for="row in rows" :key="row.key" class="defense-tile">
        <div class="defense-tile__top">
          <div class="defense-tile__value">{{ row.total }}</div>
          <div>
            <div class="defense-tile__name">{{ info[row.key].name }}</div>
            <div class="caption">{{ info[row.key].against }}</div>
          </div>
        </div>
        <div class="breakdown">
          <span
            v-for="(p, i) in row.parts"
            :key="i"
            class="part"
            :title="p.note"
          >
            <b>{{ i ? signed(p.value) : p.value }}</b> {{ p.label }}
            <i v-if="p.note">({{ p.note }})</i>
          </span>
        </div>
      </div>
    </div>

    <!-- Other combat numbers -->
    <div class="stat-row">
      <div class="stat">
        <b>{{ speed }}</b
        ><span>Speed</span>
      </div>
      <div class="stat">
        <b>{{ signed(init) }}</b
        ><span>Initiative</span>
      </div>
      <div class="stat">
        <b>{{ saves ? `d20 ${signed(saves)}` : "d20" }}</b
        ><span>Saving throws (10+)</span>
      </div>
      <div class="stat">
        <b>{{ bloodiedAt }}</b
        ><span>Bloodied / second wind</span>
      </div>
    </div>

    <!-- Armor from the Gear tab (p.73) -->
    <section class="defense-section">
      <h4>Armor</h4>
      <div v-if="!worn.length" class="caption">
        No armor equipped: AC adds your better of DEX/INT. Equip armor on the
        Gear tab.
      </div>
      <div v-for="g in worn" :key="g.id" class="armor-item">
        <span class="armor-bonus">+{{ g.ac_bonus }}</span>
        <div>
          <b>{{ g.name }}</b>
          <span class="tag">{{ armorNames[g.armor_type] }}</span>
          <div class="caption">{{ armorRule[g.armor_type] }}</div>
        </div>
      </div>
      <div v-if="unused.length" class="caption unused">
        Carried but not equipped: {{ unused.map((g) => g.name).join(", ") }}
      </div>
      <div v-if="overlap" class="caption warn">
        Only your best armor and best shield count (p.73).
      </div>
    </section>

    <!-- Resistances and vulnerabilities from traits -->
    <section
      v-if="t.resist.length || t.vulnerable.length"
      class="defense-section"
    >
      <h4>Resistances</h4>
      <div class="chips">
        <span v-for="(r, i) in t.resist" :key="`r${i}`" class="chip resist">
          Resist {{ r.amount }}
          {{
            r.type === "chosen" ? "(a type you pick each encounter)" : r.type
          }}
          <i v-if="r.when">· {{ r.when }}</i>
        </span>
        <span
          v-for="(v, i) in t.vulnerable"
          :key="`v${i}`"
          class="chip vulnerable"
        >
          Vulnerable {{ v.amount }} {{ v.type }}
          <i v-if="v.when">· {{ v.when }}</i>
        </span>
      </div>
    </section>

    <!-- Origin traits, grouped by origin (pp.35-57) -->
    <section class="defense-section">
      <h4>Origin traits</h4>
      <div class="origins">
        <div v-for="o in origins" :key="o.name" class="origin-traits">
          <div class="origin-traits__name">
            {{ o.name }}
            <span class="caption">{{ o.role }}</span>
          </div>
          <div v-for="(trait, i) in o.traits" :key="i" class="trait">
            <span>{{ trait.text }}</span>
            <span v-if="trait.situation" class="tag situational">
              toggle in encounters: {{ trait.situation.toLowerCase() }}
            </span>
            <span v-else-if="trait.applied" class="tag applied">applied</span>
          </div>
        </div>
      </div>
    </section>
  </v-card-text>
</template>

<script>
import {
  defenseBreakdown,
  speedOf,
  initiativeMod,
  traits,
  traitRules,
  ARMOR_TABLE,
  SITUATIONS,
} from "../../../config/encounter.js";
import { bloodied } from "../../../config/config.js";

export default {
  props: ["char"],
  data() {
    return {
      // what each defense protects against (p.28)
      info: {
        AC: {
          name: "Armor Class",
          against: "Physical blows, through agility or armor",
        },
        FORT: { name: "Fortitude", against: "Attacks on your health and body" },
        REF: { name: "Reflex", against: "Attacks you can dodge" },
        WILL: { name: "Will", against: "Mental attacks" },
      },
      armorNames: Object.fromEntries(
        Object.entries(ARMOR_TABLE).map(([k, a]) => [k, a.name])
      ),
      armorRule: {
        light: "Still adds your DEX/INT to AC.",
        heavy: "No DEX/INT to AC, and -1 speed.",
        shield: "Takes one hand.",
      },
    };
  },
  computed: {
    rows() {
      return defenseBreakdown(this.char);
    },
    t() {
      return traits(this.char);
    },
    speed() {
      return speedOf(this.char);
    },
    init() {
      return initiativeMod(this.char);
    },
    saves() {
      return this.t.saves;
    },
    bloodiedAt() {
      return this.char.lvl ? bloodied(this.char) : 0;
    },
    armorGear() {
      return (this.char.gear || []).filter((g) => ARMOR_TABLE[g.armor_type]);
    },
    worn() {
      return this.armorGear.filter((g) => g.equipped);
    },
    unused() {
      return this.armorGear.filter((g) => !g.equipped);
    },
    // more than one armor or shield worn: only the best of each counts
    overlap() {
      const shields = this.worn.filter((g) => g.armor_type === "shield");
      return shields.length > 1 || this.worn.length - shields.length > 1;
    },
    // each origin's traits, tagged when the app applies them automatically
    // or when they need an encounter toggle
    origins() {
      const tag = (text) => {
        const rules = traitRules({ defense1: text });
        const situational = rules.conditional.find((c) => SITUATIONS[c.when]);
        const t = traits({ defense1: text });
        const applied =
          rules.conditional.length ||
          rules.noCA.length ||
          rules.immune.length ||
          t.resist.length ||
          t.vulnerable.length ||
          t.saves ||
          t.initiative ||
          t.speed.length ||
          Object.keys(rules).some(
            (k) =>
              ![
                "situations",
                "noCA",
                "immune",
                "notes",
                "conditional",
              ].includes(k)
          ) ||
          /^(AC|Fort|Ref|Will)\b/i.test(text);
        return {
          text,
          situation: situational ? SITUATIONS[situational.when] : "",
          applied,
        };
      };
      return [
        {
          name: this.char.origin1_first,
          role: "primary",
          fields: ["defense1", "defense_ability1"],
        },
        {
          name: this.char.origin2_second,
          role: "secondary",
          fields: ["defense2", "defense_ability2"],
        },
      ].map((o) => ({
        ...o,
        traits: o.fields
          .map((f) => this.char[f])
          .filter(Boolean)
          .map(tag),
      }));
    },
  },
  methods: {
    signed: (n) => (n >= 0 ? `+${n}` : `${n}`),
  },
};
</script>

<style>
.defense-tab {
  text-align: left;
}
.defense-tiles {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 10px;
}
@media (max-width: 480px) {
  .defense-tiles {
    grid-template-columns: 1fr;
  }
}
.defense-tile {
  padding: 10px 12px;
  border-radius: 8px;
  background: linear-gradient(160deg, #ede7f6, #f8f6fc);
  border: 1px solid #d1c4e9;
  color: #263238;
}
.defense-tile__top {
  display: flex;
  align-items: center;
  gap: 12px;
}
.defense-tile__value {
  font-size: 40px;
  font-weight: 800;
  line-height: 1;
  color: #311b92;
  min-width: 54px;
  text-align: center;
}
.defense-tile__name {
  font-size: 16px;
  font-weight: bold;
  color: #4527a0;
}
.breakdown {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 8px;
}
.breakdown .part {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 8px;
  background: white;
  color: #455a64;
  border: 1px solid #e0e0e0;
}
.stat-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
  gap: 10px;
  margin: 12px 0;
}
.stat {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 8px;
  border-radius: 8px;
  background: #e1f5fe;
  color: #263238;
}
.stat b {
  font-size: 22px;
  color: #01579b;
}
.stat span {
  font-size: 12px;
  color: #455a64;
  text-align: center;
}
.defense-section {
  margin-top: 16px;
}
.defense-section h4 {
  color: #0277bd;
  font-size: 12px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  margin-bottom: 6px;
}
.armor-item {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 6px;
}
.armor-bonus {
  font-size: 20px;
  font-weight: 800;
  color: #311b92;
  min-width: 40px;
  text-align: center;
}
.defense-tab .tag {
  display: inline-block;
  font-size: 10px;
  font-weight: bold;
  text-transform: uppercase;
  padding: 0 6px;
  margin-left: 6px;
  border-radius: 8px;
  background: #eceff1;
  color: #455a64;
}
.defense-tab .tag.applied {
  background: #e8f5e9;
  color: #2e7d32;
}
.defense-tab .tag.situational {
  background: #fff3e0;
  color: #e65100;
}
.unused {
  margin-top: 4px;
}
.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.chip {
  font-size: 13px;
  font-weight: bold;
  padding: 2px 10px;
  border-radius: 12px;
}
.chip.resist {
  background: #e8f5e9;
  color: #1b5e20;
}
.chip.vulnerable {
  background: #ffebee;
  color: #b71c1c;
}
.origins {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 10px;
}
.origin-traits {
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid #e3e8ec;
  background: #fafbfc;
  color: #263238;
}
.origin-traits__name {
  font-size: 16px;
  font-weight: 800;
  color: #1a237e;
  margin-bottom: 4px;
}
.trait {
  font-size: 14px;
  padding: 4px 0;
  border-top: 1px solid #eceff1;
}
.defense-tab .warn {
  color: #c62828;
}
</style>
