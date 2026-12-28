<template>
  <div class="login">
    <img alt="Vue logo" src="../assets/bugo.png" />
    <v-form ref="form" @submit.prevent="handleSubmit">
      <v-container>
        <v-layout justify-center row wrap>
          <v-flex xs6 sm4>
            <v-text-field v-model="user.name" label="Name"></v-text-field>
          </v-flex>
          <v-flex xs6 sm4>
            <v-text-field
              type="email"
              v-model="user.email"
              :rules="[rules.required, rules.email]"
              label="E-mail"
              required
            ></v-text-field>
          </v-flex>
        </v-layout>
        <v-layout justify-center row wrap>
          <v-flex xs6 sm4>
            <v-text-field
              v-model="user.password"
              :type="show ? 'text' : 'password'"
              :append-icon="show ? 'visibility' : 'visibility_off'"
              @click:append="show = !show"
              :rules="[rules.required, rules.min]"
              label="Password"
              counter
              required
            ></v-text-field>
          </v-flex>
          <v-flex xs6 sm4>
            <v-text-field
              v-model="confirm"
              :type="show ? 'text' : 'password'"
              :rules="[rules.required, rules.match]"
              label="Confirm password"
              required
            ></v-text-field>
          </v-flex>
        </v-layout>
        <v-layout justify-center>
          <v-flex xs12 sm8>
            <v-alert :value="!!getError" type="error" color="red">{{
              getError
            }}</v-alert>
          </v-flex>
        </v-layout>
        <v-btn type="submit" :loading="loading">sign up</v-btn>
        <p class="mt-3">
          Already have an account? <router-link to="/">Log in</router-link>
        </p>
      </v-container>
    </v-form>
  </div>
</template>

<script>
import { mapActions, mapGetters } from "vuex";

export default {
  name: "signup",
  data() {
    return {
      show: false,
      loading: false,
      confirm: "",
      user: { name: "", email: "", password: "" },
      rules: {
        required: (v) => !!v || "Required.",
        email: (v) => /.+@.+/.test(v) || "E-mail must be valid",
        // backend enforces min_length 5
        min: (v) => v.length >= 5 || "Min 5 characters",
        match: (v) => v === this.user.password || "Passwords don't match",
      },
    };
  },
  computed: mapGetters(["getError"]),
  created() {
    this.clearError();
  },
  methods: {
    ...mapActions(["signup", "clearError"]),
    async handleSubmit() {
      if (!this.$refs.form.validate()) return;
      this.loading = true;
      await this.signup(this.user);
      this.loading = false;
    },
  },
};
</script>
