import subprocess
import shutil
import os
import logging

logger = logging.getLogger("NEXORA_MOBILE")


# ==========================================
# ADB CONFIGURATION
# ==========================================

ADB_PATH = (
    os.getenv("ADB_PATH")
    or shutil.which("adb")
    or r"C:\Users\marus\Downloads\platform-tools-latest-windows\platform-tools\adb.exe"
)


# ==========================================
# CHECK ADB
# ==========================================

def check_adb():
    if not os.path.exists(ADB_PATH):
        raise RuntimeError(
            "ADB not found. Check Platform Tools installation."
        )

    return True


# ==========================================
# RUN ADB COMMAND
# ==========================================

def run_adb(arguments, timeout=30):
    check_adb()

    try:
        result = subprocess.run(
            [ADB_PATH] + arguments,
            capture_output=True,
            text=True,
            timeout=timeout
        )

        if result.returncode != 0:
            raise RuntimeError(
                result.stderr.strip() or "ADB command failed"
            )

        return result.stdout.strip()

    except subprocess.TimeoutExpired:
        raise RuntimeError("ADB command timed out")


# ==========================================
# GET CONNECTED DEVICES
# ==========================================

def get_connected_devices():

    output = run_adb(["devices", "-l"])

    devices = []

    for line in output.splitlines()[1:]:

        line = line.strip()

        if not line:
            continue

        parts = line.split()

        if len(parts) >= 2:

            devices.append({
                "serial": parts[0],
                "status": parts[1]
            })

    return devices


# ==========================================
# GET MOBILE STATUS
# ==========================================

def get_mobile_status():

    devices = get_connected_devices()

    connected = any(
        device["status"] == "device"
        for device in devices
    )

    return {
        "connected": connected,
        "total_devices": len(devices),
        "devices": devices
    }


# ==========================================
# GET ANDROID VERSION
# ==========================================

def get_android_version(serial):

    return run_adb([
        "-s", serial,
        "shell", "getprop",
        "ro.build.version.release"
    ])


# ==========================================
# GET DEVICE MODEL
# ==========================================

def get_device_model(serial):

    return run_adb([
        "-s", serial,
        "shell", "getprop",
        "ro.product.model"
    ])


# ==========================================
# GET DEVICE BRAND
# ==========================================

def get_device_brand(serial):

    return run_adb([
        "-s", serial,
        "shell", "getprop",
        "ro.product.brand"
    ])


# ==========================================
# GET DEVICE ANDROID VERSION
# ==========================================

def get_device_android_version(serial):

    return get_android_version(serial)


# ==========================================
# GET DEVICE INFORMATION
# ==========================================

def get_device_info():

    devices = get_connected_devices()

    connected = [
        device for device in devices
        if device["status"] == "device"
    ]

    if not connected:

        return {
            "connected": False,
            "message": "Android device not connected"
        }

    serial = connected[0]["serial"]

    return {
        "connected": True,
        "serial": serial,
        "brand": get_device_brand(serial),
        "model": get_device_model(serial),
        "android_version": get_device_android_version(serial)
    }


# ==========================================
# OPEN ANDROID APP
# ==========================================

def open_android_app(package_name):

    devices = get_connected_devices()

    connected = [
        device for device in devices
        if device["status"] == "device"
    ]

    if not connected:

        return {
            "success": False,
            "message": "Android device not connected"
        }

    serial = connected[0]["serial"]

    try:

        # FIND APP LAUNCHER ACTIVITY

        activity_output = run_adb([
            "-s", serial,
            "shell", "cmd", "package", "resolve-activity",
            "--brief",
            "-a", "android.intent.action.MAIN",
            "-c", "android.intent.category.LAUNCHER",
            "-p", package_name
        ])

        lines = [
            line.strip()
            for line in activity_output.splitlines()
            if line.strip()
        ]

        activity = lines[-1] if lines else ""

        if "/" not in activity or activity.startswith("priority="):

            return {
                "success": False,
                "message": f"No launcher activity found for {package_name}"
            }

        # OPEN APP USING ACTIVITY

        output = run_adb([
            "-s", serial,
            "shell", "am", "start",
            "-n", activity
        ])

        return {
            "success": True,
            "app": package_name,
            "activity": activity,
            "message": "App opened successfully",
            "output": output
        }

    except Exception as error:

        logger.error(
            "Android app launch failed: %s",
            error
        )

        return {
            "success": False,
            "message": str(error)
        }