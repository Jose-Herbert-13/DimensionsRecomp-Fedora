#include "ui_theme.h"

#include <algorithm>
#include <array>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <limits>
#include <memory>
#include <string>
#include <system_error>

#include <imgui.h>
#include <rex/cvar.h>
#include <rex/filesystem.h>
#include <rex/logging.h>

#if defined(__linux__)
#include <fontconfig/fontconfig.h>
#endif

REXCVAR_DEFINE_STRING(ui_font, "FiraSans-Regular.ttf", "UI",
                      "Optional TrueType font with Portuguese glyphs. Relative paths resolve "
                      "against the executable folder. A system font is used as a fallback.")
    .lifecycle(rex::cvar::Lifecycle::kRequiresRestart);
REXCVAR_DEFINE_DOUBLE(ui_font_size, 18.0, "UI", "Size in pixels for the overlay font")
    .range(8.0, 72.0)
    .lifecycle(rex::cvar::Lifecycle::kRequiresRestart);

namespace legodimensions::ui {
namespace {

// Cover accented letters and the punctuation used in localized descriptions.
constexpr std::array<ImWchar, 33> kPortugueseGlyphs{
    0x00C0, 0x00C1, 0x00C2, 0x00C3, 0x00C7, 0x00C9, 0x00CA, 0x00CD,
    0x00D3, 0x00D4, 0x00D5, 0x00DA, 0x00DC, 0x00C8,
    0x00E0, 0x00E1, 0x00E2, 0x00E3, 0x00E7, 0x00E9, 0x00EA, 0x00ED,
    0x00F3, 0x00F4, 0x00F5, 0x00FA, 0x00FC, 0x00E8,
    0x2018, 0x2019, 0x201C, 0x201D, 0x2026,
};
constexpr ImWchar kOverlayGlyphRanges[]{
    0x0020, 0x00FF,  // Basic Latin and Latin-1.
    0x2018, 0x2019, 0x201C, 0x201D, 0x2026, 0x2026,
    0,
};

bool HasPortuguese(ImFont& font) {
  return std::all_of(kPortugueseGlyphs.begin(), kPortugueseGlyphs.end(),
                     [&](ImWchar glyph) { return font.IsGlyphInFont(glyph); });
}

ImFont* TryFont(ImFontAtlas& atlas, const std::filesystem::path& path, float size, int face = 0) {
  std::error_code error;
  const auto bytes = std::filesystem::file_size(path, error);
  if (error) {
    return nullptr;
  }
  std::ifstream file(path, std::ios::binary);
  std::array<char, 4> signature{};
  if (bytes <= 100 || bytes > std::numeric_limits<int>::max() ||
      !file.read(signature.data(), signature.size()) ||
      (signature != std::array<char, 4>{0, 1, 0, 0} &&
       signature != std::array<char, 4>{'t', 't', 'c', 'f'} &&
       signature != std::array<char, 4>{'O', 'T', 'T', 'O'} &&
       signature != std::array<char, 4>{'t', 'r', 'u', 'e'})) {
    REXLOG_WARN("Overlay font '{}' is not a readable TrueType or OpenType font", rex::path_to_utf8(path));
    return nullptr;
  }
  ImFontConfig config;
  config.FontNo = face;
  config.Flags |= ImFontFlags_NoLoadError;
  const auto path_utf8 = rex::path_to_utf8(path);
  ImFont* font = atlas.AddFontFromFileTTF(path_utf8.c_str(), size, &config, kOverlayGlyphRanges);
  if (font && HasPortuguese(*font)) {
    return font;
  }
  if (font) {
    atlas.RemoveFont(font);
  }
  REXLOG_WARN("Overlay font '{}' could not provide the Portuguese glyphs", path_utf8);
  return nullptr;
}

ImFont* LoadSystemFont(ImFontAtlas& atlas, float size) {
#if defined(__linux__)
  using Pattern = std::unique_ptr<FcPattern, decltype(&FcPatternDestroy)>;
  using Charset = std::unique_ptr<FcCharSet, decltype(&FcCharSetDestroy)>;
  const Pattern request(FcPatternCreate(), FcPatternDestroy);
  const Charset charset(FcCharSetCreate(), FcCharSetDestroy);
  if (!request || !charset) {
    return nullptr;
  }
  for (FcChar32 glyph = 0x20; glyph < 0x7F; ++glyph) {
    FcCharSetAddChar(charset.get(), glyph);
  }
  for (ImWchar glyph : kPortugueseGlyphs) {
    FcCharSetAddChar(charset.get(), glyph);
  }
  FcPatternAddString(request.get(), FC_FAMILY, reinterpret_cast<const FcChar8*>("sans-serif"));
  FcPatternAddBool(request.get(), FC_SCALABLE, FcTrue);
  FcPatternAddCharSet(request.get(), FC_CHARSET, charset.get());
  FcConfigSubstitute(nullptr, request.get(), FcMatchPattern);
  FcDefaultSubstitute(request.get());

  FcResult result;
  using FontSet = std::unique_ptr<FcFontSet, decltype(&FcFontSetDestroy)>;
  const FontSet fonts(FcFontSort(nullptr, request.get(), FcFalse, nullptr, &result), FcFontSetDestroy);
  for (int i = 0; fonts && i < fonts->nfont; ++i) {
    FcCharSet* coverage = nullptr;
    FcChar8* file = nullptr;
    int index = 0;
    auto* font = fonts->fonts[i];
    if (FcPatternGetCharSet(font, FC_CHARSET, 0, &coverage) != FcResultMatch ||
        !FcCharSetIsSubset(charset.get(), coverage) ||
        FcPatternGetString(font, FC_FILE, 0, &file) != FcResultMatch) {
      continue;
    }
    FcPatternGetInteger(font, FC_INDEX, 0, &index);
    // Fontconfig stores the collection face in the low 16 bits.
    if (auto* loaded = TryFont(atlas, rex::to_path(reinterpret_cast<const char*>(file)), size,
                               index & 0xFFFF)) {
      return loaded;
    }
  }
#elif defined(_WIN32)
  if (const char* system_root = std::getenv("WINDIR")) {
    return TryFont(atlas, rex::to_path(system_root) / "Fonts" / "segoeui.ttf", size);
  }
#else
  return TryFont(atlas, "/System/Library/Fonts/Supplemental/Arial.ttf", size);
#endif
  return nullptr;
}

}  // namespace

void ConfigureFonts(ImFontAtlas* atlas) {
  const auto size = static_cast<float>(REXCVAR_GET(ui_font_size));
  const auto& configured = REXCVAR_GET(ui_font);
  ImFont* font = nullptr;
  if (!configured.empty()) {
    auto path = rex::to_path(configured);
    if (path.is_relative()) {
      path = rex::filesystem::GetExecutableFolder() / path;
    }
    font = TryFont(*atlas, path, size);
  }
  if (!font) {
    font = LoadSystemFont(*atlas, size);
  }
  if (!font) {
    ImFontConfig defaults;
    defaults.SizePixels = size;
    font = atlas->AddFontDefault(&defaults);
  }
  if (font) {
    ImGui::GetIO().FontDefault = font;
    if (!HasPortuguese(*font)) {
      REXLOG_WARN("Overlay font lacks Portuguese glyphs; configure a Latin TrueType font in ui_font");
    }
  }
}

}  // namespace legodimensions::ui
