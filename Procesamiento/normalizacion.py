"""
Modulo: Normalizacion
Encuesta para diseno del agente de IA (nivel medio superior)

IMPORTANTE: al igual que limpieza.py, este modulo todavia no se llama
desde main.py; queda preparado con funciones base para unificar
distintas formas de escribir un mismo valor (por ejemplo, las once
variantes de "Yucatán" encontradas en entidad_federativa, o
"Administracion"/"administración" en especialidad).
"""


def normalizar_entidad_federativa(valor, catalogo=None):
    """
    Normaliza el campo entidad_federativa: si el texto contiene
    "Yucat" (con o sin acento, con digitos o texto pegado), lo
    convierte al valor estandar "Yucatán". Se puede ampliar pasando
    un catalogo con mas reglas {fragmento_a_buscar: valor_estandar}.
    """
    if valor is None:
        return valor

    texto = str(valor)

    reglas = catalogo or {
        "yucat": "Yucatán",
    }

    texto_minusculas = texto.lower()
    for fragmento, estandar in reglas.items():
        if fragmento in texto_minusculas:
            return estandar

    return texto.strip()


def normalizar_texto_categorico(valor):
    """
    Normaliza mayusculas/minusculas y espacios de un valor categorico
    de texto libre (por ejemplo, especialidad o bachillerato de
    procedencia), para que "Administracion", "administración" y
    "Administración" se puedan agrupar bajo un mismo valor.
    """
    if valor is None:
        return valor

    texto = str(valor).strip()
    return texto.title()