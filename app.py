import os, secrets, sqlite3
from datetime import date, datetime, timedelta, timezone
from functools import wraps
from zoneinfo import ZoneInfo
from flask import Flask, g, session, request, redirect, url_for, render_template, flash, abort, Response
from werkzeug.security import generate_password_hash, check_password_hash
import db, matching

TZ = ZoneInfo(os.environ.get("APP_TZ", "Asia/Kolkata"))
ACTIVE = "('requested','approved','attended')"
ACTIVITY = """SELECT a.*, h.name home, h.city, h.area, h.status home_status,
 (SELECT COUNT(*) FROM bookings b WHERE b.activity_id=a.id AND b.status IN ('approved','attended')) filled
 FROM activities a JOIN users h ON h.id=a.home_id """

def now():
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M")

def started(a):
    return f"{a['date']} {a['start']}" <= now()

def ended(a):
    return f"{a['date']} {a['end']}" <= now()

def secret_key(folder):
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    path = os.path.join(folder, "secret_key")
    if not os.path.exists(path):
        with open(os.open(path, os.O_WRONLY | os.O_CREAT, 0o600), "w") as f:
            f.write(secrets.token_hex(32))
    with open(path) as f:
        return f.read()

def create_app(database=None):
    app = Flask(__name__)
    os.makedirs(app.instance_path, exist_ok=True)
    app.config.update(
        DATABASE=database or os.path.join(app.instance_path, "saathi.db"),
        SECRET_KEY=secret_key(app.instance_path),
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("HTTPS") == "1",
        MAX_CONTENT_LENGTH=100_000)
    con = db.connect(app.config["DATABASE"])
    con.executescript(db.SCHEMA); con.close()

    @app.teardown_appcontext
    def close(_):
        if "db" in g: g.db.close()

    @app.before_request
    def load():
        uid = session.get("uid")
        g.user = db.one("SELECT * FROM users WHERE id=?", uid) if uid else None
        if request.method == "POST":
            token = session.get("csrf", "")
            if not token or not secrets.compare_digest(token.encode(), request.form.get("csrf", "").encode()):
                abort(400, "Form expired. Go back, reload and try again.")

    @app.context_processor
    def helpers():
        if "csrf" not in session: session["csrf"] = secrets.token_hex(16)
        return dict(csrf=session["csrf"], me=g.get("user"), M=matching, items=matching.items,
                    started=started, ended=ended)

    def need(*roles, verified=False):
        def wrap(fn):
            @wraps(fn)
            def inner(*a, **kw):
                if not g.user: return redirect(url_for("login"))
                if g.user["role"] not in roles: abort(403)
                if verified and g.user["status"] != "verified":
                    flash("Your account must be verified by an admin first.")
                    return redirect(url_for("dashboard"))
                return fn(*a, **kw)
            return inner
        return wrap

    def field(name, limit=200, required=True):
        v = request.form.get(name, "").strip()[:limit]
        if required and not v: abort(400, f"Please fill in: {name}")
        return v

    def picked(name, allowed):
        return "|".join(x for x in request.form.getlist(name) if x in allowed)

    def activity(aid):
        return db.one(ACTIVITY + "WHERE a.id=?", aid) or abort(404)

    def profile_values():
        return [field("name", 100), field("phone", 20), field("city", 60), field("area", 60, False),
                field("about", 1000, False), picked("skills", matching.SKILLS),
                picked("languages", matching.LANGUAGES), picked("days", matching.DAYS),
                picked("slots", matching.SLOTS)]

    @app.route("/")
    def index():
        upcoming = db.q(ACTIVITY + "WHERE h.status='verified' AND a.cancelled=0 AND a.date>=? ORDER BY a.date,a.start LIMIT 6", now()[:10])
        return render_template("index.html", upcoming=upcoming)

    @app.route("/register/<role>", methods=["GET", "POST"])
    def register(role):
        if role not in ("volunteer", "home"): abort(404)
        if request.method == "POST":
            email, password = field("email").lower(), request.form.get("password", "")
            if len(password) < 8 or "consent" not in request.form:
                flash("Use a password of 8+ characters and accept the declaration.")
            else:
                try:
                    uid = db.run("""INSERT INTO users(email,password,role,name,phone,city,area,about,
                        skills,languages,days,slots) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                        email, generate_password_hash(password), role, *profile_values())
                except sqlite3.IntegrityError:
                    flash("That email is already registered.")
                else:
                    session.clear(); session["uid"] = uid
                    flash("Account created. An admin will verify you before you can take part.")
                    return redirect(url_for("dashboard"))
        return render_template("profile.html", role=role, new=True, v=request.form, multi=request.form.getlist)

    @app.route("/profile", methods=["GET", "POST"])
    @need("volunteer", "home")
    def profile():
        if request.method == "POST":
            vals = profile_values()
            # A home that changes its name or location has to be checked again.
            recheck = g.user["role"] == "home" and g.user["status"] == "verified" and \
                (vals[0], vals[2], vals[3]) != (g.user["name"], g.user["city"], g.user["area"])
            db.run("""UPDATE users SET name=?,phone=?,city=?,area=?,about=?,skills=?,languages=?,
                days=?,slots=?,status=? WHERE id=?""", *vals,
                "pending" if recheck else g.user["status"], g.user["id"])
            flash("Profile saved." + (" It needs verification again." if recheck else ""))
            return redirect(url_for("dashboard"))
        return render_template("profile.html", role=g.user["role"], new=False, v=g.user,
                               multi=lambda k: matching.items(g.user[k]))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            u = db.one("SELECT * FROM users WHERE email=?", field("email").lower())
            if u and check_password_hash(u["password"], request.form.get("password", "")):
                session.clear(); session["uid"] = u["id"]
                return redirect(url_for("dashboard"))
            flash("Wrong email or password.")
        return render_template("login.html")

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("index"))

    @app.route("/dashboard")
    @need("volunteer", "home", "admin")
    def dashboard():
        u = g.user
        if u["role"] == "admin":
            return render_template("admin.html",
                users=db.q("SELECT * FROM users WHERE role!='admin' ORDER BY status!='pending', name"),
                concerns=db.q("""SELECT c.*, u.name reporter, u.phone, a.title, h.name home FROM concerns c
                    JOIN users u ON u.id=c.reporter_id JOIN activities a ON a.id=c.activity_id
                    JOIN users h ON h.id=a.home_id ORDER BY resolved, created DESC"""),
                stats=db.one("""SELECT
                    (SELECT COUNT(*) FROM users WHERE role='volunteer' AND status='verified') volunteers,
                    (SELECT COUNT(*) FROM users WHERE role='home' AND status='verified') homes,
                    (SELECT COUNT(*) FROM bookings WHERE status='attended') visits,
                    (SELECT COALESCE(SUM(hours),0) FROM bookings WHERE status='attended') hours"""))
        if u["role"] == "home":
            acts = db.q(ACTIVITY + "WHERE a.home_id=? ORDER BY a.date DESC, a.start", u["id"])
            waiting = dict(db.q("""SELECT activity_id, COUNT(*) FROM bookings WHERE status='requested'
                                   GROUP BY activity_id"""))
            return render_template("home.html", acts=acts, waiting=waiting)
        mine = db.q("""SELECT b.*, a.title, a.date, a.start, a.end, a.cancelled, h.name home
            FROM bookings b JOIN activities a ON a.id=b.activity_id JOIN users h ON h.id=a.home_id
            WHERE b.volunteer_id=? ORDER BY a.date DESC""", u["id"])
        return render_template("volunteer.html", mine=mine,
                               hours=sum(b["hours"] for b in mine if b["status"] == "attended"))

    @app.route("/find")
    @need("volunteer")
    def find():
        kind = request.args.get("kind", "")
        rows = db.q(ACTIVITY + """WHERE h.status='verified' AND a.cancelled=0 AND a.date>=?
            AND a.id NOT IN (SELECT activity_id FROM bookings WHERE volunteer_id=?)""",
            now()[:10], g.user["id"])
        ranked = [(*matching.score(g.user, a), a) for a in rows
                  if not started(a) and a["filled"] < a["capacity"] and kind in ("", a["kind"])
                  and a["city"].strip().lower() == g.user["city"].strip().lower()]
        ranked.sort(key=lambda r: (-r[0], r[2]["date"], r[2]["start"]))
        return render_template("find.html", ranked=ranked, kind=kind)

    @app.route("/activity/new", methods=["GET", "POST"])
    @need("home", verified=True)
    def new_activity():
        if request.method == "POST":
            try:
                d = date.fromisoformat(field("date")).isoformat()
                s = datetime.strptime(field("start"), "%H:%M").strftime("%H:%M")
                e = datetime.strptime(field("end"), "%H:%M").strftime("%H:%M")
                cap = int(field("capacity")); weeks = int(request.form.get("weeks") or 1)
                kind = field("kind")
                assert kind in ("visit", "event", "support") and e > s and f"{d} {s}" > now()
                assert 1 <= cap <= 100 and 1 <= weeks <= 12
            except (ValueError, AssertionError):
                flash("Check the date and times (must be in the future, end after start) and numbers.")
            else:
                vals = (g.user["id"], kind, field("title", 120), field("description", 2000))
                for i in range(weeks):
                    day = (date.fromisoformat(d) + timedelta(weeks=i)).isoformat()
                    db.run("""INSERT INTO activities(home_id,kind,title,description,date,start,end,
                        capacity,skills,languages) VALUES(?,?,?,?,?,?,?,?,?,?)""", *vals, day, s, e, cap,
                        picked("skills", matching.SKILLS), picked("languages", matching.LANGUAGES))
                flash(f"Published {weeks} session(s).")
                return redirect(url_for("dashboard"))
        return render_template("new_activity.html", today=now()[:10])

    @app.route("/activity/<int:aid>")
    @need("volunteer", "home", "admin")
    def show(aid):
        a, u = activity(aid), g.user
        owner = u["id"] == a["home_id"]
        mine = db.one("SELECT * FROM bookings WHERE activity_id=? AND volunteer_id=?", aid, u["id"])
        if u["role"] == "home" and not owner: abort(403)
        if u["role"] == "volunteer" and not mine and (a["home_status"] != "verified" or a["cancelled"]): abort(404)
        people = db.q("""SELECT b.*, u.name, u.phone, u.about, u.skills, u.languages, u.status account
            FROM bookings b JOIN users u ON u.id=b.volunteer_id WHERE activity_id=?""", aid) if owner else []
        home = db.one("SELECT name, phone, about, area, city FROM users WHERE id=?", a["home_id"])
        return render_template("activity.html", a=a, mine=mine, owner=owner, people=people, home=home)

    @app.post("/activity/<int:aid>/request")
    @need("volunteer", verified=True)
    def book(aid):
        con = db.get()
        con.execute("BEGIN IMMEDIATE")
        a = activity(aid)
        clash = db.one(f"""SELECT 1 FROM bookings b JOIN activities x ON x.id=b.activity_id
            WHERE b.volunteer_id=? AND b.status IN {ACTIVE} AND x.cancelled=0 AND x.id!=?
            AND x.date=? AND x.start<? AND x.end>?""", g.user["id"], aid, a["date"], a["end"], a["start"])
        if a["cancelled"] or a["home_status"] != "verified" or started(a): flash("This activity is closed.")
        elif a["filled"] >= a["capacity"]: flash("All places are taken.")
        elif clash: flash("You already have a booking at that time.")
        else:
            con.execute("""INSERT INTO bookings(activity_id,volunteer_id) VALUES(?,?)
                ON CONFLICT(activity_id,volunteer_id) DO UPDATE SET status='requested'
                WHERE status='withdrawn'""", (aid, g.user["id"]))
            flash("Request sent to the home.")
        con.commit()
        return redirect(url_for("show", aid=aid))

    @app.post("/activity/<int:aid>/withdraw")
    @need("volunteer")
    def withdraw(aid):
        if not started(activity(aid)):
            db.run("""UPDATE bookings SET status='withdrawn' WHERE activity_id=? AND volunteer_id=?
                AND status IN ('requested','approved')""", aid, g.user["id"])
            flash("Booking withdrawn.")
        return redirect(url_for("show", aid=aid))

    @app.post("/booking/<int:bid>/<action>")
    @need("home", verified=True)
    def decide(bid, action):
        con = db.get()
        con.execute("BEGIN IMMEDIATE")
        b = db.one("""SELECT b.*, u.status account FROM bookings b JOIN users u ON u.id=b.volunteer_id
                      WHERE b.id=?""", bid) or abort(404)
        a = activity(b["activity_id"])
        if a["home_id"] != g.user["id"]: abort(403)
        status, hours = None, 0
        if a["cancelled"]: flash("This activity was cancelled.")
        elif action == "approve" and b["status"] == "requested" and not started(a):
            if b["account"] != "verified": flash("This volunteer is not currently verified.")
            elif a["filled"] >= a["capacity"]: flash("All places are taken.")
            else: status = "approved"
        elif action == "decline" and b["status"] in ("requested", "approved") and not started(a):
            status = "declined"
        elif action in ("attended", "absent") and b["status"] == "approved" and ended(a):
            status = action
            if action == "attended":
                t = lambda x: datetime.strptime(x, "%H:%M")
                hours = round((t(a["end"]) - t(a["start"])).seconds / 3600, 2)
        else: flash("That action isn't available now.")
        if status:
            con.execute("UPDATE bookings SET status=?, hours=? WHERE id=?", (status, hours, bid))
        con.commit()
        return redirect(url_for("show", aid=a["id"]))

    @app.post("/activity/<int:aid>/cancel")
    @need("home")
    def cancel(aid):
        a = activity(aid)
        if a["home_id"] != g.user["id"]: abort(403)
        if not started(a):
            db.run("UPDATE activities SET cancelled=1 WHERE id=?", aid)
            flash("Cancelled. Please phone any approved volunteers.")
        return redirect(url_for("show", aid=aid))

    def involved(aid):
        a = activity(aid)
        if g.user["id"] != a["home_id"] and not db.one(
                "SELECT 1 FROM bookings WHERE activity_id=? AND volunteer_id=? AND status IN ('approved','attended','absent')",
                aid, g.user["id"]):
            abort(403)
        return a

    @app.post("/activity/<int:aid>/feedback")
    @need("volunteer")
    def feedback(aid):
        involved(aid)
        db.run("UPDATE bookings SET feedback=? WHERE activity_id=? AND volunteer_id=? AND status='attended'",
               field("feedback", 1000), aid, g.user["id"])
        flash("Thank you for the feedback.")
        return redirect(url_for("show", aid=aid))

    @app.post("/activity/<int:aid>/concern")
    @need("volunteer", "home")
    def concern(aid):
        involved(aid)
        db.run("INSERT INTO concerns(reporter_id,activity_id,detail) VALUES(?,?,?)",
               g.user["id"], aid, field("detail", 2000))
        flash("Concern sent privately to the admin.")
        return redirect(url_for("show", aid=aid))

    @app.route("/activity/<int:aid>/calendar.ics")
    @need("volunteer", "home")
    def ics(aid):
        a = involved(aid)
        if a["cancelled"]: abort(404)
        def utc(t):
            local = datetime.fromisoformat(f"{a['date']} {t}").replace(tzinfo=TZ)
            return local.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        def esc(s):
            return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", "").replace("\n", "\\n")
        body = "\r\n".join(["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Saathi//EN", "BEGIN:VEVENT",
            f"UID:activity-{aid}@saathi", f"DTSTAMP:{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}",
            f"DTSTART:{utc(a['start'])}", f"DTEND:{utc(a['end'])}",
            f"SUMMARY:{esc(a['title'])}", f"LOCATION:{esc(a['home'] + ', ' + a['area'] + ', ' + a['city'])}",
            "END:VEVENT", "END:VCALENDAR", ""])
        return Response(body, mimetype="text/calendar",
                        headers={"Content-Disposition": "attachment; filename=visit.ics"})

    @app.post("/admin/user/<int:uid>/<status>")
    @need("admin")
    def set_status(uid, status):
        if status not in ("verified", "suspended"): abort(404)
        db.run("UPDATE users SET status=? WHERE id=? AND role!='admin'", status, uid)
        if status == "suspended":
            # Pull them out of everything that hasn't started yet.
            db.run("""UPDATE bookings SET status='declined' WHERE volunteer_id=? AND status IN ('requested','approved')
                AND activity_id IN (SELECT id FROM activities WHERE date || ' ' || start > ?)""", uid, now())
            db.run("UPDATE activities SET cancelled=1 WHERE home_id=? AND date || ' ' || start > ?", uid, now())
            flash("Suspended. Future bookings were removed; phone anyone affected.")
        return redirect(url_for("dashboard"))

    @app.post("/admin/concern/<int:cid>/resolve")
    @need("admin")
    def resolve(cid):
        db.run("UPDATE concerns SET resolved=1 WHERE id=?", cid)
        return redirect(url_for("dashboard"))

    @app.cli.command("create-admin")
    def create_admin():
        import click
        email = click.prompt("Email").strip().lower()
        pw = click.prompt("Password", hide_input=True, confirmation_prompt=True)
        if len(pw) < 8: raise click.ClickException("Use 8+ characters.")
        db.run("INSERT INTO users(email,password,role,name,status) VALUES(?,?,'admin','Admin','verified')",
               email, generate_password_hash(pw))

    return app

if __name__ == "__main__":
    create_app().run(port=int(os.environ.get("PORT", 5000)))
