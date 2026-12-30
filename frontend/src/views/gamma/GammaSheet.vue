<template>
  <div class="about">
    <div class="play">
      <form enctype="multipart/form-data" @submit.prevent="handleSubmit">
        <div id="gamma-charactersheet">
          <div class="soft-info">
            <div>
              <v-toolbar color="light-blue darken-3" dark>
                <v-text-field
                  persistent-hint
                  :hint="
                    originHint(
                      char.origin1_first,
                      char.origin2_second
                    ).toString()
                  "
                  class="headline"
                  v-model="char.name"
                  required
                ></v-text-field>
              </v-toolbar>
              <v-card>
                <v-container fluid grid-list-lg>
                  <v-layout row wrap>
                    <v-flex xs12>
                      <EncounterDialog :char="char" @save="save" />
                    </v-flex>
                    <v-flex xs12>
                      <v-card color="blue-grey lighten-1">
                        <ProfileImage :img="char.image" />

                        <LevelUp :char="char" @save="save">
                          <v-text-field
                            dark
                            v-model.number="char.xp"
                            type="number"
                            min="0"
                            label="XP"
                            hide-details
                          ></v-text-field>
                        </LevelUp>
                      </v-card>
                    </v-flex>

                    <v-flex xs12>
                      <v-card color="light-blue lighten-2">
                        <v-layout id="hp" row align-center>
                          <v-flex xs4>
                            <v-text-field
                              required
                              label="HP"
                              type="number"
                              v-model.number="char.hp"
                              :suffix="`/ ${maxHP(char)}`"
                              hide-details
                            ></v-text-field>
                          </v-flex>
                          <v-flex xs3>
                            <v-text-field
                              v-model="char.temp"
                              label="Temp"
                              hide-details
                            ></v-text-field>
                          </v-flex>
                          <v-flex xs5 class="hp-status">
                            <span v-if="Number(char.hp) <= 0" class="hp-flag"
                              >Dying</span
                            >
                            <span
                              v-else-if="Number(char.hp) <= bloodied(char)"
                              class="hp-flag"
                              >Bloodied</span
                            >
                            <div class="caption">
                              Bloodied at {{ bloodied(char) }}
                            </div>
                            <div v-if="char.death_fails" class="caption">
                              Death saves failed: {{ char.death_fails }}/3
                            </div>
                          </v-flex>
                        </v-layout>
                        <div class="rests">
                          <v-btn
                            small
                            flat
                            title="About 5 minutes: all HP back, encounter powers renew, Alpha cards refresh, death saves reset (p.24)"
                            @click="rest(false)"
                            >Short rest</v-btn
                          >
                          <v-btn
                            small
                            flat
                            title="6 hours, once a day: as a short rest, and Omega Tech untaps. Needed before you level up (p.24)"
                            @click="rest(true)"
                            >Extended rest</v-btn
                          >
                        </div>
                        <v-divider light></v-divider>

                        <AbilityCard :char="char" />
                        <v-card-actions>
                          <div class="saves">
                            <ChipSet :char="char" />
                          </div>
                        </v-card-actions>
                      </v-card>
                    </v-flex>

                    <v-flex>
                      <v-card color="blue-grey lighten-1">
                        <SkillsCard :char="char" />
                        <v-layout class="skills">
                          <div>
                            <OverChargeCard :char="char" />
                          </div>
                        </v-layout>
                        <v-divider light></v-divider>
                        <div class="buttons pa-1">
                          <input
                            @click="showPicture"
                            type="button"
                            value="Change Picture"
                          />
                        </div>
                        <v-flex v-if="changePicture">
                          <PictureInput
                            v-model="char.image"
                            label="Picture URL"
                          />
                        </v-flex>
                        <div class="buttons pa-1">
                          <div
                            v-if="
                              editStatus.status && editStatus.id === char.id
                            "
                          >
                            <input type="submit" value="Saved!" />
                          </div>
                          <div v-else>
                            <input type="submit" value="Submit" />
                          </div>
                        </div>
                      </v-card>
                    </v-flex>
                  </v-layout>
                </v-container>
              </v-card>
            </div>
          </div>
          <v-card class="tabs scroll">
            <div>
              <v-tabs
                class="fixed-tabs-bar"
                show-arrows
                grow
                v-model="active"
                color="light-blue darken-3"
                dark
                slider-color="white"
              >
                <v-tab ripple :key="1">Defenses</v-tab>
                <v-tab ripple :key="2">Powers</v-tab>
                <v-tab ripple :key="3">Inventory</v-tab>
                <v-tab ripple :key="4">Gear</v-tab>
                <v-tab ripple :key="5">Weapons</v-tab>
                <v-tab ripple :key="6">Alpha Mutations</v-tab>
                <v-tab ripple :key="7">Omega Tech</v-tab>
                <v-tab ripple :key="8">Details</v-tab>

                <v-tab-item lazy>
                  <v-card :key="1" flat>
                    <DefenseTabCard :char="char" />
                  </v-card>
                </v-tab-item>
                <v-tab-item lazy>
                  <v-card :key="2" flat>
                    <PowersTab :char="char" @save="save" />
                  </v-card>
                </v-tab-item>
                <v-tab-item lazy>
                  <v-card :key="3" flat>
                    <InventoryTab :char="char" />
                  </v-card>
                </v-tab-item>
                <v-tab-item lazy>
                  <v-card :key="4" flat>
                    <GearTab :char="char" />
                  </v-card>
                </v-tab-item>
                <v-tab-item lazy>
                  <v-card :key="5" flat>
                    <WeaponTab :char="char" @save="save" />
                  </v-card>
                </v-tab-item>
                <v-tab-item lazy>
                  <v-card :key="6" flat class="pa-3">
                    <AlphaMutations :char="char" manage @save="save" />
                  </v-card>
                </v-tab-item>
                <v-tab-item lazy>
                  <v-card :key="7" flat class="pa-3">
                    <OmegaTech :char="char" manage @save="save" />
                  </v-card>
                </v-tab-item>
                <v-tab-item lazy>
                  <v-card :key="8" flat class="pa-3">
                    <RoleplayDetails
                      :value="char.roleplay"
                      :origins="`${char.origin1_first} ${char.origin2_second}`"
                      @input="(roleplay) => save({ roleplay })"
                    />
                    <PortraitPrompt :prompt="portrait" />
                  </v-card>
                </v-tab-item>
              </v-tabs>
            </div>
          </v-card>
        </div>
      </form>
    </div>
  </div>
