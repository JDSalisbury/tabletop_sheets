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
          <template v-else-if="game === 'arc'">
            <v-tab to="/arc/heroes">ARC</v-tab>
            <v-tab to="/arc/new">Create</v-tab>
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
  // which game's tabs to show; App works it out from the route
  props: { game: { type: String, default: "" } },
  methods: mapActions(["logout"]),
};
</script>
