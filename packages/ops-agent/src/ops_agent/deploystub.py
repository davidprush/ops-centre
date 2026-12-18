"""S17 test stubs (scratch fleet only): offline ``brew``, ``defaults`` and ``killall`` that keep their state inside the
scratch ``HOME``. ``python -m ops_agent.deploystub brew|defaults|killall ...``.

* ``brew``: a fixture catalogue, no network ever. ``list --formula|--cask --versions``, ``bundle check --verbose``,
  ``bundle install --file=F [--no-upgrade]`` (one line per package, like Homebrew Bundle), ``bundle cleanup --file=F
  [--force]`` (without ``--force`` it only lists what it would remove), ``install`` / ``uninstall``.
* ``defaults``: ``read`` / ``export <domain> -`` / ``write -bool|-int|-float|-string`` / ``delete`` in
  ``$HOME/Library/Preferences/ops-stub-defaults.json`` (the real ``defaults`` writes the builder's own preferences
  whatever ``HOME`` says).
* ``killall``: records the app name in ``$HOME/.stub-killall.log``.
"""

from __future__ import annotations

import json
import os
import plistlib
import re
import sys
from pathlib import Path
from typing import Any

FORMULAE = {
    "btop": "1.4.5",
    "git": "2.52.0",
    "jq": "1.8.1",
    "ripgrep": "15.1.0",
    "tmux": "3.6",
    "wget": "1.25.0",
    "ollama": "0.13.0",
    "node": "24.11.0",
    "python@3.13": "3.13.9",
    "htop": "3.4.1",
    "ffmpeg": "8.0",
    "atuin": "18.10.0",
    "fzf": "0.66.1",
}
CASKS = {
    "ghostty": "1.2.3",
    "visual-studio-code": "1.106.0",
    "obsidian": "1.10.3",
    "lm-studio": "0.3.31",
    "raycast": "1.104.0",
}
LINE = re.compile(r'^\s*(brew|cask|tap)\s+"([^"]+)"')


def _home() -> Path:
    return Path(os.environ["HOME"])


def _load(p: Path, default: Any) -> Any:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _save(p: Path, d: Any) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=1, sort_keys=True), encoding="utf-8")


def _cellar() -> tuple[Path, dict[str, dict[str, str]]]:
    p = _home() / ".stub-brew" / "cellar.json"
    d = _load(p, {})
    return p, {"formulae": dict(d.get("formulae", {})), "casks": dict(d.get("casks", {}))}


def _brewfile(argv: list[str]) -> dict[str, list[str]]:
    f = next((a.split("=", 1)[1] for a in argv if a.startswith("--file=")), "Brewfile")
    out: dict[str, list[str]] = {"brew": [], "cask": [], "tap": []}
    for ln in Path(f).read_text(encoding="utf-8").splitlines():
        m = LINE.match(ln)
        if m:
            out[m.group(1)].append(m.group(2).rsplit("/", 1)[-1] if m.group(1) != "tap" else m.group(2))
    return out


