# How it works

[← Back to README](../README.md)

Technical notes for the curious, and for anyone adding support for a new device.

## Contents

- [Overview](#overview)
- [Project layout](#project-layout)
- [Device detection](#device-detection)
- [Label printers](#label-printers)
- [Barcode scanners](#barcode-scanners)
- [Dictation mics](#dictation-mics)
- [Document scanners](#document-scanners)
- [Signature pads](#signature-pads)
- [Cameras and conference hubs](#cameras-and-conference-hubs)
- [Test certificates](#test-certificates)
- [Product labels](#product-labels)
- [Settings and files](#settings-and-files)
- [Adding a new device type](#adding-a-new-device-type)

## Overview

Bench Tested is plain **Python 3 + GTK 3** (PyGObject). It has no Python dependencies beyond what Ubuntu ships. It talks to hardware through standard Linux interfaces (sysfs, `/dev/usb/lp*`, `/dev/input`, `/dev/hidraw*`, serial ports, V4L2) and a few standard tools (CUPS, SANE, GStreamer, PipeWire).

Every device test runs on its own background thread. Results are handed back to the GTK main loop with `GLib.idle_add`, so the window never freezes. Only the device that's busy is locked.

## Project layout

```
Bench-Tested/
├── bench-tested              # launcher
├── benchtested/
│   ├── app.py                # main window, device list, Activity log, single-instance lock
│   ├── common.py             # USB scanning (sysfs), settings, shared helpers
│   ├── gtkutil.py            # small GTK helpers
│   ├── printers.py           # Zebra and Dymo
│   ├── barcode.py            # barcode scanners, test codes, test sheets, reset codes
│   ├── inputdev.py           # evdev and raw HID readers
│   ├── audio.py              # finding, recording and playing a device's own audio
│   ├── mic.py                # dictation mics
│   ├── docscan.py            # document scanners
│   ├── sigpad.py             # Topaz signature pads
│   ├── keyboard.py           # Apple Magic Keyboards: key map, Bluetooth name
│   ├── mouse.py              # Apple Magic Mice: Bluetooth pairing, clicks, scrolling, touch
│   ├── camera.py             # cameras and conference hubs
│   ├── certs.py              # per-unit test records, asset tags, certificate dialogs
│   ├── labels.py             # product labels on the bench Dymo, model numbers
│   └── certpdf.py            # the certificate PDF (ReportLab)
├── 70-bench-tested.rules     # udev rule (mic and pad access)
├── install.sh / uninstall.sh
└── docs/
```

## Device detection

`/sys/bus/usb/devices` is scanned every second. Each USB device is sorted into a category (printer, scanner, mic, docscan, sigpad, camera) by vendor and product ID, USB interface class and product name.

- A unit is identified by its **serial number**, or by its USB port when it has none.
- Each **plug-in** is identified separately (port + USB device number). Unplugging a unit and plugging in another identical one gives a fresh result, even in the same port.
- Linux nodes such as `/dev/input/event*` and `/dev/ttyUSB*` often appear a moment after the USB device, and permissions may arrive later still. Connections are retried every second until they succeed.

## Label printers

**Zebra.** Commands go straight to `/dev/usb/lp*`, without a print queue.

| Action | Command |
|---|---|
| Label size, resolution, serial, odometer, firmware | `^HH` configuration reply |
| Factory reset | `^JUF`, then `^JUS` sent separately |
| Calibration | `~JC` |
| Test label | ZPL (or EPL for older models) built for the exact label size and dpi |

**Software replug.** A factory reset or calibration makes a Zebra restart its USB connection, and Linux sometimes doesn't reconnect the `usblp` driver. When `/dev/usb/lp*` stays missing, or the printer stops answering, the app re-attaches the driver through usbfs (`USBDEVFS_CONNECT`), and if needed resets the USB connection (`USBDEVFS_RESET`), just like unplugging and replugging it. The udev rule grants access to Zebra USB devices for this.

**Dymo.** Printed through CUPS with the official `printer-driver-dymo`. Each model gets one queue, using a USB address without the serial number so any unit of that model uses it. When two identical units are plugged in at once, a separate queue is added for each. The label is a PostScript page at the exact label size.

**Printhead check band.** Thin diagonal lines that span the full width of the head, so between them they hit every dot. A dead dot leaves a white line. Unlike a solid black block, it has no heavy black areas, so it won't trip a weak power supply.

## Barcode scanners

- **Keyboard (HID) mode.** Read from `/dev/input/event*`, so each scan is tagged with the scanner that sent it. While Bench Tested is the active window, scanners are held with an exclusive grab (`EVIOCGRAB`), so scans don't also type into other windows. When another window becomes active, the grab is released and scanners type there as normal. The app ignores those scans.
- **Serial mode.** Read from `/dev/ttyACM*`.
- **HID POS mode.** Detected and reported, with a suggestion to switch to keyboard mode.
- **Test codes** are drawn with `zint`. A built-in Code 128 encoder is the fallback when `zint` is missing.
- **Test sheets** are ZPL spread over as many Zebra labels as needed, or a PostScript page for office printers.
- **Reset codes** are images or PDFs stored per model and shown for every unit of that model.

## Dictation mics

- **Audio.** The mic's own sound card is matched through sysfs and PipeWire (`pw-dump`). It's recorded and played back with GStreamer, falling back to `arecord` / `aplay`. The computer's built-in mic is never used.
- **Buttons.** Read from evdev, plus the mic's raw HID reports (`/dev/hidraw*`). Raw reports are decoded into press and release events. A button has to be held for 40 ms to count, and analog trackball and slider data is filtered out.
- **Trackball.** On PowerMic II/III it's a separate USB device behind the mic's own hub, found and read alongside the mic. The PowerMic 4 has it built in.
- **Model-specific handling.** A few models need their own rules, listed in `MIC_MODELS` in `mic.py`. The PowerMic 4 (`0554:0064`) sends its buttons as one bit each in a vendor-only HID report, alongside status bytes that change on their own, so only the button bytes are read. Every other mic uses the general rules above.

## Document scanners

`scanimage` (SANE) runs in batch mode, writing one PNG per page, and each page is shown as soon as it lands.

- **Blank page:** almost no ink.
- **Streak:** a run of columns that are dark from top to bottom. On a blank sheet that can only come from the scanner itself.

## Signature pads

Topaz serial pads use an FTDI USB-serial chip (`0403:6001`) whose serial number starts with `TOPAZ` or `eSign`. The port is configured with `stty`, including `clocal` so the modem carrier line is ignored.

Pen data arrives as **5-byte packets**:

| Byte | Content |
|---|---|
| 1 | Status: bit 0 = pen touching, bit 6 = pen in range (hover) |
| 2–3 | X, low then high, 7 bits each |
| 4–5 | Y, low then high, 7 bits each |

Models differ only in port speed:

| Profile | Settings |
|---|---|
| BSB (serial `TOPAZ…`) | 19200 baud, 7 data bits, odd parity, 1 stop bit |
| eSign | 115200 baud, 8 data bits, no parity, 1 stop bit |

**USB HID pads** (`06a8:0043`, *Topaz HID Tablet*) send the same 5-byte packets, tunnelled through 8-byte HID reports read from `/dev/hidraw*`:

| Byte | Content |
|---|---|
| 1 | How many of the following bytes are valid (usually 5) |
| 2–8 | The next bytes of the pen stream |

A packet can be split across two reports, so the payloads are joined before decoding. These pads report a slightly smaller area (about x 500–2270, y 450–985), so they get their own edge-check limits.

For an unknown serial model, each profile is tried in turn. The first one where at least 80% of packets decode cleanly is kept and remembered for that serial number.

## Apple Magic Keyboards

Listed when an Apple (`05ac`) USB device's product name contains *Magic Keyboard*. Only the USB bus is scanned, so Bluetooth keyboards never appear.

Keys are read from the keyboard's `/dev/input/event*` nodes, grabbed while the page is open. The function row counts either the F-key or the action printed on it, depending on the fn setting.

The Bluetooth name is in two HID feature reports on the first USB interface (`/dev/hidraw*` of interface 0), read and written with `HIDIOCGFEATURE` / `HIDIOCSFEATURE`. Apple doesn't document them; they were worked out on an A1644:

| Report | Size | Content |
|---|---|---|
| `0x37` | 66 bytes | `[0x37][length][name, zero-padded]`: the name to use. Writing it renames the keyboard. |
| `0x34` | 77 bytes | `[0x34][3 bytes][Bluetooth address, 6][3 bytes][name in use, 64]`: follows `0x37` after the keyboard restarts |

- A new keyboard has `0x37` all zeros. Writing zeros back does **not** restore the factory name (the keyboard then broadcasts an empty name), so a reset writes the factory name. That's the USB product name, for example *Magic Keyboard*.
- The keyboard's Bluetooth is off while the cable is plugged in. The new name is broadcast after it's unplugged and switched off and on.
- Report `0x35` holds the pairing key of the last Mac and is never read.
- Access comes from a `uaccess` rule for `hidraw` devices with `SUBSYSTEMS=="usb"` and vendor `05ac`, so Bluetooth keyboards aren't covered.

## Apple Magic Mice

Listed when an Apple (`05ac`) USB device's product name contains *Magic Mouse*. Over USB a Magic Mouse 2 (`05ac:0269`) reports only its battery: no buttons, touches or movement. Its first USB interface has the same name reports (`0x34`, `0x37`) as the Magic Keyboard, so the name is read and reset the same way, and `0x34` gives the Bluetooth address.

Testing is done over Bluetooth with BlueZ over D-Bus:

- The app pairs only the address read from the cable. It registers its own `NoInputNoOutput` agent that accepts only that address, and never lists other Bluetooth devices.
- **Pair, then Connect at once on the same link.** If the link drops between them, the mouse refuses every later connection (`bluetoothd`: *control_connect_cb … Permission denied (13)*). Connecting without pairing gets dropped by BlueZ (`ClassicBondedOnly`).
- After a pairing the mouse isn't discoverable again until it's been on the cable and switched off and on.
- Its input nodes are the `/dev/input/event*` whose `device/uniq` is the address. They're grabbed (`EVIOCGRAB`) while the page is open; a dot on the page shows movement instead of the pointer. The node list is rechecked every second, so a node that appears late, or a mouse that reconnects after sleeping, is picked up.
- Touches come from the multitouch slots (`ABS_MT_*`). Only the front 40% of the touch range is mapped: that's the part a finger can reach in normal use.
- Addresses the app paired are saved in the settings before pairing, and removed on **Done - unpair it**, when the app closes, or when it next starts.

## Cameras and conference hubs

- **Preview.** GStreamer `v4l2src` into an `appsink`, drawn in the window.
- **Modes and controls.** Read and set with `v4l2-ctl`. The PTZ test steps pan, tilt and zoom through their ranges, then back.
- **Speaker → mic check.** A tone is played through the device's speaker while its mic records. A Goertzel filter detects the tone's frequency in the recording.
- **Ignored on purpose:** built-in laptop cameras and dock audio.

## Test certificates

- **Record per unit** (`certs.py`). Each device has a running record: results the tests report as they finish, and every Activity line about that device. A device with a serial number keeps its record through brief disconnects, such as a Zebra reconnecting after a factory reset. A device without one starts a new record when it's replugged.
- **Data** is collected when the certificate is made, from what each device page already knows: the Zebra's `^HH` configuration reply, scanner hits, mic levels and buttons, scanned pages, pen strokes and camera results. When a unit is unplugged, a copy is taken before its page forgets it, so an automatic certificate still has everything.
- **PDF** (`certpdf.py`) is drawn with ReportLab, so no GTK is needed. The signature is drawn as vector strokes, and the asset tag is printed as Code 128.
- **Register.** One CSV row per certificate, including the SHA-256 hash of the PDF.

## Product labels

- **Drawn as PostScript** (`labels.py`) at the driver's page size for the label, sent with `lp` to the label printer's CUPS queue (set up like any Dymo), at `DymoPrintDensity=Medium` and `DymoPrintQuality=Text`.
- **The barcode** is Code 128 of the serial number, at a whole number of printer dots per module (4 at 300 dpi on an address label). Every edge is snapped to the dot grid, counted from the end of the page the dots start at. Off the grid, Ghostscript's rasteriser gives each bar an extra dot and each gap one less. Bars are also drawn one dot thin (bar width reduction), because the thermal head's heat spreads them. Measured at 300 dpi: bars of 3/7/11 dots, gaps of 5/9/13.
- **Model numbers** aren't reported over USB. `MODELS` in `labels.py` gives the A number and model name for each Apple USB id. The ids are Linux's (`drivers/hid/hid-ids.h`); the A numbers are matched to them by model and year. Numbers typed in are saved by USB id in the settings.

  | USB id | A number | Name (label and Bluetooth name) |
  |---|---|---|
  | `05ac:0269` | A1657 | Magic Mouse (Lightning, 2015; units report "Magic Mouse" or "Magic Mouse 2") |
  | `05ac:0323` | A3204 | Magic Mouse (USB-C) |
  | `05ac:0267` | A1644 | Magic Keyboard (2015) |
  | `05ac:026c` | A1843 | Magic Keyboard with Numeric Keypad (2017) |
  | `05ac:029c` | A2450 | Magic Keyboard (2021) |
  | `05ac:029a` | A2449 | Magic Keyboard with Touch ID (2021) |
  | `05ac:029f` | A2520 | Magic Keyboard with Touch ID and Numeric Keypad (2021) |
  | `05ac:0320` | A3203 | Magic Keyboard (USB-C) |
  | `05ac:0321` | A3118 | Magic Keyboard with Touch ID (USB-C) |
  | `05ac:0322` | A3119 | Magic Keyboard with Touch ID and Numeric Keypad (USB-C) |

  The first Magic Mouse (A1296, 2009) runs on AA batteries and has no port, so it never appears.
- **Reset name.** A Magic Keyboard or Magic Mouse in the table is reset to its model's name above, not the name it reports, so every unit of a model ends up named the same.
- **Bench devices** (the label printer and the asset tag scanner) are units of the bench, not under test: no record, no certificate, listed last under their own heading.

## Settings and files

| What | Where |
|---|---|
| Settings (per unit and per model) | `~/.config/bench-tested.json` |
| Reset-code library | `~/.local/share/bench-tested/reset-codes/` |
| Proof files | `~/Pictures/Bench Tested/` |
| Certificates and register | `~/Documents/Bench Tested/Certificates/` |
| Company logo for certificates | `~/.local/share/bench-tested/company-logo.png` |
| App | `~/.local/share/bench-tested/lib/` |

## Adding a new device type

1. **Detection:** teach `scan_usb()` in `common.py` to recognize the device and give it a category.
2. **Page:** add a module with a mixin class (see `MicMixin` or `SigPadMixin`), add it to `App` in `app.py`, and have it build the device's page and run its test on a background thread. Use `self.task()` so only that device is locked while it works.
3. **Status:** report results to the Activity log with `self.log()` and to the device's row in the list.
4. **Access:** if the device needs raw access, add a `uaccess` line for its vendor ID to `70-bench-tested.rules`.
5. **Docs:** add a section to the [user guide](USER-GUIDE.md) and an entry to the [changelog](../CHANGELOG.md).
