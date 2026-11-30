"""
NEXUS AI - Orquestador Autónomo de Pipeline de Datos (Modo Vigilante y Logs)
Autor: Brayan Ricardo Chan Tec
Propósito: Monitorear la carpeta de entrada basada en config.json, ejecutar el flujo
de procesamiento y registrar toda la actividad en 'app.log'.
"""

from datetime import datetime
import json
import logging
import os
import shutil
import sys
import time
import re
import matplotlib


matplotlib.use("Agg")  # Modo headless para generación de gráficas
import matplotlib.pyplot as plt
import openpyxl
from openpyxl.drawing.image import Image as OpenpyxlImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
import pandas as pd
import seaborn as sns
# =============================================================================
# CONFIGURACIÓN DE LOGGING PROFESIONAL
# =============================================================================
BASE_DIR = (
    os.path.dirname(sys.executable)
    if getattr(sys, "frozen", False)
    else os.path.dirname(os.path.abspath(__file__))
)
LOG_PATH = os.path.join(BASE_DIR, "app.log")

# Windows puede iniciar Python con cp1252, que falla al mostrar los mensajes
# Unicode del pipeline. Configura la consola para que los logs y prints sean seguros.
if hasattr(sys.stdout, "reconfigure"):
  try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace") # type: ignore
  except (OSError, ValueError):
    pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_PATH, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)

# =============================================================================
# CARGAR CONFIGURACIÓN DESDE config.json
# =============================================================================
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
DEFAULT_CONFIG = {
    "carpetas": {"entrada": "Entrada", "salida": "Salida", "historico": "Historico"},
    "archivos": {
        "maestro_datos": "Respuestas_Encuesta_STEM_PROCESADO.xlsx",
        "reporte_graficas": "Reporte_Estadistico_Con_Graficas.xlsx",
    },
    "sistema": {"intervalo_vigilancia_seg": 3},
}


def _resolver_ruta(base_dir, valor, nombre_predeterminado):
  if not isinstance(valor, str) or not valor.strip():
    return os.path.abspath(os.path.join(base_dir, nombre_predeterminado))
  valor_limpio = valor.strip()
  if os.path.isabs(valor_limpio):
    return os.path.abspath(valor_limpio)
  return os.path.abspath(os.path.join(base_dir, valor_limpio))


def cargar_configuracion():
  config_base = json.loads(json.dumps(DEFAULT_CONFIG))

  if os.path.exists(CONFIG_PATH):
    try:
      with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        config_cargada = json.load(f)
      if not isinstance(config_cargada, dict):
        raise ValueError("El contenido de config.json no es un objeto JSON válido.")
      for seccion, valores_default in DEFAULT_CONFIG.items():
        if not isinstance(valores_default, dict):
          config_base[seccion] = config_cargada.get(seccion, valores_default)
          continue
        seccion_cargada = config_cargada.get(seccion, {})
        if not isinstance(seccion_cargada, dict):
          continue
        config_base[seccion] = {**valores_default, **seccion_cargada}
      logging.info("Configuración cargada exitosamente desde config.json")
      return config_base
    except Exception as e:
      logging.warning(
          f"Error al leer config.json, usando valores por defecto: {e}"
      )
      return config_base

  with open(CONFIG_PATH, "w", encoding="utf-8") as f:
    json.dump(config_base, f, indent=4)
  logging.info("Se ha creado un archivo config.json por defecto.")
  return config_base


config = cargar_configuracion()

CARPETA_ENTRADA = _resolver_ruta(
    BASE_DIR, config["carpetas"].get("entrada", "Entrada"), "Entrada"
)
CARPETA_SALIDA = _resolver_ruta(
    BASE_DIR, config["carpetas"].get("salida", "Salida"), "Salida"
)
CARPETA_HISTORICO = _resolver_ruta(
    BASE_DIR, config["carpetas"].get("historico", "Historico"), "Historico"
)

RUTA_DATOS_PROCESADOS = os.path.join(
    CARPETA_SALIDA, config["archivos"].get("maestro_datos", DEFAULT_CONFIG["archivos"]["maestro_datos"])
)
RUTA_REPORTE_GRAFICAS = os.path.join(
    CARPETA_SALIDA, config["archivos"].get("reporte_graficas", DEFAULT_CONFIG["archivos"]["reporte_graficas"])
)
RUTA_MEMORIA_CONOCIMIENTO = os.path.join(
    CARPETA_SALIDA, "memoria_conocimiento.json"
)
INTERVALO = config["sistema"].get("intervalo_vigilancia_seg", 3)

