![Capri saluda, guiña un ojo y flota sobre una ciudad de neón en una animación ASCII](./Capri.gif)

# Project Capricorn

Capri es una compañera animada para Windows 11. Se queda en miniatura mientras trabajas, crece al conversar y muestra las fotos dentro del chat. Puedes hablar con ella mediante tu suscripción de ChatGPT en Codex o elegir un modelo local de Ollama.

**[Descargar Capri 1.3.1 para Windows x64](https://github.com/zEaSy021/project-capricorn/releases/download/v1.3.1/Capri.exe)** · [Guía de uso](LEEME.md) · [Ver la animación](Movimiento.mp4) · [ASCII en texto](CAPRI.txt)

## Primeros pasos

1. Abre `Capri.exe` con Codex para Windows instalado. El ejecutable portátil se distribuye sin firma digital.
2. Pulsa **Iniciar sesión con ChatGPT** y completa el acceso en el navegador. También puedes elegir **Ollama local** si tienes un modelo descargado.
3. Pulsa **Ctrl + Alt + C** para abrir el chat. El menú del botón derecho sobre Capri permite ajustar tamaño, monitor y movimiento.

## Una conversación con fotos

| Escribe | Qué hace Capri |
| --- | --- |
| «Muéstrame una foto de un gato» | Busca en Bing Imágenes y muestra hasta tres miniaturas. Si hacen falta más, consulta Openverse y Wikimedia Commons. |
| «Otra foto» | Conserva el tema y descarta las fotos que ya aparecieron en ese chat. |
| «¿Y de un gato naranja?» | Cambia la búsqueda y mantiene el filtro de duplicados. |

Pulsa la foto para ampliarla o usa las flechas de la galería. El crédito abre la fuente. Si guardas el historial, Capri recuerda las imágenes al reabrir el chat. Los buscadores pueden devolver resultados incompletos o imágenes que se parezcan entre sí.

## Privacidad y control

La conexión con Codex App Server se realiza por JSON-RPC sobre stdio. El modelo solo puede solicitar búsquedas web, lectura de resultados o imágenes. Capri rechaza comandos y cambios en archivos. Las búsquedas envían el tema a servicios externos en modo ChatGPT. Ollama permanece en modo local. El historial es local y opcional. La descarga no incluye una sesión de ChatGPT. Cada persona inicia sesión con su propia cuenta o utiliza Ollama.

Capri muestra la cuota de Codex y permite cambiar a Ollama a mano. No solicita claves de API ni activa compras o recargas. Consulta [los detalles de la suscripción y el almacenamiento](LEEME.md#suscripción-y-privacidad).

## Desarrollo

El código fuente se encuentra en [src](src). Consulta las [instrucciones de compilación y pruebas](LEEME.md#código) para Python 3.13 y PySide6.

Proyecto personal de fans. El personaje y las referencias visuales pertenecen a sus respectivos titulares. Las fotos de Internet conservan las condiciones de sus fuentes. La [foto local de Alvesgaspar](https://commons.wikimedia.org/wiki/File:Cat_August_2010-4.jpg) se distribuye bajo [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).
