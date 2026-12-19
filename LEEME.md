# Capri 1.3.1 para Windows 11

Abre **Capri.exe**. El ejecutable incluye Python, PySide6 y las láminas que has facilitado. Se conecta al Codex CLI de la instalación oficial de Codex para Windows. La versión comprobada en este equipo es 0.179.0-alpha.5.1. No hace falta abrir una consola.

## Primer acceso

1. Pulsa **Iniciar sesión con ChatGPT**. Autoriza tu cuenta en el navegador predeterminado. Puedes cancelar desde la ventana de Capri.
2. Al volver, comprueba el estado de conexión. En Ajustes puedes elegir un modelo de los que devuelve Codex. Si no eliges uno, decide el servidor.
3. Envía con Intro. Mayús + Intro añade una línea. El cuadrado detiene la respuesta. El signo + abre otra conversación y el reloj muestra las anteriores.
4. El icono de ajustes permite cerrar la sesión de Capri, cambiar el atajo, reducir el consumo, desactivar el guardado del historial o activar el inicio con Windows.

## Controles

Haz clic sobre la figura para alternar la ventana. Arrastra la figura para colocarla o usa la rueda para redimensionarla. El menú del botón derecho permite escoger monitor, esquina, tamaño y movimiento. También está disponible desde la bandeja del sistema. El atajo inicial es **Ctrl + Alt + C**. Si ya está reservado, elige otra letra en Ajustes.

Cerrar el panel deja la figura activa. Para cerrar la aplicación y su servidor, usa **Salir de Capri**.

Capri pasa al 46 % del tamaño elegido cuando está en reposo. Al recibir una respuesta crece suavemente y mantiene la escala completa durante la conversación. Puedes desmarcar **Miniatura en reposo** con el botón derecho para mantener el tamaño completo. La boca sigue la llegada del texto. No se usa el micrófono. La animación solicita un fotograma cada 16 ms en modo normal y cada 42 ms en modo de ahorro. La frecuencia real depende del equipo. En **Movimiento.mp4** se ven ejemplos de estas transiciones, el paseo y la postura sentada.

## Búsquedas, imágenes y tiempo

En el chat de ChatGPT, pide directamente la información que buscas. Por ejemplo, **«Busca los horarios de el Museo del Prado y comprueba la fuente oficial»**. El modelo puede buscar en Internet y solicitar la lectura de un resultado. La indicación **Extracto** remite al fragmento del buscador. **Fuente** indica que el lector recuperó texto de la página. Los resultados pueden ser incompletos si el sitio exige JavaScript o inicio de sesión, bloquea consultas o tarda demasiado en responder.

Las consultas web se envían a buscadores públicos, entre ellos Bing, Brave y DuckDuckGo. El lector usa solicitudes HTTPS públicas sin cookies y sin abrir páginas en tu navegador. No ejecuta scripts. Solo puede leer direcciones obtenidas de una búsqueda del turno activo. La aplicación descarta direcciones locales y redes privadas. Los enlaces que pulses tú se abren en el navegador. Evita incluir datos confidenciales en las búsquedas.

Para ver fotos, prueba **«Muéstrame fotos de un nogal»**, **«¿Y de un gato?»** y **«Otra foto»**. Las flechas recorren hasta tres imágenes. Pulsa una para ampliarla o el crédito para consultar la página original. Si la fuente proporciona la licencia, también puedes abrirla.

