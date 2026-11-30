import torch
import torch.nn as nn
import torch.optim as optim
import pandas as pd
import numpy as np

# =============================================================================
# 1. ARQUITECTURA DE LA RED NEURONAL PREDICTIVA (MLP)
# =============================================================================

class RedAnalisisPredictiva(nn.Module):
    """
    Perceptrón Multicapa (MLP) para modelar y predecir índices continuos
    (ej. Indice_STEM) a partir de las variables de la encuesta.
    """
    def __init__(self, input_dim):
        super(RedAnalisisPredictiva, self).__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, 64),
            nn.BatchNorm1d(64),
            nn.ReLU(),
            nn.Dropout(0.2),
            
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Dropout(0.1),
            
            nn.Linear(32, 16),
            nn.ReLU(),
            
            nn.Linear(16, 1)  # Predicción continua
        )

    def forward(self, x):
        return self.net(x)


# =============================================================================
# 2. ENTRENAMIENTO, EVALUACIÓN E IMPORTANCIA DE ATRIBUTOS
# =============================================================================

def analizar_y_predecir_con_red(df, features_cols, target_col, epochs=150, lr=0.005):
    """
    Entrena el modelo PyTorch para predecir target_col en función de features_cols.
    Calcula el Error Cuadrático Medio (MSE) e infiere la importancia de atributos.
    """
    df_clean = df[features_cols + [target_col]].dropna()

    if len(df_clean) < 10:
        return {"tabla": pd.DataFrame(), "mse": None, "error": "Datos insuficientes"}

    # Preparación y conversión a tensores
    X_raw = df_clean[features_cols].values.astype(np.float32)
    y_raw = df_clean[target_col].values.astype(np.float32).reshape(-1, 1)

    X_tensor = torch.tensor(X_raw, dtype=torch.float32)
    y_tensor = torch.tensor(y_raw, dtype=torch.float32)

    # Normalización Z-Score
    X_mean, X_std = X_tensor.mean(dim=0), X_tensor.std(dim=0) + 1e-8
    X_norm = (X_tensor - X_mean) / X_std

    # Inicialización
    modelo = RedAnalisisPredictiva(input_dim=len(features_cols))
    criterio = nn.MSELoss()
    optimizador = optim.AdamW(modelo.parameters(), lr=lr, weight_decay=0.01)

    # Entrenamiento
    modelo.train()
    for _ in range(epochs):
        optimizador.zero_grad()
        predicciones = modelo(X_norm)
        loss = criterio(predicciones, y_tensor)
        loss.backward()
        optimizador.step()

    # Evaluación e Inferencia de Importancia de Atributos (Grad-based Feature Importance)
    modelo.eval()
    X_norm_grad = X_norm.clone().detach().requires_grad_(True)

    predicciones_finales = modelo(X_norm_grad)
    mse_final = criterio(predicciones_finales, y_tensor).item()

    # Retropropagación respecto a las entradas para obtener la sensibilidad/importancia
    predicciones_finales.sum().backward()
    gradientes = X_norm_grad.grad
    if gradientes is None:
        raise RuntimeError("No se pudieron calcular los gradientes de las entradas.")
    importancias = gradientes.abs().mean(dim=0).cpu().numpy()

    # Normalizar importancias a suma 1.0 (100%)
    importancias_relativas = importancias / (importancias.sum() + 1e-8)

    # Construir Tabla de Resultados para la GUI y Excel
    tabla_importancia = pd.DataFrame({
        "Variable": features_cols,
        "Importancia_Relativa": np.round(importancias_relativas, 4)
    }).sort_values("Importancia_Relativa", ascending=False).reset_index(drop=True)

    return {
        "tabla": tabla_importancia,
        "mse": round(mse_final, 4),
        "modelo": modelo
    }