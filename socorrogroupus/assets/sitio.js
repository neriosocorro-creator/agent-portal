(function () {
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  // Menú móvil
  var boton = $('.abrir'), menu = $('#menu');
  function alternar(abierto) {
    menu.classList.toggle('abierto', abierto);
    boton.setAttribute('aria-expanded', abierto);
    boton.setAttribute('aria-label', abierto ? 'Cerrar menú' : 'Abrir menú');
  }
  boton.addEventListener('click', function () { alternar(boton.getAttribute('aria-expanded') !== 'true'); });
  menu.addEventListener('click', function (e) { if (e.target.closest('a')) alternar(false); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') alternar(false); });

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
  elegir(tabs[0]);

  // Los botones de cada servicio dejan el tema elegido en el formulario
  $$('[data-tema]').forEach(function (a) {
    a.addEventListener('click', function () { $('#f-tema').value = a.dataset.tema; });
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

  // Mapa de estados
  var mapa = $('#mapa-estados'), salida = $('#mapa-estado'), texto = salida.textContent;
  $$('.st', mapa).forEach(function (t) {
    function ver() {
      salida.textContent = t.dataset.n + (t.dataset.on === '1'
        ? ' — Senior Life opera aquí: puede contratarse con el equipo'
        : ' — todavía sin operación de Senior Life');
    }
    ['mouseenter', 'focus', 'click'].forEach(function (ev) { t.addEventListener(ev, ver); });
  });
  mapa.addEventListener('mouseleave', function () { salida.textContent = texto; });

  // Texto que se va encendiendo al bajar
  var frase = $('[data-palabras]');
  frase.innerHTML = frase.textContent.split(' ').map(function (p) { return '<span>' + p + '</span>'; }).join(' ');
  var palabras = $$('span', frase);
  function encender() {
    var r = frase.getBoundingClientRect(), vh = innerHeight;
    var avance = (vh * 0.85 - r.top) / (r.height + vh * 0.3);
    palabras.forEach(function (p, i) { p.classList.toggle('ya', i / palabras.length < avance); });
  }
  addEventListener('scroll', encender, { passive: true });
  encender();

  // Aparición suave de los bloques
  var bloques = $$('.cabeza,.panel,.calc,.precios,.sobre>*,.pasos li,.resena,.llamado,.perfiles article,.mapa,.medios a,.tarjeta');
  if (!('IntersectionObserver' in window)) return;
  var ojo = new IntersectionObserver(function (es) {
    es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('ya'); ojo.unobserve(e.target); } });
  }, { rootMargin: '0px 0px -6% 0px' });
  bloques.forEach(function (b) { b.classList.add('sube'); ojo.observe(b); });
})();
