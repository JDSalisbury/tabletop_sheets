"""Gamma World decks and personality: golden-vector replay plus branch tests
ported from omega.check.mjs and alpha.check.mjs."""
import copy
import inspect
import json
import unittest
from collections import Counter
from unittest import mock

from games.gamma_world.domain import decks as d
from games.gamma_world.domain import roleplay as r
from games.gamma_world.domain.tests.test_character import (
    VECTORS, fixed, load, paraphrased, rolls, snake)
from kernel.domain.dice import Dice

CARDS = {"$alpha": load("alpha_cards.json"), "$omega": load("omega_cards.json")}
# functions whose card argument a vector may give by name
BY_NAME = {"ownedFrom": "$omega", "readiedFrom": "$omega", "canSalvage": "$omega",
           "ownedAlpha": "$alpha"}
IN_SCOPE = (
    "uid deckOf collectionOf deckReady deckBlocker ownedFrom readiedFrom omegaCheck drawFromGM "
    "blindDraw rebuildDeck canSalvage gmDeck ownedAlpha blankAlpha drawAlpha fillAlpha "
    "fluxAlpha refreshAlpha randomPersonality"
).split()


# Where the book and the frozen JS differ (RF-133), by index in vectors.json
DIVERGES = {
    **dict.fromkeys(range(75, 81), "no blind draw from a deck under 7 cards (p.68)"),
    196: "a 7 card deck is not full, 7 is the minimum (p.66, 68)",
    197: "the Omega copy limit is on p.68",
    211: "an 8 card deck is ready (p.66, 68)",
    **dict.fromkeys(
        (238, 239, 254, 255, 256, 260, 261, 262, 263, 264, 265, *range(271, 278),
         537, 543, 555, 561),
        "only a readied GM card hides its name from the GM's deck (p.15)"),
}


def frozen_clock():
    """The vectors were recorded with Date.now() at 0."""
    return mock.patch.object(d.time, "time", return_value=0)


def resolve(fn, args):
    args = paraphrased(args)
    args = [CARDS.get(a, a) if isinstance(a, str) else a for a in args]
    if fn in BY_NAME:
        i = 1 if fn == "canSalvage" else 0
        if isinstance(args[i], str):
            args[i] = next(c for c in CARDS[BY_NAME[fn]] if c["name"] == args[i])
    if fn == "deckBlocker" and args[0] is None:  # argument left out
        args[0] = []
    return args


class VectorTest(unittest.TestCase):
    def test_every_vector(self):
        seen = Counter()
        for i, v in enumerate(VECTORS):
            fn = v["fn"]
            if fn not in IN_SCOPE:
                continue
            seen[fn] += 1
            with self.subTest(i=i, fn=fn):
                floats = iter(v["random"])
                args = resolve(fn, v["args"])
                kw = {}
                if fn == "drawAlpha" and len(args) == 4:
                    kw["gm_only"] = args.pop()["gmOnly"]
                elif fn == "refreshAlpha" and len(args) == 3:
                    kw["rebuild"] = args.pop()["rebuild"]
                f = getattr(r if fn == "randomPersonality" else d, snake(fn))
                if "dice" in inspect.signature(f).parameters:
                    kw["dice"] = Dice(lambda: next(floats))
                with frozen_clock():
                    out = f(*args, **kw)
                if i in DIVERGES:
                    self.assertNotEqual(json.loads(json.dumps(out, allow_nan=False)),
                                        paraphrased(v["out"]), "stale allowlist entry")
                    continue
                self.assertEqual(json.loads(json.dumps(out, allow_nan=False)),
                                 paraphrased(v["out"]))
                self.assertEqual(list(floats), [], "unconsumed floats")
        self.assertEqual(seen, Counter(v["fn"] for v in VECTORS if v["fn"] in IN_SCOPE))
        self.assertEqual(set(seen), set(IN_SCOPE))
        self.assertEqual(sum(seen.values()), 231)

    def test_constants(self):
        js = next(v["out"] for v in VECTORS if v["fn"] == "constants")
        # ALPHA_PAGE is 66 here, 67 in the JS: the copy limit is on p.66
        for module, name in ((d, "DECK_SIZE"), (d, "MAX_COPIES"), (r, "PERSONALITY")):
            with self.subTest(name):
                self.assertEqual(json.loads(json.dumps(getattr(module, name))), js[name])


