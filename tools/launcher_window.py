"""Native Fedora source picker with original portal art."""

import math
from pathlib import Path

import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango

ICON = Path(__file__).with_name("assets") / "dimensions-portal.png"

STYLE = b"""
window.portal-launcher { background: #11172a; color: #eff4ff; }
.portal-art { border-right: 1px solid #344168; }
.portal-form { padding: 28px 29px 25px; }
.portal-form .brand { font-size: 37px; font-weight: 900; color: #f5f7ff; }
.portal-form .intro { font-size: 14px; color: #b7c5e2; }
.portal-form .hint { font-size: 12px; color: #b8c5e2; }
.portal-form .ready-text { color: #8de8c6; }
.source-card {
  background: #19233b; border: 1px solid #354566; border-radius: 12px;
  padding: 12px 13px;
}
.source-card.ready { border-color: #477e86; }
.source-title { font-size: 14px; font-weight: 750; color: #edf3ff; }
.source-path { font-size: 12px; color: #b6c6e5; }
.source-card button, button.portal-tool, .portal-form dropdown button {
  background: #233251; color: #eaf1ff; border: 1px solid #435a83;
  border-radius: 8px; box-shadow: none; padding: 4px 10px;
}
.source-card button:hover, button.portal-tool:hover { background: #314976; }
button.launch-button {
  background: linear-gradient(100deg, #ffcc52, #ffe79a);
  color: #21182f; font-size: 15px; font-weight: 850; border: 0;
  border-radius: 10px; padding: 11px 17px; box-shadow: none;
}
button.launch-button:hover { background: #fff0b7; }
button.launch-button:disabled { background: #2d3a57; color: #b7c5e2; }
button.portal-secondary { padding: 10px 15px; font-weight: 750; }
.controls-window notebook, .controls-window notebook > stack {
  background: #19233b; color: #edf3ff;
}
.controls-window notebook > header {
  background: #202d49; color: #b9c9e6; border-color: #43557b;
}
.controls-window notebook > header tab label { color: #c7d4ee; }
.controls-window notebook > header tab:checked label { color: #fff2bd; }
.controls-window spinbutton, .controls-window spinbutton entry,
.controls-window spinbutton button, .controls-window dropdown button {
  background: #233251; color: #eaf1ff; box-shadow: none; border-color: #435a83;
}
.controls-window spinbutton:disabled, .controls-window spinbutton:disabled entry,
.controls-window spinbutton button:disabled { color: #8797b7; }
.controls-window checkbutton:disabled { color: #8797b7; }
.controls-window progressbar text { color: #d7e4fa; }
.controls-window progressbar trough { background: #253454; border: 0; border-radius: 3px; min-height: 5px; }
.controls-window progressbar progress {
  background: #68c8e8; border: 0; border-radius: 3px; margin: 0; min-width: 0;
}
.achievements-window list { background: transparent; color: #edf3ff; }
.achievements-window searchentry, .achievements-window dropdown button {
  background: #233251; color: #eaf1ff; border-color: #435a83;
}
.achievements-window searchentry text { background: #233251; color: #eaf1ff; }
.achievement-summary { font-size: 21px; font-weight: 800; }
.achievement-earned { color: #8de8c6; }
"""


def draw_portal(_widget, cr, width, height):
    background = cairo.LinearGradient(0, 0, width, height)
    background.add_color_stop_rgb(0, 0.05, 0.08, 0.19)
    background.add_color_stop_rgb(1, 0.13, 0.06, 0.24)
    cr.set_source(background)
    cr.paint()

    cx, cy = width * 0.50, height * 0.48
    radius = min(width * 0.38, height * 0.27)
    glow = cairo.RadialGradient(cx, cy, 0, cx, cy, radius * 2.1)
    glow.add_color_stop_rgba(0, 0.15, 0.32, 0.70, 0.68)
    glow.add_color_stop_rgba(0.45, 0.29, 0.31, 0.79, 0.46)
    glow.add_color_stop_rgba(1, 0.30, 0.12, 0.62, 0)
    cr.set_source(glow)
    cr.paint()

    # Leave room for the painted portal and keep the accents around its edges.
    cr.set_line_width(1)
    for ring, opacity in ((1.24, 0.35), (1.37, 0.18)):
        cr.set_source_rgba(0.54, 0.71, 1, opacity)
        cr.arc(cx, cy, radius * ring, 0, math.tau)
        cr.stroke()
    for i in range(24):
        angle = i * 2.39996
        distance = radius * (1.04 + ((i * 13) % 23) * 0.026)
        x, y = cx + math.cos(angle) * distance, cy + math.sin(angle) * distance
        size = i % 3 + 1
        cr.set_source_rgba(0.68, 0.88, 1, (i % 5 + 2) / 10)
        cr.rectangle(x, y, size, size)
        cr.fill()


