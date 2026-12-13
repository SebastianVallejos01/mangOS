#pragma once

#include <string>
#include <vector>
#include <sstream>
#include <iomanip>
#include <cctype>
#include <chrono>
#include <ctime>
#include <iostream>

#ifdef _WIN32
    #define NOMINMAX
    #include <windows.h>
    #include <process.h>
#else
    #include <unistd.h>
    #include <sys/types.h>
    #include <sys/wait.h>
#endif

namespace buscador_ipc {

inline int obtenerPid() {
#ifdef _WIN32
    return static_cast<int>(_getpid());
#else
    return static_cast<int>(getpid());
#endif
}

inline std::string escaparJson(const std::string& s) {
    std::ostringstream oss;
    for (unsigned char c : s) {
        switch (c) {
            case '"':  oss << "\\\""; break;
            case '\\': oss << "\\\\"; break;
            case '\b': oss << "\\b";  break;
            case '\f': oss << "\\f";  break;
            case '\n': oss << "\\n";  break;
            case '\r': oss << "\\r";  break;
            case '\t': oss << "\\t";  break;
            default:
                if (c < 0x20) {
                    oss << "\\u" << std::hex << std::setw(4) << std::setfill('0') << static_cast<int>(c) << std::dec;
                } else {
                    oss << static_cast<char>(c);
                }
        }
    }
    return oss.str();
}

inline std::string normalizarConsulta(const std::string& s) {
    std::istringstream iss(s);
    std::string palabra, res;
    while (iss >> palabra) {
        for (char& c : palabra) {
            c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
        }
        if (!res.empty()) res += ' ';
        res += palabra;
    }
    return res;
}

inline std::vector<std::string> tokenizarConsulta(const std::string& s) {
    std::vector<std::string> tokens;
    std::string actual;
    for (unsigned char c : s) {
        if (std::isalnum(c)) {
            actual.push_back(static_cast<char>(std::tolower(c)));
        } else if (!actual.empty()) {
            tokens.push_back(actual);
            actual.clear();
        }
    }
    if (!actual.empty()) {
        tokens.push_back(actual);
    }
    return tokens;
}

inline std::string timestampActual() {
    auto now = std::chrono::system_clock::now();
    std::time_t t = std::chrono::system_clock::to_time_t(now);
    std::tm tmLocal{};
#ifdef _WIN32
    localtime_s(&tmLocal, &t);
#else
    localtime_r(&t, &tmLocal);
#endif
    std::ostringstream oss;
    oss << std::put_time(&tmLocal, "%Y-%m-%d %H:%M:%S");
    return oss.str();
}

struct CanalProceso {
#ifdef _WIN32
    HANDLE hWrite = INVALID_HANDLE_VALUE;
    HANDLE hRead  = INVALID_HANDLE_VALUE;
    HANDLE hProc  = INVALID_HANDLE_VALUE;
#else
    int fdWrite = -1;
    int fdRead  = -1;
    pid_t pid   = -1;
#endif
    bool activo = false;

    bool escribirLinea(const std::string& linea) {
        if (!activo) return false;
        std::string msg = linea + "\n";
#ifdef _WIN32
        DWORD written = 0;
        size_t total = 0;
        while (total < msg.size()) {
            if (!WriteFile(hWrite, msg.data() + total, static_cast<DWORD>(msg.size() - total), &written, nullptr) || written == 0) {
                return false;
            }
            total += written;
        }
        return true;
#else
        size_t total = 0;
        while (total < msg.size()) {
            ssize_t n = write(fdWrite, msg.data() + total, msg.size() - total);
            if (n <= 0) return false;
            total += static_cast<size_t>(n);
        }
        return true;
#endif
    }

    bool leerLinea(std::string& out) {
        out.clear();
        if (!activo) return false;
        char ch = 0;
#ifdef _WIN32
        DWORD bytesRead = 0;
        while (ReadFile(hRead, &ch, 1, &bytesRead, nullptr) && bytesRead == 1) {
            if (ch == '\n') return true;
            if (ch != '\r') out.push_back(ch);
        }
        return !out.empty();
#else
        while (true) {
            ssize_t n = read(fdRead, &ch, 1);
            if (n <= 0) return !out.empty();
            if (ch == '\n') return true;
            if (ch != '\r') out.push_back(ch);
        }
#endif
    }