def omega(i, name, salvage_level=None):
    return {"id": i, "name": name, "origin": "Xi", "slot": "Head", "salvage_level": salvage_level}


def seven():
    return [d.owned_from(omega(i, f"Card {i}"), True, dice=fixed(i / 100)) for i in range(7)]


ALPHA = [
    {"id": 1, "name": "Carapace", "energy": "Bio", "set": "Core starter"},
    {"id": 2, "name": "Phasing", "energy": "Dark", "set": "Core starter"},
    {"id": 3, "name": "Wings", "energy": "Bio", "set": "Booster"},
]


def alpha_deck():
    return [d.owned_alpha({"id": 10 + i, "name": f"A{i}"}, True, dice=fixed(i / 100))
            for i in range(7)]


def zero():
    return Dice(lambda: 0)


class OmegaTest(unittest.TestCase):
    def test_deck_is_at_least_seven_cards_p68(self):  # p.66, 68
        owned = seven()[:6] + [d.owned_from(omega(9, "Spare"), dice=fixed(0.9))]
        self.assertEqual((len(d.deck_of(owned)), len(d.collection_of(owned))), (6, 1))
        self.assertFalse(d.deck_ready(owned))
        self.assertEqual(d.deck_blocker(owned, "Card 0"), "")
        self.assertTrue(d.deck_ready(seven()))
        eight = seven() + [d.owned_from(omega(9, "Spare"), True, dice=fixed(0.9))]
        self.assertTrue(d.deck_ready(eight))
        self.assertEqual(d.deck_blocker(eight, "Anything"), "")
        self.assertIsNone(d.blind_draw(owned, dice=fixed()))  # six is no deck

    def test_two_copy_limit_p68(self):  # p.68
        two = [{"name": "Tangler", "in_deck": True}] * 2
        self.assertEqual(d.deck_blocker(two, "Tangler"), "No more than 2 copies of Tangler (p.68)")

    def test_omega_check_10_plus_p69(self):  # p.69
        self.assertEqual(d.omega_check(dice=rolls((10, 20))), {"roll": 10, "ownDeckAllowed": True})
        self.assertEqual(d.omega_check(dice=rolls((9, 20))), {"roll": 9, "ownDeckAllowed": False})

    def test_gm_draw_p69(self):  # p.69
        self.assertEqual(d.draw_from_gm([omega(1, "A"), omega(2, "B")], dice=fixed(0.6))["name"], "B")
        self.assertIsNone(d.draw_from_gm([], dice=fixed()))

    def test_blind_draw_and_rebuild_p69(self):  # p.69
        owned = seven()
        first = d.blind_draw(owned, dice=zero())
        after = [{**c, "drawn": True} if c is first else c for c in owned]
        self.assertNotEqual(d.blind_draw(after, dice=zero())["uid"], first["uid"])
        spent = [{**c, "drawn": True} for c in owned]
        self.assertIsNone(d.blind_draw(spent, dice=fixed()))
        rebuilt = d.rebuild_deck(spent, [d.readied_from(first, "deck", first["uid"])])
        self.assertEqual([c["uid"] for c in rebuilt if c["drawn"]], [first["uid"]])

    def test_readied_keeps_catalog_facts_p69(self):  # p.69
        self.assertEqual(d.readied_from(omega(5, "Tangler", 4), "gm"), {
            "name": "Tangler", "text": "", "used": False, "salvaged": False, "card_id": 5,
            "origin": "Xi", "slot": "Head", "salvage_level": 4, "source": "gm",
            "owned_uid": None})

    def test_salvage_level_p69(self):  # p.69
        self.assertFalse(d.can_salvage(3, {"salvage_level": 4}))
        self.assertTrue(d.can_salvage(3, {"salvage_level": 4}, 2))
        self.assertFalse(d.can_salvage(10, {"salvage_level": None}))


