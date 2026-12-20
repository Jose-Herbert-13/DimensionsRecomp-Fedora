#include "toypad_overlay.h"

#include "toypad_icons.h"

#include <algorithm>
#include <array>
#include <charconv>
#include <chrono>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <future>
#include <limits>
#include <map>
#include <string>
#include <utility>
#include <vector>

#include <imgui.h>
#include <nlohmann/json.hpp>
#include <rex/cvar.h>
#include <rex/input/input.h>
#include <rex/input/portal/emulated_toypad.h>
#include <rex/ui/imgui_dialog.h>

REXCVAR_DEFINE_STRING(toypad_gamepad_button, "off", "Toypad",
                      "Physical controller shortcut for the Toy Pad")
    .allowed({"off", "back", "start", "left_thumb", "right_thumb", "thumbs",
              "left_shoulder", "right_shoulder", "shoulders", "a", "b", "x", "y",
              "up", "down", "left", "right"});

namespace legodimensions::toypad {
namespace {

using rex::input::EmulatedToypad;
struct Piece {
  std::string name;
  std::string world;
  std::string abilities;
  std::string search;
  bool initial = true;
};
using Catalog = std::map<uint32_t, Piece>;
constexpr std::array<uint32_t, 5> kStarter{1, 2, 3, 1006, 0};
constexpr std::array<uint8_t, 7> kZones{2, 2, 2, 1, 3, 3, 3};

Catalog LoadCatalog() {
  Catalog catalog{{0, {"Disco vazio", "", "", "Disco vazio"}},
                  {1, {"Batman", "DC Comics", "", "Batman DC Comics"}},
                  {2, {"Gandalf", "The Lord of the Rings", "", "Gandalf The Lord of the Rings"}},
                  {3, {"Wyldstyle", "The LEGO Movie", "", "Wyldstyle The LEGO Movie"}},
                  {1006, {"Batmóvel", "DC Comics", "", "Batmóvel Batmovel Batmobile DC Comics"}},
                  {45, {"Arqueiro Verde", "DC Comics", "", "Arqueiro Verde Green Arrow DC Comics"}},
                  {46, {"Supergirl", "DC Comics", "", "Supergirl DC Comics"}}};
  auto folder = std::filesystem::path{};
  if (const auto* source = std::getenv("DIMENSIONS_TOYPAD_CATALOG"); source && *source) {
    folder = source;
  } else if (const auto* data = std::getenv("XDG_DATA_HOME"); data && *data) {
    folder = std::filesystem::path(data) / "dimensions-recompiled/toypad-catalog";
  } else if (const auto* home = std::getenv("HOME"); home && *home) {
    folder = std::filesystem::path(home) / ".local/share/dimensions-recompiled/toypad-catalog";
  }
  if (folder.empty()) {
    return catalog;
  }
  for (const auto* filename : {"charactermap.json", "tokenmap.json"}) {
    std::ifstream file(folder / filename);
    if (!file) {
      continue;
    }
    const auto rows = nlohmann::json::parse(file, nullptr, false);
    if (!rows.is_array()) {
      continue;
    }
    for (const auto& row : rows) {
      if (!row.is_object() || !row.contains("id") || !row["id"].is_number_unsigned() ||
          !row.contains("name") || !row["name"].is_string()) {
        continue;
      }
      const auto id = row["id"].get<uint64_t>();
      if (id > std::numeric_limits<uint32_t>::max()) {
        continue;
      }
      const auto& name = row["name"].get_ref<const std::string&>();
      auto& piece = catalog[static_cast<uint32_t>(id)];
      // Some catalog entries have inconsistent rebuild numbers. The asterisk
      // marks alternate models, while the unmarked name is the starter piece.
      piece.initial = !name.starts_with("* ") && name != "Unknown";
      if (piece.name.empty()) {
        piece.name = name.starts_with("* ") ? name.substr(2) : name;
      }
      if (auto field = row.find("world"); field != row.end() && field->is_string()) {
        piece.world = field->get<std::string>();
      }
      if (auto field = row.find("abilities"); field != row.end() && field->is_string()) {
        piece.abilities = field->get<std::string>();
      }
      piece.search += " " + name + " " + piece.name + " " + piece.world + " " + piece.abilities;
    }
  }
  return catalog;
}


class Overlay final : public rex::ui::ImGuiDialog {
 public:
  Overlay(rex::ui::ImGuiDrawer* drawer, rex::ui::ImmediateDrawer* immediate_drawer,
          EmulatedToypad* portal, std::filesystem::path token_dir, const bool& visible,
          std::function<void()> close)
      : ImGuiDialog(drawer), portal_(portal), visible_(visible), close_(std::move(close)),
        catalog_(LoadCatalog()),
        token_dir_(std::move(token_dir)), icons_(immediate_drawer) {
    for (const auto& [id, piece] : catalog_) {
      if (piece.initial && std::find(kStarter.begin(), kStarter.end(), id) == kStarter.end()) {
        catalog_order_.push_back(id);
      }
    }
    std::sort(catalog_order_.begin(), catalog_order_.end(), [this](uint32_t a, uint32_t b) {
      return catalog_.at(a).name < catalog_.at(b).name;
    });
    catalog_order_.insert(catalog_order_.begin(), kStarter.begin(), kStarter.end());
  }

