<template>
  <div class="mork-page">
    <p v-if="loadError" class="load-error">
      Couldn't load the sheet. Reload the page.
    </p>
    <p v-else-if="!c || !rules" class="caption">Loading…</p>
    <template v-else>
      <!-- Who -->
      <header class="sheet-head">
        <div class="sheet-head__pic">
          <img v-if="c.image" :src="c.image" alt="" />
          <div v-else class="mork-card__noimg">✠</div>
        </div>
        <div class="sheet-head__who">
          <input
            class="sheet-name"
            :value="c.name"
            placeholder="Nameless"
            @change="(e) => save({ name: e.target.value }, 'who')"
          />
          <div class="sheet-class">
            {{ cls ? cls.name : "Classless" }}
            <span v-if="c.hp < 0" class="dead-tag">DEAD</span>
            <span v-else-if="c.hp === 0" class="dead-tag">BROKEN</span>
          </div>
          <PictureInput
            :value="c.image || ''"
            label="Picture URL"
            @input="(image) => save({ image }, 'who')"
          />
          <RollResult :entry="latest.who" />
        </div>
      </header>

      <div class="sheet-grid">
        <!-- LEFT: abilities, HP, Omens, silver -->
        <div class="sheet-col">
          <section class="mb-panel">
            <div class="panel-head">
              <h3>Abilities</h3>
              <label class="dr-pick">
                Test DR
                <select v-model.number="dr">
                  <option v-for="[n, label] in rules.DRS" :key="n" :value="n">
                    {{ n }} · {{ label }}
                  </option>
                </select>
              </label>
            </div>
            <RollResult :entry="latest.abilities" />
            <div v-for="a in rules.ABILITIES" :key="a" class="ability-row">
              <input
                type="number"
                min="-3"
                max="6"
                class="ability-row__val"
                :value="c[a]"
                @change="
                  (e) =>
                    save({ [a]: clamp(e.target.value, -3, 6) }, 'abilities')
                "
              />
              <div class="ability-row__name">
                <b>{{ a }}</b>
                <span class="caption">{{ rules.ABILITY_USE[a] }}</span>
              </div>
              <button type="button" class="roll-btn" @click="doTest(a)">
                Test
              </button>
            </div>
          </section>

          <section class="mb-panel">
            <h3>Hit points</h3>
            <RollResult :entry="hpEntry" />
            <div class="hp-row">
              <input
                type="number"
                class="big-num"
                :value="c.hp"
                @change="(e) => setHp(e.target)"
              />
              <span class="big-sep">/</span>
              <input
                type="number"
                class="big-num big-num--max"
                min="1"
                :value="c.max_hp"
                @change="
                  (e) => save({ max_hp: clamp(e.target.value, 1, 999) }, 'hp')
                "
              />
            </div>
            <div class="row-btns">
              <input
                v-model.number="amount"
                type="number"
                min="0"
                class="small-num"
                placeholder="n"
              />
              <button type="button" class="roll-btn" @click="takeHit">
                Take a hit
              </button>
              <button
                type="button"
                class="roll-btn"
                :disabled="!amount"
                @click="loseHp"
              >
                Lose HP
              </button>
              <button
                type="button"
                class="roll-btn"
                :disabled="!amount"
                @click="heal"
              >
                Heal
              </button>
            </div>
            <p class="caption">
              "Take a hit" lets your armor ({{ armorDie || "none" }}){{
                c.shield ? " and shield (−1)" : ""
              }}
              soak it first.
            </p>
            <label class="check">
              <input
                type="checkbox"
                :checked="c.infected"
                @change="(e) => save({ infected: e.target.checked }, 'hp')"
              />
              Infected: rest heals nothing, lose d6 HP a day
            </label>
            <div class="row-btns">
              <button type="button" class="roll-btn" @click="doRest('breath')">
                Catch breath (d4)
              </button>
              <button type="button" class="roll-btn" @click="doRest('night')">
                Night's sleep (d6)
              </button>
            </div>
          </section>

          <section class="mb-panel">
            <div class="panel-head">
              <h3>
                Omens <span class="omens">{{ c.omens }}</span>
              </h3>
              <button
                type="button"
                class="roll-btn"
                :title="`After six hours' rest, roll ${omensDie} (p.38)`"
                @click="regainOmens"
              >
                Rest 6h: regain {{ omensDie }}
              </button>
            </div>
            <RollResult :entry="latest.omens" />
            <div class="omen-uses">
              <button
                v-for="u in rules.OMEN_USES"
                :key="u"
                type="button"
                class="omen-use"
                :disabled="c.omens < 1"
                @click="useOmen(u)"
              >
                {{ u }}
              </button>
            </div>
          </section>

          <section class="mb-panel silver">
            <h3>Silver</h3>
            <RollResult :entry="latest.silver" />
            <input
              type="number"
              class="big-num"
              :value="c.silver"
              @change="
                (e) =>
                  save({ silver: clamp(e.target.value, 0, 999999) }, 'silver')
              "
            />
          </section>

          <!-- Mörk Borg's leveling up (p.33) -->
          <section class="mb-panel">
            <h3>Getting better <span class="lvl-hint">(lvl up)</span></h3>
            <RollResult :entry="latest.better" />
            <p class="caption">
              When the GM says so: after a scenario, a mighty foe or bringing
              treasure home. Rolls for more HP, shifts every ability up or down,
              and searches the debris (p.33).
            </p>
            <button type="button" class="roll-btn hot" @click="better">
              Get better
            </button>
            <div v-if="scumReroll && c.hp >= 0" class="row-btns">
              <span class="caption">Scum may reroll specialties (p.48):</span>
              <button
                v-for="f in c.features"
                :key="f.name"
                type="button"
                class="roll-btn"
                @click="rerollSpecialty(f.name)"
              >
                Reroll {{ f.name }}
              </button>
              <button type="button" class="roll-btn" @click="rerollSpecialty()">
                Reroll both
              </button>
              <button
                type="button"
                class="roll-btn"
                @click="scumReroll = false"
              >
                Keep them
              </button>
            </div>
          </section>
        </div>

        <!-- RIGHT: combat, powers, gear, the rest -->
        <div class="sheet-col">
          <section class="mb-panel">
            <div class="panel-head">
              <h3>Violence</h3>
              <div class="row-btns">
                <button type="button" class="roll-btn" @click="initiative">
                  Initiative
                </button>
                <button type="button" class="roll-btn" @click="defend">
                  Defend
                </button>
              </div>
            </div>
            <RollResult :entry="latest.violence" />
            <div v-for="(w, i) in c.weapons" :key="i" class="weapon-row">
              <div>
                <b>{{ w.name }}</b> {{ w.damage }}
                <span class="caption">
                  {{ w.ranged ? "ranged · Presence" : "melee · Strength" }}
                  {{ w.notes ? `· ${w.notes}` : "" }}
                </span>
              </div>
              <div class="row-btns">
                <button type="button" class="roll-btn hot" @click="doAttack(i)">
                  Attack
                </button>
                <button
                  type="button"
                  class="icon-btn"
                  title="Drop it"
                  @click="removeFrom('weapons', i)"
                >
                  ✕
                </button>
              </div>
            </div>
            <div class="add-row">
              <v-autocomplete
                v-model="pickWeapon"
                :items="weaponItems"
                item-text="name"
                return-object
                hide-details
                label="Add a weapon (p.25)"
              ></v-autocomplete>
              <button
                type="button"
                class="roll-btn"
                :disabled="!pickWeapon"
                @click="addWeapon"
              >
                Add
              </button>
            </div>

            <div class="armor-row">
              <label>
                Armor
                <!-- :selected per option: a bound select value is set
                     before its options exist, so it would show the first -->
                <select @change="(e) => setArmor(Number(e.target.value))">
                  <option
                    v-for="a in armorItems"
                    :key="a.tier"
                    :value="a.tier"
                    :selected="a.tier === (c.armor.tier || 0)"
                  >
                    {{ a.name }}{{ a.damage ? ` (${a.damage})` : "" }}
                  </option>
                </select>
              </label>
              <label v-if="c.armor.tier">
                Now at tier
                <select
                  @change="
                    (e) =>
                      save(
                        {
                          armor: {
                            ...c.armor,
                            current_tier: Number(e.target.value),
                          },
                        },
                        'violence'
                      )
                  "
                >
                  <option
                    v-for="t in c.armor.tier + 1"
                    :key="t"
                    :value="t - 1"
                    :selected="t - 1 === c.armor.current_tier"
                  >
                    {{ t - 1 === 0 ? "ruined" : t - 1 }}
                  </option>
                </select>
              </label>
              <label class="check">
                <input
                  type="checkbox"
                  :checked="c.shield"
                  @change="
                    (e) => save({ shield: e.target.checked }, 'violence')
                  "
                />
                Shield
              </label>
              <button
                v-if="c.shield"
                type="button"
                class="roll-btn"
                title="Ignore all damage from one attack, but the shield breaks"
                @click="breakShield"
              >
                Break shield
              </button>
            </div>
            <p v-if="armorNote" class="caption">{{ armorNote }}</p>
          </section>

          <section class="mb-panel">
            <div class="panel-head">
              <h3>
                Powers
                <span v-if="c.powers_today != null" class="omens">{{
                  c.powers_today
                }}</span>
              </h3>
            </div>
            <RollResult :entry="latest.powers" />
            <p class="caption">
              A night's sleep refills your daily Power uses (p.34).
            </p>
            <p v-if="powerBlock" class="warn">{{ powerBlock }}</p>
            <div v-for="(s, i) in c.scrolls" :key="i" class="weapon-row">
              <div>
                <b>{{ s.name }}</b> <span class="caption">{{ s.kind }}</span>
                <div class="caption">{{ s.effect }}</div>
              </div>
              <div class="row-btns">
                <button
                  type="button"
                  class="roll-btn hot"
                  :disabled="!!powerBlock || !c.powers_today"
                  @click="read(i)"
                >
                  Read
                </button>
                <button
                  type="button"
                  class="icon-btn"
                  title="Lose it"
                  @click="removeFrom('scrolls', i)"
                >
                  ✕
                </button>
              </div>
            </div>
            <div class="add-row">
              <v-autocomplete
                v-model="pickScroll"
                :items="ref ? ref.scrolls : []"
                item-text="name"
                return-object
                hide-details
                label="Add a scroll (p.35)"
              ></v-autocomplete>
              <button
                type="button"
                class="roll-btn"
                :disabled="!pickScroll"
                @click="addScroll"
              >
                Add
              </button>
            </div>
          </section>

          <section class="mb-panel">
            <div class="panel-head">
              <h3>Equipment</h3>
              <span :class="{ warn: carry.heavy }">
                {{ carry.items }} / {{ carry.limit }} items
                {{
                  carry.impossible
                    ? "· too much to carry"
                    : carry.heavy
                    ? "· heavy: Strength/Agility DR+2"
                    : ""
                }}
              </span>
            </div>
            <RollResult :entry="latest.gear" />
            <ul class="gear-list">
              <li v-for="(e, i) in c.equipment" :key="i">
                <span
                  >{{ e.name
                  }}<span v-if="e.notes" class="caption">
                    · {{ e.notes }}</span
                  ></span
                >
                <button
                  type="button"
                  class="icon-btn"
                  @click="removeFrom('equipment', i)"
                >
                  ✕
                </button>
              </li>
            </ul>
            <div class="add-row">
              <v-combobox
                v-model="pickGear"
                :items="gearItems"
                item-text="name"
                hide-details
                label="Add equipment (pick or type)"
              ></v-combobox>
              <button
                type="button"
                class="roll-btn"
                :disabled="!pickGear"
                @click="addGear"
              >
                Add
              </button>
            </div>
          </section>

          <section class="mb-panel">
            <h3>{{ cls ? cls.name : "Classless" }}</h3>
            <p v-if="cls && cls.rules" class="mb-rules">{{ cls.rules }}</p>
            <ul class="gear-list">
              <li v-for="f in c.features" :key="f.name">
                <span
                  ><b>{{ f.name }}</b
                  >: {{ f.text }}</span
                >
              </li>
            </ul>
            <h4>Who you are</h4>
            <ul class="traits">
              <li>
                <b>Terrible traits:</b>
                {{ (c.traits.terrible || []).join(", ") }}
              </li>
              <li><b>Broken body:</b> {{ c.traits.body }}</li>
              <li><b>Bad habit:</b> {{ c.traits.habit }}</li>
              <li><b>Troubling tale:</b> {{ c.traits.tale }}</li>
              <li v-if="c.description" class="saved-line">
                <b>Description:</b> {{ c.description }}
              </li>
              <li v-if="c.notes" class="saved-line">
                <b>Notes:</b> {{ c.notes }}
              </li>
            </ul>
            <v-textarea
              v-model="draft.description"
              label="Description (lost an eye? write it here)"
              rows="2"
              auto-grow
              hide-details
            ></v-textarea>
            <v-textarea
              v-model="draft.notes"
              label="Notes"
              rows="2"
              auto-grow
              hide-details
            ></v-textarea>
            <RollResult :entry="latest.words" />
            <div class="row-btns save-row">
              <button
                type="button"
                class="roll-btn"
                :disabled="!dirty"
                @click="saveWords"
              >
                Save
              </button>
              <span v-if="dirty" class="caption">Unsaved changes</span>
              <span v-else-if="wordsSaved" class="caption">Saved</span>
            </div>
          </section>

          <section class="mb-panel log">
            <h3>Rolls</h3>
            <div v-if="!log.length" class="caption">Nothing rolled yet.</div>
            <div
              v-for="entry in log"
              :key="entry.id"
              class="log-line"
              :class="entry.kind"
            >
              {{ entry.text }}
            </div>
          </section>

          <section class="mb-panel">
            <PortraitPrompt :prompt="prompt" />
          </section>
        </div>
      </div>
    </template>
  </div>
