# Pilote natif VEVOR Y468BT — Apple Silicon uniquement
CFLAGS  = -O2 -Wall -Wextra -Wno-deprecated-declarations -mmacosx-version-min=11.0 -arch arm64
VERSION = 1.3.0
DEST    = /Library/Printers/VevorY468Natif
FILTER  = $(DEST)/rastertovevor
PKG     = dist/VEVOR-Y468BT-Driver.pkg
PKG_ID  = com.github.byalmaz.vevor-y468bt-driver

all: dist/rastertovevor dist/pdftolabel dist/VEVOR-Y468BT-natif.ppd

dist/rastertovevor: src/rastertovevor.c
	mkdir -p dist build
	$(CC) $(CFLAGS) -o $@ $< -lcups
	cp $@ build/rastertovevor

dist/pdftolabel: src/pdftolabel.c
	mkdir -p dist build
	$(CC) $(CFLAGS) -o $@ $< -lcups -framework CoreGraphics -framework CoreFoundation
	cp $@ build/pdftolabel

dist/VEVOR-Y468BT-natif.ppd: tools/make_ppd.py
	mkdir -p dist
	python3 tools/make_ppd.py $(FILTER) $@

# Tests autonomes : ni imprimante ni pilote VEVOR nécessaires.
check: all
	python3 test/features.py

# Installateur à double-cliquer (non signé).
pkg: all
	rm -rf build/pkg
	mkdir -p build/pkg/root$(DEST)
	cp dist/rastertovevor dist/pdftolabel dist/VEVOR-Y468BT-natif.ppd dist/install.sh dist/uninstall.sh dist/supprimer-pilote-intel.sh build/pkg/root$(DEST)/
	chmod 755 build/pkg/root$(DEST)/rastertovevor build/pkg/root$(DEST)/pdftolabel build/pkg/root$(DEST)/*.sh
	chmod 644 build/pkg/root$(DEST)/VEVOR-Y468BT-natif.ppd
	xattr -cr build/pkg/root
	pkgbuild --quiet --root build/pkg/root --scripts pkg/scripts --identifier $(PKG_ID) --version $(VERSION) \
		--install-location / --ownership recommended build/pkg/driver.pkg
	sed 's/@VERSION@/$(VERSION)/' pkg/distribution.xml > build/pkg/distribution.xml
	productbuild --quiet --distribution build/pkg/distribution.xml --package-path build/pkg --resources pkg/resources $(PKG)
	@shasum -a 256 $(PKG)

# Compare la sortie à celle du pilote VEVOR d'origine (qui doit être installé).
test: all
	test/regen.sh
	test/compare.sh
	test/pipeline.sh
	cd test && python3 fuzz.py 300

clean:
	rm -rf build dist/rastertovevor dist/pdftolabel dist/VEVOR-Y468BT-natif.ppd $(PKG)

.PHONY: all check pkg test clean
