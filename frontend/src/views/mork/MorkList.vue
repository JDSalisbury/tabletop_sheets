<template>
  <div class="mork-page">
    <div class="mork-list__head">
      <h1>Mörk Borg</h1>
      <v-btn class="mb-btn" to="/mork-borg/characters/new">
        <v-icon left>casino</v-icon>Create a wretch
      </v-btn>
    </div>
    <p v-if="!loaded" class="caption">Loading…</p>
    <p v-else-if="!mbCharacters.length" class="mork-empty">
      No one yet. The world ends soon; better hurry.
    </p>
    <div class="mork-cards">
      <router-link
        v-for="c in mbCharacters"
        :key="c.id"
        :to="`/mork-borg/characters/${c.id}`"
        class="mork-card"
        :class="{ dead: c.hp < 0 }"
      >
        <img v-if="c.image" :src="c.image" alt="" />
        <div v-else class="mork-card__noimg">✠</div>
        <div class="mork-card__body">
          <h3>{{ c.name || "Nameless" }}</h3>
          <div class="caption">{{ className(c) }}</div>
          <div class="mork-card__stats">
            <span>HP {{ c.hp }}/{{ c.max_hp }}</span>
            <span>Omens {{ c.omens }}</span>
            <span>{{ c.silver }}s</span>
          </div>
        </div>
        <button
          type="button"
          class="mork-card__delete"
          title="Delete this character"
          @click.prevent="remove(c)"
        >
          <v-icon>delete_forever</v-icon>
        </button>
      </router-link>
    </div>
  </div>
</template>

<script>
import { mapActions, mapGetters } from "vuex";

export default {
  name: "MorkList",
  data() {
    return { loaded: false };
  },
  computed: mapGetters(["mbCharacters", "mbRef"]),
  async created() {
    await Promise.all([this.fetchMbRef(), this.fetchMbCharacters()]);
    this.loaded = true;
  },
  methods: {
    ...mapActions(["fetchMbRef", "fetchMbCharacters", "deleteMbCharacter"]),
    className(c) {
      const cls =
        this.mbRef && this.mbRef.classes.find((k) => k.id === c.mb_class);
      return cls ? cls.name : "Classless";
    },
    remove(c) {
      if (confirm(`Delete ${c.name || "this character"} forever?`))
        this.deleteMbCharacter(c.id);
    },
  },
};
</script>

<style>
.mork-list__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 20px;
}
.mork-empty {
  font-size: 18px;
  color: var(--mb-pink);
}
.mork-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 16px;
}
.mork-card {
  position: relative;
  display: flex;
  gap: 14px;
  padding: 12px;
  background: var(--mb-box);
  border: 2px solid var(--mb-yellow);
  color: var(--mb-bone) !important;
  text-decoration: none;
  transition: transform 0.1s;
}
.mork-card:hover {
  transform: rotate(-0.6deg) scale(1.01);
}
.mork-card.dead {
  border-color: #444;
  filter: grayscale(1);
}
.mork-card img,
.mork-card__noimg {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 54px;
  color: var(--mb-pink);
  background: var(--mb-box);
}
.mork-card h3 {
  font-size: 28px;
  line-height: 1.1;
}
.mork-card__stats {
  display: flex;
  gap: 12px;
  margin-top: 6px;
  font-size: 13px;
}
.mork-card__delete {
  position: absolute;
  top: 6px;
  right: 6px;
  opacity: 0.6;
}
.mork-card__delete .v-icon {
  color: var(--mb-pink) !important;
}
.mork-card__delete:hover {
  opacity: 1;
}
</style>
