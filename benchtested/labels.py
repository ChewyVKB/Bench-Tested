"""Product labels: make, model, model number (A number for Apple gear), serial number with a
barcode, and the test result - printed on a Dymo picked as the label printer, so whoever lists
the unit can tell what it is. Printed by itself after a certificate for devices that have no
asset tag (they're tracked by serial number); any device can print one with Print label."""

import csv
import os
import tempfile

from .common import *  # noqa: F401,F403
from .gtkutil import GLib, Gtk, lbl
from .printers import model_key, queue_sizes, resolve_size

# Device types whose label prints by itself after their certificate is made
AUTO_LABEL = {"keyboard", "mouse"}

# Apple's model (A) number printed on the unit - it isn't reported over USB - and the model's
# full name, by USB id. The ids are Linux's (drivers/hid/hid-ids.h); the A numbers are matched
# to them by model and year. The first Magic Mouse (A1296, 2009) isn't here: it runs on AA
# batteries and has no port, so it's never on the cable. Ids not listed are asked for once and
# remembered.
MODELS = {
    # Magic Mouse: the 2015 Lightning model launched as "Magic Mouse 2" (Apple's spec page now
    # calls it just "Magic Mouse", and units report either). All are named "Magic Mouse", the
    # 2024 USB-C model "Magic Mouse (USB-C)", on the label and as the Bluetooth name they're
    # reset to, so every unit of a model ends up with the same name.
    "05ac:0269": ("A1657", "Magic Mouse", ""),
    "05ac:0323": ("A3204", "Magic Mouse (USB-C)", ""),
    # Magic Keyboard: the same - the model's plain name, "(USB-C)" for the 2024 USB-C models.
    # The A number tells the Lightning generations apart.
    "05ac:0267": ("A1644", "Magic Keyboard", ""),                                    # 2015
    "05ac:026c": ("A1843", "Magic Keyboard with Numeric Keypad", ""),                # 2017
    "05ac:029c": ("A2450", "Magic Keyboard", ""),                                    # 2021
    "05ac:029a": ("A2449", "Magic Keyboard with Touch ID", ""),                      # 2021
    "05ac:029f": ("A2520", "Magic Keyboard with Touch ID and Numeric Keypad", ""),   # 2021
    "05ac:0320": ("A3203", "Magic Keyboard (USB-C)", ""),                            # 2024
    "05ac:0321": ("A3118", "Magic Keyboard with Touch ID (USB-C)", ""),
    "05ac:0322": ("A3119", "Magic Keyboard with Touch ID and Numeric Keypad (USB-C)", ""),
}
MODEL_NUMBERS = {uid: m[0] for uid, m in MODELS.items()}


def factory_name(d):
    """The name a unit's Bluetooth name is reset to: its model's name, or what it reports."""
    m = MODELS.get(f"{d['vid']}:{d['pid']}")
    return m[1] if m else d["product"]

BAR_IN, BAR_SHORT = 1.5, 2.0     # how a bar is trimmed by one printer dot (see label_ops)

DEFAULT_LABEL = "dim:81x252"    # 30251 / 30252 / 30320 address labels, 1.12 x 3.50 in


