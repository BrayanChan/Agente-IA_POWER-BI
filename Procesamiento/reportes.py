"""
Modulo: Reportes
Encuesta para diseno del agente de IA (nivel medio superior)

Junta los resultados de validacion.py y clasificacion.py y arma el
reporte final: tipo de problema, variable afectada, cantidad de
registros, registros afectados (numero de fila) y valores encontrados.
"""

import pandas as pd

from validacion import (
    detectar_valores_faltantes,
    detectar_duplicados,
    detectar_tipo_incorrecto,
    detectar_fuera_de_rango,
    detectar_correos_invalidos,
)
from clasificacion import detectar_opcion_multiple_no_permitida


def convertir_lista_texto(lista):
    """Convierte una lista de valores en un texto separado por comas,
    para que se pueda mostrar en una sola celda del reporte."""
    return ", ".join(str(valor) for valor in lista)


def _agregar_filas(filas_reporte, resultados, tipo_problema):
    """Agrega al reporte una fila por cada columna encontrada en
    'resultados' (salida de alguna funcion detectar_*)."""
    for col, datos in resultados.items():
        filas_reporte.append({
            "Tipo de problema": tipo_problema,
            "Variable afectada": col,
            "Cantidad de registros": datos["cantidad"],
            "Registros afectados": convertir_lista_texto(datos["registros"]),
            "Valores encontrados": convertir_lista_texto(datos["valores"]),
        })


def generar_reporte(df):
    """
    Ejecuta todas las funciones de deteccion (validacion + clasificacion)
    y genera un DataFrame con el reporte completo, ordenado por tipo de
    problema y cantidad de registros afectados.
    """
    filas_reporte = []

    _agregar_filas(filas_reporte, detectar_valores_faltantes(df), "Valores faltantes")

    duplicados = detectar_duplicados(df)
    if duplicados["cantidad"] > 0:
        filas_reporte.append({
            "Tipo de problema": "Registros duplicados",
            "Variable afectada": "(fila completa)",
            "Cantidad de registros": duplicados["cantidad"],
            "Registros afectados": convertir_lista_texto(duplicados["registros"]),
            "Valores encontrados": "Filas duplicadas",
        })

    _agregar_filas(filas_reporte, detectar_tipo_incorrecto(df), "Tipo de dato incorrecto")
    _agregar_filas(filas_reporte, detectar_fuera_de_rango(df), "Valor fuera de rango")
    _agregar_filas(filas_reporte, detectar_correos_invalidos(df), "Formato de correo invalido")
    _agregar_filas(
        filas_reporte,
        detectar_opcion_multiple_no_permitida(df),
        "Opcion multiple en pregunta de opcion unica",
    )

    reporte = pd.DataFrame(filas_reporte)

    if not reporte.empty:
        reporte = reporte.sort_values(
            by=["Tipo de problema", "Cantidad de registros"],
            ascending=[True, False],
        ).reset_index(drop=True)

    return reporte