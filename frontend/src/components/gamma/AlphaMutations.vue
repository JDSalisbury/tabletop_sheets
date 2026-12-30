<template>
  <div class="alpha">
    <div class="omega__bar">
      <v-btn
        small
        color="deep-purple darken-1"
        :dark="hasEmpty && !offer && !busy()"
        :disabled="!hasEmpty || !!offer || busy()"
        @click="drawAll"
      >
        <v-icon left small>style</v-icon>Draw readied cards
      </v-btn>
      <span class="caption">
        {{
          deckReadyNow
            ? `Drawing from your deck (${undrawn} left)`
            : "Drawing from the GM's deck"
        }}
      </span>
    </div>
    <!-- a Doppelganger's two cards, waiting for the pick (p.38) -->
    <div v-if="offer" class="alpha-offer">
      <p class="alpha-offer__title">
        Alpha {{ offer.slot + 1 }}: keep one of these cards (p.38).
      </p>
      <div class="alpha-cards">
        <div v-for="(card, pick) in offer.cards" :key="pick" class="alpha-card">
          <span class="caption">
            {{ card.source === "deck" ? "Your deck" : "GM's deck" }}
          </span>
          <strong>{{ card.name }}</strong>
          <div class="alpha-card__facts">{{ facts(card) }}</div>
          <div class="alpha-card__foot">
            <button
              type="button"
              class="overcharge"
              :disabled="busy()"
              :aria-label="`Keep ${card.name}`"
              @click="keepOffered(pick)"
            >
              Keep
            </button>
          </div>
        </div>
      </div>
    </div>
    <div class="alpha-cards">
      <div
        v-for="(card, i) in cards"
        :key="i"
        class="alpha-card"
        :class="{ used: card.used, empty: !card.name }"
      >
        <div class="alpha-card__head">
          <span class="caption">
            Alpha {{ i + 1 }}
            <span v-if="card.energy">· {{ card.energy }}</span>
            <span v-if="card.source === 'deck'">· your deck</span>
          </span>
          <v-icon v-if="card.used" small dark>check_circle</v-icon>
        </div>
        <input
          v-model="card.name"
          :readonly="busy()"
          class="alpha-card__name"
          placeholder="Card name"
          @change="save"
        />
        <textarea
          v-model="card.text"
          :readonly="busy()"
          class="alpha-card__text"
          rows="4"
          placeholder="Paste the card's power (optional) to add it to your actions"
          @change="save"
        ></textarea>
        <div v-if="card.keywords" class="alpha-card__facts">
          {{ card.keywords }}
        </div>
        <div class="alpha-card__foot">
          <span v-if="!card.name && card.discarded" class="caption">
            Discarded; redraws at the next refresh
          </span>
          <button
            v-else-if="!card.name"
            type="button"
            class="overcharge"
            :disabled="!!offer || busy()"
            @click="drawOne(i)"
          >
            Draw
          </button>
          <button
            v-else
            type="button"
            class="overcharge"
            title="Rolled a natural 1? Discard this card and draw a new one from the GM's deck (p.68)"
            :disabled="!!offer || busy()"
            @click="flux(i)"
          >
            Alpha flux
          </button>
          <label v-if="card.name">
            <input
              v-model="card.used"
              type="checkbox"
              :disabled="busy()"
              @change="save"
            />
            Power used
          </label>
          <button
            v-if="card.name && !card.overcharged"
            type="button"
            class="overcharge"
            :title="`d20${
              overcharge(card) ? ' +2 (primary origin source)' : ''
            }; you can overcharge a power only once (p.68)`"
            :disabled="busy()"
            @click="overchargeRoll(card)"
          >
            Overcharge{{ overcharge(card) ? " +2" : "" }}
          </button>
          <span v-else-if="card.overcharged" class="caption">Overcharged</span>
          <label v-if="canKeep && card.name">
            <input
              v-model="card.keep"
              type="checkbox"
              :disabled="busy()"
              @change="keepOnly(i)"
            />
            Keep (Uber)
          </label>
        </div>
      </div>
    </div>

    <!-- The player's own Alpha deck (p.67) -->
    <DeckManager
      v-if="manage"
      :owned="owned"
      :catalog="alphaCatalog"
      :page="67"
      :facts="facts"
      :to-owned="ownedAlpha"
      :no-rebuild="!!offer"
      @change="setOwned"
      @rebuild="rebuild"
    />
  </div>
</template>

<script>
import { mapActions, mapGetters } from "vuex";
import { UBER_FEATURES } from "../../config/config.js";
import { deckOf, deckReady, ownedAlpha } from "./deck.js";
import DeckManager from "./DeckManager";
import { d20, describePower, overchargeBonus } from "../../config/encounter.js";

export default {
  components: { DeckManager },
  inject: ["run", "busy"],
  props: {
    char: { type: [Object, Array], required: true },
    // the sheet's tab manages the deck; the encounter only draws and uses
    manage: { type: Boolean, default: false },
  },
  data() {
    return { cards: [], owned: [] };
  },
  computed: {
    ...mapGetters(["alphaCatalog", "gammaRules"]),
    offer() {
      return (this.char.derived || {}).alpha_offer;
    },
    hasEmpty() {
      return this.cards.some((c) => !c.name && !c.discarded);
    },
    deckReadyNow() {
      return deckReady(this.owned);
    },
    undrawn() {
      return deckOf(this.owned).filter((c) => !c.drawn).length;
    },
    slots() {
      const rows = (this.gammaRules || {}).ADVANCEMENT || [];
      const row = rows.find((r) => r.level === Number(this.char.lvl));
      return row ? row.alpha : 1;
    },
    // Uber feature 3: keep one readied card at the end of an encounter
    canKeep() {
      return this.char.uber_feature === UBER_FEATURES[2];
    },
  },
  watch: {
    "char.alpha_mutations": { handler: "load", immediate: true },
    "char.alpha_cards": {
      immediate: true,
      handler(list) {
        this.owned = (list || []).map((c) => ({ ...c }));
      },
    },
    slots: "load",
  },
  created() {
    this.fetchAlphaCatalog();
    this.fetchGammaRules();
  },
  methods: {
    ...mapActions(["fetchAlphaCatalog", "fetchGammaRules"]),
    ownedAlpha,
    facts(c) {
      return [c.energy, c.keywords].filter(Boolean).join(" · ");
    },
    setOwned(list) {
      this.owned = list;
      this.save();
    },
    async command(name, body) {
      const r = await this.run(name, body, "alpha");
      if (r.ok && r.log) this.$emit("log", r.log.text, r.log.kind);
    },
    drawAll() {
      return this.command("alpha-fills", {});
    },
    drawOne(i) {
      return this.command("alpha-draws", { index: i });
    },
    flux(i) {
      return this.command("alpha-fluxes", { index: i });
    },
    // the reply's character carries the next offer, if any
    keepOffered(pick) {
      return this.command("alpha-keeps", { slot: this.offer.slot, pick });
    },
    // the server rebuilds only as part of a refresh (p.67, step 6)
    rebuild() {
      if (
        confirm(
          "Rebuild your deck? As at an extended rest: your readied cards are discarded and new ones drawn (p.67)."
        )
      )
        this.command("alpha-refreshes", { rebuild: true });
    },
    load() {
      const saved = this.char.alpha_mutations || [];
      this.cards = Array.from({ length: this.slots }, (_, i) => ({
        name: "",
        text: "",
        used: false,
        keep: false,
        overcharged: false,
        ...saved[i],
      }));
    },
    overcharge(card) {
      return overchargeBonus(
        this.char,
        describePower(this.char, card.text || "").keywords
      );
    },
    overchargeRoll(card) {
      const roll = d20();
      const bonus = this.overcharge(card);
      card.overcharged = true;
      this.save();
      this.$emit(
        "log",
        `Overcharge ${card.name}: ${roll + bonus}${
          bonus ? ` (d20 ${roll} +${bonus})` : ""
        }. Usually 10+ boosts the power and 9 or lower backfires; check the card (p.68).`,
        roll + bonus >= 10 ? "heal" : "crit"
      );
      if (roll === 1)
        this.$emit(
          "log",
          "Natural 1: Alpha flux! After this action, press Alpha flux on one readied card to swap it for a GM draw (p.68).",
          "flux"
        );
    },
    keepOnly(index) {
      this.cards.forEach((c, i) => i !== index && (c.keep = false));
      this.save();
    },
    save() {
      this.$emit("save", {
        alpha_mutations: this.cards,
        alpha_cards: this.owned,
      });
    },
  },
};
</script>

<style>
.alpha {
  text-align: left;
}
.alpha-offer {
  margin: 8px 0 16px;
  padding: 10px;
  border: 2px dashed currentColor;
  border-radius: 10px;
}
.alpha-offer__title {
  font-weight: bold;
  margin-bottom: 8px;
}
.alpha-offer .alpha-card {
  min-height: 0;
}
.alpha-offer strong {
  font-size: 18px;
}
.alpha-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 12px;
}
.alpha-card {
  display: flex;
  flex-direction: column;
  min-height: 190px;
  padding: 10px;
  border-radius: 10px;
  background: linear-gradient(160deg, #5e35b1, #311b92);
  color: white;
  text-align: left;
  box-shadow: 0 3px 8px rgba(0, 0, 0, 0.3);
  transition: opacity 0.2s;
}
.alpha-card.empty {
  background: repeating-linear-gradient(
    45deg,
    #ede7f6,
    #ede7f6 10px,
    #e1d8f1 10px,
    #e1d8f1 20px
  );
  color: #4527a0;
  box-shadow: none;
  border: 2px dashed #9575cd;
}
.alpha-card.used {
  opacity: 0.55;
}
.alpha-card__head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.alpha-card input.alpha-card__name,
.alpha-card textarea {
  width: 100%;
  color: inherit;
  background: transparent;
  border: none;
  outline: none;
  resize: none;
}
.alpha-card input.alpha-card__name {
  font-size: 18px;
  font-weight: bold;
  margin: 4px 0 6px;
  border-bottom: 1px solid currentColor;
}
.alpha-card textarea {
  flex: 1;
  font-size: 12px;
}
.alpha-card ::placeholder {
  color: inherit;
  opacity: 0.6;
}
.alpha-card__facts {
  font-size: 11px;
  opacity: 0.85;
  margin-bottom: 4px;
}
.alpha-card__foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  font-size: 12px;
}
.alpha-card .overcharge {
  padding: 2px 8px;
  border-radius: 10px;
  background: #ffca28;
  color: #311b92;
  font-weight: bold;
}
</style>