</template>

<script>
import { mapActions, mapGetters } from "vuex";
import PictureInput from "../../components/PictureInput";
import PortraitPrompt from "../../components/PortraitPrompt";
import RollResult from "../../components/RollResult";
import api from "../../lib/api.js";
import rollLog from "../../lib/rolllog.js";
import { portraitPrompt } from "./portrait.js";
import { errorMessage } from "../../modules/user.js";

export default {
  name: "MorkSheet",
  components: { PictureInput, PortraitPrompt, RollResult },
  mixins: [rollLog("mork-borg", "mb")],
  data() {
    return {
      ref: null,
      rules: null, // ABILITIES, ABILITY_USE, DRS, OMEN_USES
      busy: false, // one command at a time
      loadError: false, // a fetch failed: say so instead of "Loading…"
      scumReroll: false, // offered after a Scum gets better
      dr: 12,
      amount: null,
      pickWeapon: null,
      pickScroll: null,
      pickGear: null,
      // description and notes are edited here and saved with the Save button
      draft: { description: "", notes: "" },
      wordsSaved: false,
      draftFor: null,
    };
  },
  computed: {
    ...mapGetters(["mbCharacter"]),
    cls() {
      return (
        this.ref &&
        this.mbCharacter &&
        this.ref.classes.find((k) => k.id === this.mbCharacter.mb_class)
      );
    },
    // the saved character, its JSON fields never null
    c() {
      if (!this.mbCharacter) return null;
      return {
        ...this.mbCharacter,
        armor: this.mbCharacter.armor || {},
        traits: this.mbCharacter.traits || {},
      };
    },
    omensDie() {
      return this.cls ? this.cls.omens_die : "d2";
    },
    armorDie() {
      // the catalog writes it "-d2"
      const tier = this.c.armor.current_tier || 0;
      const a = this.armorItems.find((i) => i.tier === tier);
      return a && a.damage.replace("-", "");
    },
    armorItems() {
      return this.ref
        ? this.ref.items
            .filter((i) => i.kind === "armor")
            .sort((a, b) => a.tier - b.tier)
        : [];
    },
    armorNote() {
      const a = this.armorItems.find((i) => i.tier === this.c.armor.tier);
      return a && a.notes;
    },
    weaponItems() {
      return this.ref ? this.ref.items.filter((i) => i.kind === "weapon") : [];
    },
    gearItems() {
      return this.ref
        ? this.ref.items.filter((i) =>
            ["equipment", "ammo", "beast"].includes(i.kind)
          )
        : [];
    },
    carry() {
      return this.c.derived.load;
    },
    dirty() {
      return (
        !!this.c &&
        (this.draft.description !== (this.c.description || "") ||
          this.draft.notes !== (this.c.notes || ""))
      );
    },
    powerBlock() {
      return this.c.derived.can_use_powers;
    },
    // a Broken or dead line is old news once HP is back above 0
    hpEntry() {
      const e = this.latest.hp;
      const stale =
        e && this.c.hp > 0 && /Broken \(d4|Below zero HP: dead/.test(e.text);
      return stale ? null : e;
    },
    prompt() {
      return portraitPrompt(this.c, this.cls && this.cls.name);
    },
  },
  watch: {
    // start the edit boxes from the saved text (and after a reload)
    mbCharacter: {
      immediate: true,
      handler(c) {
        // keep unsaved typing; refill when a different character loads
        if (c && (c.id !== this.draftFor || !this.dirty)) {
          this.draftFor = c.id;
          this.draft = {
            description: c.description || "",
            notes: c.notes || "",
          };
        }
      },
    },
  },
  async created() {
    try {
      [this.ref, this.rules] = await Promise.all([
        this.fetchMbRef(),
        api.get("/api/mork-borg/rules/", { public: true }).then((r) => r.data),
        this.fetchMbCharacter(this.$route.params.id),
      ]);
    } catch (e) {
      this.loadError = true;
    }
  },
  methods: {
    ...mapActions([
      "fetchMbRef",
      "fetchMbCharacter",
      "saveMbCharacter",
      "mbCommand",
    ]),
    // a refusal shows the server's reason in the section saved from (`at`)
    async save(patch, at) {
      this.log = this.log.filter((e) => !e.local);
      try {
        await this.saveMbCharacter(patch);
        return true;
      } catch (e) {
        this.tell(at, errorMessage(e));
        return false;
      }
    },
    clamp(v, lo, hi) {
      return Math.max(lo, Math.min(hi, Number(v) || 0));
    },
    // shown in the section clicked, never saved to the log
    tell(section, text) {
      const id = `local-${Date.now()}`;
      this.mergeLog({ id, local: true, section, kind: "bad", text });
    },
    // the server rolls, applies and logs. Resolves to the reply, or null.
    async run(section, command, body) {
      if (this.busy) return null;
      this.busy = true;
      this.log = this.log.filter((e) => !e.local);
      const r = await this.mbCommand({ id: this.c.id, command, body });
      this.busy = false;
      if (r.ok) {
        this.mergeLog(r.log);
        return r;
      }
      this.tell(
        section,
        r.problems.join(" ") || "That didn't go through. Try again."
      );
      return null;
    },
    doTest(ability) {
      this.run("abilities", "tests", { ability, dr: this.dr });
    },
    doAttack(weapon) {
      this.run("violence", "attacks", { weapon });
    },
    defend() {
      this.run("violence", "defences");
    },
    initiative() {
      this.run("violence", "initiatives");
    },
    takeHit() {
      this.run("hp", "hits", { damage: this.amount || 0 });
    },
    loseHp() {
      this.run("hp", "hp-losses", { amount: this.amount || 0 });
    },
    heal() {
      this.run("hp", "heals", { amount: this.amount || 0 });
    },
    setHp(input) {
      // a cleared box is not 0 HP, which would roll Broken
      if (input.value === "") input.value = this.c.hp;
      else this.run("hp", "hp-sets", { hp: Number(input.value) });
    },
    doRest(kind) {
      this.run("hp", "rests", { kind });
    },
    useOmen(use) {
      this.run("omens", "omen-uses", { use });
    },
    regainOmens() {
      this.run("omens", "omen-regains");
    },
    setArmor(tier) {
      const a = this.armorItems.find((i) => i.tier === tier);
      this.save(
        { armor: { name: a.name, tier, current_tier: tier } },
        "violence"
      );
    },
    breakShield() {
      this.run("violence", "shield-breaks");
    },
    read(scroll) {
      this.run("powers", "scroll-readings", { scroll });
    },
    async saveWords() {
      // offline the sheet keeps the unsaved words, so !dirty isn't enough
      const ok = await this.save({ ...this.draft }, "words");
      this.wordsSaved = ok && !this.dirty;
    },
    removeFrom(list, i) {
      const at = { weapons: "violence", scrolls: "powers", equipment: "gear" };
      this.save({ [list]: this.c[list].filter((_, j) => j !== i) }, at[list]);
    },
    addWeapon() {
      const w = this.pickWeapon;
      const row = {
        name: w.name,
        damage: w.damage,
        ranged: w.ranged,
        notes: w.notes,
      };
      this.save({ weapons: [...this.c.weapons, row] }, "violence");
      this.pickWeapon = null;
    },
    addScroll() {
      const s = this.pickScroll;
      const row = { name: s.name, kind: s.kind, effect: s.effect };
      this.save({ scrolls: [...this.c.scrolls, row] }, "powers");
      this.pickScroll = null;
    },
    addGear() {
      const g = this.pickGear;
      const item =
        typeof g === "string"
          ? { name: g, notes: "" }
          : { name: g.name, notes: g.notes || "" };
      this.save({ equipment: [...this.c.equipment, item] }, "gear");
      this.pickGear = null;
    },
    async better() {
      if (!confirm("Roll for getting better? This changes HP and abilities."))
        return;
      const r = await this.run("better", "improvements");
      if (r) this.scumReroll = r.result.can_reroll;
    },
    // reroll one specialty (by name) or both
    async rerollSpecialty(name) {
      if (await this.run("better", "specialty-rerolls", { name }))
        this.scumReroll = false;
    },
  },
};
</script>

<style>
.sheet-head {
  display: flex;
  gap: 18px;
  align-items: flex-start;
  margin-bottom: 18px;
}
.sheet-head__pic img,
.sheet-head__pic .mork-card__noimg {
  width: 120px;
  height: 120px;
  object-fit: cover;
  border: 3px solid var(--mb-yellow);
}
.sheet-head__who {
  flex: 1;
  min-width: 0;
}
.sheet-name {
  width: 100%;
  font-family: var(--mb-black);
  font-size: 56px;
  line-height: 1;
  color: var(--mb-yellow);
  background: transparent;
  border: none;
  outline: none;
}
.load-error {
  color: var(--mb-pink);
}
.sheet-class {
  font-size: 18px;
  color: var(--mb-pink);
  margin-bottom: 8px;
}
.dead-tag {
  margin-left: 10px;
  padding: 0 8px;
  background: var(--mb-pink);
  color: #000;
  font-weight: bold;
}
.sheet-grid {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(0, 3fr);
  gap: 16px;
  align-items: start;
}
@media (max-width: 900px) {
  .sheet-grid {
    grid-template-columns: 1fr;
  }
}
.sheet-col {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}
.mb-panel h3 {
  font-size: 30px;
  line-height: 1.1;
}
.dr-pick select,
.armor-row select {
  margin-left: 6px;
  padding: 2px 4px;
  background: var(--mb-box);
  color: var(--mb-bone);
  border: 1px solid #555;
}
.ability-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 6px 0;
  border-top: 1px solid #262626;
}
.ability-row__val {
  width: 64px;
  font-family: var(--mb-black);
  font-size: 34px;
  text-align: center;
  color: var(--mb-yellow);
  background: var(--mb-box);
  border: 2px solid var(--mb-yellow);
}
.ability-row__name {
  flex: 1;
  display: flex;
  flex-direction: column;
}
.ability-row__name b {
  text-transform: uppercase;
  letter-spacing: 2px;
}
.roll-btn {
  padding: 4px 10px;
  border: 2px solid var(--mb-yellow);
  color: var(--mb-yellow);
  background: transparent;
  font-family: var(--mb-type);
  font-size: 13px;
  text-transform: uppercase;
  letter-spacing: 1px;
  cursor: pointer;
}
.roll-btn:hover:not(:disabled) {
  background: var(--mb-yellow);
  color: #000;
}
.roll-btn.hot {
  border-color: var(--mb-pink);
  color: var(--mb-pink);
}
.roll-btn.hot:hover:not(:disabled) {
  background: var(--mb-pink);
  color: #000;
}
.roll-btn:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}
.icon-btn {
  padding: 0 6px;
  color: #777;
}
.icon-btn:hover {
  color: var(--mb-pink);
}
.row-btns {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  align-items: center;
  margin: 6px 0;
}
.hp-row {
  display: flex;
  align-items: baseline;
  gap: 6px;
}
.big-num {
  width: 110px;
  font-family: var(--mb-black);
  font-size: 54px;
  line-height: 1;
  color: var(--mb-yellow);
  background: transparent;
  border: none;
  border-bottom: 2px solid #444;
  outline: none;
}
.big-num--max {
  width: 90px;
  font-size: 36px;
  color: var(--mb-bone);
}
.big-sep {
  font-size: 36px;
}
.small-num {
  width: 56px;
  padding: 3px 6px;
  background: var(--mb-box);
  color: var(--mb-bone);
  border: 1px solid #555;
}
.check {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 6px 0;
}
.omens {
  margin-left: 8px;
  color: var(--mb-pink);
}
.omen-uses {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.omen-use {
  padding: 4px 8px;
  text-align: left;
  border-left: 3px solid var(--mb-pink);
  background: var(--mb-box);
  color: var(--mb-bone);
}
.omen-use:hover:not(:disabled) {
  background: var(--mb-pink);
  color: #000;
}
.omen-use:disabled {
  opacity: 0.35;
}
.weapon-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  padding: 6px 0;
  border-top: 1px solid #262626;
}
.add-row {
  display: flex;
  align-items: flex-end;
  gap: 8px;
  margin-top: 6px;
}
.add-row .v-input {
  margin: 0;
}
.armor-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 16px;
  margin-top: 14px;
  padding-top: 10px;
  border-top: 2px solid #262626;
}
.gear-list {
  list-style: none;
}
.gear-list li {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  padding: 4px 0;
  border-top: 1px solid #262626;
}
.mork-page .roll-result {
  background: var(--mb-box);
}
.mork-page .roll-result.good {
  border-color: var(--mb-yellow);
}
.mork-page .roll-result.bad {
  border-color: var(--mb-pink);
}
.lvl-hint {
  font-family: var(--mb-type);
  font-size: 15px;
  letter-spacing: 1px;
  color: var(--mb-pink);
}
.save-row {
  margin-top: 10px;
}
.traits .saved-line {
  color: var(--mb-yellow);
}
.traits {
  margin: 6px 0 10px 18px;
  line-height: 1.6;
}
.mork-page .warn {
  color: var(--mb-pink);
  font-weight: bold;
}
.log-line {
  padding: 4px 0 4px 8px;
  border-left: 3px solid #444;
  margin-bottom: 4px;
  font-size: 13px;
}
.log-line.good {
  border-color: var(--mb-yellow);
}
.log-line.bad {
  border-color: var(--mb-pink);
}
.mork-page .portrait-prompt__text {
  background: var(--mb-box);
}
</style>
