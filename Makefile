# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc.

CARGO ?= cargo
KDIR ?= /lib/modules/$(shell uname -r)/build

DRIVER_NAME := $(shell awk -F= '/^PACKAGE_NAME=/{gsub(/"/, "", $$2); print $$2}' driver/dkms.conf 2>/dev/null)
DRIVER_VER  := $(shell awk -F= '/^PACKAGE_VERSION=/{gsub(/"/, "", $$2); print $$2}' driver/dkms.conf 2>/dev/null)

.PHONY: help init update build build-all build-driver install-driver build-runtime build-compiler test check clean

help:
	@echo "aries-open-suite targets:"
	@echo "  make init             Initialize and check out driver, runtime, and compiler submodules"
	@echo "  make update           Pull latest main commits for all submodules"
	@echo "  make build            Build runtime (aries-rt) and compiler (mxcc) in release mode"
	@echo "  make build-all        Build Linux PCIe kernel module, runtime, and compiler"
	@echo "  make build-driver     Build aries_open.ko against KDIR=$(KDIR)"
	@echo "  make install-driver   Install aries-open-driver via DKMS and udev rules (requires sudo)"
	@echo "  make build-runtime    Build runtime/ (aries-rt CLI and libaries_open_rt)"
	@echo "  make build-compiler   Build compiler/ (mxcc CLI)"
	@echo "  make test             Run release unit and integration tests for runtime and compiler"
	@echo "  make check            Run clippy across runtime and compiler workspaces"
	@echo "  make clean            Clean build outputs in driver, runtime, and compiler"

init:
	git submodule update --init --recursive

update:
	git submodule update --remote --merge

build: build-runtime build-compiler

build-all: build-driver build-runtime build-compiler

build-driver:
	$(MAKE) -C driver KDIR="$(KDIR)"

install-driver:
	@test -n "$(DRIVER_NAME)" -a -n "$(DRIVER_VER)" || { echo "Run 'make init' first so driver/dkms.conf exists."; exit 1; }
	sudo rm -rf "/usr/src/$(DRIVER_NAME)-$(DRIVER_VER)"
	sudo cp -r driver "/usr/src/$(DRIVER_NAME)-$(DRIVER_VER)"
	sudo rm -rf "/usr/src/$(DRIVER_NAME)-$(DRIVER_VER)/.git"
	sudo dkms remove -m "$(DRIVER_NAME)" -v "$(DRIVER_VER)" --all 2>/dev/null || true
	sudo dkms add -m "$(DRIVER_NAME)" -v "$(DRIVER_VER)"
	sudo dkms build -m "$(DRIVER_NAME)" -v "$(DRIVER_VER)"
	sudo dkms install -m "$(DRIVER_NAME)" -v "$(DRIVER_VER)"
	sudo cp driver/60-aries-open.rules /etc/udev/rules.d/
	sudo udevadm control --reload-rules
	sudo modprobe aries_open

build-runtime:
	$(CARGO) build --release --manifest-path runtime/Cargo.toml

build-compiler:
	$(CARGO) build --release --manifest-path compiler/Cargo.toml

test:
	$(CARGO) test --workspace --release --manifest-path runtime/Cargo.toml
	$(CARGO) test --workspace --release --manifest-path compiler/Cargo.toml

check:
	$(CARGO) clippy --workspace --all-targets --manifest-path runtime/Cargo.toml -- -D warnings
	$(CARGO) clippy --workspace --all-targets --manifest-path compiler/Cargo.toml -- -D warnings

clean:
	$(CARGO) clean --manifest-path runtime/Cargo.toml
	$(CARGO) clean --manifest-path compiler/Cargo.toml
	-if [ -f driver/Makefile ] && [ -d "$(KDIR)" ]; then $(MAKE) -C driver KDIR="$(KDIR)" clean; fi
