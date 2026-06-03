#!/usr/bin/env python3
"""
Descarga los alimentadores completos desde el ArcGIS REST API de la SEC.
Capas: alimentador_MT (3), alimentador_BT (4), Alimentador (5)
Ejecutar: python download_alimentadores.py
"""
import urllib.request, urllib.parse, json, os, ssl, time

BASE_URL = 'https://apps.sec.cl/arcgis/rest/services/Layers/MapServer'
OUT_DIR  = r'C:\Users\gonma\Documents\Claude\CGE'
PAGE     = 1000

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode    = ssl.CERT_NONE

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0',
    'Accept':     'application/json, */*',
    'Referer':    'https://apps.sec.cl/',
}

LAYERS = [
    (3, 'alimentador_MT'),
    (4, 'alimentador_BT'),
    (5, 'Alimentador'),
]

def fetch(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
        return json.loads(r.read().decode('utf-8'))

def download_layer(layer_id, name):
    print(f'\n[{name}] Descargando capa {layer_id}...')

    # conteo total
    count_url = (f'{BASE_URL}/{layer_id}/query?'
                 + urllib.parse.urlencode({'where':'1=1','returnCountOnly':'true','f':'json'}))
    total = fetch(count_url).get('count', 0)
    print(f'  Total: {total} registros')

    features, offset = [], 0
    while True:
        params = urllib.parse.urlencode({
            'where': '1=1',
            'outFields': '*',
            'f': 'geojson',
            'resultOffset': offset,
            'resultRecordCount': PAGE,
        })
        data  = fetch(f'{BASE_URL}/{layer_id}/query?{params}')
        batch = data.get('features', [])
        if not batch:
            break

        # simplificar coords a 5 decimales
        for feat in batch:
            geom = feat.get('geometry', {})
            if geom.get('type') == 'MultiLineString':
                geom['coordinates'] = [
                    [[round(x,5), round(y,5)] for x,y in line]
                    for line in geom['coordinates']
                ]
            elif geom.get('type') == 'LineString':
                geom['coordinates'] = [[round(x,5), round(y,5)] for x,y in geom['coordinates']]

        features.extend(batch)
        offset += len(batch)
        print(f'  {offset}/{total}', end='\r', flush=True)

        if len(batch) < PAGE:
            break
        time.sleep(0.15)

    print(f'  OK: {len(features)} features')

    gj = {'type': 'FeatureCollection', 'features': features}
    out = os.path.join(OUT_DIR, f'{name}.geojson')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(gj, f, separators=(',',':'))

    mb = os.path.getsize(out) / 1024 / 1024
    print(f'  Guardado: {out}  ({mb:.1f} MB)')
    return len(features)

total = 0
for lid, lname in LAYERS:
    total += download_layer(lid, lname)

print(f'\nCompleto: {total} features en total')
print('Ahora ejecuta: python generate_map.py')
