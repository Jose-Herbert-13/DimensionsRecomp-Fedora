#include "achievement_ui.h"

#include "achievement_save.h"

#include <algorithm>
#include <array>
#include <chrono>
#include <deque>
#include <fstream>
#include <mutex>
#include <optional>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

#include <imgui.h>
#include <nlohmann/json.hpp>
#include <rex/cvar.h>
#include <rex/filesystem.h>
#include <rex/logging.h>
#include <rex/runtime.h>
#include <rex/system/flags.h>
#include <rex/system/kernel_state.h>
#include <rex/system/util/xdbf_utils.h>
#include <rex/ui/immediate_drawer.h>
#include <rex/ui/overlay/achievement_icon_cache.h>
#include <rex/ui/overlay/achievement_notification.h>
#include <rex/ui/style.h>
#include <rex/ui/ui_sound.h>
#include <toml++/toml.hpp>

REXCVAR_DEFINE_STRING(achievement_locale, "auto", "UI", "Achievement menu and toast language")
    .allowed({"auto", "en", "pt-BR"});
REXCVAR_DEFINE_BOOL(achievement_sound, false, "UI", "Play a sound with achievement notifications");

namespace legodimensions::achievements {

struct AchievementText {
  std::string label;
  std::string description;
  std::string locked_description;
};

namespace {

using rex::system::AchievementEvent;
using rex::system::AchievementInfo;
using rex::system::AchievementManager;
using rex::system::XLanguage;

void ApplyText(AchievementText& text, AchievementText replacement) {
  if (!replacement.label.empty()) {
    text.label = std::move(replacement.label);
  }
  if (!replacement.description.empty()) {
    text.description = std::move(replacement.description);
  }
  if (!replacement.locked_description.empty()) {
    text.locked_description = std::move(replacement.locked_description);
  }
}

struct InterfaceText {
  const char* window;
  const char* unlocked_count;
  const char* unlocked;
  const char* locked;
  const char* empty;
  const char* toast_heading;
  const char* unnamed;
};

constexpr InterfaceText kEnglish{
    "Achievements###achievements", "%d / %d unlocked", "Unlocked", "Locked",
    "No achievements are available.", "Achievement unlocked", "Achievement %u"};
constexpr InterfaceText kPortuguese{
    "Conquistas###achievements", "%d de %d desbloqueadas", "Desbloqueada", "Bloqueada",
    "Nenhuma conquista disponível.", "Conquista desbloqueada", "Conquista %u"};

bool UsePortuguese() {
  const auto& locale = REXCVAR_GET(achievement_locale);
  const bool game_uses_portuguese =
      REXCVAR_GET(user_language) == static_cast<uint32_t>(XLanguage::kPortuguese);
  return locale == "pt-BR" || (locale == "auto" && game_uses_portuguese);
}

void PlayUnlockSound() {
  if (!REXCVAR_GET(achievement_sound)) {
    return;
  }
  const auto configured = REXCVAR_QUERY(std::string, ui_sound_achievement);
  if (configured.empty()) {
    return;
  }
  auto path = rex::to_path(configured);
  if (path.is_relative()) {
    path = rex::filesystem::GetExecutableFolder() / path;
  }
  rex::ui::PlayUiSound(path);
}

}  // namespace

class AchievementCatalog {
 public:
  std::unordered_map<uint32_t, AchievementText> english;
  std::unordered_map<uint32_t, AchievementText> portuguese;

