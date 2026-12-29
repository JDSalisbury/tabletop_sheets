<template>
  <div id="app" data-app="true" :class="`theme-${theme}`">
    <button
      type="button"
      class="theme-toggle"
      :title="`Look: ${looks[theme]}. Click for ${looks[nextTheme]}.`"
      @click="toggleTheme"
    >
      {{ looks[theme] }}
    </button>
    <div class="the-nav">
      <Navbar v-if="isLoggedIn" :game="game" />
    </div>
    <router-view />
  </div>
</template>

<script>
import { mapGetters } from "vuex";
import Navbar from "@/components/navigation/Nav.vue";
import { GAMES, gameFor } from "@/lib/games.js";
export default {
  name: "App",
  components: { Navbar },
  data() {
    return {
      lastGame: localStorage.getItem("last-game") || "",
      looks: {
        gamma: "☢ Gamma",
        mork: "✠ Mörk",
        arc: "◷ ARC",
        clean: "◻ Clean",
      },
      themes: Object.fromEntries(
        GAMES.map((g) => [g.id, localStorage.getItem(g.lookKey) || g.look])
      ),
    };
  },
  computed: {
    ...mapGetters(["isLoggedIn"]),
    // the game this page belongs to; shared pages (Home, About) keep the
    // last game you were in, so the nav and look don't drop out of it
    game() {
      return gameFor(this.$route.path, this.lastGame);
    },
    // each game remembers its own look, defaulting to its own style
    theme() {
      return this.themes[this.game || "gamma"];
    },
    nextTheme() {
      const order = Object.keys(this.looks);
      return order[(order.indexOf(this.theme) + 1) % order.length];
    },
  },
  watch: {
    game: {
      immediate: true,
      handler(game) {
        if (!game) return;
        this.lastGame = game;
        localStorage.setItem("last-game", game);
      },
    },
    // the page behind the app gets the theme's backdrop too
    theme: {
      immediate: true,
      handler(theme) {
        const html = document.documentElement.classList;
        for (const { look } of GAMES)
          html.toggle(`theme-${look}-page`, theme === look);
      },
    },
  },
  methods: {
    toggleTheme() {
      const game = this.game || "gamma";
      this.themes[game] = this.nextTheme;
      // an unknown game saves under gamma's key, as before
      const byId = (id) => GAMES.find((g) => g.id === id);
      localStorage.setItem((byId(game) || byId("gamma")).lookKey, this.theme);
    },
  },
};
</script>

<style lang="scss">
* {
  margin: 0;
  padding: 0;
}

#app {
  font-family: "Avenir", Helvetica, Arial, sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  text-align: center;
  color: #2c3e50;
}
// ponytail: no <v-app>, so Vuetify's theme colors aren't injected; only error is needed so far
.error--text {
  color: #ff5252 !important;
  caret-color: #ff5252 !important;
}
// its own pale box, so it reads in every look
:root {
  --error-bg: #ffebee;
  --error-ink: #b71c1c;
}
.form-error {
  padding: 6px 10px;
  border-radius: 4px;
  background: var(--error-bg);
  color: var(--error-ink);
  text-align: left;
}
#nav {
  padding: 30px;
  a {
    font-weight: bold;
    color: #2c3e50;
    &.router-link-exact-active {
      color: #42b983;
    }
  }
}
</style>
