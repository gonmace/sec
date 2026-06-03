# Red Eléctrica Chile — Mapa Interactivo SEC

Visualizador interactivo de la red eléctrica de Chile basado en datos públicos de la SEC (Superintendencia de Electricidad y Combustibles). Genera un archivo HTML autocontenido con mapa Leaflet que incluye zonas de empresas, alimentadores BT/MT, tramos por empresa y postes TSS.

---

## Estructura del proyecto

```
CGE/
├── generate_map.py          # Genera sec.html (script principal)
├── sec.html                 # Mapa generado — abrir en navegador
│
├── download_alimentadores.py  # Descarga alimentadores BT/MT desde SEC API
├── download_tramos.py         # Descarga tramos BT/MT por empresa desde SEC API
├── download_postes.py         # Descarga postes CGE desde SEC API
├── extract_postes_tss.py      # Extrae postes TSS desde Excel → postes.txt
│
├── Empresa.kml              # Zonas de concesión por empresa (fuente)
├── alimentador_BT.geojson   # Alimentadores BT (generado por download_alimentadores.py)
├── alimentador_MT.geojson   # Alimentadores MT (generado por download_alimentadores.py)
├── postes.txt               # Postes TSS (generado por extract_postes_tss.py)
│
└── tramos/
    ├── Tramo_BT_CGE.js      # Tramos BT por empresa (carga dinámica)
    ├── Tramo_MT_CGE.js
    └── ...                  # Un par BT/MT por cada una de las 25 empresas
```

---

## Uso rápido

### 1. Generar el mapa

Con los archivos de datos ya presentes, ejecutar:

```bash
python generate_map.py
```

Esto genera `sec.html`. Abrir ese archivo en cualquier navegador moderno.

### 2. Cargar postes TSS (opcional)

En el panel lateral del mapa, sección **Postes TSS**, hacer clic en **Seleccionar postes.txt** y elegir el archivo. Los marcadores se cargan sin necesidad de regenerar el HTML.

---

## Actualizar los datos desde la SEC

Los scripts de descarga consultan directamente la API ArcGIS de la SEC (`apps.sec.cl`). Ejecutar en el orden indicado:

```bash
# Alimentadores completos (todas las empresas)
python download_alimentadores.py

# Tramos detallados por empresa (25 empresas × BT/MT)
python download_tramos.py

# Postes CGE (opcional)
python download_postes.py

# Regenerar el mapa
python generate_map.py
```

> Los scripts usan SSL sin verificación de certificado porque el servidor de la SEC opera con certificados vencidos.

---

## Generar postes.txt desde Excel

El archivo `postes.txt` contiene los postes del proyecto TSS (Tekon). Se genera a partir del Excel de levantamiento:

```bash
python extract_postes_tss.py
```

**Requiere:** `openpyxl` (`pip install openpyxl`) y el archivo Excel en la ruta configurada dentro del script.

**Columnas del CSV generado:**

| Campo | Descripción |
|---|---|
| PTI_ID | Identificador PTI del poste |
| Operador_ID | ID interno del operador |
| Nombre | Nombre / dirección |
| Alternativa | A, B, C, D o E |
| Empresa | Distribuidora eléctrica |
| Lat_Poste / Lon_Poste | Coordenadas del poste (mandato) |
| Lat_TSS / Lon_TSS | Coordenadas de la ubicación TSS propuesta |
| N_Poste | Número de poste |
| Altura | Altura del poste en metros |

---

## Funcionalidades del mapa

| Función | Descripción |
|---|---|
| Filtro por empresa | Activa/desactiva zonas y capas de red por distribuidora |
| Alimentadores BT/MT | Capas GeoJSON de alimentadores de la SEC |
| Tramos (detalle) | Carga dinámica de tramos por empresa al activar la capa |
| Postes TSS | Marcadores por alternativa (A–E) cargados desde archivo local |
| Puntos custom | Agregar puntos manualmente o importar lista lat,lon,nombre |
| Guardar TXT | Exporta los puntos custom como `puntos_custom.txt` |
| Mapa base | OSM, Satélite o Satélite + etiquetas |

---

## Empresas incluidas

25 distribuidoras eléctricas de Chile: CEC, CGE, CHILECTRA, CHILQUINTA, CODINER, COELCHA, COOPELAN, COOPREL, COPELEC, CRELL, EDECSA, EDELAYSEN, EDELMAG, EEC, EEPA, EMELCA, FRONTEL, LITORAL, LUZANDES, LUZLINARES, LUZOSORNO, LUZPARRAL, SAESA, SOCOEPA, TILTIL.

---

## Dependencias

**Python 3.x** — bibliotecas estándar (`urllib`, `json`, `csv`, `xml`) más:

```bash
pip install openpyxl   # solo para extract_postes_tss.py
```

El archivo `sec.html` usa CDN de internet para Leaflet y MarkerCluster; requiere conexión al abrirlo por primera vez (o que el navegador tenga caché).
