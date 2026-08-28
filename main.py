"""
Programa principal (con interfaz grafica)
Encuesta para diseño del agente de IA (nivel medio superior)
"""
import os
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

# Integración de Matplotlib con Tkinter
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd

# Agregar la carpeta Procesamiento al path de Python
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "Procesamiento"))

from cargar_datos import leer_archivo
from exploracion import texto_resumen_exploratorio, obtener_primeros_registros
from reportes import generar_reporte
from normalizacion import ejecutar_normalizacion, guardar_datos_normalizados
from analisis_estadistico import ejecutar_analisis_completo
from normalizacion import ejecutar_normalizacion, corregir_especialidad


class AplicacionEncuesta(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title("Análisis de calidad y estadística - Encuesta STEM")
        self.geometry("1250x750")
        self.minsize(850, 500)

        self.df = None
        self.reporte = None
        self.ruta_archivo = None
        self.canvas_grafica = None

        self._construir_widgets()

    def _construir_widgets(self):
        barra = ttk.Frame(self, padding=10)
        barra.pack(side="top", fill="x")

        self.btn_abrir = ttk.Button(
            barra, text="Seleccionar archivo...", command=self.seleccionar_archivo
        )
        self.btn_abrir.pack(side="left")

        self.btn_normalizar = ttk.Button(
            barra, text="Normalizar y Exportar Dataset...",
            command=self.normalizar_y_exportar, state="disabled"
        )
        self.btn_normalizar.pack(side="left", padx=(10, 0))

        self.btn_analizar = ttk.Button(
            barra, text="Ejecutar Análisis Estadístico",
            command=self.ejecutar_analisis_gui, state="disabled"
        )
        self.btn_analizar.pack(side="left", padx=(10, 0))

        self.lbl_estado = ttk.Label(barra, text="Ningún archivo cargado.")
        self.lbl_estado.pack(side="left", padx=(15, 0))

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        pestana_resumen = ttk.Frame(self.notebook)
        pestana_reporte = ttk.Frame(self.notebook)
        pestana_estadistica = ttk.Frame(self.notebook)

        self.notebook.add(pestana_resumen, text="Resumen exploratorio")
        self.notebook.add(pestana_reporte, text="Reporte de problemas")
        self.notebook.add(pestana_estadistica, text="Análisis Estadístico")

        # --- Pestaña Resumen ---
        self.texto_resumen = scrolledtext.ScrolledText(
            pestana_resumen, wrap="none", font=("Consolas", 10), height=14
        )
        self.texto_resumen.pack(fill="both", expand=False, padx=8, pady=(8, 4))
        self.texto_resumen.configure(state="disabled")

        ttk.Label(
            pestana_resumen, text="Primeros registros del conjunto de datos:"
        ).pack(anchor="w", padx=8)

        self.tabla_head = self._crear_tabla(pestana_resumen)

        # --- Pestaña Reporte ---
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

        # --- Pestaña Análisis Estadístico ---
        sub_frame_ctrl = ttk.Frame(pestana_estadistica, padding=5)
        sub_frame_ctrl.pack(side="top", fill="x")

        ttk.Label(sub_frame_ctrl, text="Selecciona la pregunta de investigación:").pack(side="left", padx=5)
        self.combo_preguntas = ttk.Combobox(
            sub_frame_ctrl,
            state="readonly",
            width=55
        )
        self.combo_preguntas.pack(side="left", padx=5)
        self.combo_preguntas.bind("<<ComboboxSelected>>", lambda e: self.actualizar_grafica_gui())

        panel_split = ttk.PanedWindow(pestana_estadistica, orient="horizontal")
        panel_split.pack(fill="both", expand=True, padx=5, pady=5)

        frame_tabla_stat = ttk.Frame(panel_split)
        self.frame_grafica = ttk.Frame(panel_split)

        panel_split.add(frame_tabla_stat, weight=1)
        panel_split.add(self.frame_grafica, weight=2)

        self.tabla_estadistica = self._crear_tabla(frame_tabla_stat)

    def _crear_tabla(self, contenedor, columnas=None):
        marco = ttk.Frame(contenedor)
        marco.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        columnas = columnas or []
        tabla = ttk.Treeview(marco, columns=columnas, show="headings")

        for col in columnas:
            tabla.heading(col, text=col)
            tabla.column(col, width=150, anchor="w", stretch=True)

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
            ancho = min(max(longitud_maxima * 8 + 20, 100), 400)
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
            title="Selecciona el archivo de respuestas",
            filetypes=[("Archivos Excel o CSV", "*.xlsx *.xls *.csv")]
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

        nombre_archivo = os.path.basename(ruta)
        self.lbl_estado.configure(
            text=f"Cargado: {nombre_archivo} ({df.shape[0]} reg, {df.shape[1]} cols)"
        )
        self.btn_normalizar.configure(state="normal")
        self.btn_analizar.configure(state="normal")

    def normalizar_y_exportar(self):
        if self.df is None:
            return
        base, ext = os.path.splitext(self.ruta_archivo)
        ruta_destino = filedialog.asksaveasfilename(
            initialfile=f"{os.path.basename(base)}_NORMALIZADO{ext}",
            defaultextension=ext,
            filetypes=[("Excel", "*.xlsx"), ("CSV", "*.csv")]
        )
        if ruta_destino:
            df_norm = ejecutar_normalizacion(self.df)
            guardar_datos_normalizados(df_norm, ruta_destino)
            messagebox.showinfo("Completado", "Dataset normalizado guardado.")

    def ejecutar_analisis_gui(self):
        """Ejecuta los cálculos estadísticos para las 8 preguntas."""
        if self.df is None:
            return

        df_norm = ejecutar_normalizacion(self.df)
        self.res_analisis, self.df_proc_analisis = ejecutar_analisis_completo(df_norm)

        self.combo_preguntas['values'] = [
            "1. Acceso y uso de tecnología (Tema 1, P1-P7)",
            "2. Nivel de interés en STEM (Tema 3)",
            "3. Ranking de valoración de aspectos STEM (Tema 3, P1-P8)",
            "4. Relación Tecnología vs. Interés STEM",
            "5. Apoyo familiar vs. Continuidad universitaria/STEM",
            "6. Interés en STEM según el Grado Escolar",
            "7. Factores que dificultan la continuidad profesional",
            "8. Escolaridad de los padres/tutores vs. Interés STEM"
        ]
        self.combo_preguntas.current(0)
        self.notebook.select(2)
        self.actualizar_grafica_gui()

    def actualizar_grafica_gui(self):
        """Renderiza la tabla y gráfica para la pregunta elegida."""
        if not hasattr(self, 'res_analisis'):
            return

        idx = self.combo_preguntas.current() + 1
        data = self.res_analisis.get(idx)

        # Destruir canvas previo si existe
        if self.canvas_grafica:
            self.canvas_grafica.get_tk_widget().destroy()

        self._llenar_tabla(self.tabla_estadistica, data["tabla"])

        # Cierra todas las figuras de Matplotlib anteriores para liberar memoria
        plt.close('all')

        fig, ax = plt.subplots(figsize=(6.5, 4.2), dpi=100)

        if idx == 1:
            sns.barplot(data=data["tabla"], x="Media", y="Pregunta / Ítem", hue="Pregunta / Ítem", legend=False, ax=ax, palette="Blues_d")
            ax.set_title(f"P1: Acceso y Uso de Tecnología (Promedio Tema: {data['promedio_tema']})")

        elif idx == 2:
            sns.barplot(data=data["tabla"], x="Media", y="Ítem STEM", hue="Ítem STEM", legend=False, ax=ax, palette="Greens_d")
            ax.set_title(f"P2: Interés en STEM (Indicador Global: {data['indicador_stem']})")

        elif idx == 3:
            sns.barplot(data=data["tabla"], x="Media", y="Ítem STEM", hue="Ítem STEM", legend=False, ax=ax, palette="viridis")
            ax.set_title("P3: Ranking de Aspectos STEM (Mayor a Menor Valoración)")

        elif idx == 4:
            sns.regplot(data=data["datos"], x="Indice_Tecnologia", y="Indice_STEM", ax=ax, color="teal")
            ax.set_title(f"P4: Dispersión (Spearman rho = {data['rho']}, p = {data['p_val']})")

        elif idx == 5:
            if "col_apoyo" in data and data["col_apoyo"]:
                sns.heatmap(data["tabla"], annot=True, fmt=".1f", cmap="YlGnBu", ax=ax)
                ax.set_title(f"P5: Apoyo vs. Visión (% Fila) | rho={data['rho']}, p={data['p_val']}")
            else:
                ax.text(0.5, 0.5, "Sin variables para P5", ha='center')

        elif idx == 6:
            if "col_grado" in data and data["col_grado"]:
                sns.boxplot(data=self.df_proc_analisis, x=data["col_grado"], y="Indice_STEM", hue=data["col_grado"], legend=False, ax=ax, palette="Set2")
                ax.set_title(f"P6: Interés STEM por Grado (Kruskal-Wallis H={data['h_stat']}, p={data['p_val']})")
            else:
                ax.text(0.5, 0.5, "Sin columna de Grado", ha='center')

        elif idx == 7:
            if "col_factores" in data and data["col_factores"]:
                ax.pie(data["tabla"]["Frecuencia (N)"], labels=data["tabla"]["Factor de Dificultad"], autopct='%1.1f%%', colors=sns.color_palette("Set3"))
                ax.set_title("P7: Principales Dificultades para Continuidad")
            else:
                ax.text(0.5, 0.5, "Sin datos de factores", ha='center')

        elif idx == 8:
            if "col_escolaridad" in data and data["col_escolaridad"]:
                sns.pointplot(data=self.df_proc_analisis, x=data["col_escolaridad"], y="Indice_STEM", ax=ax, color="purple")
                ax.set_title(f"P8: Escolaridad Tutor vs STEM (Spearman rho={data['rho']}, p={data['p_val']})")
            else:
                ax.text(0.5, 0.5, "Sin datos de Escolaridad", ha='center')

        plt.tight_layout()

        self.canvas_grafica = FigureCanvasTkAgg(fig, master=self.frame_grafica)
        self.canvas_grafica.draw()
        self.canvas_grafica.get_tk_widget().pack(fill="both", expand=True)


def main():
    app = AplicacionEncuesta()
    app.mainloop()


if __name__ == "__main__":
    main()