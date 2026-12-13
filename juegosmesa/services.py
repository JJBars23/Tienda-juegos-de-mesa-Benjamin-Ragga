from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from .models import Juego, Pedido
from .validators import validar_cantidad_pedido


class PedidoNoValido(Exception):
    pass


def crear_pedido(*, usuario, juego_id, cantidad, telefono):
    with transaction.atomic():
        juego = Juego.objects.select_for_update().filter(
            pk=juego_id,
            disponibilidad=True,
        ).first()
        if juego is None:
            raise PedidoNoValido(
                "Este juego ya no está disponible para la venta."
            )

        try:
            validar_cantidad_pedido(cantidad, juego)
        except ValidationError as error:
            raise PedidoNoValido(error.messages[0]) from error

        actualizadas = Juego.objects.filter(
            pk=juego.pk,
            disponibilidad=True,
            stock__gte=cantidad,
        ).update(stock=F("stock") - cantidad)
        if not actualizadas:
            raise PedidoNoValido(
                f"El stock de {juego.nombre} cambió. "
                "Revisa las unidades disponibles."
            )

        pedido = Pedido(
            usuario=usuario,
            juego=juego,
            cantidad_juegos=cantidad,
            nombre_cliente=usuario.get_full_name() or usuario.username,
            correo_cliente=usuario.email,
            telefono_cliente=telefono,
            total_pedido=juego.precio * cantidad,
        )
        pedido.save()

    return pedido
