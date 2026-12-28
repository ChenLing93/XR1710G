# XR1710G（Airoha AN7581）ImmortalWrt 独立构建

本仓库只放 GitHub Actions 构建脚本（recipe）。固件源码在构建时从
[naoki66/ImmortalWrt-for-Gemtek-brightspeed](https://github.com/naoki66/ImmortalWrt-for-Gemtek-brightspeed)
检出，不保存在本仓库。

> 适用设备：Gemtek XR1710G（Airoha AN7581，无 Qualcomm NSS 硬件）。
> 本构建**不包含任何 NSS/QCA 驱动**；CI 会用 grep 校验 `.config`，出现
> `CONFIG_PACKAGE_kmod-(qca-)?nss*=y` 直接判失败。

## 如何构建

1. 打开 **Actions** → **Build XR1710G (naoki66 ImmortalWrt)** → **Run workflow**。
2. `config_seed` 选模式：

   | config_seed | 模式 | 构建配置 | 产物 |
   | --- | --- | --- | --- |
   | `1710.config` | 路由模式 | 上游 `1710.config` + 本仓库定制 | `xr1710g-1710.config-firmware` |
   | `1710-ap.config` | AP 模式（AC 受管节点） | 上游 `1710-ap.config` 叠加 | `xr1710g-1710-ap.config-firmware` |

3. 其余输入：`source_ref`（naoki66 源码分支/标签，默认 `master`）、`release_type`
   （默认 `none`，不创建 Release）、`release_notes`。
4. 产物保留 30 天，包含 `*.itb`、`*manifest`、`*.buildinfo`、`sha256sums` 以及
   `download.log` / `build.log` / `build-verbose.log` / `logs/`。

也可以直接调用 GitHub API 触发：

```bash
gh workflow run xr1710g-immortalwrt.yml \
  -f config_seed=1710.config -f source_ref=master -f release_type=none
```

## 两种模式的差异

### 路由模式（1710.config）

- **AC 控制器**：`ac-controller`（来自 `ac_agent` feed）。
- **第三方应用**（与 IPQ60XX-NSS 构建的应用清单对齐，只取应用、不取 NSS 驱动）：
  - iStore：`luci-app-store`、`luci-lib-taskd`、`luci-lib-xterm`、`taskd`
  - DiskMan：`luci-app-diskman`（含 ntfs3g/btrfs/lsblk 选项）
  - `luci-app-partexp`、`ddnsto` + `luci-app-ddnsto`、`luci-app-wechatpush`
  - Aurora：`luci-theme-aurora` + `luci-app-aurora-config`
  - Vantage：`luci-theme-vantage` + `luci-app-vantage`
  - MaoFan：`luci-theme-maofan`、`luci-app-maofan`、`maofan-data`、`maofan-stun`
  - `luci-app-conntrack-top`、`gecoosac` + `luci-app-gecoosac`
  - `luci-app-netspeedtest`、`luci-app-autoreboot`
  - 公开 feed 替换：`luci-app-airoha-fancontrol`、`luci-app-airoha-npu`（状态页）、
    `luci-app-netmode`
  - `xz-utils`（种子开启了 `TAR_XZ`，iStore 依赖它）
- **移除翻墙代理类**：`luci-app-openclash`、`honk`、`luci-app-honk`、
  `v2ray-geoip`、`v2ray-geosite`；EasyTier / ZeroTier / PBR / WireGuard 保留。
- **不启用** AP 的 `ac-agent` / `luci-app-ac-agent`。
- **无 NSS/QCA 驱动**（也不搬 USB/RAID/eMMC/Docker 等硬件相关包）。

### AP 模式（1710-ap.config）

- **AC 受管节点**：`ac-agent` + `luci-app-ac-agent`（来自上游 AP 种子）。
- **MaoFan 主题**：`luci-theme-maofan`、`luci-app-maofan`、`maofan-data`、
  `maofan-stun`，以及 `ucode`、`ucode-mod-fs/ubus/uci`。
- 保留 AP 精简配置：`luci-app-mlo`、`coreutils-stat`、`luci-app-airoha-fancontrol`
  等；禁用 `luci-app-airoha-npu`、`luci-app-netmode`（它们会引入路由器服务）。
- 关闭 `bridger` 的 `BRIDGER_CLIENT_BRIDGE` 选项：该选项默认 `y` 并选中
  `kmod-tun`，而上游 AP 检查明确禁止 `kmod-tun`（上游 AP 种子未覆盖此默认值）。
- 不包含 `ac-controller`。

### MaoFan 主题默认生效

MaoFan 主题包本身只注册主题、不会自动切换。本仓库在 `files/etc/uci-defaults/`
安装 `99-zz-maofan-theme`，首次启动时把 `luci.themes.Maofan` 设为当前主题，
排在 `99-naoki66-ap` 之后，两种模式都生效。

## 上游变更与本仓库的处理

- **Argon 主题**：已通过工作流步骤从 `feeds.conf` 移除 Argon feed，不再构建；
  默认主题统一为 MaoFan。
- **naoki66_app feed**：上游 2026-12-15 起由私有 feed 改为公开的
  `https://github.com/naoki66/luci-app-airoha`。旧包
  `luci-app-naoki66-ota`、`luci-app-naoki66-fancontrol`、`luci-app-naoki66-overview`、
  `luci-app-naoki66-netmode`、`luci-app-naoki66-iptvserver`、`luci-theme-naoki66`、
  `naoki66-proxy-preserve` 已不存在，配置中不再选择；可对应的功能改用公开包
  `luci-app-airoha-fancontrol`（AP/路由均用）、`luci-app-airoha-npu`、
  `luci-app-netmode`（仅路由）。OTA/overview 等无公开来源的旧包已移除。
- 因为上述旧文件消失，`scripts/tests/test-ap-ota.py` 和
  `test-config-policy.js` / `test-version-order.js` 在工作流中按文件存在性跳过；
  `test-ap-config.py`、`test-ap-defaults.sh` 仍然运行。
- 上游少数 feed 包 Makefile 在当前源码树报错（如 kenzo 的
  `luci-app-quickfile/quickfile`、`smartdns`），不会影响本构建选中的包。
- `ac-controller` 在上游 README 中仍标注为开发/测试状态，如遇问题可先只用 AP 模式。

## 校验

工作流在 `make defconfig` 之后会检查：

- 路由/AP 各自需要的包是否都为 `=y`；
- 禁止的代理类包（路由）与 `ac-agent`（路由）是否未选中；
- 任何 `kmod-(qca-)?nss*` 或 `kmod-nss*` 是否未选中；
- 上游的 `check-distfeeds`、`check-gemtek-profile-isolation`、`check-ap-profile.sh`
  以及 AP 默认值测试是否通过。

## 仓库文件

- `.github/workflows/xr1710g-immortalwrt.yml`：主构建工作流（由 `make_workflow.py` 从上游工作流适配生成）。
- `overrides/xr1710g_customize.py`：改写 `1710.config` / `1710-ap.config`、修补 AP 检查脚本、
  安装 MaoFan 首启主题脚本。
- `overrides/add-thirdparty-plugins.sh`：添加第三方 feed 并安装应用包、修正 iStore 依赖元数据。
- `overrides/ensure-istore-deps.py`：剔除当前源码树不存在的 iStore 依赖。
- `overrides/patch-maofan.sh`、`overrides/uci-defaults/99-zz-maofan-theme`：MaoFan 修复与默认主题。
- `overrides/100-remove-plugins-page.patch`、`overrides/100-use-repo-patch-dir.patch`：
  适配上游 feed 更新的补丁副本。
