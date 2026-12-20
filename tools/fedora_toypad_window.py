"""GTK panel for the local Dimensions Toy Pad."""

from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import unicodedata

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, GObject, Gtk, Pango


# Keep the native slot IDs while matching the two rows of the reference panel.
REGIONS = {2: (0, 1, 2), 1: (3,), 3: (4, 5, 6)}
POSITIONS = ((0, 1), (0, 2), (1, 2), (2, 1), (4, 1), (3, 2), (4, 2))
STYLE = b"""
window.toy-window { background: #0d1425; color: #eef3ff; }
.toy-header { color: #f9fbff; font-size: 30px; font-weight: 850; }
.toy-dim, .toy-status { color: #bac7de; }
.toy-online { color: #7ee8c3; }
.toy-board, .toy-library { background: #151e33; border: 1px solid #364460;
  border-radius: 18px; padding: 15px; }
.toy-pad-title { color: #ccd6ed; font-size: 12px; font-weight: 750; }
.toy-slot { background: #212d47; color: #f5f8ff; border: 2px solid #586d98;
  border-radius: 50%; padding: 0; min-width: 74px; min-height: 74px; }
.toy-slot:hover { background: #2f4265; }
.toy-slot.active { border-color: #ffd56e; background: #293b58; }
.toy-slot.filled { background: #263859; }
.toy-slot.filled.active { background: #364664; }
.toy-slot-name { font-size: 10px; font-weight: 650; }
.toy-slot-symbol { font-size: 18px; font-weight: 850; color: #cfddf9; }
.toy-library list { background: transparent; color: #edf3ff; }
.toy-library row { border-radius: 10px; }
.toy-library row:selected { background: #334469; }
.toy-token { background: #344c71; color: #e5f7ff; font-weight: 800; border-radius: 20px;
  min-width: 38px; min-height: 38px; }
.toy-token.vehicle { background: #493968; color: #f0dcff; }
.toy-piece-name { font-weight: 750; }
.toy-section { color: #f5f7ff; font-size: 17px; font-weight: 760; }
.toy-library searchentry, .toy-library entry { background: #263552; color: #edf3ff;
  border: 1px solid #465d81; }
.toy-library searchentry text { color: #edf3ff; }
.toy-library dropdown button, .toy-remove { background: #23314c; color: #e6efff;
  border: 1px solid #526a93; border-radius: 9px; }
.toy-remove:hover { background: #354b74; }
.toy-return { border: 1px dashed #6279a3; border-radius: 9px; padding: 8px;
  color: #d3def4; }
.toy-return:drop(active) { background: #273e60; border-color: #8ddfff; }
.toy-return label { font-size: 12px; }
"""


@dataclass(frozen=True)
class Piece:
    name: str
    world: str
    alias: str = ""
    abilities: str = ""


def initials(name):
    return "".join(word[0].upper() for word in name.lstrip("* ").split()[:2])


def normalized(text):
    return "".join(ch for ch in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(ch))


