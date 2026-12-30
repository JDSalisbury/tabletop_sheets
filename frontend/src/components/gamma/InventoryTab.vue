<template>
  <div>
    <CatalogPicker :kinds="['gear', 'kit', 'junk']" junk @add="fromCatalog" />
    <!-- a failed catalog add, or a card the server no longer has -->
    <p v-if="listError" class="form-error" role="alert">{{ listError }}</p>
    <!-- Carrying, lifting, dragging (p.77) -->
    <div class="load" :class="load.status">
      <div class="load__bar">
        <div
          class="load__fill"
          :style="{
            width: `${Math.min(100, (load.total / load.lift) * 100)}%`,
          }"
        ></div>
        <div
          class="load__mark"
          :style="{ left: '50%' }"
          title="Normal load"
        ></div>
      </div>
      <div class="load__text">
        <b>{{ load.total }} lb</b> carried · normal load {{ load.normal }} lb ·
        lift {{ load.lift }} lb · drag or push {{ load.drag }} lb
        <span v-if="load.status === 'heavy'" class="warn">
          · Heavy load:
          {{
            unslowed
              ? "you need both hands, but your origin keeps your speed"
              : "you're slowed and need both hands"
          }}</span
        >
        <span v-else-if="load.status === 'over'" class="warn">
          · More than you can lift: drag it (slowed) or drop something</span
        >
      </div>
      <div class="caption">
        Strength {{ char.strength }} × 10. The book doesn't list weights, so
        only items with a weight count (gear and weapons too).
      </div>
    </div>
    <div>
      <div
        v-if="char.inventory_items && char.inventory_items.length > 0"
        class="item-cards"
      >
        <div
          v-for="(item, index) in char.inventory_items"
          :key="item.id || index"
          class="item-card"
        >
          <v-textarea
            :value="shown(item).name"
            @input="(v) => edit(item, { name: v })"
            class="item-card__name"
            label="Name"
            rows="1"
            auto-grow
            hide-details
          ></v-textarea>
          <v-textarea
            :value="shown(item).note"
            @input="(v) => edit(item, { note: v })"
            label="Notes"
            rows="2"
            auto-grow
            hide-details
          ></v-textarea>
          <div class="item-card__stats">
            <v-text-field
              :value="shown(item).quantity"
              @input="(v) => edit(item, { quantity: v })"
              label="Quantity"
              hide-details
            ></v-text-field>
            <v-text-field
              :value="shown(item).weight"
              @input="(v) => edit(item, { weight: v })"
              type="number"
              min="0"
              label="Weight (lb)"
              hide-details
            ></v-text-field>
            <v-text-field
              :value="shown(item).cost"
              @input="(v) => edit(item, { cost: v })"
              label="Cost"
              hide-details
            ></v-text-field>
          </div>
          <p v-if="cardErrors[item.id]" class="form-error" role="alert">
            {{ cardErrors[item.id] }}
          </p>
          <div class="item-card__actions">
            <v-btn flat small color="red" @click="deleteItem(item.id)">
              <v-icon left small>delete</v-icon>Delete
            </v-btn>
            <v-btn flat small color="cyan darken-2" @click="editItem(item)">
              <v-icon left small>{{
                editStatus.status && editStatus.id === item.id
                  ? "check"
                  : "save"
              }}</v-icon
              >Save
            </v-btn>
          </div>
        </div>
      </div>

      <div v-else><br />No inventory items...</div>
    </div>
    <div>
      <v-layout column>
        <v-form ref="form" class="item-form">
          <h4>Add an item</h4>
          <v-layout row wrap>
            <v-flex xs12 class="px-1">
              <v-text-field v-model="name" label="Name" required></v-text-field>
            </v-flex>
            <v-flex xs12 class="px-1">
              <v-textarea
                v-model="note"
                label="Notes"
                rows="1"
                auto-grow
              ></v-textarea>
            </v-flex>
            <v-flex xs4 class="px-1">
              <v-text-field v-model="quantity" label="Quantity"></v-text-field>
            </v-flex>
            <v-flex xs4 class="px-1">
              <v-text-field
                v-model.number="weight"
                type="number"
                min="0"
                label="Weight (lb)"
              ></v-text-field>
            </v-flex>
            <v-flex xs4 class="px-1">
              <v-text-field v-model="cost" label="Cost"></v-text-field>
            </v-flex>
          </v-layout>

          <p v-if="error" class="form-error" role="alert">{{ error }}</p>
          <v-btn class="mr-4" @click="send">Submit</v-btn>
          <v-btn class="mr-4" @click="reset">Reset</v-btn>
        </v-form>
      </v-layout>
    </div>
  </div>
