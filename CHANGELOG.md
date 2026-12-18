# Changelog

All notable changes to Bench Tested are listed here.

## [Unreleased]

### Added
- **Already tested.** A unit whose serial number has a passing certificate in the register shows *✓ Already tested - passed on …* with **Print label** and **Open certificate**, so a unit certified before labels existed only needs its label. Its label carries the original certificate's number and date, and unplugging it doesn't make an automatic certificate. Incomplete certificates are ignored, and a FAIL after the PASS makes it a new unit again.
- **Charges on the cable** check for Magic Keyboards and Magic Mice: charging (or full) on the cable passes; still not charging after 30 seconds fails, with a note to check the port and cable.
- A Magic Mouse is unpaired by itself as soon as its certificate is made.
- Magic Keyboards: the **battery level** (and whether it's charging) shows under the keyboard's name, like the Magic Mice, and goes on the certificate. Batteries Linux names after the USB device instead of the serial number are found too, for mice as well.
- **Product labels** on a Dymo: make, model, model number (the A number for Apple gear), serial number with a barcode, and the result and number of the unit's last certificate, so whoever lists the unit can tell what it is. Made for 30251 / 30252 / 30320 address labels.
  - tick **Use as label printer** on a Dymo's page (the app offers the Dymo that's plugged in the first time a label is needed)
  - Magic Keyboards and Magic Mice get their label by themselves when their certificate is made; every device page has a **Print label** button, also for reprints
  - the barcode's bars sit exactly on the printer's dots and are one dot thin, so the thermal head's spread doesn't close the gaps
- **Model number** box in the certificate dialog, remembered for every unit with the same USB id and shown on the certificate and the label. Every Magic Mouse and Magic Keyboard with a charging port is known, Lightning and USB-C (e.g. A1657, A3204, A1644, A2520, A3119); for other Apple models the app asks once.
- Magic Mice and Magic Keyboards are named by model, not by what the unit reports: the label and **Reset name** say *Magic Mouse* for every Lightning mouse (some call themselves *Magic Mouse 2*) and *Magic Mouse (USB-C)* for the USB-C one, and the same for keyboards.
- **Bench section** at the bottom of the device list for the label printer and the asset tag scanner, which stay plugged in. They get no certificate, the label printer has no tick box (so **Tick all printers** and **Print checked** leave it out), and its test buttons are greyed out.
- **Apple Magic Mice** (Magic Mouse 2). The mouse sends no clicks or touches over its cable, so the app reads its Bluetooth address and name over the cable, then pairs that one mouse over Bluetooth to test it:
  - **Reset name** puts the factory name back; the name the mouse broadcasts is confirmed over Bluetooth
  - checks for left and right click, scrolling in all four directions, two-finger swipes left and right, and moving the mouse in all four directions
  - a map of the touch area that fills in as it's touched, and a dot that follows the mouse (the mouse doesn't move the pointer while its page is open)
  - **Done - unpair it** removes the pairing; any pairing the app made is also removed when it closes or next starts. Other Bluetooth devices are never listed or touched.
- Magic Keyboards and Magic Mice don't get asset tags: their certificates show the **serial number** (with a barcode) in its place, and their PDFs are named by serial number.
- **Apple Magic Keyboards** (on the cable): an on-screen key map that lights up each key as it's pressed, and the **Bluetooth name** the keyboard stores in itself (a Mac writes names like *John's Magic Keyboard* into it). **Reset name** puts the factory name back, or you can type another; the name before and after goes on the certificate. Only keyboards plugged in by cable are listed, so a keyboard used with the computer over Bluetooth is never touched. The installer adds access for Apple devices on the cable.
- **Arch-based systems (Arch, CachyOS, EndeavourOS, Manjaro).** The installer uses `pacman` with Arch's package names, turns on CUPS, installs Dymo's driver from the AUR when `paru` or `yay` is present, and uses Arch's `uucp` group for serial devices. In-app install buttons and hints use the right commands for the system, and certificates find the DejaVu fonts in Arch's font folder.
- Dictation mics: Olympus RecMic models (USB vendor `07b4`, e.g. RM-4010P) are detected.
- **Test certificates.** A PDF for every unit, pass or fail:
  - asset tag (scanned into the Asset tag box with any scanner, or typed) and certificate number
  - make, model, serial number and everything the device reports about itself
  - every test with its result, plus evidence and the unit's timestamped activity log
  - technician sign-off, company name and logo
  - a line in a CSV register for each certificate; units that were tested and unplugged without one get a certificate automatically (not when one was already made for the unit)
  - devices that don't report a serial number get a Serial no. box: scan it from the label after the asset tag, or type it
  - the model name can be corrected on the certificate when a device reports a generic one
  - a desktop notification confirms each certificate (number, result, asset tag) instead of opening the PDF, with a green check for PASS, a red X for FAIL and an amber "!" for INCOMPLETE; it fades away by itself
- Conference speakerphones and expansion mics without a camera (Logitech, Poly/Polycom, Jabra, EPOS) are now detected. They get an audio-only page.
- Conference cams built as a hub with separate audio and video parts (e.g. Logitech ConferenceCam Connect) are detected.
- Topaz USB HID signature pads (`06a8:0043`, *Topaz HID Tablet*): live ink, hover dot, edge check and saved signatures, the same as serial pads.
- Signature pads: the drawing clears itself 4 seconds after you stop writing, like the pad's own screen. The checks stay, and Save signature still saves the last signature.