# Inyectar rutas al path
sys.path.insert(0, os.path.join(BASE_DIR, "Procesamiento"))
sys.path.append(
    os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
)

try:
  from cargar_datos import leer_archivo
  from validacion import validar_estructura
  from reportes import exportar_reporte_calidad
  from insights import generar_analisis_ejecutivo_local
  from conocimiento_local import guardar_conocimiento_periodo
  from normalizacion import ejecutar_normalizacion
  from limpieza import limpiar_datos
  from analisis_estadistico import ejecutar_analisis_completo
  from conexiones.gemini import (
      interpretar_con_gemini,
      consultar_agente_gemini,
  )
except ImportError as e:
  logging.critical(f"No se pudieron importar los módulos del sistema: {e}")
  sys.exit(1)


def asegurar_directorios():
  for carpeta in [CARPETA_ENTRADA, CARPETA_SALIDA, CARPETA_HISTORICO]:
    if not os.path.exists(carpeta):
      os.makedirs(carpeta)


def generar_figura_pregunta(idx, res_analisis, df_proc_analisis):
  data = res_analisis.get(idx)
  if not data or data.get("tabla") is None or data["tabla"].empty:
    return None

  plt.style.use("default")
  fig, ax = plt.subplots(figsize=(5.5, 4.0), dpi=100)
  fig.patch.set_facecolor("#FFFFFF")
  ax.set_facecolor("#F8FAFC")
  ax.tick_params(colors="#0F172A", labelsize=8)
  ax.xaxis.label.set_color("#0F172A")
  ax.yaxis.label.set_color("#0F172A")
  titulo_color = "#1E3A8A"

  if idx == 1:
    sns.barplot(
        data=data["tabla"],
        x="Media",
        y="Pregunta / Ítem",
        hue="Pregunta / Ítem",
        ax=ax,
        palette="Blues_r",
    )
    leyenda = ax.get_legend()
    if leyenda is not None:
      leyenda.remove()
    ax.set_title(
        f"P1: Acceso y Uso de Tecnología (Prom: {data.get('promedio_tema', '')})",
        color=titulo_color,
        fontsize=10,
        fontweight="bold",
    )
  elif idx == 2:
    sns.barplot(
        data=data["tabla"],
        x="Media",
        y="Ítem STEM",
        hue="Ítem STEM",
        ax=ax,
        palette="GnBu_r",
    )
    leyenda = ax.get_legend()
    if leyenda is not None:
      leyenda.remove()
    ax.set_title(
        f"P2: Interés en STEM (Indicador: {data.get('indicador_stem', '')})",
        color=titulo_color,
        fontsize=10,
        fontweight="bold",
    )
  elif idx == 3:
    sns.barplot(
        data=data["tabla"],
        x="Media",
        y="Ítem STEM",
        hue="Ítem STEM",
        ax=ax,
        palette="mako",
    )
    leyenda = ax.get_legend()
    if leyenda is not None:
      leyenda.remove()
    ax.set_title(
        "P3: Ranking de Aspectos STEM",
        color=titulo_color,
        fontsize=10,
        fontweight="bold",
    )
  elif idx == 4:
    sns.regplot(
        data=data["datos"],
        x="Indice_Tecnologia",
        y="Indice_STEM",
        ax=ax,
        color="#2563EB",
        scatter_kws={"alpha": 0.7, "color": "#3B82F6"},
    )
    ax.set_title(
        f"P4: Dispersión (rho = {data.get('rho', '')}, p ="
        f" {data.get('p_val', '')})",
        color=titulo_color,
        fontsize=10,
        fontweight="bold",
    )
  elif idx == 5 and data.get("col_apoyo"):
    sns.heatmap(
        data["tabla"], annot=True, fmt=".1f", cmap="Blues", ax=ax, cbar=False
    )
    ax.set_title(
        f"P5: Apoyo vs Visión | rho={data.get('rho', '')}",
        color=titulo_color,
        fontsize=10,
        fontweight="bold",
    )
  elif idx == 6 and data.get("col_grado"):
    sns.boxplot(
        data=df_proc_analisis,
        x=data["col_grado"],
        y="Indice_STEM",
        ax=ax,
        hue=data["col_grado"],
        palette="Blues",
    )
    leyenda = ax.get_legend()
    if leyenda is not None:
      leyenda.remove()
    ax.set_title(
        f"P6: Interés por Grado (H={data.get('h_stat', '')})",
        color=titulo_color,
        fontsize=10,
        fontweight="bold",
    )
  elif idx == 7 and data.get("col_factores"):
    ax.pie(
        data["tabla"]["Frecuencia (N)"],
        labels=data["tabla"]["Factor de Dificultad"],
        autopct="%1.1f%%",
        colors=sns.color_palette("Set2"),
        textprops={"color": "#0F172A", "fontsize": 8},
    )
    ax.set_title(
        "P7: Principales Dificultades",
        color=titulo_color,
        fontsize=10,
        fontweight="bold",
    )
  elif idx == 8 and data.get("col_escolaridad"):
    sns.pointplot(
        data=df_proc_analisis,
        x=data["col_escolaridad"],
        y="Indice_STEM",
        ax=ax,
        color="#2563EB",
    )
    ax.set_title(
        f"P8: Escolaridad vs STEM (rho={data.get('rho', '')})",
        color=titulo_color,
        fontsize=10,
        fontweight="bold",
    )
    ax.set_xticks(range(len(ax.get_xticklabels())))
    ax.set_xticklabels(
        ax.get_xticklabels(),
        rotation=30,
        ha="right",
        color="#0F172A",
        fontsize=8,
    )
  else:
    plt.close(fig)
    return None

  plt.tight_layout()
  return fig


