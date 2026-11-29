# SIMULATED TRAFFIC: fake visitors, not real users.
import os, random, uuid, sys
from dotenv import load_dotenv
from flagsmith import Flagsmith
from flagsmith.models import DefaultFlag

load_dotenv()
CONTROL = "Feature flags for every release"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 500

fs = Flagsmith(environment_key=os.environ["FLAGSMITH_ENVIRONMENT_KEY"],
               enable_events=True,
               default_flag_handler=lambda n: DefaultFlag(True, CONTROL))
seen = {"control": 0, "variant": 0}
clicks = {"control": 0, "variant": 0}
for _ in range(N):
    vid = "sim-" + str(uuid.uuid4())
    flag = fs.get_experiment_flag("hero_headline", identifier=vid)
    arm = "control" if str(flag.value) == CONTROL else "variant"
    seen[arm] += 1
    if random.random() < (0.28 if arm == "control" else 0.38):  # simulated effect
        fs.track_event("signup_clicked", identifier=vid)
        clicks[arm] += 1
fs.flush_events()
fs.close()
print("SIMULATED traffic sent:", seen, clicks)
