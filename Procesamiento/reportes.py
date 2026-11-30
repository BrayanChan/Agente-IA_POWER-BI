"""Genera reportes de calidad de datos sin modificar las respuestas originales."""

import re
import unicodedata
from pathlib import Path

import pandas as pd

from normalizacion import extraer_edad_segura
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


COLUMNAS_REPORTE = [
    "Tipo de problema",
    "Variable afectada",
    "Cantidad de registros",
    "Registros afectados",
    "Valores encontrados",
    "Estado de limpieza",
    "Valor procesado",
]


def _normalizar_nombre(valor):
    texto = unicodedata.normalize("NFKD", str(valor))
    texto = "".join(caracter for caracter in texto if not unicodedata.combining(caracter))
    return re.sub(r"[^a-z0-9]+", " ", texto.casefold()).strip()


def _numero_fila(indice):
    try:
        return int(indice) + 2
    except (TypeError, ValueError):
        return str(indice)


def _esta_vacio(valor):
    if pd.isna(valor):
        return True
    return isinstance(valor, str) and not valor.strip()


def _dominio_esperado_correo(columna):
    nombre = _normalizar_nombre(columna)
    if "institucional" in nombre:
        return "conkal.tecnm.mx"
    if "personal" in nombre:
        return "gmail.com"
    return None


def _error_correo(valor, dominio_esperado=None):
    texto = str(valor).strip()
    if any(caracter.isspace() for caracter in texto) or texto.count("@") != 1:
        return "formato"
    usuario, dominio = texto.rsplit("@", 1)
    if not usuario or not dominio or "." not in dominio:
        return "formato"
    if dominio.startswith(".") or dominio.endswith("."):
        return "formato"
    if dominio_esperado and dominio.casefold() != dominio_esperado:
        return "dominio"
    return None


def generar_reporte(df, df_normalizado=None):
    """Devuelve una fila por tipo de problema y variable, con filas fuente."""
    if df is None:
        raise ValueError("No se puede generar el reporte de calidad sin datos.")

    hallazgos = []

    def agregar(tipo, columna, indices, valores, ocultar_valores=False, mensaje_oculto=None, estado_limpieza="", valor_procesado=""):
        if not indices:
            return
        if ocultar_valores:
            valores_texto = mensaje_oculto or "Dato personal oculto"
        else:
            valores_unicos = []
            for valor in valores:
                texto = "Vacío" if _esta_vacio(valor) else str(valor).strip()
                if texto not in valores_unicos:
                    valores_unicos.append(texto)
            valores_texto = "; ".join(valores_unicos)
        hallazgos.append({
            "Tipo de problema": tipo,
            "Variable afectada": str(columna),
            "Cantidad de registros": len(indices),
            "Registros afectados": ", ".join(str(_numero_fila(i)) for i in indices),
            "Valores encontrados": valores_texto,
            "Estado de limpieza": estado_limpieza,
            "Valor procesado": str(valor_procesado) if valor_procesado != "" else "",
        })

    # Campos vacíos: incluye celdas vacías y cadenas con espacios.
    columna_habla_lengua = next(
        (
            columna for columna in df.columns
            if "habla lengua indigena" in _normalizar_nombre(columna)
        ),
        None,
    )
    for columna in df.columns:
        nombre = _normalizar_nombre(columna)
        indices = [i for i, valor in df[columna].items() if _esta_vacio(valor)]
        # La pregunta de lengua es condicional: solo se exige si respondió que sí.
        if nombre == "lengua indigena" and columna_habla_lengua is not None:
            indices = [
                i for i in indices
                if str(df.at[i, columna_habla_lengua]).strip().casefold().startswith("s")
            ]
        agregar(
            "Valor faltante",
            columna,
            indices,
            [df.at[i, columna] for i in indices],
        )

    # Duplicados exactos y posibles IDs repetidos se reportan por separado.
    filas_duplicadas = df.astype("string").fillna("").apply(
        lambda columna: columna.str.strip()
    ).duplicated(keep=False)
    indices_duplicados = df.index[filas_duplicadas].tolist()
    agregar(
        "Fila duplicada exacta",
        "(registro completo)",
        indices_duplicados,
        ["Fila duplicada"] * len(indices_duplicados),
    )

    for columna in df.columns:
        nombre = _normalizar_nombre(columna)
        if nombre in {"id resp", "id respuesta", "id"} or nombre.startswith("id resp "):
            duplicados_id = df[columna].notna() & df[columna].astype(str).str.strip().duplicated(keep=False)
            indices = df.index[duplicados_id].tolist()
            agregar(
                "Identificador repetido",
                columna,
                indices,
                ["Identificador repetido"] * len(indices),
                ocultar_valores=True,
            )

    # Reglas numéricas del formulario STEM.
    for columna in df.columns:
        nombre = _normalizar_nombre(columna)
        es_edad = nombre == "edad" or nombre.startswith("edad ")
        es_semestre = nombre == "semestre" or nombre.startswith("semestre ")
        es_likert = bool(re.match("^t[1-5] [0-9]+", nombre))
        if not (es_edad or es_semestre or es_likert):
            continue

        registros_tipo, valores_tipo = [], []
        registros_rango, valores_rango = [], []
        registros_corregidos, valores_originales, valores_procesados = [], [], []
        limites = (17, 25) if es_edad else ((1, 6) if es_semestre else (1, 5))

        for indice, valor in df[columna].items():
            if _esta_vacio(valor):
                continue
            numero = pd.to_numeric(valor, errors="coerce")
            corregido = False
            if es_edad:
                if df_normalizado is not None and columna in df_normalizado.columns:
                    valor_limpio = df_normalizado.at[indice, columna]
                else:
                    valor_limpio = extraer_edad_segura(valor)
                numero_limpio = pd.to_numeric(valor_limpio, errors="coerce") # type: ignore
                if (
                    not pd.isna(numero_limpio)
                    and float(numero_limpio).is_integer()
                    and (pd.isna(numero) or int(numero) != int(numero_limpio))
                ):
                    corregido = True
                    numero = numero_limpio
                    registros_corregidos.append(indice)
                    valores_originales.append(valor)
                    valores_procesados.append(int(numero_limpio))

            if (pd.isna(numero) or not float(numero).is_integer()) and not corregido:
                registros_tipo.append(indice)
                valores_tipo.append(valor)
            elif not pd.isna(numero) and not limites[0] <= int(numero) <= limites[1]:
                registros_rango.append(indice)
                valores_rango.append(valor)

        agregar(
            "Tipo de dato incorrecto",
            columna,
            registros_tipo,
            valores_tipo,
            estado_limpieza="Revisar manualmente; no se infiere una edad.",
        )
        agregar(
            "Formato de edad normalizado",
            columna,
            registros_corregidos,
            valores_originales,
            estado_limpieza="Corregible automáticamente; se normalizará al procesar.",
            valor_procesado=", ".join(str(valor) for valor in valores_procesados),
        )
        agregar(
            f"Valor fuera de rango ({limites[0]}–{limites[1]})",
            columna,
            registros_rango,
            valores_rango,
            estado_limpieza="Revisar; el valor no se cambia por estar fuera de rango.",
        )

    # Formato y dominio se revisan por separado; nunca se exporta el correo.
    for columna in df.columns:
        nombre = _normalizar_nombre(columna)
        if "correo" not in nombre and "email" not in nombre:
            continue
        dominio_esperado = _dominio_esperado_correo(columna)
        filas_formato, filas_dominio = [], []
        for indice, valor in df[columna].items():
            if _esta_vacio(valor):
                continue
            error = _error_correo(valor, dominio_esperado)
            if error == "formato":
                filas_formato.append(indice)
            elif error == "dominio":
                filas_dominio.append(indice)

        agregar(
            "Formato de correo inválido",
            columna,
            filas_formato,
            [],
            ocultar_valores=True,
            mensaje_oculto="Correo no válido; dato oculto",
        )
        agregar(
            "Dominio de correo no permitido",
            columna,
            filas_dominio,
            [],
            ocultar_valores=True,
            mensaje_oculto=f"Dominio esperado: @{dominio_esperado}; correo oculto",
        )

    reporte = pd.DataFrame(hallazgos, columns=COLUMNAS_REPORTE)
    if not reporte.empty:
        reporte = reporte.sort_values(
            ["Tipo de problema", "Cantidad de registros"],
            ascending=[True, False],
        ).reset_index(drop=True)
    return reporte