class AlphaTest(unittest.TestCase):
    def test_gm_deck_is_the_starter_set_p66(self):  # p.66
        self.assertEqual([c["id"] for c in d.gm_deck(ALPHA)], [1, 2])

    def test_gm_draw_skips_readied_p66(self):  # p.66
        got = d.draw_alpha([], ALPHA, [{"name": "Carapace", "source": "gm"}], dice=zero())["card"]
        self.assertEqual((got["name"], got["source"]), ("Phasing", "gm"))

    def test_full_deck_draws_your_own_p67(self):  # p.67
        got = d.draw_alpha(alpha_deck(), ALPHA, dice=zero())
        drawn = [c for c in got["owned"] if c["drawn"]]
        self.assertEqual((got["card"]["source"], got["card"]["owned_uid"]), ("deck", drawn[0]["uid"]))
        self.assertEqual(len(drawn), 1)

    def test_short_or_dry_deck_uses_gm_p66(self):  # p.66
        dry = [{**c, "drawn": True} for c in alpha_deck()]
        for owned in (alpha_deck()[:6], dry):
            self.assertEqual(d.draw_alpha(owned, ALPHA, dice=zero())["card"]["source"], "gm")

    def test_fill_only_empty_slots_p67(self):  # p.67
        kept = {**d.blank_alpha(), "name": "Kept"}
        got = d.fill_alpha([kept, d.blank_alpha(), d.blank_alpha()], alpha_deck(), ALPHA,
                           dice=zero())
        names = [c["name"] for c in got["cards"]]
        self.assertEqual(names, ["Kept", "A0", "A1"])
        self.assertEqual(sum(c["drawn"] for c in got["owned"]), 2)

    def test_flux_replaces_one_from_gm_p67(self):  # p.67
        hand = [{"name": "Kept"}, {"name": "A0"}, {"name": "A1"}]
        got = d.flux_alpha(hand, 1, alpha_deck(), ALPHA, dice=zero())
        self.assertEqual(([got[0], got[2]], got[1]["source"]), ([hand[0], hand[2]], "gm"))

    def test_extended_rest_returns_cards_p67(self):  # p.67
        spent = [{**c, "drawn": True} for c in alpha_deck()]
        self.assertFalse(any(c["drawn"] for c in d.rebuild_deck(spent)))
        two = [{"name": "X", "in_deck": True}] * 2
        self.assertIn("p.66", d.deck_blocker(two, "X", d.ALPHA_PAGE))

    def test_refresh_p67(self):  # p.67
        char = {"lvl": 4, "alpha_mutations": [{"name": "Carapace"}, {"name": "Phasing"}],
                "alpha_cards": [{**c, "drawn": True} for c in alpha_deck()]}
        got = d.refresh_alpha(char, ALPHA, dice=zero())
        self.assertEqual([c["source"] for c in got["alpha_mutations"]], ["gm", "gm"])
        ready = {**char, "alpha_cards": alpha_deck()}
        got = d.refresh_alpha(ready, ALPHA, dice=zero())
        self.assertEqual([c["source"] for c in got["alpha_mutations"]], ["deck", "deck"])
        got = d.refresh_alpha(ready, ALPHA, gm_only=True, dice=zero())  # p.67, step 4
        self.assertEqual([c["source"] for c in got["alpha_mutations"]], ["gm", "gm"])
        got = d.refresh_alpha(char, ALPHA, rebuild=True, gm_only=True, dice=zero())
        self.assertEqual([c["source"] for c in got["alpha_mutations"]], ["deck", "deck"])
        self.assertEqual(sum(c["drawn"] for c in got["alpha_cards"]), 2)


