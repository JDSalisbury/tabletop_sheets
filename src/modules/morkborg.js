import axios from "axios";

// MÖRK BORG: the book's reference data and the player's characters.
const API = "http://localhost:8000/api/mb";
const auth = (rootGetters) => ({
  headers: { authorization: "token " + rootGetters.getKey.key },
});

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
        axios.get(`${API}/${k}/`).then((r) => r.data)
      )
    );
    const ref = { classes, items, scrolls, tables };
    commit("setMbRef", ref);
    return ref;
  },
  async fetchMbCharacters({ commit, rootGetters }) {
    const r = await axios.get(`${API}/character/`, auth(rootGetters));
    commit("setMbCharacters", r.data);
  },
  async fetchMbCharacter({ commit, state, rootGetters }, id) {
    if (state.mbCharacter && state.mbCharacter.id !== Number(id))
      commit("setMbCharacter", null);
    const r = await axios.get(`${API}/character/${id}/`, auth(rootGetters));
    commit("setMbCharacter", r.data);
  },
  async createMbCharacter({ rootGetters }, data) {
    const r = await axios.post(`${API}/character/`, data, auth(rootGetters));
    return r.data;
  },
  // saves only the changed fields; the sheet updates right away and goes
  // back to the server's copy if the save fails
  async saveMbCharacter({ commit, dispatch, state, rootGetters }, patch) {
    const id = state.mbCharacter.id;
    commit("patchMbCharacter", patch);
    try {
      const r = await axios.patch(
        `${API}/character/${id}/`,
        patch,
        auth(rootGetters)
      );
      commit("patchMbCharacter", r.data);
      return true;
    } catch (e) {
      await dispatch("fetchMbCharacter", id).catch(() => {});
      return false;
    }
  },
  async deleteMbCharacter({ commit, rootGetters }, id) {
    await axios.delete(`${API}/character/${id}/`, auth(rootGetters));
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
