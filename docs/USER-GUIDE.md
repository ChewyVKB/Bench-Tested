# User guide

[← Back to README](../README.md)

Step-by-step instructions for testing every type of device Bench Tested supports.

## Contents

- [The basics](#the-basics)
- [Zebra label printers](#zebra-label-printers)
- [Dymo LabelWriters](#dymo-labelwriters)
- [Printing on several printers at once](#printing-on-several-printers-at-once)
- [Barcode scanners](#barcode-scanners)
- [Dictation mics](#dictation-mics)
- [Document scanners](#document-scanners)
- [Topaz signature pads](#topaz-signature-pads)
- [Apple Magic Keyboards](#apple-magic-keyboards)
- [Apple Magic Mice](#apple-magic-mice)
- [Cameras and conference hubs](#cameras-and-conference-hubs)
- [Test certificates](#test-certificates)
- [Product labels](#product-labels)
- [Where your proof is saved](#where-your-proof-is-saved)
- [A suggested routine for resale testing](#a-suggested-routine-for-resale-testing)

---

## The basics

<img src="images/window-layout.svg" alt="The Bench Tested window" width="100%">

1. **Plug the device in.** Within a second or two it appears in the list on the left, under its device type. If it doesn't, click **Refresh devices**.
2. **Click it** to open its page.
3. **Run its test.** Each page tells you what to do, and ✓ marks fill in as each check passes.
4. **Read the result.** The row on the left shows a short status, and the **Activity** log at the bottom keeps a timestamped line for everything that happened.

Good to know:
- You can test **several devices at once.** While one device is busy, only its own page is locked.
- **Swapping units is fine.** Unplug one and plug in the next. Each fresh plug-in is treated as a new unit with a clean result, even when it's the same model in the same port.
- Settings you choose (label size, the roll loaded, *Upside down* and so on) are remembered **per unit** by serial number. Where it makes sense, a new unit starts with the last settings used on that model.

---

## Zebra label printers

Works with ZPL and EPL Zebras such as the GK420d, GX420d, ZD410, ZD420, ZD620, LP 2844 and TLP 2844.

<img src="images/zebra-test-labels.png" alt="Zebra test labels" width="100%">

**Steps**

1. Load labels, turn the printer on and plug it in by USB.
2. Click it in the list. The page shows its **serial number, label size, resolution, head usage (odometer) and firmware**.
3. Choose what happens **Before printing:**
   - **Factory reset (recommended before selling).** This clears the previous owner's settings and re-measures the labels. The printer feeds a couple of labels.
   - **Full calibration.** Re-measures the labels without resetting anything else.
   - **Nothing.** Uses the current settings.
4. Leave **Label size** and **Resolution** on **Auto-detect** / **Auto**. Bench Tested asks the printer what's loaded.
5. Click **Print test label**.

**What to check on the label**

- The text and barcode are sharp and the label is fully printed edge to edge.
- The **printhead check band** has no thin white lines running through it. A white line means a dead dot on the printhead.
- Scan the barcode to confirm it reads.

**Other buttons**

| Button | What it does |
|---|---|
| **Printer info** | Reads the serial number, head usage, firmware and settings again |
| **Config label** | Prints the printer's own built-in configuration label |
| **Factory reset** | Resets to factory settings only, without a test label |
| **Calibrate** | Runs a full media calibration only |

**Printer language:** most Zebras use ZPL. Choose **EPL** for the LP 2844, TLP 2844 and other older models.

---

## Dymo LabelWriters

Works with LabelWriter 400, 450, 450 Turbo, 450 Twin Turbo, 4XL and similar models.

<img src="images/dymo-test-labels.png" alt="Dymo test labels" width="100%">

**Steps**

1. Load a roll and plug the printer in.
2. Click it in the list. **The first time you use a model**, Bench Tested sets it up and installs the Dymo driver if needed. Enter your password when asked; this can take a minute. Each model is set up only once.
3. Pick the roll that's loaded under **Labels loaded**. Dymos can't sense their labels, so this has to be set by hand. Rolls are listed by Dymo item number:

   | Item number | Label |
   |---|---|
   | 30251 / 30252 / 30320 | Address |
   | 30321 | Large Address |
   | 30256 | Shipping |
   | 30323 | Shipping |
   | 30334 | Multi-Purpose |
   | 30336 | Small Multi-Purpose |
   | 30330 | Return Address |
   | 30332 | Square |
   | 1744907 | 4 × 6 Shipping (4XL only) |

4. Click **Print test label** and check the label just as for a Zebra.

**If a Dymo misbehaves**

| Button | When to use it |
|---|---|
| **Set up again** | It printed nothing or printed garbage. This reinstalls the model with the correct driver. |
| **Clear print queue** | Jobs are stuck. This cancels them and re-enables the printer. |

> **LabelWriter 550 series:** these only print on genuine, chipped Dymo rolls and have poor Linux support.

---

## Printing on several printers at once

1. Tick the box next to each printer in the list, or click **Tick all printers**.
2. Click **Print checked**.

Every ticked printer prints its test label at the same time, each with its own settings. You can mix Zebras and Dymos.

**Clean up printers…** in the toolbar removes system printer entries left behind by USB printers that are no longer plugged in. Office and network printers are never ticked for removal automatically.

---

## Barcode scanners

Works with USB scanners from Symbol/Zebra, Honeywell, Datalogic, Opticon, Newland and most others, in keyboard (HID), serial (COM port) or HID POS mode.

**Steps**

1. Plug the scanner in and click it in the list. The page shows how it's connected. If it isn't sending scans as typing, a warning tells you so.
2. Scan the **test codes** on the screen. Each code gets a ✓ as soon as it's read:
   - **1D:** Code 128, Code 39, UPC-A, EAN-13
   - **2D:** QR Code, Data Matrix, PDF417
3. The summary tells you whether the scanner reads **1D only** or **1D and 2D**. That's handy for the listing.

Every scan appears under **Scans from this scanner**, labelled with the scanner that sent it. That means you can test several scanners at once.

Scanners are only held while Bench Tested is the active window. **Switch to another window, such as your browser, and every scanner types there as normal.** Bench Tested ignores those scans, so you can keep it open all day next to other work.

**Laser scanners** can't read screens. Click **Print test sheet…** and print the codes:
- on a **Zebra**, spread over as many labels as needed, or
- on any **office printer** on a full sheet of paper.

**Factory reset codes**

Most scanners can be reset by scanning a special barcode from their manual. Bench Tested keeps a library of them.

1. On a scanner's page, click **Factory reset code…**
2. If none is saved for that model yet, click **Add reset code…** and pick a screenshot or PDF of the reset barcode from the manual. **Find the manual online** helps you locate it.
3. From then on, the code is shown for every scanner of that model. Scan it straight off the screen, or open the PDF page.

> If a scanner is listed but its scans never appear, it's probably in HID POS / OPOS mode. Scan its factory-reset or "USB keyboard" code.

---

## Dictation mics

Works with Nuance PowerMic II / III / 4, Philips SpeechMike, Olympus RecMic and similar dictation mics.

The page has three sections.

**1. Microphone and speaker**

1. Click **Record & play back (3 s)** and talk into the mic for 3 seconds. The level meter moves while you talk.
2. The recording plays back through **the mic's own speaker**, so one test checks both. Did you hear yourself?
3. Optional: **Test tone on mic speaker** checks the speaker on its own. **Play recording on computer** plays it through the computer instead.

Recording only uses the mic being tested, never the computer's built-in mic, so a ✓ really means this mic works. If it recorded only silence, you'll see **Microphone ✗**.

**2. Buttons**

Press every button on the mic once. Each working button is added to the list as you press it, including buttons that do nothing on Linux. Compare the list with the buttons on the mic.

**3. Trackball** (PowerMics)

Roll the trackball in every direction and click both trackball buttons.

**Testing the next mic:** just unplug and plug in the next one. **Start this mic's test over** clears the results for the current unit.

---

## Document scanners

Works with Fujitsu fi-series and ScanSnap, and other scanners that Ubuntu's scanner support (SANE) recognizes.

**Steps**

1. Turn the scanner on and plug it in. Click it in the list.
2. Load a few pages in the feeder. **Include one blank white sheet.** It's what the streak check looks at.
3. Choose **Sides / feeder** (front, back or both sides), **Color** and **Resolution**.
4. Click **Scan the feeder**. Pages appear one by one as they come in. **Stop** ends the scan early.

**What's checked automatically**

- **Blank pages** are flagged. On a two-sided scan this confirms that both sides of the scanner capture.
- **Dark lines running top to bottom** are flagged, with their position across the page. They mean dirty glass or a bad sensor.

Click any page to open it full size. **Open scans folder** shows the saved files.

If the scanner isn't found, check that it's switched on, then click **Look for scanner again**.

---

## Topaz signature pads

Works with Topaz serial pads, both **BSB** models (including ones whose USB chip still has the generic FTDI name; these show up as *Serial signature pad* until you write on them) (for example the T-LBK462-BSB-R) and **eSign** models on a USB-B printer-style cable, and with Topaz **USB HID** pads (listed as *Topaz HID Tablet*).

**Steps**

1. Plug the pad in and click it in the list. Bench Tested finds the right connection settings for that model on its own. For a model it hasn't seen before, it tries the common settings until the pen data reads cleanly, then remembers the one that worked.
2. Sign on the pad. The ink appears on screen as you write. Pads with an LCD show it on the pad too. Hovering the pen just above the pad shows a dot that follows the pen.
3. **Edge check:** run the pen off all four edges of the writing area. The status line counts the edges reached: *✓ pen works · edges reached 4/4*.
4. Click **Save signature** to keep a timestamped image with the model and serial number on it.

Like the pad's own screen, the drawing clears itself **4 seconds after you stop writing**. The ✓ checks stay. **Save signature** still saves the last signature after it has cleared.

| Button | What it does |
|---|---|
| **Clear** | Wipes the drawing to try again |
| **Upside down** | Tick it if a model draws upside down. It's remembered for that model. |

---

## Apple Magic Keyboards

Plug the keyboard in **with its cable**. Keyboards connected over Bluetooth are never listed, so one you use with the computer is left alone.

When a Mac renames a Magic Keyboard (*John's Magic Keyboard*), the name is stored in the keyboard and shown to every computer it meets afterwards. Reset it before the keyboard is sold.

**Steps**

1. Click the keyboard in the list. **Bluetooth name** shows the name it uses, with a ⚠ if it isn't the factory name. The line under its name shows the battery level.
2. Click **Reset name to "Magic Keyboard"** (the button shows the model's own factory name). To use a different name, type it and click **Set this name**.
3. **Keys:** press every key. Each one lights up on the key map. While the page is open the keyboard doesn't type anywhere else.
4. Unplug the keyboard and switch it off and on. Its Bluetooth is off while the cable is in, so the new name is used from then on.

The certificate shows the name the keyboard had when it was tested and the name it has now, whether every key worked, and **Charges on the cable**: the keyboard has to report charging (or full) within 30 seconds on the cable. Magic Mice get the same check while they're on the cable. Magic Keyboards don't need an asset tag: the certificate goes by the serial number.

---

## Apple Magic Mice

A Magic Mouse sends no clicks or touches over its cable, so it's tested over Bluetooth. The cable is used to find it: the app reads the mouse's Bluetooth address from the cable and pairs **only that mouse**. Other Bluetooth devices, such as a mouse or keyboard you use with the computer, are never listed or touched.

**Steps**

1. Plug the mouse in with its cable and click it in the list. **Bluetooth name** shows its name, with a ⚠ if it isn't the factory name. Click **Reset name to "Magic Mouse"** if it needs it.
2. Unplug the mouse. It stays on the list.
3. Switch it off and on with the switch underneath, then click **Connect over Bluetooth**. The page shows the name it broadcasts, so you can see the reset worked.
4. Test it. Each tile fills in when its check is done:
   - click left and right
   - slide one finger up, down, left and right on the top (scrolling)
   - swipe two fingers left and right
   - move the mouse around the desk in all four directions; the dot in the box follows it
   - run a finger over the touch area; the map fills in where it was touched

   While the page is open the mouse moves the dot instead of the pointer, so its clicks stay out of the way.
5. Create the certificate. The mouse is unpaired by itself and drops off the list. (**Done - unpair it** unpairs it without a certificate.)

> If **Connect** can't find the mouse, plug it into the cable for a moment, unplug it and switch it off and on. A mouse that was paired before only becomes visible again after that.
>
> If the mouse goes to sleep, click it: the app picks it up again by itself.

Magic Mice don't need an asset tag: the certificate goes by the serial number. If the app is closed while a mouse is paired, the pairing is removed then (or the next time the app starts).

---

## Cameras and conference hubs

Works with USB webcams and conference cameras and speakerphones from Logitech, Poly, Owl Labs and others. The laptop's own built-in camera and dock audio are ignored.

**Speakerphones and expansion mics** without a camera (Logitech, Poly/Polycom, Jabra, EPOS) are listed here too. Their page shows only the audio tests.

**Camera**

1. Plug the camera in and click it in the list. A live preview starts.
2. Pick a **resolution / frame rate** from the drop-down to try the camera's modes. Each mode lists its frame rate.
3. Click **Take photo** to save a timestamped picture.

**Camera controls**

Adjust brightness, focus, white balance and anything else the camera offers. **Test pan / tilt / zoom** moves a PTZ camera through its range automatically. **Reset controls to default** puts everything back.

**Audio** (only for devices with a mic or speaker; greyed out for plain webcams)

- **Speaker → mic check** plays a tone through the device's own speaker and listens for it on its own mic. You'll see *Speaker → mic ✓* when the mic hears the tone. Nobody has to say a word.
- **Record & play back (3 s)** works just like the dictation mic test.

---

## Test certificates

Every unit you test can get a **PDF test certificate**: a record that it went through testing, whether it passed or failed. Each certificate also adds a line to a register spreadsheet.

<img src="images/certificate-sample.png" alt="A sample test certificate" width="70%">

**Set up once**

1. Click the **gear icon** in the toolbar and fill in the company name, the technician's name, and the folder for certificates. You can also add the company logo here; when there's a logo, it replaces the company name at the top of the certificate.
2. Optional: if you keep a barcode scanner plugged in for everyday work, open its page and tick **Use as asset tag scanner**. Its scans then always fill in the asset tag of the device you're testing, wherever the cursor is.

**For each unit**

1. Click the device and **scan its asset tag**. While the **Asset tag** box under the device page has the cursor, a scan from any scanner goes into it. For devices that aren't scanners, the cursor is already there while the box is empty; on a scanner's page, click into the box first. You can also type the tag.
   If the device doesn't report its serial number over USB (many dictation mics don't), a **Serial no.** box appears next to it. After the asset tag is scanned, the cursor moves there: scan the serial number from the device's label, or type it. The certificate marks it as taken from the label.
2. Run its tests as usual. Everything is recorded as you go: each check, its result and the time, plus every line about that device in the Activity log.
3. Click **Create certificate…**. You can correct the model name here when a device reports a generic one; for example, a signature pad's USB chip doesn't know the pad's model number. Answer the checks only you can judge (for example *Test label printed clearly*), add notes if you like, and click **Create certificate**.

**The result** is worked out automatically:

| Result | When |
|---|---|
| **PASS** | Every required check passed |
| **FAIL** | Any check failed |
| **INCOMPLETE** | Nothing failed, but not every required check was done |

You can override the result in the dialog. The certificate then shows that the technician set it, and what the automatic result was.

**Nothing slips through.** If you unplug a device you tested without making a certificate, one is created for it automatically about 10 seconds later, marked *Created automatically when the device was unplugged*. A unit that already got a certificate doesn't get another one. You can turn this off with the gear icon.

**What's on a certificate**

- The asset tag (the serial number for Magic Keyboards and Magic Mice), as text and as a scannable barcode, the result, a certificate number and the completion time
- Make, model, serial number and USB ID
- Everything the device reports about itself. For a Zebra that's firmware, odometer, printhead usage, resolution and label size; other devices report less. Details the device can't report are left out or marked *Not reported*, never guessed.
- Every test with its result and details, and evidence: signatures, scanned pages, photos and where the proof files are saved
- The technician, test station, start and finish times, and the full Activity log for that unit

**Where they're saved**

- PDFs: `~/Documents/Bench Tested/Certificates/<year>/<month>/`, named `<certificate number>_<asset tag>_<model>.pdf` (the serial number instead of the asset tag for Magic Keyboards and Magic Mice)
- The register: `certificate-register.csv` in the same folder, one row per certificate. It opens in Google Sheets or Excel, and each row includes a SHA-256 fingerprint of its PDF, so a changed PDF can be spotted.

When a certificate is created, a desktop notification shows its number, result and asset tag; the PDF isn't opened (you can turn that back on with the gear icon). Click **Certificates** in the toolbar to open the folder, or **Open last** under a device page to open that unit's latest certificate.

The certificate dialog also has a **Model number** box, for the number printed on the unit (the A number on Apple gear, e.g. *A1657*). It's remembered for every unit with the same USB id, and goes on the certificate and the product label. Apple's Magic Mice and Magic Keyboards are already known, from the original Lightning models to the 2024 USB-C ones.

---

## Product labels

A label for each unit, so whoever lists it can tell what it is, and track it by serial number when it has no asset tag:

```
Apple Magic Mouse                 A1657
SN CC203761Q3SJ2XFA4
||||||||||| serial barcode |||||||||||
Tested PASS  |  12/18/2026  |  BT-20261218-004
```

**Set up once:** plug in a Dymo with 30251 / 30252 / 30320 address labels, open its page and tick **Use as label printer** in the bar under it. (If no label printer is picked when a label is needed, the app asks which Dymo to use.) The label printer then moves to **Bench - always plugged in** at the bottom of the device list, with the asset tag scanner: it gets no certificate, it has no tick box, so **Tick all printers** leaves it out, and its test buttons are greyed out. Untick the box to test it like any other printer.

**Already tested?** A unit whose serial number already has a passing certificate shows **✓ Already tested - passed on …** above the bar. Click **Print label** there: no need to test it again. The label carries the original certificate's number and date. Units with only incomplete certificates, or that failed after passing, are treated as new.

**Printing:**
- **Magic Keyboards and Magic Mice** print their label by themselves when you create their certificate.
- **Any device:** click **Print label** in the bar under its page, also to reprint one. Before a certificate is made, the label shows only the date on its last line.
- For an Apple model the app doesn't know yet, it asks once for the model number on the bottom of the unit.

---

## Where your proof is saved

| Proof | Where |
|---|---|
| Test labels | Printed, with the date and time on each label |
| Document scans | `~/Pictures/Bench Tested/` |
| Signatures | `~/Pictures/Bench Tested/` |
| Camera photos | `~/Pictures/Bench Tested/` |
| Test certificates and the register | `~/Documents/Bench Tested/Certificates/` |
| Everything else | The **Activity** log (timestamped, in the app window) |

Each file or folder name includes the device and the date and time. Signatures are saved as SVG images, which open in any web browser. Photos of the unit plus these files make a complete record for a listing.

---

## A suggested routine for resale testing

1. Plug in the unit and note the **serial number** shown on its page.
2. For printers, use **Factory reset** before printing, so the buyer gets clean settings.
3. Run the test and wait until every check shows ✓.
4. Photograph the unit next to its proof: the printed label, or the screen showing the result.
5. For scanners, note **1D only** or **1D and 2D** in the listing.
6. Unplug it and move on to the next one.
