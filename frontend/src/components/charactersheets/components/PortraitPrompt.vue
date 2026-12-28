<template>
  <div class="portrait-prompt">
    <div class="portrait-prompt__head">
      <h4>Profile picture prompt</h4>
      <v-btn small flat color="light-blue darken-3" @click="copyPrompt">
        <v-icon left small>{{ copied ? "check" : "content_copy" }}</v-icon
        >{{ copied ? "Copied" : "Copy" }}
      </v-btn>
    </div>
    <p class="caption">
      Paste this into an image AI (or ask an LLM to draw it), then upload it as
      the picture. It updates as the character changes.
    </p>
    <div class="portrait-prompt__text">{{ prompt }}</div>
  </div>
</template>

<script>
// A copyable image-AI prompt for the character's picture.
export default {
  props: { prompt: { type: String, required: true } },
  data() {
    return { copied: false };
  },
  methods: {
    async copyPrompt() {
      await navigator.clipboard.writeText(this.prompt);
      this.copied = true;
      setTimeout(() => (this.copied = false), 2000);
    },
  },
};
</script>

<style>
.portrait-prompt {
  margin: 16px 0;
  text-align: left;
}
.portrait-prompt__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.portrait-prompt__head .v-btn {
  margin: 0;
}
.portrait-prompt__text {
  white-space: pre-wrap;
  user-select: all;
  padding: 12px 14px;
  border-radius: 4px;
  background: rgba(0, 0, 0, 0.06);
  font-size: 13px;
  line-height: 1.6;
}
</style>
