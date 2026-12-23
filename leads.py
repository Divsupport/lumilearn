"""'About you': a short form that NEW members fill in once, right after they sign up.

The answers are your leads. Every answer must come from the lists below, so the data
stays clean: no typos, no "frnace", no empty boxes. Read them with:
    docker compose exec web uv run --no-sync python admin.py leads
    docker compose exec web uv run --no-sync python admin.py leads-csv > leads.csv
"""
import re

import db
import track

TABLES = """
ALTER TABLE users ADD COLUMN IF NOT EXISTS ask_profile boolean NOT NULL DEFAULT false;
CREATE TABLE IF NOT EXISTS profiles (
    user_id bigint PRIMARY KEY REFERENCES users ON DELETE CASCADE,
    full_name text NOT NULL,
    age_range text NOT NULL,
    gender text NOT NULL,
    country text NOT NULL,
    birth_country text NOT NULL,
    origin_country text NOT NULL,
    language text NOT NULL,
    occupation text NOT NULL,
    level text NOT NULL,
    subject text NOT NULL,
    reason text NOT NULL,
    heard_from text NOT NULL,
    daily_goal text NOT NULL,
    news_ok boolean NOT NULL DEFAULT false,
    parent_ok boolean NOT NULL DEFAULT false,
    created timestamptz NOT NULL DEFAULT now())
"""

SKIP = "Prefer not to say"

COUNTRIES = [
    "Afghanistan", "Albania", "Algeria", "Andorra", "Angola", "Antigua and Barbuda", "Argentina",
    "Armenia", "Australia", "Austria", "Azerbaijan", "Bahamas", "Bahrain", "Bangladesh", "Barbados",
    "Belarus", "Belgium", "Belize", "Benin", "Bhutan", "Bolivia", "Bosnia and Herzegovina",
    "Botswana", "Brazil", "Brunei", "Bulgaria", "Burkina Faso", "Burundi", "Cabo Verde", "Cambodia",
    "Cameroon", "Canada", "Central African Republic", "Chad", "Chile", "China", "Colombia",
    "Comoros", "Congo (Brazzaville)", "Congo (DR Congo)", "Costa Rica", "Côte d'Ivoire", "Croatia",
    "Cuba", "Cyprus", "Czechia", "Denmark", "Djibouti", "Dominica", "Dominican Republic",
    "Ecuador", "Egypt", "El Salvador", "Equatorial Guinea", "Eritrea", "Estonia", "Eswatini",
    "Ethiopia", "Fiji", "Finland", "France", "Gabon", "Gambia", "Georgia", "Germany", "Ghana",
    "Greece", "Grenada", "Guatemala", "Guinea", "Guinea-Bissau", "Guyana", "Haiti", "Honduras",
    "Hong Kong", "Hungary", "Iceland", "India", "Indonesia", "Iran", "Iraq", "Ireland", "Israel",
    "Italy", "Jamaica", "Japan", "Jordan", "Kazakhstan", "Kenya", "Kiribati", "Kosovo", "Kuwait",
    "Kyrgyzstan", "Laos", "Latvia", "Lebanon", "Lesotho", "Liberia", "Libya", "Liechtenstein",
    "Lithuania", "Luxembourg", "Madagascar", "Malawi", "Malaysia", "Maldives", "Mali", "Malta",
    "Marshall Islands", "Mauritania", "Mauritius", "Mexico", "Micronesia", "Moldova", "Monaco",
    "Mongolia", "Montenegro", "Morocco", "Mozambique", "Myanmar", "Namibia", "Nauru", "Nepal",
    "Netherlands", "New Zealand", "Nicaragua", "Niger", "Nigeria", "North Korea",
    "North Macedonia", "Norway", "Oman", "Pakistan", "Palau", "Palestine", "Panama",
    "Papua New Guinea", "Paraguay", "Peru", "Philippines", "Poland", "Portugal", "Puerto Rico",
    "Qatar", "Romania", "Russia", "Rwanda", "Saint Kitts and Nevis", "Saint Lucia",
    "Saint Vincent and the Grenadines", "Samoa", "San Marino", "São Tomé and Príncipe",
    "Saudi Arabia", "Senegal", "Serbia", "Seychelles", "Sierra Leone", "Singapore", "Slovakia",
    "Slovenia", "Solomon Islands", "Somalia", "South Africa", "South Korea", "South Sudan",
    "Spain", "Sri Lanka", "Sudan", "Suriname", "Sweden", "Switzerland", "Syria", "Taiwan",
    "Tajikistan", "Tanzania", "Thailand", "Timor-Leste", "Togo", "Tonga", "Trinidad and Tobago",
    "Tunisia", "Türkiye", "Turkmenistan", "Tuvalu", "Uganda", "Ukraine", "United Arab Emirates",
    "United Kingdom", "United States", "Uruguay", "Uzbekistan", "Vanuatu", "Vatican City",
    "Venezuela", "Vietnam", "Yemen", "Zambia", "Zimbabwe",
]

