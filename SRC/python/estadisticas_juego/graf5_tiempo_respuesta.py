import os
from datetime import datetime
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


def parsear_timestamp(ts_raw: str) -> datetime | None:
    ts_limpio = ts_raw.strip()[:19]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S"):
        try:
            return datetime.strptime(ts_limpio, fmt)
        except ValueError:
            continue
    return None


def extraer_tiempos_respuesta(ruta_log: str) -> pd.DataFrame:
    """Calcula tiempos de respuesta en segundos por jugador dentro de cada partida real."""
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

            dt = parsear_timestamp(partes[0]) if len(partes) >= 1 else None
            jugador = partes[1] if len(partes) >= 2 and partes[1] else None
            equipo = partes[2] if len(partes) >= 3 and partes[2] in ("AVENTURERO", "COLOSO") else None
            detalle = partes[3] if len(partes) >= 4 else ""

            es_accion = any(k in detalle for k in ("Dañó", "Curó"))
            if dt and jugador and equipo and es_accion:
                filas.append({
                    "id_partida": id_partida,
                    "timestamp": dt,
                    "jugador": jugador,
                    "equipo": equipo,
                })

            if (
                ("Partida Finaizada" in resto)
                or ("Partida Finalizada" in resto)
                or ("Ganan los" in resto)
                or ("Gana el" in resto)
            ):
                en_partida = False

    if not filas:
        return pd.DataFrame(columns=["id_partida", "jugador", "equipo", "tiempo_seg"])

    df = pd.DataFrame(filas).sort_values(["id_partida", "timestamp"]).reset_index(drop=True)
    df["delta_seg"] = df.groupby("id_partida")["timestamp"].diff().dt.total_seconds()

    # Filtrar intervalos validos (> 0 y hasta 5 minutos)
    df_valido = df[(df["delta_seg"] > 0) & (df["delta_seg"] <= 300)].copy()
    df_valido = df_valido.rename(columns={"delta_seg": "tiempo_seg"})
    return df_valido


def generar(ruta_log: str, carpeta_out: str) -> str | None:
    """Genera 05_tiempo_respuesta.png y retorna su ruta (o None si faltan datos)."""
    if not ruta_log or not os.path.isfile(ruta_log):
        print(f"[ERROR] No se encontro el archivo de log: {ruta_log}")
        return None

    df = extraer_tiempos_respuesta(ruta_log)
    if df.empty:
        print("[AVISO] No hay suficientes intervalos de tiempo para el Grafico 5.")
        return None

    jugadores = sorted(df["jugador"].unique())
    grupos = [df[df["jugador"] == j]["tiempo_seg"].tolist() for j in jugadores]

    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    bp = ax.boxplot(
        grupos,
        tick_labels=jugadores,
        patch_artist=True,
        showmeans=True,
        meanline=True,
    )

    for idx, caja in enumerate(bp["boxes"]):
        # Si alguna vez coincide con un coloso, se marca en rojo suave; sino en azul
        es_coloso = (df[df["jugador"] == jugadores[idx]]["equipo"] == "COLOSO").any()
        caja.set_facecolor("#E6B0AA" if es_coloso else "#AED6F1")
        caja.set_edgecolor("black")
        caja.set_linewidth(1.0)

    for mediana in bp["medians"]:
        mediana.set_color("#1B2631")
        mediana.set_linewidth(1.8)

    for media in bp["means"]:
        media.set_color("#C0392B")
        media.set_linestyle("--")
        media.set_linewidth(1.5)

    ax.set_title("Distribucion del tiempo de respuesta por jugador")
    ax.set_xlabel("Jugador")
    ax.set_ylabel("Tiempo de respuesta (segundos)")
    ax.set_ylim(bottom=0)
    ax.grid(axis="y", linestyle="--", alpha=0.4)

    plt.tight_layout()
    carpeta_abs = os.path.abspath(carpeta_out)
    os.makedirs(carpeta_abs, exist_ok=True)
    ruta_salida = os.path.join(carpeta_abs, "05_tiempo_respuesta.png")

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
        print(f"[OK] Grafico 5 generado en: {generado}")