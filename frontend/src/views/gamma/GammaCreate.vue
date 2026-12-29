<template>
  <div class="cgwc">
    <img alt="Vue logo" src="../../assets/globs.png" />
    <div class="create">
      <v-stepper v-model="step" class="create__stepper">
        <v-stepper-header>
          <v-stepper-step
            :complete="step > 1"
            step="1"
            color="light-blue darken-3"
            >Origins</v-stepper-step
          >
          <v-divider></v-divider>
          <v-stepper-step
            :complete="step > 2"
            step="2"
            color="light-blue darken-3"
            >Stats</v-stepper-step
          >
          <v-divider></v-divider>
          <v-stepper-step
            :complete="step > 3"
            step="3"
            color="light-blue darken-3"
            >Gear</v-stepper-step
          >
          <v-divider></v-divider>
          <v-stepper-step
            :complete="step > 4"
            step="4"
            color="light-blue darken-3"
            >Details</v-stepper-step
          >
          <v-divider></v-divider>
          <v-stepper-step step="5" color="light-blue darken-3"
            >Create</v-stepper-step
          >
        </v-stepper-header>

        <v-stepper-items>
          <!-- 1. Origins (p.34): roll two, pick the pair you like best -->
          <v-stepper-content step="1">
            <p class="lead">
              Your two origins decide your mutations, powers and look. Roll
              three pairs and pick one (p.34).
            </p>
            <v-btn color="light-blue darken-3" dark @click="rollOrigins">
              <v-icon left>casino</v-icon>
              {{ pairs.length ? "Roll again" : "Roll origins" }}
            </v-btn>
            <div class="pairs">
              <div
                v-for="(pair, i) in pairs"
                :key="i"
                class="pair"
                :class="{ chosen: chosen === i }"
                @click="pick(i)"
              >
                <div v-for="(o, j) in pair" :key="o.id" class="origin">
                  <div class="caption">
                    {{ j ? "Secondary" : "Primary" }} origin
                  </div>
                  <h3>{{ o.origin }}</h3>
                  <div class="caption">
                    {{ o.ability }} · {{ o.bonus }} · {{ o.skill }} +4
                  </div>
                  <div v-if="o.defense" class="trait">{{ o.defense }}</div>
                  <div v-if="o.lvl_1" class="trait">{{ o.lvl_1 }}</div>
                  <div class="caption power-name">
                    Novice: {{ powerName(o.novice) }}
                  </div>
                </div>
                <v-btn
                  small
                  :color="chosen === i ? 'green' : ''"
                  :dark="chosen === i"
                  @click.stop="pick(i)"
                >
                  {{ chosen === i ? "Chosen" : "Choose" }}
                </v-btn>
              </div>
            </div>
            <div class="nav">
              <v-btn
                color="light-blue darken-3"
                :dark="chosen !== null"
                :disabled="chosen === null"
                @click="step = 2"
              >
                Next: stats
              </v-btn>
            </div>
          </v-stepper-content>

          <!-- 2. Ability scores, skills, numbers (pp.30-32) -->
          <v-stepper-content step="2">
            <template v-if="sheet">
              <v-layout row wrap>
                <v-flex xs12 sm6 class="px-2">
                  <v-text-field
                    v-model="sheet.name"
                    label="Name"
                    hint="Rolled at random; type your own or roll again"
                    persistent-hint
                    append-outer-icon="casino"
                    @click:append-outer="sheet.name = randomName()"
                  ></v-text-field>
                </v-flex>
                <v-flex xs12 sm6 class="px-2">
                  <PictureInput
                    v-model="sheet.image"
                    label="Picture URL (optional)"
                  />
                </v-flex>
              </v-layout>
              <p class="caption mt-4">
                {{ sheet.origin1_first }} gets 18 in its ability and
                {{ sheet.origin2_second }} gets 16 (20 if they share one); the
                rest are 3d6 (p.30).
              </p>
              <div class="abilities">
                <div v-for="a in abilityList" :key="a.key" class="ability">
                  <div class="caption">{{ a.label }}</div>
                  <div class="big">{{ sheet[a.key] }}</div>
                  <div class="caption">{{ signed(mod(sheet[a.key])) }}</div>
                </div>
              </div>
              <div class="numbers">
                <span
                  ><b>{{ hp }}</b> HP (12 + Constitution)</span
                >
                <span v-for="(v, k) in defs" :key="k"
                  ><b>{{ v }}</b> {{ k }}</span
                >
                <span
                  ><b>{{ init }}</b> initiative</span
                >
              </div>
              <p class="caption">
                Skill bonuses: {{ skillLine }}. AC goes up with the armor you
                pick next.
              </p>
            </template>
            <div class="nav">
              <v-btn flat @click="step = 1">Back</v-btn>
              <v-btn color="light-blue darken-3" dark @click="step = 3"
                >Next: gear</v-btn
              >
            </div>
          </v-stepper-content>

          <!-- 3. Gear up (p.72, 75) -->
          <v-stepper-content step="3">
            <p class="lead">
              Take armor, one melee weapon, one ranged weapon and an explorer's
              kit, then roll 1d4 + 1 times on the Starting Gear table (p.72,
              75).
            </p>
            <v-layout row wrap>
              <v-flex xs12 sm6 md3 class="px-2">
                <v-select
                  v-model="armor"
                  :items="armorItems"
                  item-text="name"
                  return-object
                  clearable
                  label="Armor (p.73)"
                  :hint="
                    armor ? armor.description : 'No armor: AC uses DEX/INT only'
                  "
                  persistent-hint
                ></v-select>
              </v-flex>
              <v-flex xs12 sm6 md3 class="px-2">
                <v-select
                  v-model="shield"
                  :items="shieldItems"
                  item-text="name"
                  return-object
                  clearable
                  label="Shield (optional)"
                  :hint="shield ? shield.description : 'Takes one hand'"
                  persistent-hint
                ></v-select>
              </v-flex>
              <v-flex xs12 sm6 md3 class="px-2">
                <v-select
                  v-model="melee"
                  :items="meleeItems"
                  item-text="name"
                  return-object
                  clearable
                  label="Melee weapon"
                  :hint="melee ? melee.description : ''"
                  persistent-hint
                ></v-select>
              </v-flex>
              <v-flex xs12 sm6 md3 class="px-2">
                <v-select
                  v-model="ranged"
                  :items="rangedItems"
                  item-text="name"
                  return-object
                  clearable
                  label="Ranged weapon"
                  :hint="ranged ? ranged.description : ''"
                  persistent-hint
                ></v-select>
              </v-flex>
            </v-layout>

            <div class="kit">
              <label class="trade">
                <input
                  v-model="tradeKit"
                  type="checkbox"
                  :disabled="!!gearRolls"
                />
                Trade the explorer's kit for an extra Starting Gear roll
              </label>
              <div v-if="!tradeKit" class="caption">
                Explorer's kit:
                {{ (kit || {}).contents ? kit.contents.join(", ") : "" }}
              </div>
            </div>

            <div class="rolls">
              <v-btn
                color="teal darken-2"
                :dark="!gearRolls"
                :disabled="!!gearRolls"
                @click="rollGear"
              >
                <v-icon left>casino</v-icon>Roll starting gear
              </v-btn>
              <template v-if="gearRolls">
                <span class="caption">
                  1d4 + 1{{ tradeKit ? " + 1" : "" }} =
                  {{ gearRolls.rolls }} rolls:
                </span>
                <span v-for="(r, i) in gearRolls.results" :key="i" class="roll">
                  <b>{{ r.d20 }}</b>
                  {{
                    r.rollTwice
                      ? "roll twice"
                      : r.junk
                      ? `Ancient junk ${r.junk.join(" & ")}`
                      : ""
                  }}
                </span>
              </template>
            </div>

            <div v-if="rolledItems.length" class="loot">
              <div v-for="(item, i) in rolledItems" :key="i" class="loot-item">
                <b>{{ item.name }}</b
                ><span v-if="item.quantity > 1"> ×{{ item.quantity }}</span>
                <span class="caption">
                  {{
                    item.kind === "junk" ? "Ancient junk" : item.description
                  }}</span
                >
              </div>
            </div>

            <div class="nav">
              <v-btn flat @click="step = 2">Back</v-btn>
              <v-btn
                color="light-blue darken-3"
                :dark="!!gearRolls"
                :disabled="!gearRolls"
                @click="step = 4"
              >
                Next: details
              </v-btn>
            </div>
          </v-stepper-content>

          <!-- 4. Roleplaying details (pp.65-66), all optional -->
          <v-stepper-content step="4">
            <p class="lead">
              Optional: give {{ sheet ? sheet.name : "your character" }} a
              personality, a mannerism, a look and a past. You can fill this in
              later on the sheet's Details tab.
            </p>
            <RoleplayDetails
              v-if="sheet"
              v-model="sheet.roleplay"
              :origins="`${sheet.origin1_first} ${sheet.origin2_second}`"
            />
            <div class="nav">
              <v-btn flat @click="step = 3">Back</v-btn>
              <v-btn color="light-blue darken-3" dark @click="step = 5">
                Next: review
              </v-btn>
            </div>
          </v-stepper-content>

          <!-- 5. Review and create -->
          <v-stepper-content step="5">
            <template v-if="sheet">
              <h2>{{ sheet.name }}</h2>
              <p>
                {{ sheet.origin1_first }} {{ sheet.origin2_second }} ·
                {{ hp }} HP
              </p>
              <ul class="summary">
                <li v-if="armor">
                  <b>Armor:</b> {{ armor.name }} (+{{ armor.ac_bonus }} AC)
                </li>
                <li v-if="shield">
                  <b>Shield:</b> {{ shield.name }} (+{{ shield.ac_bonus }} AC)
                </li>
                <li><b>AC:</b> {{ defs.AC }}</li>
                <li v-if="melee"><b>Melee:</b> {{ melee.name }}</li>
                <li v-if="ranged"><b>Ranged:</b> {{ ranged.name }}</li>
                <li>
                  <b>Inventory:</b> {{ inventoryNames.join(", ") || "nothing" }}
                </li>
                <li v-if="personalityLine">
                  <b>Personality:</b> {{ personalityLine }}
                </li>
              </ul>

              <PortraitPrompt :prompt="portrait" />
            </template>
            <v-alert :value="!!error" type="error" color="red">{{
              error
            }}</v-alert>
            <div class="nav">
              <v-btn flat @click="step = 4">Back</v-btn>
              <v-btn
                color="green darken-2"
                dark
                :loading="saving"
                @click="create"
              >
                Create character
              </v-btn>
            </div>
          </v-stepper-content>
        </v-stepper-items>
      </v-stepper>
    </div>
  </div>
