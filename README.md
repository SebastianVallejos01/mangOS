# mangOS

Repositorio del proyecto semestral del equipo mangOS de INFO198 - Sistemas operativos. Ingeniería Civil en Informática, Universidad Austral de Chile. Segundo semestre, 2026.

**Docente:** Dr. Luis Veas Castillo.<br>
**Ayudante:** Francisco Labrín.<br>
**Equipo:** Jorge Cárcamo, Sebastián Catalán, Dante Gatica, Sebastián Vallejos y Alonso Véliz.

---

## Propósito del proyecto

El proyecto tiene como propósito principal simular el núcleo de un Sistema Operativo. En esta etapa de desarrollo, el sistema cuenta con un módulo interactivo de "Administrador de Usuarios y Perfiles" y un **Menú Principal** que ejecuta procesos independientes (como cálculos matemáticos y multiplicación de matrices) mediante llamadas al sistema. El acceso al núcleo está protegido por una validación de credenciales a través de la interfaz de línea de comandos, simulando un entorno seguro donde cada usuario tiene permisos basados en su perfil (roles como ADMIN o GENERAL).

## Características Principales

Actualmente, el sistema implementa un menú principal protegido por credenciales, un módulo de gestión de identidades, un juego multijugador cliente-servidor mediante sockets TCP con preparación simultánea y combate por turnos, y un sistema concurrente de procesamiento de archivos de texto.

- **Autenticación por Consola:** Ingreso seguro al sistema requiriendo usuario, contraseña y un archivo de lectura, mediante argumentos de ejecución.
- **Menú Principal y Multiprocesamiento:** Ejecución de funcionalidades avanzadas (como la multiplicación de matrices NxM) delegando el trabajo a procesos externos (programas hijos) invocados mediante el sistema.
- **Gestión de Usuarios:**
  - Creación, listado y eliminación de usuarios con credenciales únicas.
  - Asignación de perfiles (roles) durante la creación.
- **Gestión de Perfiles:**
  - Creación de perfiles (Ej: `ADMIN`, `GENERAL`) con nombres automáticos en mayúsculas.
  - Asignación de permisos numéricos para el acceso a las funciones del menú.
- **Persistencia de Datos:** Toda la información de usuarios, perfiles y matrices se guarda localmente en archivos de texto, por lo que el sistema recuerda los datos entre ejecuciones.
- **Configuración por Entorno:**
  Para garantizar la flexibilidad, escalabilidad y seguridad en la gestión de rutas físicas, las rutas de los archivos de texto se configuran de manera segura usando variables de entorno en un archivo `.env`. Durante el arranque, el sistema busca dinámicamente este archivo escalando por los directorios desde la ruta de ejecución actual.
- **Procesamiento Concurrente (Índice Invertido):** Generación paralela de un índice invertido de frecuencia de palabras sobre archivos de texto mediante un esquema Productor-Consumidor (cola de trabajo, threads trabajadores y sincronización con semáforos POSIX y mutex).
- **Juego Multijugador en Red (Sockets):** Sistema de juego multijugador cliente-servidor basado en sockets TCP (*Asedio al Coloso*), con estado compartido sincronizado en tiempo real y registro de eventos en archivo LOG. *(Nota: Por el uso de sockets POSIX estándar de Linux, los ejecutables de cliente y servidor del juego requieren ejecutarse en un entorno Linux / WSL)*.
- **Buscador con Caché e IPC (`Buscador SistOpe`):** Sistema de consulta sobre el índice invertido desacoplado en tres procesos independientes (`buscador`, `cache`, `motor_busqueda`) comunicados mediante tuberías anónimas (`pipes`), con caché temporal LRU configurable, respuestas en formato JSON, bitácora JSONL y análisis gráfico comparativo en Python.
- **Análisis de Rendimiento del Índice Invertido:** Módulo de benchmarking automatizado (`coordinador`) que evalúa la escalabilidad del indexador concurrente variando la cantidad de hilos (`1, 2, 4, 8, 16`), mide tiempos reales mediante relojes monotónicos e invoca automáticamente scripts en Python para generar indicadores y gráficos de desempeño.
- **Estadísticas del Juego Multijugador:** Módulo de análisis post-partida (`estadisticas_juego.py`) invocado desde el menú principal, que procesa la bitácora `LOG.TXT` para calcular métricas generales y generar 5 reportes visuales en formato `.png` sobre desempeño, victorias, evolución de vida, acciones y tiempos de respuesta.


