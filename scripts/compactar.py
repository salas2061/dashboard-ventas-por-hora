"""Convierte el CSV de ventas en un archivo compacto (Parquet) con solo lo que usa el dashboard.

Uso:  python scripts/compactar.py [VENTAS_HORA.csv] [salida.parquet]

- Conserva las 18 columnas que usa el dashboard; el resto (DNI, banquero, contratos…) no se incluye.
- cliente y ticket pasan a códigos numéricos (sirven para contar únicos, no se pueden revertir).
- La hora exacta del ticket pasa a media hora (0–47): es lo único que usan las vistas.
- Las filas se ordenan para comprimir mejor. Los resultados del dashboard no cambian.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from nucleo.datos import COLUMNAS, VACIOS  # noqa: E402

origen = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "VENTAS_HORA.csv"
destino = Path(sys.argv[2]) if len(sys.argv) > 2 else RAIZ / "datos" / "ventas.parquet"

d = pd.read_csv(origen, dtype=str, keep_default_na=False, usecols=lambda c: c in COLUMNAS)
asoc = ~d["id_tkt_tmp"].str.strip().str.upper().isin(VACIOS)
hms = pd.to_datetime(d["ticket_generation_hms_date"], format="%H:%M:%S", errors="coerce")
d["media_hora"] = np.where(asoc & hms.notna(), 2 * hms.dt.hour + (hms.dt.minute >= 30), -1).astype("int8")
d = d.drop(columns="ticket_generation_hms_date")
d["customer_id"] = pd.factorize(d["customer_id"].replace("", None))[0].astype("int32")  # -1 = sin dato
d["id_tkt_tmp"] = pd.factorize(d["id_tkt_tmp"].where(asoc))[0].astype("int32")           # -1 = sin ticket
d["operation_amount"] = pd.to_numeric(d["operation_amount"], errors="coerce")
for c in d.columns:
    if d[c].dtype == object:
        d[c] = d[c].astype("category")
orden = [c for c in ["source_branch_id", "month_id", "ticket_creation_date", "contract_register_date",
                     "product_description"] if c in d]
d = d.sort_values(orden, kind="stable").reset_index(drop=True)
destino.parent.mkdir(exist_ok=True)
pq.write_table(pa.Table.from_pandas(d, preserve_index=False), destino, compression="zstd", compression_level=19)
print(f"{len(d):,} filas -> {destino} ({destino.stat().st_size / 1e6:.1f} MB)")
