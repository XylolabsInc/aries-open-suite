<!-- SPDX-License-Identifier: Apache-2.0
     Copyright (c) 2026 Jiyong Youn (hletrd), Xylolabs Inc. -->

# Troubleshooting

PCI reset steps and all error codes are in the
[driver troubleshooting page](https://github.com/XylolabsInc/aries-open-driver/blob/main/docs/troubleshooting.md).

## Health check

```sh
# The card's IOMMU group should have type DMA and hold only the card
BDF=0000:01:00.0
cat /sys/bus/pci/devices/$BDF/iommu_group/type
ls /sys/bus/pci/devices/$BDF/iommu_group/devices

# Driver load messages, then the card's identity, telemetry and self-test
sudo dmesg | grep -E "aries_open|aries0" | tail -n 10
aries-rt info
aries-rt selftest
```

Replace `0000:01:00.0` with the card's address from `lspci -d 209f:`.
`aries-rt selftest --mock` runs the same checks without the card.

## Symptoms

| Symptom | Cause and fix |
| --- | --- |
| `Permission denied` opening `/dev/aries0` | Your user is not in the group the udev rule sets (`render`). Run `sudo usermod -aG render "$USER"` and log in again. |
| `modprobe aries_open` fails with `Key was rejected by service` | Secure Boot rejected the unsigned module. Set `mok_signing_key` and `mok_certificate` in `/etc/dkms/framework.conf`, enroll the key with `mokutil --import`, and reinstall the driver. |
| No `/dev/aries0` after loading `aries_open` | Mobilint's `aries` module has the card. Run `sudo modprobe -r aries`, reload `aries_open` and check `dmesg`. |
| `ENOMEM` while loading a large model | The locked-memory limit (`ulimit -l`) is too low, or your own program sends a DMA transfer larger than the driver's `max_dma_bytes` (256 MiB). Raise `ulimit -l` to at least 256 MiB. |
| `ENOMEM` allocating card memory for a 7B or 8B model | Another model or process holds card memory. Stop it. |
| `ETIMEDOUT` waiting for a core | A core hangs. Reload the driver. If the core stays stuck, unload the driver and reset the PCI function as the driver troubleshooting page describes. |
| Every DMA call returns `EIO` after an aborted run | The driver could not confirm a DMA stop and turned DMA off. Reload it, which resets the card. If the reset fails, power-cycle the host. |
| A Mobilint `.mxq` from an older compiler runs once, then hangs, or gives garbled output in `global4` or `global8` | Files from Mobilint's compiler before 1.4 need a recent runtime. Update `aries-open-runtime`. |
| VLM or ASR embeddings are garbage | Tensors with `dtype_code = 0x8003` are IEEE FP16, not scaled INT16. Use the runtime's FP16 pack and unpack helpers. |
| An `.mxq` from `mxcc compile` does not run on the card | `mxcc compile` writes host-reference-only files for `mxcc sim` and `mxcc check`. Build with `mxcc compile-onnx-pack` and run with `aries-rt pack-onnx`. |
| `bench report` refuses to compute a ratio | The two CSVs differ in PCI address, dataset, prepared-tensor hash, contract hash, batch, warm-up or iteration count. Rerun both with the same arguments and inputs. |

## Trademarks

Independent community project; not affiliated with, endorsed by, or sponsored by Mobilint, Inc. Mobilint and ARIES are trademarks or registered trademarks of Mobilint, Inc.
