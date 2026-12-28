<template>
  <div
    class="about"
    :class="{ 'mork-page': game === 'mork', 'arc-page': game === 'arc' }"
  >
    <template v-if="game === 'mork'">
      <h1>About</h1>
      <p>
        Make and play Mörk Borg wretches: every step of creation is rolled the
        way the book says, and the sheet rolls tests, attacks, omens, powers and
        getting better for you.
      </p>
      <p class="caption">
        This is an independent production and is not affiliated with Ockult
        Örtmästare Games or Stockholm Kartell. It is published under the MÖRK
        BORG Third Party License. MÖRK BORG is copyright Ockult Örtmästare Games
        and Stockholm Kartell.
      </p>
    </template>
    <template v-else-if="game === 'arc'">
      <h1>About</h1>
      <p>
        Make and play ARC heroes: approaches, skills, Blood &amp; Guts,
        inventory, Spells &amp; Techniques and bonds, built and rolled the way
        the book says, with skill checks, attacks, rests and XP on the sheet.
      </p>
      <p class="caption">
        An unofficial fan tool, not affiliated with momatoes or Exalted Funeral
        Press. ARC: Doom Tabletop RPG is © Bianca May Canoza/momatoes, published
        by Exalted Funeral Press. Get the game at arc-rpg.com. The Doomsday
        Clock is a trademark of the Bulletin of the Atomic Scientists, which is
        not affiliated with ARC or this app.
      </p>
    </template>
    <template v-else>
      <h1>About</h1>
      <p>
        Make and play D&amp;D Gamma World characters: origins, mutations, Omega
        Tech and Alpha decks, gear and encounters, following the 2010 rulebook.
      </p>
      <p class="caption">
        An unofficial fan tool, not affiliated with Wizards of the Coast. Gamma
        World and Dungeons &amp; Dragons are trademarks of Wizards of the Coast.
      </p>
    </template>
    <p>
      <router-link to="/home">Pick another game</router-link>
    </p>
  </div>
</template>

<script>
export default {
  name: "about",
  // App remembers the game you came from
  data: () => ({ game: localStorage.getItem("last-game") }),
};
</script>

<style>
.about {
  max-width: 720px;
  margin: 0 auto;
  padding: 24px 16px;
  text-align: left;
}
.about p {
  margin-top: 12px;
}
</style>
