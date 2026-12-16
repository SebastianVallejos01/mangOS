**1\. Funcionamiento General de los Métodos**
----------------------------------------------

* **Navegación Continua (Ciclos de control):** La interfaz de usuario opera internamente mediante ciclos do-while. Esto garantiza que los menús se mantengan activos y a la espera de una instrucción válida (como la opción 0 para salir), asegurando un flujo de trabajo ininterrumpido.
* **Sincronización Híbrida:** Cada método de modificación actúa primero sobre la memoria temporal RAM (modificando las estructuras UserList y ProfileList). Tras la confirmación del operador, el sistema invoca una reescritura directa en el disco utilizando std::ofstream con el modo std::ios::trunc para sobreescribir los archivos con la versión actualizada.
* **Eficiencia de Procesos:** Los archivos físicos se leen y cargan en memoria exclusivamente durante el arranque del programa en el archivo principal. Posteriormente, todas las funciones de listado y modificación interactúan directamente con los vectores en memoria, optimizando drásticamente los tiempos de respuesta.
* **Procesamiento Concurrente y Paralelismo:** El método `crearIndiceInvertido` opera como orquestador del patrón Productor-Consumidor. Inicializa un semáforo contador POSIX (`sem_t`) con la carga total de libros y despliega `N_THREADS` trabajadores en paralelo. La extracción de tareas (`colaTrabajo`) y la consolidación de resultados en memoria RAM se sincronizan mediante bloqueos `std::mutex`, eliminando condiciones de carrera antes de la persistencia final.
* **Comunicación entre Procesos por Sockets:** El juego multiplayer desacopla la lógica en dos binarios independientes. El servidor centraliza el estado compartido y la autorización de turnos, mientras que los clientes actúan como interfaces de entrada/salida que reciben y envían mensajes de red en tiempo real.
* **Arquitectura Multiproceso con Caché e IPC:** Al ejecutar `Buscador SistOpe`, el proceso principal `buscador` levanta en cascada los procesos hijos `cache` y `motor_busqueda`, enlazándolos mediante tuberías anónimas (`pipes`). Tras confirmar disponibilidad con el mensaje `READY`, las consultas viajan hacia la caché (política LRU) y solo llegan al motor ante un `CACHE MISS`, cerrando ordenadamente todos los canales y procesos mediante la señal `__EXIT__` al finalizar.
* **Orquestación de Pruebas de Rendimiento:** El binario independiente `coordinador` automatiza la ejecución controlada de `crearIndiceInvertido` para distintos niveles de paralelismo (`1, 2, 4, 8 y 16` hilos). Modifica temporalmente `N_THREADS` en `.env`, mide cada corrida con un reloj monotónico (`std::chrono::steady_clock`), restaura la configuración original y dispara el análisis gráfico en Python mediante llamada al sistema.
* **Análisis Estadístico de Partidas:** Al seleccionar la opción 11, el menú principal valida las variables de entorno y ejecuta automáticamente `estadisticas_juego.py` (priorizando el entorno virtual `venv` si existe). El script orquesta 5 submódulos independientes en Python que procesan `LOG.TXT` con `pandas` y exportan los gráficos con `matplotlib` sin requerir intervención manual.

**2\. Manejo y Arquitectura de Datos**
--------------------------------------

