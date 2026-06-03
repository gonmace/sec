#!/usr/bin/env python3
"""Genera mapa Leaflet HTML con filtro por empresa y carga de puntos custom"""
import xml.etree.ElementTree as ET
import json, os, csv

NS   = '{http://www.opengis.net/kml/2.2}'
BASE = r'C:\Users\gonma\Documents\Claude\CGE'
PREC = 5

# ── cargar alimentadores desde GeoJSON (API SEC completa) ─────────────────────

MAX_LINES = 60   # max sub-geometrias por alimentador para el HTML

def simplify_multiline(lines, prec=4):
    """Limita sub-lineas por feature y redondea coordenadas"""
    if len(lines) > MAX_LINES:
        step = max(1, len(lines) // MAX_LINES)
        lines = lines[::step]
    return [[[round(x, prec), round(y, prec)] for x, y in ln]
            for ln in lines if len(ln) >= 2]

def load_alimentador_geojson(label, path):
    print(f'[{label}] {os.path.basename(path)}...', end=' ', flush=True)
    with open(path, encoding='utf-8') as f:
        gj = json.load(f)
    for feat in gj['features']:
        p = feat.get('properties', {})
        p['name'] = p.get('EMPRESA', '')   # normalizar para el filtro JS
        geom = feat.get('geometry', {})
        if geom.get('type') == 'MultiLineString':
            geom['coordinates'] = simplify_multiline(geom['coordinates'])
        elif geom.get('type') == 'LineString':
            geom['coordinates'] = [[round(x,4), round(y,4)] for x,y in geom['coordinates']]
    print(f"{len(gj['features'])} alimentadores")
    return gj

# ── helpers ───────────────────────────────────────────────────────────────────

def parse_coords(text):
    if not text: return []
    out = []
    for c in text.strip().split():
        p = c.split(',')
        if len(p) >= 2:
            try: out.append([round(float(p[0]),PREC), round(float(p[1]),PREC)])
            except ValueError: pass
    return out

def parse_empresa(path):
    print('[1/3] Empresa...', end=' ', flush=True)
    features = []
    for pm in ET.parse(path).getroot().iter(f'{NS}Placemark'):
        props = {'name': pm.findtext(f'{NS}name', '')}
        for sd in pm.iter(f'{NS}SimpleData'):
            if sd.get('name') and sd.text: props[sd.get('name')] = sd.text
        polys = []
        for poly in pm.iter(f'{NS}Polygon'):
            rings = []
            outer = poly.find(f'.//{NS}outerBoundaryIs//{NS}coordinates')
            if outer is not None and outer.text:
                c = parse_coords(outer.text)
                if c: rings.append(c)
            for inner in poly.findall(f'.//{NS}innerBoundaryIs'):
                ce = inner.find(f'.//{NS}coordinates')
                if ce is not None and ce.text:
                    c = parse_coords(ce.text)
                    if c: rings.append(c)
            if rings: polys.append(rings)
        if polys:
            features.append({'type':'Feature','properties':props,
                'geometry':{'type':'MultiPolygon','coordinates':polys}})
    print(f'{len(features)} empresas')
    return {'type':'FeatureCollection','features':features}

def parse_tramos(label, path, maxn):
    print(f'[{label}] {os.path.basename(path)} (max {maxn})...', end=' ', flush=True)
    features, n = [], 0
    for _, elem in ET.iterparse(path, events=('end',)):
        if elem.tag == f'{NS}Placemark':
            props = {'name': elem.findtext(f'{NS}name', '')}
            for sd in elem.iter(f'{NS}SimpleData'):
                if sd.get('name') and sd.text: props[sd.get('name')] = sd.text
            lines = []
            for ls in elem.iter(f'{NS}LineString'):
                ce = ls.find(f'{NS}coordinates')
                if ce is not None and ce.text:
                    c = parse_coords(ce.text)
                    if len(c) >= 2: lines.append(c)
            if lines:
                features.append({'type':'Feature','properties':props,
                    'geometry':{'type':'MultiLineString','coordinates':lines}})
                n += 1
            elem.clear()
            if n >= maxn: break
    print(f'{n} tramos')
    return {'type':'FeatureCollection','features':features}

# ── leer postes TSS desde TXT ─────────────────────────────────────────────────

def load_postes_tss(path):
    """Lee postes.txt y retorna lista de dicts con los campos del CSV"""
    registros = []
    with open(path, encoding='utf-8', newline='') as f:
        for row in csv.DictReader(f):
            try:
                lat_p = float(row['Lat_Poste']) if row['Lat_Poste'] else None
                lon_p = float(row['Lon_Poste']) if row['Lon_Poste'] else None
                lat_t = float(row['Lat_TSS'])   if row['Lat_TSS']   else None
                lon_t = float(row['Lon_TSS'])   if row['Lon_TSS']   else None
            except ValueError:
                continue
            if lat_p is None or lon_p is None:
                continue
            registros.append({
                'pti_id':      row['PTI_ID'],
                'op_id':       row['Operador_ID'],
                'nombre':      row['Nombre'],
                'alt':         row['Alternativa'],
                'empresa':     row['Empresa'],
                'lat_poste':   lat_p,
                'lon_poste':   lon_p,
                'lat_tss':     lat_t,
                'lon_tss':     lon_t,
                'n_poste':     row['N_Poste'],
                'altura':      row['Altura'],
            })
    return registros

# ── leer puntos custom guardados ─────────────────────────────────────────────

def load_custom_pts(path):
    pts = []
    with open(path, encoding='utf-8', newline='') as f:
        for row in csv.DictReader(f):
            try:
                pts.append({
                    'lat':    float(row['Lat']),
                    'lon':    float(row['Lon']),
                    'nombre': row.get('Nombre', '').strip(),
                })
            except ValueError:
                pass
    return pts

# ── parseo ────────────────────────────────────────────────────────────────────

empresa = parse_empresa(os.path.join(BASE, 'Empresa.kml'))

alim_bt = os.path.join(BASE, 'alimentador_BT.geojson')
alim_mt = os.path.join(BASE, 'alimentador_MT.geojson')

if os.path.exists(alim_bt):
    bt = load_alimentador_geojson('BT', alim_bt)
else:
    bt = parse_tramos('BT', os.path.join(BASE, 'Tramo BT.kml'), 150)

if os.path.exists(alim_mt):
    mt = load_alimentador_geojson('MT', alim_mt)
else:
    mt = parse_tramos('MT', os.path.join(BASE, 'Tramo MT.kml'), 80)

# Puntos custom guardados
custom_path = os.path.join(BASE, 'puntos_custom.txt')
if os.path.exists(custom_path):
    custom_pts = load_custom_pts(custom_path)
    print(f'[Custom] puntos_custom.txt... {len(custom_pts)} puntos')
    CPJ = json.dumps(custom_pts, separators=(',',':'), ensure_ascii=False)
else:
    custom_pts = []
    CPJ = '[]'

TJ = 'null'  # postes TSS se cargan desde el browser

# JSON compacto
EJ = json.dumps(empresa, separators=(',',':'))
BJ = json.dumps(bt,      separators=(',',':'))
MJ = json.dumps(mt,      separators=(',',':'))

# ── colores ───────────────────────────────────────────────────────────────────

nombres = sorted({f['properties']['name'] for f in empresa['features']})
PALETTE = {
    'CEC':        '#e63946',   # rojo
    'CGE':        '#6a0dad',   # morado
    'CHILECTRA':  '#0077b6',   # azul marino
    'CHILQUINTA': '#f4a261',   # naranja
    'CODINER':    '#2a9d8f',   # verde azulado
    'COELCHA':    '#e9c46a',   # amarillo dorado
    'COOPELAN':   '#264653',   # verde oscuro
    'COOPREL':    '#e76f51',   # terracota
    'COPELEC':    '#52b788',   # verde menta
    'CRELL':      '#9b2226',   # burdeos
    'EDECSA':     '#457b9d',   # azul grisáceo
    'EDELAYSEN':  '#d62828',   # rojo oscuro
    'EDELMAG':    '#023e8a',   # azul real
    'EEC':        '#606c38',   # verde oliva
    'EEPA':       '#bc6c25',   # marrón
    'EMELCA':     '#00b4d8',   # celeste
    'FRONTEL':    '#7b2d8b',   # violeta
    'LITORAL':    '#40916c',   # esmeralda
    'LUZANDES':   '#fb5607',   # naranja fuego
    'LUZLINARES': '#8338ec',   # púrpura
    'LUZOSORNO':  '#3a86ff',   # azul brillante
    'LUZPARRAL':  '#ff006e',   # rosa fuerte
    'SAESA':      '#118ab2',   # azul petróleo
    'SOCOEPA':    '#06d6a0',   # turquesa
    'TILTIL':     '#d00000',   # rojo intenso
}
DEF_COLOR = '#6c757d'

COLORS_JSON = json.dumps({n: PALETTE.get(n, DEF_COLOR) for n in nombres})

legend_items = '\n'.join(
    '<div class="leg-item">'
    '<i style="background:' + PALETTE.get(n, DEF_COLOR) + '"></i>'
    + n + '</div>'
    for n in nombres
)

# ── HTML template (sin f-string para evitar problemas de escape) ──────────────
# Los marcadores __XX__ se reemplazan con .replace()

HTML = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Red Electrica Chile</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<link rel="stylesheet" href="https://unpkg.com/leaflet.markercluster@1.5.3/dist/MarkerCluster.css"/>
<link rel="stylesheet" href="https://unpkg.com/leaflet.markercluster@1.5.3/dist/MarkerCluster.Default.css"/>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { height: 100%; font-family: Arial, sans-serif; }

  /* layout flex */
  #container { display: flex; height: 100vh; }

  /* panel */
  #panel {
    width: 270px;
    flex-shrink: 0;
    background: #fff;
    box-shadow: 2px 0 8px rgba(0,0,0,.2);
    display: flex;
    flex-direction: column;
    overflow: hidden;
    transition: width .2s;
    z-index: 1000;
  }
  #panel.collapsed { width: 42px; }
  #panel.collapsed #pbody { display: none; }
  #panel.collapsed #ptitle { display: none; }

  #phead {
    background: #1a237e; color: #fff;
    padding: 10px 12px;
    display: flex; justify-content: space-between; align-items: center;
    flex-shrink: 0;
  }
  #ptitle { font-size: 13px; font-weight: 700; }
  #toggleBtn {
    background: transparent; border: none; color: #fff;
    font-size: 16px; cursor: pointer; padding: 0 2px;
  }
  #pbody { overflow-y: auto; flex: 1; padding: 12px; }

  .section { margin-bottom: 16px; }
  .sec-title {
    font-size: 11px; font-weight: 700; text-transform: uppercase;
    color: #555; letter-spacing: .5px; margin-bottom: 7px; display: block;
  }
  select, input[type=text], input[type=number], textarea {
    width: 100%; padding: 6px 8px; border: 1px solid #ccc;
    border-radius: 4px; font-size: 13px; margin-bottom: 6px;
  }
  textarea { resize: vertical; min-height: 75px; font-size: 12px; font-family: monospace; }
  .btn {
    padding: 7px 10px; border: none; border-radius: 4px;
    cursor: pointer; font-size: 13px; font-weight: 600;
  }
  .btn-full { width: 100%; margin-bottom: 6px; }
  .btn-blue { background: #1565C0; color: #fff; }
  .btn-red  { background: #c62828; color: #fff; }
  .btn-gray { background: #546E7A; color: #fff; }
  .btn-row  { display: flex; gap: 6px; margin-bottom: 6px; }
  .btn-row .btn { flex: 1; }
  #importStatus { font-size: 11px; margin-top: 3px; min-height: 14px; }

  /* checkboxes de capas */
  .layer-item {
    display: flex; align-items: center; gap: 7px;
    padding: 4px 3px; cursor: pointer; font-size: 12px;
    border-radius: 3px; user-select: none;
  }
  .layer-item:hover { background: #f0f4ff; }
  .layer-item input[type=checkbox] { width: auto; margin: 0; cursor: pointer; accent-color: #1565C0; }

  /* lista sitios TSS */
  #listSearch { margin-bottom: 5px; }
  #tssLista { max-height: 260px; overflow-y: auto; border: 1px solid #eee; border-radius: 4px; }
  .lista-item {
    display: flex; align-items: center; gap: 7px;
    padding: 6px 7px; cursor: pointer;
    border-bottom: 1px solid #f0f0f0; font-size: 12px;
  }
  .lista-item:last-child { border-bottom: none; }
  .lista-item:hover { background: #e8f0fe; }
  .lista-item.active { background: #c8d8fa; }
  .lista-badge {
    width: 18px; height: 18px; border-radius: 50%; flex-shrink: 0;
    color: #fff; font-size: 10px; font-weight: 700;
    display: flex; align-items: center; justify-content: center;
  }
  .lista-text { overflow: hidden; flex: 1; }
  .lista-pti  { font-weight: 700; color: #1a237e; font-size: 11px; }
  .lista-nom  { color: #555; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-size: 11px; }

  /* mapa */
  #map { flex: 1; }

  /* leyenda */
  .legend {
    background: #fff; border-radius: 6px;
    padding: 9px 12px; box-shadow: 0 1px 5px rgba(0,0,0,.35);
    font-size: 12px; max-height: 55vh; overflow-y: auto; line-height: 1.7;
  }
  .legend h4 { font-size: 12px; font-weight: 700; margin-bottom: 5px; }
  .leg-item { display: flex; align-items: center; gap: 5px; }
  .legend i { display: inline-block; width: 13px; height: 7px; border-radius: 2px; opacity: .85; flex-shrink: 0; }
  .legend .dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }
  .legend .ln { height: 3px; width: 16px; border-radius: 2px; flex-shrink: 0; }
  .legend hr { margin: 5px 0; border-color: #ddd; }
  .badge {
    background: rgba(255,255,255,.92); border-radius: 4px;
    padding: 3px 8px; font: 11px Arial; box-shadow: 0 1px 3px rgba(0,0,0,.25);
  }
  /* clusters */
  .marker-cluster-small,
  .marker-cluster-medium,
  .marker-cluster-large { background-color: rgba(255,152,0,.5) !important; }
  .marker-cluster-small div,
  .marker-cluster-medium div,
  .marker-cluster-large div {
    background-color: rgba(255,152,0,.85) !important;
    color: #fff !important; font-weight: 700;
  }
</style>
</head>
<body>
<div id="container">

  <!-- Panel lateral -->
  <div id="panel">
    <div id="phead">
      <span id="ptitle">&#9889; Red Electrica Chile SEC</span>
      <button id="toggleBtn" title="Colapsar">&#9664;</button>
    </div>
    <div id="pbody">


      <!-- Agregar punto -->
      <div class="section">
        <span class="sec-title">Agregar punto</span>
        <input type="number" id="inLat" step="any" placeholder="Latitud  ej: -33.4569">
        <input type="number" id="inLon" step="any" placeholder="Longitud ej: -70.6483">
        <input type="text"   id="inName" placeholder="Nombre (opcional)">
        <button class="btn btn-blue btn-full" onclick="addSinglePoint()">
          + Agregar punto
        </button>
        <small style="color:#888;font-size:11px">
          O haz click en el mapa para cargar coordenadas
        </small>
      </div>

      <!-- Importar lista -->
      <div class="section">
        <span class="sec-title">Importar lista</span>
        <textarea id="bulkInput" placeholder="lat,lon,nombre (una por linea):
-33.4569,-70.6483,Subestacion A
-33.5100,-70.7200,Punto B"></textarea>
        <div class="btn-row">
          <button class="btn btn-blue" onclick="importPoints()">&#8593; Importar</button>
          <button class="btn btn-red"  onclick="clearPoints()">&#10005; Limpiar</button>
        </div>
        <button class="btn btn-gray btn-full" onclick="saveTXT()">
          &#128190; Guardar TXT
        </button>
        <div id="importStatus"></div>
      </div>

      <!-- Cargar postes TSS -->
      <div class="section">
        <span class="sec-title">Postes TSS</span>
        <input type="file" id="tssFile" accept=".txt,.csv" style="display:none">
        <button class="btn btn-blue btn-full" onclick="document.getElementById('tssFile').click()">
          &#128196; Seleccionar postes.txt
        </button>
        <div id="tssFileStatus" style="font-size:11px;margin-top:3px;min-height:14px;"></div>
      </div>

      <!-- Lista sitios TSS -->
      <div class="section" id="sectionSitios" style="display:none">
        <span class="sec-title">Sitios TSS (<span id="listCount">0</span>)</span>
        <input type="text" id="listSearch" placeholder="Buscar PTI ID o nombre...">
        <div id="tssLista"></div>
      </div>

      <!-- Capas (checkboxes) -->
      <div class="section">
        <span class="sec-title">Mapa base</span>
        <label class="layer-item">
          <input type="radio" name="basemap" value="osm" checked>
          <span>&#128506; Mapa</span>
        </label>
        <label class="layer-item">
          <input type="radio" name="basemap" value="sat">
          <span>&#127759; Satelite</span>
        </label>
        <label class="layer-item">
          <input type="radio" name="basemap" value="hybrid">
          <span>&#127759; Satelite + etiquetas</span>
        </label>

        <hr style="margin:8px 0">
        <span class="sec-title">Capas</span>
        <div id="layerList">

          <!-- capas de red -->
          <label class="layer-item">
            <input type="checkbox" id="chk-bt" checked>
            <span class="ln" style="background:#1565C0"></span>Alimentador BT
          </label>
          <label class="layer-item">
            <input type="checkbox" id="chk-tramo-bt" checked>
            <span class="ln" style="background:#0d47a1;border-style:dashed"></span>Tramo BT (detalle)
          </label>
          <label class="layer-item">
            <input type="checkbox" id="chk-mt">
            <span class="ln" style="background:#E65100"></span>Alimentador MT
          </label>
          <label class="layer-item">
            <input type="checkbox" id="chk-tramo-mt">
            <span class="ln" style="background:#bf360c;border-style:dashed"></span>Tramo MT (detalle)
          </label>
          <hr style="margin:6px 0">

          <!-- empresas: zona + visibilidad por empresa -->
          <div style="font-size:10px;text-transform:uppercase;color:#888;font-weight:700;margin-bottom:3px;letter-spacing:.4px">Empresas</div>
          <label class="layer-item">
            <input type="checkbox" id="chk-zonas" checked>
            <i style="background:#888;border:1px dashed #aaa"></i>
            <span style="font-style:italic;color:#666">Mostrar zonas</span>
          </label>
          <label class="layer-item" style="border-bottom:1px solid #ddd;margin-bottom:2px;padding-bottom:4px">
            <input type="checkbox" id="chk-todas" checked>
            <span style="font-weight:700;font-size:11px;color:#333">Todas</span>
          </label>
          <div id="empresaChkList"
               style="max-height:180px;overflow-y:auto;margin-top:2px;
                      border:1px solid #eee;border-radius:4px;padding:2px">
            <!-- generado por JS -->
          </div>

          <hr style="margin:6px 0">

          <!-- TSS -->
          <label class="layer-item" id="row-mandato" style="display:none">
            <input type="checkbox" id="chk-mandato" checked>
            <span class="dot" style="background:#1565C0;border-radius:2px;flex-shrink:0"></span>Mandato
          </label>
          <label class="layer-item" id="row-altA" style="display:none">
            <input type="checkbox" id="chk-altA" checked>
            <span class="dot" style="background:#2e7d32;flex-shrink:0"></span>TSS Alt. A
          </label>
          <label class="layer-item" id="row-altB" style="display:none">
            <input type="checkbox" id="chk-altB" checked>
            <span class="dot" style="background:#e65100;flex-shrink:0"></span>TSS Alt. B
          </label>
          <label class="layer-item" id="row-altC" style="display:none">
            <input type="checkbox" id="chk-altC" checked>
            <span class="dot" style="background:#1565C0;flex-shrink:0"></span>TSS Alt. C
          </label>
          <label class="layer-item" id="row-altD" style="display:none">
            <input type="checkbox" id="chk-altD" checked>
            <span class="dot" style="background:#6a1b9a;flex-shrink:0"></span>TSS Alt. D
          </label>
          <label class="layer-item" id="row-altE" style="display:none">
            <input type="checkbox" id="chk-altE" checked>
            <span class="dot" style="background:#c62828;flex-shrink:0"></span>TSS Alt. E
          </label>

          <hr style="margin:6px 0">
          <div class="layer-item" style="cursor:default;opacity:.55">
            <span class="dot" style="background:#9C27B0;flex-shrink:0"></span>Puntos custom
          </div>

        </div>
      </div>

    </div>
  </div><!-- /panel -->

  <div id="map"></div>

</div><!-- /container -->

<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script src="https://unpkg.com/leaflet.markercluster@1.5.3/dist/leaflet.markercluster.js"></script>
<script>
/* ---- datos GeoJSON ---- */
const E = __EJ__;
const B = __BJ__;
const M = __MJ__;
const T  = __TJ__;   /* postes TSS */
const CP = __CPJ__;  /* puntos custom guardados */

/* ---- colores por empresa ---- */
const COLORS = __COLORS_JSON__;
function col(name) { return COLORS[name] || '__DEF_COLOR__'; }

/* ---- panel toggle ---- */
document.getElementById('toggleBtn').onclick = function() {
  const collapsed = document.getElementById('panel').classList.toggle('collapsed');
  this.innerHTML = collapsed ? '&#9654;' : '&#9664;';
  setTimeout(function() { map.invalidateSize(); }, 220);
};

/* ---- mapa ---- */
const map = L.map('map');

var baseMaps = {
  osm: L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> | SEC Chile'
  }),
  sat: L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
    maxZoom: 19,
    attribution: 'Tiles &copy; Esri &mdash; Source: Esri, DigitalGlobe, USDA'
  }),
  hybrid: L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
    maxZoom: 19,
    attribution: 'Tiles &copy; Esri'
  })
};
var labelsLayer = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}', {
  maxZoom: 19, pane: 'shadowPane'
});

