"""Agente de consola para NEXUS AI, conectado al orquestador existente."""

from __future__ import annotations

import json
import logging
import re
import shlex
import shutil
import sys
import textwrap
from datetime import datetime, timezone
from pathlib import Path

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.text import Text

    _RICH_DISPONIBLE = True
    _CONSOLA_RICH = Console()
except ImportError:
    Console = Panel = Text = None
    _RICH_DISPONIBLE = False
    _CONSOLA_RICH = None

from orquestador import (
    CARPETA_ENTRADA,
    CARPETA_HISTORICO,
    CARPETA_SALIDA,
    INTERVALO,
    RUTA_DATOS_PROCESADOS,
    RUTA_MEMORIA_CONOCIMIENTO,
    RUTA_REPORTE_GRAFICAS,
    asegurar_directorios,
    iniciar_vigilancia,
    procesar_archivo,
)
from conexiones.gemini import (
    MODELO_GEMINI_CHAT,
    TIEMPO_LIMITE_CHAT_MS,
    consultar_agente_gemini,
    obtener_api_key,
)
from conocimiento_local import (
    contexto_para_gemini,
    obtener_periodos_conocidos,
    responder_localmente,
    sincronizar_memoria_desde_salidas,
)

BASE_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)
MEMORIA_EJECUCIONES = BASE_DIR / "memoria_ejecuciones.jsonl"
MEMORIA_FLUJO = BASE_DIR / "memoria_flujo.jsonl"
MAX_TURNOS_CHAT = 8


def _imprimir_bienvenida() -> None:
    """Muestra una bienvenida breve con el estado de conexión conocido."""
    linea = "─" * 66
    estado_ia = (
        "Gemini configurado; se comprobará al consultar."
        if obtener_api_key()
        else "Gemini sin configurar; puedes usar comandos y procesamiento local."
    )
    print(f"\n{linea}\n  NEXUS AI  ·  ASISTENTE DE TRABAJO\n{linea}")
    print(f"  {estado_ia}")
    periodos = obtener_periodos_conocidos(RUTA_MEMORIA_CONOCIMIENTO)
    if periodos:
        print(f"  Datos disponibles en memoria local: {', '.join(periodos)}.")
    print("  Escribe una pregunta o usa 'ayuda' para ver las opciones.\n")


def _imprimir_respuesta(texto: str, etiqueta: str = "NEXUS") -> None:
    """Presenta respuestas y avisos con un formato uniforme y legible."""
    contenido = str(texto or "").strip()
    if not contenido:
        contenido = "No recibí una respuesta."
    if _RICH_DISPONIBLE:
        assert _CONSOLA_RICH is not None
        assert Panel is not None
        assert Text is not None
        _CONSOLA_RICH.print(
            Panel(
                Text(contenido),
                title=Text(f"{etiqueta} ›", style="bold bright_cyan"),
                border_style="bright_cyan",
                padding=(0, 1),
                expand=False,
            )
        )
        return

    print(f"\n{etiqueta} ›")
    for parrafo in contenido.splitlines():
        if parrafo.strip():
            print(textwrap.fill(parrafo, width=88, subsequent_indent="  "))
        else:
            print()
    print()


def _registrar(ruta: Path, registro: dict) -> None:
    """Añade un registro JSONL sin sobrescribir el historial anterior."""
    with ruta.open("a", encoding="utf-8") as archivo:
        archivo.write(json.dumps(registro, ensure_ascii=False) + "\n")


def _preguntar_exportacion(mensaje: str) -> bool:
    """Pide una decisión explícita antes de exportar un informe opcional."""
    while True:
        try:
            if _RICH_DISPONIBLE:
                assert _CONSOLA_RICH is not None
                assert Text is not None
                respuesta = _CONSOLA_RICH.input(
                    Text(f"\nNEXUS › {mensaje} [s/n]: ", style="bold bright_cyan")
                ).strip().lower()
            else:
                respuesta = input(f"\nNEXUS › {mensaje} [s/n]: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nNEXUS › No se exportará este reporte opcional.")
            return False
        if respuesta in {"s", "si", "sí", "sí, exportar", "si, exportar"}:
            return True
        if respuesta in {"n", "no"}:
            return False
        print("NEXUS › Responde 's' para exportar o 'n' para continuar sin el reporte.")


