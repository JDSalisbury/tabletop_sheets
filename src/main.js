import Vue from "vue";
import "./plugins/vuetify";
import App from "./App.vue";
import router from "./router";
import store from "./store";
import "vuetify/dist/vuetify.min.css";
import "./assets/css/item-cards.css";
require("./assets/css/login.css");
require("./assets/css/play.css");
require("./assets/css/gamma-theme.css");

Vue.config.productionTip = false;

new Vue({
  router,
  store,
  render: (h) => h(App),
}).$mount("#app");
