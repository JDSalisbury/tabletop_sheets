"""Gamma World personality roll, ported from the frozen roleplay.js. Pure Python,
no Django. The portrait prompt and its placeholders stay in the frontend.
"""
from kernel.domain.dice import Dice

PERSONALITY = (  # p.64
    {
        "key": "trust",
        "question": "How trusting are you?",
        "answers": ("Gullible", "Open-minded", "Skeptical", "Suspicious", "Obstinate"),
    },
    {
        "key": "outlook",
        "question": "What is your outlook at the start of each day?",
        "answers": ("Hopeful", "Enthusiastic", "Self-assured", "Grim", "Self-doubting"),
    },
    {
        "key": "decisions",
        "question": "What kind of decision maker are you?",
        "answers": ("Forceful", "Adaptable", "Timid", "Easygoing", "Impatient"),
    },
    {
        "key": "rules",
        "question": "How conscientious are you about following rules?",
        "answers": ("Scrupulous", "Pragmatic", "Dutiful", "Flexible", "Scofflaw"),
    },
    {
        "key": "empathy",
        "question": "How empathetic are you?",
        "answers": ("Kind", "Hard-hearted", "Charitable", "Oblivious", "Thieving"),
    },
    {
        "key": "courage",
        "question": "How courageous are you while under fire?",
        "answers": ("Cautious", "Daring", "Fearful", "Reckless", "Fierce"),
    },
)


def _v8_shuffle(items, dice):
    """[...items].sort(() => random() - 0.5), consuming floats as V8 does for a
    short array: find the leading run, then binary-insert the rest. "Less than"
    is a float under 0.5; the compared values never matter."""
    a = list(items)
    if len(a) < 2:
        return a

    def less():
        return dice.random() < 0.5

    descending = less()
    run = 2
    while run < len(a) and less() == descending:
        run += 1
    if descending:
        a[:run] = a[:run][::-1]
    for start in range(run, len(a)):
        pivot = a.pop(start)
        left, right = 0, start
        while left < right:
            mid = (left + right) // 2
            if less():
                right = mid
            else:
                left = mid + 1
        a.insert(left, pivot)
    return a


def random_personality(*, dice: Dice):
    """Answers two or three of the six questions at random (p.64)."""
    shuffled = _v8_shuffle(PERSONALITY, dice)
    count = dice.pick((2, 3))
    return {q["key"]: dice.pick(q["answers"]) for q in shuffled[:count]}