def exportar_excel_datos_limpios(df, ruta_destino):
  wb = openpyxl.Workbook()
  ws = wb.active
  if ws is None:
    raise RuntimeError("No se pudo crear la hoja de datos procesados.")
  ws.title = "Datos_Procesados"
  ws.sheet_view.showGridLines = False

  AZUL_OSCURO = "1F4E78"
  fuente_hdr = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
  fill_hdr = PatternFill(
      start_color=AZUL_OSCURO, end_color=AZUL_OSCURO, fill_type="solid"
  )
  borde_delgado = Border(
      left=Side(style="thin", color="D9D9D9"),
      right=Side(style="thin", color="D9D9D9"),
      top=Side(style="thin", color="D9D9D9"),
      bottom=Side(style="thin", color="D9D9D9"),
  )
  align_center = Alignment(horizontal="center", vertical="center")
  align_left = Alignment(horizontal="left", vertical="center")

  cols = list(df.columns)
  for c_idx, col_name in enumerate(cols, start=1):
    cell = ws.cell(row=1, column=c_idx, value=str(col_name))
    cell.font = fuente_hdr
    cell.fill = fill_hdr
    cell.alignment = align_center
    cell.border = borde_delgado
  ws.row_dimensions[1].height = 25

  for r_idx, (_, row) in enumerate(df.iterrows(), start=2):
    for c_idx, val in enumerate(row, start=1):
      cell = ws.cell(
          row=r_idx,
          column=c_idx,
          value="" if pd.isna(val) else val,
      )
      cell.border = borde_delgado
      cell.alignment = align_left if c_idx == 1 else align_center

  for col in ws.columns:
    indice_columna = col[0].column
    if indice_columna is None:
      continue
    col_letter = get_column_letter(indice_columna)
    valores_col = [str(c.value) if c.value is not None else "" for c in col]
    max_len = max([len(v) for v in valores_col] + [0])
    ws.column_dimensions[col_letter].width = max(max_len + 4, 15)

  ws.freeze_panes = "A2"
  wb.save(ruta_destino)


