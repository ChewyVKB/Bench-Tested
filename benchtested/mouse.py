"""Apple Magic Mice: reset the Bluetooth name the mouse stores in itself, then check clicks,
scrolling, two-finger swipes, tracking and the whole touch surface.

A Magic Mouse 2 sends nothing but its battery level over the cable (its port is on the
bottom, so it can't be used while plugged in anyway). So the test has two stages:
  1. On the cable: the app reads the mouse's own Bluetooth address and name, and resets
     the name (same feature reports as the Magic Keyboard - see keyboard.py).
  2. Unplugged: the app pairs with THAT address only - the one read off the cable - and
     reads the clicks, scrolling and touches over Bluetooth. It never lists or touches any
     other Bluetooth device, so a mouse or keyboard someone uses with this computer is
     left alone. When the mouse is done (or the app closes) the pairing is removed again.
The mouse stays in the list while it's unplugged, so its results and certificate carry on."""

import fcntl
import struct

from .common import *  # noqa: F401,F403
from .labels import factory_name
from .gtkutil import GLib, Gtk, Pango, dim, lbl
from .inputdev import InputWatcher
from .keyboard import NAME_MAX, NameAccess, PangoCairo

try:
    from gi.repository import Gio
except Exception:  # pragma: no cover
    Gio = None

EV_SYN, EV_KEY, EV_REL, EV_ABS = 0, 1, 2, 3
BTN_LEFT, BTN_RIGHT, BTN_MIDDLE = 0x110, 0x111, 0x112
REL_X, REL_Y, REL_HWHEEL, REL_WHEEL = 0, 1, 6, 8
ABS_MT_SLOT, ABS_MT_POSITION_X, ABS_MT_POSITION_Y, ABS_MT_TRACKING_ID = 0x2f, 0x35, 0x36, 0x39

# (id, tile label, what it means) - in the order the tiles are drawn, four to a row
CHECKS = [("left", "Left click", "left click"), ("right", "Right click", "right click"),
          ("swipe_left", "Swipe ←", "two-finger swipe left"), ("swipe_right", "Swipe →", "two-finger swipe right"),
          ("scroll_up", "Scroll ↑", "scroll up"), ("scroll_down", "Scroll ↓", "scroll down"),
          ("scroll_left", "Scroll ←", "scroll left"), ("scroll_right", "Scroll →", "scroll right"),
          ("move_up", "Move ↑", "moves up"), ("move_down", "Move ↓", "moves down"),
          ("move_left", "Move ←", "moves left"), ("move_right", "Move →", "moves right")]
CHECK_NAMES = {c: n for c, _l, n in CHECKS}
SCROLL_NEED = 3          # scroll steps in a direction
MOVE_NEED = 600          # movement counts in a direction (a few cm on the desk)
SWIPE_FRAC = 0.2         # two fingers move this share of the surface's width
GRID_COLS, GRID_ROWS = 6, 4      # touch-area cells
TOUCH_FRAC = 0.4         # the part of the driver's touch range a finger reaches on the top (the front)
TRACK_SCALE = 0.9        # pixels the dot in the tracking box moves per movement count
TRAIL = 90               # points kept in the dot's trail


def EVIOCGABS(axis):
    return 0x80184540 + axis        # _IOR('E', 0x40 + axis, struct input_absinfo)


def abs_range(node, axis):
    try:
        fd = os.open(node, os.O_RDONLY | os.O_NONBLOCK)
        try:
            _v, lo, hi = struct.unpack("6i", fcntl.ioctl(fd, EVIOCGABS(axis), bytes(24)))[:3]
        finally:
            os.close(fd)
        return (lo, hi) if hi > lo else None
    except OSError:
        return None


def bt_event_nodes(addr):
    """/dev/input/event* of the Bluetooth device with this address (and nothing else)."""
    want = addr.lower()
    nodes = []
    for ev in glob.glob("/sys/class/input/event*"):
        if read_file(ev + "/device/uniq").lower() == want:
            nodes.append("/dev/input/" + os.path.basename(ev))
    return sorted(nodes)


def battery(d, addr=None):
    """Battery percent and whether it's charging, from the cable or over Bluetooth."""
    for ident in filter(None, (d.get("serial"), addr and addr.lower())):
        for p in glob.glob(f"/sys/class/power_supply/hid-{ident}-battery*"):
            cap = read_file(p + "/capacity")
            if cap.isdigit():
                return int(cap), read_file(p + "/status") == "Charging"
    return None


# ------------------------------------------------------------------ Bluetooth (BlueZ)
BLUEZ, DEV1, ADAPTER1 = "org.bluez", "org.bluez.Device1", "org.bluez.Adapter1"
AGENT_PATH = "/dev/benchtested/agent"
AGENT_XML = """<node><interface name="org.bluez.Agent1">
<method name="Release"/>
<method name="RequestPinCode"><arg type="o" direction="in"/><arg type="s" direction="out"/></method>
<method name="DisplayPinCode"><arg type="o" direction="in"/><arg type="s" direction="in"/></method>
<method name="RequestPasskey"><arg type="o" direction="in"/><arg type="u" direction="out"/></method>
<method name="DisplayPasskey"><arg type="o" direction="in"/><arg type="u" direction="in"/><arg type="q" direction="in"/></method>
<method name="RequestConfirmation"><arg type="o" direction="in"/><arg type="u" direction="in"/></method>
<method name="RequestAuthorization"><arg type="o" direction="in"/></method>
<method name="AuthorizeService"><arg type="o" direction="in"/><arg type="s" direction="in"/></method>
<method name="Cancel"/>
</interface></node>"""


class BtError(Exception):
    pass


