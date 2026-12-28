<template>
  <div>
    <CatalogPicker
      :kinds="['armor']"
      label="Add armor from the catalog (p.73)"
      @add="fromCatalog"
    />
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
          <v-btn
            flat
            small
            color="cyan darken-2"
            @click="editItem(item, index)"
          >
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
          <v-btn class="mr-4" @click="send">Submit</v-btn>
          <v-btn class="mr-4" @click="reset">Reset</v-btn>
        </v-form>
      </v-layout>
    </div>
  </div>
</template>
<style scope>
.btnDiv {
  display: flex;
  margin: 0;
}

.table-area {
  margin: 0px;
}
table {
  font-family: arial, sans-serif;
  border-collapse: collapse;
  width: 100%;
}

/* tighten inputs inside the table cells only; this <style> block isn't
   scoped, so a bare .v-input here used to pull up inputs on every page */
td .v-input {
  margin-bottom: -17px;
}

td,
th {
  border: 1px solid #dddddd;
  text-align: left;
  padding: 3px;
}

tr:nth-child(even) {
  background-color: #dddddd;
  color: #263238;
}

.v-input--switch__track,
.success--text {
  color: green;
}
</style>
<script>
import { mapGetters, mapActions } from "vuex";
import { ARMOR_TABLE } from "../../../config/encounter.js";
import CatalogPicker from "./CatalogPicker";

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
      edit: false,
      id: "",
      index: "",
    };
  },
  computed: { ...mapGetters(["getKey", "editStatus"]) },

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
    fromCatalog(item) {
      this.addGear({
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
      this.edit = false;
      this.id = "";
      this.index = "";
    },
    send() {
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
      this.addGear(info);
      this.reset();
    },
    deleteItem(id) {
      const info = {
        key: this.getKey.key,
        id: id,
      };
      this.deleteGear(info);
    },
    editItem(item, index) {
      this.id = item.id;
      this.name = item.name;
      this.note = item.note;
      this.ac_bonus = item.ac_bonus;
      this.armor_type = item.armor_type;
      this.weight = item.weight;
      this.equipped = item.equipped;
      this.index = index;
      const info = {
        key: this.getKey.key,
        id: this.id,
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
      this.updateGear(info);
      this.reset();
    },
  },
};
</script>
