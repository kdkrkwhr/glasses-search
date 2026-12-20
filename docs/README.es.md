# glasses-search

[English](../README.md) | [한국어](README.ko.md) | [日本語](README.ja.md) | [简体中文](README.zh-CN.md) | **Español** | [Português (Brasil)](README.pt-BR.md)

Lee el resumen que publica cada sitio web en un **simulador de gafas inteligentes de 32 columnas y 8 líneas**. Introduce la URL de una página para ver el título, el resumen, la fuente y la fecha en que el sitio comprobó la información. El lector funciona en tu equipo sin un modelo de IA.

Esta primera versión experimental (MVP) funciona en la terminal y en una ventana de escritorio. [DeviceAdapter](../glasses/display.py) define cómo enviar el contenido de una pantalla al dispositivo. Aún no se han conectado ni probado gafas físicas ni SDK.

## Prueba sin conexión

Ejecuta estos comandos desde la raíz del repositorio. El cliente usa solo la biblioteca estándar de Python y se ha probado con Python 3.13. Los ejemplos de [tres sitios ficticios](../glasses/samples.py) funcionan sin conexión a Internet.

```sh
python -B -m glasses --demo library
python -B -m glasses --demo trail
python -B -m glasses --demo museum --size 24x6
```

El ejemplo de la biblioteca incluye una fecha de comprobación. El del sendero la omite, por lo que la pantalla muestra `확인일 미상` (fecha de comprobación desconocida).

Para abrir el simulador de escritorio necesitas Python con soporte para Tk y un entorno gráfico.

```sh
python -B -m glasses
```

La interfaz está en coreano. Pega la URL de una página HTTPS pública y pulsa **읽기** (Leer). **복사** (Copiar) copia la URL completa de la página o de la fuente. En la terminal, sustituye `PAGE_URL` por la dirección de la página en `python -B -m glasses "PAGE_URL"`.

- Elige `24x6`, `32x8` (predeterminado) o `40x10`. Usa las flechas de **요약** (Resumen) o Re Pág/Av Pág para leer el resumen completo. Las flechas de **출처** (Fuente) o Alt + ←/→ cambian la fuente sin cambiar de página. **반투명 창** abre una vista semitransparente. Esc la cierra.
- **최근 저장본** recupera de la memoria el último resumen obtenido en línea. Se borra al cerrar la aplicación. La hora que aparece junto a la copia indica cuándo se descargó. Si falla una nueva consulta, se muestra el error.
- En Windows, **화면 낭독** lee la pantalla actual en voz alta. **음성 명령** activa el micrófono para una sola orden al pulsar el botón. Ambas funciones usan componentes locales de Windows. El reconocimiento requiere un motor instalado de coreano o inglés de EE. UU. Las órdenes en inglés son `next`, `previous`, `next source`, `previous source` y `read`.

## Comprobar páginas públicas

```sh
python -B -m glasses --check https://moatownmap.com/ https://moatownmap.com/qa.html
```

El [comando de comprobación](../glasses/check.py) envía solicitudes reales. Imprime una línea JSON por URL, en el orden de entrada, con el estado HTTP, los tiempos en milisegundos y el resultado. Si alguna comprobación falla, devuelve el código 1. El ejemplo del museo incluye una [página HTML](../examples/museum/index.html) y un [resumen JSON](../examples/museum/guide.json) independientes. Antes de publicarlos, sustituye `https://museum.example/` en el JSON por la URL canónica de tu página.

## Cómo publicar un resumen en un sitio web

«Resumen de contexto de IA» es un nombre provisional. El [lector v1](../glasses/brief.py) sigue una convención experimental sin carácter de estándar oficial. Busca un único enlace explícito al resumen en el `<head>` del HTML inicial. No ejecuta JavaScript ni intenta adivinar la ruta del archivo.

```html
<link rel="canonical" href="https://books.example/visit/hours">
<link id="context-brief" rel="alternate" type="application/json" href="/notes/open.json">
```

En este sitio ficticio, `/notes/open.json` devuelve una respuesta de tipo `application/json` codificada en UTF-8.

```json
{
  "version": 1,
  "page_url": "https://books.example/visit/hours",
  "type": "library",
  "title": "Biblioteca Luz de Luna",
  "summary": "De lunes a viernes abrimos hasta las 21:00. El buzón de devoluciones está a la derecha de la entrada principal.",
  "source_url": "https://books.example/guide#hours",
  "checked_on": "2026-12-18"
}
```

`version` debe ser el entero `1`. `page_url` debe coincidir con la URL canónica declarada en el HTML. Si no se declara, se usa la URL final de la página. `type`, `title` y `summary` deben ser cadenas de texto no vacías. Cada sitio puede definir sus propios tipos. `source_url` y `checked_on` son opcionales.

## Cómo interpretar la pantalla

- Cada fuente aparece con la fecha de comprobación de ese elemento (`YYYY-MM-DD`). Los datos ausentes se muestran como desconocidos. El lector avisa si la fecha está en el futuro, si han pasado más de 30 días o si la cobertura es parcial. No comprueba de forma independiente la veracidad del contenido.
- `snapshot_date` es la fecha de referencia del conjunto de datos. El lector toma la fecha de comprobación de `stage.checked_on` para la etapa de un proyecto, de `verified_on` para cada noticia y de `checked_on` para cada tema de preguntas y respuestas.
- Hay mensajes distintos para la ausencia de resumen, una versión incompatible, datos inválidos, una página que no coincide, una solicitud bloqueada y un fallo de red.

## Límites de red y pruebas

El [cliente HTTP](../glasses/transport.py) solo accede a direcciones HTTPS públicas por el puerto 443. Los enlaces a los resúmenes y las redirecciones deben mantener el mismo origen que la página. Las fuentes citadas pueden estar en otros sitios y no se consultan automáticamente. El tiempo de espera es de 8 segundos por solicitud y se permiten hasta 3 redirecciones por recurso. Solo se admiten respuestas UTF-8 sin comprimir, con un límite de 512 KiB para HTML y 64 KiB para JSON.

```sh
python -B -m unittest discover -s tests -v
```

Las pruebas sin conexión cubren el [descubrimiento y la validación](../tests/test_brief.py), los [cinco tipos de resumen de Moatown](../tests/test_moatown.py), las [restricciones de red](../tests/test_transport.py) y la [distribución y los controles de la pantalla](../tests/test_display.py). Las pruebas de Tk se omiten si falta Tk o no hay entorno gráfico.