* **Búsqueda Dinámica de Entorno:** La función getEnvFile localiza el archivo de configuración .env implementando un ciclo while (true). Si el archivo no está en la ruta de ejecución inicial, el algoritmo sube iterativamente un nivel en el árbol de directorios hasta encontrarlo o alcanzar la ruta raíz.
* **Auto-incremento de Identificadores:** Al crear un nuevo usuario, el sistema evita colisiones iterando sobre la lista completa de usuarios mediante un ciclo for. Identifica el valor maxId actual y asigna de forma automática el siguiente número disponible al nuevo registro.
* **Self-Healing (Auto-recuperación):** El método autoCrearPerfilesBase revisa las estructuras de datos y cuenta con banderas de estado (adminExiste, generalExiste) para restaurar los perfiles base si estos fueron alterados.
* **Mapeo Relacional e Índice Invertido:** Antes de iniciar los hilos, el sistema numera secuencialmente cada libro hallado y persiste esta relación en `id_libros.txt`. Los conteos léxicos se consolidan en memoria dentro de una estructura `std::map<std::string, std::map<int, int>>` (Palabra -> ID Libro -> Ocurrencias), garantizando orden alfabético al serializar en `indice_invertido.idx`.
* **Intercambio JSON, Bitácora JSONL y Comparativa de Caché:** Las respuestas entre procesos se estructuran en formato JSON (`query`, `origen_respuesta`, tiempos en milisegundos, `topk` y arreglo de libros con su `score`). Cada consulta se anexa a `BD/LOGS/log_buscador.jsonl` y, al salir, `analisis_buscador.py` genera el gráfico de barras comparativo `resultados/analisis_buscador/rendimiento_buscador.png`.
* **Bitácora de Métricas y Salidas Gráficas:** Cada batería de pruebas genera `log_rendimiento.txt` con registros delimitados por punto y coma (`ID;Inicio;Termino;Threads;Libros;Tiempo_s`). A partir de este archivo, el script en Python calcula productividad y *speedup* para exportar tres reportes visuales en formato PNG (`01_tiempo_vs_threads.png`, `02_productividad.png` y `03_speedup.png`).
* **Extracción de Eventos y Salidas Gráficas del Juego:** A partir de las líneas estructuradas de `LOG.TXT` (`Timestamp; Jugador; Equipo; Detalle`), el sistema delimita cada partida completa, reconstruye el historial de HP según la clase seleccionada y calcula diferencias de tiempo entre turnos. Como salida, guarda 5 imágenes en `resultados/estadisticas_juego/` (`01_dano_jugadores.png`, `02_partidas_ganadas.png`, `03_vida_tracking.png`, `04_resultados_acciones.png` y `05_tiempo_respuesta.png`).

**3\. Gestión de Casos de Error y Seguridad**
----------------------------------------------

* **Filtro de Entradas por Omisión:** El sistema maneja las entradas inesperadas en los menús de forma pasiva y resiliente. Si el usuario ingresa un dato no reconocido, el menú simplemente no reacciona a la entrada inválida y vuelve a iterar el ciclo do-while, repitiendo la consulta sin colapsar ni requerir bloques complejos de manejo de excepciones.
* **Protección Estricta de Roles Base:** El método borraPerfil implementa un bloqueo de seguridad directo mediante una validación condicional (if (nombre == "ADMIN" || nombre == "GENERAL")). Esto deniega instantáneamente cualquier intento de eliminar las cuentas con mayores privilegios en el sistema.
* **Limpieza de Cadenas (Sanitización):** Para prevenir corrupción por manipulación manual de los archivos .txt, el sistema utiliza la función limpiarString, la cual remueve activamente marcas de orden de bytes (BOM) de archivos UTF-8 y recorta espacios en blanco residuales al inicio y final de las cadenas.
* **Validación de Entorno Multihilo:** Previo al procesamiento, la función `cargarConfiguracionIndex` comprueba que la ruta de libros exista físicamente y corresponda a un directorio válido, que contenga archivos `.txt` y que `N_THREADS` sea un valor numérico entero mayor a cero. Si alguna condición falla, el sistema notifica el error por consola y retorna de forma segura al menú principal sin interrumpir la ejecución.
* **Tolerancia a Desconexiones en Red y Auditoría:** La caída o salida inesperada de un cliente es detectada por el servidor, el cual libera los recursos asociados y continúa la partida con el resto de los participantes sin colapsar. Cada evento (conexión, turno, desconexión y término) queda registrado con marca de tiempo en el archivo definido por la variable de entorno de log.
* **Validación Previa y Cierre Controlado del Buscador:** Antes de lanzar `buscador`, el menú principal verifica en `.env` que `CACHE_SIZE` y `TOPK` sean enteros positivos, que `indice_invertido.idx` e `id_libros.txt` existan y no estén vacíos, y que los tres ejecutables estén compilados. Durante la sesión, ignora consultas vacías y garantiza el cierre limpio de tuberías y procesos hijos ante errores de comunicación o al escribir `salir`.
* **Validación del Entorno de Benchmarking:** Antes de iniciar las mediciones, el menú principal verifica la existencia del ejecutable `coordinador`, y este comprueba la presencia de `.env`, las variables requeridas y el script `analisis_rendimiento.py`. Asimismo, asegura la restauración del valor original de `N_THREADS` tras finalizar las pruebas y previene divisiones por cero en corpus pequeños.
* **Validación y Tolerancia a Fallos en Estadísticas:** Antes de ejecutar el análisis, C++ verifica la existencia de `.env`, `LOG_FILE` y el script principal. Durante el procesamiento, Python comprueba que existan partidas iniciadas, filtra intervalos anómalos de tiempo entre turnos (`0 < Δt ≤ 300 s`) y ejecuta cada módulo gráfico dentro de un bloque aislado para que la falta de datos en un indicador no interrumpa la generación de los demás.


