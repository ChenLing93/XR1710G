#!/usr/bin/env python3
"""Apply the user's XR1710G per-edition customizations to naoki66's seeds.

Run from the checked-out source root (src/) after the feeds are installed.
It edits the two seed files in place; firmware base packages are always
selected, while third-party plugin packages come from config/thirdparty-*.list
and are only added when --thirdparty yes (mirrors the NSS build's
enable_thirdparty split).
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
CONFIG_DIR = HERE.parent / "config"

# Router-only removals: "magic internet" proxies and the AC agent (the router
# is the AC controller instead). These are firmware policy, not plugins.
ROUTER_OFF = [
    "luci-app-openclash",
    "honk",
    "luci-app-honk",
    "v2ray-geoip",
    "v2ray-geosite",
    "ac-agent",
    "luci-app-ac-agent",
    "luci-i18n-ac-agent-zh-cn",
]

# Base router packages (always selected, even with enable_thirdparty=no):
# the AC controller role and the public-feed replacements for the retired
# private-feed hardware apps (/status, netmode, fan control).
ROUTER_BASE_ON = [
    "ac-controller",
    "luci-app-airoha-fancontrol",
    "luci-app-airoha-npu",
    "luci-app-netmode",
]

# naoki66 switched naoki66_app to the public luci-app-airoha feed on
# 2026-12-15; these old private-feed symbols no longer exist. Replace the
# functionality with the public packages shipped by that feed.
OLD_PRIVATE = [
    "luci-app-naoki66-fancontrol",
    "luci-i18n-naoki66-fancontrol-zh-cn",
    "luci-app-naoki66-overview",
    "luci-i18n-naoki66-overview-zh-cn",
    "luci-app-naoki66-ota",
    "luci-app-naoki66-netmode",
    "luci-i18n-naoki66-netmode-zh-cn",
    "luci-app-naoki66-iptvserver",
    "luci-i18n-naoki66-iptvserver-zh-cn",
    "luci-theme-naoki66",
    "naoki66-proxy-preserve",
]

# Base AP packages (always selected). The AP profile checker requires
# coreutils-stat; fan control replaces the retired private-feed app.
AP_BASE_ON = [
    "coreutils-stat",
    "luci-app-airoha-fancontrol",
]

PKG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.+-]*$")


def load_pkg_list(path):
    """Read a package list file: one or more names per line, # comments."""
    out = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if line:
            out.extend(line.split())
    return out


def set_symbol(lines, name, enabled):
    """Replace every assignment/comment for CONFIG_PACKAGE_<name> with one line."""
    prefix = "CONFIG_PACKAGE_" + name
    replacement = prefix + "=y" if enabled else "# " + prefix + " is not set"
    out = []
    seen = False
    for line in lines:
        if line.startswith(prefix + "=") or line == "# " + prefix + " is not set":
            if not seen:
                out.append(replacement)
                seen = True
            continue
        out.append(line)
    if not seen:
        out.append(replacement)
    return out


def edit_seed(path, on=(), off=()):
    lines = path.read_text(encoding="utf-8").splitlines()
    for name in on:
        lines = set_symbol(lines, name, True)
    for name in off:
        lines = set_symbol(lines, name, False)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"customized {path.name}: +{len(on)} -{len(off)}")


def set_plain_symbol(lines, symbol, enabled):
    """Set a non-package boolean symbol such as BRIDGER_CLIENT_BRIDGE."""
    prefix = "CONFIG_" + symbol
    replacement = prefix + "=y" if enabled else "# " + prefix + " is not set"
    out = []
    seen = False
    for line in lines:
        if line.startswith(prefix + "=") or line == "# " + prefix + " is not set":
            if not seen:
                out.append(replacement)
                seen = True
            continue
        out.append(line)
    if not seen:
        out.append(replacement)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--thirdparty", choices=("yes", "no"), default="yes",
                        help="add third-party plugin packages from config/thirdparty-*.list")
    parser.add_argument("--extra-packages", default="",
                        help="extra package names to select (space separated)")
    args = parser.parse_args()

    extra = []
    for p in args.extra_packages.split():
        if not PKG_RE.match(p):
            raise SystemExit(f"invalid extra package name: {p!r}")
        if p not in extra:
            extra.append(p)

    third_router = load_pkg_list(CONFIG_DIR / "thirdparty-router.list")
    third_ap = load_pkg_list(CONFIG_DIR / "thirdparty-ap.list")

    router_on = list(ROUTER_BASE_ON)
    ap_on = list(AP_BASE_ON)
    if args.thirdparty == "yes":
        router_on += third_router
        ap_on += third_ap
    router_on += extra
    ap_on += extra

    # With plugins off, also turn off third-party packages that the upstream
    # seeds selected themselves (e.g. router luci-app-wechatpush /
    # luci-app-autoreboot); explicit extra_packages still win.
    router_off = ROUTER_OFF + OLD_PRIVATE
    ap_off = list(OLD_PRIVATE)
    if args.thirdparty == "no":
        router_off += [p for p in third_router if p not in extra]
        ap_off += [p for p in third_ap if p not in extra]

    edit_seed(ROOT / "1710.config", on=router_on, off=router_off)
    edit_seed(ROOT / "1710-ap.config", on=ap_on, off=ap_off)

    # bridger's BRIDGER_CLIENT_BRIDGE option defaults to y and depends on
    # kmod-tun. The AP profile forbids kmod-tun (upstream AP seed/checker
    # mismatch), so switch the client-bridge feature off for the AP image.
    ap_path = ROOT / "1710-ap.config"
    ap_lines = ap_path.read_text(encoding="utf-8").splitlines()
    ap_lines = set_plain_symbol(ap_lines, "BRIDGER_CLIENT_BRIDGE", False)
    ap_path.write_text("\n".join(ap_lines) + "\n", encoding="utf-8", newline="\n")
    print("disabled BRIDGER_CLIENT_BRIDGE for AP (avoids kmod-tun)")

    # The AP profile checker still names the retired private-feed packages.
    check = ROOT / "scripts/check-ap-profile.sh"
    text = check.read_text(encoding="utf-8")
    text = text.replace("luci-app-naoki66-fancontrol", "luci-app-airoha-fancontrol")
    text = text.replace(" luci-app-naoki66-ota", "")
    text = text.replace(" naoki66-proxy-preserve", "")
    check.write_text(text, encoding="utf-8", newline="\n")
    if "luci-app-airoha-fancontrol" not in text or "luci-app-naoki66-ota" in text:
        raise SystemExit("failed to update check-ap-profile.sh for the public feed")
    print("updated check-ap-profile.sh for public luci-app-airoha feed")

    # Install the first-boot MaoFan theme override into the image only when the
    # MaoFan theme is actually part of that edition's plugin set.
    dst = ROOT / "files/etc/uci-defaults/99-zz-maofan-theme"
    theme_enabled = (
        args.thirdparty == "yes"
        and "luci-theme-maofan" in third_router
        and "luci-theme-maofan" in third_ap
    )
    if theme_enabled:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE / "uci-defaults/99-zz-maofan-theme", dst)
        dst.chmod(0o755)
        print("installed", dst.relative_to(ROOT))
    else:
        if dst.exists():
            dst.unlink()
        print("skipped MaoFan first-boot theme script (no MaoFan theme in plugins)")

    if args.thirdparty == "yes":
        print(f"third-party plugins: yes (router {len(third_router)} / AP {len(third_ap)} packages)")
    else:
        print("third-party plugins: no (base firmware only)")
    if extra:
        print("extra packages:", " ".join(extra))


if __name__ == "__main__":
    main()
