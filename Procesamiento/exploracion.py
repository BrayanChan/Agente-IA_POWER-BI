"""
Modulo: Exploracion
Encuesta para diseno del agente de IA (nivel medio superior)

Genera el resumen exploratorio inicial del conjunto de datos:
cantidad de registros, nombres de columnas, tipos de dato y
primeros registros. No detecta problemas de calidad (eso vive en
validacion.py y clasificacion.py); este modulo solo describe el
conjunto de datos tal como llego.
"""


def texto_resumen_exploratorio(df):
    """
    Arma el texto con la informacion general del conjunto de datos:
    cantidad de registros, cantidad de columnas, nombres de columnas
    y tipos de dato por columna.
    """
    partes = [
        "RESUMEN EXPLORATORIO DEL CONJUNTO DE DATOS",
        "=" * 70,
        f"\nCantidad de registros (filas): {df.shape[0]}",
        f"Cantidad de variables (columnas): {df.shape[1]}",
        "\nNombres de las variables/columnas:",
        "\n".join(f"  {i}. {c}" for i, c in enumerate(df.columns, start=1)),
        "\nTipos de dato por columna:",
        df.dtypes.to_string(),
    ]
    return "\n".join(partes)


def obtener_primeros_registros(df, cantidad=5):
    """
    Devuelve los primeros 'cantidad' registros del conjunto de datos,
    listos para mostrarse en una tabla.
    """
    return df.head(cantidad)

def explorar_datos(df):
    """
    Función principal de exploración requerida por el paquete Procesamiento.
    Retorna una tupla con el texto descriptivo y la vista previa de los datos.
    """
    resumen_txt = texto_resumen_exploratorio(df)
    primeros_df = obtener_primeros_registros(df)
    return resumen_txt, primeros_df