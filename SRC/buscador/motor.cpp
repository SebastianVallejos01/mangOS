#include <iostream>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>
#include <unordered_map>
#include <unordered_set>
#include <algorithm>
#include <chrono>
#include <iomanip>
#include <filesystem>

#include "../userManager/userManager.hpp"
#include "ipc_common.hpp"

namespace fs = std::filesystem;

struct ResultadoLibro {
    int idLibro;
    std::string nombre;
    long long score;
};

static bool cargarMapaLibros(const fs::path& ruta, std::unordered_map<int, std::string>& mapa) {
    std::ifstream in(ruta);
    if (!in.is_open()) return false;

    std::string linea;
    while (std::getline(in, linea)) {
        std::string limpia = limpiarString(linea);
        if (limpia.empty()) continue;

        size_t pos = limpia.find(';');
        if (pos == std::string::npos) continue;

        try {
            int id = std::stoi(limpia.substr(0, pos));
            std::string nombre = limpiarString(limpia.substr(pos + 1));
            if (!nombre.empty()) {
                mapa[id] = nombre;
            }
        } catch (...) {
            continue;
        }
    }
    return !mapa.empty();
}

static bool cargarIndiceInvertido(
    const fs::path& ruta,
    std::unordered_map<std::string, std::vector<std::pair<int, int>>>& indice
) {
    std::ifstream in(ruta);
    if (!in.is_open()) return false;

    std::string linea;
    while (std::getline(in, linea)) {
        std::string limpia = limpiarString(linea);
        if (limpia.empty()) continue;

        size_t pos = limpia.find(';');
        if (pos == std::string::npos) continue;

        std::string palabra = limpia.substr(0, pos);
        for (char& c : palabra) {
            c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
        }

        std::vector<std::pair<int, int>> apariciones;
        std::string resto = limpia.substr(pos + 1);
        std::stringstream ss(resto);
        std::string item;

        while (std::getline(ss, item, ';')) {
            if (item.size() < 5) continue;
            if (item.front() == '(' && item.back() == ')') {
                std::string inner = item.substr(1, item.size() - 2);
                size_t coma = inner.find(',');
                if (coma == std::string::npos) continue;
                try {
                    int id = std::stoi(inner.substr(0, coma));
                    int freq = std::stoi(inner.substr(coma + 1));
                    apariciones.emplace_back(id, freq);
                } catch (...) {
                    continue;
                }
            }
        }

        if (!apariciones.empty()) {
            indice[std::move(palabra)] = std::move(apariciones);
        }
    }
    return !indice.empty();
}

int main() {
    fs::path rutaEnv = getEnvFile(fs::current_path(), ".env");
    if (rutaEnv.empty() || !fs::exists(rutaEnv)) {
        std::cerr << "[MOTOR] Error: No se encontró el archivo .env.\n";
        return 1;
    }

    auto vIndice = getEnvVar(rutaEnv, "INDEX_LIBROS");
    if (!vIndice) vIndice = getEnvVar(rutaEnv, "PATH_INDICE_INVERTIDO");

    auto vMapa = getEnvVar(rutaEnv, "ID_LIBROS");
    if (!vMapa) vMapa = getEnvVar(rutaEnv, "PATH_MAPA_LIBROS");

    auto vTopk = getEnvVar(rutaEnv, "TOPK");

    if (!vIndice || !vMapa || !vTopk) {
        std::cerr << "[MOTOR] Error: Faltan variables de entorno (INDEX_LIBROS, ID_LIBROS, TOPK).\n";
        return 1;
    }

    int topk = 0;
    try {
        topk = std::stoi(vTopk.value());
        if (topk <= 0) throw std::invalid_argument("topk <= 0");
    } catch (...) {
        std::cerr << "[MOTOR] Error: TOPK debe ser un entero positivo.\n";
        return 1;
    }

    std::unordered_map<int, std::string> mapaLibros;
    if (!cargarMapaLibros(vMapa.value(), mapaLibros)) {
        std::cerr << "[MOTOR] Error: No se pudo cargar el mapa de libros desde " << vMapa.value() << "\n";
        return 1;
    }

    std::unordered_map<std::string, std::vector<std::pair<int, int>>> indice;
    if (!cargarIndiceInvertido(vIndice.value(), indice)) {
        std::cerr << "[MOTOR] Error: No se pudo cargar el índice invertido desde " << vIndice.value() << "\n";
        return 1;
    }

    // Señal de listo hacia CACHE
    std::cout << "READY\n" << std::flush;

    std::string consulta;
    while (std::getline(std::cin, consulta)) {
        if (!consulta.empty() && consulta.back() == '\r') {
            consulta.pop_back();
        }
        if (consulta == "__EXIT__") {
            break;
        }

        auto tInicio = std::chrono::steady_clock::now();

        std::vector<std::string> tokens = buscador_ipc::tokenizarConsulta(consulta);
        std::unordered_set<std::string> unicos(tokens.begin(), tokens.end());

        std::unordered_map<int, long long> scores;
        for (const auto& tok : unicos) {
            auto it = indice.find(tok);
            if (it != indice.end()) {
                for (const auto& par : it->second) {
                    scores[par.first] += par.second;
                }
            }
        }

        std::vector<ResultadoLibro> resultados;
        resultados.reserve(scores.size());
        for (const auto& par : scores) {
            auto itNom = mapaLibros.find(par.first);
            std::string nombre = (itNom != mapaLibros.end())
                                     ? itNom->second
                                     : ("Libro_" + std::to_string(par.first));
            resultados.push_back({par.first, nombre, par.second});
        }

        std::sort(resultados.begin(), resultados.end(), [](const ResultadoLibro& a, const ResultadoLibro& b) {
            if (a.score != b.score) return a.score > b.score;
            return a.idLibro < b.idLibro;
        });

        if (static_cast<int>(resultados.size()) > topk) {
            resultados.resize(static_cast<size_t>(topk));
        }

        auto tFin = std::chrono::steady_clock::now();
        double tiempoMotorMs = std::chrono::duration<double, std::milli>(tFin - tInicio).count();

        std::ostringstream json;
        json << std::fixed << std::setprecision(4);
        json << "{"
             << "\"tiempo_motor_ms\":" << tiempoMotorMs << ","
             << "\"topk\":" << topk << ","
             << "\"cantidad_resultados\":" << resultados.size() << ","
             << "\"respuesta\":[";

        for (size_t i = 0; i < resultados.size(); ++i) {
            if (i > 0) json << ",";
            json << "{"
                 << "\"libro\":\"" << buscador_ipc::escaparJson(resultados[i].nombre) << "\","
                 << "\"score\":" << resultados[i].score
                 << "}";
        }
        json << "]}\n";

        std::cout << json.str() << std::flush;
    }

    return 0;
}
