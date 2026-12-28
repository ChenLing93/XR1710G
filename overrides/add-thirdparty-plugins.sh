#!/usr/bin/env bash
# Add the third-party *application* plugin set used by the IPQ60XX-NSS build to
# the XR1710G router firmware.
#
# IMPORTANT: this is only an app/package list. XR1710G is Airoha AN7581 and has
# no Qualcomm NSS; no kmod-qca-nss-* / kmod-nss-* package is selected here.
# Hardware-specific USB/RAID/eMMC/Docker packages are skipped as well.
# Apps mirror the app-level pieces of ChenLing93/IPQ60XX-NSS prepare-feeds.sh.
set -euo pipefail

root="${1:-$PWD}"
enable_thirdparty="${2:-yes}"
cd "$root"
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ "$enable_thirdparty" != "yes" ]; then
  echo "enable_thirdparty=$enable_thirdparty: skip third-party feeds and packages (base firmware only)"
  exit 0
fi

echo "== add third-party feeds (istore / kenzo / gecoo / diskman) =="
# Upstream feeds.conf.default has no trailing newline; without this the first
# appended feed line would be glued to the last existing line and silently
# ignored by ./scripts/feeds.
if [ -f feeds.conf ] && [ -n "$(tail -c 1 feeds.conf)" ]; then
  echo >> feeds.conf
fi
while IFS= read -r line; do
  [ -n "$line" ] || continue
  grep -qxF "$line" feeds.conf || echo "$line" >> feeds.conf
done <<'EOF'
src-git istore https://github.com/linkease/istore;main
src-git kenzo https://github.com/kenzok8/openwrt-packages.git;master
src-git gecoo https://github.com/laipeng668/luci-app-gecoosac.git;main
src-git diskman https://github.com/lisaac/luci-app-diskman.git;master
EOF

./scripts/feeds update istore kenzo gecoo diskman

echo "== install third-party packages already in feeds =="
# iStore runtime deps: try istore feed first, then kenzo (same as NSS build).
./scripts/feeds install -p istore luci-lib-taskd luci-lib-xterm taskd >/tmp/istore-install.log 2>&1 || true
if ! compgen -G "package/feeds/*/luci-lib-taskd" >/dev/null ||
   ! compgen -G "package/feeds/*/luci-lib-xterm" >/dev/null ||
   ! compgen -G "package/feeds/*/taskd" >/dev/null; then
  echo "  istore feed deps incomplete -> fallback to kenzo"
  ./scripts/feeds install -p kenzo luci-lib-taskd luci-lib-xterm taskd >/tmp/istore-install.log 2>&1 || true
fi

for pkg in ddnsto luci-app-ddnsto gecoosac luci-app-gecoosac \
           luci-app-diskman luci-app-partexp luci-app-wechatpush; do
  ./scripts/feeds install "$pkg" >/dev/null 2>&1 || true
done

echo "== clone packages that are not feed-shaped =="
clone_pkg() {
  local repo="$1" dir="$2"
  [ -d "$dir" ] && return 0
  if git clone --depth 1 "$repo" "$dir" >/dev/null 2>&1; then
    echo "  OK $dir"
    return 0
  fi
  echo "  FAILED clone $repo" >&2
  return 1
}

sparse_clone_pkg() {
  local repo="$1" srcpath="$2" dir="$3" tmp
  [ -d "$dir" ] && return 0
  tmp="$(mktemp -d)"
  if git clone --depth 1 --filter=blob:none --sparse "$repo" "$tmp/repo" >/dev/null 2>&1 &&
     git -C "$tmp/repo" sparse-checkout set "$srcpath" >/dev/null 2>&1 &&
     [ -e "$tmp/repo/$srcpath/Makefile" ]; then
    mkdir -p "$(dirname "$dir")"
    cp -a "$tmp/repo/$srcpath" "$dir"
    rm -rf "$tmp"
    echo "  OK $dir"
    return 0
  fi
  rm -rf "$tmp"
  echo "  FAILED sparse clone $repo $srcpath" >&2
  return 1
}

# iStore UI (entity copy; the feed symlink did not survive metadata dump in NSS)
sparse_clone_pkg "https://github.com/istoreos/istore.git" \
  "luci/luci-app-store" "package/luci-app-store"