baseMaps.osm.addTo(map);

document.querySelectorAll('input[name=basemap]').forEach(function(radio) {
  radio.addEventListener('change', function() {
    Object.values(baseMaps).forEach(function(l) { if (map.hasLayer(l)) map.removeLayer(l); });
    if (map.hasLayer(labelsLayer)) map.removeLayer(labelsLayer);
    baseMaps[this.value].addTo(map);
    if (this.value === 'hybrid') labelsLayer.addTo(map);
  });
});

/* ---- capa empresas ---- */
const eLayer = L.geoJSON(E, {
  style: function(f) {
    var c = col(f.properties.name);
    return { color: c, weight: 2, opacity: 0.9, fillColor: c, fillOpacity: 0.07 };
  },
  onEachFeature: function(f, l) {
    var p = f.properties;
    l.bindPopup(
      '<b>' + p.name + '</b><br>' +
      'ID empresa: ' + (p.EMPRESA_ID || '&mdash;') + '<br>' +
      'Area: ' + (p.Shape_Area
        ? Number(p.Shape_Area).toLocaleString('es-CL', {maximumFractionDigits:0}) + ' m&sup2;'
        : '&mdash;')
    );
    l.on('mouseover', function(e) { e.target.setStyle({ fillOpacity: 0.2 }); });
    l.on('mouseout', function(e) {
      if (matchesFilter(f.properties.name)) {
        var c = col(f.properties.name);
        e.target.setStyle({ stroke: true, fill: true, color: c, weight: 2, opacity: 0.9, fillColor: c, fillOpacity: 0.07 });
      }
    });
  }
});   /* eLayer: no se agrega al mapa por defecto */

