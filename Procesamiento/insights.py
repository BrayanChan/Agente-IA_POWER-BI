"""Interpretación local y prudente de resultados por período STEM."""

from __future__ import annotations

import re
import unicodedata

import pandas as pd


def _normalizar_nombre(valor) -> str:
    texto = unicodedata.normalize("NFKD", str(valor))
    texto = "".join(caracter for caracter in texto if not unicodedata.combining(caracter))
    return re.sub(r"[^a-z0-9]+", " ", texto.casefold()).strip()


def _columna(df: pd.DataFrame, *partes: str):
    return next(
        (
            col for col in df.columns
            if all(_normalizar_nombre(parte) in _normalizar_nombre(col) for parte in partes)
        ),
        None,
    )


def _media(df: pd.DataFrame, nombre: str):
    if nombre not in df.columns:
        return None
    valores = pd.to_numeric(df[nombre], errors="coerce").dropna()
    return float(valores.mean()) if not valores.empty else None


def _porcentaje(numerador, denominador):
    return 100 * numerador / denominador if denominador else None


def generar_analisis_ejecutivo_local(df: pd.DataFrame, resultados: dict, periodo: str) -> str:
    """Redacta hallazgos agregados sin requerir conexión con un modelo remoto."""
    lineas = [
        f"### Lectura NEXUS del período {periodo}",
        f"**Respuestas analizadas:** {len(df):,}.",
    ]
    recomendaciones = []

    for indice, etiqueta in (
        ("Indice_Tecnologia", "Tecnología"),
        ("Indice_STEM", "STEM"),
        ("Indice_Vision", "Visión personal"),
    ):
        promedio = _media(df, indice)
        if promedio is not None:
            lineas.append(f"**Índice {etiqueta}:** {promedio:.2f}/5.")

    stem = pd.to_numeric(df.get("Indice_STEM", pd.Series(dtype="float64")), errors="coerce").dropna()
    if not stem.empty:
        alto = _porcentaje(int((stem >= 4).sum()), len(stem))
        bajo = _porcentaje(int((stem < 3).sum()), len(stem))
        if alto is not None and bajo is not None:
            lineas.append(
                f"**Distribución STEM:** {alto:.1f}% alcanza 4/5 o más; {bajo:.1f}% queda por debajo de 3/5."
            )
            if bajo >= 20:
                recomendaciones.append(
                    "Revisar por semestre y municipio dónde se concentra el índice STEM bajo antes de diseñar acciones."
                )

    factor = _columna(df, "factor", "continuidad") or _columna(df, "factor")
    if factor:
        conteos = df[factor].dropna().astype(str).str.strip().value_counts()
        if not conteos.empty:
            registrados = int(df[factor].notna().sum())
            principal = str(conteos.index[0])
            share = _porcentaje(int(conteos.iloc[0]), registrados)
            lineas.append(
                f"**Dificultad más reportada:** {principal}, {int(conteos.iloc[0])} respuestas ({share:.1f}% de las que especificaron un factor)."
            )
            recomendaciones.append(
                f"Tomar {principal} como tema prioritario para revisión con el área responsable; la encuesta identifica una necesidad, no evalúa una intervención."
            )

    vision = pd.to_numeric(df.get("Indice_Vision", pd.Series(dtype="float64")), errors="coerce").dropna()
    if not vision.empty:
        baja = _porcentaje(int((vision < 3).sum()), len(vision))
        if baja is not None:
            lineas.append(f"**Visión personal baja (<3/5):** {baja:.1f}% de respuestas válidas.")
            if baja >= 20:
                recomendaciones.append(
                    "Contrastar la visión personal baja con apoyo familiar y semestre; usarla como señal de seguimiento, no como predicción de abandono."
            )

    preguntas_stem = [col for col in df.columns if re.match(r"^\[T3\.\d+\]", str(col))]
    medias_preguntas = {
        col: pd.to_numeric(df[col], errors="coerce").mean()
        for col in preguntas_stem
    }
    medias_preguntas = {col: media for col, media in medias_preguntas.items() if pd.notna(media)}
    if medias_preguntas:
        valor_menor = min(medias_preguntas.values())
        valor_mayor = max(medias_preguntas.values())
        menores = [c for c, v in medias_preguntas.items() if abs(v - valor_menor) < 1e-9]
        mayores = [c for c, v in medias_preguntas.items() if abs(v - valor_mayor) < 1e-9]
        etiqueta_menor = [re.sub(r"^\[T3\.\d+\]\s*", "", str(c)) for c in menores]
        etiqueta_mayor = [re.sub(r"^\[T3\.\d+\]\s*", "", str(c)) for c in mayores]
        texto_mayores = ", ".join(etiqueta_mayor)
        texto_menores = ", ".join(etiqueta_menor)
        lineas.append(
            f"**Ítem STEM más alto:** {texto_mayores} ({valor_mayor:.2f}/5). "
            f"**Más bajo:** {texto_menores} ({valor_menor:.2f}/5)."
        )
        if valor_mayor > valor_menor:
            recomendaciones.append(
                f"Explorar qué experiencias ayudan en '{texto_mayores}' y si pueden orientar actividades relacionadas con '{texto_menores}'."
            )

    pruebas = (
        (4, "Tecnología y STEM", "rho"),
        (5, "Apoyo familiar y visión personal", "rho"),
        (8, "Escolaridad parental y STEM", "rho"),
    )
    for numero, nombre, estadistico in pruebas:
        prueba = resultados.get(numero, {}) if resultados else {}
        rho, pvalor = prueba.get(estadistico), prueba.get("p_val")
        if rho is None or pvalor is None or pd.isna(rho) or pd.isna(pvalor):
            continue
        nivel = "con evidencia estadística (p<0.05)" if pvalor < 0.05 else "sin evidencia estadística suficiente (p>=0.05)"
        lineas.append(
            f"**Asociación {nombre}:** rho={rho:.3f}, p={pvalor:.4f}; {nivel}. "
            "La asociación no demuestra causalidad."
        )

    semestre = resultados.get(6, {}) if resultados else {}
    h_stat, p_semestre = semestre.get("h_stat"), semestre.get("p_val")
    if h_stat is not None and p_semestre is not None and not pd.isna(p_semestre):
        lectura = "hay diferencias detectables entre semestres" if p_semestre < 0.05 else "no se detectaron diferencias suficientes entre semestres"
        lineas.append(
            f"**Comparación por semestre (Kruskal-Wallis):** H={h_stat:.3f}, p={p_semestre:.4f}; {lectura}."
        )

    modelo = resultados.get(9, {}) if resultados else {}
    importancia = modelo.get("tabla")
    if isinstance(importancia, pd.DataFrame) and not importancia.empty:
        top = importancia.iloc[0]
        variable = top.get("Variable")
        valor = top.get("Importancia_Relativa")
        if variable is not None and pd.notna(valor):
            lineas.append(
                f"**Señal del modelo neuronal:** mayor sensibilidad para {variable} ({100 * float(valor):.1f}% de importancia relativa). "
                "No representa un efecto causal ni una prueba de rendimiento en datos nuevos."
            )

    if len(df) < 30:
        lineas.append(
            "**Precaución:** la muestra del período es pequeña; interpreta diferencias y porcentajes con cautela."
        )

    if not recomendaciones:
        recomendaciones.append(
            "Mantener el seguimiento por período y revisar los resultados junto con el personal académico antes de cambiar el acompañamiento."
        )
    lineas.append("### Siguientes revisiones sugeridas")
    lineas.extend(f"- {recomendacion}" for recomendacion in recomendaciones[:4])
    return "\n".join(lineas)
