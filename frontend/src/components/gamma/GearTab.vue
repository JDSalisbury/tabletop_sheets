<template>
  <div>
    <CatalogPicker
      :kinds="['armor']"
      label="Add armor from the catalog (p.73)"
      @add="fromCatalog"
    />
    <!-- a failed catalog add, or a card the server no longer has -->
    <p v-if="listError" class="form-error" role="alert">{{ listError }}</p>
    <div v-if="char.gear && char.gear.length > 0" class="item-cards">
      <div
        v-for="(item, index) in char.gear"
        :key="item.id || index"
        class="item-card"
        :class="{ equipped: item.equipped }"
      >
        <v-textarea
          v-model="item.name"
          class="item-card__name"
          label="Name"
          rows="1"
          auto-grow
          hide-details
        ></v-textarea>
        <v-textarea
          v-model="item.note"
          label="Notes"
          rows="2"
          auto-grow
          hide-details
        ></v-textarea>
        <div
          class="item-card__stats"
          style="grid-template-columns: 2fr 1fr 1fr"
        >
          <v-select
            v-model="item.armor_type"
            :items="armorTypes"
            label="Armor (p.73)"
            hide-details
            @change="item.ac_bonus = bookBonus(item.armor_type, item.ac_bonus)"
          ></v-select>
          <v-text-field
            v-model.number="item.ac_bonus"
            type="number"
            label="AC bonus"
            hide-details
            :disabled="!item.armor_type"
          ></v-text-field>
          <v-text-field
            v-model.number="item.weight"
            type="number"
            min="0"
            label="Weight (lb)"
            hide-details
          ></v-text-field>
        </div>
        <p v-if="cardErrors[item.id]" class="form-error" role="alert">
          {{ cardErrors[item.id] }}
        </p>
        <div class="item-card__actions">
          <v-switch
            v-model="item.equipped"
            color="green"
            label="Equipped"
            hide-details
          ></v-switch>
          <v-spacer></v-spacer>
          <v-btn flat small color="red" @click="deleteItem(item.id)">
            <v-icon left small>delete</v-icon>Delete
          </v-btn>
          <v-btn flat small color="cyan darken-2" @click="editItem(item)">
            <v-icon left small>{{
              editStatus.status && editStatus.id === item.id ? "check" : "save"
            }}</v-icon
            >Save
          </v-btn>
        </div>
      </div>
    </div>
    <div v-else><br />No gear...</div>
    <div>
      <v-layout column>
        <v-form ref="form" class="item-form">
          <h4>Add gear</h4>
          <v-layout row wrap>
            <v-flex xs12 sm6 class="px-1">
              <v-text-field v-model="name" label="Name" required></v-text-field>
            </v-flex>
            <v-flex xs12 sm6 class="px-1">
              <v-select
                v-model="armor_type"
                :items="armorTypes"
                label="Armor"
                @change="ac_bonus = bookBonus(armor_type, ac_bonus)"
              ></v-select>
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
              <v-text-field
                v-model.number="ac_bonus"
                type="number"
                label="AC Bonus"
                :disabled="!armor_type"
              ></v-text-field>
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
              <v-switch
                v-model="equipped"
                label="Equip"
                color="green"
              ></v-switch>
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
<style scoped>
/* the tables these rules once styled are cards now; only the switch is left */
::v-deep .v-input--switch__track,
::v-deep .success--text {
  color: green;
}
</style>
<script>
import { mapGetters, mapActions } from "vuex";
import { ARMOR_TABLE } from "../../config/encounter.js";
import CatalogPicker from "./CatalogPicker";
import { errorMessage } from "../../modules/user.js";

export default {
  props: ["char"],
  data() {
    return {
      name: "",
      note: "",
      ac_bonus: 0,
      armor_type: "",
      weight: null,
      equipped: false,
      armorTypes: [
        { text: "Not armor", value: "" },
        ...Object.entries(ARMOR_TABLE).map(([value, a]) => ({
          text: `${a.name} (+${a.bonus} AC)`,
          value,
        })),
      ],
      error: "",
      // gear id -> why its last change failed
      cardErrors: {},
      listError: "",
    };
  },
  computed: {
    ...mapGetters(["getKey", "editStatus"]),
  },

  components: { CatalogPicker },
  methods: {
    ...mapActions(["addGear", "deleteGear", "updateGear"]),
    // armor bonus from the book unless it was already customized
    bookBonus(type, current) {
      const book = (ARMOR_TABLE[type] || {}).bonus;
      return book === undefined
        ? 0
        : current &&
          !Object.values(ARMOR_TABLE).some((a) => a.bonus === Number(current))
        ? current
        : book;
    },
    async add(info) {
      this.listError = "";
      try {
        await this.addGear(info);
      } catch (e) {
        this.listError = errorMessage(e);
      }
    },
    fromCatalog(item) {
      this.add({
        key: this.getKey.key,
        data: {
          gammaCharacterSheet: this.char.id,
          name: item.name,
          note: item.description,
          armor_type: item.armor_type,
          ac_bonus: item.ac_bonus,
          equipped: false,
        },
      });
    },
    reset() {
      this.$refs.form.reset();
      this.ac_bonus = 0;
      this.armor_type = "";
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
          ac_bonus: Number(this.ac_bonus) || 0,
          armor_type: this.armor_type || "",
          weight: this.weight === "" ? null : this.weight,
          equipped: this.equipped,
        },
      };
      try {
        await this.addGear(info);
        this.reset();
      } catch (e) {
        this.error = errorMessage(e);
      }
    },
    clearError(id) {
      this.listError = "";
      this.$delete(this.cardErrors, id);
    },
    // gear the server no longer has leaves the list, so say it above
    showError(id, e) {
      if (this.char.gear.some((i) => i.id === id))
        this.$set(this.cardErrors, id, errorMessage(e));
      else this.listError = errorMessage(e);
    },
    async deleteItem(id) {
      this.clearError(id);
      try {
        await this.deleteGear({ key: this.getKey.key, id });
      } catch (e) {
        this.showError(id, e);
      }
    },
    async editItem(item) {
      this.clearError(item.id);
      try {
        await this.updateGear({
          key: this.getKey.key,
          id: item.id,
          data: {
            gammaCharacterSheet: this.char.id,
            name: item.name,
            note: item.note,
            ac_bonus: Number(item.ac_bonus) || 0,
            armor_type: item.armor_type || "",
            weight: item.weight === "" ? null : item.weight,
            equipped: item.equipped,
          },
        });
      } catch (e) {
        this.showError(item.id, e);
      }
    },
  },
};
</script>
