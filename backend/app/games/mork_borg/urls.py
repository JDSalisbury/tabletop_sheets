from django.urls import include, path
from rest_framework.routers import SimpleRouter

from games.mork_borg import views

router = SimpleRouter()
router.register('classes', views.ClassViewSet, basename='mork-borg-classes')
router.register('items', views.ItemViewSet, basename='mork-borg-items')
router.register('scrolls', views.ScrollViewSet, basename='mork-borg-scrolls')
router.register('tables', views.TableViewSet, basename='mork-borg-tables')
router.register('characters', views.CharacterViewSet, basename='mork-borg-characters')

urlpatterns = [
    path('mork-borg/rules/', views.rules_tables),
    path('mork-borg/', include(router.urls)),
]