##### Procesamiento Paralelo del Índice Invertido

La arquitectura de indexación sigue un flujo desacoplado para optimizar el uso de CPU:

1. **Cola:** El hilo principal escanea la carpeta de libros, asigna un ID numérico a cada archivo `.txt` y los deposita en una cola compartida (`colaTrabajo`).
2. **Threads:** Se despliegan concurrentemente `N_THREADS` trabajadores encargados de consumir libros de la cola.
3. **Semáforos y Mutex:** Un semáforo POSIX contador (`sem_t`) coordina la disponibilidad de elementos en la cola, mientras que exclusiones mutuas (`std::mutex`) protegen la extracción segura y la escritura acumulada en memoria.
4. **Resultados e Índice Invertido:** Cada hilo genera un mapa local de frecuencias y lo fusiona en `indiceGlobal`. Tras finalizar todos los threads (`join`), el resultado se serializa en el archivo configurado con el formato `palabra;(idLibro,frecuencia)`.

##### Arquitectura del Juego Multijugador

El flujo arquitectónico del juego cumple con el esquema:

$$
\text{clientes} \longrightarrow \text{sockets TCP} \longrightarrow \text{servidor} \longrightarrow \text{estado compartido del juego}
$$

1. **Clientes:** Cada jugador ejecuta un proceso cliente (`cliente_juego`). Este proceso solicita la dirección IP del servidor e inicializa un socket TCP (`AF_INET`, `SOCK_STREAM`), además de desplegar un thread en segundo plano dedicado a escuchar y renderizar los mensajes emitidos por el servidor en tiempo real.
2. **Sockets:** La comunicación bidireccional entre cada cliente y el servidor se canaliza a través de descriptores de sockets individuales (`send`/`recv` sobre TCP en el puerto 8080).
3. **Servidor:** El servidor (`servidor_juego`) administra las conexiones entrantes en un socket maestro pasivo (`listen`/`accept`), manteniendo un pool de sockets de clientes conectados (`std::vector<int> sockets_clientes`).
4. **Estado Compartido del Juego:** El servidor instancia un objeto central `GameState` (`SRC/juego/Classes/GameState.hpp`), el cual centraliza el tablero y la lógica del juego:
   - Controla las entidades de los jugadores (`Player`), sus atributos (HP, Atk, Def, Mag, Cooldowns) y sus clases seleccionadas (`ClassManager`).
   - Gobierna las fases de la partida (lobby de conexión, selección de equipo, selección de clase y ciclo de combate por turnos).
   - Valida la legalidad de los movimientos, evalúa fórmulas de daño/curación con tiradas de dados de efectividad y verifica las condiciones de término de la partida.
   - Registra de forma persistente cada evento relevante (conexiones, acciones, resultados, desconexiones) en el archivo de auditoría indicado por `LOG_FILE`.

> [!IMPORTANT]
> **Compatibilidad del Juego (Linux vs Windows):**
> El módulo del juego (*servidor_juego* y *cliente_juego*) hace uso directo de las cabeceras de sockets estándar de POSIX (`<sys/socket.h>`, `<netinet/in.h>`, `<arpa/inet.h>`, `<unistd.h>`). Por esta razón, **el juego solo se puede compilar y ejecutar en sistemas operativos Linux o entornos WSL (Windows Subsystem for Linux)**. Si el sistema general `mangOS` se ejecuta en Windows nativo, las funciones base funcionarán correctamente, pero la invocación a los binarios del juego requerirá el ambiente Linux.

##### Funcionamiento del Juego

Una persona hará de servidor, luego las demás personas se conectaran a dicho servidor a través de la ip del servidor.
El servidor abre sockets a los que los jugadores se conectarán para jugar y todos pueden actuar al mismo tiempo, al menos durante las fases de preparación. Una vez iniciada la partida todo será regido por turnos en los cuales solo un jugador puede actuar a la vez y cada jugador deberá esperar por su turno de actuar.

