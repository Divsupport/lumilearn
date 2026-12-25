"""crowd.py - pretend that many people use the app at the same time.
Run (from the main folder): uv run tools/crowd.py 100 http://localhost:8001
The app must be in pretend mode (PRETEND_SECONDS=2), so no real AI and no cost.

Our app asks for an email code at log in, and robots cannot read emails.
So first we ask admin.py (inside the app) to make the test members, already logged in.
At the end, admin.py deletes them again.
"""
import subprocess
import sys
import threading
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so it finds job.py in the main folder

import job

PEOPLE = int(sys.argv[1]) if len(sys.argv) > 1 else 100
SITE = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8000"
ADMIN = ["docker", "compose", "exec", "-T", "web", "uv", "run", "--no-sync", "python", "admin.py"]
SAMPLE = {"file": None, "checkbox": "yes", "number": "3"}
page_times, job_times, errors = [], [], []
gate = threading.Barrier(PEOPLE)


def call(person, method, path, **more):
    start = time.time()
    reply = person.request(method, SITE + path, timeout=60, **more)
    page_times.append(time.time() - start)
    if not reply.ok:
        raise RuntimeError(f"{path}: {reply.status_code} {reply.text[:100]}")
    return reply.json()


def one_person(token):
    person = requests.Session()
    person.cookies.set("session", token)                # already logged in
    try:
        call(person, "GET", "/api/me")
        action, info = next(iter(job.ACTIONS.items()))
        data, files = {"action": action}, {}
        for f in info["fields"]:
            if f["type"] == "file":
                files[f["name"]] = ("test.txt", b"x" * 50_000)
            else:
                data[f["name"]] = (f.get("start") or SAMPLE.get(f["type"])
                                   or (f.get("options") or ["hello world"])[0])
        gate.wait(timeout=120)                          # everybody presses the button together
        start = time.time()
        number = call(person, "POST", "/api/jobs", data=data,
                      files=files or {"x": ("", b"")})["id"]
        while True:
            row = call(person, "GET", f"/api/jobs/{number}")
            if row["status"] in ("done", "failed"):
                break
            time.sleep(1.5)
        if row["status"] == "failed":
            raise RuntimeError(row["error"])
        job_times.append(time.time() - start)
    except Exception as error:
        errors.append(str(error))
        gate.abort()


print(f"Making {PEOPLE} test members...")
made = subprocess.run(ADMIN + ["crowd", str(PEOPLE)], capture_output=True, text=True)
tokens = [line.split()[1] for line in made.stdout.splitlines() if line.startswith("TOKEN ")]
if len(tokens) != PEOPLE:
    sys.exit("Could not make the test members. Is the app running?\n" + made.stderr[-500:])

try:
    team = [threading.Thread(target=one_person, args=(t,)) for t in tokens]
    for t in team:
        t.start()
    for t in team:
        t.join()
finally:                                                # always clean up the test members
    print(subprocess.run(ADMIN + ["crowd-clean"], capture_output=True, text=True).stdout.strip())

page_times.sort()
job_times.sort()
print(f"People: {PEOPLE}")
print(f"Finished jobs: {len(job_times)}")
print(f"Errors: {len(errors)}", *sorted(set(errors))[:3])
if page_times:
    print(f"Page speed, most (95%): {page_times[int(len(page_times) * .95)]:.2f} s or faster")
if job_times:
    print(f"First job ready after: {job_times[0]:.1f} s")
    print(f"Last job ready after: {job_times[-1]:.1f} s")
