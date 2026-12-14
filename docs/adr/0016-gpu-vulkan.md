**English** · [Español](0016-gpu-vulkan.es.md)

# ADR 0016: GPU with Vulkan

## Context

Martín asked for the model to be loaded into VRAM when there is a GPU. The `llama-server` on the USB drive was the CPU-only build. Martín approved downloading the Vulkan asset from the same release, `llama-b12977-bin-ubuntu-vulkan-x64.tar.gz` (36.5 MB). Its sha256 (`0c594d39…381a`) matches the one GitHub reports.

## Decision

- **Catalog.** It switches to the Vulkan asset.
  - The 21 files of the CPU build are byte-for-byte identical (same sha256); the Vulkan asset only adds `libggml-vulkan.so`.
  - That backend is loaded with `dlopen` and needs the distro's `libvulkan.so.1`. It goes in `gpu_libs` and not in `system_libs`: if it is missing, the AI runs on the CPU as before.
- **Device choice.** With `libvulkan` present, `LlamaServer` runs `llama-server --list-devices` and picks the GPU with the most free memory. It discards software Vulkan (llvmpipe, lavapipe, SwiftShader), which is slower than the CPU, and GPUs with less than 1 GB free.
- **Startup.** With a GPU: `--device VulkanN -ngl auto` (llama.cpp offloads the layers that fit). Without a GPU: `--device none -ngl 0`. The options were checked against the binary's help text.
- **On failure.** If loading on the GPU fails (driver, memory), it retries on the CPU with the same binary and reports why.
- **Information.** `/ia`, startup and the audit log say whether the AI runs on the CPU or on which GPU.

## Consequences

- **Distros:** Kali and Mint ship `libvulkan1` and `mesa-vulkan-drivers` (matrix); the Arch live image does not ship `libvulkan`, so there the AI stays on the CPU.
- **Integrated GPUs** (like the one in Martín's Ryzen 5600GT): they share system RAM. The gain is uncertain and it may use more memory than the CPU. It has to be measured on the real computer.
- **Not yet tested with a real GPU:** the tests use a fake server with simulated devices.