 private:
  void OnDraw(ImGuiIO& io) override {
    if (!visible_) {
      return;
    }
    ImGui::SetNextWindowSize({std::min(840.f, io.DisplaySize.x * .94f),
                              std::min(460.f, io.DisplaySize.y * .88f)}, ImGuiCond_FirstUseEver);
    ImGui::PushStyleVar(ImGuiStyleVar_WindowRounding, 10.f);
    ImGui::PushStyleVar(ImGuiStyleVar_FrameRounding, 6.f);
    bool open = true;
    if (ImGui::Begin("Toy Pad Dimensions", &open, ImGuiWindowFlags_NoCollapse)) {
      const auto shortcut = rex::cvar::GetFlagByName("bind_toypad");
      if (!shortcut.empty()) {
        ImGui::TextDisabled("%s abre ou fecha o painel", shortcut.c_str());
      } else if (GamepadButtonMask()) {
        ImGui::TextDisabled("Use o atalho do controle para fechar.");
      }
      if (portal_) {
        DrawPortal();
      } else {
        ImGui::TextUnformatted("O Toy Pad virtual está indisponível.");
      }
    }
    ImGui::End();
    ImGui::PopStyleVar(2);
    if (!open) {
      close_();
    }
  }

  std::string Name(std::optional<uint32_t> id) const {
    if (!id) {
      return "Vazio";
    }
    auto found = catalog_.find(*id);
    return found == catalog_.end() ? "Peça " + std::to_string(*id) : found->second.name;
  }

  void Move(uint8_t from, uint8_t to) {
    if (from != to && !pending_.valid()) {
      // Let the game receive pickup and placement with the same delay as hardware.
      pending_ = std::async(std::launch::async, [portal = portal_, from, to] {
        return portal->MoveOverlayFigure(from, to);
      });
    }
  }

  void RefreshTokens() {
    const auto now = std::chrono::steady_clock::now();
    if (now < next_token_scan_) {
      return;
    }
    next_token_scan_ = now + std::chrono::seconds(1);
    saved_models_.clear();
    recorded_.clear();
    std::error_code error;
    std::filesystem::directory_iterator file(token_dir_, error), end;
    for (; !error && file != end; file.increment(error)) {
      const auto& path = file->path();
      if (path.extension() != ".tag") {
        continue;
      }
      const auto stem = path.stem().string();
      const auto split = stem.find('-');
      if (split == std::string::npos) {
        continue;
      }
      uint32_t number = 0;
      const char* last = stem.data() + stem.size();
      const auto result = std::from_chars(stem.data() + split + 1, last, number);
      if (result.ec != std::errc{} || result.ptr != last) {
        continue;
      }
      if (stem.starts_with("blank-") && number < 0x7FFFFFFFu) {
        next_blank_ = std::max(next_blank_, number + 1);
        if (const auto model = EmulatedToypad::ReadOverlayTokenModel(path.string());
            model && *model >= 1000) {
          recorded_.push_back({number, *model, path.string()});
        }
      } else if (stem.starts_with("vehicle-")) {
        if (const auto model = EmulatedToypad::ReadOverlayTokenModel(path.string())) {
          saved_models_[number] = *model;
        }
      }
    }
  }

