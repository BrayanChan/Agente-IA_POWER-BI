"""
Programa de exploracion y validacion de datos (con interfaz grafica)
Encuesta para diseno del agente de IA (nivel medio superior)

Archivo unico: logica de analisis + interfaz grafica.

Este programa abre una ventana donde el usuario puede:
  1) Seleccionar el archivo CSV o Excel exportado de Google Forms.
  2) Ver, en la pestana "Resumen exploratorio": cantidad de registros,
     nombres de columnas, tipos de dato y primeros registros (en tabla).
  3) Ver, en la pestana "Reporte de problemas": valores faltantes,
     registros duplicados, tipos de dato incorrectos y valores fuera
     de rango segun el diccionario de datos, mostrados en una TABLA
     (tipo de problema, variable afectada, cantidad de registros).
  4) Exportar ese reporte a un archivo CSV con un boton.

Requiere: pandas, openpyxl (para leer .xlsx), tkinter (incluido en Python
estandar en Windows/Mac; en Linux puede requerir instalar python3-tk)
    pip install pandas openpyxl
"""

import os
import re
import pandas as pd
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext


# ---------------------------------------------------------------------------
# 1) LECTURA DEL ARCHIVO (CSV o EXCEL)
# ---------------------------------------------------------------------------

def leer_archivo(ruta):
    """Lee un archivo .csv, .xlsx o .xls y devuelve un DataFrame de pandas."""
    extension = os.path.splitext(ruta)[1].lower()

    if extension == ".csv":
        df = pd.read_csv(ruta)
    elif extension in (".xlsx", ".xls"):
        df = pd.read_excel(ruta)
    else:
        raise ValueError(f"Formato de archivo no soportado: {extension}")

    return df


def texto_resumen_exploratorio(df):
    """Arma el texto con la informacion basica solicitada sobre el
    conjunto de datos (cantidad de registros, columnas, tipos y
    primeros registros), lista para mostrarse en la interfaz grafica."""
    partes = []
    partes.append("RESUMEN EXPLORATORIO DEL CONJUNTO DE DATOS")
    partes.append("=" * 80)

    partes.append(f"\nCantidad de registros (filas): {df.shape[0]}")
    partes.append(f"Cantidad de variables (columnas): {df.shape[1]}")

    partes.append("\nNombres de las variables/columnas:")
    for i, col in enumerate(df.columns, start=1):
        partes.append(f"  {i}. {col}")

    partes.append("\nTipos de dato por columna:")
    partes.append(df.dtypes.to_string())

    partes.append("\nPrimeros registros del conjunto de datos:")
    partes.append(df.head().to_string())

    return "\n".join(partes)


# ---------------------------------------------------------------------------
# 2) DICCIONARIO DE VALIDACION
#    (basado en el diccionario de datos elaborado previamente)
# ---------------------------------------------------------------------------
# Para cada variable que requiere validacion de rango/tipo se define:
#   - tipo_esperado: "int", "float" o "texto"
#   - rango: (minimo, maximo) solo aplica a variables numericas
#   - patron: expresion regular esperada (solo para correos electronicos)
#   - opciones: lista de valores permitidos (solo para variables categoricas)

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
        "opciones": ["Autogestión", "Económico", "Falta de motivación",
                     "Familiar", "Ninguno"],
    },
}

# Todas las columnas de escala Likert (1 a 5) se detectan automaticamente
# porque su nombre de columna comienza con "Tema " en este formulario.
PREFIJO_COLUMNAS_LIKERT = "Tema "
RANGO_LIKERT = (1, 5)


# ---------------------------------------------------------------------------
# 3) FUNCIONES DE IDENTIFICACION DE PROBLEMAS
# ---------------------------------------------------------------------------

def detectar_valores_faltantes(df):
    """Devuelve un diccionario {columna: cantidad de valores nulos} para
    las columnas que tienen al menos un valor faltante."""
    nulos = df.isna().sum()
    return {col: int(cant) for col, cant in nulos.items() if cant > 0}


def detectar_duplicados(df):
    """Devuelve la cantidad de filas completamente duplicadas."""
    return int(df.duplicated().sum())


def _es_entero_valido(valor, rango=None):
    """Verifica si un valor puede interpretarse como entero y, opcionalmente,
    si cae dentro de un rango. Devuelve False si el valor esta vacio."""
    if pd.isna(valor):
        return False
    try:
        numero = int(float(str(valor).strip()))
    except (ValueError, TypeError):
        return False
    if rango and not (rango[0] <= numero <= rango[1]):
        return False
    return True