En caso de desconexión durante las primeras fases de preparación, el servidor regresará al estado de espera de jugadores, y una vez se vuelva a llenar proseguirán con las preparaciones. Si se desconectan durante la fase de batalla, el jugador simplemente perderá toda su vida y se avisará al resto de jugadores.

El juego inicia cuando todas las preparaciones están listas y finalizará cuando todos los miembros de algún equipo hayan sido derrotados.

Las asignaciones de valores a los jugadores y sus acciones en batalla se almacenan en el archivo LOG.TXT.

##### Arquitectura Multiproceso del Buscador con Caché
El buscador implementa cooperación entre procesos mediante pasaje de mensajes a través de tuberías anónimas bidireccionales (`stdin`/`stdout`), organizando el flujo en tres binarios independientes:
1. **Interfaz CLI (`SRC/buscador/buscador.cpp`):** Muestra su identificador de proceso (`PID`), gestiona múltiples consultas interactivas hasta ingresar `salir`, mide el tiempo total de respuesta (`tiempo_total_ms`), imprime el JSON formateado en consola, registra cada consulta en `log_buscador.jsonl` y al cerrar ejecuta `analisis_buscador.py` para generar `rendimiento_buscador.png`.
2. **Caché Temporal LRU (`SRC/buscador/cache.cpp`):** Proceso intermedio con capacidad limitada por `CACHE_SIZE` y política de reemplazo *Least Recently Used* (LRU). Ante un `CACHE HIT`, devuelve inmediatamente el resultado almacenado (`tiempo_motor_ms = 0`); ante un `CACHE MISS`, consulta al motor, almacena la respuesta en caché y la reenvía al buscador.
3. **Motor de Búsqueda (`SRC/buscador/motor.cpp`):** Carga en memoria `indice_invertido.idx` e `id_libros.txt`, tokeniza y normaliza los términos de la consulta, suma las frecuencias por libro para calcular el *score*, ordena descendentemente y retorna los `TOPK` mejores resultados.
4. **Protocolo y Canal IPC (`SRC/buscador/ipc_common.hpp`):** Abstrae la creación de procesos hijos y tuberías anónimas (`pipe`/`fork`/`dup2` en POSIX y `CreatePipe`/`CreateProcessA` en Windows), sincronizando el arranque mediante la señal `READY` y la liberación controlada de recursos con `__EXIT__`.

##### Evaluación Automatizada de Rendimiento (Concurrencia)

El módulo de benchmarking desacopla la ejecución y medición en C++ del procesamiento estadístico en Python:

1. **Orquestación (`SRC/rendimiento/coordinador.cpp`):** Respalda el valor original de `N_THREADS` en `.env` e itera secuencialmente sobre `{1, 2, 4, 8, 16}`, actualizando dinámicamente la variable de entorno antes de cada ejecución síncrona de `crearIndiceInvertido()`.
2. **Medición y Auditoría:** Utiliza `std::chrono::steady_clock` para registrar la duración exacta de cada corrida y vuelca las métricas en `log_rendimiento.txt` con el formato `ID;Inicio;Termino;Threads;Libros;Tiempo_s`.
3. **Visualización (`SRC/python/analisis_rendimiento.py`):** Al finalizar las pruebas y restaurar `.env`, el coordinador ejecuta automáticamente el script en Python (priorizando `./venv/bin/python3` si existe), calculando productividad ($\text{Libros/s}$) y aceleración ($\text{Speedup} = T_1 / T_p$) para exportar los gráficos `.png` sin interfaz gráfica (`Agg`).

