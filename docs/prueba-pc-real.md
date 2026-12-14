**English** · [Español](prueba-pc-real.es.md)

# Tests on real hardware

Two tests that cannot be done properly in a VM. They use the Ventoy drive with MIIA and a real computer booted from the USB drive. No Internet is needed.

## 1. Moving from one distro to another with the memory

**Goal.** Two different distros, on the same computer, sharing the memory and recognizing that it is the same computer.

It already worked in a VM: Arch, Kali and Fedora shared the database. But the computer's fingerprint (`host_fingerprint`) mixes manufacturer and model (DMI) with the MAC addresses of the physical network cards, and on a real computer it may change between distros:

- if a distro does not load the Wi-Fi card driver (missing firmware), that MAC does not show up;
- if NetworkManager uses a random MAC when scanning for networks, the MAC that is read is a different one.

Steps:

1. Boot **Arch** from Ventoy and open MIIA with `miia`.
2. Ask for «chequeo general» (general check) and then «informe del equipo» (computer report). Answer the feedback when asked.
3. Type `/persistencia` and write down the **computer id** and the number of sessions. Leave with `salir`.
4. Shut down. Boot **Kali** (or Ubuntu 26.10) from Ventoy and open MIIA.
5. Type `/persistencia`: the **computer id must be the same**, and the Arch sessions must appear.
6. Type `/memoria`: the experiences from step 2 must appear.
7. Repeat steps 4 and 5 with **Wi-Fi connected** and with **Wi-Fi off**.

**What to write down.** The distros tested, whether the id matched and, if it did not, in which case (Wi-Fi connected or off, distro).

## 2. AI timings and accuracy per profile

**Goal.** Measure on real hardware how long the AI takes and how many requests it understands correctly, to set the minimum accuracy threshold for each profile (roadmap, Phase 4). MIIA picks the profile (Lite, Medium or Advanced) according to the computer's memory.

In a terminal of the distro booted from Ventoy:

```sh
time miia --eval-intents rules | tail -n 3
time miia --eval-intents llm
```

The second command:

- verifies the model, loads it and warms it up;
- runs every phrase in `eval/intents.eval.json`;
- shows the time of each stage, the time per request and the score.

It takes a while: verification reads the whole model from the USB drive.

**What to write down, for each computer and distro:**

- the processor, the RAM and whether it has a graphics card (`miia --detect | grep -A6 '"hardware"'`);
- the model and profile it chose, and the device (CPU or GPU);
- the verification, load and warm-up times, and the seconds per request;
- the score of the rules backend and the AI's, and which phrases failed.

With those numbers, each profile's threshold is set in `tests/test_evaluation.py` and recorded in `docs/compatibility-matrix.md`.
