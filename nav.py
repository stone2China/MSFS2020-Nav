import os, sys, json, sqlite3, re, zipfile, shutil, tempfile, subprocess, uuid, threading, queue, hashlib
from pathlib import Path as P
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox as msg, filedialog

local = P(os.environ["LOCALAPPDATA"])
store = local / "Packages/Microsoft.FlightSimulator_8wekyb3d8bbwe"
steam = P(os.environ["APPDATA"]) / "Microsoft Flight Simulator"
home = local / "MSFS2020Nav"
back = home / "Backups"
db = {"Fenix": "imported.db3", "PMDG": "e_dfd_PMDG.s3db", "iniBuilds": "db.s3db"}


def files(k):
    return [db[k]] + ([] if k == "Fenix" else ["cycle.json", "cycle_info.txt"])


def info(p, full=False):
    with __import__("contextlib").closing(
        sqlite3.connect(p.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    ) as c:
        c.execute("pragma trusted_schema=off")
        c.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 8000000)
        t = {
            r[0] for r in c.execute("select name from sqlite_master where type='table'")
        }
        for k, tables, q in [
            (
                "Fenix",
                "Airports Runways TerminalLegs config",
                "select val from config where key='CycleName'",
            ),
            (
                "PMDG",
                "tbl_airports tbl_sids tbl_stars tbl_header",
                "select current_airac from tbl_header",
            ),
            (
                "iniBuilds",
                "tbl_pa_airports tbl_pd_sids tbl_pe_stars tbl_hdr_header",
                "select cycle from tbl_hdr_header",
            ),
        ]:
            if set(tables.split()) <= t:
                v = str(c.execute(q).fetchone()[0])
                if not re.fullmatch(r"\d\d(?:0[1-9]|1[0-4])", v):
                    raise ValueError("周期格式异常")
                if full:
                    for name in tables.split()[:3]:
                        if not c.execute(
                            "select 1 from " + name + " limit 1"
                        ).fetchone():
                            raise ValueError("数据表为空 " + name)
                    if c.execute("pragma quick_check(1)").fetchone() != ("ok",):
                        raise ValueError("数据库完整性检查失败")
                return k, v
    raise ValueError("没有识别到兼容的导航数据库结构")


def scan():
    global rootpath
    rows.clear()
    for cfg, ls in [
        (store / "LocalCache/UserCfg.opt", store / "LocalState/packages"),
        (steam / "UserCfg.opt", steam / "Packages"),
    ]:
        if not cfg.exists():
            continue
        m = re.search(
            r'InstalledPackagesPath\s+"([^"]+)"',
            cfg.read_text("utf-8-sig", errors="replace"),
        )
        if m and (P(m[1]) / "Community").is_dir():
            break
    else:
        raise ValueError(
            "找不到 MSFS 2020 的 UserCfg.opt 或 Community，请先启动游戏完成安装。"
        )
    rootpath = P(m[1])
    packs = {
        d.name.lower(): d
        for folder in ["Community", "Official/OneStore", "Official/Steam"]
        if (rootpath / folder).exists()
        for d in (rootpath / folder).iterdir()
        if d.is_dir() and (d / "manifest.json").is_file()
    }

    def add(label, k, path):
        f = path / db[k]
        if not f.is_file():
            rows.append((label, "—", "未找到已有数据库", None, None))
            return
        try:
            kind, v = info(f)
            if kind != k:
                raise ValueError()
        except Exception:
            rows.append((label, "—", "无法验证原库", None, None))
            return
        status = "可更新"
        try:
            if (path / "cycle.json").exists() and str(
                json.loads((path / "cycle.json").read_text("utf-8-sig"))["cycle"]
            ) != v:
                status = "周期文件与库不符"
        except Exception:
            status = "周期文件异常"
        rows.append((label, v, status, k, path))

    if "fnx-aircraft-320" in packs or "fnx-aircraft-319-321" in packs:
        add(
            "Fenix  A319 / A320 / A321"
            if "fnx-aircraft-319-321" in packs
            else "Fenix  A320",
            "Fenix",
            P(os.environ["ProgramData"]) / "Fenix/Navdata",
        )
    for code, name in [
        ("77er", "777-200ER"),
        ("77l", "777-200LR"),
        ("77f", "777F"),
        ("77w", "777-300ER"),
    ]:
        n = "pmdg-aircraft-" + code
        if n in packs:
            add("PMDG  " + name, "PMDG", ls / n / "work/NavigationData")
        elif (rootpath / n / "manifest.json").exists():
            rows.append(("PMDG  " + name, "—", "包在加载目录外", None, None))
    if "inibuilds-aircraft-a350" in packs:
        add(
            "iniBuilds  A350",
            "iniBuilds",
            ls / "inibuilds-aircraft-a350/work/NavigationData",
        )
    for n, label in [
        ("flybywire-aircraft-a320-neo", "FlyByWire  A32NX"),
        ("kuro_a3neo", "Kuro  A3neo"),
    ]:
        if n in packs:
            rows.append((label, "—", "仅识别", None, None))