  void Place(const EmulatedToypad::OverlaySnapshot& state, uint32_t id, uint8_t index) {
    if (id > 0 && id < 1000) {
      const auto existing = std::find(state.figures.begin(), state.figures.end(), id);
      if (existing != state.figures.end()) {
        Move(static_cast<uint8_t>(existing - state.figures.begin()), index);
      } else {
        portal_->SetOverlayFigure(index, id);
      }
      return;
    }

    std::error_code error;
    std::filesystem::create_directories(token_dir_, error);
    if (error || (!id && next_blank_ >= 0x80000000u)) {
      token_error_ = true;
      return;
    }
    const auto number = id ? id : next_blank_++;
    const auto token = token_dir_ / ((id ? "vehicle-" : "blank-") + std::to_string(number) + ".tag");
    PlaceToken(index, id, token.string(), id ? id : (0x80000000u | number));
  }

  void PlaceToken(uint8_t index, uint32_t id, std::string path, uint32_t serial) {
    token_error_ = false;
    if (const auto existing = portal_->FindOverlayToken(path)) {
      Move(*existing, index);
    } else {
      token_error_ = !portal_->SetOverlayFigure(index, id, std::move(path), serial);
    }
  }

  struct Recorded {
    uint32_t number;
    uint32_t model;
    std::string path;
  };

  void DrawPortal() {
    using namespace std::chrono_literals;
    if (pending_.valid() && pending_.wait_for(0ms) == std::future_status::ready) {
      pending_.get();
    }
    RefreshTokens();
    const auto state = portal_->ReadOverlaySnapshot();
    ImGui::BeginDisabled(pending_.valid());
    if (ImGui::BeginTable("painel", 2, ImGuiTableFlags_Resizable)) {
      ImGui::TableSetupColumn("Catálogo", ImGuiTableColumnFlags_WidthStretch, .95f);
      ImGui::TableSetupColumn("Portal", ImGuiTableColumnFlags_WidthStretch, 1.4f);
      ImGui::TableNextColumn();
      DrawCatalog(state);
      ImGui::TableNextColumn();
      DrawDiscs(state);
      ImGui::EndTable();
    }
    ImGui::EndDisabled();
  }