def bt_message(e):
    """A readable reason from a BlueZ error."""
    text = str(getattr(e, "message", e))
    m = re.search(r"org\.bluez\.Error\.(\w+)(?::\s*(.*))?", text)
    if not m:
        return text
    return {"AuthenticationFailed": "the mouse turned the pairing down - switch it off and on and try again",
            "AuthenticationCanceled": "the pairing was cancelled",
            "ConnectionAttemptFailed": "the mouse didn't answer - switch it off and on and try again",
            "NotReady": "Bluetooth on this computer isn't ready",
            "InProgress": "already busy pairing"}.get(m.group(1), m.group(2) or m.group(1))


class Bluetooth:
    """Pairs and connects only the addresses it's given. The pairing agent it registers
    is used for the pairings this app starts, and says yes only to those devices."""

    def __init__(self):
        if Gio is None:
            raise BtError("Gio (part of PyGObject) is missing")
        self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        self.allowed = set()         # device object paths the agent may accept
        self.agent = None

    def call(self, path, iface, method, args=None, reply=None, timeout=10000):
        try:
            v = self.bus.call_sync(BLUEZ, path, iface, method, args,
                                   GLib.VariantType(reply) if reply else None,
                                   Gio.DBusCallFlags.NONE, timeout, None)
        except GLib.Error as e:
            raise BtError(bt_message(e)) from None
        return v.unpack() if v is not None else None

    def objects(self):
        return self.call("/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects",
                         reply="(a{oa{sa{sv}}})")[0]

    def adapter(self):
        objs = self.objects()
        ads = sorted(p for p, ifs in objs.items() if ADAPTER1 in ifs)
        if not ads:
            raise BtError("this computer has no Bluetooth (or the Bluetooth service isn't running)")
        powered = [p for p in ads if objs[p][ADAPTER1].get("Powered")]
        if not powered:
            raise BtError("Bluetooth is switched off on this computer - switch it on and try again")
        return powered[0]

    @staticmethod
    def dev_path(adapter, addr):
        return f"{adapter}/dev_{addr.upper().replace(':', '_')}"

    def device(self, path):
        return self.objects().get(path, {}).get(DEV1)

    # ---- the agent (call from the GTK thread: its answers run in the main loop)
    def ensure_agent(self):
        if self.agent:
            return
        info = Gio.DBusNodeInfo.new_for_xml(AGENT_XML).interfaces[0]
        self.agent = self.bus.register_object(AGENT_PATH, info, self._agent_call, None, None)
        try:
            self.call("/org/bluez", "org.bluez.AgentManager1", "RegisterAgent",
                      GLib.Variant("(os)", (AGENT_PATH, "NoInputNoOutput")))
        except BtError as e:
            if "Already" not in str(e):
                raise

    def _agent_call(self, _conn, _sender, _path, _iface, method, params, inv):
        args = params.unpack() if params is not None else ()
        dev = args[0] if args else None
        if method in ("Release", "Cancel"):
            inv.return_value(None)
        elif dev not in self.allowed:
            inv.return_dbus_error("org.bluez.Error.Rejected", "not a device Bench Tested is pairing")
        elif method == "RequestPinCode":
            inv.return_value(GLib.Variant("(s)", ("0000",)))      # first-generation Magic Mouse
        elif method == "RequestPasskey":
            inv.return_value(GLib.Variant("(u)", (0,)))
        else:                                                       # just-works pairing
            inv.return_value(None)

    # ---- the jobs (call from a worker thread)
    def pair_and_connect(self, addrs, status, cancelled, timeout=60):
        """Find one of these addresses, pair and connect it. Returns (address, name).

        The mouse only keeps a new pairing if its input connection opens on the same link
        straight away: pairing first and connecting later gets every connection refused
        ("Permission denied" in bluetoothd's log). So a pairing left over from before is
        tried once, then removed, and the mouse is paired and connected back to back."""
        ad = self.adapter()
        paths = {self.dev_path(ad, a): a for a in addrs}
        for p, a in paths.items():                      # still paired from before?
            dp = self.device(p)
            if dp and dp.get("Paired"):
                self.allowed.add(p)
                status("connecting")
                try:
                    self.call(p, DEV1, "Connect", timeout=20000)
                    return a, (self.device(p) or {}).get("Name")
                except BtError:
                    pass
        self.remove(addrs)
        status("searching")
        try:
            self.call(ad, ADAPTER1, "SetDiscoveryFilter",
                      GLib.Variant("(a{sv})", ({"Transport": GLib.Variant("s", "bredr")},)))
        except BtError:
            pass
        try:
            self.call(ad, ADAPTER1, "StartDiscovery")
        except BtError as e:
            if "busy" not in str(e) and "InProgress" not in str(e):
                raise
        found = None
        try:
            end = time.time() + timeout
            while not found and time.time() < end and not cancelled():
                objs = self.objects()
                for p, a in paths.items():
                    dp = objs.get(p, {}).get(DEV1)
                    if dp and dp.get("RSSI") is not None:       # heard just now
                        found = (p, a)
                if not found:
                    time.sleep(0.3)
        finally:
            try:
                self.call(ad, ADAPTER1, "StopDiscovery")
            except BtError:
                pass
        if cancelled():
            raise BtError("stopped")
        if not found:
            raise BtError("the mouse didn't show up. Plug it into the cable for a few seconds, unplug it, "
                          "switch it off and on, and try again")
        path, addr = found
        self.allowed.add(path)
        status("pairing")
        self.call(path, DEV1, "Pair", timeout=60000)
        try:
            self.call(path, DEV1, "Connect", timeout=30000)     # at once, on the same link
        except BtError as e:
            if "lready" not in str(e):
                raise
        try:
            self.call(path, "org.freedesktop.DBus.Properties", "Set",
                      GLib.Variant("(ssv)", (DEV1, "Trusted", GLib.Variant("b", True))))
        except BtError:
            pass
        return addr, (self.device(path) or {}).get("Name")

    def remove(self, addrs):
        """Unpair (and so disconnect) these addresses. True if one was paired."""
        ad = self.adapter()
        objs = self.objects()
        done = False
        for a in addrs:
            p = self.dev_path(ad, a)
            if p in objs:
                self.call(ad, ADAPTER1, "RemoveDevice", GLib.Variant("(o)", (p,)))
                done = True
            self.allowed.discard(p)
        return done


