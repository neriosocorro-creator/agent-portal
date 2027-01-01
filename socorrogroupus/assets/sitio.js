(function () {
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  // Menú móvil
  var barra = $('.barra'), boton = $('.abrir'), menu = $('#menu');
  function abierto() { return boton.getAttribute('aria-expanded') === 'true'; }
  function alternar(si) {
    menu.classList.toggle('abierto', si);
    boton.setAttribute('aria-expanded', si);
    boton.setAttribute('aria-label', si ? 'Cerrar menú' : 'Abrir menú');
  }
  boton.addEventListener('click', function () { alternar(!abierto()); });
  menu.addEventListener('click', function (e) { if (e.target.closest('a')) alternar(false); });
  document.addEventListener('click', function (e) { if (abierto() && !barra.contains(e.target)) alternar(false); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && abierto()) { alternar(false); boton.focus(); } });

  // Pestañas de servicios
  var tabs = $$('[role=tab]');
  function elegir(t, foco) {
    tabs.forEach(function (x) {
      var si = x === t;
      x.setAttribute('aria-selected', si);
      x.tabIndex = si ? 0 : -1;
      $('#' + x.getAttribute('aria-controls')).hidden = !si;
    });
    if (foco) t.focus();
  }
  tabs.forEach(function (t, i) {
    t.addEventListener('click', function () { elegir(t); });
    t.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') elegir(tabs[(i + (e.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length], true);
    });
  });

  // Formulario: arma el mensaje y lo abre en WhatsApp. No pasa por ningún servidor.
  var form = $('#solicitud'), listo = $('#listo'), obligatorios = $$('[required]', form);
  function avisar(c) { // avisos en español aunque el teléfono esté en inglés
    c.setCustomValidity('');
    if (c.validity.valueMissing) c.setCustomValidity(c.type === 'checkbox' ? 'Marque esta casilla para que podamos contactarle.' : 'Complete este campo, por favor.');
    else if (c.validity.patternMismatch) c.setCustomValidity(c.title);
  }
  function mostrar(enviado) {
    form.hidden = enviado;
    listo.hidden = !enviado;
    (enviado ? listo : $('#f-nombre')).focus();
  }
  $('[type=submit]', form).addEventListener('click', function () { obligatorios.forEach(avisar); });
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var mensaje = $('#f-mensaje').value.trim();
    var texto = encodeURIComponent([
      'Hola, soy ' + $('#f-nombre').value.trim() + '.',
      'Tema: ' + $('#f-tema').value,
      'Teléfono: ' + $('#f-telefono').value.trim()
    ].concat(mensaje ? 'Mensaje: ' + mensaje : [], '', $('.consentimiento span', form).textContent).join('\n'));
    $('#listo-wa').href = form.action + '?text=' + texto;
    $('#listo-correo').href = 'mailto:contacto@socorrogroupus.com?subject=Solicitud%20desde%20la%20web&body=' + texto;
    mostrar(true);
    $('#listo-wa').click();
  });
  $('#listo-volver').addEventListener('click', function () { mostrar(false); });

  // Los botones de cada servicio dejan el tema elegido en el formulario
  $$('[data-tema]').forEach(function (a) {
    a.addEventListener('click', function () {
      $('#f-tema').value = a.dataset.tema;
      form.hidden = false;
      listo.hidden = true;
    });
  });

  // Calculadora: costo mediano NFDA menos lo ahorrado
  var calc = $('#calc'), rango = $('#ahorro');
  function usd(n) { return '$' + n.toLocaleString('en-US'); }
  function calcular() {
    var costo = +$('input[name=tipo]:checked', calc).value, ahorro = +rango.value;
    $('#ahorro-v').textContent = usd(ahorro);
    $('#falta').textContent = usd(Math.max(0, costo - ahorro));
    rango.style.setProperty('--p', (ahorro / rango.max * 100) + '%');
  }
  calc.addEventListener('input', calcular);
  calcular();

  // Mapa de estados (la lista completa está debajo, para teclado y lectores de pantalla)
  var mapa = $('#mapa-estados'), salida = $('#mapa-estado'), texto = salida.textContent;
  $$('.st', mapa).forEach(function (t) {
    function ver() {
      salida.textContent = t.dataset.n + (t.dataset.on === '1'
        ? ' — Senior Life opera aquí: puede contratarse con el equipo'
        : ' — todavía sin operación de Senior Life');
    }
    t.addEventListener('mouseenter', ver);
    t.addEventListener('click', ver);
  });
  mapa.addEventListener('mouseleave', function () { salida.textContent = texto; });

  // Texto que se va encendiendo al bajar
  var frase = $('[data-palabras]');
  var palabras = frase.textContent.split(' ').map(function (p) {
    var s = document.createElement('span');
    s.textContent = p;
    return s;
  });
  frase.textContent = '';
  palabras.forEach(function (s) { frase.append(s, ' '); });
  function encender() {
    var r = frase.getBoundingClientRect(), vh = innerHeight;
    var avance = (vh * 0.85 - r.top) / (r.height + vh * 0.3);
    palabras.forEach(function (p, i) { p.classList.toggle('ya', i / palabras.length < avance); });
  }
  addEventListener('scroll', encender, { passive: true });
  encender();

  // Aparición suave de los bloques
  if (!('IntersectionObserver' in window)) return;
  var bloques = $$('.cabeza,.panel,.calc,.precios,.sobre>*,.pasos li,.resena,.llamado,.perfiles article,.mapa,.medios a,#solicitud');
  var ojo = new IntersectionObserver(function (es) {
    es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('ya'); ojo.unobserve(e.target); } });
  }, { rootMargin: '0px 0px -6% 0px' });
  bloques.forEach(function (b) { b.classList.add('sube'); ojo.observe(b); });
})();
