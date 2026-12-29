from django.apps import AppConfig
from django.utils.module_loading import autodiscover_modules


class KernelConfig(AppConfig):
    name = 'kernel'

    def ready(self):
        # each OwnedViewSet connects its model's log cleanup when defined, and
        # a shell or command never loads the URLconf
        autodiscover_modules("views")
