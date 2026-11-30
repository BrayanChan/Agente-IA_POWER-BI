import re
import numpy as np
import pandas as pd
from scipy.stats import spearmanr, kruskal

# 1. Importación del módulo de la Red Neuronal (PyTorch)
from Procesamiento.red_neuronal.pytorch import analizar_y_predecir_con_red

COL_SEMESTRE = "Semestre"
COL_FACTOR = "Factor de mayor dificultad para continuidad"
COL_ESCOLARIDAD_MADRE = "[T6.1] Escolaridad de la Madre/Tutora"
COL_ESCOLARIDAD_PADRE = "[T6.3] Escolaridad del Padre/Tutor"
COL_APOYO_FAMILIAR = "[T2.1] Apoyo familiar en estudios"

ORDEN_ESCOLARIDAD = {
    "NINGUNO": 0, "NO SÉ": 0, "PRIMARIA": 1, "SECUNDARIA": 2,
    "BACHILLERATO": 3, "LICENCIATURA": 4, "MAESTRÍA": 5, "DOCTORADO": 6,
}


def _cols_tema(df, tema):
    patron = rf"^\[T{tema}\.\d+\]"
    return [c for c in df.columns if re.match(patron, c)]


def _tabla_medias(df, columnas, nombre_col_item):
    filas = []
    for col in columnas:
        etiqueta = re.sub(r"^\[T\d+\.\d+\]\s*", "", col)
        filas.append({
            nombre_col_item: etiqueta,
            "Media": round(df[col].mean(), 2),
            "Mediana": df[col].median(),
            "Desv. Std": round(df[col].std(), 2),
        })
    return pd.DataFrame(filas)


