import os
import re
import pandas as pd
import matplotlib.pyplot as plt


def cargar_env_si_existe(ruta_env: str | None = None) -> None:
    """Carga variables desde .env solo si no estan ya definidas en el entorno."""
    candidatos = []
    if ruta_env:
        candidatos.append(ruta_env)
    candidatos.append(os.path.join(os.getcwd(), ".env"))
    raiz_proyecto = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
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


def extraer_acciones(ruta_log: str) -> pd.DataFrame:
    """Extrae las acciones ejecutadas dentro de cada partida real en LOG.TXT."""
    filas = []
    id_partida = 0
    en_partida = False

    with open(ruta_log, "r", encoding="utf-8", errors="replace") as f:
        for linea in f:
            linea = linea.strip()
            if not linea:
                continue

            partes = [p.strip() for p in linea.split(";")]
            resto = "; ".join(partes[1:]) if len(partes) > 1 else linea

            if "Inicio de partida" in resto:
                id_partida += 1
                en_partida = True
                continue

            if not en_partida or id_partida == 0:
                continue

            if len(partes) >= 4 and partes[2] in ("AVENTURERO", "COLOSO"):
                jugador = partes[1]
                equipo = partes[2]
                detalle = partes[3]

                accion = None
                if re.search(r"Dañó\s+\d+\s+a\s+", detalle):
                    accion = "Ataque"
                elif re.search(r"Curó\s+\d+\s+a\s+", detalle):
                    accion = "Curacion"
                elif "Eligió" in detalle:
                    accion = "Seleccion de clase"
                elif "Se desconectó" in detalle:
                    accion = "Desconexion"

                if accion:
                    filas.append({
                        "id_partida": id_partida,
                        "jugador": jugador,
                        "equipo": equipo,
                        "accion": accion,
                    })

            if (
                ("Partida Finaizada" in resto)
                or ("Partida Finalizada" in resto)
                or ("Ganan los" in resto)
                or ("Gana el" in resto)
            ):
                en_partida = False

    return pd.DataFrame(filas)


def generar(ruta_log: str, carpeta_out: str) -> str | None:
    """Genera 04_resultados_acciones.png y retorna su ruta (o None si faltan datos)."""
    if not ruta_log or not os.path.isfile(ruta_log):
        print(f"[ERROR] No se encontro el archivo de log: {ruta_log}")
        return None

    df = extraer_acciones(ruta_log)
    if df.empty:
        print("[AVISO] No se encontraron acciones registradas para el Grafico 4.")
        return None

    conteo = df["accion"].value_counts()
    paleta = ["#C0392B", "#27AE60", "#2980B9", "#8E44AD"]
    colores = [paleta[i % len(paleta)] for i in range(len(conteo))]

    fig, ax = plt.subplots(figsize=(8.5, 5.0))
    barras = ax.bar(
        conteo.index,
        conteo.values,
        color=colores,
        edgecolor="black",
        linewidth=0.7,
        width=0.55,
    )

    for barra, valor in zip(barras, conteo.values):
        ax.text(
            barra.get_x() + barra.get_width() / 2,
            valor + max(0.3, conteo.values.max() * 0.015),
            str(valor),
            ha="center",
            va="bottom",
            fontsize=9.5,
            fontweight="bold",
        )

    ax.set_title("Frecuencia de acciones ejecutadas en partidas")
    ax.set_xlabel("Tipo de accion")
    ax.set_ylabel("Cantidad de acciones")
    ax.set_ylim(0, max(5, conteo.values.max() * 1.18))
    ax.grid(axis="y", linestyle="--", alpha=0.4)

    plt.tight_layout()
    carpeta_abs = os.path.abspath(carpeta_out)
    os.makedirs(carpeta_abs, exist_ok=True)
    ruta_salida = os.path.join(carpeta_abs, "04_resultados_acciones.png")

    plt.savefig(ruta_salida, dpi=150, bbox_inches="tight")
    plt.close()

    if not os.path.isfile(ruta_salida):
        print(f"[ERROR] No se pudo verificar el archivo creado en: {ruta_salida}")
        return None

    return ruta_salida


if __name__ == "__main__":
    cargar_env_si_existe()
    log_path = os.environ.get("PATH_LOG_JUEGO") or os.environ.get("LOG_FILE") or "BD/GAME/LOGS/LOG.TXT"
    out_dir = os.environ.get("PATH_GRAFICOS_JUEGO", "./resultados/estadisticas_juego")
    generado = generar(log_path, out_dir)
    if generado:
        print(f"[OK] Grafico 4 generado en: {generado}")