"""Crea una guía PDF dinámica de KPI y DAX a partir del análisis STEM."""

from __future__ import annotations

import math
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import cast
from xml.sax.saxutils import escape as escape_xml

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


AZUL = colors.HexColor("#123B70")
AZUL_OSCURO = colors.HexColor("#10233F")
NARANJA = colors.HexColor("#F28C28")
GRIS = colors.HexColor("#526174")
AZUL_CLARO = colors.HexColor("#EAF1F8")


def _normalizar_nombre(valor: object) -> str:
    texto = unicodedata.normalize("NFKD", str(valor))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", texto.casefold()).strip()


def _buscar_columna(df: pd.DataFrame, *fragmentos: str) -> str | None:
    for columna in df.columns:
        nombre = _normalizar_nombre(columna)
        if all(_normalizar_nombre(parte) in nombre for parte in fragmentos):
            return str(columna)
    return None


def _numero(valor, decimales=2) -> str:
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return "No disponible"
    if math.isnan(numero) or math.isinf(numero):
        return "No disponible"
    return f"{numero:,.{decimales}f}"


def _porcentaje(numerador, denominador) -> float | None:
    if not denominador:
        return None
    return float(numerador) / float(denominador)


def _indice(df: pd.DataFrame, columna: str) -> pd.Series:
    if columna not in df.columns:
        return pd.Series(dtype="float64")
    return pd.to_numeric(df[columna], errors="coerce")


def _construir_estilos():
    base = getSampleStyleSheet()
    return {
        "titulo": ParagraphStyle(
            "NexusTitle", parent=base["Title"], fontName="Helvetica-Bold",
            fontSize=24, leading=29, textColor=AZUL_OSCURO, alignment=TA_LEFT,
            spaceAfter=8,
        ),
        "subtitulo": ParagraphStyle(
            "NexusSubtitle", parent=base["Normal"], fontName="Helvetica",
            fontSize=11, leading=15, textColor=GRIS, spaceAfter=8,
        ),
        "h1": ParagraphStyle(
            "NexusH1", parent=base["Heading1"], fontName="Helvetica-Bold",
            fontSize=15, leading=19, textColor=AZUL, spaceBefore=8, spaceAfter=8,
        ),
        "h2": ParagraphStyle(
            "NexusH2", parent=base["Heading2"], fontName="Helvetica-Bold",
            fontSize=10.5, leading=14, textColor=AZUL_OSCURO, spaceBefore=5,
            spaceAfter=4,
        ),
        "cuerpo": ParagraphStyle(
            "NexusBody", parent=base["BodyText"], fontName="Helvetica",
            fontSize=9, leading=13, textColor=AZUL_OSCURO, spaceAfter=5,
        ),
        "pequeno": ParagraphStyle(
            "NexusSmall", parent=base["BodyText"], fontName="Helvetica",
            fontSize=7.5, leading=10, textColor=GRIS,
        ),
        "codigo": ParagraphStyle(
            "NexusCode", parent=base["Code"], fontName="Courier",
            fontSize=6.8, leading=8.4, textColor=AZUL_OSCURO,
            backColor=colors.HexColor("#F3F6FA"), borderColor=colors.HexColor("#D7E0EA"),
            borderWidth=0.5, borderPadding=6, leftIndent=0, rightIndent=0,
            spaceBefore=2, spaceAfter=7,
        ),
    }


def _encabezado_pie(canvas, documento):
    canvas.saveState()
    ancho, alto = letter
    canvas.setFillColor(AZUL_OSCURO)
    canvas.rect(0, alto - 0.42 * inch, ancho, 0.42 * inch, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 9)
    canvas.drawString(documento.leftMargin, alto - 0.27 * inch, "NEXUS AI  |  INTELIGENCIA PARA DECISIONES STEM")
    canvas.setStrokeColor(colors.HexColor("#D7E0EA"))
    canvas.line(documento.leftMargin, 0.48 * inch, ancho - documento.rightMargin, 0.48 * inch)
    canvas.setFillColor(GRIS)
    canvas.setFont("Helvetica", 7.5)
    canvas.drawString(documento.leftMargin, 0.31 * inch, "Uso analítico y de planeación académica · Datos agregados")
    canvas.drawRightString(ancho - documento.rightMargin, 0.31 * inch, f"Página {documento.page}")
    canvas.restoreState()


