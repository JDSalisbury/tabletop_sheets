"""Stocks the gear catalog from the Gamma World Rulebook.

Armor and weapon examples: p.73. Weapons table: p.74. Other gear, kits and
the Starting Gear table: pp.75-76. Ancient Junk table: p.81.

The book names example weapons per category but doesn't say which hand
count each uses; those assignments are marked "(hands: our call)".
"""
from django.db import migrations

ARMOR = [
    # (name, armor_type, ac_bonus)
    ("Leather duster", "light", 3),
    ("Umpire's padding sewn with chain links", "light", 3),
    ("Steel-belted radial shoulder pads and straps", "light", 3),
    ("Half a Kevlar vest", "light", 3),
    ("Riot gear", "heavy", 7),
    ("Museum plate armor", "heavy", 7),
    ("Coveralls sewn with pots and pans", "heavy", 7),
    ("Mechanic's overalls stuffed with lucky Bibles", "heavy", 7),
    ("Yield sign with leather straps", "shield", 1),
    ("Chunk of winter tire with a handle", "shield", 1),
    ("Snowboard with straps", "shield", 1),
]

ARMOR_TEXT = {
    "light": "Light armor: +3 armor bonus to AC; you still add your Dexterity or Intelligence modifier to AC.",
    "heavy": "Heavy armor: +7 armor bonus to AC; you don't add Dexterity or Intelligence to AC and your speed drops by 1.",
    "shield": "Shield: +1 shield bonus to AC. Takes one hand.",
}

WEAPONS = [
    # (name, weapon_category) -- book examples, p.73
    ("Pair of scissors", "light-melee-1h"),
    ("Bowie knife", "light-melee-1h"),
    ("Short length of rebar", "light-melee-1h"),
    ("Machete", "light-melee-1h"),
    ("Louisville slugger", "light-melee-2h"),
    ("Souvenir katana", "light-melee-2h"),
    ("Board with a nail in it", "heavy-melee-1h"),
    ("Iron", "heavy-melee-1h"),
    ("Sledgehammer", "heavy-melee-2h"),
    ("I-beam", "heavy-melee-2h"),
    ("Speed limit sign (with post)", "heavy-melee-2h"),
    ("Parking meter", "heavy-melee-2h"),
    ("Television", "heavy-melee-2h"),
    ("Chain saw", "heavy-melee-2h"),
    ("Thrown knife", "light-ranged-1h"),
    ("Dart", "light-ranged-1h"),
    ("Makeshift sling", "light-ranged-1h"),
    ("Icicle", "light-ranged-1h"),
    ("Replica shuriken", "light-ranged-1h"),
    ("Aluminum compound bow", "light-ranged-2h"),
    ("Glock", "light-ranged-1h-gun"),
    ("Baretta", "light-ranged-1h-gun"),
    ("Assault rifle", "light-ranged-2h-gun"),
    ("Hunting rifle", "light-ranged-2h-gun"),
    ("Thrown hand axe", "heavy-ranged-1h"),
    ("Sizable rock", "heavy-ranged-1h"),
    ("Table saw blade", "heavy-ranged-1h"),
    ("Bowling ball", "heavy-ranged-2h"),
    ("Potato gun", "heavy-ranged-2h"),
    ("Olympic hammer", "heavy-ranged-2h"),
    (".45 magnum", "heavy-ranged-1h-gun"),
    ("Shotgun", "heavy-ranged-2h-gun"),
    ("Small but portable autocannon", "heavy-ranged-2h-gun"),
]

