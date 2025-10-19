import requests
import xml.etree.ElementTree as ET

def fetch_simbrief_flightplan(username):
    # Fetch the XML from SimBrief
    url = f"https://www.simbrief.com/api/xml.fetcher.php?username={username}"
    response = requests.get(url)
    if response.status_code == 200:
        return response.text
    else:
        raise Exception(f"Failed to fetch flight plan: {response.status_code}")

def parse_fixes_from_navlog(xml_data):
    # Parse the XML data
    root = ET.fromstring(xml_data)
    
    # Extract fixes from the navlog section
    navlog = root.find("navlog")
    if navlog is None:
        raise Exception("No navlog found in the flight plan.")
    
    fixes = []
    for waypoint in navlog.findall("fix"):
        fix_data = {
            "name": waypoint.findtext("ident", "N/A"),  # Fix name/identifier
            "oat_isa_dev": waypoint.findtext("oat_isa_dev", "N/A"),  # OAT ISA DEV
            "oat": waypoint.findtext("oat", "N/A"),  # OAT
            "wind_dir": waypoint.findtext("wind_dir", "N/A"),  # Longitude
            "altitude_feet": waypoint.findtext("altitude_feet", "N/A"), # Altitude (feet)
            "wind_spd": waypoint.findtext("wind_spd", "N/A"),  # Wind speed
            "pos_lat": waypoint.findtext("pos_lat", "N/A"),
            "pos_long": waypoint.findtext("pos_long", "N/A"),
            "stage": waypoint.findtext("stage", "N/A"),
            "wind_data": []
        }

        wind_data = waypoint.find("wind_data")
        if wind_data is not None:
            for level in wind_data.findall("level"):
                level_data = {
                    "altitude": level.findtext("altitude", "N/A"),
                    "wind_dir": level.findtext("wind_dir", "N/A"),
                    "wind_spd": level.findtext("wind_spd", "N/A"),
                    "oat": level.findtext("oat", "N/A")
                }
                fix_data["wind_data"].append(level_data)
        if fix_data.get("name") not in ("TOC", "TOD"):
            fixes.append(fix_data)
    return fixes