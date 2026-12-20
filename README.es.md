# glasses-search

[English](README.md)

Un cliente experimental para encontrar resúmenes de contexto de IA publicados por sitios web y mostrarlos en gafas inteligentes. Permite consultar el contexto de una página de un vistazo sin perder el acceso a la fuente.

> Estado: solo planificación. Aún no hay cliente ejecutable, dispositivo compatible ni formato de resumen implementado.

## Cómo funciona

| 🌐 Sitio web | → | 📄 Resumen de contexto de IA | → | 🕶 Gafas inteligentes |
| --- | --- | --- | --- | --- |
| Publica el contexto de la página | | Datos, fuente y fecha | | Vista de un vistazo |

Un sitio participante publica un resumen para una página. El cliente lo descubre y obtiene, y presenta una vista compacta con enlace a la fuente y fecha cuando estén disponibles. Si no hay resumen, debe indicarlo en lugar de inventar una respuesta.

## Un posible uso

En la página de un proyecto vecinal, una persona podría ver de un vistazo su nombre, etapa actual y último aviso, y abrir la fuente original para más detalles. Es una ilustración, no una función activa; otros sitios podrían publicar resúmenes adaptados a sus páginas.

## Primer hito

| Paso | Resultado previsto |
| --- | --- |
| Descubrir | Definir un resumen versionado y detectable, y publicar un ejemplo desde un sitio. |
| Mostrar | Obtener el resumen y mostrar datos clave, fuente y fecha en un visor mínimo. |
| Probar | Probar un dispositivo o simulador; verificar límites de entrada, red y pantalla. |

## Límites de diseño

“Resumen de contexto de IA” es un término de trabajo, no un estándar adoptado. Aún hay que diseñar el descubrimiento, el esquema, la actualidad y el manejo de errores. Si falta la fecha o la fuente, o están desactualizadas, el resumen no debe considerarse información actual verificada.

Quedan por evaluar la elección del dispositivo, el SDK, los permisos, la conectividad y las limitaciones de entrada y pantalla; no se promete compatibilidad. Este repositorio es un concepto de cliente. Cada sitio participante publicaría y mantendría su propio contexto.
