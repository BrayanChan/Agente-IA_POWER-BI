"""
Programa principal (con interfaz grafica)
Encuesta para diseno del agente de IA (nivel medio superior)

Este archivo SOLO contiene la interfaz grafica (ventana, botones,
pestanas, tablas). Toda la logica de carga, exploracion, validacion,
clasificacion y generacion del reporte vive en los modulos dentro de
Procesamiento/ y se importa desde ahi.

Ejecutar con: python main.py
(la carpeta Procesamiento debe estar junto a este archivo)

Requiere: pandas, openpyxl (para leer .xlsx), tkinter
    pip install pandas openpyxl
"""
import os
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

# Agregar la carpeta Procesamiento al path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "Procesamiento"))

from cargar_datos import leer_archivo
from exploracion import texto_resumen_exploratorio, obtener_primeros_registros
from reportes import generar_reporte
import pandas as pd


class AplicacionEncuesta(tk.Tk):
    """Ventana principal: permite elegir el archivo, muestra el resumen
    exploratorio y el reporte de problemas en tablas, y permite exportar
    el reporte a CSV."""

    def __init__(self):
        super().__init__()
        self.title("Analisis de calidad de datos - Encuesta STEM")
        self.geometry("1250x700")
        self.minsize(850, 500)

        self.df = None
        self.reporte = None
        self.ruta_archivo = None

        self._construir_widgets()

    # ------------------------------------------------------------------
    # Construccion de la interfaz
    # ------------------------------------------------------------------

    def _construir_widgets(self):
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

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        pestana_resumen = ttk.Frame(self.notebook)
        pestana_reporte = ttk.Frame(self.notebook)
        self.notebook.add(pestana_resumen, text="Resumen exploratorio")
        self.notebook.add(pestana_reporte, text="Reporte de problemas")

        # --- Pestana Resumen ---
        self.texto_resumen = scrolledtext.ScrolledText(
            pestana_resumen, wrap="none", font=("Consolas", 10), height=14
        )
        self.texto_resumen.pack(fill="both", expand=False, padx=8, pady=(8, 4))
        self.texto_resumen.configure(state="disabled")

        ttk.Label(
            pestana_resumen, text="Primeros registros del conjunto de datos:"
        ).pack(anchor="w", padx=8)

        self.tabla_head = self._crear_tabla(pestana_resumen)

        # --- Pestana Reporte ---
        ttk.Label(
            pestana_reporte,
            text="Problemas de calidad encontrados y registros afectados:"
        ).pack(anchor="w", padx=8, pady=(8, 0))

        columnas_reporte = [
            "Tipo de problema", "Variable afectada", "Cantidad de registros",
            "Registros afectados", "Valores encontrados",
        ]
        self.tabla_reporte = self._crear_tabla(pestana_reporte, columnas=columnas_reporte)

        self.lbl_total_reporte = ttk.Label(pestana_reporte, text="")
        self.lbl_total_reporte.pack(anchor="w", padx=8, pady=(4, 8))

    def _crear_tabla(self, contenedor, columnas=None):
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
        tabla.delete(*tabla.get_children())

        columnas = list(df_tabla.columns)
        tabla.configure(columns=columnas)
        for col in columnas:
            tabla.heading(col, text=col)
            if len(df_tabla) > 0:
                longitud_maxima = max(len(str(col)), df_tabla[col].astype(str).str.len().max())
            else:
                longitud_maxima = len(str(col))
            ancho = min(max(longitud_maxima * 8 + 20, 120), 500)
            tabla.column(col, width=int(ancho), anchor="w", stretch=True)

        for _, fila in df_tabla.iterrows():
            valores = ["" if pd.isna(v) else str(v) for v in fila]
            tabla.insert("", "end", values=valores)

    def _set_texto(self, widget, contenido):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", contenido)
        widget.configure(state="disabled")

    # ------------------------------------------------------------------
    # Acciones
    # ------------------------------------------------------------------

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
            return

        try:
            df = leer_archivo(ruta)
        except Exception as error:
            messagebox.showerror("Error al leer el archivo", str(error))
            return

        self.ruta_archivo = ruta
        self.df = df
        self.reporte = generar_reporte(df)

        self._set_texto(self.texto_resumen, texto_resumen_exploratorio(df))
        self._llenar_tabla(self.tabla_head, obtener_primeros_registros(df))
        self._llenar_tabla(self.tabla_reporte, self.reporte)

        if self.reporte.empty:
            self.lbl_total_reporte.configure(text="No se encontraron problemas de calidad de datos.")
        else:
            self.lbl_total_reporte.configure(text=f"Total de hallazgos distintos: {len(self.reporte)}")

        nombre_archivo = os.path.basename(ruta)
        self.lbl_estado.configure(
            text=f"Archivo cargado: {nombre_archivo}  ({df.shape[0]} registros, {df.shape[1]} columnas)"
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

        messagebox.showinfo("Reporte guardado", f"El reporte se guardo correctamente en:\n{ruta_destino}")


def main():
    app = AplicacionEncuesta()
    app.mainloop()


if __name__ == "__main__":
    main()