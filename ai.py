"""ai.py - the only file that talks to the AI. Every other file borrows it."""
import contextvars
import json
import os
import time
from contextlib import contextmanager

from dotenv import load_dotenv
from openai import OpenAI

import costs

load_dotenv()  # read the secret settings from the .env file

ADDRESS = os.getenv("AI_ADDRESS") or "http://localhost:11434/v1"  # Ollama on your Mac
KEY = os.getenv("AI_KEY") or "ollama"
MODEL = os.getenv("AI_MODEL") or "gemma4:12b"

# max_retries: is the AI busy? Wait a little and try again by itself, 4 times
client = OpenAI(base_url=ADDRESS, api_key=KEY, timeout=180, max_retries=4)
ON_MY_MAC = "11434" in ADDRESS
ON_OPENROUTER = "openrouter.ai" in ADDRESS

# who is asking right now? (feature, member, job) - set by the worker with tagged(...)
_who = contextvars.ContextVar("ai_who", default=None)


@contextmanager
def tagged(feature, user_id=None, job_id=None):
    """Everything the AI does inside this block is written in the money diary
    under this feature ("tutor", "quiz", "eval"), this member and this job."""
    mark = _who.set({"feature": feature, "user_id": user_id, "job_id": job_id})
    try:
        yield
    finally:
        _who.reset(mark)


def ask(question, model=None, **extra):
    """Send a question. Get back text."""
    model = model or MODEL
    if ON_MY_MAC:
        extra["reasoning_effort"] = "none"  # answer straight away, no long thinking
    if ON_OPENROUTER:
        extra["extra_body"] = {"usage": {"include": True}}  # "please tell me the real cost"
    who = _who.get() or {}
    start = time.time()
    try:
        reply = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": question}],
            temperature=0,  # 0 = be steady, not creative
            **extra,
        )
    except Exception:                       # write down failed calls too, then tell the caller
        costs.record(who.get("feature"), model, 0, 0, None, time.time() - start, False,
                     who.get("user_id"), who.get("job_id"), ON_MY_MAC)
        raise
    seconds = time.time() - start
    tokens_in, tokens_out, cost = costs.usage_numbers(reply.usage)
    costs.record(who.get("feature"), model, tokens_in, tokens_out, cost, seconds, True,
                 who.get("user_id"), who.get("job_id"), ON_MY_MAC)
    with open("ai_log.csv", "a") as file:  # write down how big and how slow it was
        file.write(f"{int(start)},{model},{tokens_in + tokens_out},{seconds:.2f}\n")
    return reply.choices[0].message.content or ""


def add_form_rules(question, Form):
    """Glue the empty form under the question, so the AI knows which boxes to fill."""
    rules = json.dumps(Form.model_json_schema())
    return question + "\n\nAnswer ONLY with JSON that fits this schema:\n" + rules


def ask_form(question, Form, model=None, tries=3):
    """Send a question. Get back a filled-in form (a Pydantic class)."""
    prompt = add_form_rules(question, Form)
    extra = {}
    if ON_MY_MAC:
        extra["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "form", "schema": Form.model_json_schema()},
        }
    problem = None
    for _ in range(tries):
        hint = f"\n\nYour last answer was broken: {problem}" if problem else ""
        text = ask(prompt + hint, model, **extra)
        try:
            only_json = text[text.index("{"): text.rindex("}") + 1]
            return Form.model_validate_json(only_json)
        except ValueError as error:  # the form was filled in badly: try again
            problem = str(error)[:300]
    raise RuntimeError(f"The AI could not fill in the form: {problem}")


if __name__ == "__main__":
    print(ask("Say hello in five words."))
