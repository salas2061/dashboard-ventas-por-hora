# Dashboard BBVA · Estrategia de canales · Ventas por hora

Dashboard ejecutivo (Streamlit + Plotly + Pandas) para analizar las ventas por hora de la red de oficinas,
probar escenarios de horario y armar tablas dinámicas.

## Datos
- `datos/ventas.parquet` (5.5 MB): ventas en formato compacto, solo con las columnas que usa el dashboard. Cliente y
  ticket son códigos numéricos (sirven para contar únicos, no se pueden revertir) y la hora es la media hora del
  ticket. **Contiene información interna: mantener este repositorio privado.**
- `oficinas.csv`: catálogo de oficinas.

## Ejecutar en local
```bash
pip install -r requirements.txt
streamlit run app.py
```
Si existe `VENTAS_HORA.csv` junto a `app.py` se usa ese archivo; si no, `datos/ventas.parquet`.

## Producción en Render
1. Render → **New → Blueprint** y elegir este repositorio (usa `render.yaml`).
2. El dashboard abre directo, sin contraseña. Para protegerlo, definir la variable `APP_PASSWORD` en Render (Environment).
3. El build instala dependencias y prepara los datos (`scripts/preparar.py`); el arranque es rápido.

Variables de entorno: `APP_PASSWORD` (opcional: si existe, la app pide esa contraseña), `DASH_PRODUCCION=1` (ya definida en `render.yaml`).

## Actualizar los datos
Con el CSV completo en la carpeta: `python scripts/compactar.py` (genera `datos/ventas.parquet`), luego commit y push.
Render vuelve a desplegar y recalcula.
