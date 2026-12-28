<template>
  <div class="mork-page">
    <h1>Create a wretch</h1>
    <p class="caption">
      You are what you own. Pick a class, roll one, or go without; everything
      else is rolled the way the book says (p.18-28).
    </p>

    <div v-if="ref" class="class-picker">
      <button
        v-for="cls in ref.classes"
        :key="cls.id"
        type="button"
        class="class-pick"
        :class="{ picked: cls.id === clsId }"
        @click="choose(cls.id)"
      >
        <span class="class-pick__num">{{ cls.number || "—" }}</span>
        <b>{{ cls.name }}</b>
        <span class="caption">
          HP Toughness+{{ cls.hp_die }} · {{ cls.omens_die }} Omens
        </span>
      </button>
      <button type="button" class="class-pick roll" @click="rollClass">
        <v-icon>casino</v-icon><b>Roll d6</b>
      </button>
    </div>

    <template v-if="draft">
      <div class="draft">
        <div class="draft__main">
          <div class="draft__name">
            <v-text-field
              v-model="draft.name"
              label="Name (if you wish)"
              hide-details
              append-outer-icon="casino"
              @click:append-outer="draft.name = randomName()"
            ></v-text-field>
            <v-btn class="mb-btn--pink mb-btn" @click="reroll">
              <v-icon left>refresh</v-icon>Reroll everything
            </v-btn>
          </div>

          <div class="draft__abilities">
            <div v-for="a in abilities" :key="a" class="ability-box">
              <span class="ability-box__val">{{ signed(draft[a]) }}</span>
              <span class="ability-box__name">{{ a }}</span>
            </div>
          </div>

          <div class="draft__stats">
            <span
              ><b>{{ draft.max_hp }}</b> HP</span
            >
            <span
              ><b>{{ draft.omens }}</b> Omens ({{ cls.omens_die }})</span
            >
            <span
              ><b>{{ draft.silver }}</b> silver</span
            >
          </div>

          <p class="mb-rules" v-if="cls.rules">{{ cls.rules }}</p>

          <section>
            <h4>Weapon &amp; armor</h4>
            <ul>
              <li v-for="w in draft.weapons" :key="w.name">
                {{ w.name }} ({{ w.damage }})
              </li>
              <li>
                {{ draft.armor.name }}
                <span v-if="draft.armor.tier"
                  >(tier {{ draft.armor.tier }})</span
                >
              </li>
              <li v-if="draft.shield">Shield</li>
            </ul>
          </section>
          <section>
            <h4>Equipment</h4>
            <ul>
              <li v-for="(e, i) in draft.equipment" :key="i">{{ e.name }}</li>
            </ul>
          </section>
          <section v-if="draft.scrolls.length">
            <h4>Scrolls</h4>
            <ul>
              <li v-for="s in draft.scrolls" :key="s.name">
                <b>{{ s.name }}</b> ({{ s.kind }}): {{ s.effect }}
              </li>
            </ul>
          </section>
          <section v-if="draft.features.length">
            <h4>{{ cls.name }}</h4>
            <ul>
              <li v-for="f in draft.features" :key="f.name">
                <b>{{ f.name }}</b
                >: {{ f.text }}
              </li>
            </ul>
          </section>
          <section>
            <h4>Who you are (p.39-43)</h4>
            <ul>
              <li>
                <b>Terrible traits:</b> {{ draft.traits.terrible.join(", ") }}
              </li>
              <li><b>Broken body:</b> {{ draft.traits.body }}</li>
              <li><b>Bad habit:</b> {{ draft.traits.habit }}</li>
              <li><b>Troubling tale:</b> {{ draft.traits.tale }}</li>
            </ul>
          </section>
        </div>

        <div class="draft__side">
          <v-textarea
            v-model="draft.description"
            label="Description"
            rows="2"
            auto-grow
          ></v-textarea>
          <h4>Picture</h4>
          <PictureInput v-model="draft.image" label="Picture URL (optional)" />
          <PortraitPrompt :prompt="prompt" />
          <v-alert :value="!!error" type="error" color="red">{{
            error
          }}</v-alert>
          <v-btn class="mb-btn" large block :loading="saving" @click="create">
            Into the dark
          </v-btn>
        </div>
      </div>
    </template>
  </div>
</template>