Capri consulta [Bing Imágenes](https://www.bing.com/images) con el filtro estricto solicitado. Cuando faltan resultados, consulta [Openverse](https://openverse.org/) y [Wikimedia Commons](https://commons.wikimedia.org/). Recibe vistas previas sin ejecutar la página original. Los buscadores pueden cambiar, limitar solicitudes o devolver imágenes poco relevantes. La búsqueda no garantiza que una fotografía sea auténtica o libre de derechos.

Capri compara los identificadores, las páginas y el aspecto de las miniaturas con lo que ya ha aparecido en la conversación, incluso al reabrirla si el historial está activo. Puede omitir fotos muy parecidas o pasar por alto una copia muy recortada. Si se agotan los resultados, te avisa. Cada chat nuevo empieza su propia selección. Los datos binarios de las imágenes quedan fuera del contexto del modelo.

Se incluye [Cat August 2010-4](https://commons.wikimedia.org/wiki/File:Cat_August_2010-4.jpg) de Alvesgaspar, con licencia [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/), como imagen de gato disponible sin conexión.

Para el tiempo, prueba **«¿Qué tiempo hace en Madrid?»**. Se mantiene la consulta directa de hoy, mañana y pasado mañana en [Open-Meteo](https://open-meteo.com/en/docs) para [uso personal no comercial](https://open-meteo.com/en/terms). Se consulta por el nombre del municipio que escribas. Las respuestas guardadas conservan la hora original de la consulta.

Las búsquedas automáticas están disponibles en ChatGPT. Ollama sigue en modo local. Las peticiones directas de fotos reconocidas por Capri y la consulta meteorológica específica se resuelven sin un turno de Codex. Las demás búsquedas solicitadas por el modelo forman parte del uso normal del plan.

## Suscripción y privacidad

Capri usa el [protocolo de Codex App Server](https://learn.chatgpt.com/docs/app-server), con JSON-RPC sobre stdio. El proceso de Codex tiene su propio directorio de configuración. Solo se admite el tipo de cuenta ChatGPT y se solicita el almacén de credenciales del sistema. La aplicación no examina el navegador ni necesita que pegues claves.

Pulsa **Queda…** para ver el consumo de cada periodo, su duración y su próxima renovación, cuando Codex la indica. Arriba figura el periodo con menor porcentaje disponible. Si has consumido el 38 % de un periodo, te queda el 62 % de ese periodo. Es una medida de uso de la cuenta y puede incluir otras sesiones.

Antes de enviar un mensaje al modelo de Codex se consulta la cuota incluida. Si el servidor la deniega, no puede confirmarla o indica una ventana agotada, el envío al modelo se bloquea. Pulsa la flecha circular para actualizar. Capri no activa pagos, compra créditos ni consume restablecimientos por iniciativa propia. El consumo simultáneo y los cambios de cuota durante una respuesta dependen de OpenAI. Si ya tienes créditos o recargas automáticas configuradas, consulta las [condiciones de uso de los créditos](https://help.openai.com/en/articles/12642688-chatgpt-rate-card-for-plus-pro-and-business).

Los hilos de Codex son efímeros. Capri comprueba que el servidor confirme el aislamiento, el modo de solo lectura y la ausencia de entornos. Acepta exactamente tres funciones de consulta durante el turno activo mediante las [herramientas dinámicas de App Server](https://learn.chatgpt.com/docs/app-server). Las funciones se llaman `buscar_internet`, `leer_fuente` y `mostrar_imagenes`. Se rechazan las solicitudes de comandos, permisos, gestión de archivos y demás acciones. Las opciones de aislamiento y cuota se comprobaron contra el esquema experimental de la versión instalada. Si una actualización deja de admitirlas, el envío se bloquea.

El historial de Capri se guarda en SQLite sin cifrado adicional en `%LOCALAPPDATA%\ProjectCapricorn\capri.sqlite3`. El historial muestra conversaciones propias de Capri. Al reabrir una se recupera el texto y, en el siguiente envío, se aporta el contexto reciente al mismo proveedor, hasta 30 mensajes y 24 000 caracteres. No se importa el historial de chatgpt.com. El guardado se puede desactivar. El historial ya guardado se borra por separado con el reloj. El borrado local no modifica la política de conservación del proveedor.

## Ollama opcional

Selecciona **Usar Ollama local**. Si aún no tienes [Ollama para Windows](https://ollama.com/download/windows), instálalo y descarga un modelo local desde su aplicación. Déjalo en ejecución y pulsa **Buscar modelos locales**. En Ajustes podrás elegir entre los modelos detectados. Capri consulta el servicio de bucle local en 127.0.0.1, puerto 11434, sin proxy ni redirecciones. Excluye los modelos identificados como remotos. Cambiar de proveedor abre otro chat. No se trasladan mensajes automáticamente.

## Verificación y alcance

Se verificaron el ejecutable, la conexión con Codex, la invocación de búsqueda y lectura desde una sesión de ChatGPT, y la recuperación de imágenes de nogal y gato en la interfaz. Algunas páginas agotaron el tiempo de espera al probar la lectura. Las pruebas automáticas incluyen respuestas simuladas, validación de aislamiento, rechazo de destinos privados y recuperación de galerías. La generación con un modelo de Ollama instalado sigue pendiente de prueba.

Esta versión cubre el escritorio y el chat. La voz, las acciones sobre el equipo y el instalador pertenecen a fases posteriores. El ejecutable es portátil y carece de firma digital.

## Código

En `src` están el código, los recursos de la aplicación y 35 pruebas. Para reconstruir en Windows con Python 3.13, desde la carpeta de código, usa los comandos siguientes en un entorno virtual.

```powershell
python -m pip install PySide6-Essentials==6.12.1 PyInstaller==6.22.3
python -m unittest discover -v
python -m PyInstaller --onefile --windowed --name Capri --icon Capri.ico --add-data "media:media" main.py
```
