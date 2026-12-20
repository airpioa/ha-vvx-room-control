from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from logging.handlers import RotatingFileHandler
from urllib.parse import parse_qs, quote, urlparse
import html as html_lib
import http.client
import json
import logging
import os
import time

HA_HOST = os.getenv("HA_HOST", "172.16.1.30")
HA_PORT = int(os.getenv("HA_PORT", "8123"))
HA_TOKEN = os.getenv("HA_TOKEN", "YOUR_LONG_LIVED_ACCESS_TOKEN")

BIND_HOST = os.getenv("VVX_BIND_HOST", "0.0.0.0")
SERVER_PORT = int(os.getenv("VVX_SERVER_PORT", "8099"))
LOG_FILE = os.getenv("VVX_LOG_FILE", "/homeassistant/vvx_server.log")
FILTER_FILE = os.getenv("VVX_FILTER_FILE", "/homeassistant/vvx_filter.json")

DEFAULT_ROOM = "living_room"
CACHE_TTL_SECONDS = 30
AUTO_REFRESH_SECONDS = 10

SUN_ENTITY = "sun.sun"
SUN_DARK_ELEVATION = 0.0

AREA_ORDER = [
    ("living_room", "Living Room"),
    ("loft", "LOFT"),
    ("den", "Den"),
    ("dining_room", "Dining Room"),
    ("downstairs", "Downstairs"),
    ("front_door", "Front Door"),
    ("front_hall", "Front Hall"),
    ("garage", "Garage"),
    ("front_bed", "Front Bed"),
    ("hallway", "HallWay"),
    ("kids", "Kids"),
    ("kitchen", "Kitchen"),
    ("laundry", "Laundry"),
    ("master_bed", "Master Bed"),
    ("outside", "Outside"),
    ("pantry", "Pantry"),
    ("pool", "Pool"),
]

TYPE_LABELS = {
    "alarm_control_panel": "Alarm Panels",
    "media_player": "Media / Music Assistant",
    "climate": "Thermostats",
    "light": "Lights",
    "switch": "Switches",
    "cover": "Covers",
    "valve": "Valves",
    "fan": "Fans",
    "lock": "Locks",
    "vacuum": "Vacuums",
    "lawn_mower": "Lawn Mowers",
    "humidifier": "Humidifiers",
    "water_heater": "Water Heaters",
    "siren": "Sirens",
    "input_boolean": "Toggles / Helpers",
    "select": "Selects",
    "input_select": "Input Selects",
    "number": "Numbers",
    "input_number": "Input Numbers",
    "button": "Buttons",
    "scene": "Scenes",
    "script": "Scripts",
    "timer": "Timers",
    "camera": "Cameras",
    "weather": "Weather",
    "person": "People",
    "device_tracker": "Trackers",
    "calendar": "Calendars",
    "update": "Updates",
    "sensor": "Sensors",
    "binary_sensor": "Binary Sensors",
}

HVAC_MODE_LABELS = {
    "heat": "Heat",
    "cool": "Cool",
    "heat_cool": "Heat / Cool",
    "auto": "Auto",
    "off": "Off",
    "dry": "Dry",
    "fan_only": "Fan Only",
}

DOMAIN_ACTIONS = {
    "alarm_control_panel": [
        ("Arm Home", "alarm_page", "alarm_arm_home"),
        ("Arm Away", "alarm_page", "alarm_arm_away"),
        ("Arm Night", "alarm_page", "alarm_arm_night"),
        ("Arm Vacation", "alarm_page", "alarm_arm_vacation"),
        ("Disarm", "alarm_page", "alarm_disarm"),
    ],
    "media_player": [
        ("Power On", "turn_on"),
        ("Play/Pause", "media_play_pause"),
        ("Prev", "media_previous_track"),
        ("Next", "media_next_track"),
        ("Vol +", "volume_up"),
        ("Vol -", "volume_down"),
        ("MuteToggle", "toggle_mute"),
        ("Source", "page", "/media_source"),
    ],
    "climate": [
        ("On", "turn_on"),
        ("Off", "turn_off"),
        ("Mode", "page", "/climate_mode"),
        ("Temps", "page", "/climate_temps"),
        ("Fan", "page", "/climate_fan"),
        ("Preset", "page", "/climate_preset"),
        ("Temp +", "step_temp", "temp_delta=1"),
        ("Temp -", "step_temp", "temp_delta=-1"),
    ],
    "light": [
        ("On", "turn_on"),
        ("Off", "turn_off"),
        ("Toggle", "toggle"),
        ("Presets", "page", "/light_presets"),
    ],
    "switch": [("On", "turn_on"), ("Off", "turn_off"), ("Toggle", "toggle")],
    "fan": [
        ("On", "turn_on"),
        ("Off", "turn_off"),
        ("Toggle", "toggle"),
        ("25%", "set_percentage", "percentage=25"),
        ("50%", "set_percentage", "percentage=50"),
        ("100%", "set_percentage", "percentage=100"),
    ],
    "humidifier": [("On", "turn_on"), ("Off", "turn_off"), ("Toggle", "toggle")],
    "water_heater": [("On", "turn_on"), ("Off", "turn_off")],
    "siren": [("On", "turn_on"), ("Off", "turn_off"), ("Toggle", "toggle")],
    "valve": [("Open", "open_valve"), ("Close", "close_valve"), ("Stop", "stop_valve")],
    "vacuum": [
        ("Start", "start"),
        ("Pause", "pause"),
        ("Stop", "stop"),
        ("Dock", "return_to_base"),
        ("Locate", "locate"),
    ],
    "lawn_mower": [
        ("Mow", "start_mowing"),
        ("Pause", "pause"),
        ("Dock", "dock"),
    ],
    "input_boolean": [("On", "turn_on"), ("Off", "turn_off"), ("Toggle", "toggle")],
    "select": [("Options", "page", "/select_option")],
    "input_select": [("Options", "page", "/select_option")],
    "number": [("+", "step_number", "dir=1"), ("-", "step_number", "dir=-1")],
    "input_number": [("+", "step_number", "dir=1"), ("-", "step_number", "dir=-1")],
    "cover": [
        ("Open", "open_cover"),
        ("Close", "close_cover"),
        ("Stop", "stop_cover"),
        ("25%", "set_cover_position", "position=25"),
        ("50%", "set_cover_position", "position=50"),
        ("75%", "set_cover_position", "position=75"),
    ],
    "lock": [("Lock", "lock"), ("Unlock", "confirm_unlock")],
    "button": [("Press", "press")],
    "scene": [("Activate", "turn_on")],
    "script": [("Run", "turn_on")],
    "timer": [("Start", "start"), ("Pause", "pause"), ("Cancel", "cancel")],
    "update": [("Install", "install"), ("Skip", "skip")],
}

_CACHE = {
    "ts": 0.0,
    "room_list": list(AREA_ORDER),
    "areas": {},
    "state_map": {},
    "device_map": {},
}