def catalog(figures):
    items = {value: Piece(name, "Kit inicial") for _, name, value in figures}
    data = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
    folder = data / "dimensions-recompiled/toypad-catalog"
    if not folder.is_dir():
        folder = Path(__file__).resolve().parents[1] / "local_assets/toypad-catalog"
    for filename in ("charactermap.json", "tokenmap.json"):
        try:
            records = json.loads((folder / filename).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for record in records if isinstance(records, list) else ():
            if not isinstance(record, dict):
                continue
            figure_id, name = record.get("id"), record.get("name")
            if type(figure_id) is int and 0 <= figure_id <= 0xFFFFFFFF and isinstance(name, str):
                world = record.get("world", "")
                aliases = {45: "Arqueiro Verde", 46: "Supergirl"}
                default_name = items.get(figure_id, Piece(name, "")).name
                items[figure_id] = Piece(aliases.get(figure_id, default_name), str(world), name,
                                        str(record.get("abilities", "")))
    return items


def label(text, css=None):
    widget = Gtk.Label(label=text, xalign=0)
    if css:
        widget.add_css_class(css)
    return widget


def run(figures, pad_labels, load_tag, send, read_lights):
    app = Gtk.Application(application_id="io.github.dimensionsrecompiled.ToyPad")

    def activate(application):
        if window := application.get_active_window():
            window.present()
            return
        provider = Gtk.CssProvider()
        provider.load_from_data(STYLE)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                                   Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
        theme.add_search_path(str(Path(__file__).with_name("assets")))
        window = Gtk.ApplicationWindow(application=application, title="Toy Pad Dimensions",
                                       default_width=860, default_height=550,
                                       icon_name="dimensions-portal")
        window.add_css_class("toy-window")
        frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_top=20,
                        margin_bottom=18, margin_start=22, margin_end=22)
        window.set_child(frame)
        heading = Gtk.Box(spacing=14)
        title = label("Toy Pad Dimensions", "toy-header")
        title.set_hexpand(True)
        heading.append(title)
        connection = label("Conectando…", "toy-status")
        heading.append(connection)
        frame.append(heading)

        content = Gtk.Box(spacing=14, vexpand=True)
        frame.append(content)
        library = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9, vexpand=True,
                          width_request=288)
        library.add_css_class("toy-library")
        library.append(label("Caixa de brinquedos", "toy-section"))
        search = Gtk.SearchEntry(placeholder_text="Nome, mundo ou habilidade")
        library.append(search)
        kinds = Gtk.DropDown.new_from_strings(["Todas as peças", "Personagens", "Veículos", "Disco vazio"])
        library.append(kinds)
        results = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        empty = label("Nenhuma peça encontrada.", "toy-dim")
        empty.set_margin_top(10)
        results.set_placeholder(empty)
        scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER,
                                    min_content_height=230)
        scroll.set_child(results)
        library.append(scroll)
        return_area = Gtk.Box(halign=Gtk.Align.FILL)
        return_area.add_css_class("toy-return")
        return_note = Gtk.Label(label="Solte aqui para tirar do portal", hexpand=True)
        return_area.append(return_note)
        library.append(return_area)
        content.append(library)

        board = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, hexpand=True)
        board.add_css_class("toy-board")
        board.append(label("Toy Pad", "toy-section"))
        hint = label("Arraste uma peça ou selecione um disco e dê dois cliques no catálogo.", "toy-dim")
        hint.set_wrap(True)
        board.append(hint)
        content.append(board)

        status = label("A / S / D escolhem o lado   ·   1–5 colocam as peças iniciais", "toy-status")
        status.set_wrap(True)
        frame.append(status)

        items = catalog(figures)
        occupied = {}
        lights = {}
        slots = {}
        selected = 0
        missed_polls = 0

        def refresh():
            for index, (button, symbol, name) in slots.items():
                figure = occupied.get(index)
                button.remove_css_class("active")
                button.remove_css_class("filled")
                if index == selected:
                    button.add_css_class("active")
                if figure is None:
                    symbol.set_text("+")
                    name.set_text(f"Disco {index + 1}")
                    button.set_tooltip_text(f"{pad_labels[slot_pad[index]]} · disco {index + 1}")
                    continue
                button.add_css_class("filled")
                piece = items[figure]
                symbol.set_text(initials(piece.name))
                name.set_text(piece.name)
                button.set_tooltip_text(f"{piece.name} · {pad_labels[slot_pad[index]]}")

        slot_pad = {index: pad for pad, indices in REGIONS.items() for index in indices}

        def select(index):
            nonlocal selected
            selected = index
            refresh()

        def place(figure, index):
            pad = slot_pad[index]
            old = next((slot for slot, value in occupied.items() if value == figure), None)
            try:
                if old == index:
                    status.set_text(f"{items[figure].name} já está nesse disco.")
                else:
                    if old is None:
                        load_tag(index, pad, figure)
                    else:
                        # MOVE preserves the tag contents written by the game.
                        send(bytes((3, pad, index, slot_pad[old], old)))
                        del occupied[old]
                    occupied[index] = figure
                    status.set_text(f"{items[figure].name} no portal · {pad_labels[pad]}")
            except (OSError, ValueError):
                status.set_text("Abra o jogo ou confira a conexão do Toy Pad.")
                return False
            select(index)
            return True

        def remove(index):
            try:
                send(bytes((2, slot_pad[index], index, 0, 0)))
            except (OSError, ValueError):
                status.set_text("O Toy Pad está desconectado.")
                return False
            figure = occupied.pop(index, None)
            if figure is None:
                status.set_text(f"Disco {index + 1} liberado.")
            else:
                status.set_text(f"{items[figure].name} voltou para a caixa de brinquedos.")
            refresh()
            return True

        grid = Gtk.Grid(column_homogeneous=True, column_spacing=1, row_spacing=14,
                        halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        surface = Gtk.Overlay(vexpand=True, child=Gtk.DrawingArea(content_width=400, content_height=238))
        lighting = surface.get_child()

        def draw_lights(_widget, cr, width, height):
            # Broad light zones sit beneath the clickable discs.
            for pad, offset, span in ((2, .25, .225), (3, .75, .225), (1, .5, .107)):
                color = lights.get(pad, (93, 128, 185))
                cr.save()
                cr.translate(width * offset, height * (.44 if pad == 1 else .60))
                cr.scale(width * span, height * (.31 if pad == 1 else .34))
                cr.arc(0, 0, 1, 0, math.tau)
                rgb = tuple(value / 255 for value in color)
                cr.set_source_rgba(*rgb, .23)
                cr.fill_preserve()
                cr.set_line_width(.018)
                cr.set_source_rgba(*rgb, .85)
                cr.stroke()
                cr.restore()

        lighting.set_draw_func(draw_lights)
        surface.add_overlay(grid)
        surface.set_measure_overlay(grid, True)
        board.append(surface)
        for pad, col, span in ((2, 0, 2), (1, 2, 1), (3, 3, 2)):
            zone = Gtk.Label(label=pad_labels[pad])
            zone.add_css_class("toy-pad-title")
            grid.attach(zone, col, 0, span, 1)

        for index, (col, row) in enumerate(POSITIONS):
            side = slot_pad[index]
            slot = Gtk.Button(tooltip_text=f"{pad_labels[side]} · disco {index + 1}")
            slot.add_css_class("toy-slot")
            face = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER,
                           halign=Gtk.Align.CENTER)
            symbol = Gtk.Label()
            symbol.add_css_class("toy-slot-symbol")
            name = Gtk.Label(ellipsize=Pango.EllipsizeMode.END, max_width_chars=8)
            name.add_css_class("toy-slot-name")
            face.append(symbol)
            face.append(name)
            slot.set_child(face)
            slot.connect("clicked", lambda _, i=index: select(i))
            drop = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.COPY)

            def on_drop(_target, value, _x, _y, destination):
                if value.startswith("pad:"):
                    figure = occupied.get(int(value[4:])) if value[4:].isdigit() else None
                else:
                    figure = int(value) if value.isdecimal() else None
                return figure in items and place(figure, destination)

            drop.connect("drop", on_drop, index)
            slot.add_controller(drop)
            drag = Gtk.DragSource(actions=Gdk.DragAction.COPY)
            drag.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)

            def prepare_slot_drag(_source, _x, _y, origin):
                if origin in occupied:
                    return Gdk.ContentProvider.new_for_value(f"pad:{origin}")
                return None

            drag.connect("prepare", prepare_slot_drag, index)
            slot.add_controller(drag)
            slots[index] = (slot, symbol, name)
            grid.attach(slot, col, row, 1, 1)

        def return_piece(_target, value, _x, _y):
            if not value.startswith("pad:") or not value[4:].isdigit():
                return False
            index = int(value[4:])
            return index in occupied and remove(index)

        drop = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.COPY)
        drop.connect("drop", return_piece)
        return_area.add_controller(drop)

        actions = Gtk.Box(spacing=9)
        keyboard = label("A · S · D   /   1–5", "toy-dim")
        keyboard.set_hexpand(True)
        actions.append(keyboard)
        remove_button = Gtk.Button(label="Retirar peça · Del")
        remove_button.add_css_class("toy-remove")
        remove_button.connect("clicked", lambda _: remove(selected))
        actions.append(remove_button)
        board.append(actions)

        quick = [item[2] for item in figures]
        for figure in quick + sorted((key for key in items if key not in quick),
                                     key=lambda key: normalized(items[key].name)):
            piece = items[figure]
            row = Gtk.ListBoxRow()
            row.figure = figure
            row.kind = 3 if not figure else 2 if figure >= 1000 else 1
            row.search_text = normalized(
                f"{piece.name} {piece.world} {piece.alias} {piece.abilities} {figure}")
            if piece.abilities:
                row.set_tooltip_text(piece.abilities.replace(",", " · "))
            tile = Gtk.Box(spacing=9, margin_start=5, margin_end=5, margin_top=5, margin_bottom=5)
            badge = Gtk.Label(label=initials(piece.name))
            badge.add_css_class("toy-token")
            if row.kind == 2:
                badge.add_css_class("vehicle")
            tile.append(badge)
            text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
            for caption, style in ((piece.name, "toy-piece-name"), (piece.world, "toy-dim")):
                detail = label(caption, style)
                detail.set_ellipsize(Pango.EllipsizeMode.END)
                detail.set_max_width_chars(24)
                text.append(detail)
            tile.append(text)
            row.set_child(tile)
            drag = Gtk.DragSource(actions=Gdk.DragAction.COPY)
            drag.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
            drag.connect("prepare", lambda _s, _x, _y, i=figure: Gdk.ContentProvider.new_for_value(str(i)))
            tile.add_controller(drag)
            results.append(row)

        def filter_row(row):
            kind = kinds.get_selected()
            return (kind in (0, row.kind) and
                    all(term in row.search_text for term in normalized(search.get_text()).split()))

        results.set_filter_func(filter_row)
        search.connect("search-changed", lambda _: results.invalidate_filter())
        kinds.connect("notify::selected", lambda *_: results.invalidate_filter())
        results.connect("row-activated", lambda _, row: place(row.figure, selected))

        def on_key(_controller, key, _code, state):
            key_name = (Gdk.keyval_name(key) or "").lower()
            if key_name == "f" and state & Gdk.ModifierType.CONTROL_MASK:
                search.grab_focus()
                return True
            focus = window.get_focus()
            if focus is search or (focus and focus.is_ancestor(search)):
                if key_name == "escape":
                    slots[selected][0].grab_focus()
                    return True
                return False
            if key_name in ("a", "s", "d"):
                indices = REGIONS[(2, 1, 3)["asd".index(key_name)]]
                select(next((i for i in indices if i not in occupied), indices[0]))
            elif key_name in ("1", "2", "3", "4", "5"):
                place(quick[int(key_name) - 1], selected)
            elif key_name == "delete":
                remove(selected)
            else:
                return False
            return True

        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", on_key)
        window.add_controller(keys)

        def poll():
            nonlocal missed_polls
            try:
                colors = read_lights()
                missed_polls = 0
                connection.set_text("●  Conectado")
                connection.add_css_class("toy-online")
            except (OSError, ValueError):
                colors = {}
                missed_polls += 1
                connection.set_text("○  Aguardando o jogo")
                connection.remove_css_class("toy-online")
                if missed_polls == 3 and occupied:
                    occupied.clear()
                    refresh()
                    status.set_text("Jogo desconectado. Recoloque as peças ao voltar.")
            if colors != lights:
                lights.clear()
                lights.update(colors)
                lighting.queue_draw()
            return True

        timer = GLib.timeout_add(400, poll)
        window.connect("close-request", lambda _: (GLib.source_remove(timer), False)[1])
        refresh()
        window.present()
        slots[0][0].grab_focus()

    app.connect("activate", activate)
    return app.run(None)
