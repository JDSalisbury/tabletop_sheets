"""Seeds the Alpha Mutation card checklist.

Source: community Alpha Mutation card list (Google Sheets,
https://docs.google.com/spreadsheets/d/1LJSnMJPYrhiMeGf43eunqcALfUPqH8o0EXpYTI3HrMs).
Catalog facts only (name, energy source, keywords, set, rarity). Card rules
text isn't stored; players type it from their own cards.
"""
import csv
import io

from django.db import migrations

CARDS = """name,energy,keywords,set,rarity
Accelerated Reflexes,Bio,,Core starter,Common
Adaptive Resistance,Bio,,Core starter,Common
Psychic Reversal,Psi,Psychic,Core starter,Common
Anti-Life Leech,Dark,,Core starter,Common
Aquatic Adaptation,Bio,,Core starter,Common
Carapace,Bio,,Core starter,Common
Cloud the Mind,Psi,,Core starter,Common
Beguiling,Psi,,Core starter,Common
Devolution,Dark,Psychic,Core starter,Common
Confusion,Psi,,Core starter,Common
Light Generation,Dark,Fire,Core starter,Common
Empathic Healing,Psi,Healing,Core starter,Common
Fast Healing,Bio,Healing,Core starter,Common
Feelers,Bio,,Core starter,Common
Force Field Generation,Psi,,Core starter,Common
Sound Limitation,,,Core starter,Common
Footus Ginormicus,Bio,,Core starter,Common
Extra Arm,Bio,,Core starter,Common
Shaggy Pelt,Bio,,Core starter,Common
Infravision,Bio,,Core starter,Common
Time Slide,Dark,,Core starter,Common
Kinetic Absorption,Dark,Healing,Core starter,Common
Levitation,Psi,Physical,Core starter,Common
Life Leech,Dark,Necrotic,Core starter,Common
Reflexive Teleport,Dark,Teleportation,Core starter,Common
Gravity Well,Dark,Zone,Core starter,Common
LMAO,Psi,Psychic,Core starter,Common
Phasing,Dark,,Core starter,Common
Phobia Projection,Psi,,Core starter,Common
Quills,Bio,Physical,Core starter,Common
Redirection,Dark,,Core starter,Common
Rubbery Skeleton,Bio,,Core starter,Common
Amnesia Field,Psi,,Core starter,Common
Stink Glands,Bio,Poison,Core starter,Common
Super Genius,Psi,,Core starter,Common
Teleportation,Psi,Teleportation,Core starter,Common
Vampiric Healing,Dark,"Healing, Necrotic",Core starter,Common
Venomous Spurs,Bio,Poison,Core starter,Common
Stoke Resentment,Psi,Psychic,Core starter,Common
Hostility,Psi,Psychic,Core starter,Common
Dark Matter Shroud,Dark,,Legion of Gold,Common
Evolved Equilibrium,Psi,,Legion of Gold,Common
Gas Emission,Bio,Poison,Legion of Gold,Common
Mirror Body,Dark,,Legion of Gold,Common
Rain Caller,Bio,"Electricity, Zone",Legion of Gold,Common
Wings,Bio,,Booster,Common
Tentacles,Bio,,Booster,Common
Mind Switch,Psi,,Booster,Common
Radio Head,Dark,,Booster,Common
Narcolepsy,Psi,,Booster,Common
Hyper-Balance,Bio,,Booster,Common
Liquid Bones,Bio,,Booster,Common
Adrenal Rage,Bio,,Booster,Common
Dart Cough,Bio,Poison,Booster,Common
Proboscis,Bio,"Healing, Physical",Booster,Common
Metal Body,Bio,,Booster,Common
Sensitive Nose,Bio,,Booster,Common
Hands of Time,Dark,Psychic,Booster,Common
Hands of Power,Dark,Varies,Booster,Common
Molecular Instability,Dark,Physical,Booster,Common
Huge Arms,Bio,Physical,Booster,Common
Death Reading,Psi,,Booster,Common
Machine Command,Psi,,Booster,Common
Psychic Illusion,Psi,Psychic,Booster,Common
Object Reading,Psi,,Booster,Common
Mandibles,Bio,Physical,Booster,Uncommon
Accelerated Claw,Bio,Physical,Booster,Uncommon
Gigantism,Bio,,Booster,Uncommon
Sonic Screech,Bio,Sonic,Booster,Uncommon
Healing Roots,Bio,Healing,Booster,Uncommon
Flurry of Bodies,Bio,"Physical, Weapon",Booster,Uncommon
Duality,Psi,,Booster,Uncommon
"I, Battery",Dark,Electricity,Booster,Uncommon
Phase Strike,Dark,"Physical, Weapon",Booster,Uncommon
Shimmershield,Dark,Healing,Booster,Uncommon
Crushing Gravity,Dark,"Physical, Zone",Booster,Uncommon
Body of Light,Dark,"Fire, Zone",Booster,Uncommon
Neutron Emission,Dark,Radiation,Booster,Uncommon
Strong as Stone,Dark,,Booster,Uncommon
Sympathetic Link,Psi,Healing,Booster,Uncommon
All a Dream,,Psychic,Booster,Uncommon
Ultrashriek,,Psychic,Booster,Uncommon
Polar Aura,Bio,Cold,Booster,Uncommon
Multiattack,Psi,Weapon,Booster,Uncommon
Plaything,Psi,Force,Booster,Uncommon
Redundant Organs,Bio,,Booster,Rare
Invisibility,Dark,,Booster,Rare
Density,Bio,,Booster,Rare
Fire Wings,Bio,Fire,Booster,Rare
Explosive Pods,Bio,Fire,Booster,Rare
Center Cannot Hold,Bio,Psychic,Booster,Rare
Mind Trick,Psi,,Booster,Rare
Download Ego,Dark,,Booster,Rare
Shadow Person,Dark,,Booster,Rare
Static Field,,Electricity,Booster,Rare
White Dwarf,Dark,,Booster,Rare
Pants on Fire,Dark,Fire,Booster,Rare
Das Gamma Auge,Dark,Radiation,Booster,Rare
My Name is Mud,Dark,,Booster,Rare
Inhabit Corpse,Psi,Healing,Booster,Rare
Know-It-All,Psi,,Booster,Rare
Explode!,Dark,Fire,Booster,Rare
Mind Killer,Psi,Psychic,Booster,Rare
Hyperactive,Psi,Psychic,Booster,Rare
Disintegrating Touch,Dark,Physical,Booster,Rare
Power Mimic,Dark,,Promo,Rare
Two-Headed,Bio,,Promo,Rare
"""


def seed(apps, schema_editor):
    Card = apps.get_model("core", "AlphaCard")
    for row in csv.DictReader(io.StringIO(CARDS)):
        Card.objects.update_or_create(
            name=row["name"],
            set=row["set"],
            defaults={k: row[k] for k in ("energy", "keywords", "rarity")},
        )


def unseed(apps, schema_editor):
    apps.get_model("core", "AlphaCard").objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0016_alpha_cards"),
    ]

    operations = [migrations.RunPython(seed, unseed)]
