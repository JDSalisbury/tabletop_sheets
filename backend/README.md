## Gamma World Character Generator

```
User Logs in.
	- Can view Characters or create new.

Create Char
	user presented with three choices.
	user pics choice and that creates the character
		- then asked to roll stats?

View all Character sheets
    Selecting Char goes into Character sheet details
	- this view shows stats.
	- Note like area for inventory
	- can roll weapon attacks here
	- can lvl character and get new choices when at certain lvls. Other choices become available after going
			over.
```

## Game data

Game reference data (Gamma World origins, gear and cards; Mörk Borg classes,
items, scrolls and random tables) lives in
`app/games/<game>/fixtures/*.json`, one folder per game. It never includes
users or their characters.

```sh
python manage.py migrate
python manage.py load_game_data   # safe to re-run
```

Docker runs both on startup. After changing game data in the database,
re-export the table you changed, e.g.:

```sh
python manage.py dumpdata gamma_world.alphacard --indent 2 -o games/gamma_world/fixtures/alpha_cards.json
```

Rulebook PDFs stay local (`*.pdf` is gitignored).
