from functools import partial

from rest_framework import permissions, viewsets
from rest_framework.authentication import TokenAuthentication
from rest_framework.decorators import action, api_view, authentication_classes, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from games.gamma_world import models, serializers, services
from games.gamma_world.domain import character as rules
from games.gamma_world.domain import encounter, powers
from kernel import commands
from kernel.api import OwnedViewSet, reference
from kernel.domain.dice import Dice


def _validated(serializer_class, request):
    s = serializer_class(data=request.data)
    s.is_valid(raise_exception=True)
    return s.validated_data


class OriginsViewSet(viewsets.ReadOnlyModelViewSet):

    serializer_class = serializers.OriginsSerializer
    queryset = models.Origin.objects.all()
    permission_classes = (permissions.AllowAny,)


class QuickCharViewSet(OriginsViewSet):
    # Engineered Human is never rolled, only a doubled origin gives it (p.30)
    queryset = models.Origin.objects.exclude(origin="Engineered Human").order_by('?')[:2]


CatalogViewSet = reference(
    models.CatalogItem,
    "Rulebook gear catalog: armor, weapons, kits, gear and Ancient junk.",
    name="Catalog")
OmegaCardViewSet = reference(
    models.OmegaCard,
    "Omega Tech card checklist; the Game Master's deck to draw from.")
AlphaCardViewSet = reference(
    models.AlphaCard,
    "Alpha Mutation card checklist; the Game Master's deck is the Base set.")


class CharacterViewSet(OwnedViewSet):
    game = "gamma-world"
    serializer_class = serializers.CharacterSerializer
    queryset = models.Character.objects.all()
    ordering = ('-name',)

    @action(detail=False, methods=["post"])
    def rolls(self, request):
        data = _validated(serializers.RollSerializer, request)
        dice = Dice()
        result = services.roll(dice=dice, **data)
        return Response({"result": result, "dice": dice.rolled})

    @action(detail=False, methods=["post"], url_path="rolls/derived")
    def rolls_derived(self, request):
        data = _validated(serializers.DraftSerializer, request)
        return Response(services.draft_preview(data))

    @action(detail=True, methods=["post"], url_path="level-ups")
    def level_ups(self, request, **kwargs):
        character = self.get_object()
        data = _validated(serializers.LevelUpSerializer, request)
        return commands.run(self, character, partial(services.level_up, **data))

    @action(detail=True, methods=["post"], url_path="encounter-derived")
    def encounter_derived(self, request, **kwargs):
        character = self.get_object()  # first: another user's is a 404
        data = _validated(serializers.EncounterStateSerializer, request)
        return Response(services.encounter_derived(character, **data))

    def _command(self, request, service, body=None):
        character = self.get_object()  # first: another user's is a 404
        data = _validated(body, request) if body else {}
        return commands.run(self, character, partial(service, **data))

    @action(detail=True, methods=["post"], url_path="omega-checks")
    def omega_checks(self, request, **kwargs):
        return self._command(request, services.omega_check)

    @action(detail=True, methods=["post"], url_path="omega-draws")
    def omega_draws(self, request, **kwargs):
        return self._command(request, services.omega_draw)

    @action(detail=True, methods=["post"], url_path="omega-blind-draws")
    def omega_blind_draws(self, request, **kwargs):
        return self._command(request, services.omega_blind_draw)

    @action(detail=True, methods=["post"], url_path="omega-rebuilds")
    def omega_rebuilds(self, request, **kwargs):
        return self._command(request, services.omega_rebuild)

    @action(detail=True, methods=["post"], url_path="omega-salvages")
    def omega_salvages(self, request, **kwargs):
        return self._command(request, services.omega_salvage, serializers.OmegaSalvageSerializer)

    @action(detail=True, methods=["post"], url_path="omega-charge-checks")
    def omega_charge_checks(self, request, **kwargs):
        return self._command(
            request, services.omega_charge_check, serializers.ReadiedOmegaSerializer)

    @action(detail=True, methods=["post"], url_path="alpha-draws")
    def alpha_draws(self, request, **kwargs):
        return self._command(request, services.alpha_draw, serializers.AlphaSlotSerializer)

    @action(detail=True, methods=["post"], url_path="alpha-keeps")
    def alpha_keeps(self, request, **kwargs):
        return self._command(request, services.alpha_keep, serializers.AlphaKeepSerializer)

    @action(detail=True, methods=["post"], url_path="alpha-fills")
    def alpha_fills(self, request, **kwargs):
        return self._command(request, services.alpha_fill)

    @action(detail=True, methods=["post"], url_path="alpha-fluxes")
    def alpha_fluxes(self, request, **kwargs):
        return self._command(request, services.alpha_flux, serializers.AlphaSlotSerializer)

    @action(detail=True, methods=["post"], url_path="alpha-refreshes")
    def alpha_refreshes(self, request, **kwargs):
        return self._command(request, services.alpha_refresh, serializers.AlphaRefreshSerializer)

    @action(detail=True, methods=["post"], url_path="alpha-discards")
    def alpha_discards(self, request, **kwargs):
        return self._command(request, services.alpha_discard, serializers.AlphaSlotSerializer)

    @action(detail=True, methods=["post"], url_path="personality-rolls")
    def personality_rolls(self, request, **kwargs):
        return self._command(request, services.personality_roll)

    @action(detail=True, methods=["post"], url_path="attacks")
    def attacks(self, request, **kwargs):
        return self._command(request, services.attack, serializers.AttackSerializer)

    @action(detail=True, methods=["post"], url_path="damage-rolls")
    def damage_rolls(self, request, **kwargs):
        return self._command(request, services.damage, serializers.DamageSerializer)

    @action(detail=True, methods=["post"], url_path="damage-taken")
    def damage_taken(self, request, **kwargs):
        return self._command(request, services.take_damage, serializers.TakeDamageSerializer)

    @action(detail=True, methods=["post"], url_path="heals")
    def heals(self, request, **kwargs):
        return self._command(request, services.heal, serializers.HealSerializer)

    @action(detail=True, methods=["post"], url_path="ongoing-damage")
    def turn_starts(self, request, **kwargs):
        return self._command(request, services.start_turn, serializers.OngoingSerializer)

    @action(detail=True, methods=["post"], url_path="turn-end-saves")
    def turn_end_saves(self, request, **kwargs):
        return self._command(
            request, services.end_turn_saves, serializers.TurnEndSaveSerializer)

    @action(detail=True, methods=["post"], url_path="death-saves")
    def death_saves(self, request, **kwargs):
        return self._command(request, services.death_save, serializers.DeathSaveSerializer)

    @action(detail=True, methods=["post"], url_path="action-payments")
    def action_payments(self, request, **kwargs):
        return self._command(request, services.pay, serializers.ActionSerializer)


