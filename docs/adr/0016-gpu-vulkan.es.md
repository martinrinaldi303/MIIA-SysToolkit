[English](0016-gpu-vulkan.md) · **Español**

# ADR 0016: GPU con Vulkan

## Contexto

Martín pidió que, si hay GPU, el modelo se cargue en la VRAM. El `llama-server` del USB era la compilación solo CPU. Martín aprobó bajar el asset Vulkan del mismo release, `llama-b12977-bin-ubuntu-vulkan-x64.tar.gz` (36,5 MB). Su sha256 (`0c594d39…381a`) coincide con el que informa GitHub.

## Decisión

- **Catálogo.** Pasa a usar el asset Vulkan.
  - Los 21 archivos de la compilación CPU son idénticos byte a byte (mismos sha256); el asset Vulkan solo suma `libggml-vulkan.so`.
  - Ese backend se carga con `dlopen` y necesita `libvulkan.so.1` de la distro. Va en `gpu_libs` y no en `system_libs`: si falta, la IA corre en CPU igual que antes.
- **Elección del dispositivo.** Con `libvulkan` presente, `LlamaServer` corre `llama-server --list-devices` y elige la GPU con más memoria libre. Descarta Vulkan por software (llvmpipe, lavapipe, SwiftShader), que es más lento que la CPU, y las GPU con menos de 1 GB libre.
- **Arranque.** Con GPU: `--device VulkanN -ngl auto` (llama.cpp sube las capas que entran). Sin GPU: `--device none -ngl 0`. Las opciones se verificaron en el texto de ayuda del binario.
- **Si falla.** Si la carga en GPU falla (driver, memoria), se reintenta en CPU con el mismo binario y se avisa el motivo.
- **Información.** `/ia`, el arranque y la auditoría dicen si la IA corre en CPU o en qué GPU.

## Consecuencias

- **Distros:** Kali y Mint traen `libvulkan1` y `mesa-vulkan-drivers` (matriz); Arch live no trae `libvulkan`, así que ahí la IA queda en CPU.
- **GPU integradas** (como la del Ryzen 5600GT de Martín): comparten la RAM. La ganancia es incierta y puede usar más memoria que en CPU. Hay que medirlo en el equipo real.
- **Sin probar todavía con una GPU real:** los tests usan un servidor falso con dispositivos simulados.
