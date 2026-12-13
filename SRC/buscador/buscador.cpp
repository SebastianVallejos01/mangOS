#include <iostream>
#include <fstream>
#include <sstream>
#include <string>
#include <chrono>
#include <iomanip>
#include <filesystem>

#include "../userManager/userManager.hpp"
#include "ipc_common.hpp"

namespace fs = std::filesystem;

static std::string resolverEjecutable(const std::string& pathConfig) {
#ifdef _WIN32
    if (fs::exists(pathConfig)) return pathConfig;
    if (fs::exists(pathConfig + ".exe")) return pathConfig + ".exe";
#endif
    return pathConfig;
}

static std::string obtenerEjecutablePython() {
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

static std::string extraerCampoString(const std::string& json, const std::string& clave) {
    std::string patron = "\"" + clave + "\":\"";
    size_t pos = json.find(patron);
    if (pos == std::string::npos) return "";
    pos += patron.size();
    std::string out;
    for (size_t i = pos; i < json.size(); ++i) {
        if (json[i] == '\\' && i + 1 < json.size()) {
            out.push_back(json[i]);
            out.push_back(json[i + 1]);
            ++i;
            continue;
        }
        if (json[i] == '"') break;
        out.push_back(json[i]);
    }
    return out;
}

static double extraerCampoDouble(const std::string& json, const std::string& clave, double defVal = 0.0) {
    std::string patron = "\"" + clave + "\":";
    size_t pos = json.find(patron);
    if (pos == std::string::npos) return defVal;
    pos += patron.size();
    size_t fin = json.find_first_of(",}", pos);
    if (fin == std::string::npos) return defVal;
    try {
        return std::stod(json.substr(pos, fin - pos));
    } catch (...) {
        return defVal;
    }
}

static int extraerCampoInt(const std::string& json, const std::string& clave, int defVal = 0) {
    return static_cast<int>(extraerCampoDouble(json, clave, static_cast<double>(defVal)));
}

static std::string actualizarTiempoTotalJson(const std::string& json, double tiempoTotalMs) {
    std::string patron = "\"tiempo_total_ms\":";
    size_t pos = json.find(patron);
    if (pos == std::string::npos) return json;
    pos += patron.size();
    size_t fin = json.find_first_of(",}", pos);
    if (fin == std::string::npos) return json;

    std::ostringstream oss;
    oss << std::fixed << std::setprecision(4) << tiempoTotalMs;
    return json.substr(0, pos) + oss.str() + json.substr(fin);
}

static std::string formatearJsonLegible(const std::string& json) {
    std::ostringstream out;
    int indent = 0;
    bool enComillas = false;

    auto nuevaLinea = [&](int nivel) {
        out << "\n" << std::string(static_cast<size_t>(nivel * 2), ' ');
    };

    for (size_t i = 0; i < json.size(); ++i) {
        char c = json[i];
        if (c == '"' && (i == 0 || json[i - 1] != '\\')) {
            enComillas = !enComillas;
            out << c;
            continue;
        }
        if (enComillas) {
            out << c;
            continue;
        }

        if (c == '{' || c == '[') {
            out << c;
            if (i + 1 < json.size() && ((c == '{' && json[i + 1] == '}') || (c == '[' && json[i + 1] == ']'))) {
                out << json[++i];
            } else {
                indent++;
                nuevaLinea(indent);
            }
        } else if (c == '}' || c == ']') {
            indent = std::max(0, indent - 1);
            nuevaLinea(indent);
            out << c;
        } else if (c == ',') {
            out << ',';
            nuevaLinea(indent);
        } else if (c == ':') {
            out << ": ";
        } else if (!std::isspace(static_cast<unsigned char>(c))) {
            out << c;
        }
    }
    return out.str();
}

int main() {
    fs::path rutaEnv = getEnvFile(fs::current_path(), ".env");
    if (rutaEnv.empty() || !fs::exists(rutaEnv)) {
        std::cerr << "[BUSCADOR] Error: No se encontró el archivo .env.\n";
        return 1;
    }

    auto vCachePath = getEnvVar(rutaEnv, "PATH_CACHE");
    auto vLogPath   = getEnvVar(rutaEnv, "PATH_LOG_BUSCADOR");
    auto vPyPath    = getEnvVar(rutaEnv, "PATH_ANALISIS_BUSCADOR");
    auto vGrafPath  = getEnvVar(rutaEnv, "PATH_GRAFICOS_BUSCADOR");

    if (!vCachePath || !vLogPath) {
        std::cerr << "[BUSCADOR] Error: Faltan variables de entorno (PATH_CACHE, PATH_LOG_BUSCADOR).\n";
        return 1;
    }

    std::string cacheBin = resolverEjecutable(vCachePath.value());
    if (!fs::exists(cacheBin)) {
        std::cerr << "[BUSCADOR] Error: No se encontró el ejecutable de caché en: " << cacheBin << "\n";
        return 1;
    }

    fs::path rutaLog = vLogPath.value();
    if (rutaLog.has_parent_path()) {
        fs::create_directories(rutaLog.parent_path());
    }

    buscador_ipc::CanalProceso canalCache;
    if (!buscador_ipc::iniciarProcesoHijo(cacheBin, canalCache)) {
        std::cerr << "[BUSCADOR] Error: No se pudo iniciar el proceso cache.\n";
        return 1;
    }

    std::string lineaReady;
    if (!canalCache.leerLinea(lineaReady) || lineaReady != "READY") {
        std::cerr << "[BUSCADOR] Error: El proceso caché no respondió READY al iniciar.\n";
        canalCache.escribirLinea("__EXIT__");
        canalCache.cerrar();
        return 1;
    }

    std::ofstream logFile(rutaLog, std::ios::app);
    if (!logFile.is_open()) {
        std::cerr << "[BUSCADOR] Aviso: No se pudo abrir el log en " << rutaLog.string() << "\n";
    }

    int pid = buscador_ipc::obtenerPid();
    std::cout << "\nBUSCADOR SistOpe\n";
    std::cout << "PID: " << pid << "\n";
    std::cout << "(Escriba 'salir' para finalizar)\n\n";

    int consultasRealizadas = 0;
    bool primera = true;
    std::string consulta;

    while (true) {
        std::cout << (primera ? "Ingrese consulta: " : "Ingrese nueva consulta: ");
        if (!std::getline(std::cin, consulta)) {
            break;
        }
        std::string limpia = limpiarString(consulta);
        std::string lower = buscador_ipc::normalizarConsulta(limpia);
        if (lower == "salir" || lower == "exit") {
            break;
        }
        if (limpia.empty()) {
            std::cout << "Consulta vacía. Intente nuevamente.\n";
            continue;
        }
        primera = false;

        auto tInicio = std::chrono::steady_clock::now();
        if (!canalCache.escribirLinea(limpia)) {
            std::cerr << "[BUSCADOR] Error: Se perdió la comunicación con el proceso caché.\n";
            break;
        }

        std::string respJson;
        if (!canalCache.leerLinea(respJson)) {
            std::cerr << "[BUSCADOR] Error: No se recibió respuesta del proceso caché.\n";
            break;
        }
        auto tFin = std::chrono::steady_clock::now();

        double tiempoTotalMs = std::chrono::duration<double, std::milli>(tFin - tInicio).count();
        std::string jsonFinal = actualizarTiempoTotalJson(respJson, tiempoTotalMs);

        std::cout << formatearJsonLegible(jsonFinal) << "\n\n";

        if (logFile.is_open()) {
            std::string origen = extraerCampoString(jsonFinal, "origen_respuesta");
            double tCache = extraerCampoDouble(jsonFinal, "tiempo_cache_ms", 0.0);
            double tMotor = extraerCampoDouble(jsonFinal, "tiempo_motor_ms", 0.0);
            int cantRes = extraerCampoInt(jsonFinal, "cantidad_resultados", 0);

            logFile << std::fixed << std::setprecision(4);
            logFile << "{"
                    << "\"timestamp\":\"" << buscador_ipc::timestampActual() << "\","
                    << "\"pid\":" << pid << ","
                    << "\"query\":\"" << buscador_ipc::escaparJson(limpia) << "\","
                    << "\"origen_respuesta\":\"" << origen << "\","
                    << "\"tiempo_cache_ms\":" << tCache << ","
                    << "\"tiempo_motor_ms\":" << tMotor << ","
                    << "\"tiempo_total_ms\":" << tiempoTotalMs << ","
                    << "\"cantidad_resultados\":" << cantRes
                    << "}\n";
            logFile.flush();
        }
        consultasRealizadas++;
    }

    if (logFile.is_open()) {
        logFile.close();
    }

    // Finalización controlada de procesos e IPC
    canalCache.escribirLinea("__EXIT__");
    canalCache.cerrar();

    // Generar gráfico comparativo automáticamente si hubo consultas
    if (consultasRealizadas > 0 && vPyPath && vGrafPath && fs::exists(vPyPath.value())) {
        std::cout << "\nGenerando gráfico de rendimiento del buscador con Python...\n";
        std::string pyBin = obtenerEjecutablePython();
        std::string cmd = pyBin + " \"" + vPyPath.value() + "\" \""
                        + rutaLog.string() + "\" \"" + vGrafPath.value() + "\"";
        int status = std::system(cmd.c_str());
        if (status != 0) {
            std::cerr << "Aviso: El análisis Python finalizó con código (" << status << ").\n";
        }
    }

    std::cout << "Buscador finalizado de forma controlada.\n";
    return 0;
}
