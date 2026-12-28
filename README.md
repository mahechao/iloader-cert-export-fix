# iloader-cert-export-fix (isideload 1.0.2) & LiveContainer 存档救援指南

基于 [Star-Trails/iloader-cert-export](https://github.com/Star-Trails/iloader-cert-export) `v1.0.4`（MIT）改造的非官方修复构建：将 Rust 辅助进程 `iloader-cert-helper.exe` 的 `isideload` 从 `0.5.2` 升级至 **`1.0.2`**，并对齐 **iLoader 2.4.8** 的客户端信息与 Anisette 服务器配置，解决原版导出工具在 Windows 上出现的认证兼容性问题。

同时完整记录了一次真实救援经历：**AltServer 1.8.6/1.8.7 故障导致主 Apple ID 锁定 24 小时、LiveContainer 7 天签名当晚即将过期时，如何零数据丢失完成备份、换号迁移、导入免 JIT（JIT-Less）证书。**

> **免责声明与上游致谢**
> - 本仓库非官方项目，与 `Star-Trails`、`nab138`、`LiveContainer`、`SideStore` 或 Apple 无隶属关系。
> - Go GUI 与原版源码版权归 [Star-Trails/iloader-cert-export](https://github.com/Star-Trails/iloader-cert-export)（MIT，见 [`LICENSE`](./LICENSE) 与 [`UPSTREAM_README.md`](./UPSTREAM_README.md)）。
> - 证书查找与命名逻辑适配自 `black-night-heron/iloader-export`（MIT，见 [`iloader-export-LICENSE`](./iloader-export-LICENSE) 与 [`helper/LICENSE`](./helper/LICENSE)）。
> - Apple 认证、证书拉取与 PKCS#12 打包依赖 [nab138/isideload](https://github.com/nab138/isideload) `1.0.2`（MIT）。
> - 本仓库**仅修改了 Rust helper（`helper/Cargo.toml`、`helper/src/apple.rs`）**，未改动 Go GUI 二进制（`iloader-cert-export.exe` 为上游 `v1.0.4` 原版）。

---

## 一、核心改动对比

原版 `iloader-cert-export v1.0.4` 在 Windows 上使用 `isideload =0.5.2`，且硬编码了旧的客户端信息与 Anisette 节点，在 iLoader 2.4.8 环境中容易触发登录/获取证书失败。

| 项目 | 上游 `v1.0.4` | 本修复版 (`v1.0.4-isideload1.0.2`) |
|---|---|---|
| `isideload` 版本 | `=0.5.2` | **`1.0.2`** |
| `keyring` 版本 | `3.6` (`windows-native`) | **`4.2` (`v1`)**（与 iLoader 2.4.8 一致） |
| `rootcause` 版本 | `0.12` | **`0.13`** |
| `CLIENT_INFO` | `<Mac15,7> <macOS;27.0;26A5378j> ...` | **`<MacBookPro17,1> <Mac OS X;27.2.1;26B131> ...`**（对齐 iLoader 2.4.8） |
| `USER_AGENT` | `akd/1.0 CFNetwork/811.5.4` | **`akd/1.0 CFNetwork/3896.200.61 Darwin/27.2.0`** |
| Anisette 服务器 | 硬编码 `https://mac-ani.jkcoxson.com` | **动态读取** `%APPDATA%\me.nabdev.iloader\preferences.json` 的 `anisetteServer3-1`，缺失时回退至 `https://ani.iloader.app` |
| 状态存储 (`ReadOnlyState`) | 丢弃写入，无 `delete` | 纯内存 `Mutex<Option<Vec<u8>>>`（读取 iLoader 状态作为初始值，所有更新/删除仅在内存发生，**不改动 iLoader 凭据库与文件**） |
| 证书查询 API | `list_ios_certs(&team)` | **`list_all_development_certs(&team, None)`**（匹配 iLoader 2.4.8，仍仅做只读查询，绝不创建/续期/撤销证书） |

---

## 二、快速使用（导出 `.p12` 给 LiveContainer 开启免 JIT）

### 前提条件
- Windows x64。
- 已在同一 Windows 用户下使用 **iLoader**（建议 `2.4.8+`）并**勾选保存凭据**，对你的 LiveContainer 签过至少一次名（确保 Windows 凭据管理器或 `%APPDATA%\me.nabdev.iloader\` 中存在对应的私钥与已保存密码）。

### 操作步骤
1. 前往本仓库 [Releases](../../releases) 下载 `iloader-cert-export-v1.0.4-isideload1.0.2-windows-amd64.zip` 并解压。
   - **务必保持 `iloader-cert-export.exe` 与 `iloader-cert-helper.exe` 在同一目录**。
   - 可使用同 Release 附带的 `SHA256SUMS.txt` 校验文件完整性。
2. 运行 `iloader-cert-export.exe`。
3. 选择 iLoader 已保存的 Apple 账户，设置一个**强密码**（不要复用 Apple ID 密码），选择导出目录，点击「开始导出」。
   - 若 Apple 要求双重认证，按界面提示输入 6 位验证码。
4. 将生成的 `.p12` 传到 iPhone（隔空投送、iCloud、或用 `pymobiledevice3 apps push` 通过 USB 推入 LiveContainer 的 `/Documents/`）。
5. 打开 **LiveContainer → Settings → Import Certificate**，选择 `.p12` 并输入刚才设置的密码。
6. 点击 **Test JIT-Less Mode / JIT-Less Mode Diagnose** 验证通过。

### 常见报错：`no_match`（没有与本机 iLoader 私钥匹配的有效证书）
- **原因**：这通常说明认证已经成功拉到了证书列表，但当前手机上签名的工具是 Sideloadly / AltServer，或者 iLoader 原先私钥对应的证书已被吊销/过期，导致公钥对不上。
- **解决**：用 **iLoader** 对目标 LiveContainer **原地重签一次**（若提示证书上限，吊销掉不再使用的旧证书，让 iLoader 生成并绑定与其私钥匹配的新证书）。同 Apple ID 重签不会丢失已导入的应用和存档。完成后再回到导出工具导出即可。

### 安全提醒
- **导出的 `.p12` 文件包含你的 Apple Development 私钥**，任何人同时拿到 `.p12` 和密码都能以你的团队身份签名应用，直到证书过期或被撤销。
- 请务必使用强密码，并将 `.p12` 文件与密码分开保存。
- 导入 LiveContainer 后，请及时删除手机「文件」App 中的中转 `.p12` 副本。
- **如果导出或登录报错，请先停手排查，不要反复重试，以免触发 Apple ID 安全锁定。**

---

## 三、完整事件与踩坑复盘（存档救援全流程）

如果你也遇到了 **「AltServer 登录失败 → 主 Apple ID 锁定 24 小时 → LiveContainer 7 天签名马上过期」**，可以按以下顺序零损失处理：

### 核心结论
**签名过期不会删除 LiveContainer 里的应用和存档。** 过期只是打不开 App，数据仍留在容器内。**千万不要卸载原 LiveContainer**。

### 第 1 步：用 USB 立即完整备份（趁还能打开或即使已过期）
通过 `pymobiledevice3` 的 `house_arrest` 通道直接从电脑拉取容器数据（本仓库已提供通用脚本 [`scripts/lc_backup.py`](./scripts/lc_backup.py)）：
- 备份 `/Documents/Applications/`（内部游戏/应用本体）与 `/Documents/Data/`（存档与偏好设置）。
- **注意坑点**：直接 `pymobiledevice3 apps pull <bundle_id> /` 可能会因为跟进符号链接（如 `TweakLoader.dylib` / `tmp`）报错中断，或因 Windows 不允许路径含冒号（如 `SplashBoard/Snapshots/sceneID:...`）失败。`scripts/lc_backup.py` 会自动跳过符号链接并转义非法文件名字符，同时生成 `manifest.json` 以便精确还原。
- **局限**：iOS 钥匙串（Keychain）与 App Group 数据无法通过 USB `house_arrest` 导出；若个别应用把登录态或存档存在钥匙串中，需趁旧版还能打开时在应用内导出或绑定云存档。

### 第 2 步：若想马上用，可用备用 Apple ID 迁移到新容器
- 用**另一个 Apple ID** 签一个新的 LiveContainer。由于免费账号会自动附加不同的 Team ID 后缀（如 `com.kdt.livecontainer.<TEAM_ID>`），它与旧版是两个独立 App，**不会覆盖旧版数据**。
- 使用 [`scripts/lc_restore.py`](./scripts/lc_restore.py) 把备份的 `/Documents/Applications/` 和 `/Documents/Data/` 推入新容器。

### 第 3 步：过程中踩过的坑
1. **AltServer `1.8.6+`（Windows）登录问题**：
   - `1.8.6`/`1.8.7` 在 Windows 上容易出现本地 Anisette 认证异常（`3021` / `Invalid anisette data`），反复尝试容易导致主号被锁。
   - 若仍需使用 AltServer，可卸载后退回官方 `1.8.4` 并清理 `%ProgramData%\Apple Computer\iTunes\adi`（清理前先备份），打开一次 iTunes 重新生成缓存后再使用；**主号锁定期间不要再尝试登录主号**。
2. **主号的旧免 JIT 证书无法给小号签名的 LiveContainer 复用**：
   - iOS 会校验 LiveContainer 本体与它动态加载的代码是否属于同一个 Developer Team ID；跨账号证书会被拒绝加载。
3. **Sideloadly 无法直接导出免 JIT `.p12`**：
   - Sideloadly 在 Windows 上默认走本地 iTunes Anisette（非常容易签上本体），但不会在本地导出可供 LiveContainer 使用的 `.p12` 证书。
4. **LiveContainer 内置 SideStore 登录报错（`-1001` / `502` / `-1005` / `The data couldn't be read`）**：
   - Safari 能打开 `/v3/client_info` 不代表登录可用，SideStore 登录真正需要建立 WebSocket（`/v3/provisioning_session`）。
   - 排查日志发现，部分公开 Anisette 节点 WebSocket 返回 `502` 或超时；代理隧道闪断会导致 `-1005`；而即使 `Anisette is valid!` 通过后，旧版内置 SideStore 的 `AltSign` 发送 `init` 请求仍可能返回格式异常错误（`The data couldn't be read`）。

### 第 4 步：最终成功方案
- 使用 **iLoader 2.4.8**（通过 `isideload 1.0.2`，不走 `AltSign`）用备用账号原地重签新 LiveContainer，生成与本机私钥匹配的开发者证书；
- 使用本仓库升级到 **`isideload 1.0.2`** 的 **`iloader-cert-export`** 导出 `.p12`；
- 通过 USB 推入新 LiveContainer，导入证书并输入密码，**Test JIT-Less Mode 通过，存档完整可用**。
- 之后只需每 6～7 天连电脑用 iLoader 续签一次即可（证书本身有效期为 1 年，未撤销则无需重新导入免 JIT 证书）。

---

## 四、USB 备份与还原脚本用法

依赖 Python 3 与 `pymobiledevice3`（`pip install -U pymobiledevice3`）：

```powershell
# 1. 查找设备上的 LiveContainer Bundle ID
python -m pymobiledevice3 apps list

# 2. 完整备份（只读，不会修改设备上的数据）
python scripts/lc_backup.py com.kdt.livecontainer.<OLD_TEAM_ID> ./lc_backup /Documents /Library

# 3. 还原到备用账号新签的 LiveContainer（仅写入 /Documents/Applications 与 /Documents/Data，不删除设备文件）
python scripts/lc_restore.py com.kdt.livecontainer.<NEW_TEAM_ID> ./lc_backup
```

---

## 五、从源码编译 `iloader-cert-helper.exe`

需要：Rust（MSVC 工具链，支持 Rust 2024 edition / `1.85+`）以及 Visual Studio 2022 Build Tools / Community（C++ MSVC 链接器）。

```powershell
cd helper
cargo build --release
```

编译产物位于 `helper/target/release/iloader-cert-helper.exe`。将其替换到 `iloader-cert-export.exe` 同目录即可（Go GUI 与 helper 通过 stdin/stdout JSON 行协议通信，无需重新编译 Go 前端）。

如需重新编译 Go GUI，请参考 [`UPSTREAM_README.md`](./UPSTREAM_README.md)。