**4\. Instrucciones Rápidas de Uso**
-------------------------------------

**Arranque y Autenticación del Sistema**
Para ejecutar el programa, debe identificarse obligatoriamente a través de la terminal, usando los flags de argumento requeridos.
Ejecuta el programa con:
`./mangOS -u <usuario> -p <contraseña> -f <ruta_archivo>`

* Ejemplo: `./mangOS -u admin -p 1234 -f Makefile`
  El sistema verificará las credenciales y el archivo; luego cargará silenciosamente la configuración, verificará la base de datos y desplegará el **Menú Principal**.

**Navegación Básica**

* Para moverse por los menús, escriba el **número** de la opción deseada y presione Enter.
* Utilice siempre el número 0 para retroceder al menú anterior o para salir/apagar el sistema.
  * Lo anterior vale para todas las funcionalidades a excepción de las opciones 2 (multiplicación de matrices), que retrocede automáticamente, y 5 (cálculo de función polinómica) ya que acepta la preimagen 0. De este último apartado se puede salir con una entrada no numérica. Por ejemplo, una letra "a".
  * Para salir de cada submenú del menú principal, necesitará un "enter" adicional después del 0.
* El sistema está protegido contra errores de tipeo: si ingresa un símbolo incorrecto por accidente, la consola ignorará la entrada y volverá a iterar. Esto solo aplica para los menús. En caso de ingresar una ruta de archivo inválida, el sistema informará que no fue encontrada y podrá volver a intentar.

**Menú Principal y Nuevas Funciones**

El núcleo del SO se controla a través de un Menú Principal con las siguientes opciones:

**1. Administración de usuarios y perfiles**

_Nota de seguridad:_ Solo los perfiles con la opción 1 dentro de sus permisos tienen acceso a la administración de usuarios y perfiles. A los demás perfiles se les denegará el acceso.

**Módulo de Usuarios**

* **Crear:** El sistema le asignará un ID (número de identificación) de forma automática. Solo debe ingresar el nombre, credenciales y asegurarse de asignarle un perfil que **ya exista** en el sistema (por ejemplo, GENERAL). Finalmente, presione 1 para confirmar y guardar.
* **Eliminar:** Necesitará el ID numérico exacto del usuario. Se recomienda usar primero la opción "Listar Usuarios" para anotar el ID correcto antes de proceder a la eliminación.

**Módulo de Perfiles**