def exportar_excel_reporte_con_graficas(
    res_analisis, df_proc, texto_ia, ruta_destino, carpeta_graficas=None
):
  carpeta_graficas = carpeta_graficas or CARPETA_SALIDA
  os.makedirs(carpeta_graficas, exist_ok=True)
  TITULOS_PREGUNTAS = {
      1: "P1 · Acceso y uso de tecnología",
      2: "P2 · Nivel de interés en STEM",
      3: "P3 · Ranking de aspectos STEM",
      4: "P4 · Tecnología vs. Interés STEM",
      5: "P5 · Apoyo familiar vs. Continuidad",
      6: "P6 · Interés STEM por Grado",
      7: "P7 · Factores de dificultad",
      8: "P8 · Escolaridad de padres vs. STEM",
  }

  AZUL_OSCURO = "1F4E78"
  AZUL_BANDA = "EAF1FB"
  fuente_titulo = Font(name="Segoe UI", size=14, bold=True, color=AZUL_OSCURO)
  fuente_hdr = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
  fill_hdr = PatternFill(
      start_color=AZUL_OSCURO, end_color=AZUL_OSCURO, fill_type="solid"
  )
  fill_banda = PatternFill(
      start_color=AZUL_BANDA, end_color=AZUL_BANDA, fill_type="solid"
  )
  borde_delgado = Border(
      left=Side(style="thin", color="D9D9D9"),
      right=Side(style="thin", color="D9D9D9"),
      top=Side(style="thin", color="D9D9D9"),
      bottom=Side(style="thin", color="D9D9D9"),
  )

  wb = openpyxl.Workbook()
  hoja_inicial = wb.active
  if hoja_inicial is not None:
    wb.remove(hoja_inicial)

  # Hoja Índice
  ws_idx = wb.create_sheet("Índice", 0)
  ws_idx.sheet_view.showGridLines = False
  ws_idx.column_dimensions["A"].width = 4
  ws_idx.column_dimensions["B"].width = 50
  ws_idx.cell(row=1, column=2, value="INFORME").font = Font(size=14)
  ws_idx.cell(
      row=1,
      column=3,
      value="NEXUS AI — Reporte Estadístico STEM",
  ).font = Font(name="Segoe UI", size=15, bold=True, color=AZUL_OSCURO)
  ws_idx.cell(
      row=2,
      column=3,
      value="Haz clic en cada sección para ir directo a su contenido.",
  ).font = Font(name="Segoe UI", size=10, italic=True, color="64748B")

  fila = 4
  for idx in range(1, 9):
    data = res_analisis.get(idx)
    titulo = TITULOS_PREGUNTAS.get(idx, f"P{idx}")
    celda = ws_idx.cell(row=fila, column=3, value=titulo)
    celda.font = Font(name="Segoe UI", size=11, bold=True, color="2563EB")
    if data and data.get("tabla") is not None and not data["tabla"].empty:
      celda.hyperlink = f"#'P{idx}'!A1"
    fila += 1

  fila += 1
  celda_ia = ws_idx.cell(
      row=fila, column=3, value="Interpretación y conclusiones (IA)"
  )
  celda_ia.font = Font(name="Segoe UI", size=11, bold=True, color="047857")
  celda_ia.hyperlink = "#'Interpretación_IA'!B1"

  img_temp_paths = []

  for idx in range(1, 9):
    data = res_analisis.get(idx)
    if not data or data.get("tabla") is None or data["tabla"].empty:
      continue

    df_tabla = data["tabla"]
    ws = wb.create_sheet(title=f"P{idx}")
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A4"

    ws.cell(row=1, column=1, value=TITULOS_PREGUNTAS.get(idx)).font = (
        fuente_titulo
    )
    ws.cell(row=2, column=1, value="Volver al índice").hyperlink = (
        "#'Índice'!C1"
    )
    ws.cell(row=2, column=1).font = Font(
        name="Segoe UI", size=9, italic=True, color="2563EB"
    )

    cols = list(df_tabla.columns)
    for c_idx, col_name in enumerate(cols, start=1):
      cell = ws.cell(row=3, column=c_idx, value=str(col_name))
      cell.font = fuente_hdr
      cell.fill = fill_hdr
      cell.alignment = Alignment(horizontal="center", vertical="center")
      cell.border = borde_delgado
    ws.row_dimensions[3].height = 22

    for r_offset, (_, row) in enumerate(df_tabla.iterrows()):
      r_idx = 4 + r_offset
      es_banda = r_offset % 2 == 1
      for c_idx, val in enumerate(row, start=1):
        cell = ws.cell(
            row=r_idx, column=c_idx, value="" if pd.isna(val) else val
        )
        cell.border = borde_delgado
        if es_banda:
          cell.fill = fill_banda

    fila_final = 3 + len(df_tabla)

    for col in ws.columns:
      indice_columna = col[0].column
      if indice_columna is None or indice_columna > len(cols):
        continue
      col_letter = get_column_letter(indice_columna)
      valores_col = [str(c.value) if c.value is not None else "" for c in col]
      max_len = max([len(v) for v in valores_col] + [0])
      ws.column_dimensions[col_letter].width = max(max_len + 4, 14)

    fig_pregunta = generar_figura_pregunta(idx, res_analisis, df_proc)
    if fig_pregunta:
      img_temp_path = os.path.join(carpeta_graficas, f"_temp_chart_p{idx}.png")
      fig_pregunta.savefig(img_temp_path, dpi=150, bbox_inches="tight")
      plt.close(fig_pregunta)
      img_temp_paths.append(img_temp_path)

      img = OpenpyxlImage(img_temp_path)
      img.anchor = f"A{fila_final + 2}"
      ws.add_image(img)

  # Hoja de Interpretación IA
  ws_ai = wb.create_sheet(title="Interpretación_IA")
  ws_ai.sheet_view.showGridLines = False

  ws_ai.column_dimensions["A"].width = 3
  for col_let in ["B", "C", "D", "E", "F", "G", "H"]:
    ws_ai.column_dimensions[col_let].width = 16

  ws_ai.merge_cells("B1:H1")
  title_cell = ws_ai.cell(
      row=1,
      column=2,
      value="Conclusiones y análisis ejecutivo (Gemini Plus)",
  )
  title_cell.font = Font(name="Segoe UI", size=14, bold=True, color="1F4E78")
  title_cell.alignment = Alignment(horizontal="left", vertical="center")
  ws_ai.row_dimensions[1].height = 30

  ws_ai.merge_cells("B2:C2")
  link_cell = ws_ai.cell(row=2, column=2, value="⬅ Volver al índice")
  link_cell.hyperlink = "#'Índice'!C1"
  link_cell.font = Font(
      name="Segoe UI", size=10, italic=True, color="2563EB", underline="single"
  )
  ws_ai.row_dimensions[2].height = 20

  r_actual = 4
  lineas_ia = texto_ia.split("\n")

  for linea in lineas_ia:
    linea_str = linea.strip()
    if not linea_str:
      r_actual += 1
      continue

    if linea_str.startswith("###") or linea_str.startswith("##"):
      header_text = (
          linea_str.replace("###", "")
          .replace("##", "")
          .replace("*", "")
          .strip()
      )
      ws_ai.merge_cells(
          start_row=r_actual, start_column=2, end_row=r_actual, end_column=8
      )
      cell = ws_ai.cell(row=r_actual, column=2, value=header_text)
      cell.font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
      cell.fill = PatternFill(
          start_color="1F4E78", end_color="1F4E78", fill_type="solid"
      )
      cell.alignment = Alignment(
          horizontal="left", vertical="center", indent=1
      )
      ws_ai.row_dimensions[r_actual].height = 24
      r_actual += 1
    elif linea_str.startswith("**") and ":" in linea_str:
      parts = linea_str.split(":", 1)
      key = parts[0].replace("*", "").strip()
      val = parts[1].replace("*", "").strip() if len(parts) > 1 else ""

      ws_ai.cell(row=r_actual, column=2, value=key + ":").font = Font(
          name="Segoe UI", size=10, bold=True, color="1E3A8A"
      )
      ws_ai.merge_cells(
          start_row=r_actual, start_column=3, end_row=r_actual, end_column=8
      )
      val_cell = ws_ai.cell(row=r_actual, column=3, value=val)
      val_cell.font = Font(name="Segoe UI", size=10, color="0F172A")
      val_cell.alignment = Alignment(horizontal="left", vertical="center")
      ws_ai.row_dimensions[r_actual].height = 20
      r_actual += 1
    else:
      clean_text = linea_str.replace("**", "").replace("*", "").strip()
      if clean_text.startswith("-") or clean_text.startswith("•"):
        clean_text = "• " + clean_text.lstrip("-• ").strip()

      ws_ai.merge_cells(
          start_row=r_actual, start_column=2, end_row=r_actual, end_column=8
      )
      cell = ws_ai.cell(row=r_actual, column=2, value=clean_text)
      cell.font = Font(name="Segoe UI", size=10, color="0F172A")
      cell.alignment = Alignment(
          horizontal="left", vertical="center", wrap_text=True
      )
      len_text = len(clean_text)
      ws_ai.row_dimensions[r_actual].height = max(
          22, int((len_text / 85) * 16)
      )
      r_actual += 1

  wb.save(ruta_destino)

  for p in img_temp_paths:
    if os.path.exists(p):
      os.remove(p)


