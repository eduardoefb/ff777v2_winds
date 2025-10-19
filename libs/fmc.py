import sys
from selenium import webdriver
from selenium.webdriver.firefox.service import Service
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support.ui import WebDriverWait as Wait
from selenium.webdriver.support import expected_conditions as EC
import time
import re
import json

TIME_UNIT = 0.2

def clear_text(driver, repeats=1, hold_ms=0):    
    WebDriverWait(driver, 5).until(
        lambda d: d.execute_script("return typeof sendButton === 'function'")
    )
    
    while True:
        if len(get_fmc_text(driver).split("RTE DATA>")) <= 1:
            break
        
        if len(get_fmc_text(driver).split("RTE DATA>")[1]) == 0:
            break

        driver.execute_script("sendButton('clrButtonDN');")
        if hold_ms:
            time.sleep(hold_ms / 1000.0)   # “long press” se precisar
        driver.execute_script("sendButton('clrButtonUP');")
        time.sleep(0.05)  # debounce


def write_text(driver, text):
    max_attempts=40
    while True:
        clear_text(driver)
        key_mapping = {
            **{chr(c): f"sendButton('{chr(c)}Button');" for c in range(ord('A'), ord('Z') + 1)},
            **{str(n): f"sendButton('{n}Button');" for n in range(10)},
            "/": "sendButton('slashButton');",
            "-": "sendButton('pmButton');",
            ".": "sendButton('dotButton');"
        }

        for i, t in enumerate(text.upper()): 
            if t in key_mapping:
                driver.execute_script(key_mapping[t])
                time.sleep(TIME_UNIT)
            else:
                print(f"Warning: character '{t}' is not mapped and will be ignored.")
        
        attempts = 0
        while text.upper() != get_fmc_text(driver).split("RTE DATA>")[1] and attempts < max_attempts:
            time.sleep(TIME_UNIT)
            attempts +=1
        
        if  text.upper() == get_fmc_text(driver).split("RTE DATA>")[1]:
            break

def get_fmc_text(driver):
    root = Wait(driver, 10).until(
        EC.presence_of_element_located((
            By.XPATH,
            "//*[local-name()='g' and @id='cdu-lines']"
        ))
    )
    return root.text

def delete_current_winds(driver):
    clear_text(driver)
    while re.search(r"/\s*\d+\s*KT", str(get_fmc_text(driver=driver))):
        while "DELETE" in get_fmc_text(driver=driver):
            time.sleep(TIME_UNIT)
        driver.execute_script("sendButton('delButton');")
        while "DELETE" not in get_fmc_text(driver=driver):
            time.sleep(TIME_UNIT)
        driver.execute_script(f"sendButton('LK4');")

def delete_current_winds_org(driver):
    clear_text(driver)
    for kid in range(1,5):
        while "DELETE" in get_fmc_text(driver=driver):
            time.sleep(TIME_UNIT)
        driver.execute_script("sendButton('delButton');")
        while "DELETE" not in get_fmc_text(driver=driver):
            time.sleep(TIME_UNIT)
        driver.execute_script(f"sendButton('LK{kid}');")


def fmc(fixes, fmc_url, jump_wpt_same_altitude):
    options = Options()
    options.set_preference("media.volume_scale", "0.0")
    service = Service()
    driver = webdriver.Firefox(service=service, options=options)
    driver.get(fmc_url)
    time.sleep(TIME_UNIT)
    while True:
        text = get_fmc_text(driver)
        if not "INITIALIZATION" in text:
            break
    time.sleep(5)
    
    while "ACT RTE 1 LEGS" not in get_fmc_text(driver):
        driver.execute_script("sendButton('legsButton');")
        time.sleep(3 * TIME_UNIT)
        if "<ERASE " in get_fmc_text(driver):
            driver.execute_script("sendButton('LK6');")
            time.sleep(TIME_UNIT)
    driver.execute_script("sendButton('RK6');")
    time.sleep(3 * TIME_UNIT)
    driver.execute_script("sendButton('RK1');")
    processed_fixes = []
    prev_altitude = -1
    same_altitude_cnt = 0
    same_altitude = False
    while True:
        time.sleep(3 * TIME_UNIT)
        text = get_fmc_text(driver)
        match = re.search(r"ACT\s+(.*?)\s+WIND", text)
        if match:
            waypoint = match.group(1)
            fix = next((f for f in fixes if f["name"] == waypoint), None)
            if fix:
                print(fix.get("name"))
                if fix.get("name") in processed_fixes:
                    break
                processed_fixes.append(fix.get("name"))
                wind_data = [w for w in fix.get("wind_data") if int(w['altitude']) > 0 ]
                time.sleep(TIME_UNIT)
                selected_winds = sorted(wind_data, key=lambda w: abs(int(w['altitude']) - int(fix["altitude_feet"])))[:4]
                if prev_altitude == int(fix['altitude_feet']):
                    same_altitude_cnt += 1
                    same_altitude = True
                else:
                    same_altitude_cnt = 0
                    same_altitude = False
                
                if same_altitude == False or int(same_altitude_cnt) >= int(jump_wpt_same_altitude):
                    same_altitude_cnt = 0
                    same_altitude = False
                    write_text(driver=driver, text=f"{fix['altitude_feet']}/{fix['oat']}")
                    driver.execute_script("sendButton('RK5');")
                    delete_current_winds(driver=driver)
                    for i, wind in enumerate(sorted(selected_winds, key=lambda w: abs(int(w['altitude'])))):
                        if int(wind.get("altitude")) > 1000:
                            write_text(driver = driver, text = str(wind.get("altitude")))
                            driver.execute_script("sendButton('LK1');")
                            time.sleep(TIME_UNIT)
                            write_text(driver=driver, text=f"{wind['wind_dir']}/{wind['wind_spd']}")
                            key_id = 4 - i
                            driver.execute_script(f"sendButton('RK{key_id}');")
                            time.sleep(TIME_UNIT)

                    driver.execute_script("sendButton('execButton');")
                    time.sleep(TIME_UNIT)
                prev_altitude = int(fix['altitude_feet'])
            driver.execute_script("sendButton('nextButton');")
            
    clear_text(driver)
    driver.close()
    driver.quit()





