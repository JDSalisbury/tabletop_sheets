"""commands.run when the handler returns entry=None: nothing is logged."""
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase

from games.arc import models, views  # any game's viewset will do
from kernel import commands
from kernel.models import PlayLog


class NoLogEntryTests(TestCase):

    def setUp(self):
        user = get_user_model().objects.create_user("nolog@example.com", "pass-12345")
        self.hero = models.Character.objects.create(user=user, name="Ash")
        self.view = views.CharacterViewSet()
        self.view.request = mock.Mock(user=user)
        self.view.format_kwarg = None

    def run_(self, patch):
        return commands.run(self.view, self.hero, lambda c, dice: ("ok", patch, None)).data

    def assertNothingLogged(self, data):
        self.assertEqual((data["result"], data["log"], PlayLog.objects.count()),
                         ("ok", None, 0))

    def test_no_entry_and_no_patch_logs_nothing(self):
        self.assertNothingLogged(self.run_({}))

    def test_no_entry_still_saves_the_patch(self):
        data = self.run_({"name": "Bran"})
        self.assertNothingLogged(data)
        self.hero.refresh_from_db()
        self.assertEqual((self.hero.name, data["character"]["name"]), ("Bran", "Bran"))

    def test_a_bad_patch_with_no_entry_saves_nothing(self):
        with self.assertRaisesMessage(RuntimeError, "bad command patch"):
            self.run_({"name": "Bran", "blood": "abc"})
        self.hero.refresh_from_db()
        self.assertEqual((self.hero.name, PlayLog.objects.count()), ("Ash", 0))