rows = []


def prepare(paths, tmp):
    result = {}
    total = 0
    for path in paths:
        if path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path) as z:
                groups = {}
                for a in z.infolist():
                    parent, _, name = (
                        a.filename.replace(chr(92), "/").lower().rpartition("/")
                    )
                    if name in (
                        "imported.db3",
                        "db.s3db",
                        "e_dfd_pmdg.s3db",
                        "cycle.json",
                        "cycle_info.txt",
                    ):
                        g = groups.setdefault(parent, {})
                        if name in g:
                            raise ValueError("ZIP 包内存在重名文件")
                        g[name] = a
                for g in groups.values():
                    for k, n in db.items():
                        if n.lower() not in g:
                            continue
                        if k in result:
                            raise ValueError(
                                k + " 有多个候选数据库，请一次只选一个版本。"
                            )
                        d = tmp / k
                        d.mkdir()
                        for fn in files(k):
                            a = g.get(fn.lower())
                            if not a:
                                continue
                            total += a.file_size
                            if total > 2500000000 or a.file_size > (
                                800000000 if fn == n else 1000000
                            ):
                                raise ValueError("文件过大")
                            with z.open(a) as src, (d / fn).open("wb") as dst:
                                shutil.copyfileobj(src, dst, 1048576)
                        result[k] = d
        else:
            k, v = info(path)
            if k in result:
                raise ValueError("同类型数据库重复")
            d = tmp / k
            d.mkdir()
            shutil.copyfile(path, d / db[k])
            result[k] = d
    if not result:
        raise ValueError(
            "ZIP 中没有 imported.db3、e_dfd_PMDG.s3db 或 db.s3db。请解开外层合集后选择对应 ZIP。"
        )
    for k, d in result.items():
        kind, v = info(d / db[k], True)
        if k != kind:
            raise ValueError("文件名和内部数据库类型不一致")
        for f in files(k)[1:]:
            p = d / f
            if not p.exists():
                continue
            s = p.read_text("utf-8-sig", errors="replace")
            if f.endswith("json"):
                j = json.loads(s)
                if str(j.get("cycle")) != v or (
                    j.get("name") and k.lower() not in str(j["name"]).lower()
                ):
                    raise ValueError(
                        k + " 的 cycle.json 与数据库不匹配，请检查包或单独导入数据库。"
                    )
            elif (
                re.search(r"(?i)AIRAC\s+cycle\s*:\s*(\d{4})", s)
                and re.search(r"(?i)AIRAC\s+cycle\s*:\s*(\d{4})", s)[1] != v
            ):
                raise ValueError("cycle_info.txt 周期冲突")
        result[k] = (d, v)
    return result


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def copy(src, dst):
    t = dst.with_name(".nav-" + uuid.uuid4().hex)
    try:
        shutil.copyfile(src, t)
        if digest(src) != digest(t):
            raise IOError("文件校验失败")
        os.replace(t, dst)
    finally:
        t.unlink(missing_ok=True)


import ctypes as ct


def idle():
    kernel = ct.WinDLL("kernel32", use_last_error=True)

    class Entry(ct.Structure):
        _fields_ = [
            ("size", ct.c_uint),
            ("usage", ct.c_uint),
            ("pid", ct.c_uint),
            ("heap", ct.c_size_t),
            ("fields", ct.c_uint * 5),
            ("name", ct.c_wchar * 260),
        ]

    e = Entry()
    e.size = ct.sizeof(e)
    kernel.CreateToolhelp32Snapshot.restype = ct.c_void_p
    h = ct.c_void_p(kernel.CreateToolhelp32Snapshot(2, 0))
    if h.value == ct.c_void_p(-1).value:
        raise ct.WinError(ct.get_last_error())
    try:
        if not kernel.Process32FirstW(h, ct.byref(e)):
            raise ct.WinError(ct.get_last_error())
        while True:
            if e.name.lower() == "flightsimulator.exe" or e.name.lower().startswith(
                "fenix"
            ):
                raise ValueError("请完全退出 MSFS 和 Fenix 后重试。")
            if not kernel.Process32NextW(h, ct.byref(e)):
                break
    finally:
        kernel.CloseHandle(h)


