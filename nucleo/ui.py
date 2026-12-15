"""Componentes visuales: tema, tarjetas, tablas y gráficos."""
import html

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

AZUL_OSCURO, AZUL, AZUL_MEDIO = "#072146", "#004481", "#1464A5"
TURQUESA, AZUL_CLARO, FONDO, GRIS = "#2DCCCD", "#D4EDFC", "#F2F6FA", "#B7C9DB"
COLOR_ZONA = {"LIMA": AZUL, "PROVINCIA": "#1A9E9F", "Sin catálogo": "#8A99AD"}
SERIE = [AZUL, "#1A9E9F", "#5BBEFF", "#F7893B", "#8A99AD", "#9C6ADE"]
SECUENCIAL = [[0, "#F4F9FE"], [0.35, "#A9D3F5"], [0.65, "#3F8FD0"], [1, "#072146"]]
DIVERGENTE = [[0, "#0F7C7D"], [0.5, "#F7F9FB"], [1, "#004481"]]

CSS = f"""
<style>
.block-container{{padding:3.2rem 2rem 3rem;max-width:1600px}}
h1,h2,h3,h4{{color:{AZUL_OSCURO};letter-spacing:-.01em}}
section[data-testid="stSidebar"]{{background:{AZUL_OSCURO}}}
section[data-testid="stSidebar"] :is(h1,h2,h3,p,label,span,summary){{color:#fff}}
section[data-testid="stSidebar"] [data-baseweb="select"] :is(span,div,input){{color:{AZUL_OSCURO}}}
section[data-testid="stSidebar"] [data-baseweb="tag"], section[data-testid="stSidebar"] [data-baseweb="tag"] span{{background:{AZUL};color:#fff!important}}
section[data-testid="stSidebar"] .stButton button{{background:{AZUL};border:1px solid #3F6FA8;width:100%;min-height:2.3rem}}
section[data-testid="stSidebar"] .stButton{{width:100%}}
section[data-testid="stSidebar"] div[data-testid="stElementContainer"]:has(.stButton){{width:100%!important}}
section[data-testid="stSidebar"] [data-baseweb="select"] svg{{color:{AZUL_OSCURO};fill:{AZUL_OSCURO}}}
section[data-testid="stSidebar"] [data-baseweb="select"] button{{background:transparent;border:0}}
section[data-testid="stSidebar"] [data-testid="stTooltipIcon"] svg{{stroke:#fff}}
section[data-testid="stSidebar"] [data-testid="stTooltipIcon"] button{{background:transparent;border:0}}
section[data-testid="stSidebar"] input[type="text"]{{color:{AZUL_OSCURO}}}
section[data-testid="stSidebar"] details{{border-color:#2B4A75}}
section[data-testid="stSidebar"] summary:hover{{background:{AZUL}}}
.marca{{font-size:30px;font-weight:800;color:#fff;letter-spacing:-.03em;line-height:1;margin-bottom:14px}}
.marca small{{display:block;font-size:12px;font-weight:500;color:{TURQUESA};letter-spacing:.02em;margin-top:6px}}
.cabecera{{background:linear-gradient(100deg,{AZUL_OSCURO},{AZUL});border-radius:10px;padding:18px 24px;margin-bottom:10px;border-bottom:4px solid {TURQUESA}}}
.cabecera .t{{color:#fff;font-size:24px;font-weight:750;line-height:1.2}}
.cabecera .s{{color:{AZUL_CLARO};font-size:14px;margin-top:4px}}
.chips{{margin:2px 0 12px;font-size:13px;color:#4A5D7A}}
.chip{{display:inline-block;background:#fff;border:1px solid {GRIS};border-radius:20px;padding:3px 12px;margin:0 6px 6px 0;color:{AZUL_OSCURO}}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(185px,1fr));gap:12px;margin:4px 0 14px}}
.kpi{{background:#fff;border:1px solid #DCE6F0;border-top:4px solid {AZUL};border-radius:10px;padding:14px 16px}}
.kpi .l{{font-size:12px;color:#4A5D7A;text-transform:uppercase;letter-spacing:.05em;font-weight:650}}
.kpi .v{{font-size:30px;font-weight:750;color:{AZUL_OSCURO};font-variant-numeric:tabular-nums;line-height:1.25}}
.kpi .n{{font-size:12.5px;color:#4A5D7A}}
.seccion{{font-size:14px;font-weight:750;text-transform:uppercase;letter-spacing:.06em;color:{AZUL};border-bottom:2px solid {AZUL_CLARO};padding-bottom:5px;margin:20px 0 10px}}
.hallazgos{{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:10px;margin-bottom:6px}}
.hallazgo{{background:#fff;border-left:4px solid {TURQUESA};border-radius:6px;padding:11px 14px;font-size:14px;color:{AZUL_OSCURO}}}
.tabla{{overflow:auto;background:#fff;border:1px solid #D5E1EC;border-radius:8px;margin-bottom:6px}}
.tabla table{{border-collapse:separate;border-spacing:0;width:100%;font-size:13px;margin:0}}
.tabla th,.tabla td{{border:0;border-bottom:1px solid #E3EBF3;padding:7px 12px;white-space:nowrap}}
.tabla thead th{{position:sticky;top:0;z-index:2;background:{AZUL};color:#fff;font-weight:700;text-align:right;border-right:1px solid #2C679D}}
.tabla thead th.d{{text-align:left}}
.tabla td{{text-align:right;font-variant-numeric:tabular-nums;color:{AZUL_OSCURO}}}
.tabla td.d{{text-align:left;font-weight:600}}
.tabla tbody tr:nth-child(even) td{{background:#F6F9FC}}
.tabla tr.tot td{{position:sticky;bottom:0;background:{AZUL_CLARO}!important;font-weight:750;border-top:2px solid {AZUL}}}
.tabla .ct{{background:#EAF4FC;font-weight:700}}
div[data-testid="stPlotlyChart"]{{background:#fff;border:1px solid #DCE6F0;border-radius:10px;overflow:hidden}}
@media (max-width:700px){{.block-container{{padding:3rem .8rem 2rem}}.kpi .v{{font-size:24px}}}}
</style>
"""


