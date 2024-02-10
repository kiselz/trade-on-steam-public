from pyvirtualdisplay import Display
import time

with Display() as disp:
    # display is active
    print(disp.is_alive()) # True
    time.sleep(100000000)