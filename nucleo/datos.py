"""Carga, limpieza y métricas. Ninguna fila de ventas se elimina."""
import os
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

VERSION_CACHE = "v4.1"
MESES = ["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO",
         "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"]
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
ZONAS = ["LIMA", "PROVINCIA", "Sin catálogo"]
SIN_CAT, SIN_DATO, SIN_TKT = "Sin catálogo", "Sin dato", "Sin ticket"
CODIGO_GENERICO = "706"
NOMBRE_GENERICO = "Código genérico 706"
VACIOS = ["", "NULL", "NAN", "NONE", "-"]

COLUMNAS = {
    "customer_id": "cliente", "month_id": "month_id", "source_branch_id": "Código de oficina",
    "currency_id": "Moneda", "contract_register_date": "fecha_venta", "operation_amount": "importe",
    "product_description": "Producto", "product_group": "Grupo de producto",
    "channel_description": "Canal de venta", "subchannel_description": "Subcanal",
    "tipo_producto": "Tipo de producto", "id_tkt_tmp": "ticket",
    "branch_cust_attn_channel_type": "Punto de atención", "tipo_cliente": "Tipo de cliente",
    "ticket_creation_date": "fecha_ticket", "ticket_generation_hms_date": "hora_ticket",
    "segment_group_desc": "Segmento", "segment_desc": "Subsegmento",
}
OBLIGATORIAS = ["customer_id", "month_id", "source_branch_id", "id_tkt_tmp",
                "ticket_generation_hms_date", "ticket_creation_date", "tipo_producto",
                "channel_description", "contract_register_date"]
CAMPOS_CATALOGO = {"oficina": "Oficina", "división": "División", "categoría": "Categoría",
                   "clasificación": "Clasificación", "ubicación": "Ubicación",
                   "afluencia": "Afluencia", "dirección": "Dirección", "distrito": "Distrito",
                   "provincia": "Provincia", "departamento": "Departamento", "zona": "Zona"}


def franja_h(h):
    return f"{int(h):02d}–{int(h) + 1:02d} h"


def franja_s(s):
    a, b = int(s) * 30, (int(s) + 1) * 30
    return f"{a // 60:02d}:{a % 60:02d}–{b // 60:02d}:{b % 60:02d} h"


FRANJAS = [franja_h(h) for h in range(24)]
FRANJAS_30 = [franja_s(s) for s in range(48)]


def paso():
    """Tramos por hora según la partición elegida: 1 = horas enteras, 2 = medias horas."""
    return 2 if st.session_state.get("particion") == "Medias horas" else 1


def col_hora():
    return "s" if paso() == 2 else "h"


def franja(i):
    """Etiqueta de un tramo según la partición vigente (el índice es la hora o la media hora)."""
    return franja_s(i) if paso() == 2 else franja_h(i)


def normaliza_codigo(s):
    return s.astype(str).str.strip().str.lstrip("0")


