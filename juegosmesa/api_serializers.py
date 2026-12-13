from rest_framework import serializers

from .models import Categoria, Juego


class CategoriaPublicaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categoria
        fields = ("id", "nombre")


class JuegoPublicoSerializer(serializers.ModelSerializer):
    categorias = serializers.StringRelatedField(many=True)
    agotado = serializers.SerializerMethodField()
    imagen = serializers.ImageField(read_only=True)

    class Meta:
        model = Juego
        fields = (
            "id",
            "nombre",
            "categorias",
            "precio",
            "stock",
            "agotado",
            "imagen",
        )

    def get_agotado(self, juego):
        return juego.stock == 0
