"""Apple Magic Keyboards (on the cable): check every key, and reset the Bluetooth name the
keyboard stores in itself (a Mac writes e.g. "John's Magic Keyboard" into it, and it
broadcasts that name to every computer from then on).

Only keyboards plugged in by cable are listed - the app never looks at Bluetooth, so a
keyboard someone uses with this computer over Bluetooth is left alone.

The name lives in feature reports on the keyboard's first USB interface (found by
experiment on an A1644; Apple doesn't document them):
  0x37 (66 bytes)  [0x37][length][name, zero-padded]  - the name to use; written to rename.
                   All zeros on a new keyboard. Writing zeros does NOT restore the factory
                   name (it broadcasts an empty name), so a reset writes the factory name.
  0x34 (77 bytes)  [0x34][3 bytes][Bluetooth address, 6][3 bytes][name now in use, 64]
                   - the name the keyboard is using; it follows 0x37 after a restart.
  0x35 holds the pairing key of the last Mac - never read here.
While the cable is plugged in the keyboard's Bluetooth is off: a new name is broadcast
once it's unplugged and switched off and on."""

import fcntl

from .common import *  # noqa: F401,F403
from .labels import factory_name
from .gtkutil import GLib, Gtk, Pango, dim, lbl

try:
    import gi
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import PangoCairo
except Exception:  # pragma: no cover
    PangoCairo = None
from .inputdev import InputWatcher, event_nodes

NAME_SET, NAME_NOW = 0x37, 0x34
NAME_SET_LEN, NAME_NOW_LEN = 66, 77
NAME_MAX = 64          # bytes the name field holds (UTF-8)

# key rows: (label, width in key units, Linux key codes that count as this key, stacked) - a
# stacked entry is a column of half-height keys, like the up/down arrows. The function row
# sends either the F-key or its printed action, depending on the fn setting. Every row of a
# block is the same width (14.5 keys), like the keyboard itself.


def K(label, codes, w=1.0, stack=None):
    return (label, w, codes if isinstance(codes, tuple) else (codes,), stack)


FW = 14.5 / 14                       # the function row's 14 keys share the full width
FN_ROW = [K("esc", 1, FW), K("F1", (59, 224), FW), K("F2", (60, 225), FW), K("F3", (61, 120, 204), FW),
          K("F4", (62, 204, 217, 0x2a2), FW), K("F5", (63, 229, 0x246), FW), K("F6", (64, 230, 0x247), FW),
          K("F7", (65, 165), FW), K("F8", (66, 164), FW), K("F9", (67, 163), FW), K("F10", (68, 113), FW),
          K("F11", (87, 114), FW), K("F12", (88, 115), FW), K("⏏", (161, 162, 142, 116), FW)]
MAIN = [
    [K("`", 41)] + [K(c, n) for c, n in zip("1234567890", range(2, 12))] + [K("-", 12), K("=", 13), K("delete", 14, 1.5)],
    [K("tab", 15, 1.5)] + [K(c, n) for c, n in zip("QWERTYUIOP", range(16, 26))] + [K("[", 26), K("]", 27), K("\\", 43)],
    [K("caps", 58, 1.75)] + [K(c, n) for c, n in zip("ASDFGHJKL", range(30, 39))] + [K(";", 39), K("'", 40), K("return", 28, 1.75)],
    [K("shift", 42, 2.25)] + [K(c, n) for c, n in zip("ZXCVBNM", range(44, 51))] +
    [K(",", 51), K(".", 52), K("/", 53), K("shift", 54, 2.25)],
]
BOTTOM = [K("fn", 464), K("ctrl", 29), K("option", 56), K("cmd", 125, 1.25), K("", 57, 5.0),
          K("cmd", 126, 1.25), K("option", 100), K("←", 105),
          K("", (), 1.0, stack=[("↑", (103,)), ("↓", (108,))]), K("→", 106)]
# the full-size models: fn moves to the middle section, the arrows sit below it
BOTTOM_FULL = [K("ctrl", 29, 1.25), K("option", 56, 1.25), K("cmd", 125, 1.5), K("", 57, 7.0),
               K("cmd", 126, 1.5), K("option", 100, 2.0)]
