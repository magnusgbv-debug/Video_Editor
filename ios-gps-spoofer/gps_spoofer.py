#!/usr/bin/env python3
"""
Fake GPS Joystick for iPhone (Windows/Mac/Linux)
================================================
Krav:
  pip install pymobiledevice3 tkintermapview

For iPhone 15 / iOS 17+:
  1. Koble iPhone til PC via USB
  2. Aktiver Developer Mode: Innstillinger → Personvern → Utvikler-modus → På
  3. Åpne en EKSTRA terminal og kjør:
       python -m pymobiledevice3 remote tunnel start
     (krever admin / sudo)
  4. Kjør dette scriptet og klikk "Koble til (iOS 17+)"

For iPhone med iOS 16 eller eldre:
  Bare klikk "Koble til (USB)"
"""

import sys
import math
import threading
import tkinter as tk
from tkinter import messagebox, simpledialog

try:
    import tkintermapview
except ImportError:
    print("Kjør: pip install pymobiledevice3 tkintermapview")
    sys.exit(1)

# Movement speed: meter per 100ms step (ca. 5 m/s = gåfart)
STEP_METERS = 5.0

DARK_BG      = "#1a1a2e"
DARKER_BG    = "#0d0d1a"
ACCENT_BLUE  = "#3d5afe"
ACCENT_GREEN = "#43a047"
ACCENT_RED   = "#e53935"
ACCENT_PURP  = "#7c4dff"
TEXT_LIGHT   = "#ffffff"
TEXT_DIM     = "#888888"
TEXT_COORD   = "#64b5f6"


def _m_to_dlat(meters: float) -> float:
    return meters / 111_320.0


def _m_to_dlon(meters: float, lat: float) -> float:
    return meters / (111_320.0 * math.cos(math.radians(lat)))


class GPSSpooferApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Fake GPS Joystick – iPhone")
        self.root.geometry("960x720")
        self.root.configure(bg=DARK_BG)

        self.lat = 59.9139   # Oslo sentrum som startpunkt
        self.lon = 10.7522
        self.marker = None
        self.loc_service = None
        self.keys: set[str] = set()

        self._build_ui()
        self._bind_keys()
        self._tick()

    # ── UI ──────────────────────────────────────────────────────────────

    def _build_ui(self):
        # ── Top bar ──
        top = tk.Frame(self.root, bg=DARKER_BG, pady=10)
        top.pack(fill=tk.X)

        tk.Label(top, text="Fake GPS Joystick",
                 fg=TEXT_COORD, bg=DARKER_BG,
                 font=("Arial", 15, "bold")).pack(side=tk.LEFT, padx=14)

        self.lbl_status = tk.Label(top, text="● Ikke tilkoblet",
                                   fg=ACCENT_RED, bg=DARKER_BG,
                                   font=("Arial", 11))
        self.lbl_status.pack(side=tk.RIGHT, padx=14)

        # ── Connection row ──
        conn = tk.Frame(self.root, bg=DARK_BG, pady=6)
        conn.pack(fill=tk.X, padx=14)

        tk.Button(conn, text="Koble til (USB – iOS ≤16)",
                  command=self.connect_usb,
                  bg=ACCENT_BLUE, fg=TEXT_LIGHT,
                  font=("Arial", 10), relief=tk.FLAT,
                  padx=10, pady=4).pack(side=tk.LEFT, padx=(0, 8))

        tk.Button(conn, text="Koble til (iOS 17+ tunnel)",
                  command=self.connect_tunnel,
                  bg=ACCENT_PURP, fg=TEXT_LIGHT,
                  font=("Arial", 10), relief=tk.FLAT,
                  padx=10, pady=4).pack(side=tk.LEFT, padx=(0, 8))

        self.btn_stop = tk.Button(conn, text="Stopp GPS",
                                  command=self.stop_spoofing,
                                  bg=ACCENT_RED, fg=TEXT_LIGHT,
                                  font=("Arial", 10), relief=tk.FLAT,
                                  padx=10, pady=4, state=tk.DISABLED)
        self.btn_stop.pack(side=tk.LEFT)

        # ── Coord entry row ──
        crow = tk.Frame(self.root, bg=DARK_BG, pady=4)
        crow.pack(fill=tk.X, padx=14)

        tk.Label(crow, text="Koordinater:", fg=TEXT_DIM,
                 bg=DARK_BG, font=("Arial", 10)).pack(side=tk.LEFT)

        self.entry_coord = tk.Entry(crow, width=28, bg="#2a2a3e",
                                    fg=TEXT_LIGHT, insertbackground=TEXT_LIGHT,
                                    relief=tk.FLAT, font=("Courier", 11))
        self.entry_coord.pack(side=tk.LEFT, padx=8)
        self.entry_coord.insert(0, f"{self.lat:.6f}, {self.lon:.6f}")
        self.entry_coord.bind("<Return>", lambda _: self.teleport_from_entry())

        tk.Button(crow, text="Teleporter hit",
                  command=self.teleport_from_entry,
                  bg=ACCENT_GREEN, fg=TEXT_LIGHT,
                  relief=tk.FLAT, padx=8, pady=4).pack(side=tk.LEFT)

        # ── Map ──
        self.map = tkintermapview.TkinterMapView(
            self.root, width=960, height=500, corner_radius=0)
        self.map.pack(fill=tk.BOTH, expand=True, padx=14, pady=8)
        self.map.set_position(self.lat, self.lon)
        self.map.set_zoom(16)
        self.map.add_left_click_map_command(self.on_map_click)
        self._refresh_marker()

        # ── Bottom help bar ──
        bot = tk.Frame(self.root, bg=DARKER_BG, pady=6)
        bot.pack(fill=tk.X)

        tk.Label(bot,
                 text="W/A/S/D eller piltaster: gå   |   Klikk kartet: teleporter   |   Shift: løp",
                 fg=TEXT_DIM, bg=DARKER_BG, font=("Arial", 10)).pack()

        self.lbl_coords = tk.Label(bot, text="",
                                   fg=TEXT_COORD, bg=DARKER_BG,
                                   font=("Courier", 10))
        self.lbl_coords.pack()
        self._refresh_coord_label()

    # ── Keys ────────────────────────────────────────────────────────────

    def _bind_keys(self):
        self.root.bind("<KeyPress>",   lambda e: self.keys.add(e.keysym.lower()))
        self.root.bind("<KeyRelease>", lambda e: self.keys.discard(e.keysym.lower()))
        self.root.focus_set()

    def _tick(self):
        """Called every 100 ms. Moves position if keys are held."""
        if self.keys:
            speed = STEP_METERS * (3 if "shift_l" in self.keys or "shift_r" in self.keys else 1)
            dlat = dlon = 0.0
            if "w" in self.keys or "up" in self.keys:
                dlat += _m_to_dlat(speed)
            if "s" in self.keys or "down" in self.keys:
                dlat -= _m_to_dlat(speed)
            if "a" in self.keys or "left" in self.keys:
                dlon -= _m_to_dlon(speed, self.lat)
            if "d" in self.keys or "right" in self.keys:
                dlon += _m_to_dlon(speed, self.lat)

            if dlat or dlon:
                self.lat = max(-89.9, min(89.9, self.lat + dlat))
                self.lon = max(-179.9, min(179.9, self.lon + dlon))
                self._refresh_marker()
                self._refresh_coord_label()
                self._push_location()

        self.root.after(100, self._tick)

    # ── Map interaction ─────────────────────────────────────────────────

    def on_map_click(self, coords):
        lat, lon = coords
        self.lat, self.lon = lat, lon
        self._refresh_marker()
        self._refresh_coord_label()
        self._push_location()

    def teleport_from_entry(self):
        raw = self.entry_coord.get().strip()
        try:
            parts = raw.replace(",", " ").split()
            lat, lon = float(parts[0]), float(parts[1])
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError
            self.lat, self.lon = lat, lon
            self.map.set_position(lat, lon)
            self._refresh_marker()
            self._refresh_coord_label()
            self._push_location()
        except (ValueError, IndexError):
            messagebox.showerror("Ugyldig input", "Bruk format: 59.9139, 10.7522")

    # ── Location push ───────────────────────────────────────────────────

    def _push_location(self):
        if self.loc_service is None:
            return
        try:
            self.loc_service.set(self.lat, self.lon)
        except Exception as exc:
            self._set_status(f"● Feil: {str(exc)[:60]}", ACCENT_RED)
            self.loc_service = None
            self.btn_stop.config(state=tk.DISABLED)

    # ── Connection ──────────────────────────────────────────────────────

    def connect_usb(self):
        threading.Thread(target=self._conn_usb_worker, daemon=True).start()

    def _conn_usb_worker(self):
        self._set_status("● Kobler til via USB…", "#ffb300")
        try:
            from pymobiledevice3.lockdown import create_using_usbmux
            from pymobiledevice3.services.dvt.instruments.location_simulation import (
                LocationSimulationService,
            )
            lockdown = create_using_usbmux()
            svc = LocationSimulationService(lockdown)
            svc.__enter__()
            self.loc_service = svc
            self._set_status("● Tilkoblet via USB", ACCENT_GREEN)
            self.btn_stop.config(state=tk.NORMAL)
            self._push_location()
        except Exception as exc:
            self._set_status(f"● USB-feil: {str(exc)[:60]}", ACCENT_RED)

    def connect_tunnel(self):
        port = simpledialog.askinteger(
            "iOS 17+ tunnel-port",
            "Åpne en EKSTRA terminal og kjør:\n"
            "  python -m pymobiledevice3 remote tunnel start\n\n"
            "Den viser en port (f.eks. 49751). Skriv den inn her:",
            initialvalue=49751,
            minvalue=1024,
            maxvalue=65535,
        )
        if port:
            threading.Thread(target=self._conn_tunnel_worker,
                             args=(port,), daemon=True).start()

    def _conn_tunnel_worker(self, port: int):
        self._set_status("● Kobler til tunnel…", "#ffb300")
        try:
            from pymobiledevice3.remote.remote_service_discovery import (
                RemoteServiceDiscoveryService,
            )
            from pymobiledevice3.services.dvt.instruments.location_simulation import (
                LocationSimulationService,
            )
            rsd = RemoteServiceDiscoveryService(("localhost", port))
            rsd.__enter__()
            svc = LocationSimulationService(rsd)
            svc.__enter__()
            self.loc_service = svc
            self._set_status("● Tilkoblet via tunnel (iOS 17+)", ACCENT_GREEN)
            self.btn_stop.config(state=tk.NORMAL)
            self._push_location()
        except Exception as exc:
            self._set_status(f"● Tunnel-feil: {str(exc)[:60]}", ACCENT_RED)

    def stop_spoofing(self):
        if self.loc_service:
            try:
                self.loc_service.__exit__(None, None, None)
            except Exception:
                pass
            self.loc_service = None
        self._set_status("● Ikke tilkoblet", ACCENT_RED)
        self.btn_stop.config(state=tk.DISABLED)

    # ── Helpers ─────────────────────────────────────────────────────────

    def _refresh_marker(self):
        if self.marker:
            self.marker.delete()
        self.marker = self.map.set_marker(self.lat, self.lon, text="📍")

    def _refresh_coord_label(self):
        self.lbl_coords.config(
            text=f"Lat: {self.lat:.6f}   Lon: {self.lon:.6f}")
        self.entry_coord.delete(0, tk.END)
        self.entry_coord.insert(0, f"{self.lat:.6f}, {self.lon:.6f}")

    def _set_status(self, text: str, color: str):
        self.lbl_status.config(text=text, fg=color)


def main():
    try:
        import pymobiledevice3  # noqa: F401
    except ImportError:
        print("\nMangler avhengigheter! Kjør:\n")
        print("  pip install pymobiledevice3 tkintermapview\n")
        sys.exit(1)

    root = tk.Tk()
    GPSSpooferApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
