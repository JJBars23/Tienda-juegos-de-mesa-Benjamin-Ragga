from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.exceptions import ValidationError

from .models import Pedido


class RegistroForm(UserCreationForm):
    first_name = forms.CharField(
        label="Nombre",
        max_length=150,
    )
    email = forms.EmailField(
        label="Correo electrónico",
    )

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "first_name", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"

    def clean_email(self):
        email = self.cleaned_data["email"].strip()
        if get_user_model().objects.filter(email__iexact=email).exists():
            raise ValidationError("Ya existe una cuenta con este correo.")
        return email


class InicioSesionForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"


class CantidadPedidoForm(forms.Form):
    cantidad_juegos = forms.IntegerField(
        label="Cantidad de unidades",
        min_value=1,
        error_messages={
            "min_value": "La cantidad debe estar entre 1 y 5.",
        },
        widget=forms.NumberInput(
            attrs={"class": "form-control", "min": 1}
        ),
    )

    def __init__(self, *args, juego, **kwargs):
        self.juego = juego
        super().__init__(*args, **kwargs)
        cantidad = self.fields["cantidad_juegos"]
        cantidad.widget.attrs["max"] = min(5, juego.stock)
        cantidad.help_text = (
            f"Unidades disponibles: {juego.stock}. "
            "Puedes pedir hasta 5 unidades por juego."
        )

    def clean_cantidad_juegos(self):
        cantidad = self.cleaned_data["cantidad_juegos"]
        if cantidad > self.juego.stock:
            unidad = "unidad" if self.juego.stock == 1 else "unidades"
            disponible = "disponible" if self.juego.stock == 1 else "disponibles"
            raise ValidationError(
                f"Solo hay {self.juego.stock} {unidad} {disponible}."
            )
        if cantidad > 5:
            raise ValidationError("La cantidad debe estar entre 1 y 5.")
        return cantidad


class PedidoPublicoForm(forms.ModelForm):
    class Meta:
        model = Pedido
        fields = (
            "nombre_cliente",
            "correo_cliente",
            "telefono_cliente",
        )
        widgets = {
            "nombre_cliente": forms.TextInput(attrs={"class": "form-control"}),
            "correo_cliente": forms.EmailInput(attrs={"class": "form-control"}),
            "telefono_cliente": forms.TelInput(attrs={"class": "form-control"}),
        }