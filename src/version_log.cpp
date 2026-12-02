// eatlead - the first lines of every log: which build this is and how it was started.
//
// The release (EATLEAD_VERSION, from project() in CMakeLists.txt), when this exe was built, and the
// options it was started with, so a log someone sends shows which build and settings it came
// from. Folder paths are left out, since they hold the user name. Then the CPU (name, cores, threads)
// and the RAM, so a report from a slow PC answers that without asking (from Bourne 0.3.10: its GitHub
// issue 24, a 4-thread i5-2550K). Windows and Linux.

#include "generated/default/eatlead_pch.h"

#include <cstdint>
#include <string>
#include <vector>

#include <rex/logging.h>

#ifdef _WIN32
#include <windows.h>
#include <shellapi.h>
#pragma comment(lib, "shell32.lib")
#pragma comment(lib, "advapi32.lib")
#else
#include <unistd.h>
#include <fstream>
#include <iterator>
#include <set>
#include <thread>
#include <utility>
#endif

#ifndef EATLEAD_VERSION
#define EATLEAD_VERSION "dev"
#endif

namespace eatlead {

// The release, findable in the exe's bytes: the launcher reads it to warn when eatlead.exe isn't the build
// this install made (from Bourne 0.3.10: its GitHub issue 24, an old exe copied from another install).
// Keep the "EATLEAD_EXE_VERSION=" prefix in step with EXE_VERSION_MARKER in eatlead_launcher.py.
extern const char kExeVersionMarker[];
const char kExeVersionMarker[] = "EATLEAD_EXE_VERSION=" EATLEAD_VERSION;

namespace {

// The program's arguments as UTF-8, without the program itself.
std::vector<std::string> Arguments() {
  std::vector<std::string> args;
#ifdef _WIN32
  int argc = 0;
  wchar_t** argv = CommandLineToArgvW(GetCommandLineW(), &argc);
  if (!argv) return args;
  for (int i = 1; i < argc; ++i) {
    const int n = WideCharToMultiByte(CP_UTF8, 0, argv[i], -1, nullptr, 0, nullptr, nullptr);
    std::string arg(n > 0 ? n - 1 : 0, '\0');
    if (n > 1) WideCharToMultiByte(CP_UTF8, 0, argv[i], -1, arg.data(), n, nullptr, nullptr);
    args.push_back(std::move(arg));
  }
  LocalFree(argv);
#else
  // Linux: NUL-separated in /proc/self/cmdline.
  std::ifstream f("/proc/self/cmdline", std::ios::binary);
  const std::string all((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
  bool first = true;
  for (size_t start = 0; start < all.size();) {
    size_t end = all.find('\0', start);
    if (end == std::string::npos) end = all.size();
    if (!first) args.push_back(all.substr(start, end - start));
    first = false;
    start = end + 1;
  }
#endif
  return args;
}

std::string Trim(std::string s) {
  const auto first = s.find_first_not_of(" \t\r\n");
  if (first == std::string::npos) return {};
  const auto last = s.find_last_not_of(" \t\r\n");
  return s.substr(first, last - first + 1);
}

#ifdef _WIN32
std::string CpuName() {
  char name[256] = {};
  DWORD size = sizeof(name);
  if (RegGetValueA(HKEY_LOCAL_MACHINE, "HARDWARE\\DESCRIPTION\\System\\CentralProcessor\\0",
                   "ProcessorNameString", RRF_RT_REG_SZ, nullptr, name, &size) != ERROR_SUCCESS) {
    return "unknown";
  }
  return Trim(name);
}

int PhysicalCores() {
  DWORD size = 0;
  GetLogicalProcessorInformationEx(RelationProcessorCore, nullptr, &size);
  if (size == 0) return 0;
  std::string buffer(size, '\0');
  auto* info = reinterpret_cast<SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX*>(buffer.data());
  if (!GetLogicalProcessorInformationEx(RelationProcessorCore, info, &size)) return 0;
  int cores = 0;
  for (DWORD offset = 0; offset < size;) {
    auto* entry = reinterpret_cast<SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX*>(buffer.data() + offset);
    if (entry->Size == 0) break;
    if (entry->Relationship == RelationProcessorCore) ++cores;
    offset += entry->Size;
  }
  return cores;
}

int LogicalProcessors() { return static_cast<int>(GetActiveProcessorCount(ALL_PROCESSOR_GROUPS)); }

double RamGb() {
  MEMORYSTATUSEX status = {};
  status.dwLength = sizeof(status);
  if (!GlobalMemoryStatusEx(&status)) return 0;
  return static_cast<double>(status.ullTotalPhys) / (1024.0 * 1024.0 * 1024.0);
}
#else
std::string CpuName() {
  std::ifstream info("/proc/cpuinfo");
  for (std::string line; std::getline(info, line);) {
    if (line.rfind("model name", 0) == 0) {
      const auto colon = line.find(':');
      if (colon != std::string::npos) return Trim(line.substr(colon + 1));
    }
  }
  return "unknown";
}

int PhysicalCores() {  // distinct (physical id, core id) pairs
  std::ifstream info("/proc/cpuinfo");
  std::set<std::pair<std::string, std::string>> cores;
  std::string package, core;
  for (std::string line; std::getline(info, line);) {
    const auto colon = line.find(':');
    const std::string value = colon == std::string::npos ? "" : Trim(line.substr(colon + 1));
    if (line.rfind("physical id", 0) == 0) package = value;
    else if (line.rfind("core id", 0) == 0) core = value;
    else if (Trim(line).empty() && !core.empty()) {
      cores.emplace(package, core);
      package.clear();
      core.clear();
    }
  }
  if (!core.empty()) cores.emplace(package, core);
  return static_cast<int>(cores.size());
}

int LogicalProcessors() { return static_cast<int>(std::thread::hardware_concurrency()); }

double RamGb() {
  const long pages = sysconf(_SC_PHYS_PAGES), page = sysconf(_SC_PAGE_SIZE);
  return pages > 0 && page > 0 ? static_cast<double>(pages) * page / (1024.0 * 1024.0 * 1024.0) : 0;
}
#endif

}  // namespace

void LogVersion() {
  // Read the marker once, so the linker keeps it in the exe.
  const volatile char* marker = kExeVersionMarker;
  (void)marker[0];
  REXLOG_INFO("Eat Lead PC {} (built {} {})", EATLEAD_VERSION, __DATE__, __TIME__);
  std::string options;
  for (std::string arg : Arguments()) {
    if (arg.rfind("--", 0) != 0) {
      // The value of "--flag value"; a path if it has a slash or a drive letter.
      if (arg.find_first_of("\\/:") != std::string::npos) arg = "<path>";
    } else if (const auto eq = arg.find('='); eq != std::string::npos &&
               arg.find_first_of("\\/:", eq) != std::string::npos) {
      arg = arg.substr(0, eq + 1) + "<path>";
    }
    options += ' ';
    options += arg;
  }
  REXLOG_INFO("Options:{}", options.empty() ? " (none)" : options);
  const int cores = PhysicalCores(), threads = LogicalProcessors();
  REXLOG_INFO("CPU: {}, {} cores, {} threads; RAM {:.1f} GB", CpuName(),
              cores > 0 ? std::to_string(cores) : std::string("?"), threads, RamGb());
}

}  // namespace eatlead
