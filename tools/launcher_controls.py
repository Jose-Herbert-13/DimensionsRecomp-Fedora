"""Controls editor for the native Fedora launcher."""

from .launcher_gamepads import AXES, Gamepads

from gi.repository import Gdk, GLib, GObject, Gtk


# Match the names/defaults of the SDK controller bindings. Each row edits one cvar.
GROUPS = (
    ("Movimento", (
        ("lstick_up", "Andar para frente", "W"),
        ("lstick_down", "Andar para trás", "S"),
        ("lstick_left", "Andar para a esquerda", "A"),
        ("lstick_right", "Andar para a direita", "D"),
        ("lstick_press", "Pressionar analógico esquerdo · L3", "F"),
    )),
    ("Câmera", (
        ("rstick_up", "Olhar para cima", "Up"),
        ("rstick_down", "Olhar para baixo", "Down"),
        ("rstick_left", "Olhar para a esquerda", "Left"),
        ("rstick_right", "Olhar para a direita", "Right"),
        ("rstick_press", "Pressionar analógico direito · R3", "N"),
    )),
    ("Botões", (
        ("a", "Botão A · Pular / Confirmar", "J"),
        ("b", "Botão B · Voltar", "K"),
        ("x", "Botão X", "H"),
        ("y", "Botão Y", "U"),
        ("left_shoulder", "Botão superior esquerdo · LB", "E"),
        ("right_shoulder", "Botão superior direito · RB", "Q"),
        ("left_trigger", "Gatilho esquerdo · LT", "I"),
        ("right_trigger", "Gatilho direito · RT", "O"),
        ("start", "Start / Pausa", "Return,Escape"),
        ("back", "Botão Voltar · Back", "Plus"),
        ("guide", "Botão Guia", ""),
    )),
    ("Direcional digital", (
        ("dpad_up", "Direcional para cima", ""),
        ("dpad_down", "Direcional para baixo", ""),
        ("dpad_left", "Direcional para a esquerda", ""),
        ("dpad_right", "Direcional para a direita", ""),
    )),
)
DEFAULTS = {f"keybind_{key}": value for _, group in GROUPS for key, _, value in group}
LABELS = {f"keybind_{key}": label for _, group in GROUPS for key, label, _ in group}
EDITABLE_SHORTCUTS = (
    ("bind_toypad", "Abrir / fechar Toy Pad", "F2"),
    ("bind_achievements", "Abrir / fechar conquistas", "F7"),
    ("bind_fullscreen", "Alternar tela cheia", "F11"),
)
DEFAULTS.update((key, default) for key, _, default in EDITABLE_SHORTCUTS)
LABELS.update((key, label) for key, label, _ in EDITABLE_SHORTCUTS)
PAD_SHORTCUTS = (
    ("off", "Desativado"), ("back", "View / Select"), ("start", "Menu / Start"),
    ("left_thumb", "L3"), ("right_thumb", "R3"), ("thumbs", "L3 + R3"),
    ("left_shoulder", "LB / L1"), ("right_shoulder", "RB / R1"), ("shoulders", "LB + RB"),
    ("a", "A / ×"), ("b", "B / ○"), ("x", "X / □"), ("y", "Y / △"),
    ("up", "Direcional ↑"), ("down", "Direcional ↓"),
    ("left", "Direcional ←"), ("right", "Direcional →"),
)

# GTK's Linux XKB keycodes are evdev + 8. SDL maps those physical locations to
# its own scancodes, so reading keyval (the layout's symbol) would swap keys
# on layouts such as AZERTY. Unmapped hardware keys are rejected.
PHYSICAL = {
    1: "Escape", 12: "Minus", 13: "Plus", 14: "Backspace", 15: "Tab",
    26: "LBracket", 27: "RBracket", 28: "Return", 39: "Semicolon", 40: "Quote",
    41: "Backtick", 43: "Backslash", 51: "Comma", 52: "Period", 53: "Slash", 57: "Space", 58: "CapsLock",
    69: "NumLock", 70: "ScrollLock", 74: "NumpadMinus", 78: "NumpadPlus",
    55: "NumpadStar", 96: "Return", 98: "NumpadSlash",
    99: "PrintScreen", 102: "Home", 103: "Up", 104: "PageUp", 105: "Left",
    106: "Right", 107: "End", 108: "Down", 109: "PageDown", 110: "Insert", 111: "Delete",
    119: "Pause",
}
for begin, keys in ((2, "1234567890"), (16, "QWERTYUIOP"), (30, "ASDFGHJKL"), (44, "ZXCVBNM")):
    PHYSICAL.update(enumerate(keys, begin))
