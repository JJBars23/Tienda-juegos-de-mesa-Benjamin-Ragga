from rest_framework.permissions import AllowAny
from rest_framework.viewsets import ReadOnlyModelViewSet

from .api_serializers import CategoriaPublicaSerializer, JuegoPublicoSerializer
from .models import Categoria, Juego


class CategoriaPublicaViewSet(ReadOnlyModelViewSet):
    queryset = Categoria.objects.all().order_by("nombre")
    serializer_class = CategoriaPublicaSerializer
    permission_classes = (AllowAny,)


class JuegoPublicoViewSet(ReadOnlyModelViewSet):
    serializer_class = JuegoPublicoSerializer
    permission_classes = (AllowAny,)

    def get_queryset(self):
        juegos = (
            Juego.objects.filter(disponibilidad=True)
            .prefetch_related("categorias")
            .order_by("pk")
        )
        categoria = self.request.query_params.get("categoria", "")
        buscar = self.request.query_params.get("buscar", "").strip()

        if categoria:
            if not categoria.isdecimal():
                return juegos.none()
            juegos = juegos.filter(categorias__pk=int(categoria))

        if buscar:
            juegos = juegos.filter(nombre__icontains=buscar)

        return juegos.distinct()
