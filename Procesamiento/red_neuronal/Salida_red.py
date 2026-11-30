import json
import logging
import os
import re
import matplotlib.pyplot as plt
import seaborn as sns

try:
  from conexiones.gemini import consultar_json_gemini
except ImportError:
  # Las gráficas temáticas asistidas por Gemini son opcionales.
  def consultar_json_gemini(prompt: str, esquema: dict) -> str:
    _ = prompt, esquema
    return (
        "⚠️ Error crítico: No se pudo importar la función consultar_json_gemini"
        " desde gemini.py"
    )


ESQUEMA_GRAFICAS = {
    "type": "ARRAY",
    "items": {
        "type": "OBJECT",
        "properties": {
            "id": {"type": "INTEGER"},
            "titulo": {"type": "STRING"},
            "variable_x": {"type": "STRING"},
            "variable_y": {"type": "STRING"},
            "tipo": {"type": "STRING", "enum": ["scatter", "boxplot", "bar", "hist"]},
            "justificacion": {"type": "STRING"},
        },
        "required": [
            "id", "titulo", "variable_x", "variable_y", "tipo", "justificacion"
        ],
        "propertyOrdering": [
            "id", "titulo", "variable_x", "variable_y", "tipo", "justificacion"
        ],
    },
}


def _extraer_json(respuesta):
  """Acepta JSON directo y, como respaldo, JSON rodeado de texto o Markdown."""
  if not isinstance(respuesta, str):
    return None

  candidatos = [respuesta.strip()]
  candidatos.extend(
      match.group(1).strip()
      for match in re.finditer(r"```(?:json)?\s*(.*?)```", respuesta, re.IGNORECASE | re.DOTALL)
  )
  for candidato in candidatos:
    try:
      return json.loads(candidato)
    except json.JSONDecodeError:
      pass

  # Busca el primer arreglo/objeto JSON si el modelo agregó una frase alrededor.
  decoder = json.JSONDecoder()
  for posicion, caracter in enumerate(respuesta):
    if caracter in "[{":
      try:
        valor, _ = decoder.raw_decode(respuesta[posicion:])
        return valor
      except json.JSONDecodeError:
        continue
  return None


def generar_6_graficas_dinamicas_ia(resultado_pytorch, df, carpeta_salida="Salida"):
  """Toma la importancia de PyTorch, utiliza tu función robusta

  `consultar_json_gemini` para pedir 6 nuevas gráficas temáticas
  y las genera automáticamente en la carpeta Salida.
  """
  print(
      "🧠 [IA] Analizando pesos de la red neuronal para proponer 6 nuevas"
      " gráficas temáticas..."
  )

  # 1. Extraemos los atributos más importantes detectados por la red neuronal
  top_features = resultado_pytorch["tabla"].head(8).to_dict(orient="records")
  mse = resultado_pytorch["mse"]
  columnas_disponibles = list(df.columns)

  # 2. Prompt estricto pidiendo exactamente 6 gráficas nuevas
  prompt = f"""
    Actúa como un Científico de Datos Senior y Arquitecto de Business Intelligence.
    He entrenado una red neuronal (MLP en PyTorch) con un MSE de {mse}.
    Las variables con mayor peso e influencia detectadas por los gradientes de la red son:
    {json.dumps(top_features, indent=2)}

    Columnas totales disponibles en el DataFrame: {columnas_disponibles}

    Tu tarea es diseñar **exactamente 6 nuevas gráficas analíticas y temáticas** que descubran patrones profundos 
    que NO formen parte de un reporte estadístico básico, utilizando los cruces más inteligentes posibles según la red neuronal.

    Devuelve exclusivamente un arreglo JSON válido con exactamente 6 elementos.
    No agregues explicaciones, encabezados ni bloques Markdown. Usa solamente
    columnas que existan exactamente en la lista disponible y uno de estos tipos:
    scatter, boxplot, bar o hist. La respuesta debe cumplir el esquema JSON solicitado.
    [
      {{
        "id": 1,
        "titulo": "Título descriptivo de la gráfica 1",
        "variable_x": "nombre_exacto_columna_1",
        "variable_y": "nombre_exacto_columna_2",
        "tipo": "scatter (o boxplot o bar o hist)",
        "justificacion": "Por qué este cruce es clave basándose en la red neuronal"
      }},
    ]
    """

  # 3. Solicita JSON estructurado y conserva un parser tolerante como respaldo.
  respuesta_texto = consultar_json_gemini(prompt, ESQUEMA_GRAFICAS)
  temas_graficas = _extraer_json(respuesta_texto)

  if not isinstance(temas_graficas, list) or len(temas_graficas) != 6:
    logging.warning(
        "Gemini no devolvió una lista JSON válida de 6 gráficas; "
        "se omiten las gráficas temáticas. Respuesta: %s",
        str(respuesta_texto)[:240],
    )
    return []

  campos_requeridos = {
      "id", "titulo", "variable_x", "variable_y", "tipo", "justificacion"
  }
  tipos_validos = {"scatter", "boxplot", "bar", "hist"}
  for indice, item in enumerate(temas_graficas, start=1):
    if (
        not isinstance(item, dict)
        or not campos_requeridos.issubset(item)
        or item["tipo"] not in tipos_validos
        or item["variable_x"] not in columnas_disponibles
        or item["variable_y"] not in columnas_disponibles
    ):
      logging.warning(
          "Gemini devolvió una gráfica inválida (#%s); se omite el conjunto temático.",
          indice,
      )
      return []

  # 4. Generación automática de las 6 gráficas con Matplotlib y Seaborn
  rutas_graficas_generadas = []
  sns.set_theme(style="whitegrid")

  for item in temas_graficas:
    fig, ax = plt.subplots(figsize=(8, 5))
    var_x = item["variable_x"]
    var_y = item["variable_y"]
    tipo = item["tipo"]

    # Validamos que las columnas existan realmente en el DataFrame
    if var_x in df.columns and var_y in df.columns:
      if tipo == "scatter":
        sns.scatterplot(
            data=df, x=var_x, y=var_y, alpha=0.7, ax=ax, color="indigo"
        )
      elif tipo == "boxplot":
        sns.boxplot(data=df, x=var_x, y=var_y, ax=ax, palette="Set2")
      elif tipo == "bar":
        sns.barplot(data=df, x=var_x, y=var_y, ax=ax, palette="viridis")
      else:
        sns.histplot(data=df, x=var_x, kde=True, ax=ax, color="teal")

      ax.set_title(item["titulo"], fontsize=12, fontweight="bold", pad=15)
      ax.set_xlabel(var_x, fontsize=10)
      ax.set_ylabel(var_y, fontsize=10)
      plt.xticks(rotation=30, ha="right")
      plt.tight_layout()

      # Guardar la gráfica en la carpeta de Salida
      os.makedirs(carpeta_salida, exist_ok=True)
      ruta_img = os.path.join(carpeta_salida, f"grafica_ia_{item['id']}.png")
      plt.savefig(ruta_img, dpi=300)
      plt.close(fig)

      rutas_graficas_generadas.append({
          "id": item["id"],
          "titulo": item["titulo"],
          "justificacion": item["justificacion"],
          "ruta": ruta_img,
      })
      print(f"   ✔ [IA] Gráfica temática {item['id']}/6 generada con éxito.")

  return rutas_graficas_generadas
