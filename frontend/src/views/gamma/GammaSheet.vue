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
                      <EncounterDialog
                        :char="char"
                        :save-error="errorAt('encounter')"
                        @save="(patch) => save(patch, 'encounter')"
                      />
                    </v-flex>
                    <v-flex xs12>
                      <v-card color="blue-grey lighten-1">
                        <ProfileImage :img="char.image" />

                        <LevelUp :char="char">
                          <v-text-field
                            dark
                            v-model.number="char.xp"
                            type="number"
                            min="0"
                            label="XP"
                            hide-details
                          ></v-text-field>
                        </LevelUp>
                        <RollResult :entry="errorAt('level') || latest.level" />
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
                              :suffix="`/ ${numbers.max_hp}`"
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
                              v-else-if="Number(char.hp) <= numbers.bloodied"
                              class="hp-flag"
                              >Bloodied</span
                            >
                            <div class="caption">
                              Bloodied at {{ numbers.bloodied }}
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
                            :disabled="busy"
                            title="About 5 minutes: all HP back, encounter powers renew, Alpha cards refresh, death saves reset (p.24)"
                            @click="rest(false)"
                            >Short rest</v-btn
                          >
                          <v-btn
                            small
                            flat
                            :disabled="busy"
                            title="6 hours, once a day: as a short rest, Omega Tech untaps, and discharged Omega cards you haven't salvaged are discarded. Needed before you level up (p.24, p.69)"
                            @click="rest(true)"
                            >Extended rest</v-btn
                          >
                        </div>
                        <RollResult :entry="errorAt('rests') || rested" />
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
                        <RollResult :entry="errorAt('submit')" />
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
                    <RollResult :entry="errorAt('powers')" />
                    <PowersTab
                      :char="char"
                      @save="(patch) => save(patch, 'powers')"
                    />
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
                    <RollResult :entry="errorAt('weapons')" />
                    <WeaponTab
                      :ammo-key="refusals.weapons"
                      :char="char"
                      @save="(patch) => save(patch, 'weapons')"
                    />
                  </v-card>
                </v-tab-item>
                <v-tab-item lazy>
                  <v-card :key="6" flat class="pa-3">
                    <RollResult :entry="errorAt('alpha') || latest.alpha" />
                    <AlphaMutations
                      :char="char"
                      manage
                      @save="(patch) => save(patch, 'alpha')"
                    />
                  </v-card>
                </v-tab-item>
                <v-tab-item lazy>
                  <v-card :key="7" flat class="pa-3">
                    <RollResult :entry="errorAt('omega') || latest.omega" />
                    <OmegaTech
                      :char="char"
                      manage
                      @save="(patch) => save(patch, 'omega')"
                    />
                  </v-card>
                </v-tab-item>
                <v-tab-item lazy>
                  <v-card :key="8" flat class="pa-3">
                    <RollResult
                      :entry="errorAt('details') || latest.roleplay"
                    />
                    <RoleplayDetails
                      :key="refusals.details"
                      :value="char.roleplay"
                      :origins="`${char.origin1_first} ${char.origin2_second}`"
                      @input="(roleplay) => save({ roleplay }, 'details')"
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
/* border follows the text, so it reads on any look's card */
.roll-result.save-error {
  border-left-color: currentColor;
  font-weight: bold;
}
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
import AlphaMutations from "@/components/gamma/AlphaMutations";
import ProfileImage from "@/components/gamma/ProfileImage";
import DefenseTabCard from "@/components/gamma/DefenseTabCard";
import PowersTab from "@/components/gamma/PowersTab";
import LevelUp from "@/components/gamma/LevelUp";
import EncounterDialog from "@/components/gamma/EncounterDialog";
import OmegaTech from "@/components/gamma/OmegaTech";
import RoleplayDetails from "@/components/gamma/RoleplayDetails";
import PictureInput from "@/components/PictureInput";
import PortraitPrompt from "@/components/PortraitPrompt";
import RollResult from "@/components/RollResult";
import rollLog from "../../lib/rolllog.js";
import serialQueue from "../../lib/serialQueue.js";
import { errorMessage } from "../../modules/user.js";
import { sheetPortraitPrompt } from "../../config/roleplay.js";
import AbilityCard from "@/components/gamma/AbilityCard";
import ChipSet from "@/components/gamma/ChipSet";
import SkillsCard from "@/components/gamma/SkillsCard";
import OverChargeCard from "@/components/gamma/OverChargeCard";
import InventoryTab from "@/components/gamma/InventoryTab";
import GearTab from "@/components/gamma/GearTab";
import WeaponTab from "@/components/gamma/WeaponsTab";
export default {
  mixins: [rollLog("gamma-world")],
  provide() {
    // `busy` is a function so the children's renders track it
    return {
      run: this.run,
      busy: () => this.busy,
      // the Alpha deck editor's list of boosters in the GM's deck (p.66)
      gmBoosters: {
        ids: () => this.char.gm_alpha_boosters || [],
        save: (ids) => this.save({ gm_alpha_boosters: ids }, "alpha"),
      },
    };
  },
  data() {
    return {
      id: this.$route.params.id,
      changePicture: false,
      active: 0,
      // a save or command is queued or running: command buttons and card
      // inputs are off, so nothing runs twice or saves over a command's reply
      busy: false,
      saveError: null, // { id, kind, text, at }: why the last save was refused
      // per tab: keys inputs that would keep showing refused text
      refusals: { weapons: 0, details: 0 },
      rested: null, // the log entry of the last rest's Alpha redraw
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
    RollResult,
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
    ...mapGetters(["getKey", "editStatus", "char"]),
    // the server's numbers for this sheet
    numbers() {
      return this.char.derived || {};
    },
  },
  methods: {
    ...mapActions([
      "fetchCharacter",
      "updateCharacter",
      "fetchAlphaCatalog",
      "gammaCommand",
    ]),
    originHint(first, second) {
      return first + " " + second;
    },
    showPicture() {
      this.changePicture = !this.changePicture;
    },
    // Rests (p.24): both restore all HP and reset death saves; Alpha cards
    // are refreshed. An extended rest also untaps readied Omega Tech.
    async rest(extended) {
      // the deck rebuild below discards these, and they can't be salvaged after
      const lost = (this.char.omega_tech || []).some(
        (c) => c.discharged && !c.salvaged
      );
      if (
        extended &&
        lost &&
        !confirm(
          "Take an extended rest? Discharged cards you haven't salvaged are discarded (p.69)."
        )
      )
        return;
      this.rested = null;
      const patch = {
        hp: this.numbers.max_hp || this.char.hp,
        temp: "",
        death_fails: 0,
        ...(extended
          ? {
              omega_tech: (this.char.omega_tech || []).map((c) => ({
                ...c,
                used: false,
              })),
            }
          : {}),
      };
      if (!(await this.save(patch, "rests"))) return;
      // discarded cards go back into your decks (p.69, p.67)
      if (extended && !(await this.run("omega-rebuilds", {}, "rests")).ok)
        return;
      const r = await this.run(
        "alpha-refreshes",
        { rebuild: extended },
        "rests"
      );
      if (r.ok) this.rested = r.log;
    },
    handleSubmit() {
      this.save();
    },
    errorAt(at) {
      return this.saveError && this.saveError.at === at ? this.saveError : null;
    },
    // Saves the editable fields plus any extra changes (rest, power picks).
    // A refusal shows where the player saved (`at`). True if it saved.
    save(patch = {}, at = "submit") {
      return this.enqueue(() => this.put(patch, at));
    },
    // One server command. What's typed on the sheet is saved first: the
    // command's reply replaces the character.
    run(command, body, at) {
      return this.enqueue(async () => {
        if (!(await this.put({}, at)))
          return { ok: false, problems: [this.saveError.text] };
        const r = await this.gammaCommand({ id: this.id, command, body });
        if (r.ok) this.mergeLog(r.log);
        else {
          const text = r.problems.join(" ") || "Couldn't reach the server.";
          this.refuse(at, text, r.problems.length);
        }
        return r;
      });
    },
    // `reloaded`: the sheet was refetched. Offline it isn't, so keep what
    // was typed
    refuse(at, text, reloaded) {
      // only the tab that saved: a hidden one remounts clipped
      if (reloaded && at in this.refusals) this.refusals[at]++;
      this.saveError = { id: Date.now(), kind: "save-error", text, at };
    },
    async put(patch, at) {
      this.saveError = null;
      const request = {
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
      };
      try {
        await this.updateCharacter(request);
        return true;
      } catch (e) {
        this.refuse(at, errorMessage(e), e.response);
        return false;
      }
    },
  },
  created() {
    // saves and commands go one at a time, so neither undoes the other
    this.enqueue = serialQueue((busy) => (this.busy = busy));
    const info = {
      key: this.getKey.key,
      id: this.id,
    };
    this.fetchCharacter(info);
    this.fetchAlphaCatalog(); // the Alpha deck editor
  },
};
</script>