  void DrawDiscs(const EmulatedToypad::OverlaySnapshot& state) {
    ImGui::TextUnformatted("Portal");
    ImGui::TextDisabled("Arraste entre os discos. Solte fora do portal para retirar.");
    const auto board = ImGui::GetCursorScreenPos();
    const float width = ImGui::GetContentRegionAvail().x;
    const float cell = (width - 24.f) / 5.f;
    const float height = 162.f;
    const ImVec2 end{board.x + width, board.y + height};
    auto* draw = ImGui::GetWindowDrawList();
    draw->AddRectFilled(board, end, IM_COL32(14, 25, 46, 255), 12.f);
    draw->AddRect(board, end, IM_COL32(69, 93, 137, 255), 12.f);

    constexpr std::array<const char*, 3> labels{"Esquerda", "Centro", "Direita"};
    for (size_t i = 0; i < labels.size(); ++i) {
      const float middle = board.x + 12.f + (0.5f + 2.f * i) * cell;
      const float label_width = ImGui::CalcTextSize(labels[i]).x;
      draw->AddText({middle - label_width * .5f, board.y + 9.f},
                    IM_COL32(200, 225, 250, 255), labels[i]);
    }

    // Match the reference portal: three upper discs and two lower discs on each wing.
    constexpr std::array<ImVec2, 7> layout{{{0, 0}, {0, 1}, {1, 1}, {2, 0},
                                           {4, 0}, {3, 1}, {4, 1}}};
    for (uint8_t index = 0; index < layout.size(); ++index) {
      ImGui::SetCursorScreenPos({board.x + 16.f + layout[index].x * cell,
                                 board.y + 28.f + layout[index].y * 65.f});
      DrawSlot(state, index, cell - 8.f);
    }
    ImGui::SetCursorScreenPos(board);
    ImGui::Dummy({width, height});

    // A release in the gaps of the board is a canceled move. A release on
    // the surrounding area returns a mounted piece to the toy box.
    if (const auto* payload = ImGui::GetDragDropPayload();
        payload && payload->IsDataType("DIMENSIONS_SLOT") &&
        ImGui::IsMouseReleased(ImGuiMouseButton_Left) && ImGui::IsMousePosValid() &&
        !ImGui::IsMouseHoveringRect(board, end, false)) {
      portal_->SetOverlayFigure(*static_cast<const uint8_t*>(payload->Data), std::nullopt);
    }
    auto& io = ImGui::GetIO();
    if (ImGui::IsWindowFocused(ImGuiFocusedFlags_RootAndChildWindows) &&
        !io.WantTextInput && !pending_.valid()) {
      for (const auto [key, pad] : std::array{
               std::pair{ImGuiKey_A, uint8_t{2}}, std::pair{ImGuiKey_S, uint8_t{1}},
               std::pair{ImGuiKey_D, uint8_t{3}}}) {
        if (ImGui::IsKeyPressed(key, false)) {
          auto first = std::find(kZones.begin(), kZones.end(), pad);
          selected_ = static_cast<uint8_t>(first - kZones.begin());
          for (uint8_t i = selected_; i < kZones.size() && kZones[i] == pad; ++i) {
            if (!state.figures[i]) {
              selected_ = i;
              break;
            }
          }
        }
      }
      for (size_t i = 0; i < kStarter.size(); ++i) {
        if (ImGui::IsKeyPressed(static_cast<ImGuiKey>(ImGuiKey_1 + i), false)) {
          Place(state, kStarter[i], selected_);
          break;
        }
      }
    }
    ImGui::Text("Disco %u  |  %s", selected_ + 1u, Name(state.figures[selected_]).c_str());
    ImGui::TextDisabled("A / S / D escolhem a área");
    ImGui::TextDisabled("1-5 colocam o kit inicial");
    if (token_error_) {
      ImGui::TextWrapped("Não foi possível ler ou gravar este token.");
    }
  }

  void DrawCatalog(const EmulatedToypad::OverlaySnapshot& state) {
    ImGui::TextUnformatted("Caixa de brinquedos");
    ImGui::SetNextItemWidth(-1);
    if (ImGui::InputTextWithHint("##busca", "Nome, mundo ou habilidade", filter_.InputBuf,
                                 IM_ARRAYSIZE(filter_.InputBuf))) {
      filter_.Build();
    }
    ImGui::SetNextItemWidth(-1);
    constexpr const char* types[] = {"Todas as peças", "Personagens", "Veículos e gadgets",
                                     "Discos gravados"};
    ImGui::Combo("##tipo", &category_, types, IM_ARRAYSIZE(types));
    if (ImGui::BeginChild("pecas", {0, 0}, ImGuiChildFlags_Borders)) {
      bool found = false;
      for (uint32_t id : catalog_order_) {
        const auto& piece = catalog_.at(id);
        const auto category = !id ? 0 : id < 1000 ? 1 : 2;
        const auto it = saved_models_.find(id);
        const auto shown = it == saved_models_.end() ? id : it->second;
        const auto current = catalog_.find(shown);
        const auto& details = current == catalog_.end() ? piece : current->second;
        if ((category_ && category != category_) ||
            !(filter_.PassFilter(piece.search.c_str()) || filter_.PassFilter(details.search.c_str()))) {
          continue;
        }
        found = true;
        ImGui::PushID(static_cast<int>(id));
        const auto label = Name(shown);
        if (CatalogRow(shown, label)) {
          Place(state, id, selected_);
        }
        if (ImGui::IsItemHovered(ImGuiHoveredFlags_DelayNormal)) {
          ImGui::BeginTooltip();
          ImGui::TextUnformatted(label.c_str());
          if (id != shown) {
            ImGui::TextDisabled("Veio de %s", piece.name.c_str());
          }
          if (!details.world.empty()) {
            ImGui::TextDisabled("%s", details.world.c_str());
          }
          if (!details.abilities.empty()) {
            ImGui::PushTextWrapPos(300.f);
            ImGui::TextUnformatted(details.abilities.c_str());
            ImGui::PopTextWrapPos();
          }
          ImGui::EndTooltip();
        }
        if (ImGui::BeginDragDropSource()) {
          ImGui::SetDragDropPayload("DIMENSIONS_PIECE", &id, sizeof(id));
          ImGui::TextUnformatted(label.c_str());
          ImGui::EndDragDropSource();
        }
        ImGui::PopID();
      }
      if (category_ == 0 || category_ == 3) {
        ImGui::PushID("gravados");
        for (const auto& token : recorded_) {
          const auto label = Name(token.model);
          if (!filter_.PassFilter(label.c_str())) {
            continue;
          }
          found = true;
          ImGui::PushID(static_cast<int>(token.number));
          if (CatalogRow(token.model, label + "  [Disco gravado]")) {
            PlaceToken(selected_, 0, token.path, 0x80000000u | token.number);
          }
          if (ImGui::BeginDragDropSource()) {
            ImGui::SetDragDropPayload("DIMENSIONS_RECORDED", &token.number, sizeof(token.number));
            ImGui::TextUnformatted(label.c_str());
            ImGui::EndDragDropSource();
          }
          ImGui::PopID();
        }
        ImGui::PopID();
      }
      if (!found) {
        ImGui::TextDisabled("Nenhuma peça encontrada.");
      }
    }
    ImGui::EndChild();
  }