  AchievementText Lookup(const AchievementInfo& info, bool use_portuguese) const {
    AchievementText text{info.label, info.description, info.unachieved_description};
    if (const auto it = english.find(info.id); it != english.end()) {
      ApplyText(text, it->second);
    }
    if (use_portuguese) {
      if (const auto it = portuguese.find(info.id); it != portuguese.end()) {
        ApplyText(text, it->second);
      }
    }
    return text;
  }
};

namespace {

void LoadLocalOverrides(const std::filesystem::path& path,
                        std::unordered_map<uint32_t, AchievementText>& destination) {
  try {
    std::ifstream source(path, std::ios::binary);
    if (!source) {
      return;
    }
    const auto data = toml::parse(source);
    const auto* entries = data["achievements"].as_array();
    if (!entries) {
      return;
    }
    for (const auto& entry : *entries) {
      const auto* row = entry.as_table();
      if (!row) {
        continue;
      }
      const auto id = (*row)["id"].value_or<int64_t>(0);
      if (id > 0 && id <= UINT32_MAX) {
        ApplyText(destination[static_cast<uint32_t>(id)],
                  {(*row)["label"].value_or<std::string>(""),
                   (*row)["description"].value_or<std::string>(""),
                   (*row)["unachieved_description"].value_or<std::string>("")});
      }
    }
  } catch (const toml::parse_error& error) {
    REXLOG_WARN("Could not read achievement translations {}: {}", rex::path_to_utf8(path), error.what());
  }
}

class AchievementsOverlay final : public rex::ui::ImGuiDialog {
 public:
  AchievementsOverlay(rex::ui::ImGuiDrawer* drawer, rex::ui::ImmediateDrawer* immediate_drawer,
                      rex::Runtime& runtime, AchievementManager& manager,
                      std::shared_ptr<const AchievementCatalog> catalog)
      : ImGuiDialog(drawer), manager_(manager), catalog_(std::move(catalog)),
        icons_(immediate_drawer, &runtime) {}

 protected:
  void OnDraw(ImGuiIO& io) override {
    const bool portuguese = UsePortuguese();
    const auto& labels = portuguese ? kPortuguese : kEnglish;
    const auto& style = imgui_drawer()->style().achievements;
    ImGui::SetNextWindowPos(ImVec2(io.DisplaySize.x * 0.5f, 32.0f), ImGuiCond_FirstUseEver,
                            ImVec2(0.5f, 0.0f));
    ImGui::SetNextWindowSize(ImVec2(std::min(640.0f, io.DisplaySize.x * 0.9f),
                                   std::min(560.0f, io.DisplaySize.y * 0.85f)), ImGuiCond_FirstUseEver);
    if (ImGui::Begin(labels.window, nullptr, ImGuiWindowFlags_NoCollapse)) {
      const auto entries = manager_.ListAchievements();
      if (entries.empty()) {
        ImGui::TextUnformatted(labels.empty);
      } else {
        DrawList(entries, labels, style, portuguese);
      }
    }
    ImGui::End();
  }

 private:
  void DrawList(const std::vector<AchievementInfo>& entries, const InterfaceText& labels,
                const rex::ui::AchievementsStyle& style, bool portuguese) {
    const auto unlocked = std::count_if(entries.begin(), entries.end(),
                                        [&](const auto& info) { return manager_.IsUnlocked(info.id); });
    ImGui::Text(labels.unlocked_count, static_cast<int>(unlocked), static_cast<int>(entries.size()));
    ImGui::PushStyleColor(ImGuiCol_PlotHistogram, style.progress_bar);
    ImGui::ProgressBar(static_cast<float>(unlocked) / static_cast<float>(entries.size()),
                       ImVec2(-1.0f, 6.0f), "");
    ImGui::PopStyleColor();
    ImGui::Separator();

    if (ImGui::BeginChild("##achievement-list")) {
      for (const auto& info : entries) {
        const bool earned = manager_.IsUnlocked(info.id);
        const auto text = catalog_->Lookup(info, portuguese);
        const auto& description = earned ? text.description : text.locked_description;
        if (auto* icon = icons_.GetIcon(info)) {
          const auto& tint = earned ? style.unlocked_icon_tint : style.locked_icon_tint;
          ImGui::ImageWithBg(reinterpret_cast<ImTextureID>(icon),
                             ImVec2(style.icon_size, style.icon_size), ImVec2(0, 0), ImVec2(1, 1),
                             ImVec4(0, 0, 0, 0), tint);
          ImGui::SameLine();
        }
        ImGui::BeginGroup();
        ImGui::TextColored(earned ? style.unlocked_title : style.locked_title, "%s",
                           earned ? labels.unlocked : labels.locked);
        ImGui::PushTextWrapPos();
        if (text.label.empty()) {
          ImGui::Text(labels.unnamed, info.id);
        } else {
          ImGui::TextUnformatted(text.label.c_str());
        }
        if (!description.empty()) {
          ImGui::TextDisabled("%s", description.c_str());
        }
        ImGui::PopTextWrapPos();
        ImGui::EndGroup();
        ImGui::Separator();
      }
    }
    ImGui::EndChild();
  }

