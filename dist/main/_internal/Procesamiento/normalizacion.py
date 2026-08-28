"""
Módulo: Normalización de Datos
Encuesta para diseño del agente de IA (nivel medio superior)
Incluye normalización geoestadística basada en el catálogo oficial del INEGI.
"""

import re
import unicodedata
import pandas as pd
import os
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
    "MAYA", "CH'OL", "TZELTAL", "ZAPOTECO", "NÁHUATL", "MIXTECO", "NINGUNA"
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


def _quitar_acentos(texto):
    """Elimina acentos de una cadena para hacer comparaciones flexibles."""
    if not isinstance(texto, str):
        return ""
    texto_norm = unicodedata.normalize("NFD", texto)
    return "".join(c for c in texto_norm if unicodedata.category(c) != "Mn")


# Mapa con clave normalizada sin acentos para búsquedas flexibles de municipio:
# ESTRUCTURA: { "MERIDA": ("050", "MÉRIDA"), "CONKAL": ("013", "CONKAL"), ... }
MAPEO_BUSQUEDA_MUNICIPIOS = {
    _quitar_acentos(nombre): (clave, nombre)
    for clave, nombre in CATALOGO_YUCATAN["municipios"].items()
}


# ---------------------------------------------------------------------------
# FUNCIONES DE NORMALIZACIÓN
# ---------------------------------------------------------------------------

def normalizar_texto_basico(texto):
    """Quita espacios al inicio/fin, reduce espacios múltiples e intramuro y convierte a MAYÚSCULAS."""
    if pd.isna(texto):
        return texto
    cadena = str(texto).strip()
    cadena = re.sub(r"\s+", " ", cadena)
    return cadena.upper()


def normalizar_ubicacion_geografica(df):
    """
    Normaliza la información geoestadística e inserta las 5 columnas auditadas
    del INEGI directamente al lado de las columnas originales de Entidad y Municipio.
    """
    df_res = df.copy()

    col_estado = next((c for c in df_res.columns if "entidad" in c.lower() or "estado" in c.lower()), None)
    col_municipio = next((c for c in df_res.columns if "municipio" in c.lower()), None)

    if not col_estado or not col_municipio:
        return df_res

    claves_entidad = []
    entidades_norm = []
    claves_muni = []
    munis_norm = []
    estados_validacion = []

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

    # Crear las columnas nuevas en el DataFrame
    df_res["Clave entidad"] = claves_entidad
    df_res["Entidad normalizada"] = entidades_norm
    df_res["Clave municipio"] = claves_muni
    df_res["Municipio normalizado"] = munis_norm
    df_res["Estado"] = estados_validacion

    # Reorganizar las columnas para que las 5 nuevas queden al lado de la columna del Municipio original
    columnas = list(df_res.columns)
    nuevas_cols = ["Clave entidad", "Entidad normalizada", "Clave municipio", "Municipio normalizado", "Estado"]
    
    # Remover temporalmente las nuevas del final del índice
    for c in nuevas_cols:
        columnas.remove(c)

    # Insertar exactamente después de la columna de Municipio original
    idx_municipio = columnas.index(col_municipio) + 1
    columnas_ordenadas = columnas[:idx_municipio] + nuevas_cols + columnas[idx_municipio:]

    return df_res[columnas_ordenadas]

def normalizar_lengua_indigena(df):
    """Sincroniza y normaliza a MAYÚSCULAS las respuestas sobre lengua indígena."""
    col_habla = next((c for c in df.columns if "hablas" in c.lower() and "lengua" in c.lower()), None)
    col_cual = next((c for c in df.columns if "indica cual" in c.lower() or "especifica" in c.lower()), None)

    if col_habla and col_cual:
        filtro_no = df[col_habla].astype(str).str.strip().str.upper().isin(["NO", "FALSE", "0"])
        df.loc[filtro_no, col_cual] = "NINGUNA"

        def _mapear_lengua(val):
            if pd.isna(val) or str(val).strip().upper() in ["", "ELEGIR"]:
                return "NINGUNA"
            val_clean = str(val).strip().upper()
            val_sin_acento = _quitar_acentos(val_clean)
            
            for opcion in OPCIONES_LENGUA_VALIDAS:
                if val_sin_acento == _quitar_acentos(opcion):
                    return opcion
            return val_clean

        df[col_cual] = df[col_cual].apply(_mapear_lengua)

    return df


def ejecutar_normalizacion(df):
    """Ejecuta el flujo completo de normalización en el orden correcto."""
    df_norm = df.copy()

    # 1. Limpieza inicial de espacios y conversión global a MAYÚSCULAS
    columnas_texto = df_norm.select_dtypes(include=["object", "string"]).columns
    for col in columnas_texto:
        df_norm[col] = df_norm[col].apply(normalizar_texto_basico)

    # 2. Normalización y validación geoestadística con reglas INEGI
    df_norm = normalizar_ubicacion_geografica(df_norm)

    # 3. Sincronización de campos de lengua indígena
    df_norm = normalizar_lengua_indigena(df_norm)

    return df_norm



def guardar_datos_normalizados(df_normalizado, ruta_salida):
    """
    Exporta el DataFrame normalizado a Excel (.xlsx) o CSV (.csv) garantizando:
    - Autoajuste de ancho de columnas y formato de encabezados en Excel.
    - Codificación UTF-8 BOM (utf-8-sig) en CSV para corregir acentos y la Ñ.
    """
    _, extension = os.path.splitext(ruta_salida)
    extension = extension.lower()

    if extension in [".xlsx", ".xls"]:
        # Guardar en Excel con autoajuste de columnas mediante openpyxl
        with pd.ExcelWriter(ruta_salida, engine="openpyxl") as writer:
            df_normalizado.to_excel(writer, index=False, sheet_name="Datos Normalizados")
            worksheet = writer.sheets["Datos Normalizados"]

            # Formatear encabezados y ajustar ancho de columnas según el texto más largo
            for col in worksheet.columns:
                max_len = 0
                col_letter = col[0].column_letter  # Obtener letra de columna (A, B, C...)
                
                for cell in col:
                    valor = str(cell.value) if cell.value is not None else ""
                    if len(valor) > max_len:
                        max_len = len(valor)
                
                # Ancho proporcional (mínimo 14, máximo 60 para evitar columnas gigantes)
                ancho_ajustado = min(max(max_len + 3, 14), 60)
                worksheet.column_dimensions[col_letter].width = ancho_ajustado

    else:
        # Exportar a CSV asegurando separador por comas y soporte UTF-8 con BOM
        df_normalizado.to_csv(
            ruta_salida, 
            index=False, 
            encoding="utf-8-sig", 
            sep=","
        )

    print(f"✅ Archivo exportado correctamente en: {ruta_salida}")
    return ruta_salida