def _dentro_de_entrada(ruta: Path) -> bool:
    try:
        ruta.resolve().relative_to(Path(CARPETA_ENTRADA).resolve())
        return True
    except ValueError:
        return False


def _procesar(argumento: str) -> None:
    ruta = Path(argumento).expanduser()
    if not ruta.is_absolute():
        ruta = Path(CARPETA_ENTRADA) / ruta
    ruta = ruta.resolve()

    if not _dentro_de_entrada(ruta):
        _imprimir_respuesta(
            f"Por seguridad, el archivo debe estar dentro de: {CARPETA_ENTRADA}",
            "Aviso",
        )
        return
    if not ruta.suffix:
        coincidencias = [
            ruta.with_suffix(extension)
            for extension in (".xlsx", ".xls", ".csv")
            if ruta.with_suffix(extension).is_file()
        ]
        if len(coincidencias) == 1:
            ruta = coincidencias[0]
        elif len(coincidencias) > 1:
            _imprimir_respuesta(
                "Hay varios archivos con ese nombre. Indica la extensión (.xlsx, .xls o .csv).",
                "Aviso",
            )
            return
    if not ruta.is_file():
        _imprimir_respuesta(f"No encuentro el archivo: {ruta}", "Aviso")
        return
    if ruta.suffix.lower() not in {".csv", ".xls", ".xlsx"}:
        _imprimir_respuesta("Formato no admitido. Usa CSV o Excel.", "Aviso")
        return

    inicio = datetime.now(timezone.utc)
    asegurar_directorios()
    memoria_path = Path(RUTA_MEMORIA_CONOCIMIENTO)
    memoria_antes = memoria_path.stat().st_mtime_ns if memoria_path.exists() else None
    _imprimir_respuesta(
        f"Voy a procesar {ruta.name}. Te mostraré los avances aquí en la consola.",
        "NEXUS",
    )
    correcto = procesar_archivo(
        str(ruta),
        preguntar_calidad=_preguntar_exportacion,
        preguntar_powerbi=_preguntar_exportacion,
        preguntar_reporte_graficas=_preguntar_exportacion,
    )
    terminado = datetime.now(timezone.utc)
    _registrar(
        MEMORIA_EJECUCIONES,
        {
            "inicio_utc": inicio.isoformat(),
            "fin_utc": terminado.isoformat(),
            "archivo": ruta.name,
            "resultado": "completado" if correcto else "error",
            "reporte": str(Path(RUTA_REPORTE_GRAFICAS).name) if correcto else None,
        },
    )
    memoria_despues = memoria_path.stat().st_mtime_ns if memoria_path.exists() else None
    mensaje_final = (
        "El procesamiento terminó correctamente. Los resultados agregados por año "
        "quedaron guardados para consultas posteriores en chat."
        if correcto and memoria_despues is not None and memoria_despues != memoria_antes
        else "El procesamiento terminó correctamente."
        if correcto
        else "El procesamiento terminó con errores. Revisa app.log."
    )
    _imprimir_respuesta(
        mensaje_final,
        "NEXUS",
    )


