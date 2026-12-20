"""Read-only achievement browser for the game's local catalogue and save."""

from datetime import datetime
import json
import unicodedata

from gi.repository import Gtk


TITLE_ID = 0x5752084B


def read_rows(path):
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if (not isinstance(document, dict) or document.get("version") != 1
            or document.get("title_id") != TITLE_ID or not isinstance(document.get("achievements"), list)):
        raise ValueError(f"Formato de conquistas desconhecido em {path.name}.")
    return {row["id"]: row for row in document["achievements"]
            if isinstance(row, dict) and type(row.get("id")) is int and 0 < row["id"] <= 0xFFFFFFFF}


def fold(text):
    return "".join(char for char in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(char))


def local_date(timestamp):
    if not isinstance(timestamp, str):
        return ""
    try:
        return datetime.fromisoformat(timestamp).astimezone().strftime("%d/%m/%Y • %H:%M")
    except (ValueError, OSError, OverflowError):
        return ""


def label(text, css=None):
    result = Gtk.Label(label=text, xalign=0, wrap=True)
    if css:
        result.add_css_class(css)
    return result


def show_achievements(parent, save_root, language):
    window = Gtk.Window(title="Conquistas Dimensions", transient_for=parent, modal=True,
                        default_width=660, default_height=590, icon_name="dimensions-portal")
    window.add_css_class("portal-launcher")
    window.add_css_class("achievements-window")
    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=20,
                   margin_bottom=18, margin_start=22, margin_end=22)
    window.set_child(body)
    close = Gtk.Button(label="Fechar", halign=Gtk.Align.END)
    close.add_css_class("portal-tool")
    close.connect("clicked", lambda _: window.close())

    try:
        catalogue = read_rows(save_root / "achievements-catalog.json")
        unlocked = read_rows(save_root / "achievements.json")
    except (OSError, ValueError) as error:
        body.append(label(f"Não foi possível ler as conquistas. {error}"))
        body.append(close)
        window.present()
        return

    if catalogue:
        total = len(catalogue)
        earned = unlocked.keys() & catalogue.keys()
        progress = label(f"{len(earned)} de {total} desbloqueadas", "achievement-summary")
        body.append(progress)
        body.append(Gtk.ProgressBar(fraction=len(earned) / total))
    else:
        body.append(label("A lista completa será carregada na primeira abertura do jogo."))
        if not unlocked:
            body.append(close)
            window.present()
            return

    filters = Gtk.Box(spacing=10)
    search = Gtk.SearchEntry(placeholder_text="Buscar conquista", hexpand=True)
    state = Gtk.DropDown.new_from_strings(["Todas", "Desbloqueadas", "Bloqueadas"])
    filters.append(search)
    filters.append(state)
    body.append(filters)
    list_box = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
    empty = label("Nenhuma conquista encontrada.", "hint")
    empty.set_margin_top(18)
    list_box.set_placeholder(empty)
    scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER,
                                min_content_height=230, child=list_box)
    body.append(scroll)

    rows = catalogue or dict.fromkeys(unlocked, {})
    for achievement_id, entry in rows.items():
        record = unlocked.get(achievement_id)
        localized = entry.get(language, {})
        if not isinstance(localized, dict):
            localized = {}
        name = localized.get("name") or (record or {}).get("name") or f"Conquista {achievement_id}"
        description_key = "description" if record else "locked_description"
        description = localized.get(description_key) or (record or {}).get("description") or ""
        timestamp = local_date((record or {}).get("unlocked_at"))

        row = Gtk.ListBoxRow()
        row.earned = record is not None
        row.search_text = fold(f"{name} {description}")
        card = Gtk.Box(spacing=12)
        card.add_css_class("source-card")
        card.set_margin_bottom(7)
        if row.earned:
            card.add_css_class("ready")
        icon_path = save_root / "achievement-images" / f"{achievement_id}.png"
        if icon_path.is_file():
            picture = Gtk.Picture.new_for_filename(str(icon_path))
            picture.set_size_request(48, 48)
            picture.set_can_shrink(True)
            picture.set_valign(Gtk.Align.CENTER)
            if not row.earned:
                picture.set_opacity(0.65)
            card.append(picture)
        details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, hexpand=True)
        details.append(label(str(name), "source-title"))
        if description:
            details.append(label(str(description), "hint"))
        status = "Desbloqueada" if row.earned else "Bloqueada"
        badge = label(f"{status}  •  {timestamp}" if timestamp else status, "hint")
        if row.earned:
            badge.add_css_class("achievement-earned")
        details.append(badge)
        card.append(details)
        row.set_child(card)
        list_box.append(row)

    list_box.set_filter_func(lambda row: (state.get_selected() in (0, 1 if row.earned else 2)
                                          and fold(search.get_text()).strip() in row.search_text))
    search.connect("search-changed", lambda _: list_box.invalidate_filter())
    state.connect("notify::selected", lambda *_: list_box.invalidate_filter())
    body.append(close)
    window.present()
