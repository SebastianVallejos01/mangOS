#include <iostream>
#include <string>
#include <list>
#include <unordered_map>
#include <chrono>
#include <iomanip>
#include <sstream>
#include <filesystem>

#include "../userManager/userManager.hpp"
#include "ipc_common.hpp"

namespace fs = std::filesystem;

struct EntradaCache {
    std::string clave;
    std::string respuestaArrayJson; // "[...]"
    int topk = 0;
    int cantidadResultados = 0;
};

static std::string resolverEjecutable(const std::string& pathConfig) {
#ifdef _WIN32
    if (fs::exists(pathConfig)) return pathConfig;
    if (fs::exists(pathConfig + ".exe")) return pathConfig + ".exe";
#endif
    return pathConfig;
}

static bool extraerCampoNumero(const std::string& json, const std::string& clave, double& valor) {
    std::string patron = "\"" + clave + "\":";
    size_t pos = json.find(patron);
    if (pos == std::string::npos) return false;
    pos += patron.size();
    size_t fin = json.find_first_of(",}", pos);
    if (fin == std::string::npos) return false;
    try {
        valor = std::stod(json.substr(pos, fin - pos));
        return true;
    } catch (...) {
        return false;
    }
}

static bool extraerCampoInt(const std::string& json, const std::string& clave, int& valor) {
    double tmp = 0;
    if (!extraerCampoNumero(json, clave, tmp)) return false;
    valor = static_cast<int>(tmp);
    return true;
}

static std::string extraerArregloRespuesta(const std::string& json) {
    std::string patron = "\"respuesta\":";
    size_t pos = json.find(patron);
    if (pos == std::string::npos) return "[]";
    pos += patron.size();
    size_t inicio = json.find('[', pos);
    if (inicio == std::string::npos) return "[]";

    int nivel = 0;
    bool enComillas = false;
    for (size_t i = inicio; i < json.size(); ++i) {
        char c = json[i];
        if (c == '"' && (i == 0 || json[i - 1] != '\\')) {
            enComillas = !enComillas;
        } else if (!enComillas) {
            if (c == '[') nivel++;
            else if (c == ']') {
                nivel--;
                if (nivel == 0) {
                    return json.substr(inicio, i - inicio + 1);
                }
            }
        }
    }
    return "[]";
}

