#!/usr/bin/python3
from libs.simbrief import *
from libs.fmc import *
import configparser

def main():

    config = configparser.ConfigParser()
    config.read("config.ini")
    fmc_url = config.get("DEFAULT", "fmc_url", fallback="http://localhost:9090/")
    simbrief_user = config.get("DEFAULT", "simbrief_username", fallback="null")
    jump_wpt_same_altitude = config.get("DEFAULT", "jump_wpt_same_altitude", fallback="null")

    try:
        # Fetch the flight plan from simbrief
        xml_data = fetch_simbrief_flightplan(simbrief_user)

        # Parse the fixes
        fixes = parse_fixes_from_navlog(xml_data)

        # Insert the fixes into the fmc
        fmc(fixes, fmc_url=fmc_url, jump_wpt_same_altitude=jump_wpt_same_altitude)
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()