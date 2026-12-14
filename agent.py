"""
my_Notification_Agent - battery + reminder desktop notifications (Windows).

Requires:  py -m pip install psutil plyer
Run:       py agent.py      (Ctrl+C to stop)
Background: Start-Process pyw -ArgumentList "<full path>\\agent.py"
"""

import os
import subprocess
import threading
import time
import winreg
from datetime import datetime
from xml.sax.saxutils import escape

import psutil
from plyer import notification

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
APP_NAME = "my_Notification_Agent"  # name shown at the top of every popup

BATTERY_CHECK_SECONDS = 30
LOW_BATTERY_PERCENT = 20     # notify at or below this (when unplugged)
RESET_BATTERY_PERCENT = 25   # re-arm the alert once charged above this
REPEAT_LOW_BATTERY_SECONDS = 5 * 60  # repeat the warning every 5 minutes until plugged in

REMINDER_CHECK_SECONDS = 15

# Edit this list to add/remove reminders. Times are 24-hour "HH:MM".
REMINDERS = [
    {"time": "14:00", "message": "Drink water"},
    {"time": "16:00", "message": "Knock off"},
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def log(msg):
    print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}", flush=True)


def register_app_name():
    """Register APP_NAME with Windows (current user only) so popups show it
    instead of 'Python'."""
    key_path = rf"Software\Classes\AppUserModelId\{APP_NAME}"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_NAME)


# PowerShell snippet that shows a Windows toast. The XML comes in through an
# environment variable, so the message text is never run as code.
_TOAST_PS = r"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml($env:AGENT_TOAST_XML)
$toast = New-Object Windows.UI.Notifications.ToastNotification $xml
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($env:AGENT_APP_ID).Show($toast)
[Environment]::Exit(0)
"""


def notify(title, message):
    log(f"NOTIFY: {title} - {message}")
    toast_xml = (
        "<toast><visual><binding template='ToastGeneric'>"
        f"<text>{escape(title)}</text><text>{escape(message)}</text>"
        "</binding></visual></toast>"
    )
    env = dict(os.environ, AGENT_TOAST_XML=toast_xml, AGENT_APP_ID=APP_NAME)
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", _TOAST_PS],
            env=env,
            check=True,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=60,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return
    except Exception as e:
        log(f"Windows toast failed ({e}); falling back to plyer.")
    try:
        notification.notify(title=title, message=message, app_name=APP_NAME, timeout=10)
    except Exception as e:  # keep the agent running even if a popup fails
        log(f"Notification failed: {e}")


# ---------------------------------------------------------------------------
# Battery watch
# ---------------------------------------------------------------------------
def battery_watch(stop_event):
    last_alert = None  # time of the last low-battery popup; None = not warning
    while not stop_event.is_set():
        battery = psutil.sensors_battery()
        if battery is None:
            log("No battery detected; battery watch stopped.")
            return

        percent = battery.percent
        plugged = battery.power_plugged
        now = time.monotonic()

        if percent <= LOW_BATTERY_PERCENT and not plugged:
            # Warn now, then again every REPEAT_LOW_BATTERY_SECONDS until plugged in.
            if last_alert is None or now - last_alert >= REPEAT_LOW_BATTERY_SECONDS:
                notify("Battery low", f"Battery at {percent:.0f}%. Plug in your charger.")
                last_alert = now
        elif last_alert is not None and (plugged or percent > RESET_BATTERY_PERCENT):
            log(f"Battery at {percent:.0f}%, plugged in: {plugged}. Low-battery warnings stopped.")
            last_alert = None

        stop_event.wait(BATTERY_CHECK_SECONDS)


# ---------------------------------------------------------------------------
# Reminder watch
# ---------------------------------------------------------------------------
def reminder_watch(stop_event):
    today = datetime.now().date()
    now_hm = datetime.now().strftime("%H:%M")
    # Reminders whose time already passed before startup are skipped for today,
    # so starting the agent at 17:00 doesn't fire a burst of old reminders.
    fired_today = {r["time"] + r["message"] for r in REMINDERS if r["time"] < now_hm}

    while not stop_event.is_set():
        now = datetime.now()
        if now.date() != today:  # new day: everything can fire again
            today = now.date()
            fired_today.clear()

        current_hm = now.strftime("%H:%M")
        for r in REMINDERS:
            key = r["time"] + r["message"]
            if key not in fired_today and current_hm >= r["time"]:
                notify("Reminder", r["message"])
                fired_today.add(key)

        stop_event.wait(REMINDER_CHECK_SECONDS)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("Agent starting. Press Ctrl+C to stop.")
    try:
        register_app_name()
    except OSError as e:
        log(f"Could not register app name: {e}")

    # Test mode: one notification at startup to confirm toasts work.
    notify("Agent started", "Test notification - notifications are working.")

    stop_event = threading.Event()
    threads = [
        threading.Thread(target=battery_watch, args=(stop_event,), daemon=True),
        threading.Thread(target=reminder_watch, args=(stop_event,), daemon=True),
    ]
    for t in threads:
        t.start()

    try:
        while any(t.is_alive() for t in threads):
            time.sleep(1)
    except KeyboardInterrupt:
        log("Stopping agent...")
        stop_event.set()


if __name__ == "__main__":
    main()