int main() {
    fs::path rutaEnv = getEnvFile(fs::current_path(), ".env");
    if (rutaEnv.empty() || !fs::exists(rutaEnv)) {
        std::cerr << "[CACHE] Error: No se encontró el archivo .env.\n";
        return 1;
    }

    auto vCacheSize = getEnvVar(rutaEnv, "CACHE_SIZE");
    auto vMotorPath = getEnvVar(rutaEnv, "PATH_MOTOR_BUSQUEDA");
    auto vTopk      = getEnvVar(rutaEnv, "TOPK");

    if (!vCacheSize || !vMotorPath || !vTopk) {
        std::cerr << "[CACHE] Error: Faltan variables de entorno (CACHE_SIZE, PATH_MOTOR_BUSQUEDA, TOPK).\n";
        return 1;
    }

    size_t cacheSize = 0;
    int topkDefault = 0;
    try {
        long long cs = std::stoll(vCacheSize.value());
        long long tk = std::stoll(vTopk.value());
        if (cs <= 0 || tk <= 0) throw std::invalid_argument("valor <= 0");
        cacheSize = static_cast<size_t>(cs);
        topkDefault = static_cast<int>(tk);
    } catch (...) {
        std::cerr << "[CACHE] Error: CACHE_SIZE y TOPK deben ser enteros positivos.\n";
        return 1;
    }

    std::string motorBin = resolverEjecutable(vMotorPath.value());
    if (!fs::exists(motorBin)) {
        std::cerr << "[CACHE] Error: No se encontró el ejecutable del motor en: " << motorBin << "\n";
        return 1;
    }

    buscador_ipc::CanalProceso canalMotor;
    if (!buscador_ipc::iniciarProcesoHijo(motorBin, canalMotor)) {
        std::cerr << "[CACHE] Error: No se pudo iniciar el proceso motor_busqueda.\n";
        return 1;
    }

    std::string lineaReady;
    if (!canalMotor.leerLinea(lineaReady) || lineaReady != "READY") {
        std::cerr << "[CACHE] Error: El motor de búsqueda no respondió READY al iniciar.\n";
        canalMotor.escribirLinea("__EXIT__");
        canalMotor.cerrar();
        return 1;
    }

    // Política de reemplazo: LRU (Least Recently Used)
    std::list<EntradaCache> lruLista;
    std::unordered_map<std::string, std::list<EntradaCache>::iterator> mapaCache;

    // Señal de listo hacia BUSCADOR
    std::cout << "READY\n" << std::flush;

    std::string consulta;
    while (std::getline(std::cin, consulta)) {
        if (!consulta.empty() && consulta.back() == '\r') {
            consulta.pop_back();
        }
        if (consulta == "__EXIT__") {
            break;
        }

        auto tInicioTotal = std::chrono::steady_clock::now();
        auto tInicioCache = std::chrono::steady_clock::now();

        std::string clave = buscador_ipc::normalizarConsulta(consulta);
        auto it = mapaCache.find(clave);

        std::string origenRespuesta;
        double tiempoCacheMs = 0.0;
        double tiempoMotorMs = 0.0;
        int topk = topkDefault;
        int cantidadResultados = 0;
        std::string respuestaArrayJson = "[]";

        if (it != mapaCache.end()) {
            // CACHE HIT
            lruLista.splice(lruLista.begin(), lruLista, it->second);
            auto tFinCache = std::chrono::steady_clock::now();
            tiempoCacheMs = std::chrono::duration<double, std::milli>(tFinCache - tInicioCache).count();

            origenRespuesta = "CACHE";
            tiempoMotorMs = 0.0;
            topk = it->second->topk;
            cantidadResultados = it->second->cantidadResultados;
            respuestaArrayJson = it->second->respuestaArrayJson;
        } else {
            // CACHE MISS
            auto tFinCache = std::chrono::steady_clock::now();
            tiempoCacheMs = std::chrono::duration<double, std::milli>(tFinCache - tInicioCache).count();

            origenRespuesta = "MOTOR_BUSQUEDA";
            if (!canalMotor.escribirLinea(consulta)) {
                std::cerr << "[CACHE] Error: Falló el envío de consulta al motor.\n";
                break;
            }

            std::string respMotor;
            if (!canalMotor.leerLinea(respMotor)) {
                std::cerr << "[CACHE] Error: Falló la lectura de respuesta del motor.\n";
                break;
            }

            extraerCampoNumero(respMotor, "tiempo_motor_ms", tiempoMotorMs);
            extraerCampoInt(respMotor, "topk", topk);
            extraerCampoInt(respMotor, "cantidad_resultados", cantidadResultados);
            respuestaArrayJson = extraerArregloRespuesta(respMotor);

            // Almacenar en caché respetando CACHE_SIZE (política LRU)
            if (lruLista.size() >= cacheSize) {
                const std::string& claveEvict = lruLista.back().clave;
                mapaCache.erase(claveEvict);
                lruLista.pop_back();
            }
            lruLista.push_front({clave, respuestaArrayJson, topk, cantidadResultados});
            mapaCache[clave] = lruLista.begin();
        }

        auto tFinTotal = std::chrono::steady_clock::now();
        double tiempoTotalMs = std::chrono::duration<double, std::milli>(tFinTotal - tInicioTotal).count();

        std::ostringstream json;
        json << std::fixed << std::setprecision(4);
        json << "{"
             << "\"query\":\"" << buscador_ipc::escaparJson(consulta) << "\","
             << "\"origen_respuesta\":\"" << origenRespuesta << "\","
             << "\"tiempo_cache_ms\":" << tiempoCacheMs << ","
             << "\"tiempo_motor_ms\":" << tiempoMotorMs << ","
             << "\"tiempo_total_ms\":" << tiempoTotalMs << ","
             << "\"topk\":" << topk << ","
             << "\"cantidad_resultados\":" << cantidadResultados << ","
             << "\"respuesta\":" << respuestaArrayJson
             << "}\n";

        std::cout << json.str() << std::flush;
    }

    canalMotor.escribirLinea("__EXIT__");
    canalMotor.cerrar();
    return 0;
}