def commit(plan):
    idle()
    b = back / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    index = []
    changes = []
    for i, (row, src) in enumerate(plan):
        label, v, _, k, path = row
        if info(path / db[k]) != (k, v):
            raise ValueError("原库已改变，请重新扫描")
        if any(
            (path / (db[k] + suffix)).exists()
            for suffix in ["-wal", "-shm", "-journal"]
        ):
            raise ValueError("数据库可能仍在使用，请完全退出相关软件。")
        d = b / str(i)
        d.mkdir(parents=True)
        hashes = {}
        for name in files(k):
            p = path / name
            if p.is_symlink():
                raise ValueError("不支持链接文件")
            if p.exists():
                copy(p, d / name)
                hashes[name] = digest(d / name)
            if p.exists() or (src / name).exists():
                changes.append((p, d / name, src / name))
        index.append([str(path), k, hashes])
    (b / "index.json").write_text(json.dumps(index), "utf8")
    idle()
    done = []
    try:
        for p, old, new in changes:
            if new.exists():
                copy(new, p)
            else:
                p.unlink()
            done.append((p, old))
    except Exception as e:
        bad = []
        for p, old in reversed(done):
            try:
                if old.exists():
                    copy(old, p)
                else:
                    p.unlink(missing_ok=True)
            except Exception:
                bad.append(str(p))
        raise RuntimeError(
            str(e)
            + (
                "\n部分回滚失败：" + str(b) + "\n" + "\n".join(bad)
                if bad
                else "\n没有保留本次更改。"
            )
        )
    return b


def restoreplan(b):
    plan = []
    for i, (path, k, h) in enumerate(json.loads((b / "index.json").read_text("utf8"))):
        r = next((r for r in rows if r[4] == P(path) and r[3] == k and k in db), None)
        if not r:
            raise ValueError("当前机模与备份不匹配")
        d = b / str(i)
        for n in files(k):
            if (digest(d / n) if (d / n).exists() else None) != h.get(n):
                raise ValueError("备份校验失败")
        if info(d / db[k], True)[0] != k:
            raise ValueError("备份类型不匹配")
        plan.append((r, d))
    return plan


