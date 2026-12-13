from rest_framework import mixins, viewsets
from rest_framework.permissions import (
    AllowAny,
    IsAdminUser,
    IsAuthenticated,
)

from .api_serializers import (
    CategoriaPublicaSerializer,
    JuegoPublicoSerializer,
    JuegoStaffSerializer,
    JuegoStaffUpdateSerializer,
    PedidoCreateSerializer,
    PedidoSerializer,
)
from .models import Categoria, Juego, Pedido


class CategoriaPublicaViewSet(
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Categoria.objects.all().order_by("nombre")
    serializer_class = CategoriaPublicaSerializer
    permission_classes = (AllowAny,)


class JuegoPublicoViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    http_method_names = ["get", "patch", "head", "options"]

    def get_permissions(self):
        if self.action in ("update", "partial_update"):
            return [IsAuthenticated(), IsAdminUser()]
        return [AllowAny()]

    def get_serializer_class(self):
        if self.action in ("update", "partial_update"):
            return JuegoStaffUpdateSerializer
        if self.request.user.is_authenticated and self.request.user.is_staff:
            return JuegoStaffSerializer
        return JuegoPublicoSerializer

    def get_queryset(self):
        juegos = Juego.objects.all()
        if not (
            self.request.user.is_authenticated
            and self.request.user.is_staff
        ):
            juegos = juegos.filter(disponibilidad=True)

        juegos = juegos.prefetch_related("categorias").order_by("pk")
        categoria = self.request.query_params.get("categoria", "")
        buscar = self.request.query_params.get("buscar", "").strip()

        if categoria:
            if not categoria.isdecimal():
                return juegos.none()
            juegos = juegos.filter(categorias__pk=int(categoria))

        if buscar:
            juegos = juegos.filter(nombre__icontains=buscar)

        return juegos.distinct()


class PedidoViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    http_method_names = ["get", "post", "head", "options"]
    permission_classes = (IsAuthenticated,)

    def get_queryset(self):
        return (
            Pedido.objects.filter(usuario=self.request.user)
            .select_related("juego")
            .order_by("-fecha_hora_pedido", "-pk")
        )

    def get_serializer_class(self):
        if self.action == "create":
            return PedidoCreateSerializer
        return PedidoSerializer
