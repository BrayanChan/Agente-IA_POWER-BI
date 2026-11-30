"""
Módulo: Normalización de Datos
Encuesta para diseño del agente de IA (nivel medio superior)
Incluye normalización geoestadística basada en el catálogo oficial del INEGI
y corrección difusa (Fuzzy Matching) de especialidades y lenguas indígenas.
"""

import re
import unicodedata
import os
import pandas as pd
from thefuzz import process



# ---------------------------------------------------------------------------
# CATÁLOGOS Y TABLAS DE REFERENCIA (EN MAYÚSCULAS)
# ---------------------------------------------------------------------------

# Catálogo oficial geoestadístico del INEGI para Yucatán (Clave de Entidad: 31)
CATALOGO_YUCATAN = {
    "clave_entidad": "31",
    "nombre_entidad": "YUCATÁN",
    "municipios": {
        "001": "ABALÁ", "002": "ACANCEH", "003": "AKIL", "004": "BACA", "005": "BOKOBÁ",
        "006": "BUCTZOTZ", "007": "CACALCHÉN", "008": "CALOTMUL", "009": "CANSAHCAB", "010": "CANTAMAYEC",
        "011": "CELESTÚN", "012": "CENOTILLO", "013": "CONKAL", "014": "CUNCUNUL", "015": "CUZAMÁ",
        "016": "CHACSINKÍN", "017": "CHANKOM", "018": "CHAPAB", "019": "CHEMAX", "020": "CHICXULUB PUEBLO",
        "021": "CHICHIMILÁ", "022": "CHIKINDZONOT", "023": "CHOCHOLÁ", "024": "CHUMAYEL", "025": "DZÁN",
        "026": "DZEMUL", "027": "DZIDZANTÚN", "028": "DZILAM DE BRAVO", "029": "DZILAM GONZÁLEZ", "030": "DZITÁS",
        "031": "DZONCAUICH", "032": "ESPITA", "033": "HALACHÓ", "034": "HOCABÁ", "035": "HOCTÚN",
        "036": "HOMÚN", "037": "HUHÍ", "038": "HUNUCMÁ", "039": "IXIL", "040": "IZAMAL",
        "041": "KANASÍN", "042": "KANTUNIL", "043": "KAUA", "044": "KINCHIL", "045": "KOPOMÁ",
        "046": "MAMA", "047": "MANÍ", "048": "MAXCANÚ", "049": "MAYAPÁN", "050": "MÉRIDA",
        "051": "MOCOCHÁ", "052": "MOTUL", "053": "MUNA", "054": "MUXUPIP", "055": "OPICHÉN",
        "056": "OXKUTZCAB", "057": "PANABÁ", "058": "PETO", "059": "PROGRESO", "060": "QUINTANA ROO",
        "061": "RÍO LAGARTOS", "062": "SACALUM", "063": "SAMAHIL", "064": "SANAHCAT", "065": "SAN FELIPE",
        "066": "SANTA ELENA", "067": "SEYÉ", "068": "SINANCHÉ", "069": "SOTUTA", "070": "SUCILÁ",
        "071": "SUDZAL", "072": "SUMA", "073": "TAHDZIÚ", "074": "TAHMEK", "075": "TEABO",
        "076": "TECOH", "077": "TEKAL DE VENEGAS", "078": "TEKANTÓ", "079": "TEKAX", "080": "TEKIT",
        "081": "TEKOM", "082": "TELCHAC PUEBLO", "083": "TELCHAC PUERTO", "084": "TEMAX", "085": "TEMOZÓN",
        "086": "TEPAKÁN", "087": "TETIZ", "088": "TEYA", "089": "TICUL", "090": "TIXCACALCUPUL",
        "091": "TIXKOKOB", "092": "TIXMEHUAC", "093": "TIXPÉHUAL", "094": "TIZIMÍN", "095": "TUNKÁS",
        "096": "TZUCACAB", "097": "UAYMA", "098": "UCÚ", "099": "UMÁN", "100": "VALLADOLID",
        "101": "XOCCHEL", "102": "YAXCABÁ", "103": "YAXKUKUL", "104": "YOBAÍN"
    }
}

OPCIONES_LENGUA_VALIDAS = [
    "MAYA", "CH'OL", "TZELTAL", "TZOTZIL", "ZAPOTECO", "NÁHUATL", "MIXTECO", "NINGUNA"
]

