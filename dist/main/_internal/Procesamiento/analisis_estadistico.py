import pandas as pd
import numpy as np
from scipy import stats
import matplotlib.pyplot as plt
import seaborn as sns

# Configuración visual para las gráficas
sns.set_theme(style="whitegrid")
plt.rcParams.update({'font.sans-serif': 'Arial', 'figure.autolayout': True})

def cargar_datos(ruta_archivo):
    """Carga el conjunto de datos normalizado (CSV o Excel)."""
    if ruta_archivo.endswith('.csv'):
        return pd.read_csv(ruta_archivo, encoding='utf-8-sig')
    return pd.read_excel(ruta_archivo)


# =============================================================================
# 1. NIVEL DE ACCESO Y USO DE TECNOLOGÍA (Tema 1, P1–P7)
# =============================================================================
def analizar_pregunta_1(df, cols_tema1):
    resumen = []
    for col in cols_tema1:
        serie = pd.to_numeric(df[col], errors='coerce').dropna()
        resumen.append({
            "Pregunta / Ítem": col,
            "Media": round(serie.mean(), 2) if len(serie) > 0 else 0,
            "Mediana": round(serie.median(), 2) if len(serie) > 0 else 0,
            "Desv. Estándar": round(serie.std(), 2) if len(serie) > 0 else 0,
            "N": serie.count()
        })
    
    tabla_resumen = pd.DataFrame(resumen)
    df['Indice_Tecnologia'] = df[cols_tema1].apply(pd.to_numeric, errors='coerce').mean(axis=1)
    promedio_global = round(df['Indice_Tecnologia'].mean(), 2)
    
    return tabla_resumen, promedio_global


# =============================================================================
# 2. NIVEL DE INTERÉS HACIA ÁREAS STEM (Tema 3) Y 
# 3. RANKING DE VALORACIÓN (Tema 3, P1–P8)
# =============================================================================
def analizar_preguntas_2_y_3(df, cols_tema3):
    resumen = []
    df_stem = df[cols_tema3].apply(pd.to_numeric, errors='coerce')
    
    for col in cols_tema3:
        serie = df_stem[col].dropna()
        pct_acuerdo = (serie >= 4).mean() * 100 if len(serie) > 0 else 0
        resumen.append({
            "Ítem STEM": col,
            "Media": round(serie.mean(), 2) if len(serie) > 0 else 0,
            "Mediana": round(serie.median(), 2) if len(serie) > 0 else 0,
            "Desv. Estándar": round(serie.std(), 2) if len(serie) > 0 else 0,
            "% de Acuerdo": f"{round(pct_acuerdo, 1)}%"
        })
    
    tabla_ranking = pd.DataFrame(resumen).sort_values(by="Media", ascending=False).reset_index(drop=True)
    df['Indice_STEM'] = df_stem.mean(axis=1)
    
    return tabla_ranking, round(df['Indice_STEM'].mean(), 2)


# =============================================================================
# 4. RELACIÓN ENTRE TECNOLOGÍA E INTERÉS EN STEM (Tema 1 vs Tema 3)
# =============================================================================
def analizar_pregunta_4(df):
    datos_limpios = df[['Indice_Tecnologia', 'Indice_STEM']].dropna()
    if len(datos_limpios) > 1:
        rho, p_value = stats.spearmanr(datos_limpios['Indice_Tecnologia'], datos_limpios['Indice_STEM'])
    else:
        rho, p_value = 0.0, 1.0
    
    tabla_resumen = pd.DataFrame([{
        "Relación": "Acceso Tecnología vs. Interés STEM",
        "Coeficiente Spearman (rho)": round(rho, 4),
        "p-valor": round(p_value, 5),
        "Significativo (p < 0.05)": "Sí" if p_value < 0.05 else "No"
    }])
    
    return tabla_resumen, datos_limpios, round(rho, 4), round(p_value, 5)


# =============================================================================
# 5. APOYO FAMILIAR VS. CONTINUIDAD DE ESTUDIOS
# =============================================================================
def analizar_pregunta_5(df, col_apoyo_fam, col_estudios_univ):
    if col_apoyo_fam and col_estudios_univ:
        crosstab = pd.crosstab(df[col_apoyo_fam], df[col_estudios_univ], normalize='index') * 100
        s_apoyo = pd.to_numeric(df[col_apoyo_fam], errors='coerce')
        s_estudios = pd.to_numeric(df[col_estudios_univ], errors='coerce')
        val_validos = pd.DataFrame({'apoyo': s_apoyo, 'estudios': s_estudios}).dropna()
        
        if len(val_validos) > 1:
            rho, p_val = stats.spearmanr(val_validos['apoyo'], val_validos['estudios'])
        else:
            rho, p_val = 0.0, 1.0
        return crosstab.round(2), round(rho, 4), round(p_val, 5)
    
    return pd.DataFrame([{"Mensaje": "Variables no encontradas"}]), 0.0, 1.0


# =============================================================================
# 6. INTERÉS EN STEM SEGÚN EL GRADO ESCOLAR
# =============================================================================
def analizar_pregunta_6(df, col_grado):
    if col_grado:
        grupos = [grupo['Indice_STEM'].dropna().values for _, grupo in df.groupby(col_grado)]
        if len(grupos) > 1:
            h_stat, p_val = stats.kruskal(*grupos)
        else:
            h_stat, p_val = 0.0, 1.0
        
        resumen_grado = df.groupby(col_grado)['Indice_STEM'].agg(['count', 'mean', 'median', 'std']).reset_index()
        resumen_grado.columns = ['Grado Escolar', 'N', 'Media', 'Mediana', 'Desv. Estándar']
        resumen_grado[['Media', 'Mediana', 'Desv. Estándar']] = resumen_grado[['Media', 'Mediana', 'Desv. Estándar']].round(2)
        return resumen_grado, round(h_stat, 4), round(p_val, 5)
    
    return pd.DataFrame([{"Mensaje": "Columna Grado no encontrada"}]), 0.0, 1.0


