#include "mainMenu.hpp"

void mainMenu(const User& loggedUser, const Profile& loggedProfile, const std::string& userRuta, const std::string& rutaUserFile, const std::string& rutaPerfilFile, UserList& ListaUsuarios, ProfileList& ListaPerfiles){
    int opcion = 0;
    bool tienePermiso=false;

    do {
        std::cout << "\n========================================" << std::endl;
        std::cout << "         MENÚ PRINCIPAL mangOS          " << std::endl;
        std::cout << "========================================" << std::endl;
        std::cout << "Usuario: " << loggedUser.username << std::endl;
        std::cout << "Perfil:  " << loggedProfile.name << std::endl;
        std::cout << "----------------------------------------" << std::endl;
        std::cout << "1. Administración de usuarios y perfiles" << std::endl;
        std::cout << "2. Multiplica matrices NxM" << std::endl;
        std::cout << "3. Juego" << std::endl;
        std::cout << "4. ¿Es palíndromo?" << std::endl;
        std::cout << "5. Calcular f(x) = x^2 + 2x + 8" << std::endl;
        std::cout << "6. Conteo sobre texto" << std::endl;
        std::cout << "7. Conteo sobre archivo" << std::endl;
        std::cout << "8. Crear índice invertido de libros" << std::endl;
        std::cout << "9. Buscador SistOpe" << std::endl;
        std::cout << "10. Análisis de rendimiento del índice invertido" << std::endl;
        std::cout << "11. Estadísticas del juego multijudador" << std::endl;
        std::cout << "0. Salir" << std::endl;
        std::cout << "========================================" << std::endl;
        std::cout << "Seleccione una opción: ";

        while (!(std::cin >> opcion)) {
            std::cout << "Entrada inválida. Intente nuevamente: ";
            std::cin.clear();
            std::cin.ignore(std::numeric_limits<std::streamsize>::max(), '\n');
        }
        std::cin.ignore(std::numeric_limits<std::streamsize>::max(), '\n');

        tienePermiso = hasPermiso(loggedProfile, opcion);
        if (tienePermiso){
                
            switch (opcion) {
                case 1:
                    std::cout << "\n=== ADMINISTRACIÓN DE USUARIOS Y PERFILES ===" << std::endl;
                    std::cout << "Llamando al sistema correspondiente..." << std::endl;
                    menuUserManager(rutaUserFile, rutaPerfilFile, ListaUsuarios, ListaPerfiles);
                    break;

                case 2:
                    menuMatrices(loggedUser, loggedProfile);
                    break;

                case 3:
                    std::cout << "\n=== JUEGO ===" << std::endl;
                    menuJuego();
                    break;

                case 4:
                    menuPalindromo();
                    break;

                case 5:
                    menuPoli();
                    break;

                case 6:
                    conteoTexto(userRuta);
                    break;

                case 7:
                    menuConteoTexto();
                    break;

                case 8:
                    submenuIndex();
                    break;

                case 9: {
                    fs::path rutaEnv = getEnvFile(fs::current_path(), ".env");
                    if (rutaEnv.empty() || !fs::exists(rutaEnv)) {
                        std::cerr << "Error: No se encontró el archivo .env.\n";
                        break;
                    }

                    auto vIndice = getEnvVar(rutaEnv, "INDEX_LIBROS");
                    if (!vIndice) vIndice = getEnvVar(rutaEnv, "PATH_INDICE_INVERTIDO");
                    auto vMapa = getEnvVar(rutaEnv, "ID_LIBROS");
                    if (!vMapa) vMapa = getEnvVar(rutaEnv, "PATH_MAPA_LIBROS");
                    auto vBuscador = getEnvVar(rutaEnv, "PATH_BUSCADOR");
                    auto vCache = getEnvVar(rutaEnv, "PATH_CACHE");
                    auto vMotor = getEnvVar(rutaEnv, "PATH_MOTOR_BUSQUEDA");
                    auto vCacheSize = getEnvVar(rutaEnv, "CACHE_SIZE");
                    auto vTopk = getEnvVar(rutaEnv, "TOPK");

                    if (!vIndice || !vMapa || !vBuscador || !vCache || !vMotor || !vCacheSize || !vTopk) {
                        std::cerr << "Error: Faltan variables de entorno requeridas para el Buscador SistOpe.\n";
                        break;
                    }

                    try {
                        long long cs = std::stoll(vCacheSize.value());
                        long long tk = std::stoll(vTopk.value());
                        if (cs <= 0 || tk <= 0) {
                            std::cerr << "Error: CACHE_SIZE y TOPK deben ser enteros positivos.\n";
                            break;
                        }
                    } catch (...) {
                        std::cerr << "Error: CACHE_SIZE o TOPK no tienen un formato numérico válido.\n";
                        break;
                    }

                    // Validar existencia, lectura y contenido de indice_invertido.idx e id_libros.txt
                    std::ifstream fIndice(vIndice.value());
                    if (!fs::exists(vIndice.value()) || !fIndice.is_open() || fs::file_size(vIndice.value()) == 0) {
                        std::cerr << "Error: El archivo de índice invertido '" << vIndice.value()
                                  << "' no existe, no se puede leer o está vacío. Ejecute primero la opción 8.\n";
                        break;
                    }

                    std::ifstream fMapa(vMapa.value());
                    if (!fs::exists(vMapa.value()) || !fMapa.is_open() || fs::file_size(vMapa.value()) == 0) {
                        std::cerr << "Error: El archivo mapa de libros '" << vMapa.value()
                                  << "' no existe, no se puede leer o está vacío. Ejecute primero la opción 8.\n";
                        break;
                    }

                    auto resolverBin = [](const std::string& p) -> std::string {
#ifdef _WIN32
                        if (fs::exists(p)) return p;
                        if (fs::exists(p + ".exe")) return p + ".exe";
#endif
                        return p;
                    };

                    std::string binBuscador = resolverBin(vBuscador.value());
                    std::string binCache = resolverBin(vCache.value());
                    std::string binMotor = resolverBin(vMotor.value());

                    if (!fs::exists(binBuscador) || !fs::exists(binCache) || !fs::exists(binMotor)) {
                        std::cerr << "Error: Faltan ejecutables del buscador ("
                                  << binBuscador << ", " << binCache << ", " << binMotor << "). Compile con make.\n";
                        break;
                    }

                    std::string cmd = "\"" + fs::path(binBuscador).make_preferred().string() + "\"";
                    std::system(cmd.c_str());
                    break;
                }

                case 10:{
                    fs::path rutaEnv = getEnvFile(fs::current_path(), ".env");
                    auto pathCoord = getEnvVar(rutaEnv, "PATH_ANALISIS_RENDIMIENTO");
                    if (!pathCoord) {
                        std::cerr << "Error: No se encontró PATH_ANALISIS_RENDIMIENTO en .env.\n";
                        break;
                    }
                    std::string binCoord = pathCoord.value();
#ifdef _WIN32
                    if (!fs::exists(binCoord) && fs::exists(binCoord + ".exe")) {
                        binCoord += ".exe";
                    }
#endif
                    if (!fs::exists(binCoord)) {
                        std::cerr << "Error: No se encontró el ejecutable del coordinador en PATH_ANALISIS_RENDIMIENTO (" << binCoord << ").\n";
                        break;
                    }
                    std::string cmd = "\"" + fs::path(binCoord).make_preferred().string() + "\"";
                    std::system(cmd.c_str());
                    break;
                }
                case 11: {
                    fs::path rutaEnv = getEnvFile(fs::current_path(), ".env");
                    if (rutaEnv.empty() || !fs::exists(rutaEnv)) {
                        std::cerr << "Error: No se encontró el archivo .env.\n";
                        break;
                    }

                    auto pathScript = getEnvVar(rutaEnv, "PATH_PYTHON_ESTADISTICAS");
                    if (!pathScript || pathScript->empty()) {
                        std::cerr << "Error: No se encontró PATH_PYTHON_ESTADISTICAS en .env.\n";
                        break;
                    }

                    auto pathLog = getEnvVar(rutaEnv, "PATH_LOG_JUEGO");
                    if (!pathLog) pathLog = getEnvVar(rutaEnv, "LOG_FILE");
                    if (!pathLog || !fs::exists(pathLog.value())) {
                        std::cerr << "Error: No se encontró el archivo de log del juego en .env.\n";
                        break;
                    }

                    fs::path scriptPy(pathScript.value());
                    if (!fs::exists(scriptPy)) {
                        std::cerr << "Error: No se encontró el script Python en (" << scriptPy.string() << ").\n";
                        break;
                    }

                    std::string pyBin = "python3";
#ifdef _WIN32
                    if (fs::exists("venv/Scripts/python.exe")) pyBin = "\"venv/Scripts/python.exe\"";
                    else if (fs::exists(".venv/Scripts/python.exe")) pyBin = "\".venv/Scripts/python.exe\"";
                    else pyBin = "python";
#else
                    if (fs::exists("venv/bin/python3")) pyBin = "./venv/bin/python3";
                    else if (fs::exists(".venv/bin/python3")) pyBin = "./.venv/bin/python3";
#endif

                    std::cout << "\nEjecutando análisis estadístico del juego...\n";
                    std::string cmd = pyBin + " \"" + scriptPy.make_preferred().string() + "\"";
                    int status = std::system(cmd.c_str());
                    if (status != 0) {
                        std::cerr << "Aviso: El script de estadísticas finalizó con código de error (" << status << ").\n";
                    }
                    break;
                }

                case 0:
                    std::cout << "\nSaliendo del menú principal..." << std::endl;
                    break;
                
                default:
                    std::cout << "\nOpción no válida. Intente nuevamente." << std::endl;
                    break;
            }
        } else {
            std::cout << "\nError: No tiene permiso para acceder a esta opción." << std::endl;
        }

        if (opcion != 0) {
            std::cout << "\nPresione Enter para continuar...";
            std::cin.get();
        }

    } while (opcion != 0);
}