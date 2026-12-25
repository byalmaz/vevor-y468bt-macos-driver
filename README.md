# Native macOS driver for the VEVOR Y468BT label printer

A CUPS printer driver for the **VEVOR Y468BT** thermal label printer (300 dpi, USB), built for
**Apple Silicon**. It runs without Rosetta.

This is an independent project, not affiliated with VEVOR.

[Version française](README.fr.md)

## Why

The macOS driver shipped by VEVOR (v1.0.4) is an Intel-only binary, so it needs Rosetta 2 on an
Apple Silicon Mac. It also installs a background launch daemon that the system keeps relaunching.

This driver:

- prints the same labels: with default settings it sends the printer exactly the same bytes as the
  VEVOR driver for every non-blank page that fits the label;
- fits pages larger than the label onto it instead of printing only their corner, which is what
  happens when the macOS print dialog keeps the A4 or Letter paper of another printer;
- does not feed an empty label for a blank page;
- can dither grayscale images, with an automatic mode that leaves text and barcodes untouched;
- can let the printer repeat identical labels instead of sending each copy again;
- can stop continuous paper right after the last printed line;
- shows its options in 10 languages, following the language of macOS;
- installs no background process.

## Install

You need a Mac with Apple Silicon and macOS 11 or later. Xcode is not needed.

**With the installer.** Download
[VEVOR-Y468BT-Driver.pkg](https://github.com/byalmaz/vevor-y468bt-macos-driver/releases/latest/download/VEVOR-Y468BT-Driver.pkg)
and open it. The package is not signed with an Apple developer certificate, so macOS blocks it the
first time. Open System Settings > Privacy & Security, scroll down and click "Open Anyway".

**Or with one command.** Paste this in Terminal. It asks for your Mac password and shows no warning:

```bash
curl -fsSL -o /tmp/vevor-y468bt.pkg https://github.com/byalmaz/vevor-y468bt-macos-driver/releases/latest/download/VEVOR-Y468BT-Driver.pkg && sudo installer -pkg /tmp/vevor-y468bt.pkg -target /
```

Both create the `VEVOR_Y468BT` printer, or switch it to this driver if it already exists. Installing
again updates the driver.

To also remove the VEVOR Intel driver:

```bash
sudo bash /Library/Printers/VevorY468Natif/supprimer-pilote-intel.sh
```

To uninstall:

```bash
sudo bash /Library/Printers/VevorY468Natif/uninstall.sh
```

## Options

| Option | Values | Default |
|---|---|---|
| Label size | 46 sizes from 1.25 x 0.25 in to 4 x 13 in, plus custom sizes | 4 x 6 in (100 x 150 mm) |
| Media type | gap, black mark, continuous | gap |
| Darkness | 0 to 15 | 8 |
| Speed | 1.5 to 8 in/s | 3.5 in/s |
| Grayscale images | sharp black and white, dithering, automatic | sharp black and white |
| Printer repeats identical labels | no, yes | no |
| Rotation | 0°, 90°, 180°, 270° | 0° |
| Horizontal / vertical offset | -20 to +20 mm | 0 |
| Skip blank labels | no, yes | yes |
| Pages larger than the label | fit to the label, crop | fit to the label |
| Trim blank end (continuous paper) | no, yes | no |

Option keywords are the same as in the VEVOR driver, so existing `lp -o ...` commands keep working.

### Options the VEVOR driver does not have

**Grayscale images** (`Tramage`). By default any gray darker than 78 % white prints solid black, as
with the VEVOR driver. `Diffusion` dithers the whole page. `Auto` dithers only gray areas at least
9 dots (0.75 mm) wide and prints everything else, including the smoothed edges of text and
barcodes, exactly as the default does. Use `Auto` for labels made on a computer that carry a logo
or a photo. Keep the default for scanned or photographed labels, whose background is rarely pure
white.

**Printer repeats identical labels** (`PrinterCopies`). Identical labels that follow each other are
sent once with a repeat count, which is faster for many copies. It is off by default because the
printer then prints every copy even if you cancel the job on the Mac. Checked on paper with
firmware 1.2.2.

**Skip blank labels** (`SkipBlankLabels`). A page with nothing to print feeds no label. Set it to
`0` to feed blank labels.

**Pages larger than the label** (`FitOversize`). When you pick this printer in the print dialog,
macOS keeps the paper size of the previous printer, often A4 or Letter. The application then lays
the page out for that paper, and the VEVOR driver prints only the corner that fits on the label.
This driver instead removes the blank margins of such a page and fits its content to the label,
never larger than in the document. A landscape page, such as a 6 x 4 in label, is turned. It also
extracts a shipping label placed on an A4 page, as long as the page holds nothing else. Pages that
already fit the label, within 5 %, are not touched. Set it to `Crop` for the old behavior.

So leave the paper size alone when you print a label. If you do set it to 4 x 6 in and then pick
another printer in the same dialog, macOS carries the 4 x 6 in over to that printer. This comes from
macOS, and a printer driver cannot change it.

**Trim blank end** (`SavePaper`). On continuous paper, the page stops 3 mm after the last printed
line, with a minimum of 10 mm. It does nothing with gap or black mark labels.

For one job:

```bash
lp -d VEVOR_Y468BT -o Tramage=Auto -o PrinterCopies=1 -n 20 label.pdf
```

As the printer's default:

```bash
lpadmin -p VEVOR_Y468BT -o PrinterCopies=1
```

## Languages

The print dialog shows the options in the language of macOS: English, Simplified Chinese, Hindi,
Spanish, French, Arabic, Bengali, Portuguese, Russian or Urdu. Any other language gets English.

The translations live in `tools/make_ppd.py`. They have not been reviewed by native speakers, so
corrections are welcome.

## How it works

`src/rastertovevor.c` is a CUPS filter. It reads the 8-bit raster produced by macOS, converts it to
a 1-bit image and sends it with the TSPL commands `SIZE`, `GAP`, `DENSITY`, `SPEED`, `BITMAP` and
`PRINT`. Before it, `src/pdftolabel.c` fits PDF pages larger than the label, using Core Graphics so
the content stays vector until the printer's resolution. `tools/make_ppd.py` generates the PPD file
that describes the printer and its options.

## Build from source

You need the Apple command line developer tools (`xcode-select --install`).

```bash
make                         # build the driver
sudo bash dist/install.sh    # install it
make pkg                     # or build the installer package
```

## Tests

`make check` runs tests that need neither the printer nor the VEVOR driver. They feed generated
pages to the driver and compare its output with an independent rewrite of the image processing in
Python.

The other tests compare this driver's output with the VEVOR driver's output, byte for byte, so they
need the VEVOR driver to be installed.

```bash
test/regen.sh                # record reference cases with the VEVOR driver
test/compare.sh              # compare them with this driver's output
test/pipeline.sh             # full chain: PDF -> CUPS -> driver
cd test && python3 fuzz.py   # random options and images
```

## Limitations

- The installer is not signed or notarized by Apple.
- Script messages and code comments are in French.
- The printer does not answer any status query over USB, so the driver cannot report an empty roll
  or an open cover.
- There is no command to switch off the printer or its LED. You have to cut its power.
- Only the Y468BT over USB has been tested, on macOS 27 with Apple Silicon.

`tools/usbprobe.c` sends raw commands to the printer, for experimenting.