MAPEO_ESTADOS = {
    "YUCATAN": "YUCATÁN",
    "YUC": "YUCATÁN",
    "QUINTANA ROO": "QUINTANA ROO",
    "QROO": "QUINTANA ROO",
    "CAMPECHE": "CAMPECHE",
    "CAMP": "CAMPECHE",
    "CDMX": "CIUDAD DE MÉXICO",
    "CIUDAD DE MEXICO": "CIUDAD DE MÉXICO",
    "DISTRITO FEDERAL": "CIUDAD DE MÉXICO",
}

CATALOGO_ESPECIALIDADES = [
    "ADMINISTRACIÓN",
    "FÍSICO-MATEMÁTICO",
    "CIENCIAS SOCIALES Y HUMANIDADES",
    "QUÍMICO-BIOLÓGICO",
    "QUÍMICA",
    "SALUD",
    "REFRIGERACIÓN Y CLIMATIZACIÓN",
    "LOGÍSTICA",
    "PROGRAMACIÓN",
    "SOPORTE Y MANTENIMIENTO DE EQUIPO DE CÓMPUTO",
    "CONTABILIDAD"
]

ALIASES_COMUNES = {
    "SOCIALES": "CIENCIAS SOCIALES Y HUMANIDADES",
    "FISICO MATEMATICO": "FÍSICO-MATEMÁTICO",
    "FISICO-MATEMATICO": "FÍSICO-MATEMÁTICO",
    "FM": "FÍSICO-MATEMÁTICO",
    "QUIMICA": "QUÍMICA",
    "QUIMICO": "QUÍMICO-BIOLÓGICO",
    "REFRIGERACION": "REFRIGERACIÓN Y CLIMATIZACIÓN"
}

REGLAS_ACENTUACION_AUTOMATICA = [
    (r"ION\b", "IÓN"),
    (r"ICA\b", "ÍCA"),
    (r"ICO\b", "ÍCO"),
    (r"ERIA\b", "ERÍA"),
    (r"GRAFIA\b", "GRAFÍA"),
]

# ---------------------------------------------------------------------------
# FUNCIONES DE APOYO Y LIMPIEZA DE TEXTO
# ---------------------------------------------------------------------------

def _quitar_acentos(texto):
    """Elimina acentos de una cadena para hacer comparaciones flexibles."""
    if not isinstance(texto, str):
        return ""
    texto_norm = unicodedata.normalize("NFD", texto)
    return "".join(c for c in texto_norm if unicodedata.category(c) != "Mn")


def quitar_acentos_mayusculas(texto):
    """Limpia el texto removiendo acentos y convirtiéndolo a mayúsculas."""
    if not isinstance(texto, str):
        return ""
    texto = texto.upper().strip()
    texto_sin_acentos = "".join(
        c for c in unicodedata.normalize("NFD", texto) 
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"\s+", " ", texto_sin_acentos)


MAPEO_BUSQUEDA_MUNICIPIOS = {
    _quitar_acentos(nombre): (clave, nombre)
    for clave, nombre in CATALOGO_YUCATAN["municipios"].items()
}

MAPEO_NORMALIZADO = {
    quitar_acentos_mayusculas(esp): esp for esp in CATALOGO_ESPECIALIDADES
}


def normalizar_texto_basico(texto):
    """Limpia texto libre: elimina acentos, convierte a mayúsculas y quita espacios extra."""
    if pd.isna(texto):
        return "NO ESPECIFICADO"

    cadena = str(texto).strip().upper()
    cadena = "".join(
        c
        for c in unicodedata.normalize("NFD", cadena)
        if unicodedata.category(c) != "Mn"
    )
    cadena = re.sub(r"\s+", " ", cadena)
    return cadena if cadena else "NO ESPECIFICADO"


def extraer_edad_segura(valor):
    """Devuelve la edad solo si el valor es inequívoco, como 25 o '25 años'."""
    if pd.isna(valor):
        return None
    if isinstance(valor, (int, float)):
        numero = pd.to_numeric(valor, errors="coerce")
        if pd.isna(numero) or not float(numero).is_integer():
            return None
        return int(numero)

    coincidencia = re.fullmatch(
        r"(\d{1,2})(?:\s*(?:años?|anos?))?",
        str(valor).strip(),
        flags=re.IGNORECASE,
    )
    return int(coincidencia.group(1)) if coincidencia else None


# Normalización de edad: conserva solo formatos inequívocos.

