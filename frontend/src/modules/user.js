import api from "../lib/api.js";
import router from "../router.js";

function readCookie(name) {
  var nameEQ = name + "=";
  var ca = document.cookie.split(";");
  for (var i = 0; i < ca.length; i++) {
    var c = ca[i];
    while (c.charAt(0) == " ") c = c.substring(1, c.length);
    if (c.indexOf(nameEQ) == 0) return c.substring(nameEQ.length, c.length);
  }
  return null;
}
// public: login and signup never carry a token
const config = {
  public: true,
  headers: {
    "X-CSRFToken": readCookie("csrftoken"),
    "Content-Type": "application/json",
  },
};

// Turns a DRF error body ({field: ["msg"]}) into one readable line.
export function errorMessage(error) {
  if (!error.response) return "Can't reach the server. Is the backend running?";
  const data = error.response.data;
  if (data && typeof data === "object") {
    return Object.entries(data)
      .map(([field, msgs]) =>
        field === "non_field_errors" || field === "detail"
          ? [].concat(msgs).join(" ")
          : `${field}: ${[].concat(msgs).join(" ")}`
      )
      .join(" ");
  }
  return "Something went wrong. Please try again.";
}

const state = {
  // ponytail: token in localStorage so a refresh keeps you logged in
  userKey: JSON.parse(localStorage.getItem("userKey")) || {},
  error: "",
};

const getters = {
  getKey: (state) => state.userKey,
  getError: (state) => state.error,
  isLoggedIn: (state) => !!state.userKey.key,
};

const actions = {
  async login({ commit }, data) {
    commit("API_DATA_FAILURE", "");
    try {
      const response = await api.post("/rest-auth/login/", data, config);
      commit("setUserKey", response.data);
      router.push("/home");
    } catch (error) {
      commit("API_DATA_FAILURE", errorMessage(error));
    }
  },
  async signup({ commit, dispatch }, data) {
    commit("API_DATA_FAILURE", "");
    try {
      await api.post("/api/user/create/", data, config);
    } catch (error) {
      commit("API_DATA_FAILURE", errorMessage(error));
      return;
    }
    await dispatch("login", { email: data.email, password: data.password });
  },
  async logout({ commit, state }) {
    const key = state.userKey.key;
    commit("setUserKey", {});
    router.push("/");
    // best effort: the local token is already gone either way
    await api
      .post("/rest-auth/logout/", null, {
        public: true, // the store is already cleared, so pass the old token
        headers: { authorization: "token " + key },
      })
      .catch(() => {});
  },
  clearError({ commit }) {
    commit("API_DATA_FAILURE", "");
  },
};

const mutations = {
  setUserKey: (state, key) => {
    state.userKey = key;
    localStorage.setItem("userKey", JSON.stringify(key));
  },
  API_DATA_FAILURE: (state, error) => (state.error = error),
};

export default {
  state,
  getters,
  actions,
  mutations,
};
