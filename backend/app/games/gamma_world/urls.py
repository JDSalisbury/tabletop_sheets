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

urlpatterns = router.urls + sheets.urls