def label_ops(L, S, info, dpi=300):
    """Drawing ops for a landscape label L x S points (top-left origin)."""
    m = max(4.0, S * 0.07)
    aw, avail = L - 2 * m, S - 2 * m
    ops = []
    dot = 72.0 / dpi
    serial = info.get("serial") or ""
    top = avail * 0.22
    num = info.get("model_number") or ""
    if num:
        nw = min(aw * 0.32, len(num) * top * 0.62)
        ops.append(("text", info["name"], m, m, aw - nw - 6, top, "Helvetica-Bold", 0))
        ops.append(("text", num, m + aw - nw, m, nw, top, "Helvetica-Bold", 2))
    else:
        ops.append(("text", info["name"], m, m, aw, top, "Helvetica-Bold", 0))
    y = m + top + avail * 0.05
    sn = avail * 0.15
    ops.append(("text", f"SN {serial or 'not reported'}", m, y, aw, sn, "Helvetica", 0))
    y += sn + avail * 0.05
    foot = avail * 0.12
    bh = S - m - foot - avail * 0.05 - y
    if serial and bh > 6:
        mw = int(aw * 0.94 / code128_width(serial) / dot) * dot
        if mw < dot:               # too long to fit at one dot per module: squeeze it
            mw = aw / code128_width(serial)
        x = m + (aw - code128_width(serial) * mw) / 2        # centred: blank space both ends for scanning
        # Every edge on the printer's dot grid (the page's far end is where the dots are counted
        # from), and every bar one dot thinner than it should be (its gaps one dot wider): the
        # thermal head's heat spreads each bar, and fattened bars close the gaps - it won't scan.
        # The rasteriser fills every dot the shape touches, so the bar is drawn 1.5 dots in from
        # its start and ends half a dot early: that comes out exactly one dot less (measured).
        x = L - round((L - x) / dot) * dot
        for is_bar, w in code128_modules(serial):
            if is_bar:
                ops.append(("fill", x + dot * BAR_IN, y, w * mw - dot * BAR_SHORT, bh))
            x += w * mw
    bits = [b for b in (info.get("result"), info.get("date"), info.get("cert_id")) if b]
    if bits:
        ops.append(("text", "   |   ".join(bits), m, S - m - foot, aw, foot, "Helvetica", 0))
    return ops


def label_ps(w_pt, h_pt, info, dpi=300):
    """PostScript page exactly the label size, the content running along the label."""
    turn = h_pt > w_pt
    L, S = (h_pt, w_pt) if turn else (w_pt, h_pt)
    p = ["%!PS-Adobe-3.0", f"%%BoundingBox: 0 0 {int(w_pt)} {int(h_pt)}",
         f"<< /PageSize [{w_pt} {h_pt}] >> setpagedevice"]
    if turn:
        p.append(f"{w_pt} 0 translate 90 rotate")
    p.append(f"/S {S} def")
    # (text) x y width size /font align  -> shrinks to fit the width; align 0 left, 1 centre, 2 right
    p.append("""/fit { /al exch def /fn exch def /sz exch def /ww exch def /yy exch def /xx exch def /s exch def
  fn findfont sz scalefont setfont
  s stringwidth pop dup ww gt { ww exch div sz mul /sz exch def fn findfont sz scalefont setfont } { pop } ifelse
  xx ww s stringwidth pop sub al 2 div mul add  S yy sub sz 0.78 mul sub  moveto s show } def""")
    for op in label_ops(L, S, info, dpi):
        if op[0] == "fill":
            _, x, y, w, h = op
            p.append(f"{x:.3f} {S - y - h:.2f} {w:.3f} {h:.2f} rectfill")
        else:
            _, s, x, y, w, size, font, al = op
            s = s.replace("\u2019", "'").encode("ascii", "replace").decode()    # the label fonts are plain ASCII
            p.append(f"({ps_escape(s)}) {x:.2f} {y:.2f} {w:.2f} {size:.2f} /{font} {al} fit")
    p.append("showpage")
    return "\n".join(p) + "\n"


