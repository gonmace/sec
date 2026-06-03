#!/usr/bin/env python3
"""
Descarga Tramo_BT y Tramo_MT desde la API SEC, divididos por empresa.
Guarda como archivos JS en la carpeta tramos/ para carga dinamica.

Ejecutar: python download_tramos.py
"""
import urllib.request, urllib.parse, json, os, ssl, time, re

BASE_URL = 'https://apps.sec.cl/arcgis/rest/services/Layers/MapServer'
OUT_DIR  = os.path.join(r'C:\Users\gonma\Documents\Claude\CGE', 'tramos')
PAGE     = 1000
LIMIT    = 3000   # max tramos por empresa por tipo (BT o MT)
PREC     = 4      # decimales en coordenadas

# Campos a conservar (el resto se descarta para reducir tamano)
KEEP_FIELDS = {'EMPRESA_ID', 'EMPRESA', 'ALIMENTADOR_ID', 'NOMBRE_ALIMENTADOR',
               'TIPO_TENSION', 'LARGO', 'Shape_Length'}

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode    = ssl.CERT_NONE
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0',
    'Referer':    'https://apps.sec.cl/',
}

os.makedirs(OUT_DIR, exist_ok=True)

def fetch(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
        return json.loads(r.read().decode('utf-8'))

def safe_name(s):
    """Nombre seguro para archivo y variable JS"""
    return re.sub(r'[^A-Za-z0-9]', '_', s.strip().upper())

def simplify_geom(geom):
    """Simplifica geometria reduciendo puntos"""
    def thin(coords):
        if len(coords) <= 3:
            return [[round(x,PREC), round(y,PREC)] for x,y in coords]
        step = max(1, len(coords) // 8)
        t = coords[::step]
        if t[-1] != coords[-1]: t.append(coords[-1])
        return [[round(x,PREC), round(y,PREC)] for x,y in t]

    gt = geom.get('type','')
    if gt == 'MultiLineString':
        geom['coordinates'] = [thin(ln) for ln in geom['coordinates'] if len(ln) >= 2]
    elif gt == 'LineString':
        geom['coordinates'] = thin(geom['coordinates'])
    return geom

def slim_props(props):
    """Conserva solo campos utiles"""
    return {k: v for k, v in props.items() if k in KEEP_FIELDS and v is not None}

def download_empresa_layer(layer_id, layer_name, empresa):
    where  = f"EMPRESA='{empresa}'"
    params_count = urllib.parse.urlencode({'where': where, 'returnCountOnly': 'true', 'f': 'json'})
    try:
        total = fetch(f'{BASE_URL}/{layer_id}/query?{params_count}').get('count', 0)
    except Exception as e:
        print(f'    Error conteo: {e}')
        return None

    if total == 0:
        return None

    features, offset = [], 0
    while len(features) < LIMIT:
        params = urllib.parse.urlencode({
            'where': where,
            'outFields': ','.join(KEEP_FIELDS),
            'f': 'geojson',
            'resultOffset': offset,
            'resultRecordCount': PAGE,
        })
        try:
            data  = fetch(f'{BASE_URL}/{layer_id}/query?{params}')
            batch = data.get('features', [])
        except Exception as e:
            print(f'    Error pagina offset={offset}: {e}')
            break

        if not batch:
            break

        for feat in batch:
            feat['properties'] = slim_props(feat.get('properties') or {})
            if feat.get('geometry'):
                feat['geometry'] = simplify_geom(feat['geometry'])

        features.extend(batch)
        offset += len(batch)

        if len(batch) < PAGE:
            break
        time.sleep(0.1)

    if not features:
        return None

    return {'type': 'FeatureCollection', 'features': features[:LIMIT]}

# ── obtener lista de empresas disponibles ─────────────────────────────────────

# Lista de empresas del KML (ya verificada)
empresas = ['CEC','CGE','CHILECTRA','CHILQUINTA','CODINER','COELCHA',
            'COOPELAN','COOPREL','COPELEC','CRELL','EDECSA','EDELAYSEN',
            'EDELMAG','EEC','EEPA','EMELCA','FRONTEL','LITORAL',
            'LUZANDES','LUZLINARES','LUZOSORNO','LUZPARRAL','SAESA','SOCOEPA','TILTIL']
print(f'{len(empresas)} empresas a descargar')

LAYERS = [(1, 'BT'), (2, 'MT')]

# ── descargar por empresa ─────────────────────────────────────────────────────

resumen = []
total_files = 0

for empresa in empresas:
    sname = safe_name(empresa)
    print(f'\n[{empresa}]')

    for lid, tipo in LAYERS:
        print(f'  Tramo_{tipo}...', end=' ', flush=True)
        gj = download_empresa_layer(lid, f'Tramo_{tipo}', empresa)

        if gj is None:
            print('sin datos')
            continue

        n    = len(gj['features'])
        vname = f'TRAMO_{tipo}_{sname}'
        fname = f'Tramo_{tipo}_{sname}.js'
        fpath = os.path.join(OUT_DIR, fname)

        js_content = f'window.{vname}={json.dumps(gj, separators=(",",":"))};\n'
        with open(fpath, 'w', encoding='utf-8') as f:
            f.write(js_content)

        kb = os.path.getsize(fpath) / 1024
        print(f'{n} tramos  ({kb:.0f} KB)  -> {fname}')
        resumen.append((empresa, tipo, n, kb))
        total_files += 1

print(f'\nGenerados: {total_files} archivos en {OUT_DIR}')
print('\nResumen:')
for emp, tipo, n, kb in resumen:
    print(f'  {emp:20s} {tipo}  {n:5d} tramos  {kb:6.0f} KB')

print('\nAhora ejecuta: python generate_map.py')