def _mostrar_estado() -> None:
    print("\nESTADO DEL SISTEMA")
    print("─" * 66)
    print(f"Entrada:   {CARPETA_ENTRADA}")
    print(f"Salida:    {CARPETA_SALIDA}")
    print(f"Histórico: {CARPETA_HISTORICO}")
    print(f"Vigilancia configurada cada {INTERVALO} segundos.")
    periodos = obtener_periodos_conocidos(RUTA_MEMORIA_CONOCIMIENTO)
    print(
        "Memoria de análisis: " + (", ".join(periodos) if periodos else "sin períodos guardados")
    )
    for etiqueta, ruta in (("Datos procesados", RUTA_DATOS_PROCESADOS), ("Reporte", RUTA_REPORTE_GRAFICAS)):
        archivo = Path(ruta)
        candidatos = [archivo] if archivo.exists() else []
        carpeta_salida = Path(CARPETA_SALIDA)
        if carpeta_salida.is_dir():
            candidatos.extend(
                carpeta / archivo.name
                for carpeta in carpeta_salida.iterdir()
                if carpeta.is_dir() and (carpeta / archivo.name).is_file()
            )
        if candidatos:
            archivo = max(candidatos, key=lambda item: item.stat().st_mtime)
        estado = f"actualizado {datetime.fromtimestamp(archivo.stat().st_mtime).astimezone().isoformat(timespec='minutes')}" if archivo.exists() else "pendiente"
        if archivo.exists() and archivo.parent != Path(CARPETA_SALIDA):
            estado += f" en {archivo.parent.name}"
        print(f"{etiqueta}: {estado}")


def _mostrar_historial() -> None:
    if not MEMORIA_EJECUCIONES.exists():
        _imprimir_respuesta("Aún no hay ejecuciones registradas desde la consola.")
        return
    lineas = MEMORIA_EJECUCIONES.read_text(encoding="utf-8").splitlines()
    print("\nÚLTIMAS EJECUCIONES")
    print("─" * 66)
    for linea in lineas[-10:]:
        try:
            item = json.loads(linea)
            fecha = datetime.fromisoformat(item["fin_utc"].replace("Z", "+00:00"))
            fecha_local = fecha.astimezone().strftime("%d/%m/%Y %H:%M")
            resultado = "Completado" if item["resultado"] == "completado" else "Con errores"
            print(f"  {fecha_local}  ·  {resultado}  ·  {item['archivo']}")
        except (KeyError, json.JSONDecodeError):
            logging.warning("Se omitió una línea inválida del historial local.")
    print()


def _aprender(nota: str) -> None:
    if not nota.strip():
        print("Escribe una regla después de 'aprender'.")
        return
    _registrar(
        MEMORIA_FLUJO,
        {"fecha_utc": datetime.now(timezone.utc).isoformat(), "nota": nota.strip()},
    )
    _imprimir_respuesta("Regla guardada en la memoria local del flujo.")


def _obtener_reglas() -> list[str]:
    notas = []
    if MEMORIA_FLUJO.exists():
        for linea in MEMORIA_FLUJO.read_text(encoding="utf-8").splitlines()[-20:]:
            try:
                nota = json.loads(linea).get("nota", "")
                if nota:
                    notas.append(nota)
            except json.JSONDecodeError:
                continue
    return notas