class GmDeckStateTest(unittest.TestCase):
    """GM boosters and discards (pp.66-67, 69)."""

    def test_boosters_join_the_gm_deck_p66(self):  # p.66
        self.assertEqual([c["id"] for c in d.gm_deck(ALPHA, [3])], [1, 2, 3])
        last = Dice(lambda: 0.999)
        self.assertEqual(d.draw_alpha([], ALPHA, dice=last)["card"]["card_id"], 2)
        for got in (d.draw_alpha([], ALPHA, boosters=[3], dice=last)["card"],
                    d.fill_alpha([d.blank_alpha()], [], ALPHA, boosters=[3], dice=last)["cards"][0],
                    d.flux_alpha([{}], 0, [], ALPHA, boosters=[3], dice=last)[0]):
            self.assertEqual(got["card_id"], 3)

    def test_draw_skips_discards_p67(self):  # p.67
        gone = {"alpha": [1], "omega": [9]}
        got = d.draw_alpha([], ALPHA, gm_discards=gone, dice=zero())
        self.assertEqual((got["card"]["card_id"], got["gm_discards"]), (2, gone))
        filled = d.fill_alpha([d.blank_alpha()], [], ALPHA, gm_discards=gone, dice=zero())
        self.assertEqual((filled["cards"][0]["card_id"], filled["gm_discards"]), (2, gone))
        deck = d.draw_alpha(alpha_deck(), ALPHA, gm_discards=gone, dice=zero())
        self.assertEqual(deck["gm_discards"], gone)

    def test_all_discarded_reshuffles_p15(self):  # p.15
        gone = {"alpha": [1, 2], "omega": [9]}
        back = {"alpha": [], "omega": [9]}
        got = d.draw_alpha([], ALPHA, gm_discards=gone, dice=zero())
        self.assertEqual((got["card"]["card_id"], got["gm_discards"]), (1, back))
        got = d.draw_alpha([], ALPHA, [{"name": "Carapace", "source": "gm"}], gm_discards=gone,
                           dice=zero())
        self.assertEqual((got["card"]["card_id"], got["gm_discards"]), (2, back))
        got = d.fill_alpha([d.blank_alpha(), d.blank_alpha()], [], ALPHA, gm_discards=gone,
                           dice=zero())
        self.assertEqual(([c["card_id"] for c in got["cards"]], got["gm_discards"]), ([1, 2], back))
        got = d.flux_alpha([{}], 0, [], ALPHA, gm_discards=gone, dice=zero())
        self.assertEqual((got["cards"][0]["card_id"], got["gm_discards"]), (1, back))
        got = d.refresh_alpha({"lvl": 1, "gm_discards": gone, "alpha_mutations": []}, ALPHA,
                              dice=zero())
        self.assertEqual((got["alpha_mutations"][0]["card_id"], got["gm_discards"]), (1, back))

    def test_all_readied_is_refused(self):  # user ruling Q18
        readied = [{"name": n, "source": "gm"} for n in ("Carapace", "Phasing")]
        self.assertIsNone(d.draw_alpha([], ALPHA, readied, dice=zero())["card"])
        deck = [omega(1, "A"), omega(2, "B")]
        held = [{"name": n, "source": "gm"} for n in "AB"]
        self.assertEqual(d.draw_from_gm(deck, held[:1], dice=zero())["id"], 2)
        self.assertIsNone(d.draw_from_gm(deck, held, dice=zero()))

    def test_only_gm_copies_hide_a_name_p15(self):  # p.15: the decks are kept apart
        mine = [{"name": "Carapace", "source": "deck"}, {"name": "A", "source": "collection"}]
        self.assertEqual(d.draw_alpha([], ALPHA, mine, dice=zero())["card"]["name"], "Carapace")
        self.assertEqual(d.draw_from_gm([omega(1, "A")], mine, dice=zero())["name"], "A")

    def test_discharged_item_is_not_readied_p69(self):  # p.69, step 4
        spent = [{"name": "A", "source": "gm", "discharged": True}]
        self.assertEqual(d.draw_from_gm([omega(1, "A")], spent, dice=zero())["id"], 1)
        kept = [{**spent[0], "discharged": False}]
        self.assertIsNone(d.draw_from_gm([omega(1, "A")], kept, dice=zero()))

    def test_only_gm_cards_are_recorded_p67(self):  # p.67
        cards = [{"source": "gm", "card_id": 1}, {"source": "deck", "card_id": 2},
                 {"source": "gm", "card_id": None}, None, d.blank_alpha(),
                 {"source": "gm", "card_id": 1}]
        self.assertEqual(d.discard_gm_alpha({}, cards), {"alpha": [1]})
        self.assertEqual(d.discard_gm_alpha({"alpha": [1], "omega": [4]}, cards),
                         {"alpha": [1], "omega": [4]})

    def test_flux_discards_the_gm_card_p67(self):  # p.67, step 5
        hand = [{"name": "Carapace", "source": "gm", "card_id": 1}]
        got = d.flux_alpha(hand, 0, [], ALPHA, gm_discards={}, dice=zero())
        self.assertEqual((got["cards"][0]["card_id"], got["gm_discards"]), (2, {"alpha": [1]}))
        for index, catalog in ((5, []), (-1, ALPHA), (0, [])):
            got = d.flux_alpha(hand, index, [], catalog, gm_discards={}, dice=zero())
            self.assertEqual(got, {"cards": hand, "gm_discards": {}})

    def test_refresh_discards_then_draws_p67(self):  # p.67, step 4
        char = {"lvl": 1, "gm_discards": {"omega": [9]}, "gm_alpha_boosters": [3],
                "alpha_mutations": [{"name": "Carapace", "source": "gm", "card_id": 1}]}
        got = d.refresh_alpha(char, ALPHA, dice=zero())
        self.assertEqual(got["alpha_mutations"][0]["card_id"], 2)
        self.assertEqual(got["gm_discards"], {"omega": [9], "alpha": [1]})
        got = d.refresh_alpha(char, ALPHA, dice=Dice(lambda: 0.999))
        self.assertEqual(got["alpha_mutations"][0]["card_id"], 3)
        empty = d.refresh_alpha({**char, "gm_discards": None}, ALPHA, dice=zero())
        self.assertEqual(empty["gm_discards"], {"alpha": [1]})
        self.assertNotIn("gm_discards", d.refresh_alpha({"lvl": 1}, ALPHA, dice=zero()))

    def test_keep_card_is_not_discarded_p33(self):  # p.33
        from games.gamma_world.domain.character import UBER_FEATURES
        kept = {"name": "Phasing", "source": "gm", "card_id": 2, "keep": True}
        char = {"lvl": 10, "uber_feature": UBER_FEATURES[2], "gm_discards": {},
                "alpha_mutations": [{"name": "Carapace", "source": "gm", "card_id": 1}, kept]}
        big = [{"id": i, "name": f"C{i}", "set": "Core starter"} for i in range(3, 13)]  # no reshuffle
        got = d.refresh_alpha(char, ALPHA + big, dice=zero())
        self.assertEqual(got["gm_discards"], {"alpha": [1]})

    def test_rebuild_returns_gm_alpha_cards_p67(self):  # p.67, step 6
        char = {"lvl": 1, "gm_discards": {"alpha": [1], "omega": [9]},
                "alpha_mutations": [{"name": "Phasing", "source": "gm", "card_id": 2}]}
        got = d.refresh_alpha(char, ALPHA, rebuild=True, dice=zero())
        self.assertEqual(got["gm_discards"], {"alpha": [], "omega": [9]})
        self.assertEqual(got["alpha_mutations"][0]["card_id"], 1)

    def test_omega_discards_and_rebuild_p69(self):  # p.69
        deck = [omega(1, "A"), omega(2, "B")]
        gone = {"alpha": [3], "omega": [1]}
        got = d.draw_from_gm(deck, gm_discards=gone, dice=zero())
        self.assertEqual((got["card"]["id"], got["gm_discards"]), (2, gone))
        got = d.draw_from_gm(deck, gm_discards={"alpha": [3], "omega": [1, 2]}, dice=zero())  # p.15
        self.assertEqual((got["card"]["id"], got["gm_discards"]), (1, {"alpha": [3], "omega": []}))
        self.assertEqual(d.rebuild_gm_omega({"alpha": [3], "omega": [1]}),
                         {"alpha": [3], "omega": []})
        self.assertEqual(d.rebuild_gm_omega(None), {"omega": []})


