from datetime import timedelta
from urllib.parse import parse_qs, urlparse

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.contrib.staticfiles import finders
from django.template import Context, Template
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.settings import api_settings

from .models import Categoria, Juego, Pedido


def cuenta_prueba():
    usuario, _ = get_user_model().objects.get_or_create(
        username="usuario_prueba",
        defaults={"email": "usuario@example.com"},
    )
    return usuario


class CatalogApiTests(TestCase):
    def setUp(self):
        self.api = APIClient()
        self.categoria_estrategia = Categoria.objects.create(
            nombre="Estrategia"
        )
        self.categoria_familiar = Categoria.objects.create(
            nombre="Familiar"
        )
        self.catan = Juego.objects.create(
            nombre="Catan",
            cantidad_jugadores=4,
            edad_minima=10,
            precio=24990,
            stock=3,
            imagen="juegos/catan.jpg",
        )
        self.catan.categorias.add(self.categoria_estrategia)
        self.monopoly = Juego.objects.create(
            nombre="Monopoly",
            cantidad_jugadores=6,
            edad_minima=8,
            precio=19990,
            stock=0,
        )
        self.monopoly.categorias.add(
            self.categoria_estrategia,
            self.categoria_familiar,
        )
        self.no_disponible = Juego.objects.create(
            nombre="Juego oculto",
            cantidad_jugadores=2,
            edad_minima=8,
            precio=10000,
            stock=5,
            disponibilidad=False,
        )

    def test_categoria_y_juegos_se_listan_sin_autenticacion(self):
        categorias = self.api.get(reverse("api-categoria-list"))
        juegos = self.api.get(reverse("api-juego-list"))

        self.assertEqual(categorias.status_code, 200)
        self.assertEqual(juegos.status_code, 200)
        self.assertEqual(
            [categoria["nombre"] for categoria in categorias.data],
            ["Estrategia", "Familiar"],
        )
        self.assertEqual(
            {juego["nombre"] for juego in juegos.data},
            {"Catan", "Monopoly"},
        )
        agotado = next(
            juego for juego in juegos.data if juego["nombre"] == "Monopoly"
        )
        self.assertTrue(agotado["agotado"])
        self.assertEqual(agotado["stock"], 0)
        self.assertEqual(
            agotado["categorias"],
            ["Estrategia", "Familiar"],
        )

    def test_juego_incluye_url_absoluta_de_imagen_y_precio(self):
        response = self.api.get(reverse("api-juego-list"))
        catan = next(
            juego for juego in response.data if juego["nombre"] == "Catan"
        )

        self.assertEqual(catan["precio"], "24990")
        self.assertEqual(
            catan["imagen"],
            "http://testserver/media/juegos/catan.jpg",
        )

    def test_busqueda_y_categoria_se_pueden_combinar(self):
        response = self.api.get(
            reverse("api-juego-list"),
            {
                "categoria": self.categoria_estrategia.pk,
                "buscar": "cat",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual([juego["nombre"] for juego in response.data], ["Catan"])

    def test_detalle_no_disponible_o_inexistente_responde_404(self):
        response_disponible = self.api.get(
            reverse("api-juego-detail", args=[self.catan.pk])
        )
        response_no_disponible = self.api.get(
            reverse("api-juego-detail", args=[self.no_disponible.pk])
        )
        response_inexistente = self.api.get(
            reverse("api-juego-detail", args=[99999])
        )

        self.assertEqual(response_disponible.status_code, 200)
        self.assertEqual(response_disponible.data["nombre"], "Catan")
        self.assertEqual(response_no_disponible.status_code, 404)
        self.assertEqual(response_inexistente.status_code, 404)

    def test_api_publica_rechaza_escrituras(self):
        response_post = self.api.post(
            reverse("api-juego-list"),
            {"nombre": "No debe crearse"},
            format="json",
        )
        response_patch = self.api.patch(
            reverse("api-juego-detail", args=[self.catan.pk]),
            {"stock": 50},
            format="json",
        )
        response_delete = self.api.delete(
            reverse("api-juego-detail", args=[self.catan.pk])
        )

        self.assertEqual(response_post.status_code, 405)
        self.assertEqual(response_patch.status_code, 401)
        self.assertEqual(response_delete.status_code, 405)
        self.catan.refresh_from_db()
        self.assertEqual(self.catan.stock, 3)


class PrivateApiTests(TestCase):
    def setUp(self):
        self.api = APIClient()
        User = get_user_model()
        self.cliente = User.objects.create_user(
            username="cliente_api",
            first_name="Cliente API",
            email="cliente-api@example.com",
            password="Clave-segura-123",
        )
        self.otro_cliente = User.objects.create_user(
            username="otro_cliente_api",
            first_name="Otro cliente",
            email="otro-api@example.com",
            password="Clave-segura-123",
        )
        self.staff = User.objects.create_user(
            username="staff_api",
            email="staff-api@example.com",
            password="Clave-segura-123",
            is_staff=True,
        )
        self.juego = Juego.objects.create(
            nombre="Juego para API",
            cantidad_jugadores=4,
            edad_minima=10,
            precio=15990,
            stock=4,
        )
        self.juego_no_disponible = Juego.objects.create(
            nombre="Juego privado para staff",
            cantidad_jugadores=2,
            edad_minima=8,
            precio=9900,
            stock=0,
            disponibilidad=False,
        )

    def token_para(self, usuario):
        response = APIClient().post(
            reverse("api-token-obtain"),
            {
                "username": usuario.username,
                "password": "Clave-segura-123",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        return response.data

    def autenticar_como(self, usuario):
        tokens = self.token_para(usuario)
        self.api.credentials(
            HTTP_AUTHORIZATION=f"Bearer {tokens['access']}"
        )
        return tokens

    def test_jwt_entrega_tokens_y_access_dura_30_minutos(self):
        response = APIClient().post(
            reverse("api-token-obtain"),
            {
                "username": self.cliente.username,
                "password": "Clave-segura-123",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(api_settings.ACCESS_TOKEN_LIFETIME, timedelta(minutes=30))

        response_refresh = APIClient().post(
            reverse("api-token-refresh"),
            {"refresh": response.data["refresh"]},
            format="json",
        )
        self.assertEqual(response_refresh.status_code, 200)
        self.assertIn("access", response_refresh.data)

    def test_pedidos_privados_sin_token_responden_401(self):
        response = self.api.get(reverse("api-pedido-list"))

        self.assertEqual(response.status_code, 401)

    def test_cliente_solo_lista_y_abre_sus_pedidos(self):
        pedido_propio = Pedido.objects.create(
            usuario=self.cliente,
            juego=self.juego,
            cantidad_juegos=1,
            nombre_cliente=self.cliente.first_name,
            correo_cliente=self.cliente.email,
            telefono_cliente="111111111",
            total_pedido=self.juego.precio,
        )
        pedido_ajeno = Pedido.objects.create(
            usuario=self.otro_cliente,
            juego=self.juego,
            cantidad_juegos=1,
            nombre_cliente=self.otro_cliente.first_name,
            correo_cliente=self.otro_cliente.email,
            telefono_cliente="222222222",
            total_pedido=self.juego.precio,
        )
        self.autenticar_como(self.cliente)

        response_lista = self.api.get(reverse("api-pedido-list"))
        response_propio = self.api.get(
            reverse("api-pedido-detail", args=[pedido_propio.pk])
        )
        response_ajeno = self.api.get(
            reverse("api-pedido-detail", args=[pedido_ajeno.pk])
        )

        self.assertEqual(response_lista.status_code, 200)
        self.assertEqual(len(response_lista.data), 1)
        self.assertEqual(response_lista.data[0]["id"], pedido_propio.pk)
        self.assertEqual(response_propio.status_code, 200)
        self.assertEqual(response_ajeno.status_code, 404)

    def test_api_crea_pedido_del_dueno_del_token_y_descuenta_stock(self):
        self.autenticar_como(self.cliente)

        response = self.api.post(
            reverse("api-pedido-list"),
            {
                "juego": self.juego.pk,
                "cantidad_juegos": 2,
                "telefono_cliente": "123456789",
                "usuario": self.otro_cliente.pk,
                "nombre_cliente": "Nombre falso",
                "correo_cliente": "falso@example.com",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        pedido = Pedido.objects.get(codigo=response.data["codigo"])
        self.assertEqual(pedido.usuario, self.cliente)
        self.assertEqual(pedido.nombre_cliente, "Cliente API")
        self.assertEqual(pedido.correo_cliente, "cliente-api@example.com")
        self.assertEqual(pedido.telefono_cliente, "123456789")
        self.juego.refresh_from_db()
        self.assertEqual(self.juego.stock, 2)

    def test_api_rechaza_cantidad_invalida_o_stock_insuficiente(self):
        self.autenticar_como(self.cliente)
        url = reverse("api-pedido-list")

        for cantidad in (0, 6, 5):
            with self.subTest(cantidad=cantidad):
                response = self.api.post(
                    url,
                    {
                        "juego": self.juego.pk,
                        "cantidad_juegos": cantidad,
                        "telefono_cliente": "123456789",
                    },
                    format="json",
                )
                self.assertEqual(response.status_code, 400)

        self.assertEqual(Pedido.objects.count(), 0)
        self.juego.refresh_from_db()
        self.assertEqual(self.juego.stock, 4)

    def test_pedidos_no_se_pueden_modificar_ni_eliminar_por_api(self):
        pedido = Pedido.objects.create(
            usuario=self.cliente,
            juego=self.juego,
            cantidad_juegos=1,
            nombre_cliente=self.cliente.first_name,
            correo_cliente=self.cliente.email,
            telefono_cliente="111111111",
            total_pedido=self.juego.precio,
        )
        self.autenticar_como(self.cliente)
        url = reverse("api-pedido-detail", args=[pedido.pk])

        respuesta_put = self.api.put(url, {}, format="json")
        respuesta_patch = self.api.patch(url, {}, format="json")
        respuesta_delete = self.api.delete(url)

        self.assertEqual(respuesta_put.status_code, 405)
        self.assertEqual(respuesta_patch.status_code, 405)
        self.assertEqual(respuesta_delete.status_code, 405)

    def test_solo_staff_puede_ver_y_actualizar_juego_no_disponible(self):
        url = reverse(
            "api-juego-detail",
            args=[self.juego_no_disponible.pk],
        )
        respuesta_publica = self.api.get(url)
        self.assertEqual(respuesta_publica.status_code, 404)

        respuesta_sin_token = self.api.patch(
            url,
            {"stock": 5},
            format="json",
        )
        self.assertEqual(respuesta_sin_token.status_code, 401)

        self.autenticar_como(self.cliente)
        respuesta_cliente = self.api.patch(
            url,
            {"stock": 5},
            format="json",
        )
        self.assertEqual(respuesta_cliente.status_code, 403)

        self.autenticar_como(self.staff)
        respuesta_staff_get = self.api.get(url)
        respuesta_staff_patch = self.api.patch(
            url,
            {
                "precio": "12000",
                "stock": 5,
                "disponibilidad": True,
            },
            format="json",
        )

        self.assertEqual(respuesta_staff_get.status_code, 200)
        self.assertFalse(respuesta_staff_get.data["disponibilidad"])
        self.assertEqual(respuesta_staff_patch.status_code, 200)
        self.assertEqual(respuesta_staff_patch.data["stock"], 5)
        self.juego_no_disponible.refresh_from_db()
        self.assertTrue(self.juego_no_disponible.disponibilidad)


class CategoriaUniquenessTests(TestCase):
    def test_categoria_nombre_no_admite_duplicados_sin_distinguir_mayusculas(self):
        Categoria.objects.create(nombre="Clásico")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Categoria.objects.create(nombre="CLÁSICO")


class CategoryDeletionTests(TestCase):
    def create_game(self, nombre):
        return Juego.objects.create(
            nombre=nombre,
            cantidad_jugadores=4,
            edad_minima=8,
            precio=12990,
            stock=1,
        )

    def create_order(self, juego):
        return Pedido.objects.create(
            usuario=cuenta_prueba(),
            nombre_cliente="Cliente de prueba",
            correo_cliente="cliente@example.com",
            telefono_cliente="123456789",
            juego=juego,
            cantidad_juegos=1,
            total_pedido=juego.precio,
        )

    def test_eliminar_categoria_elimina_juegos_que_solo_la_tienen_y_sus_pedidos(self):
        categoria = Categoria.objects.create(nombre="Estrategia")
        juego = self.create_game("Juego de estrategia")
        juego.categorias.add(categoria)
        pedido = self.create_order(juego)

        categoria.delete()

        self.assertFalse(Juego.objects.filter(pk=juego.pk).exists())
        self.assertFalse(Pedido.objects.filter(pk=pedido.pk).exists())

    def test_eliminar_categoria_conserva_juegos_con_otras_categorias(self):
        categoria = Categoria.objects.create(nombre="Estrategia")
        otra_categoria = Categoria.objects.create(nombre="Aventura")
        juego = self.create_game("Juego mixto")
        juego.categorias.add(categoria, otra_categoria)
        pedido = self.create_order(juego)

        Categoria.objects.filter(pk=categoria.pk).delete()

        juego.refresh_from_db()
        self.assertEqual(list(juego.categorias.all()), [otra_categoria])
        self.assertTrue(Pedido.objects.filter(pk=pedido.pk).exists())

    def test_eliminar_juego_elimina_su_pedido(self):
        juego_a_eliminar = self.create_game("Juego eliminado")
        juego_en_otro_pedido = self.create_game("Juego de otro pedido")
        pedido_a_eliminar = self.create_order(juego_a_eliminar)
        otro_pedido = self.create_order(juego_en_otro_pedido)

        juego_a_eliminar.delete()

        self.assertFalse(Pedido.objects.filter(pk=pedido_a_eliminar.pk).exists())
        self.assertTrue(Pedido.objects.filter(pk=otro_pedido.pk).exists())


class PedidoCodeTests(TestCase):
    def test_codigo_se_genera_unico_al_crear_cada_pedido(self):
        juego = Juego.objects.create(
            nombre="Juego de prueba",
            cantidad_jugadores=2,
            edad_minima=8,
            precio=5000,
            stock=2,
        )
        pedido_a = Pedido.objects.create(
            usuario=cuenta_prueba(),
            nombre_cliente="Cliente A",
            correo_cliente="a@example.com",
            telefono_cliente="111111111",
            juego=juego,
            cantidad_juegos=1,
        )
        pedido_b = Pedido.objects.create(
            usuario=cuenta_prueba(),
            nombre_cliente="Cliente B",
            correo_cliente="b@example.com",
            telefono_cliente="222222222",
            juego=juego,
            cantidad_juegos=1,
        )

        self.assertIsNotNone(pedido_a.codigo)
        self.assertNotEqual(pedido_a.codigo, pedido_b.codigo)


class ChileanPriceFormatTests(TestCase):
    def test_formats_price_with_periods_as_thousand_separators(self):
        template = Template("{% load formatos %}${{ precio|clp }}")

        for precio, esperado in ((22990, "$22.990"), (1234567, "$1.234.567")):
            with self.subTest(precio=precio):
                self.assertEqual(
                    template.render(Context({"precio": precio})),
                    esperado,
                )


class StorefrontTemplateTests(TestCase):
    def test_home_uses_shared_base_template(self):
        Juego.objects.create(
            nombre="Juego disponible",
            cantidad_jugadores=2,
            edad_minima=8,
            precio=5000,
            stock=1,
        )
        Juego.objects.create(
            nombre="Juego agotado",
            cantidad_jugadores=2,
            edad_minima=8,
            precio=5000,
            stock=0,
        )
        Juego.objects.create(
            nombre="Juego no disponible",
            cantidad_jugadores=2,
            edad_minima=8,
            precio=5000,
            stock=3,
            disponibilidad=False,
        )
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "base.html")
        self.assertContains(response, 'lang="es-CL"')
        self.assertContains(response, "Saltar al contenido")
        self.assertContains(response, "juegosmesa/css/tienda.css")
        self.assertContains(response, "Tu próxima gran partida empieza aquí.")
        self.assertContains(response, "Juego destacado del mes")
        self.assertContains(response, "Todos los estilos")
        self.assertContains(response, "Agregar al carrito")
        self.assertContains(response, 'name="cantidad_juegos" value="1"')
        self.assertContains(response, "Sin informar")
        self.assertContains(response, "Juego disponible")
        self.assertNotContains(response, "Juego agotado")
        self.assertNotContains(response, "Juego no disponible")

    def test_stylesheet_storefront_is_discoverable(self):
        self.assertIsNotNone(finders.find("juegosmesa/css/tienda.css"))

    def test_game_detail_uses_shared_base_template(self):
        juego = Juego.objects.create(
            nombre="Juego de prueba",
            cantidad_jugadores=4,
            edad_minima=8,
            precio=12990,
            stock=1,
        )

        response = self.client.get(reverse("detalle_juego", args=[juego.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "base.html")
        self.assertContains(response, "Juego de prueba")

    def test_juegos_agotados_o_no_disponibles_responden_404_en_detalle(self):
        self.client.force_login(cuenta_prueba())
        juegos_no_publicos = [
            Juego.objects.create(
                nombre="Juego agotado",
                cantidad_jugadores=2,
                edad_minima=8,
                precio=5000,
                stock=0,
            ),
            Juego.objects.create(
                nombre="Juego no disponible",
                cantidad_jugadores=2,
                edad_minima=8,
                precio=5000,
                stock=3,
                disponibilidad=False,
            ),
        ]

        for juego in juegos_no_publicos:
            with self.subTest(juego=juego.nombre):
                url = reverse("detalle_juego", args=[juego.pk])
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(
                    self.client.post(url, {"cantidad_juegos": 1}).status_code,
                    404,
                )
                self.assertEqual(Pedido.objects.count(), 0)


class PublicOrderTests(TestCase):
    def setUp(self):
        self.usuario = get_user_model().objects.create_user(
            username="comprador",
            first_name="Cliente de prueba",
            email="cliente@example.com",
            password="Clave-segura-123",
        )
        self.client.force_login(self.usuario)
        self.juego = Juego.objects.create(
            nombre="Juego para pedido",
            cantidad_jugadores=4,
            edad_minima=8,
            precio=12990,
            stock=4,
        )
        self.checkout_url = reverse("confirmar_pedido")
        self.datos_checkout = {
            "telefono_cliente": "123456789",
        }

    def agregar_juego(self, juego=None, cantidad=2):
        juego = juego or self.juego
        return self.client.post(
            reverse("detalle_juego", args=[juego.pk]),
            {"cantidad_juegos": cantidad},
        )

    def test_usuario_puede_pedir_y_el_pedido_usa_su_cuenta(self):
        respuesta_agregar = self.agregar_juego()
        self.assertRedirects(respuesta_agregar, reverse("carrito"))
        self.assertContains(
            self.client.get(reverse("carrito")),
            'aria-label="Mi pedido, 2 unidades"',
        )
        self.assertEqual(Pedido.objects.count(), 0)

        response = self.client.post(
            self.checkout_url,
            self.datos_checkout,
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "juegos/pedido_confirmado.html")
        pedido = Pedido.objects.get(nombre_cliente="Cliente de prueba")
        self.assertEqual(pedido.usuario, self.usuario)
        self.assertEqual(pedido.correo_cliente, self.usuario.email)
        self.assertEqual(pedido.juego, self.juego)
        self.assertEqual(pedido.cantidad_juegos, 2)
        self.assertEqual(pedido.total_pedido, 25980)
        self.assertContains(response, str(pedido.codigo))
        self.assertContains(response, "Juego para pedido")
        self.assertContains(response, "Cliente de prueba")
        self.assertContains(response, "2 unidad(es)")
        self.assertContains(response, "$25.980 CLP")
        self.assertContains(response, "Fecha:")

        response_recargada = self.client.get(response.redirect_chain[0][0])
        self.assertEqual(response_recargada.status_code, 200)
        self.assertEqual(Pedido.objects.count(), 1)

        self.juego.refresh_from_db()
        self.assertEqual(self.juego.stock, 2)

    def test_no_permite_pedir_mas_unidades_que_el_stock_disponible(self):
        response = self.agregar_juego(cantidad=5)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Solo hay 4 unidades disponibles.")
        self.assertEqual(Pedido.objects.count(), 0)
        self.juego.refresh_from_db()
        self.assertEqual(self.juego.stock, 4)

    def test_cantidad_debe_estar_entre_1_y_5(self):
        self.juego.stock = 10
        self.juego.save(update_fields=["stock"])

        for cantidad in (0, 6):
            with self.subTest(cantidad=cantidad):
                response = self.agregar_juego(cantidad=cantidad)

                self.assertEqual(response.status_code, 200)
                self.assertContains(
                    response,
                    "La cantidad debe estar entre 1 y 5.",
                )
                self.assertEqual(Pedido.objects.count(), 0)

        self.juego.refresh_from_db()
        self.assertEqual(self.juego.stock, 10)

    def test_pedido_ignora_nombre_y_correo_enviados_por_el_cliente(self):
        self.agregar_juego()
        datos_checkout = {
            **self.datos_checkout,
            "nombre_cliente": "Nombre falso",
            "correo_cliente": "falso@example.com",
        }

        response = self.client.post(
            self.checkout_url,
            datos_checkout,
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        pedido = Pedido.objects.get()
        self.assertEqual(pedido.usuario, self.usuario)
        self.assertEqual(pedido.nombre_cliente, "Cliente de prueba")
        self.assertEqual(pedido.correo_cliente, "cliente@example.com")

    def test_visitante_que_intenta_agregar_un_juego_vuelve_a_ese_juego_al_entrar(self):
        self.client.logout()
        detalle_url = reverse("detalle_juego", args=[self.juego.pk])

        response = self.client.post(
            detalle_url,
            {"cantidad_juegos": 1},
        )

        destino = urlparse(response.url)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(destino.path, reverse("login"))
        self.assertEqual(parse_qs(destino.query)["next"], [detalle_url])
        self.assertEqual(Pedido.objects.count(), 0)
        self.juego.refresh_from_db()
        self.assertEqual(self.juego.stock, 4)

        response = self.client.post(
            reverse("login"),
            {
                "username": "comprador",
                "password": "Clave-segura-123",
                "next": detalle_url,
            },
            follow=True,
        )

        self.assertEqual(response.redirect_chain[0][0], detalle_url)

    def test_visitante_no_puede_confirmar_pedido(self):
        self.client.logout()

        response = self.client.post(self.checkout_url, self.datos_checkout)

        destino = urlparse(response.url)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(destino.path, reverse("login"))
        self.assertEqual(
            parse_qs(destino.query)["next"],
            [reverse("carrito")],
        )
        self.assertEqual(Pedido.objects.count(), 0)

    def test_comprobante_propietario_es_visible(self):
        pedido = Pedido.objects.create(
            usuario=self.usuario,
            nombre_cliente="Cliente de prueba",
            correo_cliente=self.usuario.email,
            telefono_cliente="123456789",
            juego=self.juego,
            cantidad_juegos=1,
            total_pedido=self.juego.precio,
        )

        response = self.client.get(
            reverse("pedido_confirmado", args=[pedido.codigo])
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "juegos/pedido_confirmado.html")
        self.assertContains(response, str(pedido.codigo))

    def test_comprobante_de_otra_cuenta_responde_404(self):
        pedido = Pedido.objects.create(
            usuario=self.usuario,
            nombre_cliente="Cliente de prueba",
            correo_cliente=self.usuario.email,
            telefono_cliente="123456789",
            juego=self.juego,
            cantidad_juegos=1,
            total_pedido=self.juego.precio,
        )
        otra_cuenta = get_user_model().objects.create_user(
            username="otra_cuenta",
            email="otra@example.com",
            password="Clave-segura-123",
        )
        self.client.force_login(otra_cuenta)

        response = self.client.get(
            reverse("pedido_confirmado", args=[pedido.codigo])
        )

        self.assertEqual(response.status_code, 404)

    def test_visitante_se_envia_a_login_al_abrir_un_comprobante(self):
        pedido = Pedido.objects.create(
            usuario=self.usuario,
            nombre_cliente="Cliente de prueba",
            correo_cliente=self.usuario.email,
            telefono_cliente="123456789",
            juego=self.juego,
            cantidad_juegos=1,
            total_pedido=self.juego.precio,
        )
        self.client.logout()
        comprobante_url = reverse("pedido_confirmado", args=[pedido.codigo])

        response = self.client.get(comprobante_url)

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={comprobante_url}",
        )

    def test_mis_pedidos_muestra_solo_los_propios_en_orden_reciente(self):
        pedido_antiguo = Pedido.objects.create(
            usuario=self.usuario,
            nombre_cliente="Cliente de prueba",
            correo_cliente=self.usuario.email,
            telefono_cliente="123456789",
            juego=self.juego,
            cantidad_juegos=1,
            total_pedido=self.juego.precio,
        )
        pedido_reciente = Pedido.objects.create(
            usuario=self.usuario,
            nombre_cliente="Cliente de prueba",
            correo_cliente=self.usuario.email,
            telefono_cliente="123456789",
            juego=self.juego,
            cantidad_juegos=2,
            total_pedido=self.juego.precio * 2,
        )
        otra_cuenta = get_user_model().objects.create_user(
            username="otra_cuenta",
            email="otra@example.com",
            password="Clave-segura-123",
        )
        pedido_ajeno = Pedido.objects.create(
            usuario=otra_cuenta,
            nombre_cliente="Otra cuenta",
            correo_cliente=otra_cuenta.email,
            telefono_cliente="987654321",
            juego=self.juego,
            cantidad_juegos=1,
            total_pedido=self.juego.precio,
        )
        ahora = timezone.now()
        Pedido.objects.filter(pk=pedido_antiguo.pk).update(
            fecha_hora_pedido=ahora - timedelta(days=1)
        )
        Pedido.objects.filter(pk=pedido_reciente.pk).update(
            fecha_hora_pedido=ahora
        )

        response = self.client.get(reverse("mis_pedidos"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "juegos/mis_pedidos.html")
        self.assertEqual(
            list(response.context["pedidos"].values_list("pk", flat=True)),
            [pedido_reciente.pk, pedido_antiguo.pk],
        )
        self.assertContains(response, str(pedido_reciente.codigo))
        self.assertContains(response, str(pedido_antiguo.codigo))
        self.assertContains(response, "Juego para pedido")
        self.assertContains(response, "$25.980 CLP")
        self.assertNotContains(response, str(pedido_ajeno.codigo))

    def test_visitante_no_puede_ver_mis_pedidos(self):
        self.client.logout()

        response = self.client.get(reverse("mis_pedidos"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('mis_pedidos')}",
        )

    def test_menu_autenticado_muestra_enlace_a_mis_pedidos(self):
        response = self.client.get(reverse("home"))

        self.assertContains(response, reverse("mis_pedidos"))
        self.assertContains(response, "Mis pedidos")

    def test_no_acepta_pedido_si_juego_esta_agotado(self):
        self.juego.stock = 0
        self.juego.save(update_fields=["stock"])

        response = self.client.post(
            reverse("detalle_juego", args=[self.juego.pk]),
            {"cantidad_juegos": 1},
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(Pedido.objects.count(), 0)
        self.juego.refresh_from_db()
        self.assertEqual(self.juego.stock, 0)

    def test_pedido_no_admite_un_segundo_juego(self):
        otro_juego = Juego.objects.create(
            nombre="Otro juego para pedido",
            cantidad_jugadores=2,
            edad_minima=10,
            precio=5000,
            stock=2,
        )
        self.agregar_juego()
        respuesta_carrito = self.client.post(
            reverse("detalle_juego", args=[otro_juego.pk]),
            {"cantidad_juegos": 1},
            follow=True,
        )
        self.assertEqual(respuesta_carrito.status_code, 200)
        self.assertEqual(respuesta_carrito.redirect_chain[0][0], reverse("carrito"))
        self.assertContains(
            respuesta_carrito,
            "Juego para pedido",
        )
        self.assertContains(
            respuesta_carrito,
            "Solo puedes incluir un juego por pedido.",
        )
        self.assertEqual(Pedido.objects.count(), 0)
        self.juego.refresh_from_db()
        otro_juego.refresh_from_db()
        self.assertEqual(self.juego.stock, 4)
        self.assertEqual(otro_juego.stock, 2)

    def test_stock_se_revalida_al_confirmar_el_carrito(self):
        self.agregar_juego()
        self.juego.stock = 1
        self.juego.save(update_fields=["stock"])

        response = self.client.post(self.checkout_url, self.datos_checkout)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "juegos/carrito.html")
        self.assertContains(response, "Solo hay 1 unidad disponible.")
        self.assertEqual(Pedido.objects.count(), 0)
        self.juego.refresh_from_db()
        self.assertEqual(self.juego.stock, 1)

    def test_carrito_permite_actualizar_y_quitar_juegos(self):
        self.agregar_juego()

        response = self.client.post(
            reverse("actualizar_carrito", args=[self.juego.pk]),
            {"cantidad_juegos": 3},
        )
        self.assertRedirects(response, reverse("carrito"))
        self.assertEqual(
            self.client.get(reverse("carrito")).context["carrito_cantidad"],
            3,
        )

        response = self.client.post(
            reverse("quitar_del_carrito", args=[self.juego.pk]),
        )
        self.assertRedirects(response, reverse("carrito"))
        self.assertContains(
            self.client.get(reverse("carrito")),
            "Aún no has agregado un juego",
        )


class JuegoCategoriaAdminTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="test-password",
        )
        self.client.force_login(self.user)
        self.categorias = [
            Categoria.objects.create(nombre=f"Categoría {numero}")
            for numero in range(1, 4)
        ]
        self.juego = Juego.objects.create(
            nombre="Juego de prueba",
            cantidad_jugadores=4,
            edad_minima=8,
            precio=12990,
            stock=3,
        )
        self.juego.categorias.set(self.categorias)

    def test_juego_puede_tener_mas_de_dos_categorias(self):
        self.assertEqual(self.juego.categorias.count(), 3)

    def test_admin_permite_seleccionar_varias_categorias(self):
        response = self.client.get(reverse("admin:juegosmesa_juego_change", args=[self.juego.pk]))

        self.assertEqual(response.status_code, 200)
        campo = response.context["adminform"].form.fields["categorias"]
        self.assertEqual(len(campo.choices), 3)
        self.assertIn("categorias", admin.site._registry[Juego].filter_horizontal)

    def test_admin_muestra_si_el_juego_esta_agotado_o_no_disponible(self):
        Juego.objects.create(
            nombre="Juego agotado",
            cantidad_jugadores=2,
            edad_minima=8,
            precio=5000,
            stock=0,
        )
        Juego.objects.create(
            nombre="Juego no disponible",
            cantidad_jugadores=2,
            edad_minima=8,
            precio=5000,
            stock=3,
            disponibilidad=False,
        )

        response = self.client.get(reverse("admin:juegosmesa_juego_changelist"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Agotado")
        self.assertContains(response, "No disponible")

    def test_admin_muestra_el_precio_en_pesos_chilenos(self):
        response = self.client.get(reverse("admin:juegosmesa_juego_changelist"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "$12.990")


class PedidoAdminTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="test-password",
        )
        self.client.force_login(self.user)

    def crear_juego(self, nombre):
        return Juego.objects.create(
            nombre=nombre,
            cantidad_jugadores=4,
            edad_minima=8,
            precio=12990,
            stock=3,
        )

    def crear_pedido(self, juego, nombre, correo):
        return Pedido.objects.create(
            usuario=self.user,
            nombre_cliente=nombre,
            correo_cliente=correo,
            telefono_cliente="123456789",
            juego=juego,
            cantidad_juegos=1,
            total_pedido=juego.precio,
        )

    def test_admin_de_pedidos_carga_con_los_campos_del_modelo(self):
        categoria = Categoria.objects.create(nombre="Estrategia")
        juego = Juego.objects.create(
            nombre="Juego de prueba",
            cantidad_jugadores=4,
            edad_minima=8,
            precio=12990,
            stock=3,
        )
        juego.categorias.add(categoria)
        pedido = Pedido.objects.create(
            usuario=self.user,
            nombre_cliente="Cliente de prueba",
            correo_cliente="cliente@example.com",
            telefono_cliente="123456789",
            juego=juego,
            cantidad_juegos=2,
            total_pedido=25980,
        )

        response = self.client.get(reverse("admin:juegosmesa_pedido_changelist"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, str(pedido.codigo))
        self.assertContains(response, "Juego de prueba")
        self.assertContains(response, "Cliente de prueba")
        self.assertContains(response, "2")
        self.assertContains(response, "admin")
        self.assertIn("usuario", admin.site._registry[Pedido].list_display)
        self.assertIn("fecha_hora_pedido", admin.site._registry[Pedido].list_display)

    def test_admin_filtra_pedidos_por_juego(self):
        juego = self.crear_juego("Juego filtrado")
        otro_juego = self.crear_juego("Otro juego")
        pedido = self.crear_pedido(juego, "Cliente A", "a@example.com")
        self.crear_pedido(otro_juego, "Cliente B", "b@example.com")

        response = self.client.get(
            reverse("admin:juegosmesa_pedido_changelist"),
            {"juego": juego.pk},
        )

        self.assertEqual(response.status_code, 200)
        pedidos_mostrados = list(response.context["cl"].queryset)
        self.assertEqual([item.pk for item in pedidos_mostrados], [pedido.pk])

    def test_admin_busca_pedidos_por_nombre_o_correo(self):
        juego = self.crear_juego("Juego de búsqueda")
        pedido = self.crear_pedido(
            juego,
            "Cliente Buscable",
            "correo-buscable@example.com",
        )
        url = reverse("admin:juegosmesa_pedido_changelist")

        for termino in ("Cliente Buscable", "correo-buscable@example.com"):
            with self.subTest(termino=termino):
                response = self.client.get(url, {"q": termino})

                self.assertEqual(response.status_code, 200)
                self.assertContains(response, str(pedido.codigo))


class RegistrationTests(TestCase):
    def setUp(self):
        self.url = reverse("registro")
        self.data = {
            "username": "cliente_nuevo",
            "first_name": "Camila",
            "email": "camila@example.com",
            "password1": "Tablero!Azul2026",
            "password2": "Tablero!Azul2026",
        }

    def test_registro_crea_usuario_con_nombre_correo_y_contrasena(self):
        response = self.client.post(self.url, self.data, follow=True)

        self.assertEqual(response.status_code, 200)
        usuario = get_user_model().objects.get(username="cliente_nuevo")
        self.assertEqual(usuario.first_name, "Camila")
        self.assertEqual(usuario.email, "camila@example.com")
        self.assertTrue(usuario.check_password("Tablero!Azul2026"))
        self.assertContains(response, "Tu cuenta se creó correctamente.")

    def test_registro_rechaza_correo_ya_usado_sin_distinguir_mayusculas(self):
        get_user_model().objects.create_user(
            username="cliente_existente",
            email="camila@example.com",
            password="Clave-segura-123",
        )
        self.data["email"] = "CAMILA@example.com"

        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ya existe una cuenta con este correo.")
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_registro_rechaza_contrasenas_distintas(self):
        self.data["password2"] = "OtraClave!2026"

        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, 200)
        self.assertIn("password2", response.context["form"].errors)
        self.assertFalse(
            get_user_model().objects.filter(username="cliente_nuevo").exists()
        )


class AuthenticationSessionTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="cliente",
            first_name="Camila",
            email="camila@example.com",
            password="Clave-segura-123",
        )

    def test_visitante_ve_enlaces_para_entrar_y_registrarse(self):
        response = self.client.get(reverse("home"))

        self.assertContains(response, reverse("login"))
        self.assertContains(response, reverse("registro"))
        self.assertNotContains(response, "Salir")

    def test_pagina_login_muestra_formulario_estilizado(self):
        response = self.client.get(reverse("login"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'class="form-control"')

    def test_login_valido_inicia_sesion_y_muestra_el_nombre(self):
        response = self.client.post(
            reverse("login"),
            {"username": "cliente", "password": "Clave-segura-123"},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.wsgi_request.user.is_authenticated)
        self.assertContains(response, "Hola, Camila")
        self.assertContains(response, "Salir")

    def test_login_respeta_la_pagina_destino(self):
        destino = reverse("carrito")
        response = self.client.post(
            reverse("login"),
            {
                "username": "cliente",
                "password": "Clave-segura-123",
                "next": destino,
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.redirect_chain[0][0], destino)

    def test_login_invalido_no_inicia_sesion(self):
        response = self.client.post(
            reverse("login"),
            {"username": "cliente", "password": "incorrecta"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        self.assertTrue(response.context["form"].non_field_errors())

    def test_logout_por_post_cierra_sesion_y_vuelve_al_inicio(self):
        self.client.force_login(self.user)

        response = self.client.post(reverse("logout"), follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        self.assertContains(response, "Entrar")

    def test_logout_no_acepta_get(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("logout"))

        self.assertEqual(response.status_code, 405)
