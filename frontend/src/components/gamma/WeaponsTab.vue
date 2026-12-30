<template>
  <div class="weapons-tab">
    <div class="ammo">
      <v-switch
        :key="ammoKey"
        :input-value="char.has_ammo"
        color="green"
        hide-details
        :label="char.has_ammo ? 'You have ammunition' : 'Out of ammunition'"
        @change="(v) => $emit('save', { has_ammo: v })"
      ></v-switch>
      <span class="caption">
        Guns need ammo. Fire more than once in an encounter and you're out when
        it ends (p.74).
      </span>
    </div>

    <CatalogPicker
      :kinds="['weapon']"
      label="Add a weapon from the catalog (p.73-74)"
      @add="fromCatalog"
    />
    <!-- a failed catalog add, or a card the server no longer has -->
    <p v-if="listError" class="form-error" role="alert">{{ listError }}</p>

    <div v-if="char.weapons && char.weapons.length" class="item-cards">
      <div
        v-for="weapon in char.weapons"
        :key="weapon.id"
        class="item-card"
        :class="{ equipped: weapon.equipped }"
      >
        <div class="item-card__head">
          <div class="item-card__title">
            <b>{{ weapon.name }}</b>
            <span class="caption">{{ categoryName(weapon.category) }}</span>
          </div>
        </div>
        <p v-if="weapon.note" class="item-card__note">{{ weapon.note }}</p>
        <div class="item-card__facts">
          <span
            ><b>{{ weapon.ability_modifier || "—" }}</b> ability</span
          >
          <span
            ><b>+{{ weapon.accuracy }}</b> accuracy</span
          >
          <span
            ><b
              >{{ weapon.dice }}{{ weapon.bonus ? ` +${weapon.bonus}` : "" }}</b
            >
            damage</span
          >
          <span
            ><b>{{ weapon.range || "Melee" }}</b> range</span
          >
          <label>
            <input
              :value="shown(weapon).weight"
              type="number"
              min="0"
              class="weight-input"
              placeholder="lb"
              @change="
                (e) =>
                  update(weapon, {
                    weight:
                      e.target.value === '' ? null : Number(e.target.value),
                  })
              "
            />
            lb
          </label>
        </div>
        <p v-if="cardErrors[weapon.id]" class="form-error" role="alert">
          {{ cardErrors[weapon.id] }}
        </p>
        <div class="item-card__actions">
          <v-switch
            :input-value="shown(weapon).equipped"
            color="green"
            label="Equipped"
            hide-details
            @change="(v) => update(weapon, { equipped: v })"
          ></v-switch>
          <v-spacer></v-spacer>
          <v-btn flat small color="red" @click="remove(weapon)">
            <v-icon left small>delete</v-icon>Delete
          </v-btn>
        </div>
      </div>
    </div>
    <p v-else class="caption pa-2">
      No weapons yet: basic attacks use the unarmed attacks (p.74).
    </p>

    <v-form ref="form" class="weapon-form" @submit.prevent="add">
      <h4>Add a weapon</h4>
      <v-layout row wrap>
        <v-flex xs12 sm6 class="px-1">
          <v-select
            v-model="form.category"
            :items="categories"
            label="Weapons table (p.74)"
            @change="fromTable"
          ></v-select>
        </v-flex>
        <v-flex xs12 sm6 class="px-1">
          <v-text-field
            v-model="form.name"
            label="Name (what it looks like)"
          ></v-text-field>
        </v-flex>
        <v-flex xs6 sm3 class="px-1">
          <v-text-field v-model="form.dice" label="Damage [W]"></v-text-field>
        </v-flex>
        <v-flex xs6 sm3 class="px-1">
          <v-text-field
            v-model.number="form.accuracy"
            type="number"
            label="Accuracy"
          ></v-text-field>
        </v-flex>
        <v-flex xs6 sm3 class="px-1">
          <v-text-field
            v-model.number="form.bonus"
            type="number"
            label="Damage bonus"
          ></v-text-field>
        </v-flex>
        <v-flex xs6 sm3 class="px-1">
          <v-text-field v-model="form.range" label="Range"></v-text-field>
        </v-flex>
        <v-flex xs12 class="px-1">
          <v-text-field v-model="form.note" label="Note"></v-text-field>
        </v-flex>
      </v-layout>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <v-btn
        type="submit"
        color="light-blue darken-3"
        :dark="!!form.category"
        :disabled="!form.category"
      >
        Add weapon
      </v-btn>
    </v-form>
  </div>
</template>

<script>
import { mapGetters, mapActions } from "vuex";
import { WEAPON_TABLE } from "../../config/encounter.js";
import CatalogPicker from "./CatalogPicker";
import { errorMessage } from "../../modules/user.js";

const blank = () => ({
  category: "",
  name: "",
  note: "",
  dice: "",
  accuracy: 0,
  bonus: 0,
  range: "",
  ability_modifier: "",
});