def _tabla(datos, anchos, primera_fila=True, fondo_alterno=True):
    estilo_celda = ParagraphStyle(
        "NexusTableCell", fontName="Helvetica", fontSize=7.4,
        leading=9.2, textColor=AZUL_OSCURO,
    )
    estilo_cabecera = ParagraphStyle(
        "NexusTableHeader", fontName="Helvetica-Bold", fontSize=7.5,
        leading=9.2, textColor=colors.white,
    )
    datos_formateados = [
        [
            Paragraph(
                escape_xml(str(valor)),
                estilo_cabecera if primera_fila and indice == 0 else estilo_celda,
            )
            for valor in fila
        ]
        for indice, fila in enumerate(datos)
    ]
    tabla = Table(
        datos_formateados,
        colWidths=anchos,
        repeatRows=1 if primera_fila else 0,
        hAlign="LEFT",
    )
    comandos = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D7E0EA")),
    ]
    if primera_fila:
        comandos.extend([
            ("BACKGROUND", (0, 0), (-1, 0), AZUL),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ])
    if fondo_alterno:
        inicio = 1 if primera_fila else 0
        for fila in range(inicio, len(datos)):
            if (fila - inicio) % 2 == 1:
                comandos.append(("BACKGROUND", (0, fila), (-1, fila), AZUL_CLARO))
    tabla.setStyle(TableStyle(comandos))
    return tabla


