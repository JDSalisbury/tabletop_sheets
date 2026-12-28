<template>
  <div class="omega">
    <!-- Found a cache (p.70) -->
    <div class="omega__bar">
      <v-btn small color="teal darken-2" dark @click="foundCache">
        <v-icon left small>casino</v-icon>Found a cache: Omega check
      </v-btn>
      <v-btn
        v-if="manage"
        small
        flat
        :disabled="!canBlindDraw"
        :title="blindTitle"
        @click="drawOwnDirect"
      >
        <v-icon left small>style</v-icon>Blind draw from my deck
      </v-btn>
      <span class="caption">
        Deck {{ deck.length }}/{{ deckSize
        }}{{ deckReadyNow ? " · ready" : "" }}
      </span>
    </div>

    <!-- Readied cards: any number, each works once per encounter -->
    <h4 class="omega__heading">Readied</h4>
    <div class="omega-cards">
      <div
        v-for="(card, i) in cards"
        :key="i"
        class="omega-card"
        :class="{ used: card.used, salvaged: card.salvaged }"
      >
        <div class="omega-card__head">
          <span class="caption">{{ card.origin || "Omega Tech" }}</span>
          <v-btn icon small dark title="Discard" @click="discard(i)">
            <v-icon small>close</v-icon>
          </v-btn>
        </div>
        <input
          v-model="card.name"
          class="omega-card__name"
          placeholder="Card name"
          @change="save"
        />
        <div
          v-if="card.slot || card.salvage_level != null"
          class="omega-card__facts"
        >
          {{ card.slot }}
          <span v-if="card.salvage_level != null"
            >· salvage at level {{ card.salvage_level }}</span
          >
          <span v-else-if="card.card_id">· no salvage</span>
        </div>
        <textarea
          v-model="card.text"
          rows="3"
          placeholder="Type the card's power from your card to add it to your encounter actions"
          @change="save"
        ></textarea>
        <div class="omega-card__foot">
          <label>
            <input v-model="card.used" type="checkbox" @change="save" />
            Used this encounter
          </label>
          <label :title="salvageTitle(card)">
            <input
              v-model="card.salvaged"
              type="checkbox"
              :disabled="!salvageAllowed(card) && !card.salvaged"
              @change="save"
            />
            Salvaged
          </label>
        </div>
      </div>
      <button type="button" class="omega-card add" @click="addBlank">
        + Ready a card by hand
      </button>
    </div>

    <!-- The player's own deck and collection (p.69) -->
    <DeckManager
      v-if="manage"
      :owned="owned"
      :catalog="omegaCatalog"
      :readied="cards"
      :facts="facts"
      :to-owned="ownedFrom"
      @change="setOwned"
    />

    <!-- A new card from a cache -->
    <v-dialog v-model="dialog" max-width="520">
      <v-card class="omega-dialog">
        <v-card-title class="headline">
          {{ check.roll ? `Omega check: ${check.roll}` : "Blind draw" }}
        </v-card-title>
        <v-card-text>
          <template v-if="!drawn">
            <p>
              {{
                check.ownDeckAllowed
                  ? "10 or higher: draw from your own deck or the Game Master's (p.70)."
                  : "9 or lower: you draw from the Game Master's deck (p.70)."
              }}
            </p>
            <div class="omega-dialog__choices">
              <v-btn
                v-if="check.ownDeckAllowed"
                color="teal darken-2"
                :dark="canBlindDraw"
                :disabled="!canBlindDraw"
                :title="blindTitle"
                @click="drawOwn"
              >
                Blind draw from my deck
              </v-btn>
              <v-btn color="teal darken-2" dark @click="drawGM">
                Draw from the GM's deck
              </v-btn>
            </div>
          </template>

          <template v-else>
            <div class="drawn-card">
              <div class="caption">
                {{ drawn.origin }} · {{ drawn.set || "your deck" }}
              </div>
              <h3>{{ drawn.name }}</h3>
              <div class="caption">
                {{ drawn.slot }}
                <span v-if="drawn.salvage_level != null"
                  >· salvage at level {{ drawn.salvage_level }}</span
                >
                <span v-else>· no salvage</span>
              </div>
            </div>
            <p v-if="drawnFrom === 'deck'">
              Drawn blind from your deck and readied.
            </p>
            <template v-else>
              <p class="caption">
                A drawn card is readied (p.70). You can also keep it as one of
                your own cards.
              </p>
              <div class="omega-dialog__choices">
                <v-btn color="teal darken-2" dark @click="keep('ready')"
                  >Ready it now</v-btn
                >
                <v-btn
                  color="teal darken-2"
                  :dark="!deckFull && !blocker(drawn.name)"
                  :disabled="deckFull || !!blocker(drawn.name)"
                  :title="blocker(drawn.name)"
                  @click="keep('deck')"
                >
                  Add to my deck
                </v-btn>
                <v-btn flat @click="keep('collection')"
                  >Keep in my collection</v-btn
                >
                <v-btn flat @click="dialog = false">Give it back</v-btn>
              </div>
              <div v-if="deckFull" class="swap">
                <span class="caption">Deck full: swap it in for</span>
                <select v-model="swapOut">
                  <option value="">choose a card…</option>
                  <option v-for="c in deck" :key="c.uid" :value="c.uid">
                    {{ c.name }}
                  </option>
                </select>
                <v-btn
                  small
                  color="teal darken-2"
                  :dark="!!swapOut"
                  :disabled="!swapOut || !!swapBlocker"
                  :title="swapBlocker"
                  @click="keep('swap')"
                >
                  Swap
                </v-btn>
              </div>
            </template>
          </template>
        </v-card-text>
        <v-card-actions v-if="drawnFrom === 'deck'">
          <v-spacer></v-spacer>
          <v-btn flat @click="dialog = false">Done</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>