def _agrupar_por_anio_respuesta(df, nombre_archivo):
  """Separa las respuestas por año usando la fecha del formulario."""
  columna_fecha = next(
      (col for col in df.columns if "fecha" in str(col).lower() and "respuesta" in str(col).lower()),
      None,
  )
  if columna_fecha is None:
    columna_fecha = next((col for col in df.columns if "fecha" in str(col).lower()), None)

  if columna_fecha is not None:
    fechas = pd.to_datetime(df[columna_fecha], errors="coerce", dayfirst=True)
    anios = fechas.dt.year
    grupos = {
        str(int(anio)): df.loc[anios == anio].copy()
        for anio in sorted(anios.dropna().unique())
    }
    if grupos:
      sin_fecha = df.loc[anios.isna()]
      if not sin_fecha.empty:
        grupos["Sin_fecha"] = sin_fecha.copy()
      return grupos

  coincidencia = re.search(r"(?<!\d)(20\d{2})(?!\d)", nombre_archivo)
  periodo = coincidencia.group(1) if coincidencia else "Sin_periodo"
  return {periodo: df.copy()}


def _exportar_calidad_por_anio(df_crudo, archivo_fuente):
  """Escribe un reporte por año, siempre a partir de las respuestas originales."""
  nombre = os.path.splitext(os.path.basename(archivo_fuente))[0]
  grupos = _agrupar_por_anio_respuesta(df_crudo, nombre)
  rutas = []
  for periodo, datos_anuales in grupos.items():
    carpeta_anual = os.path.join(CARPETA_SALIDA, periodo)
    os.makedirs(carpeta_anual, exist_ok=True)
    ruta = os.path.join(
        carpeta_anual,
        f"Reporte_Calidad_Datos_{periodo}_{nombre}.xlsx",
    )
    rutas.append(exportar_reporte_calidad(datos_anuales, ruta, periodo))
  return rutas