    void cerrar() {
        if (!activo) return;
#ifdef _WIN32
        if (hWrite != INVALID_HANDLE_VALUE) { CloseHandle(hWrite); hWrite = INVALID_HANDLE_VALUE; }
        if (hRead != INVALID_HANDLE_VALUE) { CloseHandle(hRead); hRead = INVALID_HANDLE_VALUE; }
        if (hProc != INVALID_HANDLE_VALUE) {
            WaitForSingleObject(hProc, 5000);
            CloseHandle(hProc);
            hProc = INVALID_HANDLE_VALUE;
        }
#else
        if (fdWrite >= 0) { close(fdWrite); fdWrite = -1; }
        if (fdRead >= 0)  { close(fdRead);  fdRead = -1; }
        if (pid > 0) {
            int status = 0;
            waitpid(pid, &status, 0);
            pid = -1;
        }
#endif
        activo = false;
    }
};

inline bool iniciarProcesoHijo(const std::string& ejecutable, CanalProceso& canal) {
#ifdef _WIN32
    SECURITY_ATTRIBUTES sa{};
    sa.nLength = sizeof(SECURITY_ATTRIBUTES);
    sa.bInheritHandle = TRUE;
    sa.lpSecurityDescriptor = nullptr;

    HANDLE childStdOutRead = INVALID_HANDLE_VALUE, childStdOutWrite = INVALID_HANDLE_VALUE;
    HANDLE childStdInRead  = INVALID_HANDLE_VALUE, childStdInWrite  = INVALID_HANDLE_VALUE;

    if (!CreatePipe(&childStdOutRead, &childStdOutWrite, &sa, 0)) return false;
    if (!SetHandleInformation(childStdOutRead, HANDLE_FLAG_INHERIT, 0)) return false;

    if (!CreatePipe(&childStdInRead, &childStdInWrite, &sa, 0)) {
        CloseHandle(childStdOutRead); CloseHandle(childStdOutWrite);
        return false;
    }
    if (!SetHandleInformation(childStdInWrite, HANDLE_FLAG_INHERIT, 0)) {
        CloseHandle(childStdOutRead); CloseHandle(childStdOutWrite);
        CloseHandle(childStdInRead);  CloseHandle(childStdInWrite);
        return false;
    }

    STARTUPINFOA si{};
    si.cb = sizeof(STARTUPINFOA);
    si.hStdError  = GetStdHandle(STD_ERROR_HANDLE);
    si.hStdOutput = childStdOutWrite;
    si.hStdInput  = childStdInRead;
    si.dwFlags   |= STARTF_USESTDHANDLES;

    PROCESS_INFORMATION pi{};
    std::string cmd = "\"" + ejecutable + "\"";
    BOOL ok = CreateProcessA(
        nullptr,
        cmd.data(),
        nullptr, nullptr, TRUE, 0, nullptr, nullptr, &si, &pi
    );

    CloseHandle(childStdOutWrite);
    CloseHandle(childStdInRead);

    if (!ok) {
        CloseHandle(childStdOutRead);
        CloseHandle(childStdInWrite);
        return false;
    }

    CloseHandle(pi.hThread);
    canal.hRead  = childStdOutRead;
    canal.hWrite = childStdInWrite;
    canal.hProc  = pi.hProcess;
    canal.activo = true;
    return true;
#else
    int p2c[2];
    int c2p[2];
    if (pipe(p2c) != 0) return false;
    if (pipe(c2p) != 0) {
        close(p2c[0]); close(p2c[1]);
        return false;
    }

    pid_t pid = fork();
    if (pid < 0) {
        close(p2c[0]); close(p2c[1]);
        close(c2p[0]); close(c2p[1]);
        return false;
    }

    if (pid == 0) {
        dup2(p2c[0], STDIN_FILENO);
        dup2(c2p[1], STDOUT_FILENO);
        close(p2c[0]); close(p2c[1]);
        close(c2p[0]); close(c2p[1]);
        execl(ejecutable.c_str(), ejecutable.c_str(), static_cast<char*>(nullptr));
        _exit(127);
    }

    close(p2c[0]);
    close(c2p[1]);
    canal.fdWrite = p2c[1];
    canal.fdRead  = c2p[0];
    canal.pid     = pid;
    canal.activo  = true;
    return true;
#endif
}

} // namespace buscador_ipc
