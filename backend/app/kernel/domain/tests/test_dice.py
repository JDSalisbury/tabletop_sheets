import unittest

from kernel.domain.dice import Dice, signed


def replay(floats):
    it = iter(floats)
    return Dice(lambda: next(it))


class DieTest(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(replay([0.0]).die(6), 1)
        self.assertEqual(replay([0.9999]).die(6), 6)
        self.assertEqual(replay([0.5]).die(20), 11)

    def test_nd_and_rolled(self):
        d = replay([0.0, 0.5, 0.9999])
        self.assertEqual(d.nd(3, 6), 1 + 4 + 6)
        self.assertEqual(d.rolled, [1, 4, 6])

    def test_pick(self):
        self.assertEqual(replay([0.0]).pick(["a", "b", "c"]), "a")
        self.assertEqual(replay([0.5]).pick(["a", "b", "c"]), "b")
        self.assertEqual(replay([0.9999]).pick(["a", "b", "c"]), "c")

    def test_default_random_in_bounds(self):
        d = Dice()
        self.assertTrue(all(1 <= d.die(4) <= 4 for _ in range(200)))


class RollTest(unittest.TestCase):
    # every form the Mork Borg fixtures use, plus the "66+d6" flat form
    def test_forms(self):
        cases = [
            ("d2", [0.5], 2),
            ("d4", [0.0], 1),
            ("d6", [0.9999], 6),
            ("d8", [0.5], 5),
            ("d10", [0.0], 1),
            ("3d6+2", [0.0, 0.0, 0.0], 5),
            ("3d6-2", [0.0, 0.0, 0.0], 1),
            ("3d6-1", [0.9999] * 3, 17),
            ("1d6x10", [0.5], 40),
            ("2d6x10", [0.0, 0.9999], 70),
            ("3d6x10", [0.0] * 3, 30),
            ("4d6x10", [0.0] * 4, 40),
            ("66+d6", [0.0], 67),
            (" D6 ", [0.0], 1),
        ]
        for expr, floats, want in cases:
            with self.subTest(expr=expr):
                self.assertEqual(replay(floats).roll(expr), want)

    def test_not_dice(self):
        d = replay([])
        self.assertEqual(d.roll("7"), 7)
        self.assertEqual(d.roll("d4 damage"), 0)
        self.assertEqual(d.roll(""), 0)
        for expr, want in [("nan", 0), ("inf", 0), ("1_000", 0), ("0x10", 16),
                           ("0b1", 1), ("0o7", 7), ("d٦", 0), ("1e999", 0)]:
            with self.subTest(expr=expr):
                self.assertEqual(d.roll(expr), want)
        self.assertEqual(d.rolled, [])

    def test_replay_consumes_exactly(self):
        floats = [0.1, 0.2, 0.3, 0.4, 0.5]
        consumed = []

        def rnd():
            consumed.append(floats[len(consumed)])
            return consumed[-1]

        d = Dice(rnd)
        d.roll("3d6+2")
        d.roll("2d6x10")
        self.assertEqual(consumed, floats)
        self.assertEqual(len(d.rolled), 5)


class SignedTest(unittest.TestCase):
    def test_signed(self):
        self.assertEqual(signed(2), "+2")
        self.assertEqual(signed(0), "+0")
        self.assertEqual(signed(-3), "-3")