def _consultar(pregunta: str, historial_chat: list[tuple[str, str]] | None = None) -> str:
    if not pregunta.strip():
        return "Dime qué quieres consultar."
    notas = _obtener_reglas()
    respuesta_local = responder_localmente(pregunta, RUTA_MEMORIA_CONOCIMIENTO)
    contexto_datos = contexto_para_gemini(pregunta, RUTA_MEMORIA_CONOCIMIENTO)
    turnos = historial_chat or []

    anio_suelto = re.fullmatch(r"(?:19|20)\d{2}", pregunta.strip())
    if anio_suelto and anio_suelto.group(0) in obtener_periodos_conocidos(RUTA_MEMORIA_CONOCIMIENTO):
        return (
            f"Sí, tengo resultados guardados de {anio_suelto.group(0)}. "
            "¿Qué indicador o tema quieres consultar?"
        )

    if respuesta_local and (
        respuesta_local.startswith("Tengo información de los períodos")
        or respuesta_local.startswith("No tengo resultados guardados para")
    ):
        return respuesta_local
    # Las preguntas que cubre la memoria local deben responder sin esperar a
    # Gemini. En una conversación con turnos previos, se conserva Gemini para
    # poder resolver referencias y preguntas encadenadas.
    if respuesta_local and not turnos:
        return "Conocimiento local; respuesta inmediata.\n\n" + respuesta_local
    if not obtener_api_key():
        if respuesta_local:
            return "Gemini no está configurado; te respondo con la memoria local.\n\n" + respuesta_local
        return (
            "Gemini no está configurado y no encontré una respuesta local para esa consulta. "
            "Puedes preguntar por respuestas, edad, género, índices, factores, semestre "
            "o por el resumen de un año ya procesado."
        )

    conversacion = "\n".join(
        f"Usuario: {usuario}\nNEXUS: {respuesta}"
        for usuario, respuesta in turnos[-MAX_TURNOS_CHAT:]
    ) or "Sin mensajes anteriores en esta sesión."
    prompt = (
        "Eres el asistente de operación de NEXUS AI. Contesta en español, "
        "de forma natural, clara y breve. Usa las reglas confirmadas por el "
        "usuario y el contexto de la conversación. No inventes el estado del "
        "sistema ni resultados de archivos. Si preguntan por una ejecución "
        "actual, pide revisar estado o historial.\n\n"
        f"REGLAS DE FLUJO:\n{notas or ['Aún no hay reglas guardadas.']}\n\n"
        f"CONOCIMIENTO AGREGADO DE LOS EXCEL PROCESADOS:\n{contexto_datos}\n\n"
        f"CONVERSACIÓN RECIENTE:\n{conversacion}\n\n"
        f"PREGUNTA:\n{pregunta}"
    )
    respuesta = consultar_agente_gemini(
        prompt,
        modelo=MODELO_GEMINI_CHAT,
        timeout_ms=TIEMPO_LIMITE_CHAT_MS,
    )
    errores_gemini = (
        "no está configurado", "no esta configurado", "no está disponible",
        "no esta disponible", "no fue posible consultar", "tardó demasiado",
        "tardo demasiado", "alcanzó el límite",
        "alcanzo el limite", "rechazó la clave", "rechazo la clave",
        "falta el paquete", "503",
    )
    if any(error in respuesta.casefold() for error in errores_gemini):
        if respuesta_local:
            return "Gemini no está disponible; te respondo con la memoria local.\n\n" + respuesta_local
        periodos = obtener_periodos_conocidos(RUTA_MEMORIA_CONOCIMIENTO)
        disponibles = ", ".join(periodos) or "ningún período todavía"
        return (
            respuesta
            + f"\n\nTengo datos de {disponibles}. Prueba con un indicador o pide el resumen de un año."
        )
    return respuesta


def _imprimir_opciones_ayuda(titulo: str, grupos: list[tuple[str, list[tuple[str, str]]]], nota: str | None = None) -> None:
    """Imprime la ayuda en bloques para que también quepa en consolas estrechas."""
    ancho = max(30, min(shutil.get_terminal_size(fallback=(80, 24)).columns - 2, 88))
    print(f"\n{titulo}")
    print("─" * min(66, ancho))
    for nombre_grupo, opciones in grupos:
        print(f"\n{nombre_grupo}")
        for comando, descripcion in opciones:
            print(f"  {comando}")
            print(
                textwrap.fill(
                    descripcion,
                    width=ancho,
                    initial_indent="    ",
                    subsequent_indent="    ",
                )
            )
    if nota:
        print("\n" + textwrap.fill(nota, width=ancho))


def _comandos_chat() -> None:
    _imprimir_opciones_ayuda(
        "CHAT NEXUS · AYUDA",
        [
            ("CONSULTAS Y REGLAS", [
                ("/aprender <regla>", "Guardar una regla local para orientar respuestas de Gemini."),
                ("/limpiar", "Empezar una conversación nueva y borrar el contexto actual."),
            ]),
            ("ACCIONES", [
                ("/estado", "Ver carpetas y salidas."),
                ("/historial", "Ver ejecuciones recientes."),
                ("/procesar <archivo>", "Procesar un archivo ubicado en Entrada."),
                ("/salir", "Volver al menú principal."),
            ]),
        ],
        "También puedes escribir preguntas normalmente, decir 'recuerda que...' o pedir 'procesa el Excel...'.",
    )