export default {
  props: ["char", "ammoKey"],
  components: { CatalogPicker },
  data() {
    return {
      form: blank(),
      error: "",
      // weapon id -> why its last change failed
      cardErrors: {},
      listError: "",
      // weapon id -> changes not saved yet; kept on screen while offline
      unsaved: {},
      categories: WEAPON_TABLE.map((w) => ({
        text: `${w.group}: ${w.name} (${w.pair} +${w.accuracy}, ${w.dice})`,
        value: w.key,
      })),
    };
  },
  computed: {
    ...mapGetters(["getKey"]),
  },
  methods: {
    ...mapActions(["addWeapon", "updateWeapon", "deleteWeapon"]),
    categoryName(key) {
      const row = WEAPON_TABLE.find((w) => w.key === key);
      return row ? `${row.group} ${row.name.toLowerCase()}` : "";
    },
    fromTable(key) {
      const row = WEAPON_TABLE.find((w) => w.key === key);
      Object.assign(this.form, {
        dice: row.dice,
        accuracy: row.accuracy,
        range: row.range || "",
        ability_modifier: row.pair,
        name:
          this.form.name ||
          `${row.group} ${row.name.replace("*", "")}`.toLowerCase(),
      });
    },
    shown(weapon) {
      return { ...weapon, ...this.unsaved[weapon.id] };
    },
    async fromCatalog(item) {
      const row = WEAPON_TABLE.find((w) => w.key === item.weapon_category);
      const info = {
        key: this.getKey.key,
        data: {
          gammaCharacterSheet: this.char.id,
          name: item.name,
          note: "",
          category: row.key,
          ability_modifier: row.pair,
          accuracy: row.accuracy,
          dice: row.dice,
          range: row.range || "",
          bonus: 0,
          equipped: false,
        },
      };
      this.listError = "";
      try {
        await this.addWeapon(info);
      } catch (e) {
        this.listError = errorMessage(e);
      }
    },
    async add() {
      this.error = "";
      try {
        await this.addWeapon({
          key: this.getKey.key,
          data: {
            ...this.form,
            gammaCharacterSheet: this.char.id,
            equipped: true,
          },
        });
        this.form = blank();
      } catch (e) {
        this.error = errorMessage(e);
      }
    },
    clearError(id) {
      this.listError = "";
      this.$delete(this.cardErrors, id);
    },
    // a weapon the server no longer has leaves the list, so say it above
    showError(id, e) {
      if (this.char.weapons.some((w) => w.id === id))
        this.$set(this.cardErrors, id, errorMessage(e));
      else this.listError = errorMessage(e);
    },
    async update(weapon, patch) {
      const changes = { ...this.unsaved[weapon.id], ...patch };
      this.$set(this.unsaved, weapon.id, changes);
      this.clearError(weapon.id);
      try {
        await this.updateWeapon({
          key: this.getKey.key,
          id: weapon.id,
          data: { ...weapon, ...changes },
        });
        // saved again while this one ran: keep the newer edits
        if (this.unsaved[weapon.id] === changes)
          this.$delete(this.unsaved, weapon.id);
      } catch (e) {
        // refused fields go back to the saved values; keep the rest typed
        const typed = this.unsaved[weapon.id];
        if (typed && changes && e.response && e.response.status === 400)
          Object.keys(e.response.data).forEach((k) => {
            // retyped while saving: keep that too
            if (typed[k] === changes[k]) this.$delete(typed, k);
          });
        this.showError(weapon.id, e);
      }
    },
    async remove(weapon) {
      if (!confirm(`Remove ${weapon.name}?`)) return;
      this.clearError(weapon.id);
      try {
        await this.deleteWeapon({ key: this.getKey.key, id: weapon.id });
      } catch (e) {
        this.showError(weapon.id, e);
      }
    },
  },
};
</script>

<style>
.weapons-tab {
  padding: 8px 12px;
  text-align: left;
}
.weapons-tab .ammo {
  display: flex;
  align-items: center;
  gap: 8px 12px;
  flex-wrap: wrap;
  padding: 4px 0 10px;
}
.weapons-tab .ammo .caption {
  display: block;
  width: 100%;
  padding-top: 2px;
}
.weapons-tab .ammo .v-input {
  flex: 0 0 auto;
  margin: 0; /* Vuetify's switch pulls the next line up with -17px */
}
.weight-input {
  width: 56px;
  padding: 2px 4px;
  border: 1px solid #b0bec5;
  border-radius: 4px;
}
.weapon-form {
  margin-top: 16px;
  padding: 12px;
  border: 1px solid #e3e8ec;
  border-radius: 6px;
  background: #fafbfc;
  color: #263238;
}
.weapon-form h4 {
  color: #0277bd;
}
</style>
