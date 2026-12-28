<template>
  <!-- keyed on the entry, so each new roll flashes -->
  <div v-if="entry" :key="entry.id" class="roll-result" :class="entry.kind">
    {{ entry.text }}
  </div>
</template>

<script>
// A roll's result shown where you rolled it, so it's seen without
// scrolling to the log. Each game colors it by kind.
export default {
  name: "RollResult",
  props: { entry: { type: Object, default: null } },
};
</script>

<style>
.roll-result {
  margin: 4px 0 8px;
  padding: 6px 10px;
  border-left: 4px solid #888;
  font-size: 13px;
  text-align: left;
  animation: roll-flash 1.2s ease-out;
}
@keyframes roll-flash {
  from {
    background: rgba(255, 213, 0, 0.35);
  }
}
</style>
