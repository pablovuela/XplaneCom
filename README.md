# X-Plane COM

**X-Plane COM** is an OpenDeck plugin for controlling COM1 and COM2 radios in X-Plane 12, using any OpenDeck-compatible device.

**X-Plane COM** es un plugin de OpenDeck para controlar las radios COM1 y COM2 en X-Plane 12, usando cualquier dispositivo compatible con OpenDeck.

---

## Features / Características

- **RX toggle** — Enable/disable reception on COM1 and COM2 independently
- **TX select** — Select which radio to transmit on
- **Swap** — Swap active ↔ standby frequency on COM1 and COM2
- **Frequency dial** — Adjust standby frequency with a rotary encoder (coarse: ±1 MHz / fine: ±25 kHz)
- **Fine mode toggle** — Press the encoder to switch between coarse and fine adjustment
- **Dynamic icons** — Button icons update in real time to reflect the actual state in X-Plane
- **Frequency display** — Active frequency shown on RX buttons, standby frequency shown on Swap buttons

---

- **Toggle RX** — Activa/desactiva la recepción en COM1 y COM2 de forma independiente
- **Selección TX** — Selecciona por qué radio transmitir
- **Swap** — Intercambia la frecuencia activa ↔ standby en COM1 y COM2
- **Perilla de frecuencia** — Ajusta la frecuencia standby con un encoder rotatorio (grueso: ±1 MHz / fino: ±25 kHz)
- **Toggle modo fino** — Pulsa el encoder para alternar entre ajuste grueso y fino
- **Iconos dinámicos** — Los iconos de los botones se actualizan en tiempo real reflejando el estado real en X-Plane
- **Frecuencia en pantalla** — La frecuencia activa se muestra en los botones RX y la standby en los botones Swap

---

## Requirements / Requisitos

- [X-Plane 12](https://www.x-plane.com/)
- [OpenDeck](https://github.com/nekename/OpenDeck) v7.0.0 or later / v7.0.0 o superior
- Any OpenDeck-compatible device with buttons and/or rotary encoders
- Python 3 (included in the OpenDeck Flatpak on Linux / incluido en el Flatpak de OpenDeck en Linux)

---

## Installation / Instalación

### Linux (Flatpak)

```bash
# 1. Download the latest release / Descarga la última versión
#    https://github.com/dronpablo/xplane-com/releases

# 2. Extract to the OpenDeck plugins folder / Extrae en la carpeta de plugins de OpenDeck
unzip xplane-com.zip -d ~/.var/app/me.amankhanna.opendeck/config/opendeck/plugins/

# 3. Copy the websocket module into the plugin folder / Copia el módulo websocket en la carpeta del plugin
pip3 install websocket-client --target ~/.var/app/me.amankhanna.opendeck/config/opendeck/plugins/dronpablo.xplanecom.sdPlugin/

# 4. Restart OpenDeck / Reinicia OpenDeck
```

### Other platforms / Otras plataformas

Install `websocket-client` for your Python installation and place the plugin folder in your OpenDeck plugins directory.

Instala `websocket-client` para tu instalación de Python y coloca la carpeta del plugin en el directorio de plugins de OpenDeck.

---

## Available Actions / Acciones disponibles

| Action / Acción | Description / Descripción | Controller |
|---|---|---|
| RX COM1 | Toggle COM1 reception / Toggle recepción COM1 | Keypad |
| RX COM2 | Toggle COM2 reception / Toggle recepción COM2 | Keypad |
| TX COM1 | Transmit on COM1 / Transmitir por COM1 | Keypad |
| TX COM2 | Transmit on COM2 / Transmitir por COM2 | Keypad |
| Swap COM1 | Swap active↔standby COM1 | Keypad |
| Swap COM2 | Swap active↔standby COM2 | Keypad |
| Frecuencia COM1 | Adjust COM1 standby frequency / Ajustar frecuencia standby COM1 | Encoder |
| Frecuencia COM2 | Adjust COM2 standby frequency / Ajustar frecuencia standby COM2 | Encoder |

---

## How it works / Cómo funciona

The plugin communicates with X-Plane 12 via its local REST API (`localhost:8086`) and with OpenDeck via WebSocket. It polls X-Plane every second to read the actual radio state and updates button icons accordingly — ensuring the display is always in sync with the simulator, regardless of how the state was changed (cockpit clicks, keyboard shortcuts, etc).

El plugin se comunica con X-Plane 12 a través de su API REST local (`localhost:8086`) y con OpenDeck mediante WebSocket. Consulta X-Plane cada segundo para leer el estado real de las radios y actualiza los iconos de los botones en consecuencia, asegurando que la pantalla esté siempre sincronizada con el simulador, independientemente de cómo se haya cambiado el estado (clics en el cockpit, atajos de teclado, etc).

---

## License / Licencia

GNU General Public License v3.0 — see [LICENSE](LICENSE) for details

---

## Dependencias incluidas

Este plugin incluye una copia vendorizada de [websocket-client](https://github.com/websocket-client/websocket-client) v1.9.0, de engn33r, distribuida bajo licencia Apache License 2.0. Se incluye directamente en el repositorio para que el plugin funcione sin pasos de instalación adicionales.

---

## Author / Autor

dronpablo
