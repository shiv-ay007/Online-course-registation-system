import os
import subprocess
import sys


def run_step(*args: str) -> None:
    subprocess.run([sys.executable, *args], check=True)


def main() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "myproject.settings")
    run_step("manage.py", "collectstatic", "--noinput")
    run_step("manage.py", "migrate", "--noinput")


if __name__ == "__main__":
    main()
