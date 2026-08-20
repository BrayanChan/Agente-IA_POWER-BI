"""
Modulo: Carga de datos (Entrada)
Encuesta para diseno del agente de IA (nivel medio superior)

Contiene la funcion encargada de leer el archivo CSV o Excel exportado
de Google Forms y convertirlo en un DataFrame de pandas, listo para que
el resto de los modulos (exploracion, validacion, clasificacion,
reportes) lo utilicen.
"""

import os
import pandas as pd


def leer_archivo(ruta):
    """
    Lee un archivo CSV, XLSX o XLS y devuelve un DataFrame.
    """
    extension = os.path.splitext(ruta)[1].lower()

    if extension == ".csv":
        df = pd.read_csv(ruta)

    elif extension in (".xlsx", ".xls"):
        df = pd.read_excel(ruta)

    else:
        raise ValueError(
            f"Formato de archivo no soportado: {extension}"
        )

    return df