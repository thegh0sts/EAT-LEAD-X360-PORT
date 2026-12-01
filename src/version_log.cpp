// eatlead - the first lines of every log: which build this is and how it was started.
//
// The release (EATLEAD_VERSION, from project() in CMakeLists.txt), when this exe was built, and the
// options it was started with, so a log someone sends shows which build and settings it came
// from. Folder paths are left out, since they hold the user name. Windows and Linux.

#include "generated/default/eatlead_pch.h"

#include <string>
#include <vector>

#include <rex/logging.h>

#ifdef _WIN32
#include <windows.h>
#include <shellapi.h>
#pragma comment(lib, "shell32.lib")
#else
#include <fstream>
#include <iterator>
#endif

#ifndef EATLEAD_VERSION
#define EATLEAD_VERSION "dev"
#endif

namespace eatlead {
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

}  // namespace

void LogVersion() {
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
}

}  // namespace eatlead