##### Análisis Estadístico del Juego Multijugador
El análisis estadístico desacopla el registro de eventos del servidor C++ (`LOG.TXT`) de su procesamiento analítico en Python mediante `pandas` y `matplotlib` (modo no interactivo `Agg`):
1. **Segmentación de Partidas y Bitácora (`LOG.TXT`):** El analizador recorre las entradas delimitadas por punto y coma (`YYYY-MM-DD HH:MM:SS; Entidad; Equipo/Evento; Detalle`), agrupando dinámicamente cada sesión entre los marcadores `Inicio de partida` y el cierre (`Partida Finaizada` / `Ganan los...`), sin alterar el formato original del servidor.
2. **Orquestación Modular (`SRC/python/estadisticas_juego.py`):** Valida la existencia del log, despliega un resumen general por consola (partidas detectadas, jugadores únicos, equipos y eventos procesados) y ejecuta de forma aislada los 5 submódulos alojados en `SRC/python/estadisticas_juego/`:
   * `graf1_dano_jugadores.py` (`01_dano_jugadores.png`): Gráfico de barras agrupadas con el daño acumulado por jugador y partida (3 Aventureros vs. 1 Coloso).
   * `graf2_victorias.py` (`02_partidas_ganadas.png`): Gráfico circular con la distribución porcentual de victorias por equipo (`AVENTURERO` vs. `COLOSO`).
   * `graf3_vida_tracking.py` (`03_vida_tracking.png`): Gráfico de líneas de doble eje Y con la evolución del HP tras cada evento de daño o curación, reconstruyendo la vida base según la clase elegida (`Guerrero`, `Paladin`, `Mago`, `Asesino` y variantes de `Coloso`).
   * `graf4_acciones.py` (`04_resultados_acciones.png`): Gráfico de barras con la frecuencia global de acciones (`Ataque`, `Curacion`, `Seleccion de clase` y `Desconexion`).
   * `graf5_tiempo_respuesta.py` (`05_tiempo_respuesta.png`): Diagrama de caja (*boxplot* con media y mediana) de los tiempos de respuesta en segundos entre turnos consecutivos por jugador.

## Declaración de uso de IA generativa

Se empleó IA generativa, Google Gemini Flash 3.8, Pro 3.1, Argon 4, Hydrogen y ChatGPT-6 Luna, para asesoría en torno a correctitud algorítmica y sintáctica del código fuente y de la corrección conceptual, de formato y estructura del presente documento y del Manual de Usuario. Los autores asumen la responsabilidad por el contenido y la precisión del trabajo presentado.

---

## Cómo compilar y ejecutar

El proyecto está escrito en C++ estándar y puede compilarse usando herramientas como `g++` (GCC) o cualquier compilador de C++ moderno con soporte para C++17 e hilos (`-pthread`).

### 1. Requisitos previos

- Compilador de C++ (`g++` versión 9+ o `clang++` con soporte C++17).
- Utilidad `make` (o `mingw32-make` en Windows).
- Para el juego multiplayer: Sistema operativo **Linux** o **WSL**.

* **Entorno Python (Análisis y Visualización):** Python 3.10 o superior con las dependencias listadas en `requirements.txt` (`matplotlib`, `pandas`, `numpy`), instalables mediante `pip install -r requirements.txt` (se recomienda usar un entorno virtual `venv` en la raíz del proyecto).

### 2. Configuración inicial

El sistema utiliza un archivo `.env` en la raíz del proyecto para centralizar rutas de datos, parámetros de concurrencia, configuración de caché y scripts de análisis. Cree o edite el archivo `.env` con la siguiente estructura:

