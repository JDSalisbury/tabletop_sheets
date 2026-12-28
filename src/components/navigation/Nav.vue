<template>
  <v-parallax height="100" dark :src="require('../../assets/vector.jpg')">
    <div id="nav">
      <v-toolbar color="white" dense>
        <!-- the whole tab is the link, so the active tab follows the route -->
        <v-tabs show-arrows grow>
          <v-tab to="/home">Home</v-tab>
          <!-- each game's own pages -->
          <template v-if="game === 'mork'">
            <v-tab to="/mork-borg/characters">Mörk Borg</v-tab>
            <v-tab to="/mork-borg/new">Create</v-tab>
          </template>
          <template v-else-if="game === 'gamma'">
            <v-tab to="/characters">Gamma World</v-tab>
            <v-tab to="/create">Create</v-tab>
          </template>
          <v-tab to="/about">About</v-tab>
          <v-tab @click="logout">Logout</v-tab>
        </v-tabs>
      </v-toolbar>
    </div>
  </v-parallax>
</template>

<script>
import { mapActions } from "vuex";

export default {
  computed: {
    game() {
      const p = this.$route.path;
      if (p.startsWith("/mork-borg")) return "mork";
      if (["/characters", "/create", "/play"].some((g) => p.startsWith(g)))
        return "gamma";
      return "";
    },
  },
  methods: mapActions(["logout"]),
};
</script>
