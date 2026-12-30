<template>
  <div class="catalog-picker">
    <v-autocomplete
      v-model="item"
      :items="items"
      item-text="name"
      return-object
      :label="label"
      :hint="item ? item.description : ''"
      persistent-hint
      clearable
    >
      <template slot="item" slot-scope="{ item: option }">
        <v-list-tile-content>
          <v-list-tile-title>{{ option.name }}</v-list-tile-title>
          <v-list-tile-sub-title>{{ subtitle(option) }}</v-list-tile-sub-title>
        </v-list-tile-content>
      </template>
    </v-autocomplete>
    <v-btn
      color="light-blue darken-3"
      :dark="!!item"
      :disabled="!item"
      @click="add"
    >
      Add
    </v-btn>
    <v-btn
      v-if="junk"
      flat
      color="teal darken-2"
      :loading="rolling"
      @click="rollJunk"
    >
      <v-icon left small>casino</v-icon>Roll Ancient junk
    </v-btn>
    <span v-if="error" role="alert">{{ error }}</span>
  </div>
</template>

<script>
import { mapActions, mapGetters } from "vuex";

export default {
  props: {
    kinds: { type: Array, required: true },
    label: { type: String, default: "Add from the gear catalog" },
    // show the Ancient Junk roll (p.81)
    junk: { type: Boolean, default: false },
  },
  data() {
    return { item: null, rolling: false, error: "" };
  },
  computed: {
    ...mapGetters(["catalog"]),
    items() {
      return this.catalog.filter((c) => this.kinds.includes(c.kind));
    },
  },
  created() {
    this.fetchCatalog();
  },
  methods: {
    ...mapActions(["fetchCatalog", "gammaCommand"]),
    subtitle(c) {
      if (c.kind === "junk") return `Ancient junk ${c.junk_roll} (p.81)`;
      if (c.kind === "kit") return c.contents.join(", ");
      return `${c.description} (p.${c.page})`;
    },
    add() {
      this.$emit("add", this.item);
      this.item = null;
    },
    async rollJunk() {
      this.rolling = true;
      this.error = "";
      const r = await this.gammaCommand({
        command: "rolls",
        body: { kind: "junk" },
      });
      this.rolling = false;
      const { roll, item } = r.result || {};
      if (item)
        this.$emit("add", item, `Rolled ${roll} on the Ancient Junk table`);
      else this.error = "The roll failed. Try again.";
    },
  },
};
</script>

<style>
.catalog-picker {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  padding: 8px 12px;
  margin: 8px 0;
  border: 1px solid var(--arc-line);
  border-radius: 6px;
  background: var(--arc-box);
  text-align: left;
  color: var(--arc-ink);
}
.catalog-picker .v-label,
.catalog-picker .v-messages__message,
.catalog-picker .v-input input {
  color: var(--arc-ink) !important;
}
.catalog-picker .v-autocomplete {
  flex: 1 1 280px;
}
.catalog-picker .v-btn {
  margin: 0;
}
/* Vuetify's faded disabled button vanishes on the dark looks' boxes */
.catalog-picker
  .v-btn.v-btn--disabled:not(.v-btn--icon):not(.v-btn--flat):not(
    .v-btn--outline
  ) {
  background: var(--arc-line) !important;
  color: var(--arc-ink) !important;
}
</style>
