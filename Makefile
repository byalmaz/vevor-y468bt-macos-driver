# Pilote natif VEVOR Y468BT — Apple Silicon uniquement
CFLAGS  = -O2 -Wall -Wextra -Wno-deprecated-declarations -mmacosx-version-min=11.0 -arch arm64
FILTER  = /Library/Printers/VevorY468Natif/rastertovevor

all: dist/rastertovevor dist/VEVOR-Y468BT-natif.ppd

dist/rastertovevor: src/rastertovevor.c
	mkdir -p dist build
	$(CC) $(CFLAGS) -o $@ $< -lcups
	cp $@ build/rastertovevor

dist/VEVOR-Y468BT-natif.ppd: tools/make_ppd.py
	mkdir -p dist
	python3 tools/make_ppd.py $(FILTER) $@

# Compare la sortie à celle du pilote VEVOR d'origine (qui doit être installé).
test: all
	test/regen.sh
	test/compare.sh
	test/pipeline.sh
	cd test && python3 fuzz.py 300

clean:
	rm -rf build dist/rastertovevor dist/VEVOR-Y468BT-natif.ppd

.PHONY: all test clean
