[English](prueba-pc-real.md) · **Español**

# Pruebas en un equipo real

Dos pruebas que en VM no se pueden hacer bien. Se usa la unidad Ventoy con MIIA y un equipo real arrancado desde el USB. No hace falta Internet.

## 1. Pasar de una distro a otra con la memoria

**Qué se busca.** Que dos distros distintas, en el mismo equipo, compartan la memoria y reconozcan que es el mismo equipo.

En VM ya funcionó: Arch, Kali y Fedora compartieron la base. Pero la huella del equipo (`host_fingerprint`) mezcla fabricante y modelo (DMI) con las MAC de las placas de red físicas, y en un equipo real puede cambiar entre distros:

- si una distro no carga el driver de la placa Wi-Fi (falta el firmware), esa MAC no aparece;
- si NetworkManager usa una MAC aleatoria al buscar redes, la MAC que se lee es otra.

Pasos:

1. Arrancar **Arch** desde Ventoy y abrir MIIA con `miia`.
2. Pedir «chequeo general» y después «informe del equipo». Contestar el feedback cuando lo pregunte.
3. Escribir `/persistencia` y anotar el **id del equipo** y la cantidad de sesiones. Salir con `salir`.
4. Apagar. Arrancar **Kali** (o Ubuntu 26.10) desde Ventoy y abrir MIIA.
5. Escribir `/persistencia`: el **id del equipo tiene que ser el mismo**, y tienen que aparecer las sesiones de Arch.
6. Escribir `/memoria`: tienen que aparecer las experiencias del paso 2.
7. Repetir los pasos 4 y 5 con el **Wi-Fi conectado** y con el **Wi-Fi apagado**.

**Qué anotar.** Las distros probadas, si el id coincidió y, si no coincidió, en qué caso (Wi-Fi conectado o apagado, distro).

## 2. Tiempos de la IA y aciertos por perfil

**Qué se busca.** Medir en hardware real cuánto tarda la IA y cuántos pedidos entiende bien, para fijar el umbral mínimo de aciertos de cada perfil (roadmap, Fase 4). El perfil (Lite, Medium o Advanced) lo elige MIIA según la memoria del equipo.

En una terminal de la distro arrancada desde Ventoy:

```sh
time miia --eval-intents rules | tail -n 3
time miia --eval-intents llm
```

El segundo comando:

- verifica el modelo, lo carga y lo prepara;
- pasa todas las frases de `eval/intents.eval.json`;
- muestra el tiempo de cada etapa, el tiempo por pedido y el puntaje.

Tarda: la verificación lee el modelo entero desde el USB.

**Qué anotar, por cada equipo y distro:**

- el procesador, la memoria RAM y si tiene placa de video (`miia --detect | grep -A6 '"hardware"'`);
- el modelo y el perfil que eligió, y el dispositivo (CPU o GPU);
- los tiempos de verificación, carga y preparación, y los segundos por pedido;
- el puntaje del backend de reglas y el de la IA, y qué frases fallaron.

Con esos números se fija el umbral de cada perfil en `tests/test_evaluation.py` y se anota en `docs/compatibility-matrix.md`.
