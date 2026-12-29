from rest_framework import permissions, serializers, viewsets
from rest_framework.authentication import TokenAuthentication


class OwnedViewSet(viewsets.ModelViewSet):
    """Rows that belong to the logged-in user through a `user` FK.

    Subclasses set `queryset`, `serializer_class` and `ordering`. Any action
    a subclass adds goes through get_queryset()/get_object(), so another
    user's row is a 404.
    """
    authentication_classes = (TokenAuthentication,)
    permission_classes = (permissions.IsAuthenticated,)
    ordering = ()

    def get_queryset(self):
        return (super().get_queryset()
                .filter(user=self.request.user)
                .order_by(*self.ordering))

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


def reference(model, doc=None, name=None):
    """Read-only, public viewset over every field of a reference model.

    `doc` and `name` (default: the model's name) feed the API's view
    description and title.
    """
    meta = type("Meta", (), {"model": model, "fields": "__all__"})
    serializer = type(f"{model.__name__}Serializer",
                      (serializers.ModelSerializer,), {"Meta": meta})
    return type(f"{name or model.__name__}ViewSet", (viewsets.ReadOnlyModelViewSet,), {
        "__doc__": doc,
        "serializer_class": serializer,
        "queryset": model.objects.all(),
        "permission_classes": (permissions.AllowAny,),
    })
