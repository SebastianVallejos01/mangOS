#include <sstream>
#include <chrono>
#include <iomanip>
#include <ctime>

#include "../userManager/userManager.hpp"
#include "../index/index.hpp"

namespace fs = std::filesystem;

// Arreglo configurable de threads
const std::vector<int> CANT_THREADS = {1, 2, 4, 8, 16};

struct ConfigRendimiento {
    fs::path rutaEnv;
    std::string nThreadsOriginal;
    fs::path rutaIdLibros;
    fs::path rutaLogRendimiento;
    fs::path rutaPythonScript;
    fs::path rutaGraficos;
};

// Formatea un time_point a HH:MM:SS
std::string formatearHora(const std::chrono::system_clock::time_point& tp) {
    std::time_t tiempo = std::chrono::system_clock::to_time_t(tp);
    std::tm tmLocal{};
#ifdef _WIN32
    localtime_s(&tmLocal, &tiempo);
#else
    localtime_r(&tiempo, &tmLocal);
#endif
    std::ostringstream oss;
    oss << std::put_time(&tmLocal, "%H:%M:%S");
    return oss.str();
}

// Actualiza o inserta una clave en el archivo .env preservando el resto del archivo
bool actualizarEnvVar(const fs::path& rutaEnv, const std::string& clave, const std::string& nuevoValor) {
    std::ifstream entrada(rutaEnv);
    if (!entrada.is_open()) return false;

    std::vector<std::string> lineas;
    std::string linea;
    bool encontrada = false;

    while (std::getline(entrada, linea)) {
        std::string limpia = limpiarString(linea);
        if (!limpia.empty() && limpia[0] != '#') {
            size_t pos = limpia.find('=');
            if (pos != std::string::npos) {
                std::string k = limpiarString(limpia.substr(0, pos));
                if (k == clave) {
                    lineas.push_back(clave + "=" + nuevoValor);
                    encontrada = true;
                    continue;
                }
            }
        }
        lineas.push_back(linea);
    }
    entrada.close();

    if (!encontrada) {
        lineas.push_back(clave + "=" + nuevoValor);
    }

    std::ofstream salida(rutaEnv, std::ios::trunc);
    if (!salida.is_open()) return false;
    for (const auto& l : lineas) {
        salida << l << "\n";
    }
    return true;
}

// Cuenta la cantidad de libros procesados leyendo id_libros.txt
int contarLibrosIndexados(const fs::path& rutaIdLibros) {
    std::ifstream archivo(rutaIdLibros);
    if (!archivo.is_open()) return 0;

    int count = 0;
    std::string linea;
    while (std::getline(archivo, linea)) {
        if (!limpiarString(linea).empty()) {
            count++;
        }
    }
    return count;
}

// Valida todas las variables de entorno necesarias
std::optional<ConfigRendimiento> cargarConfiguracionRendimiento() {
    fs::path rutaEnv = getEnvFile(fs::current_path(), ".env");
    if (rutaEnv.empty() || !fs::exists(rutaEnv)) {
        std::cerr << "Error: No se encontró el archivo .env.\n";
        return std::nullopt;
    }

    auto vThreads = getEnvVar(rutaEnv, "N_THREADS");
    auto vIdLibros = getEnvVar(rutaEnv, "ID_LIBROS");
    auto vLog = getEnvVar(rutaEnv, "PATH_LOG_RENDIMIENTO");
    auto vPy = getEnvVar(rutaEnv, "PATH_PYTHON_RENDIMIENTO");
    auto vGraf = getEnvVar(rutaEnv, "PATH_GRAFICOS_RENDIMIENTO");

    if (!vThreads || !vIdLibros || !vLog || !vPy || !vGraf) {
        std::cerr << "Error: Faltan variables de entorno requeridas para el análisis de rendimiento.\n";
        return std::nullopt;
    }

    ConfigRendimiento cfg;
    cfg.rutaEnv = rutaEnv;
    cfg.nThreadsOriginal = vThreads.value();
    cfg.rutaIdLibros = vIdLibros.value();
    cfg.rutaLogRendimiento = vLog.value();
    cfg.rutaPythonScript = vPy.value();
    cfg.rutaGraficos = vGraf.value();

    if (!fs::exists(cfg.rutaPythonScript)) {
        std::cerr << "Error: No se encontró el script Python en: " << cfg.rutaPythonScript << "\n";
        return std::nullopt;
    }

    return cfg;
}

