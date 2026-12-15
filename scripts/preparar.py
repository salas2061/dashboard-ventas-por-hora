"""Se ejecuta al construir el servicio: prepara los datos una vez para que la app arranque rápido y con poca memoria."""
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("DASH_PRODUCCION", "1")

from nucleo import datos as D  # noqa: E402

csv = RAIZ / "datos" / "ventas.parquet"
cat = RAIZ / "oficinas.csv"
t = time.time()
d = D.cargar_desde_disco(str(csv), str(cat), D.sello(csv), D.sello(cat))
print(f"Datos preparados: {len(d):,} filas en {time.time() - t:.1f} s")
