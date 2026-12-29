from django.urls import include, path
from rest_framework.routers import DefaultRouter, SimpleRouter

from games.gamma_world import views

router = SimpleRouter()
for prefix, viewset in (
    ('origins', views.OriginsViewSet),
    ('quick-characters', views.QuickCharViewSet),
    ('catalog', views.CatalogViewSet),
    ('omega-cards', views.OmegaCardViewSet),
    ('alpha-cards', views.AlphaCardViewSet),
    ('gear', views.GearViewSet),
    ('weapons', views.WeaponViewSet),
    ('inventory-items', views.InventoryItemViewSet),
    ('characters', views.CharacterViewSet),
):
    router.register(prefix, viewset, basename=f'gamma-world-{prefix}')

urlpatterns = [
    *DefaultRouter().urls,  # keeps the /api/ root
    path('gamma-world/', include(router.urls)),
]