  AchievementManager& manager_;
  std::shared_ptr<const AchievementCatalog> catalog_;
  rex::ui::AchievementIconCache icons_;
};

class AchievementToast final : public rex::ui::AchievementNotificationDialog {
 public:
  AchievementToast(rex::ui::ImGuiDrawer* drawer, rex::ui::ImmediateDrawer* immediate_drawer,
                   rex::Runtime& runtime, std::shared_ptr<const AchievementCatalog> catalog)
      : AchievementNotificationDialog(drawer), catalog_(std::move(catalog)),
        icons_(immediate_drawer, &runtime) {}

  void Push(const AchievementEvent& event) override {
    std::lock_guard lock(mutex_);
    if (pending_.size() < 32) {
      pending_.push_back(event);
    }
  }

 protected:
  void OnDraw(ImGuiIO& io) override {
    using namespace std::chrono_literals;
    const auto now = std::chrono::steady_clock::now();
    if (visible_ && now - shown_at_ >= 4s) {
      visible_.reset();
    }
    if (!visible_) {
      {
        std::lock_guard lock(mutex_);
        if (pending_.empty()) {
          return;
        }
        visible_ = std::move(pending_.front());
        pending_.pop_front();
      }
      shown_at_ = now;
      PlayUnlockSound();
    }

    const bool portuguese = UsePortuguese();
    const auto& labels = portuguese ? kPortuguese : kEnglish;
    const auto& info = visible_->achievement;
    const auto text = catalog_->Lookup(info, portuguese);
    const auto& style = imgui_drawer()->style().toast;
    const auto width = std::max(1.0f, std::min(340.0f, io.DisplaySize.x - 32.0f));
    ImGui::SetNextWindowPos(ImVec2(io.DisplaySize.x - 16.0f, io.DisplaySize.y - 16.0f),
                            ImGuiCond_Always, ImVec2(1.0f, 1.0f));
    ImGui::SetNextWindowSize(ImVec2(width, 0.0f), ImGuiCond_Always);
    ImGui::SetNextWindowBgAlpha(style.background_alpha);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowRounding, style.rounding);
    constexpr auto flags = ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_AlwaysAutoResize |
                           ImGuiWindowFlags_NoInputs | ImGuiWindowFlags_NoNav |
                           ImGuiWindowFlags_NoFocusOnAppearing | ImGuiWindowFlags_NoSavedSettings;
    if (ImGui::Begin("##local-achievement-toast", nullptr, flags)) {
      if (auto* icon = icons_.GetIcon(info)) {
        ImGui::Image(reinterpret_cast<ImTextureID>(icon), ImVec2(40.0f, 40.0f));
        ImGui::SameLine();
      }
      ImGui::BeginGroup();
      ImGui::TextColored(style.title, "%s", labels.toast_heading);
      ImGui::PushTextWrapPos();
      if (text.label.empty()) {
        ImGui::Text(labels.unnamed, info.id);
      } else {
        ImGui::TextUnformatted(text.label.c_str());
      }
      ImGui::PopTextWrapPos();
      ImGui::EndGroup();
    }
    ImGui::End();
    ImGui::PopStyleVar();
  }

 private:
  std::shared_ptr<const AchievementCatalog> catalog_;
  rex::ui::AchievementIconCache icons_;
  std::mutex mutex_;
  std::deque<AchievementEvent> pending_;
  std::optional<AchievementEvent> visible_;
  std::chrono::steady_clock::time_point shown_at_;
};

}  // namespace