GAP = K("", (), 0.5)
KEYPAD = [
    [K(f"F{n}", 170 + n, 7.5 / 7) for n in range(13, 20)],
    [K("fn", (464, 138, 110)), K("home", 102), K("pg up", 104), GAP, K("clear", 69), K("=", 117), K("/", 98), K("*", 55)],
    [K("⌦", 111), K("end", 107), K("pg dn", 109), GAP, K("7", 71), K("8", 72), K("9", 73), K("-", 74)],
    [K("", ()), K("", ()), K("", ()), GAP, K("4", 75), K("5", 76), K("6", 77), K("+", 78)],
    [K("", ()), K("↑", 103), K("", ()), GAP, K("1", 79), K("2", 80), K("3", 81), K("enter", 96)],
    [K("←", 105), K("↓", 108), K("→", 106), GAP, K("0", 82, 2.0), K(".", 83), K("", ())],
]
ROW_H = [0.6, 1, 1, 1, 1, 1]         # the function row is half height on the keyboard


def has_keypad(d):
    return bool(re.search(r"numeric keypad", d.get("product", ""), re.I))


def layout(d):
    """[(rows, x offset in key units)] for this model."""
    if has_keypad(d):
        return [([FN_ROW] + MAIN + [BOTTOM_FULL], 0.0), (KEYPAD, 14.9)]
    return [([FN_ROW] + MAIN + [BOTTOM], 0.0)]


def all_keys(d):
    """Physical keys to check: (label, codes) for every key with a code."""
    keys = []
    for rows, _x in layout(d):
        for row in rows:
            for label, _w, codes, stack in row:
                for lab, c in (stack or [(label, codes)]):
                    if c:
                        keys.append((lab or "space", c))
    return keys


def ioc(nr, size):
    return (3 << 30) | (size << 16) | (ord("H") << 8) | nr


HIDIOCGFEATURE = lambda size: ioc(0x07, size)    # noqa: E731
HIDIOCSFEATURE = lambda size: ioc(0x06, size)    # noqa: E731


CHARGE_CHECK = "Charges on the cable"
CHARGE_WAIT = 30         # seconds on the cable without charging before the check fails


def battery(d, addr=None):
    """(percent, charging) - see battery_status."""
    b = battery_status(d, addr)
    return (b[0], b[1] == "Charging") if b else None


def battery_status(d, addr=None):
    """(percent, status) - status as Linux reports it: Charging, Discharging, Full, Not charging -
    from the cable or over Bluetooth, or None.
    Linux names the battery after the unit's serial number when it reports one over HID, and
    after the HID device otherwise (hid-0003:05AC:0267.0012-battery), so a battery that sits
    under this unit's USB device counts too. Never one from another device."""
    base = os.path.realpath(d["sysdir"]) + "/" if d.get("sysdir") else None
    idents = [i for i in (d.get("serial"), addr and addr.lower()) if i]
    for p in sorted(glob.glob("/sys/class/power_supply/hid-*")):
        name = os.path.basename(p)
        mine = any(name.startswith(f"hid-{i}-battery") for i in idents) or \
            (base and os.path.realpath(p + "/device").startswith(base))
        if not mine:
            continue
        cap = read_file(p + "/capacity")
        if cap.isdigit():
            return int(cap), read_file(p + "/status")
    return None