if __name__ == "__main__":
    ct.windll.user32.SetProcessDPIAware()
    app = tk.Tk()
    app.title("航图站  |  MSFS 2020 导航数据更新")
    app.configure(bg="#eff4f8")
    font = "Microsoft YaHei UI"
    app.option_add("*Font", (font, 10))
    top = tk.Frame(app, bg="#102c46", padx=24, pady=16)
    top.pack(fill="x")
    tk.Label(
        top,
        text="导航数据更新   /   MSFS 2020",
        font=(font, 17, "bold"),
        fg="white",
        bg="#102c46",
    ).pack(anchor="w")
    loc = tk.StringVar()
    tk.Label(top, textvariable=loc, fg="#98dfe7", bg="#102c46").pack(anchor="w")
    body = tk.Frame(app, bg="#eff4f8", padx=22, pady=16)
    body.pack(fill="both", expand=True)
    sty = ttk.Style()
    sty.theme_use("clam")
    scale = app.winfo_fpixels("1i") / 96
    sty.configure(
        "Treeview",
        font=(font, 10),
        rowheight=int(36 * scale),
        background="white",
        fieldbackground="white",
        foreground="#18354c",
        borderwidth=0,
    )
    sty.configure(
        "Treeview.Heading", font=(font, 10, "bold"), background="#dbe7ef", padding=7
    )
    tree = ttk.Treeview(
        body, columns=("model", "cycle", "status"), show="headings", height=8
    )
    for c, title, w in zip(
        tree["columns"], ["机模 / 共享数据库", "当前 AIRAC", "状态"], [310, 140, 225]
    ):
        tree.heading(c, text=title)
        tree.column(c, width=int(w * scale), anchor="center")
    tree.tag_configure("ok", foreground="#006c67")
    tree.tag_configure("dim", foreground="#68798c")
    tree.pack(fill="both", expand=True)
    status = tk.StringVar()
    tk.Label(
        body, textvariable=status, bg="#eff4f8", fg="#33536a", anchor="w", pady=10
    ).pack(fill="x")
    bar = ttk.Progressbar(body, mode="indeterminate")
    bar.pack(fill="x", pady=(0, 14))
    foot = tk.Frame(body, bg="#eff4f8")
    foot.pack(fill="x")
    busy = False

    def refresh():
        tree.delete(*tree.get_children())
        try:
            scan()
            loc.set(str(rootpath) + "    ·    数据库周期优先")
            for r in rows:
                tree.insert("", "end", values=r[:3], tags=("ok" if r[3] else "dim",))
            status.set(
                "已找到 %d 个可更新数据库。请先退出游戏和 Fenix，再导入 ZIP 或数据库。"
                % sum(bool(r[3]) for r in rows)
            )
        except Exception as e:
            status.set(str(e))

    def run(fn, cb):
        global busy
        busy = True
        for btn in buttons:
            btn.config(state="disabled")
        bar.start(12)
        q = queue.Queue()

        def work():
            try:
                q.put(fn())
            except Exception as e:
                q.put(e)

        def poll():
            global busy
            if q.empty():
                app.after(100, poll)
                return
            val = q.get()
            busy = False
            bar.stop()
            for btn in buttons:
                btn.config(state="normal")
            if isinstance(val, Exception):
                msg.showerror("操作未完成", str(val))
                refresh()
            else:
                cb(val)

        threading.Thread(target=work).start()
        poll()

    def finish(b):
        refresh()
        msg.showinfo(
            "操作完成",
            "已写入并校验文件。原数据备份在\n" + str(b) + "\n\n请启动机模核对 AIRAC。",
        )

    def confirm(plan, restore=False, extra=""):
        if not plan:
            msg.showwarning("没有匹配项", "没有可更新的已安装机模。" + extra)
            refresh()
            return
        lines = []
        for r, d in plan:
            v = info(d / db[r[3]])[1]
            lines.append(
                r[0]
                + "      "
                + r[1]
                + " → "
                + v
                + ("   降级" if v < r[1] else "   同周期" if v == r[1] else "")
            )
            if not restore and any(
                (r[4] / n).exists() and not (d / n).exists() for n in files(r[3])[1:]
            ):
                lines.append("旧周期说明文件将移入备份。")
        if msg.askyesno(
            "恢复备份" if restore else "确认更新",
            "\n".join(lines) + extra + "\n\n将备份后替换以上全部数据库，是否继续？",
            default="no",
        ):
            status.set("正在备份、替换和校验，请勿关闭窗口或启动游戏…")
            run(lambda: commit(plan), finish)
        else:
            refresh()

    def choose():
        global tmp
        paths = filedialog.askopenfilenames(
            title="选择一个或多个导航包",
            initialdir=str(P.home() / "Desktop"),
            filetypes=[("导航数据", "*.zip *.db3 *.s3db")],
        )
        if not paths:
            return
        refresh()
        tmp = tempfile.TemporaryDirectory()
        status.set("正在检查压缩包、数据库结构和 AIRAC…")

        def ready(src):
            missing = set(src) - {r[3] for r in rows}
            confirm(
                [(r, src[r[3]][0]) for r in rows if r[3] in src],
                extra=("\n未匹配：" + "、".join(missing)) if missing else "",
            )

        run(lambda: prepare(list(map(P, paths)), P(tmp.name)), ready)

    def recover():
        if not back.exists():
            msg.showinfo("恢复", "还没有备份。")
            return
        b = filedialog.askdirectory(
            initialdir=str(back), title="选择按日期命名的备份目录"
        )
        if not b:
            return
        if P(b).resolve().parent != back.resolve():
            msg.showwarning("恢复", "请选择 Backups 下的时间戳目录。")
            return
        refresh()
        status.set("正在检查备份…")
        run(lambda: restoreplan(P(b)), lambda plan: confirm(plan, True))

    buttons = []
    for title, cmd in [
        ("导入 ZIP / 数据库", choose),
        ("重新扫描", refresh),
        ("恢复备份", recover),
    ]:
        btn = tk.Button(
            foot,
            text=title,
            command=cmd,
            bg="#00786f" if not buttons else "#dce7ef",
            fg="white" if not buttons else "#173753",
            relief="flat",
            padx=18,
            pady=8,
            cursor="hand2",
        )
        btn.pack(side="right" if not buttons else "left", padx=3)
        buttons.append(btn)
    app.protocol("WM_DELETE_WINDOW", lambda: None if busy else app.destroy())
    refresh()
    if "--smoke" in sys.argv:
        app.after(800, app.destroy)
    app.mainloop()