  bool CatalogRow(uint32_t model, const std::string& label) {
    const bool clicked = ImGui::Selectable("##peca", false, 0, {0, 36});
    const auto min = ImGui::GetItemRectMin();
    const auto max = ImGui::GetItemRectMax();
    auto* draw = ImGui::GetWindowDrawList();
    draw->PushClipRect(min, max, true);
    icons_.Draw({min.x + 5.f, min.y + 4.f}, 28.f, model, label);
    draw->AddText({min.x + 42.f, min.y + (36.f - ImGui::GetFontSize()) * .5f},
                  ImGui::GetColorU32(ImGuiCol_Text), label.c_str());
    draw->PopClipRect();
    return clicked;
  }

  void DrawSlot(const EmulatedToypad::OverlaySnapshot& state, uint8_t index, float width) {
    ImGui::PushID(index);
    const auto& light = state.lights[kZones[index] - 1];
    const bool selected = selected_ == index;
    ImGui::PushStyleColor(ImGuiCol_Button,
        ImVec4{0.13f + light.r / 540.f, 0.18f + light.g / 540.f, 0.29f + light.b / 540.f, 1.f});
    ImGui::PushStyleColor(ImGuiCol_Border, selected ? ImVec4{1.f, .82f, .38f, 1.f}
                                                   : ImVec4{.36f, .47f, .68f, 1.f});
    ImGui::PushStyleVar(ImGuiStyleVar_FrameBorderSize, selected ? 2.f : 1.f);
    ImGui::PushStyleVar(ImGuiStyleVar_FrameRounding, 15.f);
    const std::string caption = Name(state.figures[index]);
    if (ImGui::Button("###slot", {width, 58.f})) {
      selected_ = index;
    }
    const auto min = ImGui::GetItemRectMin();
    const auto max = ImGui::GetItemRectMax();
    const float mid = (min.x + max.x) * .5f;
    auto* draw = ImGui::GetWindowDrawList();
    draw->PushClipRect({min.x + 4.f, min.y}, {max.x - 4.f, max.y}, true);
    if (state.figures[index]) {
      icons_.Draw({mid - 15.f, min.y + 5.f}, 30.f, *state.figures[index], caption);
    }
    const auto text_width = ImGui::CalcTextSize(caption.c_str()).x;
    draw->AddText({std::max(mid - text_width * .5f, min.x + 4.f),
                   min.y + (state.figures[index] ? 42.f : 23.f)},
                  ImGui::GetColorU32(ImGuiCol_Text), caption.c_str());
    draw->PopClipRect();
    ImGui::PopStyleVar(2);
    ImGui::PopStyleColor(2);
    if (ImGui::IsItemHovered()) {
      ImGui::SetTooltip("%s", caption.c_str());
    }
    if (state.figures[index] && ImGui::BeginDragDropSource()) {
      ImGui::SetDragDropPayload("DIMENSIONS_SLOT", &index, sizeof(index));
      ImGui::TextUnformatted(caption.c_str());
      ImGui::EndDragDropSource();
    }
    if (ImGui::BeginDragDropTarget()) {
      if (const auto* payload = ImGui::AcceptDragDropPayload("DIMENSIONS_SLOT")) {
        Move(*static_cast<const uint8_t*>(payload->Data), index);
        selected_ = index;
      }
      if (const auto* payload = ImGui::AcceptDragDropPayload("DIMENSIONS_PIECE")) {
        Place(state, *static_cast<const uint32_t*>(payload->Data), index);
        selected_ = index;
      }
      if (const auto* payload = ImGui::AcceptDragDropPayload("DIMENSIONS_RECORDED")) {
        const auto number = *static_cast<const uint32_t*>(payload->Data);
        const auto item = std::find_if(recorded_.begin(), recorded_.end(),
                                      [number](const auto& token) { return token.number == number; });
        if (item != recorded_.end()) {
          PlaceToken(index, 0, item->path, 0x80000000u | number);
          selected_ = index;
        }
      }
      ImGui::EndDragDropTarget();
    }
    ImGui::PopID();
  }

