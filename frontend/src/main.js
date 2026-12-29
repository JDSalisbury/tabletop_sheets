import Vue from "vue";
import axios from "axios";
import api from "./lib/api";
import "./plugins/vuetify";
import App from "./App.vue";
import router from "./router";
import store from "./store";
import "vuetify/dist/vuetify.min.css";
import "./assets/css/item-cards.css";
require("./assets/css/login.css");
require("./assets/css/play.css");
require("./assets/css/gamma-theme.css");
require("./assets/css/mork-theme.css");
require("./assets/css/arc-theme.css");

Vue.config.productionTip = false;

// A token the server no longer accepts (logged out elsewhere, expired):
// drop it and go back to the login page instead of failing on every page.
const on401 = [
  (response) => response,
  (error) => {
    if (
      error.response &&
      error.response.status === 401 &&
      store.getters.isLoggedIn
    ) {
      store.commit("setUserKey", {});
      const say = () =>
        store.commit(
          "API_DATA_FAILURE",
          "Your session ended. Please log in again."
        );
      // the login page clears old errors when it opens, so say it after
      if (router.currentRoute.name === "login") say();
      else
        router
          .push("/")
          .catch(() => {})
          .then(say);
    }
    return Promise.reject(error);
  },
];
// Gamma still uses global axios until RF-012
axios.interceptors.response.use(...on401);
api.interceptors.response.use(...on401);

new Vue({
  router,
  store,
  render: (h) => h(App),
}).$mount("#app");
