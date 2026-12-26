# Saathi: volunteers for old age homes

## Run it
    python3 -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    python seed.py          # optional demo data, local only
    python app.py           # http://127.0.0.1:5000

Demo logins (password `demo-pass-123`): admin@demo.test, asha@demo.test (volunteer),
new@demo.test (unverified volunteer), home@demo.test, home2@demo.test.

Tests: `python -m pytest`

## Front end
Pages are HTML in `templates/`, styling is `static/style.css`, interaction is `static/app.js`.

## How it works
1. Volunteers and homes register; an admin verifies each one.
2. A verified home publishes visits, events or support tasks, optionally repeating weekly.
3. Volunteers see open activities in their city, ranked by skills, language, neighbourhood and availability.
4. A volunteer requests a place; the home approves. Capacity and time clashes are enforced.
5. After the session the home marks attendance (hours are logged) and the volunteer leaves feedback.
6. Either side can privately report a safety concern to the admin.

## Going live
Do not run `seed.py` on the live server. Create the first admin with `flask --app app create-admin`.

    SECRET_KEY=<long random string> HTTPS=1 gunicorn --preload -w 2 'app:create_app()'

Put it behind HTTPS, and keep `instance/` on persistent, backed-up storage.
`APP_TZ` sets the time zone (default Asia/Kolkata).

### Not built yet (do these before real users)
- Email/SMS/WhatsApp notifications: people must log in to see changes.
- Password reset and email verification.
- Login rate limiting.
- ID document upload: verification happens offline and the admin records the result.
- A privacy notice, data deletion and retention rules (India's DPDP Act), and legal review of the declarations.
- A safeguarding policy: who checks volunteers, how, and who responds to concerns.

No resident records are stored, on purpose. Ask homes not to type residents' names or health details into descriptions.
