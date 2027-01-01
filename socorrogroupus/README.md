# socorrogroupus.com

Sitio estático, sin build. Se publica en Cloudflare Pages subiendo el contenido de esta carpeta (sin este README).

- Textos y enlaces: `index.html`
- Colores: variables al inicio de `assets/estilos.css`. El sitio usa azul marino (`data-color="marino"` en la etiqueta `<html>`); sin ese atributo queda en vino
- Formulario, calculadora, pestañas, menú y mapa: `assets/sitio.js`
- Seguridad: `_headers`. Un servicio externo nuevo (Pixel de Meta, Google Analytics, un chat) no carga hasta autorizar su dominio ahí
- Direcciones antiguas: `_redirects`

El formulario no guarda datos: arma el mensaje, incluido el texto de consentimiento, y lo abre en WhatsApp para que el cliente lo envíe.

`assets/logo.png` y `assets/logo-recortado.png` no se usan en la portada; se conservan porque ya estaban publicados y otras páginas pueden enlazarlos.
