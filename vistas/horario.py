import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nucleo import datos as D
from nucleo import ui


def _matriz(a, columna, horas):
    t = D.por_hora(a, columna)
    return t.loc[horas]


def _barras_dia(a, activas, modo):
    """Barras apiladas por franja: lunes a viernes frente a sábado (y domingo, si hubiera)."""
    grupo = np.where(a["Día de semana"].astype(str).isin(["Sábado", "Domingo"]), a["Día de semana"].astype(str), "Lunes a viernes")
    g = a.groupby([a[D.col_hora()].to_numpy(), grupo]).size().unstack(fill_value=0)
    g = g.reindex(activas, fill_value=0)
    orden = [c for c in ["Lunes a viernes", "Sábado", "Domingo"] if c in g.columns and g[c].sum() > 0]
    if not orden:
        return
    por = modo != "Cantidad"
    z = g[orden] * (100 / len(a) if por else 1)
    x = [D.franja(i) for i in z.index]
    colores = {"Lunes a viernes": ui.AZUL, "Sábado": "#1A9E9F", "Domingo": "#F7893B"}
    fig = go.Figure()
    for c in orden:
        fig.add_bar(x=x, y=z[c], name=c, marker_color=colores[c],
                    hovertemplate="%{x} · " + c + ": %{y:" + (".1f" if por else ",.0f") + "}" + ("%" if por else "") + "<extra></extra>")
    tot = z.sum(axis=1)
    fig.add_scatter(x=x, y=tot, mode="text", text=[f"{v:.1f}%" if por else f"{v:,.0f}" for v in tot],
                    textposition="top center", showlegend=False, hoverinfo="skip", textfont=dict(size=12, color=ui.AZUL_OSCURO))
    fig.update_layout(barmode="stack", legend=dict(traceorder="normal"))
    fig.update_yaxes(title_text="% de las ventas con ticket" if por else "Ventas con ticket", rangemode="tozero",
                     range=[0, float(tot.max()) * 1.15 if len(tot) else 1], gridcolor="#E3EBF3")
    fig.update_xaxes(type="category", tickangle=-45 if len(x) > 12 else 0)
    ui.figura(fig, "h_barras_dia", max(380, 37 * len(activas) + 90), "Dónde se concentran las ventas")


