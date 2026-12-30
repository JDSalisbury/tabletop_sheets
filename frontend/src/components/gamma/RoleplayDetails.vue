<template>
  <div class="roleplay">
    <section>
      <div class="roleplay__head">
        <h4>Personality</h4>
        <v-btn
          small
          flat
          color="light-blue darken-3"
          :disabled="busy()"
          @click="randomize"
        >
          <v-icon left small>casino</v-icon>Suggest
        </v-btn>
      </div>
      <p class="caption">
        Answer two or three to find your character's touchstones (p.65).
      </p>
      <div v-for="q in personality" :key="q.key" class="question">
        <div class="question__text">{{ q.question }}</div>
        <div class="answers">
          <button
            v-for="a in q.answers"
            :key="a"
            type="button"
            class="answer"
            :class="{ picked: (details.personality || {})[q.key] === a }"
            @click="pick(q.key, a)"
          >
            {{ a }}
          </button>
        </div>
      </div>
    </section>

    <section>
      <h4>Mannerism</h4>
      <v-text-field
        :value="details.mannerism"
        :placeholder="mannerismIdeas"
        hide-details
        @change="(v) => set('mannerism', v)"
      ></v-text-field>
    </section>

    <section>
      <h4>Appearance</h4>
      <p class="caption">
        Your origins suggest your look{{ origins ? ` (${origins})` : "" }}; you
        pick sex, age, scars and the rest (p.66).
      </p>
      <v-textarea
        :value="details.appearance"
        rows="2"
        auto-grow
        hide-details
        placeholder="Big, hairy, slightly green, antennae on the forehead…"
        @change="(v) => set('appearance', v)"
      ></v-textarea>
    </section>

    <section>
      <h4>Background</h4>
      <div v-for="q in background" :key="q.key" class="question">
        <div class="question__text">{{ q.question }}</div>
        <v-textarea
          :value="(details.background || {})[q.key]"
          rows="1"
          auto-grow
          hide-details
          @change="(v) => setBackground(q.key, v)"
        ></v-textarea>
      </div>
    </section>
  </div>
</template>

<script>
import {
  PERSONALITY,
  BACKGROUND,
  MANNERISM_IDEAS,
  randomPersonality,
} from "../../config/roleplay.js";

export default {
  // the sheet's command runner; the create page has no character to run it on
  inject: { run: { default: null }, busy: { default: () => () => false } },
  props: {
    value: { type: Object, default: () => ({}) },
    origins: { type: String, default: "" },
  },
  data() {
    return {
      personality: PERSONALITY,
      background: BACKGROUND,
      mannerismIdeas: MANNERISM_IDEAS,
    };
  },
  computed: {
    details() {
      return this.value || {};
    },
  },
  methods: {
    emit(next) {
      this.$emit("input", next);
    },
    set(key, v) {
      this.emit({ ...this.details, [key]: v });
    },
    // clicking the picked answer again clears it
    pick(key, answer) {
      const current = { ...(this.details.personality || {}) };
      if (current[key] === answer) delete current[key];
      else current[key] = answer;
      this.set("personality", current);
    },
    setBackground(key, v) {
      this.set("background", { ...(this.details.background || {}), [key]: v });
    },
    async randomize() {
      // ponytail: the create page still rolls here; the server has no
      // personality roll without a saved character
      if (!this.run) return this.set("personality", randomPersonality());
      const r = await this.run("personality-rolls", {}, "details");
      if (r.ok) this.set("personality", r.result.personality);
    },
  },
};
</script>

<style>
.roleplay {
  text-align: left;
}
.roleplay section {
  margin-bottom: 24px;
}
.roleplay .v-textarea,
.roleplay .v-text-field {
  margin-top: 0;
  padding-top: 4px;
}
.roleplay h4 {
  color: #0277bd;
  font-size: 12px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}
.roleplay__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.roleplay__head .v-btn {
  margin: 0;
}
.question {
  margin-bottom: 14px;
}
.question__text {
  font-size: 14px;
  font-weight: bold;
  margin-bottom: 4px;
}
.answers {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.answer {
  padding: 3px 12px;
  border-radius: 14px;
  border: 1px solid #b0bec5;
  background: white;
  font-size: 13px;
  cursor: pointer;
  color: #263238;
}
.answer.picked {
  background: #0277bd;
  border-color: #0277bd;
  color: white;
  font-weight: bold;
}
</style>
