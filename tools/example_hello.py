"""Example cloud tool - GitHub Actions par chalta hai, phone par nahi."""
import json
import sys
import datetime


def main():
    args = {}
    if len(sys.argv) > 1:
        try:
            args = json.loads(sys.argv[1])
        except Exception:
            args = {"raw": sys.argv[1]}
    name = args.get("name", "Boss")
    print("Namaste %s! Ye tool GitHub par chala." % name)
    print("Time (UTC): %s" % datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M"))
    print("Args mile: %s" % json.dumps(args, ensure_ascii=False))


if __name__ == "__main__":
    main()