class NameAccess:
    """Reads and writes the Bluetooth name of a Magic Keyboard or Magic Mouse over the cable."""

    def __init__(self, d):
        self.d = d

    def node(self):
        """The hidraw node of the device's first USB interface (where the name lives)."""
        base = os.path.basename(self.d["sysdir"])
        for h in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
            real = os.path.realpath(h + "/device")
            if real.startswith(self.d["sysdir"] + "/") and f"/{base}:1.0/" in real:
                return "/dev/" + os.path.basename(h)
        return None

    def _get(self, fd, rid):
        buf = bytearray(256)
        buf[0] = rid
        n = fcntl.ioctl(fd, HIDIOCGFEATURE(len(buf)), buf, True)
        return bytes(buf[:n])

    def read(self):
        """{'now': name in use, 'set': name written to the keyboard (None = never renamed),
        'address': Bluetooth address} - raises OSError (e.g. PermissionError)."""
        node = self.node()
        if not node:
            raise FileNotFoundError("its USB connection isn't there yet")
        fd = os.open(node, os.O_RDWR)
        try:
            now, setr = self._get(fd, NAME_NOW), self._get(fd, NAME_SET)
        finally:
            os.close(fd)
        if len(now) != NAME_NOW_LEN or now[0] != NAME_NOW or len(setr) != NAME_SET_LEN or setr[0] != NAME_SET:
            raise OSError("its name settings aren't laid out like the known models")
        name_set = None
        if any(setr[1:]):
            name_set = setr[2:2 + min(setr[1], NAME_MAX)].decode("utf-8", "replace")
        return {"now": now[13:].split(b"\0")[0].decode("utf-8", "replace"), "set": name_set,
                "address": ":".join(f"{b:02X}" for b in now[4:10])}

    def write(self, name):
        """Store a new Bluetooth name; returns (name before, new name)."""
        raw = name.encode("utf-8")
        if not raw or len(raw) > NAME_MAX:
            raise ValueError(f"the name must be 1 to {NAME_MAX} characters")
        cur = self.read()                       # also checks the layout before writing anything
        rep = bytes([NAME_SET, len(raw)]) + raw + bytes(NAME_SET_LEN - 2 - len(raw))
        fd = os.open(self.node(), os.O_RDWR)
        try:
            fcntl.ioctl(fd, HIDIOCSFEATURE(len(rep)), bytearray(rep), True)
            back = self._get(fd, NAME_SET)
        finally:
            os.close(fd)
        if back != rep:
            raise OSError("it didn't keep the new name")
        return cur, name


