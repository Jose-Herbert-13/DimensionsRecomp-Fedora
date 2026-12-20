#pragma once

#include <cstdint>
#include <filesystem>
#include <functional>
#include <memory>

namespace rex {
namespace input {
class EmulatedToypad;
}
namespace ui {
class ImGuiDialog;
class ImGuiDrawer;
class ImmediateDrawer;
}
}

namespace legodimensions::toypad {
uint16_t GamepadButtonMask();
std::unique_ptr<rex::ui::ImGuiDialog> CreateOverlay(rex::ui::ImGuiDrawer* drawer,
                                                   rex::ui::ImmediateDrawer* immediate_drawer,
                                                   rex::input::EmulatedToypad* portal,
                                                   std::filesystem::path token_dir,
                                                   const bool& visible,
                                                   std::function<void()> close);
}
