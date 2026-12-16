import os
import re
import pandas as pd
import matplotlib.pyplot as plt

HP_INICIAL_CLASE = {
    "Guerrero": 250,
    "Paladin": 300,
    "Mago": 220,
    "Asesino": 200,
    "Dragon Dorado": 1100,
    "Samurai Eterno": 2000,
    "Lobo Eclipse": 1500,
}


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


def extraer_eventos_hp(ruta_log: str) -> pd.DataFrame:
    """Extrae eventos de seleccion de clase, dano y curacion agrupados por partida real."""
    filas = []
    id_partida = 0
    en_partida = False
    clases_pendientes: dict[str, str] = {}
    equipos_pendientes: dict[str, str] = {}

    with open(ruta_log, "r", encoding="utf-8", errors="replace") as f:
        for linea in f:
            linea = linea.strip()
            if not linea:
                continue

            partes = [p.strip() for p in linea.split(";")]
            resto = "; ".join(partes[1:]) if len(partes) > 1 else linea

            # Capturar seleccion de clase y equipo (puede ocurrir justo antes de Inicio de partida)
            if len(partes) >= 4 and partes[2] in ("AVENTURERO", "COLOSO"):
                jug = partes[1]
                eq = partes[2]
                det = partes[3]
                equipos_pendientes[jug] = eq
                m_clase = re.search(r"Eligi[oó]\s+(.+)", det)
                if m_clase:
                    clases_pendientes[jug] = m_clase.group(1).strip()

            if "Inicio de partida" in resto:
                id_partida += 1
                en_partida = True
                # Registrar clases y equipos conocidos al inicio de la partida
                for jug, eq in equipos_pendientes.items():
                    filas.append({
                        "id_partida": id_partida,
                        "jugador": jug,
                        "equipo": eq,
                        "clase": clases_pendientes.get(jug, ""),
                        "objetivo": None,
                        "dano": 0,
                        "curacion": 0,
                    })
                continue

            if not en_partida or id_partida == 0:
                continue

            if len(partes) >= 4 and partes[2] in ("AVENTURERO", "COLOSO"):
                jugador = partes[1]
                equipo = partes[2]
                detalle = partes[3]

                m_dano = re.search(r"Dañó\s+(\d+)\s+a\s+([^;]+)", detalle)
                m_cura = re.search(r"Curó\s+(\d+)\s+a\s+([^;]+)", detalle)

                if m_dano:
                    filas.append({
                        "id_partida": id_partida,
                        "jugador": jugador,
                        "equipo": equipo,
                        "clase": clases_pendientes.get(jugador, ""),
                        "objetivo": m_dano.group(2).strip(),
                        "dano": int(m_dano.group(1)),
                        "curacion": 0,
                    })
                elif m_cura:
                    filas.append({
                        "id_partida": id_partida,
                        "jugador": jugador,
                        "equipo": equipo,
                        "clase": clases_pendientes.get(jugador, ""),
                        "objetivo": m_cura.group(2).strip(),
                        "dano": 0,
                        "curacion": int(m_cura.group(1)),
                    })

            if (
                ("Partida Finaizada" in resto)
                or ("Partida Finalizada" in resto)
                or ("Ganan los" in resto)
                or ("Gana el" in resto)
            ):
                en_partida = False
                clases_pendientes.clear()
                equipos_pendientes.clear()

    return pd.DataFrame(filas)


