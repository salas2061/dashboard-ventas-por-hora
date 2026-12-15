import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nucleo import datos as D
from nucleo import ui

Z = ["LIMA", "PROVINCIA"]


def mostrar(d, a, ctx):
    g = d[d["Zona"].isin(Z)]
    if g.empty:
        st.info("La selección no tiene ventas de Lima ni de Provincia.")
        return
    ag = g[g["Asociada"]]
    r = D.resumen(g, "Zona")
    r.index = r.index.astype(str)
    presentes = [z for z in Z if z in r.index]
    oficinas = g.groupby("Zona", observed=True)["Código de oficina"].nunique()
    oficinas.index = oficinas.index.astype(str)
    items = []
    for z in presentes:
        h, _ = D.hora_pico(ag[ag["Zona"] == z])
        items.append((f"{z} · ventas", ui.num(r.loc[z, "Ventas"]),
                      f"Cobertura {ui.pct(r.loc[z, 'Cobertura %'])} · pico {D.franja(h) if h is not None else '—'}"))
        items.append((f"{z} · ventas por oficina", ui.num(r.loc[z, "Ventas"] / oficinas[z]),
                      f"{ui.num(oficinas[z])} oficinas con ventas"))
    if len(presentes) == 2:
        items.append(("Diferencia de cobertura", f"{r.loc['LIMA', 'Cobertura %'] - r.loc['PROVINCIA', 'Cobertura %']:+.1f} p.p.", "Lima menos Provincia"))
    ui.tarjetas(items)
    fuera = len(d) - len(g)
    if fuera:
        st.caption(f"No se muestran aquí {ui.num(fuera)} ventas sin catálogo: no son una zona geográfica. Sí cuentan en los totales generales.")
    if len(presentes) < 2:
        st.info("Selecciona ambas zonas (o ninguna) en el filtro Zona para ver la comparación completa.")

    t = r.loc[presentes].drop(columns="Participación %").reset_index().rename(columns={"index": "Zona"})
    t["Oficinas con ventas"] = [oficinas[z] for z in presentes]
    t["Ventas por oficina"] = t["Ventas"] / t["Oficinas con ventas"]
    horas = [D.hora_pico(ag[ag["Zona"] == z])[0] for z in presentes]
    t["Franja pico"] = [D.franja(h) if h is not None else "—" for h in horas]
    ui.tabla(t, "comparativa_zona", {"Cobertura %": "pct", "Ventas por oficina": "n"})

    c1, c2, c3 = st.columns(3)
    colores = [ui.COLOR_ZONA[z] for z in presentes]
    for col, campo, titulo, f, clave in [(c1, "Ventas", "Volumen comercial", ui.num, "z_vol"),
                                         (c2, "Cobertura %", "Cobertura de asociación", ui.pct, "z_cob")]:
        with col:
            fig = go.Figure(go.Bar(x=presentes, y=r.loc[presentes, campo], marker_color=colores,
                                   text=[f(x) for x in r.loc[presentes, campo]], textposition="auto", hoverinfo="x+text"))
            fig.update_yaxes(rangemode="tozero")
            ui.figura(fig, clave, 320, titulo, leyenda=False)
    with c3:
        m = g.groupby(["Mes", "Zona"], observed=True)["Asociada"].mean().unstack() * 100
        m.columns = m.columns.astype(str)
        ui.lineas(m, "z_mes", "Cobertura mensual por zona", "%", 320, ui.COLOR_ZONA)

    if ag.empty:
        st.info("No hay ventas con ticket para comparar horarios.")
        return
    activas = D.horas_activas(ag)
    h = D.por_hora(ag, "Zona").reindex(columns=presentes, fill_value=0)
    s = D.distribucion(h)
    idx = [D.franja(i) for i in activas]
    ui.seccion("Perfil horario")
    c1, c2 = st.columns([1.5, 1])
    with c1:
        ui.lineas(s.loc[activas].set_axis(idx), "z_perfil", "Participación de cada franja dentro de su zona", "%", 390, ui.COLOR_ZONA)
    with c2:
        if len(presentes) == 2:
            dif = (s["LIMA"] - s["PROVINCIA"]).loc[activas].set_axis(idx)
            prods = D.por_hora(ag, "Tipo de producto").columns
            cols = {"Total": dif}
            for p in prods:
                sp = D.distribucion(D.por_hora(ag[ag["Tipo de producto"] == p], "Zona").reindex(columns=Z, fill_value=0))
                cols[p] = (sp["LIMA"] - sp["PROVINCIA"]).loc[activas].set_axis(idx)
            ui.calor(pd.DataFrame(cols), "z_dif", "Lima menos Provincia (p.p.)", "+.1f", 390, divergente=True, unidad="p.p.")
    if len(presentes) == 2:
        st.caption("En la diferencia, azul indica más peso en Lima y verde azulado más peso en Provincia. Es una comparación descriptiva.")

    ui.seccion("Mapas de calor comparativos · hora × producto")
    modo = st.radio("Ver como", ["Distribución %", "Cantidad"], horizontal=True, key="z_modo")
    prods = list(D.por_hora(ag, "Tipo de producto").columns)
    mats = {}
    for z in presentes:
        m = D.por_hora(ag[ag["Zona"] == z], "Tipo de producto").reindex(columns=prods, fill_value=0)
        if modo != "Cantidad":
            m = D.distribucion(m)
        mats[z] = m.loc[activas].set_axis(idx)
    tope = np.nanmax([np.nanmax(m.to_numpy(float)) if np.isfinite(m.to_numpy(float)).any() else 0 for m in mats.values()])
    for col, z in zip(st.columns(len(mats)), mats):
        with col:
            ui.calor(mats[z], "z_mat_" + z, z, ".1f" if modo != "Cantidad" else ",.0f", zmax=float(tope) or 1, unidad=modo)

    ui.seccion("Detalle por zona, producto y canal")
    t = D.resumen(g, ["Zona", "Tipo de producto", "Canal de venta"]).reset_index().drop(columns="Participación %")
    for c in ["Zona", "Tipo de producto", "Canal de venta"]:
        t[c] = t[c].astype(str)
    ui.tabla(t, "zona_producto_canal", {"Cobertura %": "pct"}, calor=["Cobertura %"])
    hh = pd.DataFrame({"Franja": idx})
    for z in presentes:
        hh[f"{z} ventas"] = h.loc[activas, z].to_numpy()
        hh[f"{z} %"] = s.loc[activas, z].to_numpy()
    if len(presentes) == 2:
        hh["Diferencia"] = hh["LIMA %"] - hh["PROVINCIA %"]
    ui.tabla(hh, "zona_horas", {**{f"{z} %": "pct" for z in presentes}, "Diferencia": "pp"})
