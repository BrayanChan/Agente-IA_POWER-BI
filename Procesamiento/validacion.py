"""
Modulo: Validacion
Encuesta para diseno del agente de IA (nivel medio superior)

Contiene el diccionario de reglas (basado en el diccionario de datos) y
las funciones que IDENTIFICAN problemas de calidad, sin corregirlos
todavia (la correccion es tarea de limpieza.py y normalizacion.py):

    - Valores faltantes
    - Registros duplicados
    - Tipos de dato incorrectos
    - Valores fuera de rango
    - Correos con formato invalido

Cada funcion de deteccion devuelve, por columna afectada, la cantidad
de registros, el numero de fila donde aparecen (tal como se veria en
Excel/CSV) y el valor encontrado.
"""

import re
import pandas as pd


# ---------------------------------------------------------------------------
# Reglas de validacion (basadas en el diccionario de datos)
# ---------------------------------------------------------------------------

REGLAS_VALIDACION = {

    "Edad:": {
        "tipo_esperado": "int",
        "rango": (14, 18),
    },

    "Correo electrónico institucional": {
        "tipo_esperado": "texto",
        "patron": r"^[^@\s]+@[^@\s]+\.[a-zA-Z]{2,}$",
    },

    "Correo electrónico personal": {
        "tipo_esperado": "texto",
        "patron": r"^[^@\s]+@[^@\s]+\.[a-zA-Z]{2,}$",
    },

    "1. ¿Qué factor consideras que puede dificultar más tu continuidad en "
    "estudios profesionales? (elige solo uno)\n": {
        "tipo_esperado": "texto",
        "opciones": [
            "Autogestión",
            "Económico",
            "Falta de motivación",
            "Familiar",
            "Ninguno",
        ],
    },
}

# Todas las columnas de escala Likert (1 a 5) empiezan con "Tema " en
# este formulario, por lo que se detectan automaticamente por prefijo.
PREFIJO_COLUMNAS_LIKERT = "Tema "
RANGO_LIKERT = (1, 5)


# ---------------------------------------------------------------------------
# Funciones auxiliares
# ---------------------------------------------------------------------------

def numero_registro(indice):
    """
    Convierte el indice de pandas (que empieza en 0) en el numero de
    fila tal como se veria en Excel/CSV (donde la fila 1 es el
    encabezado y el primer registro de datos es la fila 2).
    """
    return indice + 2


def _es_entero_valido(valor):
    """
    Comprueba si un valor realmente es un entero (18, "18", "18.0" son
    validos; 18.5, "18.5" o "abc" no lo son).
    """
    if pd.isna(valor):
        return False

    texto = str(valor).strip()

    try:
        numero = float(texto)
        return numero.is_integer()
    except (ValueError, TypeError):
        return False


def _obtener_numero_entero(valor):
    """Convierte un valor ya validado como entero valido a tipo int."""
    return int(float(str(valor).strip()))


# ---------------------------------------------------------------------------
# 1) Valores faltantes
# ---------------------------------------------------------------------------

def detectar_valores_faltantes(df):
    """Detecta valores faltantes en cualquier columna del DataFrame."""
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


# ---------------------------------------------------------------------------
# 2) Registros duplicados
# ---------------------------------------------------------------------------

def detectar_duplicados(df):
    """Detecta todas las filas que forman parte de registros duplicados
    (considera duplicado tanto al original como a su(s) copia(s))."""
    duplicados = df.duplicated(keep=False)
    filas = df.index[duplicados].tolist()

    return {
        "cantidad": len(filas),
        "registros": [numero_registro(f) for f in filas],
    }


# ---------------------------------------------------------------------------
# 3) Tipos de dato incorrectos
# ---------------------------------------------------------------------------

def detectar_tipo_incorrecto(df):
    """Detecta valores que no son un entero valido en las columnas
    numericas del diccionario de datos (Edad y escalas Likert)."""
    resultados = {}

    columnas_numericas = []
    if "Edad:" in df.columns:
        columnas_numericas.append("Edad:")
    columnas_numericas += [
        col for col in df.columns if col.startswith(PREFIJO_COLUMNAS_LIKERT)
    ]

    for col in columnas_numericas:
        registros, valores = [], []

        for indice, valor in df[col].items():
            if pd.isna(valor):
                continue  # los vacios se reportan aparte, como faltantes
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


# ---------------------------------------------------------------------------
# 4) Valores fuera de rango
# ---------------------------------------------------------------------------

def detectar_fuera_de_rango(df):
    """Detecta valores numericos validos que caen fuera del rango
    permitido por el diccionario de datos (Edad: 14-18, Likert: 1-5)."""
    resultados = {}

    # --- Edad ---
    col_edad = "Edad:"
    if col_edad in df.columns:
        rango = REGLAS_VALIDACION[col_edad]["rango"]
        registros, valores = [], []

        for indice, valor in df[col_edad].items():
            if pd.isna(valor) or not _es_entero_valido(valor):
                continue  # ya reportados como faltantes o tipo incorrecto
            numero = _obtener_numero_entero(valor)
            if not (rango[0] <= numero <= rango[1]):
                registros.append(numero_registro(indice))
                valores.append(str(valor))

        if registros:
            resultados[col_edad] = {
                "cantidad": len(registros),
                "registros": registros,
                "valores": valores,
            }

    # --- Escalas Likert ---
    for col in df.columns:
        if not col.startswith(PREFIJO_COLUMNAS_LIKERT):
            continue

        registros, valores = [], []
        for indice, valor in df[col].items():
            if pd.isna(valor) or not _es_entero_valido(valor):
                continue
            numero = _obtener_numero_entero(valor)
            if not (RANGO_LIKERT[0] <= numero <= RANGO_LIKERT[1]):
                registros.append(numero_registro(indice))
                valores.append(str(valor))

        if registros:
            resultados[col] = {
                "cantidad": len(registros),
                "registros": registros,
                "valores": valores,
            }

    return resultados


# ---------------------------------------------------------------------------
# 5) Correos con formato invalido
# ---------------------------------------------------------------------------

def detectar_correos_invalidos(df):
    """Detecta correos electronicos que no cumplen el patron basico
    usuario@dominio.extension."""
    resultados = {}
    patron = REGLAS_VALIDACION["Correo electrónico institucional"]["patron"]

    for col in ["Correo electrónico institucional", "Correo electrónico personal"]:
        if col not in df.columns:
            continue

        registros, valores = [], []
        for indice, valor in df[col].items():
            if pd.isna(valor):
                continue
            texto = str(valor).strip()
            if not re.match(patron, texto):
                registros.append(numero_registro(indice))
                valores.append(texto)

        if registros:
            resultados[col] = {
                "cantidad": len(registros),
                "registros": registros,
                "valores": valores,
            }

    return resultados