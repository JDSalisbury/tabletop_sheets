<template>
  <div class="mork-page">
    <p v-if="!c" class="caption">Loading…</p>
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
            @change="(e) => save({ name: e.target.value })"
          />
          <div class="sheet-class">
            {{ cls ? cls.name : "Classless" }}
            <span v-if="c.hp < 0" class="dead-tag">DEAD</span>
            <span v-else-if="c.hp === 0" class="dead-tag">BROKEN</span>
          </div>
          <PictureInput
            :value="c.image || ''"
            label="Picture URL"
            @input="(image) => save({ image })"
          />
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
                  <option v-for="[n, label] in drs" :key="n" :value="n">
                    {{ n }} · {{ label }}
                  </option>
                </select>
              </label>
            </div>
            <RollResult :entry="latest.abilities" />
            <div v-for="a in abilities" :key="a" class="ability-row">
              <input
                type="number"
                min="-3"
                max="6"
                class="ability-row__val"
                :value="c[a]"
                @change="(e) => save({ [a]: clamp(e.target.value, -3, 6) })"
              />
              <div class="ability-row__name">
                <b>{{ a }}</b>
                <span class="caption">{{ uses[a] }}</span>
              </div>
              <button type="button" class="roll-btn" @click="doTest(a)">
                Test
              </button>
            </div>
          </section>

          <section class="mb-panel">
            <h3>Hit points</h3>
            <RollResult :entry="latest.hp" />
            <div class="hp-row">
              <input
                type="number"
                class="big-num"
                :value="c.hp"
                @change="(e) => setHp(Number(e.target.value))"
              />
              <span class="big-sep">/</span>
              <input
                type="number"
                class="big-num big-num--max"
                min="1"
                :value="c.max_hp"
                @change="(e) => save({ max_hp: clamp(e.target.value, 1, 999) })"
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
                @click="setHp(c.hp - (amount || 0))"
              >
                Lose HP
              </button>
              <button
                type="button"
                class="roll-btn"
                @click="setHp(Math.min(c.max_hp, c.hp + (amount || 0)))"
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
                @change="(e) => save({ infected: e.target.checked })"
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
                v-for="u in omenUses"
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
            <input
              type="number"
              class="big-num"
              :value="c.silver"
              @change="
                (e) => save({ silver: clamp(e.target.value, 0, 999999) })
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
            <div v-if="scumReroll" class="row-btns">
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
                <button type="button" class="roll-btn hot" @click="doAttack(w)">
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
                      save({
                        armor: {
                          ...c.armor,
                          current_tier: Number(e.target.value),
                        },
                      })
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
                  @change="(e) => save({ shield: e.target.checked })"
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
              <button type="button" class="roll-btn" @click="morning">
                Morning: Presence+d4
              </button>
            </div>
            <RollResult :entry="latest.powers" />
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
                  @click="read(s)"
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
import * as mb from "../../config/morkborg.js";
import PictureInput from "../../components/charactersheets/components/PictureInput";
import PortraitPrompt from "../../components/charactersheets/components/PortraitPrompt";
import RollResult from "../../components/RollResult";

const ARMOR_DIE = [null, "d2", "d4", "d6"];

