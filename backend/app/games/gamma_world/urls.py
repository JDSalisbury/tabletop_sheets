from rest_framework.routers import SimpleRouter

from games.gamma_world import views

router = SimpleRouter()
router.register('origin', views.OriginsViewSet)
router.register('quickChar', views.QuickCharViewSet, basename='quickChar')
router.register('catalog', views.CatalogViewSet)
router.register('omegacard', views.OmegaCardViewSet)
router.register('alphacard', views.AlphaCardViewSet)

urlpatterns = router.urls