def _obtener_hallazgos(df: pd.DataFrame, analisis: dict | None) -> list[str]:
    hallazgos = []
    factores = _buscar_columna(df, "factor", "continuidad") or _buscar_columna(df, "factor")
    if factores:
        conteos = df[factores].dropna().astype(str).str.strip().value_counts()
        if not conteos.empty:
            total = int(df[factores].notna().sum())
            top = conteos.index[0]
            share = _porcentaje(conteos.iloc[0], total)
            if share is not None:
                hallazgos.append(
                    f"El factor más frecuente es <b>{escape_xml(str(top))}</b>: {int(conteos.iloc[0])} respuestas "
                    f"({100 * share:.1f}% de respuestas con factor registrado)."
                )

    indice_stem = _indice(df, "Indice_STEM")
    if not indice_stem.empty:
        validos = indice_stem.dropna()
        if not validos.empty:
            share_alto = _porcentaje((validos >= 4).sum(), len(validos))
            share_bajo = _porcentaje((validos < 3).sum(), len(validos))
            if share_alto is not None and share_bajo is not None:
                hallazgos.append(
                    f"El índice STEM promedio es <b>{validos.mean():.2f}/5</b>; "
                    f"{100 * share_alto:.1f}% tiene índice alto (>=4) y {100 * share_bajo:.1f}% queda por debajo de 3."
                )

    items_stem = [c for c in df.columns if re.match(r"^\[T3\.\d+\]", str(c))]
    medias = {c: pd.to_numeric(df[c], errors="coerce").mean() for c in items_stem}
    medias = {c: v for c, v in medias.items() if pd.notna(v)}
    if medias:
        menor, media_menor = min(medias.items(), key=lambda item: item[1])
        etiqueta = re.sub(r"^\[T3\.\d+\]\s*", "", str(menor))
        hallazgos.append(
            f"Entre los ítems T3 disponibles, el promedio menor corresponde a "
            f"<b>{escape_xml(etiqueta)}</b> ({media_menor:.2f}/5); conviene revisar este tema en el acompañamiento."
        )

    if analisis:
        for numero, etiqueta in (
            (4, "Tecnología y STEM"),
            (5, "Apoyo familiar y visión personal"),
            (8, "Escolaridad parental y STEM"),
        ):
            resultado = analisis.get(numero, {})
            rho = resultado.get("rho")
            p = resultado.get("p_val")
            if rho is not None and p is not None:
                calificacion = "asociación estadísticamente significativa" if p < 0.05 else "sin evidencia estadística suficiente de asociación"
                hallazgos.append(
                    f"La relación {etiqueta} obtuvo rho={rho:.3f}, p={p:.4f}: {calificacion}. "
                    "Es una asociación, no demuestra causalidad."
                )
        resultado_semestre = analisis.get(6, {})
        p_semestre = resultado_semestre.get("p_val")
        h_semestre = resultado_semestre.get("h_stat")
        if p_semestre is not None and h_semestre is not None and not pd.isna(p_semestre):
            lectura = "se observan diferencias entre semestres" if p_semestre < 0.05 else "no hay evidencia estadística suficiente de diferencias entre semestres"
            hallazgos.append(
                f"Kruskal-Wallis para STEM por semestre: H={h_semestre:.3f}, "
                f"p={p_semestre:.4f}; {lectura}."
            )
        modelo = analisis.get(9, {})
        tabla_importancia = modelo.get("tabla")
        if isinstance(tabla_importancia, pd.DataFrame) and not tabla_importancia.empty:
            top = tabla_importancia.iloc[0]
            variable = escape_xml(str(top.get("Variable", "Variable no identificada")))
            importancia = top.get("Importancia_Relativa")
            if pd.notna(importancia):
                hallazgos.append(
                    f"El modelo asignó la mayor importancia relativa a <b>{variable}</b> "
                    f"({100 * float(importancia):.1f}%). Es una señal del modelo, no un efecto causal."
                )

    if not hallazgos:
        hallazgos.append(
            "No hay suficientes columnas o resultados estadísticos para formular hallazgos automáticos. "
            "El PDF conservará el catálogo DAX que pueda respaldarse con los campos detectados."
        )
    return hallazgos


