# Tienda de Juegos de Mesa

Aplicación web desarrollada con Django para consultar un catálogo de juegos,
registrar cuentas, iniciar sesión, crear pedidos y consultar comprobantes.
También ofrece una API pública con Django REST Framework y una API privada
protegida con JWT.

## Integrantes

- Benjamin Ragga

## Estado del despliegue

El proyecto **no se ha desplegado en ningún servidor**. Por lo tanto, todavía no
tiene una URL pública HTTPS. Se puede ejecutar y probar localmente siguiendo las
instrucciones de esta página.

Repositorio:
<https://github.com/JJBars23/Tienda-juegos-de-mesa-Benjamin-Ragga>

## Ejecutar el proyecto en local

Requisitos:

- Python 3.14 o compatible
- Git

En Windows:

```powershell
git clone https://github.com/JJBars23/Tienda-juegos-de-mesa-Benjamin-Ragga.git
cd Tienda-juegos-de-mesa-Benjamin-Ragga

py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

python manage.py migrate
python manage.py runserver
```

Abre <http://127.0.0.1:8000/>.

Para ejecutar las pruebas:

```powershell
python manage.py test
python manage.py check
python manage.py makemigrations --check --dry-run
```

## Usuarios de prueba

Todos los usuarios de prueba utilizan la contraseña `Inacap.2026`.

| Usuario | Contraseña | Grupo | Staff | Superusuario |
|---|---|---|---:|---:|
| `admin` | `Inacap.2026` | Ninguno | Sí | Sí |
| `bodega` | `Inacap.2026` | Bodega | Sí | No |
| `cliente1` | `Inacap.2026` | Ninguno | No | No |
| `cliente2` | `Inacap.2026` | Ninguno | No | No |

La cuenta `bodega` puede acceder al panel según los permisos asignados al
grupo Bodega. `cliente1` tiene pedidos de prueba asociados y `cliente2` tiene
al menos dos pedidos de prueba.

## Rutas del sitio

| Método | Ruta | Acceso | Descripción |
|---|---|---|---|
| GET | `/` | Público | Catálogo de juegos disponibles |
| GET | `/juegos/<id>/` | Público | Detalle de un juego |
| GET | `/registro/` | Público | Formulario de registro |
| POST | `/registro/` | Público | Crea una cuenta |
| GET | `/login/` | Público | Inicio de sesión |
| POST | `/login/` | Público | Valida las credenciales e inicia sesión |
| POST | `/logout/` | Sesión iniciada | Cierre de sesión |
| GET | `/carrito/` | Público | Muestra el carrito de la sesión |
| POST | `/juegos/<id>/` | Público | Agrega el juego al carrito |
| POST | `/carrito/<id>/actualizar/` | Público | Actualiza la cantidad en el carrito |
| POST | `/carrito/<id>/quitar/` | Público | Quita un juego del carrito |
| POST | `/carrito/confirmar/` | Sesión iniciada | Crea el pedido y descuenta stock |
| GET | `/mis-pedidos/` | Sesión iniciada | Lista los pedidos del usuario |
| GET | `/pedidos/<codigo>/confirmado/` | Propietario | Comprobante del pedido |
| GET | `/admin/` | Staff | Administración de categorías, juegos y pedidos |

Para comprar se requiere iniciar sesión. Si un usuario intenta comprar sin
sesión, Django lo redirige al login y vuelve al juego solicitado después del
inicio de sesión.

## API REST

Los siguientes ejemplos usan Bash (Linux/macOS/Git Bash) y `curl`. En Windows,
puedes ejecutar las solicitudes desde Thunder Client o usar `curl.exe` en
PowerShell. Sustituye `http://127.0.0.1:8000` por el dominio HTTPS después de
desplegar el proyecto.

### Endpoints y métodos

| Método | Ruta | ¿Requiere token? | Acceso y respuesta |
|---|---|---|---|
| GET | `/api/categorias/` | No | Lista categorías |
| GET | `/api/juegos/` | No para público; token para ver juegos no disponibles como staff | Lista juegos disponibles, incluso agotados |
| GET | `/api/juegos/?categoria=2&buscar=catan` | No | Filtra por categoría y busca por nombre |
| GET | `/api/juegos/<id>/` | No | Detalle de juego disponible; si no existe o no está disponible, responde 404 |
| PATCH | `/api/juegos/<id>/` | Sí, usuario staff | Actualiza precio, stock o disponibilidad; otros usuarios reciben 403 |
| POST | `/api/pedidos/` | Sí, usuario autenticado | Crea un pedido a nombre del usuario del token |
| GET | `/api/pedidos/` | Sí, usuario autenticado | Lista solo los pedidos propios |
| GET | `/api/pedidos/<id>/` | Sí, usuario autenticado | Detalle propio; un pedido ajeno responde 404 |
| POST | `/api/token/` | No; requiere usuario y contraseña | Entrega tokens `access` y `refresh` |
| POST | `/api/token/refresh/` | Requiere token `refresh` | Entrega un nuevo token `access` |

No se implementan escrituras de categorías, `PUT` de juegos, ni modificaciones
o eliminaciones de pedidos. Las solicitudes a métodos no permitidos responden
405. El token de acceso dura 30 minutos como máximo.

### Ejemplos de solicitudes

Listar categorías:

```bash
curl http://127.0.0.1:8000/api/categorias/
```

Listar juegos filtrando y buscando:

```bash
curl "http://127.0.0.1:8000/api/juegos/?categoria=2&buscar=catan"
```

Obtener access y refresh tokens:

```bash
curl -X POST http://127.0.0.1:8000/api/token/ \
  -H "Content-Type: application/json" \
  -d '{"username":"cliente1","password":"Inacap.2026"}'
```

Renovar el access token:

```bash
curl -X POST http://127.0.0.1:8000/api/token/refresh/ \
  -H "Content-Type: application/json" \
  -d '{"refresh":"<REFRESH_TOKEN>"}'
```

Las rutas privadas reciben:

```text
Authorization: Bearer <ACCESS_TOKEN>
```

Listar pedidos propios:

```bash
curl http://127.0.0.1:8000/api/pedidos/ \
  -H "Authorization: Bearer <ACCESS_TOKEN>"
```

Crear un pedido:

```bash
curl -X POST http://127.0.0.1:8000/api/pedidos/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  -d '{"juego":3,"cantidad_juegos":1,"telefono_cliente":"912345678"}'
```

Actualizar un juego con token de staff:

```bash
curl -X PATCH http://127.0.0.1:8000/api/juegos/3/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  -d '{"precio":24990,"stock":10,"disponibilidad":true}'
```

La API reutiliza las reglas del sitio: cantidad entre 1 y 5, juego disponible,
stock suficiente y descuento automático. Sin token, las rutas privadas
responden 401; los usuarios no staff reciben 403 al actualizar juegos; pedidos
ajenos responden 404 y pedidos inválidos responden 400 con un mensaje.

## Datos y archivos incluidos

El repositorio incluye:

- Base de datos SQLite de desarrollo.
- Imágenes de los juegos.
- Archivo `requirements.txt`.
- Migraciones de Django.
- Declaración de uso de IA en `USO_IA.md`.

No se deben subir al repositorio el entorno virtual, la caché de Python, claves
privadas ni archivos con variables secretas del servidor.
