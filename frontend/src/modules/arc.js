import api from "../lib/api.js";

// ARC: the book's reference data and the player's characters.
const API = "/api/arc";

const state = {
  arcRef: null, // { powers, items }
  arcCharacters: [],
  arcCharacter: null,
};

const getters = {
  arcRef: (state) => state.arcRef,
  arcCharacters: (state) => state.arcCharacters,
  arcCharacter: (state) => state.arcCharacter,
};

const actions = {
  // loaded once; it's the same for everyone
  async fetchArcRef({ commit, state }) {
    if (state.arcRef) return state.arcRef;
    const [powers, items] = await Promise.all(
      ["power", "item"].map((k) =>
        api.get(`${API}/${k}/`, { public: true }).then((r) => r.data)
      )
    );
    const ref = { powers, items };
    commit("setArcRef", ref);
    return ref;
  },
  async fetchArcCharacters({ commit }) {
    const r = await api.get(`${API}/character/`);
    commit("setArcCharacters", r.data);
  },
  async fetchArcCharacter({ commit, state }, id) {
    if (state.arcCharacter && state.arcCharacter.id !== Number(id))
      commit("setArcCharacter", null);
    const r = await api.get(`${API}/character/${id}/`);
    commit("setArcCharacter", r.data);
  },
  async createArcCharacter(_, data) {
    const r = await api.post(`${API}/character/`, data);
    return r.data;
  },
  // saves only the changed fields; the sheet updates right away and goes
  // back to the server's copy if the save fails
  async saveArcCharacter({ commit, dispatch, state }, patch) {
    const id = state.arcCharacter.id;
    commit("patchArcCharacter", patch);
    try {
      const r = await api.patch(`${API}/character/${id}/`, patch);
      commit("patchArcCharacter", r.data);
      return true;
    } catch (e) {
      await dispatch("fetchArcCharacter", id).catch(() => {});
      return false;
    }
  },
  async deleteArcCharacter({ commit }, id) {
    await api.delete(`${API}/character/${id}/`);
    commit("removeArcCharacter", id);
    localStorage.removeItem(`arc-log-${id}`);
  },
};

const mutations = {
  setArcRef: (state, ref) => (state.arcRef = ref),
  setArcCharacters: (state, list) => (state.arcCharacters = list),
  setArcCharacter: (state, c) => (state.arcCharacter = c),
  patchArcCharacter: (state, patch) =>
    (state.arcCharacter = { ...state.arcCharacter, ...patch }),
  removeArcCharacter: (state, id) =>
    (state.arcCharacters = state.arcCharacters.filter((c) => c.id !== id)),
};

export default { state, getters, actions, mutations };