def brew(argv: list[str]) -> int:  # noqa: C901 - one small dispatcher
    p, c = _cellar()
    if argv[:1] == ["--version"]:
        print("Homebrew 4.6.0 (ops stub, offline)")
        return 0
    if argv[:1] == ["list"]:
        key = "casks" if "--cask" in argv else "formulae"
        for n, v in sorted(c[key].items()):
            print(f"{n} {v}")
        return 0
    if argv[:1] in (["install"], ["uninstall"]):
        key, cat = ("casks", CASKS) if "--cask" in argv else ("formulae", FORMULAE)
        names = [a for a in argv[1:] if not a.startswith("-")]
        for n in names:
            if argv[0] == "install":
                if n not in cat:
                    print(f'Error: No available {key[:-1]} with the name "{n}" (stub: offline catalogue)')
                    return 1
                c[key][n] = cat[n]
                print(f"==> Installing {n} {cat[n]}")
            else:
                c[key].pop(n, None)
                print(f"Uninstalling {n}... (stub)")
        _save(p, c)
        return 0
    if argv[:1] == ["bundle"] and len(argv) > 1:
        bf = _brewfile(argv)
        missing = [("formulae", n) for n in bf["brew"] if n not in c["formulae"]] + [
            ("casks", n) for n in bf["cask"] if n not in c["casks"]
        ]
        if argv[1] == "check":
            for key, n in missing:
                print(f"\u2192 {'Cask' if key == 'casks' else 'Formula'} {n} needs to be installed or updated.")
            print(
                "Satisfy missing dependencies with `brew bundle install`."
                if missing
                else "The Brewfile's dependencies are satisfied."
            )
            return 1 if missing else 0
        if argv[1] == "install":
            ok = 0
            for n in bf["tap"]:
                print(f"Using {n}")
            for key, names, cat in (("formulae", bf["brew"], FORMULAE), ("casks", bf["cask"], CASKS)):
                for n in names:
                    if n in c[key]:
                        print(f"Using {n}")
                    elif n in cat:
                        print(f"Installing {n}")
                        c[key][n] = cat[n]
                    else:
                        print(f"Installing {n} has failed! (stub: not in the offline catalogue)")
                        _save(p, c)
                        return 1
                    ok += 1
            _save(p, c)
            print(f"`brew bundle` complete! {ok} Brewfile dependencies now installed.")
            return 0
        if argv[1] == "cleanup":
            rf = sorted(n for n in c["formulae"] if n not in bf["brew"])
            rc = sorted(n for n in c["casks"] if n not in bf["cask"])
            if "--force" not in argv:
                if rc:
                    print("Would uninstall casks:")
                    print("\n".join(rc))
                if rf:
                    print("Would uninstall formulae:")
                    print("\n".join(rf))
                if rf or rc:
                    print("Run `brew bundle cleanup --force` to make these changes.")
                return 0
            for n in rc:
                print(f"Uninstalling {n}... (stub)")
                c["casks"].pop(n)
            for n in rf:
                print(f"Uninstalling {n}... (stub)")
                c["formulae"].pop(n)
            print(f"Uninstalled {len(rf) + len(rc)} packages")
            _save(p, c)
            return 0
    print(f"stub brew: unsupported: {' '.join(argv)[:80]}")
    return 2


def defaults(argv: list[str]) -> int:
    p = _home() / "Library" / "Preferences" / "ops-stub-defaults.json"
    d: dict[str, dict[str, Any]] = _load(p, {})
    if len(argv) >= 3 and argv[0] == "read":
        v = d.get(argv[1], {}).get(argv[2])
        if v is None:
            print(f"The domain/default pair of ({argv[1]}, {argv[2]}) does not exist", file=sys.stderr)
            return 1
        print(("1" if v else "0") if isinstance(v, bool) else v)
        return 0
    if len(argv) >= 3 and argv[0] == "export" and argv[2] == "-":
        sys.stdout.write(plistlib.dumps(d.get(argv[1], {})).decode())
        return 0
    if len(argv) >= 5 and argv[0] == "write":
        t, raw = argv[3], argv[4]
        val: Any = (
            (raw in ("true", "YES", "1"))
            if t == "-bool"
            else int(raw)
            if t == "-int"
            else float(raw)
            if t == "-float"
            else raw
        )
        d.setdefault(argv[1], {})[argv[2]] = val
        _save(p, d)
        return 0
    if len(argv) >= 3 and argv[0] == "delete":
        d.get(argv[1], {}).pop(argv[2], None)
        _save(p, d)
        return 0
    print("stub defaults: unsupported", file=sys.stderr)
    return 2


def killall(argv: list[str]) -> int:
    with (_home() / ".stub-killall.log").open("a", encoding="utf-8") as f:
        f.write(" ".join(argv) + "\n")
    return 0


def main(argv: list[str] | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    tool = a.pop(0) if a else ""
    fn = {"brew": brew, "defaults": defaults, "killall": killall}.get(tool)
    if fn is None:
        print("usage: python -m ops_agent.deploystub brew|defaults|killall ...", file=sys.stderr)
        return 2
    return fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