</template>

<script>
import api from "../../lib/api";
import { mapActions, mapGetters } from "vuex";
import { createCharacter, randomName } from "@/components/gamma/createGWC";
import { portraitPrompt } from "../../config/roleplay.js";
import RoleplayDetails from "@/components/gamma/RoleplayDetails";
import PictureInput from "@/components/PictureInput";
import PortraitPrompt from "@/components/PortraitPrompt";
import { abilityMod, setStartHP } from "../../config/config.js";
import {
  defenses,
  initiativeMod,
  WEAPON_TABLE,
} from "../../config/encounter.js";
import {
  startingGearRolls,
  itemsForRolls,
  isMelee,
  isRanged,
} from "../../config/catalog.js";

const API = "/api/gamma-world";

export default {
  name: "CreateGammaChar",
  components: { RoleplayDetails, PictureInput, PortraitPrompt },
  data() {
    return {
      step: 1,
      pairs: [],
      chosen: null,
      sheet: null,
      armor: null,
      shield: null,
      melee: null,
      ranged: null,
      tradeKit: false,
      gearRolls: null,
      saving: false,
      error: "",
      abilityList: [
        { key: "strength", label: "STR" },
        { key: "constitution", label: "CON" },
        { key: "dexterity", label: "DEX" },
        { key: "intelligence", label: "INT" },
        { key: "wisdom", label: "WIS" },
        { key: "charisma", label: "CHA" },
      ],
    };
  },
  computed: {
    ...mapGetters(["getKey", "catalog"]),
    armorItems() {
      return this.catalog.filter(
        (c) => c.kind === "armor" && c.armor_type !== "shield"
      );
    },
    shieldItems() {
      return this.catalog.filter((c) => c.armor_type === "shield");
    },
    meleeItems() {
      return this.catalog.filter(isMelee);
    },
    rangedItems() {
      return this.catalog.filter(isRanged);
    },
    kit() {
      return this.catalog.find((c) => c.name === "Explorer's kit");
    },
    hp() {
      return this.sheet ? setStartHP(this.sheet.constitution) : 0;
    },
    preview() {
      const gear = [this.armor, this.shield]
        .filter(Boolean)
        .map((g) => ({ ...g, equipped: true }));
      return { ...this.sheet, lvl: 1, gear };
    },
    defs() {
      return this.sheet ? defenses(this.preview) : {};
    },
    init() {
      return this.sheet ? initiativeMod(this.preview) : 0;
    },
    skillLine() {
      if (!this.sheet) return "";
      return [1, 2, 3]
        .filter((n) => this.sheet[`skill${n}`])
        .map(
          (n) => `${this.sheet[`skill${n}`]} +${this.sheet[`skill${n}_mod`]}`
        )
        .join(", ");
    },
    rolledItems() {
      return this.gearRolls
        ? itemsForRolls(this.gearRolls.results, this.catalog)
        : [];
    },
    // kits unpack into their contents (p.76)
    inventory() {
      const items = [
        ...(this.tradeKit || !this.kit ? [] : [this.kit]),
        ...this.rolledItems,
      ];
      return items.flatMap((item) =>
        item.kind === "kit"
          ? item.contents.map((name) => {
              const found = this.catalog.find((c) => c.name === name);
              return {
                name,
                description: found ? found.description : "",
                quantity: 1,
              };
            })
          : [
              {
                name: item.name,
                description: item.description,
                quantity: item.quantity || 1,
              },
            ]
      );
    },
    portrait() {
      const s = this.sheet || {};
      const rp = s.roleplay || {};
      return portraitPrompt({
        name: s.name,
        origins: [s.origin1_first, s.origin2_second],
        appearance: rp.appearance || "",
        mannerism: rp.mannerism || "",
        personality: Object.values(rp.personality || {}),
        gear: [this.armor, this.shield, this.melee, this.ranged].map(
          (g) => g && g.name
        ),
        carrying: this.inventoryNames,
        background: rp.background || {},
      });
    },
    personalityLine() {
      const p =
        (this.sheet &&
          this.sheet.roleplay &&
          this.sheet.roleplay.personality) ||
        {};
      return Object.values(p).join(", ");
    },
    inventoryNames() {
      return this.inventory.map((i) =>
        i.quantity > 1 ? `${i.name} ×${i.quantity}` : i.name
      );
    },
  },
  created() {
    this.fetchCatalog();
  },
  methods: {
    ...mapActions(["fetchCatalog"]),
    async rollOrigins() {
      const rolls = await Promise.all(
        [0, 1, 2].map(() =>
          api.get(`${API}/quick-characters/`, { public: true })
        )
      );
      this.pairs = rolls.map((r) => r.data);
      this.chosen = null;
      this.sheet = null;
    },
    pick(i) {
      this.chosen = i;
      // ability scores, skills and defenses are rolled once per pick
      this.sheet = { ...createCharacter(...this.pairs[i]), roleplay: {} };
    },
    randomName,
    powerName(text) {
      return (text || "").split(" - ")[0];
    },
    mod(score) {
      return Number(abilityMod(score)) || 0;
    },
    signed: (n) => (n >= 0 ? `+${n}` : `${n}`),
    rollGear() {
      this.gearRolls = startingGearRolls({ tradeKit: this.tradeKit });
    },
    weaponData(item, id) {
      const row = WEAPON_TABLE.find((w) => w.key === item.weapon_category);
      return {
        gammaCharacterSheet: id,
        name: item.name,
        note: "",
        category: row.key,
        ability_modifier: row.pair,
        accuracy: row.accuracy,
        dice: row.dice,
        range: row.range || "",
        bonus: 0,
        equipped: true,
      };
    },
    async create() {
      this.saving = true;
      this.error = "";
      try {
        const { data: sheet } = await api.post(`${API}/characters/`, {
          ...this.sheet,
          hp: this.hp,
        });
        const posts = [];
        [this.armor, this.shield].filter(Boolean).forEach((g) =>
          posts.push(
            api.post(`${API}/gear/`, {
              gammaCharacterSheet: sheet.id,
              name: g.name,
              note: g.description,
              armor_type: g.armor_type,
              ac_bonus: g.ac_bonus,
              equipped: true,
            })
          )
        );
        [this.melee, this.ranged]
          .filter(Boolean)
          .forEach((w) =>
            posts.push(
              api.post(`${API}/weapons/`, this.weaponData(w, sheet.id))
            )
          );
        this.inventory.forEach((item) =>
          posts.push(
            api.post(`${API}/inventory-items/`, {
              gammaCharacterSheet: sheet.id,
              name: item.name,
              note: item.description || "",
              quantity: item.quantity,
              cost: "",
            })
          )
        );
        await Promise.all(posts);
        this.$router.push(`/gamma-world/characters/${sheet.id}`);
      } catch (e) {
        this.error = "Couldn't save the character. Is the backend running?";
      } finally {
        this.saving = false;
      }
    },
  },
};
</script>