def estilos():
    st.markdown(CSS, unsafe_allow_html=True)


def num(v, dec=0):
    if v is None or pd.isna(v):
        return "—"
    return f"{v:,.{dec}f}"


def pct(v, dec=1):
    return "—" if v is None or pd.isna(v) else f"{v:.{dec}f}%"


def cabecera(titulo, subtitulo):
    st.markdown(f'<div class="cabecera"><div class="t">{html.escape(titulo)}</div>'
                f'<div class="s">{html.escape(subtitulo)}</div></div>', unsafe_allow_html=True)


def seccion(texto):
    st.markdown(f'<div class="seccion">{html.escape(texto)}</div>', unsafe_allow_html=True)


def tarjetas(items):
    cuerpo = "".join(
        f'<div class="kpi"><div class="l">{html.escape(l)}</div><div class="v">{html.escape(v)}</div>'
        f'<div class="n">{html.escape(n)}</div></div>' for l, v, n in items)
    st.markdown(f'<div class="kpis">{cuerpo}</div>', unsafe_allow_html=True)


def hallazgos(textos):
    st.markdown('<div class="hallazgos">' + "".join(
        f'<div class="hallazgo">{html.escape(t)}</div>' for t in textos) + "</div>",
        unsafe_allow_html=True)


def _tono(v, vmin, vmax):
    r = 0.0 if vmax <= vmin else (v - vmin) / (vmax - vmin)
    r = min(max(r, 0), 1)
    claro, medio, oscuro = (244, 249, 254), (110, 172, 224), (7, 33, 70)
    a, b, t = (claro, medio, r / .6) if r <= .6 else (medio, oscuro, (r - .6) / .4)
    rgb = tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))
    texto = "#fff" if r > .62 else AZUL_OSCURO
    return f"background:rgb{rgb};color:{texto}"


def tabla(df, clave, formatos=None, calor=None, modo_calor="columna", total=None,
          columna_total=None, alto=480, descarga=True, nombre=None, resaltar=None):
    """Tabla HTML con cabecera fija. Las primeras columnas de texto se alinean a la izquierda.

    formatos: {columna: 'n' | 'n1' | 'n2' | 'pct' | 't' | 'pp'}; calor: columnas coloreadas;
    modo_calor: 'columna' o 'matriz'; total: dict para la fila de totales."""
    formatos = formatos or {}
    cols = list(df.columns)
    tipo = {c: formatos.get(c, "n" if pd.api.types.is_numeric_dtype(df[c]) else "t") for c in cols}
    calor = [c for c in (calor or []) if c in cols]
    limites = {}
    if calor:
        todos = df[calor].apply(pd.to_numeric, errors="coerce")
        for c in calor:
            ref = todos.stack() if modo_calor == "matriz" else todos[c]
            # Los porcentajes parten de cero: diferencias pequeñas no deben verse extremas
            limites[c] = (0 if tipo[c] == "pct" else ref.min(), ref.max())

    def celda(c, v):
        t = tipo[c]
        if t == "t":
            return html.escape("—" if pd.isna(v) else str(v))
        if t == "pct":
            return pct(v)
        if t == "pp":
            return "—" if pd.isna(v) else f"{v:+.1f} p.p."
        return num(v, {"n": 0, "n1": 1, "n2": 2}[t])

    izq = ' class="d"'
    cab = "".join(f'<th{izq if tipo[c] == "t" else ""}>{html.escape(str(c))}</th>' for c in cols)
    filas = []
    for fila in df.itertuples(index=False, name=None):
        tds = []
        hl = bool(resaltar) and resaltar in cols and str(fila[cols.index(resaltar)]).startswith("✔")
        for c, v in zip(cols, fila):
            attr = izq if tipo[c] == "t" else ""
            if c == columna_total:
                attr = ' class="ct"'
            elif c in calor and pd.notna(v):
                attr = f' style="{_tono(v, *limites[c])}"'
            if hl and "style=" not in attr and c != columna_total:
                attr += ' style="background:#E1F5F5"'
            tds.append(f"<td{attr}>{celda(c, v)}</td>")
        filas.append("<tr>" + "".join(tds) + "</tr>")
    if total is not None:
        filas.append('<tr class="tot">' + "".join(
            f'<td{izq if tipo[c] == "t" else ""}>{celda(c, total.get(c, "" if tipo[c] == "t" else np.nan)) if c in total else ""}</td>'
            for c in cols) + "</tr>")
    st.markdown(f'<div class="tabla" style="max-height:{alto}px"><table><thead><tr>{cab}</tr></thead>'
                f'<tbody>{"".join(filas)}</tbody></table></div>', unsafe_allow_html=True)
    if descarga:
        salida = df.copy()
        if total is not None:
            salida = pd.concat([salida.astype(object), pd.DataFrame([total]).reindex(columns=cols)],
                               ignore_index=True)
        for c in salida.columns:
            if tipo.get(c) != "t":
                salida[c] = pd.to_numeric(salida[c], errors="coerce").round(2)
                if tipo.get(c) == "n":
                    v = salida[c].dropna()
                    if (v == v.round()).all():
                        salida[c] = salida[c].astype("Int64")
        st.download_button("⬇ Descargar CSV", salida.to_csv(index=False).encode("utf-8-sig"),
                           file_name=f"{nombre or clave}.csv", mime="text/csv", key="dl_" + clave)


