import Vue from "vue";
import Vuex from "vuex";
import Character from "./modules/character";
import User from "./modules/user";
import MorkBorg from "./modules/morkborg";
import Arc from "./modules/arc";

Vue.use(Vuex);

export default new Vuex.Store({
  modules: {
    Character,
    User,
    MorkBorg,
    Arc,
  },
});