def _analisis_inferencial_periodo(df: pd.DataFrame) -> dict:
    """Recalcula las pruebas del período sin volver a entrenar la red neuronal."""
    from scipy.stats import kruskal, spearmanr

    resultados = {}
    pares = [(4, "Indice_Tecnologia", "Indice_STEM")]
    apoyo = _buscar_columna(df, "t2 1", "apoyo familiar") or _buscar_columna(df, "apoyo familiar")
    if apoyo and "Indice_Vision" in df.columns:
        pares.append((5, apoyo, "Indice_Vision"))

    for numero, columna_a, columna_b in pares:
        if columna_a not in df.columns or columna_b not in df.columns:
            continue
        pares_validos = pd.DataFrame({
            "a": pd.to_numeric(df[columna_a], errors="coerce"),
            "b": pd.to_numeric(df[columna_b], errors="coerce"),
        }).dropna()
        if len(pares_validos) < 3:
            continue
        prueba = cast(tuple[float, float], spearmanr(pares_validos["a"], pares_validos["b"]))
        rho, pvalor = float(prueba[0]), float(prueba[1])
        if math.isfinite(rho) and math.isfinite(pvalor):
            resultados[numero] = {"rho": rho, "p_val": pvalor, "n": len(pares_validos)}

    if "Semestre" in df.columns and "Indice_STEM" in df.columns:
        datos = df[["Semestre", "Indice_STEM"]].copy()
        datos["Indice_STEM"] = pd.to_numeric(datos["Indice_STEM"], errors="coerce")
        grupos = [
            grupo["Indice_STEM"].dropna().to_numpy()
            for _, grupo in datos.dropna(subset=["Semestre"]).groupby("Semestre")
        ]
        grupos = [grupo for grupo in grupos if len(grupo)]
        if len(grupos) > 1:
            try:
                prueba = cast(tuple[float, float], kruskal(*grupos))
                h, pvalor = float(prueba[0]), float(prueba[1])
                if math.isfinite(h) and math.isfinite(pvalor):
                    resultados[6] = {
                        "h_stat": h,
                        "p_val": pvalor,
                        "n": sum(len(grupo) for grupo in grupos),
                    }
            except ValueError:
                pass

    col_madre = next((c for c in df.columns if _normalizar_nombre(c).startswith("t6 1 escolaridad de la madre")), None)
    col_padre = next((c for c in df.columns if _normalizar_nombre(c).startswith("t6 3 escolaridad del padre")), None)
    if col_madre and col_padre and "Indice_STEM" in df.columns:
        orden = {
            "ninguno": 0, "no se": 0, "primaria": 1, "secundaria": 2,
            "bachillerato": 3, "licenciatura": 4, "maestria": 5, "doctorado": 6,
        }
        matriz = pd.DataFrame({
            "madre": df[col_madre].map(lambda v: orden.get(_normalizar_nombre(v), float("nan"))),
            "padre": df[col_padre].map(lambda v: orden.get(_normalizar_nombre(v), float("nan"))),
            "stem": pd.to_numeric(df["Indice_STEM"], errors="coerce"),
        })
        matriz["escolaridad"] = matriz[["madre", "padre"]].max(axis=1)
        matriz = matriz[["escolaridad", "stem"]].dropna()
        if len(matriz) >= 3:
            prueba = cast(
                tuple[float, float],
                spearmanr(matriz["escolaridad"], matriz["stem"]),
            )
            rho, pvalor = float(prueba[0]), float(prueba[1])
            if math.isfinite(rho) and math.isfinite(pvalor):
                resultados[8] = {"rho": rho, "p_val": pvalor, "n": len(matriz)}
    return resultados


def _crear_medidas_dax(df: pd.DataFrame) -> list[tuple[str, str, str]]:
    medidas: list[tuple[str, str, str]] = []
    tabla = "'Datos Normalizados'"
    medidas.append(("Respuestas", "Volumen", "COUNTROWS('Datos Normalizados')"))

    edad = _buscar_columna(df, "edad")
    if edad:
        medidas.append(("Edad promedio", "Demografía", f"AVERAGE({tabla}[Edad])"))
        medidas.append(("Edad mediana", "Demografía", f"MEDIAN({tabla}[Edad])"))

    genero = _buscar_columna(df, "genero")
    if genero:
        medidas.append((
            "Participación femenina %", "Demografía",
            "DIVIDE(\n    CALCULATE(\n        [Respuestas],\n        KEEPFILTERS('Datos Normalizados'[Genero] = \"FEMENINO\")\n    ),\n    [Respuestas],\n    0\n)",
        ))

    for indice, etiqueta in (
        ("Indice_Tecnologia", "Índice Tecnología promedio"),
        ("Indice_STEM", "Índice STEM promedio"),
        ("Indice_Vision", "Índice Visión promedio"),
    ):
        if indice in df.columns:
            medidas.append((etiqueta, "Índices", f"AVERAGE({tabla}[{indice}])"))

    if "Indice_STEM" in df.columns:
        medidas.extend([
            (
                "Respuestas con interés STEM alto", "STEM",
                "CALCULATE(\n    [Respuestas],\n    KEEPFILTERS('Datos Normalizados'[Indice_STEM] >= 4)\n)",
            ),
            (
                "Interés STEM alto %", "STEM",
                "DIVIDE([Respuestas con interés STEM alto], [Respuestas], 0)",
            ),
        ])

    if "Indice_Vision" in df.columns:
        medidas.extend([
            (
                "Respuestas con visión baja", "Acompañamiento",
                "CALCULATE(\n    [Respuestas],\n    KEEPFILTERS('Datos Normalizados'[Indice_Vision] < 3)\n)",
            ),
            (
                "Visión baja %", "Acompañamiento",
                "DIVIDE([Respuestas con visión baja], [Respuestas], 0)",
            ),
        ])

    factor = _buscar_columna(df, "factor", "continuidad") or _buscar_columna(df, "factor")
    if factor:
        medidas.extend([
            (
                "Factor principal", "Continuidad",
                "VAR Factores =\n    ADDCOLUMNS(\n        VALUES('Datos Normalizados'[FactorDificultad]),\n        \"CasosFactor\", CALCULATE([Respuestas])\n    )\nVAR MaxCasos = MAXX(Factores, [CasosFactor])\nRETURN\n    CONCATENATEX(\n        FILTER(Factores, [CasosFactor] = MaxCasos),\n        'Datos Normalizados'[FactorDificultad],\n        \", \"\n    )",
            ),
            (
                "Casos del factor principal", "Continuidad",
                "VAR Factores =\n    ADDCOLUMNS(\n        VALUES('Datos Normalizados'[FactorDificultad]),\n        \"CasosFactor\", CALCULATE([Respuestas])\n    )\nRETURN MAXX(Factores, [CasosFactor])",
            ),
        ])

    apoyo = _buscar_columna(df, "t2 1", "apoyo familiar") or _buscar_columna(df, "apoyo familiar")
    if apoyo:
        medidas.append((
            "Apoyo familiar alto %", "Contexto",
            "DIVIDE(\n    CALCULATE(\n        [Respuestas],\n        KEEPFILTERS('Datos Normalizados'[ApoyoFamiliar] >= 4)\n    ),\n    [Respuestas],\n    0\n)",
        ))
    return medidas


