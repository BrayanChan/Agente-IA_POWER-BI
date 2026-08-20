"""
Modulo: Limpieza
Encuesta para diseno del agente de IA (nivel medio superior)

IMPORTANTE: el programa actual solo IDENTIFICA problemas (ver
validacion.py) y los reporta (ver reportes.py); todavia no corrige
ningun dato automaticamente. Este modulo queda preparado con funciones
base de limpieza para cuando decidan dar ese siguiente paso, tomando
como referencia los ejemplos ya documentados (correos con coma en vez
de punto, edades escritas como "90 años", etc.). Ninguna de estas
funciones se llama todavia desde main.py.
"""


def limpiar_texto(valor):
    """Quita espacios sobrantes al inicio/fin de un texto."""
    if valor is None:
        return valor
    return str(valor).strip()


def corregir_correo_basico(valor):
    """
    Corrige errores tipograficos simples y comunes en un correo:
    coma en vez de punto, y espacios sobrantes.
    No corrige correos sin "@" ni con demasiados simbolos invalidos;
    esos casos deben marcarse para revision manual.
    """
    if valor is None:
        return valor

    texto = str(valor).strip()
    texto = texto.replace(",", ".")
    return texto


def extraer_edad_de_texto(valor):
    """
    Intenta extraer un numero entero de un texto como "90 años" o
    "20 años". Devuelve None si no se encuentra ningun numero.
    """
    import re

    texto = str(valor)
    coincidencia = re.search(r"-?\d+", texto)
    if coincidencia:
        return int(coincidencia.group())
    return None