def figura(fig, clave, alto=340, titulo=None, leyenda=True):
    fig.update_layout(
        template="plotly_white", height=alto, separators=".,",
        font=dict(color=AZUL_OSCURO, size=13),
        title=dict(text=titulo or "", x=0.012, y=0.975, yanchor="top", font=dict(size=15)),
        margin=dict(l=10, r=16, t=(78 if leyenda else 48) if titulo else 24, b=10),
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, title_text=""),
        showlegend=leyenda, paper_bgcolor="white", plot_bgcolor="white", colorway=SERIE)
    st.plotly_chart(fig, key=clave, config={"displaylogo": False})


def calor(matriz, clave, titulo=None, formato=",.0f", alto=None, zmin=None, zmax=None,
          divergente=False, unidad="Ventas"):
    z = matriz.to_numpy(dtype=float)
    texto = [["—" if np.isnan(v) else format(v, formato) for v in f] for f in z]
    extra = {}
    if divergente:
        tope = np.nanmax(np.abs(z)) if np.isfinite(z).any() else 1
        extra = dict(zmin=-(tope or 1), zmax=tope or 1, colorscale=DIVERGENTE)
    else:
        extra = dict(zmin=zmin if zmin is not None else 0, zmax=zmax, colorscale=SECUENCIAL)
    fig = go.Figure(go.Heatmap(
        z=z, x=[str(c) for c in matriz.columns], y=[str(i) for i in matriz.index], text=texto,
        texttemplate="%{text}", xgap=2, ygap=2, showscale=False,
        hovertemplate="%{y} · %{x}<br>" + unidad + ": %{text}<extra></extra>", **extra))
    fig.update_yaxes(autorange="reversed", type="category", showgrid=False)
    fig.update_xaxes(type="category", side="bottom", showgrid=False)
    figura(fig, clave, alto or max(280, 27 * len(matriz) + 100), titulo, leyenda=False)


def lineas(df, clave, titulo, sufijo="", alto=340, colores=None):
    fig = go.Figure()
    for i, c in enumerate(df.columns):
        color = (colores or {}).get(c, SERIE[i % len(SERIE)])
        fig.add_scatter(x=[str(v) for v in df.index], y=df[c], name=str(c), mode="lines+markers",
                        line=dict(color=color, width=3), marker=dict(size=7),
                        hovertemplate="%{x}<br>%{y:,.1f}" + sufijo + "<extra>" + str(c) + "</extra>")
    fig.update_xaxes(type="category")
    fig.update_yaxes(rangemode="tozero", ticksuffix=sufijo, gridcolor="#E8EEF5")
    figura(fig, clave, alto, titulo)


def barras_h(etiquetas, valores, clave, titulo, texto=None, color=AZUL, alto=None, sufijo=""):
    fig = go.Figure(go.Bar(
        x=valores, y=[str(e) for e in etiquetas], orientation="h", marker_color=color,
        text=texto, textposition="auto", cliponaxis=False,
        hovertemplate="%{y}<br>%{x:,.1f}" + sufijo + "<extra></extra>"))
    fig.update_yaxes(autorange="reversed", type="category")
    fig.update_xaxes(rangemode="tozero", ticksuffix=sufijo, gridcolor="#E8EEF5")
    figura(fig, clave, alto or max(260, 28 * len(valores) + 90), titulo, leyenda=False)