def setup_logger():
    log = logging.getLogger("vvx_server")
    log.setLevel(logging.INFO)
    log.handlers.clear()
    try:
        handler = RotatingFileHandler(
            LOG_FILE,
            maxBytes=262144,
            backupCount=1,
            encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        log.addHandler(handler)
    except OSError:
        log.addHandler(logging.StreamHandler())
    return log


logger = setup_logger()


def slugify_room(area_id, area_name):
    base = (area_id or area_name or "").strip().lower()
    cleaned = "".join(ch if ch.isalnum() else "_" for ch in base).strip("_")
    while "__" in cleaned:
        cleaned = cleaned.replace("__", "_")
    return cleaned or "area"


def order_rooms(discovered):
    preferred_keys = [k for k, _ in AREA_ORDER]
    preferred_names = {name.lower(): key for key, name in AREA_ORDER}
    by_key = {}
    for key, name in discovered:
        mapped_key = preferred_names.get(name.lower(), key)
        if mapped_key not in by_key:
            by_key[mapped_key] = name

    ordered = []
    for k in preferred_keys:
        if k in by_key:
            ordered.append((k, by_key.pop(k)))
    for k in sorted(by_key.keys(), key=lambda x: by_key[x].lower()):
        ordered.append((k, by_key[k]))
    return ordered or list(AREA_ORDER)


def load_filters():
    default = {"hidden_entities": [], "hidden_types": [], "favorite_devices": {}}
    if not os.path.exists(FILTER_FILE):
        return default
    try:
        with open(FILTER_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        raw_favs = data.get("favorite_devices") or {}
        favs = {
            str(k): str(v)
            for k, v in raw_favs.items()
            if isinstance(k, str) and isinstance(v, str) and v.strip()
        }
        return {
            "hidden_entities": list(dict.fromkeys(data.get("hidden_entities") or [])),
            "hidden_types": list(dict.fromkeys(data.get("hidden_types") or [])),
            "favorite_devices": favs,
        }
    except Exception as exc:
        logger.warning("Failed reading %s: %s", FILTER_FILE, exc)
        return default


def save_filters(filters):
    raw_favs = filters.get("favorite_devices") or {}
    clean_favs = {
        str(k): str(v)
        for k, v in sorted(raw_favs.items())
        if isinstance(k, str) and isinstance(v, str) and v.strip()
    }
    clean = {
        "hidden_entities": sorted(set(filters.get("hidden_entities") or [])),
        "hidden_types": sorted(set(filters.get("hidden_types") or [])),
        "favorite_devices": clean_favs,
    }
    try:
        with open(FILTER_FILE, "w", encoding="utf-8") as f:
            json.dump(clean, f, indent=2)
    except Exception as exc:
        logger.warning("Failed saving %s: %s", FILTER_FILE, exc)


def ha_request(method, path, payload=None):
    conn = http.client.HTTPConnection(HA_HOST, HA_PORT, timeout=4)
    try:
        headers = {
            "Authorization": f"Bearer {HA_TOKEN}",
            "Content-Type": "application/json",
        }
        body = json.dumps(payload) if payload is not None else None
        conn.request(method, path, body=body, headers=headers)
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8")
        return resp.status, raw
    except Exception as exc:
        logger.warning("HA request failed (%s %s): %s", method, path, exc)
        return 0, str(exc)
    finally:
        conn.close()


def ha_fetch_bytes(path):
    conn = http.client.HTTPConnection(HA_HOST, HA_PORT, timeout=6)
    try:
        headers = {"Authorization": f"Bearer {HA_TOKEN}"}
        conn.request("GET", path, headers=headers)
        resp = conn.getresponse()
        ctype = resp.getheader("Content-Type", "image/jpeg")
        data = resp.read()
        return resp.status, ctype, data
    except Exception as exc:
        logger.warning("HA binary fetch failed (%s): %s", path, exc)
        return 0, "text/plain", b""
    finally:
        conn.close()


def refresh_ha_data(force=False):
    now = time.monotonic()
    if not force and _CACHE["state_map"] and (now - _CACHE["ts"]) < CACHE_TTL_SECONDS:
        return _CACHE["room_list"], _CACHE["areas"], _CACHE["state_map"], _CACHE["device_map"]

    status, raw = ha_request("GET", "/api/states")
    if status != 200:
        return _CACHE["room_list"], _CACHE["areas"], _CACHE["state_map"], _CACHE["device_map"]

    try:
        states = json.loads(raw)
    except Exception as exc:
        logger.warning("Failed parsing /api/states: %s", exc)
        return _CACHE["room_list"], _CACHE["areas"], _CACHE["state_map"], _CACHE["device_map"]

    state_map = {item.get("entity_id"): item for item in states if item.get("entity_id")}

    jinja_template = (
        "{% set ns = namespace(room_meta=[], area_ents={}, dev_names={}) %}"
        "{% for aid in areas() %}"
        "  {% set aname = area_name(aid) or aid %}"
        "  {% set ns.room_meta = ns.room_meta + [[aid, aname]] %}"
        "  {% set ents = area_entities(aid) %}"
        "  {% set ns.area_ents = dict(ns.area_ents, **{aname: ents}) %}"
        "  {% for e in ents %}"
        "    {% set did = device_id(e) %}"
        "    {% if did %}"
        "      {% set dname = device_attr(did, 'name_by_user') or device_attr(did, 'name') or did %}"
        "      {% set ns.dev_names = dict(ns.dev_names, **{e: dname}) %}"
        "    {% endif %}"
        "  {% endfor %}"
        "{% endfor %}"
        "{{ {'room_meta': ns.room_meta, 'area_ents_by_name': ns.area_ents, 'dev_names': ns.dev_names} | tojson }}"
    )

    t_status, t_raw = ha_request("POST", "/api/template", {"template": jinja_template})
    room_list = _CACHE["room_list"]
    area_ents = _CACHE["areas"]
    dev_names = _CACHE["device_map"]
    if t_status == 200:
        try:
            parsed_tpl = json.loads(t_raw)
            if isinstance(parsed_tpl, str):
                parsed_tpl = json.loads(parsed_tpl)
            raw_meta = parsed_tpl.get("room_meta") or []
            by_name = parsed_tpl.get("area_ents_by_name") or {}
            dev_names = parsed_tpl.get("dev_names") or {}

            discovered = []
            name_to_key = {}
            for aid, aname in raw_meta:
                key = slugify_room(str(aid), str(aname))
                discovered.append((key, str(aname)))
                name_to_key[str(aname)] = key

            room_list = order_rooms(discovered)
            mapped_ents = {}
            for aname, ents in by_name.items():
                key = name_to_key.get(aname) or slugify_room(aname, aname)
                mapped_ents[key] = ents or []
            area_ents = mapped_ents
        except Exception as exc:
            logger.warning("Failed parsing HA template output: %s", exc)

    _CACHE["ts"] = now
    _CACHE["room_list"] = room_list
    _CACHE["areas"] = area_ents
    _CACHE["state_map"] = state_map
    _CACHE["device_map"] = dev_names
    return room_list, area_ents, state_map, dev_names


def is_dark_mode(state_map):
    st_obj = state_map.get(SUN_ENTITY)
    if not st_obj:
        return True
    attrs = st_obj.get("attributes") or {}
    elev = attrs.get("elevation")
    if isinstance(elev, (int, float)):
        return float(elev) < SUN_DARK_ELEVATION
    return str(st_obj.get("state", "")).strip().lower() == "below_horizon"


def short_label(friendly, dev_name):
    if dev_name and dev_name != "Standalone / Other":
        prefix = dev_name + " "
        if friendly.startswith(prefix) and len(friendly) > len(prefix):
            return friendly[len(prefix):]
    return friendly


def format_state_value(state_str, attrs):
    raw = str(state_str)
    if raw in ("unknown", "unavailable", "none", "n/a", ""):
        return raw
    try:
        num = float(raw)
    except ValueError:
        return raw

    prec = attrs.get("display_precision")
    if isinstance(prec, int) and 0 <= prec <= 4:
        return f"{num:.{prec}f}"

    if num.is_integer():
        return str(int(num))

    return f"{num:.1f}"


def get_temp_unit(attrs):
    unit = attrs.get("temperature_unit") or attrs.get("unit_of_measurement") or ""
    if "C" in str(unit).upper():
        return "°C"
    return "°F"


def get_temp_step(attrs):
    if get_temp_unit(attrs) == "°C":
        return 0.5
    return 1.0


def page_style(dark=True):
    if dark:
        return (
            "<style>"
            "body{font-family:sans-serif;font-size:13px;margin:6px;background:#0f172a;color:#e2e8f0;}"
            "h3{margin:2px 0 6px;padding:5px 7px;background:#1e293b;color:#f8fafc;font-size:15px;border:1px solid #334155;border-radius:4px;}"
            "h4{margin:6px 0 4px;color:#93c5fd;font-size:13px;}"
            "p{margin:4px 0;}"
            "table{border-collapse:collapse;background:#0b1220;border:1px solid #334155;margin:3px 0;}"
            "td{padding:4px 6px;border-bottom:1px solid #1e293b;font-size:12px;color:#e2e8f0;}"
            "a{color:#7dd3fc;text-decoration:none;font-weight:bold;}"
            "a:focus{outline:2px solid #38bdf8;}"
            ".card{background:#1e293b;border:1px solid #334155;padding:6px;margin:5px 0;border-radius:4px;}"
            ".alert{background:#450a0a;border:1px solid #991b1b;color:#fecaca;padding:5px 6px;margin:5px 0;border-radius:4px;font-size:11px;}"
            ".devhdr{margin:0 0 4px;padding-bottom:3px;border-bottom:1px solid #334155;color:#f1f5f9;font-weight:bold;}"
            ".ctrl{margin:5px 0 2px;padding-top:4px;border-top:1px dashed #334155;}"
            ".btn{display:inline-block;padding:3px 7px;margin:2px 3px 2px 0;background:#334155;color:#f8fafc;border:1px solid #475569;border-radius:4px;font-size:11px;cursor:pointer;}"
            ".key{display:inline-block;min-width:34px;text-align:center;padding:6px 8px;margin:3px 4px 3px 0;background:#334155;color:#f8fafc;border:1px solid #64748b;border-radius:4px;font-size:14px;}"
            ".pill{display:inline-block;padding:1px 6px;border-radius:3px;font-size:11px;font-weight:bold;background:#334155;color:#e2e8f0;}"
            ".on{background:#14532d;color:#86efac;}"
            ".off{background:#27272a;color:#a1a1aa;}"
            ".warn{background:#7f1d1d;color:#fecaca;}"
            ".notice{background:#172554;border:1px solid #1d4ed8;color:#bfdbfe;padding:4px 6px;border-radius:4px;}"
            ".nav{font-size:11px;padding:4px 2px;color:#94a3b8;}"
            "img.cam{max-width:100%;height:auto;border:1px solid #334155;border-radius:4px;margin-top:4px;}"
            "</style>"
        )

    return (
        "<style>"
        "body{font-family:sans-serif;font-size:13px;margin:6px;background:#f4f6f8;color:#1f2933;}"
        "h3{margin:2px 0 6px;padding:5px 7px;background:#1e3a5f;color:#fff;font-size:15px;border-radius:4px;}"
        "h4{margin:6px 0 4px;color:#1e3a5f;font-size:13px;}"
        "p{margin:4px 0;}"
        "table{border-collapse:collapse;background:#ffffff;border:1px solid #d1d5db;margin:3px 0;}"
        "td{padding:4px 6px;border-bottom:1px solid #e5e7eb;font-size:12px;color:#1f2933;}"
        "a{color:#0b5cad;text-decoration:none;font-weight:bold;}"
        "a:focus{outline:2px solid #0284c7;}"
        ".card{background:#ffffff;border:1px solid #d1d5db;padding:6px;margin:5px 0;border-radius:4px;}"
        ".alert{background:#fef2f2;border:1px solid #fca5a5;color:#991b1b;padding:5px 6px;margin:5px 0;border-radius:4px;font-size:11px;}"
        ".devhdr{margin:0 0 4px;padding-bottom:3px;border-bottom:1px solid #e5e7eb;color:#0f172a;font-weight:bold;}"
        ".ctrl{margin:5px 0 2px;padding-top:4px;border-top:1px dashed #cbd5e1;}"
        ".btn{display:inline-block;padding:3px 7px;margin:2px 3px 2px 0;background:#e2e8f0;color:#0f172a;border:1px solid #94a3b8;border-radius:4px;font-size:11px;cursor:pointer;}"
        ".key{display:inline-block;min-width:34px;text-align:center;padding:6px 8px;margin:3px 4px 3px 0;background:#e2e8f0;color:#0f172a;border:1px solid #94a3b8;border-radius:4px;font-size:14px;}"
        ".pill{display:inline-block;padding:1px 6px;border-radius:3px;font-size:11px;font-weight:bold;background:#e2e8f0;color:#1e293b;}"
        ".on{background:#dcfce7;color:#166534;}"
        ".off{background:#f1f5f9;color:#64748b;}"
        ".warn{background:#fee2e2;color:#991b1b;}"
        ".notice{background:#dbeafe;border:1px solid #93c5fd;color:#1e3a8a;padding:4px 6px;border-radius:4px;}"
        ".nav{font-size:11px;padding:4px 2px;color:#475569;}"
        "img.cam{max-width:100%;height:auto;border:1px solid #d1d5db;border-radius:4px;margin-top:4px;}"
        "</style>"
    )


def refresh_meta(enabled=False):
    if not enabled:
        return ""
    return f"<meta http-equiv=\"refresh\" content=\"{AUTO_REFRESH_SECONDS}\">"


def state_pill_html(val_text, raw_state):
    s = str(raw_state).strip().lower()
    cls = "pill"
    if s in ("triggered", "pending", "arming", "unlocked"):
        cls = "pill warn"
    elif s in ("on", "playing", "open", "locked", "active", "home", "heat", "cool", "heat_cool", "auto", "heating", "cooling", "armed_home", "armed_away", "armed_night", "armed_vacation"):
        cls = "pill on"
    elif s in ("off", "idle", "standby", "paused", "closed", "disarmed", "unavailable", "unknown"):
        cls = "pill off"
    return f"<span class=\"{cls}\">{html_lib.escape(val_text)}</span>"


def build_health_banner(state_map):
    low_batt = []
    offline = 0
    for ent_id, st_obj in state_map.items():
        raw_st = str(st_obj.get("state", "")).strip().lower()
        if raw_st == "unavailable":
            offline += 1
            continue
        attrs = st_obj.get("attributes") or {}
        if attrs.get("device_class") == "battery" and attrs.get("unit_of_measurement") == "%":
            try:
                val = float(raw_st)
                if val < 20.0:
                    name = attrs.get("friendly_name") or ent_id
                    low_batt.append(f"{name} ({int(round(val))}%)")
            except ValueError:
                pass

    parts = []
    if low_batt:
        sample = ", ".join(low_batt[:3])
        if len(low_batt) > 3:
            sample += f" +{len(low_batt) - 3} more"
        parts.append(f"<b>Low Battery:</b> {html_lib.escape(sample)}")
    if offline:
        parts.append(f"<b>Offline:</b> {offline} unavailable")
    if not parts:
        return ""
    return "<div class=\"alert\">" + " | ".join(parts) + "</div>"


def format_media_detail(attrs):
    parts = []
    title = attrs.get("media_title")
    artist = attrs.get("media_artist")
    vol = attrs.get("volume_level")
    source = attrs.get("source")
    if title and artist:
        parts.append(f"{title} - {artist}")
    elif title:
        parts.append(str(title))
    if isinstance(vol, (int, float)):
        parts.append(f"Vol {int(round(vol * 100))}%")
    if attrs.get("is_volume_muted"):
        parts.append("Muted")
    if source:
        parts.append(f"Src: {source}")
    return " | ".join(parts)


def format_light_detail(attrs):
    modes = set(attrs.get("supported_color_modes") or [])
    parts = []
    bri = attrs.get("brightness")
    if isinstance(bri, (int, float)) and (modes & {"brightness", "color_temp", "hs", "xy", "rgb", "rgbw", "rgbww"}):
        pct = max(1, min(100, int(round((float(bri) / 255.0) * 100))))
        parts.append(f"{pct}%")
    kelvin = attrs.get("color_temp_kelvin")
    if isinstance(kelvin, (int, float)) and "color_temp" in modes:
        parts.append(f"{int(round(kelvin))}K")
    rgb = attrs.get("rgb_color")
    if isinstance(rgb, (list, tuple)) and len(rgb) == 3 and (modes & {"hs", "xy", "rgb", "rgbw", "rgbww"}):
        parts.append(f"RGB {int(rgb[0])},{int(rgb[1])},{int(rgb[2])}")
    return " | ".join(parts)


def format_climate_detail(attrs):
    unit = get_temp_unit(attrs)
    parts = []
    cur = attrs.get("current_temperature")
    if isinstance(cur, (int, float)):
        parts.append(f"Now {format_state_value(cur, attrs)}{unit}")
    low = attrs.get("target_temp_low")
    high = attrs.get("target_temp_high")
    target = attrs.get("temperature")
    if isinstance(low, (int, float)) and isinstance(high, (int, float)):
        parts.append(f"Low {format_state_value(low, attrs)}{unit} - High {format_state_value(high, attrs)}{unit}")
    elif isinstance(target, (int, float)):
        parts.append(f"Set {format_state_value(target, attrs)}{unit}")
    action = attrs.get("hvac_action")
    if isinstance(action, str) and action and action != "off":
        parts.append(action.replace("_", " "))
    if attrs.get("fan_mode"):
        parts.append(f"Fan: {attrs['fan_mode']}")
    preset = attrs.get("preset_mode")
    if preset and str(preset).lower() != "none":
        parts.append(f"Preset: {preset}")
    return " | ".join(parts)


def get_entity_info(entity_id, domain, state_map):
    data = state_map.get(entity_id)
    if not data:
        return "n/a", ""
    attrs = data.get("attributes") or {}
    raw_state = data.get("state", "n/a")
    state_str = (
        format_state_value(raw_state, attrs)
        if domain in ("sensor", "number", "input_number")
        else str(raw_state)
    )
    if domain == "media_player":
        detail = format_media_detail(attrs)
    elif domain == "light":
        detail = format_light_detail(attrs)
    elif domain == "climate":
        detail = format_climate_detail(attrs)
    elif domain == "weather":
        temp = attrs.get("temperature")
        unit = attrs.get("temperature_unit") or ""
        detail = f"{temp}{unit}" if isinstance(temp, (int, float)) else ""
    else:
        detail = ""
    return state_str, detail


def _clean_num(val):
    fval = float(val)
    return int(fval) if fval.is_integer() else round(fval, 1)


def resolve_climate_call(service, entity_id, extra, state_map):
    st_obj = state_map.get(entity_id) or {}
    attrs = st_obj.get("attributes") or {}
    ex = extra or {}
    step = get_temp_step(attrs)

    if service == "step_temp":
        delta = float(ex.get("temp_delta", 1)) * step
        base_temp = attrs.get("temperature")
        if not isinstance(base_temp, (int, float)):
            base_temp = attrs.get("target_temp_high")
        if not isinstance(base_temp, (int, float)):
            base_temp = attrs.get("current_temperature")
        if not isinstance(base_temp, (int, float)):
            base_temp = 21.0 if step == 0.5 else 70.0
        return "climate", "set_temperature", {
            "entity_id": entity_id,
            "temperature": _clean_num(float(base_temp) + delta),
        }

    if service == "step_range_temp":
        low_cur = attrs.get("target_temp_low")
        high_cur = attrs.get("target_temp_high")
        fallback_temp = attrs.get("temperature") if isinstance(attrs.get("temperature"), (int, float)) else (21.0 if step == 0.5 else 70.0)
        low_val = float(low_cur) if isinstance(low_cur, (int, float)) else float(fallback_temp) - 2.0
        high_val = float(high_cur) if isinstance(high_cur, (int, float)) else float(fallback_temp) + 2.0

        if "low_delta" in ex:
            low_val += float(ex["low_delta"]) * step
        if "high_delta" in ex:
            high_val += float(ex["high_delta"]) * step

        return "climate", "set_temperature", {
            "entity_id": entity_id,
            "target_temp_low": _clean_num(low_val),
            "target_temp_high": _clean_num(high_val),
        }

    payload = {"entity_id": entity_id}
    if ex:
        payload.update(ex)
    return "climate", service, payload


def call_service(domain, service, entity_id, extra=None, state_map=None):
    states = state_map or {}
    st_obj = states.get(entity_id) or {}
    attrs = st_obj.get("attributes") or {}

    if domain == "climate" and service in ("step_temp", "step_range_temp"):
        resolved_domain, resolved_service, payload = resolve_climate_call(
            service, entity_id, extra, states
        )
    elif domain == "media_player" and service == "toggle_mute":
        resolved_domain, resolved_service = "media_player", "volume_mute"
        cur_muted = bool(attrs.get("is_volume_muted"))
        payload = {"entity_id": entity_id, "is_volume_muted": not cur_muted}
    elif domain in ("number", "input_number") and service == "step_number":
        resolved_domain, resolved_service = domain, "set_value"
        direction = float((extra or {}).get("dir", 1))
        step = float(attrs.get("step") or 1)
        try:
            cur_val = float(st_obj.get("state", 0))
        except ValueError:
            cur_val = 0.0
        new_val = cur_val + (direction * step)
        if isinstance(attrs.get("min"), (int, float)):
            new_val = max(float(attrs["min"]), new_val)
        if isinstance(attrs.get("max"), (int, float)):
            new_val = min(float(attrs["max"]), new_val)
        payload = {"entity_id": entity_id, "value": _clean_num(new_val)}
    else:
        resolved_domain, resolved_service = domain, service
        payload = {"entity_id": entity_id}
        if extra:
            payload.update(extra)

    status, _ = ha_request(
        "POST",
        f"/api/services/{resolved_domain}/{resolved_service}",
        payload,
    )
    ok = status in (200, 201)
    if not ok:
        logger.warning(
            "Service %s.%s on %s returned status %s",
            resolved_domain,
            resolved_service,
            entity_id,
            status,
        )
    return ok


def get_room_grouped_entities(room_key, area_ents, state_map, dev_names):
    filters = load_filters()
    hidden_ents = set(filters["hidden_entities"])
    hidden_types = set(filters["hidden_types"])

    grouped = {}
    for ent_id in area_ents.get(room_key) or []:
        if ent_id in hidden_ents:
            continue
        domain = ent_id.split(".", 1)[0]
        if domain not in TYPE_LABELS or domain in hidden_types:
            continue
        st_obj = state_map.get(ent_id)
        if not st_obj:
            continue
        attrs = st_obj.get("attributes") or {}
        friendly = attrs.get("friendly_name") or ent_id
        unit = attrs.get("unit_of_measurement") or ""
        device_label = dev_names.get(ent_id) or "Standalone / Other"
        label = short_label(friendly, device_label)

        grouped.setdefault(domain, {}).setdefault(device_label, []).append(
            (label, ent_id, str(unit))
        )

    return grouped


def _safe_return_path(room_key, return_to):
    if return_to.startswith("/room/"):
        return return_to
    return "/" if room_key == DEFAULT_ROOM else f"/room/{quote(room_key)}"


def render_alarm_pin(room_key, entity_id, action, code="", return_to=""):
    room_list, _, state_map, _ = refresh_ha_data()
    dark = is_dark_mode(state_map)
    area_map = dict(room_list)
    room_title = area_map.get(room_key) or "Room"

    st_obj = state_map.get(entity_id) or {}
    dev_name = (st_obj.get("attributes") or {}).get("friendly_name") or entity_id
    safe_return = _safe_return_path(room_key, return_to)
    action_label = action.replace("alarm_", "").replace("_", " ").title()
    masked = "*" * len(code) if code else "(none)"

    def key_btn(lbl, new_code):
        return (
            f"<form style=\"display:inline;\" method=\"post\" action=\"/alarm_pin\">"
            f"<input type=\"hidden\" name=\"room\" value=\"{html_lib.escape(room_key)}\">"
            f"<input type=\"hidden\" name=\"entity_id\" value=\"{html_lib.escape(entity_id)}\">"
            f"<input type=\"hidden\" name=\"action\" value=\"{html_lib.escape(action)}\">"
            f"<input type=\"hidden\" name=\"return_to\" value=\"{html_lib.escape(safe_return)}\">"
            f"<input type=\"hidden\" name=\"code\" value=\"{html_lib.escape(new_code)}\">"
            f"<button class=\"key\" type=\"submit\">{html_lib.escape(lbl)}</button></form>"
        )

    rows = [
        "".join(key_btn(d, code + d) for d in ("1", "2", "3")),
        "".join(key_btn(d, code + d) for d in ("4", "5", "6")),
        "".join(key_btn(d, code + d) for d in ("7", "8", "9")),
        key_btn("Clr", "") + key_btn("0", code + "0") + key_btn("Del", code[:-1]),
    ]
    keypad_html = "".join(f"<p>{r}</p>" for r in rows)

    submit_form = (
        f"<form style=\"display:inline;\" method=\"post\" action=\"/do\">"
        f"<input type=\"hidden\" name=\"room\" value=\"{html_lib.escape(room_key)}\">"
        f"<input type=\"hidden\" name=\"domain\" value=\"alarm_control_panel\">"
        f"<input type=\"hidden\" name=\"service\" value=\"{html_lib.escape(action)}\">"
        f"<input type=\"hidden\" name=\"entity_id\" value=\"{html_lib.escape(entity_id)}\">"
        f"<input type=\"hidden\" name=\"return_to\" value=\"{html_lib.escape(safe_return)}\">"
        f"<input type=\"hidden\" name=\"code\" value=\"{html_lib.escape(code)}\">"
        f"<button class=\"btn\" type=\"submit\">Submit {html_lib.escape(action_label)}</button></form>"
    )

    return (
        f"<html><head><title>{html_lib.escape(dev_name)} - PIN</title>{page_style(dark)}</head><body>"
        f"<h3>{html_lib.escape(room_title)}: Enter PIN</h3>"
        f"<div class=\"card\"><p class=\"devhdr\">{html_lib.escape(dev_name)} - {html_lib.escape(action_label)}</p>"
        f"<p><b>PIN:</b> {html_lib.escape(masked)}</p>"
        f"{keypad_html}"
        f"<p>{submit_form} <a class=\"btn\" href=\"{html_lib.escape(safe_return)}\">Cancel</a></p></div>"
        f"<p class=\"nav\"><a href=\"{html_lib.escape(safe_return)}\">Back</a> | <a href=\"/\">Living Room</a></p>"
        "</body></html>"
    )


def render_confirm_unlock(room_key, entity_id, return_to=""):
    room_list, _, state_map, _ = refresh_ha_data()
    dark = is_dark_mode(state_map)
    area_map = dict(room_list)
    room_title = area_map.get(room_key) or "Room"

    st_obj = state_map.get(entity_id) or {}
    dev_name = (st_obj.get("attributes") or {}).get("friendly_name") or entity_id
    safe_return = _safe_return_path(room_key, return_to)
    unlock_qs = (
        f"room={quote(room_key)}"
        f"&amp;domain=lock"
        f"&amp;service=unlock"
        f"&amp;entity_id={quote(entity_id)}"
        f"&amp;return_to={quote(safe_return)}"
    )

    return (
        f"<html><head><title>Confirm Unlock</title>{page_style(dark)}</head><body>"
        f"<h3>{html_lib.escape(room_title)}: Confirm Unlock</h3>"
        f"<div class=\"card\"><p class=\"devhdr\">{html_lib.escape(dev_name)}</p>"
        "<p>Unlock this door?</p>"
        f"<p><a class=\"btn\" href=\"/do?{unlock_qs}\">Confirm Unlock</a> "
        f"<a class=\"btn\" href=\"{html_lib.escape(safe_return)}\">Cancel</a></p></div>"
        "</body></html>"
    )


def render_light_presets(room_key, entity_id, return_to=""):
    room_list, _, state_map, _ = refresh_ha_data()
    dark = is_dark_mode(state_map)
    area_map = dict(room_list)
    room_title = area_map.get(room_key) or "Room"

    st_obj = state_map.get(entity_id) or {}
    attrs = st_obj.get("attributes") or {}
    dev_name = attrs.get("friendly_name") or entity_id
    safe_return = _safe_return_path(room_key, return_to)

    modes = set(attrs.get("supported_color_modes") or [])
    presets = []
    if modes & {"brightness", "color_temp", "hs", "xy", "rgb", "rgbw", "rgbww"}:
        presets.extend([
            ("25%", "brightness_pct=25"),
            ("50%", "brightness_pct=50"),
            ("75%", "brightness_pct=75"),
            ("100%", "brightness_pct=100"),
        ])
    if "color_temp" in modes:
        presets.extend([
            ("Warm", "kelvin=2700"),
            ("Neutral", "kelvin=4000"),
            ("Cool", "kelvin=5500"),
        ])
    if modes & {"hs", "xy", "rgb", "rgbw", "rgbww"}:
        presets.extend([
            ("Red", "rgb=255,0,0"),
            ("Green", "rgb=0,255,0"),
            ("Blue", "rgb=0,120,255"),
        ])

    base_qs = (
        f"room={quote(room_key)}"
        f"&amp;domain=light"
        f"&amp;service=turn_on"
        f"&amp;entity_id={quote(entity_id)}"
        f"&amp;return_to={quote(safe_return)}"
    )
    links = "".join(
        f"<p><a class=\"btn\" href=\"/do?{base_qs}&amp;{qs}\">{html_lib.escape(lbl)}</a></p>"
        for lbl, qs in presets
    ) or "<p>No presets supported for this light.</p>"

    return (
        f"<html><head><title>{html_lib.escape(dev_name)} - Presets</title>{page_style(dark)}</head><body>"
        f"<h3>{html_lib.escape(room_title)}: Light Presets</h3>"
        f"<div class=\"card\"><p class=\"devhdr\">{html_lib.escape(dev_name)}</p>{links}</div>"
        f"<p class=\"nav\"><a href=\"{html_lib.escape(safe_return)}\">Back</a> | <a href=\"/\">Living Room</a></p>"
        "</body></html>"
    )


def render_rooms_list(force_refresh=False):
    room_list, _, state_map, _ = refresh_ha_data(force=force_refresh)
    dark = is_dark_mode(state_map)
    items = "".join(
        f"<p><a href=\"/room/{html_lib.escape(key)}\">{html_lib.escape(name)}</a></p>"
        for key, name in room_list
    )
    return (
        f"<html><head><title>All Rooms</title>{page_style(dark)}</head><body>"
        "<h3>All Rooms</h3>"
        f"<div class=\"card\">{items}</div>"
        "<p class=\"nav\"><a href=\"/\">Living Room</a> | <a href=\"/rooms?refresh=1\">Refresh</a> | <a href=\"/admin\">Admin</a></p>"
        "</body></html>"
    )


def render_climate_option_page(room_key, entity_id, title_suffix, list_attr, current_attr, service_name, param_name, return_to=""):
    room_list, _, state_map, _ = refresh_ha_data()
    dark = is_dark_mode(state_map)
    area_map = dict(room_list)
    room_title = area_map.get(room_key) or "Room"

    st_obj = state_map.get(entity_id) or {}
    attrs = st_obj.get("attributes") or {}
    dev_name = attrs.get("friendly_name") or entity_id
    cur_val = str(st_obj.get("state", "") if current_attr == "state" else attrs.get(current_attr, "")).strip().lower()
    options = list(attrs.get(list_attr) or [])
    safe_return = _safe_return_path(room_key, return_to)

    opt_links = []
    for opt in options:
        o_str = str(opt).strip()
        if not o_str:
            continue
        lbl = HVAC_MODE_LABELS.get(o_str.lower(), o_str.replace("_", " ").title())
        active_tag = " [Active]" if o_str.lower() == cur_val else ""
        qs = (
            f"room={quote(room_key)}"
            f"&amp;domain=climate"
            f"&amp;service={quote(service_name)}"
            f"&amp;entity_id={quote(entity_id)}"
            f"&amp;{quote(param_name)}={quote(o_str)}"
            f"&amp;return_to={quote(safe_return)}"
        )
        opt_links.append(
            f"<p><a class=\"btn\" href=\"/do?{qs}\">{html_lib.escape(lbl)}</a>{active_tag}</p>"
        )

    return (
        f"<html><head><title>{html_lib.escape(dev_name)} - {html_lib.escape(title_suffix)}</title>{page_style(dark)}</head><body>"
        f"<h3>{html_lib.escape(room_title)}: {html_lib.escape(title_suffix)}</h3>"
        f"<div class=\"card\"><p class=\"devhdr\">{html_lib.escape(dev_name)}</p>"
        f"{''.join(opt_links) if opt_links else '<p>No options reported.</p>'}</div>"
        f"<p class=\"nav\"><a href=\"{html_lib.escape(safe_return)}\">Back</a> | "
        "<a href=\"/\">Living Room</a> | <a href=\"/rooms\">All Rooms</a></p>"
        "</body></html>"
    )


def render_select_option(room_key, domain, entity_id, return_to=""):
    room_list, _, state_map, _ = refresh_ha_data()
    dark = is_dark_mode(state_map)
    area_map = dict(room_list)
    room_title = area_map.get(room_key) or "Room"

    st_obj = state_map.get(entity_id) or {}
    attrs = st_obj.get("attributes") or {}
    dev_name = attrs.get("friendly_name") or entity_id
    cur_val = str(st_obj.get("state", "")).strip().lower()
    options = list(attrs.get("options") or [])
    safe_return = _safe_return_path(room_key, return_to)

    links = []
    for opt in options:
        o_str = str(opt).strip()
        if not o_str:
            continue
        active_tag = " [Active]" if o_str.lower() == cur_val else ""
        qs = (
            f"room={quote(room_key)}"
            f"&amp;domain={quote(domain)}"
            f"&amp;service=select_option"
            f"&amp;entity_id={quote(entity_id)}"
            f"&amp;option={quote(o_str)}"
            f"&amp;return_to={quote(safe_return)}"
        )
        links.append(f"<p><a class=\"btn\" href=\"/do?{qs}\">{html_lib.escape(o_str)}</a>{active_tag}</p>")

    return (
        f"<html><head><title>{html_lib.escape(dev_name)} - Options</title>{page_style(dark)}</head><body>"
        f"<h3>{html_lib.escape(room_title)}: Options</h3>"
        f"<div class=\"card\"><p class=\"devhdr\">{html_lib.escape(dev_name)}</p>"
        f"{''.join(links) if links else '<p>No options reported.</p>'}</div>"
        f"<p class=\"nav\"><a href=\"{html_lib.escape(safe_return)}\">Back</a> | <a href=\"/\">Living Room</a></p>"
        "</body></html>"
    )


def render_media_source(room_key, entity_id, return_to=""):
    room_list, _, state_map, _ = refresh_ha_data()
    dark = is_dark_mode(state_map)
    area_map = dict(room_list)
    room_title = area_map.get(room_key) or "Room"

    st_obj = state_map.get(entity_id) or {}
    attrs = st_obj.get("attributes") or {}
    dev_name = attrs.get("friendly_name") or entity_id
    cur_src = str(attrs.get("source") or "").strip().lower()
    sources = list(attrs.get("source_list") or [])
    safe_return = _safe_return_path(room_key, return_to)

    src_links = []
    for s in sources:
        s_str = str(s).strip()
        if not s_str:
            continue
        active_tag = " [Active]" if s_str.lower() == cur_src else ""
        qs = (
            f"room={quote(room_key)}"
            f"&amp;domain=media_player"
            f"&amp;service=select_source"
            f"&amp;entity_id={quote(entity_id)}"
            f"&amp;source={quote(s_str)}"
            f"&amp;return_to={quote(safe_return)}"
        )
        src_links.append(
            f"<p><a class=\"btn\" href=\"/do?{qs}\">{html_lib.escape(s_str)}</a>{active_tag}</p>"
        )

    return (
        f"<html><head><title>{html_lib.escape(dev_name)} - Source</title>{page_style(dark)}</head><body>"
        f"<h3>{html_lib.escape(room_title)}: Source</h3>"
        f"<div class=\"card\"><p class=\"devhdr\">{html_lib.escape(dev_name)}</p>"
        f"{''.join(src_links) if src_links else '<p>No sources reported.</p>'}</div>"
        f"<p class=\"nav\"><a href=\"{html_lib.escape(safe_return)}\">Back</a> | <a href=\"/\">Living Room</a></p>"
        "</body></html>"
    )


def render_climate_temps(room_key, entity_id, return_to=""):
    room_list, _, state_map, _ = refresh_ha_data()
    dark = is_dark_mode(state_map)
    area_map = dict(room_list)
    room_title = area_map.get(room_key) or "Room"

    st_obj = state_map.get(entity_id) or {}
    attrs = st_obj.get("attributes") or {}
    dev_name = attrs.get("friendly_name") or entity_id
    unit = get_temp_unit(attrs)
    safe_return = _safe_return_path(room_key, return_to)

    low_raw = attrs.get("target_temp_low")
    high_raw = attrs.get("target_temp_high")
    single_raw = attrs.get("temperature")

    low_str = f"{format_state_value(low_raw, attrs)}{unit}" if isinstance(low_raw, (int, float)) else "n/a"
    high_str = f"{format_state_value(high_raw, attrs)}{unit}" if isinstance(high_raw, (int, float)) else "n/a"
    single_str = f"{format_state_value(single_raw, attrs)}{unit}" if isinstance(single_raw, (int, float)) else "n/a"

    base_qs = (
        f"room={quote(room_key)}"
        f"&amp;domain=climate"
        f"&amp;service=step_range_temp"
        f"&amp;entity_id={quote(entity_id)}"
        f"&amp;return_to={quote(safe_return)}"
    )

    rows = (
        f"<tr><td>Low Target</td><td align=\"right\">{html_lib.escape(low_str)}</td></tr>"
        f"<tr><td>High Target</td><td align=\"right\">{html_lib.escape(high_str)}</td></tr>"
        f"<tr><td>Single Target</td><td align=\"right\">{html_lib.escape(single_str)}</td></tr>"
    )

    buttons = (
        f"<a class=\"btn\" href=\"/do?{base_qs}&amp;low_delta=1\">Low +</a>"
        f"<a class=\"btn\" href=\"/do?{base_qs}&amp;low_delta=-1\">Low -</a>"
        f"<a class=\"btn\" href=\"/do?{base_qs}&amp;high_delta=1\">High +</a>"
        f"<a class=\"btn\" href=\"/do?{base_qs}&amp;high_delta=-1\">High -</a>"
    )

    return (
        f"<html><head><title>{html_lib.escape(dev_name)} - Temps</title>{page_style(dark)}</head><body>"
        f"<h3>{html_lib.escape(room_title)}: Multi-Temp</h3>"
        f"<div class=\"card\"><p class=\"devhdr\">{html_lib.escape(dev_name)}</p>"
        f"<table width=\"100%\">{rows}</table>"
        f"<div class=\"ctrl\">{buttons}</div></div>"
        f"<p class=\"nav\"><a href=\"{html_lib.escape(safe_return)}\">Back</a> | <a href=\"/\">Living Room</a></p>"
        "</body></html>"
    )


def render_room_main(room_key, is_default=False, notice="", force_refresh=False):
    room_list, area_ents, state_map, dev_names = refresh_ha_data(force=force_refresh)
    dark = is_dark_mode(state_map)
    area_map = dict(room_list)
    title = area_map.get(room_key)
    if not title:
        return (
            f"<html><head><title>Not Found</title>{page_style(dark)}</head><body>"
            "<p>Room not found.</p>"
            "<p class=\"nav\"><a href=\"/\">Living Room</a> | <a href=\"/rooms\">All Rooms</a> | <a href=\"/admin\">Admin</a></p>"
            "</body></html>"
        )

    grouped = get_room_grouped_entities(room_key, area_ents, state_map, dev_names)
    filters = load_filters()
    fav_map = filters.get("favorite_devices") or {}
    fav_dev = fav_map.get(room_key, "")

    banner_html = build_health_banner(state_map) if is_default else ""

    global_fav_html = ""
    if is_default and fav_map:
        links = []
        for r_key, d_name in sorted(fav_map.items()):
            r_name = area_map.get(r_key, r_key.replace("_", " ").title())
            links.append(
                f"<a class=\"btn\" href=\"/room/{quote(r_key)}\">{html_lib.escape(r_name)}: {html_lib.escape(d_name)}</a>"
            )
        global_fav_html = (
            "<div class=\"card\"><p class=\"devhdr\">Quick Favorites</p>"
            + " ".join(links)
            + "</div>"
        )

    fav_html = ""
    if fav_dev:
        fav_rows = []
        for s_domain in ("sensor", "binary_sensor"):
            devs = grouped.get(s_domain) or {}
            for label, ent_id, unit in devs.get(fav_dev) or []:
                st_obj = state_map.get(ent_id) or {}
                raw_st = st_obj.get("state", "n/a")
                val, _ = get_entity_info(ent_id, s_domain, state_map)
                suffix = f" {html_lib.escape(unit)}" if unit else ""
                pill = f"{state_pill_html(val, raw_st)}{suffix}"
                fav_rows.append(
                    f"<tr><td>{html_lib.escape(label)}</td>"
                    f"<td align=\"right\">{pill}</td></tr>"
                )
        fav_table = (
            f"<table width=\"100%\">{''.join(fav_rows)}</table>"
            if fav_rows
            else "<p><small>No visible sensors for this favorite device.</small></p>"
        )
        fav_html = (
            f"<div class=\"card\"><p class=\"devhdr\">Favorite Device: {html_lib.escape(fav_dev)}</p>"
            f"{fav_table}</div>"
        )

    playing_rows = []
    media_devs = grouped.get("media_player") or {}
    for dev_name in sorted(media_devs.keys()):
        for label, ent_id, _ in media_devs[dev_name]:
            st_obj = state_map.get(ent_id) or {}
            raw_st = str(st_obj.get("state", "")).strip().lower()
            val, detail = get_entity_info(ent_id, "media_player", state_map)
            if raw_st == "playing" or detail:
                pill = state_pill_html(val, raw_st)
                detail_html = f"<br/><small>{html_lib.escape(detail)}</small>" if detail else ""
                playing_rows.append(
                    f"<tr><td>{html_lib.escape(label)}</td>"
                    f"<td align=\"right\">{pill}{detail_html}</td></tr>"
                )

    playing_html = ""
    if playing_rows:
        playing_html = (
            "<div class=\"card\"><p class=\"devhdr\">Now Playing</p>"
            f"<table width=\"100%\">{''.join(playing_rows)}</table></div>"
        )

    type_links = []
    for domain, label in TYPE_LABELS.items():
        devs = grouped.get(domain)
        if not devs:
            continue
        count = sum(len(v) for v in devs.values())
        type_links.append(
            f"<p><a href=\"/room/{quote(room_key)}/{quote(domain)}\">"
            f"{html_lib.escape(label)} ({count})</a></p>"
        )

    body_content = (
        "".join(type_links)
        if type_links
        else "<p>No visible device types in this room (check Admin filters).</p>"
    )
    notice_html = f"<p class=\"notice\">{html_lib.escape(notice)}</p>" if notice else ""
    admin_link = f"/admin?room={quote(room_key)}"
    refresh_link = "/?refresh=1" if is_default else f"/room/{quote(room_key)}?refresh=1"
    nav_html = (
        f"<a href=\"/rooms\">All Rooms</a> | <a href=\"{refresh_link}\">Refresh</a> | <a href=\"{admin_link}\">Admin</a>"
        if is_default
        else f"<a href=\"/\">Living Room</a> | <a href=\"/rooms\">All Rooms</a> | <a href=\"{refresh_link}\">Refresh</a> | <a href=\"{admin_link}\">Admin</a>"
    )

    return (
        f"<html><head><title>{html_lib.escape(title)}</title>{refresh_meta(True)}{page_style(dark)}</head><body>"
        f"<h3>{html_lib.escape(title)}</h3>"
        f"{banner_html}"
        f"{notice_html}"
        f"{global_fav_html}"
        f"{fav_html}"
        f"{playing_html}"
        f"<div class=\"card\">{body_content}</div>"
        f"<p class=\"nav\">{nav_html}</p>"
        "</body></html>"
    )


def render_room_type(room_key, domain, notice="", target_entity="", force_refresh=False):
    room_list, area_ents, state_map, dev_names = refresh_ha_data(force=force_refresh)
    dark = is_dark_mode(state_map)
    area_map = dict(room_list)
    room_title = area_map.get(room_key)
    type_title = TYPE_LABELS.get(domain)
    if not room_title or not type_title:
        return (
            f"<html><head><title>Not Found</title>{page_style(dark)}</head><body>"
            "<p>Page not found.</p>"
            "<p class=\"nav\"><a href=\"/\">Living Room</a> | <a href=\"/rooms\">All Rooms</a> | <a href=\"/admin\">Admin</a></p>"
            "</body></html>"
        )

    grouped = get_room_grouped_entities(room_key, area_ents, state_map, dev_names)
    devs = grouped.get(domain) or {}
    filters = load_filters()
    current_fav = (filters.get("favorite_devices") or {}).get(room_key, "")
    return_to = f"/room/{quote(room_key)}/{quote(domain)}"
    use_auto_refresh = domain in ("alarm_control_panel", "media_player", "camera")

    dev_blocks = []
    for dev_name in sorted(devs.keys()):
        rows = ""
        controls = []
        for label, ent_id, unit in devs[dev_name]:
            st_obj = state_map.get(ent_id) or {}
            attrs = st_obj.get("attributes") or {}
            raw_st = st_obj.get("state", "n/a")
            val, detail = get_entity_info(ent_id, domain, state_map)
            suffix = f" {html_lib.escape(unit)}" if unit else ""
            pill = f"{state_pill_html(val, raw_st)}{suffix}"
            detail_html = f"<br/><small>{html_lib.escape(detail)}</small>" if detail else ""
            rows += (
                f"<tr><td>{html_lib.escape(label)}</td>"
                f"<td align=\"right\">{pill}{detail_html}</td></tr>"
            )

            if domain == "camera":
                ts = int(time.time())
                rows += (
                    f"<tr><td colspan=\"2\"><img class=\"cam\" "
                    f"src=\"/camera_img?entity_id={quote(ent_id)}&amp;t={ts}\" "
                    f"alt=\"{html_lib.escape(label)}\"/></td></tr>"
                )

            actions = DOMAIN_ACTIONS.get(domain)
            if actions:
                base_qs = (
                    f"room={quote(room_key)}"
                    f"&amp;domain={quote(domain)}"
                    f"&amp;entity_id={quote(ent_id)}"
                    f"&amp;return_to={quote(return_to)}"
                )
                action_parts = []
                for act in actions:
                    lbl, svc = act[0], act[1]
                    if svc == "alarm_page" and len(act) > 2:
                        alarm_qs = (
                            f"room={quote(room_key)}"
                            f"&amp;entity_id={quote(ent_id)}"
                            f"&amp;action={quote(act[2])}"
                            f"&amp;return_to={quote(return_to)}"
                        )
                        action_parts.append(
                            f"<a class=\"btn\" href=\"/alarm_pin?{alarm_qs}\">{html_lib.escape(lbl)}</a>"
                        )
                    elif svc == "confirm_unlock":
                        lock_qs = (
                            f"room={quote(room_key)}"
                            f"&amp;entity_id={quote(ent_id)}"
                            f"&amp;return_to={quote(return_to)}"
                        )
                        action_parts.append(
                            f"<a class=\"btn\" href=\"/confirm_unlock?{lock_qs}\">{html_lib.escape(lbl)}</a>"
                        )
                    elif svc == "toggle_mute":
                        m_lbl = "Unmute" if attrs.get("is_volume_muted") else "Mute"
                        action_parts.append(
                            f"<a class=\"btn\" href=\"/do?{base_qs}&amp;service=toggle_mute\">{m_lbl}</a>"
                        )
                    elif svc == "page" and len(act) > 2:
                        target_page = act[2]
                        if target_page == "/climate_temps" and attrs.get("target_temp_low") is None and attrs.get("target_temp_high") is None:
                            continue
                        if target_page == "/climate_fan" and not attrs.get("fan_modes"):
                            continue
                        if target_page == "/climate_preset" and not attrs.get("preset_modes"):
                            continue
                        if target_page == "/media_source" and not attrs.get("source_list"):
                            continue
                        page_qs = (
                            f"room={quote(room_key)}"
                            f"&amp;domain={quote(domain)}"
                            f"&amp;entity_id={quote(ent_id)}"
                            f"&amp;return_to={quote(return_to)}"
                        )
                        action_parts.append(
                            f"<a class=\"btn\" href=\"{target_page}?{page_qs}\">{html_lib.escape(lbl)}</a>"
                        )
                    else:
                        extra_qs = f"&amp;{act[2]}" if len(act) > 2 and act[2] else ""
                        action_parts.append(
                            f"<a class=\"btn\" href=\"/do?{base_qs}&amp;service={quote(svc)}{extra_qs}\">{html_lib.escape(lbl)}</a>"
                        )
                joined_links = " ".join(action_parts)
                status_tag = (
                    f" <b>[{html_lib.escape(notice)}]</b>"
                    if notice and ent_id == target_entity
                    else ""
                )
                controls.append(
                    f"<div class=\"ctrl\"><b>{html_lib.escape(label)}</b>{status_tag}<br/>{joined_links}</div>"
                )

        if current_fav == dev_name:
            fav_btn = f"<a class=\"btn\" href=\"/toggle_fav?room={quote(room_key)}&amp;device={quote(dev_name)}&amp;return_to={quote(return_to)}\">★ Fav</a>"
        else:
            fav_btn = f"<a class=\"btn\" href=\"/toggle_fav?room={quote(room_key)}&amp;device={quote(dev_name)}&amp;return_to={quote(return_to)}\">☆ Fav</a>"

        dev_blocks.append(
            f"<div class=\"card\"><p class=\"devhdr\">{html_lib.escape(dev_name)} {fav_btn}</p>"
            f"<table width=\"100%\">{rows}</table>"
            + "".join(controls)
            + "</div>"
        )

    body_content = (
        "".join(dev_blocks)
        if dev_blocks
        else "<p>No visible items for this device type.</p>"
    )
    notice_html = f"<p class=\"notice\">{html_lib.escape(notice)}</p>" if notice else ""
    room_main_link = "/" if room_key == DEFAULT_ROOM else f"/room/{quote(room_key)}"
    refresh_link = f"/room/{quote(room_key)}/{quote(domain)}?refresh=1"

    return (
        f"<html><head><title>{html_lib.escape(room_title)} - {html_lib.escape(type_title)}</title>{refresh_meta(use_auto_refresh)}{page_style(dark)}</head><body>"
        f"<h3>{html_lib.escape(room_title)}: {html_lib.escape(type_title)}</h3>"
        f"{notice_html}"
        f"{body_content}"
        f"<p class=\"nav\"><a href=\"{room_main_link}\">Back to {html_lib.escape(room_title)}</a> | "
        "<a href=\"/rooms\">All Rooms</a> | "
        f"<a href=\"{refresh_link}\">Refresh</a> | "
        f"<a href=\"/admin?room={quote(room_key)}\">Admin</a></p>"
        "</body></html>"
    )


def render_admin(selected_room="", notice=""):
    room_list, area_ents, state_map, dev_names = refresh_ha_data()
    dark = is_dark_mode(state_map)
    filters = load_filters()
    hidden_ents = set(filters["hidden_entities"])
    hidden_types = set(filters["hidden_types"])
    fav_devices = filters.get("favorite_devices") or {}

    valid_rooms = dict(room_list)
    room_filter = selected_room if selected_room in valid_rooms else ""
    room_q = f"&amp;room={quote(room_filter)}" if room_filter else ""
    target_fav_room = room_filter or DEFAULT_ROOM
    current_fav = fav_devices.get(target_fav_room, "")

    room_links = ["<a href=\"/admin\">All</a>"]
    for r_key, r_name in room_list:
        if r_key == room_filter:
            room_links.append(f"<b>{html_lib.escape(r_name)}</b>")
        else:
            room_links.append(f"<a href=\"/admin?room={quote(r_key)}\">{html_lib.escape(r_name)}</a>")
    room_bar = "<p><b>Room:</b> " + " | ".join(room_links) + "</p>"

    type_links = []
    for domain, label in TYPE_LABELS.items():
        if domain in hidden_types:
            type_links.append(
                f"<p>{html_lib.escape(label)} [HIDDEN] - "
                f"<a href=\"/admin/unhide_type?type={quote(domain)}{room_q}\">Show Type</a></p>"
            )
        else:
            type_links.append(
                f"<p>{html_lib.escape(label)} [shown] - "
                f"<a href=\"/admin/hide_type?type={quote(domain)}{room_q}\">Hide Type</a></p>"
            )

    target_areas = [room_filter] if room_filter else [k for k, _ in room_list]
    by_device = {}
    for r_key in target_areas:
        for ent_id in area_ents.get(r_key) or []:
            domain = ent_id.split(".", 1)[0]
            if domain not in TYPE_LABELS:
                continue
            st_obj = state_map.get(ent_id) or {}
            friendly = (st_obj.get("attributes") or {}).get("friendly_name") or ent_id
            dname = dev_names.get(ent_id) or "Standalone / Other"
            by_device.setdefault(dname, {}).setdefault(domain, {})
            by_device[dname][domain][ent_id] = friendly

    for ent_id in sorted(hidden_ents):
        domain = ent_id.split(".", 1)[0]
        if domain not in TYPE_LABELS:
            continue
        dname = dev_names.get(ent_id) or "Standalone / Other"
        if room_filter and dname not in by_device:
            continue
        st_obj = state_map.get(ent_id) or {}
        friendly = (st_obj.get("attributes") or {}).get("friendly_name") or ent_id
        by_device.setdefault(dname, {}).setdefault(domain, {})
        by_device[dname][domain].setdefault(ent_id, friendly)

    device_blocks = []
    for dname in sorted(by_device.keys()):
        all_dev_ents = []
        type_sections = []
        for domain in TYPE_LABELS:
            ent_dict = by_device[dname].get(domain)
            if not ent_dict:
                continue
            ent_rows = []
            for ent_id in sorted(ent_dict.keys(), key=lambda x: ent_dict[x].lower()):
                all_dev_ents.append(ent_id)
                friendly = short_label(ent_dict[ent_id], dname)
                if ent_id in hidden_ents:
                    ent_rows.append(
                        f"<p>- {html_lib.escape(friendly)} [HIDDEN] -> "
                        f"<a href=\"/admin/unhide_ent?entity_id={quote(ent_id)}{room_q}\">Show</a></p>"
                    )
                else:
                    ent_rows.append(
                        f"<p>- {html_lib.escape(friendly)} -> "
                        f"<a href=\"/admin/hide_ent?entity_id={quote(ent_id)}{room_q}\">Hide</a></p>"
                    )
            type_sections.append(
                f"<p><i>{html_lib.escape(TYPE_LABELS[domain])}</i></p>" + "".join(ent_rows)
            )

        fav_qs = f"room={quote(target_fav_room)}&amp;device={quote(dname)}"
        if current_fav == dname:
            fav_link = (
                f"<b>[Favorite]</b> "
                f"<a class=\"btn\" href=\"/admin/clear_fav?room={quote(target_fav_room)}{room_q}\">Clear Favorite</a>"
            )
        else:
            fav_link = f"<a class=\"btn\" href=\"/admin/set_fav?{fav_qs}{room_q}\">Set Favorite</a>"

        ents_param = quote(",".join(all_dev_ents))
        dev_actions = (
            f"{fav_link}<br/>"
            f"<a class=\"btn\" href=\"/admin/hide_many?entities={ents_param}{room_q}\">Hide Device</a> "
            f"<a class=\"btn\" href=\"/admin/unhide_many?entities={ents_param}{room_q}\">Show Device</a>"
        )
        device_blocks.append(
            f"<div class=\"card\"><p class=\"devhdr\">{html_lib.escape(dname)}</p>"
            f"<p>{dev_actions}</p>"
            + "".join(type_sections)
            + "</div>"
        )

    notice_html = f"<p class=\"notice\">{html_lib.escape(notice)}</p>" if notice else ""
    return_room = room_filter or DEFAULT_ROOM
    return_label = valid_rooms.get(return_room, "Living Room")
    fav_room_name = valid_rooms.get(target_fav_room, "Living Room")

    return (
        f"<html><head><title>Admin Filters</title>{page_style(dark)}</head><body>"
        "<h3>Admin Mode</h3>"
        f"<p><small>Favorite room target: {html_lib.escape(fav_room_name)}</small></p>"
        f"{notice_html}"
        f"<div class=\"card\">{room_bar}</div>"
        f"<div class=\"card\"><h4>Device Types</h4>{''.join(type_links)}</div>"
        f"{''.join(device_blocks) if device_blocks else '<div class=\"card\"><p>No devices found.</p></div>'}"
        f"<div class=\"card\"><p><a class=\"btn\" href=\"/admin/reset?{room_q.lstrip('&amp;')}\">Reset All Filters</a></p></div>"
        f"<p class=\"nav\"><a href=\"/room/{quote(return_room)}\">Back to {html_lib.escape(return_label)}</a> | "
        "<a href=\"/\">Living Room</a> | <a href=\"/rooms\">All Rooms</a></p>"
        "</body></html>"
    )


class VVXRoomControlHandler(BaseHTTPRequestHandler):
    def _send_html(self, body):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.end_headers()
        self.wfile.write(body.encode("utf-8"))

    def _read_post_params(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        raw = self.rfile.read(length).decode("utf-8") if length > 0 else ""
        return parse_qs(raw)

    def _handle_request(self, path, params):
        room_param = params.get("room", [""])[0]
        force_refresh = params.get("refresh", [""])[0] == "1"

        if path == "/camera_img":
            ent_id = params.get("entity_id", [""])[0]
            if not ent_id.startswith("camera."):
                self.send_response(400)
                self.end_headers()
                return
            status, ctype, data = ha_fetch_bytes(f"/api/camera_proxy/{quote(ent_id)}")
            if status != 200 or not data:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store, max-age=0")
            self.end_headers()
            self.wfile.write(data)
            return

        if path == "/do":
            room_key = params.get("room", [DEFAULT_ROOM])[0]
            domain = params.get("domain", [""])[0]
            service = params.get("service", [""])[0]
            entity_id = params.get("entity_id", [""])[0]
            return_to = params.get("return_to", [""])[0]

            extra = {}
            if "code" in params and params["code"][0].strip():
                extra["code"] = params["code"][0].strip()
            if "option" in params and params["option"][0].strip():
                extra["option"] = params["option"][0].strip()
            if "brightness_pct" in params:
                try:
                    extra["brightness_pct"] = max(1, min(100, int(params["brightness_pct"][0])))
                except ValueError:
                    pass
            if "percentage" in params:
                try:
                    extra["percentage"] = max(0, min(100, int(params["percentage"][0])))
                except ValueError:
                    pass
            if "position" in params:
                try:
                    extra["position"] = max(0, min(100, int(params["position"][0])))
                except ValueError:
                    pass
            if "source" in params and params["source"][0].strip():
                extra["source"] = params["source"][0].strip()
            if "kelvin" in params:
                try:
                    extra["color_temp_kelvin"] = max(1000, min(10000, int(params["kelvin"][0])))
                except ValueError:
                    pass
            if "rgb" in params:
                parts = params["rgb"][0].split(",")
                if len(parts) == 3:
                    try:
                        extra["rgb_color"] = [max(0, min(255, int(p.strip()))) for p in parts]
                    except ValueError:
                        pass
            for str_key in ("hvac_mode", "fan_mode", "preset_mode"):
                if str_key in params and params[str_key][0].strip():
                    extra[str_key] = params[str_key][0].strip()
            for num_key in ("temperature", "temp_delta", "low_delta", "high_delta", "dir"):
                if num_key in params:
                    try:
                        extra[num_key] = float(params[num_key][0])
                    except ValueError:
                        pass

            _, _, cur_states, _ = refresh_ha_data(force=True)
            ok = bool(
                domain
                and service
                and entity_id
                and call_service(domain, service, entity_id, extra=extra or None, state_map=cur_states)
            )
            notice_text = "Done" if ok else "Action failed"
            if return_to.startswith("/room/"):
                parts = return_to[len("/room/"):].strip("/").split("/")
                if len(parts) == 2:
                    body = render_room_type(parts[0], parts[1], notice=notice_text, target_entity=entity_id, force_refresh=True)
                else:
                    body = render_room_main(room_key, is_default=(room_key == DEFAULT_ROOM), notice=notice_text, force_refresh=True)
            else:
                body = render_room_main(room_key, is_default=(room_key == DEFAULT_ROOM), notice=notice_text, force_refresh=True)
        elif path == "/alarm_pin":
            r_key = room_param or DEFAULT_ROOM
            ent_id = params.get("entity_id", [""])[0]
            action = params.get("action", ["alarm_disarm"])[0]
            code = params.get("code", [""])[0]
            ret_to = params.get("return_to", [""])[0]
            body = render_alarm_pin(r_key, ent_id, action, code=code, return_to=ret_to)
        elif path == "/confirm_unlock":
            r_key = room_param or DEFAULT_ROOM
            ent_id = params.get("entity_id", [""])[0]
            ret_to = params.get("return_to", [""])[0]
            body = render_confirm_unlock(r_key, ent_id, return_to=ret_to)
        elif path == "/light_presets":
            r_key = room_param or DEFAULT_ROOM
            ent_id = params.get("entity_id", [""])[0]
            ret_to = params.get("return_to", [""])[0]
            body = render_light_presets(r_key, ent_id, return_to=ret_to)
        elif path == "/select_option":
            r_key = room_param or DEFAULT_ROOM
            dom = params.get("domain", ["select"])[0]
            ent_id = params.get("entity_id", [""])[0]
            ret_to = params.get("return_to", [""])[0]
            body = render_select_option(r_key, dom, ent_id, return_to=ret_to)
        elif path == "/toggle_fav":
            r_key = room_param or DEFAULT_ROOM
            d_name = params.get("device", [""])[0]
            ret_to = params.get("return_to", [""])[0]
            f = load_filters()
            favs = f.setdefault("favorite_devices", {})
            if d_name and favs.get(r_key) == d_name:
                favs.pop(r_key, None)
                msg = f"Removed favorite: {d_name}"
            elif d_name:
                favs[r_key] = d_name
                msg = f"Pinned favorite: {d_name}"
            else:
                msg = ""
            save_filters(f)
            if ret_to.startswith("/room/"):
                parts = ret_to[len("/room/"):].strip("/").split("/")
                if len(parts) == 2:
                    body = render_room_type(parts[0], parts[1], notice=msg)
                else:
                    body = render_room_main(r_key, is_default=(r_key == DEFAULT_ROOM), notice=msg)
            else:
                body = render_room_main(r_key, is_default=(r_key == DEFAULT_ROOM), notice=msg)
        elif path == "/climate_mode":
            r_key = room_param or DEFAULT_ROOM
            ent_id = params.get("entity_id", [""])[0]
            ret_to = params.get("return_to", [""])[0]
            body = render_climate_option_page(r_key, ent_id, "Mode", "hvac_modes", "state", "set_hvac_mode", "hvac_mode", return_to=ret_to)
        elif path == "/climate_fan":
            r_key = room_param or DEFAULT_ROOM
            ent_id = params.get("entity_id", [""])[0]
            ret_to = params.get("return_to", [""])[0]
            body = render_climate_option_page(r_key, ent_id, "Fan Mode", "fan_modes", "fan_mode", "set_fan_mode", "fan_mode", return_to=ret_to)
        elif path == "/climate_preset":
            r_key = room_param or DEFAULT_ROOM
            ent_id = params.get("entity_id", [""])[0]
            ret_to = params.get("return_to", [""])[0]
            body = render_climate_option_page(r_key, ent_id, "Preset Mode", "preset_modes", "preset_mode", "set_preset_mode", "preset_mode", return_to=ret_to)
        elif path == "/climate_temps":
            r_key = room_param or DEFAULT_ROOM
            ent_id = params.get("entity_id", [""])[0]
            ret_to = params.get("return_to", [""])[0]
            body = render_climate_temps(r_key, ent_id, return_to=ret_to)
        elif path == "/media_source":
            r_key = room_param or DEFAULT_ROOM
            ent_id = params.get("entity_id", [""])[0]
            ret_to = params.get("return_to", [""])[0]
            body = render_media_source(r_key, ent_id, return_to=ret_to)
        elif path == "/admin":
            body = render_admin(selected_room=room_param)
        elif path == "/admin/set_fav":
            r_key = room_param or DEFAULT_ROOM
            d_name = params.get("device", [""])[0]
            f = load_filters()
            if d_name:
                f.setdefault("favorite_devices", {})[r_key] = d_name
                save_filters(f)
            body = render_admin(selected_room=room_param, notice=f"Favorite ({r_key}): {d_name}")
        elif path == "/admin/clear_fav":
            r_key = room_param or DEFAULT_ROOM
            f = load_filters()
            f.setdefault("favorite_devices", {}).pop(r_key, None)
            save_filters(f)
            body = render_admin(selected_room=room_param, notice=f"Cleared favorite for {r_key}")
        elif path == "/admin/hide_type":
            t = params.get("type", [""])[0]
            f = load_filters()
            if t and t not in f["hidden_types"]:
                f["hidden_types"].append(t)
                save_filters(f)
            body = render_admin(selected_room=room_param, notice=f"Hidden type: {t}")
        elif path == "/admin/unhide_type":
            t = params.get("type", [""])[0]
            f = load_filters()
            f["hidden_types"] = [x for x in f["hidden_types"] if x != t]
            save_filters(f)
            body = render_admin(selected_room=room_param, notice=f"Shown type: {t}")
        elif path == "/admin/hide_ent":
            ent = params.get("entity_id", [""])[0]
            f = load_filters()
            if ent and ent not in f["hidden_entities"]:
                f["hidden_entities"].append(ent)
                save_filters(f)
            body = render_admin(selected_room=room_param, notice=f"Hidden: {ent}")
        elif path == "/admin/unhide_ent":
            ent = params.get("entity_id", [""])[0]
            f = load_filters()
            f["hidden_entities"] = [x for x in f["hidden_entities"] if x != ent]
            save_filters(f)
            body = render_admin(selected_room=room_param, notice=f"Shown: {ent}")
        elif path == "/admin/hide_many":
            ents = [e.strip() for e in params.get("entities", [""])[0].split(",") if e.strip()]
            f = load_filters()
            existing = set(f["hidden_entities"])
            for e in ents:
                existing.add(e)
            f["hidden_entities"] = sorted(existing)
            save_filters(f)
            body = render_admin(selected_room=room_param, notice=f"Hidden {len(ents)} entities")
        elif path == "/admin/unhide_many":
            ents = set(e.strip() for e in params.get("entities", [""])[0].split(",") if e.strip())
            f = load_filters()
            f["hidden_entities"] = [e for e in f["hidden_entities"] if e not in ents]
            save_filters(f)
            body = render_admin(selected_room=room_param, notice=f"Shown {len(ents)} entities")
        elif path == "/admin/reset":
            save_filters({"hidden_entities": [], "hidden_types": [], "favorite_devices": {}})
            body = render_admin(selected_room=room_param, notice="All filters cleared")
        elif path == "" or path == "/":
            body = render_room_main(DEFAULT_ROOM, is_default=True, force_refresh=force_refresh)
        elif path == "/rooms":
            body = render_rooms_list(force_refresh=force_refresh)
        elif path.startswith("/room/"):
            parts = path[len("/room/"):].strip("/").split("/")
            if len(parts) == 2 and parts[0] and parts[1]:
                body = render_room_type(parts[0], parts[1], force_refresh=force_refresh)
            elif len(parts) == 1 and parts[0]:
                body = render_room_main(parts[0], is_default=False, force_refresh=force_refresh)
            else:
                body = render_room_main(DEFAULT_ROOM, is_default=True, force_refresh=force_refresh)
        else:
            body = render_room_main(DEFAULT_ROOM, is_default=True, force_refresh=force_refresh)

        self._send_html(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        self._handle_request(parsed.path.rstrip("/"), parse_qs(parsed.query))

    def do_POST(self):
        parsed = urlparse(self.path)
        self._handle_request(parsed.path.rstrip("/"), self._read_post_params())

    def log_message(self, format, *args):
        return


def main():
    logger.info("Starting VVX room server on %s:%s", BIND_HOST, SERVER_PORT)
    server = ThreadingHTTPServer((BIND_HOST, SERVER_PORT), VVXRoomControlHandler)
    try:
        server.serve_forever()
    finally:
        server.server_close()
        logger.info("VVX room server stopped")


if __name__ == "__main__":
    main()
