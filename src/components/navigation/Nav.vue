<template>
  <v-parallax height="100" dark :src="require('../../assets/vector.jpg')">
    <div id="nav">
      <v-toolbar color="white" dense>
        <!-- the whole tab is the link, so the active tab follows the route -->
        <v-tabs show-arrows grow>
          <v-tab to="/home">Home</v-tab>
          <v-tab to="/characters">Characters</v-tab>
          <v-tab to="/create">Create</v-tab>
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
  methods: mapActions(["logout"]),
};
</script>
