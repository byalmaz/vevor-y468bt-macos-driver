# Native macOS driver for the VEVOR Y468BT label printer

A CUPS printer driver for the **VEVOR Y468BT** thermal label printer (300 dpi, USB), built for
**Apple Silicon**. It runs without Rosetta.

This is an independent project, not affiliated with VEVOR.

[Version française](README.fr.md)

## Why

The macOS driver shipped by VEVOR (v1.0.4) is an Intel-only binary, so it needs Rosetta 2 on an
Apple Silicon Mac. It also installs a background launch daemon that the system keeps relaunching.

This driver:

- sends the same TSPL commands to the printer as the VEVOR driver does with its default settings;
- adds a dithering option for grayscale images (photos, gray logos);
- shows its options in 10 languages, following the language of macOS;
- installs no background process.

## Install

You need the Apple command line developer tools (`xcode-select --install`).

```bash
make
sudo bash dist/install.sh
```

This creates the `VEVOR_Y468BT` printer, or switches it to this driver if it already exists.

To also remove the VEVOR Intel driver:

```bash
sudo bash dist/supprimer-pilote-intel.sh
```

To uninstall:

```bash
sudo bash dist/uninstall.sh
```

## Options

| Option | Values | Default |
|---|---|---|
| Label size | 46 sizes from 1.25 x 0.25 in to 4 x 13 in, plus custom sizes | 4 x 6 in (100 x 150 mm) |
| Media type | gap, black mark, continuous | gap |
| Darkness | 0 to 15 | 8 |
| Speed | 1.5 to 8 in/s | 3.5 in/s |
| Grayscale images | sharp black and white, dithering | sharp black and white |
| Rotation | 0°, 90°, 180°, 270° | 0° |
| Horizontal / vertical offset | -20 to +20 mm | 0 |

Option keywords are the same as in the VEVOR driver, so existing `lp -o ...` commands keep working.

## Languages

The print dialog shows the options in the language of macOS: English, Simplified Chinese, Hindi,
Spanish, French, Arabic, Bengali, Portuguese, Russian or Urdu. Any other language gets English.

The translations live in `tools/make_ppd.py`. They have not been reviewed by native speakers, so
corrections are welcome.

## How it works

`src/rastertovevor.c` is a CUPS filter. It reads the 8-bit raster produced by macOS, converts it to
a 1-bit image and sends it with the TSPL commands `SIZE`, `GAP`, `DENSITY`, `SPEED`, `BITMAP` and
`PRINT`. `tools/make_ppd.py` generates the PPD file that describes the printer and its options.

## Tests

The tests compare this driver's output with the VEVOR driver's output, byte for byte, so they need
the VEVOR driver to be installed.

```bash
test/regen.sh                # record reference cases with the VEVOR driver
test/compare.sh              # compare them with this driver's output
test/pipeline.sh             # full chain: PDF -> CUPS -> driver
cd test && python3 fuzz.py   # random options and images
```

## Limitations

- Script messages and code comments are in French.
- The printer does not answer any status query over USB, so the driver cannot report an empty roll
  or an open cover.
- There is no command to switch off the printer or its LED. You have to cut its power.
- Only the Y468BT over USB has been tested, on macOS 27 with Apple Silicon.

`tools/usbprobe.c` sends raw commands to the printer, for experimenting.
