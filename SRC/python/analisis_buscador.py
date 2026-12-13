import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def cargar_env_fallback(ruta_env: Path) -> dict:
    variables = {}
    if not ruta_env.exists():
        return variables
    with open(ruta_env, "r", encoding="utf-8") as f:
        for linea in f:
            linea = linea.strip()
            if not linea or linea.startswith("#") or "=" not in linea:
                continue
            clave, valor = linea.split("=", 1)
            variables[clave.strip()] = valor.strip()
    return variables


def resolver_rutas() -> tuple[Path, Path]:
    if len(sys.argv) >= 3:
        return Path(sys.argv[1]), Path(sys.argv[2])
    env_vars = cargar_env_fallback(Path(".env"))
    ruta_log = Path(env_vars.get("PATH_LOG_BUSCADOR", "BD/LOGS/log_buscador.jsonl"))
    ruta_salida = Path(env_vars.get("PATH_GRAFICOS_BUSCADOR", "resultados/buscador"))
    return ruta_log, ruta_salida


def leer_log_jsonl(ruta_log: Path) -> list[dict]:
    registros = []
    with open(ruta_log, "r", encoding="utf-8") as f:
        for linea in f:
            linea = linea.strip()
            if not linea:
                continue
            try:
                registros.append(json.loads(linea))
            except json.JSONDecodeError:
                continue
    return registros


def generar_grafico(registros: list[dict], ruta_salida: Path) -> Path:
    ruta_salida.mkdir(parents=True, exist_ok=True)

    # Agrupar por consulta normalizada conservando orden de aparición
    por_consulta: dict[str, dict[str, list[float]]] = {}
    for reg in registros:
        q = str(reg.get("query", "")).strip()
        if not q:
            continue
        q_norm = " ".join(q.lower().split())
        origen = reg.get("origen_respuesta", "")
        t_total = float(reg.get("tiempo_total_ms", 0.0))

        if q_norm not in por_consulta:
            por_consulta[q_norm] = {"label": q, "MOTOR_BUSQUEDA": [], "CACHE": []}
        if origen in ("MOTOR_BUSQUEDA", "CACHE"):
            por_consulta[q_norm][origen].append(t_total)

    etiquetas = []
    tiempos_motor = []
    tiempos_cache = []

    for datos in por_consulta.values():
        etiquetas.append(datos["label"])
        m_list = datos["MOTOR_BUSQUEDA"]
        c_list = datos["CACHE"]
        tiempos_motor.append(float(np.mean(m_list)) if m_list else 0.0)
        tiempos_cache.append(float(np.mean(c_list)) if c_list else 0.0)

    x = np.arange(len(etiquetas))
    ancho = 0.36

    fig, ax = plt.subplots(figsize=(max(8, len(etiquetas) * 1.4), 5))
    barras_motor = ax.bar(x - ancho / 2, tiempos_motor, ancho, label="Motor", color="#1f77b4")
    barras_cache = ax.bar(x + ancho / 2, tiempos_cache, ancho, label="Caché", color="#ff7f0e")

    for barra in list(barras_motor) + list(barras_cache):
        h = barra.get_height()
        if h > 0:
            ax.annotate(
                f"{h:.2f}",
                xy=(barra.get_x() + barra.get_width() / 2, h),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                fontsize=8,
            )

    ax.set_title("Rendimiento del buscador (Motor vs Caché)", fontsize=12, fontweight="bold")
    ax.set_xlabel("Consultas", fontsize=10)
    ax.set_ylabel("Tiempo total (ms)", fontsize=10)
    ax.set_xticks(x)
    ax.set_xticklabels(etiquetas, rotation=20, ha="right")
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()

    img_path = ruta_salida / "rendimiento_buscador.png"
    fig.savefig(img_path, dpi=150)
    plt.close(fig)
    return img_path


def main():
    ruta_log, ruta_salida = resolver_rutas()
    if not ruta_log.exists():
        print(f"Error: No se encontró el archivo de log en '{ruta_log}'.", file=sys.stderr)
        sys.exit(1)

    registros = leer_log_jsonl(ruta_log)
    if not registros:
        print("Aviso: El log del buscador está vacío. No se generó gráfico.")
        sys.exit(0)

    img_path = generar_grafico(registros, ruta_salida)

    hits = [r["tiempo_total_ms"] for r in registros if r.get("origen_respuesta") == "CACHE"]
    misses = [r["tiempo_total_ms"] for r in registros if r.get("origen_respuesta") == "MOTOR_BUSQUEDA"]

    print(f"Consultas analizadas: {len(registros)} (Motor: {len(misses)}, Caché: {len(hits)})")
    if misses:
        print(f"Tiempo promedio Motor: {np.mean(misses):.4f} ms")
    if hits:
        print(f"Tiempo promedio Caché: {np.mean(hits):.4f} ms")
    print(f"Gráfico guardado en: {img_path}")


if __name__ == "__main__":
    main()
