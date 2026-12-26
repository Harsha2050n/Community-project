"""Scores how well an activity suits a volunteer. Pure functions, easy to tune."""
from datetime import date

SKILLS = ["Companionship", "Reading aloud", "Music", "Games", "Yoga / light exercise",
          "Art & craft", "Phone & tech help", "Health camp support", "Errands & logistics",
          "Festival organising"]
LANGUAGES = ["English", "Hindi", "Kannada", "Tamil", "Telugu", "Marathi", "Bengali", "Malayalam"]
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
SLOTS = ["Morning", "Afternoon", "Evening"]

def items(text):
    return {x for x in (text or "").split("|") if x}

def slot_of(start):
    hour = int(start[:2])
    return "Morning" if hour < 12 else "Afternoon" if hour < 16 else "Evening"

def score(volunteer, activity):
    """Return (0-100, reasons). `activity` includes the home's city and area."""
    total, why = 0, []
    if volunteer["city"].strip().lower() == activity["city"].strip().lower():
        total += 35; why.append("in your city")
        if volunteer["area"] and volunteer["area"].strip().lower() == activity["area"].strip().lower():
            total += 10; why.append("in your neighbourhood")
    wanted = items(activity["skills"])
    shared = wanted & items(volunteer["skills"])
    if not wanted:
        total += 15
    elif shared:
        total += round(25 * len(shared) / len(wanted))
        why.append("uses " + ", ".join(sorted(shared)).lower())
    langs = items(activity["languages"])
    common = langs & items(volunteer["languages"])
    if not langs or common:
        total += 15
        if common: why.append("speaks " + ", ".join(sorted(common)))
    if DAYS[date.fromisoformat(activity["date"]).weekday()] in items(volunteer["days"]):
        total += 10; why.append("on a day you're free")
    if slot_of(activity["start"]) in items(volunteer["slots"]):
        total += 5
    return total, why
