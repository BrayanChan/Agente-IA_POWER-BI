"""Memoria agregada por año para consultas posteriores del chat NEXUS."""

from __future__ import annotations

import json
import os
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


_CAMPOS_PRIVADOS = (
    "correo", "email", "e mail", "nombre", "apellido", "matricula",
    "telefono", "celular", "cuenta", "identificador", "folio", "response id",
)
_CAMPOS_ABIERTOS = (
    "especifique", "indica cual", "indique cual", "describe", "comentario",
    "observacion", "escribe", "por que", "cual otra", "otra lengua",
)
_PALABRAS_COMUNES = {
    "que", "cual", "cuales", "como", "cuanto", "cuantos", "cuantas",
    "del", "para", "por", "con", "una", "uno", "sobre", "promedio",
    "media", "resultado", "datos", "respuesta", "respuestas", "periodo",
    "ano", "analisis", "muestra", "dime", "explica", "indica",
}


def normalizar_texto(valor: object) -> str:
    texto = unicodedata.normalize("NFKD", str(valor))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", texto.casefold()).strip()


def _campo_privado(nombre: str) -> bool:
    normalizado = normalizar_texto(nombre)
    return bool(re.search(r"\bid\b", normalizado)) or any(
        palabra in normalizado for palabra in _CAMPOS_PRIVADOS
    )


def _campo_abierto(nombre: str) -> bool:
    normalizado = normalizar_texto(nombre)
    return any(palabra in normalizado for palabra in _CAMPOS_ABIERTOS)


def _resumir_columna(serie: pd.Series, nombre: str) -> dict | None:
    if _campo_privado(nombre) or "fecha de respuesta" in normalizar_texto(nombre):
        return None

    valores = serie.dropna()
    if valores.empty:
        return {"tipo": "vacia", "n": 0}

    numericos = pd.to_numeric(valores, errors="coerce")
    proporcion_numerica = float(numericos.notna().mean())
    if proporcion_numerica >= 0.9:
        numericos = numericos.dropna()
        resumen = {
            "tipo": "numerica",
            "n": int(numericos.size),
            "media": round(float(numericos.mean()), 4),
            "mediana": round(float(numericos.median()), 4),
            "minimo": round(float(numericos.min()), 4),
            "maximo": round(float(numericos.max()), 4),
        }
        frecuencias = numericos.value_counts().sort_index()
        if len(frecuencias) <= 12:
            resumen["frecuencias"] = [
                {"valor": float(valor), "n": int(cantidad)} # type: ignore
                for valor, cantidad in frecuencias.items()
            ]
        return resumen

    textos = valores.astype(str).str.strip()
    conteos = textos.value_counts()
    cantidad_distintos = int(conteos.size)
    resumen = {
        "tipo": "categorica",
        "n": int(textos.size),
        "categorias_distintas": cantidad_distintos,
    }
    # No guardar respuestas abiertas ni valores de alta cardinalidad, que pueden
    # contener identificadores aunque el encabezado no los revele.
    if _campo_abierto(nombre) or cantidad_distintos > 30:
        return resumen

    resumen["frecuencias"] = [
        {"valor": str(valor)[:100], "n": int(cantidad)}
        for valor, cantidad in conteos.head(30).items()
    ]
    return resumen


def _leer_memoria(ruta_memoria: str | Path) -> dict:
    ruta = Path(ruta_memoria)
    if not ruta.exists():
        return {"version": 1, "periodos": {}}
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        if isinstance(datos, dict) and isinstance(datos.get("periodos"), dict):
            return datos
    except (OSError, json.JSONDecodeError):
        pass
    return {"version": 1, "periodos": {}}