def ejecutar_analisis_completo(df):
    df = df.copy()
    resultados = {}

    cols_t1 = _cols_tema(df, 1)
    cols_t3 = _cols_tema(df, 3)
    cols_t5 = _cols_tema(df, 5)

    df["Indice_Tecnologia"] = df[cols_t1].mean(axis=1)
    df["Indice_STEM"] = df[cols_t3].mean(axis=1)
    df["Indice_Vision"] = df[cols_t5].mean(axis=1) if cols_t5 else np.nan

    # P1: Acceso y uso de tecnología
    tabla1 = _tabla_medias(df, cols_t1, "Pregunta / Ítem")
    resultados[1] = {"tabla": tabla1, "promedio_tema": round(df["Indice_Tecnologia"].mean(), 2)}

    # P2: Nivel de interés en STEM
    tabla2 = _tabla_medias(df, cols_t3, "Ítem STEM")
    resultados[2] = {"tabla": tabla2, "indicador_stem": round(df["Indice_STEM"].mean(), 2)}

    # P3: Ranking de aspectos STEM
    tabla3 = tabla2.sort_values("Media", ascending=False).reset_index(drop=True)
    resultados[3] = {"tabla": tabla3}

    # P4: Relación Tecnología vs. STEM
    rho4, p4 = map(float, spearmanr(df["Indice_Tecnologia"], df["Indice_STEM"]))
    resultados[4] = {
        "tabla": pd.DataFrame([{"Variable 1": "Indice_Tecnologia", "Variable 2": "Indice_STEM",
                                 "Spearman rho": round(rho4, 3), "p-valor": round(p4, 4)}]),
        "datos": df[["Indice_Tecnologia", "Indice_STEM"]],
        "rho": round(rho4, 3), "p_val": round(p4, 4),
    }

    # P5: Apoyo familiar vs Continuidad
    if COL_APOYO_FAMILIAR in df.columns and "Indice_Vision" in df.columns:
        bins_vision = pd.qcut(df["Indice_Vision"], 3, labels=["Bajo", "Medio", "Alto"], duplicates="drop")
        cruzada = pd.crosstab(df[COL_APOYO_FAMILIAR], bins_vision, normalize="index") * 100
        rho5, p5 = map(float, spearmanr(df[COL_APOYO_FAMILIAR], df["Indice_Vision"]))
        resultados[5] = {"tabla": cruzada.round(1), "col_apoyo": COL_APOYO_FAMILIAR,
                          "rho": round(rho5, 3), "p_val": round(p5, 4)}
    else:
        resultados[5] = {"tabla": pd.DataFrame(), "col_apoyo": None}

    # P6: Interés STEM por semestre / grado
    if COL_SEMESTRE in df.columns:
        grupos = [g["Indice_STEM"].dropna().values for _, g in df.groupby(COL_SEMESTRE)]
        h_stat, p6 = kruskal(*grupos) if len(grupos) > 1 else (np.nan, np.nan)
        tabla6 = df.groupby(COL_SEMESTRE)["Indice_STEM"].agg(["mean", "median", "count"]).reset_index()
        tabla6.columns = [COL_SEMESTRE, "Media", "Mediana", "N"]
        resultados[6] = {"tabla": tabla6, "col_grado": COL_SEMESTRE,
                          "h_stat": round(h_stat, 3), "p_val": round(p6, 4)}
    else:
        resultados[6] = {"tabla": pd.DataFrame(), "col_grado": None}

    # P7: Dificultades principales
    if COL_FACTOR in df.columns:
        conteo = df[COL_FACTOR].value_counts().reset_index()
        conteo.columns = ["Factor de Dificultad", "Frecuencia (N)"]
        conteo["Porcentaje (%)"] = round(conteo["Frecuencia (N)"] / len(df) * 100, 1)
        resultados[7] = {"tabla": conteo, "col_factores": COL_FACTOR}
    else:
        resultados[7] = {"tabla": pd.DataFrame(), "col_factores": None}

    # P8: Escolaridad de los padres vs STEM
    if COL_ESCOLARIDAD_MADRE in df.columns and COL_ESCOLARIDAD_PADRE in df.columns:
        df["Escolaridad_Max_Padres_Num"] = df[[COL_ESCOLARIDAD_MADRE, COL_ESCOLARIDAD_PADRE]].apply(
            lambda columna: columna.map(lambda v: ORDEN_ESCOLARIDAD.get(str(v).strip().upper(), np.nan))
        ).max(axis=1)
        etiqueta_inv = {v: k.title() for k, v in ORDEN_ESCOLARIDAD.items() if k != "NO SÉ"}
        df["Escolaridad_Max_Padres"] = df["Escolaridad_Max_Padres_Num"].map(etiqueta_inv)

        rho8, p8 = map(float, spearmanr(df["Escolaridad_Max_Padres_Num"], df["Indice_STEM"]))
        tabla8 = df.groupby("Escolaridad_Max_Padres")["Indice_STEM"].mean().reset_index()
        tabla8.columns = ["Escolaridad máxima de los padres", "Media Índice STEM"]
        resultados[8] = {"tabla": tabla8, "col_escolaridad": "Escolaridad_Max_Padres",
                          "rho": round(rho8, 3), "p_val": round(p8, 4)}
    else:
        resultados[8] = {"tabla": pd.DataFrame(), "col_escolaridad": None}

    # =========================================================================
    # P9: MODELO PREDICTIVO Y ATRIBUCIÓN CON RED NEURONAL (PyTorch)
    # =========================================================================
    features_prediccion = cols_t1 + (cols_t5 if cols_t5 else [])
    
    if features_prediccion and "Indice_STEM" in df.columns:
        res_nn = analizar_y_predecir_con_red(
            df=df,
            features_cols=features_prediccion,
            target_col="Indice_STEM",
            epochs=150,
            lr=0.005
        )
        resultados[9] = res_nn
    else:
        resultados[9] = {"tabla": pd.DataFrame(), "mse": None}

    return resultados, df

class NexusMLAgent:
    """
    Agente envoltorio para ejecutar el entrenamiento e inferencia PyTorch.
    """
    def __init__(self, df):
        self.df = df

    def entrenar_y_predecir(self, features_cols, target_col):
        return analizar_y_predecir_con_red(self.df, features_cols, target_col)