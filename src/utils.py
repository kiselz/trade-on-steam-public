import os
import json
from datetime import datetime
import traceback
import psutil
import subprocess

def open_json(filename: str):
    dir_ = os.path.abspath(os.path.dirname(__file__))
    file_path = dir_ + f'/{filename}'

    with open(file_path, 'r') as file:
        return json.load(file)

def save_json(object, filename: str) -> None:
    dir_ = os.path.abspath(os.path.dirname(__file__))
    file_path = dir_ + f'/{filename}'

    with open(file_path, 'w') as file:
        json.dump(object, file)

def is_file_present(filename: str):
    dir_ = os.path.abspath(os.path.dirname(__file__))
    file_path = dir_ + f'/{filename}'
    return os.path.isfile(file_path)


def get_last_modification_date(filename: str):
    stream = os.popen(f'date -r {filename}')
    # stream = os.popen(f'pwd')
    output = stream.read()

    return output

def play_coin_sound():
    """
    Plays a coin sound
    """
    _ = os.system('mpg123 src/api/tm_market/scripts/coin.mp3')


# decorator that calculates how long the function was running
def measure_time(func):
    def inner(*args, **kwargs):
        start_time = datetime.now()
        try:
            func(*args, **kwargs)
        except Exception:
            traceback.print_exc()

        end_time = datetime.now()
        work_time_seconds = (end_time - start_time).total_seconds()
        work_time_hours = int(work_time_seconds / 3600) 
        work_time_minutes = int((work_time_seconds % 3600) / 60)
        work_time_seconds =  (work_time_seconds % 3600) % 60
        print(f'Method worked for {work_time_hours} hours {work_time_minutes} mins and {work_time_seconds:.2f} seconds')

    return inner


def is_script_running(script_name: str) -> bool:
    """Check if the script is already running."""
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            # Check if the process command line contains our script name
            if proc.info['cmdline'] and script_name in ' '.join(proc.info['cmdline']):
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            pass
    return False

def run_script(script_name: str) -> bool:
    """Run one of the script from the scripts/ directory"""

    # Check if script is already running
    if is_script_running(script_name):
        return False
    
    # Get the path to the script
    script_path = f"./scripts/{script_name}"
    
    # Create logs directory if it doesn't exist
    os.makedirs("logs", exist_ok=True)
    
    # Create log file with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = f"logs/{script_name}_{timestamp}.log"
    
    try:
        # Run the script and redirect output to the log file
        with open(log_file, 'w') as f:
            process = subprocess.Popen(
                [script_path],
                stdout=f,
                stderr=f,
                start_new_session=True,
                shell=True  # Enable shell to properly execute the script
            )
            
        # Log the process start
        with open(log_file, 'a') as f:
            f.write(f"\nProcess started with PID: {process.pid}\n")
            
        return True
    except Exception as e:
        # Log any errors
        with open(log_file, 'a') as f:
            f.write(f"\nError starting script: {str(e)}\n")
        return False

def kill_script(script_name: str) -> bool:
    did_kill = False
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            if proc.info['cmdline'] and script_name in ' '.join(proc.info['cmdline']):
                # that's one to kill
                proc.kill()
                did_kill = True
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            pass
    return did_kill
