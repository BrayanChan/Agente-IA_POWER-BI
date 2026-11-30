import os
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import PromptTemplate



def consultar_nexus_ia(analisis_estadistico, pytorch, pregunta_usuario):
    """
    Agente Híbrido: Fusiona estadística (Pandas) + Predicciones (PyTorch) + Razonamiento (Gemini)
    """
    # 1. Verificamos que tengas tu clave de Google configurada
    if not os.environ.get("GOOGLE_API_KEY"):
        return "⚠️ [ERROR CRÍTICO] La variable de entorno GOOGLE_API_KEY no está configurada."

    try:
        # 2. Inicializamos el motor neuronal (Gemini 1.5 Flash)
        llm = ChatGoogleGenerativeAI(model="gemini-1.5-flash", temperature=0.1)
        
        # 3. Diseñamos el Prompt Maestro que unifica ambas fuentes
        template = """
        Eres NEXUS IA, un sistema híbrido avanzado que combina un motor de lenguaje con una Red Neuronal Predictiva (PyTorch).
        Tu objetivo es responder la pregunta del usuario analizando dos fuentes de datos de nuestra encuesta STEM.

        --- FUENTE 1: ESTADÍSTICA DESCRIPTIVA (Datos reales en bruto) ---
        {datos_estadisticos}

        --- FUENTE 2: DESCUBRIMIENTOS DE LA RED NEURONAL (Patrones y Predicciones) ---
        {insights_red}

        PREGUNTA DEL USUARIO: {pregunta}

        DIRECTIVAS:
        1. Actúa como un solo sistema. Analiza cómo la estadística respalda lo que la red neuronal descubrió.
        2. Si la pregunta es sobre el futuro o riesgos, dale prioridad a las métricas de la Red Neuronal (ej. Importancia de variables).
        3. Mantén un tono técnico, conciso y de reporte ejecutivo.
        4. Menciona explícitamente "Nuestro modelo predictivo indica..." o "El análisis estadístico muestra..." para dar peso a tu respuesta.
        """
        
        prompt = PromptTemplate.from_template(template)
        cadena = prompt | llm
        
        # 4. Inyectamos los datos y ejecutamos
        respuesta = cadena.invoke({
            "datos_estadisticos": analisis_estadistico,
            "insights_red": pytorch,
            "pregunta": pregunta_usuario
        })
        
        return respuesta.content

    except Exception as e:
        return f"⚠️ [FALLA DEL SISTEMA NEURONAL] Ocurrió un error en la inferencia: {str(e)}"