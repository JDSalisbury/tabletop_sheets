<template>
  <v-card-title>
    <v-card color="light-blue darken-3" class="white--text pa-2">
      <h4>OverCharge</h4>
      <span v-if="char.overcharge_bonus1">
        {{ capString(char.overcharge_bonus1) }} +2
      </span>
      <div class="caption">
        Alpha powers matching your primary origin's source (p.34)
      </div>
    </v-card>
  </v-card-title>
</template>

<script>
import { capString } from "../../../config/config.js";
export default {
  props: ["char"],
  methods: { capString },
};
</script>