  EmulatedToypad* portal_;
  const bool& visible_;
  std::function<void()> close_;
  Catalog catalog_;
  std::filesystem::path token_dir_;
  PieceIcons icons_;
  std::vector<Recorded> recorded_;
  std::map<uint32_t, uint32_t> saved_models_;
  std::chrono::steady_clock::time_point next_token_scan_{};
  uint32_t next_blank_ = 1;
  bool token_error_ = false;
  std::vector<uint32_t> catalog_order_;
  int category_ = 0;
  ImGuiTextFilter filter_;
  uint8_t selected_ = 0;
  std::future<bool> pending_;
};

}  // namespace

uint16_t GamepadButtonMask() {
  using namespace rex::input;
  constexpr std::pair<std::string_view, uint16_t> buttons[] = {
      {"back", X_INPUT_GAMEPAD_BACK}, {"start", X_INPUT_GAMEPAD_START},
      {"left_thumb", X_INPUT_GAMEPAD_LEFT_THUMB}, {"right_thumb", X_INPUT_GAMEPAD_RIGHT_THUMB},
      {"thumbs", X_INPUT_GAMEPAD_LEFT_THUMB | X_INPUT_GAMEPAD_RIGHT_THUMB},
      {"left_shoulder", X_INPUT_GAMEPAD_LEFT_SHOULDER},
      {"right_shoulder", X_INPUT_GAMEPAD_RIGHT_SHOULDER},
      {"shoulders", X_INPUT_GAMEPAD_LEFT_SHOULDER | X_INPUT_GAMEPAD_RIGHT_SHOULDER},
      {"a", X_INPUT_GAMEPAD_A}, {"b", X_INPUT_GAMEPAD_B}, {"x", X_INPUT_GAMEPAD_X},
      {"y", X_INPUT_GAMEPAD_Y}, {"up", X_INPUT_GAMEPAD_DPAD_UP},
      {"down", X_INPUT_GAMEPAD_DPAD_DOWN}, {"left", X_INPUT_GAMEPAD_DPAD_LEFT},
      {"right", X_INPUT_GAMEPAD_DPAD_RIGHT}};
  const auto& key = REXCVAR_GET(toypad_gamepad_button);
  const auto item = std::find_if(std::begin(buttons), std::end(buttons),
                                 [&key](const auto& entry) { return entry.first == key; });
  return item == std::end(buttons) ? 0 : item->second;
}

std::unique_ptr<rex::ui::ImGuiDialog> CreateOverlay(rex::ui::ImGuiDrawer* drawer,
                                                   rex::ui::ImmediateDrawer* immediate_drawer,
                                                   EmulatedToypad* portal,
                                                   std::filesystem::path token_dir,
                                                   const bool& visible,
                                                   std::function<void()> close) {
  return std::make_unique<Overlay>(drawer, immediate_drawer, portal, std::move(token_dir), visible,
                                   std::move(close));
}

}  // namespace legodimensions::toypad
