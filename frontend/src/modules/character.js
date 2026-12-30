import api from "../lib/api.js";
import gameStore from "../lib/gameStore.js";

// the gamma calls (not weapons) always asked for JSON
const ACCEPT = { headers: { Accept: "application/json" } };

const API = "/api/gamma-world";

// the shared command action (same contract as ARC and Mork Borg), run against
// this module's own `character`
const { gammaCommand } = gameStore({
  path: "gamma-world",
  name: "Gamma",
  ref: {},
}).actions;

// a 404 means the item is already gone on the server: take it off the list,
// then reject so the tab can say why
const dropIfGone = (commit, mutation, id) => (e) => {
  if (e.response && e.response.status === 404) commit(mutation, id);
  throw e;
};

const state = {
  character: [],
  characters: [],
  updateSuccess: {
    status: false,
  },
  gearAc: 0,
  catalog: [], // rulebook gear catalog (catalog/)
  gammaRules: null, // character tables (rules/)
  omegaCatalog: [], // Omega Tech card checklist (omega-cards/)
  alphaCatalog: [], // Alpha Mutation card checklist (alpha-cards/)
};

const getters = {
  allCharacters: (state) => state.characters,
  char: (state) => state.character,
  editStatus: (state) => state.updateSuccess,
  gearAc: (state) => state.gearAc,
  catalog: (state) => state.catalog,
  gammaRules: (state) => state.gammaRules,
  omegaCatalog: (state) => state.omegaCatalog,
  alphaCatalog: (state) => state.alphaCatalog,
};

const actions = {
  async fetchAlphaCatalog({ commit, state }) {
    if (state.alphaCatalog.length) return state.alphaCatalog;
    const response = await api.get(`${API}/alpha-cards/`, { public: true });
    commit("setAlphaCatalog", response.data);
    return response.data;
  },
  async fetchOmegaCatalog({ commit, state }) {
    if (state.omegaCatalog.length) return state.omegaCatalog;
    const response = await api.get(`${API}/omega-cards/`, { public: true });
    commit("setOmegaCatalog", response.data);
    return response.data;
  },
  async fetchGammaRules({ commit, state }) {
    if (state.gammaRules) return state.gammaRules;
    const response = await api.get(`${API}/rules/`, { public: true });
    commit("setGammaRules", response.data);
    return response.data;
  },
  // one server command: the server rolls, applies and logs it
  gammaCommand({ commit, dispatch, state }, payload) {
    return gammaCommand(
      {
        state: {
          get gammaCharacter() {
            return state.character;
          },
        },
        commit: (_, character) => commit("editCharacter", character),
        dispatch: (_, id) => dispatch("fetchCharacter", { id, reload: true }),
      },
      payload
    );
  },
  // loaded once; the catalog is the same for everyone
  async fetchCatalog({ commit, state }) {
    if (state.catalog.length) return state.catalog;
    const response = await api.get(`${API}/catalog/`, { public: true });
    commit("setCatalog", response.data);
    return response.data;
  },

  async fetchCharacters({ commit }) {
    await api.get(`${API}/characters/`, ACCEPT).then((response) => {
      commit("setCharacters", response.data);
    });
  },

  async fetchCharacter({ commit, state }, info) {
    await api.get(`${API}/characters/${info.id}/`, ACCEPT).then((response) => {
      // a late reload must not replace a sheet opened in the meantime
      if (info.reload && state.character.id !== Number(info.id)) return;
      commit("setCharacter", response.data);
      let totalAc = 0;
      response.data.gear.forEach((gear) => {
        gear.equipped && (totalAc += gear.ac_bonus);
      });
      commit("setGearAC", totalAc);
    });
  },

  async deleteCharacter({ commit }, info) {
    await api.delete(`${API}/characters/${info.id}/`, ACCEPT);
    commit("removeCharacter", info.id);
  },

  // a refused save reloads the saved character, then rejects so the sheet can
  // show why
  async updateCharacter({ commit, dispatch, state }, info) {
    commit("updateSuccess", { status: false, id: false });

    let callBack;
    await api
      .put(`${API}/characters/${info.id}/`, info.data, ACCEPT)
      .then((response) => {
        callBack = response;
        commit("editCharacter", response.data);
        const status = {
          id: response.data.id,
          status: true,
        };
        commit("updateSuccess", status);
        setTimeout(function () {
          commit("updateSuccess", { status: false, id: false });
        }, 2000);
      })
      .catch(async (e) => {
        if (state.character.id === Number(info.id))
          await dispatch("fetchCharacter", { ...info, reload: true }).catch(
            () => {}
          );
        throw e;
      });
    return callBack;
  },

  async addInventory({ commit }, info) {
    let callBack;
    await api
      .post(`${API}/inventory-items/`, info.data, ACCEPT)
      .then((response) => {
        callBack = response;
        commit("addToInventory", response.data);
      });
    return callBack;
  },

  async deleteInventory({ commit }, info) {
    await api
      .delete(`${API}/inventory-items/${info.id}/`, ACCEPT)
      .catch(dropIfGone(commit, "removeFromInventory", info.id));
    commit("removeFromInventory", info.id);
  },

  async updateInventory({ commit }, info) {
    commit("updateSuccess", { status: false, id: 0 });

    let callBack;
    await api
      .put(`${API}/inventory-items/${info.id}/`, info.data, ACCEPT)
      .then((response) => {
        callBack = response;
        commit("editInventoryItem", response.data);
        const status = {
          id: response.data.id,
          status: true,
        };
        commit("updateSuccess", status);
        setTimeout(function () {
          commit("updateSuccess", { status: false, id: 0 });
        }, 2000);
      })
      .catch(dropIfGone(commit, "removeFromInventory", info.id));
    return callBack;
  },

  async addGear({ commit }, info) {
    let callBack;
    await api.post(`${API}/gear/`, info.data, ACCEPT).then((response) => {
      callBack = response;
      commit("addToGear", response.data);
    });
    return callBack;
  },

  async deleteGear({ commit }, info) {
    await api
      .delete(`${API}/gear/${info.id}/`, ACCEPT)
      .catch(dropIfGone(commit, "removeFromGear", info.id));
    commit("removeFromGear", info.id);
  },

  async addWeapon({ commit }, info) {
    const response = await api.post(`${API}/weapons/`, info.data);
    commit("addToWeapons", response.data);
    return response;
  },

  async updateWeapon({ commit }, info) {
    const response = await api
      .put(`${API}/weapons/${info.id}/`, info.data)
      .catch(dropIfGone(commit, "removeFromWeapons", info.id));
    commit("editWeapon", response.data);
    return response;
  },

  async deleteWeapon({ commit }, info) {
    await api
      .delete(`${API}/weapons/${info.id}/`)
      .catch(dropIfGone(commit, "removeFromWeapons", info.id));
    commit("removeFromWeapons", info.id);
  },

  async updateGear({ commit }, info) {
    commit("updateSuccess", { status: false, id: 0 });

    let callBack;
    await api
      .put(`${API}/gear/${info.id}/`, info.data, ACCEPT)
      .then((response) => {
        callBack = response;
        commit("editGearItem", response.data);
        const status = {
          id: response.data.id,
          status: true,
        };
        commit("updateSuccess", status);
        setTimeout(function () {
          commit("updateSuccess", { status: false, id: 0 });
        }, 2000);
      })
      .catch(dropIfGone(commit, "removeFromGear", info.id));
    return callBack;
  },
};

