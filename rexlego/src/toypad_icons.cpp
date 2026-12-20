#include "toypad_icons.h"

#include <algorithm>
#include <array>
#include <cstdlib>
#include <string>
#include <vector>

#include <png.h>

namespace legodimensions::toypad {
namespace {

std::string Initials(std::string_view name) {
  std::string initials;
  bool start_of_word = true;
  for (char c : name) {
    if (c == ' ' || c == '-' || c == '*') {
      start_of_word = true;
    } else if (start_of_word && ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
                                 (c >= '0' && c <= '9'))) {
      initials += c >= 'a' && c <= 'z' ? static_cast<char>(c - 'a' + 'A') : c;
      if (initials.size() == 2) {
        break;
      }
      start_of_word = false;
    }
  }
  return initials.empty() ? "?" : initials;
}

}  // namespace

PieceIcons::PieceIcons(rex::ui::ImmediateDrawer* drawer) : drawer_(drawer) {
  std::filesystem::path data_root;
  if (const auto* data = std::getenv("XDG_DATA_HOME"); data && *data) {
    data_root = std::filesystem::path(data) / "dimensions-recompiled";
  } else if (const auto* home = std::getenv("HOME"); home && *home) {
    data_root = std::filesystem::path(home) / ".local/share/dimensions-recompiled";
  }
  if (!data_root.empty()) {
    local_images_ = data_root / "toypad-images";
    game_images_ = data_root / "toypad-game-images";
  }
  if (const auto* catalog = std::getenv("DIMENSIONS_TOYPAD_CATALOG"); catalog && *catalog) {
    clone_images_ = std::filesystem::path(catalog).parent_path() / "images";
  }
}

std::unique_ptr<rex::ui::ImmediateTexture> PieceIcons::Load(uint32_t id) {
  if (!drawer_) {
    return nullptr;
  }
  const auto filename = std::to_string(id) + ".png";
  for (const auto& folder : {local_images_, clone_images_, game_images_}) {
    if (folder.empty()) {
      continue;
    }

    const auto path = folder / filename;
    png_image png{};
    png.version = PNG_IMAGE_VERSION;
    if (!png_image_begin_read_from_file(&png, path.c_str())) {
      png_image_free(&png);
      continue;
    }
    // The clone recommends 100x100 images. Cap decoded pixels before allocation.
    if (!png.width || !png.height || png.width > 256 || png.height > 256) {
      png_image_free(&png);
      continue;
    }
    png.format = PNG_FORMAT_RGBA;
    std::vector<uint8_t> pixels(PNG_IMAGE_SIZE(png));
    if (png_image_finish_read(&png, nullptr, pixels.data(), 0, nullptr)) {
      auto texture = drawer_->CreateTexture(png.width, png.height,
          rex::ui::ImmediateTextureFilter::kLinear, false, pixels.data());
      png_image_free(&png);
      return texture;
    }
    png_image_free(&png);
  }
  return nullptr;
}

void PieceIcons::Draw(ImVec2 pos, float size, uint32_t id, std::string_view name) {
  const ImVec2 end{pos.x + size, pos.y + size};
  if (!ImGui::IsRectVisible(pos, end)) {
    return;
  }
  auto* list = ImGui::GetWindowDrawList();
  auto [cached, created] = textures_.try_emplace(id);
  if (created) {
    cached->second = Load(id);
  }
  if (const auto& texture = cached->second) {
    const float scale = size / static_cast<float>(std::max(texture->width, texture->height));
    const float width = texture->width * scale;
    const float height = texture->height * scale;
    const ImVec2 corner{pos.x + (size - width) * .5f, pos.y + (size - height) * .5f};
    list->AddImageRounded(reinterpret_cast<ImTextureID>(texture.get()), corner,
        {corner.x + width, corner.y + height}, {0, 0}, {1, 1}, IM_COL32_WHITE, 4.f);
    return;
  }

  constexpr std::array palette{
      IM_COL32(39, 91, 143, 255), IM_COL32(102, 59, 153, 255), IM_COL32(29, 107, 111, 255),
      IM_COL32(158, 85, 59, 255), IM_COL32(74, 93, 162, 255), IM_COL32(126, 60, 113, 255)};
  const auto color = id ? palette[(id ^ (id >> 3)) % palette.size()] : IM_COL32(54, 64, 89, 255);
  list->AddRectFilled(pos, end, color, id >= 1000 ? 5.f : size * .5f);
  list->AddRect(pos, end, IM_COL32(178, 216, 255, 120), id >= 1000 ? 5.f : size * .5f);
  const std::string initials = id ? Initials(name) : "+";
  const auto text = ImGui::CalcTextSize(initials.c_str());
  list->AddText({pos.x + (size - text.x) * .5f, pos.y + (size - text.y) * .5f},
                IM_COL32(240, 248, 255, 255), initials.c_str());
}

}  // namespace legodimensions::toypad