# Themes / dashboards
clone_pkg "https://github.com/ChenLing93/luci-theme-aurora.git" "package/luci-theme-aurora"
clone_pkg "https://github.com/eamonxg/luci-app-aurora-config.git" "package/luci-app-aurora-config"
sparse_clone_pkg "https://github.com/anothaDev/luci-theme-vantage.git" \
  "luci-theme-vantage" "package/luci-theme-vantage"
sparse_clone_pkg "https://github.com/anothaDev/luci-theme-vantage.git" \
  "luci-app-vantage" "package/luci-app-vantage"
sparse_clone_pkg "https://github.com/huladabang/luci-theme-maofan.git" \
  "packages/luci-theme-maofan" "package/luci-theme-maofan"
sparse_clone_pkg "https://github.com/huladabang/luci-theme-maofan.git" \
  "packages/luci-app-maofan" "package/luci-app-maofan"
sparse_clone_pkg "https://github.com/huladabang/luci-theme-maofan.git" \
  "packages/maofan-data" "package/maofan-data"
sparse_clone_pkg "https://github.com/huladabang/luci-theme-maofan.git" \
  "packages/maofan-stun" "package/maofan-stun"

# netspeedtest (uses homebox + ookla-speedtest)
sparse_clone_pkg "https://github.com/sirpdboy/netspeedtest.git" \
  "luci-app-netspeedtest" "package/luci-app-netspeedtest"
sparse_clone_pkg "https://github.com/sirpdboy/netspeedtest.git" \
  "homebox" "package/homebox"
if compgen -G "package/feeds/*/ookla-speedtest" >/dev/null 2>&1; then
  echo "  feed already provides ookla-speedtest"
else
  sparse_clone_pkg "https://github.com/sirpdboy/netspeedtest.git" \
    "ookla-speedtest" "package/ookla-speedtest"
fi

# Small self-built NSS page (Makefile uses $(TOPDIR)/feeds/luci/luci.mk)
sparse_clone_pkg "https://github.com/ChenLing93/IPQ60XX-NSS.git" \
  "packages/luci-app-conntrack-top" "package/luci-app-conntrack-top"

# This tree has no python3-pkg-resources / python3-email; the NSS build removes
# those two LUCI_DEPENDS entries so luci-app-netspeedtest can still be selected.
sed -i 's/+python3-pkg-resources//g; s/+python3-email//g' \
  package/luci-app-netspeedtest/Makefile

# MaoFan NAT-probe + chmod 0755 fixes (same script as the IPQ build)
bash "$here/patch-maofan.sh" "$root"

echo "== rescan package metadata =="
rm -f tmp/info/.files-packageinfo.mk tmp/info/.files-packageinfo.stamp \
      tmp/info/.scan-packageinfo.stamp tmp/info/.scan-targetinfo.stamp \
      tmp/.packageinfo tmp/.config-package.in 2>/dev/null || true
rc=0
make prepare-tmpinfo || rc=$?
echo "prepare-tmpinfo rc=$rc"
python3 "$here/ensure-istore-deps.py"

echo "== metadata diagnostics =="
ls -l tmp/.packageinfo tmp/.config-package.in 2>&1 || true
wc -l tmp/.packageinfo tmp/.config-package.in 2>&1 || true
grep -Ec '^[[:space:]]*(menu)?config PACKAGE_' tmp/.config-package.in 2>&1 || true
grep -c 'Source-Makefile: .*luci-app-store' tmp/.packageinfo 2>&1 || true
ls -l tmp/info/.scan-packageinfo.stamp tmp/info/.files-packageinfo.stamp 2>&1 || true
find -L package -maxdepth 2 -name Makefile 2>/dev/null | grep -E 'luci-app-store|maofan|luci-theme-aurora' || true

missing=""
for p in luci-app-store luci-lib-taskd luci-lib-xterm taskd \
         luci-app-diskman luci-app-partexp ddnsto luci-app-ddnsto \
         gecoosac luci-app-gecoosac luci-theme-aurora luci-app-aurora-config \
         luci-app-conntrack-top luci-theme-vantage luci-app-vantage \
         luci-theme-maofan luci-app-maofan maofan-data maofan-stun \
         luci-app-netspeedtest luci-app-autoreboot; do
  if ! grep -Eq "^[[:space:]]*(menu)?config PACKAGE_${p}$" tmp/.config-package.in 2>/dev/null; then
    echo "  MISSING metadata for $p" >&2
    missing="$missing $p"
  fi
done
if [ -n "$missing" ]; then
  echo "ERROR: third-party packages missing from metadata:$missing" >&2
  exit 1
fi
echo "Third-party plugin sources + metadata are ready."
