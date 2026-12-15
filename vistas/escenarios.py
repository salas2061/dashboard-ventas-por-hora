import numpy as np
import pandas as pd
import streamlit as st

from nucleo import datos as D
from nucleo import escenario as E
from nucleo import pivote as P
from nucleo import ui

DIMS = ["Tipo de producto", "Grupo de producto", "Producto", "Canal de venta", "Subcanal", "Punto de atención",
        "Segmento", "Subsegmento", "Tipo de cliente", "Zona", "División", "Oficina", "Categoría",
        "Clasificación", "Ubicación", "Afluencia", "Distrito", "Provincia", "Departamento", "Mes",
        "Día de semana", "Hora", "Media hora", "Moneda"]
ALCANCES = {"Todas las oficinas": "todas", "Solo las N con menos ventas en esas horas": "top", "Elegir oficinas a mano": "manual"}
CRITERIOS = ["Ventas con ticket en las horas afectadas", "% de sus ventas con ticket en esas horas"]
def hh(h):
    return f"{int(h)}:{'30' if h % 1 else '00'}"


def _horas(a, b):
    p = D.paso()
    return [a + i / p for i in range(int(round((b - a) * p)) + 1)]


def _iniciar():
    ss = st.session_state
    ss.setdefault("esc_guardados", [])
    ss.setdefault("esc_pf", ["Tipo de producto"])
    ss.setdefault("esc_pc", ["Hora"])


def _parametros(opciones_oficinas):
    ss = st.session_state
    with st.container(border=True):
        st.markdown("**Horario propuesto** · hoy: lunes a viernes de 9:00 a 18:00 y sábado de 9:00 a 13:00")
        c = st.columns(5)
        for k, ops, por_defecto in (("esc_lvo", _horas(9, 16), 9), ("esc_lvc", _horas(10, 18), 18),
                                    ("esc_so", _horas(9, 12), 9), ("esc_sc", _horas(10, 13), 13)):
            if ss.get(k) not in ops:
                ss[k] = por_defecto
        lv_open = c[0].selectbox("L–V · abre", _horas(9, 16), key="esc_lvo", format_func=hh)
        lv_close = c[1].selectbox("L–V · cierra", _horas(10, 18), key="esc_lvc", format_func=hh)
        cerrado = ss.get("esc_sabx", False)
        sab_open = c[2].selectbox("Sábado · abre", _horas(9, 12), key="esc_so", format_func=hh, disabled=cerrado)
        sab_close = c[3].selectbox("Sábado · cierra", _horas(10, 13), key="esc_sc", format_func=hh, disabled=cerrado)
        c[4].markdown("<div style='height:1.9rem'></div>", unsafe_allow_html=True)
        c[4].toggle("Sin atención los sábados", key="esc_sabx")
        c = st.columns([2.2, 1, 1.5, 1.1, 1.2])
        alc_txt = c[0].radio("Dónde se aplica el cambio", list(ALCANCES), key="esc_alc")
        alcance = ALCANCES[alc_txt]
        n = c[1].number_input("N oficinas", 1, 300, 15, key="esc_n", disabled=alcance != "top")
        criterio = c[2].selectbox("Ordenar las oficinas por", CRITERIOS, key="esc_crit")
        minimo = c[3].number_input("Mín. ventas con ticket", 0, 5000, 100, 25, key="esc_min",
                                   help="Las oficinas con menos ventas con ticket que este mínimo no entran al ranking del «Solo las N»: su perfil horario es poco confiable.")
        recup = c[4].slider("Recuperación (%)", 0, 100, 0, 5, key="esc_rec",
                            help="Porcentaje de clientes que se atenderían igual en otra hora. 0% = pérdida máxima.")
        manual = []
        if alcance == "manual":
            manual = st.multiselect("Oficinas con cambio de horario", list(opciones_oficinas), key="esc_man",
                                    format_func=opciones_oficinas.get, placeholder="Busca por nombre o código")
    return dict(lv_open=lv_open, lv_close=lv_close, sab_open=sab_open, sab_close=sab_close,
                sab_cerrado=bool(ss.get("esc_sabx", False))), alcance, int(n), CRITERIOS.index(criterio) == 1, int(minimo), recup / 100, manual