for begin, count, first in ((59, 10, 1), (87, 2, 11), (183, 12, 13)):
    PHYSICAL.update((begin + i, f"F{first + i}") for i in range(count))
PHYSICAL.update({code: f"Numpad{i}" for i, code in enumerate((82, 79, 80, 81, 75, 76, 77, 71, 72, 73))})
MODIFIERS = ((Gdk.ModifierType.SHIFT_MASK, "Shift"),
             (Gdk.ModifierType.CONTROL_MASK, "Ctrl"),
             (Gdk.ModifierType.ALT_MASK, "Alt"))
MODIFIER_KEYS = {29, 42, 54, 56, 97, 100, 125, 126}
NAMES = {"Return": "Enter", "Escape": "Esc", "Space": "Espaço", "Plus": "=", "Minus": "-",
         "Up": "↑", "Down": "↓", "Left": "←", "Right": "→", "Backtick": "`", "LBracket": "[",
         "RBracket": "]", "Quote": "'", "Semicolon": ";", "Comma": ",", "Period": ".", "Slash": "/",
         "Backslash": "\\"}
SHORTCUTS = {
    **{key: default for key, _, default in EDITABLE_SHORTCUTS},
    "bind_debug_overlay": "F3", "bind_settings": "F4",
    "bind_mods": "F8", "bind_renderdoc_capture": "F9",
    "bind_console": "Backtick", "bind_cheats": "Delete",
}


def binding_for_keycode(keycode, state):
    key = PHYSICAL.get(keycode - 8)
    if not key or state & Gdk.ModifierType.SUPER_MASK:
        return None
    return "+".join([label for mask, label in MODIFIERS if state & mask] + [key])


def text_label(text, css=None):
    label = Gtk.Label(label=text, xalign=0, wrap=True)
    if css:
        label.add_css_class(css)
    return label


def binding_caption(binding, display, layout):
    def key_caption(token):
        if len(token) == 1 and token.isascii() and token.isalnum():
            code = next((code for code, name in PHYSICAL.items() if name == token), None)
            if code is not None:
                valid, keyval, *_ = display.translate_key(code + 8, Gdk.ModifierType(0), layout)
                if valid:
                    symbol = chr(Gdk.keyval_to_unicode(keyval))
                    if symbol.isprintable():
                        return symbol.upper()
        return NAMES.get(token, token)
    return " / ".join("+".join(key_caption(key.strip()) for key in part.strip().split("+"))
                      for part in binding.split(",")) if binding else "Sem tecla"


