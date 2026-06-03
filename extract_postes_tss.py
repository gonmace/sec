#!/usr/bin/env python3
"""
Extrae datos de POSTES TSS desde el Excel y genera postes.txt
Ejecutar: python extract_postes_tss.py
"""
import openpyxl
import csv
import re
import os

EXCEL = r'C:\Users\gonma\00 TEKON\130-POSTES TSS\POSTES RL (260523)_INFO_v4.xlsx'
OUT   = r'C:\Users\gonma\Documents\Claude\CGE\postes.txt'

# Columnas en la hoja LEVANTAMIENTO (indice 0)
# 0:FECHA  1:PTI_ID  2:ID  3:DIRECCION  4:ALTERNATIVA  5:EMPRESA
# 6:LAT(G) 7:LON(G)  10:LAT_ALT  11:LON_ALT  15:ALTURA  17:N_POSTE

def limpiar_coord(valor):
    """Elimina simbolo de grado y espacios, retorna float o None"""
    if valor is None:
        return None
    s = re.sub(r'[^\d\-\.]', '', str(valor))
    try:
        f = float(s)
        return f if -90 <= f <= 90 or -180 <= f <= 180 else None
    except ValueError:
        return None

print(f'Leyendo: {EXCEL}')
wb = openpyxl.load_workbook(EXCEL, read_only=True, data_only=True)
ws = wb['LEVANTAMIENTO']

filas = list(ws.iter_rows(values_only=True))
wb.close()

encabezado = filas[0]
datos      = filas[1:]

print(f'Columnas encontradas:')
for i, col in enumerate(encabezado):
    if col: print(f'  [{i:2d}] {col}')

# ── extraccion ────────────────────────────────────────────────────────────────

registros = []
errores   = 0

for i, fila in enumerate(datos, start=2):
    if not any(fila):
        continue

    pti_id      = str(fila[1]).strip()  if fila[1]  else ''
    operador_id = str(fila[2]).strip()  if fila[2]  else ''
    nombre      = str(fila[3]).strip()  if fila[3]  else ''
    alternativa = str(fila[4]).strip()  if fila[4]  else ''
    empresa     = str(fila[5]).strip()  if fila[5]  else ''
    lat_poste   = limpiar_coord(fila[6])
    lon_poste   = limpiar_coord(fila[7])
    lat_tss     = limpiar_coord(fila[10])
    lon_tss     = limpiar_coord(fila[11])
    altura      = fila[15] if fila[15] else ''
    n_poste     = str(fila[17]).strip() if fila[17] else ''

    if lat_poste is None or lon_poste is None:
        print(f'  AVISO fila {i}: coordenadas de poste invalidas ({fila[6]}, {fila[7]})')
        errores += 1
        continue

    registros.append({
        'PTI_ID':      pti_id,
        'Operador_ID': operador_id,
        'Nombre':      nombre,
        'Alternativa': alternativa,
        'Empresa':     empresa,
        'Lat_Poste':   lat_poste,
        'Lon_Poste':   lon_poste,
        'Lat_TSS':     lat_tss if lat_tss is not None else '',
        'Lon_TSS':     lon_tss if lon_tss is not None else '',
        'N_Poste':     n_poste,
        'Altura':      altura,
    })

# ── guardar TXT (CSV con coma) ────────────────────────────────────────────────

CAMPOS = ['PTI_ID','Operador_ID','Nombre','Alternativa','Empresa',
          'Lat_Poste','Lon_Poste','Lat_TSS','Lon_TSS','N_Poste','Altura']

with open(OUT, 'w', encoding='utf-8', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=CAMPOS)
    writer.writeheader()
    writer.writerows(registros)

print(f'\nOK Exportados: {len(registros)} registros  |  Errores: {errores}')
print(f'  Archivo: {OUT}')

# ── resumen ────────────────────────────────────────────────────────────────────
from collections import Counter
alt_count = Counter(r['Alternativa'] for r in registros)
emp_count = Counter(r['Empresa']     for r in registros)
print(f'\n  Alternativas: { dict(alt_count) }')
print(f'  Empresas:     { dict(emp_count) }')
print(f'\nAhora ejecuta: python generate_map.py')