```env
USER_FILE=./BD/UM/USUARIOS.TXT
PERFIL_FILE=./BD/UM/PERFILES.TXT
LOG_FILE=./BD/GAME/LOGS/LOG.TXT
MATRIZ_A=./BD/Matrices/M1.TXT
MATRIZ_B=./BD/Matrices/N1.TXT
SEPARADOR_MATRICES=#
LIBROS=./BD/Libros
ID_LIBROS=./BD/Index/id_libros.txt
INDEX_LIBROS=./BD/Index/indice_invertido.idx
N_THREADS=4

# --- Buscador con Caché e IPC ---
CACHE_SIZE=100
TOPK=10
PATH_BUSCADOR=./buscador
PATH_CACHE=./cache
PATH_MOTOR_BUSQUEDA=./motor_busqueda
PATH_LOG_BUSCADOR=./BD/LOGS/log_buscador.jsonl
PATH_ANALISIS_BUSCADOR=./SRC/python/analisis_buscador.py
PATH_GRAFICOS_BUSCADOR=./resultados/analisis_buscador

# --- Análisis de Rendimiento del Índice ---
PATH_ANALISIS_RENDIMIENTO=./coordinador
PATH_LOG_RENDIMIENTO=./BD/LOGS/log_rendimiento.txt
PATH_PYTHON_RENDIMIENTO=./SRC/python/analisis_rendimiento.py
PATH_GRAFICOS_RENDIMIENTO=./resultados/rendimiento_indice

# --- Estadísticas del Juego Multiplayer ---
PATH_PYTHON_ESTADISTICAS=./SRC/python/estadisticas_juego.py
PATH_GRAFICOS_JUEGO=./resultados/estadisticas_juego
```
Se presenta tabla que describe a detalle las variables de entorno:

| Variable | Valor por defecto | Descripción | Formato / Restricciones |
| :--- | :--- | :--- | :--- |
| `USER_FILE` | `./BD/UM/USUARIOS.TXT` | Base de datos de usuarios registrados | `id;username;password;perfil` |
| `PERFIL_FILE` | `./BD/UM/PERFILES.TXT` | Definición de perfiles y permisos de menú | `perfil;op1,op2,...` |
| `LOG_FILE` | `./BD/GAME/LOGS/LOG.TXT` | Bitácora de eventos del juego multijugador | Texto delimitado por `;` |
| `MATRIZ_A` | `./BD/Matrices/M1.TXT` | Archivo de entrada de la primera matriz | Valores numéricos separados |
| `MATRIZ_B` | `./BD/Matrices/N1.TXT` | Archivo de entrada de la segunda matriz | Valores numéricos separados |
| `SEPARADOR_MATRICES` | `#` | Delimitador de columnas en archivos de matrices | Carácter único |
| `LIBROS` | `./BD/Libros` | Directorio con el corpus de libros a indexar | Directorio con archivos `.txt` |
| `ID_LIBROS` | `./BD/Index/id_libros.txt` | Mapeo entre identificador numérico y obra | `id;nombre_archivo` |
| `INDEX_LIBROS` | `./BD/Index/indice_invertido.idx` | Archivo generado del índice invertido | `palabra;(id,frecuencia);...` |
| `N_THREADS` | `4` | Cantidad de hilos trabajadores del indexador | Número entero mayor a `0` |
| `CACHE_SIZE` | `100` | Capacidad máxima de consultas en caché | Número entero mayor a `0` |
| `TOPK` | `10` | Cantidad de resultados principales retornados | Número entero mayor a `0` |
| `PATH_BUSCADOR` | `./buscador` | Ejecutable de interfaz CLI del buscador | Binario C++ compilado |
| `PATH_CACHE` | `./cache` | Ejecutable administrador de caché temporal | Binario C++ compilado |
| `PATH_MOTOR_BUSQUEDA` | `./motor_busqueda` | Ejecutable del motor de consulta al índice | Binario C++ compilado |
| `PATH_LOG_BUSCADOR` | `./BD/LOGS/log_buscador.jsonl` | Registro de consultas, hits/misses y tiempos IPC | Formato JSON Lines (`.jsonl`) |
| `PATH_ANALISIS_BUSCADOR` | `./SRC/python/analisis_buscador.py` | Script Python de métricas y gráficos del buscador | Ruta válida a archivo `.py` |
| `PATH_GRAFICOS_BUSCADOR` | `./resultados/analisis_buscador` | Directorio de salida para gráficos del buscador | Ruta de carpeta de resultados |
| `PATH_ANALISIS_RENDIMIENTO` | `./coordinador` | Ejecutable coordinador de pruebas de rendimiento | Binario C++ compilado |
| `PATH_LOG_RENDIMIENTO` | `./BD/LOGS/log_rendimiento.txt` | Registro de tiempos por cantidad de threads | `ID;Inicio;Termino;Threads;Libros;Tiempo_s` |
| `PATH_PYTHON_RENDIMIENTO` | `./SRC/python/analisis_rendimiento.py` | Script Python de indicadores y gráficos de hilos | Ruta válida a archivo `.py` |
| `PATH_GRAFICOS_RENDIMIENTO` | `./resultados/rendimiento_indice` | Directorio de salida para gráficos de rendimiento | Ruta de carpeta de resultados |
| `PATH_PYTHON_ESTADISTICAS` | `./SRC/python/estadisticas_juego.py` | Script Python orquestador de estadísticas del juego | Ruta válida a archivo `.py` |
| `PATH_GRAFICOS_JUEGO` | `./resultados/estadisticas_juego` | Directorio de salida para los gráficos del juego | Ruta de carpeta de resultados |
### 3. Compilación