/* ---- capa BT ---- */
const bLayer = L.geoJSON(B, {
  style: { color: '#1565C0', weight: 1.5, opacity: 0.75 },
  onEachFeature: function(f, l) {
    var p = f.properties;
    l.bindPopup(
      '<b>Tramo BT</b><br>' + (p.name||'') + '<br>' +
      'Alimentador: ' + (p.NOMBRE_ALIMENTADOR||'&mdash;') + '<br>' +
      'Longitud: ' + (p.Shape_Length ? Number(p.Shape_Length).toFixed(1)+' m' : '&mdash;')
    );
  }
}).addTo(map);

/* ---- capa MT ---- */
const mLayer = L.geoJSON(M, {
  style: { color: '#E65100', weight: 2, opacity: 0.8 },
  onEachFeature: function(f, l) {
    var p = f.properties;
    l.bindPopup(
      '<b>Tramo MT</b><br>' + (p.name||'') + '<br>' +
      'Alimentador: ' + (p.NOMBRE_ALIMENTADOR||'&mdash;') + '<br>' +
      'Longitud: ' + (p.Shape_Length ? Number(p.Shape_Length).toFixed(1)+' m' : '&mdash;')
    );
  }
}).addTo(map);

/* ---- centrar ---- */
var b = eLayer.getBounds();
if (b.isValid()) map.fitBounds(b, { padding: [20, 20] });