<style scoped lang="scss">
.create {
  max-width: 1100px;
  margin: 0 auto;
  padding: 0 12px 24px;
  text-align: left;
}
.lead {
  font-size: 15px;
}
.pairs {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 12px;
  margin: 16px 0;
}
.pair {
  border: 2px solid #e0e0e0;
  border-radius: 8px;
  padding: 12px;
  cursor: pointer;
  background: #fafbfc;
  &.chosen {
    border-color: #2e7d32;
    background: #f1f8e9;
  }
  .v-btn {
    margin: 8px 0 0;
  }
}
.origin {
  margin-bottom: 10px;
  h3 {
    color: #1a237e;
  }
  .trait {
    font-size: 13px;
    margin-top: 4px;
  }
  .power-name {
    margin-top: 4px;
    font-weight: bold;
  }
}
.abilities {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  gap: 8px;
  text-align: center;
  margin: 8px 0 12px;
  .big {
    font-size: 26px;
    font-weight: bold;
    color: var(--gw-score);
  }
}
.numbers {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  font-size: 15px;
  margin-bottom: 8px;
}
.trade {
  display: block;
  font-size: 15px;
  cursor: pointer;
  margin-bottom: 4px;
}
.kit,
.rolls {
  margin: 16px 0 8px;
}
.rolls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  .v-btn {
    margin: 0;
  }
  .roll {
    padding: 2px 8px;
    border-radius: 10px;
    border: 1px solid var(--arc-line);
    background: var(--arc-box);
    color: var(--arc-ink);
    font-size: 13px;
  }
}
.loot {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 6px;
  margin-bottom: 8px;
}
.loot-item {
  padding: 6px 10px;
  border-left: 3px solid var(--arc-teal);
  background: var(--arc-box);
  color: var(--arc-ink);
  font-size: 14px;
}
.summary {
  margin: 8px 0 16px 18px;
}
.nav {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
  .v-btn {
    margin-right: 0;
  }
}
</style>
<style>
/* play.css makes field messages white for the character sheet; undo it here */
.create .v-messages__message {
  font-size: 12px !important;
  margin-bottom: 0;
  color: var(--arc-ink); /* set in every look; dark on paper, light on dark */
  font-weight: normal;
}
</style>
