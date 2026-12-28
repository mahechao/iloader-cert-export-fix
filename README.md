# iloader-cert-export-fix (`isideload 1.0.2`) & LiveContainer 存档救援完整指南

> **English summary:** Unofficial Windows x64 fix build of [Star-Trails/iloader-cert-export](https://github.com/Star-Trails/iloader-cert-export) `v1.0.4` (MIT). Only the Rust helper (`iloader-cert-helper.exe`) is modified: `isideload` is upgraded from `=0.5.2` to `=1.0.2`, `CLIENT_INFO`/`USER_AGENT` match **iLoader 2.4.8**, the Anisette server is read dynamically from iLoader's `preferences.json` (`anisetteServer3-1`, defaulting to `https://ani.iloader.app`), `ReadOnlyState` keeps all writes/deletes in memory, and certificate listing uses `list_all_development_certs(&team, None)`. Download prebuilt binaries from [Releases](../../releases) (verify with `SHA256SUMS.txt`). The Go GUI binary (`iloader-cert-export.exe`) is unmodified upstream `v1.0.4`.

---

## 目录

- [一、这个仓库能帮你解决什么问题？](#一这个仓库能帮你解决什么问题)
- [二、先吃定心丸：签名过期不会丢数据（千万别做的事）](#二先吃定心丸签名过期不会丢数据千万别做的事)
- [三、第一阶段：先备份 LiveContainer 游戏和存档](#三第一阶段先备份-livecontainer-游戏和存档)
- [四、第二阶段：用备用 Apple ID 迁移到新 LiveContainer](#四第二阶段用备用-apple-id-迁移到新-livecontainer)
- [五、第三阶段：导出 `.p12` 并开启免 JIT（JIT-Less）模式](#五第三阶段导出-p12-并开启免-jitjit-less模式)
- [六、第四阶段：深度踩坑与故障排查 FAQ](#六第四阶段深度踩坑与故障排查-faq)
- [七、技术改动对比与自行从源码编译](#七技术改动对比与自行从源码编译)
- [八、安全提醒、协议与上游致谢](#八安全提醒协议与上游致谢)

---

## 一、这个仓库能帮你解决什么问题？

如果你遇到了以下任意一种情况，这份指南和工具可以直接帮到你：

1. **Windows 上 AltServer 登录失败 → 主 Apple ID 被锁定 24 小时 → LiveContainer 7 天签名当晚过期**，担心里面的游戏和存档全丢。
2. **用 `iloader-cert-export v1.0.4` 导出 `.p12` 报错**：「无法使用 iLoader 已保存的账户获取证书，请检查网络、受信任设备或在 iLoader 中刷新账户状态」（上游 `isideload 0.5.2` 与旧 Anisette 参数兼容性问题）。
3. **LiveContainer 内置 SideStore 反复登录失败**（`-1001` 超时、`502`、`-1005` 断连、`The data couldn't be read because it isn't in the correct format`），拿不到免 JIT 证书，不想折腾 Mac + Xcode。

---

## 二、先吃定心丸：签名过期不会丢数据（千万别做的事）

- **7 天签名过期 ≠ 数据被清空。** 过期之后只是 LiveContainer 图标点不开，里面的游戏本体和存档依然完好地留在手机沙盒目录中。
- **三件千万不要做的事：**
  1. **不要卸载原来的 LiveContainer。** 一旦删除，iOS 会连同应用数据和存档一起清除。
  2. **不要对着已经锁定的主 Apple ID 反复尝试登录。** 失败次数越多，Apple 的锁定时间越长。解锁请直接去官方 [iforgot.apple.com](https://iforgot.apple.com) 按提示处理。
  3. **不要指望用备用 Apple ID「覆盖刷新」原来的 LiveContainer。** 免费签名工具会自动把 Team ID 后缀拼进 Bundle ID（例如 `com.kdt.livecontainer.<TEAM_ID>`）。换了 Apple ID 签出来的是**另一个独立的 App**，桌面会出现两个 LiveContainer，互相不覆盖，也不会读取对方的数据目录——**但这恰好让我们可以安全地「先备份 → 迁入新版 → 验证无误 → 旧版留底」**。

---

## 三、第一阶段：先备份 LiveContainer 游戏和存档

在折腾任何签名工具之前，先保住数据。

### 方法 A：手机「文件」App 直接打包（适合数据量小）
1. 打开 iPhone 的 **「文件」App → 我的 iPhone → LiveContainer**。
   - 游戏本体在 `Applications/` 下。
   - 存档一般在 `Data/Application/<UUID>/` 下（可用每个目录里的 `LCContainerInfo.plist` 和 `Applications/*.app/LCAppInfo.plist` 核对对应关系）。
2. 长按 `Applications` 与 `Data`（或整个 `LiveContainer` 文件夹）→ **压缩** → 转存到 iCloud 云盘或通过 iTunes 文件共享拷到电脑。

### 方法 B：Windows 电脑通过 USB 直接全量备份（推荐，大体积游戏更稳）

本仓库提供了通用 Python 脚本 [`scripts/lc_backup.py`](./scripts/lc_backup.py) 与 [`scripts/lc_restore.py`](./scripts/lc_restore.py)。

```powershell
# 1. 安装 pymobiledevice3
python -m pip install -U pymobiledevice3

# 2. 手机解锁、亮屏、USB 连接并信任电脑后，查找 LiveContainer 的 Bundle ID
python -m pymobiledevice3 apps list
# 在输出中找到类似 com.kdt.livecontainer.<OLD_TEAM_ID> 的条目

# 3. 执行只读备份（不会修改或删除手机上的任何文件）
python scripts/lc_backup.py com.kdt.livecontainer.<OLD_TEAM_ID> ./lc_backup /Documents /Library
```

#### 为什么不能直接用 `pymobiledevice3 apps pull <bundle_id> /`？
实战踩到的两个必现坑：
1. **符号链接报错中断**：LiveContainer 容器里存在指向 App Bundle 或 `tmp` 的符号链接（如 `/Documents/Tweaks/TweakLoader.dylib`、`/Documents/Data/Application/<UUID>/tmp`），直接递归拉取会报 `AFC status OBJECT_NOT_FOUND` 并中止。
2. **Windows 非法路径字符**：`/Library/SplashBoard/Snapshots/sceneID:...` 含冒号 `:`，在 Windows 上直接创建目录会报 `NotADirectoryError: [WinError 267]`。

`scripts/lc_backup.py` 会**自动跳过符号链接**、**转义 Windows 非法文件名字符**，并在备份根目录生成 `manifest.json`（记录本地相对路径与手机远端路径的映射），方便后续精确还原。

#### 备份范围与局限（重要）
- 可完整备份：`/Documents/Applications/`（内部游戏本体）、`/Documents/Data/`（存档、游戏设置、JSON/plist 等）。
- **无法通过 USB `house_arrest` 导出的内容**：iOS 钥匙串（Keychain，如部分游戏的游客登录态/凭证）和 App Group 共享目录。如果某个游戏在 `Data/Application/<UUID>/` 里是空的，且它支持云存档或账号绑定，务必趁旧版还能打开时先在游戏内做一次绑定/导出。

---

## 四、第二阶段：用备用 Apple ID 迁移到新 LiveContainer

1. 用**备用 Apple ID** 安装一个新的 `LiveContainer`（推荐 [iLoader](https://github.com/nab138/iloader) `2.4.8+`，**登录时务必勾选「保存凭据 / Save credentials」**，这样后面就能直接导出 `.p12`）。
   - 如果弹出 **「开发证书数量已达上限 / Revoke certificate?」**：免费 Apple ID 同时只能持有有限张开发证书。确认被吊销的那台旧电脑/旧工具已不再需要该证书后，同意吊销即可。**这只影响备用 Apple ID，不会影响你主号签名的旧 LiveContainer。**
   - 装好后在 iPhone「设置 → 通用 → VPN 与设备管理」中信任备用账号证书；如提示开启开发者模式，按提示打开。
2. 手机桌面上出现**第二个** LiveContainer 后，找出它的 Bundle ID（例如 `com.kdt.livecontainer.<NEW_TEAM_ID>`），用 USB 推送备份：

```powershell
# 仅写入 /Documents/Applications 与 /Documents/Data，不删除手机文件，不动旧版容器
python scripts/lc_restore.py com.kdt.livecontainer.<NEW_TEAM_ID> ./lc_backup
```

3. 传输完成后，核对两个关键目录是否就位、文件大小是否一致：
   - `/Documents/Applications/` 下的内部 App 文件夹是否齐全；
   - `/Documents/Data/Application/<UUID>/` 下的存档文件字节数是否与备份一致。
4. **验证完之前，不要删旧版 LiveContainer，也不要删电脑上的备份目录。**

---

## 五、第三阶段：导出 `.p12` 并开启免 JIT（JIT-Less）模式

> **为什么需要 `.p12`？**
> LiveContainer 本体虽然能直接装上并打开，但在没有 JIT 调试器的情况下，启动内部游戏必须使用**与 LiveContainer 本体同一 Developer Team ID** 的签名证书动态重签内部 App。主号以前的旧证书 Team ID 不同，**无法**给备用账号签的新 LiveContainer 复用。

### 为什么推荐 `iLoader 2.4.8` + 本仓库修复版 `iloader-cert-export`？
- **不依赖 SideStore 登录**（避开公开 Anisette WebSocket `502`/`-1001` 与旧版 `AltSign` 格式报错）。
- **不需要 Mac 和 Xcode**，纯 Windows x64 本地导出。
- **不创建、不续期、不撤销证书**，只读查询匹配本机 iLoader 私钥的有效证书，不改动 iLoader 的凭据库。

### 完整操作步骤

1. **确认前提**：已用同一 Windows 用户下的 **iLoader `2.4.8+`**（**勾选保存凭据**）给新 LiveContainer 签过至少一次名。
2. **下载并校验**：前往 [Releases](../../releases) 下载 `iloader-cert-export-v1.0.4-isideload1.0.2-windows-amd64.zip`，解压到一个文件夹。
   - **务必保持 `iloader-cert-export.exe` 与 `iloader-cert-helper.exe` 在同一目录**。
   - 可选校验：
     ```powershell
     Get-FileHash iloader-cert-export-v1.0.4-isideload1.0.2-windows-amd64.zip -Algorithm SHA256
     Get-FileHash iloader-cert-helper.exe -Algorithm SHA256
     # 与 Release 中的 SHA256SUMS.txt 对比
     ```
3. **运行导出**：双击 `iloader-cert-export.exe`：
   - 选择 iLoader 已保存的备用 Apple 账户；
   - 设置一个**强密码**（建议 16 位以上，不要复用 Apple ID 密码，且与 `.p12` 分开保存）；
   - 选择保存文件夹，点击 **「开始导出」**；
   - 如果 Apple 要求双重认证，在弹窗中输入 6 位验证码。
4. **若报错 `no_match`（Apple 账户中没有与本机 iLoader 私钥匹配的有效证书）**：
   - **先别慌，这其实是好消息！** 说明 `isideload 1.0.2` 认证已经完全通了，只是你之前可能用 Sideloadly 或 AltServer 签的名，当前活跃证书对应的私钥不在 iLoader 里（或旧私钥对应的证书已被吊销）。
   - **解决方法**：打开 **iLoader**，用同一个备用 Apple ID 对新 LiveContainer **原地重签一次**（同账号重签不会丢已导入的游戏和存档；若达证书上限，吊销掉不再使用的旧证书，让 iLoader 生成新证书）。完成后再点一次「开始导出」即可成功生成 `iloader-certificate.p12`。
5. **将 `.p12` 传到 iPhone**：
   - 可用隔空投送 / iCloud 云盘，或直接用 USB 推入新 LiveContainer 的 `Documents` 目录：
     ```powershell
     python -m pymobiledevice3 apps push com.kdt.livecontainer.<NEW_TEAM_ID> "C:\path\to\iloader-certificate.p12" /Documents/iloader-certificate.p12
     ```
6. **导入 LiveContainer 并验证**：
   - 打开 **新 LiveContainer → Settings（设置）→ Import Certificate（导入证书）**；
   - 选择 `iloader-certificate.p12`，输入第 3 步设置的密码；
   - 点击 **Test JIT-Less Mode（测试免 JIT 模式）**，确认诊断通过；
   - 启动游戏，检查存档是否正常读取！
7. **收尾与日常续签**：
   - 导入成功后，**立即删除手机「文件」App 中的中转 `.p12` 文件**；电脑上的 `.p12` 妥善加密保存或删除（以后随时可以重新导出）。
   - **日常续签周期**：免费账号签名的 LiveContainer 有效期为 **7 天**，每 6～7 天连一次电脑用 **iLoader** 刷新/重签一次即可；**证书本身有效期为 1 年**，只要不撤销，**不需要**每次重新导出或导入免 JIT 证书。

---

## 六、第四阶段：深度踩坑与故障排查 FAQ

### Q1：Windows 版 AltServer `1.8.6` / `1.8.7` 登录报错、把账号搞锁了怎么办？
- 社区已有大量反馈：Windows 版 AltServer `1.8.6+` 存在本地 Anisette 认证异常（常见 `3021` / `Invalid anisette data`），反复尝试会触发 Apple 风控锁号。
- **降级修复思路**：
  1. 卸载 AltServer `1.8.6`/`1.8.7`；
  2. 下载官方 `1.8.4` 安装包（`https://cdn.altstore.io/file/altstore/altserver-windows/1_8_4.msi`）；
  3. **注意 Windows Installer 坑**：卸载 `1.8.7` 后，`C:\Program Files (x86)\AltServer\AltServer.exe` 可能因为 `SharedDllRefCount=2` 残留在磁盘上；直接安装 `1.8.4` 时 MSI 不会用低版本文件覆盖高版本文件（注册表显示 `1.8.04`，但 exe 仍是 `1.8.7.0`！）。可用 `msiexec /a 1_8_4.msi TARGETDIR=<tmp> /qn` 解出 `1.8.4.0` 的文件，再以管理员权限覆盖 `C:\Program Files (x86)\AltServer\` 并删除残留的 `AltServer.exe.Backup`；
  4. 先**备份**再删除 `C:\ProgramData\Apple Computer\iTunes\adi`（需要管理员权限），打开一次 **iTunes** 让它重新生成干净的 `adi` 缓存；
  5. 启动 AltServer `1.8.4` 后**不要点更新提示**。
- **重要**：主号锁定期间绝对不要反复试登，等解锁后再处理旧版 LiveContainer。

### Q2：为什么 LiveContainer 内置的 SideStore 总是登录失败？
逐项排查后的真实原因：
- **`kCFErrorDomainCFNetwork error -1001`（超时）**：Safari 能打开 `https://<server>/v3/client_info` **只代表普通 HTTP 可达**；SideStore 登录真正需要的是 **WebSocket**（`wss://<server>/v3/provisioning_session`）。实测时全部 5 个官方 `*.sidestore.io` / `846969.xyz` 节点 WebSocket 均超时或返回 `502 Bad Gateway`。
- **`-1005`（网络连接丢失）**：手机上的代理 TUN 隧道在登录过程中发生闪断重连，直接掐断认证请求。
- **`The data couldn't be read because it isn't in the correct format`**：
  - 早期可能因为所选 Anisette 节点返回了 `502` HTML 错误页；
  - 即使切换至 WebSocket 返回 `101 Switching Protocols` 的节点（如 `mac-ani.jkcoxson.com`），日志显示 `Provisioning succeeded!`、`Anisette is valid!` 通过后，**紧接着 `AltSign` 发送 `init` 请求仍会触发格式错误**。这说明问题已经不在 Anisette，而在内置 SideStore 使用的 `AltSign` 认证层。
- **结论**：遇到上述情况建议立刻停手避免锁号，直接改用 **`iLoader 2.4.8` + 本仓库修复版 `iloader-cert-export`**。

### Q3：为什么 Sideloadly 一下就能签上，却没法导免 JIT 证书？
- Windows 版 Sideloadly 默认使用 **Local Anisette**，直接调用本机 iTunes/Apple 组件生成验证数据，不依赖公开 Anisette 服务器，因此登录非常顺畅。
- 但 Sideloadly **不会导出 `.p12` 证书**（本地数据目录里只留私钥 `key.pem`，没有证书），且 LiveContainer 官方文档也明确说明 Sideloadly 不支持其原生免 JIT 导入工作流。

### Q4：除了本工具，还有哪些替代方案？
1. **Mac + Xcode（免费，最稳）**：如果有 Mac，用 Xcode 登录同一备用 Apple ID 签任意空项目或 LiveContainer，在「钥匙串访问」里找到对应的 `Apple Development` 证书右键导出 `.p12`。
2. **StikDebug（免费，不需要 `.p12`）**：从 App Store 安装免费的 `StikDebug`，配合电脑生成的 `.mobiledevicepairing` 配对文件，可在手机本地直接为带 `get-task-allow` 权限的 LiveContainer 开启 JIT 启动游戏。
3. **付费证书**：
   - **官方 Apple Developer 个人开发者账号**（¥688/年）：1 年免签、不掉签、最省心；
   - **第三方 UDID 个人证书**：购买前务必确认会提供 `.p12` + 密码 + `.mobileprovision`（只支持网页在线签的无法导入 LiveContainer 免 JIT），且需了解**掉签与设备冷却期风险**；绝对不要买共享企业证书。

---

## 七、技术改动对比与自行从源码编译

### 核心改动表

| 项目 | 上游 `v1.0.4` | 本修复版 (`v1.0.4-isideload1.0.2`) |
|---|---|---|
| `isideload` | `=0.5.2` | **`1.0.2`** |
| `keyring` | `3.6` (`windows-native`) | **`4.2` (`v1`)**（与 iLoader 2.4.8 一致） |
| `rootcause` | `0.12` | **`0.13`** |
| `CLIENT_INFO` | `<Mac15,7> <macOS;27.0;26A5378j> ...` | **`<MacBookPro17,1> <Mac OS X;27.2.1;26B131> ...`**（对齐 iLoader 2.4.8） |
| `USER_AGENT` | `akd/1.0 CFNetwork/811.5.4` | **`akd/1.0 CFNetwork/3896.200.61 Darwin/27.2.0`** |
| Anisette 服务器 | 硬编码 `https://mac-ani.jkcoxson.com` | **动态读取** `%APPDATA%\me.nabdev.iloader\preferences.json` 的 `anisetteServer3-1`（回退至 `https://ani.iloader.app`） |
| `ReadOnlyState` | 丢弃写入，无 `delete` | 纯内存 `Mutex<Option<Vec<u8>>>`，读取 iLoader 现有 anisette 状态，更新/删除仅在内存中发生 |
| 证书查询 | `list_ios_certs(&team)` | **`list_all_development_certs(&team, None)`**（仅只读查询，绝不创建/续期/撤销） |

### 架构说明
`iloader-cert-export.exe`（Go GUI）与 `iloader-cert-helper.exe`（Rust helper）之间通过 `stdin`/`stdout` 的逐行 JSON 协议通信（见 `helper/src/protocol.rs`），GUI 不校验 helper 哈希。因此本次修复**只需要升级并重新编译 `iloader-cert-helper.exe`**，直接替换到 `iloader-cert-export.exe` 同目录即可。

### 从源码编译 `iloader-cert-helper.exe`
环境要求：Windows x64、Rust MSVC 工具链（`1.85+` / 支持 Rust 2024 edition）、Visual Studio 2022 Community 或 Build Tools（C++ 桌面开发 / MSVC 链接器）。

```powershell
cd helper
cargo build --release --locked
```

产物位于 `helper/target/release/iloader-cert-helper.exe`。可做无账号冒烟测试验证链接与协议正常：

```powershell
"{}" | .\target\release\iloader-cert-helper.exe
# 预期输出：{"type":"error","code":"invalid_request"}
```

如需重新编译 Go GUI，请参阅 [`UPSTREAM_README.md`](./UPSTREAM_README.md)。

---

## 八、安全提醒、协议与上游致谢

- **私钥安全**：`.p12` 包含你的 Apple Development 私钥。切勿将 `.p12` 或导出密码分享给他人、上传到网盘公开链接或提交到 Git 仓库。若怀疑泄露，请立即前往 Apple Developer 账户撤销对应证书。
- **凭据隐私**：本工具仅读取本机 iLoader 已保存的凭据，通过进程管道传给 helper，不落盘、不打印日志、不修改 iLoader 存储。
- **协议**：
  - Go GUI 及主仓库源码遵循 MIT 协议（[`LICENSE`](./LICENSE)）；
  - 证书查找与命名逻辑适配自 `black-night-heron/iloader-export`（MIT，[`iloader-export-LICENSE`](./iloader-export-LICENSE) / [`helper/LICENSE`](./helper/LICENSE)）。
- **上游致谢**：
  - [Star-Trails/iloader-cert-export](https://github.com/Star-Trails/iloader-cert-export)
  - [nab138/isideload](https://github.com/nab138/isideload) & [nab138/iloader](https://github.com/nab138/iloader)
  - [LiveContainer/LiveContainer](https://github.com/LiveContainer/LiveContainer)
  - [doronz88/pymobiledevice3](https://github.com/doronz88/pymobiledevice3)
- **免责声明**：本项目与 `Star-Trails`、`nab138`、`LiveContainer`、`SideStore` 或 Apple 无任何隶属关系，仅供个人合法调试与数据救援参考。