def label(text, style):
    result = Gtk.Label(label=text, xalign=0)
    result.add_css_class(style)
    return result


def choose_sources(disc, update, installed, cached=(), controls=None, achievements=None, dlc=None):
    GLib.set_prgname("dimensions-recompiled")
    Gtk.init_check()
    display = Gdk.Display.get_default()
    if display is None:
        raise ImportError("GTK display is unavailable")
    provider = Gtk.CssProvider()
    provider.load_from_data(STYLE)
    Gtk.StyleContext.add_provider_for_display(display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    Gtk.IconTheme.get_for_display(display).add_search_path(str(ICON.parent))
    window = Gtk.Window(title="Jogar Dimensions", default_width=850, default_height=525,
                        icon_name=ICON.stem)
    window.add_css_class("portal-launcher")
    loop = GLib.MainLoop()
    root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
    window.set_child(root)

    art = Gtk.DrawingArea(content_width=300)
    art.set_draw_func(draw_portal)
    panel = Gtk.Overlay(child=art)
    panel.add_css_class("portal-art")
    if ICON.is_file():
        portal = Gtk.Picture.new_for_filename(str(ICON))
        portal.set_can_shrink(True)
        portal.set_size_request(248, 248)
        portal.set_halign(Gtk.Align.CENTER)
        portal.set_valign(Gtk.Align.CENTER)
        panel.add_overlay(portal)
    root.append(panel)
    form = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, hexpand=True)
    form.add_css_class("portal-form")
    root.append(form)
    form.append(label("Dimensions", "brand"))
    tools = Gtk.Box(spacing=10)
    intro = label("Recompiled para Fedora", "intro")
    intro.set_wrap(True)
    intro.set_hexpand(True)
    tools.append(intro)
    if achievements is not None:
        button = Gtk.Button(label="Conquistas", tooltip_text="Ver conquistas e progresso local")
        button.add_css_class("portal-tool")
        button.connect("clicked", lambda _: achievements(window, status))
        tools.append(button)
    if controls is not None:
        button = Gtk.Button(label="Controles", tooltip_text="Configurar teclas e testar o controle")
        button.add_css_class("portal-tool")
        button.connect("clicked", lambda _: controls(window, status))
        tools.append(button)
    form.append(tools)

    sources = [Path(value) if value and (Path(value).exists() or str(value) in cached) else None
               for value in (disc, update)]
    previous = sources.copy()
    sources.append(Path(dlc) if dlc is not None else None)
    cards, subtitles = [], []
    dialogs = set()
    launch = Gtk.Button()
    launch.add_css_class("launch-button")
    toy_pad = Gtk.Button(label="Toy Pad", tooltip_text="Jogar com o painel do Toy Pad aberto")
    toy_pad.add_css_class("portal-tool")
    toy_pad.add_css_class("portal-secondary")
    dlc_only = Gtk.Button(label="Só instalar DLCs")
    dlc_only.add_css_class("portal-tool")
    dlc_only.add_css_class("portal-secondary")
    dlc_only.set_visible(installed)
    clear_dlc = Gtk.Button(label="Limpar")
    status = label("", "hint")
    status.set_wrap(True)

    def refresh():
        for current, card, subtitle, placeholder in zip(sources, cards, subtitles, placeholders):
            if current is not None:
                card.add_css_class("ready")
                subtitle.set_text(current.name if current.exists() else f"{current.name} • importado")
                subtitle.set_tooltip_text(str(current))
            else:
                card.remove_css_class("ready")
                subtitle.set_text(placeholder)
                subtitle.set_tooltip_text(None)
        game_selected = all(sources[:2])
        ready = installed and game_selected and sources[:2] == previous
        launch.set_sensitive(game_selected)
        toy_pad.set_sensitive(game_selected)
        dlc_only.set_sensitive(sources[2] is not None)
        clear_dlc.set_visible(sources[2] is not None)
        launch.set_label("Jogar" if ready else "Instalar e jogar")
        status.remove_css_class("ready-text")
        if ready:
            status.set_text("●  Pronto para jogar")
            status.add_css_class("ready-text")
        elif game_selected:
            status.set_text("A instalação mostra o progresso em uma janela.")
        else:
            status.set_text("Selecione o disco e a atualização para continuar.")

    def browse(_button, index, folder):
        action = Gtk.FileChooserAction.SELECT_FOLDER if folder else Gtk.FileChooserAction.OPEN
        dialog = Gtk.FileChooserNative.new(headings[index], window, action, "Selecionar", "Cancelar")
        current = sources[index]
        if current is not None and current.exists():
            dialog.set_current_folder(Gio.File.new_for_path(str(current if current.is_dir() else current.parent)))
        if index == 0 and not folder:
            image_filter = Gtk.FileFilter()
            image_filter.set_name("Imagem Xbox (.iso)")
            image_filter.add_suffix("iso")
            dialog.add_filter(image_filter)

        def selected(chooser, response):
            if response == Gtk.ResponseType.ACCEPT:
                selected_file = chooser.get_file()
                if selected_file and selected_file.get_path():
                    sources[index] = Path(selected_file.get_path())
                    refresh()
            dialogs.discard(chooser)
            chooser.destroy()

        dialogs.add(dialog)
        dialog.connect("response", selected)
        dialog.show()

    headings = ("Disco de Xbox 360", "Title Update 23", "DLCs (opcionais)")
    placeholders = ("Imagem ISO ou pasta extraída", "Arquivo original do TU23 ou pasta extraída",
                    "Pasta com os pacotes STFS")
    for index, (heading, placeholder) in enumerate(zip(headings, placeholders)):
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        card.add_css_class("source-card")
        details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True)
        details.append(label(heading, "source-title"))
        subtitle = label(placeholder, "source-path")
        subtitle.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        subtitle.set_max_width_chars(32)
        details.append(subtitle)
        card.append(details)
        buttons = (((False, "ISO"), (True, "Pasta")),
                   ((False, "Arquivo"), (True, "Pasta")),
                   ((True, "Pasta"),))
        for is_folder, caption in buttons[index]:
            button = Gtk.Button(label=caption, valign=Gtk.Align.CENTER)
            button.connect("clicked", browse, index, is_folder)
            card.append(button)
        if index == 2:
            card.append(clear_dlc)
        form.append(card)
        cards.append(card)
        subtitles.append(subtitle)

    footer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9,
                     valign=Gtk.Align.END, vexpand=True)
    footer.append(status)
    actions = Gtk.Box(spacing=10)
    actions.append(dlc_only)
    actions.append(toy_pad)
    launch.set_hexpand(True)
    actions.append(launch)
    footer.append(actions)
    form.append(footer)
    result = []

    def accepted(_button, action):
        result.extend((*sources, action))
        loop.quit()

    def reset_dlc(_button):
        sources[2] = None
        refresh()

    def closed(_window):
        loop.quit()
        return True

    clear_dlc.connect("clicked", reset_dlc)
    launch.connect("clicked", accepted, "play")
    toy_pad.connect("clicked", accepted, "toypad")
    dlc_only.connect("clicked", accepted, "dlc")
    window.connect("close-request", closed)
    refresh()
    window.present()
    loop.run()
    window.destroy()
    Gtk.StyleContext.remove_provider_for_display(display, provider)
    if not result:
        raise KeyboardInterrupt
    return result