def detectar_tipo_incorrecto(df):
    """Revisa las columnas numericas definidas en las reglas de validacion
    (edad y escalas Likert) y cuenta cuantos valores NO son un entero
    valido (incluye texto mezclado, simbolos, decimales raros, etc.)."""
    resultados = {}

    # Edad
    col_edad = "Edad:"
    if col_edad in df.columns:
        invalidos = df[col_edad].apply(
            lambda v: not pd.isna(v) and not _es_entero_valido(v)
        )
        if invalidos.sum() > 0:
            resultados[col_edad] = int(invalidos.sum())

    # Columnas de escala Likert (Tema 1 a Tema 5)
    for col in df.columns:
        if col.startswith(PREFIJO_COLUMNAS_LIKERT):
            invalidos = df[col].apply(
                lambda v: not pd.isna(v) and not _es_entero_valido(v)
            )
            if invalidos.sum() > 0:
                resultados[col] = int(invalidos.sum())

    return resultados


def detectar_fuera_de_rango(df):
    """Revisa las columnas numericas con rango definido en el diccionario
    de datos (edad y escalas Likert) y cuenta los valores que si son
    numericos pero caen fuera del rango permitido."""
    resultados = {}

    # Edad: rango 14 a 18
    # (solo se evaluan valores que SI son convertibles a numero; los que
    # no lo son ya se reportan por separado en detectar_tipo_incorrecto())
    col_edad = "Edad:"
    if col_edad in df.columns:
        rango = REGLAS_VALIDACION[col_edad]["rango"]

        def fuera_de_rango_edad(v):
            if pd.isna(v):
                return False
            try:
                numero = int(float(str(v).strip()))
            except (ValueError, TypeError):
                return False
            return not (rango[0] <= numero <= rango[1])

        cantidad = df[col_edad].apply(fuera_de_rango_edad).sum()
        if cantidad > 0:
            resultados[col_edad] = int(cantidad)

    # Escalas Likert: rango 1 a 5
    for col in df.columns:
        if col.startswith(PREFIJO_COLUMNAS_LIKERT):
            def fuera_de_rango_likert(v, col=col):
                if pd.isna(v):
                    return False
                try:
                    numero = int(float(str(v).strip()))
                except (ValueError, TypeError):
                    return False
                return not (RANGO_LIKERT[0] <= numero <= RANGO_LIKERT[1])

            cantidad = df[col].apply(fuera_de_rango_likert).sum()
            if cantidad > 0:
                resultados[col] = int(cantidad)

    return resultados


def _puede_ser_numero(v):
    try:
        float(str(v).strip())
        return True
    except (ValueError, TypeError):
        return False


def detectar_correos_invalidos(df):
    """Cuenta, por columna de correo, cuantos valores no cumplen el patron
    basico usuario@dominio.extension."""
    resultados = {}
    patron = REGLAS_VALIDACION["Correo electrónico institucional"]["patron"]

    for col in ["Correo electrónico institucional", "Correo electrónico personal"]:
        if col in df.columns:
            invalidos = df[col].apply(
                lambda v: (not pd.isna(v))
                and not re.match(patron, str(v).strip())
            )
            if invalidos.sum() > 0:
                resultados[col] = int(invalidos.sum())

    return resultados


def detectar_opcion_multiple_no_permitida(df):
    """Para la pregunta de opcion unica 'factor de dificultad', cuenta
    cuantos registros contienen mas de una opcion separada por comas."""
    resultados = {}
    col = ("1. ¿Qué factor consideras que puede dificultar más tu continuidad "
           "en estudios profesionales? (elige solo uno)\n")
    if col in df.columns:
        multiples = df[col].apply(
            lambda v: (not pd.isna(v)) and ("," in str(v))
        )
        if multiples.sum() > 0:
            resultados[col] = int(multiples.sum())
    return resultados


# ---------------------------------------------------------------------------
# 4) GENERACION DEL REPORTE FINAL
# ---------------------------------------------------------------------------

def generar_reporte(df):
    """Ejecuta todas las funciones de deteccion y arma un DataFrame con el
    reporte final: tipo de problema, variable afectada y cantidad."""

    filas_reporte = []

    # Valores faltantes
    for col, cant in detectar_valores_faltantes(df).items():
        filas_reporte.append(
            {"Tipo de problema": "Valores faltantes",
             "Variable afectada": col,
             "Cantidad de registros": cant}
        )

    # Registros duplicados (a nivel de todo el conjunto, no por columna)
    cant_duplicados = detectar_duplicados(df)
    if cant_duplicados > 0:
        filas_reporte.append(
            {"Tipo de problema": "Registros duplicados",
             "Variable afectada": "(fila completa)",
             "Cantidad de registros": cant_duplicados}
        )

    # Tipo de dato incorrecto
    for col, cant in detectar_tipo_incorrecto(df).items():
        filas_reporte.append(
            {"Tipo de problema": "Tipo de dato incorrecto",
             "Variable afectada": col,
             "Cantidad de registros": cant}
        )

    # Fuera de rango
    for col, cant in detectar_fuera_de_rango(df).items():
        filas_reporte.append(
            {"Tipo de problema": "Valor fuera de rango",
             "Variable afectada": col,
             "Cantidad de registros": cant}
        )

    # Correos con formato invalido
    for col, cant in detectar_correos_invalidos(df).items():
        filas_reporte.append(
            {"Tipo de problema": "Formato de correo invalido",
             "Variable afectada": col,
             "Cantidad de registros": cant}
        )

    # Seleccion multiple en pregunta de opcion unica
    for col, cant in detectar_opcion_multiple_no_permitida(df).items():
        filas_reporte.append(
            {"Tipo de problema": "Opcion multiple en pregunta de opcion unica",
             "Variable afectada": col,
             "Cantidad de registros": cant}
        )

    reporte = pd.DataFrame(filas_reporte)
    if not reporte.empty:
        reporte = reporte.sort_values(
            by=["Tipo de problema", "Cantidad de registros"],
            ascending=[True, False]
        ).reset_index(drop=True)

    return reporte


