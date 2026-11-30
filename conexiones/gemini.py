"""Acceso opcional a Gemini para el backend de consola de NEXUS."""

import os
import time


MODELO_GEMINI = "gemini-3.8-flash"
MODELO_GEMINI_CHAT = "gemini-3.5-flash-lite"
TIEMPO_LIMITE_CHAT_MS = 45_000
INTENTOS_GEMINI = 5


def _mensaje_error_gemini(error: Exception) -> str:
    detalle = str(error).upper()
    if "404" in detalle or "NOT_FOUND" in detalle:
        return f"El modelo {MODELO_GEMINI} no está disponible para esta clave."
    if any(codigo in detalle for codigo in ("401", "403", "UNAUTHENTICATED", "PERMISSION_DENIED")):
        return "Gemini rechazó la clave o los permisos. Revisa la configuración."
    if "429" in detalle or "RESOURCE_EXHAUSTED" in detalle:
        return "Gemini alcanzó el límite de solicitudes o cuota."
    if "TIMEOUT" in detalle or "TIMED OUT" in detalle or "DEADLINE EXCEEDED" in detalle:
        return "Gemini tardó demasiado en responder. Prueba otra vez; la respuesta local sigue disponible."
    if any(codigo in detalle for codigo in ("503", "UNAVAILABLE", "SERVICE_UNAVAILABLE")):
        return "Gemini no está disponible temporalmente (503). Espera un momento y vuelve a intentarlo."
    return "No fue posible consultar Gemini. Revisa la conexión y app.log."


def obtener_api_key() -> str:
    """Lee la credencial del entorno; el repositorio nunca guarda la clave."""
    return (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()


def consultar_agente_gemini(
    prompt: str,
    modelo: str | None = None,
    timeout_ms: int | None = None,
) -> str:
    """Consulta Gemini si existe clave y SDK; el pipeline funciona sin ellos."""
    if not isinstance(prompt, str) or not prompt.strip():
        return "La consulta está vacía. Escribe una pregunta."

    api_key = obtener_api_key()
    if not api_key:
        return (
            "Gemini no está configurado. Define GEMINI_API_KEY en el entorno; "
            "el procesamiento local sigue disponible."
        )

    try:
        from google import genai

        if timeout_ms is not None:
            cliente = genai.Client(
                api_key=api_key,
                http_options={"timeout": timeout_ms},
            )
        else:
            cliente = genai.Client(api_key=api_key)
        for intento in range(INTENTOS_GEMINI):
            try:
                respuesta = cliente.models.generate_content(
                    model=modelo or MODELO_GEMINI,
                    contents=prompt.strip(),
                )
                if respuesta and respuesta.text:
                    return respuesta.text.strip()
                return "Gemini recibió la solicitud, pero no devolvió texto."
            except Exception as error:
                detalle = str(error).upper()
                es_temporal = any(
                    codigo in detalle
                    for codigo in ("503", "UNAVAILABLE", "SERVICE_UNAVAILABLE")
                )
                if es_temporal and intento < INTENTOS_GEMINI - 1:
                    time.sleep(2**intento)
                    continue
                return _mensaje_error_gemini(error)
        return "Gemini no está disponible temporalmente después de varios intentos."
    except ImportError:
        return "Falta el paquete google-genai. Instala las dependencias del backend."
    except Exception as error:
        return _mensaje_error_gemini(error)


def consultar_json_gemini(prompt: str, esquema: dict) -> str:
    """Solicita JSON estructurado a Gemini con los reintentos existentes."""
    if not isinstance(prompt, str) or not prompt.strip():
        return "La consulta está vacía. Escribe una pregunta."

    api_key = obtener_api_key()
    if not api_key:
        return (
            "Gemini no está configurado. Define GEMINI_API_KEY en el entorno; "
            "el procesamiento local sigue disponible."
        )

    try:
        from google import genai

        cliente = genai.Client(api_key=api_key)
        for intento in range(INTENTOS_GEMINI):
            try:
                respuesta = cliente.models.generate_content(
                    model=MODELO_GEMINI,
                    contents=prompt.strip(),
                    config={
                        "response_mime_type": "application/json",
                        "response_schema": esquema,
                    },
                )
                if respuesta and respuesta.text:
                    return respuesta.text.strip()
                return "Gemini recibió la solicitud, pero no devolvió JSON."
            except Exception as error:
                detalle = str(error).upper()
                es_temporal = any(
                    codigo in detalle
                    for codigo in ("503", "UNAVAILABLE", "SERVICE_UNAVAILABLE")
                )
                if es_temporal and intento < INTENTOS_GEMINI - 1:
                    time.sleep(2**intento)
                    continue
                return _mensaje_error_gemini(error)
        return "Gemini no está disponible temporalmente después de varios intentos."
    except ImportError:
        return "Falta el paquete google-genai. Instala las dependencias del backend."
    except Exception as error:
        return _mensaje_error_gemini(error)


def interpretar_con_gemini(resultados: dict) -> str:
    """Resume resultados estadísticos sin inventar cifras."""
    return consultar_nexus_ia(
        resultados,
        "No se ejecutó una red neuronal separada por el orquestador.",
        "Redacta una interpretación ejecutiva de los resultados disponibles.",
    )


def consultar_nexus_ia(
    resumen_estadistico,
    resultados_red_neuronal,
    pregunta_usuario,
) -> str:
    prompt = f"""
Eres NEXUS AI, un asistente de análisis de datos STEM.
Responde en español, de forma clara y concisa, usando únicamente los resultados proporcionados.
No inventes cifras ni relaciones causales. Distingue asociación de causalidad.
Si falta información, dilo explícitamente.

RESULTADOS ESTADÍSTICOS:
{resumen_estadistico}

RESULTADOS PREDICTIVOS:
{resultados_red_neuronal}

SOLICITUD:
{pregunta_usuario}
"""
    return consultar_agente_gemini(prompt)


def probar_conexion_gemini() -> str:
    return consultar_agente_gemini("Responde únicamente: Conexión con Gemini establecida.")
