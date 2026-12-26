import os, sys, re
from datetime import date, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import pytest
from werkzeug.security import generate_password_hash
import app as appmod, db, matching

@pytest.fixture
def app(tmp_path):
    a = appmod.create_app(str(tmp_path / "t.db"))
    with a.app_context():
        db.run("INSERT INTO users(email,password,role,name,status) VALUES('a@x.in',?,'admin','A','verified')",
               generate_password_hash("password1"))
    return a

def post(c, url, **data):
    with c.session_transaction() as s:
        s["csrf"] = "t"
    return c.post(url, data={"csrf": "t", **data}, follow_redirects=True)

def register(app, role, email):
    c = app.test_client()
    r = post(c, f"/register/{role}", email=email, password="password1", consent="on", name=email,
             phone="999", city="Pune", area="Kothrud", skills="Music", languages="Hindi")
    assert r.status_code == 200
    return c

def sql(app, q, *a):
    with app.app_context():
        return db.run(q, *a) if not q.startswith("SELECT") else [tuple(r) for r in db.q(q, *a)]

def activity(c, title="Songs", start="10:00", end="12:00", capacity=1, days=3):
    return post(c, "/activity/new", kind="visit", title=title, description="d", start=start, end=end,
                date=(date.today() + timedelta(days)).isoformat(), capacity=capacity, weeks=1)

def test_full_flow(app):
    admin = app.test_client(); post(admin, "/login", email="a@x.in", password="password1")
    home, v, w = register(app, "home", "h@x.in"), register(app, "volunteer", "v@x.in"), register(app, "volunteer", "w@x.in")
    activity(home)
    assert sql(app, "SELECT * FROM activities") == []               # unverified home blocked
    for uid in (2, 3, 4): post(admin, f"/admin/user/{uid}/verified")
    activity(home); activity(home, "Overlap", "11:00", "13:00")
    assert "Songs" in v.get("/find").text
    post(v, "/activity/1/request"); post(w, "/activity/1/request")
    post(v, "/activity/2/request")                                  # clashes
    assert len(sql(app, "SELECT * FROM bookings")) == 2
    assert v.get("/activity/1/calendar.ics").status_code == 403     # not yet approved
    post(home, "/booking/1/approve"); post(home, "/booking/2/approve")
    assert sql(app, "SELECT status FROM bookings ORDER BY id") == [("approved",), ("requested",)]  # capacity
    assert "DTSTART" in v.get("/activity/1/calendar.ics").text
    post(home, "/booking/1/attended")                               # too early
    assert sql(app, "SELECT status FROM bookings WHERE id=1") == [("approved",)]
    sql(app, "UPDATE activities SET date=? WHERE id=1", (date.today() - timedelta(1)).isoformat())
    post(home, "/booking/1/attended")
    assert sql(app, "SELECT status,hours FROM bookings WHERE id=1") == [("attended", 2.0)]
    post(v, "/activity/1/feedback", feedback="Lovely")
    post(v, "/activity/1/concern", detail="Gate was unattended")
    assert "Gate was unattended" in admin.get("/dashboard").text

def test_access_and_csrf(app):
    home, other, v = register(app, "home", "h@x.in"), register(app, "home", "o@x.in"), register(app, "volunteer", "v@x.in")
    sql(app, "UPDATE users SET status='verified'")
    activity(home)
    post(v, "/activity/1/request")
    assert other.get("/activity/1").status_code == 403
    assert post(other, "/booking/1/approve").status_code == 403
    assert post(v, "/admin/user/2/suspended").status_code == 403
    assert v.post("/activity/1/withdraw").status_code == 400        # no token
    assert "999" not in v.get("/activity/1").text                   # phone hidden until approved
    sql(app, "UPDATE users SET status='suspended' WHERE email='v@x.in'")
    post(home, "/booking/1/approve")
    assert sql(app, "SELECT status FROM bookings") == [("requested",)]

def test_matching_prefers_fit():
    vol = dict(city="Pune", area="Kothrud", skills="Music", languages="Hindi", days="Sat", slots="Morning")
    good = dict(city="pune", area="Kothrud", skills="Music", languages="Hindi", date="2027-01-02", start="10:00")
    poor = dict(good, area="Baner", skills="Games", languages="Tamil", date="2027-01-04", start="18:00")
    assert matching.score(vol, good)[0] == 100
    assert matching.score(vol, poor)[0] == 35

def test_suspension_removes_future_bookings(app):
    admin = app.test_client(); post(admin, "/login", email="a@x.in", password="password1")
    home, v = register(app, "home", "h@x.in"), register(app, "volunteer", "v@x.in")
    sql(app, "UPDATE users SET status='verified'")
    activity(home); post(v, "/activity/1/request"); post(home, "/booking/1/approve")
    post(admin, "/admin/user/3/suspended")
    assert sql(app, "SELECT status FROM bookings") == [("declined",)]
    post(admin, "/admin/user/2/suspended")
    assert sql(app, "SELECT cancelled FROM activities") == [(1,)]
