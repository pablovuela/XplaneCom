#!/usr/bin/python3
import sys
import os
sys.path.append(os.path.dirname(__file__))

# =============================================================================
# xplane_com_monitor.py — Plugin OpenDeck para X-Plane 12
# Control completo de radios COM1 y COM2
#
# Acciones:
#   dronpablo.xplanecom.rx1    — Toggle recepción COM1
#   dronpablo.xplanecom.rx2    — Toggle recepción COM2
#   dronpablo.xplanecom.tx1    — Seleccionar TX en COM1
#   dronpablo.xplanecom.tx2    — Seleccionar TX en COM2
#   dronpablo.xplanecom.swap1  — Swap activa<->standby COM1
#   dronpablo.xplanecom.swap2  — Swap activa<->standby COM2
#   dronpablo.xplanecom.freq1  — Perilla frecuencia standby COM1
#   dronpablo.xplanecom.freq2  — Perilla frecuencia standby COM2
# =============================================================================

import json
import base64
import time
import threading
import argparse
import urllib.request
import re
import websocket

# --- Argumentos de OpenDeck --------------------------------------------------
parser = argparse.ArgumentParser()
parser.add_argument('-port', type=int, required=True)
parser.add_argument('-pluginUUID', type=str, required=True)
parser.add_argument('-registerEvent', type=str, required=True)
parser.add_argument('-info', type=str, required=True)
args = parser.parse_args()

PLUGIN_UUID    = args.pluginUUID
REGISTER_EVENT = args.registerEvent
WS_PORT        = args.port

XPLANE_API = "http://localhost:8086/api/v3/datarefs"
PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
ICON_DIR   = os.path.join(PLUGIN_DIR, "bitmaps")

# =============================================================================
# ESTADO EN MEMORIA
# =============================================================================
freq_mode = {"com1": "coarse", "com2": "coarse"}  # coarse | fine

# Caché local del último valor de standby conocido (para actualización optimista)
# Se inicializa en None y se rellena en cuanto el polling lee el primer valor real
local_stby = {"com1": None, "com2": None}
local_stby_lock = threading.Lock()

# =============================================================================
# ICONOS
# =============================================================================
def load_icon(path):
    try:
        with open(path, 'rb') as f:
            return "data:image/png;base64," + base64.b64encode(f.read()).decode()
    except Exception as e:
        print(f"[WARN] No se pudo cargar icono {path}: {e}", flush=True)
        return None

ICONS = {
    "com1_on":  load_icon(os.path.join(ICON_DIR, "com1on.png")),
    "com1_off": load_icon(os.path.join(ICON_DIR, "com1.png")),
    "com2_on":  load_icon(os.path.join(ICON_DIR, "com2on.png")),
    "com2_off": load_icon(os.path.join(ICON_DIR, "com2.png")),
    "mic1_on":  load_icon(os.path.join(ICON_DIR, "mic1on.png")),
    "mic1_off": load_icon(os.path.join(ICON_DIR, "mic1.png")),
    "mic2_on":  load_icon(os.path.join(ICON_DIR, "mic2on.png")),
    "mic2_off": load_icon(os.path.join(ICON_DIR, "mic2.png")),
    "swap1": load_icon(os.path.join(ICON_DIR, "swap1.png")),
    "swap2": load_icon(os.path.join(ICON_DIR, "swap2.png")),
}

# =============================================================================
# CONTEXTOS DE BOTONES
# =============================================================================
ACTION_CONTEXTS = {
    "dronpablo.xplanecom.rx1":   None,
    "dronpablo.xplanecom.rx2":   None,
    "dronpablo.xplanecom.tx1":   None,
    "dronpablo.xplanecom.tx2":   None,
    "dronpablo.xplanecom.swap1": None,
    "dronpablo.xplanecom.swap2": None,
    "dronpablo.xplanecom.freq1": None,
    "dronpablo.xplanecom.freq2": None,
}

ws_conn = None
dataref_ids = {}

# =============================================================================
# API X-PLANE
# =============================================================================
def get_dataref_id(name):
    if name in dataref_ids:
        return dataref_ids[name]
    try:
        req = urllib.request.Request(XPLANE_API,
            headers={'Accept': 'application/json'})
        with urllib.request.urlopen(req, timeout=3) as r:
            data = r.read().decode()
        m = re.search(
            r'"id":(\d+),"is_writable":true,"name":"' + re.escape(name) + '"',
            data)
        if m:
            dataref_ids[name] = int(m.group(1))
            return dataref_ids[name]
    except Exception as e:
        print(f"[ERROR] get_dataref_id {name}: {e}", flush=True)
    return None