def _exportar_indicadores_powerbi(df_procesado, analisis, periodo, archivo_fuente, carpeta_anual):
  """Genera el PDF de KPI y DAX dentro de la carpeta del año procesado."""
  try:
    from powerbi import generar_pdf_indicadores_powerbi
  except ModuleNotFoundError as error:
    if error.name == "reportlab":
      logging.error(
          "No está instalada la dependencia reportlab. Ejecuta: "
          "python -m pip install -r requirements.txt"
      )
      return []
    raise

  nombre = os.path.splitext(os.path.basename(archivo_fuente))[0]
  ruta_pdf = os.path.join(
      carpeta_anual,
      f"Indicadores_KPI_DAX_PowerBI_{periodo}_{nombre}.pdf",
  )
  return generar_pdf_indicadores_powerbi(
      df_procesado,
      periodo,
      ruta_pdf,
      analisis=analisis,
      archivo_origen=os.path.basename(archivo_fuente),
  )


def _notificar_progreso(progreso, porcentaje, mensaje):
  if progreso is not None:
    progreso(max(0, min(100, int(round(porcentaje)))), mensaje)


def _procesar_periodo(
    df_crudo,
    periodo,
    archivo_fuente,
    preguntar_powerbi=None,
    preguntar_reporte_graficas=None,
    progreso=None,
):
  """Ejecuta y exporta un solo año para no mezclar cohortes en las salidas."""
  nombre_archivo = os.path.basename(archivo_fuente)
  carpeta_anual = os.path.join(CARPETA_SALIDA, periodo)
  os.makedirs(carpeta_anual, exist_ok=True)

  _notificar_progreso(progreso, 0, f"Iniciando el período {periodo}")
  logging.info(f"Procesando por separado el período {periodo}: {len(df_crudo)} respuestas.")
  logging.info("Normalizando y limpiando las respuestas de este año...")
  df_norm = ejecutar_normalizacion(df_crudo)
  df_limpio = limpiar_datos(df_norm) if "limpiar_datos" in globals() else df_norm
  logging.info("Normalización y limpieza completadas.")
  _notificar_progreso(progreso, 10, "Normalización y limpieza completadas")

  logging.info(f"Calculando estadística e indicadores de {periodo}...")
  res_analisis, df_proc = ejecutar_analisis_completo(df_limpio)
  logging.info("Indicadores computados correctamente.")
  _notificar_progreso(progreso, 50, "Análisis, indicadores y modelo estadístico calculados")
  analisis_local = generar_analisis_ejecutivo_local(
      df_proc, res_analisis, periodo
  )
  print(f"\n{analisis_local}\n")
  _notificar_progreso(progreso, 58, "Interpretación local preparada")

  logging.info(f"Consultando a Gemini para el análisis ejecutivo de {periodo}...")
  interpretacion_gemini = interpretar_con_gemini(res_analisis)
  respuesta_gemini = interpretacion_gemini.strip().casefold()
  errores_gemini = (
      "gemini no está configurado",
      "gemini no esta configurado",
      "falta el paquete google-genai",
      "no fue posible consultar gemini",
      "gemini rechazó la clave",
      "gemini rechazo la clave",
      "gemini alcanzó el límite",
      "gemini alcanzo el limite",
      "gemini no está disponible",
      "gemini no esta disponible",
      "gemini recibió la solicitud, pero no devolvió texto",
      "gemini recibio la solicitud, pero no devolvio texto",
  )
  if not interpretacion_gemini.strip() or any(
      marcador in respuesta_gemini for marcador in errores_gemini
  ):
    texto_interpretacion = analisis_local
    logging.warning(
        "Gemini no entregó una interpretación utilizable; se guardará el análisis local de NEXUS."
    )
  else:
    texto_interpretacion = (
        analisis_local
        + "\n\n### Comentario complementario de Gemini\n"
        + interpretacion_gemini
    )
  _notificar_progreso(progreso, 72, "Interpretación ejecutiva preparada")

  nombre_maestro = os.path.basename(
      config["archivos"].get("maestro_datos", DEFAULT_CONFIG["archivos"]["maestro_datos"])
  )
  nombre_reporte = os.path.basename(
      config["archivos"].get("reporte_graficas", DEFAULT_CONFIG["archivos"]["reporte_graficas"])
  )
  ruta_datos = os.path.join(carpeta_anual, nombre_maestro)
  ruta_reporte = os.path.join(carpeta_anual, nombre_reporte)

  logging.info(f"Guardando los datos procesados de {periodo} en: {carpeta_anual}")
  exportar_excel_datos_limpios(df_proc, ruta_datos)
  _notificar_progreso(progreso, 78, "Archivo procesado guardado")

  exportar_reporte = True
  if preguntar_reporte_graficas is not None:
    pregunta_reporte = (
        f"El análisis y las gráficas de {periodo} están listos. "
        "¿Deseas exportar el reporte estadístico en Excel con las gráficas y el análisis ejecutivo?"
    )
    exportar_reporte = preguntar_reporte_graficas(pregunta_reporte)

  if exportar_reporte:
    try:
      exportar_excel_reporte_con_graficas(
          res_analisis,
          df_proc,
          texto_interpretacion,
          ruta_reporte,
          carpeta_graficas=carpeta_anual,
      )
      logging.info(f"Reporte estadístico con gráficas guardado en: {ruta_reporte}")
    except PermissionError:
      timestamp_err = datetime.now().strftime("%Y%m%d_%H%M%S")
      ruta_alternativa = os.path.join(
          carpeta_anual,
          f"Reporte_Estadistico_Con_Graficas_{periodo}_{timestamp_err}.xlsx",
      )
      exportar_excel_reporte_con_graficas(
          res_analisis,
          df_proc,
          texto_interpretacion,
          ruta_alternativa,
          carpeta_graficas=carpeta_anual,
      )
      logging.warning(f"El reporte estaba abierto. Se guardó una copia en: {ruta_alternativa}")
  else:
    logging.info(f"Se omitió el Excel estadístico con gráficas de {periodo}.")
  _notificar_progreso(progreso, 84, "Reporte estadístico atendido")

  if preguntar_powerbi is not None:
    pregunta = (
        f"Por separado, para {periodo}: ¿Deseas exportar en PDF profesional "
        "los indicadores, KPI y medidas DAX para Power BI?"
    )
    if preguntar_powerbi(pregunta):
      ruta_pdf = _exportar_indicadores_powerbi(
          df_proc, res_analisis, periodo, archivo_fuente, carpeta_anual
      )
      if ruta_pdf:
        logging.info(f"Guía KPI y DAX para Power BI guardada en: {ruta_pdf}")
      else:
        logging.warning("No se generó el PDF de indicadores para Power BI.")
    else:
      logging.info(f"Se omitió el PDF de Power BI para {periodo}.")
  _notificar_progreso(progreso, 90, "Salida de indicadores atendida")

  try:
    guardar_conocimiento_periodo(
        df_proc,
        periodo,
        nombre_archivo,
        analisis_local,
        RUTA_MEMORIA_CONOCIMIENTO,
    )
    logging.info(
      f"Memoria local de {periodo} actualizada para consultas posteriores."
    )
  except Exception:
    logging.exception(
        f"No se pudo actualizar la memoria local del período {periodo}."
    )

  logging.info(f"Salidas de {periodo} guardadas en {carpeta_anual}.")
  _notificar_progreso(progreso, 100, f"Período {periodo} completado")


