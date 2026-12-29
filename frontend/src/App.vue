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
      themes: {
        gamma: localStorage.getItem("gw-theme") || "gamma",
        mork: localStorage.getItem("mb-theme") || "mork",
        arc: localStorage.getItem("arc-theme") || "arc",
      },
    };
  },
  computed: {
    ...mapGetters(["isLoggedIn"]),
    // the game this page belongs to; shared pages (Home, About) keep the
    // last game you were in, so the nav and look don't drop out of it
    game() {
      const p = this.$route.path;
      if (p.startsWith("/mork-borg")) return "mork";
      if (p.startsWith("/arc")) return "arc";
      if (["/characters", "/create"].some((g) => p.startsWith(g)))
        return "gamma";
      return this.lastGame;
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
        html.toggle("theme-gamma-page", theme === "gamma");
        html.toggle("theme-mork-page", theme === "mork");
        html.toggle("theme-arc-page", theme === "arc");
      },
    },
  },
  methods: {
    toggleTheme() {
      const game = this.game || "gamma";
      this.themes[game] = this.nextTheme;
      const key = { mork: "mb-theme", arc: "arc-theme" }[game] || "gw-theme";
      localStorage.setItem(key, this.theme);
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

  // margin-top: 3%;
}
// ponytail: no <v-app>, so Vuetify's theme colors aren't injected; only error is needed so far
.error--text {
  color: #ff5252 !important;
  caret-color: #ff5252 !important;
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
// @media (prefers-color-scheme: dark) {
//   body {
//     background-color: black;
//     color: #ccc;
//   }
// }
</style>
