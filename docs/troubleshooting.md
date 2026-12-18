# Stack-wide troubleshooting

Cross-component triage across `aries-open-driver`, `aries-open-runtime`, `aries-open-compiler`, and `bench/`. For kernel register fields and PCI reset commands, see [aries-open-driver/docs/troubleshooting.md](https://github.com/XylolabsInc/aries-open-driver/blob/main/docs/troubleshooting.md).

## Symptom decision matrix

| Symptom | Likely Layer | Root Cause & Fix |
| --- | --- | --- |
| `Permission denied` opening `/dev/aries0` | Driver / udev | User lacks the `60-aries-open.rules` group (`render` default). Add user, reload udev rules, and re-login. |
| `modprobe aries_open` fails with `Key was rejected by service` | Driver / Secure Boot | Module is unsigned under Secure Boot. Configure `mok_signing_key` and `mok_certificate` in `/etc/dkms/framework.conf`, enroll MOK, and rebuild via DKMS. |
| `/dev/aries0` missing after `modprobe aries_open` | Driver / PCI bind | Official `aries` module holds `0x209F:0x0000`. Unload `aries` before loading `aries_open` and inspect `dmesg`. |
| `ENOMEM` during large model load (`> 256 MiB` blob) | Driver / Runtime DMA | Low `ulimit -l` (`RLIMIT_MEMLOCK`) or unchunked client over `max_dma_bytes` (`256 MiB`). Raise `ulimit -l` (`>= 256 MiB`) and set `ARIES_DMA_CHUNK_BYTES=67108864` (`64 MiB`). |
| `ENOMEM` allocating DDR for a 7B-8B model | Runtime / DDR banks | One `ARIES_IOC_ALLOC_NPU_DDR` cannot cross a `4 GiB` bank boundary. Use `AddressMap::PerBank` (on `main`) and free other resident models. |
| `ETIMEDOUT` in `ARIES_IOC_WAIT_DONE` (`core_st` stuck) | Driver / ISA | Check `dmesg` `wait_done timeout` (`toggle`, `prev`, `clk_top`, `core_st`). If stuck across reload, unbind `aries_open` and run PCI function reset or dedicated-bridge `SBR`. |
| `EIO` on all DMA calls after an abort | Driver quarantine | A DMA channel failed `dma_chan_stop()`, disabling bus mastering and quarantining mappings. Unbind/reload for `pci_reset_function_locked()`; if reset fails, cold power-cycle. |
| First run passes, second run hangs on older `.mxq` | Runtime / Legacy IMEM | Legacy compiler outputs emit `> 128 B` (e.g., `320 B`) self-overwriting `0xFF14` bootstraps. `PinnedImemBlob.always_reload` (`bytes.len() > 128`) reloads IMEM per dispatch. |
| Garbled output on compiler `< 1.4` models in `global4`/`global8` | Runtime / Legacy RMI | Pre-`1.4` graphs skip Global Core -> local BAR4 RMI broadcast. `legacy_local_rmi` writes local + global RMI SRAMs directly. |
| Garbage multimodal embeddings on VLM/ASR (`0x8003`) | Runtime / Tensor I/O | `dtype_code = 0x8003` is IEEE-754 binary16 (FP16, flat or `tiled64`), not scaled INT16 (`pack_f32_to_f16*` / `unpack_f16_to_f32*`). |
| `mxcc` vision `.mxq` rejected or lacks native compute | Compiler / Vision | Vision CNN/YOLOv8 lowering emits `host-reference-only` until `VEC_EXEC`/`SFU`/non-1x1 conv opcodes are decoded; use `mxcc sim` on host or public `.mxq` files on silicon. |
| `bench report` refuses to emit a comparison ratio | Suite `bench/` | Contract mismatch (`pci_bdf`, dataset, prepared-tensor SHA-256, contract hash, batch, warm-up, or iteration count). Regenerate both CSVs with identical arguments and inputs. |

## Quick health check sequence

```sh
# 1. Confirm IOMMU group is singleton strict DMA
BDF=0000:01:00.0
cat /sys/bus/pci/devices/$BDF/iommu_group/type
ls /sys/bus/pci/devices/$BDF/iommu_group/devices

# 2. Confirm driver load, firmware version, clocks, and telemetry
dmesg | grep -E "aries_open|aries0" | tail -n 10
./runtime/target/release/aries-rt info --device /dev/aries0

# 3. Run host-free and device self-test
./runtime/target/release/aries-rt selftest --mock
./runtime/target/release/aries-rt selftest --device /dev/aries0
```

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
