# NEXUS AI · backend de consola

Esta copia reúne el vigilante y los módulos de procesamiento existentes con un
punto de entrada por consola. No incorpora las interfaces web o de escritorio,
la configuración de Supabase, secretos, datos históricos ni ejecutables.

## Flujo

1. `agente_consola.py` recibe comandos y muestra las actualizaciones del proceso.
2. Después de leer y validar cada archivo, el agente pregunta si se desea
   exportar un reporte de calidad. Si aceptas, revisa las respuestas originales
   antes de normalizarlas y guarda el reporte en `Salida/<año>/`.
3. `orquestador.py` conserva la secuencia existente de normalización, limpieza,
   análisis e interpretación. NEXUS redacta primero una lectura local basada en
   las cifras del período; si Gemini no responde, esa lectura se conserva.
   Al terminar el análisis,
   pregunta si deseas un PDF profesional con la lectura del período, KPI y DAX
   para Power BI; si aceptas, lo guarda en `Salida/<año>/`.
4. El procesamiento separa las respuestas por año y guarda los datos limpios,
   el reporte estadístico, las gráficas y el PDF opcional en `Salida/<año>/`.
   El archivo original procesado pasa a `Historico/`.
5. El agente guarda ejecuciones y reglas confirmadas por el usuario en archivos
   JSONL locales. Las reglas no cambian el código ni el procesamiento por sí
   solas: se comparten con Gemini al usar `consultar`.

## Inicio

Instala las dependencias indicadas en `requirements.txt` y ejecuta:

```text
python agente_consola.py
```

Gemini es opcional. Para activarlo, configura `GEMINI_API_KEY` en el entorno.
El procesamiento existente puede ejecutarse sin una clave; la interpretación
remota se indicará como no disponible.

## Comandos

- `ayuda`: muestra los comandos.
- `estado`: informa las carpetas y si existen salidas generadas.
- `procesar archivo.xlsx`: procesa un archivo ubicado dentro de `Entrada/`.
- `vigilar`: inicia el vigilante existente.
- `historial`: muestra las últimas ejecuciones iniciadas desde la consola.
- `aprender <regla>`: guarda una regla de trabajo que indiques explícitamente.
- `consultar <pregunta>`: consulta a Gemini con las reglas locales guardadas.
- `salir`: cierra la consola.

El orquestador mueve a `Historico/` los archivos procesados correctamente. La
consola restringe `procesar` a archivos dentro de `Entrada/` para evitar mover
accidentalmente otros archivos.
