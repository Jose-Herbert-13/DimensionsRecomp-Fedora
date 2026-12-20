#pragma once

#include <cstdint>
#include <filesystem>
#include <memory>

namespace rex {
class Runtime;
namespace system {
class AchievementManager;
}  // namespace system
namespace ui {
class AchievementNotificationDialog;
class ImGuiDialog;
class ImGuiDrawer;
class ImmediateDrawer;
}  // namespace ui
}  // namespace rex

namespace legodimensions::achievements {

class AchievementCatalog;

std::shared_ptr<const AchievementCatalog> LoadCatalog(rex::Runtime& runtime,
                                                     const std::filesystem::path& user_root);
void ExportLauncherCatalog(rex::Runtime& runtime, const AchievementCatalog& catalog,
                           rex::system::AchievementManager& manager,
                           const std::filesystem::path& user_root, uint32_t title_id);
std::unique_ptr<rex::ui::ImGuiDialog> CreateOverlay(
    rex::ui::ImGuiDrawer* drawer, rex::ui::ImmediateDrawer* immediate_drawer, rex::Runtime& runtime,
    rex::system::AchievementManager& manager,
    std::shared_ptr<const AchievementCatalog> catalog);
std::unique_ptr<rex::ui::AchievementNotificationDialog> CreateToast(
    rex::ui::ImGuiDrawer* drawer, rex::ui::ImmediateDrawer* immediate_drawer,
    rex::Runtime& runtime, std::shared_ptr<const AchievementCatalog> catalog);

}  // namespace legodimensions::achievements