* **Crear:** Ingrese el nombre del nuevo rol; el sistema lo convertirá a mayúsculas automáticamente. Para los permisos, escriba los números correspondientes a los accesos deseados, presionando Enter tras cada uno. Cuando termine de asignar permisos, escriba 0 y presione Enter para finalizar la configuración.
* **Eliminar:** Escriba el nombre exacto del perfil que desea borrar. _Nota de seguridad:_ Los perfiles fundacionales ADMIN y GENERAL están blindados por el núcleo del sistema y no pueden ser eliminados bajo ninguna circunstancia.

**2. Multiplicación de matrices NxM**

Al ingresar a esta opción, se presenta un submenú con las siguientes alternativas:
* **1. Trabajar con los valores del .env:** Carga automáticamente las rutas de las matrices (`MATRIZ_A` y `MATRIZ_B`) y el separador definidos en el archivo `.env`.
* **2. Ingresar las rutas manualmente:** Permite ingresar por consola la ruta de la Matriz A (ej. `BD/Matrices/M1.TXT`), la ruta de la Matriz B (ej. `BD/Matrices/N1.TXT`) y el carácter delimitador (ej. `#`).
* **0. Volver:** Regresa al menú principal.

El programa procesará esta operación invocando dinámicamente un ejecutable externo (`multi`), logrando así la multiplicación de matrices en un subproceso aislado.

**3. Juego**


EL juego inicia una vez se llenan los 4 jugadores, la primera fase consiste en seleccionar tu equipo y tu clase. el juego es asimetrico por lo que es de 3 vs 1.
Una vez seleccionado todo se procede al combate por turnos, cada jugador tiene un turno en el que tratará de derrotar a los miembros del equipo oponente.
una vez se llegue a 0 la vida de todos los miembros de un equipo, el equipo que todavia tenga miembros vivos gana.

Cada clase posee diferentes caracteristicas:

    #Clase/Coloso: HP   ATK ATK.SP DEF DEF.SP
	#"movimiento", Poder, Tipo, Cooldown

___AVENTUREROS___ 
Guerrero:	250	30	20	25	25
		"Espadazo", 40, FISICO, Cooldown:0
		"Corte Flamigero", 60, MAGICO, Cooldown:1
		"Estocada al Ojo",100,FISICO,Cooldown:3
	
Paladin:	300	30	10	50	30
	"Placaje", 25,FISICO,Cooldown:0
	"Arremetida Propulsada", 50,FISICO,Cooldown:1
	"Luz Santa", 60,MAGICO,2
	"Descenso Final",80,FISICO,Cooldown:3
	
Mago:		220	15	45	20	50
	"Bola de Fuego", 35, MAGICO, Cooldown:0
	"Cuchillo Conjurado", 40,FISICO,Cooldown:1
	"Explosión", 100,MAGICO,Cooldown:4
	"Luz Sanadora", 80, CURACION, Cooldown:3
	
Asesino: 	200	45	30	20	20
	"Tajo Diagonal", 35,FISICO,Cooldown:0
	"Filo Electrico", 60,MAGICO,Cooldown:1
	"Danza Incesante", 60,FISICO,Cooldown:1
	"Analgesico", 40,CURACION,Cooldown:2

___COLOSOS___
DragonDorado:	1000	20	40	10	50
	"Zarpa Gigante", 55, FISICO, Cooldown:2
	"Rafaga de viento", 35, MAGICO, Cooldown:1)
	"Escombros Gigantes", 60,FISICO,Cooldown:3
	"Flama Dorada", 70, MAGICO, Cooldown:5

SamuraiEterno:	800	50	30	20	20
	"Corte Instantaneo", 55, FISICO, Cooldown:3
	"Corte de Viento", 50, MAGICO,Cooldown: 3
	"Ogro Celestial", 60,MAGICO,Cooldown:4
	"Dragon Piroclastico", 70, MAGICO, Cooldown:5
	"Cielo Azul", 95, FISICO,Cooldown: 6
	