def procesar_archivo(
    archivo_fuente,
    preguntar_calidad=None,
    preguntar_powerbi=None,
    preguntar_reporte_graficas=None,
    progreso=None,
):
  nombre_archivo = os.path.basename(archivo_fuente)
  porcentaje_actual = 0

  def notificar(porcentaje, mensaje):
    nonlocal porcentaje_actual
    porcentaje_actual = max(
        porcentaje_actual,
        max(0, min(100, int(round(porcentaje)))),
    )
    _notificar_progreso(progreso, porcentaje_actual, mensaje)

  notificar(0, "Preparando ejecución")
  logging.info("=" * 65)
  logging.info(
      f"[EVENTO DETECTADO] Nuevo archivo recibido: {nombre_archivo}"
  )
  logging.info("=" * 65)

  try:
    logging.info("[1/5] Leyendo archivo de encuesta...")
    df_crudo = leer_archivo(archivo_fuente)
    logging.info(
        f"Registros cargados: {df_crudo.shape[0]} filas,"
        f" {df_crudo.shape[1]} columnas."
    )
    notificar(5, "Archivo cargado")

    logging.info("[2/5] Validando estructura del archivo...")
    validar_estructura(df_crudo)
    logging.info("Estructura básica válida.")
    notificar(10, "Estructura validada")

    grupos_anuales = _agrupar_por_anio_respuesta(df_crudo, nombre_archivo)
    periodos = ", ".join(grupos_anuales)
    notificar(15, "Respuestas organizadas por período")

    if preguntar_calidad is not None:
      pregunta = (
          f"Detecté {len(df_crudo)} respuestas del período {periodos}. "
          "¿Deseas exportar el reporte de calidad de datos?"
      )
      if preguntar_calidad(pregunta):
        rutas_calidad = _exportar_calidad_por_anio(df_crudo, archivo_fuente)
        for ruta_calidad in rutas_calidad:
          logging.info(f"Reporte de calidad guardado en: {ruta_calidad}")
      else:
        logging.info("El usuario omitió la exportación del reporte de calidad.")

    notificar(20, "Revisión de calidad atendida")
    cantidad_periodos = max(len(grupos_anuales), 1)
    for indice_periodo, (periodo, respuestas_anuales) in enumerate(grupos_anuales.items()):
      base_periodo = 20 + indice_periodo * 70 / cantidad_periodos
      peso_periodo = 70 / cantidad_periodos

      def notificar_periodo(porcentaje, mensaje):
        avance_archivo = base_periodo + peso_periodo * porcentaje / 100
        notificar(avance_archivo, f"{periodo}: {mensaje}")

      _procesar_periodo(
          respuestas_anuales,
          periodo,
          archivo_fuente,
          preguntar_powerbi=preguntar_powerbi,
          preguntar_reporte_graficas=preguntar_reporte_graficas,
          progreso=notificar_periodo,
      )

    notificar(94, "Completando el procesamiento y archivando el archivo fuente")
    ruta_historico = os.path.join(CARPETA_HISTORICO, nombre_archivo)
    if os.path.exists(ruta_historico):
      base, ext = os.path.splitext(nombre_archivo)
      timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
      ruta_historico = os.path.join(
          CARPETA_HISTORICO, f"{base}_{timestamp}{ext}"
      )
    shutil.move(archivo_fuente, ruta_historico)
    logging.info(f"Archivo original archivado en: {ruta_historico}")
    notificar(98, "Archivo original archivado")

    logging.info("Pipeline completado; cada año se procesó y guardó por separado.\n")
    notificar(100, "Ejecución completada")
    return True

  except Exception as error:
    logging.error(f"[ERROR EN EL PROCESAMIENTO]: {error}", exc_info=True)
    notificar(porcentaje_actual, "Ejecución detenida por error")
    return False


