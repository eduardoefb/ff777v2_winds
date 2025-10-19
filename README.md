# FF777 v2 Wind Auto-Filler (SimBrief + WebFMC)

This Python script automates the process of entering wind data into the **FlightFactor 777 v2** FMC using its **native WebFMC interface**.  
It retrieves wind data directly from **SimBrief** and inputs it into the FMC via **Selenium**, simulating button clicks on the web interface.

---

## ✈️ Overview

Before running the script, the user must **manually set up the flight** inside the aircraft FMC:
- Enter the **flight route** (origin → destination),
- Set the **departure** and **approach/landing** procedures.

Once the route is entered, the script:
1. Downloads the flight plan from **SimBrief** using the specified username.  
2. Parses the **wind data** for each waypoint found in the SimBrief plan.  
3. Automatically fills in the winds for all waypoints that exist in both the FMC and the SimBrief plan.  

---

## ⚙️ Configuration

The script requires a configuration file named **`config.ini`** in the same directory:

```ini
[DEFAULT]
fmc_url = http://localhost:18388/
simbrief_username = captain123
jump_wpt_same_altitude = 0
```

### Parameters

| Parameter | Description |
|------------|--------------|
| **fmc_url** | The URL of the aircraft’s WebFMC interface. Usually `http://localhost:18388/`. |
| **simbrief_username** | Your SimBrief username used to fetch the latest flight plan. |
| **jump_wpt_same_altitude** | Optional optimization: when set to `1`, the script skips consecutive waypoints with the same altitude to reduce unnecessary input and save time — especially useful for long-haul flights. |

---

## 🧰 Requirements

- Python 3.8+
- Selenium
- WebDriver for your preferred browser (e.g., ChromeDriver or GeckoDriver)
- Active FlightFactor 777 v2 running with **WebFMC enabled**
- Internet connection for SimBrief access

Install dependencies:
```bash
pip install selenium
```

---

## 🚀 Usage

1. Ensure your **FlightFactor 777 v2** is running and **WebFMC** is accessible via browser at `http://localhost:18388/`.
2. Confirm your flight plan is fully entered in the FMC (route, SID, STAR, approach).
3. Update your `config.ini` with your **SimBrief username** and other preferences.
4. Run the script:
   ```bash
   python3 ff777_wind_fill.py
   ```
5. The script will automatically fetch the wind data and start filling the FMC wind pages via WebFMC.

---

## 🧩 Notes

- The script uses **Selenium** to interact with the FMC buttons through the WebFMC UI.  
  Make sure your browser window is not being blocked or minimized.
- If the script cannot find a specific waypoint in SimBrief, it will skip it automatically.
- You can adjust timing and delays in the script if needed for better synchronization.

---

## 🛠️ Example Output

```
Connecting to WebFMC at http://localhost:18388/
Fetching flight plan for user: captain123
Found 42 waypoints with valid wind data
Skipping duplicate altitude entries...
Filling wind data for waypoint AMVUL (ALT 5400) — DIR 095 / SPD 04
Filling wind data for waypoint POVLI (ALT 12000) — DIR 110 / SPD 15
...
Completed successfully.
```

---

## ⚡ Optional Tuning

If the WebFMC interface responds too fast or too slow, you can edit the timing parameters in the script.  
Adjusting the delays between keystrokes or button presses can improve reliability depending on your system performance.

---

## 📄 License

This project is distributed under the MIT License.  
You may modify or extend it freely for personal or educational use.