# =============================================================================
# 7. FACTORES QUE DIFICULTAN LA CONTINUIDAD
# =============================================================================
def analizar_pregunta_7(df, col_factores):
    if col_factores:
        frecuencias = df[col_factores].value_counts().reset_index()
        frecuencias.columns = ['Factor de Dificultad', 'Frecuencia (N)']
        frecuencias['Porcentaje (%)'] = ((frecuencias['Frecuencia (N)'] / frecuencias['Frecuencia (N)'].sum()) * 100).round(2)
        return frecuencias
    
    return pd.DataFrame([{"Mensaje": "Columna Factores no encontrada"}])


# =============================================================================
# 8. ESCOLARIDAD DE PADRES VS INTERÉS EN STEM
# =============================================================================
def analizar_pregunta_8(df, col_escolaridad_padres):
    if col_escolaridad_padres:
        s_esc = pd.to_numeric(df[col_escolaridad_padres], errors='coerce')
        val_validos = pd.DataFrame({'Escolaridad': s_esc, 'STEM': df['Indice_STEM']}).dropna()
        
        if len(val_validos) > 1:
            rho, p_val = stats.spearmanr(val_validos['Escolaridad'], val_validos['STEM'])
        else:
            rho, p_val = 0.0, 1.0
            
        resumen = df.groupby(col_escolaridad_padres)['Indice_STEM'].agg(['count', 'mean', 'median']).reset_index()
        resumen.columns = ['Escolaridad Tutor', 'N', 'Media STEM', 'Mediana STEM']
        resumen[['Media STEM', 'Mediana STEM']] = resumen[['Media STEM', 'Mediana STEM']].round(2)
        return resumen, round(rho, 4), round(p_val, 5)
        
    return pd.DataFrame([{"Mensaje": "Columna Escolaridad no encontrada"}]), 0.0, 1.0


# =============================================================================
# FUNCIÓN INTEGRADORA PARA MAIN.PY
# =============================================================================
def ejecutar_analisis_completo(df):
    """
    Función orquestadora requerida por la interfaz Tkinter en main.py.
    Identifica dinámicamente las columnas del dataset y ejecuta los análisis.
    """
    df_proc = df.copy()

    # Detección flexible de columnas según nombres de encabezado
    cols_t1 = [c for c in df_proc.columns if "tema 1" in c.lower() or c.startswith("P")][:7]
    cols_t3 = [c for c in df_proc.columns if "tema 3" in c.lower() or "stem" in c.lower()][:8]
    col_apoyo = next((c for c in df_proc.columns if "tema 2" in c.lower() or "apoyo" in c.lower()), None)
    col_vision = next((c for c in df_proc.columns if "tema 5" in c.lower() or "continuar" in c.lower() or "universidad" in c.lower()), None)
    col_grado = next((c for c in df_proc.columns if "grado" in c.lower() or "semestre" in c.lower()), None)
    col_factores = next((c for c in df_proc.columns if "dificult" in c.lower() or "factor" in c.lower() or "riesgo" in c.lower()), None)
    col_escolaridad = next((c for c in df_proc.columns if "tema 6" in c.lower() or "escolaridad" in c.lower() or "padres" in c.lower() or "tutor" in c.lower()), None)

    # Coincidencia por tipo de dato numérico como alternativa
    if len(cols_t1) < 7:
        cols_t1 = df_proc.select_dtypes(include=[np.number]).columns[:7].tolist()
    if len(cols_t3) < 8:
        cols_t3 = df_proc.select_dtypes(include=[np.number]).columns[7:15].tolist()

    # Ejecución de análisis individuales
    t_p1, prom_t1 = analizar_pregunta_1(df_proc, cols_t1)
    t_p3, ind_stem = analizar_preguntas_2_y_3(df_proc, cols_t3)
    t_p4, datos_p4, rho_p4, p_p4 = analizar_pregunta_4(df_proc)
    crosstab_p5, rho_p5, p_p5 = analizar_pregunta_5(df_proc, col_apoyo, col_vision)
    t_p6, h_stat_p6, p_p6 = analizar_pregunta_6(df_proc, col_grado)
    t_p7 = analizar_pregunta_7(df_proc, col_factores)
    t_p8, rho_p8, p_p8 = analizar_pregunta_8(df_proc, col_escolaridad)

    # Estructuración de resultados para la GUI
    resultados = {
        1: {"tabla": t_p1, "promedio_tema": prom_t1, "cols": cols_t1},
        2: {"tabla": t_p3, "indicador_stem": ind_stem},
        3: {"tabla": t_p3},
        4: {"tabla": t_p4, "datos": datos_p4, "rho": rho_p4, "p_val": p_p4},
        5: {"tabla": crosstab_p5, "rho": rho_p5, "p_val": p_p5, "col_apoyo": col_apoyo, "col_vision": col_vision},
        6: {"tabla": t_p6, "h_stat": h_stat_p6, "p_val": p_p6, "col_grado": col_grado},
        7: {"tabla": t_p7, "col_factores": col_factores},
        8: {"tabla": t_p8, "rho": rho_p8, "p_val": p_p8, "col_escolaridad": col_escolaridad}
    }

    return resultados, df_proc