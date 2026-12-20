#pragma once

#include <cstdint>
#include <filesystem>
#include <memory>
#include <span>
#include <string>
#include <string_view>

namespace rex::system {
class AchievementManager;
}

namespace legodimensions::achievements {

struct LauncherAchievementImage {
  uint32_t id;
  std::string_view png;
};

void SaveLauncherCatalog(const std::filesystem::path& user_root, const std::string& contents,
                         std::span<const LauncherAchievementImage> images);

class AchievementSave {
 public:
  // Retain the returned handle for the lifetime of the runtime. The SDK's
  // callback holds a weak reference and becomes inert after shutdown.
  static std::shared_ptr<AchievementSave> Attach(rex::system::AchievementManager& manager,
                                                 const std::filesystem::path& user_root,
                                                 uint32_t title_id);

 private:
  AchievementSave(const std::filesystem::path& user_root, uint32_t title_id);

  std::filesystem::path json_path_;
  std::filesystem::path legacy_path_;
  uint32_t title_id_;
};

}  // namespace legodimensions::achievements
