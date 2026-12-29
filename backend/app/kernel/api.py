from rest_framework import permissions, viewsets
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