def iniciar_vigilancia(
    preguntar_calidad=None,
    preguntar_powerbi=None,
    preguntar_reporte_graficas=None,
    progreso=None,
):
  asegurar_directorios()
  logging.info("=" * 65)
  logging.info(
      "NEXUS AI - MODO VIGILANTE / AUTÓNOMO ACTIVADO (SIN SUPABASE)"
  )
  logging.info(f"Monitoreando la carpeta: '{CARPETA_ENTRADA}'")
  logging.info("=" * 65)

  extensiones_validas = (".xlsx", ".xls", ".csv")

  try:
    while True:
      if not os.path.isdir(CARPETA_ENTRADA):
        asegurar_directorios()
      if os.path.isdir(CARPETA_ENTRADA):
        archivos = [
            os.path.join(CARPETA_ENTRADA, f)
            for f in os.listdir(CARPETA_ENTRADA)
            if f.lower().endswith(extensiones_validas)
        ]
        if archivos:
          archivo_a_procesar = max(archivos, key=os.path.getctime)
          procesar_archivo(
              archivo_a_procesar,
              preguntar_calidad=preguntar_calidad,
              preguntar_powerbi=preguntar_powerbi,
              preguntar_reporte_graficas=preguntar_reporte_graficas,
              progreso=progreso,
          )
      time.sleep(INTERVALO)
  except KeyboardInterrupt:
    logging.info("Modo vigilante detenido por el usuario.")
    sys.exit(0)


if __name__ == "__main__":
  iniciar_vigilancia()
