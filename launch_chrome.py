import subprocess

try:
    subprocess.Popen(['start', 'chrome'], shell=True)
    print("Successfully launched Chrome.")
except Exception as e:
    print(f"Failed to launch Chrome: {e}")
