import os
import re
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches


def cargar_env_si_existe(ruta_env: str | None = None) -> None:
    """Carga variables desde .env solo si no estan ya definidas en el entorno."""
    candidatos = []
    if ruta_env:
        candidatos.append(ruta_env)
    candidatos.append(os.path.join(os.getcwd(), ".env"))
    # Raiz estimada del proyecto desde SRC/python/estadisticas_juego/<archivo>.py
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


def extraer_dano_por_partida(ruta_log: str) -> pd.DataFrame:
    """Lee LOG.TXT y extrae el dano infligido por cada jugador en cada partida real."""
    registros = []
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

                m_dano = re.search(r"Dañó\s+(\d+)\s+a\s+", detalle)
                if m_dano:
                    registros.append({
                        "id_partida": id_partida,
                        "jugador": jugador,
                        "equipo": equipo,
                        "dano": int(m_dano.group(1)),
                    })

            if (
                ("Partida Finaizada" in resto)
                or ("Partida Finalizada" in resto)
                or ("Ganan los" in resto)
                or ("Gana el" in resto)
            ):
                en_partida = False

    return pd.DataFrame(registros)


def generar(ruta_log: str, carpeta_out: str) -> str | None:
    """Genera 01_dano_jugadores.png y retorna su ruta (o None si faltan datos)."""
    if not ruta_log or not os.path.isfile(ruta_log):
        print(f"[ERROR] No se encontro el archivo de log: {ruta_log}")
        return None

    df = extraer_dano_por_partida(ruta_log)
    if df.empty:
        print("[AVISO] No se encontraron registros de combate para el Grafico 1.")
        return None

    partidas = sorted(df["id_partida"].unique())
    azules = ["#154360", "#2980B9", "#7FB3D5"]  # 3 tonos de azul para los Aventureros
    rojo_coloso = "#C0392B"                    # 1 rojo para el Coloso

    fig, ax = plt.subplots(figsize=(10.5, 5.5))
    ancho_barra = 0.18
    offsets = [-1.5 * ancho_barra, -0.5 * ancho_barra, 0.5 * ancho_barra, 1.5 * ancho_barra]
    colores = azules + [rojo_coloso]

    max_dano_global = 0

    for idx_p, pid in enumerate(partidas):
        sub = df[df["id_partida"] == pid]

        aventureros = (
            sub[sub["equipo"] == "AVENTURERO"]
            .groupby("jugador", as_index=False)["dano"]
            .sum()
            .sort_values("dano", ascending=False)
            .to_dict("records")
        )
        colosos = (
            sub[sub["equipo"] == "COLOSO"]
            .groupby("jugador", as_index=False)["dano"]
            .sum()
            .to_dict("records")
        )

        # Asegurar 3 espacios para Aventureros y 1 para Coloso
        while len(aventureros) < 3:
            aventureros.append({"jugador": f"Aventurero {len(aventureros) + 1}", "dano": 0})
        if not colosos:
            colosos = [{"jugador": "Coloso", "dano": 0}]

        participantes = aventureros[:3] + colosos[:1]

        for p_info, color, offset in zip(participantes, colores, offsets):
            x_pos = idx_p + offset
            valor = p_info["dano"]
            max_dano_global = max(max_dano_global, valor)

            ax.bar(
                x_pos,
                valor,
                width=ancho_barra * 0.92,
                color=color,
                edgecolor="black",
                linewidth=0.6,
            )
            ax.text(
                x_pos,
                valor + max(3, max_dano_global * 0.015),
                f"{p_info['jugador']}\n({valor})",
                ha="center",
                va="bottom",
                fontsize=7.5,
            )

    ax.set_xticks(range(len(partidas)))
    ax.set_xticklabels([f"Partida {p}" for p in partidas])
    ax.set_title("Daño total infligido por jugador y partida (3 Aventureros vs 1 Coloso)")
    ax.set_xlabel("Partida")
    ax.set_ylabel("Daño acumulado (HP)")
    ax.set_ylim(0, max(50, max_dano_global * 1.25))
    ax.grid(axis="y", linestyle="--", alpha=0.4)

    leyenda = [
        mpatches.Patch(color=azules[0], label="Aventurero 1 (Mayor daño)"),
        mpatches.Patch(color=azules[1], label="Aventurero 2"),
        mpatches.Patch(color=azules[2], label="Aventurero 3"),
        mpatches.Patch(color=rojo_coloso, label="Coloso"),
    ]
    ax.legend(
        handles=leyenda,
        title="Rol / Equipo",
        loc="center left",
        bbox_to_anchor=(1.02, 0.5),
        frameon=True,
    )

    plt.tight_layout()
    os.makedirs(carpeta_out, exist_ok=True)
    ruta_salida = os.path.join(carpeta_out, "01_dano_jugadores.png")
    plt.savefig(ruta_salida, dpi=150)
    plt.close()
    return ruta_salida


if __name__ == "__main__":
    cargar_env_si_existe()
    log_path = os.environ.get("PATH_LOG_JUEGO") or os.environ.get("LOG_FILE") or "BD/GAME/LOGS/LOG.TXT"
    out_dir = os.environ.get("PATH_GRAFICOS_JUEGO", "./resultados/estadisticas_juego")
    generado = generar(log_path, out_dir)
    if generado:
        print(f"[OK] Grafico 1 generado en: {generado}")