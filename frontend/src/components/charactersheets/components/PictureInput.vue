<template>
  <div class="picture-input">
    <div v-if="uploaded" class="picture-input__uploaded">
      <img :src="value" alt="" />
      <span>Uploaded picture</span>
      <v-btn small flat color="red" @click="$emit('input', '')">Remove</v-btn>
    </div>
    <v-text-field
      v-else
      :value="value"
      :label="label"
      hide-details
      @input="(v) => $emit('input', v)"
    ></v-text-field>
    <v-btn small color="light-blue darken-3" dark @click="$refs.file.click()">
      <v-icon left small>file_upload</v-icon>Upload
    </v-btn>
    <input ref="file" type="file" accept="image/*" hidden @change="upload" />
    <div v-if="error" class="caption red--text">{{ error }}</div>
  </div>
</template>

<script>
// The picture is stored in the database as a data: URL, shrunk first so
// a phone photo doesn't become megabytes of text.
// ponytail: 512px WebP in the DB row; move to file storage if lists get slow.
const MAX_SIDE = 512;

function shrink(file) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => {
      const scale = Math.min(1, MAX_SIDE / Math.max(img.width, img.height));
      const canvas = document.createElement("canvas");
      canvas.width = Math.round(img.width * scale);
      canvas.height = Math.round(img.height * scale);
      canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(img.src);
      resolve(canvas.toDataURL("image/webp", 0.85));
    };
    img.onerror = () =>
      reject(new Error("That file isn't an image we can read."));
    img.src = URL.createObjectURL(file);
  });
}

export default {
  props: {
    value: { type: String, default: "" },
    label: { type: String, default: "Picture URL" },
  },
  data() {
    return { error: "" };
  },
  computed: {
    uploaded() {
      return (this.value || "").startsWith("data:");
    },
  },
  methods: {
    async upload(e) {
      const file = e.target.files[0];
      e.target.value = ""; // allow picking the same file again
      if (!file) return;
      this.error = "";
      try {
        this.$emit("input", await shrink(file));
      } catch (err) {
        this.error = err.message;
      }
    },
  },
};
</script>

<style>
.picture-input {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
}
.picture-input .v-text-field {
  flex: 1 1 200px;
  margin: 0;
}
.picture-input .v-btn {
  margin: 0;
}
.picture-input__uploaded {
  flex: 1 1 200px;
  display: flex;
  align-items: center;
  gap: 10px;
}
.picture-input__uploaded img {
  width: 40px;
  height: 40px;
  object-fit: cover;
  border-radius: 4px;
}
</style>
