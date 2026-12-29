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

3. 其余输入：

   | 输入 | 默认 | 说明 |
   | --- | --- | --- |
   | `source_ref` | `master` | naoki66/ImmortalWrt-for-Gemtek-brightspeed 的分支/标签/commit |
   | `enable_thirdparty` | `yes` | `yes` = 编译并装入第三方插件；`no` = 只编译基础固件（跳过第三方 feed、插件包和 MaoFan 主题） |
   | `strict_thirdparty` | `yes` | 第三方插件缺失时是否在配置阶段直接失败；`no` 时只输出 warning 继续编译 |
   | `extra_packages` | 空 | 额外要选中的包名，空格分隔（如 `jq luci-app-xxx`）；未选中则在配置校验阶段失败 |
   | `publish_release` | `yes` | 编译成功后自动发布一个新 Release；`no` 只保留 Actions 产物 |

4. 产物保留 30 天，包含 `*.itb`、`*manifest`、`*.buildinfo`、`sha256sums` 以及
   `download.log` / `build.log` / `build-verbose.log` / `logs/`。

也可以直接调用 GitHub API 触发：

```bash
gh workflow run xr1710g-immortalwrt.yml \
  -f config_seed=1710.config -f source_ref=master
```

## 编译与插件分层（和 NSS 构建一样分开）

参照 IPQ60XX-NSS 的 `enable_thirdparty` 思路，本构建把“固件基础层”和“第三方插件层”分开：

- **基础固件层（始终启用）**：上游 `1710.config` / `1710-ap.config` 的包，加上 AC 角色
  （路由 `ac-controller`，AP `ac-agent` + `luci-app-ac-agent`）、AP 必需的
  `coreutils-stat`、公开 feed 的硬件功能包 `luci-app-airoha-fancontrol`
  （两种模式都启用）以及路由的 `luci-app-airoha-npu`、`luci-app-netmode`；
  同时移除翻墙代理类、退役的私有 feed 旧包，AP 关闭 `BRIDGER_CLIENT_BRIDGE`。
- **第三方插件层（`enable_thirdparty=yes` 时启用）**：清单独立放在
  `config/thirdparty-router.list` 和 `config/thirdparty-ap.list` 中，
  包括 iStore、DiskMan、partexp、DDNSTO、Aurora、Vantage、MaoFan、conntrack-top、
  gecoosac、netspeedtest、autoreboot、`xz-utils` 等（AP 只有 MaoFan 四件套 + ucode）。
- **`enable_thirdparty=no`**：不追加第三方 feed、不安装第三方插件包，并把插件清单里
  上游种子原本已选的项也设为 `is not set`（例如路由的 `luci-app-wechatpush`、
  `luci-app-autoreboot`）；基础固件自身的依赖仍可能被 Kconfig 自动带入（如 `ucode`）。
  同时不安装 MaoFan 首启主题脚本；基础固件照常完成配置、编译、打包。
- **`strict_thirdparty=yes`（默认）**：`enable_thirdparty=yes` 时，只要任一插件包
  没进 `.config` 就在配置阶段直接失败，避免空跑几个小时；设为 `no` 时降级为
  `::warning::` 并继续编译。
- **`extra_packages`**：无论 `enable_thirdparty` 取值，都会在 defconfig 前追加到
  对应种子并写入 `.config`，defconfig 后逐个确认已选中。

## 两种模式的差异

### 路由模式（1710.config）

- **基础层**：AC 控制器 `ac-controller`（来自 `ac_agent` feed）；
  `luci-app-airoha-fancontrol`、`luci-app-airoha-npu`（状态页）、`luci-app-netmode`。
- **第三方插件层**（`enable_thirdparty=yes`，与 IPQ60XX-NSS 构建的应用清单对齐，
  只取应用、不取 NSS 驱动）：
  - iStore：`luci-app-store`、`luci-lib-taskd`、`luci-lib-xterm`、`taskd`
  - DiskMan：`luci-app-diskman`（含 ntfs3g/btrfs/lsblk 选项）
  - `luci-app-partexp`、`ddnsto` + `luci-app-ddnsto`、`luci-app-wechatpush`
  - Aurora：`luci-theme-aurora` + `luci-app-aurora-config`
  - Vantage：`luci-theme-vantage` + `luci-app-vantage`
  - MaoFan：`luci-theme-maofan`、`luci-app-maofan`、`maofan-data`、`maofan-stun`
  - `luci-app-conntrack-top`、`gecoosac` + `luci-app-gecoosac`
  - `luci-app-netspeedtest`、`luci-app-autoreboot`
  - `xz-utils`（种子开启了 `TAR_XZ`，iStore 依赖它）
