// legodimensions - ReXGlue Recompiled Project
//
// Project-specific look for every ImGui overlay: the LEGO Dimensions blue in
// place of the SDK's inherited green theme, and an optional TrueType font.
//
// Both live here rather than in the SDK because ReXApp exposes them as hooks
// (OnConfigureStyle, OnConfigureFonts) precisely so a game can restyle the UI
// without forking the shared code.

#pragma once

struct ImFontAtlas;
struct ImGuiStyle;

namespace rex::ui {
struct Style;
}  // namespace rex::ui

namespace legodimensions::ui {

// Repaints the ImGui palette and the SDK's per-overlay colours. Called from
// ReXApp::OnConfigureStyle after the SDK defaults have been applied.
void ConfigureStyle(ImGuiStyle& imgui_style, rex::ui::Style& ui_style);

// Chooses a local or system font with Brazilian Portuguese glyph coverage for
// the shared ImGui atlas used by the achievement toast, list and other overlays.
void ConfigureFonts(ImFontAtlas* atlas);

// Arranges the F4 settings window into player-facing pages, with everything
// else under Advanced. Called once, from OnConfigureStyle, before any dialog
// can be opened.
void ConfigureSettings();

}  // namespace legodimensions::ui
