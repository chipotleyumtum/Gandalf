"""
Shared mutable state that survives Streamlit reruns.

Streamlit re-executes app.py on every interaction, which resets any
module-level assignments like `_last_analysis = {}`.  By keeping shared
state in a separate module, Python's import cache (sys.modules) ensures
this module is only initialised once — the same objects are reused across
every rerun.
"""
import threading
import concurrent.futures

lock               = threading.Lock()
last_analysis      = {}
next_allowed_call  = 0.0
analyzing          = False
analysis_version   = 0          # bumped each time a new analysis lands
camera_active      = False      # set True once first video frame arrives
daily_quota_hit    = False      # True when RPD exhausted — stop calling API
api_calls_made     = 0          # count successful + attempted calls this session
executor           = concurrent.futures.ThreadPoolExecutor(max_workers=1)