class TwoPossibilitiesTest(unittest.TestCase):
    """A Doppelganger draws two Alpha cards and keeps one (p.38)."""

    def test_two_from_your_deck_p38(self):
        owned = alpha_deck()
        got = d.draw_alpha(owned, ALPHA, two=True, dice=zero())
        self.assertEqual([(c["name"], c["source"]) for c in got["cards"]],
                         [("A0", "deck"), ("A1", "deck")])
        self.assertEqual(got["owned"], owned)  # nothing is drawn until the pick
        gone = {"alpha": [1]}
        got = d.draw_alpha(owned, ALPHA, gm_discards=gone, two=True, dice=zero())
        self.assertEqual(got["gm_discards"], gone)

    def test_refresh_without_fill_only_discards_p38(self):
        owned = alpha_deck()  # once: card ids come from the current millisecond
        char = {"lvl": 1, "alpha_mutations": [{"name": "x"}], "alpha_cards": owned}
        before = copy.deepcopy(owned)
        got = d.refresh_alpha(char, ALPHA, fill=False, dice=fixed())
        self.assertEqual(got, {"alpha_mutations": [d.blank_alpha()],
                               "alpha_cards": before})
        self.assertEqual(owned, before)  # the input is left alone

    def test_keep_readies_one_and_bottoms_the_other_p38(self):
        owned = alpha_deck()
        first, second = d.draw_alpha(owned, ALPHA, two=True, dice=zero())["cards"]
        got = d.keep_alpha(owned, second, first)
        self.assertEqual(got["card"], second)
        self.assertEqual([c["drawn"] for c in got["owned"]], [False, True] + [False] * 5)
        self.assertEqual([c.get("bottom") for c in got["owned"]], [1] + [None] * 6)
        self.assertNotIn("bottom", owned[0])  # the input is left alone
        # the bottom card waits for the rest of the deck
        self.assertEqual(d.draw_alpha(got["owned"], ALPHA, dice=zero())["card"]["name"], "A2")

    def test_bottom_cards_come_up_in_the_order_put_there_p38(self):
        owned = [{**c, "drawn": i > 1} for i, c in enumerate(alpha_deck())]
        owned[0]["bottom"], owned[1]["bottom"] = 2, 1
        self.assertEqual(d.draw_alpha(owned, ALPHA, dice=zero())["card"]["name"], "A1")
        got = d.draw_alpha(owned, ALPHA, two=True, dice=zero())
        self.assertEqual([c["name"] for c in got["cards"]], ["A1", "A0"])
        kept = d.keep_alpha(owned, *got["cards"])["owned"]
        self.assertNotIn("bottom", kept[1])
        self.assertEqual(kept[0]["bottom"], 3)

    def test_rebuild_shuffles_the_bottom_away_p67(self):  # p.67, step 6
        owned = [{**alpha_deck()[0], "bottom": 1}]
        self.assertNotIn("bottom", d.rebuild_deck(owned)[0])

    def test_junk_bottom_is_ignored(self):
        owned = [{**c, "bottom": "x"} for c in alpha_deck()]
        self.assertEqual(d.draw_alpha(owned, ALPHA, dice=zero())["card"]["name"], "A0")

    def test_last_card_of_your_deck_is_one_candidate(self):  # book silent
        owned = [{**c, "drawn": i > 0} for i, c in enumerate(alpha_deck())]
        got = d.draw_alpha(owned, ALPHA, two=True, dice=zero())
        self.assertEqual([c["name"] for c in got["cards"]], ["A0"])
        kept = d.keep_alpha(owned, got["cards"][0])["owned"]
        self.assertTrue(all(c["drawn"] for c in kept))

    def test_two_from_the_gm_deck_p38(self):
        owned = alpha_deck()
        got = d.draw_alpha(owned, ALPHA, gm_only=True, two=True, dice=zero())
        self.assertEqual([(c["card_id"], c["source"]) for c in got["cards"]],
                         [(1, "gm"), (2, "gm")])
        self.assertEqual(d.keep_alpha(owned, *got["cards"])["owned"], owned)

    def test_gm_reshuffles_for_the_second_card_p15(self):  # p.15
        got = d.draw_alpha([], ALPHA, gm_discards={"alpha": [1], "omega": [9]}, two=True,
                           dice=zero())
        self.assertEqual(([c["card_id"] for c in got["cards"]], got["gm_discards"]),
                         ([2, 1], {"alpha": [], "omega": [9]}))
        got = d.draw_alpha([], ALPHA, gm_discards={"alpha": [1, 2]}, two=True, dice=zero())
        self.assertEqual(([c["card_id"] for c in got["cards"]], got["gm_discards"]),
                         ([1, 2], {"alpha": []}))

    def test_gm_deck_that_cannot_give_two(self):  # book silent; user ruling Q18
        held = [{"name": "Carapace", "source": "gm"}]
        gone = {"alpha": [1]}  # the readied card's own id: no reshuffle for it
        got = d.draw_alpha([], ALPHA, held, gm_discards=gone, two=True, dice=zero())
        self.assertEqual(([c["name"] for c in got["cards"]], got["gm_discards"]),
                         (["Phasing"], gone))
        held.append({"name": "Phasing", "source": "gm"})
        self.assertEqual(d.draw_alpha([], ALPHA, held, two=True, dice=fixed())["cards"], [])


