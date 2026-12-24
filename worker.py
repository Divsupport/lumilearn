"""worker.py - the kitchen. It takes the next job, does the slow work, and saves the answer."""
import os
import signal
import threading
import time
import traceback

from psycopg.types.json import Jsonb

import ai
import db
import job
import track

KEEP_DAYS = int(os.getenv("KEEP_DAYS") or 7)   # old questions, uploads and quiz answers go after 7 days

AT_ONCE = int(os.getenv("JOBS_AT_ONCE") or 4)     # how many jobs one worker does together
PRETEND = float(os.getenv("PRETEND_SECONDS") or 0)  # for the crowd test: no real AI
stop = threading.Event()


def take_job():
    """Take ONE waiting job. SKIP LOCKED = two workers can never take the same one."""
    return db.one("""UPDATE jobs SET status = 'working', beat = now(), tries = tries + 1
        WHERE id = (SELECT id FROM jobs WHERE status = 'waiting'
                    ORDER BY urgent DESC, id LIMIT 1 FOR UPDATE SKIP LOCKED)
        RETURNING *""")


def do_job(row):
    done = threading.Event()

    def heartbeat():                              # "I am still alive!" every 15 seconds
        while not done.wait(15):
            db.do("UPDATE jobs SET beat = now() WHERE id = %s", row["id"])

    threading.Thread(target=heartbeat, daemon=True).start()
    try:
        if PRETEND:
            time.sleep(PRETEND)
            result = {"blocks": [{"type": "text", "text": "Pretend answer"}]}
        else:
            files = {f["field"]: (f["name"], bytes(f["data"])) for f in db.many(
                "SELECT * FROM files WHERE job_id = %s AND side = 'in'", row["id"])}
            feature = {"ask": "tutor"}.get(row["action"], row["action"])
            with ai.tagged(feature, row["user_id"], row["id"]):   # for the money diary
                result = job.run(row["action"], row["inputs"], files, row["user_id"])
        made = result.pop("files", [])
        with db.pool.connection() as line:        # save everything, or nothing
            for name, data in made:
                line.execute("INSERT INTO files (job_id, side, field, name, data) "
                             "VALUES (%s, 'out', '', %s, %s)", (row["id"], name, data))
            line.execute("UPDATE jobs SET status = 'done', result = %s, finished = now() "
                         "WHERE id = %s", (Jsonb(result), row["id"]))
            line.execute("DELETE FROM files WHERE job_id = %s AND side = 'in'", (row["id"],))
    except job.UserMistake as mistake:            # the member can fix this one
        finish_badly(row, str(mistake))
    except Exception:
        print("JOB", row["id"], "BROKE\n" + traceback.format_exc(), flush=True)
        if row["tries"] < 3:                      # bad luck? try again
            time.sleep(2 * row["tries"])
            db.do("UPDATE jobs SET status = 'waiting' WHERE id = %s", row["id"])
        else:
            finish_badly(row, "Sorry, this did not work. It does not count for today.")
    finally:
        done.set()


def finish_badly(row, text):
    db.do("UPDATE jobs SET status = 'failed', error = %s, finished = now() WHERE id = %s",
          text, row["id"])
    db.do("DELETE FROM files WHERE job_id = %s", row["id"])


def work():
    while not stop.is_set():
        try:
            row = take_job()
            if row:
                do_job(row)
            else:
                stop.wait(0.5)                    # nothing to do: rest half a second
        except Exception as error:                # the database is asleep? wait for it
            print("WAITING", repr(error), flush=True)
            stop.wait(5)


def clean():
    """Every minute: save lost jobs and throw old things away."""
    while not stop.is_set():
        try:
            db.do("""UPDATE jobs SET status = CASE WHEN tries < 3 THEN 'waiting' ELSE 'failed'
                END, error = 'Sorry, this did not work.'
                WHERE status = 'working' AND beat < now() - interval '90 seconds'""")
            db.do("DELETE FROM files f USING jobs j WHERE f.job_id = j.id "
                  "AND j.finished < now() - interval '1 day'")
            # after 7 days: old uploads, Ask Lumi questions and quiz answers make space for new ones.
            # The score numbers (like 8/10) stay, so you can still see how you improved.
            old_jobs = db.do("DELETE FROM jobs WHERE created < now() - make_interval(days => %s)",
                             KEEP_DAYS)
            old_answers = db.do("DELETE FROM answers WHERE at < now() - make_interval(days => %s)",
                                KEEP_DAYS)
            import library
            library.forget_old_files(KEEP_DAYS)         # old PDFs go, their text stays
            if old_jobs or old_answers:                 # write it in the diary: we can track it
                track.note(None, "system", "cleanup",
                           f"{old_jobs} old uploads/questions and {old_answers} old quiz answers "
                           f"deleted (older than {KEEP_DAYS} days)")
            db.do("DELETE FROM hits WHERE at < now() - interval '1 day'")
            db.do("DELETE FROM sessions WHERE ends < now()")
        except Exception as error:
            print("CLEANING LATER", repr(error), flush=True)
        stop.wait(60)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: stop.set())   # finish the plate, then go home
    db.setup()
    team = [threading.Thread(target=work) for _ in range(AT_ONCE)]
    threading.Thread(target=clean, daemon=True).start()
    if hasattr(job, "warm_up") and not PRETEND:            # get the slow parts ready now
        threading.Thread(target=job.warm_up, daemon=True).start()
    print(f"{job.NAME} worker is ready. {AT_ONCE} jobs at once.", flush=True)
    for cook in team:
        cook.start()
    for cook in team:
        cook.join()