### Fixed
- Certificates: the footer no longer runs into *Page 1 of 2*, and a long company name (shown when there's no logo) shrinks to fit.
- Signature pads: Topaz BSB pads that send 8 data bits plus a parity bit (seen on a pad with serial chip *TOPAZBSB*) now draw ink. The app only tried 7 data bits with parity, or 8 without, so it never settled on a setting: it showed the pad's data arriving but never drew it. It now also tries 19200 baud, 8 data bits, odd parity.
- Signature pads: a remembered writing area that doesn't fit the pad no longer crashes the signature page, and one that does fit is used again (the earlier HID fix had these two the wrong way round).
- Signature pads: the bottom edge check on USB HID pads (e.g. T-LBK462-HSB-R) passes again. All HID models share one USB id and name, so the writing area remembered for them mixed different models and misreads and kept growing. It's no longer remembered for pads without a serial number, the old one is cleared, the default matches pads measured corner to corner, and single misread points far outside the pad are ignored.
- Zebra: an "Input/output error" while sending to the printer (seen on a ZD621 during a factory reset) no longer stops the test with a technical error. The app retries, reconnects the printer in software and tries again; if it still fails, it says what to check on the printer.
- Document scanners: Ambir scanners (USB vendor `20ec`, e.g. ImageScan Pro 820ix / DS820ix) are listed. There's no Linux driver for them, so the page says so and the certificate asks the technician to confirm a test scan on a Windows or Mac computer. Device names padded with 0xFF bytes are cleaned up.
- Dictation mics: PowerMic II and PowerMic III both report themselves as *PowerMicII-NS*. They're now told apart by their trackball part (PowerMic III: `df04:0004`; PowerMic II: Interlink `214a:0002`). Certificates show the identified model and the name the mic reported.
- Signature pads: the right edge check now passes. It was measured against an estimated writing area that was wider than the pad (x up to 2650; the T-LBK462 stops at about 2270), and saving a signature stored that estimate.
- Topaz BSB pads whose USB-serial chip still has the generic FTDI name and serial number (e.g. *FT232R USB UART*, serial *AH012S4C*) now show up as signature pads.
- PowerMicII-NS units with an Interlink *FSR 4ZUSB* trackball (`214a:0002`) get the trackball check, including its left and right clicks, like units with the usual trackball.
- Dictation mics: trackball clicks are now written to the Activity log (and the certificate) the first time each one works.
- Nuance PowerMic 4: its buttons are now detected, and its built-in trackball's clicks count as trackball checks instead of mic buttons. Only this model is affected.
- Barcode scanners are only held while Bench Tested is the active window. In any other window (a browser, an ERP system) scanners type as normal, so the app can stay open all day.
- Zebras whose USB connection doesn't come back after a factory reset or calibration are reconnected in software, instead of needing a replug. Needs `./install.sh` to be run again once.
- Signature pads: the hover dot disappears when the pad stops reporting the pen, instead of staying frozen on screen.

## [2.0] Bench Tested, 2026-10-27

The Label Printer Tester grew into a testing bench for every kind of office device it's used to sell.

### Added
- **Device hub.** Plugged-in devices appear automatically, grouped by type, and each has its own page. Several devices can be tested at once, with a shared, timestamped Activity log.
- **Barcode scanners.**
  - Live per-scanner scan view.
  - 1D and 2D test codes with automatic checks.
  - Printable test sheet for laser scanners.
  - Factory-reset code library per model.
- **Dictation mics.**
  - 3-second record and playback through the mic's own speaker, with a live level meter.
  - Button checklist, including buttons sent as raw HID reports.
  - Trackball test.
- **Document scanners.** Batch scanning of the whole feeder, with blank-page and streak detection. Every page is saved as proof.
- **Topaz signature pads.**
  - Live ink and a hover dot, plus a four-edge check and saved signatures.
  - Supports both BSB (19200 7O1) and eSign (115200 8N1) models, and finds the right settings automatically for unknown models.
- **Cameras and conference hubs.**
  - Live preview and camera controls.
  - Pan/tilt/zoom test.
  - Speaker → mic tone check.
  - Saved photos.
- **Single instance.** Only one copy runs at a time, so two copies can't fight over devices.
- A udev rule that gives the logged-in user access to dictation mics and Topaz pads.
- A complete guide with installation, user and troubleshooting docs.

### Changed
- Renamed from **Label Printer Tester** to **Bench Tested**. The installer replaces the old app and keeps its settings.
- Every fresh plug-in is treated as a new unit, so swapping identical units in the same port works reliably.
- Device connections that appear late or fail right after plug-in are retried every second.

## [1.0] Label Printer Tester, 2026-10-26

### Added
- Zebra ZPL/EPL test labels at any size, with automatic label-size and resolution detection.
- Zebra factory reset, calibration, configuration label, and printer info (serial number, head usage, firmware).
- Dymo LabelWriter support through CUPS, with one-time driver setup per model and roll selection by Dymo item number.
- Test labels with date, time, barcode and a printhead check band.
- Printing on several printers at once.
- Clean-up of stale printer entries.

[2.0]: https://github.com/ChewyVKB/Bench-Tested/tree/main
[1.0]: https://github.com/ChewyVKB/Bench-Tested/tree/001287e