def normalizar_edad(df):
    """Extrae únicamente el valor entero de la columna Edad."""
    df_res = df.copy()

    col_edad = next((c for c in df_res.columns if "edad" in c.lower()), None)

    if col_edad:
        df_res[col_edad] = df_res[col_edad].apply(extraer_edad_segura)

    return df_res

# ---------------------------------------------------------------------------
# NORMALIZACIÓN DE UBICACIÓN Y LENGUA INDÍGENA
# ---------------------------------------------------------------------------

def normalizar_ubicacion_geografica(df):
    """Normaliza la información geoestadística e inserta las 5 columnas auditadas."""
    df_res = df.copy()

    col_estado = next((c for c in df_res.columns if "entidad" in c.lower() or "estado" in c.lower()), None)
    col_municipio = next((c for c in df_res.columns if "municipio" in c.lower()), None)

    if not col_estado or not col_municipio:
        return df_res

    claves_entidad, entidades_norm = [], []
    claves_muni, munis_norm, estados_validacion = [], [], []

    for _, row in df_res.iterrows():
        ent_orig = str(row[col_estado]).strip() if pd.notna(row[col_estado]) else ""
        muni_orig = str(row[col_municipio]).strip() if pd.notna(row[col_municipio]) else ""

        ent_clean = _quitar_acentos(ent_orig.upper())
        ent_mapeada = MAPEO_ESTADOS.get(ent_clean, ent_orig.upper())

        if _quitar_acentos(ent_mapeada) == "YUCATAN":
            clave_ent = CATALOGO_YUCATAN["clave_entidad"]
            ent_norm = CATALOGO_YUCATAN["nombre_entidad"]
            muni_clean = _quitar_acentos(muni_orig.upper())

            if muni_clean in MAPEO_BUSQUEDA_MUNICIPIOS:
                clave_muni, m_norm = MAPEO_BUSQUEDA_MUNICIPIOS[muni_clean]
                muni_norm = m_norm
                est_val = "VÁLIDO"
            else:
                coincidencia_muni = (
                    process.extractOne(
                        muni_clean, list(MAPEO_BUSQUEDA_MUNICIPIOS.keys())
                    )
                    if muni_clean
                    else None
                )

                if coincidencia_muni is not None and coincidencia_muni[1] >= 80:
                    clave_muni, m_norm = MAPEO_BUSQUEDA_MUNICIPIOS[
                        coincidencia_muni[0]
                    ]
                    muni_norm = m_norm
                    est_val = "VÁLIDO"
                else:
                    clave_muni = "999"
                    muni_norm = muni_orig.upper() if muni_orig else "NO IDENTIFICADO"
                    est_val = "NO CONFIABLE"
        else:
            clave_ent = "N/A"
            ent_norm = ent_mapeada if ent_mapeada else "NO ESPECIFICADO"
            clave_muni = "N/A"
            muni_norm = "NINGUNO"
            est_val = "FORÁNEO"

        claves_entidad.append(clave_ent)
        entidades_norm.append(ent_norm)
        claves_muni.append(clave_muni)
        munis_norm.append(muni_norm)
        estados_validacion.append(est_val)

    df_res["Clave entidad"] = claves_entidad
    df_res["Entidad normalizada"] = entidades_norm
    df_res["Clave municipio"] = claves_muni
    df_res["Municipio normalizado"] = munis_norm
    df_res["Estado"] = estados_validacion

    columnas = list(df_res.columns)
    nuevas_cols = ["Clave entidad", "Entidad normalizada", "Clave municipio", "Municipio normalizado", "Estado"]
    
    for c in nuevas_cols:
        columnas.remove(c)

    idx_municipio = columnas.index(col_municipio) + 1
    columnas_ordenadas = columnas[:idx_municipio] + nuevas_cols + columnas[idx_municipio:]

    return df_res[columnas_ordenadas]


