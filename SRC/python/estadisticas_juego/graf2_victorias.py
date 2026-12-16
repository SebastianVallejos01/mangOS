import os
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


def extraer_victorias_por_partida(ruta_log: str) -> pd.DataFrame:
    """Extrae el equipo ganador de cada partida real registrada en LOG.TXT."""
    victorias_por_partida: dict[int, str] = {}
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

            if "Ganan los AVENTUREROS" in resto:
                victorias_por_partida[id_partida] = "AVENTURERO"
            elif "Gana el Coloso" in resto:
                victorias_por_partida[id_partida] = "COLOSO"

            if (
                ("Partida Finaizada" in resto)
                or ("Partida Finalizada" in resto)
                or ("Ganan los" in resto)
                or ("Gana el" in resto)
            ):
                en_partida = False

    filas = [
        {"id_partida": pid, "ganador": ganador}
        for pid, ganador in sorted(victorias_por_partida.items())
    ]
    return pd.DataFrame(filas)


def generar(ruta_log: str, carpeta_out: str) -> str | None:
    """Genera 02_partidas_ganadas.png y retorna su ruta (o None si faltan datos)."""
    if not ruta_log or not os.path.isfile(ruta_log):
        print(f"[ERROR] No se encontro el archivo de log: {ruta_log}")
        return None

    df = extraer_victorias_por_partida(ruta_log)
    if df.empty:
        print("[AVISO] No se encontraron partidas con ganador registrado para el Grafico 2.")
        return None

    conteo = df["ganador"].value_counts()
    etiquetas = [
        f"{eq} ({cant})"
        for eq, cant in zip(conteo.index, conteo.values)
    ]
    colores = [
        "#2980B9" if eq == "AVENTURERO" else "#C0392B"
        for eq in conteo.index
    ]

    fig, ax = plt.subplots(figsize=(7.2, 5.5))
    wedges, texts, autotexts = ax.pie(
        conteo.values,
        labels=etiquetas,
        autopct="%1.1f%%",
        startangle=90,
        colors=colores,
        wedgeprops={"edgecolor": "black", "linewidth": 0.8},
        textprops={"fontsize": 10},
    )

    for autotext in autotexts:
        autotext.set_color("white")
        autotext.set_fontweight("bold")

    ax.set_title(f"Partidas ganadas por equipo (Total: {len(df)} partidas)")
    ax.legend(
        wedges,
        etiquetas,
        title="Equipos",
        loc="center left",
        bbox_to_anchor=(1.02, 0.5),
        frameon=True,
    )

    plt.tight_layout()
    os.makedirs(carpeta_out, exist_ok=True)
    ruta_salida = os.path.join(carpeta_out, "02_partidas_ganadas.png")
    plt.savefig(ruta_salida, dpi=150, bbox_inches="tight")
    plt.close()
    return ruta_salida


if __name__ == "__main__":
    cargar_env_si_existe()
    log_path = os.environ.get("PATH_LOG_JUEGO") or os.environ.get("LOG_FILE") or "BD/GAME/LOGS/LOG.TXT"
    out_dir = os.environ.get("PATH_GRAFICOS_JUEGO", "./resultados/estadisticas_juego")
    generado = generar(log_path, out_dir)
    if generado:
        print(f"[OK] Grafico 2 generado en: {generado}")