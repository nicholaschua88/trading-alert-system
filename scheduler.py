import time
import subprocess
import sys
from datetime import datetime
import schedule
from config import BASE_DIR, settings


def run_scan():
    print(f'[{datetime.now().isoformat(timespec="seconds")}] running scan')
    subprocess.run([sys.executable, str(BASE_DIR / 'scanner.py')], check=False)


run_scan()
schedule.every(settings.cadence_minutes).minutes.do(run_scan)
while True:
    schedule.run_pending()
    time.sleep(5)
