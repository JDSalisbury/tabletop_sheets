<template>
  <div class="omega">
    <!-- Found a cache (p.70) -->
    <div class="omega__bar">
      <v-btn
        small
        color="teal darken-2"
        :dark="!busy()"
        :disabled="busy()"
        @click="foundCache"
      >
        <v-icon left small>casino</v-icon>Found a cache: Omega check
      </v-btn>
      <span class="caption">
        Deck {{ deck.length }} (minimum {{ deckSize }})
        {{ deckReadyNow ? " · ready" : "" }}
      </span>
    </div>

    <!-- Readied cards: any number, each works once per encounter -->
    <h4 class="omega__heading">Readied</h4>
    <div class="omega-cards">
      <div
        v-for="(card, i) in cards"
        :key="i"
        class="omega-card"
        :class="{
          used: card.used || card.discharged,
          salvaged: card.salvaged,
        }"
      >
        <div class="omega-card__head">
          <span class="caption">{{ card.origin || "Omega Tech" }}</span>
          <v-btn
            icon
            small
            dark
            title="Discard"
            :disabled="busy()"
            @click="discard(i)"
          >
            <v-icon small>close</v-icon>
          </v-btn>
        </div>
        <input
          v-model="card.name"
          :readonly="busy()"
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
          :readonly="busy()"
          rows="3"
          placeholder="Type the card's power from your card to add it to your encounter actions"
          @change="save"
        ></textarea>
        <div class="omega-card__foot">
          <label>
            <input
              v-model="card.used"
              type="checkbox"
              :disabled="busy()"
              @change="save"
            />
            Used this encounter
          </label>
          <!-- a hand card isn't in the catalog, so the server can't salvage
               it: the player's own toggle -->
          <template v-if="!card.card_id">
            <span v-if="card.discharged">Discharged</span>
            <label
              title="Salvaged items need no more Omega Charge checks (p.69)"
            >
              <input
                type="checkbox"
                :checked="card.salvaged"
                :disabled="busy()"
                @change="toggleSalvaged(card)"
              />
              Salvaged
            </label>
          </template>
          <span v-else-if="card.salvaged">Salvaged</span>
          <template v-else-if="card.discharged">
            <span>Discharged</span>
            <button
              type="button"
              class="salvage"
              title="With a short rest, if your level reaches its salvage level (p.69)"
              :disabled="busy()"
              @click="salvage(i)"
            >
              Salvage
            </button>
          </template>
        </div>
      </div>
      <button
        type="button"
        class="omega-card add"
        :disabled="busy()"
        @click="addBlank"
      >
        + Ready a card by hand
      </button>
    </div>

    <!-- The player's own deck and collection (p.69) -->
    <DeckManager
      v-if="manage"
      :owned="owned"
      :catalog="omegaCatalog"
      :facts="facts"
      :to-owned="ownedOmega"
      @change="setOwned"
      @rebuild="rebuild"
    />

    <!-- A new card from a cache; stays up until its card is drawn -->
    <v-dialog v-model="dialog" max-width="520" :persistent="!drawn">
      <v-card class="omega-dialog">
        <v-card-title class="headline">
          {{ check ? `Omega check: ${check.roll}` : "Omega check" }}
        </v-card-title>
        <v-card-text>
          <p v-if="error" class="omega-dialog__error">{{ error }}</p>
          <template v-if="!drawn">
            <p>
              {{
                !check
                  ? "Your last check is still waiting for its card (p.69)."
                  : check.ownDeckAllowed
                  ? "10 or higher: draw from your own deck or the Game Master's (p.69)."
                  : "9 or lower: you draw from the Game Master's deck (p.69)."
              }}
            </p>
            <div class="omega-dialog__choices">
              <v-btn
                v-if="!check || check.ownDeckAllowed"
                color="teal darken-2"
                :dark="canBlindDraw && !busy()"
                :disabled="!canBlindDraw || busy()"
                :title="blindTitle"
                @click="draw('omega-blind-draws')"
              >
                Blind draw from my deck
              </v-btn>
              <v-btn
                color="teal darken-2"
                :dark="!busy()"
                :disabled="busy()"
                @click="draw('omega-draws')"
              >
                Draw from the GM's deck
              </v-btn>
            </div>
          </template>

          <template v-else>
            <div class="drawn-card">
              <div class="caption">
                {{ drawn.origin }} ·
                {{ drawn.source === "deck" ? "your deck" : "GM's deck" }}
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
            <p>Drawn and readied.</p>
          </template>
        </v-card-text>
        <v-card-actions>
          <v-spacer></v-spacer>
          <v-btn flat @click="dialog = false">
            {{ drawn ? "Done" : "Later" }}
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>

<script>
import { mapActions, mapGetters } from "vuex";
import { DECK_SIZE, deckOf, deckReady, ownedOmega } from "./deck.js";
import DeckManager from "./DeckManager";

export default {
  components: { DeckManager },
  inject: ["run", "busy"],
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
      check: null, // { roll, ownDeckAllowed }; null for one rolled earlier
      drawn: null,
      error: "",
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
    canBlindDraw() {
      return this.deckReadyNow && this.deck.some((c) => !c.drawn);
    },
    blindTitle() {
      if (!this.deckReadyNow)
        return `Your deck needs at least ${DECK_SIZE} cards first`;
      if (!this.canBlindDraw)
        return "Every card has been drawn; rebuild at an extended rest";
      return "Draw a random card from your own deck";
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
    async command(name, body) {
      const r = await this.run(name, body, "omega");
      this.error = r.ok
        ? ""
        : r.problems.join(" ") || "Couldn't reach the server.";
      if (r.ok && r.log) this.$emit("log", r.log.text, r.log.kind);
      return r;
    },
    async foundCache() {
      const r = await this.command("omega-checks", {});
      // refused because an earlier check has no card yet: offer the draw
      // ponytail: matches the server's wording (refusals carry no code); if
      // it changes, the draw isn't offered again. Give refusals a code then.
      if (!r.ok && !/^Draw the card/.test(r.problems[0])) return;
      this.check = r.ok ? r.result : null;
      this.drawn = null;
      this.error = "";
      this.dialog = true;
    },
    async draw(command) {
      const r = await this.command(command, {});
      if (r.ok) this.drawn = r.result.card;
    },
    salvage(i) {
      if (confirm(`Take a short rest to salvage ${this.cards[i].name}?`))
        this.command("omega-salvages", { index: i, rested: true });
    },
    rebuild() {
      if (
        confirm(
          "Rebuild your deck? As at an extended rest: discharged cards you haven't salvaged are discarded (p.69)."
        )
      )
        this.command("omega-rebuilds", {});
    },
    toggleSalvaged(card) {
      const salvaged = !card.salvaged;
      // as the server's salvage, it clears `discharged`; unticking a mistake
      // puts it back
      if (salvaged) card.was_discharged = !!card.discharged;
      card.discharged = !salvaged && !!card.was_discharged;
      card.salvaged = salvaged;
      this.save();
    },
    ownedOmega,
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
      this.cards.push({
        name: "",
        text: "",
        used: false,
        salvaged: false,
        card_id: null,
        origin: "",
        slot: "",
        salvage_level: null,
        source: "hand",
        owned_uid: null,
      });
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
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 12px;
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
.omega-card .salvage {
  padding: 0 8px;
  border: 1px solid currentColor;
  border-radius: 10px;
  font-weight: bold;
}
.omega-dialog__error {
  padding-left: 8px;
  border-left: 4px solid currentColor;
  font-weight: bold;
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
