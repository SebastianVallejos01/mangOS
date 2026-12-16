import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SUB_DIR = os.path.join(BASE_DIR, "estadisticas_juego")
for p in (BASE_DIR, SUB_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

from estadisticas_juego import graf1_dano_jugadores
from estadisticas_juego import graf2_victorias
from estadisticas_juego import graf3_vida_tracking
from estadisticas_juego import graf4_acciones
from estadisticas_juego import graf5_tiempo_respuesta



def cargar_env_si_existe(ruta_env: str | None = None) -> None:
    """Carga variables desde .env solo si no estan ya definidas en el entorno."""
    candidatos = []
    if ruta_env:
        candidatos.append(ruta_env)
    candidatos.append(os.path.join(os.getcwd(), ".env"))
    # Raiz del proyecto desde SRC/python/estadisticas_juego.py
    raiz_proyecto = os.path.abspath(os.path.join(BASE_DIR, "..", ".."))
    candidatos.append(os.path.join(raiz_proyecto, ".env"))

    archivo_env = next((p for p in candidatos if p and os.path.isfile(p)), None)
    if not archivo_env:
        return

    with open(archivo_env, "r", encoding="utf-8", errors="replace") as f:
        for linea in f:
            linea = linea.strip()
            if not linea or linea.startswith("#") or "=" not in linea:
                continue
            clave, valor = linea.split("=", 1)
            clave = clave.strip()
            valor = valor.strip().strip('"').strip("'")
            if clave and clave not in os.environ:
                os.environ[clave] = valor


def obtener_metricas_generales(ruta_log: str) -> dict:
    """Recorre LOG.TXT para obtener el resumen general solicitado en el punto 2.B.10."""
    partidas = 0
    en_partida = False
    jugadores = set()
    equipos = set()
    eventos_totales = 0

    with open(ruta_log, "r", encoding="utf-8", errors="replace") as f:
        for linea in f:
            linea = linea.strip()
            if not linea:
                continue

            partes = [p.strip() for p in linea.split(";")]
            resto = "; ".join(partes[1:]) if len(partes) > 1 else linea

            if "Inicio de partida" in resto:
                partidas += 1
                en_partida = True
                eventos_totales += 1
                continue

            if not en_partida or partidas == 0:
                continue

            eventos_totales += 1

            if len(partes) >= 3 and partes[2] in ("AVENTURERO", "COLOSO"):
                if partes[1]:
                    jugadores.add(partes[1])
                equipos.add(partes[2])

            if (
                ("Partida Finaizada" in resto)
                or ("Partida Finalizada" in resto)
                or ("Ganan los" in resto)
                or ("Gana el" in resto)
            ):
                en_partida = False

    return {
        "partidas": partidas,
        "jugadores": sorted(jugadores),
        "equipos": sorted(equipos),
        "eventos": eventos_totales,
    }


def main() -> int:
    cargar_env_si_existe()

    ruta_log = os.environ.get("PATH_LOG_JUEGO") or os.environ.get("LOG_FILE") or "BD/GAME/LOGS/LOG.TXT"
    carpeta_out = os.environ.get("PATH_GRAFICOS_JUEGO", "./resultados/estadisticas_juego")

    if not os.path.isfile(ruta_log):
        print(f"[ERROR] No se encontro el archivo de log del juego: {ruta_log}")
        return 1

    resumen = obtener_metricas_generales(ruta_log)
    if resumen["partidas"] == 0:
        print(f"[AVISO] El archivo '{ruta_log}' no contiene partidas iniciadas para analizar.")
        return 1

    os.makedirs(carpeta_out, exist_ok=True)

    modulos = [
        ("Estadistica 1 - Daño por participante", graf1_dano_jugadores.generar),
        ("Estadistica 2 - Partidas ganadas por equipo", graf2_victorias.generar),
        ("Estadistica 3 - Evolucion de HP por jugador", graf3_vida_tracking.generar),
        ("Estadistica 4 - Frecuencia de acciones", graf4_acciones.generar),
        ("Estadistica 5 - Tiempo de respuesta de jugadores", graf5_tiempo_respuesta.generar),
    ]

    generados = []
    for nombre_stat, fn_generar in modulos:
        try:
            ruta_png = fn_generar(ruta_log, carpeta_out)
            if ruta_png:
                generados.append((nombre_stat, ruta_png))
            else:
                print(f"[AVISO] {nombre_stat}: sin datos suficientes para generar grafico.")
        except Exception as exc:
            print(f"[ERROR] Fallo en {nombre_stat}: {exc}")

    print("\n============================================================")
    print("       ESTADISTICAS DEL JUEGO MULTIPLAYER - RESUMEN         ")
    print("============================================================")
    print(f"Archivo procesado      : {os.path.abspath(ruta_log)}")
    print(f"Partidas detectadas    : {resumen['partidas']}")
    print(f"Jugadores unicos ({len(resumen['jugadores'])})   : {', '.join(resumen['jugadores']) if resumen['jugadores'] else 'Ninguno'}")
    print(f"Equipos participantes  : {', '.join(resumen['equipos']) if resumen['equipos'] else 'Ninguno'}")
    print(f"Eventos procesados     : {resumen['eventos']}")
    print(f"Graficos generados     : {len(generados)} de {len(modulos)}")
    for nombre_stat, ruta_png in generados:
        print(f"  * {nombre_stat} -> {os.path.basename(ruta_png)}")
    print(f"Ubicacion de resultados: {os.path.abspath(carpeta_out)}")
    print("============================================================\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())