def get_dataref_value(did):
    try:
        req = urllib.request.Request(f"{XPLANE_API}/{did}/value",
            headers={'Accept': 'application/json'})
        with urllib.request.urlopen(req, timeout=2) as r:
            return json.loads(r.read().decode()).get('data')
    except:
        return None

def set_dataref_value(did, value):
    try:
        body = json.dumps({"data": value}).encode()
        req = urllib.request.Request(f"{XPLANE_API}/{did}/value",
            data=body, method='PATCH',
            headers={'Accept': 'application/json', 'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=2) as r:
            return r.status == 200
    except Exception as e:
        print(f"[ERROR] set_dataref_value {did}={value}: {e}", flush=True)
        return False

# =============================================================================
# UTILIDAD: formatear frecuencia
# =============================================================================
def fmt_mhz(value):
    s = str(value)
    return f"{s[:-3]}.{s[-3:]}"

def send_title(context, title):
    if ws_conn and context:
        try:
            ws_conn.send(json.dumps({"event": "setTitle", "context": context, "payload": {"title": title, "target": 0}}))
        except Exception as e:
            print(f"[ERROR] setTitle: {e}", flush=True)

# =============================================================================
# ACCIONES RX / TX
# =============================================================================
def action_rx_toggle(canal):
    name = f"sim/cockpit2/radios/actuators/audio_selection_com{canal}"
    did = get_dataref_id(name)
    if did is None: return
    current = get_dataref_value(did)
    if current is None: return
    set_dataref_value(did, 0 if current != 0 else 1)
    print(f"[RX] COM{canal} → {'OFF' if current != 0 else 'ON'}", flush=True)

def action_tx_select(canal):
    did = get_dataref_id("sim/cockpit2/radios/actuators/audio_com_selection")
    if did is None: return
    set_dataref_value(did, 5 + canal)  # 1→6, 2→7
    print(f"[TX] COM{canal}", flush=True)

# =============================================================================
# ACCIONES SWAP
# =============================================================================
def action_swap(canal):
    name_activa  = f"sim/cockpit2/radios/actuators/com{canal}_frequency_hz_833"
    name_standby = f"sim/cockpit2/radios/actuators/com{canal}_standby_frequency_hz_833"
    id_activa  = get_dataref_id(name_activa)
    id_standby = get_dataref_id(name_standby)
    if not all([id_activa, id_standby]): return
    activa  = get_dataref_value(id_activa)
    standby = get_dataref_value(id_standby)
    if None in [activa, standby]: return
    set_dataref_value(id_activa,  standby)
    set_dataref_value(id_standby, activa)

    # Actualización optimista: tras el swap, el nuevo standby es la antigua activa
    key = f"com{canal}"
    with local_stby_lock:
        local_stby[key] = activa
    action_uuid = f"dronpablo.xplanecom.swap{canal}"
    send_title(ACTION_CONTEXTS[action_uuid], fmt_mhz(activa))

    print(f"[SWAP] COM{canal}: activa={fmt_mhz(standby)} stby={fmt_mhz(activa)}", flush=True)

# =============================================================================
# ACCIONES FRECUENCIA (actualización optimista)
# =============================================================================
def action_freq(canal, ticks):
    """Ajusta la frecuencia STANDBY según el modo coarse/fine.
    Actualiza inmediatamente el valor local y la pantalla del deck,
    y envía el cambio a X-Plane. El polling de fondo corrige cualquier
    desincronización cada 1s."""
    key  = f"com{canal}"
    mode = freq_mode[key]
    step = 1000 if mode == "coarse" else 25
    name_standby = f"sim/cockpit2/radios/actuators/com{canal}_standby_frequency_hz_833"

    with local_stby_lock:
        current = local_stby[key]

    # Si todavía no tenemos un valor en caché (arranque), leerlo una vez de X-Plane
    if current is None:
        did = get_dataref_id(name_standby)
        if did is None: return
        current = get_dataref_value(did)
        if current is None: return

    new_val = max(118000, min(136975, current + ticks * step))

    # 1) Actualizar caché local y pantalla INMEDIATAMENTE
    with local_stby_lock:
        local_stby[key] = new_val
    action_uuid = f"dronpablo.xplanecom.freq{canal}"
    send_title(ACTION_CONTEXTS[action_uuid], fmt_mhz(new_val))
    # El botón de swap correspondiente también muestra el standby
    swap_uuid = f"dronpablo.xplanecom.swap{canal}"
    send_title(ACTION_CONTEXTS[swap_uuid], fmt_mhz(new_val))

    # 2) Enviar a X-Plane (puede tardar, pero la pantalla ya está actualizada)
    did = get_dataref_id(name_standby)
    if did is not None:
        set_dataref_value(did, new_val)

def action_freq_toggle_mode(canal):
    key = f"com{canal}"
    freq_mode[key] = "fine" if freq_mode[key] == "coarse" else "coarse"
    print(f"[FREQ] COM{canal} modo → {freq_mode[key]}", flush=True)

# =============================================================================
# OPENDECK: setImage
# =============================================================================
def set_image(context, icon_key):
    if ws_conn is None or context is None: return
    icon = ICONS.get(icon_key)
    if icon is None: return
    try:
        ws_conn.send(json.dumps({
            "event": "setImage",
            "context": context,
            "payload": {"image": icon, "target": 0}
        }))
    except Exception as e:
        print(f"[ERROR] setImage: {e}", flush=True)

# =============================================================================
# POLLING DE ESTADO (corrige cualquier desincronización cada 1s)
# =============================================================================
def polling_loop():
    prev_state = {}
    while True:
        time.sleep(1)
        try:
            id_rx1   = get_dataref_id("sim/cockpit2/radios/actuators/audio_selection_com1")
            id_rx2   = get_dataref_id("sim/cockpit2/radios/actuators/audio_selection_com2")
            id_tx    = get_dataref_id("sim/cockpit2/radios/actuators/audio_com_selection")
            id_freq1 = get_dataref_id("sim/cockpit2/radios/actuators/com1_frequency_hz_833")
            id_freq2 = get_dataref_id("sim/cockpit2/radios/actuators/com2_frequency_hz_833")
            id_stby1 = get_dataref_id("sim/cockpit2/radios/actuators/com1_standby_frequency_hz_833")
            id_stby2 = get_dataref_id("sim/cockpit2/radios/actuators/com2_standby_frequency_hz_833")

            if not all([id_rx1, id_rx2, id_tx, id_freq1, id_freq2, id_stby1, id_stby2]):
                continue

            rx1   = get_dataref_value(id_rx1)
            rx2   = get_dataref_value(id_rx2)
            tx    = get_dataref_value(id_tx)
            freq1 = get_dataref_value(id_freq1)
            freq2 = get_dataref_value(id_freq2)
            stby1 = get_dataref_value(id_stby1)
            stby2 = get_dataref_value(id_stby2)

            if None in [rx1, rx2, tx, freq1, freq2, stby1, stby2]:
                dataref_ids.clear()
                continue

            # Mantener el caché local sincronizado con la realidad de X-Plane
            with local_stby_lock:
                local_stby["com1"] = stby1
                local_stby["com2"] = stby2

            state = {
                "rx1": rx1 != 0,
                "rx2": rx2 != 0,
                "tx1": tx == 6,
                "tx2": tx == 7,
                "freq1": freq1,
                "freq2": freq2,
                "stby1": stby1,
                "stby2": stby2,
            }

            if state == prev_state:
                continue
            prev_state = state.copy()

            print(f"[STATE] RX1={state['rx1']} RX2={state['rx2']} TX1={state['tx1']} TX2={state['tx2']} F1={fmt_mhz(freq1)} F2={fmt_mhz(freq2)}", flush=True)

            set_image(ACTION_CONTEXTS["dronpablo.xplanecom.rx1"], "com1_on" if state["rx1"] else "com1_off")
            set_image(ACTION_CONTEXTS["dronpablo.xplanecom.rx2"], "com2_on" if state["rx2"] else "com2_off")
            set_image(ACTION_CONTEXTS["dronpablo.xplanecom.tx1"], "mic1_on" if state["tx1"] else "mic1_off")
            set_image(ACTION_CONTEXTS["dronpablo.xplanecom.tx2"], "mic2_on" if state["tx2"] else "mic2_off")

            send_title(ACTION_CONTEXTS["dronpablo.xplanecom.rx1"],   fmt_mhz(freq1))
            send_title(ACTION_CONTEXTS["dronpablo.xplanecom.rx2"],   fmt_mhz(freq2))
            send_title(ACTION_CONTEXTS["dronpablo.xplanecom.swap1"], fmt_mhz(stby1))
            send_title(ACTION_CONTEXTS["dronpablo.xplanecom.swap2"], fmt_mhz(stby2))
            send_title(ACTION_CONTEXTS["dronpablo.xplanecom.freq1"], fmt_mhz(stby1))
            send_title(ACTION_CONTEXTS["dronpablo.xplanecom.freq2"], fmt_mhz(stby2))

        except Exception as e:
            print(f"[ERROR] polling: {e}", flush=True)

# =============================================================================
# WEBSOCKET CALLBACKS
# =============================================================================
def on_open(ws):
    global ws_conn
    ws_conn = ws
    print(f"[WS] Conectado, registrando {PLUGIN_UUID}", flush=True)
    ws.send(json.dumps({"event": REGISTER_EVENT, "uuid": PLUGIN_UUID}))
    threading.Thread(target=polling_loop, daemon=True).start()

def on_message(ws, message):
    try:
        msg     = json.loads(message)
        event   = msg.get("event")
        action  = msg.get("action")
        context = msg.get("context")

        # Registrar contexto cuando el botón aparece en pantalla
        if event == "willAppear" and action in ACTION_CONTEXTS:
            ACTION_CONTEXTS[action] = context
            print(f"[WS] willAppear: {action} → {context}", flush=True)

        # Pulsación de botón
        elif event == "keyDown":
            if action == "dronpablo.xplanecom.rx1":
                threading.Thread(target=action_rx_toggle, args=(1,), daemon=True).start()
            elif action == "dronpablo.xplanecom.rx2":
                threading.Thread(target=action_rx_toggle, args=(2,), daemon=True).start()
            elif action == "dronpablo.xplanecom.tx1":
                threading.Thread(target=action_tx_select, args=(1,), daemon=True).start()
            elif action == "dronpablo.xplanecom.tx2":
                threading.Thread(target=action_tx_select, args=(2,), daemon=True).start()
            elif action == "dronpablo.xplanecom.swap1":
                threading.Thread(target=action_swap, args=(1,), daemon=True).start()
            elif action == "dronpablo.xplanecom.swap2":
                threading.Thread(target=action_swap, args=(2,), daemon=True).start()
            elif action == "dronpablo.xplanecom.freq1":
                threading.Thread(target=action_freq_toggle_mode, args=(1,), daemon=True).start()
            elif action == "dronpablo.xplanecom.freq2":
                threading.Thread(target=action_freq_toggle_mode, args=(2,), daemon=True).start()

        # Pulsación de perilla
        elif event == "dialDown":
            if action == "dronpablo.xplanecom.freq1":
                threading.Thread(target=action_freq_toggle_mode, args=(1,), daemon=True).start()
            elif action == "dronpablo.xplanecom.freq2":
                threading.Thread(target=action_freq_toggle_mode, args=(2,), daemon=True).start()

        # Giro de perilla
        elif event == "dialRotate":
            ticks = msg.get("payload", {}).get("ticks", 0)
            if action == "dronpablo.xplanecom.freq1":
                threading.Thread(target=action_freq, args=(1, ticks), daemon=True).start()
            elif action == "dronpablo.xplanecom.freq2":
                threading.Thread(target=action_freq, args=(2, ticks), daemon=True).start()

    except Exception as e:
        print(f"[ERROR] on_message: {e}", flush=True)

def on_error(ws, error):
    print(f"[WS] Error: {error}", flush=True)

def on_close(ws, code, msg):
    print(f"[WS] Cerrado: {code} {msg}", flush=True)

# =============================================================================
# MAIN
# =============================================================================
if __name__ == "__main__":
    print(f"[INIT] Conectando a ws://localhost:{WS_PORT}", flush=True)
    ws = websocket.WebSocketApp(
        f"ws://localhost:{WS_PORT}",
        on_open=on_open,
        on_message=on_message,
        on_error=on_error,
        on_close=on_close,
    )
    ws.run_forever()
