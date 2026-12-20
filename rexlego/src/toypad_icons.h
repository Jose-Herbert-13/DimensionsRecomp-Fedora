#pragma once

#include <cstdint>
#include <filesystem>
#include <memory>
#include <string_view>
#include <unordered_map>

#include <imgui.h>
#include <rex/ui/immediate_drawer.h>

namespace legodimensions::toypad {

class PieceIcons {
 public:
  explicit PieceIcons(rex::ui::ImmediateDrawer* drawer);
  void Draw(ImVec2 pos, float size, uint32_t id, std::string_view name);

 private:
  std::unique_ptr<rex::ui::ImmediateTexture> Load(uint32_t id);

  rex::ui::ImmediateDrawer* drawer_;
  std::filesystem::path local_images_;
  std::filesystem::path clone_images_;
  std::filesystem::path game_images_;
  std::unordered_map<uint32_t, std::unique_ptr<rex::ui::ImmediateTexture>> textures_;
};

}  // namespace legodimensions::toypad
