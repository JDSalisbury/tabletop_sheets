<template>
  <v-parallax height="100" dark :src="require('../../assets/vector.jpg')">
    <div id="nav">
      <v-toolbar color="white" dense>
        <!-- the whole tab is the link, so the active tab follows the route -->
        <v-tabs show-arrows grow>
          <v-tab to="/home">Home</v-tab>
          <!-- each game's own pages -->
          <v-tab
            v-for="tab in tabs"
            :key="tab.to"
            :to="tab.to"
            :exact="tab.exactNow"
          >
            {{ tab.label }}
          </v-tab>
          <v-tab to="/about">About</v-tab>
          <v-tab @click="logout">Logout</v-tab>
        </v-tabs>
      </v-toolbar>
    </div>
  </v-parallax>
</template>

<script>
import { mapActions } from "vuex";
import { GAMES, tabExact } from "@/lib/games.js";

export default {
  // which game's tabs to show; App works it out from the route
  props: { game: { type: String, default: "" } },
  computed: {
    tabs() {
      const entry = GAMES.find((g) => g.id === this.game);
      if (!entry) return [];
      const path = this.$route.path;
      return entry.tabs.map((t) => ({
        ...t,
        exactNow: tabExact(entry, t, path),
      }));
    },
  },
  methods: mapActions(["logout"]),
};
</script>