def generar(ruta_log: str, carpeta_out: str, partida_objetivo: int | None = None) -> str | None:
    """Genera 03_vida_tracking.png y retorna su ruta (o None si faltan datos)."""
    if not ruta_log or not os.path.isfile(ruta_log):
        print(f"[ERROR] No se encontro el archivo de log: {ruta_log}")
        return None

    df = extraer_eventos_hp(ruta_log)
    if df.empty:
        print("[AVISO] No se encontraron eventos de combate para el Grafico 3.")
        return None

    partidas = sorted(df["id_partida"].unique())
    pid = partida_objetivo if partida_objetivo in partidas else partidas[-1]
    sub = df[df["id_partida"] == pid].copy()

    equipos_jug: dict[str, str] = {}
    clases_jug: dict[str, str] = {}
    for _, row in sub.iterrows():
        jug = row.get("jugador")
        eq = row.get("equipo")
        cl = row.get("clase")
        if jug and eq in ("AVENTURERO", "COLOSO"):
            equipos_jug[jug] = eq
        if jug and cl:
            clases_jug[jug] = cl

    hp_actual: dict[str, int] = {}
    hp_max: dict[str, int] = {}
    for jug, eq in equipos_jug.items():
        base = HP_INICIAL_CLASE.get(clases_jug.get(jug, ""), 1500 if eq == "COLOSO" else 250)
        hp_actual[jug] = base
        hp_max[jug] = base

    paso = 0
    trayectorias: dict[str, list[tuple[int, int]]] = {
        jug: [(0, hp_actual[jug])] for jug in hp_actual
    }

    for _, row in sub.iterrows():
        dano = int(row.get("dano", 0) or 0)
        curacion = int(row.get("curacion", 0) or 0)
        objetivo = row.get("objetivo")

        if dano > 0 and objetivo:
            if objetivo not in hp_actual:
                eq_obj = equipos_jug.get(objetivo, "AVENTURERO")
                base = 1500 if eq_obj == "COLOSO" else 250
                hp_actual[objetivo] = base
                hp_max[objetivo] = base
                trayectorias[objetivo] = [(0, base)]
            hp_actual[objetivo] = max(0, hp_actual[objetivo] - dano)
            paso += 1
        elif curacion > 0 and objetivo:
            if objetivo not in hp_actual:
                eq_obj = equipos_jug.get(objetivo, "AVENTURERO")
                base = 1500 if eq_obj == "COLOSO" else 250
                hp_actual[objetivo] = base
                hp_max[objetivo] = base
                trayectorias[objetivo] = [(0, base)]
            hp_actual[objetivo] = min(hp_max[objetivo], hp_actual[objetivo] + curacion)
            paso += 1
        else:
            continue

        for jug in list(trayectorias.keys()):
            _, ultimo_hp = trayectorias[jug][-1]
            nuevo_hp = hp_actual[jug] if jug == objetivo else ultimo_hp
            trayectorias[jug].append((paso, nuevo_hp))

    if paso == 0 or not trayectorias:
        print("[AVISO] No hubo cambios de HP registrados para el Grafico 3.")
        return None

    fig, ax_av = plt.subplots(figsize=(10.5, 5.5))
    ax_col = ax_av.twinx()

    paleta_av = ["#154360", "#2980B9", "#7FB3D5", "#5DADE2"]
    idx_av = 0
    handles_leyenda = []

    hp_inicial_coloso = None
    ticks_col = set()
    ticks_av = set()

    for jug, puntos in trayectorias.items():
        eq = equipos_jug.get(jug, "AVENTURERO")
        xs = [p[0] for p in puntos]
        ys = [p[1] for p in puntos]
        hp_ini = ys[0]

        if eq == "COLOSO":
            hp_inicial_coloso = hp_ini
            ticks_col.update([0, hp_ini, min(ys)])
            (ln,) = ax_col.plot(
                xs,
                ys,
                marker="s",
                linewidth=2.4,
                color="#C0392B",
                label=f"{jug} (Coloso - Ini: {hp_ini} HP)",
            )
            handles_leyenda.append(ln)

            # Anotar HP inicial justo sobre el punto de inicio (x=0)
            ax_col.annotate(
                f"     {hp_ini}",
                xy=(xs[0], ys[0]),
                xytext=(4, 6),
                textcoords="offset points",
                fontsize=8,
                fontweight="bold",
                color="#C0392B",
            )
        else:
            color = paleta_av[idx_av % len(paleta_av)]
            idx_av += 1
            ticks_av.update([0, hp_ini])
            (ln,) = ax_av.plot(
                xs,
                ys,
                marker="o",
                linewidth=2.0,
                color=color,
                label=f"{jug} (Ini: {hp_ini} HP)",
            )
            handles_leyenda.append(ln)

            ax_av.annotate(
                f"{hp_ini}",
                xy=(xs[0], ys[0]),
                xytext=(3, 4),
                textcoords="offset points",
                fontsize=7.5,
                color=color,
            )

    # Linea horizontal de referencia para la vida inicial del Coloso
    if hp_inicial_coloso is not None:
        linea_ref = ax_col.axhline(
            hp_inicial_coloso,
            linestyle=":",
            linewidth=1.5,
            color="#C0392B",
            alpha=0.85,
            label=f"HP inicial Coloso ({hp_inicial_coloso})",
        )
        handles_leyenda.append(linea_ref)

    ax_av.set_title(f"Evolucion del HP por jugador durante la Partida {pid}")
    ax_av.set_xlabel("Eventos de combate (dano / curacion)")
    ax_av.set_ylabel("HP Aventureros", color="#1F618D")
    ax_col.set_ylabel("HP Coloso", color="#C0392B")

    ax_av.tick_params(axis="y", labelcolor="#1F618D")
    ax_col.tick_params(axis="y", labelcolor="#C0392B")

    max_av = max([p[1] for j, pts in trayectorias.items() if equipos_jug.get(j) != "COLOSO" for p in pts] or [300])
    max_col = max([p[1] for j, pts in trayectorias.items() if equipos_jug.get(j) == "COLOSO" for p in pts] or [1500])

    ax_av.set_ylim(0, max_av * 1.12)
    ax_col.set_ylim(0, max_col * 1.12)

    # Incluir el valor inicial del Coloso entre los ticks del eje derecho
    ticks_actuales_col = sorted(set(ax_col.get_yticks()).union(ticks_col))
    ticks_actuales_col = [t for t in ticks_actuales_col if 0 <= t <= max_col * 1.12]
    ax_col.set_yticks(ticks_actuales_col)

    ax_av.grid(True, linestyle="--", alpha=0.4)

    if handles_leyenda:
        ax_av.legend(
            handles=handles_leyenda,
            title="Participantes y HP inicial",
            loc="lower center",
            bbox_to_anchor=(0.5, 1.10),
            ncol=min(3, len(handles_leyenda)),
            frameon=True,
        )

    plt.tight_layout()
    carpeta_abs = os.path.abspath(carpeta_out)
    os.makedirs(carpeta_abs, exist_ok=True)
    ruta_salida = os.path.join(carpeta_abs, "03_vida_tracking.png")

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
        print(f"[OK] Grafico 3 generado en: {generado}")