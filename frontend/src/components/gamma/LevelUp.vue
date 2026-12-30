<template>
  <div class="level-up">
    <div class="level-row">
      <div class="level-badge">
        <span class="caption">LVL</span>
        <span class="headline">{{ char.lvl }}</span>
      </div>
      <div class="xp">
        <slot />
        <template v-if="next">
          <v-progress-linear
            :value="progress"
            color="light-blue lighten-3"
            background-color="blue-grey darken-1"
            height="6"
          ></v-progress-linear>
          <div class="caption">
            {{
              xpToGo > 0
                ? `${xpToGo} XP to level ${next.level}`
                : `Ready for level ${next.level}!`
            }}
          </div>
        </template>
        <div v-else-if="current" class="caption">Max level</div>
      </div>
    </div>
    <v-btn
      v-if="next"
      block
      color="light-blue darken-3"
      :dark="xpToGo <= 0"
      :disabled="xpToGo > 0"
      @click="open"
    >
      <v-icon left>arrow_upward</v-icon>Level up
    </v-btn>

    <v-dialog v-if="next" v-model="dialog" max-width="600" scrollable>
      <v-card class="level-dialog">
        <v-card-title class="light-blue darken-3 white--text headline">
          Level {{ next.level }}: {{ next.benefit }}
        </v-card-title>
        <v-card-text>
          <p class="rest-note">
            You must take an extended rest before advancing.
          </p>
          <ul>
            <li>
              <b>+5 maximum hit points</b> (now
              {{ (char.derived || {}).max_hp }}). The extended rest restores you
              to full.
            </li>
            <li>
              <b>+1 level bonus</b> to AC, Fortitude, Reflex, Will, initiative,
              attacks and skill checks
            </li>
            <li v-if="next.alpha > current.alpha">
              <b>{{ next.alpha }} Alpha Mutations</b> readied, each usable once
              per encounter
            </li>
            <li v-if="gained">
              <b>{{ gained.name }}</b> from your other origin:
              <PowerCard :char="char" :text="gained.text" compact />
            </li>
          </ul>

          <div v-if="pick" class="mt-3">
            <h3>Choose your {{ pick.name.toLowerCase() }}</h3>
            <p class="caption">
              {{
                pick.second === next.level
                  ? `You skipped this at level ${pick.first}; you get the other one now too.`
                  : `You get the other one at level ${pick.second}.`
              }}
            </p>
            <v-radio-group v-model="choice" class="mt-0">
              <v-radio
                v-for="option in pick.options"
                :key="option"
                :value="option"
                color="light-blue darken-3"
              >
                <PowerCard
                  slot="label"
                  :char="char"
                  :text="char[option]"
                  compact
                />
              </v-radio>
            </v-radio-group>
          </div>

          <div v-if="next.level === 10" class="mt-3">
            <h3>Choose your Uber feature</h3>
            <v-radio-group v-model="uber" class="mt-0">
              <v-radio
                v-for="option in uberFeatures"
                :key="option"
                :value="option"
                color="light-blue darken-3"
              >
                <div slot="label" class="power">{{ option }}</div>
              </v-radio>
            </v-radio-group>
          </div>
        </v-card-text>
        <v-card-actions>
          <v-spacer></v-spacer>
          <v-btn flat @click="dialog = false">Cancel</v-btn>
          <v-btn
            color="light-blue darken-3"
            :dark="ready && !busy()"
            :disabled="!ready || busy()"
            @click="confirm"
          >
            Become level {{ next.level }}
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>
  </div>
</template>

<script>
import { mapActions, mapGetters } from "vuex";
import { UBER_FEATURES } from "../../config/config.js";

import PowerCard from "./PowerCard";

export default {
  props: ["char"],
  components: { PowerCard },
  inject: ["run", "busy"],
  data() {
    return {
      dialog: false,
      choice: null,
      uber: null,
      uberFeatures: UBER_FEATURES,
    };
  },
  computed: {
    ...mapGetters(["gammaRules"]),
    current() {
      return this.row(Number(this.char.lvl));
    },
    next() {
      return this.current && this.row(Number(this.char.lvl) + 1);
    },
    // the power pick this level involves (p.32)
    involved() {
      const level = this.next && this.next.level;
      return this.gammaRules.POWER_PICKS.find(
        (p) => p.first === level || p.second === level
      );
    },
    // every choice this level asks for has been made
    ready() {
      return (
        (!this.pick || !!this.choice) && (this.next.level !== 10 || !!this.uber)
      );
    },
    xp() {
      return Number(this.char.xp) || 0;
    },
    xpToGo() {
      return this.next.xp - this.xp;
    },
    progress() {
      const span = this.next.xp - this.current.xp;
      return Math.max(
        0,
        Math.min(100, ((this.xp - this.current.xp) / span) * 100)
      );
    },
    // a choice to make now: the first pick at 2/3/5, or a skipped one at 6/7/9
    pick() {
      const pick = this.involved;
      return pick && !this.char[pick.fields[0]] ? pick : null;
    },
    // the second-origin option that arrives automatically at 6, 7 and 9
    gained() {
      const pick = this.involved;
      const first = pick && this.char[pick.fields[0]];
      if (!first || pick.second !== this.next.level) return null;
      const text = pick.options
        .map((o) => this.char[o])
        .find((t) => t !== first);
      return { name: pick.name, text };
    },
  },
  created() {
    this.fetchGammaRules();
  },
  methods: {
    ...mapActions(["fetchGammaRules"]),
    row(level) {
      const rows = (this.gammaRules || {}).ADVANCEMENT || [];
      return rows.find((r) => r.level === level);
    },
    open() {
      this.choice = null;
      this.uber = null;
      this.dialog = true;
    },
    confirm() {
      this.dialog = false;
      // `rested`: the dialog says the extended rest comes first
      this.run(
        "level-ups",
        {
          rested: true,
          ...(this.pick ? { pick: this.pick.name, choice: this.choice } : {}),
          ...(this.next.level === 10 ? { uber: this.uber } : {}),
        },
        "level"
      );
    },
  },
};
</script>

<style>
.rest-note {
  color: var(--gw-muted, #757575);
}
.level-up {
  padding: 8px 12px 12px;
  color: white;
}
.level-row {
  display: flex;
  align-items: center;
}
.level-badge {
  display: flex;
  flex-direction: column;
  align-items: center;
  min-width: 56px;
  margin-right: 12px;
}
.level-up .xp {
  flex: 1;
  text-align: left;
}
.level-dialog .v-card__text {
  text-align: left;
}
.level-dialog ul {
  padding-left: 20px;
}
.level-dialog li {
  margin-bottom: 6px;
}
.power {
  white-space: pre-wrap;
  color: var(--gw-ink, rgba(0, 0, 0, 0.87));
}
</style>
