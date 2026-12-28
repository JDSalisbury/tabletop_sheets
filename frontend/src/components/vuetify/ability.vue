<template>
  <v-text-field
    :label="label"
    readonly
    persistent-hint
    type="number"
    :value="vModel"
    :hint="abilityMod(Number(vModel)).toString()"
  ></v-text-field>
</template>

<script>
import { abilityMod } from "../../config/config.js";
export default {
  props: ["label", "vModel"],
  methods: {
    abilityMod,
  },
};
</script>
