import subprocess
import os

def open_chrome():
    try:
        # Standard Windows command to start chrome
        subprocess.Popen(['start', 'chrome'], shell=True)
        return "Chrome launch command sent."
    except Exception as e:
        return f"Error: {str(e)}"

if __name__ == "__main__":
    print(open_chrome())