L.control.scale({ imperial: false }).addTo(map);

/* ---- checkboxes de capas en el panel ---- */
function wireChk(id, layer, defaultOn) {
  var chk = document.getElementById(id);
  if (!chk) return;
  if (defaultOn) layer.addTo(map);
  chk.addEventListener('change', function() {
    if (this.checked) layer.addTo(map); else map.removeLayer(layer);
  });
}
wireChk('chk-bt', bLayer, true);
wireChk('chk-mt', mLayer, false);

/* ---- badge ---- */
var inf = L.control({ position: 'bottomleft' });
inf.onAdd = function() {
  var d = L.DomUtil.create('div', 'badge');
  d.innerHTML = 'BT: ' + B.features.length + ' alim. | MT: ' + M.features.length + ' alim. (muestra)';
  return d;
};
inf.addTo(map);

/* ==== CHECKBOXES DE EMPRESA ==== */

/* set de empresas activas (todas activas al inicio) */
var activeCompanies = {};
E.features.forEach(function(f) { activeCompanies[f.properties.name.toLowerCase()] = true; });

function matchesFilter(empresaName) {
  return !!activeCompanies[empresaName.toLowerCase()];
}

function applyFilter() {
  eLayer.eachLayer(function(l) {
    var name = l.feature.properties.name;
    var show = matchesFilter(name);
    var c = col(name);
    l.setStyle(show
      ? { stroke: true,  fill: true,  color: c, weight: 2, opacity: 0.9, fillColor: c, fillOpacity: 0.07 }
      : { stroke: false, fill: false, opacity: 0, fillOpacity: 0 }
    );
  });
  bLayer.eachLayer(function(l) {
    l.setStyle(matchesFilter(l.feature.properties.name)
      ? { color: '#1565C0', weight: 1.5, opacity: 0.75 }
      : { opacity: 0 });
  });
  mLayer.eachLayer(function(l) {
    l.setStyle(matchesFilter(l.feature.properties.name)
      ? { color: '#E65100', weight: 2, opacity: 0.8 }
      : { opacity: 0 });
  });
  /* markers TSS: NO se filtran por empresa */
}

