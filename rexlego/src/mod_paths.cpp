#include "mod_paths.h"

#include <system_error>

#include <rex/filesystem.h>
#include <rex/string/utf8.h>

#ifdef _WIN32
#include <process.h>
#else
#include <cerrno>
#include <spawn.h>
#include <sys/wait.h>

extern char** environ;
#endif

namespace legodimensions::mods {

std::filesystem::path ResolveModPath(const std::filesystem::path& path) {
  if (path.empty()) {
    return {};
  }
  std::error_code ec;
  if (std::filesystem::exists(path, ec)) {
    return path;
  }

  auto resolved = path.root_path();
  for (const auto& component : path.relative_path()) {
    if (component.empty()) {
      continue;
    }
    const auto exact = resolved / component;
    if (std::filesystem::exists(exact, ec)) {
      resolved = exact;
      continue;
    }

    const auto directory = resolved.empty() ? std::filesystem::path(".") : resolved;
    const auto wanted = rex::path_to_utf8(component);
    std::filesystem::path match;
    std::filesystem::directory_iterator it(directory, ec), end;
    for (; !ec && it != end; it.increment(ec)) {
      const auto candidate = it->path().filename();
      if (rex::string::utf8_equal_case(rex::path_to_utf8(candidate), wanted)) {
        if (!match.empty()) {
          return {};
        }
        match = candidate;
      }
    }
    if (ec || match.empty() || !std::filesystem::exists(resolved / match, ec)) {
      return {};
    }
    resolved /= match;
  }
  return resolved;
}

#ifdef _WIN32
namespace {

// _wspawnv builds a Windows command line. Escape each argument for CRT parsing.
std::wstring QuoteArgument(const std::wstring& arg) {
  std::wstring quoted(1, L'"');
  size_t backslashes = 0;
  for (wchar_t ch : arg) {
    if (ch == L'\\') {
      ++backslashes;
      continue;
    }
    quoted.append(ch == L'"' ? backslashes * 2 + 1 : backslashes, L'\\');
    quoted.push_back(ch);
    backslashes = 0;
  }
  quoted.append(backslashes * 2, L'\\');
  quoted.push_back(L'"');
  return quoted;
}

}  // namespace
#endif

bool RunModcli(const std::filesystem::path& executable, const std::vector<std::string>& args) {
#ifdef _WIN32
  std::vector<std::wstring> command{QuoteArgument(executable.native())};
  for (const auto& arg : args) {
    command.push_back(QuoteArgument(rex::to_path(arg).native()));
  }
  std::vector<const wchar_t*> argv;
  for (const auto& arg : command) {
    argv.push_back(arg.c_str());
  }
  argv.push_back(nullptr);
  return _wspawnv(_P_WAIT, executable.c_str(), argv.data()) == 0;
#else
  std::vector<std::string> command{executable.native()};
  command.insert(command.end(), args.begin(), args.end());
  std::vector<char*> argv;
  for (auto& arg : command) {
    argv.push_back(arg.data());
  }
  argv.push_back(nullptr);

  pid_t pid;
  if (posix_spawn(&pid, executable.c_str(), nullptr, nullptr, argv.data(), environ) != 0) {
    return false;
  }
  int status;
  pid_t finished;
  do {
    finished = waitpid(pid, &status, 0);
  } while (finished == -1 && errno == EINTR);
  return finished == pid && WIFEXITED(status) && WEXITSTATUS(status) == 0;
#endif
}

}  // namespace legodimensions::mods