def normalizar_lengua_indigena(df):
    """Sincroniza y normaliza las respuestas sobre lengua indígena."""
    df_res = df.copy()

    columnas_normalizadas = {
        columna: quitar_acentos_mayusculas(str(columna))
        for columna in df_res.columns
    }

    col_habla = next(
        (
            columna
            for columna, nombre in columnas_normalizadas.items()
            if "HABLA" in nombre and ("LENGUA" in nombre or "INDIGENA" in nombre)
        ),
        None
    )

    col_cual = next(
        (
            columna
            for columna, nombre in columnas_normalizadas.items()
            if columna != col_habla
            and any(
                patron in nombre
                for patron in (
                    "INDICA CUAL",
                    "ESPECIFICA",
                    "CUAL ES",
                    "COLUMNA 10",
                    "COLUMNA_10",
                )
            )
        ),
        None,
    )

    if col_cual is None:
        col_cual = next(
            (
                columna
                for columna, nombre in columnas_normalizadas.items()
                if columna != col_habla and "LENGUA" in nombre
            ),
            None,
        )

    if col_cual and "columna" in col_cual.lower():
        nuevo_nombre = "Lengua indígena especificada"
        df_res.rename(columns={col_cual: nuevo_nombre}, inplace=True)
        col_cual = nuevo_nombre

    if col_habla and col_cual:
        def _mapear_lengua(val):
            if pd.isna(val) or str(val).strip().upper() in [
                "",
                "ELEGIR",
                "NAN",
                "NONE",
                "N/A",
                "NA",
            ]:
                return "NINGUNA"

            val_clean = str(val).strip().upper()
            val_sin_acento = _quitar_acentos(val_clean)

            # Buscar en catálogo
            for opcion in OPCIONES_LENGUA_VALIDAS:
                if val_sin_acento == _quitar_acentos(opcion):
                    return opcion

            return val_clean

        # 1. Normalizar la columna con el valor escrito (ej. TZELTAL, MAYA, etc.)
        df_res[col_cual] = df_res[col_cual].apply(_mapear_lengua)

        # 2. Normalizar respuestas de confirmación removiendo acentos ("SÍ" -> "SI")
        habla_sin_acentos = df_res[col_habla].apply(
            lambda x: _quitar_acentos(str(x)).strip().upper()
        )
        filtro_no = habla_sin_acentos.isin(
            ["NO", "FALSE", "0", "N/A", "NINGUNA", "NONE"]
        )
        filtro_si = habla_sin_acentos.isin(["SI", "YES", "TRUE", "1"])

        # 3. Solo si respondió "NO" de manera explícita, se fuerza "NINGUNA"
        df_res.loc[filtro_no, col_cual] = "NINGUNA"

        # 4. Estandarizar la respuesta principal a SI o NO impecables
        df_res.loc[filtro_si, col_habla] = "SI"
        df_res.loc[filtro_no, col_habla] = "NO"

    return df_res


# ---------------------------------------------------------------------------
# CORRECCIÓN DE ESPECIALIDADES Y EJECUCIÓN GLOBAL
# ---------------------------------------------------------------------------

def corregir_especialidad(texto_original):
    """Normaliza y acentúa cualquier especialidad ingresada."""
    texto_clean = quitar_acentos_mayusculas(texto_original)

    if not texto_clean:
        return ""

    if texto_clean in ALIASES_COMUNES:
        return ALIASES_COMUNES[texto_clean]

    if texto_clean in MAPEO_NORMALIZADO:
        return MAPEO_NORMALIZADO[texto_clean]

    for clave_clean, nombre_oficial in MAPEO_NORMALIZADO.items():
        if clave_clean in texto_clean or texto_clean in clave_clean:
            return nombre_oficial

    coincidencia = process.extractOne(
        texto_clean, list(MAPEO_NORMALIZADO.keys())
    )
    if coincidencia is not None and coincidencia[1] >= 80:
        return MAPEO_NORMALIZADO[coincidencia[0]]

    texto_corregido = texto_clean
    for patron, reemplazo in REGLAS_ACENTUACION_AUTOMATICA:
        texto_corregido = re.sub(patron, reemplazo, texto_corregido)

    return texto_corregido

# ==========================================
# NORMALIZACION Y CATEGORIZACION DE SUBSISTEMAS DE BACHILLERATO
# ==========================================


