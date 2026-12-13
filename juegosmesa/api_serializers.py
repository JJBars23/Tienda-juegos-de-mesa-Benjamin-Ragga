from django.core.exceptions import ValidationError
from rest_framework import serializers

from .models import Categoria, Juego, Pedido
from .services import PedidoNoValido, crear_pedido
from .validators import validar_cantidad_pedido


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


class JuegoStaffSerializer(JuegoPublicoSerializer):
    disponibilidad = serializers.BooleanField(read_only=True)

    class Meta(JuegoPublicoSerializer.Meta):
        fields = JuegoPublicoSerializer.Meta.fields + ("disponibilidad",)


class JuegoStaffUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Juego
        fields = ("precio", "stock", "disponibilidad")


class PedidoSerializer(serializers.ModelSerializer):
    juego = serializers.CharField(source="juego.nombre", read_only=True)

    class Meta:
        model = Pedido
        fields = (
            "id",
            "codigo",
            "juego",
            "cantidad_juegos",
            "total_pedido",
            "fecha_hora_pedido",
        )
        read_only_fields = fields


class PedidoCreateSerializer(serializers.Serializer):
    juego = serializers.PrimaryKeyRelatedField(
        queryset=Juego.objects.filter(disponibilidad=True)
    )
    cantidad_juegos = serializers.IntegerField()
    telefono_cliente = serializers.CharField(max_length=20)

    def validate(self, attrs):
        try:
            validar_cantidad_pedido(
                attrs["cantidad_juegos"],
                attrs["juego"],
            )
        except ValidationError as error:
            raise serializers.ValidationError(
                {"cantidad_juegos": error.messages}
            ) from error
        return attrs

    def create(self, validated_data):
        request = self.context["request"]
        try:
            return crear_pedido(
                usuario=request.user,
                juego_id=validated_data["juego"].pk,
                cantidad=validated_data["cantidad_juegos"],
                telefono=validated_data["telefono_cliente"],
            )
        except PedidoNoValido as error:
            raise serializers.ValidationError(
                {"cantidad_juegos": [str(error)]}
            ) from error

    def to_representation(self, instance):
        return PedidoSerializer(instance, context=self.context).data