def _iniciar_chat() -> None:
    historial: list[tuple[str, str]] = []
    print("\nCHAT NEXUS")
    print("─" * 66)
    periodos = obtener_periodos_conocidos(RUTA_MEMORIA_CONOCIMIENTO)
    if periodos:
        print(f"Tengo resultados agregados guardados de: {', '.join(periodos)}.")
    print("Cuéntame qué necesitas. Escribe /ayuda para ver opciones o /salir para terminar.")
    while True:
        try:
            mensaje = input("\nTú › ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nNEXUS › Cerré el chat. Tus reglas guardadas siguen disponibles.\n")
            return
        if not mensaje:
            continue

        partes = mensaje.split(maxsplit=1)
        comando = partes[0].lower()
        argumento = partes[1].strip() if len(partes) > 1 else ""

        if comando in {"/salir", "/exit", "/quit"}:
            print("\nNEXUS › Cerré el chat. Tus reglas guardadas siguen disponibles.\n")
            return
        if comando in {"/ayuda", "/help"}:
            _comandos_chat()
            continue
        if comando == "/limpiar":
            historial.clear()
            _imprimir_respuesta("Listo. Empezamos una conversación nueva.")
            continue
        if comando == "/estado":
            _mostrar_estado()
            continue
        if comando == "/historial":
            _mostrar_historial()
            continue
        if comando == "/aprender":
            _aprender(argumento)
            continue
        if comando == "/procesar":
            if argumento:
                _procesar(argumento.strip('"\''))
            else:
                _imprimir_respuesta(
                    "Indica el nombre del archivo, por ejemplo /procesar respuestas.xlsx",
                    "Ayuda",
                )
            continue

        if re.match(r"^(recuerda que|aprende que|guarda que)\b", mensaje, re.IGNORECASE):
            nota = re.sub(
                r"^(recuerda que|aprende que|guarda que)\s*",
                "",
                mensaje,
                flags=re.IGNORECASE,
            )
            _aprender(nota)
            continue

        coincidencia = re.match(
            r"^(?:por favor\s+)?(?:procesa|procesar|analiza|analizar)\s+(?:el\s+)?(?:archivo\s+)?(.+)$",
            mensaje,
            re.IGNORECASE,
        )
        menciona_archivo = any(
            palabra in mensaje.casefold()
            for palabra in ("archivo", "excel", "respuestas", ".xlsx", ".xls", ".csv")
        )
        if coincidencia and menciona_archivo:
            argumento_procesar = coincidencia.group(1).strip().strip('"\'')
            nombre_probable = Path(argumento_procesar)
            ruta_probable = (
                nombre_probable
                if nombre_probable.is_absolute()
                else Path(CARPETA_ENTRADA) / nombre_probable
            )
            existe = (
                ruta_probable.is_file()
                or any(
                    ruta_probable.with_suffix(ext).is_file()
                    for ext in (".xlsx", ".xls", ".csv")
                )
            )
            if existe:
                _procesar(argumento_procesar)
                continue
            archivos_entrada = sorted(
                archivo.name
                for archivo in Path(CARPETA_ENTRADA).iterdir()
                if archivo.is_file() and archivo.suffix.lower() in {".xlsx", ".xls", ".csv"}
            ) if Path(CARPETA_ENTRADA).is_dir() else []
            if len(archivos_entrada) == 1:
                _procesar(archivos_entrada[0])
            elif archivos_entrada:
                _imprimir_respuesta(
                    "Encontré varios archivos. Dime cuál quieres procesar:\n- "
                    + "\n- ".join(archivos_entrada),
                    "NEXUS",
                )
            else:
                _imprimir_respuesta(
                    f"No encontré ese archivo ni archivos compatibles en {CARPETA_ENTRADA}.",
                    "Aviso",
                )
            continue

        respuesta = _consultar(mensaje, historial)
        _imprimir_respuesta(respuesta)
        if not any(
            texto in respuesta.lower()
            for texto in ("no está configurado", "no está disponible", "no fue posible", "falta el paquete")
        ):
            historial.append((mensaje, respuesta))
            historial[:] = historial[-MAX_TURNOS_CHAT:]