def _estilos_tabla(story, datos, anchos, primera=True):
    story.append(_tabla(datos, anchos, primera_fila=primera))
    story.append(Spacer(1, 8))


def generar_pdf_indicadores_powerbi(
    df: pd.DataFrame,
    periodo: str,
    ruta_destino: str | Path,
    analisis: dict | None = None,
    archivo_origen: str | None = None,
) -> str:
    """Genera el catálogo anual de indicadores, KPI y DAX con métricas del período."""
    ruta = Path(ruta_destino)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    if analisis is None:
        analisis = _analisis_inferencial_periodo(df)
    estilos = _construir_estilos()
    doc = SimpleDocTemplate(
        str(ruta), pagesize=letter, rightMargin=0.58 * inch,
        leftMargin=0.58 * inch, topMargin=0.68 * inch, bottomMargin=0.65 * inch,
        title=f"Indicadores KPI y DAX Power BI STEM {periodo}",
        author="NEXUS AI",
    )
    story = []
    story.append(Spacer(1, 8))
    story.append(Paragraph("Indicadores y KPI para Power BI", estilos["titulo"]))
    story.append(Paragraph(
        f"Encuesta STEM · Período {escape_xml(str(periodo))} · Generado por NEXUS AI el {datetime.now():%d/%m/%Y}",
        estilos["subtitulo"],
    ))
    story.append(Paragraph(
        "Documento operativo generado desde las respuestas procesadas y el análisis estadístico del período. "
        "Incluye KPI, criterios de lectura, sugerencias de visualización y medidas DAX listas para adaptar al modelo.",
        estilos["cuerpo"],
    ))

    edad = _buscar_columna(df, "edad")
    genero = _buscar_columna(df, "genero")
    columna_fecha = (
        _buscar_columna(df, "fecha", "respuesta") or _buscar_columna(df, "fecha")
    )
    factor = _buscar_columna(df, "factor", "continuidad") or _buscar_columna(df, "factor")
    stem = _indice(df, "Indice_STEM").dropna()
    tecnologia = _indice(df, "Indice_Tecnologia").dropna()
    vision = _indice(df, "Indice_Vision").dropna()
    respuestas = len(df)
    factores_validos = df[factor].dropna() if factor else pd.Series(dtype="object")
    factor_top = factores_validos.astype(str).str.strip().value_counts() if not factores_validos.empty else pd.Series(dtype="int64")
    genero_norm = df[genero].astype(str).str.strip().str.casefold() if genero else pd.Series(dtype="object")
    mujeres = int(genero_norm.isin({"femenino", "mujer"}).sum()) if genero else 0

    resumen = [
        ["Indicador de referencia", "Valor en este archivo"],
        ["Respuestas del período", f"{respuestas:,}"],
        ["Edad promedio", f"{_numero(pd.to_numeric(df[edad], errors='coerce').mean())} años" if edad else "No disponible"],
        [
            "Participación femenina",
            (
                f"{100 * (mujeres / respuestas):.1f}%"
                if genero and respuestas
                else "No disponible"
            ),
        ],
        ["Índice Tecnología promedio", f"{_numero(tecnologia.mean())}/5" if not tecnologia.empty else "No disponible"],
        ["Índice STEM promedio", f"{_numero(stem.mean())}/5" if not stem.empty else "No disponible"],
        ["Índice Visión promedio", f"{_numero(vision.mean())}/5" if not vision.empty else "No disponible"],
        ["Factor más frecuente", f"{factor_top.index[0]} ({int(factor_top.iloc[0])})" if not factor_top.empty else "No disponible"],
    ]
    story.append(Paragraph("Lectura ejecutiva del archivo", estilos["h1"]))
    _estilos_tabla(story, resumen, [3.15 * inch, 3.55 * inch])

    story.append(Paragraph("Hallazgos que orientan el dashboard", estilos["h1"]))
    for hallazgo in _obtener_hallazgos(df, analisis):
        story.append(Paragraph(f"- {hallazgo}", estilos["cuerpo"]))
    story.append(Paragraph(
        "La lectura es descriptiva. Las asociaciones no prueban causalidad y el indicador de seguimiento no es una predicción de deserción.",
        estilos["pequeno"],
    ))

    story.append(PageBreak())
    story.append(Paragraph("Catálogo de KPI propuesto", estilos["h1"]))
    kpis = [
        ["KPI", "Definición", "Uso recomendado"],
        ["Respuestas", "Una fila por respuesta válida del archivo.", "Volumen; debe respetar los filtros."],
        ["Edad promedio", "Promedio de edad capturada y normalizada.", "Contexto de la población encuestada."],
        ["Participación femenina", "Respuestas con género Femenino / respuestas visibles.", "Composición por género; contrastar con segmentador."],
        ["Índice Tecnología", "Promedio del índice derivado de preguntas T1, escala 1-5.", "Acceso y uso de tecnología."],
        ["Índice STEM", "Promedio del índice derivado de preguntas T3, escala 1-5.", "Indicador central de interés STEM."],
        ["Interés STEM alto", "Índice STEM individual >=4/5.", "Porcentaje favorable; umbral explícito."],
        ["Factor principal", "Categoría con mayor número de respuestas.", "Presentar junto con casos y porcentaje."],
        ["Visión baja", "Índice de Visión individual <3/5.", "Señal descriptiva para revisar necesidades de apoyo."],
        ["Índice Visión", "Promedio del índice calculado con preguntas T5.", "Percepción de metas y futuro STEM."],
    ]
    _estilos_tabla(story, kpis, [1.35 * inch, 3.0 * inch, 2.35 * inch])
    story.append(Paragraph("Nombres que DAX espera en el modelo", estilos["h2"]))
    mapa = [
        ["Alias Power BI", "Campo identificado en el análisis"],
        ["Edad", edad or "No detectado en este archivo"],
        ["Genero", genero or "No detectado en este archivo"],
        ["FactorDificultad", factor or "No detectado en este archivo"],
        ["FechaRespuesta", columna_fecha or "No detectado en este archivo"],
        ["ApoyoFamiliar", _buscar_columna(df, "t2 1", "apoyo familiar") or _buscar_columna(df, "apoyo familiar") or "No detectado en este archivo"],
        ["Indice_Tecnologia / Indice_STEM / Indice_Vision", "Índices agregados por NEXUS"],
    ]
    _estilos_tabla(story, mapa, [2.35 * inch, 4.35 * inch])
    story.append(Paragraph(
        "En Power Query renombra los campos de origen a los alias anteriores. Los nombres detectados se incluyen aquí para que el mapeo sea verificable.",
        estilos["pequeno"],
    ))

    story.append(PageBreak())
    story.append(Paragraph("Medidas DAX listas para Power BI", estilos["h1"]))
    story.append(Paragraph(
        "Crea primero la medida Respuestas. Los nombres de las columnas de origen deben coincidir con los alias del mapeo anterior.",
        estilos["cuerpo"],
    ))
    separador_continuidad = False
    for nombre, categoria, expresion in _crear_medidas_dax(df):
        if categoria == "Continuidad" and not separador_continuidad:
            story.append(PageBreak())
            story.append(Paragraph("Medidas DAX de continuidad y contexto", estilos["h1"]))
            separador_continuidad = True
        story.append(KeepTogether([
            Paragraph(f"{nombre} <font color='#526174'>· {categoria}</font>", estilos["h2"]),
            Preformatted(f"{nombre} =\n{expresion}", estilos["codigo"]),
        ]))

    if columna_fecha:
        story.append(Paragraph("Tabla Calendario DAX", estilos["h2"]))
        dax_calendario = (
            "Calendario =\n"
            "VAR FechaMin = MINX(ALL('Datos Normalizados'), 'Datos Normalizados'[FechaRespuesta])\n"
            "VAR FechaMax = MAXX(ALL('Datos Normalizados'), 'Datos Normalizados'[FechaRespuesta])\n"
            "RETURN\n"
            "ADDCOLUMNS(\n"
            "    CALENDAR(DATE(YEAR(FechaMin), 1, 1), DATE(YEAR(FechaMax), 12, 31)),\n"
            "    \"Año\", YEAR([Date]),\n"
            "    \"Mes\", FORMAT([Date], \"MMMM\"),\n"
            "    \"MesN\", MONTH([Date]),\n"
            "    \"AñoMes\", FORMAT([Date], \"YYYY-MM\")\n"
            ")"
        )
        story.append(Preformatted(dax_calendario, estilos["codigo"]))
        story.append(Paragraph(
            "Relaciona Calendario[Date] (1) con Datos Normalizados[FechaRespuesta] (*), como tipo Fecha y con filtro unidireccional.",
            estilos["pequeno"],
        ))
    else:
        story.append(Paragraph(
            "No se detectó una columna de fecha; por eso se omite la tabla Calendario DAX.",
            estilos["pequeno"],
        ))

    story.append(PageBreak())
    story.append(Paragraph("Relación con los resultados estadísticos", estilos["h1"]))
    story.append(Paragraph(
        "NEXUS calcula Spearman para Tecnología - STEM, Apoyo familiar - Visión y Escolaridad parental - STEM; "
        "también calcula Kruskal-Wallis para STEM por semestre. El PDF muestra esos resultados cuando están disponibles en la ejecución.",
        estilos["cuerpo"],
    ))
    inferenciales = []
    if analisis:
        for numero, nombre in (
            (4, "Tecnología frente a STEM (Spearman)"),
            (5, "Apoyo familiar frente a Visión (Spearman)"),
            (6, "Índice STEM por semestre (Kruskal-Wallis)"),
            (8, "Escolaridad parental frente a STEM (Spearman)"),
        ):
            item = analisis.get(numero, {})
            estadistico = item.get("rho", item.get("h_stat"))
            pvalor = item.get("p_val")
            if estadistico is not None or pvalor is not None:
                n = str(item.get("n", "No disponible"))
                if "n" not in item:
                    if numero == 4:
                        columnas_n = [c for c in ("Indice_Tecnologia", "Indice_STEM") if c in df.columns]
                    elif numero == 5:
                        apoyo_n = _buscar_columna(df, "t2 1", "apoyo familiar") or _buscar_columna(df, "apoyo familiar")
                        columnas_n = [c for c in (apoyo_n, "Indice_Vision") if c and c in df.columns]
                    elif numero == 6:
                        columnas_n = [c for c in ("Semestre", "Indice_STEM") if c in df.columns]
                    else:
                        madre_n = next((c for c in df.columns if _normalizar_nombre(c).startswith("t6 1 escolaridad de la madre")), None)
                        padre_n = next((c for c in df.columns if _normalizar_nombre(c).startswith("t6 3 escolaridad del padre")), None)
                        columnas_n = [c for c in (madre_n, padre_n, "Indice_STEM") if c and c in df.columns]
                    if columnas_n:
                        n = str(int(df[columnas_n].dropna().shape[0]))
                inferenciales.append([nombre, _numero(estadistico, 3), _numero(pvalor, 4), n])
    if inferenciales:
        inferenciales.insert(0, ["Prueba", "Estadístico", "p-valor", "N"])
        _estilos_tabla(story, inferenciales, [3.0 * inch, 1.15 * inch, 1.15 * inch, 1.0 * inch])
    else:
        story.append(Paragraph(
            "No se recibió una tabla inferencial utilizable para esta ejecución. Las medidas descriptivas y DAX siguen disponibles.",
            estilos["cuerpo"],
        ))

    modelo = analisis.get(9, {}) if analisis else {}
    tabla_importancia = modelo.get("tabla")
    if isinstance(tabla_importancia, pd.DataFrame) and not tabla_importancia.empty:
        story.append(Paragraph("Variables con mayor importancia en la red neuronal", estilos["h2"]))
        columnas_modelo = [
            ["Variable", "Importancia relativa"],
            *[
                [str(fila.get("Variable", "")), f"{100 * float(fila.get('Importancia_Relativa', 0)):.1f}%"]
                for _, fila in tabla_importancia.head(8).iterrows()
            ],
        ]
        _estilos_tabla(story, columnas_modelo, [4.5 * inch, 2.2 * inch])
        story.append(Paragraph(
            f"MSE calculado durante entrenamiento: {_numero(modelo.get('mse'), 4)}. "
            "El modelo actual no usa un conjunto separado de prueba.",
            estilos["pequeno"],
        ))

    story.append(Paragraph("Reglas de interpretación y calidad", estilos["h1"]))
    notas = [
        "Un índice STEM alto se define aquí como >=4/5; la visión baja se define como <3/5. Son umbrales de lectura configurables, no diagnósticos institucionales.",
        "Se recomienda nombrar la tarjeta de seguimiento como 'Respuestas con visión baja'. El análisis actual no valida una predicción de abandono escolar.",
        "La importancia por gradientes de la red neuronal describe sensibilidad del modelo, no causalidad. El MSE actual se calcula en los mismos datos de entrenamiento y no equivale a precisión en datos nuevos.",
        "No se incluyen filas individuales ni correos en el PDF; se muestran agregados del período.",
        "Formato DAX usa comas como separador. Si Power BI local requiere punto y coma, sustituye los separadores en las fórmulas.",
    ]
    for nota in notas:
        story.append(Paragraph(f"- {nota}", estilos["cuerpo"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        f"Archivo analizado: {escape_xml(str(archivo_origen or 'No indicado'))} · Registros usados: {len(df):,} · "
        f"Fecha de generación: {datetime.now():%d/%m/%Y %H:%M}",
        estilos["pequeno"],
    ))

    doc.build(story, onFirstPage=_encabezado_pie, onLaterPages=_encabezado_pie)
    return str(ruta)
