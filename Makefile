PYTHON ?= python3
THEME ?= catppuccin

.PHONY: test verify check-loop pkg-check clean

test:
	$(PYTHON) -m unittest discover -s tests -v

verify:
	./bin/omarchy-solar verify all --theme $(THEME)

check-loop:
	$(PYTHON) outputs/check_loop.py

pkg-check:
	bash -n PKGBUILD
	bash -n omarchy-solar-wallpapers.install
	bash -n hooks/theme-set.d/50-solar-wallpapers
	@if command -v makepkg >/dev/null 2>&1; then \
		makepkg --printsrcinfo >/dev/null && \
		echo "makepkg --printsrcinfo: OK"; \
	else \
		echo "makepkg not installed; skipped --printsrcinfo"; \
	fi

clean:
	rm -rf build/ pkg/ src/ *.egg-info/ *.pkg.tar.*