<script>
import { mapActions, mapGetters } from "vuex";
import {
  DECK_SIZE,
  deckOf,
  deckReady,
  deckBlocker,
  ownedFrom,
  readiedFrom,
  omegaCheck,
  drawFromGM,
  blindDraw,
  canSalvage,
} from "../../../config/omega.js";
import DeckManager from "./DeckManager";
import { traits } from "../../../config/encounter.js";

export default {
  components: { DeckManager },
  props: {
    char: { type: [Object, Array], required: true },
    // the sheet's Omega Tech tab manages the deck; the encounter only readies
    manage: { type: Boolean, default: false },
  },
  data() {
    return {
      cards: [],
      owned: [],
      deckSize: DECK_SIZE,
      dialog: false,
      check: { roll: 0, ownDeckAllowed: false },
      drawn: null,
      drawnFrom: "",
      swapOut: "",
    };
  },
  computed: {
    ...mapGetters(["omegaCatalog"]),
    deck() {
      return deckOf(this.owned);
    },
    deckReadyNow() {
      return deckReady(this.owned);
    },
    deckFull() {
      return this.deck.length >= DECK_SIZE;
    },
    canBlindDraw() {
      return this.deckReadyNow && !!blindDraw(this.owned, () => 0);
    },
    blindTitle() {
      if (!this.deckReadyNow) return `Your deck needs ${DECK_SIZE} cards first`;
      if (!blindDraw(this.owned, () => 0))
        return "Every card has been drawn; rebuild at an extended rest";
      return "Draw a random card from your own deck";
    },
    swapBlocker() {
      if (!this.swapOut || !this.drawn) return "";
      const without = this.owned.filter((c) => c.uid !== this.swapOut);
      return deckBlocker(without, this.drawn.name);
    },
    salvageBonus() {
      return this.char.lvl ? traits(this.char).rules.salvageLevel || 0 : 0;
    },
  },
  watch: {
    "char.omega_tech": {
      immediate: true,
      handler(list) {
        this.cards = (list || []).map((c) => ({
          text: "",
          used: false,
          salvaged: false,
          ...c,
        }));
      },
    },
    "char.omega_cards": {
      immediate: true,
      handler(list) {
        this.owned = (list || []).map((c) => ({ ...c }));
      },
    },
  },
  created() {
    this.fetchOmegaCatalog();
  },
  methods: {
    ...mapActions(["fetchOmegaCatalog"]),
    blocker(name) {
      return deckBlocker(this.owned, name);
    },
    salvageAllowed(card) {
      // hand-readied cards without catalog facts are left to the player
      return (
        !card.card_id || canSalvage(this.char.lvl, card, this.salvageBonus)
      );
    },
    salvageTitle(card) {
      if (!card.card_id)
        return "Salvaged items no longer need Omega Charge checks (p.70)";
      if (card.salvage_level == null) return "This card can't be salvaged";
      return canSalvage(this.char.lvl, card, this.salvageBonus)
        ? "Salvage it into a permanent item; no more Omega Charge checks (p.70)"
        : `Salvage needs level ${card.salvage_level}`;
    },
    foundCache() {
      this.check = omegaCheck();
      this.drawn = null;
      this.drawnFrom = "";
      this.swapOut = "";
      this.dialog = true;
      this.$emit("log", `Omega check: ${this.check.roll}.`, "roll");
    },
    drawGM() {
      this.drawn = drawFromGM(this.omegaCatalog);
      this.drawnFrom = "gm";
      this.dialog = true;
    },
    // from the toolbar: no Omega check involved
    drawOwnDirect() {
      this.check = { roll: 0, ownDeckAllowed: true };
      this.drawOwn();
    },
    drawOwn() {
      const card = blindDraw(this.owned);
      if (!card) return;
      this.owned = this.owned.map((c) =>
        c.uid === card.uid ? { ...c, drawn: true } : c
      );
      this.cards.push(readiedFrom(card, "deck", card.uid));
      this.drawn = card;
      this.drawnFrom = "deck";
      this.dialog = true;
      this.save();
      this.$emit("log", `Drew ${card.name} from your deck.`, "heal");
    },
    keep(where) {
      const card = this.drawn;
      if (where === "ready") this.cards.push(readiedFrom(card, "gm"));
      if (where === "deck") this.owned.push(ownedFrom(card, true));
      if (where === "collection") this.owned.push(ownedFrom(card, false));
      if (where === "swap") {
        this.owned = this.owned.map((c) =>
          c.uid === this.swapOut ? { ...c, in_deck: false } : c
        );
        this.owned.push(ownedFrom(card, true));
      }
      this.dialog = false;
      this.save();
      this.$emit(
        "log",
        `${card.name}: ${
          {
            ready: "readied",
            deck: "added to your deck",
            collection: "kept in your collection",
            swap: "swapped into your deck",
          }[where]
        }.`,
        "heal"
      );
    },
    ownedFrom,
    facts(c) {
      return [
        c.origin,
        c.slot,
        c.salvage_level != null ? `salvage ${c.salvage_level}` : "",
      ]
        .filter(Boolean)
        .join(" · ");
    },
    setOwned(list) {
      this.owned = list;
      this.save();
    },
    addBlank() {
      this.cards.push(readiedFrom({ name: "" }, "hand"));
      this.save();
    },
    discard(i) {
      if (this.cards[i].name && !confirm(`Discard ${this.cards[i].name}?`))
        return;
      this.cards.splice(i, 1);
      this.save();
    },
    save() {
      this.$emit("save", { omega_tech: this.cards, omega_cards: this.owned });
    },
  },
};
</script>

