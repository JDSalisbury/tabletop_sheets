import axios from "axios";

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
    const response = await axios.get("http://localhost:8000/api/alphacard/");
    commit("setAlphaCatalog", response.data);
    return response.data;
  },
  async fetchOmegaCatalog({ commit, state }) {
    if (state.omegaCatalog.length) return state.omegaCatalog;
    const response = await axios.get("http://localhost:8000/api/omegacard/");
    commit("setOmegaCatalog", response.data);
    return response.data;
  },
  // loaded once; the catalog is the same for everyone
  async fetchCatalog({ commit, state }) {
    if (state.catalog.length) return state.catalog;
    const response = await axios.get("http://localhost:8000/api/catalog/");
    commit("setCatalog", response.data);
    return response.data;
  },

  async fetchCharacters({ commit }, key) {
    let config = {
      headers: {
        Accept: "application/json",
        authorization: "token " + key,
      },
    };
    await axios
      .get("http://localhost:8000/api/gammacharactersheet/", config)
      .then((response) => {
        commit("setCharacters", response.data);
      });
  },

  async fetchCharacter({ commit }, info) {
    let config = {
      headers: {
        Accept: "application/json",
        authorization: "token " + info.key,
      },
    };

    await axios
      .get(`http://localhost:8000/api/gammacharactersheet/${info.id}/`, config)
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
    let config = {
      headers: {
        Accept: "application/json",
        authorization: "token " + info.key,
      },
    };
    await axios.delete(
      `http://localhost:8000/api/gammacharactersheet/${info.id}/`,
      config
    );
    commit("removeCharacter", info.id);
  },

  async updateCharacter({ commit }, info) {
    commit("updateSuccess", { status: false, id: false });

    let callBack;
    let config = {
      headers: {
        Accept: "application/json",
        authorization: "token " + info.key,
      },
    };
    await axios
      .put(
        `http://localhost:8000/api/gammacharactersheet/${info.id}/`,
        info.data,
        config
      )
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
    let config = {
      headers: {
        Accept: "application/json",
        authorization: "token " + info.key,
      },
    };
    await axios
      .post(`http://localhost:8000/api/inventoryitem/`, info.data, config)
      .then((response) => {
        callBack = response;
        commit("addToInventory", response.data);
      });
    return callBack;
  },

  async deleteInventory({ commit }, info) {
    let config = {
      headers: {
        Accept: "application/json",
        authorization: "token " + info.key,
      },
    };
    await axios.delete(
      `http://localhost:8000/api/inventoryitem/${info.id}/`,
      config
    );
    commit("removeFromInventory", info.id);
  },

  async updateInventory({ commit }, info) {
    commit("updateSuccess", { status: false, id: 0 });

    let callBack;
    let config = {
      headers: {
        Accept: "application/json",
        authorization: "token " + info.key,
      },
    };
    await axios
      .put(
        `http://localhost:8000/api/inventoryitem/${info.id}/`,
        info.data,
        config
      )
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
    let config = {
      headers: {
        Accept: "application/json",
        authorization: "token " + info.key,
      },
    };
    await axios
      .post(`http://localhost:8000/api/gear/`, info.data, config)
      .then((response) => {
        callBack = response;
        commit("addToGear", response.data);
      });
    return callBack;
  },

  async deleteGear({ commit }, info) {
    let config = {
      headers: {
        Accept: "application/json",
        authorization: "token " + info.key,
      },
    };
    await axios.delete(`http://localhost:8000/api/gear/${info.id}/`, config);
    commit("removeFromGear", info.id);
  },

  async addWeapon({ commit }, info) {
    const response = await axios.post(
      "http://localhost:8000/api/weapon/",
      info.data,
      { headers: { authorization: "token " + info.key } }
    );
    commit("addToWeapons", response.data);
    return response;
  },

  async updateWeapon({ commit }, info) {
    const response = await axios.put(
      `http://localhost:8000/api/weapon/${info.id}/`,
      info.data,
      { headers: { authorization: "token " + info.key } }
    );
    commit("editWeapon", response.data);
    return response;
  },

  async deleteWeapon({ commit }, info) {
    await axios.delete(`http://localhost:8000/api/weapon/${info.id}/`, {
      headers: { authorization: "token " + info.key },
    });
    commit("removeFromWeapons", info.id);
  },

  async updateGear({ commit }, info) {
    commit("updateSuccess", { status: false, id: 0 });

    let callBack;
    let config = {
      headers: {
        Accept: "application/json",
        authorization: "token " + info.key,
      },
    };
    await axios
      .put(`http://localhost:8000/api/gear/${info.id}/`, info.data, config)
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
