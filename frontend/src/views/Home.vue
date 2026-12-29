<template>
  <div class="portals">
    <h1 class="portals__title">Choose your world</h1>
    <div class="portal-grid">
      <!-- D&D Gamma World (2010) -->
      <section class="portal portal--gamma">
        <img class="portal__art" alt="" src="../assets/splash.png" />
        <h2>Gamma World</h2>
        <p class="portal__tag">
          Mutants, junk-tech and colliding realities. D&amp;D Gamma World, by
          the book.
        </p>
        <div class="portal__actions">
          <v-btn color="light-blue darken-3" dark to="/gamma-world/characters">
            My characters
          </v-btn>
          <v-btn flat to="/gamma-world/characters/new">New character</v-btn>
        </div>
      </section>

      <!-- MÖRK BORG -->
      <section class="portal portal--mork">
        <div class="portal__art portal__art--mork">✠</div>
        <h2>Mörk Borg</h2>
        <p class="portal__tag">
          A doomed world, a calendar running out. Scum, scrolls and miseries.
        </p>
        <div class="portal__actions">
          <v-btn class="portal__mork-btn" to="/mork-borg/characters"
            >My characters</v-btn
          >
          <v-btn flat class="portal__mork-flat" to="/mork-borg/characters/new">
            New character
          </v-btn>
        </div>
      </section>

      <!-- ARC: Doom Tabletop RPG -->
      <section class="portal portal--arc">
        <div class="portal__art portal__art--arc" aria-hidden="true">
          <span class="portal__moon"></span>
        </div>
        <h2>ARC</h2>
        <p class="portal__tag">
          Heroes against a ticking Doomsday Clock. Approaches, skills, spells
          and bonds.
        </p>
        <div class="portal__actions">
          <v-btn class="portal__arc-btn" to="/arc/characters">My heroes</v-btn>
          <v-btn flat class="portal__arc-flat" to="/arc/characters/new"
            >New hero</v-btn
          >
        </div>
      </section>
    </div>
  </div>
</template>

<script>
// The landing page after login: pick which game's characters to work with.
export default {
  name: "home",
};
</script>

<style>
.portals {
  max-width: 1000px;
  margin: 24px auto;
  padding: 0 16px;
}
.portals__title {
  margin-bottom: 20px;
  font-family: var(--stencil, Impact, sans-serif);
  letter-spacing: 1px;
  color: var(--paper, #333);
}
.portal-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 24px;
}
.portal {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 24px 20px;
  border-radius: 4px;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45);
  text-align: center;
}
.portal h2 {
  font-size: 38px;
  line-height: 1;
}
.portal__art {
  max-width: 100%;
  height: 160px;
  object-fit: contain;
}
.portal__tag {
  max-width: 340px;
  margin: 0;
}
.portal__actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
  margin-top: auto;
}
.portal__actions .v-btn {
  margin: 0;
}

/* Gamma World: rusted paper with hazard stripes */
.portal--gamma {
  background: linear-gradient(160deg, #efe3c6, #d6c7a3);
  color: #1e1a15;
  border-top: 10px solid;
  border-image: repeating-linear-gradient(
      -45deg,
      #f2b705 0 14px,
      #1e1a15 14px 28px
    )
    10;
}
.portal--gamma h2,
.theme-gamma .portal--gamma h2 {
  font-family: var(--stencil, Impact, sans-serif) !important;
  color: #8a3b12;
}

/* MÖRK BORG: black, acid yellow and a stab of pink */
.portal--mork {
  background: #0c0c0c;
  color: #ffe800;
  border: 3px solid #ffe800;
  transform: rotate(-0.6deg);
}
.portal--mork h2,
.theme-gamma .portal--mork h2 {
  /* the Gamma theme forces its stencil font on headings */
  font-family: "Pirata One", "UnifrakturMaguntia", serif !important;
  font-size: 54px;
  text-transform: uppercase;
  color: #ffe800;
}
.portal__art--mork {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 160px;
  font-size: 120px;
  color: #ff3eb5;
}
.portal__mork-btn {
  background: #ffe800 !important;
  color: #000 !important;
}
.portal__mork-flat {
  color: #ff3eb5 !important;
}

/* ARC: slate-teal night, a pale moon in a gold ring, an ember glow */
.portal--arc {
  background: radial-gradient(
      circle at 80% 10%,
      rgba(239, 106, 50, 0.35),
      transparent 40%
    ),
    linear-gradient(170deg, #223a36, #10201e);
  color: #f1ece0;
  border: 1px solid #d1aa3a;
}
.portal--arc h2,
.theme-gamma .portal--arc h2,
.theme-mork .portal--arc h2 {
  font-family: "Bodoni Moda", "Didot", serif !important;
  font-size: 60px;
  font-weight: 400;
  letter-spacing: 6px;
  color: #f1ece0;
}
.portal__art--arc {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 160px;
}
.portal__moon {
  width: 110px;
  height: 110px;
  border: 2px solid #d1aa3a;
  border-radius: 50%;
  background: radial-gradient(circle at 35% 35%, #fbf4e2, #e2d5b5 60%, #c9b98f);
  box-shadow: 0 0 0 10px rgba(209, 170, 58, 0.15),
    0 0 40px rgba(241, 236, 224, 0.25);
}
.portal__arc-btn {
  background: #d1aa3a !important;
  color: #1a2422 !important;
  font-weight: 700;
}
.portal__arc-flat {
  color: #6cc0b4 !important;
}
</style>