std::shared_ptr<const AchievementCatalog> LoadCatalog(rex::Runtime& runtime,
                                                     const std::filesystem::path& user_root) {
  auto catalog = std::make_shared<AchievementCatalog>();
  const auto db = runtime.kernel_state()->title_xdbf();
  if (db.is_valid()) {
    for (const auto& entry : db.GetAchievements()) {
      const auto read = [&](XLanguage lang) -> AchievementText {
        return {db.GetStringTableEntry(lang, entry.label_id),
                db.GetStringTableEntry(lang, entry.description_id),
                db.GetStringTableEntry(lang, entry.unachieved_id)};
      };
      catalog->english.emplace(entry.id, read(XLanguage::kEnglish));
      catalog->portuguese.emplace(entry.id, read(XLanguage::kPortuguese));
    }
  }
  if (auto path = runtime.FindMetadataPath("achievements-en.toml")) {
    LoadLocalOverrides(*path, catalog->english);
  }
  if (!user_root.empty()) {
    LoadLocalOverrides(user_root / "achievements-pt-BR.toml", catalog->portuguese);
  }
  if (auto path = runtime.FindMetadataPath("achievements-pt-BR.toml")) {
    LoadLocalOverrides(*path, catalog->portuguese);
  }
  return catalog;
}

void ExportLauncherCatalog(rex::Runtime& runtime, const AchievementCatalog& catalog,
                           AchievementManager& manager,
                           const std::filesystem::path& user_root, uint32_t title_id) {
  try {
    using Json = nlohmann::json;
    const auto entries = manager.ListAchievements();
    if (entries.empty()) {
      return;
    }
    const auto pack = [](const AchievementText& text) -> Json {
      return {{"name", text.label}, {"description", text.description},
              {"locked_description", text.locked_description}};
    };
    auto rows = Json::array();
    std::vector<LauncherAchievementImage> images;
    constexpr std::array<uint8_t, 8> png_signature{137, 80, 78, 71, 13, 10, 26, 10};
    const auto db = runtime.kernel_state()->title_xdbf();
    for (const auto& info : entries) {
      rows.push_back({{"id", info.id}, {"gamerscore", info.gamerscore},
                      {"en", pack(catalog.Lookup(info, false))},
                      {"pt-BR", pack(catalog.Lookup(info, true))}});
      if (db.is_valid() && info.image_id) {
        const auto block = db.GetEntry(rex::system::util::XdbfSection::kImage, info.image_id);
        if (block && block.size >= png_signature.size() && block.size <= 1024 * 1024 &&
            std::equal(png_signature.begin(), png_signature.end(), block.buffer)) {
          images.push_back({info.id, {reinterpret_cast<const char*>(block.buffer), block.size}});
        }
      }
    }
    const Json document = {{"version", 1}, {"title_id", title_id},
                           {"achievements", std::move(rows)}};
    SaveLauncherCatalog(user_root,
                        document.dump(2, ' ', false, Json::error_handler_t::replace) + '\n', images);
  } catch (const std::exception& error) {
    REXLOG_WARN("Could not export launcher achievement catalog: {}", error.what());
  }
}

std::unique_ptr<rex::ui::ImGuiDialog> CreateOverlay(
    rex::ui::ImGuiDrawer* drawer, rex::ui::ImmediateDrawer* immediate_drawer, rex::Runtime& runtime,
    AchievementManager& manager,
    std::shared_ptr<const AchievementCatalog> catalog) {
  return std::make_unique<AchievementsOverlay>(drawer, immediate_drawer, runtime, manager,
                                                std::move(catalog));
}

std::unique_ptr<rex::ui::AchievementNotificationDialog> CreateToast(
    rex::ui::ImGuiDrawer* drawer, rex::ui::ImmediateDrawer* immediate_drawer,
    rex::Runtime& runtime, std::shared_ptr<const AchievementCatalog> catalog) {
  return std::make_unique<AchievementToast>(drawer, immediate_drawer, runtime, std::move(catalog));
}

}  // namespace legodimensions::achievements