def leer_catalogo(ruta):
    c = pd.read_csv(ruta, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    ren = {}
    for col in c.columns:
        k = col.strip().lower()
        if k in ("source_branch_id", "codigo_oficina", "cod. ofic."):
            ren[col] = "Código de oficina"
        elif k in CAMPOS_CATALOGO:
            ren[col] = CAMPOS_CATALOGO[k]
    c = c.rename(columns=ren)
    faltan = {"Código de oficina", "Oficina", "División", "Zona"} - set(c.columns)
    if faltan:
        raise ValueError(f"El catálogo no tiene las columnas: {', '.join(sorted(faltan))}")
    for col in c.columns:
        c[col] = c[col].str.strip()
        c.loc[c[col].str.upper().isin(VACIOS), col] = SIN_DATO
    c["Código de oficina"] = normaliza_codigo(c["Código de oficina"])
    c["División"] = c["División"].str.replace("SAN MARTÍN", "SAN MARTIN", regex=False)
    if c["Código de oficina"].duplicated().any():
        rep = c.loc[c["Código de oficina"].duplicated(), "Código de oficina"].tolist()
        raise ValueError(f"El catálogo tiene códigos de oficina repetidos: {rep[:10]}")
    return c


FILAS_POR_BLOQUE = 25_000


def _bloque(d, cat):
    """Prepara un bloque de filas. Se procesa por bloques para no cargar todo el CSV como texto a la vez."""
    for col in COLUMNAS.values():
        if col not in d:
            d[col] = ""
    n = len(d)
    d["Código de oficina"] = normaliza_codigo(d["Código de oficina"])
    d = d.merge(cat.drop(columns=["Dirección"], errors="ignore"), on="Código de oficina",
                how="left", validate="many_to_one", indicator="_cruce")
    if len(d) != n:
        raise ValueError("El cruce con el catálogo cambió la cantidad de ventas.")
    sin = d.pop("_cruce").eq("left_only")
    for col in [c for c in CAMPOS_CATALOGO.values() if c in d]:
        d.loc[sin, col] = SIN_CAT
    generico = d["Código de oficina"].eq(CODIGO_GENERICO) & sin
    d.loc[sin, "Oficina"] = SIN_CAT + " · " + d.loc[sin, "Código de oficina"]
    d.loc[generico, "Oficina"] = NOMBRE_GENERICO
    d["generico"] = generico

    d["Asociada"] = ~d["ticket"].str.strip().str.upper().isin(VACIOS)
    d["Estado de asociación"] = np.where(d["Asociada"], "Con ticket", "Sin ticket")
    d.loc[~d["Asociada"], "ticket"] = None
    hora = pd.to_datetime(d["hora_ticket"], format="%H:%M:%S", errors="coerce").dt.hour
    minuto = pd.to_datetime(d["hora_ticket"], format="%H:%M:%S", errors="coerce").dt.minute
    d["h"] = hora.where(d["Asociada"]).fillna(-1).astype("int8")
    d["s"] = (2 * hora + (minuto >= 30)).where(d["Asociada"]).fillna(-1).astype("int16")
    d["Media hora"] = d["s"].map({**{i: FRANJAS_30[i] for i in range(48)}, -1: SIN_TKT})
    d["Hora"] = d["h"].map({**{i: FRANJAS[i] for i in range(24)}, -1: SIN_TKT})
    ft = pd.to_datetime(d["fecha_ticket"], format="%Y-%m-%d", errors="coerce").where(d["Asociada"])
    d["fecha_ticket"] = ft
    d["Día de semana"] = ft.dt.dayofweek.map(dict(enumerate(DIAS))).fillna(SIN_TKT)
    d["fecha_venta"] = pd.to_datetime(d["fecha_venta"], format="%Y-%m-%d", errors="coerce")
    d["importe"] = pd.to_numeric(d["importe"], errors="coerce").astype("float64")
    d["cliente"] = d["cliente"].replace("", None)

    texto = ["Código de oficina", "Moneda", "Producto", "Grupo de producto", "Canal de venta",
             "Subcanal", "Tipo de producto", "Punto de atención", "Tipo de cliente", "Segmento",
             "Subsegmento"] + [c for c in CAMPOS_CATALOGO.values() if c in d]
    for col in texto:
        d[col] = d[col].fillna("").replace("", SIN_DATO).astype("category")
    for col in ["Estado de asociación", "cliente", "ticket", "month_id"]:
        d[col] = d[col].astype("category")
    d["Hora"] = pd.Categorical(d["Hora"], categories=FRANJAS + [SIN_TKT], ordered=True)
    d["Media hora"] = pd.Categorical(d["Media hora"], categories=FRANJAS_30 + [SIN_TKT], ordered=True)
    d["Día de semana"] = pd.Categorical(d["Día de semana"], categories=DIAS + [SIN_TKT], ordered=True)
    return d.drop(columns=["hora_ticket"])


def _lector(ruta_csv, usar=None):
    """Entrega las ventas por bloques como texto. Acepta el CSV original o el Parquet compacto (scripts/compactar.py)."""
    if str(ruta_csv).endswith(".parquet"):
        import pyarrow.parquet as pq
        for lote in pq.ParquetFile(ruta_csv).iter_batches(batch_size=FILAS_POR_BLOQUE):
            b = lote.to_pandas()
            for col in b.columns:
                if isinstance(b[col].dtype, pd.CategoricalDtype):
                    b[col] = b[col].astype(object)
            m = b.pop("media_hora")
            b["ticket_generation_hms_date"] = np.where(
                m >= 0, [f"{v // 2:02d}:{30 * (v % 2):02d}:00" for v in m.tolist()], "")
            b["customer_id"] = b["customer_id"].astype(str).where(b["customer_id"] >= 0, "")
            b["id_tkt_tmp"] = b["id_tkt_tmp"].astype(str).where(b["id_tkt_tmp"] >= 0, "")
            b["operation_amount"] = b["operation_amount"].map(lambda v: "" if v != v else repr(float(v)))
            yield b.astype(str)
        return
    yield from pd.read_csv(ruta_csv, dtype=str, keep_default_na=False, usecols=usar, chunksize=FILAS_POR_BLOQUE)


def preparar(ruta_csv, ruta_catalogo):
    from pandas.api.types import CategoricalDtype, union_categoricals
    if str(ruta_csv).endswith(".parquet"):
        import pyarrow.parquet as pq
        cabecera = pq.ParquetFile(ruta_csv).schema_arrow.names + ["ticket_generation_hms_date"]
    else:
        cabecera = pd.read_csv(ruta_csv, nrows=0).columns
    faltan = set(OBLIGATORIAS) - set(cabecera)
    if faltan:
        raise ValueError(f"Al archivo de ventas le faltan columnas: {', '.join(sorted(faltan))}")
    usar = [c for c in COLUMNAS if c in cabecera]
    cat = leer_catalogo(ruta_catalogo)
    lector = _lector(ruta_csv, usar)
    partes = [_bloque(b.rename(columns=COLUMNAS), cat) for b in lector]
    d = pd.DataFrame({})
    columnas = {}
    for col in partes[0].columns:
        serie = [p[col] for p in partes]
        if isinstance(serie[0].dtype, CategoricalDtype):
            u = union_categoricals(serie, ignore_order=not serie[0].dtype.ordered)
            if not serie[0].dtype.ordered:
                u = u.reorder_categories(sorted(u.categories))
            columnas[col] = pd.Series(u)
        else:
            columnas[col] = pd.concat(serie, ignore_index=True)
    del partes
    d = pd.DataFrame(columnas)

    def nombre_mes(v):
        v = str(v)
        if len(v) == 6 and v.isdigit() and 1 <= int(v[4:]) <= 12:
            return f"{MESES[int(v[4:]) - 1]} {v[:4]}"
        return v or SIN_DATO
    ids = sorted(d["month_id"].astype(str).unique())
    etiquetas = {v: nombre_mes(v) for v in ids}
    if len({v[:4] for v in ids}) == 1:
        etiquetas = {v: e.rsplit(" ", 1)[0] for v, e in etiquetas.items()}
    d["Mes"] = pd.Categorical(d["month_id"].astype(str).map(etiquetas),
                              categories=[etiquetas[v] for v in ids], ordered=True)
    d["month_id"] = d["month_id"].astype(str)
    return d


def sello(ruta):
    """Identifica la versión del archivo. En producción solo cuenta el tamaño (la fecha cambia al desplegar)."""
    e = Path(ruta).stat()
    return f"{e.st_size}" if os.environ.get("DASH_PRODUCCION") else f"{e.st_mtime_ns}_{e.st_size}"


def cargar_desde_disco(ruta_csv, ruta_catalogo, sello_csv, sello_cat):
    carpeta = Path(__file__).resolve().parent.parent / ".cache"
    cache = carpeta / f"ventas_{VERSION_CACHE}_{sello_csv}_{sello_cat}.pkl"
    if cache.exists():
        try:
            return pd.read_pickle(cache)
        except Exception:
            cache.unlink(missing_ok=True)
    d = preparar(ruta_csv, ruta_catalogo)
    try:
        carpeta.mkdir(exist_ok=True)
        for viejo in carpeta.glob("ventas_*.pkl"):
            viejo.unlink()
        d.to_pickle(cache)
    except OSError:
        pass
    return d


@st.cache_resource(show_spinner="Cargando ventas (la primera vez tarda un poco más)…", max_entries=1)
def cargar(ruta_csv, ruta_catalogo, sello_csv, sello_cat):
    return cargar_desde_disco(ruta_csv, ruta_catalogo, sello_csv, sello_cat)


@st.cache_data(show_spinner=False)
def dias_baja_cobertura(_d, sello):
    """Días de lunes a viernes, con más de 1,000 ventas y cobertura menor a 10%."""
    z = _d.groupby("fecha_venta")["Asociada"].agg(["size", "sum"])
    z = z[(z.index.dayofweek < 5) & (z["size"] > 1000)]
    z["cob"] = 100 * z["sum"] / z["size"]
    return z[z["cob"] < 10]


def resumen(d, claves):
    z = d.groupby(claves, observed=True)["Asociada"].agg(["size", "sum"])
    z.columns = ["Ventas", "Con ticket"]
    z["Sin ticket"] = z["Ventas"] - z["Con ticket"]
    z["Cobertura %"] = 100 * z["Con ticket"] / z["Ventas"].replace(0, np.nan)
    z["Participación %"] = 100 * z["Ventas"] / max(len(d), 1)
    return z


def por_hora(a, columna=None):
    """Ventas asociadas por hora o media hora (índice 0-23 o 0-47), opcionalmente abiertas por una columna."""
    if columna is None:
        return a.groupby(col_hora()).size().reindex(range(24 * paso()), fill_value=0)
    t = a.groupby([col_hora(), columna], observed=True).size().unstack(fill_value=0)
    t.columns = t.columns.astype(str)
    return t.reindex(range(24 * paso()), fill_value=0)


def distribucion(t):
    total = t.sum()
    if isinstance(t, pd.Series):
        return 100 * t / total if total else t * np.nan
    return 100 * t / total.replace(0, np.nan)


def horas_activas(a):
    if a.empty:
        return list(range(8 * paso(), 20 * paso()))
    c = por_hora(a)
    con = c[c > 0].index
    return list(range(int(con.min()), int(con.max()) + 1))


def hora_pico(a):
    if a.empty:
        return None, 0
    c = por_hora(a)
    return int(c.idxmax()), int(c.max())


def tickets_unicos(a):
    return int(a["ticket"].nunique())
