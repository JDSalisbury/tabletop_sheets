<template>
  <div id="app" data-app="true" :class="`theme-${theme}`">
    <button
      type="button"
      class="theme-toggle"
      :title="
        theme === 'gamma'
          ? 'Switch to the clean look'
          : 'Switch to the Gamma Terra look'
      "
      @click="toggleTheme"
    >
      {{ theme === "gamma" ? "☢ Gamma" : "◻ Clean" }}
    </button>
    <div class="the-nav">
      <Navbar v-if="isLoggedIn" />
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
    return { theme: localStorage.getItem("gw-theme") || "gamma" };
  },
  computed: mapGetters(["isLoggedIn"]),
  watch: {
    // the page behind the app gets the theme's backdrop too
    theme: {
      immediate: true,
      handler(theme) {
        document.documentElement.classList.toggle(
          "theme-gamma-page",
          theme === "gamma"
        );
      },
    },
  },
  methods: {
    toggleTheme() {
      this.theme = this.theme === "gamma" ? "clean" : "gamma";
      localStorage.setItem("gw-theme", this.theme);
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
