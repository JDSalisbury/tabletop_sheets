import api from "./api.js";

// every message in a DRF error body: {problems}, {field: [..]}, {detail}
const messages = (d) =>
  typeof d === "string" ? [d] : Object.values(d || {}).flatMap(messages);

// One game's store module: the book's reference data (`ref`: key -> API
// kind) and the player's characters. `name` is the Pascal-case prefix
// ("Arc" -> fetchArcRef); `logKey` is the localStorage key prefix of the
// per-character roll log, cleared on delete.
export default function gameStore({ path, name, ref, logKey }) {
  const API = `/api/${path}`;
  const low = name[0].toLowerCase() + name.slice(1);
  const R = `${low}Ref`;
  const C = `${low}Characters`;
  const One = `${low}Character`;

  const state = { [R]: null, [C]: [], [One]: null };

  const getters = {
    [R]: (s) => s[R],
    [C]: (s) => s[C],
    [One]: (s) => s[One],
  };

  const actions = {
    // loaded once; it's the same for everyone
    async [`fetch${name}Ref`]({ commit, state }) {
      if (state[R]) return state[R];
      const keys = Object.keys(ref);
      const lists = await Promise.all(
        keys.map((k) =>
          api.get(`${API}/${ref[k]}/`, { public: true }).then((r) => r.data)
        )
      );
      const data = Object.fromEntries(keys.map((k, i) => [k, lists[i]]));
      commit(`set${name}Ref`, data);
      return data;
    },
    async [`fetch${name}Characters`]({ commit }) {
      const r = await api.get(`${API}/characters/`);
      commit(`set${name}Characters`, r.data);
    },
    async [`fetch${name}Character`]({ commit, state }, id) {
      if (state[One] && state[One].id !== Number(id))
        commit(`set${name}Character`, null);
      const r = await api.get(`${API}/characters/${id}/`);
      commit(`set${name}Character`, r.data);
    },
    async [`create${name}Character`](_, data) {
      const r = await api.post(`${API}/characters/`, data);
      return r.data;
    },
    // saves only the changed fields; the sheet updates right away and goes
    // back to the server's copy if the save fails, then rejects with the error
    async [`save${name}Character`]({ commit, dispatch, state }, patch) {
      const id = state[One].id;
      commit(`patch${name}Character`, patch);
      try {
        const r = await api.patch(`${API}/characters/${id}/`, patch);
        commit(`patch${name}Character`, r.data);
      } catch (e) {
        await dispatch(`fetch${name}Character`, id).catch(() => {});
        throw e;
      }
    },
    // one server command (the server rolls, applies and logs it). With an id
    // the returned character replaces the stored one; without (rolls/,
    // drafts/) nothing is stored and the reply's own fields come back. Success
    // is { ok: true, ... }. A failure is { ok: false, problems }, after a
    // refetch like a failed save; problems is the server's reason on a 4xx,
    // else empty.
    async [`${low}Command`](
      { commit, dispatch, state },
      { id, command, body }
    ) {
      // it goes into the URL raw: slash-separated slugs only
      if (!/^[a-z0-9_-]+(\/[a-z0-9_-]+)*$/.test(command))
        return { ok: false, problems: ["Unknown command"] };
      // is that character still the one on screen?
      const shown = () => state[One] && state[One].id === Number(id);
      const at = id === undefined ? "" : `${id}/`;
      try {
        const r = await api.post(`${API}/characters/${at}${command}/`, body);
        if (id === undefined) return { ok: true, ...r.data };
        const { result, dice, character, log } = r.data;
        if (shown()) commit(`set${name}Character`, character);
        return { ok: true, result, dice, log };
      } catch (e) {
        if (shown())
          await dispatch(`fetch${name}Character`, id).catch(() => {});
        const { status, data } = e.response || {};
        // not an HTML or plain-text error page
        const refused =
          status >= 400 && status < 500 && typeof data === "object";
        return { ok: false, problems: refused ? messages(data) : [] };
      }
    },
    async [`delete${name}Character`]({ commit }, id) {
      await api.delete(`${API}/characters/${id}/`);
      commit(`remove${name}Character`, id);
      localStorage.removeItem(`${logKey}-${id}`);
    },
  };

  const mutations = {
    [`set${name}Ref`]: (s, v) => (s[R] = v),
    [`set${name}Characters`]: (s, list) => (s[C] = list),
    [`set${name}Character`]: (s, c) => (s[One] = c),
    [`patch${name}Character`]: (s, patch) => (s[One] = { ...s[One], ...patch }),
    [`remove${name}Character`]: (s, id) =>
      (s[C] = s[C].filter((c) => c.id !== id)),
  };

  return { state, getters, actions, mutations };
}
