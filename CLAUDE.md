# Tabletop character app

One app, several games (D&D Gamma World 2010, Mörk Borg, ARC: Doom, more to come).
A player picks a game on Home (`src/views/Home.vue`) and stays in it.

## Repos

One repo, two apps:
- `frontend/`: Vue 2.7 + Vuetify 1.5, Vue CLI 5, Vuex. `src/…` paths below are under `frontend/`.
- `backend/`: Django 6 + DRF on SQLite, project in `backend/app/`.
  Python is `../.venv/bin/python` from `backend/app/`.
- Rulebook PDFs sit in `rulebooks/` (gitignored). Read them with `pypdf` from
  `backend/requirements-dev.txt` (app deps + PDF tools; Docker uses only
  `requirements.txt`). Render a page with `sips -s format png page.pdf`.

## House rules

- **The rulebook wins.** Mechanics follow the PDF in `rulebooks/`; cite the
  page (`// p.48`) next to the rule. If wording and the book disagree, the book wins.
- **Copyright:** store catalog facts (names, numbers, dice, short effect
  lines). Paraphrase features. Never copy long prose or flavor tables.
  Each game's About text carries its license or trademark statement.
- PDFs are gitignored. Never commit them.
- Game data lives in backend fixtures `games/<game>/fixtures/*.json`
  (`core/fixtures/<game>/` until that game moves), loaded by `manage.py load_game_data`. Never put users' characters or user info in fixtures.
- Commit only when asked. Never push unless asked.

## Layout of a game

| Part | Where |
| --- | --- |
| Rules (pure Python) | `backend/app/games/<game>/domain/` (`src/config/<game>.js` frozen until that game's JS is deleted) |
| Store | `src/modules/<game>.js`, registered in `src/store.js` |
| Pages | `src/views/<game>/` (list, create, sheet), routes under `/<game>/…` in `src/router.js` |
| Game detection | `game()` in `src/App.vue` (route → game); `src/components/navigation/Nav.vue` tabs |
| Portal + About | `src/views/Home.vue` card, `src/views/About.vue` section |
| Backend | `games/<game>/` (models, services, serializers/views/urls) + `kernel/` (`core/`, `chargen/` until that game moves) |

Gamma World predates this layout: its pages are `src/components/charactersheets/`
and `createGWC/`, routes `/characters`, `/characters/:id`, `/create`.

## Looks (themes)

- `src/App.vue` has `looks` (gamma, mork, arc, clean). Each game remembers its own
  look in localStorage and starts in its own. The app root gets `.theme-<look>`.
- CSS per look: `src/assets/css/<look>-theme.css`, imported in `src/main.js`.
  Scope every rule under `.theme-<look>`.
- Every game's pages must read in **every** look. Colors come from variables
  (`--mb-yellow`, `--mb-box`, …) that each look overrides, not hard-coded hex.
  A pale box sets its own text color.
- Grid columns use `minmax(0, …fr)` so content can't squeeze neighbors.

## Gotchas

- Vuetify 1.5 with no `<v-app>`. Native `<select>` needs `:selected` per option.
- Auto-grow textareas on hidden tabs measure 0: use `v-tab-item lazy`.
- Roll results show where you rolled: `src/components/RollResult.vue`.

## Checks

```sh
cd frontend
npm test
npx vue-cli-service lint --no-fix         # 0 errors expected
cd ../backend/app && ../.venv/bin/python manage.py check && ../.venv/bin/python manage.py makemigrations --check --dry-run
../.venv/bin/python manage.py test
../.venv/bin/python -m unittest discover -s kernel/domain -t .   # domain, no DB
```

Dev servers: frontend on :8080, backend `manage.py runserver` on :8000.
Characters are test data during the rework and may be deleted. Never delete
user accounts. Tests use throwaway users.

## Shipping

"Commit and push" means:
1. `git-shipper`: branch, commit, open the PR.
2. `pr-reviewer` on that PR. One review is one round.
3. If the verdict is **needs changes**, run `pr-issue-resolver` on the PR, then
   `pr-reviewer` again. Keep going until it's **ready to merge**. If the
   resolver skips a finding as needing the user, stop and ask the user.
4. Stop after 5 rounds. If round 5 still says needs changes, don't run the
   resolver again. Tell the user the agents are going back and forth on the PR,
   and give the PR URL and the findings still open.
5. Tell the user the PR URL and the final verdict.

The user merges; never merge or push to `main`. Once they've merged, run
`git switch main && git pull --ff-only && git branch -d <branch>`. If `-d`
refuses (e.g. after a squash merge), ask before using `-D`.

Backlog batches: `atc_agent` lands merged PRs and lists tasks cleared to start
(at most 5 PRs and in-progress tasks at once, no shared files). Run each task in
its own worktree.

A backlog task (`planning/backlog.json`) flows: `atc_agent` clears it → its
owner agent builds it with tests and marks it done in its own PR → the shipping
loop above → after merge, `atc_agent` lands it and `qa-checker` walks what changed.
