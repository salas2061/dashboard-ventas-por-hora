import numpy as np
import pandas as pd
import streamlit as st

from nucleo import datos as D
from nucleo import ui

PERFILES = ["Más de mañana", "Más de mediodía", "Más de tarde", "Equilibrada"]


def perfiles(cat_a, minimo, umbral):
    t = D.por_hora(cat_a, "Código de oficina").T
    p = D.paso()
    b = pd.DataFrame({"Mañana %": t.loc[:, :12 * p - 1].sum(axis=1), "Mediodía %": t.loc[:, 12 * p:15 * p - 1].sum(axis=1),
                      "Tarde %": t.loc[:, 15 * p:].sum(axis=1)})
    total = b.sum(axis=1)
    red = 100 * b.sum() / total.sum()
    b = 100 * b.div(total, axis=0)
    mayor = b.idxmax(axis=1).map(dict(zip(b.columns, PERFILES[:3])))
    amplitud = b.max(axis=1) - b.min(axis=1)
    b["Perfil"] = np.where(amplitud >= umbral, mayor, PERFILES[3])
    b["Con ticket"] = total
    return b[b["Con ticket"] >= minimo], red


def mostrar(d, a, ctx):
    cat = d[d["Zona"] != D.SIN_CAT]
    if cat.empty:
        st.info("La selección no tiene oficinas del catálogo.")
        return
    t1, t2 = st.tabs(["Ficha de oficina", "Grupos por perfil horario"])
    full = ctx["completo"]
    with t1:
        lista = cat[["Oficina", "Código de oficina"]].astype(str).drop_duplicates().sort_values("Oficina")
        nombres = {c: f"{o} · {c}" for o, c in lista.itertuples(index=False)}
        if st.session_state.get("ficha") not in nombres:
            st.session_state["ficha"] = cat["Código de oficina"].astype(str).value_counts().index[0]
        cod = st.selectbox("Oficina (escribe para buscar)", list(nombres), format_func=nombres.get, key="ficha")
        o = cat[cat["Código de oficina"] == cod]
        info = o.iloc[0]
        st.caption(" · ".join(f"{c}: {info[c]}" for c in ["Zona", "División", "Categoría", "Clasificación", "Ubicación", "Afluencia", "Distrito", "Departamento"] if c in o))
        # Referencias: respetan mes, producto y canal, pero no los filtros de territorio
        ref = full[full["Zona"] != D.SIN_CAT]
        for c in ["Mes", "Tipo de producto", "Canal de venta", "Grupo de producto", "Segmento"]:
            if st.session_state.get("f_" + c):
                ref = ref[ref[c].isin(st.session_state["f_" + c])]
        grupos = {"Oficina": o, f"División {info['División']}": ref[ref["División"] == info["División"]],
                  f"Zona {info['Zona']}": ref[ref["Zona"] == info["Zona"]], "Red": ref}
        oa = o[o["Asociada"]]
        h, v = D.hora_pico(oa)
        cob_red = 100 * ref["Asociada"].mean() if len(ref) else np.nan
        ui.tarjetas([("Ventas", ui.num(len(o)), "En la selección"),
                     ("Con ticket", ui.num(len(oa)), f"{ui.num(D.tickets_unicos(oa))} tickets"),
                     ("Cobertura", ui.pct(100 * len(oa) / len(o)), f"Red: {ui.pct(cob_red)}"),
                     ("Franja pico", D.franja(h) if h is not None else "—", f"{ui.num(v)} ventas")])
        filas = []
        for nombre, g in grupos.items():
            if not len(g):
                continue
            ga = g[g["Asociada"]]
            n_of = g["Código de oficina"].nunique()
            ph, _ = D.hora_pico(ga)
            filas.append({"Comparación": nombre, "Oficinas": n_of, "Ventas por oficina": len(g) / n_of,
                          "Cobertura %": 100 * len(ga) / len(g),
                          "% Activo": 100 * (g["Tipo de producto"] == "ACTIVO").mean(),
                          "Franja pico": D.franja(ph) if ph is not None else "—"})
        ui.tabla(pd.DataFrame(filas), "ficha_comparacion", {"Cobertura %": "pct", "% Activo": "pct"})
        if oa.empty:
            st.info("Esta oficina no tiene ventas con ticket en la selección.")
        else:
            activas = D.horas_activas(cat[cat["Asociada"]])
            curvas = pd.DataFrame({n: D.distribucion(D.por_hora(g[g["Asociada"]])) for n, g in grupos.items() if len(g)})
            curvas = curvas.loc[activas].set_axis([D.franja(i) for i in activas])
            ui.lineas(curvas, "ficha_curva", "Perfil horario comparado (% de ventas asociadas)", "%", 380,
                      dict(zip(curvas.columns, [ui.AZUL, "#F7893B", "#1A9E9F", "#8A99AD"])))
        g = D.resumen(o, ["Tipo de producto", "Grupo de producto"]).reset_index().sort_values("Ventas", ascending=False)
        for c in ["Tipo de producto", "Grupo de producto"]:
            g[c] = g[c].astype(str)
        ui.tabla(g, "ficha_productos", {"Cobertura %": "pct", "Participación %": "pct"}, calor=["Participación %"])
    with t2:
        ca = cat[cat["Asociada"]]
        if ca.empty:
            st.info("No hay ventas con ticket para agrupar.")
            return
        c1, c2 = st.columns(2)
        minimo = c1.slider("Mínimo de ventas con ticket por oficina", 20, 500, 100, 10, key="p_min")
        umbral = c2.slider("Diferencia entre tramos para dejar de ser equilibrada (p.p.)", 1.0, 10.0, 3.0, 0.5, key="p_umbral",
                           help="Si la diferencia entre su tramo con más ventas y el que menos tiene es menor a este valor, la oficina es «Equilibrada»; si no, se etiqueta por su tramo más fuerte.")
        b, red = perfiles(ca, minimo, umbral)
        if b.empty:
            st.info("Ninguna oficina alcanza el mínimo. Reduce el umbral de ventas.")
            return
        st.caption(f"Mañana: antes de las 12 h. Mediodía: 12 a 15 h. Tarde: desde las 15 h. "
                   f"Equilibrada: la diferencia entre su mejor y su peor tramo es menor a {umbral:g} p.p. Red en la selección: {ui.pct(red.iloc[0])} · {ui.pct(red.iloc[1])} · {ui.pct(red.iloc[2])}.")
        cuenta = b["Perfil"].value_counts()
        ui.tarjetas([(p, ui.num(cuenta.get(p, 0)), "oficinas") for p in PERFILES])
        nombres = cat[["Código de oficina", "Oficina", "División", "Zona"]].astype(str).drop_duplicates("Código de oficina").set_index("Código de oficina")
        b.index = b.index.astype(str)
        t = nombres.join(b, how="inner").reset_index()
        elegido = st.selectbox("Mostrar perfil", ["Todos"] + PERFILES, key="p_ver")
        if elegido != "Todos":
            t = t[t["Perfil"] == elegido]
        if t.empty:
            st.info("No hay oficinas en ese perfil.")
            return
        t = t.sort_values(["Perfil", "Con ticket"], ascending=[True, False])
        ui.tabla(t[["Código de oficina", "Oficina", "División", "Perfil", "Con ticket", "Mañana %", "Mediodía %", "Tarde %"]],
                 "perfiles_oficina", {"Mañana %": "pct", "Mediodía %": "pct", "Tarde %": "pct"},
                 calor=["Mañana %", "Mediodía %", "Tarde %"])
