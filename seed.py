"""Demo data. Refuses to run on a database that already has users."""
from datetime import date, timedelta
from werkzeug.security import generate_password_hash
from app import create_app
import db

PASSWORD = "demo-pass-123"

with create_app().app_context():
    if db.one("SELECT 1 FROM users"):
        raise SystemExit("Database is not empty; not seeding.")
    def user(email, role, name, city, area, about="", skills="", langs="", days="", slots="", status="verified"):
        return db.run("""INSERT INTO users(email,password,role,name,phone,city,area,about,skills,languages,
            days,slots,status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""", email, generate_password_hash(PASSWORD),
            role, name, "00000 00000", city, area, about, skills, langs, days, slots, status)
    user("admin@demo.test", "admin", "Admin", "", "")
    user("asha@demo.test", "volunteer", "Asha (demo)", "Bengaluru", "Jayanagar", "Weekend volunteer.",
         "Music|Companionship|Games", "English|Kannada|Hindi", "Sat|Sun", "Morning|Evening")
    user("new@demo.test", "volunteer", "Ravi (demo)", "Bengaluru", "Indiranagar", status="pending")
    h1 = user("home@demo.test", "home", "Sample Elders' Home", "Bengaluru", "Jayanagar",
              "Fictional demo home. Sign in at the office; no photos of residents.")
    h2 = user("home2@demo.test", "home", "Example Care House", "Bengaluru", "Whitefield", "Fictional demo home.")
    d = date.today()
    sat = d + timedelta(days=(5 - d.weekday()) % 7 or 7)
    for home, kind, title, desc, day, s, e, cap, skills, langs in [
        (h1, "visit", "Saturday story and chat circle", "Sit with residents, read and talk.", sat, "10:00", "12:00", 4, "Companionship|Reading aloud", "Kannada"),
        (h1, "event", "New Year music afternoon", "Songs and light games.", sat + timedelta(1), "17:00", "19:00", 8, "Music|Games", ""),
        (h2, "support", "Help residents video-call family", "One-to-one phone help.", sat + timedelta(3), "14:00", "16:00", 3, "Phone & tech help", "Hindi|English")]:
        db.run("""INSERT INTO activities(home_id,kind,title,description,date,start,end,capacity,skills,languages)
            VALUES(?,?,?,?,?,?,?,?,?,?)""", home, kind, title, desc, day.isoformat(), s, e, cap, skills, langs)
print("Seeded. All demo accounts use password:", PASSWORD)