class KeyboardMixin:
    """Magic Keyboard page; mixed into the main window."""

    def keyboard_init(self):
        self.kb_state = {}
        self.kb_watch = None
        GLib.timeout_add_seconds(5, self.kb_battery_tick)    # the level can show up a moment late
        self.charge_seen = {}        # (key, plug) -> when it was first seen on the cable
        GLib.timeout_add_seconds(3, self.charge_tick)

    def charge_tick(self):
        """Magic Keyboards and Mice on the cable: does the battery charge? Charging - or full - is
        a pass; still not charging after CHARGE_WAIT seconds is a fail. Unplugged sooner, no result."""
        now = time.time()
        for d in self.devices:
            if d["category"] not in ("keyboard", "mouse") or d.get("via") == "bluetooth" or \
                    d.get("plug") == "bluetooth" or self.cert_is_tool(d["key"]):
                continue
            since = self.charge_seen.setdefault((d["key"], d.get("plug")), now)
            r = self.cert_rec(d["key"], create=False)
            if r and r["marks"].get(CHARGE_CHECK, ("",))[0] == "pass":
                continue
            b = battery_status(d)
            if not b:
                continue
            cap, status = b
            if status == "Charging":
                self.cert_mark(d, CHARGE_CHECK, "pass", f"Charging on the cable at {cap}%")
            elif status in ("Full", "Not charging") and cap >= 95:
                self.cert_mark(d, CHARGE_CHECK, "pass", f"Full ({cap}%) on the cable")
            elif now - since > CHARGE_WAIT and (not r or CHARGE_CHECK not in r["marks"]):
                self.cert_mark(d, CHARGE_CHECK, "fail", f"Not charging after {CHARGE_WAIT} s on the cable "
                               f"({cap}%, {status.lower() or 'no status'}) - check the port and the cable")
        return True

    def kb_sub_text(self, d):
        sub = f"Serial {d['serial'] or '?'}  ·  USB id {d['vid']}:{d['pid']}"
        bat = battery(d)
        if bat:
            sub += f"  ·  battery {bat[0]}%" + (" (charging)" if bat[1] else "")
        return sub

    def kb_battery_tick(self):
        d = self.current()
        if d and d["category"] == "keyboard":
            self.k_sub.set_text(self.kb_sub_text(d))
        return True

    def kb_info(self, d):
        s = self.kb_state.get(d["key"])
        if s is None or s.get("plug") != d.get("plug"):
            s = {"plug": d.get("plug"), "seen": set(), "other": set(), "name": None, "err": None,
                 "name_at_start": None, "renamed_to": None, "listen": "starting"}
            self.kb_state[d["key"]] = s
        return s

    def keyboard_devices_changed(self, devs):
        keys = {d["key"] for d in devs if d["category"] == "keyboard"}
        for k in list(self.kb_state):
            if k not in keys:
                del self.kb_state[k]
        if self.kb_watch and self.kb_watch[0] not in keys:
            self.kb_stop()

    # ---------------------------------------------------------- page
    def build_keyboard_page(self):
        outer = Gtk.ScrolledWindow()
        outer.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page.set_border_width(16)
        outer.add(page)
        self.k_title = lbl()
        self.k_sub = dim(lbl(selectable=True))
        page.pack_start(self.k_title, False, False, 0)
        page.pack_start(self.k_sub, False, False, 0)

        f1 = Gtk.Frame(label=" Bluetooth name ")
        b1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        b1.set_border_width(10)
        f1.add(b1)
        self.k_name = lbl(markup=True, wrap=True, selectable=True)
        b1.pack_start(self.k_name, False, False, 0)
        row = Gtk.Box(spacing=8)
        self.k_reset = Gtk.Button(label="Reset name")
        self.k_reset.get_style_context().add_class("suggested-action")
        self.k_reset.connect("clicked", lambda *_: self.kb_rename(self.current(), None))
        row.pack_start(self.k_reset, False, False, 0)
        self.k_entry = Gtk.Entry()
        self.k_entry.set_max_length(NAME_MAX)
        self.k_entry.set_placeholder_text("or type another name")
        self.k_entry.connect("activate", lambda *_: self.kb_rename(self.current(), self.k_entry.get_text()))
        row.pack_start(self.k_entry, True, True, 0)
        b = Gtk.Button(label="Set this name")
        b.connect("clicked", lambda *_: self.kb_rename(self.current(), self.k_entry.get_text()))
        row.pack_start(b, False, False, 0)
        b1.pack_start(row, False, False, 0)
        b1.pack_start(dim(lbl("While the cable is plugged in the keyboard's Bluetooth is off. A new name is "
                              "broadcast once you unplug it and switch it off and on.", wrap=True)), False, False, 0)
        page.pack_start(f1, False, False, 0)

        f2 = Gtk.Frame(label=" Keys ")
        b2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        b2.set_border_width(10)
        f2.add(b2)
        b2.pack_start(lbl("Press every key. Each one lights up when it registers. While this page is open "
                          "the keyboard doesn't type anywhere else.", wrap=True), False, False, 0)
        self.k_canvas = Gtk.DrawingArea()
        self.k_canvas.set_size_request(-1, 330)
        self.k_canvas.connect("draw", self.kb_draw)
        b2.pack_start(self.k_canvas, False, False, 0)
        self.k_keys = lbl(markup=True, wrap=True)
        b2.pack_start(self.k_keys, False, False, 0)
        row2 = Gtk.Box(spacing=8)
        b = Gtk.Button(label="Clear")
        b.connect("clicked", lambda *_: self.kb_clear())
        row2.pack_start(b, False, False, 0)
        b2.pack_start(row2, False, False, 0)
        page.pack_start(f2, False, False, 0)
        return outer

    def keyboard_select(self, d):
        self.k_title.set_markup(f"<big><b>{GLib.markup_escape_text(display_name(d))}</b></big>")
        self.k_sub.set_text(self.kb_sub_text(d))
        self.k_reset.set_label(f"Reset name to “{factory_name(d)}”")
        s = self.kb_info(d)
        self.kb_read_name(d)
        self.kb_listen(d)
        self.kb_refresh(d)
        if s["name_at_start"] is None and s["name"]:
            s["name_at_start"] = s["name"]["now"]

    def kb_read_name(self, d):
        s = self.kb_info(d)
        try:
            s["name"], s["err"] = NameAccess(d).read(), None
        except PermissionError:
            s["name"], s["err"] = None, "noperm"
        except OSError as e:
            s["name"], s["err"] = None, str(e)
        if s["name"] and s["name_at_start"] is None:
            s["name_at_start"] = s["name"]["now"]
            if s["name"]["now"] != factory_name(d):
                self.log(f"[{short_name(d)}] this keyboard calls itself “{s['name']['now']}” over Bluetooth")

    def kb_name_text(self, d):
        s = self.kb_info(d)
        if s["err"] == "noperm":
            return ("No permission to read the keyboard's name. Run <b>./install.sh</b> again (it adds access "
                    "for Apple keyboards on the cable), then unplug and replug the keyboard.")
        if s["err"]:
            return "Can't read the name: " + GLib.markup_escape_text(s["err"])
        if not s["name"]:
            return "Reading the name…"
        n, factory = s["name"], factory_name(d)
        esc = GLib.markup_escape_text
        now, pending = n["now"], n["set"]
        if pending is not None and pending != now:
            text = (f"Name now: <b>{esc(now) or '(blank)'}</b>\nNext time it starts it uses: "
                    f"<b>{esc(pending) or '(blank)'}</b>")
            final = pending
        else:
            text = f"Name it broadcasts: <b>{esc(now) or '(blank)'}</b>"
            final = now
        if final == factory:
            text += "   ✓ the factory name"
        elif not final:
            text += f"\n⚠ The name is blank - reset it to “{esc(factory)}” before it's sold."
        else:
            text += f"\n⚠ That isn't the factory name (“{esc(factory)}”) - reset it before it's sold."
        text += f"\n<small>Bluetooth address {n['address']}</small>"
        return text

    def kb_rename(self, d, name):
        if not d or d["category"] != "keyboard":
            return
        name = (name or "").strip() or factory_name(d)
        self.task(d, self._kb_rename, d, name)

    def _kb_rename(self, d, name):
        s = self.kb_info(d)
        try:
            cur, new = NameAccess(d).write(name)
        except PermissionError:
            self.log("No permission to write to the keyboard - run ./install.sh again, then replug it.")
            return False
        except (OSError, ValueError) as e:
            self.log(f"Couldn't rename it: {e}")
            return False
        s["renamed_to"] = new
        was = cur["set"] if cur["set"] is not None else cur["now"]
        self.log(f"Bluetooth name changed from “{was or '(blank)'}” to “{new}”. Unplug the keyboard and "
                 "switch it off and on to start using it.")
        self.cert_mark(d, "Bluetooth name reset" if new == factory_name(d) else "Bluetooth name changed", "pass",
                       f"“{was or '(blank)'}” → “{new}”")

        def _done():
            self.kb_read_name(d)
            if d["key"] == self.selected_key:
                self.kb_refresh(d)
            return False
        GLib.idle_add(_done)
        return f"✓ Name set to “{new}”"

    # ---------------------------------------------------------- keys
    def kb_listen(self, d):
        if self.kb_watch and self.kb_watch[0] == d["key"]:
            return
        self.kb_stop()
        nodes = event_nodes(d["sysdir"])
        key = d["key"]
        w = InputWatcher(nodes, lambda t, c, v: GLib.idle_add(self.kb_event, key, t, c, v),
                         lambda st: GLib.idle_add(self.kb_listen_state, key, st), grab=True)
        self.kb_watch = (key, w)

    def kb_stop(self):
        if self.kb_watch:
            self.kb_watch[1].stop()
        self.kb_watch = None

    def kb_listen_state(self, key, st):
        d = self.device(key)
        if d:
            self.kb_info(d)["listen"] = st
            if key == self.selected_key:
                self.kb_refresh(d)
        return False

    def kb_event(self, key, t, code, value):
        d = self.device(key)
        if not d or t != 1 or value != 1:
            return False
        s = self.kb_info(d)
        known = {c for _l, codes in all_keys(d) for c in codes}
        first = not s["seen"] and not s["other"]
        (s["seen"] if code in known else s["other"]).add(code)
        if first:
            self.log(f"[{short_name(d)}] keys registering ✓")
        total, done = self.kb_counts(d)
        self.set_row_status(key, f"keys {done}/{total}")
        if done == total and not s.get("all_logged"):
            s["all_logged"] = True
            self.log(f"[{short_name(d)}] all {total} keys work ✓")
        if key == self.selected_key:
            self.k_canvas.queue_draw()
            self.kb_refresh(d)
        return False

    def kb_counts(self, d):
        s = self.kb_info(d)
        keys = all_keys(d)
        return len(keys), sum(1 for _l, codes in keys if s["seen"] & set(codes))

    def kb_clear(self):
        d = self.current()
        if d and d["category"] == "keyboard":
            s = self.kb_info(d)
            s["seen"], s["other"], s["all_logged"] = set(), set(), False
            self.set_row_status(d["key"], "")
            self.k_canvas.queue_draw()
            self.kb_refresh(d)

    def kb_refresh(self, d):
        s = self.kb_info(d)
        self.k_name.set_markup(self.kb_name_text(d))
        total, done = self.kb_counts(d)
        missing = [lab for lab, codes in all_keys(d) if not s["seen"] & set(codes)]
        if s["listen"] == "noperm":
            text = "No permission to read the keys. Log out and back in once after installing."
        elif done == total:
            text = f"<b>✓ All {total} keys work.</b>"
        else:
            text = f"<b>{done} of {total} keys</b> registered."
            if done and len(missing) <= 12:
                text += "  Still to press: " + GLib.markup_escape_text(", ".join(missing))
        if s["other"]:
            text += f"  <small>(also {len(s['other'])} other key code(s))</small>"
        self.k_keys.set_markup(text)

    def kb_colors(self, widget):
        """The theme's own colours, so the key map matches the rest of the window (dark or light)."""
        ctx = widget.get_style_context()
        fg = ctx.get_color(Gtk.StateFlags.NORMAL)

        def look(*names, fallback):
            for n in names:
                ok, c = ctx.lookup_color(n)
                if ok:
                    return (c.red, c.green, c.blue)
            return fallback
        accent = look("accent_bg_color", "theme_selected_bg_color", fallback=(0.62, 0.55, 0.95))
        accent_fg = look("accent_fg_color", "theme_selected_fg_color", fallback=(1, 1, 1))
        return (fg.red, fg.green, fg.blue), accent, accent_fg

    @staticmethod
    def _rounded(cr, x, y, w, h, r):
        r = min(r, w / 2, h / 2)
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -1.5708, 0)
        cr.arc(x + w - r, y + h - r, r, 0, 1.5708)
        cr.arc(x + r, y + h - r, r, 1.5708, 3.1416)
        cr.arc(x + r, y + r, r, 3.1416, 4.7124)
        cr.close_path()

    def kb_draw(self, widget, cr):
        d = self.current()
        if not d or d["category"] != "keyboard":
            return False
        s = self.kb_info(d)
        W, H = widget.get_allocated_width(), widget.get_allocated_height()
        fg, accent, accent_fg = self.kb_colors(widget)
        blocks = layout(d)
        units_w = max(x + max(sum(k[1] for k in r) for r in rows) for rows, x in blocks)
        units_h = sum(ROW_H)
        u = min((W - 8) / units_w, (H - 8) / units_h, 52)     # key size; not bigger than a real one looks
        ox, oy = (W - units_w * u) / 2, (H - units_h * u) / 2
        gap, radius = max(3, u * 0.1), u * 0.2
        font = widget.get_style_context().get_font(Gtk.StateFlags.NORMAL)

        def key(label, codes, kx, ky, kw, kh):
            hit = bool(s["seen"] & set(codes))
            self._rounded(cr, kx, ky, kw, kh, min(radius, kh * 0.35))
            if hit:
                cr.set_source_rgb(*accent)
                cr.fill()
            else:
                cr.set_source_rgba(*fg, 0.07)
                cr.fill_preserve()
                cr.set_source_rgba(*fg, 0.14)
                cr.set_line_width(1)
                cr.stroke()
            if label:
                lay = widget.create_pango_layout(label)
                f = font.copy()
                size = u * (0.3 if len(label) <= 2 else 0.22)
                f.set_absolute_size(max(7, min(size, kh * 0.55)) * Pango.SCALE)
                if hit:
                    f.set_weight(Pango.Weight.BOLD)
                lay.set_font_description(f)
                tw, th = lay.get_pixel_size()
                cr.set_source_rgb(*accent_fg) if hit else cr.set_source_rgba(*fg, 0.85)
                cr.move_to(kx + (kw - tw) / 2, ky + (kh - th) / 2)
                PangoCairo.show_layout(cr, lay)

        for rows, bx in blocks:
            y = 0.0
            for ri, row in enumerate(rows):
                rh = ROW_H[ri] if ri < len(ROW_H) else 1
                x = bx
                for label, w, codes, stack in row:
                    kx, ky, kw, kh = ox + x * u + gap / 2, oy + y * u + gap / 2, w * u - gap, rh * u - gap
                    if stack:
                        sh = (rh * u - gap * len(stack)) / len(stack)
                        for n, (lab, c) in enumerate(stack):
                            key(lab, c, kx, ky + n * (sh + gap), kw, sh)
                    elif codes:
                        key(label, codes, kx, ky, kw, kh)
                    x += w
                y += rh
        return False
