"""Cálculo de tablas dinámicas. Los totales se recalculan desde las filas originales."""
import numpy as np
import pandas as pd

DIMENSIONES = ["Hora", "Media hora", "Día de semana", "Mes", "Zona", "División", "Código de oficina", "Oficina",
               "Tipo de producto", "Grupo de producto", "Producto", "Canal de venta", "Subcanal",
               "Segmento", "Subsegmento", "Tipo de cliente", "Punto de atención", "Categoría",
               "Clasificación", "Ubicación", "Afluencia", "Distrito", "Provincia", "Departamento",
               "Estado de asociación", "Moneda"]
METRICAS = ["Cantidad de ventas", "Ventas con ticket", "Ventas sin ticket", "Cobertura %",
            "Clientes únicos", "Tickets únicos", "Ventas por ticket", "Importe total",
            "Importe promedio"]
ESCENARIO = ["Ventas perdidas", "% de ventas perdidas", "Ventas con ticket (base)", "Ventas que se mantienen"]
ADITIVAS = ["Cantidad de ventas", "Ventas con ticket", "Ventas sin ticket", "Importe total",
            "Ventas perdidas", "Ventas con ticket (base)", "Ventas que se mantienen"]
MOSTRAR = ["Valor", "% del total de columna", "% del total de fila", "% del total general"]
SOLO_TICKET = ["Hora", "Media hora", "Día de semana"]
UNO = "__todo__"


def agregar(x, claves, metrica):
    if not claves:
        x = x.assign(**{UNO: 0})
        claves = [UNO]
    g = x.groupby(claves, observed=True, sort=True)
    if metrica == "Cantidad de ventas" or metrica == "Ventas con ticket (base)":
        return g.size()
    if metrica == "Ventas perdidas":
        return g["Perdida"].sum()
    if metrica == "Ventas que se mantienen":
        s = g["Perdida"].agg(["size", "sum"])
        return s["size"] - s["sum"]
    if metrica == "% de ventas perdidas":
        return g["Perdida"].mean() * 100
    if metrica == "Ventas con ticket":
        return g["Asociada"].sum()
    if metrica == "Ventas sin ticket":
        s = g["Asociada"].agg(["size", "sum"])
        return s["size"] - s["sum"]
    if metrica == "Cobertura %":
        return g["Asociada"].mean() * 100
    if metrica == "Clientes únicos":
        return g["cliente"].nunique()
    if metrica == "Tickets únicos":
        return g["ticket"].nunique()
    if metrica == "Ventas por ticket":
        s = g.agg(v=("Asociada", "sum"), t=("ticket", "nunique"))
        return s["v"] / s["t"].replace(0, np.nan)
    if metrica == "Importe total":
        return g["importe"].sum(min_count=1)
    return g["importe"].mean()


def formato(metrica, mostrar):
    if mostrar != "Valor" or metrica in ("Cobertura %", "% de ventas perdidas"):
        return "pct"
    if metrica in ("Ventas por ticket",):
        return "n2"
    if metrica.startswith("Importe"):
        return "n2"
    return "n"


def construir(d, filas, columnas, metrica, mostrar="Valor", moneda=None, max_filas=3000, max_cols=60):
    """Devuelve (tabla, fila_total, columnas_valor, columna_total, aviso)."""
    avisos = []
    x = d
    if metrica.startswith("Importe"):
        x = x[x["Moneda"] == moneda]
        avisos.append(f"Importes solo en {moneda}.")
    if set(SOLO_TICKET) & set(filas + columnas):
        x = x[x["Asociada"]]
        avisos.append("Con Hora o Día de semana solo se consideran ventas con ticket.")
        if metrica in ("Cobertura %", "Ventas sin ticket"):
            return None, None, None, None, "La cobertura y las ventas sin ticket no se pueden abrir por hora ni por día: esos datos solo existen cuando hay ticket."
    if x.empty:
        return None, None, None, None, "No hay datos para esta combinación y los filtros actuales."
    if metrica not in ADITIVAS:
        mostrar = "Valor"
    claves = filas + columnas
    n_f = x.groupby(filas, observed=True).ngroups
    if n_f > max_filas:
        return None, None, None, None, f"La tabla tendría {n_f:,} filas. Filtra más o quita una dimensión."
    if columnas and x.groupby(columnas, observed=True).ngroups > max_cols:
        return None, None, None, None, f"Hay más de {max_cols} columnas. Mueve esa dimensión a filas o filtra."

    cuerpo = agregar(x, claves, metrica)
    tot_f = agregar(x, filas, metrica)
    gran = agregar(x, [], metrica).iloc[0]
    if columnas:
        t = cuerpo.unstack(columnas)
        tot_c = agregar(x, columnas, metrica)
        tot_c = tot_c.reindex(t.columns)
        t = t.reindex(tot_f.index)
        if metrica in ADITIVAS or metrica in ("Clientes únicos", "Tickets únicos"):
            t = t.fillna(0)
        nombres = [" · ".join(map(str, c)) if isinstance(c, tuple) else str(c) for c in t.columns]
        t.columns = nombres
        tot_c.index = nombres
        t["Total"] = tot_f.reindex(t.index).to_numpy()
        tot_c["Total"] = gran
        valores = nombres
    else:
        t = tot_f.to_frame(metrica)
        tot_c = pd.Series({metrica: gran})
        valores = [metrica]
    t = t.astype(float)
    tot_c = tot_c.astype(float)

    if mostrar == "% del total de columna":
        t = 100 * t / tot_c.replace(0, np.nan)
        tot_c = 100 * tot_c / tot_c.replace(0, np.nan)
    elif mostrar == "% del total de fila":
        base = (t["Total"] if columnas else t[metrica]).replace(0, np.nan)
        base_tot = tot_c["Total"] if columnas else tot_c[metrica]
        t = 100 * t.div(base, axis=0)
        tot_c = 100 * tot_c / (base_tot or np.nan)
    elif mostrar == "% del total general":
        t = 100 * t / (gran or np.nan)
        tot_c = 100 * tot_c / (gran or np.nan)

    nombres_f = list(filas)
    indice = t.index.to_frame(index=False)
    indice.columns = nombres_f
    indice = indice.astype(str)
    repetidos = [c for c in t.columns if c in nombres_f]
    t = t.rename(columns={c: f"{c} (valor)" for c in repetidos})
    tot_c = tot_c.rename({c: f"{c} (valor)" for c in repetidos})
    valores = [f"{c} (valor)" if c in repetidos else c for c in valores]
    salida = pd.concat([indice, t.reset_index(drop=True)], axis=1)
    total = {nombres_f[0]: "TOTAL", **tot_c.to_dict()}
    return salida, total, valores, ("Total" if columnas else None), " ".join(avisos)
