# Bots y asistentes de IA

Dónde encontrar bots, cómo usar asistentes de IA con tu propia clave, cuánto cuesta y quién ve tu conversación con un bot.

## Qué es un bot en Nevod

Un bot es un miembro de la red como una persona, solo que responde un programa. Hay bots sencillos —por ejemplo, **Echo** en Nevod Open repite tus mensajes, una forma cómoda de comprobar que la conexión funciona— y **asistentes de IA** que responden con Claude, ChatGPT o Gemini.

## Dónde encontrar bots

- **Nodos** → toca un nodo: su página muestra los bots y las páginas que el nodo ofrece a sus usuarios. Toca un bot para abrir un chat con él. Si aún no estás registrado, la app te pide un nombre o apodo y te registra en ese nodo.
- **Contactos → En este nodo**: los bots de tu nodo de origen.

En Nevod Open funcionan ahora **AI Assistant**, un asistente para todo, y **Tolmach**, un traductor.

Los bots de los nodos privados los configura el administrador del nodo: qué bots tienes depende de tu nodo.

## Asistentes de IA con tu propia clave

Los asistentes de IA de Nevod no tienen un acceso de pago propio a Claude, ChatGPT o Gemini. Un bot responde con **tu propia clave**: así eliges tú el proveedor y le pagas directamente, y ni el nodo ni los desarrolladores de Nevod intervienen en ese pago.

**Cómo conectar una clave:**

1. Abre un chat con un asistente de IA. Aparece «Este bot responde con tu propia clave de IA.» → **Añadir clave de IA**.
2. Si el bot funciona con varios proveedores, elige el **Proveedor**: Claude (Anthropic), ChatGPT (OpenAI) o Gemini (Google).
3. Consigue una clave en el sitio web del proveedor: el enlace **¿Dónde consigo una clave?** lleva directamente a la página adecuada. Copia la clave y pégala en el campo **Pega tu clave de API**.
4. Lee adónde van tus mensajes, activa **Acepto** y toca **Comprobar y guardar**. La app comprueba que la clave funciona.

Listo: ya puedes escribir al bot. Para cambiar de proveedor o de clave, usa el botón **Cambiar** en el chat con el bot. Una clave por proveedor sirve para todos los bots: si ya hay una guardada, la app ofrece **Usar la clave guardada**.

## Fotos, mensajes de voz y vídeos

A un asistente de IA puedes enviarle algo más que texto. **⊕ → Foto o vídeo** y el micrófono funcionan en el chat con un bot igual que con una persona.

| Qué | Claude | ChatGPT | Gemini |
|---|---|---|---|
| Foto | ✓ | ✓ | ✓ |
| Mensaje de voz (hasta 10 minutos) | — | ✓ | ✓ |
| Vídeo (hasta 50 MB) | — | — | ✓ |

A un mensaje de voz el bot responde así: primero «Reconocido: …» —lo que ha oído— y debajo la respuesta. Si tu proveedor no entiende ese tipo de mensaje, el bot te dice la clave de qué proveedor necesita. Los documentos no se pueden enviar a un bot con **Archivo**.

El bot recuerda la última foto durante 10 minutos: puedes hacer más preguntas sobre ella sin volver a enviarla.

## Cómo responde el bot

- El bot responde en el idioma de la app, salvo que le pidas otro. El traductor Tolmach traduce al idioma de la app, y el texto que ya está en él, al inglés.
- Mientras el bot prepara la respuesta, arriba del chat aparece «escribiendo…».
- Las respuestas de la IA pueden tardar, sobre todo a mensajes de voz y vídeos con una clave gratuita. Si el proveedor no responde en el tiempo elegido, el bot avisa de que el proveedor de IA no responde.

## Ajustes de bots de IA

**Perfil → Seguridad → Ajustes de bots de IA**. El tiempo de espera y el límite de tokens también se pueden cambiar en la ventana de la clave, en el chat con el bot (botón **Cambiar**).

- **Claves guardadas.** Desliza una clave a la izquierda → **Eliminar clave**.
- **Esperar la respuesta**: 1, 3, 5 o 10 minutos, cuánto espera el bot la respuesta del proveedor.
- **Límite de tokens por respuesta**: de 1000 a 16 000, 8000 por defecto. El razonamiento del modelo y su respuesta comparten este límite. Si una respuesta no cabe, el bot lo dice: sube el límite. Un límite mayor puede costar más con tu clave.

Los ajustes son comunes a todos los bots y se guardan al instante.

## Cuánto cuesta

El proveedor cobra cada petición, con sus propias tarifas, de la cuenta a la que está vinculada tu clave. Para conversar con un asistente suelen ser importes pequeños; algunos proveedores tienen un nivel gratuito con límites. Consulta tarifas y límites en el sitio del proveedor; allí también puedes fijar un límite de gasto para la clave, así nunca gastarás más de lo que decidiste.

## Quién ve tu conversación con un bot de IA

Aquí está la diferencia con una conversación normal.

- **Tu clave** se guarda solo en tu teléfono. Con cada mensaje va cifrada al bot; el bot la usa para una petición al proveedor y no la guarda.
- **Tus mensajes al bot** los descifra el nodo en el que funciona el bot y los pasa al proveedor elegido; si no, la IA no podría responder. **El proveedor (Anthropic, OpenAI o Google) ve tu conversación con el bot** y la trata según sus propias normas.
- **Las fotos, los mensajes de voz y los vídeos** el bot los guarda en un archivo temporal solo hasta responder. Para Gemini, el vídeo se sube durante ese tiempo al almacenamiento de Google y se elimina después de la respuesta. La última foto el bot la guarda en memoria hasta 10 minutos y nunca la escribe en disco.
- Junto con la clave, la app comunica al bot el idioma de la app para que responda en él.
- Entre personas no cambia nada: las conversaciones entre personas no las ven ni los nodos ni los proveedores de IA.

Por eso, no envíes a los bots de IA nada que no quieras mostrar al proveedor: contraseñas, números de tarjeta, datos personales de otros. Más en la [Política de privacidad](../../privacy/), sección 5.

> Las respuestas de la IA pueden ser inexactas. Comprueba lo importante, sobre todo traducciones de documentos y cuestiones médicas, jurídicas y financieras.
