"""Seeds the Omega Tech card checklist.

Source: "Gamma World: Omega Tech By Salvage Level", One Inch Square
(https://oneinchsquare.net/2010/11/25/gamma-world-omega-tech-by-salvage-level/).
Catalog facts only (name, tech origin, slot, salvage level, set, rarity,
card number). Card rules text isn't stored; players paste it from their
own cards.
"""
import csv
import io

from django.db import migrations

CARDS = """name,origin,slot,salvage_level,set,rarity,number
Electro-Flail,Ishtar,1-Hand Melee,2,Core starter,Starter,42
Mk 1 Laser Pistol,Ishtar,1-Hand Ranged,2,Core starter,Starter,45
Mk 1 Power Armor,Ishtar,Armor: Heavy,2,Core starter,Starter,46
Freeze Ray,Area 52,2-Hand Ranged,2,Core starter,Starter,68
Force Pike,Area 52,2-Hand Melee,2,Core starter,Starter,69
Fizz Neurojack,Ishtar,Neck,2,Booster,Common,10
Inertial Armor,Area 52,Armor: Light,2,Booster,Common,26
Duralloy Shield,Ishtar,Arms (Shield),2,Booster,Common,31
Cerametal Armor,Xi,Armor: Heavy,2,Booster,Common,36
Stun Whip,Area 52,1-Hand Melee,2,Booster,Uncommon,61
Autodoc,Area 52,Waist,2,Booster,Uncommon,62
Photonic Spear,Ishtar,2-Hand Melee,2,Booster,Uncommon,68
Repeating Gauss Rifle,Ishtar,2-Hand Ranged,2,Booster,Uncommon,75
Power Fist,Ishtar,1-Hand Melee,2,Booster,Uncommon,76
Holoshield,Area 52,Arms (Shield),2,Booster,Rare,101
Unstable Vibroblade,Area 52,2-Hand Melee,3,Core starter,Starter,41
Mass Pistol,Area 52,1-Hand Ranged,3,Booster,Common,27
Vibro Sword,Xi,1-Hand Melee,3,Booster,Rare,115
MK III Scout Armor,Area 52,Armor: Heavy,4,Legion of Gold,Expansion,6
Mindbore Orbiter,Area 52,Head,4,Booster,Common,28
Omniscient Goggles,Ishtar,Head,4,Booster,Common,32
Disruptor Pike,Ishtar,2-Hand Ranged,4,Booster,Common,33
Laser Whip,Xi,1-Hand Melee,4,Booster,Common,38
Grav Shield,Area 52,Arms,4,Booster,Uncommon,63
Servo-Assist Beacon,Ishtar,Armor: Light,4,Booster,Uncommon,70
Diskthrower,Ishtar,1-Hand Ranged,4,Booster,Uncommon,71
Mini Tank,Area 52,Vehicle,4,Booster,Rare,102
Neural Baton,Area 52,1-Hand Melee,4,Booster,Rare,103
Energy Mace,Ishtar,1-Hand Melee,4,Booster,Rare,109
Gunport Armor,Ishtar,Armor: Heavy,4,Booster,Rare,116
Heavy-Lift Harness,Xi,Vehicle,4,Booster,Rare,117
Gunsight Orbiter,Area 52,Head,5,Booster,Uncommon,64
Jet Boots,Ishtar,Feet,5,Booster,Uncommon,72
Dimensional Shuntshield,Ishtar,Armor: Light,6,Legion of Gold,Expansion,7
Holoscanner,Area 52,Held Item,6,Booster,Common,29
Plasma Sword,Area 52,1-Hand Melee,6,Booster,Common,30
Force Axe,Ishtar,2-Hand Melee,6,Booster,Common,35
H11 Blaster Rifle,Xi,2-Hand Ranged,6,Booster,Common,39
Meltdown Orbiter,Area 52,Head,6,Booster,Common,40
Energized Armor,Area 52,Armor: Heavy,6,Booster,Uncommon,65
Thunder Grip,Area 52,1-Hand Ranged,6,Booster,Uncommon,66
Force Shield,Ishtar,Arms,6,Booster,Uncommon,73
Electrostaff,Xi,2-Hand Melee,6,Booster,Uncommon,78
Inviso Armor,Area 52,Armor: Light,6,Booster,Rare,106
Skycycle,Area 52,Vehicle,6,Booster,Rare,111
Rad Armor,Ishtar,Armor: Heavy,6,Booster,Rare,114
Interface Goggles,Xi,Head,6,Booster,Rare,118
Phoenix Neurojack,Xi,Neck,7,Booster,Rare,112
Grav Mortar,Area 52,2-Hand Ranged,8,Booster,Uncommon,67
Gravity Hammer,Ishtar,2-Hand Melee,8,Booster,Uncommon,74
Marauder Armor,Xi,Armor: Light,8,Booster,Uncommon,79
Force Field Projector,Area 52,Held Item,8,Booster,Rare,107
Black Ray Gun,Area 52,1-Hand Ranged,8,Booster,Rare,110
Plasma Sphere,Ishtar,2-Hand Ranged,8,Booster,Rare,113
Screaming Meemie,Xi,2-Hand Ranged,8,Booster,Rare,119
Fusion Lance,Area 52,2-Hand Ranged,9,Booster,Rare,104
Flash Neurojack,Xi,Neck,,Core starter,Starter,43
Leaky Fusion Rifle,Xi,2-Hand Ranged,,Core starter,Starter,44
Tangler,Xi,Waist,,Core starter,Starter,47
All-Seeing Egg,Area 52,Consumable,,Core starter,Starter,48
Unreliable Jet Pack,Area 52,Consumable,,Core starter,Starter,49
Music Box,Ishtar,Held Item,,Core starter,Starter,50
Hand Rocket,Ishtar,1-Hand Ranged,,Core starter,Starter,51
Radiation Orbiter,Xi,Head,,Core starter,Starter,52
Sentinel Orbiter,Area 52,Head,,Core starter,Starter,53
Prototype Power Fist,Xi,1-Hand Melee,,Core starter,Starter,54
Adrenaline Pill,Area 52,Consumable,,Core starter,Starter,55
Endeavor Neurojack,Xi,Neck,,Core starter,Starter,56
Optic Neurojack,Xi,Neck,,Core starter,Starter,57
Erratic Rifle Hound,Area 52,Special,,Core starter,Starter,58
Cracked Ray Gun,Area 52,1-Hand Ranged,,Core starter,Starter,59
Photon Grenade,Area 52,1-Hand Ranged/Consumable,,Core starter,Starter,60
Blather Gecko,Area 52,Special,,Core starter,Starter,61
Razor Grenade,Ishtar,1-Hand Ranged/Consumable,,Core starter,Starter,62
Enviromask,Ishtar,Head,,Core starter,Starter,63
The Patch,Ishtar,Consumable,,Core starter,Starter,64
Science Comp,Xi,Held Item,,Core starter,Starter,65
Spy Comp,Xi,Held Item,,Core starter,Starter,66
Envirocape,Area 52,Neck,,Core starter,Starter,67
Inflatable Friend,Ishtar,Special,,Core starter,Starter,70
Eternalight,Ishtar,Held Item,,Core starter,Starter,71
Plasma Deflector,Xi,Ring,,Core starter,Starter,72
Animatronic Toy,Xi,Held Item/1-Hand Ranged,,Core starter,Starter,73
Envirogloves,Ishtar,Hands,,Core starter,Starter,74
Cognition Anchor,Xi,Ring,,Core starter,Starter,75
Face Mask,Ishtar,Head,,Core starter,Starter,76
Fish-Killer Grenade,Area 52,1-Hand Ranged/Consumable,,Core starter,Starter,77
Autoskeleton,Area 52,Waist,,Core starter,Starter,78
Headmounted Laser,Area 52,Head,,Core starter,Starter,79
Dim Photonic Spear,Ishtar,2-Hand Melee,,Core starter,Starter,80
Flame Thrower,Area 52,2-Hand Melee,,Legion of Gold,Expansion,8
Flaregun,Area 52,1-Hand Area/Ranged/Consumable,,Legion of Gold,Expansion,9
Matter Bomb Prime,Area 52,Consumable,,Legion of Gold,Expansion,10
The Patch II,Area 52,Consumable,,Booster,Common,6
Hypno-Ray,Area 52,1-Hand Ranged,,Booster,Common,7
Dream Grenade,Ishtar,Consumable,,Booster,Common,8
Hoverboard,Ishtar,Feet,,Booster,Common,9
Enviroboots,Ishtar,Feet,,Booster,Common,34
Portacomp,Xi,Held Item,,Booster,Common,37
Hospice Beacon,Ishtar,Held Item,,Booster,Uncommon,69
Artificial Blood,Xi,Consumable,,Booster,Uncommon,77
Chameleon Shield,Area 52,Arms (Shield),,Booster,Uncommon,80
Teleport Pads,Area 52,Held Item,,Booster,Rare,105
Phase Cape,Ishtar,Neck,,Booster,Rare,108
Rifle Hound,Area 52,Special,,Booster,Rare,120
Dehydrated Man,Ishtar,Special,,Promo,Promo,3
"""


def seed(apps, schema_editor):
    Card = apps.get_model("core", "OmegaCard")
    for row in csv.DictReader(io.StringIO(CARDS)):
        Card.objects.update_or_create(
            name=row["name"],
            set=row["set"],
            defaults={
                "origin": row["origin"],
                "slot": row["slot"],
                "salvage_level": int(row["salvage_level"]) if row["salvage_level"] else None,
                "rarity": row["rarity"],
                "number": int(row["number"]) if row["number"] else None,
            },
        )


def unseed(apps, schema_editor):
    apps.get_model("core", "OmegaCard").objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0014_omega_cards"),
    ]

    operations = [migrations.RunPython(seed, unseed)]
