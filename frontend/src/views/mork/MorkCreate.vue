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
        :class="{ picked: draft && cls.id === draft.mb_class }"
        :disabled="busy"
        @click="choose(cls.id)"
      >
        <span class="class-pick__num">{{ cls.number || "—" }}</span>
        <b>{{ cls.name }}</b>
        <span class="caption">
          HP Toughness+{{ cls.hp_die }} · {{ cls.omens_die }} Omens
        </span>
      </button>
      <button
        type="button"
        class="class-pick roll"
        :disabled="busy"
        @click="rollClass"
      >
        <v-icon>casino</v-icon><b>Roll d6</b>
      </button>
    </div>
    <RollResult :entry="noteAt('class')" />

    <template v-if="draft">
      <div class="draft">
        <div class="draft__main">
          <div class="draft__name">
            <v-text-field
              v-model="draft.name"
              label="Name (if you wish)"
              hide-details
              append-outer-icon="casino"
              @click:append-outer="rollName"
            ></v-text-field>
            <v-btn class="mb-btn--pink mb-btn" :disabled="busy" @click="reroll">
              <v-icon left>refresh</v-icon>Reroll everything
            </v-btn>
          </div>
          <RollResult :entry="noteAt('draft')" />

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
              <li v-for="(s, i) in draft.scrolls" :key="i">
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
          <RollResult :entry="noteAt('create')" />
          <v-btn
            class="mb-btn"
            large
            block
            :loading="saving"
            :disabled="busy"
            @click="create"
          >
            Into the dark
          </v-btn>
        </div>
      </div>
    </template>
  </div>
</template>

<script>
import { mapActions } from "vuex";
import PictureInput from "../../components/PictureInput";
import PortraitPrompt from "../../components/PortraitPrompt";
import RollResult from "../../components/RollResult";
import api from "../../lib/api.js";
import { signed } from "../../lib/format.js";
import { portraitPrompt } from "./portrait.js";

export default {
  name: "MorkCreate",
  components: { PictureInput, PortraitPrompt, RollResult },
  data() {
    return {
      ref: null,
      draft: null, // the server's roll, plus what the player typed
      abilities: [],
      busy: false, // one request at a time
      saving: false,
      note: null, // { at, id, kind, text }: a roll or a refusal, where you acted
    };
  },
  computed: {
    cls() {
      return (
        this.draft && this.ref.classes.find((c) => c.id === this.draft.mb_class)
      );
    },
    prompt() {
      return portraitPrompt(this.draft, this.cls && this.cls.name);
    },
  },
  async created() {
    try {
      const [ref, rules] = await Promise.all([
        this.fetchMbRef(),
        api.get("/api/mork-borg/rules/", { public: true }),
      ]);
      this.abilities = rules.data.ABILITIES;
      this.ref = ref;
    } catch (e) {
      this.tell("class", "Couldn't reach the server. Is the backend running?");
    }
  },
  methods: {
    ...mapActions(["fetchMbRef", "mbCommand", "createMbCharacter"]),
    signed,
    noteAt(at) {
      return this.note && this.note.at === at ? this.note : null;
    },
    tell(at, text, kind = "bad") {
      this.note = { at, id: Date.now(), kind, text };
    },
    // the server's roll, or null with the reason shown under `at`
    async roll(at, body) {
      this.busy = true;
      this.note = null;
      const r = await this.mbCommand({ command: "rolls", body });
      this.busy = false;
      if (r.ok) return r.result;
      this.tell(
        at,
        r.problems.join(" ") || "The roll didn't go through. Try again."
      );
      return null;
    },
    // a new draft keeps the name, description and picture already there
    take(draft) {
      const keep = this.draft || {};
      this.draft = {
        ...draft,
        name: keep.name || draft.name,
        description: keep.description || "",
        image: keep.image || "",
      };
    },
    async choose(id, at = "class") {
      const draft = await this.roll(at, { kind: "character", mb_class: id });
      if (draft) this.take(draft);
    },
    async rollClass() {
      const draft = await this.roll("class", { kind: "class" });
      if (!draft) return;
      this.take(draft);
      this.tell("class", `d6 ${this.cls.number}: ${this.cls.name}`, "");
    },
    reroll() {
      return this.choose(this.draft.mb_class, "draft");
    },
    async rollName(at = "draft") {
      // the icon passes its click event
      if (typeof at !== "string") at = "draft";
      if (this.busy) return false;
      const r = await this.roll(at, { kind: "name" });
      if (!r) return false;
      this.draft.name = r.name;
      this.tell(at, `Name d6 ${r.d6}, d8 ${r.d8}: ${r.name}`, "");
      return true;
    },
    async create() {
      // a blank name gets one from the book's table
      if (!this.draft.name.trim() && !(await this.rollName("create"))) return;
      this.busy = this.saving = true;
      try {
        const c = await this.createMbCharacter(this.draft);
        this.$router.push(`/mork-borg/characters/${c.id}`);
      } catch (e) {
        const data = e.response && e.response.data;
        this.tell(
          "create",
          data
            ? `Couldn't save: ${JSON.stringify(data).slice(0, 300)}`
            : "Couldn't reach the server. Is the backend running?"
        );
      } finally {
        this.busy = this.saving = false;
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
