import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nucleo import datos as D
from nucleo import ui


def conclusiones(d, a):
    out = []
    n = len(d)
    out.append(f"{ui.pct(100 * len(a) / n)} de las ventas tiene ticket asociado: {ui.num(len(a))} de {ui.num(n)}. "
               "El análisis horario describe solo esa parte.")
    if not a.empty:
        c = D.por_hora(a)
        h, v = D.hora_pico(a)
        out.append(f"La franja con más ventas asociadas es {D.franja(h)}, con {ui.pct(100 * v / len(a))} del total.")
        p = D.paso()
        bloques = {"la mañana (antes de las 12 h)": c.loc[:12 * p - 1].sum(),
                   "el mediodía (12 a 15 h)": c.loc[12 * p:15 * p - 1].sum(),
                   "la tarde (desde las 15 h)": c.loc[15 * p:].sum()}
        k = max(bloques, key=bloques.get)
        out.append(f"El bloque más fuerte es {k}: {ui.pct(100 * bloques[k] / len(a))} de las ventas asociadas.")
    z = D.resumen(d, "Zona")
    if {"LIMA", "PROVINCIA"} <= set(z.index):
        dif = z.loc["LIMA", "Cobertura %"] - z.loc["PROVINCIA", "Cobertura %"]
        out.append(f"Cobertura: Lima {ui.pct(z.loc['LIMA', 'Cobertura %'])} y Provincia "
                   f"{ui.pct(z.loc['PROVINCIA', 'Cobertura %'])} ({dif:+.1f} p.p.).")
    m = D.resumen(d, "Mes")
    if len(m) > 1:
        peor = m["Cobertura %"].idxmin()
        out.append(f"{peor} es el mes con menor cobertura ({ui.pct(m.loc[peor, 'Cobertura %'])}), "
                   f"con {ui.num(m.loc[peor, 'Ventas'])} ventas.")
    g = int(d["generico"].sum())
    if g:
        out.append(f"El código genérico 706 concentra {ui.num(g)} ventas ({ui.pct(100 * g / n)}), ninguna con oficina en catálogo.")
    return out


def mostrar(d, a, ctx):
    n, k = len(d), len(a)
    tk = D.tickets_unicos(a)
    h, v = D.hora_pico(a)
    ui.tarjetas([
        ("Ventas totales", ui.num(n), f"{ui.num(d['Oficina'].nunique())} oficinas o códigos"),
        ("Con ticket", ui.num(k), f"Sin ticket: {ui.num(n - k)}"),
        ("Cobertura", ui.pct(100 * k / n), "Con ticket / ventas totales"),
        ("Tickets con venta", ui.num(tk), f"{ui.num(k / tk, 2) if tk else '—'} ventas por ticket"),
        ("Franja pico", D.franja(h) if h is not None else "—", f"{ui.num(v)} ventas asociadas"),
    ])
    ui.seccion("Lo más relevante de la selección")
    ui.hallazgos(conclusiones(d, a))
    bajos = ctx["bajos"]
    if not bajos.empty:
        st.caption(f"⚠ Hay {len(bajos)} días hábiles con cobertura menor a 10% en la base completa. "
                   "Se mantienen en el análisis; el detalle está en «Red y calidad».")

    ui.seccion("Funnel y evolución mensual")
    m = D.resumen(d, "Mes")
    meses = [str(x) for x in m.index]
    c1, c2, c3 = st.columns([1, 1.15, 1.15])
    with c1:
        fig = go.Figure(go.Funnel(
            y=["Ventas totales", "Con ticket"], x=[n, k], marker=dict(color=[ui.AZUL_OSCURO, ui.AZUL_MEDIO]),
            text=[f"{n:,}<br>100%", f"{k:,}<br>{100 * k / n:.1f}%"], textinfo="text",
            hoverinfo="y+text", connector=dict(fillcolor=ui.AZUL_CLARO)))
        ui.figura(fig, "funnel", 330, "Funnel de asociación", leyenda=False)
        st.caption(f"Ventas sin ticket: {ui.num(n - k)} ({ui.pct(100 * (n - k) / n)})")
    with c2:
        fig = go.Figure()
        for col, color in [("Con ticket", ui.AZUL), ("Sin ticket", ui.GRIS)]:
            fig.add_bar(x=meses, y=m[col], name=col, marker_color=color,
                        hovertemplate="%{x}<br>%{y:,}<extra>" + col + "</extra>")
        fig.update_layout(barmode="stack")
        fig.update_xaxes(type="category")
        ui.figura(fig, "mes_asoc", 330, "Ventas por mes y asociación")
    with c3:
        fig = go.Figure(go.Bar(x=meses, y=m["Cobertura %"], marker_color=ui.AZUL_MEDIO,
                               text=[ui.pct(x) for x in m["Cobertura %"]], textposition="outside",
                               cliponaxis=False, hoverinfo="x+text"))
        fig.update_xaxes(type="category")
        fig.update_yaxes(rangemode="tozero", ticksuffix="%", range=[0, max(m["Cobertura %"].max() * 1.25, 5)])
        ui.figura(fig, "mes_cob", 330, "Cobertura mensual", leyenda=False)

    ui.seccion("Cobertura por producto y canal")
    t = D.resumen(d, ["Tipo de producto", "Canal de venta"]).reset_index().sort_values("Ventas", ascending=False)
    t = t.rename(columns={"Tipo de producto": "Producto", "Canal de venta": "Canal"})
    for c in ["Producto", "Canal"]:
        t[c] = t[c].astype(str)
    ui.tabla(t, "cob_prod_canal",
             {"Cobertura %": "pct", "Participación %": "pct"}, calor=["Cobertura %"],
             total={"Producto": "TOTAL", "Ventas": n, "Con ticket": k, "Sin ticket": n - k,
                    "Cobertura %": 100 * k / n, "Participación %": 100.0})

    ui.seccion("Composición comercial")
    c1, c2, c3 = st.columns(3)
    for col, dim, titulo in [(c1, "Tipo de producto", "Por tipo de producto"),
                             (c2, "Canal de venta", "Por canal de venta"),
                             (c3, "Grupo de producto", "Principales grupos de producto")]:
        z = D.resumen(d, dim).sort_values("Ventas", ascending=False).head(8)
        with col:
            ui.barras_h(z.index, z["Ventas"], "comp_" + dim, titulo,
                        texto=[f"{x:,.0f} · {p:.1f}%" for x, p in zip(z["Ventas"], z["Participación %"])],
                        alto=330)