const mutations = {
  setCatalog: (state, items) => (state.catalog = items),
  setGammaRules: (state, rules) => (state.gammaRules = rules),
  setOmegaCatalog: (state, cards) => (state.omegaCatalog = cards),
  setAlphaCatalog: (state, cards) => (state.alphaCatalog = cards),
  setCharacter: (state, character) => (state.character = character),
  setCharacters: (state, characters) => (state.characters = characters),
  setGearAC: (state, ac) => (state.gearAc = ac),
  removeCharacter: (state, id) =>
    (state.characters = state.characters.filter(
      (characters) => characters.id !== id
    )),
  editCharacter: (state, character) => (state.character = character),
  addToInventory: (state, item) => state.character.inventory_items.push(item),
  removeFromInventory: (state, id) =>
    (state.character.inventory_items = state.character.inventory_items.filter(
      (items) => items.id !== id
    )),
  editInventoryItem: (state, item) =>
    (state.character.inventory_items = state.character.inventory_items.map(
      (i) => (i.id === item.id ? item : i)
    )),
  addToGear: (state, item) => state.character.gear.push(item),
  removeFromGear: (state, id) =>
    (state.character.gear = state.character.gear.filter(
      (items) => items.id !== id
    )),
  editGearItem: (state, item) =>
    (state.character.gear = state.character.gear.map((i) =>
      i.id === item.id ? item : i
    )),
  addToWeapons: (state, item) => state.character.weapons.push(item),
  removeFromWeapons: (state, id) =>
    (state.character.weapons = state.character.weapons.filter(
      (w) => w.id !== id
    )),
  editWeapon: (state, item) =>
    (state.character.weapons = state.character.weapons.map((w) =>
      w.id === item.id ? item : w
    )),
  updateSuccess: (state, data) => (state.updateSuccess = data),
};

export default {
  state,
  getters,
  actions,
  mutations,
};