def exportar_reporte_calidad(df, ruta_destino, periodo, df_normalizado=None):
    """Guarda resumen y detalle en un Excel independiente por periodo."""
    detalle = generar_reporte(df, df_normalizado=df_normalizado)
    ruta_destino = Path(ruta_destino)
    ruta_destino.parent.mkdir(parents=True, exist_ok=True)
    total_hallazgos = int(detalle["Cantidad de registros"].sum()) if not detalle.empty else 0
    filas_afectadas = set()
    if not detalle.empty:
        for lista in detalle["Registros afectados"]:
            filas_afectadas.update(
                item.strip() for item in str(lista).split(",") if item.strip()
            )

    resumen = pd.DataFrame([
        {"Indicador": "Periodo", "Resultado": str(periodo)},
        {"Indicador": "Respuestas revisadas", "Resultado": int(len(df))},
        {"Indicador": "Problemas por variable detectados", "Resultado": int(len(detalle))},
        {"Indicador": "Casos detectados", "Resultado": total_hallazgos},
        {"Indicador": "Filas con al menos un problema", "Resultado": len(filas_afectadas)},
        {
            "Indicador": "Resultado",
            "Resultado": "Sin hallazgos" if detalle.empty else "Revisar detalle",
        },
        {
            "Indicador": "Acción automática",
            "Resultado": "Los formatos inequívocos de edad se normalizan en la copia procesada; el original se conserva.",
        },
    ])

    with pd.ExcelWriter(ruta_destino, engine="openpyxl") as writer:
        resumen.to_excel(writer, sheet_name="Resumen", index=False)
        detalle.to_excel(
            writer,
            sheet_name="Detalle",
            index=False,
            columns=COLUMNAS_REPORTE,
        )
        for hoja in writer.book.worksheets:
            hoja.freeze_panes = "A2"
            hoja.sheet_view.showGridLines = False
            hoja.auto_filter.ref = hoja.dimensions
            for celda in hoja[1]:
                celda.font = Font(bold=True, color="FFFFFF")
                celda.fill = PatternFill("solid", fgColor="1F4E78")
                celda.alignment = Alignment(vertical="center", wrap_text=True)
            for columna in hoja.columns:
                letra = get_column_letter(columna[0].column) # type: ignore
                ancho = max(
                    (len(str(celda.value or "")) for celda in columna),
                    default=10,
                )
                hoja.column_dimensions[letra].width = min(max(ancho + 2, 14), 55)
            hoja.row_dimensions[1].height = 28
    return str(ruta_destino)
