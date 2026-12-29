from chargen import views
from rest_framework.routers import DefaultRouter

router = DefaultRouter()
router.register('campaign', views.CampaignViewSet)

router.register('gear', views.GearViewSet)
router.register('catalog', views.CatalogViewSet)
router.register('omegacard', views.OmegaCardViewSet)
router.register('alphacard', views.AlphaCardViewSet)
router.register('weapon', views.WeaponViewSet)
router.register('inventoryitem', views.InventoryItemViewSet)

router.register('gammacharactersheet', views.GammaCharacterSheetViewSet)



router.register('skill', views.SkillsViewSet)
router.register('origin', views.OriginsViewSet)
router.register('quickChar', views.QuickCharViewSet, basename='quickChar')
router.register('character', views.CharacterViewSet)

urlpatterns = [
] + router.urls
