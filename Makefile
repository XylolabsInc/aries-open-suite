# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.

CARGO ?= cargo
PREFIX ?= $(HOME)/.local
KDIR ?= /lib/modules/$(shell uname -r)/build

.PHONY: help init update build build-all install build-driver install-driver build-runtime build-compiler doctor quickstart check-versions test check clean

help:
	@echo "aries-open-suite targets:"
	@echo "  make init             Initialize and check out driver, runtime, and compiler submodules"
	@echo "  make update           Pull latest main commits for all submodules"
	@echo "  make install          Build and install aries-rt and mxcc into PREFIX/bin ($(PREFIX)/bin)"
	@echo "  make build            Build runtime (aries-rt) and compiler (mxcc) in release mode"
	@echo "  make build-all        Build Linux PCIe kernel module, runtime, and compiler"
	@echo "  make build-driver     Build aries_open.ko against KDIR=$(KDIR)"
	@echo "  make install-driver   Install aries-open-driver via DKMS, udev, and modprobe (requires sudo)"
	@echo "  make doctor           Check toolchain, binaries, driver, /dev/aries0, and mock device"
	@echo "  make quickstart       Run mock runtime self-test and compiler ONNX-to-MXQ smoke"
	@echo "  make build-runtime    Build runtime/ (aries-rt CLI and libaries_open_rt)"
	@echo "  make build-compiler   Build compiler/ (mxcc CLI)"
	@echo "  make check-versions   Check that the runtime mock driver version matches the driver MODULE_VERSION"
	@echo "  make test             Run check-versions and the release tests for runtime and compiler"
	@echo "  make check            Run clippy across runtime and compiler workspaces"
	@echo "  make clean            Clean build outputs in driver, runtime, and compiler"

init:
	git submodule update --init --recursive

update:
	git submodule update --remote --merge

install:
	bash scripts/install.sh --prefix "$(PREFIX)"

build: build-runtime build-compiler

build-all: build-driver build-runtime build-compiler

build-driver:
	$(MAKE) -C driver KDIR="$(KDIR)"

install-driver:
	@test -f driver/install.sh || { echo "Run 'make init' first so driver/ is checked out."; exit 1; }
	sudo bash driver/install.sh

build-runtime:
	$(CARGO) build --locked --release --manifest-path runtime/Cargo.toml

build-compiler:
	$(CARGO) build --locked --release --manifest-path compiler/Cargo.toml

doctor:
	@echo "=== Toolchain ==="
	@rustc --version 2>/dev/null || echo "rustc: missing"
	@cargo --version 2>/dev/null || echo "cargo: missing"
	@echo "=== Installed binaries ==="
	@command -v aries-rt || ls -l "$(PREFIX)/bin/aries-rt" runtime/target/release/aries-rt 2>/dev/null || echo "aries-rt: not built"
	@command -v mxcc || ls -l "$(PREFIX)/bin/mxcc" compiler/target/release/mxcc 2>/dev/null || echo "mxcc: not built"
	@echo "=== Driver and device ==="
	@if [ -x driver/install.sh ]; then bash driver/install.sh --status; else echo "driver/: run make init"; fi
	@echo "=== Runtime mock check ==="
	@if command -v aries-rt >/dev/null 2>&1; then aries-rt info --mock; elif [ -x "$(PREFIX)/bin/aries-rt" ]; then "$(PREFIX)/bin/aries-rt" info --mock; elif [ -x runtime/target/release/aries-rt ]; then ./runtime/target/release/aries-rt info --mock; fi

quickstart:
	@RT=$$(command -v aries-rt || echo "$(PREFIX)/bin/aries-rt"); \
	if [ ! -x "$$RT" ]; then RT=./runtime/target/release/aries-rt; fi; \
	"$$RT" selftest --mock
	MXCC=$$(command -v mxcc || echo "$(PREFIX)/bin/mxcc") bash compiler/scripts/quickstart.sh linear

check-versions:
	bash scripts/check-versions.sh

test: check-versions
	$(CARGO) test --locked --workspace --release --manifest-path runtime/Cargo.toml
	$(CARGO) test --locked --workspace --release --manifest-path compiler/Cargo.toml

check:
	$(CARGO) clippy --locked --workspace --all-targets --manifest-path runtime/Cargo.toml -- -D warnings
	$(CARGO) clippy --locked --workspace --all-targets --manifest-path compiler/Cargo.toml -- -D warnings

clean:
	$(CARGO) clean --manifest-path runtime/Cargo.toml
	$(CARGO) clean --manifest-path compiler/Cargo.toml
	-if [ -f driver/Makefile ] && [ -d "$(KDIR)" ]; then $(MAKE) -C driver KDIR="$(KDIR)" clean; fi
