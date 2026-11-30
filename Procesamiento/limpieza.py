"""
Módulo: Limpieza
Encuesta para diseño del agente de IA (nivel medio superior)
"""

import re
import pandas as pd


def identificar_columnas_texto(df):
    """Identifica las columnas de tipo texto/cadena en el DataFrame."""
    return df.select_dtypes(include=["object", "string"]).columns.tolist()


def homogeneizar_textos_mayusculas(df):
    """
    Identifica columnas de texto, elimina espacios innecesarios al inicio/final 
    y convierte todos los valores de texto a MAYÚSCULAS.
    """
    df_limpio = df.copy()
    cols_texto = identificar_columnas_texto(df_limpio)

    for col in cols_texto:
        df_limpio[col] = df_limpio[col].apply(
            lambda x: re.sub(r"\s+", " ", str(x).strip().upper()) if pd.notna(x) else x
        )

    return df_limpio


def extraer_edad_de_texto(valor):
    """Extrae un entero de textos como '18 años'."""
    if pd.isna(valor):
        return None
    coincidencia = re.search(r"\d+", str(valor))
    return int(coincidencia.group()) if coincidencia else None

def limpiar_datos(df):
    """Función principal de limpieza que homogeneiza textos y limpia registros vacíos."""
    if df is None:
        return None
    df_limpio = df.copy()
    
    # Aplicar la homogeneización en mayúsculas que ya tienes definida
    df_limpio = homogeneizar_textos_mayusculas(df_limpio)
    
    # Eliminar filas que estén completamente vacías si las hay
    df_limpio = df_limpio.dropna(how="all")
    
    return df_limpio