LoboEclipse:	1300	30	30	50	10
	"Embestida", 40, FISICO, Cooldown:0
	"Trampa de Sombras",50 , MAGICO,Cooldown: 1
	"Mordisco Sorpresa",60,FISICO,Cooldown: 2
	"Luz de Luna", 400, CURACION, Cooldown:4


Excepcion de Desconexion:
Si un jugador se desconecta, la vida de dicho jugador es reducida a 0, y dependiendo del estado del juego despues de esto, este puede darse por finalizado.


**4. ¿Es palíndromo?**

Al ingresar a esta opción desde el menú principal, se presentan dos opciones:
* **1. Elegir palabra:** Despliega el menú interactivo para ingresar cadenas de texto a verificar (ingrese 0 para terminar y volver a las opciones de palíndromo). Omite espacios y trata mayúsculas y minúsculas por igual. Conserva caracteres numéricos y símbolos especiales. Recorre la cadena desde los extremos hasta el centro verificando que sea palíndromo. Devuelve falso para una cadena vacía y verdadero para un caracter solo.
* **0. Volver:** Regresa al menú principal.


**5. Calcular f(x)=x*x + 2x + 8**

Recibe una entrada numérica (preimagen) y devuelve la función evaluada en ella (imagen). Entrada no numérica para salir.

**6. Conteo sobre texto**

Accede a la ruta de archivo de texto proporcionada como último argumento en el inicio de sesión. Si no la encuentra, informa de ello y se devuelve. Si encuentra el archivo, realiza un conteo secuencial de vocales, consonantes, símbolos especiales y palabras totales. Los caracteres numéricos no se cuentan individualmente, pero pertenecen a las palabras válidas. Ingrese 0 para salir.

**7. Conteo sobre archivo**

Realiza el mismo procedimiento de la opción 6, pero sobre una nueva ruta especificada por el usuario en el momento. Ingrese 0 para salir.

**8. Crear índice invertido**

Inicia la indexación paralela de todos los libros ubicados en el directorio especificado por `LIBROS`. El sistema informa por consola la cantidad de obras detectadas y el número de hilos trabajadores activados. No requiere entradas adicionales del operador; una vez finalizada la construcción sincronizada del índice, se confirma la ruta del archivo `.idx` generado y se retorna al menú principal.

**9. Buscador SistOpe**
Inicia el buscador interactivo sobre el índice invertido (requiere haber generado previamente el índice con la opción 8). Muestra en pantalla el `PID` del proceso y solicita ingresar una o más palabras clave; tras cada búsqueda despliega la respuesta completa en formato JSON indicando si provino de `CACHE` o `MOTOR_BUSQUEDA`, los tiempos en milisegundos y el ranking `TOPK` de libros. Permite realizar múltiples consultas consecutivas y finaliza escribiendo `salir`, generando automáticamente el gráfico comparativo en `resultados/analisis_buscador/rendimiento_buscador.png`.

**10. Análisis de rendimiento del índice invertido**
Ejecuta automáticamente una batería de 5 pruebas de indexación sobre el directorio `LIBROS` utilizando `1, 2, 4, 8 y 16` hilos trabajadores. No requiere entradas adicionales del operador: el sistema muestra por consola el avance y tiempo de cada ejecución, despliega un resumen comparativo al finalizar y guarda el registro en `BD/LOGS/log_rendimiento.txt` junto con los tres gráficos PNG en `resultados/rendimiento_indice/`.

**11. Estadísticas del juego multijugador**
Analiza automáticamente el historial de partidas registradas en `LOG.TXT` (requiere haber jugado y finalizado al menos una partida previamente). No solicita entradas adicionales al usuario: imprime en consola el resumen de partidas detectadas, jugadores únicos, equipos y eventos procesados, y guarda los 5 gráficos `.png` en `resultados/estadisticas_juego/`.