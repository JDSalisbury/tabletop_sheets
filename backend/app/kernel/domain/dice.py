"""Shared dice for every game's domain. Pure Python, no Django.

Each method consumes random() exactly as the JS helpers do, so a recorded
float sequence replays identically (golden vectors).
"""
import math
import random as _random
import re


def signed(n):
    return f"+{n}" if n >= 0 else f"{n}"


_DEC = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?", re.ASCII)
_RADIX = re.compile(r"0(x[0-9a-f]+|b[01]+|o[0-7]+)", re.ASCII)


def _number(s):
    # JS `Number(s) || 0`: ASCII decimal/exponent or 0x/0b/0o, else 0
    if _RADIX.fullmatch(s):
        return int(s, 0)
    if not _DEC.fullmatch(s):
        return 0
    f = float(s)
    # Deliberate divergence: JS gives Infinity for "1e999"; the server never rolls infinite.
    if not math.isfinite(f):
        return 0
    return int(f) if f.is_integer() else f


class Dice:
    def __init__(self, random=_random.random):
        self.random = random
        self.rolled = []  # every face rolled, so a command can return them

    def die(self, sides):
        face = math.floor(self.random() * sides) + 1
        self.rolled.append(face)
        return face

    def nd(self, n, sides):
        return sum(self.die(sides) for _ in range(n))

    def pick(self, items):
        return items[math.floor(self.random() * len(items))]

    # "d4", "3d6+2", "2d6x10", "66+d6" -> a total (port of morkborg.js roll)
    def roll(self, expr):
        s = re.sub(r"\s", "", str(expr)).lower()
        flat = re.fullmatch(r"(\d+)\+(.+)", s, re.ASCII)
        if flat:
            return int(flat[1]) + self.roll(flat[2])
        m = re.fullmatch(r"(\d*)d(\d+)(?:x(\d+))?([+-]\d+)?", s, re.ASCII)
        if not m:
            return _number(s)
        total = self.nd(int(m[1] or 0) or 1, int(m[2]))
        return total * (int(m[3] or 0) or 1) + int(m[4] or 0)
