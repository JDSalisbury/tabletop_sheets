<template>
  <v-text-field
    :label="label"
    readonly
    persistent-hint
    type="number"
    :value="vModel"
    :hint="String(mod == null ? '' : mod)"
  ></v-text-field>
</template>

<script>
export default {
  props: ["label", "vModel", "mod"],
};
</script>
