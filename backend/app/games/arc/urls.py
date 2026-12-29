from django.urls import path
from rest_framework.routers import SimpleRouter

from games.arc import views

router = SimpleRouter()
router.register('power', views.PowerViewSet)
router.register('item', views.ItemViewSet)
router.register('character', views.CharacterViewSet)

# Plural routes (Q9); RF-029 removes the singular ones above.
router.register('powers', views.PowerViewSet, basename='arc-powers')
router.register('items', views.ItemViewSet, basename='arc-items')
router.register('characters', views.CharacterViewSet, basename='arc-characters')

urlpatterns = [path('rules/', views.rules_tables), *router.urls]
