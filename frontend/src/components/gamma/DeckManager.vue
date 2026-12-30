<template>
  <div class="deck-manager">
    <h4 class="omega__heading">
      My deck · {{ deck.length }} (minimum {{ deckSize }})
    </h4>
    <p class="caption">
      Your own deck needs at least {{ deckSize }} cards before you can draw from
      it, and no more than two of the same card (p.{{ page }}). Change it at an
      extended rest or between sessions.
    </p>
    <div class="owned-list">
      <div
        v-for="c in deck"
        :key="c.uid"
        class="owned"
        :class="{ drawn: c.drawn }"
      >
        <div>
          <b>{{ c.name }}</b>
          <div class="caption">
            {{ facts(c) }}<span v-if="c.drawn"> · drawn</span>
          </div>
        </div>
        <v-btn small flat :disabled="busy()" @click="moveOut(c)">
          To collection
        </v-btn>
      </div>
      <div v-if="!deck.length" class="caption">No cards in your deck yet.</div>
    </div>

    <h4 class="omega__heading">Collection</h4>
    <div class="owned-list">
      <div v-for="c in collection" :key="c.uid" class="owned">
        <div>
          <b>{{ c.name }}</b>
          <div class="caption">{{ facts(c) }}</div>
        </div>
        <div class="owned__actions">
          <v-btn
            small
            flat
            color="teal darken-2"
            :disabled="!!blocker(c.name) || busy()"
            :title="blocker(c.name)"
            @click="moveIn(c)"
          >
            Add to deck
          </v-btn>
          <v-btn small flat color="red" :disabled="busy()" @click="remove(c)">
            Remove
          </v-btn>
        </div>
      </div>
      <div v-if="!collection.length" class="caption">
        Cards you find or own but aren't using sit here.
      </div>
    </div>
    <div class="owned-add">
      <v-autocomplete
        v-model="pick"
        :items="catalog"
        item-text="name"
        return-object
        clearable
        hide-details
        label="Add a card you own (from a booster, say)"
      ></v-autocomplete>
      <v-btn
        small
        color="teal darken-2"
        :dark="!!pick && !busy()"
        :disabled="!pick || busy()"
        @click="add"
      >
        Add
      </v-btn>
      <v-btn
        small
        flat
        :disabled="!owned.length || busy()"
        @click="$emit('rebuild')"
      >
        Rebuild deck
      </v-btn>
    </div>

    <template v-if="isGmDeck">
      <h4 class="omega__heading">GM's deck boosters</h4>
      <p class="caption">
        The GM's deck is the core starter plus these cards (p.66).
      </p>
      <div class="owned-list">
        <div v-for="c in boosterList" :key="c.id" class="owned">
          <div>
            <b>{{ c.name }}</b>
            <div class="caption">{{ facts(c) }}</div>
          </div>
          <div class="owned__actions">
            <v-btn
              small
              flat
              color="red"
              :disabled="busy()"
              @click="removeBooster(c)"
            >
              Remove
            </v-btn>
          </div>
        </div>
        <div v-if="!boosterList.length" class="caption">
          No booster cards: just the core starter.
        </div>
      </div>
      <div class="owned-add">
        <v-autocomplete
          v-model="boosterPick"
          :items="boosterOptions"
          item-text="name"
          return-object
          clearable
          hide-details
          label="Add a booster card to the GM's deck"
        ></v-autocomplete>
        <v-btn
          small
          color="teal darken-2"
          :dark="!!boosterPick && !busy()"
          :disabled="!boosterPick || busy()"
          @click="addBooster"
        >
          Add booster
        </v-btn>
      </div>
    </template>
  </div>
</template>

<script>
import {
  DECK_SIZE,
  deckOf,
  collectionOf,
  deckBlocker,
  boosterCards,
  boosterChoices,
} from "./deck.js";

// The player's own deck and collection, shared by Omega Tech and Alpha
// Mutations. Emits the whole owned list on every change, and "rebuild" for the
// parent to run as a server command. On the Alpha deck it also lists the GM's
// booster cards, saved by the sheet's `gmBoosters`.
export default {
  inject: ["busy", "gmBoosters"],
  props: {
    owned: { type: Array, required: true },
    catalog: { type: Array, default: () => [] },
    page: { type: Number, default: 68 },
    facts: { type: Function, required: true },
    // catalog card -> owned card
    toOwned: { type: Function, required: true },
  },
  data() {
    return { pick: null, boosterPick: null, deckSize: DECK_SIZE };
  },
  computed: {
    deck() {
      return deckOf(this.owned);
    },
    collection() {
      return collectionOf(this.owned);
    },
    // Omega Tech shares this component; only Alpha has boosters (p.66)
    isGmDeck() {
      return this.catalog === this.$store.getters.alphaCatalog;
    },
    boosterList() {
      return boosterCards(this.catalog, this.gmBoosters.ids());
    },
    boosterOptions() {
      return boosterChoices(this.catalog, this.gmBoosters.ids());
    },
  },
  methods: {
    blocker(name) {
      return deckBlocker(this.owned, name, this.page);
    },
    change(list) {
      this.$emit("change", list);
    },
    patch(c, fields) {
      this.change(
        this.owned.map((o) => (o.uid === c.uid ? { ...o, ...fields } : o))
      );
    },
    moveIn(c) {
      if (!this.blocker(c.name)) this.patch(c, { in_deck: true });
    },
    moveOut(c) {
      this.patch(c, { in_deck: false, drawn: false });
    },
    remove(c) {
      if (confirm(`Remove ${c.name} from your cards?`))
        this.change(this.owned.filter((o) => o.uid !== c.uid));
    },
    add() {
      this.change([
        ...this.owned,
        // into the deck only while it's short of the minimum
        this.toOwned(
          this.pick,
          this.deck.length < DECK_SIZE && !this.blocker(this.pick.name)
        ),
      ]);
      this.pick = null;
    },
    saveBoosters(cards) {
      this.gmBoosters.save(cards.map((c) => c.id));
    },
    addBooster() {
      this.saveBoosters([...this.boosterList, this.boosterPick]);
      this.boosterPick = null;
    },
    removeBooster(card) {
      this.saveBoosters(this.boosterList.filter((c) => c.id !== card.id));
    },
  },
};
</script>
