Este proyecto contó con la asistencia de GitHub Copilot para depuración de errores, apoyo en la definición de modelos y migraciones para pedidos de un solo juego, generación de pruebas automatizadas y diseño estético de la página. La lógica de negocio, integración y validación final fueron supervisadas manualmente ejecutando la suite de pruebas y los chequeos de integridad de Django (manage.py test).

Luego de revisar la pauta, se utilizó IA para analizar la complejidad del código y eliminar el sistema de múltiples juegos en un solo pedido.

Para el Taller final, se utilizó GitHub Copilot como apoyo para implementar el registro de cuentas, validar correos únicos y preparar pruebas automatizadas. El código y las pruebas se revisaron y ejecutaron localmente.

También se utilizó para integrar el inicio y cierre de sesión de Django, adaptar el menú según la sesión y probar accesos válidos e inválidos y el cierre por POST.

Para exigir sesión en las compras y asociar cada pedido al usuario autenticado, se utilizó GitHub Copilot para modificar la vista de compra y preparar pruebas de redirección, propiedad del pedido y datos tomados desde la cuenta. Los cambios se verificaron con la suite local.

Para proteger los comprobantes, se utilizó GitHub Copilot para limitar la consulta al usuario autenticado y probar acceso propio, acceso ajeno (404) y acceso sin sesión (redirigido al login).

Para implementar “Mis pedidos”, se utilizó GitHub Copilot para filtrar los pedidos por la cuenta autenticada, ordenarlos por fecha y preparar pruebas de aislamiento entre cuentas y acceso requerido.

Para la API pública de categorías y juegos, se utilizó GitHub Copilot para crear serializers de solo lectura, filtros combinables por categoría y nombre y pruebas de acceso anónimo, detalle, imágenes y rechazo de escrituras.

Para la API privada se utilizó GitHub Copilot para configurar JWT, limitar pedidos por usuario y permitir actualizar juegos solo al staff. Las validaciones y la transacción de stock se extrajeron a lógica compartida para usarla tanto desde el sitio como desde la API; se añadieron pruebas de tokens, permisos, propiedad y stock.

## Uso de IA en el Taller final

Se utilizó GitHub Copilot en Visual Studio Code como asistente durante el
análisis de la pauta, la implementación, la depuración y la preparación de
pruebas. La asistencia se aplicó a estas partes del proyecto:

- Registro de cuentas con correo único, inicio y cierre de sesión y menú según
  el estado de autenticación.
- Asociación de pedidos a la cuenta autenticada, página de pedidos propios y
  protección de comprobantes.
- API pública del catálogo y API privada con JWT, permisos por rol y filtros.
- Extracción de las validaciones de cantidad y stock a lógica compartida, y
  creación transaccional de pedidos.
- Preparación y ejecución de pruebas automatizadas para autenticación,
  propiedad de pedidos, permisos y stock.
- Preparación de usuarios y pedidos de prueba, y redacción del README y de una
  guía de estudio para la revisión presencial.
- Análisis de alternativas de despliegue y preparación temporal de archivos
  para Railway. El proyecto no se publicó en Railway ni en otro servidor; no
  existe una URL pública.

La asistencia de IA no reemplaza la comprensión del proyecto: antes de la
revisión presencial, el estudiante debe poder explicar las decisiones y el
funcionamiento de las partes implementadas. Las pruebas automatizadas se
ejecutaron localmente durante el desarrollo.