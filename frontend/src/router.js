import Vue from "vue";
import Router from "vue-router";
import Login from "./views/Login.vue";
import Home from "./views/Home.vue";
import Signup from "./views/Signup.vue";

Vue.use(Router);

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
      path: "/characters",
      name: "characters",
      component: () => import("./views/Characters.vue"),
    },
    {
      path: "/signup",
      name: "signup",
      component: Signup,
    },
    {
      path: "/create",
      name: "cgwc",
      component: () => import("./views/CreateGWC.vue"),
    },
    {
      // under /characters so the nav's Gamma World tab stays lit
      path: "/characters/:id",
      name: "play",
      component: () => import("./views/Play.vue"),
    },
    { path: "/play/:id", redirect: "/characters/:id" },
    // MÖRK BORG
    { path: "/mork-borg", redirect: "/mork-borg/characters" },
    {
      path: "/mork-borg/characters",
      name: "mork",
      component: () => import("./views/mork/MorkList.vue"),
    },
    {
      path: "/mork-borg/new",
      name: "mork-new",
      component: () => import("./views/mork/MorkCreate.vue"),
    },
    {
      path: "/mork-borg/characters/:id",
      name: "mork-sheet",
      component: () => import("./views/mork/MorkSheet.vue"),
    },
    // ARC
    { path: "/arc", redirect: "/arc/heroes" },
    {
      path: "/arc/heroes",
      name: "arc",
      component: () => import("./views/arc/ArcList.vue"),
    },
    {
      path: "/arc/new",
      name: "arc-new",
      component: () => import("./views/arc/ArcCreate.vue"),
    },
    {
      path: "/arc/heroes/:id",
      name: "arc-sheet",
      component: () => import("./views/arc/ArcSheet.vue"),
    },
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
