from rest_framework.routers import SimpleRouter

from games.arc import views

router = SimpleRouter()
router.register('power', views.PowerViewSet)
router.register('item', views.ItemViewSet)
router.register('character', views.CharacterViewSet)

urlpatterns = router.urls
