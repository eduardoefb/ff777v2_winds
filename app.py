#!/usr/bin/python3
from libs.simbrief import *
from libs.fmc import *
import configparser
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
import subprocess
import math
import os

APP_TITLE = "FF777 - Winds update"
SECTION = "DEFAULT"
CONFIG_PATH = Path("config.ini")
DEBOUNCE_MS = 250

DEFAULTS = {
    "fmc_url": "http://localhost:18388/",
    "simbrief_username": "",
    "jump_wpt_same_altitude": "",
    "dist_wpt_same_altitude": "",  # <-- NOVO
    "excluded_waypoints": ""
}

EARTH_RADIUS_NM = 3440.065  

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("FF777 Wind Filler — Config")
        self.geometry("980x580")
        self.minsize(900, 540)

        # In-memory state
        self.cfg = configparser.ConfigParser()
        self._after_id = None
        self.fixes = []             # Ordered list of dicts from SimBrief
        self.available_names = []   # Left list (available)
        self.excluded_names = []    # Right list (excluded) — always reset on start
        self._fetched = False       # Track whether SimBrief data has been successfully downloaded

        # Load or initialize config (DO NOT load excluded from file; reset to empty)
        values = self._load_or_init_config()

        # Tk variables (all saved as text)
        self.var_fmc  = tk.StringVar(value=values["fmc_url"])
        self.var_sim  = tk.StringVar(value=values["simbrief_username"])
        self.var_jump = tk.StringVar(value=values["jump_wpt_same_altitude"])

        # Build UI and wire events
        self._build_ui()
        self._wire_events()

        # Save once at start to normalize config.ini with excluded empty
        self._save_now()

        # Window close: prevent exit until fetched
        self.protocol("WM_DELETE_WINDOW", self._on_window_close)

    # ============================ UI ============================
    def _build_ui(self):
        root = self

        header = ttk.Frame(root, padding=(12, 8))
        header.pack(fill="x")
        ttk.Label(header, text="FF777 Wind Filler - Configuration",
                  font=("TkDefaultFont", 14, "bold")).pack(anchor="w")
        ttk.Separator(root, orient="horizontal").pack(fill="x", padx=12, pady=(0, 8))

        # Guidance banner: what to do
        guide = ttk.Frame(root, padding=(12, 0))
        guide.pack(fill="x")
        ttk.Label(
            guide,
            text="Step 1: Enter FMC URL and SimBrief username.  "
                 "Step 2: Click “Download from SimBrief”.  "
                 "Step 3: Review/adjust waypoints.  "
                 "Step 4: Click “Continue” to proceed.",
            foreground="#1f4b99", wraplength=900, justify="left"
        ).pack(anchor="w", pady=(0, 8))

        main = ttk.Frame(root, padding=12)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)
        main.columnconfigure(1, weight=2)
        main.rowconfigure(0, weight=1)

        # --------- Left Column: Config ---------
        cfg_frame = ttk.LabelFrame(main, text="Connection & Options", padding=12)
        cfg_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        cfg_frame.columnconfigure(0, weight=0)
        cfg_frame.columnconfigure(1, weight=1)
        pad = {"padx": 6, "pady": 6}

        ttk.Label(cfg_frame, text="FMC Web URL:").grid(row=0, column=0, sticky="w", **pad)
        ttk.Entry(cfg_frame, textvariable=self.var_fmc).grid(row=0, column=1, sticky="ew", **pad)

        ttk.Label(cfg_frame, text="SimBrief Username:").grid(row=1, column=0, sticky="w", **pad)
        ttk.Entry(cfg_frame, textvariable=self.var_sim).grid(row=1, column=1, sticky="ew", **pad)

        ttk.Label(cfg_frame, text="jump_wpt_same_altitude:").grid(row=2, column=0, sticky="w", **pad)
        ttk.Entry(cfg_frame, textvariable=self.var_jump).grid(row=2, column=1, sticky="ew", **pad)

        btns_cfg = ttk.Frame(cfg_frame)
        btns_cfg.grid(row=3, column=0, columnspan=2, sticky="e", **pad)
        ttk.Button(btns_cfg, text="Reload from file", command=self._reload_from_file).pack(side="left", padx=4)
        ttk.Button(btns_cfg, text="Open config folder", command=self._open_folder).pack(side="left", padx=4)

        # --------- Right Column: Waypoints ---------
        wp_frame = ttk.LabelFrame(main, text="Waypoints (SimBrief)", padding=12)
        wp_frame.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        wp_frame.columnconfigure(0, weight=1)
        wp_frame.columnconfigure(1, weight=0)
        wp_frame.columnconfigure(2, weight=1)
        wp_frame.rowconfigure(2, weight=1)

        self.btn_fetch = ttk.Button(wp_frame, text="Download from SimBrief", command=self._on_fetch_clicked)
        self.btn_fetch.grid(row=0, column=0, sticky="w", padx=4, pady=(0, 8))

        ttk.Label(wp_frame, text="Available (from SimBrief)").grid(row=1, column=0, sticky="w", padx=4)
        ttk.Label(wp_frame, text="Excluded").grid(row=1, column=2, sticky="w", padx=4)

        # Left list
        left_box = ttk.Frame(wp_frame)
        left_box.grid(row=2, column=0, sticky="nsew", padx=(0, 6))
        wp_frame.rowconfigure(2, weight=1)

        self.lst_available = tk.Listbox(left_box, selectmode="extended", activestyle="dotbox")
        self.lst_available.pack(side="left", fill="both", expand=True)
        sb_left = ttk.Scrollbar(left_box, orient="vertical", command=self.lst_available.yview)
        sb_left.pack(side="right", fill="y")
        self.lst_available.configure(yscrollcommand=sb_left.set)

        # Move buttons
        mid_box = ttk.Frame(wp_frame)
        mid_box.grid(row=2, column=1, sticky="ns")
        ttk.Button(mid_box, text="Exclude selected →", command=self._move_to_excluded).pack(pady=(40, 8))
        ttk.Button(mid_box, text="← Re-add selected", command=self._move_to_available).pack(pady=8)

        # Right list
        right_box = ttk.Frame(wp_frame)
        right_box.grid(row=2, column=2, sticky="nsew", padx=(6, 0))

        self.lst_excluded = tk.Listbox(right_box, selectmode="extended", activestyle="dotbox")
        self.lst_excluded.pack(side="left", fill="both", expand=True)
        sb_right = ttk.Scrollbar(right_box, orient="vertical", command=self.lst_excluded.yview)
        sb_right.pack(side="right", fill="y")
        self.lst_excluded.configure(yscrollcommand=sb_right.set)

        # Counters
        footer_lists = ttk.Frame(wp_frame)
        footer_lists.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(8, 0))
        footer_lists.columnconfigure(0, weight=1)
        footer_lists.columnconfigure(1, weight=1)

        self.lbl_left = ttk.Label(footer_lists, text="Available: 0")
        self.lbl_left.grid(row=0, column=0, sticky="w", padx=4)
        self.lbl_right = ttk.Label(footer_lists, text="Excluded: 0")
        self.lbl_right.grid(row=0, column=1, sticky="e", padx=4)

        ttk.Separator(root, orient="horizontal").pack(fill="x", padx=12, pady=(8, 6))

        # Global footer (status + Continue)
        footer = ttk.Frame(root, padding=(12, 8))
        footer.pack(fill="x")
        self.status = tk.StringVar(value="Download from SimBrief, review waypoints, then click Continue.")
        ttk.Label(footer, textvariable=self.status, anchor="w", relief="sunken").pack(side="left", fill="x", expand=True)

        # Continue button (disabled until fetched)
        self.btn_continue = ttk.Button(footer, text="Continue", command=self._on_continue, state="disabled")
        self.btn_continue.pack(side="right", padx=(8, 0))

    def _wire_events(self):
        # Debounced save for all fields
        for var in (self.var_fmc, self.var_sim, self.var_jump):
            var.trace_add("write", self._on_change)

    # ====================== Config I/O ======================
    def _load_or_init_config(self):
        """
        Load or create config.ini.
        - Never load excluded_waypoints from file (always reset to empty on start).
        """
        values = DEFAULTS.copy()
        if CONFIG_PATH.exists():
            try:
                self.cfg.read(CONFIG_PATH, encoding="utf-8")
                sect = self.cfg[SECTION] if SECTION in self.cfg else {}
                for k in ("fmc_url", "simbrief_username", "jump_wpt_same_altitude"):
                    if k in sect:
                        values[k] = sect[k]
                self.excluded_names = []
            except Exception as e:
                print(f"Failed to read config: {e}", file=sys.stderr)
                self.excluded_names = []
        else:
            self.cfg[SECTION] = values.copy()
            self._write_config(values)
            self.excluded_names = []
        return values

    def _write_config(self, values: dict):
        """Write config.ini, always persisting excluded_waypoints from the current state."""
        if SECTION not in self.cfg:
            self.cfg[SECTION] = {}
        values["excluded_waypoints"] = ",".join(self.excluded_names)
        # Clean any legacy key if present (dist_wpt_same_altitude)
        if "dist_wpt_same_altitude" in values:
            values.pop("dist_wpt_same_altitude", None)
        if SECTION in self.cfg and "dist_wpt_same_altitude" in self.cfg[SECTION]:
            del self.cfg[SECTION]["dist_wpt_same_altitude"]

        self.cfg[SECTION].update(values)
        with CONFIG_PATH.open("w", encoding="utf-8") as f:
            self.cfg.write(f)
        # Update status only if not busy messaging something else
        if not self._fetched:
            self.status.set("Download from SimBrief, review waypoints, then click Continue.")

    def _collect_values(self):
        return {
            "fmc_url": self.var_fmc.get(),
            "simbrief_username": self.var_sim.get(),
            "jump_wpt_same_altitude": self.var_jump.get(),
        }

    def _reload_from_file(self):
        """Reload only text fields from file. excluded_waypoints remains empty by design."""
        try:
            self.cfg.read(CONFIG_PATH, encoding="utf-8")
            sect = self.cfg[SECTION]
            self.var_fmc.set(sect.get("fmc_url", DEFAULTS["fmc_url"]))
            self.var_sim.set(sect.get("simbrief_username", DEFAULTS["simbrief_username"]))
            self.var_jump.set(sect.get("jump_wpt_same_altitude", DEFAULTS["jump_wpt_same_altitude"]))
            # Reset lists
            self.excluded_names = []
            self.status.set("Reloaded from file. Download from SimBrief, then click Continue.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to reload: {e}")
        finally:
            self._refresh_lists()

    # ====================== Debounce Save ======================
    def _on_change(self, *_):
        if self._after_id:
            self.after_cancel(self._after_id)
        self._after_id = self.after(DEBOUNCE_MS, self._save_now)

    def _save_now(self):
        values = self._collect_values()
        self._write_config(values)

    # ====================== SimBrief & Lists ======================
    def _on_fetch_clicked(self):
        sim_user = (self.var_sim.get() or "").strip()
        if not sim_user:
            messagebox.showwarning("SimBrief", "Please enter your SimBrief username first.")
            return
        self._set_busy(True, msg=f"Fetching SimBrief data for '{sim_user}'...")
        self.after(50, lambda: self._fetch_simbrief_with_errors(sim_user))

    def _fetch_simbrief_with_errors(self, user: str):
        """Fetch/parse SimBrief data; on success, rebuild lists and enable Continue."""
        try:
            try:
                from libs.simbrief import fetch_simbrief_flightplan, parse_fixes_from_navlog
            except ImportError as ie:
                raise ImportError(
                    "Required module not found. Make sure 'libs/simbrief.py' is available:\n"
                    f"{ie}"
                )

            xml_data = fetch_simbrief_flightplan(user)
            if xml_data is None or (isinstance(xml_data, (str, bytes)) and len(xml_data) == 0):
                raise RuntimeError("Empty response from SimBrief.")

            fixes = parse_fixes_from_navlog(xml_data)
            if not fixes:
                messagebox.showwarning(
                    "SimBrief",
                    "No waypoints returned for this user/flight plan. Check the SimBrief username or generate a new OFP."
                )
                # Keep Continue disabled since nothing was fetched
                self._fetched = False
                self.btn_continue.config(state="disabled")
                self.status.set("No waypoints found. Adjust SimBrief, then try again.")
                return

            # Keep ordered fixes
            self.fixes = fixes

            # Build unique list by navlog order
            base_unique = []
            seen = set()
            for fx in self.fixes:
                nm = str(fx.get("name", "")).strip()
                if nm and nm not in seen:
                    seen.add(nm)
                    base_unique.append(nm)

            # Manual excludes only
            manual_excl = set(self.excluded_names)  # usually empty at start
            self.excluded_names = [nm for nm in base_unique if nm in manual_excl]
            self.available_names = [nm for nm in base_unique if nm not in manual_excl]

            self._refresh_lists()

            # Enable Continue only on successful fetch with at least one waypoint
            self._fetched = len(base_unique) > 0
            self.btn_continue.config(state=("normal" if self._fetched else "disabled"))
            if self._fetched:
                self.status.set(f"Fetched {len(self.available_names)} waypoints. Review them, then click Continue.")
            else:
                self.status.set("No waypoints available. Check SimBrief and try again.")

        except ImportError as e:
            messagebox.showerror(
                "SimBrief Import Error",
                f"{e}\n\nTip: ensure your project has 'libs/simbrief.py' with the required functions."
            )
            self._fetched = False
            self.btn_continue.config(state="disabled")
        except Exception as e:
            messagebox.showerror("SimBrief Error", f"Failed to fetch/parse SimBrief data:\n{e}")
            self._fetched = False
            self.btn_continue.config(state="disabled")
        finally:
            self._set_busy(False)

    # ====================== Lists & persistence ======================
    def _refresh_lists(self):
        """Refresh listboxes, counters, and persist config.ini."""
        self.lst_available.delete(0, "end")
        for nm in self.available_names:
            self.lst_available.insert("end", nm)

        self.lst_excluded.delete(0, "end")
        for nm in self.excluded_names:
            self.lst_excluded.insert("end", nm)

        self.lbl_left.config(text=f"Available: {len(self.available_names)}")
        self.lbl_right.config(text=f"Excluded: {len(self.excluded_names)}")

        self._save_now()

    def _move_to_excluded(self):
        """Move selected waypoints from Available to Excluded (manual exclusion)."""
        sel = [self.lst_available.get(i) for i in self.lst_available.curselection()]
        if not sel:
            return
        for w in sel:
            if w not in self.excluded_names:
                self.excluded_names.append(w)
        self.available_names = [w for w in self.available_names if w not in sel]
        self._refresh_lists()

    def _move_to_available(self):
        """Move selected waypoints from Excluded back to Available (manual re-add)."""
        sel = [self.lst_excluded.get(i) for i in self.lst_excluded.curselection()]
        if not sel:
            return
        for w in sel:
            if w not in self.available_names:
                self.available_names.append(w)
        self.excluded_names = [w for w in self.excluded_names if w not in sel]
        self._refresh_lists()

    # ====================== Helpers ======================
    def _open_folder(self):
        try:
            folder = CONFIG_PATH.resolve().parent
            if sys.platform.startswith("win"):
                os.startfile(str(folder))
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(folder)])
            else:
                subprocess.Popen(["xdg-open", str(folder)])
        except Exception as e:
            messagebox.showerror("Error", f"Failed to open folder: {e}")

    def _set_busy(self, busy: bool, msg: str | None = None):
        """Set busy cursor and disable/enable buttons appropriately."""
        try:
            self.config(cursor="watch" if busy else "")
            self.btn_fetch.config(state=("disabled" if busy else "normal"))
            # While busy, never allow Continue
            if busy:
                self.btn_continue.config(state="disabled")
            else:
                # After busy, restore Continue based on fetched state
                self.btn_continue.config(state=("normal" if self._fetched else "disabled"))
            if msg:
                self.status.set(msg)
            self.update_idletasks()
        except Exception:
            pass

    def _on_window_close(self):
        """Block close if data not fetched; require explicit Continue."""
        if not self._fetched:
            messagebox.showwarning(
                "Action required",
                "You must download flight data from SimBrief and click “Continue” to proceed."
            )
            return
        # If fetched, behave like Continue
        self._on_continue()

    def _on_continue(self):
        """Save and close. Your external process may start Selenium afterwards."""
        if not self._fetched:
            messagebox.showwarning(
                "Action required",
                "Please download from SimBrief first, then click “Continue”."
            )
            return
        self._save_now()
        self.destroy()

def main():



    app = App()
    app.mainloop()

    config = configparser.ConfigParser()
    config.read("config.ini")
    fmc_url = config.get("DEFAULT", "fmc_url", fallback="http://localhost:9090/")
    simbrief_user = config.get("DEFAULT", "simbrief_username", fallback="null")
    excluded_waypoints = config.get("DEFAULT", "excluded_waypoints", fallback="null").split(",")
    try:
        # Fetch the flight plan from simbrief
        xml_data = fetch_simbrief_flightplan(simbrief_user)

        # Parse the fixes
        fixes = parse_fixes_from_navlog(xml_data)

        # Insert the fixes into the fmc
        fmc(fixes, fmc_url=fmc_url, excluded_waypoints = excluded_waypoints)
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()