def texto_reporte(reporte):
    """Arma el texto del reporte de problemas, listo para mostrarse en la
    interfaz grafica."""
    partes = []
    partes.append("REPORTE DE PROBLEMAS ENCONTRADOS")
    partes.append("=" * 80)
    if reporte.empty:
        partes.append("\nNo se encontraron problemas de calidad de datos.")
    else:
        partes.append("")
        partes.append(reporte.to_string(index=False))
        partes.append(f"\nTotal de hallazgos distintos: {len(reporte)}")
    return "\n".join(partes)



# ---------------------------------------------------------------------------
# INTERFAZ GRAFICA
# ---------------------------------------------------------------------------

class AplicacionEncuesta(tk.Tk):
    """Ventana principal de la aplicacion: permite elegir el archivo,
    muestra el resumen exploratorio y el reporte de problemas en tablas,
    y permite exportar el reporte a CSV."""

    def __init__(self):
        super().__init__()
        self.title("Analisis de calidad de datos - Encuesta STEM")
        self.geometry("1100x650")
        self.minsize(750, 450)

        self.df = None
        self.reporte = None
        self.ruta_archivo = None

        self._construir_widgets()

    def _construir_widgets(self):
        # --- Barra superior con botones ---
        barra = ttk.Frame(self, padding=10)
        barra.pack(side="top", fill="x")

        self.btn_abrir = ttk.Button(
            barra, text="Seleccionar archivo...", command=self.seleccionar_archivo
        )
        self.btn_abrir.pack(side="left")

        self.btn_exportar = ttk.Button(
            barra, text="Exportar reporte a CSV...",
            command=self.exportar_reporte, state="disabled"
        )
        self.btn_exportar.pack(side="left", padx=(10, 0))

        self.lbl_estado = ttk.Label(barra, text="Ningun archivo cargado.")
        self.lbl_estado.pack(side="left", padx=(15, 0))

        # --- Pestanas: Resumen exploratorio / Reporte de problemas ---
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        pestana_resumen = ttk.Frame(self.notebook)
        pestana_reporte = ttk.Frame(self.notebook)
        self.notebook.add(pestana_resumen, text="Resumen exploratorio")
        self.notebook.add(pestana_reporte, text="Reporte de problemas")

        # --- Pestana 1: Resumen exploratorio ---
        # Texto arriba (info general: cantidad de registros, columnas, tipos)
        self.texto_resumen = scrolledtext.ScrolledText(
            pestana_resumen, wrap="none", font=("Consolas", 10), height=14
        )
        self.texto_resumen.pack(fill="both", expand=False, padx=8, pady=(8, 4))
        self.texto_resumen.configure(state="disabled")

        ttk.Label(
            pestana_resumen, text="Primeros registros del conjunto de datos:"
        ).pack(anchor="w", padx=8)

        # Tabla con los primeros registros (head), en vez de texto plano
        self.tabla_head = self._crear_tabla(pestana_resumen)

        # --- Pestana 2: Reporte de problemas (tabla) ---
        ttk.Label(
            pestana_reporte,
            text="Tipo de problema, variable afectada y cantidad de registros:"
        ).pack(anchor="w", padx=8, pady=(8, 0))

        self.tabla_reporte = self._crear_tabla(
            pestana_reporte,
            columnas=["Tipo de problema", "Variable afectada", "Cantidad de registros"]
        )

        self.lbl_total_reporte = ttk.Label(pestana_reporte, text="")
        self.lbl_total_reporte.pack(anchor="w", padx=8, pady=(4, 8))

    def _crear_tabla(self, contenedor, columnas=None):
        """Crea un ttk.Treeview (tabla con filas y columnas, tipo Excel)
        dentro de 'contenedor', con scrollbars vertical y horizontal.
        Si no se especifican columnas, se crean vacias y se rellenan
        despues con _llenar_tabla()."""
        marco = ttk.Frame(contenedor)
        marco.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        columnas = columnas or []
        tabla = ttk.Treeview(marco, columns=columnas, show="headings")

        for col in columnas:
            tabla.heading(col, text=col)
            tabla.column(col, width=180, anchor="w", stretch=True)

        scroll_y = ttk.Scrollbar(marco, orient="vertical", command=tabla.yview)
        scroll_x = ttk.Scrollbar(marco, orient="horizontal", command=tabla.xview)
        tabla.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        tabla.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")
        marco.rowconfigure(0, weight=1)
        marco.columnconfigure(0, weight=1)

        return tabla

    def _llenar_tabla(self, tabla, df_tabla):
        """Borra el contenido actual de la tabla y la vuelve a llenar con
        las columnas y filas del DataFrame recibido."""
        tabla.delete(*tabla.get_children())

        columnas = list(df_tabla.columns)
        tabla.configure(columns=columnas)
        for col in columnas:
            tabla.heading(col, text=col)
            # ancho aproximado segun el contenido, con un tope razonable
            ancho = min(max(len(str(col)), df_tabla[col].astype(str).str.len().max()
                             if len(df_tabla) else 0) * 8 + 20, 400)
            tabla.column(col, width=int(ancho), anchor="w", stretch=True)

        for _, fila in df_tabla.iterrows():
            valores = ["" if pd.isna(v) else str(v) for v in fila]
            tabla.insert("", "end", values=valores)

    def _set_texto(self, widget, contenido):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", contenido)
        widget.configure(state="disabled")

    def seleccionar_archivo(self):
        ruta = filedialog.askopenfilename(
            title="Selecciona el archivo de respuestas de la encuesta",
            filetypes=[
                ("Archivos Excel o CSV", "*.xlsx *.xls *.csv"),
                ("Excel", "*.xlsx *.xls"),
                ("CSV", "*.csv"),
                ("Todos los archivos", "*.*"),
            ],
        )
        if not ruta:
            return  # el usuario cancelo la seleccion

        try:
            df = leer_archivo(ruta)
        except Exception as error:
            messagebox.showerror("Error al leer el archivo", str(error))
            return

        self.ruta_archivo = ruta
        self.df = df
        self.reporte = generar_reporte(df)

        # Texto con la info general (cantidad de registros, columnas, tipos)
        info_general = "\n".join([
            "RESUMEN EXPLORATORIO DEL CONJUNTO DE DATOS",
            "=" * 70,
            f"\nCantidad de registros (filas): {df.shape[0]}",
            f"Cantidad de variables (columnas): {df.shape[1]}",
            "\nNombres de las variables/columnas:",
            "\n".join(f"  {i}. {c}" for i, c in enumerate(df.columns, start=1)),
            "\nTipos de dato por columna:",
            df.dtypes.to_string(),
        ])
        self._set_texto(self.texto_resumen, info_general)

        # Tabla con los primeros registros
        self._llenar_tabla(self.tabla_head, df.head())

        # Tabla con el reporte de problemas
        self._llenar_tabla(self.tabla_reporte, self.reporte)
        if self.reporte.empty:
            self.lbl_total_reporte.configure(
                text="No se encontraron problemas de calidad de datos."
            )
        else:
            self.lbl_total_reporte.configure(
                text=f"Total de hallazgos distintos: {len(self.reporte)}"
            )

        nombre_archivo = os.path.basename(ruta)
        self.lbl_estado.configure(
            text=f"Archivo cargado: {nombre_archivo}  "
                 f"({df.shape[0]} registros, {df.shape[1]} columnas)"
        )
        self.btn_exportar.configure(state="normal")

    def exportar_reporte(self):
        if self.reporte is None:
            return

        ruta_sugerida = "reporte_problemas_encuesta.csv"
        if self.ruta_archivo:
            carpeta = os.path.dirname(self.ruta_archivo)
            ruta_sugerida = os.path.join(carpeta, ruta_sugerida)

        ruta_destino = filedialog.asksaveasfilename(
            title="Guardar reporte de problemas",
            initialfile=os.path.basename(ruta_sugerida),
            initialdir=os.path.dirname(ruta_sugerida) or ".",
            defaultextension=".csv",
            filetypes=[("Archivo CSV", "*.csv")],
        )
        if not ruta_destino:
            return

        try:
            self.reporte.to_csv(ruta_destino, index=False, encoding="utf-8-sig")
        except Exception as error:
            messagebox.showerror("Error al guardar el reporte", str(error))
            return

        messagebox.showinfo(
            "Reporte guardado", f"El reporte se guardo correctamente en:\n{ruta_destino}"
        )


def main():
    app = AplicacionEncuesta()
    app.mainloop()


if __name__ == "__main__":
    main()