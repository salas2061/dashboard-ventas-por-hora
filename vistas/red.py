import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nucleo import datos as D
from nucleo import ui


def _tabla_red(d, claves, clave, buscar=False):
    t = D.resumen(d, claves).reset_index()
    for c in claves:
        t[c] = t[c].astype(str)
    c1, c2, c3 = st.columns([2, 1.3, 1])
    texto = c1.text_input("Buscar", key="b_" + clave, placeholder="Nombre o código…") if buscar else ""
    orden = c2.selectbox("Ordenar por", ["Ventas", "Cobertura %", "Con ticket", "Sin ticket"], key="o_" + clave)
    asc = c3.toggle("Ascendente", key="s_" + clave)
    if texto:
        m = np.zeros(len(t), bool)
        for c in claves:
            m |= t[c].str.contains(texto, case=False, regex=False).to_numpy()
        t = t[m]
    if t.empty:
        st.info("Sin coincidencias.")
        return
    t = t.sort_values(orden, ascending=asc)
    n, k = int(t["Ventas"].sum()), int(t["Con ticket"].sum())
    total = {claves[0]: "TOTAL", "Ventas": n, "Con ticket": k, "Sin ticket": n - k,
             "Cobertura %": 100 * k / n, "Participación %": t["Participación %"].sum()}
    ui.tabla(t, clave, {"Cobertura %": "pct", "Participación %": "pct"}, calor=["Cobertura %"], total=total)
    st.caption(f"{ui.num(len(t))} filas")