/* "Mostrar zonas" master toggle */
/* Mostrar zonas activo por defecto */
eLayer.addTo(map);
applyFilter();

document.getElementById('chk-zonas').addEventListener('change', function() {
  if (this.checked) { eLayer.addTo(map); applyFilter(); }
  else map.removeLayer(eLayer);
});

/* generar checkboxes por empresa */
var empListEl = document.getElementById('empresaChkList');
var sortedEmpNames = Object.keys(E.features.reduce(function(acc, f) {
  acc[f.properties.name] = true; return acc;
}, {})).sort();

var chkTodas  = document.getElementById('chk-todas');
var empChkRefs = [];   /* {chk, name} para el maestro */

sortedEmpNames.forEach(function(name) {
  var c = col(name);
  var label = document.createElement('label');
  label.className = 'layer-item';
  label.style.paddingLeft = '4px';

  var chk = document.createElement('input');
  chk.type = 'checkbox';
  chk.checked = true;

  var dot = document.createElement('span');
  dot.style.cssText = 'width:10px;height:10px;border-radius:2px;background:' + c + ';flex-shrink:0;display:inline-block';

  var txt = document.createElement('span');
  txt.textContent = name;
  txt.style.flex = '1';

  var zBtn = document.createElement('button');
  zBtn.innerHTML = '&#128269;';
  zBtn.title = 'Zoom a ' + name;
  zBtn.style.cssText = 'background:none;border:none;cursor:pointer;font-size:11px;padding:0 2px;color:#1565C0;flex-shrink:0';
  zBtn.onclick = function(e) {
    e.preventDefault();
    var bounds = null;
    eLayer.eachLayer(function(l) {
      if (l.feature.properties.name === name) {
        var lb = l.getBounds();
        bounds = bounds ? bounds.extend(lb) : lb;
      }
    });
    if (bounds && bounds.isValid()) map.fitBounds(bounds, { padding: [30, 30] });
  };

  chk.addEventListener('change', function() {
    if (this.checked) activeCompanies[name.toLowerCase()] = true;
    else              delete activeCompanies[name.toLowerCase()];
    applyFilter();
    /* sincronizar checkbox maestro */
    var total   = empChkRefs.length;
    var checked = empChkRefs.filter(function(r){ return r.chk.checked; }).length;
    chkTodas.checked       = checked === total;
    chkTodas.indeterminate = checked > 0 && checked < total;
  });

  label.appendChild(chk);
  label.appendChild(dot);
  label.appendChild(txt);
  label.appendChild(zBtn);
  empListEl.appendChild(label);
  empChkRefs.push({ chk: chk, name: name });
});

