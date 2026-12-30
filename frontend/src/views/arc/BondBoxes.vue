<template>
  <!-- three boxes of four quadrants: a quadrant is a minor level, a full
       box a major level (p.60) -->
  <span
    class="bond-boxes"
    :title="`${value} minor, ${major} major`"
    :role="readonly ? 'img' : null"
    :aria-label="readonly ? `${value} minor, ${major} major` : null"
  >
    <span
      v-for="box in 3"
      :key="box"
      class="bond-box"
      :class="{ full: value >= box * 4, locked: box > maxBox }"
    >
      <component
        :is="readonly ? 'span' : 'button'"
        v-for="q in 4"
        :key="q"
        :type="readonly ? null : 'button'"
        class="bond-q"
        :class="{ on: value >= (box - 1) * 4 + q }"
        :disabled="!readonly && box > maxBox"
        @click="!readonly && set((box - 1) * 4 + q)"
      />
    </span>
  </span>
</template>

<script>
export default {
  name: "BondBoxes",
  props: {
    value: { type: Number, default: 0 },
    // the 3rd box only fills through a likely-fatal sacrifice (p.61)
    maxBox: { type: Number, default: 3 },
    // display only: a saved bond's level changes by command
    readonly: Boolean,
  },
  computed: {
    major() {
      // full boxes, four quadrants each
      return Math.floor(this.value / 4);
    },
  },
  methods: {
    // clicking the last lit quadrant clears it
    set(n) {
      this.$emit("input", n === this.value ? n - 1 : n);
    },
  },
};
</script>

<style>
.bond-boxes {
  display: inline-flex;
  gap: 4px;
  vertical-align: middle;
}
.bond-box {
  display: grid;
  grid-template-columns: 1fr 1fr;
  width: 30px;
  height: 30px;
  border: 2px solid var(--arc-line);
}
.bond-box.full {
  border-color: var(--arc-gold);
}
.bond-box.locked {
  opacity: 0.4;
}
.bond-q {
  border: 0.5px solid var(--arc-line);
  background: transparent;
  cursor: pointer;
}
.bond-q.on {
  background: var(--arc-pale);
}
span.bond-q {
  cursor: default;
}
.bond-q:disabled {
  cursor: not-allowed;
}
</style>
