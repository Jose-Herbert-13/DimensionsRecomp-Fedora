#pragma once

#include <filesystem>
#include <string>
#include <vector>

namespace legodimensions::mods {

// Resolve host paths using an exact match first and a unique folded match second.
// An empty result means a component is missing, inaccessible, or ambiguous.
std::filesystem::path ResolveModPath(const std::filesystem::path& path);

// Invoke the mod CLI directly and wait for it to finish.
bool RunModcli(const std::filesystem::path& executable, const std::vector<std::string>& args);

}  // namespace legodimensions::mods