// Resuelve el intérprete de Python (prioriza venv local si existe)
std::string obtenerEjecutablePython() {
#ifdef _WIN32
    if (fs::exists("venv/Scripts/python.exe")) return "\"venv/Scripts/python.exe\"";
    if (fs::exists(".venv/Scripts/python.exe")) return "\".venv/Scripts/python.exe\"";
    return "python";
#else
    if (fs::exists("venv/bin/python3")) return "./venv/bin/python3";
    if (fs::exists(".venv/bin/python3")) return "./.venv/bin/python3";
    return "python3";
#endif
}

int main() {
    std::cout << "\n======================================================\n";
    std::cout << "   COORDINADOR DE RENDIMIENTO - ÍNDICE INVERTIDO\n";
    std::cout << "======================================================\n";

    auto cfgOpt = cargarConfiguracionRendimiento();
    if (!cfgOpt) {
        return 1;
    }
    ConfigRendimiento cfg = cfgOpt.value();

    // Asegurar directorios de salida para log y gráficos
    if (cfg.rutaLogRendimiento.has_parent_path()) {
        fs::create_directories(cfg.rutaLogRendimiento.parent_path());
    }
    fs::create_directories(cfg.rutaGraficos);

    // Abrir archivo log en modo truncamiento para registrar la batería de pruebas actual
    std::ofstream logFile(cfg.rutaLogRendimiento, std::ios::trunc);
    if (!logFile.is_open()) {
        std::cerr << "Error: No se pudo crear el archivo de log en " << cfg.rutaLogRendimiento << "\n";
        return 1;
    }

    // Encabezado del log (Req 2.A.3)
    logFile << "ID;Inicio;Termino;Threads;Libros;Tiempo_s\n";

    int idEjecucion = 1;
    for (int threads : CANT_THREADS) {
        std::cout << "\n[Ejecución " << idEjecucion << "/" << CANT_THREADS.size()
                  << "] Configurando N_THREADS = " << threads << "...\n";

        if (!actualizarEnvVar(cfg.rutaEnv, "N_THREADS", std::to_string(threads))) {
            std::cerr << "Error: No se pudo actualizar N_THREADS en .env\n";
            break;
        }

        auto inicioWall = std::chrono::system_clock::now();
        auto inicioMono = std::chrono::steady_clock::now();

        // Ejecución síncrona del generador de índice invertido (espera a todos los .join())
        crearIndiceInvertido();

        auto terminoMono = std::chrono::steady_clock::now();
        auto terminoWall = std::chrono::system_clock::now();

        std::chrono::duration<double> duracion = terminoMono - inicioMono;
        double segundos = duracion.count();
        int totalLibros = contarLibrosIndexados(cfg.rutaIdLibros);

        std::string strInicio = formatearHora(inicioWall);
        std::string strTermino = formatearHora(terminoWall);

        logFile << idEjecucion << ";"
                << strInicio << ";"
                << strTermino << ";"
                << threads << ";"
                << totalLibros << ";"
                << std::fixed << std::setprecision(4) << segundos << "\n";
        logFile.flush();

        std::cout << "-> Completado en " << std::fixed << std::setprecision(4)
                  << segundos << " s (" << totalLibros << " libros).\n";
        idEjecucion++;
    }

    logFile.close();

    // Restaurar valor original de N_THREADS en .env
    actualizarEnvVar(cfg.rutaEnv, "N_THREADS", cfg.nThreadsOriginal);

    // Invocar automáticamente el script Python de análisis y gráficos
    std::cout << "\nGenerando indicadores y gráficos con Python...\n";
    std::string pyBin = obtenerEjecutablePython();
    std::string comando = pyBin + " \"" + cfg.rutaPythonScript.string() + "\" \""
                        + cfg.rutaLogRendimiento.string() + "\" \""
                        + cfg.rutaGraficos.string() + "\"";

    int status = std::system(comando.c_str());
    if (status != 0) {
        std::cerr << "Aviso: El script de Python finalizó con código de error (" << status << ").\n";
    } else {
        std::cout << "Análisis finalizado. Resultados guardados en: " << cfg.rutaGraficos.string() << "\n";
    }

    return 0;
}