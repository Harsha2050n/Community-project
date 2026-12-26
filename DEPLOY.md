# Put Saathi online

## 1. Code
It lives at https://github.com/Harsha2050n/Community-project

## 2. Deploy on PythonAnywhere (free plan)
Sign up for a Beginner account, open a **Bash console** and run:

    git clone https://github.com/Harsha2050n/Community-project.git saathi
    cd saathi
    python3.13 -m venv .venv && . .venv/bin/activate
    pip install -r requirements.txt
    flask --app app create-admin

If you make the repository private, git asks for a password: use a GitHub personal access token.

On the **Web** tab: Add a new web app > Manual configuration > Python 3.13. Then set:

- Source code: `/home/USERNAME/saathi`
- Virtualenv: `/home/USERNAME/saathi/.venv`
- WSGI configuration file: replace its contents with

      import sys
      sys.path.insert(0, "/home/USERNAME/saathi")
      from wsgi import application

- Force HTTPS: on

Press **Reload**. The site is at `https://USERNAME.pythonanywhere.com`.

## Updating
    cd ~/saathi && git pull
Then press **Reload** on the Web tab.

## Keep in mind
- Do not run `seed.py` on the live site: the demo password is public in the code.
- The free web app stops after a month unless you click to renew it.
- Back up `instance/saathi.db` regularly. It holds all your data and is not in Git.