class LabelMixin:
    """The label printer and product labels; mixed into the main window."""

    # ---------------------------------------------------------- the label printer
    def label_printer(self):
        """The Dymo picked as the label printer, if it's plugged in."""
        key = self.ccfg.get("label_printer")
        return next((d for d in self.devices if d["key"] == key), None) if key else None

    @staticmethod
    def label_printer_capable(d):
        return d["category"] == "printer" and d["brand"] == "Dymo"

    def label_set_printer(self, d, on):
        if on:
            self.ccfg["label_printer"] = d["key"]
            self.cert_recs.pop(d["key"], None)
            self.checked.discard(d["key"])
            self.log(f"[{short_name(d)}] is now the label printer. Product labels (make, model and serial "
                     "number) print on it.")
        elif self.ccfg.get("label_printer") == d["key"]:
            self.ccfg.pop("label_printer")
            self.log(f"[{short_name(d)}] is a printer under test again.")
        save_config(self.cfg)
        self.dev_sig = None              # move it to (or out of) the Bench part of the list
        self.refresh_devices()
        self.update_sensitivity()
        self.cert_bar_refresh()

    # ---------------------------------------------------------- model numbers
    def model_number(self, d):
        uid = f"{d['vid']}:{d['pid']}"
        return (self.cfg.get("model_numbers") or {}).get(uid) or MODEL_NUMBERS.get(uid, "")

    def set_model_number(self, d, num):
        num = num.strip().upper()
        if num == self.model_number(d):
            return
        nums = self.cfg.setdefault("model_numbers", {})
        uid = f"{d['vid']}:{d['pid']}"
        if num and num != MODEL_NUMBERS.get(uid):
            nums[uid] = num
        else:
            nums.pop(uid, None)
        save_config(self.cfg)
        if num:
            self.log(f"Model number {num} remembered for every {d['product']} (USB id {uid})")

    def wants_model_number(self, d):
        return d["vid"] == "05ac"        # Apple prints an A number on every unit

    # ---------------------------------------------------------- units tested before
    def prior_pass(self, d):
        """The unit's passing certificate from the register, if it already has one: a dict with
        cert_id, when (datetime), pdf - or None. Only for units with a serial number (one
        without can't be told apart from another of its model). Incomplete certificates are
        ignored; a FAIL after the PASS means it's treated as a new unit."""
        if not d.get("serial") or self.cert_is_tool(d["key"]):
            return None
        reg = os.path.join(os.path.expanduser(self.ccfg.get("folder") or DEFAULT_DIR), "certificate-register.csv")
        try:
            mtime = os.path.getmtime(reg)
        except OSError:
            return None
        cache = getattr(self, "_reg_cache", None)
        if not cache or cache[0] != (reg, mtime):
            try:
                with open(reg, newline="") as f:
                    rows = list(csv.DictReader(f))
            except (OSError, csv.Error):
                rows = []
            cache = self._reg_cache = ((reg, mtime), rows)
        uid = f"{d['vid']}:{d['pid']}"
        found = None
        for row in cache[1]:                               # oldest first
            if row.get("Serial number") != d["serial"] or (row.get("USB ID") or uid) != uid:
                continue
            if row.get("Result") == "PASS":
                found = row
            elif row.get("Result") == "FAIL":
                found = None
        if not found:
            return None
        try:
            when = datetime.datetime.strptime(found.get("Completed", ""), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            when = None
        return {"cert_id": found.get("Certificate", ""), "when": when, "pdf": found.get("PDF", "")}

    # ---------------------------------------------------------- labels
    def label_info(self, d, r):
        known = MODELS.get(f"{d['vid']}:{d['pid']}")
        model = r.get("model_in") or ((f"{known[1]} ({known[2]})" if known[2] else known[1]) if known else d["product"])
        brand = d["brand"].split(" (")[0]
        name = model if brand.split()[0].lower() in model.lower() else f"{brand} {model}"
        info = {"name": name, "model_number": self.model_number(d),
                "serial": d["serial"] or r.get("serial_in") or "",
                "date": datetime.date.today().strftime("%m/%d/%Y")}
        last = r.get("last_cert")                          # made in this session
        prior = None if last else self.prior_pass(d)
        if last:
            info["result"], info["cert_id"] = f"Tested {last[2]}", last[0]
        elif prior:                                        # tested before: its own date, not today's
            info["result"], info["cert_id"] = "Tested PASS", prior["cert_id"]
            if prior["when"]:
                info["date"] = prior["when"].strftime("%m/%d/%Y")
        return info

    def label_print(self, d, info):
        """Print a product label for d in the background (logs what happened)."""
        if not self.ccfg.get("label_printer") and not self.ask_label_printer():
            self.log(f"[{short_name(d)}] No label printer yet: plug in a Dymo, open its page and tick "
                     "Use as label printer.")
            return
        pd = self.label_printer()
        if not pd:
            self.log(f"[{short_name(d)}] The label printer isn't plugged in - the label wasn't printed.")
            return
        self.in_thread(self._label_print, d, pd, info, prefix=f"[{short_name(d)}] ")

    def _label_print(self, d, pd, info):
        queue = self.dymo_target_queue(pd)
        if not queue:
            self.log("Couldn't get the label printer ready - the label wasn't printed.")
            return
        sizes = queue_sizes(queue)
        sel = self.cfg.get("dymo_size_model", {}).get(model_key(pd)) or DEFAULT_LABEL
        s = resolve_size(sizes, sel) or resolve_size(sizes, DEFAULT_LABEL) if sizes else None
        if s:
            sname, w, h, _text = s
        else:
            sname, (w, h) = None, (81.0, 252.0)
        with tempfile.NamedTemporaryFile("w", suffix=".ps", delete=False) as f:
            f.write(label_ps(w, h, info))
            path = f.name
        r = run(["lp", "-d", queue] + (["-o", f"PageSize={sname}"] if sname else []) +
                ["-o", "DymoPrintDensity=Medium", "-o", "DymoPrintQuality=Text", path])   # a step lighter: crisp bars
        os.unlink(path)
        if r.returncode != 0:
            self.log("Label didn't print: " + (r.stderr.strip() or r.stdout.strip()))
            return
        self.log(f"Label printed: {info['name']}" + (f" {info['model_number']}" if info["model_number"] else "") +
                 f", SN {info['serial'] or 'not reported'}")

    def label_button(self):
        """Print label: asks for the model number once for Apple gear the app doesn't know yet."""
        d = self.current()
        if not d:
            return
        if self.wants_model_number(d) and not self.model_number(d):
            num = self.ask_model_number(d)
            if num is None:
                return
            self.set_model_number(d, num)
        self.label_print(d, self.label_info(d, self.cert_rec(d["key"])))

    def ask_label_printer(self):
        """No label printer picked yet: offer the Dymo that's plugged in (it could be one being
        tested, so ask rather than pick it). True if one was picked."""
        dymos = [x for x in self.devices if self.label_printer_capable(x)]
        if not dymos:
            return False
        dlg = Gtk.Dialog(title="Label printer", transient_for=self, modal=True)
        dlg.add_button("Not now", Gtk.ResponseType.CANCEL)
        for i, x in enumerate(dymos):
            dlg.add_button(f"Use {short_name(x)}", i)
        dlg.set_default_response(0)
        box = dlg.get_content_area()
        box.set_spacing(8)
        box.set_border_width(14)
        box.add(lbl("Which Dymo should print product labels? It's remembered, and that printer is then "
                    "part of the bench: it doesn't get test certificates itself. You can change it on the "
                    "printer's page (Use as label printer).", wrap=True))
        dlg.show_all()
        resp = dlg.run()
        dlg.destroy()
        if isinstance(resp, int) and 0 <= resp < len(dymos):
            self.label_set_printer(dymos[resp], True)
            return True
        return False

    def ask_model_number(self, d):
        dlg = Gtk.Dialog(title="Model number", transient_for=self, modal=True)
        dlg.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Print", Gtk.ResponseType.OK)
        dlg.set_default_response(Gtk.ResponseType.OK)
        box = dlg.get_content_area()
        box.set_spacing(8)
        box.set_border_width(14)
        box.add(lbl(f"What's the model number on the bottom of this {GLib.markup_escape_text(d['product'])}? "
                    "(e.g. A1657). It's remembered for every one like it.", wrap=True))
        e = Gtk.Entry()
        e.set_activates_default(True)
        e.set_placeholder_text("A number - leave empty to print without one")
        box.add(e)
        dlg.show_all()
        ok = dlg.run() == Gtk.ResponseType.OK
        num = e.get_text().strip()
        dlg.destroy()
        return num if ok else None