def show_controls(parent, saved, save):
    window = Gtk.Window(title="Controles", transient_for=parent, modal=True,
                        default_width=660, default_height=670, icon_name="dimensions-portal")
    window.add_css_class("portal-launcher")
    window.add_css_class("controls-window")
    frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                    margin_top=20, margin_bottom=18, margin_start=22, margin_end=22)
    window.set_child(frame)
    notebook = Gtk.Notebook(vexpand=True)
    layout = 0
    bindings = {key: saved.get(key, default) for key, default in DEFAULTS.items()}
    original = dict(bindings)
    buttons = {}

    def checkbox(title, key, default):
        return Gtk.CheckButton(label=title, active=bool(saved.get(key, default)))

    keyboard = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10,
                       margin_top=12, margin_bottom=10, margin_start=10, margin_end=10)
    enabled = checkbox("Usar teclado e mouse para jogar", "mnk_mode", True)
    mouse = checkbox("Usar o mouse para mover a câmera", "mnk_mouse", False)
    sensitivity = Gtk.SpinButton.new_with_range(.01, 10, .1)
    sensitivity.set_digits(2)
    sensitivity.set_value(saved.get("mnk_sensitivity", 1.0))
    player = Gtk.DropDown.new_from_strings(["Jogador 1", "Jogador 2", "Jogador 3", "Jogador 4"])
    slot = str(saved.get("player_slot", "1"))
    player.set_selected(int(slot) - 1 if slot in ("1", "2", "3", "4") else 0)

    options = Gtk.Box(spacing=12)
    for widget in (text_label("Teclado controla"), player, text_label("Sensibilidade"), sensitivity):
        options.append(widget)
    keyboard.append(enabled)
    keyboard.append(mouse)
    keyboard.append(options)
    enabled.bind_property("active", mouse, "sensitive", GObject.BindingFlags.SYNC_CREATE)
    mouse.bind_property("active", sensitivity, "sensitive", GObject.BindingFlags.SYNC_CREATE)
    keyboard.append(text_label("Clique numa tecla para mudar, adicionar uma alternativa ou limpar.", "hint"))
    list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5, margin_end=8)
    scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER,
                                min_content_height=232, child=list_box)
    keyboard.append(scroll)
    notebook.append_page(keyboard, Gtk.Label(label="Teclado"))

    status = text_label("", "hint")

    def render_bindings():
        for key, button in buttons.items():
            caption = binding_caption(bindings[key], window.get_display(), layout)
            button.set_label(caption)
            button.set_tooltip_text(caption)

    def edit_binding(_button, key):
        nonlocal layout
        dialog = Gtk.Window(title=LABELS[key], transient_for=window, modal=True, default_width=430)
        dialog.add_css_class("portal-launcher")
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10,
                       margin_top=15, margin_bottom=15, margin_start=16, margin_end=16)
        dialog.set_child(body)
        prompt = text_label("Pressione a tecla ou combinação que quer usar.")
        body.append(prompt)
        actions = Gtk.Box(spacing=7)
        body.append(actions)
        add = Gtk.CheckButton(label="Manter as teclas atuais como alternativas")
        if key.startswith("keybind_"):
            body.prepend(add)
        conflicts = {bindings.get(name, saved.get(name, default))
                     for name, default in SHORTCUTS.items() if name != key}
        warning = text_label("", "hint")
        body.append(warning)

        def update(binding, message=""):
            bindings[key] = binding
            render_bindings()
            status.set_text(message)
            dialog.destroy()

        def reset_binding():
            default = DEFAULTS[key]
            if default and default in conflicts:
                warning.set_text("A tecla padrão já está em uso por outro painel.")
                return
            update(default)

        for title, action in (("Limpar", lambda: update("")),
                              ("Padrão", reset_binding), ("Cancelar", dialog.destroy)):
            button = Gtk.Button(label=title)
            button.add_css_class("portal-tool")
            button.connect("clicked", lambda _widget, callback=action: callback())
            actions.append(button)

        def pressed(controller, _keyval, keycode, state):
            nonlocal layout
            if keycode - 8 in MODIFIER_KEYS:
                return True
            token = binding_for_keycode(keycode, state)
            if not token:
                warning.set_text("Essa tecla física não tem um mapeamento no jogo. Tente outra.")
                return True
            if token in conflicts:
                warning.set_text("Essa combinação já abre um painel do jogo. Tente outra.")
                return True
            current = [part.strip() for part in bindings[key].split(",") if part.strip()] if add.get_active() else []
            if token not in current:
                current.append(token)
            event = controller.get_current_event()
            if isinstance(event, Gdk.KeyEvent):
                layout = event.get_layout()
            duplicate = next((LABELS[other] for other, value in bindings.items()
                              if other != key and token in (part.strip() for part in value.split(","))), None)
            message = f"Essa tecla também está em {duplicate}." if duplicate else ""
            update(",".join(current), message)
            return True

        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", pressed)
        dialog.add_controller(keys)
        dialog.present()

    def append_binding(key, name):
        row = Gtk.Box(spacing=10)
        caption = text_label(name)
        caption.set_hexpand(True)
        row.append(caption)
        button = Gtk.Button(width_request=136)
        button.add_css_class("portal-tool")
        button.connect("clicked", edit_binding, key)
        buttons[key] = button
        row.append(button)
        list_box.append(row)

    list_box.append(text_label("Atalhos", "source-title"))
    for key, label, _ in EDITABLE_SHORTCUTS:
        append_binding(key, label)
    for group_label, group in GROUPS:
        heading = text_label(group_label, "source-title")
        heading.set_margin_top(8)
        list_box.append(heading)
        for suffix, name, _ in group:
            append_binding(f"keybind_{suffix}", name)
    render_bindings()

    gamepad = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10,
                      margin_top=12, margin_bottom=10, margin_start=10, margin_end=10)
    vibration = checkbox("Vibração durante o jogo", "controller_vibration", True)
    gamepad.append(vibration)
    pad_binding = Gtk.DropDown.new_from_strings([name for _, name in PAD_SHORTCUTS])
    pad_binding.set_selected(next((i for i, (key, _) in enumerate(PAD_SHORTCUTS)
                                   if key == saved.get("toypad_gamepad_button")), 0))
    shortcut_row = Gtk.Box(spacing=10)
    shortcut_row.append(text_label(LABELS["bind_toypad"]))
    shortcut_row.append(pad_binding)
    gamepad.append(shortcut_row)
    attach_gamepad_preview(notebook, gamepad, saved)
    notebook.append_page(gamepad, Gtk.Label(label="Controle USB / Bluetooth"))

    controls = Gtk.Box(spacing=10, halign=Gtk.Align.END)
    restore = Gtk.Button(label="Restaurar teclas padrão")
    cancel, apply = Gtk.Button(label="Cancelar"), Gtk.Button(label="Salvar")
    apply.add_css_class("launch-button")

    def restore_defaults(_button):
        bindings.update(DEFAULTS)
        render_bindings()
        status.set_text("Teclas padrão prontas para salvar.")

    def save_settings(_button):
        changes = {key: value for key, value in bindings.items() if value != original[key]}
        for key, default, current in (
            ("mnk_mode", True, enabled.get_active()),
            ("mnk_mouse", False, mouse.get_active()),
            ("mnk_sensitivity", 1.0, sensitivity.get_value()),
            ("player_slot", "1", str(player.get_selected() + 1)),
            ("controller_vibration", True, vibration.get_active()),
            ("toypad_gamepad_button", "off", PAD_SHORTCUTS[pad_binding.get_selected()][0]),
        ):
            if current != saved.get(key, default):
                changes[key] = current
        try:
            if changes:
                save(changes)
        except (OSError, ValueError) as error:
            status.set_text(f"Não foi possível salvar os controles. {error}")
            return
        window.close()

    restore.connect("clicked", restore_defaults)
    cancel.connect("clicked", lambda _: window.close())
    apply.connect("clicked", save_settings)
    for button in (restore, cancel, apply):
        controls.append(button)
    restore.add_css_class("portal-tool")
    cancel.add_css_class("portal-tool")
    frame.append(notebook)
    frame.append(status)
    frame.append(controls)
    window.present()
    return window