La forma recomendada y automatizada de compilar el proyecto es utilizando la herramienta `make`. Desde la raíz del proyecto, simplemente ejecute:

```bash
make
```

- **En Linux / WSL:** El comando compila automáticamente todos los componentes: el núcleo `mangOS`, el multiplicador de matrices `multi`, el servidor de juego `servidor_juego` y el cliente de juego `cliente_juego`.
- **En Windows:** `mingw32-make` compilará el núcleo `mangOS.exe` y el binario `multi.exe` (excluyendo cliente y servidor por requerir sockets POSIX).

Para limpiar binarios compilados y archivos objeto:

```bash
make clean
```

### 4. Ejecución

Una vez compilado y con el archivo `.env` configurado, el sistema se ejecuta identificándose mediante argumentos de consola:

```bash
./mangOS -u <usuario> -p <contraseña> -f <ruta_archivo>
```

Ejemplo:

```bash
./mangOS -u Seba -p Seba2006 -f BD/Libros/alicia.txt
```

#### Ejecución del Juego (Linux / WSL)

El juego se puede lanzar de dos formas:

1. **Desde el Menú Principal:** Ingrese a la opción `3. Juego` dentro de `mangOS` (seleccione crear servidor o unirse a servidor).
2. **De forma independiente desde terminales separadas:**
   - Terminal 1 (Servidor): `./servidor_juego`
   - Terminales 2 a 5 (Clientes): `./cliente_juego` (e ingresar la IP del servidor).

### 5. Operación

Las instrucciones básicas de operación se encuentran en `Manual_Usuario.md` junto a especificaciones generales del funcionamiento del menú principal y la gestión de procesos.

---

