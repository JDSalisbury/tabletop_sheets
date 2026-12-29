import Vue from "vue";
import Router from "vue-router";
import Login from "./views/Login.vue";
import Home from "./views/Home.vue";
import Signup from "./views/Signup.vue";

import { ROUTES, REDIRECTS } from "./lib/games.js";

Vue.use(Router);

const PAGES = {
  characters: () => import("./views/gamma/GammaList.vue"),
  cgwc: () => import("./views/gamma/GammaCreate.vue"),
  play: () => import("./views/gamma/GammaSheet.vue"),
  mork: () => import("./views/mork/MorkList.vue"),
  "mork-new": () => import("./views/mork/MorkCreate.vue"),
  "mork-sheet": () => import("./views/mork/MorkSheet.vue"),
  arc: () => import("./views/arc/ArcList.vue"),
  "arc-new": () => import("./views/arc/ArcCreate.vue"),
  "arc-sheet": () => import("./views/arc/ArcSheet.vue"),
};

const router = new Router({
  mode: "history",
  base: process.env.BASE_URL,
  routes: [
    {
      path: "/",
      name: "login",
      component: Login,
    },
    {
      path: "/home",
      name: "home",
      component: Home,
    },
    {
      path: "/signup",
      name: "signup",
      component: Signup,
    },
    // every game: /<slug>/characters, .../new, .../:id (see lib/games.js)
    ...ROUTES.map((r) => ({ ...r, component: PAGES[r.name] })),
    ...REDIRECTS.map((r) => ({ path: r.from, redirect: r.to })),
    {
      path: "/about",
      name: "about",
      meta: {
        requiresAuth: true,
      },
      // route level code-splitting
      // this generates a separate chunk (about.[hash].js) for this route
      // which is lazy-loaded when the route is visited.
      component: () =>
        import(/* webpackChunkName: "about" */ "./views/About.vue"),
    },
  ],
});

const PUBLIC = ["login", "signup"];

// Without a token you only get the login/signup pages; with one, skip them.
router.beforeEach((to, from, next) => {
  const loggedIn = !!(JSON.parse(localStorage.getItem("userKey")) || {}).key;
  if (!loggedIn && !PUBLIC.includes(to.name)) return next("/");
  if (loggedIn && PUBLIC.includes(to.name)) return next("/home");
  next();
});

export default router;
