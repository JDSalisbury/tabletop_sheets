<template>
  <v-card-text class="powers-tab">
    <section>
      <h4>Basic attacks · at-will (p.76)</h4>
      <div v-for="basic in basics" :key="basic.name" class="power-block">
        <div class="power-card__name">{{ basic.name }}</div>
        <div class="power-card__summary">
          Attack <b>d20 {{ signed(basic.attackBonus) }}</b> vs AC · Hit
          <b
            >{{ basic.damage.dice.count }}d{{ basic.damage.dice.sides }}
            {{ signed(basic.damage.flat) }}</b
          >
          damage
        </div>
        <div class="caption">{{ basic.text }}</div>
        <AttackRoller :char="char" :item="basic" />
      </div>
    </section>

    <section>
      <h4>Level 1 · Novice powers</h4>
      <PowerCard
        :char="char"
        :text="char.novice_1"
        class="power-block"
        rollable
      />
      <PowerCard
        :char="char"
        :text="char.novice_2"
        class="power-block"
        rollable
      />
    </section>

    <section
      v-for="slot in slots"
      :key="slot.key"
      :class="{ locked: slot.locked }"
    >
      <h4>
        Level {{ slot.level }} · {{ slot.name }}
        <span v-if="slot.locked" class="caption">(locked)</span>
      </h4>

      <!-- a pick the character is high enough for but never made -->
      <div v-if="slot.pending">
        <p class="caption">
          Choose one. You get the other at level {{ slot.pick.second }}.
        </p>
        <v-radio-group v-model="choices[slot.key]" class="mt-0">
          <v-radio
            v-for="option in slot.pick.options"
            :key="option"
            :value="char[option]"
            color="light-blue darken-3"
          >
            <PowerCard slot="label" :char="char" :text="char[option]" compact />
          </v-radio>
        </v-radio-group>
        <v-btn
          v-if="choices[slot.key]"
          small
          color="light-blue darken-3"
          :dark="!busy()"
          :disabled="busy()"
          @click="choose(slot)"
        >
          Save choice
        </v-btn>
      </div>
      <PowerCard
        v-else-if="slot.text"
        :char="char"
        :text="slot.text"
        class="power-block"
        rollable
      />
      <div v-else class="caption">
        {{
          slot.locked
            ? "Unlocks at level " + slot.level
            : "Chosen after your level " + slot.pick.first + " pick"
        }}
      </div>
    </section>

    <section :class="{ locked: lvl < 10 }">
      <h4>
        Level 10 · Uber feature
        <span v-if="lvl < 10" class="caption">(locked)</span>
      </h4>
      <div v-if="char.uber_feature" class="power">{{ char.uber_feature }}</div>
      <div v-else-if="lvl >= 10">
        <p class="caption">Choose one.</p>
        <v-radio-group v-model="uber" class="mt-0">
          <v-radio
            v-for="option in uberFeatures"
            :key="option"
            :value="option"
            color="light-blue darken-3"
          >
            <div slot="label" class="power">{{ option }}</div>
          </v-radio>
        </v-radio-group>
        <v-btn
          v-if="uber"
          small
          color="light-blue darken-3"
          :dark="!busy()"
          :disabled="busy()"
          @click="$emit('save', { uber_feature: uber })"
        >
          Save choice
        </v-btn>
      </div>
      <ul v-else>
        <li v-for="uber in uberFeatures" :key="uber">{{ uber }}</li>
      </ul>
    </section>
  </v-card-text>
</template>

<script>
import { mapActions, mapGetters } from "vuex";
import { POWER_PICKS, pickPatch } from "../../config/config.js";
import PowerCard from "./PowerCard";
import AttackRoller from "./AttackRoller";

export default {
  props: ["char"],
  inject: ["busy"],
  components: { PowerCard, AttackRoller },
  data() {
    return { choices: {}, uber: null };
  },
  computed: {
    ...mapGetters(["gammaRules"]),
    uberFeatures() {
      return (this.gammaRules || {}).UBER_FEATURES || [];
    },
    basics() {
      return ((this.char.derived || {}).basic_attacks || []).map((b, i) => ({
        ...b,
        command: { source: "basic", index: i },
      }));
    },
    lvl() {
      return Number(this.char.lvl) || 1;
    },
    // one entry per unlock, in level order
    slots() {
      return POWER_PICKS.flatMap((pick) => {
        const firstChoice = this.char[pick.fields[0]];
        const other =
          firstChoice &&
          pick.options.map((o) => this.char[o]).find((t) => t !== firstChoice);
        return [
          {
            key: pick.fields[0],
            level: pick.first,
            name: pick.name,
            pick,
            locked: this.lvl < pick.first,
            pending: this.lvl >= pick.first && !firstChoice,
            text: firstChoice,
          },
          {
            key: pick.fields[1],
            level: pick.second,
            name: "Second " + pick.name.toLowerCase(),
            pick,
            locked: this.lvl < pick.second,
            pending: false,
            text:
              this.lvl >= pick.second
                ? this.char[pick.fields[1]] || other
                : null,
          },
        ];
      }).sort((a, b) => a.level - b.level);
    },
  },
  created() {
    this.fetchGammaRules();
  },
  methods: {
    ...mapActions(["fetchGammaRules"]),
    signed: (n) => (n >= 0 ? `+${n}` : `${n}`),
    choose(slot) {
      this.$emit(
        "save",
        pickPatch(this.char, slot.pick, this.choices[slot.key], this.lvl)
      );
    },
  },
};
</script>

<style>
.powers-tab {
  text-align: left;
}
.powers-tab section {
  margin-bottom: 16px;
}
.powers-tab h4 {
  margin-bottom: 6px;
  color: var(--gw-label, #0277bd);
  font-size: 12px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}
.powers-tab .power-block {
  background: #fafbfc;
  border: 1px solid #e3e8ec;
  border-radius: 6px;
  padding: 10px 12px;
  margin-bottom: 8px;
  color: #263238;
  /* a pale box: the cards inside keep their dark colors */
  --gw-ink: initial;
  --gw-title: initial;
  --gw-muted: initial;
  --gw-label: initial;
  --gw-line: initial;
}
.powers-tab .v-radio {
  align-items: flex-start;
  margin-bottom: 10px;
}
.powers-tab .locked {
  opacity: 0.5;
}
.powers-tab ul {
  padding-left: 20px;
}
</style>
