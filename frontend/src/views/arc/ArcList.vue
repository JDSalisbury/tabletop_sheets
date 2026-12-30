<template>
  <div class="arc-page">
    <div class="arc-list__head">
      <h1>ARC</h1>
      <v-btn class="arc-btn" to="/arc/characters/new">
        <v-icon left>add</v-icon>A hero rises
      </v-btn>
    </div>
    <p v-if="!loaded" class="caption">Loading…</p>
    <p v-else-if="error" class="form-error" role="alert">{{ error }}</p>
    <p v-else-if="!arcCharacters.length" class="arc-empty">
      No heroes yet. The Doomsday Clock is already ticking.
    </p>
    <div class="arc-cards">
      <router-link
        v-for="c in arcCharacters"
        :key="c.id"
        :to="`/arc/characters/${c.id}`"
        class="arc-card"
        :class="{ dead: c.dead }"
      >
        <img v-if="c.image" :src="c.image" alt="" />
        <div v-else class="arc-card__noimg"><span></span></div>
        <div class="arc-card__body">
          <h3>{{ c.name || "Nameless" }}</h3>
          <div class="caption">{{ c.pronouns }}</div>
          <div class="arc-card__stats">
            <span v-for="a in approaches" :key="a" :title="a">
              {{ a[0].toUpperCase() }}
              {{ signed((c.approaches || {})[a] || 0) }}
            </span>
          </div>
          <div class="arc-card__stats">
            <span>Blood {{ c.blood }}/{{ c.blood_max }}</span>
            <span>Guts {{ c.guts }}/{{ c.guts_max }}</span>
          </div>
        </div>
        <button
          type="button"
          class="arc-card__delete"
          title="Delete this hero"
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
import { signed } from "../../lib/format.js";
import { errorMessage } from "../../modules/user.js";

export default {
  name: "ArcList",
  data() {
    return { loaded: false, error: "" };
  },
  computed: {
    ...mapGetters(["arcCharacters", "arcRef"]),
    approaches() {
      return this.arcRef ? this.arcRef.rules.APPROACHES : [];
    },
  },
  async created() {
    // only names the card stats: don't hold the list on it, or fail with it
    this.fetchArcRef().catch(() => {});
    try {
      await this.fetchArcCharacters();
    } catch (e) {
      this.error = errorMessage(e);
    }
    this.loaded = true;
  },
  methods: {
    ...mapActions(["fetchArcRef", "fetchArcCharacters", "deleteArcCharacter"]),
    signed,
    remove(c) {
      if (confirm(`Delete ${c.name || "this hero"} forever?`))
        this.deleteArcCharacter(c.id);
    },
  },
};
</script>

<style>
.arc-list__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 20px;
}
.arc-list__head h1 {
  letter-spacing: 8px;
}
.arc-empty {
  font-size: 19px;
  font-style: italic;
}
.arc-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 16px;
}
.arc-card {
  position: relative;
  display: flex;
  gap: 14px;
  padding: 14px;
  background: var(--arc-box);
  border: 1px solid var(--arc-line);
  border-top: 3px solid var(--arc-gold);
  color: var(--arc-ink) !important;
  text-decoration: none;
  transition: border-color 0.15s;
}
.arc-card:hover {
  border-color: var(--arc-gold);
}
.arc-card.dead {
  opacity: 0.55;
  filter: grayscale(1);
}
.arc-card img,
.arc-card__noimg {
  flex: none;
  width: 84px;
  height: 84px;
  object-fit: cover;
  border-radius: 50%;
  border: 2px solid var(--arc-gold);
}
.arc-card__noimg {
  display: flex;
  align-items: center;
  justify-content: center;
}
.arc-card__noimg span {
  width: 46px;
  height: 46px;
  border-radius: 50%;
  background: var(--arc-pale);
}
.arc-card h3 {
  font-family: var(--arc-display);
  font-size: 26px;
  line-height: 1.1;
}
.arc-card__stats {
  display: flex;
  gap: 12px;
  margin-top: 4px;
  font-family: var(--arc-label);
  font-size: 12px;
  letter-spacing: 1px;
}
.arc-card__delete {
  position: absolute;
  top: 6px;
  right: 6px;
  opacity: 0.5;
}
.arc-card__delete .v-icon {
  color: var(--arc-ember) !important;
}
.arc-card__delete:hover {
  opacity: 1;
}
</style>