</template>
<style>
.load {
  margin: 4px 12px 8px;
  padding: 8px 10px;
  border-left: 4px solid #2e7d32;
  background: #f1f8e9;
  text-align: left;
  color: #263238;
}
.load.heavy {
  border-color: #ef6c00;
  background: #fff3e0;
  color: #263238;
}
.load.over {
  border-color: #c62828;
  background: #ffebee;
  color: #263238;
}
.load__bar {
  position: relative;
  height: 8px;
  border-radius: 4px;
  background: #e0e0e0;
  margin-bottom: 6px;
  color: #263238;
}
.load__fill {
  height: 100%;
  border-radius: 4px;
  background: currentColor;
  color: #43a047;
}
.load.heavy .load__fill {
  color: #ef6c00;
}
.load.over .load__fill {
  color: #c62828;
}
.load__mark {
  position: absolute;
  top: -2px;
  width: 2px;
  height: 12px;
  background: #455a64;
}
.load .warn {
  color: #c62828;
  font-weight: bold;
}
</style>
<script>
import CatalogPicker from "./CatalogPicker";
import { errorMessage } from "../../modules/user.js";
import { carrying, traits } from "../../config/encounter.js";
import { mapGetters, mapActions } from "vuex";
export default {
  components: { CatalogPicker },
  props: ["char"],
  data() {
    return {
      name: "",
      note: "",
      quantity: "",
      cost: "",
      weight: null,
      error: "",
      // item id -> why its last change failed
      cardErrors: {},
      listError: "",
      // item id -> changes not saved yet; kept on screen while offline
      unsaved: {},
    };
  },
  computed: {
    ...mapGetters(["getKey", "editStatus", "catalog"]),
    load() {
      return carrying(this.char);
    },
    // Giant: "You move your speed, even while ... carrying a heavy load."
    unslowed() {
      return traits(this.char).ignoreHeavy;
    },
  },
  methods: {
    ...mapActions(["addInventory", "deleteInventory", "updateInventory"]),
    // kits unpack into their contents (p.76)
    async fromCatalog(item, note) {
      const entries =
        item.kind === "kit"
          ? item.contents.map((name) => {
              const found = this.catalog.find((c) => c.name === name);
              return {
                name,
                note: found ? found.description : "",
                quantity: 1,
              };
            })
          : [
              {
                name: item.name,
                note: note || item.description,
                quantity: item.quantity || 1,
              },
            ];
      this.listError = "";
      try {
        await Promise.all(
          entries.map((e) =>
            this.addInventory({
              key: this.getKey.key,
              data: { ...e, cost: "", gammaCharacterSheet: this.char.id },
            })
          )
        );
      } catch (e) {
        this.listError = errorMessage(e);
      }
    },
    reset() {
      this.$refs.form.reset();
      this.error = "";
    },
    async send() {
      this.error = "";
      const info = {
        key: this.getKey.key,
        data: {
          gammaCharacterSheet: this.char.id,
          name: this.name,
          note: this.note,
          quantity: this.quantity,
          cost: this.cost,
          weight: this.weight === "" ? null : this.weight,
        },
      };
      try {
        await this.addInventory(info);
        this.reset();
      } catch (e) {
        this.error = errorMessage(e);
      }
    },
    clearError(id) {
      this.listError = "";
      this.$delete(this.cardErrors, id);
    },
    // an item the server no longer has leaves the list, so say it above
    showError(id, e) {
      if (this.char.inventory_items.some((i) => i.id === id))
        this.$set(this.cardErrors, id, errorMessage(e));
      else this.listError = errorMessage(e);
    },
    shown(item) {
      return { ...item, ...this.unsaved[item.id] };
    },
    edit(item, patch) {
      this.$set(this.unsaved, item.id, { ...this.unsaved[item.id], ...patch });
    },
    async deleteItem(id) {
      this.clearError(id);
      try {
        await this.deleteInventory({ key: this.getKey.key, id });
      } catch (e) {
        this.showError(id, e);
      }
    },
    async editItem(item) {
      this.clearError(item.id);
      const changes = this.unsaved[item.id];
      const data = this.shown(item);
      try {
        await this.updateInventory({
          key: this.getKey.key,
          id: item.id,
          data: {
            gammaCharacterSheet: this.char.id,
            name: data.name,
            note: data.note,
            quantity: data.quantity,
            cost: data.cost,
            weight: data.weight === "" ? null : data.weight,
          },
        });
        // typed again while saving: keep that
        if (this.unsaved[item.id] === changes)
          this.$delete(this.unsaved, item.id);
      } catch (e) {
        // refused fields go back to the saved values; keep the rest typed
        const typed = this.unsaved[item.id];
        if (typed && changes && e.response && e.response.status === 400)
          Object.keys(e.response.data).forEach((k) => {
            // retyped while saving: keep that too
            if (typed[k] === changes[k]) this.$delete(typed, k);
          });
        this.showError(item.id, e);
      }
    },
  },
};
</script>
