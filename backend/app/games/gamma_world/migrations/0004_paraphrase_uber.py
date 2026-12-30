from django.db import migrations

# A phrase that tells each saved Uber feature apart, and the paraphrase that
# replaces it (p.33). The strings are copied here so later edits to the domain
# can't change what this migration did.
PARAPHRASES = (
    ("expert power", "Pick one origin expert power: use it 1 extra time per encounter."),
    ("Omega Charge", "When an encounter ends, 1 Omega Charge check succeeds automatically."),
    ("Alpha Mutation", "When an encounter ends, 1 readied Alpha Mutation card you pick stays readied."),
)


def paraphrase(apps, schema_editor):
    characters = apps.get_model("gamma_world", "Character").objects.using(
        schema_editor.connection.alias)
    for phrase, text in PARAPHRASES:
        characters.filter(uber_feature__contains=phrase).update(uber_feature=text)


class Migration(migrations.Migration):

    dependencies = [("gamma_world", "0003_gm_deck")]

    operations = [migrations.RunPython(paraphrase, migrations.RunPython.noop)]