/* checkbox maestro "Todas" */
chkTodas.addEventListener('change', function() {
  var checked = this.checked;
  empChkRefs.forEach(function(r) {
    r.chk.checked = checked;
    if (checked) activeCompanies[r.name.toLowerCase()] = true;
    else         delete activeCompanies[r.name.toLowerCase()];
  });
  applyFilter();
});

/* ==== PUNTOS CUSTOM ==== */
var customMarkers = [];

var pinIcon = L.divIcon({
  html: '<div style="width:14px;height:14px;background:#9C27B0;border:2px solid #6A1B9A;border-radius:50%;"></div>',
  className: '',
  iconSize: [14, 14],
  iconAnchor: [7, 7],
  popupAnchor: [0, -10]
});

function makeMarker(lat, lon, name) {
  var m = L.marker([lat, lon], { icon: pinIcon });
  m._customName = name || '';
  m.bindPopup(
    '<b>' + (name || 'Punto custom') + '</b><br>' +
    'Lat: ' + lat.toFixed(6) + '<br>' +
    'Lon: ' + lon.toFixed(6)
  );
  m.addTo(map);
  customMarkers.push(m);
  return m;
}

/* pre-cargar puntos guardados en puntos_custom.txt */
if (CP && CP.length > 0) {
  CP.forEach(function(pt) { makeMarker(pt.lat, pt.lon, pt.nombre); });
}

/* guardar puntos custom en TXT descargable */
function saveTXT() {
  if (customMarkers.length === 0) {
    alert('No hay puntos para guardar.');
    return;
  }
  var lines = ['Lat,Lon,Nombre'];
  customMarkers.forEach(function(m) {
    var ll  = m.getLatLng();
    var nom = (m._customName || '').replace(/,/g, ';');
    lines.push(ll.lat.toFixed(6) + ',' + ll.lng.toFixed(6) + ',' + nom);
  });
  var blob = new Blob([lines.join('\\n')], { type: 'text/plain;charset=utf-8' });
  var url  = URL.createObjectURL(blob);
  var a    = document.createElement('a');
  a.href = url; a.download = 'puntos_custom.txt';
  document.body.appendChild(a); a.click();
  document.body.removeChild(a); URL.revokeObjectURL(url);
  document.getElementById('importStatus').style.color = '#2e7d32';
  document.getElementById('importStatus').textContent = customMarkers.length + ' puntos guardados en TXT';
}

function addSinglePoint() {
  var lat  = parseFloat(document.getElementById('inLat').value);
  var lon  = parseFloat(document.getElementById('inLon').value);
  var name = document.getElementById('inName').value.trim();
  if (isNaN(lat) || isNaN(lon) || lat < -90 || lat > 90 || lon < -180 || lon > 180) {
    alert('Coordenadas invalidas. Ej: Lat -33.4569 / Lon -70.6483');
    return;
  }
  makeMarker(lat, lon, name);
  map.setView([lat, lon], 15);
  document.getElementById('inLat').value  = '';
  document.getElementById('inLon').value  = '';
  document.getElementById('inName').value = '';
}

function importPoints() {
  var txt = document.getElementById('bulkInput').value.trim();
  if (!txt) return;
  var lines = txt.split('\\n').filter(function(l) {
    return l.trim() && !l.trim().startsWith('#');
  });
  var ok = 0, fail = 0, pts = [];
  lines.forEach(function(line) {
    var p = line.trim().split(',');
    if (p.length < 2) { fail++; return; }
    var lat  = parseFloat(p[0]);
    var lon  = parseFloat(p[1]);
    var name = p.slice(2).join(',').trim();
    if (isNaN(lat) || isNaN(lon) || lat < -90 || lat > 90 || lon < -180 || lon > 180) {
      fail++; return;
    }
    makeMarker(lat, lon, name);
    pts.push([lat, lon]);
    ok++;
  });
  var st = document.getElementById('importStatus');
  st.style.color = fail > 0 ? '#b71c1c' : '#2e7d32';
  st.textContent = ok + (ok === 1 ? ' punto agregado' : ' puntos agregados') +
                   (fail ? ' · ' + fail + ' error' + (fail > 1 ? 'es' : '') : '');
  if (pts.length === 1) map.setView(pts[0], 15);
  else if (pts.length > 1) map.fitBounds(pts, { padding: [40, 40], maxZoom: 15 });
}

function clearPoints() {
  customMarkers.forEach(function(m) { map.removeLayer(m); });
  customMarkers.length = 0;
  document.getElementById('importStatus').textContent = '';
}

/* click en mapa -> rellena campos lat/lon */
map.on('click', function(e) {
  document.getElementById('inLat').value = e.latlng.lat.toFixed(6);
  document.getElementById('inLon').value = e.latlng.lng.toFixed(6);
});

/* ==== TRAMOS DINAMICOS POR EMPRESA ==== */
var tramoChk  = { BT: true, MT: false };
/* cargar tramos BT al inicio para todas las empresas activas */
setTimeout(function() { syncTramoLayers(); }, 500);
var tramoCache = {};   /* safeName -> { BT: layer|null, MT: layer|null } */

function safeEmp(name) {
  return name.toUpperCase().replace(/[^A-Z0-9]/g, '_');
}

function tramo_style(tipo) {
  return {
    color: tipo === 'BT' ? '#0d47a1' : '#bf360c',
    weight: 1.2, opacity: 0.7
  };
}

function makeTramoLayer(tipo, data) {
  return L.geoJSON(data, {
    style: tramo_style(tipo),
    onEachFeature: function(f, l) {
      var p = f.properties;
      l.bindPopup(
        '<b>Tramo ' + tipo + '</b><br>' +
        'Empresa: ' + (p.EMPRESA||'') + '<br>' +
        'Alimentador: ' + (p.NOMBRE_ALIMENTADOR||'') + '<br>' +
        'Longitud: ' + (p.LARGO ? Number(p.LARGO).toFixed(1)+' m' : '&mdash;')
      );
    }
  });
}

