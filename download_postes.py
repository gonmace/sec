#!/usr/bin/env python3
"""
Descarga solo los postes de CGE (EMPRESA_ID=18) desde el ArcGIS REST API
de la SEC Chile y guarda Poste.geojson en la carpeta CGE.

Ejecutar: python download_postes.py
"""
import urllib.request
import urllib.parse
import urllib.error
import json
import os
import ssl
import time

BASE_URL   = 'https://apps.sec.cl/arcgis/rest/services/Layers/MapServer'
OUT_DIR    = r'C:\Users\gonma\Documents\Claude\CGE'
EMPRESA_ID = 18     # CGE
PAGE       = 1000   # registros por peticion (limite ArcGIS)

# Contexto SSL sin verificacion de certificado (servidores gov con cert vencido)
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode    = ssl.CERT_NONE

HEADERS = {
    'User-Agent': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                   'AppleWebKit/537.36 (KHTML, like Gecko) '
                   'Chrome/124.0.0.0 Safari/537.36'),
    'Accept':     'application/json, text/plain, */*',
    'Referer':    'https://apps.sec.cl/',
}

def fetch_json(url, retries=3):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception as e:
            if attempt < retries - 1:
                print(f'    reintento {attempt+2}/{retries}...', end=' ', flush=True)
                time.sleep(3)
            else:
                raise e

# ── 1. Descubrir el ID de la capa de postes ───────────────────────────────────

print('Consultando capas disponibles...')
LAYER_ID = None
try:
    info = fetch_json(f'{BASE_URL}?f=json')
    print('Capas:')
    for lyr in info.get('layers', []):
        print(f"  ID {lyr['id']:3d} | {lyr.get('type',''):20s} | {lyr['name']}")
        nm = lyr['name'].lower()
        if any(k in nm for k in ['poste', 'pole', 'apoyo', 'estructura']):
            LAYER_ID   = lyr['id']
            LAYER_NAME = lyr['name']
except Exception as e:
    print(f'  No se pudo listar capas: {e}')

if LAYER_ID is None:
    LAYER_ID   = 3        # fallback: intentar capa 3
    LAYER_NAME = 'Poste'
    print(f'Usando capa ID={LAYER_ID} por defecto')
else:
    print(f'\nCapa de postes: ID={LAYER_ID} — {LAYER_NAME}')

# ── 2. Conteo de postes CGE ───────────────────────────────────────────────────

where_clause = f'EMPRESA_ID={EMPRESA_ID}'
print(f'\nFiltro: {where_clause}  (solo CGE)')

count_url = (f'{BASE_URL}/{LAYER_ID}/query?'
             + urllib.parse.urlencode({'where': where_clause,
                                       'returnCountOnly': 'true',
                                       'f': 'json'}))
try:
    total = fetch_json(count_url).get('count', 0)
    print(f'Postes CGE encontrados: {total:,}')
except Exception as e:
    total = None
    print(f'No se pudo obtener conteo: {e}')

# ── 3. Descargar en paginas ───────────────────────────────────────────────────

features = []
offset   = 0
print('\nDescargando...')

while True:
    params = urllib.parse.urlencode({
        'where':             where_clause,
        'outFields':         '*',
        'f':                 'geojson',
        'resultOffset':      offset,
        'resultRecordCount': PAGE,
    })
    url = f'{BASE_URL}/{LAYER_ID}/query?{params}'

    try:
        data = fetch_json(url)
    except Exception as e:
        print(f'  Error en offset={offset}: {e}')
        break

    batch = data.get('features', [])
    if not batch:
        break

    features.extend(batch)
    offset += len(batch)

    pct = f' ({offset/total*100:.0f}%)' if total else ''
    print(f'  {offset:,}{pct}')

    if len(batch) < PAGE:
        break   # ultima pagina

    time.sleep(0.2)

print(f'\nTotal descargados: {len(features):,} postes')

# ── 4. Guardar como GeoJSON ───────────────────────────────────────────────────

if not features:
    print('\nSin resultados. Verifica conexion o el ID de la capa.')
    print('Puedes listar las capas visitando:')
    print(f'  {BASE_URL}?f=json')
    exit(1)

# Conservar solo campos utiles
KEEP = {'EMPRESA_ID', 'NOMBRE_EMPRESA', 'TIPO_POSTE', 'ALTURA',
        'ALIMENTADOR_ID', 'NOMBRE_ALIMENTADOR', 'OBJECTID', 'fid',
        'MATERIAL', 'ESTADO'}

def slim(feat):
    props = feat.get('properties') or {}
    return {
        'type':       'Feature',
        'properties': {k: v for k, v in props.items() if k in KEEP and v is not None},
        'geometry':   feat.get('geometry'),
    }

geojson = {
    'type':     'FeatureCollection',
    'features': [slim(f) for f in features if f.get('geometry')],
}

out_path = os.path.join(OUT_DIR, 'Poste.geojson')
with open(out_path, 'w', encoding='utf-8') as fp:
    json.dump(geojson, fp, separators=(',', ':'))

mb = os.path.getsize(out_path) / 1024 / 1024
print(f'\n✓ Guardado: {out_path}')
print(f'  Postes CGE: {len(geojson["features"]):,}')
print(f'  Tamano:     {mb:.1f} MB')
print(f'\nAhora ejecuta: python generate_map.py')