# name: (label, the allowed answers, may they skip it?)
QUESTIONS = {
    "age_range": ("Your age", ["Under 16", "16–17", "18–24", "25–34", "35–44", "45–54", "55–64",
                               "65 or more"], False),
    "gender": ("Gender", ["Female", "Male", "Non-binary", "Other"], True),
    "country": ("Country where you live now", COUNTRIES, False),
    "birth_country": ("Country of birth", COUNTRIES, True),
    "origin_country": ("Country of origin (nationality)", COUNTRIES, True),
    "language": ("Your main language", [
        "English", "French", "Spanish", "Portuguese", "German", "Italian", "Dutch", "Arabic",
        "Chinese", "Hindi", "Bengali", "Urdu", "Russian", "Ukrainian", "Polish", "Romanian",
        "Turkish", "Persian", "Japanese", "Korean", "Vietnamese", "Indonesian", "Swahili",
        "Yoruba", "Igbo", "Hausa", "Amharic", "Wolof", "Lingala", "Other"], False),
    "occupation": ("I am a…", [
        "High school student", "University student", "Teacher or trainer", "Working professional",
        "Job seeker", "Parent helping my child", "Self-learner", "Other"], False),
    "level": ("Highest level of study", [
        "Primary school", "Secondary / high school", "Vocational training", "Bachelor's degree",
        "Master's degree", "PhD / doctorate", "Other"], False),
    "subject": ("What do you study or work on?", [
        "Medicine and health", "Nursing", "Law", "Business and management", "Economics and finance",
        "Computer science and IT", "Engineering", "Mathematics", "Physics and chemistry",
        "Biology", "Languages", "History and geography", "Arts and design", "Social sciences",
        "Education", "Exam preparation (general)", "Other"], False),
    "reason": ("Why are you here?", [
        "Pass an exam", "Understand my courses better", "Learn a new skill",
        "Prepare for a job interview or certification", "Make quizzes for my students",
        "Help my child study", "Just curious", "Other"], False),
    "heard_from": ("How did you hear about LumiLearn?", [
        "Google search", "TikTok", "Instagram", "YouTube", "Facebook", "LinkedIn", "X (Twitter)",
        "WhatsApp", "A friend", "My school or teacher", "An AI assistant", "Other"], False),
    "daily_goal": ("How long do you want to study each day?", [
        "5 minutes", "15 minutes", "30 minutes", "1 hour or more"], False),
}
FIELDS = ["full_name"] + list(QUESTIONS) + ["news_ok", "parent_ok"]


def setup():
    with db.pool.connection() as line:
        for command in TABLES.split(";"):
            if command.strip():
                line.execute(command)


def options(request):
    """The lists for the form, so the page and the server always agree."""
    return {"questions": [{"name": name, "label": label, "choices": choices,
                           "skip": SKIP if can_skip else None}
                          for name, (label, choices, can_skip) in QUESTIONS.items()]}


def check(data):
    """Gives (clean answers, None), or (None, "what is wrong")."""
    name = re.sub(r"\s+", " ", str(data.get("full_name", ""))).strip()
    if not 2 <= len(name) <= 80 or not re.fullmatch(r"[^\d<>@{}\[\]\\/|=+*#$%^&_~`\"]+", name):
        return None, "Please write your full name (letters only)."
    if len(name.split(" ")) < 2:
        return None, "Please write your first name and last name."
    clean = {"full_name": name}
    for field, (label, choices, can_skip) in QUESTIONS.items():
        value = str(data.get(field, ""))
        if value not in choices and not (can_skip and value == SKIP):
            return None, f"Please choose: {label}."
        clean[field] = value
    clean["news_ok"] = data.get("news_ok") is True
    clean["parent_ok"] = data.get("parent_ok") is True
    if clean["age_range"] == "Under 16" and not clean["parent_ok"]:
        return None, "If you are under 16, a parent or guardian must agree first. Please tick the box."
    return clean, None


def make_routes(who, takes_json, answer, problem):
    from starlette.routing import Route

    def get_options(request):
        return answer(options(request))

    def save(request, data):
        user = who(request)
        if not user:
            return problem("Please log in first.", 401)
        clean, trouble = check(data)
        if trouble:
            return problem(trouble)
        db.do(f"""INSERT INTO profiles ({", ".join(FIELDS)}, user_id)
                  VALUES ({", ".join(["%s"] * (len(FIELDS) + 1))})
                  ON CONFLICT (user_id) DO NOTHING""",
              *[clean[f] for f in FIELDS], user["id"])
        db.do("UPDATE users SET ask_profile = false WHERE id = %s", user["id"])
        track.note(user["id"], user["email"], "profile",
                   f'{clean["full_name"]} · {clean["country"]} · {clean["reason"]}')
        return answer({"ok": True})

    return [Route("/api/profile/options", get_options),
            Route("/api/profile", takes_json(save), methods=["POST"])]