def addr_forms(addr):
    """The address as the mouse stores it, and byte-reversed (Bluetooth stacks differ)."""
    rev = ":".join(reversed(addr.split(":")))
    return [addr] if rev == addr else [addr, rev]


# ------------------------------------------------------------------ the page
class MouseMixin:
    """Magic Mouse page; mixed into the main window."""

    def mouse_init(self):
        self.mm_state = {}
        self.mm_last = {}            # key -> the mouse as last seen on the cable
        self.mm_watch = None         # (key, InputWatcher, nodes)
        self.mm_dog = 0              # when the input watchdog last looked
        self.mm_bt = None
        self.mm_lock = threading.Lock()
        self.mm_dirty = False        # new input since the drawings were last redrawn
        self.mm_text_dirty = False   # ... since the text was last updated
        GLib.timeout_add(200, self.mm_tick)
        leftover = self.cfg.get("mouse_paired") or []
        if leftover:                 # the app closed in the middle of a test last time
            self.in_thread(self._mm_unpair_addrs, list(leftover))

    def mm_info(self, d):
        s = self.mm_state.get(d["key"])
        if s is None:
            s = {"name": None, "err": None, "name_at_start": None, "addr": None,
                 "bt": "idle", "bt_msg": "", "bt_addr": None, "bt_name": None,
                 "done": set(), "scroll": {}, "move": {}, "cells": set(), "contacts": {}, "slot": 0,
                 "swipe_x": None, "ranges": None, "listen": None, "logged": False,
                 "dot": None, "trail": []}
            self.mm_state[d["key"]] = s
        return s

    def mm_bluetooth(self):
        if self.mm_bt is None:
            self.mm_bt = Bluetooth()
        return self.mm_bt

    def mouse_extend(self, devs):
        """Keep a tested mouse in the list after it's unplugged (it's tested over Bluetooth)."""
        present = {d["key"] for d in devs}
        for d in devs:
            if d["category"] == "mouse" and d["serial"]:
                self.mm_last[d["key"]] = dict(d, via="cable")
                s = self.mm_info(d)
                if not s["addr"] and s["err"] != "noperm":
                    self.mm_read_name(d)     # learn the address on the cable, page open or not
        out = list(devs)
        for key, last in self.mm_last.items():
            s = self.mm_state.get(key)
            if key not in present and s and s.get("addr"):
                out.append(dict(last, plug="bluetooth", lp=None, via="bluetooth"))
        order = {c: i for i, (c, _t) in enumerate(CATEGORIES)}
        out.sort(key=lambda d: (order.get(d["category"], 99), d["brand"], d["product"], d["key"]))
        return out

    def mouse_devices_changed(self, devs):
        keys = {d["key"] for d in devs if d["category"] == "mouse"}
        for k in list(self.mm_state):
            if k not in keys:
                del self.mm_state[k]
        if self.mm_watch and self.mm_watch[0] not in keys:
            self.mm_stop()

    def mouse_quit(self):
        self.mm_stop()
        addrs = [a for s in self.mm_state.values() if s.get("bt_addr") for a in [s["bt_addr"]]]
        addrs += self.cfg.get("mouse_paired") or []
        if addrs:
            self._mm_unpair_addrs(addrs)

    def _mm_unpair_addrs(self, addrs):
        try:
            self.mm_bluetooth().remove(addrs)
        except BtError:
            return
        left = [a for a in self.cfg.get("mouse_paired") or [] if a not in addrs]
        self.cfg["mouse_paired"] = left
        if not left:
            self.cfg.pop("mouse_paired", None)
        save_config(self.cfg)

    # ---------------------------------------------------------- page
    def build_mouse_page(self):
        outer = Gtk.ScrolledWindow()
        outer.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page.set_border_width(16)
        outer.add(page)
        self.m_title = lbl()
        self.m_sub = dim(lbl(selectable=True))
        page.pack_start(self.m_title, False, False, 0)
        page.pack_start(self.m_sub, False, False, 0)

        f1 = Gtk.Frame(label=" Bluetooth name ")
        b1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        b1.set_border_width(10)
        f1.add(b1)
        self.m_name = lbl(markup=True, wrap=True, selectable=True)
        b1.pack_start(self.m_name, False, False, 0)
        self.m_name_row = Gtk.Box(spacing=8)
        self.m_reset = Gtk.Button(label="Reset name")
        self.m_reset.get_style_context().add_class("suggested-action")
        self.m_reset.connect("clicked", lambda *_: self.mm_rename(self.current(), None))
        self.m_name_row.pack_start(self.m_reset, False, False, 0)
        self.m_entry = Gtk.Entry()
        self.m_entry.set_max_length(NAME_MAX)
        self.m_entry.set_placeholder_text("or type another name")
        self.m_entry.connect("activate", lambda *_: self.mm_rename(self.current(), self.m_entry.get_text()))
        self.m_name_row.pack_start(self.m_entry, True, True, 0)
        b = Gtk.Button(label="Set this name")
        b.connect("clicked", lambda *_: self.mm_rename(self.current(), self.m_entry.get_text()))
        self.m_name_row.pack_start(b, False, False, 0)
        b1.pack_start(self.m_name_row, False, False, 0)
        page.pack_start(f1, False, False, 0)

        f2 = Gtk.Frame(label=" Bluetooth test ")
        b2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        b2.set_border_width(10)
        f2.add(b2)
        self.m_bt = lbl(markup=True, wrap=True)
        b2.pack_start(self.m_bt, False, False, 0)
        row = Gtk.Box(spacing=8)
        self.m_connect = Gtk.Button(label="Connect over Bluetooth")
        self.m_connect.get_style_context().add_class("suggested-action")
        self.m_connect.connect("clicked", lambda *_: self.mm_connect(self.current()))
        row.pack_start(self.m_connect, False, False, 0)
        self.m_done = Gtk.Button(label="Done - unpair it")
        self.m_done.set_tooltip_text("Remove the pairing from this computer and take the mouse off the list")
        self.m_done.connect("clicked", lambda *_: self.mm_finish(self.current()))
        row.pack_start(self.m_done, False, False, 0)
        b2.pack_start(row, False, False, 0)
        page.pack_start(f2, False, False, 0)

        f3 = Gtk.Frame(label=" Clicks, scrolling and touch ")
        b3 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        b3.set_border_width(10)
        f3.add(b3)
        b3.pack_start(lbl("Click both sides, slide one finger up, down, left and right, swipe two fingers "
                          "left and right, move the mouse around the desk, and run a finger over the whole "
                          "touch area. While this page is open the mouse moves the dot in the box instead of "
                          "the pointer, so its clicks and scrolling stay out of the way.", wrap=True),
                      False, False, 0)
        self.m_canvas = Gtk.DrawingArea()
        self.m_canvas.set_size_request(-1, self.mm_layout(2000)["H"])
        self.m_canvas.connect("draw", self.mm_draw)
        self.m_canvas.connect("size-allocate", self.mm_resize)
        self.m_canvas.add_tick_callback(self.mm_frame_tick)
        b3.pack_start(self.m_canvas, False, False, 0)
        self.m_checks = lbl(markup=True, wrap=True)
        b3.pack_start(self.m_checks, False, False, 0)
        row3 = Gtk.Box(spacing=8)
        b = Gtk.Button(label="Clear")
        b.connect("clicked", lambda *_: self.mm_clear())
        row3.pack_start(b, False, False, 0)
        b3.pack_start(row3, False, False, 0)
        page.pack_start(f3, False, False, 0)
        return outer

    def mouse_select(self, d):
        self.m_title.set_markup(f"<big><b>{GLib.markup_escape_text(display_name(d))}</b></big>")
        self.m_reset.set_label(f"Reset name to “{factory_name(d)}”")
        if d.get("via") != "bluetooth":
            self.mm_read_name(d)
        else:
            self.mm_listen(d)
        self.mm_refresh(d)

    def mm_read_name(self, d):
        s = self.mm_info(d)
        try:
            s["name"], s["err"] = NameAccess(d).read(), None
        except PermissionError:
            s["name"], s["err"] = None, "noperm"
        except OSError as e:
            s["name"], s["err"] = None, str(e)
        if s["name"]:
            s["addr"] = s["name"]["address"]
            if s["name_at_start"] is None:
                s["name_at_start"] = s["name"]["now"]
                if s["name"]["now"] != factory_name(d):
                    self.log(f"[{short_name(d)}] this mouse calls itself “{s['name']['now']}” over Bluetooth")

    def mm_final_name(self, s):
        n = s["name"]
        if not n:
            return None
        return n["set"] if n["set"] is not None else n["now"]

    def mm_name_text(self, d):
        s = self.mm_info(d)
        esc = GLib.markup_escape_text
        factory = factory_name(d)
        if s["err"] == "noperm":
            return ("No permission to read the mouse's name. Run <b>./install.sh</b> again (it adds access "
                    "for Apple devices on the cable), then unplug and replug the mouse.")
        if s["err"]:
            return "Can't read the name: " + esc(s["err"])
        if not s["name"]:
            return "Reading the name…"
        n = s["name"]
        now, pending = n["now"], n["set"]
        if pending is not None and pending != now:
            text = (f"Name now: <b>{esc(now) or '(blank)'}</b>\nNext time it starts it uses: "
                    f"<b>{esc(pending) or '(blank)'}</b>")
        else:
            text = f"Name it broadcasts: <b>{esc(now) or '(blank)'}</b>"
        final = self.mm_final_name(s)
        if final == factory:
            text += "   ✓ the factory name"
        elif not final:
            text += f"\n⚠ The name is blank - reset it to “{esc(factory)}” before it's sold."
        else:
            text += f"\n⚠ That isn't the factory name (“{esc(factory)}”) - reset it before it's sold."
        if s["bt_name"] is not None:
            ok = s["bt_name"] == factory
            text += (f"\nHeard over Bluetooth: <b>{esc(s['bt_name']) or '(blank)'}</b>   "
                     + ("✓ confirmed" if ok else "⚠ not the factory name yet"))
        text += f"\n<small>Bluetooth address {n['address']}</small>"
        if d.get("via") == "bluetooth":
            text += "\n<small>Plug the cable back in to change the name.</small>"
        else:
            text += ("\n<small>While the cable is plugged in the mouse's Bluetooth is off. A new name is "
                     "used once you unplug it and switch it off and on.</small>")
        return text

    def mm_rename(self, d, name):
        if not d or d["category"] != "mouse" or d.get("via") == "bluetooth":
            return
        name = (name or "").strip() or factory_name(d)
        self.task(d, self._mm_rename, d, name)

    def _mm_rename(self, d, name):
        try:
            cur, new = NameAccess(d).write(name)
        except PermissionError:
            self.log("No permission to write to the mouse - run ./install.sh again, then replug it.")
            return False
        except (OSError, ValueError) as e:
            self.log(f"Couldn't rename it: {e}")
            return False
        was = cur["set"] if cur["set"] is not None else cur["now"]
        self.log(f"Bluetooth name changed from “{was or '(blank)'}” to “{new}”. It's used once the mouse is "
                 "unplugged and switched off and on.")
        self.cert_mark(d, "Bluetooth name reset" if new == factory_name(d) else "Bluetooth name changed", "pass",
                       f"“{was or '(blank)'}” → “{new}”")

        def _done():
            self.mm_read_name(d)
            if d["key"] == self.selected_key:
                self.mm_refresh(d)
            return False
        GLib.idle_add(_done)
        return f"✓ Name set to “{new}”"

    # ---------------------------------------------------------- Bluetooth
    def mm_connect(self, d):
        if not d or d["category"] != "mouse":
            return
        s = self.mm_info(d)
        if d.get("via") != "bluetooth":
            self.log(f"[{short_name(d)}] unplug the mouse first, then switch it off and on.")
            return
        if not s["addr"] or s["bt"] in ("searching", "pairing", "connecting"):
            return
        try:
            bt = self.mm_bluetooth()
            bt.ensure_agent()
        except (BtError, GLib.Error) as e:
            s["bt"], s["bt_msg"] = "error", bt_message(e)
            self.mm_refresh(d)
            return
        s["bt"], s["bt_msg"] = "searching", ""
        self.mm_refresh(d)
        self.in_thread(self._mm_connect, d, bt, prefix=f"[{short_name(d)}] ")

    def _mm_connect(self, d, bt):
        key = d["key"]
        s = self.mm_info(d)

        def status(st):
            s["bt"] = st
            GLib.idle_add(self._mm_refresh_key, key)

        forms = addr_forms(s["addr"])
        paired = self.cfg.setdefault("mouse_paired", [])
        for a in forms:                       # remembered first, so a crash still cleans up
            if a not in paired:
                paired.append(a)
        save_config(self.cfg)
        try:
            addr, name = bt.pair_and_connect(forms, status, lambda: key not in self.mm_state)
        except BtError as e:
            s["bt"], s["bt_msg"] = "error", str(e)
            self.log(f"Bluetooth: {e}")
            GLib.idle_add(self._mm_refresh_key, key)
            return
        s["bt_addr"], s["bt_name"] = addr, name
        self.cfg["mouse_paired"] = [a for a in paired if a == addr or a not in forms]
        save_config(self.cfg)
        status("waiting")
        end = time.time() + 15
        while not bt_event_nodes(addr) and time.time() < end:
            time.sleep(0.3)
        if not bt_event_nodes(addr):
            s["bt"], s["bt_msg"] = "error", "it paired, but no mouse input showed up - try Connect again"
            GLib.idle_add(self._mm_refresh_key, key)
            return
        s["bt"] = "connected"
        self.log(f"Connected over Bluetooth as “{name or '(blank)'}”")
        if name is not None:
            ok = name == factory_name(d)
            self.cert_mark(d, "Bluetooth name heard over the air", "pass" if ok else "fail", f"“{name or '(blank)'}”")
        GLib.idle_add(self._mm_connected, key)

    def _mm_connected(self, key):
        d = self.device(key)
        if d and key == self.selected_key:
            self.mm_listen(d)
            self.mm_refresh(d)
        return False

    def _mm_refresh_key(self, key):
        d = self.device(key)
        if d and key == self.selected_key:
            self.mm_refresh(d)
        return False

    def mm_finish(self, d):
        if not d or d["category"] != "mouse":
            return
        s = self.mm_info(d)
        if self.mm_watch and self.mm_watch[0] == d["key"]:
            self.mm_stop()
        addrs = addr_forms(s["addr"]) if s["addr"] else []

        def _work():
            if addrs:
                try:
                    if self.mm_bluetooth().remove(addrs):
                        self.log("Bluetooth pairing removed from this computer")
                except BtError as e:
                    self.log(f"Couldn't remove the Bluetooth pairing: {e}")
                    return
                left = [a for a in self.cfg.get("mouse_paired") or [] if a not in addrs]
                self.cfg["mouse_paired"] = left
                if not left:
                    self.cfg.pop("mouse_paired", None)
                save_config(self.cfg)

            def _gone():
                s["bt"], s["bt_addr"] = "idle", None
                if d.get("via") == "bluetooth":         # off the list - the certificate follows by itself
                    self.mm_last.pop(d["key"], None)
                    s["addr"] = None
                    self.dev_sig = None
                    self.refresh_devices()
                elif d["key"] == self.selected_key:
                    self.mm_refresh(d)
                return False
            GLib.idle_add(_gone)
        self.in_thread(_work, prefix=f"[{short_name(d)}] ")

    # ---------------------------------------------------------- input
    def mm_listen(self, d):
        s = self.mm_info(d)
        if s["bt"] != "connected" or not s["bt_addr"]:
            return
        if self.mm_watch and self.mm_watch[0] == d["key"]:
            return
        self.mm_stop()
        nodes = bt_event_nodes(s["bt_addr"])
        if not nodes:
            s["bt"], s["bt_msg"] = "error", "the mouse disconnected - switch it on and click Connect again"
            return
        for n in nodes:
            rx, ry = abs_range(n, ABS_MT_POSITION_X), abs_range(n, ABS_MT_POSITION_Y)
            if rx and ry:
                s["ranges"] = (rx, ry)
        key = d["key"]
        s["listen"] = None
        w = InputWatcher(nodes, lambda t, c, v: self.mm_event(key, t, c, v),
                         lambda st: GLib.idle_add(self.mm_listen_state, key, st), grab=True,
                         types=(EV_SYN, EV_KEY, EV_REL, EV_ABS))
        self.mm_watch = (key, w, sorted(nodes))

    def mm_stop(self):
        if self.mm_watch:
            self.mm_watch[1].stop()
        self.mm_watch = None

    def mm_listen_state(self, key, st):
        d = self.device(key)
        if not d:
            return False
        s = self.mm_info(d)
        s["listen"] = st
        if st == "gone":
            self.mm_watch = None
            s["bt"], s["bt_msg"] = "error", ("the mouse disconnected (it may have gone to sleep) - click it "
                                             "or switch it off and on, then Connect again")
        if key == self.selected_key:
            self.mm_refresh(d)
        return False

    def mm_pass(self, d, s, check):
        """Mark one check done (runs in the input thread)."""
        if check in s["done"]:
            return
        s["done"].add(check)
        if len(s["done"]) == 1:
            self.log(f"[{short_name(d)}] mouse input registering ✓")
        if len(s["done"]) == len(CHECKS) and not s["logged"]:
            s["logged"] = True
            self.log(f"[{short_name(d)}] all clicks, scrolling, swipes and tracking work ✓")
        self.set_row_status(d["key"], f"checks {len(s['done'])}/{len(CHECKS)}")

    def mm_event(self, key, t, code, value):
        """Every input event from the mouse, in the input thread."""
        d = self.device(key)
        if not d:
            return
        s = self.mm_info(d)
        with self.mm_lock:
            if t == EV_KEY and value == 1:
                if code == BTN_LEFT:
                    self.mm_pass(d, s, "left")
                elif code == BTN_RIGHT:
                    self.mm_pass(d, s, "right")
            elif t == EV_REL:
                if code in (REL_WHEEL, REL_HWHEEL) and value:
                    way = ("scroll_up" if value > 0 else "scroll_down") if code == REL_WHEEL else \
                          ("scroll_right" if value > 0 else "scroll_left")
                    s["scroll"][way] = s["scroll"].get(way, 0) + 1
                    if s["scroll"][way] >= SCROLL_NEED:
                        self.mm_pass(d, s, way)
                elif code in (REL_X, REL_Y) and value:
                    way = ("move_right" if value > 0 else "move_left") if code == REL_X else \
                          ("move_down" if value > 0 else "move_up")
                    s["move"][way] = s["move"].get(way, 0) + abs(value)
                    if s["dot"] is None:
                        s["dot"] = [0.0, 0.0]
                    s["dot"][code] += value * TRACK_SCALE       # REL_X = 0, REL_Y = 1
                    s["trail"].append(tuple(s["dot"]))
                    del s["trail"][:-TRAIL]
                    if s["move"][way] >= MOVE_NEED:
                        self.mm_pass(d, s, way)
            elif t == EV_ABS:
                c = s["contacts"]
                if code == ABS_MT_SLOT:
                    s["slot"] = value
                elif code == ABS_MT_TRACKING_ID:
                    if value < 0:
                        c.pop(s["slot"], None)
                    else:
                        c[s["slot"]] = [None, None]
                elif code in (ABS_MT_POSITION_X, ABS_MT_POSITION_Y) and s["slot"] in c:
                    c[s["slot"]][0 if code == ABS_MT_POSITION_X else 1] = value
            elif t == EV_SYN and code == 0:
                self.mm_frame(d, s)
            self.mm_dirty = self.mm_text_dirty = True

    def mm_frame(self, d, s):
        """End of one touch frame: touch-surface cells and two-finger swipes."""
        pts = [p for p in s["contacts"].values() if p[0] is not None and p[1] is not None]
        if s["ranges"]:
            (x0, x1), (y0, y1) = s["ranges"]
            for x, y in pts:
                cx = min(GRID_COLS - 1, max(0, int((x - x0) / (x1 - x0) * GRID_COLS)))
                cy = min(GRID_ROWS - 1, max(0, int((y - y0) / ((y1 - y0) * TOUCH_FRAC) * GRID_ROWS)))
                s["cells"].add((cx, cy))
            if len(pts) == 2:
                mx = (pts[0][0] + pts[1][0]) / 2
                if s["swipe_x"] is None:
                    s["swipe_x"] = mx
                elif abs(mx - s["swipe_x"]) > SWIPE_FRAC * (x1 - x0):
                    self.mm_pass(d, s, "swipe_right" if mx > s["swipe_x"] else "swipe_left")
                    s["swipe_x"] = mx
            elif not pts:
                s["swipe_x"] = None

    def mm_frame_tick(self, _widget, _clock):
        """Every screen refresh: redraw the dot and tiles if the mouse sent anything."""
        if self.mm_dirty:
            self.mm_dirty = False
            d = self.current()
            if d and d["category"] == "mouse":
                self.m_canvas.queue_draw()
        return True

    def mm_tick(self):
        now = time.time()
        if now - self.mm_dog > 0.8:
            self.mm_dog = now
            self.mm_watchdog()
        if self.mm_text_dirty:
            self.mm_text_dirty = False
            d = self.current()
            if d and d["category"] == "mouse":
                self.mm_refresh(d, name=False)
        return True

    def mm_watchdog(self):
        """Keep listening to the selected mouse without needing to click off it and back:
        start over when its input connections change (a second one shows up after the
        first, or one wasn't ready to open yet), and pick it up again by itself when it
        wakes up and reconnects after dropping off."""
        d = self.current()
        if not d or d["category"] != "mouse":
            return
        s = self.mm_info(d)
        addr = s.get("bt_addr")
        if not addr or s["bt"] not in ("connected", "error"):
            return
        nodes = sorted(bt_event_nodes(addr))
        if not nodes:
            return
        w = self.mm_watch if self.mm_watch and self.mm_watch[0] == d["key"] else None
        if w and w[2] == nodes and s.get("listen") not in ("none", "noperm"):
            return                                   # already listening to all of it
        if s["bt"] == "error":
            self.log(f"[{short_name(d)}] mouse is back on Bluetooth - listening again")
        s["bt"], s["bt_msg"] = "connected", ""
        self.mm_stop()
        self.mm_listen(d)
        self.mm_refresh(d)

    def mm_clear(self):
        d = self.current()
        if d and d["category"] == "mouse":
            s = self.mm_info(d)
            with self.mm_lock:
                s["done"], s["scroll"], s["move"], s["cells"], s["logged"] = set(), {}, {}, set(), False
                s["dot"], s["trail"] = None, []
            self.set_row_status(d["key"], "")
            self.m_canvas.queue_draw()
            self.mm_refresh(d)

    def mm_coverage(self, s):
        return round(100 * len(s["cells"]) / (GRID_COLS * GRID_ROWS))

    # ---------------------------------------------------------- text
    def mm_refresh(self, d, name=True):
        s = self.mm_info(d)
        bat = battery(d, s.get("bt_addr"))
        sub = f"Serial {d['serial'] or '?'}  ·  USB id {d['vid']}:{d['pid']}"
        if bat:
            sub += f"  ·  battery {bat[0]}%" + (" (charging)" if bat[1] else "")
        self.m_sub.set_text(sub)
        if name:
            self.m_name.set_markup(self.mm_name_text(d))
            self.m_name_row.set_visible(d.get("via") != "bluetooth")
        on_cable = d.get("via") != "bluetooth"
        st = s["bt"]
        esc = GLib.markup_escape_text
        if on_cable and st not in ("connected",):
            text = ("<b>1.</b> Reset the name above if it needs it.\n<b>2.</b> Unplug the mouse - it stays "
                    "on the list.\n<b>3.</b> Switch it off and on (the switch underneath).\n<b>4.</b> Click "
                    "<b>Connect over Bluetooth</b>.")
            if not s["addr"]:
                text = "Reading the mouse's Bluetooth address from the cable…"
        elif st == "idle":
            text = ("Switch the mouse off and on (the switch underneath), then click <b>Connect over "
                    "Bluetooth</b>. Only this mouse is paired - its address came from the cable.")
        elif st == "searching":
            text = ("Looking for this mouse… If it isn't found in a few seconds, plug it into the cable for a "
                    "moment, unplug it and switch it off and on.")
        elif st == "pairing":
            text = "Found it - pairing…"
        elif st in ("connecting", "waiting"):
            text = "Paired - connecting…"
        elif st == "connected":
            text = f"<b>✓ Connected over Bluetooth</b> ({esc(s['bt_addr'] or '')}). Test it below."
        else:
            text = f"⚠ {esc(s['bt_msg'] or 'Bluetooth problem')}"
        if st == "connected" or s["bt_addr"]:
            text += "\n<small>When you're done, click <b>Done - unpair it</b> so it doesn't stay paired here.</small>"
        self.m_bt.set_markup(text)
        busy = st in ("searching", "pairing", "connecting", "waiting")
        self.m_connect.set_sensitive(not on_cable and not busy and st != "connected" and bool(s["addr"]))
        self.m_connect.set_label("Connect again" if st == "error" else "Connect over Bluetooth")
        self.m_done.set_visible(bool(s["bt_addr"]) or not on_cable)
        done = s["done"]
        if s["listen"] == "noperm":
            text = "No permission to read the mouse. Log out and back in once after installing."
        elif len(done) == len(CHECKS):
            text = f"<b>✓ All {len(CHECKS)} checks pass.</b>"
        else:
            text = f"<b>{len(done)} of {len(CHECKS)} checks</b> pass."
            missing = [n for c, _l, n in CHECKS if c not in done]
            if done:
                text += "  Still to do: " + esc(", ".join(missing))
        if s["cells"]:
            text += f"  Touch surface: {self.mm_coverage(s)}% touched."
        self.m_checks.set_markup(text)

    # ---------------------------------------------------------- drawing
    @staticmethod
    def mm_layout(W):
        """Where things go on the canvas, for a canvas W pixels wide: the touch area, the
        tiles, then the tracking box on the same row - or under the tiles if it's too narrow."""
        pad, gap, sp = 8, 8, 24
        mw = 200                                     # touch area
        cols, rows = 4, (len(CHECKS) + 3) // 4
        gx = pad + mw + sp
        tw = max(60, min(140, (W - gx - pad - gap * (cols - 1)) / cols))
        th = 66
        gw, gh = cols * tw + gap * (cols - 1), rows * th + gap * (rows - 1)
        room = W - (gx + gw + sp) - pad
        if room >= 240:                              # same row, as tall as the tiles
            track = (gx + gw + sp, pad, min(room, 440), gh)
            H = gh + 2 * pad
        else:                                        # under the tiles
            track = (gx, pad + gh + 16, gw, 170)
            H = pad + gh + 16 + 170 + pad
        mh = mw * 0.72
        return {"H": H, "zone": (pad, pad + (gh - mh) / 2 - 8, mw, mh), "grid": (gx, pad, tw, th, gap, cols),
                "track": track}

    def mm_resize(self, widget, alloc):
        want = self.mm_layout(alloc.width)["H"]
        if widget.get_size_request()[1] != want:
            GLib.idle_add(widget.set_size_request, -1, want)

    def mm_draw(self, widget, cr):
        d = self.current()
        if not d or d["category"] != "mouse":
            return False
        s = self.mm_info(d)
        W, H = widget.get_allocated_width(), widget.get_allocated_height()
        fg, accent, accent_fg = self.kb_colors(widget)
        font = widget.get_style_context().get_font(Gtk.StateFlags.NORMAL)
        with self.mm_lock:
            done, cells = set(s["done"]), set(s["cells"])
            pts = [tuple(p) for p in s["contacts"].values() if None not in p]
            scroll, move = dict(s["scroll"]), dict(s["move"])

        # the touch area on the front of the mouse, seen from above, with the touched cells lit
        L = self.mm_layout(W)
        mx, my, mw, mh = L["zone"]
        rt, rb = mw * 0.46, 14                       # round front, flatter back edge

        def zone():
            cr.new_sub_path()
            cr.arc(mx + mw - rt, my + rt, rt, -1.5708, 0)
            cr.arc(mx + mw - rb, my + mh - rb, rb, 0, 1.5708)
            cr.arc(mx + rb, my + mh - rb, rb, 1.5708, 3.1416)
            cr.arc(mx + rt, my + rt, rt, 3.1416, 4.7124)
            cr.close_path()
        zone()
        cr.set_source_rgba(*fg, 0.07)
        cr.fill_preserve()
        cr.set_source_rgba(*fg, 0.14)
        cr.set_line_width(1)
        cr.stroke_preserve()
        cr.save()
        cr.clip()
        cw, ch = mw / GRID_COLS, mh / GRID_ROWS
        for cx, cy in cells:
            cr.rectangle(mx + cx * cw, my + cy * ch, cw + 0.5, ch + 0.5)
        cr.set_source_rgba(*accent, 0.55)
        cr.fill()
        if s["ranges"]:
            (x0, x1), (y0, y1) = s["ranges"]
            for x, y in pts:
                px = mx + (x - x0) / (x1 - x0) * mw
                py = my + min(1, (y - y0) / ((y1 - y0) * TOUCH_FRAC)) * mh
                cr.arc(px, py, max(6, mw * 0.05), 0, 6.2832)
                cr.set_source_rgb(*accent)
                cr.fill()
        cr.restore()
        cr.set_source_rgba(*fg, 0.14)                     # the seam between the two "buttons"
        cr.move_to(mx + mw / 2, my + mh * 0.06)
        cr.line_to(mx + mw / 2, my + mh * 0.7)
        cr.stroke()
        lay = widget.create_pango_layout("touch area")
        f = font.copy()
        f.set_absolute_size(11 * Pango.SCALE)
        lay.set_font_description(f)
        tw, _th = lay.get_pixel_size()
        cr.set_source_rgba(*fg, 0.5)
        cr.move_to(mx + (mw - tw) / 2, my + mh + 6)
        PangoCairo.show_layout(cr, lay)

        # the check tiles, four to a row, filling up as they get closer to passing
        gx, gy, tw, th, gap, cols = L["grid"]
        for i, (cid, label, _n) in enumerate(CHECKS):
            tx = gx + (i % cols) * (tw + gap)
            ty = gy + (i // cols) * (th + gap)
            hit = cid in done
            part = 0.0
            if not hit and cid.startswith("scroll_"):
                part = min(1, scroll.get(cid, 0) / SCROLL_NEED)
            elif not hit and cid.startswith("move_"):
                part = min(1, move.get(cid, 0) / MOVE_NEED)
            self._rounded(cr, tx, ty, tw, th, min(12, th * 0.25))
            if hit:
                cr.set_source_rgb(*accent)
                cr.fill()
            else:
                cr.set_source_rgba(*fg, 0.07)
                cr.fill_preserve()
                cr.set_source_rgba(*fg, 0.14)
                cr.set_line_width(1)
                cr.stroke()
                if part:
                    cr.save()
                    self._rounded(cr, tx, ty, tw, th, min(12, th * 0.25))
                    cr.clip()
                    cr.rectangle(tx, ty + th - 5, tw * part, 5)
                    cr.set_source_rgba(*accent, 0.8)
                    cr.fill()
                    cr.restore()
            lay = widget.create_pango_layout(label)
            f = font.copy()
            f.set_absolute_size(max(8, min(15, th * 0.24)) * Pango.SCALE)
            if hit:
                f.set_weight(Pango.Weight.BOLD)
            lay.set_font_description(f)
            lw, lh = lay.get_pixel_size()
            cr.set_source_rgb(*accent_fg) if hit else cr.set_source_rgba(*fg, 0.85)
            cr.move_to(tx + (tw - lw) / 2, ty + (th - lh) / 2)
            PangoCairo.show_layout(cr, lay)
        self.mm_paint_track(widget, cr, s, fg, accent, *L["track"])
        return False

    def mm_paint_track(self, widget, cr, s, fg, accent, x0, y0, bw, bh):
        """The tracking box: a dot that follows the mouse, with a fading trail. The dot
        starts in the middle and stays inside the box (it slides along an edge)."""
        self._rounded(cr, x0, y0, bw, bh, 12)
        cr.set_source_rgba(*fg, 0.05)
        cr.fill_preserve()
        cr.set_source_rgba(*fg, 0.14)
        cr.set_line_width(1)
        cr.stroke()
        with self.mm_lock:
            # keep the dot inside: pull the whole path back when it runs over an edge
            if s["dot"] is not None:
                lim_x, lim_y = bw / 2 - 12, bh / 2 - 12
                dx = max(-lim_x, min(lim_x, s["dot"][0])) - s["dot"][0]
                dy = max(-lim_y, min(lim_y, s["dot"][1])) - s["dot"][1]
                if dx or dy:
                    s["dot"] = [s["dot"][0] + dx, s["dot"][1] + dy]
                    s["trail"] = [(x + dx, y + dy) for x, y in s["trail"]]
            dot, trail = (tuple(s["dot"]) if s["dot"] else None), list(s["trail"])
        cx, cy = x0 + bw / 2, y0 + bh / 2
        if dot is None:
            lay = widget.create_pango_layout("Move the mouse -\na dot follows it here")
            lay.set_alignment(Pango.Alignment.CENTER)
            tw, th = lay.get_pixel_size()
            cr.set_source_rgba(*fg, 0.5)
            cr.move_to(cx - tw / 2, cy - th / 2)
            PangoCairo.show_layout(cr, lay)
            return
        cr.save()
        self._rounded(cr, x0, y0, bw, bh, 12)
        cr.clip()
        n = len(trail)
        cr.set_line_width(3)
        cr.set_line_cap(1)          # round
        for i in range(1, n):
            cr.set_source_rgba(*accent, 0.6 * i / n)
            cr.move_to(cx + trail[i - 1][0], cy + trail[i - 1][1])
            cr.line_to(cx + trail[i][0], cy + trail[i][1])
            cr.stroke()
        cr.arc(cx + dot[0], cy + dot[1], 8, 0, 6.2832)
        cr.set_source_rgb(*accent)
        cr.fill()
        cr.restore()