class TodaysBehaviorTest(unittest.TestCase):
    """What the JS does with odd or missing values, each confirmed with node."""

    def test_flux_past_the_end_leaves_holes(self):
        got = d.flux_alpha([{"name": "x"}], 3, [], ALPHA, dice=zero())
        self.assertEqual((len(got), got[1], got[2], got[3]["source"]), (4, None, None, "gm"))
        self.assertEqual(d.flux_alpha([{"name": "x"}], -1, [], ALPHA, dice=zero()), [{"name": "x"}])

    def test_missing_keys_are_dropped(self):
        with frozen_clock():
            self.assertEqual(d.owned_from({}, dice=zero()),
                             {"uid": "00", "in_deck": False, "drawn": False})
        got = d.draw_alpha([], [{"set": "Core starter"}], dice=zero())["card"]
        self.assertNotIn("name", got)
        self.assertFalse(d.can_salvage(10, {}))

    def test_uid_starts_with_the_time(self):
        with mock.patch.object(d.time, "time", return_value=1.0):
            self.assertEqual(d.uid(dice=zero()), "rs0")  # 1000 ms

    def test_type_errors(self):
        for call in (lambda: d.deck_of(None), lambda: d.draw_from_gm(None, dice=fixed()),
                     lambda: d.refresh_alpha(None, [], dice=fixed())):
            with self.assertRaises(TypeError):
                call()


class PersonalityTest(unittest.TestCase):
    def test_two_or_three_answers_p64(self):  # p.64
        low = r.random_personality(dice=Dice(lambda: 0))
        high = r.random_personality(dice=Dice(lambda: 0.999))
        self.assertEqual((len(low), len(high)), (2, 3))
        answers = {q["key"]: q["answers"] for q in r.PERSONALITY}
        for key, answer in high.items():
            self.assertIn(answer, answers[key])


if __name__ == "__main__":
    unittest.main()
