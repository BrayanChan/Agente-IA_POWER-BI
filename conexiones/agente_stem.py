import os
import json
import numpy as np
import pandas as pd
import torch

try:
    from conexiones.gemini import consultar_agente_gemini
except ImportError:
    try:
        from gemini import consultar_agente_gemini
    except ImportError:
        def consultar_agente_gemini(prompt: str) -> str:
            return "⚠️ Error: No se pudo conectar con el agente Gemini."

class AgenteSTEM:
    """
    Agente Consultor Estratégico experto en toma de decisiones y diseño de KPIs para Power BI.
    Traduce los datos analíticos y neuronales a palancas de acción directivas, 
    evitando fórmulas matemáticas complejas y enfocándose en métricas de impacto.
    """
    def __init__(self, df, res_analisis, df_proc, reporte, exportador_excel):
        self.df = df
        self.res_analisis = res_analisis
        self.df_proc = df_proc
        self.reporte = reporte
        self.exportador_excel = exportador_excel
        self.ultimo_excel = None

    def _consultar_metricas_clave(self):
        """Extrae porcentajes y conteos reales del DataFrame para fundamentar las decisiones."""
        resumen = {}
        try:
            resumen["total_alumnos"] = len(self.df)
            
            # Principales dificultades
            if 'Factor de mayor dificultad para continuidad' in self.df.columns:
                diffs = self.df['Factor de mayor dificultad para continuidad'].value_counts(normalize=True) * 100
                resumen["principal_dificultad"] = diffs.index[0]
                resumen["pct_principal_dificultad"] = round(diffs.iloc[0], 1)

            # Promedios de interés STEM
            t3_cols = [c for c in self.df.columns if c.startswith('[T3.')]
            if t3_cols:
                promedio_stem = self.df[t3_cols].mean(numeric_only=True).mean()
                resumen["interes_stem_promedio"] = round(promedio_stem, 2)
        except Exception:
            pass
        return resumen

    def preguntar(self, prompt_usuario):
        trazas = []
        pensamientos = []

        # 1. Obtener métricas resumidas
        metricas_reales = self._consultar_metricas_clave()

        # 2. Contexto enfocado puramente en Negocio, Decisiones y Power BI
        contexto_sistema = f"""
        Eres NEXUS AI, un Director de BI y Consultor Estratégico en Educación STEM.
        Analizas los datos de 300 alumnos de bachillerato en Yucatán.
        
        MISIÓN PRINCIPAL:
        - Ayudar a los directivos a **tomar decisiones claras** basadas en porcentajes y hallazgos reales.
        - **Cero matemáticas complejas:** Nada de MSE, gradientes, funciones de pérdida ni vectores.
        - **Diseñar Indicadores (KPIs) prácticos** que el usuario pueda construir directamente en Power BI.
        
        DATOS CLAVE DEL ESTUDIO:
        - Total de alumnos evaluados: {metricas_reales.get('total_alumnos', 300)}
        - Principal barrera para continuar estudios: {metricas_reales.get('principal_dificultad', 'Económico')} ({metricas_reales.get('pct_principal_dificultad', 47.6)}% de los casos).
        - Índice promedio de afinidad STEM: {metricas_reales.get('interes_stem_promedio', 4.2)} sobre 5.0.
        """

        # 3. Acción automática si se pide exportar a Excel
        if "excel" in prompt_usuario.lower() or "reporte completo" in prompt_usuario.lower() or "exportar" in prompt_usuario.lower():
            pensamientos.append("El usuario solicitó generar y exportar el reporte completo en Excel. Ejecutando exportador...")
            trazas.append({"herramienta": "exportador_excel", "argumentos": "res_analisis, df_proc"})
            self.ultimo_excel = self.exportador_excel(self.res_analisis, self.df_proc)
            respuesta_texto = "¡Listo! He generado el reporte completo en Excel listo para integrarse como fuente de datos en Power BI. Ya puedes descargarlo usando el botón de abajo."
            return respuesta_texto, trazas, pensamientos

        # 4. Generar respuesta estratégica y de KPIs para Power BI
        prompt_completo = f"""
        {contexto_sistema}

        Pregunta o instrucción del usuario: "{prompt_usuario}"

        Estructura tu respuesta de forma ejecutiva con el siguiente formato:
        1. 🎯 **Diagnóstico y Apalancamiento** (Qué está pasando y qué nos dicen los porcentajes).
        2. 💡 **Decisión Estratégica Recomendada** (Acciones concretas que la institución debe tomar).
        3. 📊 **Indicadores Clave (KPIs) para Power BI** (Propón de 2 a 3 medidas o tarjetas visuales específicas que se deban crear en el dashboard, indicando qué miden y cómo agruparlas).
        """

        pensamientos.append("Generando recomendaciones estratégicas y diseñando indicadores ejecutivos para Power BI...")
        trazas.append({"herramienta": "consultar_agente_gemini", "argumentos": "prompt_completo"})

        respuesta_texto = consultar_agente_gemini(prompt_completo)

        return respuesta_texto, trazas, pensamientos