def guardar_conocimiento_periodo(
    df: pd.DataFrame,
    periodo: str,
    archivo_origen: str,
    analisis_local: str,
    ruta_memoria: str | Path,
) -> None:
    """Guarda estadísticas agregadas del período; nunca guarda filas originales."""
    columnas = {}
    for columna in df.columns:
        resumen = _resumir_columna(df[columna], str(columna))
        if resumen is not None:
            columnas[str(columna)] = resumen

    memoria = _leer_memoria(ruta_memoria)
    memoria["periodos"][str(periodo)] = {
        "periodo": str(periodo),
        "archivo_origen": Path(archivo_origen).name,
        "actualizado_utc": datetime.now(timezone.utc).isoformat(),
        "respuestas": int(len(df)),
        "analisis_ejecutivo": str(analisis_local),
        "variables": columnas,
    }

    ruta = Path(ruta_memoria)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(ruta.suffix + ".tmp")
    temporal.write_text(
        json.dumps(memoria, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    os.replace(temporal, ruta)


def obtener_periodos_conocidos(ruta_memoria: str | Path) -> list[str]:
    return sorted(_leer_memoria(ruta_memoria)["periodos"].keys())


def sincronizar_memoria_desde_salidas(
    carpeta_salida: str | Path,
    nombre_archivo_procesado: str,
    ruta_memoria: str | Path,
) -> list[str]:
    """Indexa una vez los Excel limpios ya existentes, sin abrir respuestas crudas."""
    carpeta = Path(carpeta_salida)
    if not carpeta.is_dir():
        return []

    memoria = _leer_memoria(ruta_memoria)
    sincronizados = []
    for carpeta_periodo in sorted(carpeta.iterdir()):
        if not carpeta_periodo.is_dir() or not re.fullmatch(r"(?:19|20)\d{2}", carpeta_periodo.name):
            continue
        archivo = carpeta_periodo / Path(nombre_archivo_procesado).name
        if not archivo.is_file():
            continue

        conocimiento_previo = memoria["periodos"].get(carpeta_periodo.name, {})
        fecha_previa = conocimiento_previo.get("actualizado_utc")
        if fecha_previa:
            try:
                marca_previa = datetime.fromisoformat(fecha_previa.replace("Z", "+00:00")).timestamp()
                if archivo.stat().st_mtime <= marca_previa:
                    continue
            except (ValueError, OSError):
                pass

        try:
            df = pd.read_excel(archivo)
            if df.empty:
                continue
            try:
                from insights import generar_analisis_ejecutivo_local

                resumen = generar_analisis_ejecutivo_local(df, {}, carpeta_periodo.name)
            except ImportError:
                resumen = f"Respuestas procesadas: {len(df)}."
            guardar_conocimiento_periodo(
                df,
                carpeta_periodo.name,
                archivo.name,
                resumen,
                ruta_memoria,
            )
            sincronizados.append(carpeta_periodo.name)
            memoria = _leer_memoria(ruta_memoria)
        except Exception:
            # La falta de una salida indexable no debe impedir abrir el agente.
            continue
    return sincronizados


def _seleccionar_periodos(pregunta: str, periodos: dict | None) -> list[tuple[str, dict]]:
    if not isinstance(periodos, dict):
        return []

    anios = re.findall(r"\b(?:19|20)\d{2}\b", pregunta)
    elegidos = []
    for anio in anios:
        datos = periodos.get(anio)
        if isinstance(datos, dict):
            elegidos.append((anio, datos))
    if elegidos:
        return elegidos

    return [
        (anio, datos)
        for anio, datos in periodos.items()
        if isinstance(datos, dict)
    ]


def _obtener_variable(variables: dict, contiene: tuple[str, ...]) -> tuple[str, dict] | None:
    for nombre, resumen in variables.items():
        normalizado = normalizar_texto(nombre)
        if all(palabra in normalizado for palabra in contiene):
            return nombre, resumen
    return None


def _formatear_frecuencias(resumen: dict, maximo: int = 8) -> str:
    frecuencias = resumen.get("frecuencias", [])
    if not frecuencias:
        return "No guardé categorías detalladas para esa variable."
    total = resumen.get("n", 0) or 1
    return "; ".join(
        f"{fila['valor']}: {fila['n']} ({100 * fila['n'] / total:.1f}%)"
        for fila in frecuencias[:maximo]
    )


def _respuesta_variable(nombre: str, resumen: dict) -> str:
    if resumen.get("tipo") == "numerica":
        return (
            f"{nombre}: promedio {resumen['media']:.2f}, mediana "
            f"{resumen['mediana']:.2f}, mínimo {resumen['minimo']:.2f}, "
            f"máximo {resumen['maximo']:.2f} (n={resumen['n']})."
        )
    return f"Distribución de {nombre}: {_formatear_frecuencias(resumen)}."


def responder_localmente(pregunta: str, ruta_memoria: str | Path) -> str | None:
    """Contesta consultas comunes desde la memoria agregada, sin usar Gemini."""
    memoria = _leer_memoria(ruta_memoria)
    periodos = memoria.get("periodos", {})
    if not isinstance(periodos, dict) or not periodos:
        return None

    consulta = normalizar_texto(pregunta)
    elegidos = _seleccionar_periodos(consulta, periodos)
    es_comparacion = any(p in consulta for p in ("compara", "comparar", "diferencia", "entre anos"))
    anios_pedidos = re.findall(r"\b(?:19|20)\d{2}\b", pregunta)

    if es_comparacion and len(elegidos) >= 2:
        lineas = ["Comparación de períodos con la memoria local:"]
        for anio, datos in elegidos:
            vars_ = datos.get("variables", {})
            partes = [f"{anio}: {datos.get('respuestas', 0)} respuestas"]
            for etiqueta, nombres in (
                ("edad promedio", ("edad",)),
                ("índice Tecnología", ("indice", "tecnologia")),
                ("índice STEM", ("indice", "stem")),
                ("índice Visión", ("indice", "vision")),
            ):
                variable = _obtener_variable(vars_, nombres)
                if variable and variable[1].get("tipo") == "numerica":
                    partes.append(f"{etiqueta} {variable[1]['media']:.2f}")
            factor = _obtener_variable(vars_, ("factor",))
            if factor and factor[1].get("frecuencias"):
                principal = factor[1]["frecuencias"][0]
                partes.append(f"obstáculo principal {principal['valor']} ({principal['n']})")
            lineas.append("; ".join(partes) + ".")
        return "\n".join(lineas)

    if not anios_pedidos and len(periodos) > 1 and not es_comparacion:
        return "Tengo información de los períodos " + ", ".join(sorted(periodos)) + ". ¿Cuál quieres consultar?"
    if not elegidos:
        if anios_pedidos:
            return (
                f"No tengo resultados guardados para {', '.join(anios_pedidos)}. "
                "Los períodos disponibles son: " + (", ".join(sorted(periodos)) or "ninguno") + "."
            )
        return None

    anio, datos = elegidos[-1]
    variables = datos.get("variables", {})
    encabezado = f"Conocimiento local de {anio}: "

    if any(p in consulta for p in (
        "resumen", "hallazgo", "conclusion", "analisis", "resultados",
        "recomendacion", "que paso", "como fue", "que sabes", "que conoces",
        "que me puedes decir", "cuentame",
    )):
        return encabezado + "\n" + datos.get("analisis_ejecutivo", "No hay resumen guardado.")
    if any(p in consulta for p in ("asociacion", "relacion", "correlacion", "semestre")):
        lineas = [
            linea.strip()
            for linea in datos.get("analisis_ejecutivo", "").splitlines()
            if any(
                clave in normalizar_texto(linea)
                for clave in ("asociacion", "comparacion por semestre", "diferencias entre semestres")
            )
        ]
        if lineas:
            return encabezado + "\n" + "\n".join(lineas)
    alias = (
        (("indice", "stem"), ("stem", "promedio")),
        (("indice", "tecnologia"), ("tecnologia", "promedio")),
        (("indice", "vision"), ("vision", "promedio")),
    )
    for partes, claves in alias:
        if all(p in consulta for p in claves):
            variable = _obtener_variable(variables, partes)
            if variable:
                return encabezado + _respuesta_variable(*variable)

    if any(p in consulta for p in ("edad", "anos de edad")):
        variable = _obtener_variable(variables, ("edad",))
        if variable:
            return encabezado + _respuesta_variable(*variable)
    if any(p in consulta for p in ("factor", "obstaculo", "dificultad")):
        variable = _obtener_variable(variables, ("factor",))
        if not variable:
            variable = _obtener_variable(variables, ("dificultad",))
        if variable:
            frecuencias = variable[1].get("frecuencias", [])
            busca_principal = any(
                frase in consulta
                for frase in (
                    "mas frecuente", "principal", "mayor obstaculo",
                    "mas comun", "predominante",
                )
            )
            if busca_principal and frecuencias:
                principal = frecuencias[0]
                total = variable[1].get("n", 0) or datos.get("respuestas", 0) or 1
                porcentaje = 100 * principal["n"] / total
                return (
                    f"{encabezado}El obstáculo más frecuente fue "
                    f"{principal['valor']}, señalado por {principal['n']} "
                    f"de {total} respuestas ({porcentaje:.1f}%)."
                )
            return encabezado + _respuesta_variable(*variable)
    if any(p in consulta for p in ("cuantas respuestas", "cuantos alumnos", "poblacion", "tamano de muestra")):
        return f"{encabezado}{datos.get('respuestas', 0)} respuestas."
    if any(p in consulta for p in ("genero", "mujer", "femenina", "hombre", "masculina")):
        variable = _obtener_variable(variables, ("genero",))
        if not variable:
            variable = _obtener_variable(variables, ("sexo",))
        if variable:
            return encabezado + _respuesta_variable(*variable)

    tokens = {
        token for token in consulta.split()
        if len(token) > 2 and token not in _PALABRAS_COMUNES
    }
    coincidencias = []
    for nombre, resumen in variables.items():
        palabras = set(normalizar_texto(nombre).split())
        puntaje = len(tokens & palabras)
        if puntaje:
            coincidencias.append((puntaje, nombre, resumen))
    if coincidencias:
        _, nombre, resumen = max(coincidencias, key=lambda item: item[0])
        return encabezado + _respuesta_variable(nombre, resumen)

    return None


def contexto_para_gemini(pregunta: str, ruta_memoria: str | Path) -> str:
    """Entrega al modelo solo resultados agregados, nunca filas ni correos."""
    memoria = _leer_memoria(ruta_memoria)
    periodos = memoria.get("periodos", {})
    if not isinstance(periodos, dict):
        return "Aún no hay resultados de Excel guardados en la memoria local."

    elegidos = _seleccionar_periodos(pregunta, periodos)
    bloques = []
    for anio, datos in elegidos:
        if not isinstance(datos, dict):
            continue
        bloques.append(
            f"PERÍODO {anio}\n"
            f"Archivo fuente: {datos.get('archivo_origen', 'sin nombre')}\n"
            f"Respuestas: {datos.get('respuestas', 0)}\n"
            f"Resumen ejecutivo local:\n{datos.get('analisis_ejecutivo', '')}"
        )
        variables = datos.get("variables", {})
        if not isinstance(variables, dict):
            continue
        for nombre, resumen in variables.items():
            if isinstance(resumen, dict) and resumen.get("tipo") == "numerica":
                bloques.append(
                    f"{nombre}: promedio={resumen['media']}, mediana={resumen['mediana']}, "
                    f"mínimo={resumen['minimo']}, máximo={resumen['maximo']}, n={resumen['n']}"
                )
            elif isinstance(resumen, dict) and resumen.get("frecuencias"):
                bloques.append(
                    f"{nombre}: {_formatear_frecuencias(resumen, maximo=10)}"
                )
    return "\n".join(bloques) if bloques else "Aún no hay resultados de Excel guardados en la memoria local."
