"""A simple rule-based flood-safety and how-to-use assistant.

It matches keywords in the question and returns a prepared answer. It is NOT a large language model.
To upgrade it later, replace reply() with a call to an AI service: nothing else needs to change.
"""
import re

EMERGENCY = "If you are in immediate danger, call 100 (police) or 102 (ambulance) and move to higher ground."

MENU = ("I can help with flood safety (before, during and after a flood, landslides, missing people) "
        "and with using SafeNet (reports, the risk map, alerts, fundraising, your account).")

# (topic, keywords, answer). A keyword with a space is matched as a phrase, otherwise as a whole word.
TOPICS = [
    ("greeting", ("hi", "hello", "hey", "namaste", "good morning", "good evening"),
     "Hello! " + MENU),

    ("thanks", ("thanks", "thank", "thankyou"),
     "You're welcome! Stay safe."),

    ("during", ("during", "water rising", "flooding", "trapped", "stuck", "evacuate", "evacuation",
                "what should i do", "right now", "flood happening"),
     "If a flood is happening:\n"
     "- Move to higher ground at once. Do not wait for the water to reach you.\n"
     "- Never walk, swim or drive through floodwater: a little fast water can knock you over.\n"
     "- Stay away from rivers, streams and steep slopes, which can slide in heavy rain.\n"
     "- If it is safe, switch off the electricity and do not touch electrical items that are wet.\n"
     "- Take your phone, medicines and documents, and help children and older people first.\n"
     "- Listen to your ward office and local authorities.\n" + EMERGENCY),

    ("prepare", ("prepare", "prepared", "preparation", "before", "kit", "ready", "supplies",
                 "emergency kit", "plan"),
     "How to prepare before a flood:\n"
     "- Pack an emergency bag: drinking water, dry food, torch, spare batteries, first-aid kit, "
     "medicines, warm clothes and a power bank.\n"
     "- Keep ID, land papers and important documents in a waterproof bag.\n"
     "- Agree on a safe higher-ground meeting place and the safest route to it with your family.\n"
     "- Know your village's warning signals and who your ward contact is.\n"
     "- Check the SafeNet risk map and your alerts whenever heavy rain is forecast."),

    ("after", ("after", "cleanup", "clean", "drink", "disease", "diarrhoea", "boil", "water safe",
               "go home", "return home"),
     "After a flood:\n"
     "- Return home only when the authorities say it is safe.\n"
     "- Treat floodwater and well water as unsafe: boil drinking water for at least one minute or "
     "use purification tablets.\n"
     "- Throw away food that touched floodwater.\n"
     "- Wear boots and gloves when cleaning, and watch for snakes, broken glass and weakened walls.\n"
     "- Do not use electrical items until a technician checks them.\n"
     "- Seek medical help for fever, diarrhoea or infected wounds."),

    ("landslide", ("landslide", "mudslide", "slope", "hillside", "debris"),
     "Landslide safety:\n"
     "- Heavy rain on steep slopes is the biggest warning: cracks in the ground, tilting trees or "
     "muddy water in streams mean danger.\n"
     "- Move away from the slope, sideways rather than downhill along the path of the slide.\n"
     "- Stay out of valleys and river banks below slopes during and after heavy rain.\n" + EMERGENCY),

    ("missing", ("missing", "lost", "find family", "cannot find", "can't find", "missing person"),
     "If someone is missing:\n"
     "- Call 100 (police) and tell your ward office straight away.\n"
     "- In SafeNet, open Reports > New report and choose \"missing person\" with their name, age, "
     "clothing and where they were last seen.\n"
     "- Do not search alone in floodwater or on unstable slopes; wait for rescue teams."),

    ("emergency", ("emergency", "number", "call", "hotline", "police", "ambulance"),
     "Emergency numbers in Nepal: police 100, fire 101, ambulance 102. Also keep your ward office "
     "and local disaster committee numbers saved in your phone."),

    ("report", ("report", "request", "relief", "submit", "need food", "need shelter", "help request"),
     "To ask for relief: open Reports, press New report, choose your village, what is needed (food, "
     "shelter, medical, missing person), how urgent it is, and describe the situation. Admins will "
     "see it, record the help they send, and you can follow its progress on the report page."),

    ("map", ("map", "marker", "colour", "color", "legend"),
     "The Risk map shows every village as a coloured circle: green is low risk, orange is medium and "
     "red is high. Click a circle to see the latest rainfall and when it was last checked."),

    ("alerts", ("alert", "warning", "notification", "notify", "bell"),
     "When a village reaches high flood risk, SafeNet sends a danger alert and a notification to "
     "everyone registered there. Open Notifications (the bell in the top bar) to read them, "
     "or Alerts to see the current warnings."),

    ("donate", ("donate", "donation", "fund", "campaign", "fundraising", "esewa", "khalti", "money"),
     "Fundraising shows relief campaigns with a goal and progress bar. Donations in this version "
     "are in TEST mode only: they are recorded, but no real money moves."),

    ("account", ("password", "login", "log in", "register", "account", "reset", "sign up"),
     "Use Register to create an account (choose your village). If you forgot your password, use "
     "\"Forgot password\" on the login page. You can change your password from the top menu."),

    ("help", ("help", "who are you", "what can you do", "menu", "options"),
     MENU + " Try asking: \"What should I do during a flood?\" or \"What is the risk in my village?\""),
]

RISK_ADVICE = {
    "low": "Rainfall is low right now. Keep an eye on alerts if heavy rain is forecast.",
    "medium": "Risk is medium. Stay alert, avoid river banks, and keep your emergency bag ready.",
    "high": "Risk is HIGH. Be ready to move to higher ground and follow your ward office's instructions. "
            + EMERGENCY,
}


def _stem(word):
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def _score(keywords, lowered, tokens):
    total = 0
    for kw in keywords:
        if " " in kw or "'" in kw:
            total += 1 if kw in lowered else 0
        else:
            total += 1 if _stem(kw) in tokens else 0
    return total


def _risk_answer(user):
    village = getattr(user, "village", None)
    if village is None:
        return ("I don't know which village you live in. Open the Risk map to see every village's "
                "current flood risk.")
    when = village.last_checked.strftime("%d %b %Y %H:%M UTC") if village.last_checked else "not checked yet"
    return (f"{village.name} is currently at {village.current_risk.upper()} flood risk (last checked: {when}).\n"
            + RISK_ADVICE.get(village.current_risk, ""))


def reply(message, user=None):
    lowered = message.lower()
    tokens = {_stem(t) for t in re.findall(r"[a-z']+", lowered)}

    # "risk" questions use live data, so they are handled before the prepared answers.
    risk_words = ("risk", "my village", "forecast", "rainfall", "weather", "rain")
    other_topics = ("prepare", "before", "after", "report", "map", "during", "what should i do", "evacuate",
                    "landslide", "missing", "donate", "password", "alert", "emergency")
    if _score(risk_words, lowered, tokens) >= 1 and _score(other_topics, lowered, tokens) == 0:
        return _risk_answer(user)

    best, best_score = None, 0
    for _topic, keywords, answer in TOPICS:
        score = _score(keywords, lowered, tokens)
        if score > best_score:
            best, best_score = answer, score
    if best:
        return best
    return "Sorry, I didn't understand that. " + MENU + " Try: \"What should I do during a flood?\""