class SheetItemViewSet(viewsets.ModelViewSet):
    """Rows on a Gamma sheet: token required, only the sheet owner's rows
    are visible, and a row can't be put on someone else's sheet."""
    authentication_classes = (TokenAuthentication,)
    permission_classes = (permissions.IsAuthenticated,)

    def get_queryset(self):
        return super().get_queryset().filter(gammaCharacterSheet__user=self.request.user)

    def _own(self, serializer, required=False):
        data = serializer.validated_data
        if required or "gammaCharacterSheet" in data:
            sheet = data.get("gammaCharacterSheet")
            if sheet is None or sheet.user_id != self.request.user.id:
                raise ValidationError({"gammaCharacterSheet": "Not your sheet."})

    def perform_create(self, serializer):
        self._own(serializer, required=True)
        serializer.save()

    def perform_update(self, serializer):
        self._own(serializer)
        serializer.save()


class WeaponViewSet(SheetItemViewSet):
    serializer_class = serializers.WeaponSerializer
    queryset = models.Weapon.objects.all()


class InventoryItemViewSet(SheetItemViewSet):
    serializer_class = serializers.InventoryItemSerializer
    queryset = models.InventoryItem.objects.all()


class GearViewSet(SheetItemViewSet):
    serializer_class = serializers.GearSerializer
    queryset = models.Gear.objects.all()


@api_view()
@authentication_classes([])
@permission_classes([permissions.AllowAny])
def rules_tables(request):
    """The character tables the Gamma World pages show (Q7). UBER_FEATURES is
    left out: its strings are still the book's text, not paraphrases."""
    return Response({
        **{k: getattr(rules, k) for k in ("SKILLS", "ADVANCEMENT", "POWER_PICKS")},
        **{k: getattr(encounter, k) for k in (
            "WEAPON_TABLE", "ARMOR_TABLE", "CONDITIONS", "SITUATIONS")},
        "DAMAGE_TYPES": powers.DAMAGE_TYPES,
    })