# Weapons table (p.74): category -> (label, ability, accuracy, damage, range)
WEAPON_TABLE = {
    "light-melee-1h": ("Light melee, one-handed", "Dex/Int", 3, "1d8", ""),
    "light-melee-2h": ("Light melee, two-handed", "Dex/Int", 3, "1d12", ""),
    "heavy-melee-1h": ("Heavy melee, one-handed", "Str/Con", 2, "1d10", ""),
    "heavy-melee-2h": ("Heavy melee, two-handed", "Str/Con", 2, "2d8", ""),
    "light-ranged-1h": ("Light ranged, one-handed", "Dex/Int", 3, "1d8", "5 squares"),
    "light-ranged-1h-gun": ("Light gun, one-handed", "Dex/Int", 4, "1d8", "10 squares"),
    "light-ranged-2h": ("Light ranged, two-handed", "Dex/Int", 3, "1d12", "10 squares"),
    "light-ranged-2h-gun": ("Light gun, two-handed", "Dex/Int", 4, "1d12", "20 squares"),
    "heavy-ranged-1h": ("Heavy ranged, one-handed", "Str/Con", 2, "1d10", "5 squares"),
    "heavy-ranged-1h-gun": ("Heavy gun, one-handed", "Str/Con", 2, "2d6", "10 squares"),
    "heavy-ranged-2h": ("Heavy ranged, two-handed", "Str/Con", 2, "2d8", "10 squares"),
    "heavy-ranged-2h-gun": ("Heavy gun, two-handed", "Str/Con", 2, "2d10", "20 squares"),
}

KITS = [
    ("Explorer's kit", ["Backpack", "Bedroll", "Canteen", "Flint and steel", "Rations, trail", "Rope (100 ft.)"]),
    ("Climber's kit", ["Grappling hook", "Hammer", "Pitons (10)", "Rappelling harness", "Rope (100 ft.)"]),
]

GEAR = [
    # (name, description) -- Other Gear, p.76
    ("Backpack", "Empty... but not for long."),
    ("Bedroll", ""),
    ("Canteen", "Holds 1/2 gallon of water (1 lb. empty)."),
    ("Flint and steel", ""),
    ("Rations, trail", "Enough for 10 days. Not yummy."),
    ("Rope (100 ft.)", ""),
    ("Grappling hook", "You can throw it one-half your Strength in squares."),
    ("Hammer", ""),
    ("Pitons (10)", ""),
    ("Rappelling harness", ""),
    ("Binoculars", "+5 to Perception checks to observe distant details."),
    ("Canoe", "Capacity 600 lb.; speed 3 mph."),
    ("Computer, laptop", "You'll think of ways to use it."),
    ("Duct tape", "You'll think of ways to use it."),
    ("Flashlight, heavy", "Creates a zone of illumination in a close blast 20."),
    ("Fuel, 1 gallon", ""),
    ("Generator", "Provides power. Runs 8 hours on 1 gallon of fuel."),
    ("Horse, draft", "Can pull a wagon at 3 mph."),
    ("Horse, riding", "Averages 5 mph overland. Includes riding gear. You grant combat advantage to all enemies while you're on the horse. The horse has 10 for all defenses, 10 hit points, and speed 10."),
    ("Keelboat", "Capacity 10 tons; speed 2 mph; requires a crew of at least 4."),
    ("Lantern", "Illuminates a 10-square radius."),
    ("Lamp oil", "8 hours of lantern fuel."),
    ("Night vision goggles", "Gain darkvision 10 but take a -5 penalty to Perception checks."),
    ("Radio cell phone", "Range 1 mile."),
    ("Tent", "Big enough for two. Three if you're friendly."),
    ("Truck, pickup", "Averages 45 mph overland, 60 mph in ideal conditions. 10 mpg, capacity 2,500 lb. Seats three in front, six in back."),
    ("Wagon", "Capacity 1 ton."),
    ("Water purifier", "Purifies 1/2 gallon of water in 10 minutes."),
]

# Starting Gear table (p.75): d20 -> (catalog item name, quantity).
# 1 = roll twice on Ancient Junk, 20 = roll twice (handled by the app).
STARTING = {
    2: ("Climber's kit", 1),
    3: ("Canoe", 1),
    4: ("Keelboat", 1),
    5: ("Lantern", 1),  # with 8 hours of lamp oil
    6: ("Horse, draft", 1),  # no wagon
    7: ("Horse, riding", 1),
    8: ("Tent", 1),
    9: ("Wagon", 1),
    10: ("Binoculars", 1),
    11: ("Computer, laptop", 1),
    12: ("Duct tape", 1),
    13: ("Flashlight, heavy", 1),
    14: ("Fuel, 1 gallon", 5),
    15: ("Generator", 1),  # 8 hours of fuel
    16: ("Night vision goggles", 1),
    17: ("Radio cell phone", 1),
    18: ("Truck, pickup", 1),
    19: ("Water purifier", 1),  # water not included
}

