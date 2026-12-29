from django.urls import include, path
from rest_framework.routers import DefaultRouter, SimpleRouter

from games.gamma_world import views

router = SimpleRouter()
router.register('origin', views.OriginsViewSet)
router.register('quickChar', views.QuickCharViewSet, basename='quickChar')
router.register('catalog', views.CatalogViewSet)
router.register('omegacard', views.OmegaCardViewSet)
router.register('alphacard', views.AlphaCardViewSet)

# DefaultRouter: /api/ root and .json suffixes for the sheet endpoints
sheets = DefaultRouter()
sheets.register('gear', views.GearViewSet)
sheets.register('weapon', views.WeaponViewSet)
sheets.register('inventoryitem', views.InventoryItemViewSet)
sheets.register('gammacharactersheet', views.GammaCharacterSheetViewSet,
                basename='gammacharactersheet')

# Plural routes under the game's slug (Q9); RF-029 removes the ones above.
slug = SimpleRouter()
for prefix, viewset in (
    ('origins', views.OriginsViewSet),
    ('quick-characters', views.QuickCharViewSet),
    ('catalog', views.CatalogViewSet),
    ('omega-cards', views.OmegaCardViewSet),
    ('alpha-cards', views.AlphaCardViewSet),
    ('gear', views.GearViewSet),
    ('weapons', views.WeaponViewSet),
    ('inventory-items', views.InventoryItemViewSet),
    ('characters', views.GammaCharacterSheetViewSet),
):
    slug.register(prefix, viewset, basename=f'gamma-world-{prefix}')

urlpatterns = router.urls + sheets.urls + [path('gamma-world/', include(slug.urls))]