def categorizar_subsistema(texto_limpio):
    """Agrupa el bachillerato en su subsistema o sector correspondiente."""
    texto_limpio = str(texto_limpio).strip().upper()

    if texto_limpio in ["NO ESPECIFICADO", "NAN", ""]:
        return "NO ESPECIFICADO"

    # 1. Colegios de Bachilleres (COBAY, COBACAM, COBAQ, etc.)
    if re.search(
        r"\b(COBA[A-Z]*|COLEGIO DE BACHILLERES)\b", texto_limpio
    ):
        return "COLEGIO DE BACHILLERES"

    # 2. Preparatorias Universitarias Públicas (UADY, UNAM, UANL, etc.)
    elif re.search(
        r"\b(UADY|UNAM|UANL|IPN|UDG|UNIVERSIDAD)\b", texto_limpio
    ):
        return "PREPARATORIA UNIVERSITARIA"

    # 3. Educación Técnica (CBTIS, CBTA, CECYTE, etc.)
    elif re.search(
        r"\b(CBTIS|CBTA|CETIS|CETMAR|CECYTE|CECYTEY)\b", texto_limpio
    ):
        return "EDUCACIÓN TÉCNICA"

    # 4. Telebachillerato
    elif re.search(r"\b(TELEBACHILLERATO|TBC|TELEBACH)\b", texto_limpio):
        return "TELEBACHILLERATO"

    # 5. CONALEP
    elif re.search(r"\b(CONALEP)\b", texto_limpio):
        return "CONALEP"

    # 6. Escuelas Privadas / Particulares
    elif re.search(
        r"\b(INCORPORADA|PARTICULAR|COLEGIO|INSTITUTO|LICEO|CENTRO DE ESTUDIOS|UNIVERSITARIO)\b",
        texto_limpio,
    ):
        return "BACHILLERATO PRIVADO"

    # 7. Preparatorias Estatales / Generales
    elif re.search(r"\b(PREPA|PREPARATORIA|ESTATAL)\b", texto_limpio):
        return "PREPARATORIA ESTATAL / GENERAL"

    else:
        return "OTRO / NO CLASIFICADO"


def procesar_columna_bachillerato(df):
    """Inserta la nueva columna 'Subsistema_Bachillerato' justo después de la columna original."""
    df_res = df.copy()

    # Búsqueda flexible de la columna de bachillerato
    col_bach = next(
        (c for c in df_res.columns if "bachillerato" in c.lower()), None
    )

    if col_bach:
        # Obtenemos la posición actual de la columna original
        idx_col = df_res.columns.get_loc(col_bach)

        # Generamos la lista de categorías
        categorias = df_res[col_bach].apply(categorizar_subsistema)

        # Insertamos la columna pegada a la de bachillerato para que sea visible de inmediato
        df_res.insert(
            idx_col + 1, "Subsistema_Bachillerato", categorias
        )

    return df_res




#ejecuta la normalizacion

def ejecutar_normalizacion(df):
    """Ejecuta el flujo completo de normalización."""
    df_norm = df.copy()

    # Limpieza global de espacios y mayúsculas
    columnas_texto = df_norm.select_dtypes(
        include=["object", "string"]
    ).columns
    for col in columnas_texto:
        df_norm[col] = df_norm[col].apply(normalizar_texto_basico)

    # Procesar ubicación, lengua indígena y edad
    df_norm = normalizar_ubicacion_geografica(df_norm)
    df_norm = normalizar_lengua_indigena(df_norm)
    df_norm = normalizar_edad(df_norm)

    # ⚡ AQUÍ SE INSERTAN LAS DOS COLUMNAS DE BACHILLERATO:
    df_norm = procesar_columna_bachillerato(df_norm)

    col_esp = next(
        (
            c
            for c in df_norm.columns
            if "especialidad" in c.lower() or "capacitacion" in c.lower()
        ),
        None,
    )
    if col_esp:
        df_norm[col_esp] = df_norm[col_esp].apply(corregir_especialidad)

    return df_norm



def guardar_datos_normalizados(df_normalizado, ruta_salida):
    """Exporta el DataFrame normalizado a Excel (.xlsx) o CSV (.csv)."""
    _, extension = os.path.splitext(ruta_salida)
    extension = extension.lower()

    try:
        if extension in [".xlsx", ".xls"]:
            with pd.ExcelWriter(ruta_salida, engine="openpyxl") as writer:
                df_normalizado.to_excel(writer, index=False, sheet_name="Datos Normalizados")
                worksheet = writer.sheets["Datos Normalizados"]

                for col in worksheet.columns:
                    max_len = 0
                    col_letter = col[0].column_letter
                    for cell in col:
                        valor = str(cell.value) if cell.value is not None else ""
                        if len(valor) > max_len:
                            max_len = len(valor)
                    ancho_ajustado = min(max(max_len + 3, 14), 60)
                    worksheet.column_dimensions[col_letter].width = ancho_ajustado
        else:
            df_normalizado.to_csv(ruta_salida, index=False, encoding="utf-8-sig", sep=",")

        print(f"✅ Archivo exportado correctamente en: {ruta_salida}")
        return ruta_salida

    except PermissionError:
        raise PermissionError(
            f"No se pudo guardar el archivo en '{ruta_salida}'. "
            "Asegúrate de que el archivo no esté abierto en Excel y vuelve a intentarlo."
        )
