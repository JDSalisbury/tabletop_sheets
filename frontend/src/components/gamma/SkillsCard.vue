<template>
  <v-card-title class="skills-card">
    <v-card color="light-blue darken-3" class="white--text pa-2">
      <h4>Skills</h4>
      <p class="caption">d20 + level {{ char.lvl }} + ability + bonus</p>
      <div class="skill-grid">
        <div
          v-for="skill in skills"
          :key="skill.name"
          class="skill"
          :class="{ trained: skill.bonus }"
          :title="`Level ${char.lvl} + ${skill.ability} ${signed(
            skill.mod
          )} + bonus ${skill.bonus}`"
        >
          <span>
            {{ capString(skill.name) }}
            <span class="ability">{{ skill.ability.slice(0, 3) }}</span>
          </span>
          <span class="total">{{ signed(skill.total) }}</span>
        </div>
      </div>
    </v-card>
  </v-card-title>
</template>

<script>
import { capString, signed } from "../../lib/format.js";
export default {
  props: ["char"],
  computed: {
    skills() {
      return (this.char.derived || {}).skills || [];
    },
  },
  methods: {
    capString,
    signed,
  },
};
</script>

<style>
.skills-card > .v-card {
  width: 100%;
}
.skill-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  column-gap: 16px;
  text-align: left;
}
.skill {
  display: flex;
  justify-content: space-between;
  padding: 2px 0;
  font-size: 13px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.15);
  opacity: 0.8;
}
.skill.trained {
  font-weight: bold;
  opacity: 1;
}
.skill .ability {
  font-size: 10px;
  text-transform: uppercase;
  opacity: 0.7;
}
@media (max-width: 400px) {
  .skill-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
<style>
.skill .total {
  flex: none; /* a long name wraps, the number never clips */
  margin-left: 6px;
}
</style>