<style>
.omega {
  text-align: left;
}
.omega__bar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.omega__bar .v-btn {
  margin: 0;
}
.omega__heading {
  margin: 14px 0 6px;
  color: #00695c;
  font-size: 12px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}
.omega-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 12px;
}
.omega-card {
  display: flex;
  flex-direction: column;
  min-height: 170px;
  padding: 10px;
  border-radius: 10px;
  background: linear-gradient(160deg, #00897b, #004d40);
  color: white;
  box-shadow: 0 3px 8px rgba(0, 0, 0, 0.3);
}
.omega-card.used {
  opacity: 0.6;
}
.omega-card.salvaged {
  background: linear-gradient(160deg, #6d6258, #3a332c);
}
.omega-card.add {
  justify-content: center;
  align-items: center;
  background: #e0f2f1;
  color: #00695c;
  border: 2px dashed #4db6ac;
  box-shadow: none;
  font-weight: bold;
  cursor: pointer;
}
.omega-card__head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.omega-card__head .v-btn {
  margin: 0;
}
.omega-card input.omega-card__name,
.omega-card textarea {
  width: 100%;
  color: inherit;
  background: transparent;
  border: none;
  outline: none;
  resize: none;
}
.omega-card input.omega-card__name {
  font-size: 18px;
  font-weight: bold;
  border-bottom: 1px solid currentColor;
  margin-bottom: 4px;
}
.omega-card__facts {
  font-size: 11px;
  opacity: 0.85;
  margin-bottom: 4px;
}
.omega-card textarea {
  flex: 1;
  font-size: 12px;
}
.omega-card ::placeholder {
  color: inherit;
  opacity: 0.6;
}
.omega-card__foot {
  display: flex;
  gap: 12px;
  font-size: 12px;
}
.owned-list {
  display: grid;
  gap: 6px;
}
.owned {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 10px;
  border-left: 4px solid #00897b;
  background: rgba(0, 137, 123, 0.08);
}
.owned.drawn {
  opacity: 0.55;
}
.owned .v-btn {
  margin: 0;
}
.owned__actions {
  display: flex;
  gap: 4px;
}
.owned-add {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 10px;
}
.owned-add .v-autocomplete {
  flex: 1 1 260px;
  margin-top: 0;
}
.owned-add .v-btn {
  margin: 0;
}
.omega-dialog__choices {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.omega-dialog__choices .v-btn {
  margin: 0;
}
.drawn-card {
  padding: 12px;
  margin-bottom: 10px;
  border-radius: 10px;
  background: linear-gradient(160deg, #00897b, #004d40);
  color: white;
}
.drawn-card h3 {
  font-size: 22px;
}
.swap {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 10px;
  flex-wrap: wrap;
}
.swap select {
  padding: 4px 6px;
  border: 1px solid #b0bec5;
  border-radius: 4px;
}
.swap .v-btn {
  margin: 0;
}
.theme-gamma .omega__heading {
  display: inline-block;
  padding: 2px 10px;
  background: var(--hazard);
  color: var(--ink);
  font-family: var(--stencil);
  transform: rotate(-1deg);
}
</style>
