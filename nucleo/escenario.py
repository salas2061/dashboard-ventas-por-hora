"""Simulación de cambios de horario con la hora del ticket.

Una venta con ticket se considera 'afectada' si su hora cae fuera del horario propuesto.
Horario actual: lunes a viernes de 9 a 18 h; sábado de 9 a 13 h."""
import numpy as np
import pandas as pd

ACTUAL = dict(lv_open=9, lv_close=18, sab_open=9, sab_close=13, sab_cerrado=False)


def hay_cambio(p):
    return (p["lv_open"] > 9 or p["lv_close"] < 18 or p["sab_cerrado"]
            or p["sab_open"] > 9 or p["sab_close"] < 13)


def horas_afectadas(a, p):
    """Marca las ventas con ticket que caen fuera del horario propuesto.
    Si el cierre se adelanta, los tickets posteriores al nuevo cierre (incluidos los posteriores
    a las 18 h) también se consideran afectados. Sin cambio en un extremo, no se marca nada ahí."""
    h = a["s"].to_numpy()  # media hora (0-47); los parámetros se dan en horas, p. ej. 16.5 = 16:30
    dow = a["fecha_ticket"].dt.dayofweek.to_numpy()
    lv, sab = dow < 5, dow == 5
    m = np.zeros(len(a), bool)
    if p["lv_open"] > 9:
        m |= lv & (h < 2 * p["lv_open"])
    if p["lv_close"] < 18:
        m |= lv & (h >= 2 * p["lv_close"])
    if p["sab_cerrado"]:
        m |= sab
    else:
        if p["sab_open"] > 9:
            m |= sab & (h < 2 * p["sab_open"])
        if p["sab_close"] < 13:
            m |= sab & (h >= 2 * p["sab_close"])
    return m


def ranking(d, a, afectada, por_pct, minimo, alcance, n, manual):
    """Oficinas ordenadas de menor a mayor venta en las horas afectadas.
    alcance: 'todas' | 'top' | 'manual'. Devuelve (tabla, máscara de ventas con cambio)."""
    cod = a["Código de oficina"].astype(str).to_numpy()
    t = pd.DataFrame({"cod": cod, "af": afectada}).groupby("cod").agg(tickets=("af", "size"), afect=("af", "sum"))
    meta = (pd.DataFrame({"cod": cod, "Oficina": a["Oficina"].astype(str).to_numpy(),
                          "División": a["División"].astype(str).to_numpy(),
                          "Zona": a["Zona"].astype(str).to_numpy()}).drop_duplicates("cod").set_index("cod"))
    t = t.join(meta)
    vt = d.groupby("Código de oficina", observed=True).size()
    vt.index = vt.index.astype(str)
    t["ventas"] = vt.reindex(t.index).fillna(0)
    t["pct"] = 100 * t["afect"] / t["tickets"].replace(0, np.nan)
    t["elig"] = t["tickets"] >= minimo
    llave = "pct" if por_pct else "afect"
    if alcance == "top":
        t = t[t["elig"]]
    t = t.assign(_k=t[llave].fillna(0)).sort_values(["_k", "tickets"]).drop(columns="_k")
    t["aplica"] = False
    if alcance == "todas":
        t["aplica"] = True
    elif alcance == "top":
        t.iloc[:int(n), t.columns.get_loc("aplica")] = True
    else:
        t["aplica"] = t.index.isin(list(manual))
    t["perdida"] = np.where(t["aplica"], t["afect"], 0)
    t["ref"] = np.where(t["aplica"], t["ventas"] * t["pct"].fillna(0) / 100, 0)
    mascara = afectada & np.isin(cod, t.index[t["aplica"]])
    return t, mascara
