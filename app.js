/* Mapa „Ursus – Mapa Inwestycji” */
(async function () {
  'use strict';

  const ULDK = 'https://uldk.gugik.gov.pl/';
  const KIEG = 'https://integracja.gugik.gov.pl/cgi-bin/KrajowaIntegracjaEwidencjiGruntow';
  const TERYT_URSUS = '146512_8';
  const START = { srodek: [52.1955, 20.8858], zoom: 14 };

  const $ = (s) => document.querySelector(s);
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  // ---------- dane ----------
  const [cfg, dane] = await Promise.all([
    fetch('data/warstwy.json', { cache: 'no-cache' }).then((r) => r.json()),
    fetch('data/obiekty.geojson', { cache: 'no-cache' }).then((r) => r.json()),
  ]);
  const warstwy = {};
  cfg.grupy.forEach((g) => g.warstwy.forEach((w) => { warstwy[w.id] = { ...w, grupa: g.id }; }));
  const statusy = cfg.statusy;
  const etapObiektu = (p) => (statusy[p.status] || {}).etap || 'nieznany';

  // ---------- mapa ----------
  const mapa = L.map('mapa', { preferCanvas: true, zoomControl: false, renderer: L.canvas({ tolerance: 6 }) })
    .setView(START.srodek, START.zoom);
  L.control.zoom({ position: 'topright' }).addTo(mapa);
  L.control.scale({ imperial: false, position: 'bottomright' }).addTo(mapa);


  // Obrys ponad inwestycjami, bez przechwytywania kliknięć.
  const paneGranicy = mapa.createPane('granicaUrsusa');
  paneGranicy.style.zIndex = '450';
  paneGranicy.style.pointerEvents = 'none';
  const granica = L.layerGroup().addTo(mapa);
  const wlacznik = $('#granica-ursus');
  if (wlacznik) {
    const pokazGranice = () => wlacznik.checked ? granica.addTo(mapa) : granica.remove();
    wlacznik.addEventListener('change', pokazGranice);
    pokazGranice();
  }
  fetch('data/ursus.geojson', { cache: 'no-cache' })
    .then((r) => {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    })
    .then((obrys) => {
      const opcje = { pane: 'granicaUrsusa', interactive: false, fill: false, smoothFactor: 0.5 };
      L.geoJSON(obrys, { ...opcje, color: '#fff', weight: 5, opacity: 0.75 }).addTo(granica);
      L.geoJSON(obrys, {
        ...opcje, color: '#24344b', weight: 2.5, dashArray: '9 6', opacity: 0.95,
        attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      }).addTo(granica);
    })
    .catch((err) => {
      if (wlacznik) { wlacznik.checked = false; wlacznik.disabled = true; }
      console.warn('Nie udało się pobrać granicy Ursusa', err);
    });

  const podklady = {
    jasny: {
      nazwa: 'Jasny',
      warstwa: L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 19, className: 'podklad-jasny',
        attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      }),
    },
    osm: {
      nazwa: 'OpenStreetMap',
      warstwa: L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 19, attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      }),
    },
    orto: {
      nazwa: 'Ortofotomapa',
      warstwa: L.tileLayer.wms('https://mapy.geoportal.gov.pl/wss/service/PZGIK/ORTO/WMS/StandardResolution', {
        layers: 'Raster', format: 'image/jpeg', version: '1.3.0', maxZoom: 21, tileSize: 512, zoomOffset: -1,
        attribution: 'Ortofotomapa © <a href="https://www.geoportal.gov.pl">GUGiK</a>',
      }),
    },
  };
  let aktywnyPodklad = 'jasny';
  podklady[aktywnyPodklad].warstwa.addTo(mapa);
  const podkladyEl = $('#podklady');
  Object.entries(podklady).forEach(([id, p]) => {
    const b = document.createElement('button');
    b.type = 'button'; b.textContent = p.nazwa; b.dataset.id = id;
    if (id === aktywnyPodklad) b.classList.add('aktywny');
    b.addEventListener('click', () => {
      if (id === aktywnyPodklad) return;
      mapa.removeLayer(podklady[aktywnyPodklad].warstwa);
      podklady[id].warstwa.addTo(mapa).bringToBack();
      aktywnyPodklad = id;
      podkladyEl.querySelectorAll('button').forEach((x) => x.classList.toggle('aktywny', x.dataset.id === id));
    });
    podkladyEl.appendChild(b);
  });

  const dzialkiWms = L.tileLayer.wms(KIEG, {
    layers: 'dzialki,numery_dzialek', format: 'image/png', transparent: true, version: '1.3.0',
    minZoom: 16, maxZoom: 21, tileSize: 512, zoomOffset: -1, zIndex: 400,
    attribution: 'Działki © <a href="https://www.geoportal.gov.pl">GUGiK</a> (KIEG)',
  });

  // ---------- styl ----------
  function styl(p, czyLinia, wyroznij) {
    const w = warstwy[p.warstwa] || {};
    const kolor = w.kolor || '#555';
    const etap = etapObiektu(p);
    const s = {
      color: kolor, fillColor: kolor, opacity: 0.95,
      weight: czyLinia ? (w.grubosc || 4) : 1.6, fillOpacity: 0.42, dashArray: null,
    };
    if (etap === 'powstaje') Object.assign(s, { dashArray: czyLinia ? '10 6' : '7 5', fillOpacity: 0.3, weight: s.weight + 0.6 });
    if (etap === 'bedzie') Object.assign(s, { dashArray: czyLinia ? '4 7' : '3 5', fillOpacity: 0.14, weight: czyLinia ? s.weight : 2.2 });
    if (etap === 'zablokowane') Object.assign(s, { dashArray: '1 6', fillOpacity: 0.08, weight: czyLinia ? s.weight : 2.2, opacity: 0.7 });
    if (etap === 'nieznany') Object.assign(s, { fillOpacity: 0.2, dashArray: '12 4 2 4' });
    if (wyroznij) Object.assign(s, { weight: s.weight + 2.5, fillOpacity: Math.min(0.65, s.fillOpacity + 0.2) });
    return s;
  }

  // ---------- obiekty ----------
  const obiekty = [];        // {f, layer, linia}
  const poId = {};
  dane.features.forEach((f) => {
    const p = f.properties;
    const linia = /LineString/.test(f.geometry.type);
    const layer = L.geoJSON(f, {
      style: () => styl(p, linia),
      pointToLayer: (_, ll) => L.circleMarker(ll, { radius: 7 }),
      bubblingMouseEvents: false,
    });
    layer.on('mouseover', (e) => { e.layer.setStyle(styl(p, linia, true)); })
      .on('mouseout', (e) => { e.layer.setStyle(styl(p, linia)); })
      .on('click', (e) => otworzObiekt(p.id, e.latlng));
    layer.bindTooltip(esc(nazwaObiektu(p)), { sticky: true, direction: 'top', opacity: 0.92 });
    const o = { f, p, layer, linia, widoczny: false };
    obiekty.push(o);
    poId[p.id] = o;
    (p.dawne_id || []).forEach((d) => { poId[d] = o; });   // stare linki po scaleniu obiektów
  });

  function nazwaObiektu(p) {
    return p.nazwa || (warstwy[p.warstwa] || {}).nazwa || 'Obiekt';
  }

  // ---------- filtry ----------
  const stan = {
    warstwy: new Set(Object.keys(warstwy)),
    etapy: new Set(cfg.etapy.map((e) => e.id)),
    tylkoTuBylo: false,
  };

  function pasuje(o, pomijajWarstwe) {
    if (!pomijajWarstwe && !stan.warstwy.has(o.p.warstwa)) return false;
    if (!stan.etapy.has(etapObiektu(o.p))) return false;
    if (stan.tylkoTuBylo && !o.p.tu_bylo) return false;
    return true;
  }

  function odswiez() {
    obiekty.forEach((o) => {
      const ma = pasuje(o);
      if (ma && !o.widoczny) o.layer.addTo(mapa);
      if (!ma && o.widoczny) mapa.removeLayer(o.layer);
      o.widoczny = ma;
    });
    // liczniki
    const naWarstwe = {};
    obiekty.forEach((o) => { if (pasuje(o, true)) naWarstwe[o.p.warstwa] = (naWarstwe[o.p.warstwa] || 0) + 1; });
    document.querySelectorAll('[data-licznik]').forEach((el) => { el.textContent = naWarstwe[el.dataset.licznik] || 0; });
    const naEtap = {};
    obiekty.forEach((o) => { if (stan.warstwy.has(o.p.warstwa)) { const e = etapObiektu(o.p); naEtap[e] = (naEtap[e] || 0) + 1; } });
    document.querySelectorAll('[data-licznik-etapu]').forEach((el) => { el.textContent = naEtap[el.dataset.licznikEtapu] || 0; });
    document.querySelectorAll('.grupa').forEach((g) => {
      const boxy = [...g.querySelectorAll('.warstwa input')];
      const zazn = boxy.filter((b) => b.checked).length;
      const gb = g.querySelector('.grupa-naglowek input');
      gb.checked = zazn === boxy.length; gb.indeterminate = zazn > 0 && zazn < boxy.length;
    });
  }

  // etapy
  const etapyEl = $('#etapy');
  cfg.etapy.forEach((e) => {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'etap aktywny etap-' + e.id; b.title = e.opis;
    b.innerHTML = `<span class="probka-etapu"></span>${esc(e.nazwa)} <span class="licznik" data-licznik-etapu="${e.id}"></span>`;
    b.addEventListener('click', () => {
      stan.etapy.has(e.id) ? stan.etapy.delete(e.id) : stan.etapy.add(e.id);
      b.classList.toggle('aktywny', stan.etapy.has(e.id));
      odswiez();
    });
    etapyEl.appendChild(b);
  });
  const tb = document.createElement('label');
  tb.className = 'przelacznik tu-bylo';
  tb.innerHTML = '<input type="checkbox"> Tylko obiekty z informacją „tu było”';
  tb.querySelector('input').addEventListener('change', (ev) => { stan.tylkoTuBylo = ev.target.checked; odswiez(); });
  etapyEl.after(tb);

  // drzewko warstw
  const warstwyEl = $('#warstwy');
  cfg.grupy.forEach((g) => {
    const div = document.createElement('div');
    div.className = 'grupa';
    div.innerHTML = `<label class="grupa-naglowek"><input type="checkbox" checked> <strong>${esc(g.nazwa)}</strong></label>`;
    const ul = document.createElement('ul');
    g.warstwy.forEach((w) => {
      const li = document.createElement('li');
      li.className = 'warstwa';
      const linia = !!w.grubosc;
      li.innerHTML = `<label><input type="checkbox" checked data-warstwa="${w.id}">
        <span class="probka ${linia ? 'probka-linia' : ''}" style="--kolor:${w.kolor}"></span>
        <span class="nazwa-warstwy">${esc(w.nazwa)}</span>
        <span class="licznik" data-licznik="${w.id}"></span></label>`;
      li.querySelector('input').addEventListener('change', (ev) => {
        ev.target.checked ? stan.warstwy.add(w.id) : stan.warstwy.delete(w.id);
        odswiez();
      });
      ul.appendChild(li);
    });
    div.appendChild(ul);
    div.querySelector('.grupa-naglowek input').addEventListener('change', (ev) => {
      div.querySelectorAll('.warstwa input').forEach((b) => {
        b.checked = ev.target.checked;
        ev.target.checked ? stan.warstwy.add(b.dataset.warstwa) : stan.warstwy.delete(b.dataset.warstwa);
      });
      odswiez();
    });
    warstwyEl.appendChild(div);
  });
  $('#wszystkie').addEventListener('click', () => {
    document.querySelectorAll('.warstwa input').forEach((b) => { b.checked = true; stan.warstwy.add(b.dataset.warstwa); });
    document.querySelectorAll('.etap').forEach((b) => b.classList.add('aktywny'));
    cfg.etapy.forEach((e) => stan.etapy.add(e.id));
    odswiez();
  });

  // ---------- karta obiektu ----------
  function miniatura(url, rozmiar) {
    // Kopie zdjęć z Google My Maps leżą w zdjecia/, miniatury w zdjecia/male/.
    if (rozmiar <= 480 && /^zdjecia\/[^/]+$/.test(url)) return url.replace('zdjecia/', 'zdjecia/male/');
    return url;
  }
  function autolinki(t) {
    return esc(t).replace(/https?:\/\/[^\s<]+/g, (u) => `<a href="${u}" target="_blank" rel="noopener">${u.replace(/^https?:\/\/(www\.)?/, '').slice(0, 40)}${u.length > 48 ? '…' : ''}</a>`).replace(/\n/g, '<br>');
  }
  function domena(u) { try { return new URL(u).hostname.replace(/^www\./, ''); } catch { return u; } }

  function kartaHtml(p) {
    const w = warstwy[p.warstwa] || {};
    const st = statusy[p.status] || { nazwa: p.status };
    const etap = etapObiektu(p);
    const statusTekst = p.status_opis && p.status_opis.toLowerCase() !== st.nazwa.toLowerCase() ? p.status_opis : '';
    let h = `<div class="karta">
      <div class="karta-warstwa"><span class="probka" style="--kolor:${w.kolor}"></span>${esc(w.nazwa || p.warstwa)}</div>
      <h3>${esc(nazwaObiektu(p))}</h3>
      <div class="karta-status"><span class="znacznik etap-${etap}">${esc(st.nazwa)}</span>${statusTekst ? ` <span class="status-opis">${esc(statusTekst)}</span>` : ''}</div>`;
    if (p.inwestor) h += `<p><b>Inwestor:</b> ${esc(p.inwestor)}</p>`;
    if (p.terminy) h += `<p><b>Terminy:</b> ${esc(p.terminy)}</p>`;
    if (p.tu_bylo) h += `<p class="tu-bylo-opis"><b>Tu było:</b> ${esc(p.tu_bylo)}</p>`;
    if (p.adres) h += `<p><b>${esc(p.adres)}</b></p>`;
    if (p.opis) h += `<p>${autolinki(p.opis)}</p>`;
    if (p.zdjecia && p.zdjecia.length) {
      h += '<div class="zdjecia">' + p.zdjecia.map((u) =>
        `<a href="${esc(miniatura(u, 1600))}" target="_blank" rel="noopener"><img loading="lazy" src="${esc(miniatura(u, 400))}" alt=""></a>`).join('') + '</div>';
    }
    if (p.adres) {
      const inne = obiekty.filter((o) => o.p.id !== p.id && o.p.adres === p.adres);
      if (inne.length) h += '<p>Pod tym samym adresem<br>' + inne.map(({ p: inny }) =>
        `<a href="#${esc(inny.id)}">${esc(nazwaObiektu(inny))}</a>`).join('<br>') + '</p>';
    }
    const linki = (p.linki || []).filter((u) => /^https?:/.test(u) && !(p.opis || '').includes(u));
    if (linki.length) h += '<p class="linki">' + linki.map((u) => `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(domena(u))}</a>`).join(' · ') + '</p>';
    if (p.dzialki && p.dzialki.length) h += `<p class="dzialki-lista"><b>Działki:</b> ${p.dzialki.map(esc).join(', ')}</p>`;
    if (p.historia && p.historia.length) {
      h += '<div class="historia"><b>Historia:</b><ul>' + p.historia.map((x) =>
        `<li><span>${esc(x.data)}</span> ${x.link ? `<a href="${esc(x.link)}" target="_blank" rel="noopener">${esc(x.tekst)}</a>` : esc(x.tekst)}</li>`).join('') + '</ul></div>';
    }
    h += `<div class="karta-stopka"><button type="button" class="kopiuj" data-id="${p.id}">Kopiuj link</button><span class="id">${p.id}</span></div></div>`;
    return h;
  }

  const popup = L.popup({ maxWidth: 380, minWidth: 260, autoPanPaddingTopLeft: [20, 60], className: 'popup-obiekt' });
  let otwartyId = null;

  function otworzObiekt(id, latlng, przybliz) {
    const o = poId[id];
    if (!o) return;
    id = o.p.id;
    if (!o.widoczny) { o.layer.addTo(mapa); o.widoczny = true; }
    const b = o.layer.getBounds();
    if (przybliz) mapa.fitBounds(b, { maxZoom: 17, padding: [40, 40] });
    popup.setLatLng(latlng || b.getCenter()).setContent(kartaHtml(o.p)).openOn(mapa);
    otwartyId = id;
    history.replaceState(null, '', '#' + id);
  }
  mapa.on('popupclose', (e) => {
    if (e.popup === popup && otwartyId) { otwartyId = null; history.replaceState(null, '', location.pathname + location.search); }
  });
  document.addEventListener('click', (e) => {
    const b = e.target.closest('.kopiuj');
    if (!b) return;
    const url = location.origin + location.pathname + '#' + b.dataset.id;
    navigator.clipboard?.writeText(url).then(() => { b.textContent = 'Skopiowano'; setTimeout(() => { b.textContent = 'Kopiuj link'; }, 1500); });
  });

  // ---------- wyszukiwarka ----------
  const szukaj = $('#szukaj'), wyniki = $('#wyniki');
  const norm = (s) => String(s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/ł/g, 'l');
  szukaj.addEventListener('input', () => {
    const q = norm(szukaj.value.trim());
    wyniki.innerHTML = '';
    if (q.length < 2) { wyniki.hidden = true; return; }
    const traf = obiekty.filter((o) => norm([o.p.nazwa, o.p.adres, o.p.inwestor, o.p.opis, o.p.tu_bylo, o.p.id].join(' ')).includes(q)).slice(0, 12);
    traf.forEach((o) => {
      const li = document.createElement('li');
      const w = warstwy[o.p.warstwa] || {};
      li.innerHTML = `<span class="probka" style="--kolor:${w.kolor}"></span>${esc(nazwaObiektu(o.p))} <small>${esc((statusy[o.p.status] || {}).nazwa || '')}</small>`;
      li.addEventListener('click', () => { otworzObiekt(o.p.id, null, true); zamknijPanelMobile(); });
      wyniki.appendChild(li);
    });
    if (!traf.length) wyniki.innerHTML = '<li class="brak">Nic nie znaleziono</li>';
    wyniki.hidden = false;
  });

  // ---------- działki (ULDK) ----------
  const dzialkaWarstwa = L.geoJSON(null, { style: { color: '#ff6d00', weight: 3, fillOpacity: 0.08, dashArray: null }, interactive: false }).addTo(mapa);
  const kom = $('#dzialka-komunikat');
  function komunikat(t) { kom.hidden = !t; kom.textContent = t || ''; }

  async function uldk(params) {
    const url = ULDK + '?' + new URLSearchParams({ ...params, result: 'geom_wkt,id,parcel,region', srid: '4326' });
    const tekst = await (await fetch(url)).text();
    const linie = tekst.trim().split('\n');
    if (linie[0].trim() !== '0' || !linie[1]) throw new Error(linie.slice(1).join(' ') || 'nie znaleziono działki');
    const [wkt, id, nr, obreb] = linie[1].split('|');
    return { geom: wktNaGeoJSON(wkt), id, nr, obreb };
  }
  function wktNaGeoJSON(wkt) {
    const w = wkt.replace(/^SRID=\d+;/, '').trim();
    const pierscien = (s) => s.trim().split(',').map((pt) => {
      let [a, b] = pt.trim().split(/\s+/).map(Number);
      if (a > 40 && b < 40) [a, b] = [b, a];          // zabezpieczenie przed kolejnością lat/lon
      return [a, b];
    });
    const wielokat = (s) => s.replace(/^\(|\)$/g, '').split(/\)\s*,\s*\(/).map(pierscien);
    if (/^MULTIPOLYGON/i.test(w)) {
      const srodek = w.replace(/^MULTIPOLYGON\s*\(\(/i, '').replace(/\)\)\s*$/, '');
      return { type: 'MultiPolygon', coordinates: srodek.split(/\)\)\s*,\s*\(\(/).map((p) => wielokat('(' + p + ')')) };
    }
    return { type: 'Polygon', coordinates: wielokat(w.replace(/^POLYGON\s*\(/i, '').replace(/\)\s*$/, '')) };
  }
  function pokazDzialke(d, latlng) {
    dzialkaWarstwa.clearLayers().addData({ type: 'Feature', geometry: d.geom, properties: {} });
    const b = dzialkaWarstwa.getBounds();
    const zawiera = obiekty.filter((o) => o.widoczny && o.layer.getBounds().intersects(b)).slice(0, 6);
    let h = `<div class="karta"><div class="karta-warstwa">Działka ewidencyjna</div>
      <h3>Działka ${esc(d.nr)}</h3><p>Obręb <b>${esc(d.obreb)}</b><br><span class="id">${esc(d.id)}</span></p>`;
    if (zawiera.length) h += '<p><b>Obiekty w pobliżu:</b><br>' + zawiera.map((o) => `<a href="#${o.p.id}" data-otworz="${o.p.id}">${esc(nazwaObiektu(o.p))}</a>`).join('<br>') + '</p>';
    h += `<div class="karta-stopka"><button type="button" class="kopiuj-tekst" data-tekst="${esc(d.id)}">Kopiuj ID</button>
      <a href="https://mapy.geoportal.gov.pl/imap/Imgp_2.html?identifyParcel=${encodeURIComponent(d.id)}" target="_blank" rel="noopener">Geoportal</a></div></div>`;
    L.popup({ maxWidth: 320, className: 'popup-obiekt' }).setLatLng(latlng || b.getCenter()).setContent(h).openOn(mapa);
  }
  document.addEventListener('click', (e) => {
    const k = e.target.closest('.kopiuj-tekst');
    if (k) { navigator.clipboard?.writeText(k.dataset.tekst); k.textContent = 'Skopiowano'; }
    const a = e.target.closest('[data-otworz]');
    if (a) { e.preventDefault(); otworzObiekt(a.dataset.otworz, null, true); }
  });

  $('#dzialki-wl').addEventListener('change', (e) => {
    if (e.target.checked) {
      dzialkiWms.addTo(mapa);
      if (mapa.getZoom() < 16) komunikat('Przybliż mapę, żeby zobaczyć granice działek.');
    } else {
      mapa.removeLayer(dzialkiWms); dzialkaWarstwa.clearLayers(); komunikat('');
    }
  });
  mapa.on('zoomend', () => { if (mapa.hasLayer(dzialkiWms)) komunikat(mapa.getZoom() < 16 ? 'Przybliż mapę, żeby zobaczyć granice działek.' : ''); });

  mapa.on('click', async (e) => {
    if (!mapa.hasLayer(dzialkiWms)) return;
    try {
      komunikat('Sprawdzam działkę…');
      const d = await uldk({ request: 'GetParcelByXY', xy: `${e.latlng.lng},${e.latlng.lat},4326` });
      komunikat('');
      pokazDzialke(d, e.latlng);
    } catch (err) { komunikat('Nie udało się pobrać działki: ' + err.message); }
  });

  $('#szukaj-dzialki').addEventListener('submit', async (e) => {
    e.preventDefault();
    const q = $('#dzialka-pole').value.trim();
    if (!q) return;
    let id = q;
    const m = q.match(/^(\d)-(\d{2})-(\d{2})\s*[,/ ]\s*(\S+)$/);   // „2-11-06 15”
    if (m) id = `${TERYT_URSUS}.${m[2]}${m[3]}.${m[4]}`;
    try {
      komunikat('Szukam…');
      let d;
      try { d = await uldk({ request: 'GetParcelById', id }); } catch { d = await uldk({ request: 'GetParcelByIdOrNr', id: q }); }
      komunikat('');
      if (!$('#dzialki-wl').checked) { $('#dzialki-wl').checked = true; dzialkiWms.addTo(mapa); }
      zamknijPanelMobile();
      mapa.fitBounds(dzialkaWarstwa.getBounds().isValid() ? L.geoJSON(d.geom).getBounds() : mapa.getBounds(), { maxZoom: 18, padding: [60, 60] });
      pokazDzialke(d);
    } catch (err) { komunikat('Nie znaleziono działki. Wpisz obręb i numer, np. 2-11-06 15.'); }
  });

  // ---------- panel na telefonie ----------
  const panel = $('#panel');
  function zamknijPanelMobile() { panel.classList.remove('otwarty'); }
  $('#otworz-panel').addEventListener('click', () => panel.classList.add('otwarty'));
  $('#zamknij-panel').addEventListener('click', zamknijPanelMobile);

  // ---------- start ----------
  $('#aktualizacja').textContent = `Obiektów na mapie: ${obiekty.length}.`;
  odswiez();

  // ---- Rejestr zmian (data/zmiany.json, ostatnie 60 dni) ----
  const fmtData = (d) => new Date(d + 'T12:00:00').toLocaleDateString('pl-PL', { day: 'numeric', month: 'long', year: 'numeric' });
  let rejestrWczytany = false;
  $('#rejestr').addEventListener('toggle', async (e) => {
    if (!e.target.open || rejestrWczytany) return;
    rejestrWczytany = true;
    const el = $('#zmiany');
    try {
      const r = await (await fetch('data/zmiany.json', { cache: 'no-cache' })).json();
      if (!r.wpisy.length) { el.innerHTML = '<p class="pomoc">Brak zmian w ostatnich 60 dniach.</p>'; return; }
      let h = '', dzien = '';
      r.wpisy.forEach((w) => {
        if (w.data !== dzien) { dzien = w.data; h += `<h3 class="zmiany-dzien">${fmtData(w.data)}</h3>`; }
        const l = w.liczby, licz = [l.dodano && `+${l.dodano}`, l.zmieniono && `~${l.zmieniono}`, l['usunięto'] && `−${l['usunięto']}`].filter(Boolean).join(' ');
        h += `<div class="zmiana"><div class="zmiana-opis">${esc(w.opis)} <span class="zmiana-licz">${licz}</span></div>`;
        if (w.zmiany) {
          h += '<ul>' + w.zmiany.map((z) => {
            const nazwa = esc(z.nazwa || z.id), pola = z.pola ? ` <span class="zmiana-pola">(${esc(z.pola.join(', '))})</span>` : '';
            const link = z.typ !== 'usunięto' && poId[z.id] ? `<a href="#${z.id}">${nazwa}</a>` : `<s>${nazwa}</s>`;
            return `<li class="typ-${z.typ === 'usunięto' ? 'usuniete' : z.typ}"><span class="zmiana-typ">${z.typ}</span> ${link}${pola}</li>`;
          }).join('') + '</ul>';
        }
        h += '</div>';
      });
      el.innerHTML = h;
    } catch (err) {
      el.innerHTML = '<p class="pomoc">Nie udało się wczytać rejestru zmian.</p>';
      rejestrWczytany = false;
    }
  });

  const hash = location.hash.slice(1);
  if (poId[hash]) otworzObiekt(hash, null, true);
  window.addEventListener('hashchange', () => { const h = location.hash.slice(1); if (poId[h] && h !== otwartyId) otworzObiekt(h, null, true); });
})();