</template>
<style scope>
.rests {
  margin-top: 6px;
  display: flex;
  justify-content: flex-end;
  padding: 0 8px 4px;
}
.rests .v-btn {
  margin: 0 0 0 4px;
}
.hp-status {
  text-align: right;
  padding-right: 16px !important;
  white-space: nowrap;
}
.hp-flag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 10px;
  background: #c62828;
  color: white;
  font-weight: bold;
  font-size: 12px;
}
.scroll {
  overflow-y: auto;
}
.fixed-tabs-bar .v-tabs__bar {
  position: -webkit-sticky;
  position: sticky;
  top: 0rem;
  z-index: 2;
}
</style>

<script>
import { mapGetters, mapActions } from "vuex";
import {
  capString,
  abilityMod,
  setOverChargeMod,
  addToCompareTwo,
  maxHP,
  bloodied,
} from "../../config/config.js";
import { refreshAlpha } from "../../config/alpha.js";
import AlphaMutations from "@/components/gamma/AlphaMutations";
import ProfileImage from "@/components/gamma/ProfileImage";
import DefenseTabCard from "@/components/gamma/DefenseTabCard";
import PowersTab from "@/components/gamma/PowersTab";
import LevelUp from "@/components/gamma/LevelUp";
import EncounterDialog from "@/components/gamma/EncounterDialog";
import OmegaTech from "@/components/gamma/OmegaTech";
import { rebuildDeck } from "../../config/omega.js";
import RoleplayDetails from "@/components/gamma/RoleplayDetails";
import PictureInput from "@/components/PictureInput";
import PortraitPrompt from "@/components/PortraitPrompt";
import { sheetPortraitPrompt } from "../../config/roleplay.js";
import AbilityCard from "@/components/gamma/AbilityCard";
import ChipSet from "@/components/gamma/ChipSet";
import SkillsCard from "@/components/gamma/SkillsCard";
import OverChargeCard from "@/components/gamma/OverChargeCard";
import InventoryTab from "@/components/gamma/InventoryTab";
import GearTab from "@/components/gamma/GearTab";
import WeaponTab from "@/components/gamma/WeaponsTab";
//(Ability Score – 10) / 2

export default {
  data() {
    return {
      id: this.$route.params.id,
      changePicture: false,
      active: 0,
    };
  },
  name: "play",
  components: {
    ChipSet,
    AbilityCard,
    ProfileImage,
    DefenseTabCard,
    PowersTab,
    LevelUp,
    EncounterDialog,
    OmegaTech,
    AlphaMutations,
    RoleplayDetails,
    PictureInput,
    PortraitPrompt,
    SkillsCard,
    OverChargeCard,
    InventoryTab,
    GearTab,
    WeaponTab,
  },
  computed: {
    // rebuilt whenever the character's details, gear or inventory change
    portrait() {
      return sheetPortraitPrompt(this.char);
    },
    ...mapGetters(["getKey", "editStatus", "char", "alphaCatalog"]),
  },
  methods: {
    ...mapActions(["fetchCharacter", "updateCharacter", "fetchAlphaCatalog"]),
    capString,
    abilityMod,
    setOverChargeMod,
    addToCompareTwo,
    maxHP,
    bloodied,
    originHint(first, second) {
      return first + " " + second;
    },
    showPicture() {
      this.changePicture = !this.changePicture;
    },
    // Rests (p.24): both restore all HP and reset death saves; Alpha cards
    // are refreshed. An extended rest also untaps readied Omega Tech.
    rest(extended) {
      this.save({
        // the server's max holds old out-of-range stats to their limits (Q12)
        hp: (this.char.derived || {}).max_hp || maxHP(this.char),
        temp: "",
        death_fails: 0,
        // discard and redraw; an extended rest returns your deck first (p.68)
        ...refreshAlpha(this.char, this.alphaCatalog, { rebuild: extended }),
        ...(extended
          ? {
              omega_tech: (this.char.omega_tech || []).map((c) => ({
                ...c,
                used: false,
              })),
              // discarded cards go back into your deck (p.70)
              omega_cards: rebuildDeck(
                this.char.omega_cards || [],
                this.char.omega_tech || []
              ),
            }
          : {}),
      });
    },
    handleSubmit() {
      this.save();
    },
    // Saves the editable fields plus any extra changes (level up, power picks).
    save(patch = {}) {
      this.updateCharacter({
        key: this.getKey.key,
        id: this.id,
        data: {
          name: this.char.name,
          lvl: this.char.lvl,
          image: this.char.image,
          temp: this.char.temp,
          hp: this.char.hp,
          xp: Number(this.char.xp) || 0,
          ...patch,
        },
      });
    },
  },
  created() {
    const info = {
      key: this.getKey.key,
      id: this.id,
    };
    this.fetchCharacter(info);
    this.fetchAlphaCatalog(); // rests and encounters redraw Alpha cards
  },
};
</script>