def mostrar(d, a, ctx):
    cat = d[d["Zona"] != D.SIN_CAT]
    sin = d[d["Zona"] == D.SIN_CAT]
    of = D.resumen(cat, ["Código de oficina", "Oficina", "División"]).reset_index() if len(cat) else pd.DataFrame()
    t1, t2, t3, t4 = st.tabs(["Rankings", "Tablas de cobertura", "Sin catálogo", "Calidad por día"])
    with t1:
        if of.empty:
            st.info("La selección no tiene oficinas del catálogo.")
        else:
            med = 100 * cat["Asociada"].mean()
            minimo = st.slider("Mínimo de ventas para entrar al ranking de oficinas", 0, 2000, 200, 50, key="r_min")
            apt = of[of["Ventas"] >= minimo]
            bajas = apt[apt["Cobertura %"] < med / 2]
            ui.tarjetas([("Cobertura de la red catalogada", ui.pct(med), "Selección actual"),
                         ("Oficinas en el ranking", ui.num(len(apt)), f"Con {ui.num(minimo)} ventas o más"),
                         ("Oficinas con baja cobertura", ui.num(len(bajas)), "Menos de la mitad del promedio")])
            c1, c2 = st.columns(2)
            with c1:
                z = D.resumen(cat, "División").sort_values("Cobertura %", ascending=False)
                ui.barras_h(z.index, z["Cobertura %"], "r_div", "Cobertura por división",
                            texto=[ui.pct(x) for x in z["Cobertura %"]], sufijo="%", alto=440)
            with c2:
                fig = go.Figure(go.Scatter(
                    x=apt["Ventas"], y=apt["Cobertura %"], mode="markers",
                    marker=dict(size=9, color=np.where(apt["Cobertura %"] < med / 2, "#D9534F", ui.AZUL_MEDIO), opacity=.75),
                    text=apt["Oficina"].astype(str),
                    hovertemplate="%{text}<br>Ventas: %{x:,}<br>Cobertura: %{y:.1f}%<extra></extra>"))
                fig.add_hline(y=med, line_dash="dash", line_color=ui.GRIS, annotation_text="Promedio")
                fig.update_xaxes(title="Ventas")
                fig.update_yaxes(title="Cobertura %", rangemode="tozero")
                ui.figura(fig, "r_disp", 440, "Volumen frente a cobertura por oficina", leyenda=False)
            c1, c2 = st.columns(2)
            for col, asc, titulo, color, clave in [(c1, False, "15 oficinas con mayor cobertura", ui.AZUL, "r_top"),
                                                   (c2, True, "15 oficinas con menor cobertura", "#D9534F", "r_bot")]:
                with col:
                    z = apt.sort_values("Cobertura %", ascending=asc).head(15)
                    if len(z):
                        ui.barras_h(z["Oficina"], z["Cobertura %"], clave, titulo,
                                    texto=[f"{c:.1f}% · {v:,.0f} ventas" for c, v in zip(z["Cobertura %"], z["Ventas"])],
                                    color=color, sufijo="%")
            st.caption("Una cobertura baja no indica por sí sola un bajo desempeño comercial.")
    with t2:
        nivel = st.radio("Nivel", ["Zona", "División", "Oficina", "Tipo de producto", "Canal de venta"], horizontal=True, key="r_nivel")
        claves = ["Código de oficina", "Oficina", "División", "Zona"] if nivel == "Oficina" else [nivel]
        _tabla_red(d, claves, "cobertura_" + nivel, buscar=nivel == "Oficina")
    with t3:
        if sin.empty:
            st.info("No hay ventas sin catálogo en la selección.")
        else:
            g = int(sin["generico"].sum())
            ui.tarjetas([("Ventas sin catálogo", ui.num(len(sin)), f"{ui.pct(100 * len(sin) / len(d))} de la selección"),
                         ("Código genérico 706", ui.num(g), f"{ui.pct(100 * g / len(sin))} de lo sin catálogo"),
                         ("Otros códigos", ui.num(len(sin) - g), f"{ui.num(sin.loc[~sin['generico'], 'Código de oficina'].nunique())} códigos"),
                         ("Con ticket", ui.num(sin["Asociada"].sum()), "Ventas sin catálogo asociadas")])
            c1, c2 = st.columns(2)
            with c1:
                z = D.resumen(sin, "Grupo de producto").sort_values("Ventas", ascending=False).head(10)
                ui.barras_h(z.index, z["Ventas"], "s_grupo", "Sin catálogo por grupo de producto", texto=[ui.num(x) for x in z["Ventas"]], alto=360)
            with c2:
                z = sin.groupby(["Mes", "generico"], observed=True).size().unstack(fill_value=0)
                fig = go.Figure()
                for col, nombre, color in [(True, "Código 706", ui.AZUL), (False, "Otros códigos", ui.GRIS)]:
                    if col in z:
                        fig.add_bar(x=z.index.astype(str), y=z[col], name=nombre, marker_color=color)
                fig.update_layout(barmode="stack")
                fig.update_xaxes(type="category")
                ui.figura(fig, "s_mes", 360, "Ventas sin catálogo por mes")
            _tabla_red(sin, ["Código de oficina", "Oficina"], "codigos_sin_catalogo", buscar=True)
    with t4:
        bajos = ctx["bajos"]
        st.markdown("Se marcan los días **de lunes a viernes, con más de 1,000 ventas y cobertura menor a 10%** "
                    "(calculado sobre la base completa). Se mantienen en todos los indicadores.")
        z = d.dropna(subset=["fecha_venta"])
        z = z[z["fecha_venta"].dt.strftime("%Y%m") == z["month_id"]]
        z = z.groupby("fecha_venta")["Asociada"].agg(["size", "sum"])
        if len(z):
            cob = 100 * z["sum"] / z["size"]
            marcado = z.index.isin(bajos.index)
            fig = go.Figure(go.Bar(x=z.index, y=cob, marker_color=np.where(marcado, "#D9534F", ui.AZUL_MEDIO),
                                   customdata=z["size"], hovertemplate="%{x|%d/%m/%Y}<br>Cobertura %{y:.1f}%<br>Ventas %{customdata:,}<extra></extra>"))
            fig.update_xaxes(tickformat="%d/%m")
            fig.update_yaxes(ticksuffix="%")
            ui.figura(fig, "q_dia", 340, "Cobertura por fecha de venta (en rojo, días marcados)", leyenda=False)
        if not bajos.empty:
            t = pd.DataFrame({"Fecha": bajos.index.strftime("%d/%m/%Y"),
                              "Día": [D.DIAS[x] for x in bajos.index.dayofweek],
                              "Ventas": bajos["size"].to_numpy(), "Con ticket": bajos["sum"].to_numpy(),
                              "Cobertura %": bajos["cob"].to_numpy()})
            ui.tabla(t, "dias_baja_cobertura", {"Cobertura %": "pct"})
