"""Dashboard BBVA · Ventas por hora · V4.0"""
import hmac
import os
import time
from pathlib import Path

import streamlit as st

from nucleo import datos as D
from nucleo import filtros, ui
from vistas import dinamicas, escenarios, horario, oficinas, red, resumen, territorio

RAIZ = Path(__file__).resolve().parent
SECCIONES = {
    "Resumen y funnel": (resumen, "Universo comercial y asociación de ventas con tickets"),
    "Mapa horario": (horario, "¿En qué franjas se concentran las ventas asociadas?"),
    "Lima vs. Provincia": (territorio, "Diferencias territoriales de volumen, cobertura y horario"),
    "Red y calidad": (red, "Cobertura en la red y representatividad de la información"),
    "Oficinas": (oficinas, "Ficha comparada y grupos de oficinas por perfil horario"),
    "Escenarios de horario": (escenarios, "Simula cambios de horario y mide las ventas que se dejarían de atender"),
    "Tablas dinámicas": (dinamicas, "Arma tus propias vistas con los filtros actuales"),
}

st.set_page_config(page_title="BBVA · Ventas por hora", page_icon="📊", layout="wide",
                   initial_sidebar_state="auto")
ui.estilos()


def acceso():
    """Contraseña única cuando el servidor define APP_PASSWORD. En producción es obligatoria."""
    clave = os.environ.get("APP_PASSWORD", "")
    if os.environ.get("DASH_PRODUCCION") and not clave:
        st.error("Falta configurar la variable de entorno APP_PASSWORD en el servidor. Por seguridad la app no se muestra.")
        st.stop()
    if not clave or st.session_state.get("_acceso"):
        return
    st.markdown('<div class="marca" style="max-width:420px;margin:12vh auto 0">BBVA<small>Estrategia de canales · Ventas por hora</small></div>',
                unsafe_allow_html=True)
    _, centro, _ = st.columns([1, 1.2, 1])
    with centro:
        with st.form("acceso"):
            intento = st.text_input("Contraseña", type="password")
            entrar = st.form_submit_button("Entrar", use_container_width=True)
        if entrar:
            if st.session_state.get("_fallos", 0) >= 5:
                st.error("Demasiados intentos. Recarga la página para volver a intentar.")
            elif hmac.compare_digest(intento.encode(), clave.encode()):
                st.session_state["_acceso"] = True
                st.rerun()
            else:
                st.session_state["_fallos"] = st.session_state.get("_fallos", 0) + 1
                time.sleep(1)
                st.error("Contraseña incorrecta.")
    st.stop()


acceso()

# Lo elegido en cada sección se conserva al moverse por el menú: Streamlit descarta el estado de los
# controles que no se dibujan, así que se guarda y se restaura en cada ejecución.
_PREFIJOS = ("z_", "r_", "prom_", "p_", "ficha", "h_", "dw_", "det_", "esc_", "b_", "o_", "s_", "particion")
_BOTONES = {"esc_guardar", "esc_borrar"}


def conservar_estado():
    ss = st.session_state
    memoria = ss.setdefault("_memoria", {})
    for k, v in memoria.items():
        if k not in ss:
            ss[k] = v
    for k in list(ss.keys()):
        if isinstance(k, str) and k.startswith(_PREFIJOS) and k not in _BOTONES:
            memoria[k] = ss[k]


conservar_estado()


def ubicar_csv():
    for p in [RAIZ / "VENTAS_HORA.csv", RAIZ / "datos" / "ventas.parquet", RAIZ.parent / "VENTAS_HORA.csv"]:
        if p.is_file():
            return p
    return RAIZ / "VENTAS_HORA.csv"


with st.sidebar:
    st.markdown('<div class="marca">BBVA<small>Estrategia de canales · Ventas por hora</small></div>',
                unsafe_allow_html=True)
    nombre = st.radio("Navegación", list(SECCIONES), key="navegacion")
    st.radio("Partición horaria", ["Horas enteras", "Medias horas"], key="particion",
             help="Cómo se agrupan las horas en los mapas, curvas y perfiles: 09–10 h o 09:00–09:30 h.")

ruta = Path(st.session_state.get("ruta_csv") or ubicar_csv())
catalogo = RAIZ / "oficinas.csv"
if not ruta.is_file():
    ui.cabecera("Falta el archivo de ventas", "Coloca VENTAS_HORA.csv junto a app.py o en la carpeta superior.")
    st.text_input("O escribe la ruta completa del CSV", key="ruta_csv")
    st.stop()
try:
    sello = D.sello(ruta)
    completo = D.cargar(str(ruta), str(catalogo), sello, D.sello(catalogo))
except Exception as e:
    st.error(f"No se pudo cargar la información: {e}")
    st.button("Reintentar", on_click=st.cache_resource.clear)
    st.stop()

with st.sidebar:
    d, activos = filtros.barra_lateral(completo)

modulo, subtitulo = SECCIONES[nombre]
ui.cabecera(nombre, subtitulo + " · Hora aproximada según el ticket de atención")
chips = "".join(f'<span class="chip">{ui.html.escape(x)}</span>' for x in activos) or '<span class="chip">Sin filtros: toda la base</span>'
st.markdown(f'<div class="chips">{chips} <b>{len(d):,}</b> ventas en la selección</div>', unsafe_allow_html=True)

if st.session_state.get("f_Día de semana"):
    st.caption("Con un día elegido solo se analizan ventas con ticket (las demás no tienen día), "
               "por eso la cobertura de esta selección no es comparable con la de la base completa.")

if d.empty:
    st.warning("No hay ventas con la combinación de filtros actual.")
    st.button("↺ Limpiar filtros", on_click=filtros.limpiar, key="limpiar_vacio")
    st.stop()

contexto = {"completo": completo, "bajos": D.dias_baja_cobertura(completo, sello), "activos": activos}
try:
    modulo.mostrar(d, d[d["Asociada"]], contexto)
except Exception as e:
    st.error("Esta sección tuvo un problema. Las demás siguen disponibles desde el menú.")
    st.exception(e)