def _etiqueta(p, alcance, n, manual):
    sab = "Sáb cerrado" if p["sab_cerrado"] else f"Sáb {hh(p['sab_open'])}–{hh(p['sab_close'])} h"
    donde = {"todas": "todas las oficinas", "top": f"{n} con menos ventas", "manual": f"{len(manual)} elegidas"}[alcance]
    return f"L–V {hh(p['lv_open'])}–{hh(p['lv_close'])} h · {sab} · {donde}"


def mostrar(d, a, ctx):
    _iniciar()
    ss = st.session_state
    base = a[a["Zona"] != D.SIN_CAT]
    if base.empty:
        st.info("No hay ventas con ticket de oficinas del catálogo en la selección actual.")
        return
    opciones = (base[["Código de oficina", "Oficina"]].astype(str).drop_duplicates("Código de oficina")
                .sort_values("Oficina").set_index("Código de oficina")["Oficina"])
    opciones = {c: f"{o} · {c}" for c, o in opciones.items()}
    ss["esc_man"] = [x for x in ss.get("esc_man", []) if x in opciones]
    p, alcance, n, por_pct, minimo, recup, manual = _parametros(opciones)
    st.caption("Se mide con las ventas con ticket y la hora del ticket; no incluye ventas sin ticket ni el código genérico 706. "
               "La pérdida es un máximo: supone que ningún cliente se atiende en otra hora. Si adelantas el cierre, también cuentan los tickets posteriores (por ejemplo, los de después de las 18 h).")
    if p["lv_open"] >= p["lv_close"] or (not p["sab_cerrado"] and p["sab_open"] >= p["sab_close"]):
        st.error("La hora de apertura debe ser menor que la de cierre.")
        return
    if not E.hay_cambio(p):
        st.info("Cambia alguna hora (por ejemplo, cierre a las 16:00 o apertura a las 10:00) para ver cuántas ventas se dejarían de atender.")
        return
    if alcance == "manual" and not manual:
        st.info("Elige al menos una oficina para simular su cambio de horario.")
        return

    afectada = E.horas_afectadas(base, p)
    r, mascara = E.ranking(d, base, afectada, por_pct, minimo, alcance, n, manual)
    perdidas, total = int(mascara.sum()), len(base)
    if alcance == "top" and r.empty:
        st.warning("Ninguna oficina alcanza el mínimo de ventas con ticket. Reduce el mínimo.")
        return
    n_apl = int(r["aplica"].sum())
    meses = max(int(d["Mes"].nunique()), 1)
    ref = float(r["ref"].sum())
    todas_perd = int(afectada.sum())

    items = [("Ventas con ticket que se dejarían de atender", ui.num(perdidas), f"{ui.pct(100 * perdidas / total, 2)} de las {ui.num(total)} analizadas"),
             ("Oficinas con cambio", ui.num(n_apl), f"de {ui.num(base['Código de oficina'].nunique())} con ventas con ticket"),
             ("Por mes", ui.num(perdidas / meses), f"≈ {ui.num(perdidas / meses / max(n_apl, 1), 1)} por oficina"),
             ("Referencial por mes, todas las ventas", ui.num(ref / meses), "si las ventas sin ticket siguen el mismo patrón")]
    if recup > 0:
        items.insert(1, (f"Pérdida neta con {recup:.0%} de recuperación", ui.num(perdidas * (1 - recup)), "ventas con ticket"))
    ui.tarjetas(items)
    if alcance != "todas":
        st.caption(f"Para comparar: aplicar este mismo horario en todas las oficinas dejaría de atender {ui.num(todas_perd)} ventas con ticket ({ui.pct(100 * todas_perd / total, 1)}).")
    b1, b2 = st.columns([1, 4])
    if b1.button("💾 Guardar escenario", key="esc_guardar", help="Guarda este resultado para compararlo con otros."):
        fila = {"Escenario": _etiqueta(p, alcance, n, manual), "Oficinas con cambio": n_apl, "Ventas perdidas (máx.)": perdidas,
                "% de las ventas con ticket": 100 * perdidas / total, "Pérdida neta": perdidas * (1 - recup), "Recuperación": 100 * recup,
                "Por mes": perdidas / meses, "Referencial por mes": ref / meses, "Filtros": "; ".join(ctx.get("activos", [])) or "Toda la base"}
        ss["esc_guardados"] = [g for g in ss["esc_guardados"] if g["Escenario"] != fila["Escenario"] or g["Filtros"] != fila["Filtros"]] + [fila]
        b2.success("Escenario guardado: míralo en la pestaña «Escenarios guardados».")

    x = base[[c for c in DIMS if c in base] + ["Asociada"]].assign(Perdida=mascara)
    t1, t2, t3, t4 = st.tabs(["Oficinas (de menor a mayor)", "Apertura de la pérdida", "Tabla dinámica", "Escenarios guardados"])

    with t1:
        if alcance == "top":
            st.caption(f"Se excluyen del ranking las oficinas con menos de {ui.num(minimo)} ventas con ticket. "
                       f"Las {n} primeras (✔) son las que cambian de horario.")
        t = r.reset_index().rename(columns={"cod": "Código de oficina"})
        t.insert(0, "#", np.arange(1, len(t) + 1))
        t["Por mes"] = t["afect"] / meses
        t["Cambio de horario"] = np.where(t["aplica"], "✔ Sí", "—")
        t = t.rename(columns={"tickets": "Ventas con ticket", "afect": "Ventas en horas afectadas", "pct": "% de sus ventas con ticket", "ref": "Pérdida referencial (todas sus ventas)"})
        cols = ["#", "Código de oficina", "Oficina", "División", "Zona", "Ventas con ticket", "Ventas en horas afectadas",
                "% de sus ventas con ticket", "Por mes", "Pérdida referencial (todas sus ventas)", "Cambio de horario"]
        ap = t[t["Cambio de horario"] != "—"]
        total_fila = {"Oficina": "TOTAL CON CAMBIO", "Ventas con ticket": ap["Ventas con ticket"].sum(),
                      "Ventas en horas afectadas": ap["Ventas en horas afectadas"].sum(),
                      "% de sus ventas con ticket": 100 * ap["Ventas en horas afectadas"].sum() / max(ap["Ventas con ticket"].sum(), 1),
                      "Por mes": ap["Por mes"].sum(), "Pérdida referencial (todas sus ventas)": ap["Pérdida referencial (todas sus ventas)"].sum()}
        top = t.head(20)
        ui.barras_h([f"{o} ({c})" for o, c in zip(top["Oficina"], top["Código de oficina"])], top["Ventas en horas afectadas"], "esc_barras",
                    "Las 20 oficinas con menos ventas en las horas afectadas" if not por_pct else "Las 20 oficinas con menor % de ventas en las horas afectadas",
                    texto=[f"{v:,.0f} · {p_:.1f}%" for v, p_ in zip(top["Ventas en horas afectadas"], top["% de sus ventas con ticket"])],
                    color=[ui.TURQUESA if s else ui.GRIS for s in top["aplica"]], alto=max(300, 26 * len(top) + 90))
        ui.tabla(t[cols], "esc_oficinas", {"#": "n", "Ventas con ticket": "n", "Ventas en horas afectadas": "n", "% de sus ventas con ticket": "pct",
                                           "Por mes": "n1", "Pérdida referencial (todas sus ventas)": "n"},
                 calor=["Ventas en horas afectadas"], total=total_fila, alto=560, resaltar="Cambio de horario", nombre="escenario_oficinas")

    with t2:
        if perdidas == 0:
            st.info("Con este horario y alcance no se pierde ninguna venta con ticket.")
        else:
            dim = st.selectbox("Ver la pérdida por", DIMS, key="esc_dim")
            g = x.groupby(dim, observed=True)["Perdida"].agg(["size", "sum"])
            g.columns = ["Ventas con ticket", "Ventas perdidas"]
            g["% perdido"] = 100 * g["Ventas perdidas"] / g["Ventas con ticket"]
            g["Participación en la pérdida %"] = 100 * g["Ventas perdidas"] / perdidas
            g = g.sort_values("Ventas perdidas", ascending=False).reset_index()
            g[dim] = g[dim].astype(str)
            c1, c2 = st.columns([1, 1.3])
            with c1:
                ui.tabla(g.head(300), "esc_apertura", {"% perdido": "pct", "Participación en la pérdida %": "pct"}, calor=["% perdido"],
                         total={dim: "TOTAL", "Ventas con ticket": total, "Ventas perdidas": perdidas, "% perdido": 100 * perdidas / total,
                                "Participación en la pérdida %": 100.0}, alto=480, nombre="escenario_apertura")
            with c2:
                z = g.head(15)
                ui.barras_h(z[dim], z["Ventas perdidas"], "esc_ap_bar", f"Ventas perdidas por {dim.lower()}",
                            texto=[f"{v:,.0f} · {p_:.1f}%" for v, p_ in zip(z["Ventas perdidas"], z["Participación en la pérdida %"])],
                            alto=max(300, 28 * len(z) + 90))
            st.caption("«% perdido» es la parte de las ventas con ticket de ese grupo que cae en las horas afectadas de las oficinas con cambio.")

    with t3:
        st.caption("Construye tu propia tabla con el resultado del escenario: elige filas, columnas y el valor.")
        for k in ("esc_pf", "esc_pc"):
            ss[k] = [v for v in ss[k] if v in DIMS]
        c1, c2, c3, c4 = st.columns([1.4, 1.4, 1.1, 1.1])
        filas = c1.multiselect("Filas", DIMS, key="esc_pf", placeholder="Elige dimensiones")
        ss["esc_pc"] = [v for v in ss["esc_pc"] if v not in filas]
        cols_ = c2.multiselect("Columnas", [v for v in DIMS if v not in filas], key="esc_pc", placeholder="Opcional")
        metrica = c3.selectbox("Valor", P.ESCENARIO, key="esc_pm")
        mostrar_como = c4.selectbox("Mostrar como", P.MOSTRAR, key="esc_pmo", disabled=metrica not in P.ADITIVAS)
        calor = st.toggle("Mapa de calor", True, key="esc_ph")
        if not filas:
            st.info("Elige al menos una dimensión en Filas.")
        else:
            tt, tot, valores, col_total, aviso = P.construir(x, filas, cols_, metrica, mostrar_como)
            if tt is None:
                st.warning(aviso)
            else:
                f = P.formato(metrica, mostrar_como if metrica in P.ADITIVAS else "Valor")
                ui.tabla(tt, "esc_pivote", {c: f for c in valores + ([col_total] if col_total else [])},
                         calor=valores if calor else None, modo_calor="matriz", total=tot, columna_total=col_total, alto=560,
                         nombre="escenario_tabla_dinamica")
                st.caption(f"{len(tt):,} filas. {aviso}")

    with t4:
        gs = ss["esc_guardados"]
        if not gs:
            st.info("Aún no guardaste escenarios. Ajusta el horario y pulsa «Guardar escenario» para compararlos aquí.")
        else:
            df = pd.DataFrame(gs)
            ui.tabla(df, "esc_guardados_t", {"Oficinas con cambio": "n", "Ventas perdidas (máx.)": "n", "% de las ventas con ticket": "pct",
                                             "Pérdida neta": "n", "Recuperación": "pct", "Por mes": "n", "Referencial por mes": "n"},
                     calor=["% de las ventas con ticket"], nombre="escenarios_guardados")
            st.button("Borrar escenarios guardados", key="esc_borrar", on_click=lambda: st.session_state.update(esc_guardados=[]))

    ui.seccion("Ventas afectadas por producto")
    nivel = st.radio("Agrupar por", ["Producto", "Grupo de producto", "Tipo de producto"], horizontal=True, key="esc_nivel")
    p = x.groupby(nivel, observed=True)["Perdida"].agg(["size", "sum"])
    p.columns = ["Ventas con ticket", "Ventas afectadas"]
    p = p.sort_values(["Ventas afectadas", "Ventas con ticket"], ascending=False).reset_index()
    p[nivel] = p[nivel].astype(str)
    p["% de sus ventas con ticket"] = 100 * p["Ventas afectadas"] / p["Ventas con ticket"].where(p["Ventas con ticket"] > 0)
    p["% del total afectado"] = 100 * p["Ventas afectadas"] / perdidas if perdidas else 0.0
    p["% del total de ventas con ticket"] = 100 * p["Ventas afectadas"] / total
    ui.tabla(p, "esc_productos", {"Ventas con ticket": "n", "Ventas afectadas": "n", "% de sus ventas con ticket": "pct",
                                  "% del total afectado": "pct", "% del total de ventas con ticket": "pct"},
             calor=["Ventas afectadas"],
             total={nivel: "TOTAL", "Ventas con ticket": total, "Ventas afectadas": perdidas,
                    "% de sus ventas con ticket": 100 * perdidas / total, "% del total afectado": 100.0 if perdidas else 0.0,
                    "% del total de ventas con ticket": 100 * perdidas / total},
             alto=420, nombre="escenario_por_producto")
    st.caption("«% del total afectado» reparte las ventas que se dejarían de atender entre los productos. "
               "«% del total de ventas con ticket» las compara con todas las ventas con ticket analizadas.")
