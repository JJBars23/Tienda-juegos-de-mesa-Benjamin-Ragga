from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.conf.urls.static import static
from django.conf import settings
from django.urls import include, path
from django.views.static import serve
from juegosmesa.forms import InicioSesionForm
from juegosmesa.api_views import (
    CategoriaPublicaViewSet,
    JuegoPublicoViewSet,
    PedidoViewSet,
)
import juegosmesa.views as views
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

api_router = DefaultRouter()
api_router.register(
    "categorias",
    CategoriaPublicaViewSet,
    basename="api-categoria",
)
api_router.register(
    "juegos",
    JuegoPublicoViewSet,
    basename="api-juego",
)
api_router.register("pedidos", PedidoViewSet, basename="api-pedido")

urlpatterns = [
    path('admin/', admin.site.urls),
    path("api/token/", TokenObtainPairView.as_view(), name="api-token-obtain"),
    path("api/token/refresh/", TokenRefreshView.as_view(), name="api-token-refresh"),
    path("api/", include(api_router.urls)),
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="juegos/login.html",
            authentication_form=InicioSesionForm,
            next_page="home",
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path(
        "logout/",
        auth_views.LogoutView.as_view(next_page="home"),
        name="logout",
    ),
    path("registro/", views.registro, name="registro"),
    path('', views.Home, name='home'),
    path("juegos/<int:pk>/", views.detalle_juego, name="detalle_juego"),
    path("carrito/", views.carrito, name="carrito"),
    path(
        "carrito/<int:pk>/actualizar/",
        views.actualizar_carrito,
        name="actualizar_carrito",
    ),
    path(
        "carrito/<int:pk>/quitar/",
        views.quitar_del_carrito,
        name="quitar_del_carrito",
    ),
    path(
        "carrito/confirmar/",
        views.confirmar_pedido,
        name="confirmar_pedido",
    ),
    path("mis-pedidos/", views.mis_pedidos, name="mis_pedidos"),
    path(
        "pedidos/<uuid:codigo>/confirmado/",
        views.pedido_confirmado,
        name="pedido_confirmado",
    ),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += staticfiles_urlpatterns()
else:
    urlpatterns += [
        path(
            "media/<path:path>",
            serve,
            {"document_root": settings.MEDIA_ROOT},
        ),
    ]