# MSFS2020-Nav

[简体中文](#中文说明) · [English](#english)

[下载 Windows x64 / Download Windows x64](https://github.com/stone2China/MSFS2020-Nav/releases/latest/download/MSFS2020-Nav-v1.0.0-windows-x64.zip)

## 中文说明

点击右上角 **English / 中文** 即可切换界面语言。语言偏好保存在 `%LOCALAPPDATA%\MSFS2020Nav\language.txt`。系统文件选择器和部分系统错误使用 Windows 语言。

Windows 桌面工具，用于更新 Microsoft Flight Simulator 2020 部分第三方机模的本地导航数据库。中文界面，支持批量选择 ZIP、预览 AIRAC 周期、备份和恢复。

**工具不提供导航数据。** 请自行准备有权使用的兼容数据包。仅供模拟飞行使用。

## 下载和使用

1. 在仓库的 **Releases** 下载 `MSFS2020-Nav-v1.0.0-windows-x64.zip`，完整解压。Windows x64 用户无需安装 Python。此版本未签名。
2. 完全退出 MSFS 2020 和 Fenix。双击 `MSFS2020-Nav.exe`，核对扫描结果。
3. 点击 **导入 ZIP / 数据库**。可按 Ctrl 多选不同机模的 ZIP。ZIP 内允许多层文件夹，压缩包套压缩包时请先解开外层。
4. 核对每一行机型和新旧周期。确认后会更新所有匹配项，包括同周期或降级项。无法逐架取消，范围不对时请取消整个操作。
5. 等待写入完成，再启动机模，在 FMC 或 MCDU 核对实际生效的 AIRAC。

## 兼容范围

| 机模 | 识别的 ZIP 内数据库 | 更新范围 |
| --- | --- | --- |
| PMDG 777-200ER、200LR、F、300ER | `e_dfd_PMDG.s3db` | 同一包应用于所有匹配且已初始化的 777 |
| iniBuilds A350 | `db.s3db` | A350 的 NavigationData |
| 旧版 Fenix A319 / A320 / A321 | `imported.db3` | 共用旧版 Navdata 库 |
| FlyByWire A32NX、Kuro A3neo | — | 仅显示机模 |

仅识别预设包名和已有数据库。通过 UserCfg.opt 查找 Store 或 Steam 安装，两个版本均存在时优先 Store。未找到数据库时，先确认机模已安装并至少加载过一次。扫描列表不代表游戏实际加载状态。

新版 Fenix 使用 NavdataDFD 时，请使用机模自带的导入功能。即使工具显示旧库，也可能是残留文件。不要把 A350 的数据库改名覆盖 Fenix。此版本不更新模拟器全局导航数据，不支持 MSFS 2024。

## 备份和恢复

备份保存在 `%LOCALAPPDATA%\MSFS2020Nav\Backups` 的时间戳子目录。点击 **恢复备份**，选中对应时间戳目录，核对机模后确认。恢复前也会备份当前库。备份含本机路径和原始数据库，请勿上传。

- 优先使用完整 ZIP。PMDG 和 A350 仅导入与数据库同目录的周期说明。单独导入数据库时，工具会备份并移除旧周期说明。
- 程序会检查数据库结构、周期及 SQLite 完整性，并对复制文件做 SHA-256 比对。检查无法证明来源可信或机模一定兼容。
- 请预留解压和备份空间。写入异常时会尝试回滚。断电、强制退出或回滚失败时请保留备份，原库已损坏时可能需要手动恢复。不要同时运行多个实例。
- 程序不自动清理备份。只从自己创建的备份恢复。

## 源码运行与构建

推荐 Windows x64、Python 3.14（含 Tkinter）。程序运行只依赖标准库。在仓库根目录使用 PowerShell。

```powershell
python nav.py
python -m unittest discover -s tests -v
```

使用独立虚拟环境构建单文件 EXE。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-build.txt
.\build.ps1
```

构建脚本先运行测试，再输出 `dist/MSFS2020-Nav.exe` 及其 SHA-256。测试只使用合成数据。GitHub Actions 工作流在 Windows 上执行同样的测试和构建，生成 EXE 构建产物，不会自动发布 Release。

## 发布与反馈

版本说明见 [CHANGELOG.md](CHANGELOG.md)。提交问题时请注明机模版本、游戏发行渠道、包内文件名及错误提示。请隐藏个人路径，不要附带导航数据库、备份或授权信息。

本项目为独立工具，与机模厂商及导航数据供应商无隶属关系。第三方组件声明见 `notices/`。

## English

MSFS2020-Nav is a portable Windows utility for updating local navigation databases for selected Microsoft Flight Simulator 2020 aircraft. It includes no AIRAC data. Use trusted packages you have permission to use. For flight simulation only.

### Getting started

1. Download **MSFS2020-Nav-v1.0.0-windows-x64.zip** from Releases and extract it. The unsigned executable runs without Python.
2. Close MSFS and Fenix. Start **MSFS2020-Nav.exe**. Click **English** in the upper right to switch languages. The app saves your preference in `%LOCALAPPDATA%\MSFS2020Nav\language.txt`. Windows controls and system errors may use the OS language.
3. Review the detected aircraft and choose **Import ZIP / database**. Ctrl-select packages for different aircraft. Subfolders are supported. Unpack nested ZIP archives first.
4. Verify every aircraft and cycle. Confirmation replaces **all** matched databases, including same-cycle updates and downgrades. Cancel if the list is incorrect.
5. Wait for verification to finish before starting the simulator. Check the active AIRAC in the FMC or MCDU.

### Compatibility

| Aircraft | Expected database | Scope |
| --- | --- | --- |
| PMDG 777-200ER, 200LR, F, 300ER | `e_dfd_PMDG.s3db` | All matching initialized 777s |
| iniBuilds A350 | `db.s3db` | A350 NavigationData |
| Legacy Fenix A319 / A320 / A321 | `imported.db3` | Shared legacy database |
| FlyByWire A32NX, Kuro A3neo | — | Detection only |

The scanner reads UserCfg.opt, preferring Store over Steam. It recognizes specific package names and requires existing databases. Load the aircraft at least once. Detection does not prove the simulator is using that database. Newer Fenix versions using NavdataDFD require the aircraft's own importer. Never rename an A350 database for Fenix. Global simulator data and MSFS 2024 are unsupported.

### Recovery and verification

Choose **Restore backup** and select a timestamped directory under `%LOCALAPPDATA%\MSFS2020Nav\Backups`. Restoring also creates a backup. Backups contain local paths and licensed data. Keep them private and manage disk space manually.

Prefer complete ZIPs. PMDG and A350 cycle metadata must be next to the database. Importing a standalone database removes stale metadata after backup. The app checks database structure, cycle, SQLite integrity and SHA-256 during copying. These checks cannot establish authenticity or aircraft compatibility.

Allow room for extraction and backups. Run one instance at a time. The app attempts rollback on write errors. After power loss, forced termination or failed rollback, keep your backups. A damaged installation may require manual recovery.

### Development

Use Windows x64 with Python 3.14 and Tkinter. Run `python nav.py` from the project root. For an executable, create a virtual environment, install `requirements-build.txt` and run `./build.ps1` in PowerShell. The script runs synthetic tests before packaging `dist/MSFS2020-Nav.exe`. The Windows workflow builds an artifact without publishing a release.

Include aircraft version, simulator distribution, package filenames and redacted errors in bug reports. Never upload databases, backups or credentials. This independent project is unaffiliated with aircraft or data vendors. See `notices/` for third-party notices.