## Estructura del proyecto
```
mangOS
├── .env                                  # Variables de entorno, rutas y parámetros del sistema
├── Makefile                              # Automatización de compilación de todos los ejecutables
├── requirements.txt                      # Dependencias Python (matplotlib, pandas, numpy)
├── README.md                             # Documentación técnica y arquitectura del proyecto
├── Manual_Usuario.md                     # Guía operativa y de uso del sistema
│
├── BD                                    # Almacenamiento de datos, índices y bitácoras
│   ├── GAME
│   │   └── LOGS
│   │       └── LOG.TXT                   # Bitácora de eventos de partidas multijugador
│   ├── Index
│   │   ├── id_libros.txt                 # Mapeo numérico entre ID y nombre de libro
│   │   └── indice_invertido.idx          # Índice invertido serializado
│   ├── LOGS
│   │   ├── log_buscador.jsonl            # Registro JSONL de consultas, hits/misses y tiempos IPC
│   │   └── log_rendimiento.txt           # Registro de tiempos de indexación por cantidad de threads
│   ├── Libros                            # Corpus de libros en formato .txt
│   ├── Matrices                          # Archivos de matrices de prueba (M1.TXT, N1.TXT)
│   └── UM
│       ├── PERFILES.TXT                  # Definición de roles y permisos numéricos de menú
│       └── USUARIOS.TXT                  # Credenciales y perfiles de usuarios registrados
│
├── resultados                            # Reportes gráficos (.png) generados desde Python
│   ├── analisis_buscador
│   │   └── rendimiento_buscador.png      # Comparativa de tiempos Motor vs. Caché por consulta
│   ├── estadisticas_juego
│   │   ├── 01_dano_jugadores.png         # Daño acumulado por participante y partida
│   │   ├── 02_partidas_ganadas.png       # Porcentaje de victorias por equipo
│   │   ├── 03_vida_tracking.png          # Evolución del HP durante una partida
│   │   ├── 04_resultados_acciones.png    # Frecuencia global de acciones ejecutadas
│   │   └── 05_tiempo_respuesta.png       # Distribución de tiempos de respuesta por jugador
│   └── rendimiento_indice
│       ├── 01_tiempo_vs_threads.png      # Tiempo total de indexación vs. cantidad de hilos
│       ├── 02_productividad.png          # Tasa de procesamiento (libros/segundo)
│       └── 03_speedup.png                # Aceleración obtenida vs. aceleración ideal
│
└── SRC                                   # Código fuente C++ y scripts de análisis Python
    ├── buscador                          # Módulo Buscador SistOpe (3 procesos + IPC)
    │   ├── buscador.cpp                  # Proceso 1: Interfaz CLI, PID, log JSONL y llamada a Python
    │   ├── cache.cpp                     # Proceso 2: Caché temporal con política de reemplazo LRU
    │   ├── ipc_common.hpp                # Gestión multiplataforma de pipes anónimos y utilidades JSON
    │   └── motor.cpp                     # Proceso 3: Consulta al índice, cálculo de score y TOPK
    ├── index                             # Módulo concurrente de creación de índice invertido
    │   ├── index.cpp                     # Implementación Productor-Consumidor (threads, mutex, sem_t)
    │   └── index.hpp                     # Cabecera, estructuras y primitivas de sincronización
    ├───juego                             # Módulo del juego multijugador Asedio al Coloso
    │   │   menuJuego.cpp                 # Submenú del juego dentro de mangOS
    │   │   menuJuego.hpp
    │   ├───Classes                       # Clases de estado del juego y jugadores
    │   │       ClassManager.cpp
    │   │       ClassManager.hpp
    │   │       GameState.cpp
    │   │       GameState.hpp
    │   │       player.cpp
    │   │       player.hpp
    │   ├───Cliente       # Código del cliente socket
    │   │       cliente.cpp
    │   ├───Metodo
    │   │       time.hpp  # Utilidad de formateo de fecha y hora para logs
    │   └───Server        # Código del servidor socket y orquestador
    │           server.cpp
    │           server.hpp
    │           serverStart.cpp
    ├── login                             # Autenticación y validación de argumentos de arranque
    │   ├── login.cpp
    │   └── login.hpp
    ├── mainMenu                          # Menú principal interactivo y control de permisos
    │   ├── mainMenu.cpp
    │   └── mainMenu.hpp
    ├── mates                             # Operaciones matemáticas y multiplicación de matrices
    │   ├── mates.cpp
    │   ├── mates.hpp
    │   └── matrices.cpp                  # Ejecutable independiente para matrices NxM
    ├── python                            # Scripts de procesamiento estadístico y visualización
    │   ├── analisis_buscador.py          # Genera gráfico comparativo Motor vs. Caché
    │   ├── analisis_rendimiento.py       # Calcula indicadores y gráficos de escalabilidad
    │   ├── estadisticas_juego.py         # Orquestador de estadísticas del juego multijugador
    │   └── estadisticas_juego            # Submódulos independientes por gráfico del juego
    │       ├── graf1_dano_jugadores.py
    │       ├── graf2_victorias.py
    │       ├── graf3_vida_tracking.py
    │       ├── graf4_acciones.py
    │       └── graf5_tiempo_respuesta.py
    ├── rendimiento                       # Módulo de benchmarking del índice invertido
    │   └── coordinador.cpp               # Automatiza ejecuciones con {1, 2, 4, 8, 16} threads
    ├── SistOpe                           # Punto de entrada principal del núcleo mangOS
    │   └── SistOpe.cpp
    ├── texto                             # Procesamiento de cadenas, palíndromos y conteo
    │   ├── texto.cpp
    │   └── texto.hpp
    └── userManager                       # Gestión de usuarios, perfiles y lectura dinámica de .env
        ├── userManager.cpp
        └── userManager.hpp
```