import itertools

import streamlit as st

from nucleo import pivote as P
from nucleo import ui

MAXIMO = 12
PLANTILLAS = {
    "Hora × producto": dict(filas=["Hora"], cols=["Tipo de producto"], metrica="Cantidad de ventas"),
    "Cobertura por división y mes": dict(filas=["División"], cols=["Mes"], metrica="Cobertura %"),
    "Hora × zona": dict(filas=["Hora"], cols=["Zona"], metrica="Ventas con ticket"),
    "Categoría × producto": dict(filas=["Categoría"], cols=["Tipo de producto"], metrica="Cantidad de ventas"),
    "Cobertura por oficina y canal": dict(filas=["División", "Oficina"], cols=["Canal de venta"], metrica="Cobertura %"),
    "Grupo de producto × mes": dict(filas=["Grupo de producto"], cols=["Mes"], metrica="Cantidad de ventas"),
}


def _nueva(nombre="Nueva tabla", **kw):
    ss = st.session_state
    if len(ss["tablas"]) >= MAXIMO:
        ss["aviso_tablas"] = f"El máximo es {MAXIMO} tablas. Elimina una para agregar otra."
        return
    ss["serial"] += 1
    cfg = dict(id=ss["serial"], nombre=nombre, filas=["División"], cols=[], metrica="Cantidad de ventas",
               mostrar="Valor", moneda="PEN", calor=True, orden="Sin ordenar", top="Todas")
    cfg.update({k: (list(v) if isinstance(v, list) else v) for k, v in kw.items()})
    ss["tablas"].append(cfg)


def _borrar(i):
    st.session_state["tablas"] = [t for t in st.session_state["tablas"] if t["id"] != i]


def _duplicar(i):
    base = next(t for t in st.session_state["tablas"] if t["id"] == i)
    _nueva(**{**{k: v for k, v in base.items() if k != "id"}, "nombre": base["nombre"] + " (copia)"})


def iniciar():
    ss = st.session_state
    if "tablas" not in ss:
        ss["tablas"], ss["serial"] = [], 0
        _nueva("Hora × producto", **PLANTILLAS["Hora × producto"])


def _campo(cfg, campo, widget, etiqueta, *args, **kw):
    """Widget cuyo valor vive en la configuración de la tabla, así no se pierde al navegar."""
    k = f"t{cfg['id']}_{campo}"
    if k not in st.session_state:
        st.session_state[k] = cfg[campo]
    cfg[campo] = widget(etiqueta, *args, key=k, **kw)
    return cfg[campo]


def mostrar(d, a, ctx):
    iniciar()
    st.markdown("**Vistas rápidas** · un clic agrega la tabla ya armada")
    cols = st.columns(4)
    for i, (nombre, cfg) in enumerate(PLANTILLAS.items()):
        cols[i % 4].button("＋ " + nombre, key="pl_" + nombre, on_click=_nueva, args=(nombre,), kwargs=cfg)
    cols[len(PLANTILLAS) % 4].button("＋ Tabla en blanco", key="blanco", type="primary", on_click=_nueva)
    if aviso := st.session_state.pop("aviso_tablas", None):
        st.warning(aviso)
    tablas = st.session_state["tablas"]
    if not tablas:
        st.info("No hay tablas. Elige una vista rápida o crea una en blanco.")
        return
    monedas = [str(m) for m in ctx["completo"]["Moneda"].cat.categories]
    # La tabla más reciente aparece primero
    for cfg in list(reversed(tablas)):
        i = cfg["id"]
        with st.container(border=True):
            c1, c2, c3 = st.columns([4, 1, 1])
            with c1:
                _campo(cfg, "nombre", st.text_input, "Nombre de la tabla", label_visibility="collapsed")
            c2.button("⧉ Duplicar", key=f"dup{i}", on_click=_duplicar, args=(i,))
            c3.button("✕ Eliminar", key=f"del{i}", on_click=_borrar, args=(i,))
            c1, c2, c3 = st.columns([1.4, 1.4, 1])
            with c1:
                _campo(cfg, "filas", st.multiselect, "Filas", P.DIMENSIONES, placeholder="Elige dimensiones")
            with c2:
                _campo(cfg, "cols", st.multiselect, "Columnas", P.DIMENSIONES, placeholder="Opcional")
            with c3:
                _campo(cfg, "metrica", st.selectbox, "Valor", P.METRICAS)
            with st.expander("Opciones: porcentajes, orden, color y moneda"):
                o1, o2, o3, o4 = st.columns(4)
                with o1:
                    _campo(cfg, "mostrar", st.selectbox, "Mostrar como", P.MOSTRAR,
                           disabled=cfg["metrica"] not in P.ADITIVAS)
                with o2:
                    _campo(cfg, "orden", st.selectbox, "Ordenar filas",
                           ["Sin ordenar", "Mayor a menor", "Menor a mayor"])
                with o3:
                    _campo(cfg, "top", st.selectbox, "Mostrar", ["Todas", "10", "20", "50"])
                with o4:
                    if cfg["moneda"] not in monedas:
                        cfg["moneda"] = monedas[0]
                    _campo(cfg, "moneda", st.selectbox, "Moneda (importes)", monedas,
                           disabled=not cfg["metrica"].startswith("Importe"))
                    _campo(cfg, "calor", st.toggle, "Mapa de calor")
            filas = cfg["filas"]
            columnas = [c for c in cfg["cols"] if c not in filas]
            if not filas:
                st.info("Elige al menos una dimensión en Filas.")
                continue
            t, total, valores, col_total, aviso = P.construir(
                d, filas, columnas, cfg["metrica"], cfg["mostrar"], cfg["moneda"])
            if t is None:
                st.warning(aviso)
                continue
            if cfg["orden"] != "Sin ordenar":
                t = t.sort_values(col_total or valores[0], ascending=cfg["orden"] == "Menor a mayor", na_position="last")
            n = len(t)
            if cfg["top"] != "Todas":
                t = t.head(int(cfg["top"]))
            mostrar_como = cfg["mostrar"] if cfg["metrica"] in P.ADITIVAS else "Valor"
            f = P.formato(cfg["metrica"], mostrar_como)
            numericas = valores + ([col_total] if col_total else [])
            ui.tabla(t, f"dinamica_{i}", {c: f for c in numericas}, calor=valores if cfg["calor"] else None,
                     modo_calor="matriz", total=total, columna_total=col_total,
                     alto=560,
                     nombre=cfg["nombre"].strip().replace(" ", "_").replace("/", "-") or f"tabla_{i}")
            st.caption(f"{len(t):,} de {n:,} filas. El total considera todas las filas. {aviso}")
