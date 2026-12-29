import api from "../lib/api.js";

// the gamma calls (not weapons) always asked for JSON
const ACCEPT = { headers: { Accept: "application/json" } };

const state = {
  character: [],
  characters: [],
  updateSuccess: {
    status: false,
  },
  gearAc: 0,
  catalog: [], // rulebook gear catalog (/api/catalog/)
  omegaCatalog: [], // Omega Tech card checklist (/api/omegacard/)
  alphaCatalog: [], // Alpha Mutation card checklist (/api/alphacard/)
};

const getters = {
  allCharacters: (state) => state.characters,
  char: (state) => state.character,
  editStatus: (state) => state.updateSuccess,
  gearAc: (state) => state.gearAc,
  catalog: (state) => state.catalog,
  omegaCatalog: (state) => state.omegaCatalog,
  alphaCatalog: (state) => state.alphaCatalog,
};

const actions = {
  async fetchAlphaCatalog({ commit, state }) {
    if (state.alphaCatalog.length) return state.alphaCatalog;
    const response = await api.get("/api/alphacard/", { public: true });
    commit("setAlphaCatalog", response.data);
    return response.data;
  },
  async fetchOmegaCatalog({ commit, state }) {
    if (state.omegaCatalog.length) return state.omegaCatalog;
    const response = await api.get("/api/omegacard/", { public: true });
    commit("setOmegaCatalog", response.data);
    return response.data;
  },
  // loaded once; the catalog is the same for everyone
  async fetchCatalog({ commit, state }) {
    if (state.catalog.length) return state.catalog;
    const response = await api.get("/api/catalog/", { public: true });
    commit("setCatalog", response.data);
    return response.data;
  },

  async fetchCharacters({ commit }) {
    await api.get("/api/gammacharactersheet/", ACCEPT).then((response) => {
      commit("setCharacters", response.data);
    });
  },

  async fetchCharacter({ commit }, info) {
    await api
      .get(`/api/gammacharactersheet/${info.id}/`, ACCEPT)
      .then((response) => {
        commit("setCharacter", response.data);
        let totalAc = 0;
        response.data.gear.forEach((gear) => {
          gear.equipped && (totalAc += gear.ac_bonus);
        });
        commit("setGearAC", totalAc);
      });
  },

  async deleteCharacter({ commit }, info) {
    await api.delete(`/api/gammacharactersheet/${info.id}/`, ACCEPT);
    commit("removeCharacter", info.id);
  },

  async updateCharacter({ commit }, info) {
    commit("updateSuccess", { status: false, id: false });

    let callBack;
    await api
      .put(`/api/gammacharactersheet/${info.id}/`, info.data, ACCEPT)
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
      });
    return callBack;
  },

  async addInventory({ commit }, info) {
    let callBack;
    await api
      .post(`/api/inventoryitem/`, info.data, ACCEPT)
      .then((response) => {
        callBack = response;
        commit("addToInventory", response.data);
      });
    return callBack;
  },

  async deleteInventory({ commit }, info) {
    await api.delete(`/api/inventoryitem/${info.id}/`, ACCEPT);
    commit("removeFromInventory", info.id);
  },

  async updateInventory({ commit }, info) {
    commit("updateSuccess", { status: false, id: 0 });

    let callBack;
    await api
      .put(`/api/inventoryitem/${info.id}/`, info.data, ACCEPT)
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
      });
    return callBack;
  },

  async addGear({ commit }, info) {
    let callBack;
    await api.post(`/api/gear/`, info.data, ACCEPT).then((response) => {
      callBack = response;
      commit("addToGear", response.data);
    });
    return callBack;
  },

  async deleteGear({ commit }, info) {
    await api.delete(`/api/gear/${info.id}/`, ACCEPT);
    commit("removeFromGear", info.id);
  },

  async addWeapon({ commit }, info) {
    const response = await api.post("/api/weapon/", info.data);
    commit("addToWeapons", response.data);
    return response;
  },

  async updateWeapon({ commit }, info) {
    const response = await api.put(`/api/weapon/${info.id}/`, info.data);
    commit("editWeapon", response.data);
    return response;
  },

  async deleteWeapon({ commit }, info) {
    await api.delete(`/api/weapon/${info.id}/`);
    commit("removeFromWeapons", info.id);
  },

  async updateGear({ commit }, info) {
    commit("updateSuccess", { status: false, id: 0 });

    let callBack;
    await api
      .put(`/api/gear/${info.id}/`, info.data, ACCEPT)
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
      });
    return callBack;
  },
};

const mutations = {
  setCatalog: (state, items) => (state.catalog = items),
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