JUNK = [
    "15-inch computer monitor", "20-lb. dumbbell", "Punching bag", "Bike helmet", "Day-glow vest",
    "Exercise treadmill", "Cell phone", "Ashtray", "Electric blender", "Hearing aid",
    "Coloring book", "Camera flash cube", "Portable table saw", "Toy gun", "Vacuum cleaner",
    "Remote control", "Tin of sardines", "Inflatable kiddie pool", "Nose-hair clipper", "Electric razor",
    "Green plastic soldiers", "Board game", "Bag of hard candy", "Kaleidoscope", "Slide projector",
    "Toy dump truck", "Corporate logo T-shirt", "Jug of maple syrup", "Earphones", "Mini fridge",
    "Pack of antacid tablets", "Taxi mileage meter", "Umbrella", "Webcam", "Wireless keyboard",
    "Bottle of nail polish", "Swim goggles", "Deck of cards", "LED light bulb", "Laptop computer",
    "Electric toothbrush", "Garage-door opener", "Bottle of hand lotion", "Butane lighter", "Bike lock",
    "Golf club (9 iron or your choice)", "Foosball table", "Interface cable", "Digital thermometer", "Pogo stick",
    "Stapler", "Tennis racket", "Plastic water bottle", "Camera lens", "Cordless drill",
    "Cell-phone earpiece", "String of holiday lights", "Water-bubble level", "Croquet set", "Sci-fi serial on DVD",
    "Radar detector", "Wristwatch", "Wireless router", "Saxophone", "Violin",
    "Glue (white)", "DVD player", "Box of cake mix", "Eyeglasses", "Gas grill",
    "Printer/scanner", "Skateboard", "Socket wrench set", "Individually wrapped creme-filled yellow sponge cake", "Cellophane tape",
    "Electric blanket", "Electric fan", "Inflatable life vest", "Nail clippers", "Baby car seat",
    "Tweezers and nail file", "Windshield scraper", "Cordless mouse", "Digital camera", "Clock radio",
    "Subwoofer", "Tire-pressure gauge", "Exercise bike", "Construction hazard light", "Digital photo frame",
    "Pack of crayons", "Smoke detector", "8 GB RAM stick", "Air compressor", "Camcorder",
    "Car stereo", "Ceiling fan", "Ammo", "Stocking cap", "Weed whacker",
]


def seed(apps, schema_editor):
    Item = apps.get_model("core", "CatalogItem")

    def put(name, kind, **fields):
        Item.objects.update_or_create(name=name, kind=kind, defaults=fields)

    for name, armor_type, bonus in ARMOR:
        put(name, "armor", armor_type=armor_type, ac_bonus=bonus, page=73,
            description=ARMOR_TEXT[armor_type])

    for name, category in WEAPONS:
        label, ability, acc, dice, rng = WEAPON_TABLE[category]
        ammo = " Requires ammunition." if "gun" in category else ""
        put(name, "weapon", weapon_category=category, page=74,
            description=f"{label}: {ability}, +{acc} accuracy, {dice} damage"
                        f"{', range ' + rng if rng else ''}.{ammo} (hands: our call)")

    for name, contents in KITS:
        put(name, "kit", contents=contents, page=76, description="Includes the items under this entry.")

    for name, description in GEAR:
        put(name, "gear", description=description, page=76)

    for roll, (name, qty) in STARTING.items():
        Item.objects.filter(name=name, kind__in=["gear", "kit"]).update(
            starting_roll=roll, quantity=qty)

    for i, name in enumerate(JUNK):
        tens, ones = divmod(i, 10)
        put(name, "junk", junk_roll=f"{tens + 1}-{ones + 1}", page=81)


def unseed(apps, schema_editor):
    apps.get_model("core", "CatalogItem").objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0011_catalog"),
    ]

    operations = [migrations.RunPython(seed, unseed)]