def attach_gamepad_preview(notebook, page, saved):
    status = text_label("Conecte um controle USB ou Bluetooth para testar.")
    page.append(status)
    choices = Gtk.DropDown(hexpand=True)
    choices.set_sensitive(False)
    page.append(choices)
    pressed = text_label("Botões: —")
    page.append(pressed)
    bars = []
    for axis in AXES:
        row = Gtk.Box(spacing=10)
        name = text_label(axis)
        name.set_size_request(96, -1)
        row.append(name)
        bar = Gtk.ProgressBar(hexpand=True, show_text=True)
        bars.append(bar)
        row.append(bar)
        page.append(row)
    pulse = Gtk.Button(label="Testar vibração", halign=Gtk.Align.START, sensitive=False)
    pulse.add_css_class("portal-tool")
    page.append(pulse)
    devices = []
    adapter = None
    timer = 0

    def refresh():
        nonlocal devices
        current = adapter.devices()
        if current != devices:
            index = choices.get_selected()
            previous = devices[index][0] if index < len(devices) else None
            devices = current
            choices.set_model(Gtk.StringList.new(
                [name if mapped else f"{name} (sem mapeamento)" for _, name, mapped in devices]))
            choices.set_sensitive(bool(devices))
            if devices:
                choices.set_selected(next((i for i, item in enumerate(devices) if item[0] == previous), 0))
        index = choices.get_selected()
        device = devices[index] if index < len(devices) else None
        adapter.select(device[0] if device and device[2] else None)
        pulse.set_sensitive(bool(adapter.pad))
        if not device:
            status.set_text("Conecte um controle USB ou Bluetooth para testar.")
        elif not device[2]:
            status.set_text("O SDL detectou esse controle, mas ainda não tem um mapeamento para ele.")
        elif not adapter.pad:
            status.set_text("Não foi possível abrir esse controle para teste.")
        else:
            status.set_text("Controle conectado. Pressione um botão ou mova os analógicos.")
        buttons, axes = adapter.readings()
        pressed.set_text("Botões: " + (" · ".join(buttons) if buttons else "—"))
        for i, (bar, value) in enumerate(zip(bars, axes)):
            percent = round(value / (32767 if value > 0 else 32768) * 100)
            bar.set_fraction(abs(percent) / 100)
            bar.set_text(f"{percent}%")
        return GLib.SOURCE_CONTINUE

    def vibrate(_button):
        if adapter and not adapter.rumble():
            pulse.set_label("Vibração indisponível")
        else:
            pulse.set_label("Testar vibração")

    def stop():
        nonlocal adapter, timer, devices
        if timer:
            GLib.source_remove(timer)
            timer = 0
        if adapter:
            adapter.close()
            adapter = None
        devices = []
        choices.set_model(None)
        choices.set_sensitive(False)
        pulse.set_sensitive(False)

    def changed(_notebook, active, _index):
        nonlocal adapter, timer
        stop()
        if active is page:
            try:
                adapter = Gamepads(saved.get("hid_mappings_file"))
                refresh()
                timer = GLib.timeout_add(75, refresh)
            except (OSError, AttributeError):
                status.set_text("Teste indisponível. Confira se a biblioteca SDL3 está instalada.")

    pulse.connect("clicked", vibrate)
    notebook.connect("switch-page", changed)
    page.connect("unrealize", lambda _: stop())
