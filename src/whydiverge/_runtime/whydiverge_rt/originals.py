"""The real functions, captured before anything is patched.

The rest of the runtime must use these, so that the tool never controls or
records itself.
"""

import _thread
import builtins
import os
import sys
import time

time_time = time.time
time_ns = time.time_ns
monotonic = time.monotonic
sleep = time.sleep
urandom = os.urandom
listdir = os.listdir
scandir = os.scandir
os_exit = os._exit
real_id = builtins.id
allocate_lock = _thread.allocate_lock
get_ident = _thread.get_ident
getframe = sys._getframe
