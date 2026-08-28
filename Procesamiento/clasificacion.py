"""
Modulo: Clasificacion
Encuesta para diseno del agente de IA (nivel medio superior)

Identifica respuestas que deberian pertenecer a una sola categoria
(pregunta de opcion unica) pero que en realidad contienen varias
opciones seleccionadas al mismo tiempo. Estos casos no encajan en
ninguna categoria original tal como fue definida, por lo que requieren
reclasificarse (por ejemplo, en una categoria "Multiples factores" o
en columnas binarias independientes) antes de poder analizarse.
"""

from validacion import numero_registro
import pandas as pd


def detectar_opcion_multiple_no_permitida(df):
    """
    Detecta respuestas con mas de una opcion (separadas por comas)
    en la pregunta "factor que dificulta la continuidad de estudios",
    que fue disenada como pregunta de opcion unica.
    """
    resultados = {}

    col = (
        "1. ¿Qué factor consideras que puede dificultar más tu continuidad "
        "en estudios profesionales? (elige solo uno)\n"
    )

    if col not in df.columns:
        return resultados

    registros, valores = [], []
    for indice, valor in df[col].items():
        if pd.isna(valor):
            continue
        texto = str(valor)
        if "," in texto:
            registros.append(numero_registro(indice))
            valores.append(texto)

    if registros:
        resultados[col] = {
            "cantidad": len(registros),
            "registros": registros,
            "valores": valores,
        }

    return resultados