- **移除翻墙代理类**：`luci-app-openclash`、`honk`、`luci-app-honk`、
  `v2ray-geoip`、`v2ray-geosite`；EasyTier / ZeroTier / PBR / WireGuard 保留。
- **不启用** AP 的 `ac-agent` / `luci-app-ac-agent`。
- **无 NSS/QCA 驱动**（也不搬 USB/RAID/eMMC/Docker 等硬件相关包）。

### AP 模式（1710-ap.config）

- **基础层**：AC 受管节点 `ac-agent` + `luci-app-ac-agent`（来自上游 AP 种子）、
  `coreutils-stat`、`luci-app-airoha-fancontrol`；保留 `luci-app-mlo` 等 AP 精简配置；
  不包含 `luci-app-airoha-npu`、`luci-app-netmode`（它们会引入路由器服务）。
- **第三方插件层**（`enable_thirdparty=yes`）：只有 MaoFan 主题
  `luci-theme-maofan`、`luci-app-maofan`、`maofan-data`、`maofan-stun`，
  以及 `ucode`、`ucode-mod-fs/ubus/uci`。
- 关闭 `bridger` 的 `BRIDGER_CLIENT_BRIDGE` 选项：该选项默认 `y` 并选中
  `kmod-tun`，而上游 AP 检查明确禁止 `kmod-tun`（上游 AP 种子未覆盖此默认值）。
- 不包含 `ac-controller`。

### MaoFan 主题默认生效

MaoFan 主题包本身只注册主题、不会自动切换。`enable_thirdparty=yes` 时，本仓库在
`files/etc/uci-defaults/` 安装 `99-zz-maofan-theme`，首次启动时把
`luci.themes.Maofan` 设为当前主题，排在 `99-naoki66-ap` 之后，两种模式都生效。
`enable_thirdparty=no` 时不安装这个脚本，保持上游默认主题。

## 上游变更与本仓库的处理

- **Argon 主题**：已通过工作流步骤从 `feeds.conf` 移除 Argon feed，不再构建；
  默认主题为 MaoFan（`enable_thirdparty=yes` 时）。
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

## 最近一次成功构建（2026-12-29）

源码：naoki66 `master` @ `de5254b8`（2026-12-24）；`version.buildinfo`：
`2026-12-28-dbd8559efc-de5254b815`；固件版本 `20261229-de5254b8`。

