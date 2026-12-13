from django.core.exceptions import ValidationError


def validar_cantidad_pedido(cantidad, juego):
    if cantidad < 1 or cantidad > 5:
        raise ValidationError("La cantidad debe estar entre 1 y 5.")

    if cantidad > juego.stock:
        unidad = "unidad" if juego.stock == 1 else "unidades"
        disponible = "disponible" if juego.stock == 1 else "disponibles"
        raise ValidationError(
            f"Solo hay {juego.stock} {unidad} {disponible}."
        )
