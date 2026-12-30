<template>
  <v-card-actions class="pa-3">
    <div>
      <Ability label="STR" :vModel="char.strength" :mod="mods.strength" />
    </div>
    <div>
      <Ability
        label="CON"
        :vModel="char.constitution"
        :mod="mods.constitution"
      />
    </div>
    <div>
      <Ability label="DEX" :vModel="char.dexterity" :mod="mods.dexterity" />
    </div>
    <div>
      <Ability
        label="INT"
        :vModel="char.intelligence"
        :mod="mods.intelligence"
      />
    </div>
    <div>
      <Ability label="WIS" :vModel="char.wisdom" :mod="mods.wisdom" />
    </div>
    <div>
      <Ability label="CHA" :vModel="char.charisma" :mod="mods.charisma" />
    </div>
  </v-card-actions>
</template>

<script>
import Ability from "../vuetify/ability";

export default {
  props: ["char"],
  computed: {
    mods() {
      return (this.char.derived || {}).ability_mods || {};
    },
  },
  components: {
    Ability,
  },
};
</script>
