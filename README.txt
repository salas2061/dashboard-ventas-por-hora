DASHBOARD BBVA · VENTAS POR HORA · V4.0

DATOS
  VENTAS_HORA.csv puede estar en esta carpeta o en la carpeta superior (no hace falta copiarlo).
  oficinas.csv es el catálogo ampliado y va junto a app.py.

EJECUTAR
  Mac:      doble clic en iniciar_mac.command (la primera vez: clic derecho > Abrir).
  Windows:  doble clic en iniciar_windows.bat.
  Manual:   pip install -r requirements.txt
            python -m streamlit run app.py     ->  http://localhost:8501

USO EN REUNIÓN
  - Atajos (Lima, Provincia, Activo, Pasivo) y "Limpiar filtros" en el menú lateral.
  - Los filtros se mantienen al cambiar de sección y las opciones dependen de lo ya elegido.
  - Escenarios de horario: elige nuevas horas de apertura/cierre y a qué oficinas aplican; muestra ventas perdidas, ranking, apertura y tabla dinámica.
  - Tablas dinámicas: usa "Vistas rápidas" o "Tabla en blanco"; se puede duplicar, eliminar y exportar.
  - Las tablas y filtros se conservan mientras la pestaña esté abierta; al recargar la página se reinician.
  - Abre el dashboard antes de la reunión: la primera carga es la más lenta.

REGLAS DE CÁLCULO
  - Cada fila del CSV es una venta (incluye modificaciones como refinanciamientos).
  - Totales y cobertura se organizan por month_id.
  - Hora y día de semana salen del ticket (cruce con hasta 7 días). 14:45 cuenta en 14–15 h.
  - Las ventas sin ticket se conservan y no reciben hora imputada.
  - Código 706: "Código genérico 706", dentro de "Sin catálogo"; incluido por defecto.
  - Campos vacíos del catálogo: "Sin dato". "SAN MARTÍN" se unifica con "SAN MARTIN".
  - Ventas por ticket = ventas con ticket / tickets distintos.
  - Promedio por día y oficina = ventas con ticket / días-oficina con al menos una venta asociada.
  - Día de baja cobertura: lunes a viernes, más de 1,000 ventas y cobertura menor a 10%.
  - Perfil de oficina: mañana (<12 h), mediodía (12–15 h), tarde (>=15 h), comparado con la red.

PRIVACIDAD
  Todo se procesa en tu equipo (servidor solo en localhost, sin estadísticas de uso).
  La carpeta .cache guarda una copia procesada de la base, con identificadores de clientes y tickets.
  No la compartas; puedes borrarla cuando quieras.