function loadTramoForEmp(tipo, empName, cb) {
  var safe = safeEmp(empName);
  var key  = safe + '_' + tipo;
  if (tramoCache[key] !== undefined) { cb(tramoCache[key]); return; }
  var varName = 'TRAMO_' + tipo + '_' + safe;
  if (window[varName]) {
    tramoCache[key] = makeTramoLayer(tipo, window[varName]);
    cb(tramoCache[key]); return;
  }
  var s  = document.createElement('script');
  s.src  = 'tramos/Tramo_' + tipo + '_' + safe + '.js';
  s.onload = function() {
    tramoCache[key] = window[varName] ? makeTramoLayer(tipo, window[varName]) : null;
    cb(tramoCache[key]);
  };
  s.onerror = function() { tramoCache[key] = null; cb(null); };
  document.head.appendChild(s);
}

function syncTramoLayers() {
  /* para cada empresa activa y tipo activo: cargar y mostrar */
  ['BT','MT'].forEach(function(tipo) {
    Object.keys(activeCompanies).forEach(function(empLow) {
      loadTramoForEmp(tipo, empLow, function(layer) {
        if (!layer) return;
        var shouldShow = tramoChk[tipo] && matchesFilter(empLow);
        if (shouldShow && !map.hasLayer(layer)) layer.addTo(map);
        if (!shouldShow && map.hasLayer(layer))  map.removeLayer(layer);
      });
    });
    /* ocultar empresas que ya no estan activas */
    Object.keys(tramoCache).forEach(function(key) {
      if (!key.endsWith('_' + tipo)) return;
      var layer = tramoCache[key];
      if (!layer) return;
      var empSafe = key.replace('_' + tipo, '');
      var empActive = Object.keys(activeCompanies).some(function(e) {
        return safeEmp(e) === empSafe;
      });
      if ((!tramoChk[tipo] || !empActive) && map.hasLayer(layer)) {
        map.removeLayer(layer);
      }
    });
  });
}

document.getElementById('chk-tramo-bt').addEventListener('change', function() {
  tramoChk.BT = this.checked;
  syncTramoLayers();
});
document.getElementById('chk-tramo-mt').addEventListener('change', function() {
  tramoChk.MT = this.checked;
  syncTramoLayers();
});
/* integrar syncTramoLayers en applyFilter */
var _origApply = applyFilter;
applyFilter = function() { _origApply(); syncTramoLayers(); };

/* ==== MARKERS POSTES TSS ==== */
var COLOR_ALT = { 'A': '#2e7d32', 'B': '#e65100', 'C': '#1565C0', 'D': '#6a1b9a', 'E': '#c62828' };
var tssLayers  = { 'A': L.layerGroup(), 'B': L.layerGroup(), 'C': L.layerGroup(), 'D': L.layerGroup(), 'E': L.layerGroup() };
var tssPoste   = L.layerGroup();
var tssMarkers = [];
var tssListItems = [];
var activeItem   = null;
var tssInitialized = false;

function iconTSS(alt) {
  var bg = COLOR_ALT[alt] || '#555';
  return L.divIcon({
    html: '<div style="width:13px;height:13px;background:' + bg +
          ';border:2px solid rgba(0,0,0,.4);border-radius:50%;"></div>',
    className: '',
    iconSize:   [13, 13],
    iconAnchor: [6,  6],
    popupAnchor:[0, -8]
  });
}

function renderTSS(tssData) {
  Object.keys(tssLayers).forEach(function(alt) { tssLayers[alt].clearLayers(); });
  tssPoste.clearLayers();
  tssMarkers.length = 0;
  tssListItems.length = 0;
  document.getElementById('tssLista').innerHTML = '';

  var postesVistos = {};

  tssData.forEach(function(r) {
    if (r.lat_tss !== null && r.lon_tss !== null) {
      var m = L.marker([r.lat_tss, r.lon_tss], { icon: iconTSS(r.alt) });
      m.bindPopup(
        '<b>PTI: ' + r.pti_id + ' &mdash; Alt. ' + r.alt + '</b><br>' +
        '<b>Operador ID:</b> ' + r.op_id + '<br>' +
        '<b>Nombre:</b> ' + r.nombre + '<br>' +
        '<b>Empresa:</b> ' + r.empresa + '<br>' +
        '<b>N&deg; Poste:</b> ' + (r.n_poste||'&mdash;') +
        '  <b>Altura:</b> ' + (r.altura||'&mdash;') + ' m<br>' +
        '<small style="color:#888">Mandato: ' + r.lat_poste + ', ' + r.lon_poste + '</small><br>' +
        '<small style="color:#888">Alt. ' + r.alt + ': ' + r.lat_tss + ', ' + r.lon_tss + '</small>'
      );
      if (tssLayers[r.alt]) tssLayers[r.alt].addLayer(m);
      else                  tssLayers['A'].addLayer(m);
      m.options.tssEmpresa = r.empresa;
      tssMarkers.push({ pti_id: r.pti_id, alt: r.alt, lat: r.lat_tss, lon: r.lon_tss, marker: m, nombre: r.nombre, empresa: r.empresa });
    }
    var key = r.pti_id;
    if (!postesVistos[key]) {
      postesVistos[key] = true;
      var iconPoste = L.divIcon({
        html: '<div style="width:10px;height:10px;background:#1565C0;' +
              'border:2px solid rgba(0,0,0,.4);border-radius:2px;"></div>',
        className: '', iconSize:[10,10], iconAnchor:[5,5], popupAnchor:[0,-7]
      });
      var mp = L.marker([r.lat_poste, r.lon_poste], { icon: iconPoste, tssEmpresa: r.empresa });
      mp.bindPopup(
        '<b>Poste PTI: ' + r.pti_id + '</b><br>' +
        'Operador ID: ' + r.op_id + '<br>' +
        'Empresa: ' + r.empresa + '<br>' +
        'N&deg; Poste: ' + (r.n_poste||'&mdash;')
      );
      tssPoste.addLayer(mp);
    }
  });

  var altsEnDatos = {};
  tssData.forEach(function(r) { if (r.alt) altsEnDatos[r.alt] = true; });

  if (!tssInitialized) {
    document.getElementById('row-mandato').style.display = '';
    wireChk('chk-mandato', tssPoste, true);
    ['A','B','C','D','E'].forEach(function(alt) {
      var row = document.getElementById('row-alt' + alt);
      if (row) row.style.display = '';
      wireChk('chk-alt' + alt, tssLayers[alt], true);
    });
    tssInitialized = true;
  } else {
    if (document.getElementById('chk-mandato').checked) tssPoste.addTo(map);
    ['A','B','C','D','E'].forEach(function(alt) {
      var chk = document.getElementById('chk-alt' + alt);
      if (chk && chk.checked) tssLayers[alt].addTo(map);
    });
  }

  document.getElementById('row-mandato').style.display = '';
  ['A','B','C','D','E'].forEach(function(alt) {
    var row = document.getElementById('row-alt' + alt);
    if (row) row.style.display = altsEnDatos[alt] ? '' : 'none';
  });

  var allPts = tssData.filter(function(r){ return r.lat_tss; })
                      .map(function(r){ return [r.lat_tss, r.lon_tss]; });
  if (allPts.length) map.fitBounds(allPts, { padding: [40, 40], maxZoom: 14 });

  document.getElementById('sectionSitios').style.display = '';
  var listEl  = document.getElementById('tssLista');
  var countEl = document.getElementById('listCount');

  tssMarkers.sort(function(a, b) {
    return (a.pti_id + a.alt).localeCompare(b.pti_id + b.alt);
  });

  tssMarkers.forEach(function(item) {
    var div = document.createElement('div');
    div.className = 'lista-item';
    var bg = COLOR_ALT[item.alt] || '#555';
    div.innerHTML =
      '<div class="lista-badge" style="background:' + bg + '">' + item.alt + '</div>' +
      '<div class="lista-text">' +
        '<div class="lista-pti">' + item.pti_id + '</div>' +
        '<div class="lista-nom">' + item.nombre + '</div>' +
      '</div>';
    div.onclick = function() {
      var altLayer = tssLayers[item.alt];
      if (altLayer && !map.hasLayer(altLayer)) altLayer.addTo(map);
      map.setView([item.lat, item.lon], 18);
      setTimeout(function() { item.marker.openPopup(); }, 250);
      if (activeItem) activeItem.classList.remove('active');
      div.classList.add('active');
      activeItem = div;
    };
    listEl.appendChild(div);
    tssListItems.push({ el: div, pti: item.pti_id.toLowerCase(), nom: item.nombre.toLowerCase(), empresa: item.empresa });
  });

  countEl.textContent = tssListItems.length;
}

