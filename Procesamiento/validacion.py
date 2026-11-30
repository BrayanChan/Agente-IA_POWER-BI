"""
Modulo: Validacion Mejorado
Encuesta para diseño del agente de IA (nivel medio superior)

Contiene el diccionario de reglas (basado en el diccionario de datos) y
las funciones que IDENTIFICAN problemas de calidad sin modificar los datos:
    - Valores faltantes
    - Registros duplicados
    - Tipos de dato incorrectos
    - Valores fuera de rango
    - Correos con formato e institución inválida
    - Detección y distribución de columnas Likert (1–5)
"""

import re
import pandas as pd

# ---------------------------------------------------------------------------
# Reglas de validación
# ---------------------------------------------------------------------------

REGLAS_VALIDACION = {
    "Edad:": {
        "tipo_esperado": "int",
        "rango": (17, 25),
    },
    "Lengua indígena especificada": {
        "tipo_esperado": "texto",
        "opciones": ["MAYA", "CH'OL", "TZELTAL", "ZAPOTECO", "NÁHUATL", "MIXTECO", "NINGUNA"],
    },
    "Semestre": {
        "tipo_esperado": "int",
        "rango": (1, 6),
    },
    "Correo electrónico institucional": {
        "tipo_esperado": "texto",
        "patron": r"^[^@\s]+@conkal\.tecnm\.mx$",
    },
    "Correo electrónico personal": {
        "tipo_esperado": "texto",
        "patron": r"^[^@\s]+@gmail\.com$",
    },
    "1. ¿Qué factor consideras que puede dificultar más tu continuidad en estudios profesionales? (elige solo uno)\n": {
        "tipo_esperado": "texto",
        "opciones": [
            "AUTOGESTIÓN",
            "ECONÓMICO",
            "FALTA DE MOTIVACIÓN",
            "FAMILIAR",
            "NINGUNO",
        ],
    },
}

RANGO_LIKERT = (1, 5)

# ---------------------------------------------------------------------------
# Funciones auxiliares
# ---------------------------------------------------------------------------

def numero_registro(indice):
    """Convierte índice de pandas en número de fila tipo Excel/CSV."""
    return indice + 2

def _extraer_entero(valor):
    """Extrae un entero de cadenas como '56 años', '18' o números flotantes."""
    if pd.isna(valor):
        return None
    coincidencia = re.search(r"\d+", str(valor).strip())
    if coincidencia:
        return int(coincidencia.group())
    return None

def _es_entero_valido(valor):
    """Comprueba si un valor contiene o se puede interpretar como entero."""
    return _extraer_entero(valor) is not None

# ---------------------------------------------------------------------------
# Detección de columnas Likert
# ---------------------------------------------------------------------------

def identificar_columnas_likert(df, rango=(1, 5), umbral=0.8):
    columnas_likert = []
    for col in df.columns:
        valores = df[col].dropna().astype(str).str.strip()
        if valores.empty:
            continue
        validos = 0
        for v in valores:
            num = _extraer_entero(v)
            if num is not None and rango[0] <= num <= rango[1]:
                validos += 1
        if validos / len(valores) >= umbral:
            columnas_likert.append(col)
    return columnas_likert

# ---------------------------------------------------------------------------
# Detecciones de Calidad de Datos
# ---------------------------------------------------------------------------

def detectar_valores_faltantes(df):
    resultados = {}
    for col in df.columns:
        filas = df.index[df[col].isna()].tolist()
        if filas:
            resultados[col] = {
                "cantidad": len(filas),
                "registros": [numero_registro(f) for f in filas],
                "valores": ["Vacío" for _ in filas],
            }
    return resultados


def detectar_duplicados(df):
    duplicados = df.duplicated(keep=False)
    filas = df.index[duplicados].tolist()
    return {
        "cantidad": len(filas),
        "registros": [numero_registro(f) for f in filas],
    }


def detectar_tipo_incorrecto(df):
    resultados = {}
    columnas_numericas = []
    if "Edad" in df.columns:
        columnas_numericas.append("Edad")
    columnas_numericas += identificar_columnas_likert(df)

    for col in columnas_numericas:
        registros, valores = [], []
        for indice, valor in df[col].items():
            if pd.isna(valor):
                continue
            if not _es_entero_valido(valor):
                registros.append(numero_registro(indice))
                valores.append(str(valor))
        if registros:
            resultados[col] = {
                "cantidad": len(registros),
                "registros": registros,
                "valores": valores,
            }
    return resultados


def detectar_fuera_de_rango(df):
    resultados = {}
    
    # 1. Validación de Semestre
    if "Semestre" in df.columns:
        rango = REGLAS_VALIDACION["Semestre"]["rango"]
        registros, valores = [], []
        for indice, valor in df["Semestre"].items():
            if pd.isna(valor):
                continue
            numero = _extraer_entero(valor)
            if numero is not None and not (rango[0] <= numero <= rango[1]):
                registros.append(numero_registro(indice))
                valores.append(str(valor))
        if registros:
            resultados["Semestre"] = {
                "cantidad": len(registros),
                "registros": registros,
                "valores": valores,
            }

    # 2. Validación de Likert (excluyendo columnas con reglas explícitas)
    columnas_likert = [c for c in identificar_columnas_likert(df) if c not in ["Edad:", "Semestre"]]
    for col in columnas_likert:
        registros, valores = [], []
        for indice, valor in df[col].items():
            if pd.isna(valor):
                continue
            numero = _extraer_entero(valor)
            if numero is not None and not (RANGO_LIKERT[0] <= numero <= RANGO_LIKERT[1]):
                registros.append(numero_registro(indice))
                valores.append(str(valor))
        if registros:
            resultados[col] = {
                "cantidad": len(registros),
                "registros": registros,
                "valores": valores,
            }
            
    return resultados

def detectar_correos_invalidos(df):
    resultados = {}
    for col in ["Correo electrónico institucional", "Correo electrónico personal"]:
        if col not in df.columns:
            continue
        
        patron = REGLAS_VALIDACION[col]["patron"]
        registros, valores = [], []
        
        for indice, valor in df[col].items():
            if pd.isna(valor):
                continue
            texto = str(valor).strip().lower().replace(",", ".")
            if not re.match(patron, texto):
                registros.append(numero_registro(indice))
                valores.append(str(valor))
                
        if registros:
            resultados[col] = {
                "cantidad": len(registros),
                "registros": registros,
                "valores": valores,
            }
    return resultados


def resumen_likert(df):
    resumen = {}
    for col in identificar_columnas_likert(df):
        valores = df[col].dropna().apply(_extraer_entero).dropna()
        distribucion = valores.value_counts().to_dict()
        fuera_rango = valores[(valores < RANGO_LIKERT[0]) | (valores > RANGO_LIKERT[1])]
        resumen[col] = {
            "vacíos": df[col].isna().sum(),
            "fuera_de_rango": len(fuera_rango),
            "distribución": distribucion,
        }
    return resumen

def validar_estructura(df):
    """Valida que la estructura básica del DataFrame cumpla con los requisitos mínimos."""
    if df is None or df.empty:
        raise ValueError("❌ [ERROR] El archivo de datos está vacío o no se pudo leer correctamente.")
    
    # Opcional: puedes verificar que existan columnas clave o simplemente retornar True
    return True