<script>
import { mapActions } from "vuex";
import {
  ABILITIES,
  createCharacter,
  portraitPrompt,
  randomName,
  signed,
} from "../../config/morkborg.js";
import PictureInput from "../../components/charactersheets/components/PictureInput";
import PortraitPrompt from "../../components/charactersheets/components/PortraitPrompt";

export default {
  name: "MorkCreate",
  components: { PictureInput, PortraitPrompt },
  data() {
    return {
      ref: null,
      clsId: null,
      draft: null,
      saving: false,
      error: "",
      abilities: ABILITIES,
    };
  },
  computed: {
    cls() {
      return this.ref && this.ref.classes.find((c) => c.id === this.clsId);
    },
    prompt() {
      return portraitPrompt(this.draft, this.cls && this.cls.name);
    },
  },
  async created() {
    this.ref = await this.fetchMbRef();
  },
  methods: {
    ...mapActions(["fetchMbRef", "createMbCharacter"]),
    signed,
    randomName,
    choose(id) {
      this.clsId = id;
      this.reroll();
    },
    // optional classes are a d6 (p.46)
    rollClass() {
      const n = Math.floor(Math.random() * 6) + 1;
      this.choose(this.ref.classes.find((c) => c.number === n).id);
    },
    reroll() {
      const keep = this.draft || {};
      this.draft = {
        ...createCharacter(this.ref, this.cls),
        name: keep.name || randomName(),
        description: keep.description || "",
        image: keep.image || "",
      };
    },
    async create() {
      this.saving = true;
      this.error = "";
      try {
        const c = await this.createMbCharacter(this.draft);
        this.$router.push(`/mork-borg/characters/${c.id}`);
      } catch (e) {
        const data = e.response && e.response.data;
        this.error = data
          ? `Couldn't save: ${JSON.stringify(data).slice(0, 300)}`
          : "Couldn't reach the server. Is the backend running?";
      } finally {
        this.saving = false;
      }
    },
  },
};
</script>

<style>
.class-picker {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 10px;
  margin: 16px 0 24px;
}
.class-pick {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  padding: 10px 12px;
  background: var(--mb-box);
  border: 2px solid #333;
  color: var(--mb-bone);
  text-align: left;
  cursor: pointer;
}
.class-pick b {
  font-family: var(--mb-black);
  font-size: 22px;
  font-weight: 400;
  line-height: 1.1;
  color: var(--mb-yellow);
}
.class-pick__num {
  font-size: 12px;
  color: var(--mb-pink);
}
.class-pick.picked {
  border-color: var(--mb-yellow);
  background: var(--mb-box);
}
.class-pick.roll {
  justify-content: center;
  align-items: center;
  border-style: dashed;
  border-color: var(--mb-pink);
}
.class-pick.roll .v-icon {
  color: var(--mb-pink) !important;
}
.draft {
  display: grid;
  grid-template-columns: minmax(0, 3fr) minmax(0, 2fr);
  gap: 24px;
}
@media (max-width: 860px) {
  .draft {
    grid-template-columns: 1fr;
  }
}
.draft section {
  margin-top: 16px;
}
.draft ul {
  margin-left: 18px;
  line-height: 1.6;
}
.draft__name {
  display: flex;
  align-items: flex-end;
  gap: 12px;
  flex-wrap: wrap;
}
.draft__name .v-text-field {
  flex: 1 1 240px;
}
.draft__name .v-btn {
  margin: 0;
}
.draft__abilities {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 10px;
  margin: 18px 0 12px;
}
.ability-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 8px 4px;
  border: 2px solid var(--mb-yellow);
  background: var(--mb-box);
}
.ability-box__val {
  font-family: var(--mb-black);
  font-size: 40px;
  line-height: 1;
  color: var(--mb-yellow);
}
.ability-box__name {
  font-size: 12px;
  text-transform: uppercase;
  letter-spacing: 2px;
}
.draft__stats {
  display: flex;
  gap: 18px;
  flex-wrap: wrap;
  font-size: 16px;
}
.draft__stats b {
  font-family: var(--mb-black);
  font-size: 30px;
  font-weight: 400;
  color: var(--mb-pink);
}
.mb-rules {
  margin-top: 10px;
  padding: 8px 10px;
  border-left: 3px solid var(--mb-pink);
  background: var(--mb-box);
  font-size: 13px;
}
.draft__side .portrait-prompt__text {
  background: var(--mb-box);
}
.draft__side h4 {
  margin: 8px 0;
}
</style>
