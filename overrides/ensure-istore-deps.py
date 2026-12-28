"""Drop iStore dependencies that don't exist in this tree, like the NSS build does."""
import re
import subprocess
from pathlib import Path

root = Path.cwd()
mk = root / "package/luci-app-store/Makefile"
meta = root / "tmp/.config-package.in"
if not mk.exists() or not meta.exists():
    raise SystemExit(0)

text = mk.read_text(encoding="utf-8")
m = re.search(r"^LUCI_DEPENDS\s*[:?]?=\s*(.*)$", text, re.M)
if not m:
    raise SystemExit(0)
metadata = meta.read_text(encoding="utf-8")
line = m.group(0)
removed = []
for dep in re.findall(r"\+([A-Za-z0-9_.-]+)", line):
    if not re.search(r"^[ \t]*(?:menu)?config PACKAGE_" + re.escape(dep) + r"$", metadata, re.M):
        line = re.sub(r"\+" + re.escape(dep) + r"\b", "", line)
        removed.append(dep)
if removed:
    mk.write_text(text.replace(m.group(0), line), encoding="utf-8", newline="\n")
    print("removed missing iStore dependencies:", removed)
    subprocess.run(["make", "prepare-tmpinfo"], check=True)
else:
    print("all iStore LUCI_DEPENDS packages exist")
