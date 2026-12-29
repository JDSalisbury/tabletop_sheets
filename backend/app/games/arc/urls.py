from django.urls import path
from rest_framework.routers import SimpleRouter

from games.arc import views

router = SimpleRouter()
router.register('powers', views.PowerViewSet, basename='arc-powers')
router.register('items', views.ItemViewSet, basename='arc-items')
router.register('characters', views.CharacterViewSet, basename='arc-characters')

urlpatterns = [path('rules/', views.rules_tables), *router.urls]
