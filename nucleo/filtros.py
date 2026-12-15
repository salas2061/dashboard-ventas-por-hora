"""Filtros globales dependientes, persistentes entre secciones."""
import streamlit as st

PRINCIPALES = ["Mes", "Día de semana", "Zona", "División", "Oficina", "Código de oficina", "Tipo de producto",
               "Canal de venta"]
ADICIONALES = ["Grupo de producto", "Segmento", "Punto de atención", "Categoría", "Clasificación",
               "Ubicación", "Afluencia", "Distrito", "Provincia", "Departamento"]
TODOS = PRINCIPALES + ADICIONALES
ATAJOS = {"Lima": ("Zona", ["LIMA"]), "Provincia": ("Zona", ["PROVINCIA"]),
          "Activo": ("Tipo de producto", ["ACTIVO"]), "Pasivo": ("Tipo de producto", ["PASIVO"]),
          "Lun–Vie": ("Día de semana", ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes"]),
          "Sábado": ("Día de semana", ["Sábado"])}
AYUDAS = {"Día de semana": "Día del ticket de atención. Al elegir un día solo quedan ventas con ticket, porque las demás no tienen día."}


def _clave(c):
    return "f_" + c


def limpiar():
    for c in TODOS:
        st.session_state[_clave(c)] = []
    st.session_state["sin_generico"] = False


def _atajo(campo, valores):
    k = _clave(campo)
    st.session_state[k] = [] if st.session_state.get(k) == valores else valores


def _mascara(d, seleccion, excepto=None):
    m = None
    for c, v in seleccion.items():
        if v and c != excepto:
            x = d[c].isin(v)
            m = x if m is None else m & x
    return m


def _opciones(d, campo, seleccion):
    m = _mascara(d, seleccion, excepto=campo)
    s = d[campo] if m is None else d.loc[m, campo]
    presentes = set(s.unique())
    elegidas = set(seleccion.get(campo, []))
    return [v for v in d[campo].cat.categories if v in presentes or v in elegidas]


def barra_lateral(d):
    ss = st.session_state
    for c in TODOS:
        k = _clave(c)
        validos = set(d[c].cat.categories)
        ss[k] = [v for v in ss.get(k, []) if v in validos]
    ss["sin_generico"] = ss.get("sin_generico", False)

    st.markdown("**Atajos**")
    cols = st.columns(2)
    for i, (nombre, (campo, valores)) in enumerate(ATAJOS.items()):
        activo = ss[_clave(campo)] == valores
        cols[i % 2].button(("✓ " if activo else "") + nombre, key="a_" + nombre,
                           on_click=_atajo, args=(campo, valores))
    st.button("↺ Limpiar filtros", on_click=limpiar, key="limpiar")
    st.markdown("**Filtros**")
    seleccion = {c: ss[_clave(c)] for c in TODOS}

    def uno(c):
        st.multiselect(c, _opciones(d, c, seleccion), key=_clave(c), placeholder="Todos", help=AYUDAS.get(c))

    for c in PRINCIPALES:
        uno(c)
    n_extra = sum(bool(seleccion[c]) for c in ADICIONALES)
    with st.expander("Más filtros" + (f" ({n_extra} activos)" if n_extra else "")):
        for c in ADICIONALES:
            uno(c)
    st.checkbox("Excluir código genérico 706", key="sin_generico",
                help="Por defecto se incluye. Es un código sin oficina en el catálogo y sin tickets.")

    m = _mascara(d, seleccion)
    r = d if m is None else d[m]
    if ss["sin_generico"]:
        r = r[~r["generico"]]
    activos = [f"{c}: {', '.join(map(str, v[:3]))}{f' +{len(v) - 3}' if len(v) > 3 else ''}"
               for c, v in seleccion.items() if v]
    if ss["sin_generico"]:
        activos.append("Sin código 706")
    return r, activos
