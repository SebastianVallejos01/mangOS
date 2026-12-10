import os
import sys
from pathlib import Path

# Backend no interactivo: garantiza guardar PNG sin abrir ventanas (Req 2.A.10)
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def cargar_env_fallback(ruta_env: Path) -> dict:
    """Lee pares CLAVE=VALOR desde .env si no se pasaron argumentos CLI."""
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
    """Obtiene la ruta del log y carpeta de gráficos desde argv o .env."""
    if len(sys.argv) >= 3:
        return Path(sys.argv[1]), Path(sys.argv[2])

    env_vars = cargar_env_fallback(Path(".env"))
    ruta_log = Path(env_vars.get("PATH_LOG_RENDIMIENTO", "BD/LOGS/log_rendimiento.txt"))
    ruta_salida = Path(env_vars.get("PATH_GRAFICOS_RENDIMIENTO", "resultados/rendimiento_indice"))
    return ruta_log, ruta_salida


def generar_graficos(df: pd.DataFrame, ruta_salida: Path) -> list[Path]:
    """Genera los gráficos obligatorio y complementarios en formato PNG."""
    ruta_salida.mkdir(parents=True, exist_ok=True)
    archivos_generados = []

    threads = df["Threads"].tolist()
    tiempos = df["Tiempo_s"].tolist()
    productividad = df["Productividad"].tolist()
    speedup_obtenido = df["Speedup"].tolist()
    speedup_ideal = df["Speedup_Ideal"].tolist()
    total_libros = int(df["Libros"].iloc[0])

    # ---------------------------------------------------------
    # 1. Gráfico obligatorio: Tiempo total vs Cantidad de threads
    # ---------------------------------------------------------
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(threads, tiempos, marker="o", linewidth=2, markersize=7, color="#1f77b4")

    for x, y in zip(threads, tiempos):
        ax.annotate(
            f"{y:.3f}s",
            (x, y),
            textcoords="offset points",
            xytext=(0, 8),
            ha="center",
            fontsize=8.5,
        )

    ax.set_title(f"Tiempo de procesamiento · {total_libros} libros", fontsize=12, fontweight="bold")
    ax.set_xlabel("Threads", fontsize=10)
    ax.set_ylabel("Tiempo (s)", fontsize=10)
    ax.set_xticks(threads)
    ax.set_ylim(bottom=0, top=max(tiempos) * 1.18 if max(tiempos) > 0 else 1)
    ax.grid(True, linestyle="--", alpha=0.4)
    fig.tight_layout()

    img_tiempo = ruta_salida / "01_tiempo_vs_threads.png"
    fig.savefig(img_tiempo, dpi=150)
    plt.close(fig)
    archivos_generados.append(img_tiempo)

    # ---------------------------------------------------------
    # 2. Gráfico complementario: Productividad (Libros / s)
    # ---------------------------------------------------------
    fig, ax = plt.subplots(figsize=(9, 4.5))
    etiquetas_x = [str(t) for t in threads]
    barras = ax.bar(etiquetas_x, productividad, color="#2b7bba", width=0.55)

    for barra in barras:
        altura = barra.get_height()
        ax.annotate(
            f"{altura:.2f}",
            xy=(barra.get_x() + barra.get_width() / 2, altura),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            fontsize=8.5,
        )

    ax.set_title("Productividad (Libros procesados por segundo)", fontsize=12, fontweight="bold")
    ax.set_xlabel("Threads", fontsize=10)
    ax.set_ylabel("Libros/s", fontsize=10)
    ax.set_ylim(bottom=0, top=max(productividad) * 1.18 if max(productividad) > 0 else 1)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()

    img_prod = ruta_salida / "02_productividad.png"
    fig.savefig(img_prod, dpi=150)
    plt.close(fig)
    archivos_generados.append(img_prod)

    # ---------------------------------------------------------
    # 3. Gráfico complementario: Factor de aceleración (Speedup)
    # ---------------------------------------------------------
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(threads, speedup_ideal, linestyle="--", linewidth=1.8, color="#1f77b4", label="Ideal")
    ax.plot(threads, speedup_obtenido, marker="o", linewidth=2, markersize=7, color="#ff7f0e", label="Obtenido")

    for x, y in zip(threads, speedup_obtenido):
        ax.annotate(
            f"{y:.2f}x",
            (x, y),
            textcoords="offset points",
            xytext=(0, 8),
            ha="center",
            fontsize=8.5,
        )

    ax.set_title("Factor de aceleración (Speedup = T1 / Tp)", fontsize=12, fontweight="bold")
    ax.set_xlabel("Threads", fontsize=10)
    ax.set_ylabel("Speedup", fontsize=10)
    ax.set_xticks(threads)
    ax.legend(loc="upper left")
    ax.grid(True, linestyle="--", alpha=0.4)
    fig.tight_layout()

    img_speedup = ruta_salida / "03_speedup.png"
    fig.savefig(img_speedup, dpi=150)
    plt.close(fig)
    archivos_generados.append(img_speedup)

    return archivos_generados


def main():
    ruta_log, ruta_salida = resolver_rutas()

    if not ruta_log.exists():
        print(f"Error: No se encontró el archivo de log en '{ruta_log}'.", file=sys.stderr)
        sys.exit(1)

    try:
        df = pd.read_csv(ruta_log, sep=";")
    except Exception as e:
        print(f"Error al leer el log '{ruta_log}': {e}", file=sys.stderr)
        sys.exit(1)

    if df.empty:
        print("Error: El archivo de log de rendimiento está vacío.", file=sys.stderr)
        sys.exit(1)

    # Ordenar por cantidad de threads ascendente
    df = df.sort_values(by="Threads").reset_index(drop=True)

    # Evitar divisiones por cero si una ejecución fue instantánea
    tiempos_seguros = df["Tiempo_s"].replace(0, 1e-6)

    # Tiempo base T1 (ejecución con 1 thread, o la primera disponible)
    fila_base = df[df["Threads"] == 1]
    t1 = float(fila_base["Tiempo_s"].iloc[0]) if not fila_base.empty else float(tiempos_seguros.iloc[0])
    if t1 <= 0:
        t1 = 1e-6

    df["Productividad"] = df["Libros"] / tiempos_seguros
    df["Speedup"] = t1 / tiempos_seguros
    df["Speedup_Ideal"] = df["Threads"]

    imagenes = generar_graficos(df, ruta_salida)

    # Resumen final exigido por Req 2.A.11
    configuraciones = ", ".join(str(t) for t in df["Threads"].tolist())
    libros_procesados = int(df["Libros"].iloc[0])
    mejor_fila = df.loc[df["Tiempo_s"].idxmin()]

    print("\n--- RESUMEN DE ANÁLISIS DE RENDIMIENTO ---")
    print(f"Ejecuciones analizadas : {len(df)}")
    print(f"Libros procesados      : {libros_procesados}")
    print(f"Configuraciones threads: [{configuraciones}]")
    print(f"Mejor rendimiento      : {int(mejor_fila['Threads'])} threads ({mejor_fila['Tiempo_s']:.4f} s)")
    print(f"Ubicación del log      : {ruta_log.resolve()}")
    print(f"Carpeta de gráficos    : {ruta_salida.resolve()}")
    print("Gráficos generados:")
    for img in imagenes:
        print(f"  - {img.name}")


if __name__ == "__main__":
    main()