function parsePostesTXT(text) {
  var lines = text.replace(/\\r/g, '').split('\\n');
  if (lines.length < 2) return [];
  var header = lines[0].replace(/^\\uFEFF/, '').split(',').map(function(h){ return h.trim(); });
  var registros = [];
  for (var i = 1; i < lines.length; i++) {
    var line = lines[i].trim();
    if (!line) continue;
    var parts = line.split(',');
    var row = {};
    header.forEach(function(h, idx) { row[h] = (parts[idx] || '').trim(); });
    var lat_p = parseFloat(row['Lat_Poste']);
    var lon_p = parseFloat(row['Lon_Poste']);
    if (isNaN(lat_p) || isNaN(lon_p)) continue;
    var lat_t = parseFloat(row['Lat_TSS']);
    var lon_t = parseFloat(row['Lon_TSS']);
    registros.push({
      pti_id:    row['PTI_ID']      || '',
      op_id:     row['Operador_ID'] || '',
      nombre:    row['Nombre']      || '',
      alt:       row['Alternativa'] || '',
      empresa:   row['Empresa']     || '',
      lat_poste: lat_p,
      lon_poste: lon_p,
      lat_tss:   isNaN(lat_t) ? null : lat_t,
      lon_tss:   isNaN(lon_t) ? null : lon_t,
      n_poste:   row['N_Poste']     || '',
      altura:    row['Altura']      || '',
    });
  }
  return registros;
}

document.getElementById('tssFile').addEventListener('change', function(e) {
  var file = e.target.files[0];
  if (!file) return;
  var statusEl = document.getElementById('tssFileStatus');
  statusEl.style.color = '#555';
  statusEl.textContent = 'Leyendo...';
  var reader = new FileReader();
  reader.onload = function(evt) {
    var rows = parsePostesTXT(evt.target.result);
    if (rows.length === 0) {
      statusEl.style.color = '#b71c1c';
      statusEl.textContent = 'Sin datos validos en el archivo';
      return;
    }
    renderTSS(rows);
    statusEl.style.color = '#2e7d32';
    statusEl.textContent = rows.length + ' postes cargados';
  };
  reader.readAsText(file, 'utf-8');
});

document.getElementById('listSearch').addEventListener('input', function() {
  var q = this.value.toLowerCase().trim();
  var n = 0;
  tssListItems.forEach(function(it) {
    var show = !q || it.pti.indexOf(q) !== -1 || it.nom.indexOf(q) !== -1;
    it.el.style.display = show ? '' : 'none';
    if (show) n++;
  });
  document.getElementById('listCount').textContent = n;
});
</script>
</body>
</html>"""

# ── reemplazar placeholders con datos reales ──────────────────────────────────

html = (HTML
    .replace('__EJ__',          EJ)
    .replace('__BJ__',          BJ)
    .replace('__MJ__',          MJ)
    .replace('__TJ__',          TJ)
    .replace('__CPJ__',         CPJ)
    .replace('__COLORS_JSON__', COLORS_JSON)
    .replace('__DEF_COLOR__',   DEF_COLOR)
    .replace('__LEGEND_ITEMS__',legend_items)
)

out = os.path.join(BASE, 'sec.html')
with open(out, 'w', encoding='utf-8') as f:
    f.write(html)

mb = os.path.getsize(out) / 1024 / 1024
print(f'\nGenerado: {out}')
print(f'Tamano:   {mb:.1f} MB')
