import api from "../lib/api.js";

// MÖRK BORG: the book's reference data and the player's characters.
const API = "/api/mb";

const state = {
  mbRef: null, // { classes, items, scrolls, tables }
  mbCharacters: [],
  mbCharacter: null,
};

const getters = {
  mbRef: (state) => state.mbRef,
  mbCharacters: (state) => state.mbCharacters,
  mbCharacter: (state) => state.mbCharacter,
};

const actions = {
  // loaded once; it's the same for everyone
  async fetchMbRef({ commit, state }) {
    if (state.mbRef) return state.mbRef;
    const [classes, items, scrolls, tables] = await Promise.all(
      ["class", "item", "scroll", "table"].map((k) =>
        api.get(`${API}/${k}/`, { public: true }).then((r) => r.data)
      )
    );
    const ref = { classes, items, scrolls, tables };
    commit("setMbRef", ref);
    return ref;
  },
  async fetchMbCharacters({ commit }) {
    const r = await api.get(`${API}/character/`);
    commit("setMbCharacters", r.data);
  },
  async fetchMbCharacter({ commit, state }, id) {
    if (state.mbCharacter && state.mbCharacter.id !== Number(id))
      commit("setMbCharacter", null);
    const r = await api.get(`${API}/character/${id}/`);
    commit("setMbCharacter", r.data);
  },
  async createMbCharacter(_, data) {
    const r = await api.post(`${API}/character/`, data);
    return r.data;
  },
  // saves only the changed fields; the sheet updates right away and goes
  // back to the server's copy if the save fails
  async saveMbCharacter({ commit, dispatch, state }, patch) {
    const id = state.mbCharacter.id;
    commit("patchMbCharacter", patch);
    try {
      const r = await api.patch(`${API}/character/${id}/`, patch);
      commit("patchMbCharacter", r.data);
      return true;
    } catch (e) {
      await dispatch("fetchMbCharacter", id).catch(() => {});
      return false;
    }
  },
  async deleteMbCharacter({ commit }, id) {
    await api.delete(`${API}/character/${id}/`);
    commit("removeMbCharacter", id);
    localStorage.removeItem(`mb-log-${id}`);
  },
};

const mutations = {
  setMbRef: (state, ref) => (state.mbRef = ref),
  setMbCharacters: (state, list) => (state.mbCharacters = list),
  setMbCharacter: (state, c) => (state.mbCharacter = c),
  patchMbCharacter: (state, patch) =>
    (state.mbCharacter = { ...state.mbCharacter, ...patch }),
  removeMbCharacter: (state, id) =>
    (state.mbCharacters = state.mbCharacters.filter((c) => c.id !== id)),
};

export default { state, getters, actions, mutations };
