import axios from "axios";

// One client for the API. Adds the login token unless a request passes
// `{ public: true }` (reference data is sent without it, as before).
// Reads localStorage, not the store, so there is no import cycle.
const api = axios.create({
  baseURL: process.env.VUE_APP_API || "http://localhost:8000",
});

api.interceptors.request.use((config) => {
  if (config.public) return config;
  const stored = localStorage.getItem("userKey");
  const key = stored && JSON.parse(stored).key;
  if (key) config.headers.authorization = "token " + key;
  return config;
});

export default api;