def _ayuda() -> None:
    _imprimir_opciones_ayuda(
        "NEXUS · MENÚ PRINCIPAL",
        [
            ("CONVERSACIÓN", [
                ("chat", "Conversar con NEXUS y mantener el contexto de esta sesión."),
            ]),
            ("PROCESAMIENTO", [
                ("procesar <archivo>", "Procesar un archivo ubicado en Entrada."),
                ("vigilar", "Vigilar Entrada y procesar archivos nuevos."),
            ]),
            ("CONSULTAS Y REGLAS", [
                ("aprender <regla>", "Guardar una regla local para orientar respuestas de Gemini."),
                ("consultar <pregunta>", "Hacer una consulta aislada, sin historial de conversación."),
            ]),
            ("SISTEMA", [
                ("estado", "Ver carpetas y estado de las salidas."),
                ("historial", "Ver las últimas ejecuciones."),
                ("ayuda", "Mostrar esta ayuda."),
                ("salir", "Cerrar NEXUS."),
            ]),
        ],
        "Ejemplo: consultar ¿Cuál fue el promedio STEM en 2025? También puedes escribir una pregunta directamente.",
    )


def main() -> None:
    asegurar_directorios()
    sincronizados = sincronizar_memoria_desde_salidas(
        CARPETA_SALIDA,
        Path(RUTA_DATOS_PROCESADOS).name,
        RUTA_MEMORIA_CONOCIMIENTO,
    )
    _imprimir_bienvenida()
    if sincronizados:
        _imprimir_respuesta(
            "Incorporé a mi memoria local los resultados procesados de: "
            + ", ".join(sincronizados)
            + ". Ya puedes consultarlos en chat.",
        )
    while True:
        try:
            entrada = input("Tú › ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nSesión cerrada.")
            break
        if not entrada:
            continue

        try:
            partes = shlex.split(entrada)
        except ValueError as error:
            print(f"No pude leer el comando: {error}")
            continue
        comando = partes[0].lower()
        argumento = entrada[len(partes[0]):].strip()

        if comando in {"salir", "exit", "quit"}:
            print("\nNEXUS › Sesión cerrada.")
            break
        if comando in {"ayuda", "help"}:
            _ayuda()
        elif comando in {"chat", "conversar"}:
            _iniciar_chat()
        elif comando == "estado":
            _mostrar_estado()
        elif comando == "procesar":
            if not argumento:
                try:
                    argumento = input("Nombre del archivo dentro de Entrada: ").strip()
                except (EOFError, KeyboardInterrupt):
                    print("\nNEXUS › Cancelado.")
                    continue
            if argumento:
                _procesar(argumento.strip('"\''))
            else:
                _imprimir_respuesta("No recibí un nombre de archivo.", "Aviso")
        elif comando == "historial":
            _mostrar_historial()
        elif comando == "aprender":
            _aprender(argumento)
        elif comando == "consultar":
            _imprimir_respuesta(_consultar(argumento))
        elif comando == "vigilar":
            _imprimir_respuesta("Vigilante iniciado. Deténlo con Ctrl+C para volver al agente.")
            try:
                iniciar_vigilancia(
                    preguntar_calidad=_preguntar_exportacion,
                    preguntar_powerbi=_preguntar_exportacion,
                    preguntar_reporte_graficas=_preguntar_exportacion,
                )
            except SystemExit:
                pass
        else:
            nombre_probable = Path(entrada.strip('"\''))
            ruta_probable = nombre_probable if nombre_probable.is_absolute() else Path(CARPETA_ENTRADA) / nombre_probable
            es_archivo = (
                nombre_probable.suffix.lower() in {".csv", ".xls", ".xlsx"}
                or any(ruta_probable.with_suffix(ext).is_file() for ext in (".xlsx", ".xls", ".csv"))
            )
            if es_archivo:
                _procesar(entrada.strip('"\''))
            else:
                _imprimir_respuesta(_consultar(entrada))


if __name__ == "__main__":
    main()
