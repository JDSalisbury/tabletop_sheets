from rest_framework.routers import SimpleRouter

from games.mork_borg import views

router = SimpleRouter()
router.register('class', views.ClassViewSet)
router.register('item', views.ItemViewSet)
router.register('scroll', views.ScrollViewSet)
router.register('table', views.TableViewSet)
router.register('character', views.CharacterViewSet)

urlpatterns = router.urls
