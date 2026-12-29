from django.urls import include, path
from rest_framework.routers import SimpleRouter

from games.mork_borg import views

router = SimpleRouter()
router.register('class', views.ClassViewSet)
router.register('item', views.ItemViewSet)
router.register('scroll', views.ScrollViewSet)
router.register('table', views.TableViewSet)
router.register('character', views.CharacterViewSet)

# Plural routes under the game's slug (Q9); RF-029 removes mb/.
slug = SimpleRouter()
slug.register('classes', views.ClassViewSet, basename='mork-borg-classes')
slug.register('items', views.ItemViewSet, basename='mork-borg-items')
slug.register('scrolls', views.ScrollViewSet, basename='mork-borg-scrolls')
slug.register('tables', views.TableViewSet, basename='mork-borg-tables')
slug.register('characters', views.CharacterViewSet, basename='mork-borg-characters')

urlpatterns = [
    path('mb/', include(router.urls)),
    path('mork-borg/', include(slug.urls)),
]