| 模式 | 状态 | Run | 产物 | 大小 | 固件文件 |
| --- | --- | --- | --- | --- | --- |
| 路由 | ✅ success | [52356509693](https://github.com/ChenLing93/XR1710G/actions/runs/52356509693) | `xr1710g-1710.config-firmware` | 53.3 MiB | `immortalwrt-naoki66-20261229-de5254b8-airoha-an7581-gemtek_xr1710g-squashfs-sysupgrade.itb` |
| AP | ✅ success | [52358685707](https://github.com/ChenLing93/XR1710G/actions/runs/52358685707) | `xr1710g-1710-ap.config-firmware` | 21.2 MiB | `immortalwrt-naoki66-20261229-de5254b8-ap-airoha-an7581-gemtek_xr1710g-squashfs-sysupgrade.itb` |

**已发布 Release**：[xr1710g-20261229-de5254b8](https://github.com/ChenLing93/XR1710G/releases/tag/xr1710g-20261229-de5254b8)
（附件为路由版和 AP 版两个 `sysupgrade.itb`，SHA256 见下）。

- 两个 run 的 `Build Firmware`、`Verify device isolation`、`Check build status`、
  `Upload artifacts` 全部成功；当时未由 CI 自动发布，之后用这两个成功产物补发了
  合并 Release（见上）。
- `sysupgrade.itb` SHA256：路由 `ea024f1dc11dd100ec12bb5ffaf5920eaff5719f01c624c4a0fdb9d86f54887a`，
  AP `e00429a2239300fdb945ae86f94f121994304927dd8cef04c6e3da4652655389`。
- 产物 manifest 复核：路由 457 个包、AP 171 个包；两种模式均无 `kmod-(qca-)?nss*`；
  路由含 `ac-controller`、iStore、DiskMan、Aurora/Vantage/MaoFan、
  `luci-app-wechatpush`、`luci-app-airoha-npu/netmode` 等，不含翻墙代理类与
  `ac-agent`；AP 含 `ac-agent`、`coreutils-stat`、MaoFan，不含 `ac-controller`、
  `luci-app-airoha-npu/netmode` 与翻墙代理类。
- 这两次构建使用插件层拆分之前的 workflow 版本（默认包集合与当前 workflow 的
  `enable_thirdparty=yes` 一致）。当前 workflow 的默认 `yes`、`enable_thirdparty=no`
  （两种模式）以及 `yes + extra_packages=jq` 均已在 CI 通过配置校验阶段验证，
  验证后取消测试跑以避免重复编译。

## 最近自动发布（2026-12-29）

| 模式 | Run | Release | 附件 SHA256 |
| --- | --- | --- | --- |
| 路由 | [52516563809](https://github.com/ChenLing93/XR1710G/actions/runs/52516563809) | [xr1710g-router-20261229-1603](https://github.com/ChenLing93/XR1710G/releases/tag/xr1710g-router-20261229-1603) | `90f05605983bb1b3435548fe8f4cbd14996df7486d24db8a212321cd5b9708fb` |
| AP | [52482048420](https://github.com/ChenLing93/XR1710G/actions/runs/52482048420) | [xr1710g-ap-20261229-1114](https://github.com/ChenLing93/XR1710G/releases/tag/xr1710g-ap-20261229-1114) | `95f3238a70ae2712076cd1152d4ba792836062fd07e7469da1073fad2b7e6170` |

> 路由第一次构建（52482045284）在构建后的隔离检查里，`find '*/linux-*/.config'`
> 会匹配到多个配置（实测还包括 `bpf-headers/linux-6.18.66/.config`）；已限制为只取
> 顶层 kernel 配置并重跑通过，该失败运行已删除。

## 发布 Release（每次编译自动发布，NSS 风格）

参照 IPQ60XX-NSS 的做法：**每次编译成功后自动新建一个 Release**。

- 输入 `publish_release`（默认 `yes`）：`yes` 编译成功后自动发布；`no` 只保留 Actions 产物。
- Tag / Release 标题：`xr1710g-{router|ap}-{UTC日期}-{时分}`，例如
  `xr1710g-router-20261229-0815`；每次编译的 tag 都不同，不会覆盖旧 Release。
- 附件：本次编译的 `*.itb`（`sysupgrade.itb`）。
- Release 说明由 workflow 自动生成（源码与 commit、配置、固件版本、插件开关、
  编译时间），不需要手填。
- 路由版和 AP 版各自发布为独立 Release；同时跑两个模式会生成两个 Release。
- Release 归属本仓库。历史合并发布 `xr1710g-20261229-de5254b8` 保留。

## 校验

工作流在 `make defconfig` 之后会检查：

- 基础固件层（路由/AP 各自的必需包）是否都为 `=y`；
- `enable_thirdparty=yes` 时，第三方插件层是否都为 `=y`（`strict_thirdparty` 决定
  缺失时是失败还是 warning）；`enable_thirdparty=no` 时跳过插件检查；
- `extra_packages` 中每个包是否都为 `=y`；
- 禁止的代理类包（路由）与 `ac-agent`（路由）是否未选中；
- 任何 `kmod-(qca-)?nss*` 或 `kmod-nss*` 是否未选中；
- 上游的 `check-distfeeds`、`check-gemtek-profile-isolation`、`check-ap-profile.sh`
  以及 AP 默认值测试是否通过。

## 仓库文件

- `.github/workflows/xr1710g-immortalwrt.yml`：主构建工作流（由 `make_workflow.py` 从上游工作流适配生成）。
- `config/thirdparty-router.list`、`config/thirdparty-ap.list`：第三方插件清单（独立于基础固件层）。
- `overrides/xr1710g_customize.py`：改写 `1710.config` / `1710-ap.config`
  （支持 `--thirdparty yes|no`、`--extra-packages`）、修补 AP 检查脚本、
  安装 MaoFan 首启主题脚本。
- `overrides/add-thirdparty-plugins.sh`：添加第三方 feed 并安装应用包、修正 iStore 依赖元数据
  （第二参数 `no` 时直接跳过）。
- `overrides/ensure-istore-deps.py`：剔除当前源码树不存在的 iStore 依赖。
- `overrides/patch-maofan.sh`、`overrides/uci-defaults/99-zz-maofan-theme`：MaoFan 修复与默认主题。
- `overrides/100-remove-plugins-page.patch`、`overrides/100-use-repo-patch-dir.patch`：
  适配上游 feed 更新的补丁副本。
