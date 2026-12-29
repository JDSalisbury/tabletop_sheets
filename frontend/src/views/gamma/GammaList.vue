<template>
  <div class="character">
    <img alt="Vue logo" src="../../assets/blueFamiliar.png" />
    <p>Characters</p>
    <div class="list">
      <div class="col-two">
        <ul id="example-1">
          <li v-for="char in allCharacters" :key="char.id">
            <v-card class="char-card">
              <h3>{{ char.name }}</h3>
              <v-avatar>
                <img v-if="char.image !== null" :src="char.image" alt="pic" />
                <img v-else src="../../assets/d20.png" alt="altpic" />
              </v-avatar>
              <div class="char-origins">
                {{ char.origin1_first }} {{ char.origin2_second }}
              </div>
              <router-link v-bind:to="'/gamma-world/characters/' + char.id">
                <v-btn
                  small
                  outline
                  color="green"
                  :title="`Play ${char.name}`"
                  :aria-label="`Play ${char.name}`"
                >
                  <v-icon>play_arrow</v-icon>
                </v-btn>
              </router-link>
              <v-btn
                small
                outline
                color="red"
                :title="`Delete ${char.name}`"
                :aria-label="`Delete ${char.name}`"
                @click="deleteChar(char.id, char.name)"
              >
                <v-icon>delete_forever</v-icon>
              </v-btn>
            </v-card>
          </li>
        </ul>
      </div>
    </div>
  </div>
</template>

<script>
import { mapGetters, mapActions } from "vuex";

export default {
  name: "GammaCharList",
  computed: {
    ...mapGetters(["getKey"]),
    ...mapGetters(["allCharacters"]),
  },
  methods: {
    ...mapActions(["fetchCharacters", "deleteCharacter"]),
    deleteChar(id, name) {
      let info = {
        id: id,
        key: this.getKey.key,
      };
      const confirmDelete = confirm(
        "Are you sure you want to delete " + name + "?"
      );
      if (confirmDelete === true) {
        this.deleteCharacter(info);
      }
    },
  },
  created() {
    this.fetchCharacters(this.getKey.key);
  },
};
</script>

<style scoped lang="scss">
h3 {
  margin: 0 0 8px;
}
/* cards wrap and size to fit any origin pair */
ul {
  list-style-type: none;
  padding: 0 16px;
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 16px;
}
li {
  flex: 0 1 260px;
  min-width: 220px;
}
.char-card {
  height: 100%;
  padding: 16px 18px 14px;
}
.char-origins {
  margin: 10px 0 12px;
  line-height: 1.35;
  overflow-wrap: anywhere;
}
a {
  color: #42b983;
}
.cgwc {
  display: grid;
  grid-template-columns: 1fr 1fr 1fr;
}
li a {
  text-decoration: none;
}
.col-two {
  grid-column: 2/3;
}

.col-three {
  grid-column: 3/3;
}

.btn {
  grid-column: 2/3;
}
</style>
