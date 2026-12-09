# 1. Nombre del ejecutable final
TARGET = mangOS
MULTI_TARGET = multi
SERVER_TARGET = servidor_juego
CLIENT_TARGET = cliente_juego
BUSCADOR_TARGET = buscador
CACHE_TARGET = cache
MOTOR_TARGET = motor_busqueda
COORDINADOR_TARGET = coordinador

# 2. Compilador y banderas (flags)
ifeq ($(OS),Windows_NT)
    CLANG_PATH = C:/ghcup/ghc/9.10.3/mingw/bin/clang++.exe
    ifneq ($(wildcard $(CLANG_PATH)),)
        CXX = $(CLANG_PATH)
    else
        CXX = g++
    endif
else
    CXX = g++
endif

CXXFLAGS = -Wall -Wextra -std=c++17 -pthread -static -I./SRC

# 3. Búsqueda automática de archivos fuente
# Se excluyen los .cpp que poseen su propio main() independiente
ALL_SRCS = $(wildcard SRC/*/*.cpp)
SRCS = $(filter-out SRC/mates/matrices.cpp \
    SRC/juego/Server/serverStart.cpp SRC/juego/Server/server.cpp \
    SRC/juego/Classes/ClassManager.cpp SRC/juego/Classes/GameState.cpp \
    SRC/juego/Classes/player.cpp SRC/juego/Cliente/cliente.cpp \
    SRC/buscador/buscador.cpp SRC/buscador/cache.cpp \
    SRC/buscador/motor.cpp SRC/rendimiento/coordinador.cpp, $(ALL_SRCS))

# 4. Transformar la lista de .cpp a una lista de objetos .o
OBJS = $(SRCS:.cpp=.o)


# Reglas de Compilación

# Regla principal: se ejecuta al escribir simplemente 'make'
all: $(TARGET) $(MULTI_TARGET) $(SERVER_TARGET) $(CLIENT_TARGET) $(BUSCADOR_TARGET) $(CACHE_TARGET) $(MOTOR_TARGET) $(COORDINADOR_TARGET)

# Cómo construir el ejecutable final enlazando los objetos
$(TARGET): $(OBJS)
	$(CXX) $(CXXFLAGS) -o $(TARGET) $(OBJS)

# Cómo compilar el multiplicador de matrices (ejecutable independiente)
$(MULTI_TARGET): SRC/mates/matrices.cpp
	$(CXX) $(CXXFLAGS) SRC/mates/matrices.cpp -o $(MULTI_TARGET)

# Cómo compilar el servidor del juego
$(SERVER_TARGET): SRC/juego/Server/serverStart.cpp SRC/juego/Server/server.cpp SRC/juego/Classes/ClassManager.cpp SRC/juego/Classes/GameState.cpp SRC/juego/Classes/player.cpp SRC/userManager/userManager.cpp
	$(CXX) $(CXXFLAGS) SRC/juego/Server/serverStart.cpp SRC/juego/Server/server.cpp SRC/juego/Classes/ClassManager.cpp SRC/juego/Classes/GameState.cpp SRC/juego/Classes/player.cpp SRC/userManager/userManager.cpp -o $(SERVER_TARGET)

# Cómo compilar el cliente del juego
$(CLIENT_TARGET): SRC/juego/Cliente/cliente.cpp
	$(CXX) $(CXXFLAGS) SRC/juego/Cliente/cliente.cpp -o $(CLIENT_TARGET)

# Cómo compilar los 3 procesos independientes del buscador con caché
$(BUSCADOR_TARGET): SRC/buscador/buscador.cpp SRC/userManager/userManager.cpp
	$(CXX) $(CXXFLAGS) SRC/buscador/buscador.cpp SRC/userManager/userManager.cpp -o $(BUSCADOR_TARGET)

$(CACHE_TARGET): SRC/buscador/cache.cpp SRC/userManager/userManager.cpp
	$(CXX) $(CXXFLAGS) SRC/buscador/cache.cpp SRC/userManager/userManager.cpp -o $(CACHE_TARGET)

$(MOTOR_TARGET): SRC/buscador/motor.cpp SRC/userManager/userManager.cpp
	$(CXX) $(CXXFLAGS) SRC/buscador/motor.cpp SRC/userManager/userManager.cpp -o $(MOTOR_TARGET)

# Cómo compilar el coordinador de pruebas de rendimiento
$(COORDINADOR_TARGET): SRC/rendimiento/coordinador.cpp SRC/index/index.cpp SRC/userManager/userManager.cpp
	$(CXX) $(CXXFLAGS) SRC/rendimiento/coordinador.cpp SRC/index/index.cpp SRC/userManager/userManager.cpp -o $(COORDINADOR_TARGET)

# Cómo compilar cada archivo fuente (.cpp) a un archivo objeto (.o)
%.o: %.cpp
	$(CXX) $(CXXFLAGS) -c $< -o $@

# Regla para limpiar los archivos generados al escribir 'make clean'
clean:
ifeq ($(OS),Windows_NT)
	-del /f /q $(subst /,\,$(OBJS)) $(TARGET) $(TARGET).exe $(MULTI_TARGET) $(MULTI_TARGET).exe $(SERVER_TARGET) $(SERVER_TARGET).exe $(CLIENT_TARGET) $(CLIENT_TARGET).exe $(BUSCADOR_TARGET) $(BUSCADOR_TARGET).exe $(CACHE_TARGET) $(CACHE_TARGET).exe $(MOTOR_TARGET) $(MOTOR_TARGET).exe $(COORDINADOR_TARGET) $(COORDINADOR_TARGET).exe 2>nul || rm -f $(OBJS) $(TARGET) $(MULTI_TARGET) $(TARGET).exe $(MULTI_TARGET).exe $(SERVER_TARGET) $(SERVER_TARGET).exe $(CLIENT_TARGET) $(CLIENT_TARGET).exe $(BUSCADOR_TARGET) $(BUSCADOR_TARGET).exe $(CACHE_TARGET) $(CACHE_TARGET).exe $(MOTOR_TARGET) $(MOTOR_TARGET).exe $(COORDINADOR_TARGET) $(COORDINADOR_TARGET).exe
else
	rm -f $(OBJS) $(TARGET) $(MULTI_TARGET) $(SERVER_TARGET) $(CLIENT_TARGET) $(BUSCADOR_TARGET) $(CACHE_TARGET) $(MOTOR_TARGET) $(COORDINADOR_TARGET)
endif