export default {
  name: "MorkSheet",
  components: { PictureInput, PortraitPrompt, RollResult },
  data() {
    return {
      ref: null,
      scumReroll: false, // offered after a Scum gets better
      dr: 12,
      amount: null,
      // the rolls survive a reload (this browser only)
      log: JSON.parse(
        localStorage.getItem(`mb-log-${this.$route.params.id}`) || "[]"
      ),
      pickWeapon: null,
      pickScroll: null,
      pickGear: null,
      // description and notes are edited here and saved with the Save button
      draft: { description: "", notes: "" },
      wordsSaved: false,
      draftFor: null,
      abilities: mb.ABILITIES,
      uses: mb.ABILITY_USE,
      drs: mb.DRS,
      omenUses: mb.OMEN_USES,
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
    // the character plus its class rules, which the rules helpers read
    c() {
      if (!this.mbCharacter) return null;
      return {
        ...this.mbCharacter,
        armor: this.mbCharacter.armor || {},
        traits: this.mbCharacter.traits || {},
        classRules: this.cls ? this.cls.rules : "",
      };
    },
    omensDie() {
      return this.cls ? this.cls.omens_die : "d2";
    },
    armorDie() {
      return ARMOR_DIE[this.c.armor.current_tier || 0];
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
      return mb.load(this.c);
    },
    // the latest result for each section, shown under its heading
    latest() {
      const out = {};
      for (const e of this.log)
        if (e.section && !out[e.section]) out[e.section] = e;
      return out;
    },
    dirty() {
      return (
        !!this.c &&
        (this.draft.description !== (this.c.description || "") ||
          this.draft.notes !== (this.c.notes || ""))
      );
    },
    powerBlock() {
      return mb.canUsePowers(this.c);
    },
    prompt() {
      return mb.portraitPrompt(this.c, this.cls && this.cls.name);
    },
  },
  watch: {
    log(log) {
      localStorage.setItem(
        `mb-log-${this.$route.params.id}`,
        JSON.stringify(log)
      );
    },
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
    [this.ref] = await Promise.all([
      this.fetchMbRef(),
      this.fetchMbCharacter(this.$route.params.id),
    ]);
  },
  methods: {
    ...mapActions(["fetchMbRef", "fetchMbCharacter", "saveMbCharacter"]),
    async save(patch) {
      if (!(await this.saveMbCharacter(patch)))
        this.say(
          "",
          "Couldn't save that change; the sheet was reloaded.",
          "bad"
        );
    },
    clamp(v, lo, hi) {
      return Math.max(lo, Math.min(hi, Number(v) || 0));
    },
    // every roll goes in the log, and shows in its own section too
    say(section, text, kind = "") {
      this.log.unshift({ id: Date.now() + Math.random(), section, text, kind });
      this.log.splice(30);
    },
    describe(r) {
      const mods = r.mods.map((m) => `${mb.signed(m.dr)} ${m.why}`).join(", ");
      const tag = r.crit ? " CRIT!" : r.fumble ? " FUMBLE!" : "";
      return `d20 ${r.die} ${mb.signed(this.c[r.ability] || 0)} = ${
        r.total
      } vs DR${r.dr}${mods ? ` (${mods})` : ""}: ${
        r.success ? "success" : "fail"
      }${tag}`;
    },
    doTest(a) {
      const r = mb.test(this.c, a, this.dr);
      this.say(
        "abilities",
        `${a[0].toUpperCase() + a.slice(1)} test, ${this.describe(r)}`,
        r.success ? "good" : "bad"
      );
    },
    doAttack(w) {
      const r = mb.attack(this.c, w);
      let text = `${w.name}: ${this.describe(r)}`;
      if (r.success)
        text += ` → ${r.damage} damage${
          r.crit ? " (doubled; their armor drops a tier)" : ""
        }`;
      if (r.fumble) text += " → the weapon breaks or is lost";
      this.say("violence", text, r.success ? "good" : "bad");
    },
    defend() {
      const r = mb.test(this.c, "agility", 12, { defence: true });
      let text = `Defence: ${this.describe(r)}`;
      if (r.crit) text += " → you get a free attack";
      else if (r.fumble)
        text += " → you take double damage and your armor drops a tier";
      else if (!r.success)
        text += " → you're hit; enter the damage and press Take a hit";
      this.say("violence", text, r.success ? "good" : "bad");
      if (r.fumble && this.c.armor.current_tier > 0)
        this.save({
          armor: {
            ...this.c.armor,
            current_tier: this.c.armor.current_tier - 1,
          },
        });
    },
    initiative() {
      const side = mb.roll("d6");
      const mine = this.c.agility + mb.roll("d6");
      this.say(
        "violence",
        `Initiative: d6 ${side} → ${
          side <= 3 ? "enemies go first" : "PCs go first"
        }. Your own: Agility+d6 = ${mine}.`
      );
    },
    takeHit() {
      const dmg = this.amount || 0;
      const s = mb.soak(this.c, dmg);
      this.say(
        "hp",
        `Hit for ${dmg}: armor soaks ${s.armor}${
          s.shield ? ", shield 1" : ""
        } → ${s.taken} damage.`,
        "bad"
      );
      this.setHp(this.c.hp - s.taken);
    },
    setHp(hp) {
      this.save({ hp });
      if (hp === 0) {
        const b = mb.broken();
        this.say("hp", `Broken (d4 ${b.r}): ${b.text}`, "bad");
        // a 4 on the Broken table is death (p.29)
        if (b.dead) this.save({ hp: -1 });
      } else if (hp < 0) this.say("hp", "Below zero HP: dead.", "bad");
    },
    doRest(kind) {
      const r = mb.rest(this.c, kind);
      this.say(
        "hp",
        `${kind === "night" ? "A night's sleep" : "Caught your breath"}: ${
          r.text
        }`,
        "good"
      );
      this.setHp(r.hp);
    },
    useOmen(u) {
      this.save({ omens: this.c.omens - 1 });
      this.say("omens", `Omen spent: ${u}.`, "good");
    },
    regainOmens() {
      const n = mb.roll(this.omensDie);
      this.save({ omens: this.c.omens + n });
      this.say(
        "omens",
        `Rested six hours: regained ${n} Omen${n > 1 ? "s" : ""}.`,
        "good"
      );
    },
    setArmor(tier) {
      const a = this.armorItems.find((i) => i.tier === tier);
      this.save({ armor: { name: a.name, tier, current_tier: tier } });
    },
    breakShield() {
      this.save({ shield: false });
      this.say(
        "violence",
        "The shield breaks, but you ignore all damage from that attack.",
        "good"
      );
    },
    morning() {
      const n = mb.dailyPowers(this.c);
      this.save({ powers_today: n });
      this.say(
        "powers",
        `Morning: Presence+d4 → ${n} Power use${n === 1 ? "" : "s"} today.`
      );
    },
    read(s) {
      const r = mb.readScroll(this.c);
      const patch = {
        powers_today: Math.max(0, this.c.powers_today - (r.success ? 1 : 0)),
      };
      if (r.success)
        this.say(
          "powers",
          `${s.name}: ${this.describe(r)} → ${s.effect}`,
          "good"
        );
      else {
        patch.hp = this.c.hp - r.hpLost;
        this.say(
          "powers",
          `${s.name}: ${this.describe(r)} → it fails, you lose ${
            r.hpLost
          } HP and are dizzy for an hour (Powers fail in the worst way).`,
          "bad"
        );
      }
      this.save(patch);
    },
    async saveWords() {
      await this.save({ ...this.draft });
      this.wordsSaved = !this.dirty;
    },
    removeFrom(list, i) {
      this.save({ [list]: this.c[list].filter((_, j) => j !== i) });
    },
    addWeapon() {
      const w = this.pickWeapon;
      this.save({
        weapons: [
          ...this.c.weapons,
          { name: w.name, damage: w.damage, ranged: w.ranged, notes: w.notes },
        ],
      });
      this.pickWeapon = null;
    },
    addScroll() {
      const s = this.pickScroll;
      this.save({
        scrolls: [
          ...this.c.scrolls,
          { name: s.name, kind: s.kind, effect: s.effect },
        ],
      });
      this.pickScroll = null;
    },
    addGear() {
      const g = this.pickGear;
      const item =
        typeof g === "string"
          ? { name: g, notes: "" }
          : { name: g.name, notes: g.notes || "" };
      this.save({ equipment: [...this.c.equipment, item] });
      this.pickGear = null;
    },
    better() {
      if (!confirm("Roll for getting better? This changes HP and abilities."))
        return;
      const r = mb.getBetter(this.c);
      const patch = { ...r.next };
      if (r.scroll)
        patch.scrolls = [
          ...this.c.scrolls,
          mb.randomScroll(this.ref.scrolls, r.scroll),
        ];
      // Scum (p.48): a second specialty the first time, rerolls after
      const scum = mb.extraSpecialty(this.cls);
      const feats = this.c.features || [];
      if (scum && feats.length < 2) {
        patch.features = mb.rollSpecialties(this.cls, feats);
        r.changes.push(`New specialty: ${patch.features[1].name}`);
      }
      this.scumReroll = scum && feats.length >= 2;
      this.save(patch);
      this.say("better", `Getting better: ${r.changes.join("; ")}.`, "good");
    },
    // reroll one specialty (by name) or both
    rerollSpecialty(name) {
      const keep = name ? this.c.features.filter((f) => f.name !== name) : [];
      const features = mb.rollSpecialties(this.cls, keep);
      this.scumReroll = false;
      this.save({ features });
      this.say(
        "better",
        `Specialties now: ${features.map((f) => f.name).join(", ")}.`,
        "good"
      );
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
