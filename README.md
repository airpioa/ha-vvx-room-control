# Home Assistant VVX Room Control Server

A lightweight Python HTTP server built for Polycom/VVX desk phone microbrowsers to browse rooms, monitor sensors, and control Home Assistant entities with fast, low-clutter pages.

## Features

* **Room & Domain Browsing:** Auto-discovers Home Assistant areas and groups entities by domain (`alarm_control_panel`, `media_player`, `climate`, `light`, `switch`, `cover`, `fan`, `lock`, `number`, `input_number`, and more).
* **Alarm Control Panel PIN Keypad:** Dedicated `/alarm_pin` keypad page submitting via `POST` for arming and disarming.
* **Lock Unlock Confirmation:** Prevents accidental taps with a `/confirm_unlock` step.
* **Subpages for Complex Controls:** Dedicated views for thermostat HVAC mode, fan mode, preset mode, multi-setpoint temperatures, media sources, light presets, and select/input_select options.
* **Camera Snapshots:** Proxies Home Assistant camera snapshots via `/camera_img` onto a thread-safe `ThreadingHTTPServer`.
* **Per-Room Favorites & Filters:** Pin a favorite device per room, view global Quick Favorites on `/`, and hide entities or domains via `/admin` (persisted in `vvx_filter.json`).
* **Day/Night Theme & Health Banner:** Switches between dark and light styling based on `sun.sun` elevation and flags low battery (`< 20%`) or `unavailable` entities on the home screen.

## Setup Guide

1. **Create a Long-Lived Access Token in Home Assistant:**
   * Open Home Assistant → click your **Profile** (bottom-left) → scroll to **Long-Lived Access Tokens** → click **Create Token**.
2. **Download or Clone the Project:**
   * Place `vvx_server.py` in `/homeassistant/vvx_server.py` (or another directory on your host/container).
3. **Configure Connection Settings:**
   * Update `HA_HOST` (default `"172.16.1.30"`), `HA_PORT` (`8123`), and `SERVER_PORT` (`8099`) in `vvx_server.py`.
   * Set your token via environment variable (recommended):
     ```bash
     export HA_TOKEN="your_long_lived_access_token"
     ```
     Or replace `"YOUR_LONG_LIVED_ACCESS_TOKEN"` in `vvx_server.py`.
4. **Verify Syntax & Run:**
   ```bash
   python3 -m py_compile /homeassistant/vvx_server.py
   python3 /homeassistant/vvx_server.py
   ```
5. **Point Your VVX Phone Browser:**
   * Open `http://<your-ha-or-server-ip>:8099/` in the VVX browser or configure it as a microbrowser home/idle URL.

## Optional `shell_command` for Home Assistant

Add to `configuration.yaml` if you want to start or restart the server from automations or scripts:

```yaml
shell_command:
  start_vvx_server: "nohup python3 /homeassistant/vvx_server.py >/dev/null 2>&1 &"
```
