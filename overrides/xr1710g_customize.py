#!/usr/bin/env python3
"""Apply the user's XR1710G per-edition customizations to naoki66's seeds.

Run from the checked-out source root (src/) after the feeds are installed.
It edits the two seed files in place and installs the first-boot theme script.
"""
import shutil
import sys
from pathlib import Path

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent

# Router-only removals: "magic internet" proxies and the AC agent (the router
# is the AC controller instead).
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

# Router-only additions from the NSS third-party app list, plus ac-controller
# itself.  Hardware-specific NSS/USB/RAID/eMMC/Docker packages are skipped.
ROUTER_ON = [
    "ac-controller",
    "luci-app-store",
    "luci-lib-taskd",
    "luci-lib-xterm",
    "taskd",
    "luci-app-diskman",
    "luci-app-diskman_INCLUDE_ntfs_3g_utils",
    "luci-app-diskman_INCLUDE_btrfs_progs",
    "luci-app-diskman_INCLUDE_lsblk",
    "luci-app-partexp",
    "ddnsto",
    "luci-app-ddnsto",
    "luci-theme-aurora",
    "luci-app-aurora-config",
    "luci-app-conntrack-top",
    "gecoosac",
    "luci-app-gecoosac",
    "luci-theme-vantage",
    "luci-app-vantage",
    "luci-theme-maofan",
    "luci-app-maofan",
    "maofan-data",
    "maofan-stun",
    "ucode",
    "ucode-mod-fs",
    "ucode-mod-ubus",
    "ucode-mod-uci",
    "luci-app-netspeedtest",
    "luci-app-autoreboot",
    # The seed sets CONFIG_PACKAGE_TAR_XZ=y; luci-app-store depends on
    # !(PACKAGE_TAR_XZ) || PACKAGE_xz-utils, so provide xz-utils.
    "xz-utils",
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

# AP mode stays lean. It already has ac-agent + luci-app-ac-agent; add MaoFan
# (all four packages) and the coreutils-stat that the AP profile checker needs.
AP_ON = [
    "coreutils-stat",
    "luci-theme-maofan",
    "luci-app-maofan",
    "maofan-data",
    "maofan-stun",
    "ucode",
    "ucode-mod-fs",
    "ucode-mod-ubus",
    "ucode-mod-uci",
    "luci-app-airoha-fancontrol",
]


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
    edit_seed(ROOT / "1710.config", on=ROUTER_ON, off=ROUTER_OFF + OLD_PRIVATE)
    edit_seed(ROOT / "1710-ap.config", on=AP_ON, off=OLD_PRIVATE)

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

    # Install the first-boot theme override into the image.
    dst = ROOT / "files/etc/uci-defaults/99-zz-maofan-theme"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE / "uci-defaults/99-zz-maofan-theme", dst)
    dst.chmod(0o755)
    print("installed", dst.relative_to(ROOT))


if __name__ == "__main__":
    main()