def mostrar(d, a, ctx):
    if a.empty:
        st.info("No hay ventas con ticket en la selección. Quita algún filtro para ver el análisis horario.")
        return
    activas = D.horas_activas(a)
    h, v = D.hora_pico(a)
    productos = D.por_hora(a, "Tipo de producto")
    items = [("Ventas con ticket", ui.num(len(a)), f"{ui.pct(100 * len(a) / len(d))} de cobertura"),
             ("Franja pico general", D.franja(h), f"{ui.pct(100 * v / len(a))} de las ventas asociadas")]
    for p in productos.columns[:3]:
        s = productos[p]
        items.append((f"Pico {p}", D.franja(s.idxmax()), f"{ui.pct(100 * s.max() / s.sum())} de {p.lower()}"))
    ui.tarjetas(items)

    t1, t2, t3, t4 = st.tabs(["Hora × producto", "Día de semana × franja", "Promedio por día y oficina",
                              "Detalle comercial"])
    with t1:
        c1, c2 = st.columns([2, 1])
        modo = c1.radio("Ver como", ["Cantidad", "Distribución %"], horizontal=True, key="h_modo")
        completas = c2.toggle("Mostrar las 24 horas en la tabla", key="h_24")
        horas = list(range(24 * D.paso())) if completas else activas
        base = productos if modo == "Cantidad" else D.distribucion(productos)
        izq, der = st.columns([1, 1.25])
        with izq:
            _barras_dia(a, activas, modo)
        with der:
            cols = list(productos.columns)
            t = base.loc[horas].copy()
            t.insert(0, "Hora", [D.franja(i) for i in horas])
            total = {"Hora": "TOTAL", **{c: base[c].sum(min_count=1) for c in cols}}
            extra = {}
            if modo == "Cantidad":
                t["Total"] = productos.loc[horas].sum(axis=1)
                total["Total"] = len(a)
                extra = {"columna_total": "Total"}
            ui.tabla(t, "mapa_horario", {c: ("n" if modo == "Cantidad" else "pct") for c in cols},
                     calor=cols, modo_calor="matriz", total=total, alto=max(380, 37 * len(horas) + 90), **extra)
        c1, c2 = st.columns(2)
        dist = D.distribucion(productos).loc[activas]
        dist.index = [D.franja(i) for i in dist.index]
        with c1:
            ui.lineas(dist, "h_curvas", "Curva horaria por producto (% de cada producto)", "%")
        with c2:
            ui.lineas(dist.cumsum(), "h_acum", "Distribución acumulada por hora", "%")
        vol = productos.loc[activas]
        vol.index = dist.index
        ui.lineas(vol, "h_vol", "Evolución horaria en cantidad de ventas", "", 300)

    with t2:
        st.caption("Usa la fecha y la hora del ticket. Cada ticket se ubica en su franja: 14:45 cuenta en 14–15 h" + (" (14:30–15:00 h en media hora)." if D.paso() == 2 else "."))
        modo = st.radio("Ver como", ["Cantidad", "% del total", "Promedio por fecha"], horizontal=True, key="dw_modo")
        t = a.groupby([D.col_hora(), "Día de semana"], observed=True).size().unstack(fill_value=0)
        t.columns = t.columns.astype(str)
        dias = [x for x in D.DIAS if x in t.columns]
        t = t.reindex(index=activas, columns=dias, fill_value=0)
        fmt = ",.0f"
        if modo == "% del total":
            t, fmt = 100 * t / len(a), ".1f"
        elif modo == "Promedio por fecha":
            fechas = a.groupby("Día de semana", observed=True)["fecha_ticket"].nunique()
            fechas.index = fechas.index.astype(str)
            t, fmt = t / fechas.reindex(dias), ",.1f"
        t.index = [D.franja(i) for i in t.index]
        ui.calor(t, "dw_calor", "Día de semana × franja horaria", fmt, unidad=modo)
        out = t.reset_index().rename(columns={"index": "Franja"})
        with st.expander("Ver como tabla y descargar"):
            ui.tabla(out, "dia_franja", {c: ("pct" if modo == "% del total" else "n1" if modo.startswith("Prom") else "n") for c in dias})

    with t3:
        st.caption("Ventas con ticket divididas entre los días-oficina con al menos una venta asociada en la selección. "
                   "Permite comparar meses y zonas con distinta cantidad de días u oficinas.")
        dim = st.selectbox("Comparar por", ["Zona", "Mes", "Tipo de producto", "División"], key="prom_dim")
        base_dim = dim if dim != "Tipo de producto" else None
        num_ = D.por_hora(a, dim).loc[activas].astype(float)
        pares = a[["Código de oficina", "fecha_ticket"] + ([base_dim] if base_dim else [])].drop_duplicates()
        if base_dim:
            den = pares.groupby(base_dim, observed=True).size()
            den.index = den.index.astype(str)
            m = num_ / den.reindex(num_.columns)
        else:
            m = num_ / len(pares)
        if dim == "Mes":
            m = m[[c for c in d["Mes"].cat.categories if c in m.columns]]
        m = m.drop(columns=[D.SIN_CAT], errors="ignore")
        m.index = [D.franja(i) for i in m.index]
        if m.shape[1] <= 5:
            ui.lineas(m, "prom_lin", "Ventas promedio por oficina y día")
        ui.calor(m, "prom_calor", None if m.shape[1] <= 5 else "Ventas promedio por oficina y día", ",.2f", unidad="Promedio")
        with st.expander("Ver como tabla y descargar"):
            ui.tabla(m.reset_index().rename(columns={"index": "Franja"}), "promedio_dia_oficina",
                     {c: "n2" for c in m.columns})

    with t4:
        c1, c2 = st.columns(2)
        dim = c1.selectbox("Abrir las franjas por", ["Grupo de producto", "Punto de atención", "Canal de venta",
                                                     "Segmento", "Tipo de cliente", "Subcanal"], key="det_dim")
        modo = c2.radio("Ver como", ["% de cada columna", "Cantidad"], horizontal=True, key="det_modo")
        t = D.por_hora(a, dim)
        top = t.sum().sort_values(ascending=False).head(8).index.tolist()
        t = t[top]
        es_pct = modo.startswith("%")
        m = (D.distribucion(t) if es_pct else t).loc[activas]
        m.index = [D.franja(i) for i in m.index]
        ui.calor(m, "det_calor", f"Franja horaria × {dim.lower()} (hasta 8 principales)", ".1f" if es_pct else ",.0f", unidad=modo)
        resumen = D.resumen(d, dim).sort_values("Ventas", ascending=False).reset_index()
        resumen[dim] = resumen[dim].astype(str)
        picos = D.por_hora(a, dim)
        resumen["Franja pico"] = [D.franja(picos[x].idxmax()) if x in picos and picos[x].sum() else "—" for x in resumen[dim]]
        ui.tabla(resumen, "detalle_comercial", {"Cobertura %": "pct", "Participación %": "pct"}, calor=["Cobertura %"])
