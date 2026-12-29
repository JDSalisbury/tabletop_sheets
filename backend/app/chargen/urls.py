from chargen import views
from rest_framework.routers import DefaultRouter

router = DefaultRouter()
router.register('gear', views.GearViewSet)
router.register('weapon', views.WeaponViewSet)
router.register('inventoryitem', views.InventoryItemViewSet)

router.register('gammacharactersheet', views.GammaCharacterSheetViewSet)


urlpatterns = [
] + router.urls
