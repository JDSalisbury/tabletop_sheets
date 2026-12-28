import axios from "axios";

// ARC: the book's reference data and the player's characters.
const API = "http://localhost:8000/api/arc";
const auth = (rootGetters) => ({
  headers: { authorization: "token " + rootGetters.getKey.key },
});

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
        axios.get(`${API}/${k}/`).then((r) => r.data)
      )
    );
    const ref = { powers, items };
    commit("setArcRef", ref);
    return ref;
  },
  async fetchArcCharacters({ commit, rootGetters }) {
    const r = await axios.get(`${API}/character/`, auth(rootGetters));
    commit("setArcCharacters", r.data);
  },
  async fetchArcCharacter({ commit, state, rootGetters }, id) {
    if (state.arcCharacter && state.arcCharacter.id !== Number(id))
      commit("setArcCharacter", null);
    const r = await axios.get(`${API}/character/${id}/`, auth(rootGetters));
    commit("setArcCharacter", r.data);
  },
  async createArcCharacter({ rootGetters }, data) {
    const r = await axios.post(`${API}/character/`, data, auth(rootGetters));
    return r.data;
  },
  // saves only the changed fields; the sheet updates right away and goes
  // back to the server's copy if the save fails
  async saveArcCharacter({ commit, dispatch, state, rootGetters }, patch) {
    const id = state.arcCharacter.id;
    commit("patchArcCharacter", patch);
    try {
      const r = await axios.patch(
        `${API}/character/${id}/`,
        patch,
        auth(rootGetters)
      );
      commit("patchArcCharacter", r.data);
      return true;
    } catch (e) {
      await dispatch("fetchArcCharacter", id).catch(() => {});
      return false;
    }
  },
  async deleteArcCharacter({ commit, rootGetters }, id) {
    await axios.delete(`${API}/character/${id}/`, auth(rootGetters));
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
