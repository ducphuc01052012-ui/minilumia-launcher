#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Minilumia Client - launcher Minecraft nhẹ cho PvP sinh tồn / máy yếu.

- Tự tải phiên bản Minecraft (1.21.11, 1.21.8, 1.9.4 hoặc bất kỳ bản nào khác)
- Tự tải Java đúng phiên bản (Adoptium), Fabric và bộ mod tăng FPS (Modrinth)
- Preset đồ họa (tốc độ tối đa / cân bằng / đẹp), chỉnh RAM, danh sách mod bật/tắt
- Mọi thứ nằm trong thư mục: %APPDATA%\\minilumia-client
Chỉ cần Python 3.8+ (có kèm tkinter). Không cần thư viện ngoài.
"""
import os
import sys
import re
import json
import time
import io
import uuid
import base64
import gzip
import queue
import shutil
import hashlib
import zipfile
import platform
import threading
import subprocess
import webbrowser
import urllib.request
import urllib.parse
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

try:
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog
except ImportError:  # chỉ UI bị ảnh hưởng
    tk = None

APP_NAME = "ST_minilumia Client"
APP_VERSION = "1.3"
IS_WIN = os.name == "nt"

# ----------------------------------------------------------------------------
# Thư mục
# ----------------------------------------------------------------------------
def default_root():
    if IS_WIN:
        base = os.environ.get("APPDATA", os.path.expanduser("~"))
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.path.expanduser("~")
    return os.path.join(base, "ST_minilumia-client")


ROOT = default_root()
_OLD_ROOT = os.path.join(os.path.dirname(ROOT), "minilumia-client")
if os.path.isdir(_OLD_ROOT) and not os.path.exists(ROOT):
    try:
        os.rename(_OLD_ROOT, ROOT)  # giữ lại dữ liệu đã tải của bản cũ, khỏi tải lại
    except OSError:
        pass
VERSIONS = os.path.join(ROOT, "versions")
LIBS = os.path.join(ROOT, "libraries")
ASSETS = os.path.join(ROOT, "assets")
RUNTIME = os.path.join(ROOT, "runtime")
INSTANCES = os.path.join(ROOT, "instances")
CONFIG_PATH = os.path.join(ROOT, "config.json")

# ----------------------------------------------------------------------------
# Cấu hình mặc định
# ----------------------------------------------------------------------------
QUICK_VERSIONS = ["1.21.11", "1.21.8", "1.8.9", "1.9.4"]

# (slug Modrinth, tên, mô tả, bật mặc định)
MODS = [
    ("sodium", "Sodium", "Engine vẽ hình nhanh gấp nhiều lần - quan trọng nhất cho FPS", True),
    ("lithium", "Lithium", "Tối ưu logic game, giảm lag server nội bộ", True),
    ("ferrite-core", "FerriteCore", "Giảm lượng RAM sử dụng", True),
    ("modernfix", "ModernFix", "Giảm RAM, vào game nhanh hơn", True),
    ("entityculling", "Entity Culling", "Không vẽ quái/entity bị che khuất", True),
    ("moreculling", "More Culling", "Cắt bớt mặt khối không cần vẽ", True),
    ("immediatelyfast", "ImmediatelyFast", "Tối ưu vẽ HUD, chữ, chat", True),
    ("sodium-extra", "Sodium Extra", "Thêm tuỳ chọn giảm đồ hoạ (mây, mưa, hạt...)", True),
    ("reeses-sodium-options", "Reese's Sodium Options", "Menu đồ hoạ gọn, dễ chỉnh", True),
    ("krypton", "Krypton", "Tối ưu mạng, ổn định ping khi PvP", True),
    ("dynamic-fps", "Dynamic FPS", "Hạ FPS khi thu nhỏ cửa sổ", True),
    ("badoptimizations", "BadOptimizations", "Tối ưu nhỏ giúp tăng FPS", True),
    ("hud-plus", "HUD+ (giống Lunar)", "FPS, CPS, phím bấm, giáp, hiệu ứng thuốc... Nhấn Right Shift trong game để chỉnh", True),
    ("pvptweak", "PvPTweak", "CPS, độ bền giáp, tâm ngắm, âm thanh (còn mới, tuỳ chọn)", False),
    ("modmenu", "Mod Menu", "Danh sách mod + cấu hình ngay trong game", True),
    ("zoomify", "Zoomify", "Phím zoom như OptiFine/Lunar (cần thêm Kotlin, hơi nặng)", False),
]
FABRIC_API = "fabric-api"
# tên/ID dự phòng nếu slug trên Modrinth không khớp
ALIASES = {"hud-plus": ["EqwpK4rm", "hud+"]}

PRESETS = {
    "Minilumia PvP": {
        "renderDistance": "8", "simulationDistance": "5", "maxFps": "260", "enableVsync": "false",
        "particles": "1", "entityShadows": "false", "mipmapLevels": "0", "biomeBlendRadius": "0",
        "bobView": "false", "entityDistanceScaling": "1.0", "guiScale": "2", "rawMouseInput": "true",
        "autoJump": "false", "fovEffectScale": "0.0", "screenEffectScale": "0.0",
        "damageTiltStrength": "0.0", "gamma": "1.0",
    },
    "Tốc độ tối đa (200-300 FPS)": {
        "renderDistance": "6", "simulationDistance": "5", "maxFps": "260",
        "enableVsync": "false", "particles": "2", "entityShadows": "false",
        "mipmapLevels": "0", "biomeBlendRadius": "0", "bobView": "false",
        "entityDistanceScaling": "0.75", "guiScale": "2",
    },
    "Cân bằng": {
        "renderDistance": "10", "simulationDistance": "8", "maxFps": "260",
        "enableVsync": "false", "particles": "1", "entityShadows": "false",
        "mipmapLevels": "2", "biomeBlendRadius": "1", "bobView": "true",
        "entityDistanceScaling": "1.0", "guiScale": "2",
    },
    "Đẹp (máy mạnh)": {
        "renderDistance": "14", "simulationDistance": "10", "maxFps": "260",
        "enableVsync": "false", "particles": "0", "entityShadows": "true",
        "mipmapLevels": "4", "biomeBlendRadius": "3", "bobView": "true",
        "entityDistanceScaling": "1.0", "guiScale": "2",
    },
}
LEGACY_EXTRA = {"fancyGraphics": "false", "ao": "0", "useVbo": "true"}

DEFAULT_JVM = (
    "-XX:+UnlockExperimentalVMOptions -XX:+UseG1GC -XX:MaxGCPauseMillis=50 -XX:G1NewSizePercent=30 "
    "-XX:G1MaxNewSizePercent=40 -XX:G1HeapRegionSize=8M -XX:G1ReservePercent=20 "
    "-XX:+DisableExplicitGC -XX:+ParallelRefProcEnabled -XX:+UseStringDeduplication"
)


def total_ram_mb():
    try:
        if IS_WIN:
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            s = MS()
            s.dwLength = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
            return int(s.ullTotalPhys // 1048576)
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") // 1048576
    except Exception:
        return 4096


def default_ram():
    ram = int(total_ram_mb() * 0.4)
    ram = max(1536, min(4096, ram))
    return ram // 256 * 256


def default_cfg():
    return {
        "username": "Player",
        "ram_mb": default_ram(),
        "version": QUICK_VERSIONS[0],
        "preset": list(PRESETS)[0],
        "fabric": True,
        "mods": {m[0]: m[3] for m in MODS},
        "jvm_extra": DEFAULT_JVM,
        "use_ms": False,
        "ms_client_id": "",
        "ms_refresh": "",
        "ms_name": "",
        "show_snapshots": False,
        "hud_repo": "",
        "use_client": True,
        "extra_mods": [],
        "extra_names": {},
        "applied": {},
        "cape_file": "",
        "skin_slim": False,
        "cape_choice": None,
        "capes_cache": [],
    }


def load_cfg():
    cfg = default_cfg()
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            saved = json.load(f)
        mods = cfg["mods"]
        mods.update(saved.get("mods", {}))
        cfg.update(saved)
        cfg["mods"] = mods
    except Exception:
        pass
    return cfg


def save_cfg(cfg):
    os.makedirs(ROOT, exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


# ----------------------------------------------------------------------------
# HTTP / tải file
# ----------------------------------------------------------------------------
UA = {"User-Agent": "MinilumiaClient/" + APP_VERSION}


def http_get(url, data=None, headers=None, timeout=30, method=None):
    h = dict(UA)
    if data is None and method is None:
        h["Accept-Encoding"] = "gzip"  # JSON nhỏ đi nhiều lần, tải nhanh hơn
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        return raw


def get_json(url, **kw):
    return json.loads(http_get(url, **kw).decode("utf-8"))


def post_json(url, payload, headers=None):
    h = {"Content-Type": "application/json", "Accept": "application/json"}
    h.update(headers or {})
    return json.loads(http_get(url, data=json.dumps(payload).encode(), headers=h).decode("utf-8"))


def post_form(url, form):
    data = urllib.parse.urlencode(form).encode()
    try:
        raw = http_get(url, data=data, headers={"Content-Type": "application/x-www-form-urlencoded"})
    except urllib.error.HTTPError as e:
        raw = e.read()
    return json.loads(raw.decode("utf-8"))


def sha1_of(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url, dest, sha1=None, retries=3):
    if os.path.exists(dest) and (sha1 is None or sha1_of(dest) == sha1):
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    last = None
    for _ in range(retries):
        try:
            tmp = dest + ".part"
            req = urllib.request.Request(url, headers=dict(UA))
            with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            if sha1 and sha1_of(tmp) != sha1:
                raise IOError("sai mã sha1")
            os.replace(tmp, dest)
            return
        except Exception as e:  # noqa
            last = e
            time.sleep(1)
    raise RuntimeError("Tải thất bại %s: %s" % (url, last))


def download_many(jobs, ctx, label):
    uniq = {}
    for url, path, sha1 in jobs:
        uniq[path] = (url, path, sha1)
    todo = []
    for url, path, sha1 in uniq.values():
        if not os.path.exists(path) or (sha1 and sha1_of(path) != sha1):
            todo.append((url, path, sha1))
    total = len(todo)
    if not total:
        return
    ctx.log("%s: %d tệp" % (label, total))
    done = 0
    with ThreadPoolExecutor(max_workers=16) as ex:
        futs = [ex.submit(download, u, p, s) for u, p, s in todo]
        for f in as_completed(futs):
            f.result()
            done += 1
            ctx.progress(done, total, label)


# ----------------------------------------------------------------------------
# Phiên bản Minecraft
# ----------------------------------------------------------------------------
MANIFEST_URL = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
_manifest = None


def get_manifest():
    global _manifest
    if _manifest:
        return _manifest
    cache = os.path.join(ROOT, "version_manifest.json")
    try:  # còn mới (dưới 1 giờ) thì khỏi gọi mạng
        if os.path.exists(cache) and time.time() - os.path.getmtime(cache) < 3600:
            with open(cache, encoding="utf-8") as f:
                _manifest = json.load(f)
            return _manifest
    except Exception:
        _manifest = None
    try:
        _manifest = get_json(MANIFEST_URL)
        os.makedirs(ROOT, exist_ok=True)
        with open(cache, "w", encoding="utf-8") as f:
            json.dump(_manifest, f)
    except Exception:
        if os.path.exists(cache):
            with open(cache, encoding="utf-8") as f:
                _manifest = json.load(f)
        else:
            raise
    return _manifest


def minor(mc):
    m = re.match(r"^1\.(\d+)", mc)
    return int(m.group(1)) if m else None


def is_old(mc):
    m = minor(mc)
    return m is not None and m < 14


def supports_fabric(mc):
    m = minor(mc)
    return m is None or m >= 3  # trước 1.14 dùng Legacy Fabric


def is_legacy(mc):
    m = minor(mc)
    return m is not None and m < 13


def os_name():
    if IS_WIN:
        return "windows"
    return "osx" if sys.platform == "darwin" else "linux"


def is_arm():
    return platform.machine().lower() in ("arm64", "aarch64")


def is_32bit():
    return not sys.maxsize > 2 ** 32


def rule_ok(rules):
    if not rules:
        return True
    allowed = False
    for r in rules:
        match = True
        if "features" in r:
            match = False
        osr = r.get("os")
        if osr:
            if "name" in osr and osr["name"] != os_name():
                match = False
            if "arch" in osr:
                a = osr["arch"]
                if a == "x86":
                    match = match and is_32bit()
                elif a in ("arm64", "aarch64"):
                    match = match and is_arm()
                else:
                    match = False
        if match:
            allowed = r.get("action") == "allow"
    return allowed


def maven_path(name):
    parts = name.split(":")
    ext = "jar"
    if "@" in parts[-1]:
        parts[-1], ext = parts[-1].split("@")
    g, a, v = parts[0], parts[1], parts[2]
    cls = parts[3] if len(parts) > 3 else None
    fn = "%s-%s%s.%s" % (a, v, ("-" + cls) if cls else "", ext)
    return "%s/%s/%s/%s" % (g.replace(".", "/"), a, v, fn)


def lib_key(name):
    p = name.split(":")
    return ":".join([p[0], p[1]] + p[3:4])


def resolve_libs(vjson):
    jobs, cp, natives, seen = [], [], [], set()
    for lib in vjson.get("libraries", []):
        if not rule_ok(lib.get("rules")):
            continue
        name = lib["name"]
        key = lib_key(name)
        dl = lib.get("downloads")
        if "natives" in lib:
            cls = lib["natives"].get(os_name())
            if cls:
                cls = cls.replace("${arch}", "32" if is_32bit() else "64")
                art = ((dl or {}).get("classifiers") or {}).get(cls)
                if art:
                    path = os.path.join(LIBS, *art["path"].split("/"))
                    jobs.append((art["url"], path, art.get("sha1")))
                    natives.append((path, (lib.get("extract") or {}).get("exclude", [])))
        if dl and dl.get("artifact"):
            if key in seen:
                continue
            a = dl["artifact"]
            path = os.path.join(LIBS, *a["path"].split("/"))
            jobs.append((a["url"], path, a.get("sha1")))
            seen.add(key)
            cp.append(path)
        elif not dl:  # kiểu maven (Fabric)
            if key in seen:
                continue
            p = maven_path(name)
            base = lib.get("url", "https://libraries.minecraft.net/")
            path = os.path.join(LIBS, *p.split("/"))
            jobs.append((base.rstrip("/") + "/" + p, path, None))
            seen.add(key)
            cp.append(path)
    return jobs, cp, natives


def extract_natives(natives, ndir):
    os.makedirs(ndir, exist_ok=True)
    for path, excl in natives:
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.endswith("/") or any(n.startswith(e) for e in excl):
                    continue
                z.extract(n, ndir)


def install_assets(vjson, ctx):
    ai = vjson["assetIndex"]
    idx_path = os.path.join(ASSETS, "indexes", ai["id"] + ".json")
    download(ai["url"], idx_path, ai.get("sha1"))
    with open(idx_path, encoding="utf-8") as f:
        idx = json.load(f)
    jobs = []
    for o in idx["objects"].values():
        h = o["hash"]
        jobs.append(("https://resources.download.minecraft.net/%s/%s" % (h[:2], h),
                     os.path.join(ASSETS, "objects", h[:2], h), None))
    download_many(jobs, ctx, "Tài nguyên (âm thanh, ngôn ngữ)")


def fabric_profile(mc, ctx):
    meta = "https://meta.%s.net/v2/versions/loader/" % ("legacyfabric" if is_old(mc) else "fabricmc")
    loaders = get_json(meta + mc)
    if not loaders:
        raise RuntimeError("Fabric chưa hỗ trợ phiên bản %s" % mc)
    stable = [l for l in loaders if l["loader"].get("stable")] or loaders
    lv = stable[0]["loader"]["version"]
    ctx.log("Fabric Loader %s" % lv)
    return get_json(meta + "%s/%s/profile/json" % (mc, lv))


def merge_fabric(base, prof):
    m = json.loads(json.dumps(base))
    m["libraries"] = prof.get("libraries", []) + base.get("libraries", [])
    m["mainClass"] = prof["mainClass"]
    ba, pa = base.get("arguments", {}), prof.get("arguments", {})
    if "arguments" not in base:  # bản cũ như 1.8.9 dùng minecraftArguments
        return m
    m["arguments"] = {
        "game": ba.get("game", []) + pa.get("game", []),
        "jvm": ba.get("jvm", []) + pa.get("jvm", []),
    }
    return m


CACHE_DAYS = 7  # quá hạn thì kiểm tra lại Fabric/thư viện một lần


def prepared_path(mc, fabric):
    return os.path.join(VERSIONS, mc, "prepared-%s.json" % ("fabric" if fabric else "vanilla"))


def load_prepared(mc, fabric):
    """Đọc kết quả chuẩn bị lần trước. Chỉ dùng nếu mọi tệp vẫn còn đủ trên đĩa."""
    try:
        with open(prepared_path(mc, fabric), encoding="utf-8") as f:
            d = json.load(f)
        idx = os.path.join(ASSETS, "indexes", d["vjson"]["assetIndex"]["id"] + ".json")
        if (d.get("ok") and os.path.isdir(d["ndir"]) and os.path.exists(idx)
                and all(os.path.exists(x) for x in d["cp"])):
            d["age"] = time.time() - d.get("t", 0)
            return d
    except Exception:
        pass
    return None


def clear_caches():
    """Xoá bộ nhớ đệm khởi động -> lần chạy tới kiểm tra lại toàn bộ tệp."""
    for base in (VERSIONS, INSTANCES, os.path.join(ROOT, "ghmods")):
        for r, _, fs in os.walk(base):
            for n in fs:
                if n.startswith("prepared-") or n in ("minilumia-mods.meta.json", "checked"):
                    try:
                        os.remove(os.path.join(r, n))
                    except OSError:
                        pass
    try:
        os.remove(os.path.join(ROOT, "version_manifest.json"))
    except OSError:
        pass


def prepare(mc, use_fabric, ctx, java_hook=None):
    cached = load_prepared(mc, use_fabric)
    if cached and cached["age"] < CACHE_DAYS * 86400:
        ctx.log("Minecraft %s đã sẵn sàng - khởi động nhanh." % mc)
        if java_hook:
            java_hook((cached["vjson"].get("javaVersion") or {}).get("majorVersion", 8))
        return cached["vjson"], cached["cp"], cached["ndir"], cached["jar"]
    try:
        return _prepare_full(mc, use_fabric, ctx, java_hook)
    except Exception as e:  # noqa
        if not cached:
            raise
        ctx.log("Không cập nhật được (%s), dùng bản đã lưu." % e)
        if java_hook:
            java_hook((cached["vjson"].get("javaVersion") or {}).get("majorVersion", 8))
        return cached["vjson"], cached["cp"], cached["ndir"], cached["jar"]


def _prepare_full(mc, use_fabric, ctx, java_hook):
    vdir = os.path.join(VERSIONS, mc)
    jpath = os.path.join(vdir, mc + ".json")
    try:
        entry = next((v for v in get_manifest()["versions"] if v["id"] == mc), None)
        if entry:
            download(entry["url"], jpath, entry.get("sha1"))
    except Exception as e:  # noqa
        ctx.log("Không lấy được danh sách phiên bản (%s), dùng bản đã lưu." % e)
    if not os.path.exists(jpath):
        raise RuntimeError("Không tìm thấy phiên bản %s" % mc)
    with open(jpath, encoding="utf-8") as f:
        base = json.load(f)
    if java_hook:  # tải Java song song với thư viện/tài nguyên
        java_hook((base.get("javaVersion") or {}).get("majorVersion", 8))

    cj = base["downloads"]["client"]
    jar = os.path.join(vdir, mc + ".jar")
    ctx.log("Tải Minecraft %s..." % mc)
    download(cj["url"], jar, cj.get("sha1"))

    vjson = base
    if use_fabric:
        vjson = merge_fabric(base, fabric_profile(mc, ctx))

    jobs, cp, natives = resolve_libs(vjson)
    download_many(jobs, ctx, "Thư viện")
    ndir = os.path.join(vdir, "natives")
    extract_natives(natives, ndir)
    install_assets(vjson, ctx)
    result = (vjson, cp + [jar], ndir, jar)
    try:
        with open(prepared_path(mc, use_fabric), "w", encoding="utf-8") as f:
            json.dump({"ok": True, "t": time.time(), "vjson": vjson, "cp": cp + [jar],
                       "ndir": ndir, "jar": jar}, f)
    except OSError:
        pass
    return result


# ----------------------------------------------------------------------------
# Java
# ----------------------------------------------------------------------------
def find_exe(d, exe):
    for r, _, fs in os.walk(d):
        if exe in fs and os.path.basename(r) == "bin":
            return os.path.join(r, exe)
    return None


def java_for(major, ctx):
    exe = "java.exe" if IS_WIN else "java"
    d = os.path.join(RUNTIME, str(major))
    found = find_exe(d, exe) if os.path.isdir(d) else None
    if found:
        return found
    osn = "windows" if IS_WIN else ("mac" if sys.platform == "darwin" else "linux")
    arch = "aarch64" if is_arm() else "x64"
    url = "https://api.adoptium.net/v3/binary/latest/%d/ga/%s/%s/jre/hotspot/normal/eclipse" % (major, osn, arch)
    ext = ".zip" if IS_WIN else ".tar.gz"
    archive = os.path.join(RUNTIME, "jre%d%s" % (major, ext))
    try:
        ctx.log("Tải Java %d (một lần duy nhất)..." % major)
        download(url, archive)
        shutil.unpack_archive(archive, d)
        os.remove(archive)
        found = find_exe(d, exe)
    except Exception as e:  # noqa
        ctx.log("Không tải được Java tự động: %s" % e)
    if found:
        return found
    sysjava = shutil.which("java")
    if sysjava:
        ctx.log("Dùng Java của hệ thống: " + sysjava)
        return sysjava
    raise RuntimeError("Không có Java %d. Hãy cài Java từ adoptium.net" % major)


# ----------------------------------------------------------------------------
# Mod (Modrinth)
# ----------------------------------------------------------------------------
def modrinth_versions(proj, mc):
    q = urllib.parse.urlencode({"loaders": '["legacy-fabric"]' if is_old(mc) else '["fabric"]', "game_versions": json.dumps([mc])})
    vs = get_json("https://api.modrinth.com/v2/project/%s/version?%s" % (proj, q))
    vs.sort(key=lambda v: v.get("version_type") != "release")
    return vs


MOD_CHECK_HOURS = 6  # trong khoảng này không hỏi Modrinth lại


def mods_fast_ok(mdir, state, meta, mc, sel_key):
    if not state or meta.get("mc") != mc or meta.get("sel") != sel_key:
        return False
    if time.time() - meta.get("t", 0) > MOD_CHECK_HOURS * 3600:
        return False
    return all(os.path.exists(os.path.join(mdir, n)) or os.path.exists(os.path.join(mdir, n + ".disabled"))
               for n in state.values())


def delete_extra_jars(slugs):
    """Xoá ngay tệp jar của mod người dùng vừa loại bỏ (ở mọi phiên bản đã cài)."""
    if not os.path.isdir(INSTANCES):
        return
    for ver in os.listdir(INSTANCES):
        gdir = os.path.join(INSTANCES, ver)
        sp = os.path.join(gdir, "minilumia-mods.json")
        try:
            with open(sp, encoding="utf-8") as f:
                state = json.load(f)
        except Exception:
            continue
        changed = False
        for slug in slugs:
            name = state.pop(slug, None)
            if not name:
                continue
            changed = True
            if name in state.values():  # đang là phụ thuộc của mod khác
                continue
            for suffix in ("", ".disabled"):
                p = os.path.join(gdir, "mods", name + suffix)
                if os.path.exists(p):
                    os.remove(p)
        if changed:
            with open(sp, "w", encoding="utf-8") as f:
                json.dump(state, f, indent=2)
            try:
                os.remove(os.path.join(gdir, "minilumia-mods.meta.json"))
            except OSError:
                pass


def install_mods(mc, gdir, selected, ctx):
    mdir = os.path.join(gdir, "mods")
    os.makedirs(mdir, exist_ok=True)
    state_path = os.path.join(gdir, "minilumia-mods.json")
    meta_path = os.path.join(gdir, "minilumia-mods.meta.json")
    try:
        with open(state_path, encoding="utf-8") as f:
            state = json.load(f)
    except Exception:
        state = {}
    try:
        with open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)
    except Exception:
        meta = {}

    for slug, *_ in MODS:  # gỡ mod đã tắt
        if slug not in selected and slug in state:
            p = os.path.join(mdir, state.pop(slug))
            if os.path.exists(p):
                os.remove(p)
                ctx.log("Gỡ mod: " + slug)

    sel_key = sorted(set(selected))
    if mods_fast_ok(mdir, state, meta, mc, sel_key):
        ctx.log("Mod đã cập nhật gần đây - bỏ qua bước kiểm tra.")
        return

    visited, failed = set(), []
    lock = threading.Lock()

    def lookup(proj):
        """Tìm + tải một mod, trả về danh sách mod phụ thuộc bắt buộc."""
        try:
            vs, err = None, None
            for cand in [proj] + ALIASES.get(proj, []):
                try:
                    vs = modrinth_versions(cand, mc)
                    break
                except Exception as e:  # noqa
                    err = e
            if vs is None:
                raise RuntimeError(err)
            if not vs:
                ctx.log("[bỏ qua] %s chưa có bản cho %s" % (proj, mc))
                return []
            v = vs[0]
            f = next((x for x in v["files"] if x.get("primary")), v["files"][0])
            old = state.get(proj)
            if old and old != f["filename"]:
                op = os.path.join(mdir, old)
                if os.path.exists(op):
                    os.remove(op)
            download(f["url"], os.path.join(mdir, f["filename"]), f.get("hashes", {}).get("sha1"))
            with lock:
                state[proj] = f["filename"]
            return [d["project_id"] for d in v.get("dependencies", [])
                    if d.get("dependency_type") == "required" and d.get("project_id")]
        except Exception as e:  # noqa
            ctx.log("[lỗi] %s: %s" % (proj, e))
            with lock:
                failed.append(proj)
            return []

    ctx.log("Cập nhật mod...")
    wave = [FABRIC_API] + list(selected)
    with ThreadPoolExecutor(max_workers=8) as ex:  # tải nhiều mod cùng lúc
        while wave:
            batch = []
            for p in wave:
                if p not in visited:
                    visited.add(p)
                    batch.append(p)
            wave = []
            for deps in [fu.result() for fu in [ex.submit(lookup, p) for p in batch]]:
                wave += deps

    if not failed:  # gỡ mod không còn dùng
        for proj in [p for p in state if p not in visited]:
            name = state.pop(proj)
            path = os.path.join(mdir, name)
            if name not in state.values() and os.path.exists(path):
                os.remove(path)
    with open(state_path, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
    if failed:
        try:
            os.remove(meta_path)
        except OSError:
            pass
    else:
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump({"mc": mc, "sel": sel_key, "t": time.time()}, f)


ALL_WORLDS = "(Tất cả thế giới)"


def list_worlds(mc):
    d = os.path.join(INSTANCES, mc, "saves")
    if not os.path.isdir(d):
        return []
    return sorted(n for n in os.listdir(d) if os.path.isfile(os.path.join(d, n, "level.dat")))


def pack_versions(slug, mc):
    """Các bản của gói hỗ trợ ĐÚNG phiên bản mc (release lên trước)."""
    q = urllib.parse.urlencode({"game_versions": json.dumps([mc])})
    vs = get_json("https://api.modrinth.com/v2/project/%s/version?%s" % (slug, q))
    return sorted(vs, key=lambda v: v.get("version_type") != "release")


def pack_versions_near(slug, mc):
    """Không có đúng bản thì lấy bản mới nhất cùng nhánh (vd 1.21.x)."""
    head = ".".join(mc.split(".")[:2])
    vs = get_json("https://api.modrinth.com/v2/project/%s/version" % slug)
    return [v for v in vs if any(g == head or g.startswith(head + ".") for g in v.get("game_versions", []))]


def install_pack(kind, slug, mc, world, ctx):
    """Tải đúng bản cho phiên bản mc và cài luôn. Trả về câu thông báo cho người dùng."""
    if kind == "datapack" and (minor(mc) or 99) < 13:
        raise RuntimeError("Datapack cần Minecraft 1.13 trở lên.")
    vs, note = pack_versions(slug, mc), ""
    if not vs:
        vs = pack_versions_near(slug, mc)
        note = " (chưa có đúng bản %s, dùng bản mới nhất cùng nhánh)" % mc
    if not vs:
        raise RuntimeError("Gói này chưa hỗ trợ Minecraft %s." % mc)
    v = vs[0]
    f = next((x for x in v["files"] if x.get("primary")), v["files"][0])
    sha = f.get("hashes", {}).get("sha1")
    gdir = os.path.join(INSTANCES, mc)
    if kind == "resourcepack":
        download(f["url"], os.path.join(gdir, "resourcepacks", f["filename"]), sha)
        on = set_pack(gdir, mc, pack_id(mc, f["filename"]), True)
        return "Đã tải resource pack %s cho %s%s.%s" % (
            f["filename"], mc, note, " Đã tự bật." if on else " Vào Tùy chọn > Resource Packs để bật.")
    cache = os.path.join(ROOT, "cache", "datapacks", f["filename"])
    download(f["url"], cache, sha)
    worlds = list_worlds(mc)
    targets = worlds if world == ALL_WORLDS else [world]
    targets = [w for w in targets if w in worlds]
    if not targets:
        keep = os.path.join(gdir, "datapacks")
        os.makedirs(keep, exist_ok=True)
        shutil.copyfile(cache, os.path.join(keep, f["filename"]))
        return ("Đã tải datapack %s%s nhưng bản %s chưa có thế giới nào. Hãy tạo thế giới rồi bấm tải lại "
                "(file đang nằm trong %s)." % (f["filename"], note, mc, keep))
    for w in targets:
        d = os.path.join(gdir, "saves", w, "datapacks")
        os.makedirs(d, exist_ok=True)
        shutil.copyfile(cache, os.path.join(d, f["filename"]))
    return "Đã cài datapack %s%s vào %d thế giới (%s)." % (
        f["filename"], note, len(targets), ", ".join(targets[:3]) + ("..." if len(targets) > 3 else ""))


def install_map(src, mc, ctx):
    """Cài bản đồ từ link .zip trực tiếp hoặc file .zip trên máy vào saves của phiên bản mc."""
    tmp = None
    if re.match(r"^https?://", src, re.I):
        tmp = os.path.join(ROOT, "cache", "map.zip")
        if os.path.exists(tmp):
            os.remove(tmp)
        ctx.log("Tải bản đồ: " + src)
        download(src, tmp)
        src = tmp
    try:
        if not zipfile.is_zipfile(src):
            raise RuntimeError("Đây không phải file .zip. Link phải trỏ thẳng tới file tải về.")
        saves = os.path.join(INSTANCES, mc, "saves")
        os.makedirs(saves, exist_ok=True)
        with zipfile.ZipFile(src) as z:
            names = [n for n in z.namelist() if not n.startswith("__MACOSX")]
            roots = sorted((n[:-len("level.dat")] for n in names if n.split("/")[-1] == "level.dat"), key=len)
            if not roots:
                raise RuntimeError("Không thấy level.dat - đây không phải bản đồ Minecraft.")
            root = roots[0]
            base = root.rstrip("/").split("/")[-1] or os.path.splitext(os.path.basename(src))[0]
            base = re.sub(r'[\\/:*?"<>|]', "_", base).strip() or "Map"
            name, i = base, 2
            while os.path.exists(os.path.join(saves, name)):
                name, i = "%s (%d)" % (base, i), i + 1
            dest = os.path.abspath(os.path.join(saves, name))
            for info in z.infolist():
                n = info.filename
                if n.startswith("__MACOSX") or not n.startswith(root) or n == root:
                    continue
                target = os.path.abspath(os.path.join(dest, n[len(root):]))
                if not target.startswith(dest + os.sep):  # chặn zip-slip
                    continue
                if info.is_dir():
                    os.makedirs(target, exist_ok=True)
                else:
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    with z.open(info) as a, open(target, "wb") as b:
                        shutil.copyfileobj(a, b, 1 << 20)
        return "Đã cài bản đồ “%s” vào Minecraft %s. Vào Chơi đơn để mở." % (name, mc)
    finally:
        if tmp and os.path.exists(tmp):
            os.remove(tmp)


# ----------------------------------------------------------------------------
# Tự cập nhật launcher (chỉ bản .exe trên Windows) qua GitHub Releases
# ----------------------------------------------------------------------------
LAUNCHER_REPO = "ducphuc01052012-ui/minilumia-launcher"  # repo riêng cho launcher, KHÔNG dùng chung repo mod
UPDATE_ASSET = "MinilumiaClient.exe"
FROZEN = bool(getattr(sys, "frozen", False))


def ver_tuple(s):
    return tuple(int(x) for x in re.findall(r"\d+", s or "")) or (0,)


def find_update():
    """Trả về (tag, url, sha256) nếu có bản mới hơn APP_VERSION, ngược lại None."""
    if not (FROZEN and IS_WIN):
        return None
    rel = get_json("https://api.github.com/repos/%s/releases/latest" % LAUNCHER_REPO, timeout=10)
    if ver_tuple(rel.get("tag_name")) <= ver_tuple(APP_VERSION):
        return None
    for a in rel.get("assets", []):
        if a["name"] == UPDATE_ASSET:
            dg = a.get("digest") or ""
            return rel["tag_name"], a["browser_download_url"], (dg[7:] if dg.startswith("sha256:") else None)
    return None


def apply_update(url, sha256):
    """Tải .exe mới cạnh file cũ, rồi giao cho một file .bat tạm thay thế sau khi launcher tắt."""
    exe = sys.executable
    new = exe + ".new"
    h = hashlib.sha256()
    req = urllib.request.Request(url, headers=dict(UA))
    with urllib.request.urlopen(req, timeout=60) as r, open(new, "wb") as f:
        for chunk in iter(lambda: r.read(1 << 20), b""):
            h.update(chunk)
            f.write(chunk)
    with open(new, "rb") as f:
        head = f.read(2)
    if head != b"MZ" or (sha256 and h.hexdigest().lower() != sha256.lower()):
        os.remove(new)
        raise RuntimeError("file cập nhật bị lỗi, giữ nguyên bản hiện tại")
    bat = os.path.join(ROOT, "update.bat")
    with open(bat, "w", encoding="utf-8", newline="\r\n") as f:
        f.write('@echo off\nchcp 65001 >nul\nset n=0\n:retry\nset /a n+=1\n'
                'if %n% gtr 60 goto fail\nping 127.0.0.1 -n 2 >nul\n'
                'move /y "{new}" "{exe}" >nul 2>nul\nif errorlevel 1 goto retry\n'
                'start "" "{exe}"\ndel "%~f0"\nexit /b 0\n:fail\n'
                'start "" "{exe}"\ndel "%~f0"\n'.format(new=new, exe=exe))
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")  # để exe mới tự giải nén riêng, không dùng lại của bản cũ
    env.pop("_MEIPASS2", None)
    subprocess.Popen(["cmd", "/c", bat], env=env, close_fds=True,
                     creationflags=0x08000000 | 0x00000200)  # không hiện cửa sổ + tách khỏi tiến trình cha


# ----------------------------------------------------------------------------
# HUD trong game (mod riêng, build bằng GitHub Actions)
# ----------------------------------------------------------------------------
DEFAULT_HUD_REPO = "ducphuc01052012-ui/minilumia-hud"
HUD_VERSIONS = ("1.21.8", "1.21.11")
HUD_FILE = "minilumia-hud.jar"


def get_mods(mc, sources, ctx):
    """Tải jar đúng phiên bản từ Release mới nhất của một hay nhiều repo GitHub."""
    pattern = re.compile(r"(?<![\d.])%s(?!\d|\.\d).*\.jar$" % re.escape("1.21.8" if mc in ("1.21.6", "1.21.7") else mc))  # 1.21.6-1.21.8 dùng chung jar
    found = []
    for repo in re.split(r"[,;\s]+", sources):
        repo = re.sub(r"^https?://github\.com/|\.git$|/+$", "", repo)
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            continue
        d = os.path.join(ROOT, "ghmods", repo.replace("/", "_"), mc)
        os.makedirs(d, exist_ok=True)
        chk = os.path.join(d, "checked")
        jars = [os.path.join(d, n) for n in os.listdir(d) if n.endswith(".jar")]
        if jars and os.path.exists(chk) and time.time() - os.path.getmtime(chk) < 6 * 3600:
            found += jars  # vừa kiểm tra cách đây dưới 6 giờ
            continue
        try:
            rel = get_json("https://api.github.com/repos/%s/releases/latest" % repo)
            tag_path = os.path.join(d, "tag.txt")
            old = ""
            if os.path.exists(tag_path):
                with open(tag_path, encoding="utf-8") as f:
                    old = f.read()
            if old != rel["tag_name"]:
                assets = [a for a in rel["assets"] if pattern.search(a["name"])]
                for a in assets:
                    download(a["browser_download_url"], os.path.join(d, os.path.basename(a["name"]) + ".new"))
                for n in os.listdir(d):
                    if n.endswith(".jar"):
                        os.remove(os.path.join(d, n))
                for a in assets:
                    n = os.path.join(d, os.path.basename(a["name"]))
                    os.replace(n + ".new", n)
                with open(tag_path, "w", encoding="utf-8") as f:
                    f.write(rel["tag_name"])
            with open(chk, "w") as f:
                f.write("1")
        except Exception as e:  # noqa
            ctx.log("Không tải được từ %s: %s" % (repo, e))
        found += [os.path.join(d, n) for n in os.listdir(d) if n.endswith(".jar")]
    return found


# ----------------------------------------------------------------------------
# options.txt
# ----------------------------------------------------------------------------
def data_version(jar):
    try:
        with zipfile.ZipFile(jar) as z:
            return json.loads(z.read("version.json").decode("utf-8"))["world_version"]
    except Exception:
        return None


def apply_preset(gdir, mc, jar, preset):
    os.makedirs(gdir, exist_ok=True)
    p = os.path.join(gdir, "options.txt")
    opts = {}
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            for line in f:
                if ":" in line:
                    k, v = line.rstrip("\r\n").split(":", 1)
                    opts[k] = v
    else:
        dv = data_version(jar)
        if dv:
            opts["version"] = str(dv)
    opts.update(PRESETS.get(preset, {}))
    if is_legacy(mc):
        opts.update(LEGACY_EXTRA)
    with open(p, "w", encoding="utf-8") as f:
        for k, v in opts.items():
            f.write("%s:%s\n" % (k, v))


# ----------------------------------------------------------------------------
# Tài khoản
# ----------------------------------------------------------------------------
def offline_uuid(name):
    h = bytearray(hashlib.md5(("OfflinePlayer:" + name).encode("utf-8")).digest())
    h[6] = (h[6] & 0x0F) | 0x30
    h[8] = (h[8] & 0x3F) | 0x80
    return uuid.UUID(bytes=bytes(h)).hex


MS_TOKEN = "https://login.microsoftonline.com/consumers/oauth2/v2.0/token"
MS_SCOPE = "XboxLive.signin offline_access"


def ms_device_login(client_id, ctx):
    r = post_form("https://login.microsoftonline.com/consumers/oauth2/v2.0/devicecode",
                  {"client_id": client_id, "scope": MS_SCOPE})
    if "device_code" not in r:
        raise RuntimeError(r.get("error_description", str(r)))
    ctx.log("Mở %s và nhập mã: %s" % (r["verification_uri"], r["user_code"]))
    ctx.msg("info", "Trình duyệt sẽ mở ra.\nNhập mã:  %s\nrồi quay lại launcher." % r["user_code"])
    webbrowser.open(r["verification_uri"])
    end = time.time() + r.get("expires_in", 900)
    interval = r.get("interval", 5)
    while time.time() < end:
        time.sleep(interval)
        t = post_form(MS_TOKEN, {
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            "client_id": client_id, "device_code": r["device_code"]})
        if "access_token" in t:
            return t
        if t.get("error") != "authorization_pending":
            raise RuntimeError(t.get("error_description", t.get("error", "lỗi đăng nhập")))
    raise RuntimeError("Mã đăng nhập đã hết hạn")


def ms_refresh(client_id, refresh):
    return post_form(MS_TOKEN, {"grant_type": "refresh_token", "client_id": client_id,
                                "refresh_token": refresh, "scope": MS_SCOPE})


def ms_to_minecraft(access):
    xbl = post_json("https://user.auth.xboxlive.com/user/authenticate", {
        "Properties": {"AuthMethod": "RPS", "SiteName": "user.auth.xboxlive.com", "RpsTicket": "d=" + access},
        "RelyingParty": "http://auth.xboxlive.com", "TokenType": "JWT"})
    uhs = xbl["DisplayClaims"]["xui"][0]["uhs"]
    xsts = post_json("https://xsts.auth.xboxlive.com/xsts/authorize", {
        "Properties": {"SandboxId": "RETAIL", "UserTokens": [xbl["Token"]]},
        "RelyingParty": "rp://api.minecraftservices.com/", "TokenType": "JWT"})
    mcl = post_json("https://api.minecraftservices.com/authentication/login_with_xbox",
                    {"identityToken": "XBL3.0 x=%s;%s" % (uhs, xsts["Token"])})
    prof = get_json("https://api.minecraftservices.com/minecraft/profile",
                    headers={"Authorization": "Bearer " + mcl["access_token"]})
    return {"name": prof["name"], "uuid": prof["id"], "token": mcl["access_token"]}


def get_auth(cfg):
    if cfg.get("use_ms") and cfg.get("ms_client_id") and cfg.get("ms_refresh"):
        t = ms_refresh(cfg["ms_client_id"], cfg["ms_refresh"])
        if "access_token" not in t:
            raise RuntimeError("Phiên Microsoft hết hạn - hãy đăng nhập lại ở tab Cài đặt")
        cfg["ms_refresh"] = t.get("refresh_token", cfg["ms_refresh"])
        save_cfg(cfg)
        p = ms_to_minecraft(t["access_token"])
        return {"name": p["name"], "uuid": p["uuid"], "token": p["token"], "type": "msa"}
    name = cfg["username"]
    return {"name": name, "uuid": offline_uuid(name), "token": "0", "type": "legacy"}


# ----------------------------------------------------------------------------
# Lệnh chạy game
# ----------------------------------------------------------------------------
def build_command(mc, vjson, java, auth, cfg, ndir, gdir, cp, agent=()):
    sep = ";" if IS_WIN else ":"
    v = {
        "auth_player_name": auth["name"], "version_name": mc, "game_directory": gdir,
        "assets_root": ASSETS, "assets_index_name": vjson["assetIndex"]["id"],
        "auth_uuid": auth["uuid"], "auth_access_token": auth["token"],
        "auth_session": "token:%s:%s" % (auth["token"], auth["uuid"]),
        "clientid": "", "auth_xuid": "", "user_type": auth["type"],
        "version_type": vjson.get("type", "release"), "natives_directory": ndir,
        "launcher_name": "ST_minilumia", "launcher_version": APP_VERSION,
        "classpath": sep.join(cp), "user_properties": "{}", "game_assets": ASSETS,
    }

    def subst(s):
        return re.sub(r"\$\{(\w+)\}", lambda m: str(v.get(m.group(1), m.group(0))), s)

    def expand(a):
        if isinstance(a, str):
            return [subst(a)]
        if not rule_ok(a.get("rules")):
            return []
        val = a["value"]
        return [subst(x) for x in (val if isinstance(val, list) else [val])]

    jvm, game = [], []
    if "arguments" in vjson:
        for a in vjson["arguments"].get("jvm", []):
            jvm += expand(a)
        for a in vjson["arguments"].get("game", []):
            game += expand(a)
    else:
        jvm = ["-Djava.library.path=" + ndir, "-Dminecraft.launcher.brand=ST_minilumia", "-cp", sep.join(cp)]
        game = [subst(x) for x in vjson.get("minecraftArguments", "").split()]

    ram = int(cfg["ram_mb"])
    mem = ["-Xmx%dM" % ram, "-Xms%dM" % max(512, ram // 2)]
    extra = cfg.get("jvm_extra", "").split()
    unlock = "-XX:+UnlockExperimentalVMOptions"
    if unlock not in extra and any(
            x.startswith(("-XX:G1NewSizePercent", "-XX:G1MaxNewSizePercent", "-XX:G1ReservePercent"))
            for x in extra):
        extra.insert(0, unlock)  # bắt buộc phải đứng trước các tuỳ chọn G1 thử nghiệm
    return [java] + list(agent) + mem + extra + jvm + [vjson["mainClass"]] + game


# ----------------------------------------------------------------------------
# Chạy cả quy trình (dùng chung cho UI và test)
# ----------------------------------------------------------------------------
class Ctx:
    def __init__(self, q=None):
        self.q = q

    def _put(self, k, v):
        if self.q is not None:
            self.q.put((k, v))
        elif k == "log":
            print(v)

    def log(self, t):
        self._put("log", t)

    def progress(self, d, t, label):
        self._put("progress", (d, t, label))

    def msg(self, kind, t):
        self._put("msg", (kind, t))

    def done(self):
        self._put("done", None)


# ----------------------------------------------------------------------------
# HUD nổi: vẽ đè lên cửa sổ game, không cần mod nên dùng được cho mọi phiên bản
# ----------------------------------------------------------------------------
def run_overlay(pid):
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.SetProcessDPIAware()
    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.attributes("-transparentcolor", "#010203")
    root.attributes("-alpha", 0.85)
    c = tk.Canvas(root, width=150, height=170, bg="#010203", highlightthickness=0)
    c.pack()
    root.update_idletasks()
    hwnd = u.GetParent(root.winfo_id())
    # cho chuột bấm xuyên qua HUD, không cướp focus của game
    u.SetWindowLongW(hwnd, -20, u.GetWindowLongW(hwnd, -20) | 0x80000 | 0x20 | 0x08000000 | 0x80)
    clicks, state = [[], []], {"down": [False, False], "shift": False, "hide": False}
    start = time.time()

    def pressed(vk):
        return bool(u.GetAsyncKeyState(vk) & 0x8000)

    def box(text, x, y, w, on=False):
        c.create_rectangle(x, y, x + w, y + 30, fill="#14b8a6" if on else "#1e293b", width=0)
        c.create_text(x + w / 2, y + 15, text=text, fill="white", font=("Segoe UI", 9, "bold"))

    def tick():
        now = time.time()
        shift = pressed(0xA1)
        if shift and not state["shift"]:
            state["hide"] = not state["hide"]
        state["shift"] = shift
        for i, vk in enumerate((1, 2)):
            d = pressed(vk)
            if d and not state["down"][i]:
                clicks[i].append(now)
            state["down"][i] = d
            clicks[i][:] = [t for t in clicks[i] if now - t < 1]
        fg = u.GetForegroundWindow()
        owner = wintypes.DWORD()
        u.GetWindowThreadProcessId(fg, ctypes.byref(owner))
        if owner.value != pid or state["hide"]:
            root.withdraw()
        else:
            pt = wintypes.POINT(0, 0)
            u.ClientToScreen(fg, ctypes.byref(pt))
            root.geometry("+%d+%d" % (pt.x + 8, pt.y + 8))
            root.deiconify()
            c.delete("all")
            m = int(now - start)
            box("%s  |  %02d:%02d" % (time.strftime("%H:%M"), m // 60, m % 60), 0, 0, 140)
            box("W", 48, 34, 44, pressed(0x57))
            box("A", 0, 68, 44, pressed(0x41))
            box("S", 48, 68, 44, pressed(0x53))
            box("D", 96, 68, 44, pressed(0x44))
            box("LMB %d" % len(clicks[0]), 0, 102, 68, state["down"][0])
            box("RMB %d" % len(clicks[1]), 72, 102, 68, state["down"][1])
            box("SPACE", 0, 136, 140, pressed(0x20))
        root.after(15, tick)

    tick()
    root.mainloop()


def start_overlay(pid):
    me = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, os.path.abspath(__file__)]
    return subprocess.Popen(me + ["--overlay", str(pid)])


# ----------------------------------------------------------------------------
# OptiFine cho bản cũ (1.7 - 1.13): người dùng tự tải jar từ optifine.net
# ----------------------------------------------------------------------------
OPTIFINE_DIR = os.path.join(ROOT, "optifine")


def find_optifine(mc):
    os.makedirs(OPTIFINE_DIR, exist_ok=True)
    m = minor(mc)
    if m is None or not 7 <= m <= 13:
        return None
    hits = sorted(n for n in os.listdir(OPTIFINE_DIR)
                  if n.endswith(".jar") and "OptiFine_%s_" % mc in n)
    return os.path.join(OPTIFINE_DIR, hits[-1]) if hits else None


def fetch_optifine(mc, cfg, ctx):
    """Tìm OptiFine (kể cả trong Downloads). Chưa có thì mở trang tải và chờ người dùng tải."""
    m = minor(mc)
    if m is None or not 7 <= m <= 13:
        return None
    downloads = os.path.join(os.path.expanduser("~"), "Downloads")

    def grab():
        if not os.path.isdir(downloads):
            return
        for n in os.listdir(downloads):
            if n.endswith(".jar") and "OptiFine_%s_" % mc in n:
                os.makedirs(OPTIFINE_DIR, exist_ok=True)
                shutil.copyfile(os.path.join(downloads, n), os.path.join(OPTIFINE_DIR, n))

    grab()
    asked = cfg.setdefault("of_asked", [])
    if not find_optifine(mc) and mc not in asked:
        asked.append(mc)
        save_cfg(cfg)
        ctx.log("Đang mở trang OptiFine. Hãy tải bản %s, mình chờ tối đa 3 phút..." % mc)
        webbrowser.open("https://optifine.net/downloads")
        end = time.time() + 180
        while time.time() < end and not find_optifine(mc):
            time.sleep(3)
            grab()
    return find_optifine(mc)


def add_optifine(mc, of, vjson, cp, jar, java, ctx):
    d = os.path.join(VERSIONS, mc, "optifine")
    os.makedirs(d, exist_ok=True)
    extra, wrapper = [], None
    with zipfile.ZipFile(of) as z:
        names = z.namelist()
        lw = next((n for n in names if re.fullmatch(r"launchwrapper-of-[\d.]+\.jar", n)), None)
        if lw:
            wrapper = z.extract(lw, d)
    if "optifine/Patcher.class" in names:
        out = os.path.join(d, os.path.basename(of))
        if not os.path.exists(out):
            ctx.log("Đang ghép OptiFine...")
            subprocess.run([java, "-cp", of, "optifine.Patcher", jar, of, out + ".tmp"], check=True,
                           creationflags=0x08000000 if IS_WIN else 0)
            os.replace(out + ".tmp", out)
        extra.append(out)
    else:
        extra.append(of)
    if not wrapper:
        lib = {"libraries": [{"name": "net.minecraft:launchwrapper:1.12",
                              "url": "https://libraries.minecraft.net/"}]}
        jobs, lcp, _ = resolve_libs(lib)
        download_many(jobs, ctx, "LaunchWrapper")
        extra += lcp
    else:
        extra.append(wrapper)
    v = json.loads(json.dumps(vjson))
    v["mainClass"] = "net.minecraft.launchwrapper.Launch"
    tweak = ["--tweakClass", "optifine.OptiFineTweaker"]
    if "arguments" in v:
        v["arguments"]["game"] = v["arguments"]["game"] + tweak
    else:
        v["minecraftArguments"] += " " + " ".join(tweak)
    return v, extra + cp


def mod_key(filename):
    """Tên mod không kèm số phiên bản, để bản cập nhật vẫn giữ trạng thái tắt."""
    base = re.sub(r"^gh-\d+-|\.disabled$|\.jar$", "", filename)
    return re.split(r"[-_+ ](?:mc)?v?\d", base)[0].lower()


def set_mod(mdir, filename, enabled):
    src = os.path.join(mdir, filename)
    dst = os.path.join(mdir, re.sub(r"\.disabled$", "", filename) + ("" if enabled else ".disabled"))
    if src != dst and os.path.exists(src):
        os.replace(src, dst)


def apply_disabled(mdir, disabled):
    if os.path.isdir(mdir):
        for n in os.listdir(mdir):
            if n.endswith(".jar") and mod_key(n) in disabled:
                set_mod(mdir, n, False)


SKIN_PACK = "MinilumiaSkin"
DEFAULT_SKINS = ["steve", "alex", "ari", "efe", "kai", "makena", "noor", "sunny", "zuri"]
PACK_TABLE = [(21, 11, 75), (21, 9, 69), (21, 7, 64), (21, 6, 63), (21, 5, 55), (21, 4, 46), (21, 2, 42),
              (21, 0, 34), (20, 5, 32), (20, 3, 22), (20, 2, 18), (20, 0, 15), (19, 4, 13), (19, 3, 12),
              (19, 0, 9), (18, 0, 8), (17, 0, 7), (16, 2, 6), (15, 0, 5), (13, 0, 4), (11, 0, 3), (9, 0, 2)]


def pack_format(mc):
    m = re.match(r"^1\.(\d+)(?:\.(\d+))?", mc)
    if not m:
        return PACK_TABLE[0][2]  # snapshot: coi như bản mới nhất
    ver = (int(m.group(1)), int(m.group(2) or 0))
    for a, b, f in PACK_TABLE:
        if ver >= (a, b):
            return f
    return 1


def pack_id(mc, name):
    return ("file/" if (minor(mc) or 99) >= 13 else "") + name


def set_pack(gdir, mc, pid, on=True):
    """Bật/tắt một resource pack trong options.txt (không đụng gì khác)."""
    p = os.path.join(gdir, "options.txt")
    if not os.path.exists(p):
        return False
    with open(p, encoding="utf-8") as f:
        lines = f.read().split("\n")
    done = False
    for i, line in enumerate(lines):
        if line.startswith("resourcePacks:"):
            try:
                lst = json.loads(line.split(":", 1)[1])
            except ValueError:
                lst = []
            lst = [x for x in lst if x != pid]
            if on:
                lst.append(pid)
            lines[i] = "resourcePacks:" + json.dumps(lst, separators=(",", ":"))
            done = True
    if not done and on:
        base = ["vanilla"] if (minor(mc) or 99) >= 13 else []
        lines.insert(0, "resourcePacks:" + json.dumps(base + [pid], separators=(",", ":")))
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return True


def remove_skin_pack(mc, gdir):
    """Skin giờ do launcher tự phục vụ, không dùng resource pack nữa -> dọn bản cũ nếu có."""
    pdir = os.path.join(gdir, "resourcepacks", SKIN_PACK)
    if os.path.isdir(pdir):
        shutil.rmtree(pdir, ignore_errors=True)
        set_pack(gdir, mc, pack_id(mc, SKIN_PACK), False)


def apply_look(cfg, mc, gdir, ctx):
    """Chép nền menu cho mod HUD. Skin/cape do launcher tự phục vụ khi chạy game (xem start_skin_service)."""
    bg = cfg.get("bg_file", "")
    conf = os.path.join(gdir, "config")
    bg_dst = os.path.join(conf, "minilumia_bg.png")
    if os.path.isfile(bg):
        os.makedirs(conf, exist_ok=True)
        shutil.copyfile(bg, bg_dst)
    elif os.path.exists(bg_dst):
        os.remove(bg_dst)
    for n in ("minilumia_skin.png", "minilumia_cape.png", "minilumia_skin_slim"):  # bản thử cũ
        try:
            os.remove(os.path.join(conf, n))
        except OSError:
            pass
    shutil.rmtree(os.path.join(gdir, "CustomSkinLoader"), ignore_errors=True)
    remove_skin_pack(mc, gdir)


def png_size(path):
    """Đọc kích thước PNG không cần thư viện ngoài. Trả về (0, 0) nếu không phải PNG."""
    try:
        with open(path, "rb") as f:
            head = f.read(24)
        if head[:8] != b"\x89PNG\r\n\x1a\n":
            return 0, 0
        return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
    except OSError:
        return 0, 0


def to_png(path, name="background.png"):
    """Đổi JPG/WEBP sang PNG (tự cài Pillow nếu chạy bằng Python)."""
    if path.lower().endswith(".png"):
        return path
    try:
        from PIL import Image
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "--user", "pillow"], check=True)
        import site
        sys.path.append(site.getusersitepackages())
        import importlib
        importlib.invalidate_caches()
        from PIL import Image
    os.makedirs(ROOT, exist_ok=True)
    out = os.path.join(ROOT, name)
    img = Image.open(path).convert("RGBA")
    img.thumbnail((3840, 2160))
    img.save(out)
    return out


def upload_skin(cfg, auth, ctx):
    """Đổi skin thật trên tài khoản Microsoft (mọi server đều thấy)."""
    skin = cfg.get("skin_file", "")
    if auth["type"] != "msa" or not os.path.isfile(skin):
        return
    with open(skin, "rb") as f:
        data = f.read()
    variant = "slim" if cfg.get("skin_slim") else "classic"
    mark = hashlib.sha1(data).hexdigest() + auth["uuid"] + variant
    if cfg.get("skin_uploaded") == mark:
        return
    b = uuid.uuid4().hex
    body = (("--%s\r\nContent-Disposition: form-data; name=\"variant\"\r\n\r\n%s\r\n"
             "--%s\r\nContent-Disposition: form-data; name=\"file\"; filename=\"skin.png\"\r\n"
             "Content-Type: image/png\r\n\r\n") % (b, variant, b)).encode() + data + ("\r\n--%s--\r\n" % b).encode()
    req = urllib.request.Request("https://api.minecraftservices.com/minecraft/profile/skins", data=body, headers={
        "Authorization": "Bearer " + auth["token"], "Content-Type": "multipart/form-data; boundary=" + b})
    try:
        urllib.request.urlopen(req, timeout=30).close()
        cfg["skin_uploaded"] = mark
        save_cfg(cfg)
        ctx.log("Đã đổi skin trên tài khoản Microsoft")
    except Exception as e:  # noqa
        ctx.log("Không đổi được skin trên tài khoản: %s" % e)


INJECTOR_VER = "1.2.8"
INJECTOR_URL = ("https://github.com/yushijinhun/authlib-injector/releases/download/v%s/authlib-injector-%s.jar"
                % (INJECTOR_VER, INJECTOR_VER))


class SkinServer:
    """Server Yggdrasil tối giản chạy trên máy bạn, chỉ để game lấy skin/cape của chính bạn."""

    def __init__(self, name, uid, skin, cape, slim):
        self.name, self.uid, self.slim = name, uid.replace("-", ""), slim
        self.files = {}
        self.skin_hash, self.cape_hash = self._reg(skin), self._reg(cape)
        self.httpd, self.port = None, 0

    def _reg(self, path):
        if not path or not os.path.isfile(path):
            return None
        h = sha1_of(path)  # tên file theo nội dung: đổi skin là game tải lại, không dính cache cũ
        self.files[h] = path
        return h

    def profile(self):
        base = "http://127.0.0.1:%d/textures/" % self.port
        tex = {}
        if self.skin_hash:
            tex["SKIN"] = {"url": base + self.skin_hash + ".png"}
            if self.slim:
                tex["SKIN"]["metadata"] = {"model": "slim"}
        if self.cape_hash:
            tex["CAPE"] = {"url": base + self.cape_hash + ".png"}
        payload = {"timestamp": int(time.time() * 1000), "profileId": self.uid,
                   "profileName": self.name, "textures": tex}
        value = base64.b64encode(json.dumps(payload).encode()).decode()
        return {"id": self.uid, "name": self.name, "properties": [{"name": "textures", "value": value}]}

    def start(self):
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def reply(self, code, body=b"", ctype="application/json"):
                self.send_response(code)
                if body:
                    self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if body:
                    self.wfile.write(body)

            def reply_json(self, obj):
                self.reply(200, json.dumps(obj).encode())

            def do_GET(self):
                path = urllib.parse.urlparse(self.path).path
                if path in ("", "/"):
                    return self.reply_json({
                        "meta": {"serverName": "Minilumia", "implementationName": "minilumia-skin",
                                 "implementationVersion": "1", "feature.no_mojang_namespace": True},
                        "skinDomains": ["127.0.0.1", "localhost"]})
                m = re.match(r"^/textures/([0-9a-f]{40})\.png$", path)
                if m and m.group(1) in outer.files:
                    with open(outer.files[m.group(1)], "rb") as f:
                        return self.reply(200, f.read(), "image/png")
                m = re.match(r"^/sessionserver/session/minecraft/profile/([0-9a-fA-F-]+)$", path)
                if m and m.group(1).replace("-", "").lower() == outer.uid.lower():
                    return self.reply_json(outer.profile())
                m = re.match(r"^/api/users/profiles/minecraft/(.+)$", path)
                if m and urllib.parse.unquote(m.group(1)).lower() == outer.name.lower():
                    return self.reply_json({"id": outer.uid, "name": outer.name})
                # Quyền của tài khoản (chat/multiplayer). Nếu không trả lời, game hiểu là
                # "Cài đặt tài khoản không cho phép bạn trò chuyện". Khớp theo đuôi đường dẫn
                # vì injector có thể thêm tiền tố (vd. /minecraftservices).
                privs = {"onlineChat": {"enabled": True}, "multiplayerServer": {"enabled": True},
                         "multiplayerRealms": {"enabled": True}, "telemetry": {"enabled": False}}
                if path.endswith("/player/attributes"):
                    return self.reply_json({"privileges": privs,
                                            "profanityFilterPreferences": {"profanityFilterOn": False},
                                            "banStatus": {"bannedScopes": {}}})
                if path.endswith("/privileges"):
                    return self.reply_json({"privileges": privs})
                if path.endswith("/privacy/blocklist"):
                    return self.reply_json({"blockedProfiles": []})
                self.reply(204)

            def do_POST(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n) if n else b""
                if self.path.split("?")[0] == "/api/profiles/minecraft":
                    try:
                        names = [x.lower() for x in json.loads(body.decode("utf-8"))]
                    except Exception:
                        names = []
                    return self.reply_json([{"id": outer.uid, "name": outer.name}] if outer.name.lower() in names else [])
                self.reply(204)  # join/hasJoined... không cần xác thực gì cả

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def stop(self):
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()
            self.httpd = None


def ensure_injector(ctx):
    path = os.path.join(ROOT, "tools", "authlib-injector-%s.jar" % INJECTOR_VER)
    if not (os.path.exists(path) and zipfile.is_zipfile(path)):
        ctx.log("Tải authlib-injector %s (một lần duy nhất, ~350KB)..." % INJECTOR_VER)
        if os.path.exists(path):
            os.remove(path)
        download(INJECTOR_URL, path)
        if not zipfile.is_zipfile(path):
            os.remove(path)
            raise RuntimeError("file authlib-injector tải về bị lỗi")
    return path


def start_skin_service(cfg, auth, ctx):
    """Offline + có skin/cape: chạy server skin cục bộ và trả về tham số JVM để game dùng nó."""
    if auth["type"] == "msa":  # tài khoản thật: skin/cape đã đẩy lên Mojang
        return [], None
    skin, cape = cfg.get("skin_file", ""), cfg.get("cape_file", "")
    if not (os.path.isfile(skin) or os.path.isfile(cape)):
        return [], None
    try:
        jar = ensure_injector(ctx)
        srv = SkinServer(auth["name"], auth["uuid"], skin, cape, bool(cfg.get("skin_slim")))
        srv.start()
    except Exception as e:  # noqa
        ctx.log("Không bật được skin/cape tự chọn: %s" % e)
        return [], None
    ctx.log("Skin/cape: %s (server cục bộ cổng %d)" % (
        " + ".join(n for n, k in (("skin", skin), ("cape", cape)) if os.path.isfile(k)), srv.port))
    return ["-javaagent:%s=http://127.0.0.1:%d" % (jar, srv.port), "-Dauthlibinjector.noLogFile",
            "-Dauthlibinjector.disableHttpd", "-Dauthlibinjector.noShowServerName"], srv


MC_PROFILE = "https://api.minecraftservices.com/minecraft/profile"
CAPE_KEEP, CAPE_NONE = "(Giữ nguyên)", "Không đội cape"


def apply_cape(cfg, auth, ctx):
    """Đội cape chính thức đã sở hữu (hoặc cởi cape) trên tài khoản Microsoft."""
    choice = cfg.get("cape_choice")
    if auth["type"] != "msa" or choice is None:
        return
    mark = "%s:%s" % (choice, auth["uuid"])
    if cfg.get("cape_applied") == mark:
        return
    hdr = {"Authorization": "Bearer " + auth["token"]}
    try:
        if choice:
            hdr["Content-Type"] = "application/json"
            http_get(MC_PROFILE + "/capes/active", data=json.dumps({"capeId": choice}).encode(),
                     headers=hdr, method="PUT")
        else:
            http_get(MC_PROFILE + "/capes/active", headers=hdr, method="DELETE")
        cfg["cape_applied"] = mark
        save_cfg(cfg)
        ctx.log("Đã %s cape trên tài khoản Microsoft" % ("đổi" if choice else "cởi"))
    except Exception as e:  # noqa
        ctx.log("Không đổi được cape: %s" % e)


def setup_mods(cfg, mc, gdir, ctx):
    """Cập nhật mod Fabric + mod GitHub. Chạy song song với việc tải game/Java."""
    selected = [s for s, on in cfg["mods"].items() if on] + cfg.get("extra_mods", [])
    extra = (get_mods(mc, cfg.get("hud_repo") or DEFAULT_HUD_REPO, ctx)
             if cfg.get("use_client", True) else [])
    if any("minilumia-hud" in os.path.basename(p) for p in extra):
        selected = [s for s in selected if s != "hud-plus"]  # tránh 2 HUD đè nhau
    install_mods(mc, gdir, selected, ctx)
    mdir = os.path.join(gdir, "mods")
    os.makedirs(mdir, exist_ok=True)
    keep = {"gh-%d-%s" % (i, os.path.basename(p)) for i, p in enumerate(extra)}
    for n in os.listdir(mdir):
        if (n.startswith("gh-") or n == "minilumia-hud.jar") and n not in keep:
            try:
                os.remove(os.path.join(mdir, n))
            except OSError:  # file đang bị game khác dùng (WinError 32) -> bỏ qua
                ctx.log("Bỏ qua file đang được dùng: " + n)
    for i, p in enumerate(extra):
        dst = os.path.join(mdir, "gh-%d-%s" % (i, os.path.basename(p)))
        try:
            if os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(p) \
                    and sha1_of(dst) == sha1_of(p):
                continue  # đã đúng bản rồi, không cần chép lại
            shutil.copyfile(p, dst)
            ctx.log("Đã thêm mod từ GitHub: " + os.path.basename(p))
        except OSError:
            ctx.log("Không ghi đè được %s (game đang chạy?) - dùng bản hiện có." % os.path.basename(p))


def run_game(cfg, ctx):
    pool = ThreadPoolExecutor(max_workers=3)
    skin_srv = None
    try:
        mc = cfg["version"]
        gdir = os.path.join(INSTANCES, mc)
        os.makedirs(gdir, exist_ok=True)
        of = fetch_optifine(mc, cfg, ctx)
        fabric = bool(cfg["fabric"]) and supports_fabric(mc) and not of
        if cfg["fabric"] and not fabric and not of:
            ctx.log("Phiên bản %s không có Fabric -> chạy bản gốc (vanilla)." % mc)

        ctx.log("=== Chuẩn bị %s ===" % mc)
        t0 = time.time()
        mods_f = pool.submit(setup_mods, cfg, mc, gdir, ctx) if fabric else None  # mod chạy song song
        jf = {}

        def java_hook(major):
            if "f" not in jf:
                jf["f"] = pool.submit(java_for, major, ctx)

        vjson, cp, ndir, jar = prepare(mc, fabric, ctx, java_hook)
        major = (vjson.get("javaVersion") or {}).get("majorVersion", 8)
        java = jf["f"].result() if "f" in jf else java_for(major, ctx)
        if of:
            ctx.log("Dùng OptiFine: " + os.path.basename(of))
            vjson, cp = add_optifine(mc, of, vjson, cp, jar, java, ctx)
        if mods_f:
            mods_f.result()
        ctx.log("Chuẩn bị xong sau %.1f giây" % (time.time() - t0))

        apply_disabled(os.path.join(gdir, "mods"), cfg.get("disabled", []))

        if cfg["applied"].get(mc) != cfg["preset"]:
            apply_preset(gdir, mc, jar, cfg["preset"])
            cfg["applied"][mc] = cfg["preset"]
            save_cfg(cfg)
            ctx.log("Đã áp dụng preset đồ hoạ: " + cfg["preset"])

        apply_look(cfg, mc, gdir, ctx)
        auth = get_auth(cfg)
        upload_skin(cfg, auth, ctx)
        apply_cape(cfg, auth, ctx)
        agent, skin_srv = start_skin_service(cfg, auth, ctx)
        cmd = build_command(mc, vjson, java, auth, cfg, ndir, gdir, cp, agent)
        ctx.log("Khởi động Minecraft (%s) với %d MB RAM..." % (auth["name"], int(cfg["ram_mb"])))

        logdir = os.path.join(gdir, "logs")
        os.makedirs(logdir, exist_ok=True)
        logf = open(os.path.join(logdir, "minilumia-launcher.log"), "w", encoding="utf-8")
        proc = subprocess.Popen(
            cmd, cwd=gdir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            creationflags=0x08000000 if IS_WIN else 0)
        mdir = os.path.join(gdir, "mods")
        has_mod = fabric and os.path.isdir(mdir) and any(
            n.startswith("gh-") and "minilumia-hud" in n for n in os.listdir(mdir))
        overlay = None
        if IS_WIN and not has_mod and cfg.get("use_client", True):
            overlay = start_overlay(proc.pid)
            ctx.log("Bật HUD nổi (Shift phải để ẩn/hiện, chơi ở chế độ cửa sổ)")
        for raw in proc.stdout:
            line = raw.decode("utf-8", "replace").rstrip()
            logf.write(line + "\n")
            ctx.log(line)
        rc = proc.wait()
        if overlay:
            overlay.terminate()
        logf.close()
        ctx.log("Game đã thoát (mã %d)" % rc)
        if rc != 0:
            ctx.msg("error", "Game thoát với lỗi (mã %d). Xem tab Nhật ký." % rc)
    except Exception as e:  # noqa
        ctx.log("LỖI: %s" % e)
        ctx.msg("error", str(e))
    finally:
        if skin_srv:
            skin_srv.stop()
        pool.shutdown(wait=False)
        ctx.done()


# ----------------------------------------------------------------------------
# Giao diện
# ----------------------------------------------------------------------------
BG, PANEL, ACCENT = "#0b0f19", "#111827", "#0d9488"
TEXT, MUTED = "#e8e8f0", "#8b90a0"


def install_wheel(root):
    """Một bộ lắng nghe chuột lăn cho cả cửa sổ: cuộn khung đang nằm dưới con trỏ."""
    def find(e):
        try:
            w = root.winfo_containing(e.x_root, e.y_root)
        except (KeyError, tk.TclError):
            return None
        while w is not None:
            if getattr(w, "_wheel", False) or isinstance(w, (tk.Text, tk.Listbox)):
                return w
            w = getattr(w, "master", None)
        return None

    def on_wheel(e):
        w = find(e)
        if w is None:
            return
        native = isinstance(w, (tk.Text, tk.Listbox))
        if native and e.widget is w:  # Tk đã tự cuộn rồi
            return
        d = -1 if (getattr(e, "num", 0) == 4 or e.delta > 0) else 1
        w.yview_scroll(d * (3 if native else 2), "units")

    root.bind_all("<MouseWheel>", on_wheel)
    root.bind_all("<Button-4>", on_wheel)
    root.bind_all("<Button-5>", on_wheel)


class ScrollFrame(ttk.Frame if tk else object):
    """Khung cuộn được (có thanh cuộn + lăn chuột). Đặt nội dung vào .inner"""

    def __init__(self, parent):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0, bd=0, yscrollincrement=30)
        self.canvas._wheel = True
        bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = ttk.Frame(self.canvas)
        win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(win, width=e.width))


_pil_lock = threading.Lock()


def ensure_pillow():
    """Có Pillow thì icon .webp/.jpg trong Tìm mod hiện được (cài 1 lần, không có cũng không sao)."""
    try:
        import PIL  # noqa
        return True
    except ImportError:
        pass
    flag = os.path.join(ROOT, ".pil_tried")
    if getattr(sys, "frozen", False) or os.path.exists(flag):
        return False
    with _pil_lock:
        try:
            os.makedirs(ROOT, exist_ok=True)
            open(flag, "w").close()
            subprocess.run([sys.executable, "-m", "pip", "install", "--user", "--quiet", "pillow"], timeout=180,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=0x08000000 if IS_WIN else 0)
            import site
            import importlib
            import importlib.util
            sys.path.append(site.getusersitepackages())
            importlib.invalidate_caches()
            return importlib.util.find_spec("PIL") is not None
        except Exception:
            return False


def fetch_icon(url, size=72):
    """Tải icon và đổi về PNG nhỏ (tạo trong luồng nền, không làm đơ giao diện)."""
    if not url:
        return None
    try:
        data = http_get(url, timeout=8)
    except Exception:
        return None
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(data)).convert("RGBA")
        img.thumbnail((size, size))
        out = io.BytesIO()
        img.save(out, "PNG")
        return out.getvalue()
    except Exception:
        return data if data[:8] == b"\x89PNG\r\n\x1a\n" or data[:3] == b"GIF" else None


def fmt_num(n):
    try:
        n = int(n)
    except (TypeError, ValueError):
        return ""
    return "%.1fM" % (n / 1e6) if n >= 1e6 else "%.1fk" % (n / 1e3) if n >= 1e3 else str(n)


CARD_W, CARD_H = 142, 190


def make_card(parent, hit, img_data, images, btn_text, btn_cmd, style="Add.TButton"):
    """Thẻ kích thước cố định: ảnh, tên (tối đa 2 dòng), lượt tải, nút."""
    card = tk.Frame(parent, bg=PANEL, width=CARD_W, height=CARD_H, highlightthickness=1,
                    highlightbackground="#1f2937")
    card.pack_propagate(False)
    holder = tk.Frame(card, bg="#0b1220", width=76, height=76)
    holder.pack(pady=(10, 4))
    holder.pack_propagate(False)
    shown = False
    if img_data:
        try:
            img = small_icon(img_data)
            images.append(img)
            tk.Label(holder, image=img, bg="#0b1220").pack(expand=True)
            shown = True
        except tk.TclError:
            pass
    if not shown:
        tk.Label(holder, text="🧩", bg="#0b1220", fg=MUTED, font=("Segoe UI Emoji", 22)).pack(expand=True)
    title = hit["title"] if len(hit["title"]) <= 34 else hit["title"][:33] + "…"
    tk.Label(card, text=title, bg=PANEL, fg=TEXT, font=("Segoe UI", 9, "bold"),
             wraplength=CARD_W - 14, justify="center", height=2).pack(padx=6)
    dl = fmt_num(hit.get("downloads"))
    tk.Label(card, text=("⬇ " + dl) if dl else " ", bg=PANEL, fg=MUTED, font=("Segoe UI", 8)).pack()
    btn = ttk.Button(card, text=btn_text, style=style, command=btn_cmd)
    btn.pack(side="bottom", pady=(0, 8), padx=10, fill="x")
    return card, btn


def small_icon(img_data, target=72):
    """Thu ảnh (icon Modrinth thường rất lớn) về đúng cỡ nhỏ, không méo."""
    img = tk.PhotoImage(data=img_data)
    factor = max(1, round(max(img.width(), img.height()) / target))
    return img.subsample(factor, factor) if factor > 1 else img


class App(tk.Tk if tk else object):
    def __init__(self):
        super().__init__()
        self._icon = tk.PhotoImage(data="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")
        self.iconphoto(True, self._icon)
        if IS_WIN:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ST.minilumia")
        self.title("%s %s" % (APP_NAME, APP_VERSION))
        self.geometry("840x700")
        self.minsize(780, 620)
        self.configure(bg=BG)
        self.cfg = load_cfg()
        self.q = queue.Queue()
        self.busy = False
        self.all_versions = []
        self.make_style()
        install_wheel(self)
        self.build()
        threading.Thread(target=ensure_pillow, daemon=True).start()
        self.after(100, self.pump)
        threading.Thread(target=self.load_versions, daemon=True).start()
        threading.Thread(target=self.check_update, daemon=True).start()

    # --- tự cập nhật
    def check_update(self):
        try:
            info = find_update()
        except Exception:  # không có mạng / chưa có release -> bỏ qua êm
            return
        if info:
            self.q.put(("update_prompt", info))

    def prompt_update(self, info):
        tag, url, sha = info
        if not messagebox.askyesno(APP_NAME, "Có bản mới %s (đang dùng %s).\nCập nhật ngay? "
                                   "Launcher sẽ tự khởi động lại." % (tag, APP_VERSION)):
            return
        self.status_var.set("Đang tải bản cập nhật %s..." % tag)

        def work():
            try:
                apply_update(url, sha)
            except Exception as e:  # noqa
                self.q.put(("msg", ("error", "Cập nhật thất bại: %s" % e)))
                return
            self.q.put(("quit", None))

        threading.Thread(target=work, daemon=True).start()

    # --- style
    def make_style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=TEXT, fieldbackground=PANEL, font=("Segoe UI", 10))
        s.configure("TFrame", background=BG)
        s.configure("Panel.TFrame", background=PANEL)
        s.configure("TLabel", background=BG, foreground=TEXT)
        s.configure("Muted.TLabel", foreground=MUTED)
        s.configure("Title.TLabel", font=("Segoe UI", 22, "bold"), foreground=ACCENT)
        s.configure("TNotebook", background=BG, borderwidth=0)
        s.configure("TNotebook.Tab", background=PANEL, foreground=MUTED, padding=(16, 8))
        s.map("TNotebook.Tab", background=[("selected", ACCENT)], foreground=[("selected", "white")])
        s.configure("TCheckbutton", background=BG, foreground=TEXT)
        s.map("TCheckbutton", background=[("active", BG)])
        s.configure("TButton", background=PANEL, foreground=TEXT, padding=8, borderwidth=0)
        s.map("TButton", background=[("active", "#232838")])
        s.configure("Accent.TButton", background=ACCENT, foreground="white", font=("Segoe UI", 14, "bold"), padding=12)
        s.map("Accent.TButton", background=[("active", "#2dd4bf"), ("disabled", "#134e48")])
        s.configure("Ver.Toolbutton", background=PANEL, foreground=TEXT, padding=(18, 12),
                    font=("Segoe UI", 12, "bold"), borderwidth=0)
        s.map("Ver.Toolbutton", background=[("selected", ACCENT), ("active", "#232838")],
              foreground=[("selected", "white")])
        s.configure("Horizontal.TProgressbar", troughcolor=PANEL, background=ACCENT, borderwidth=0)
        s.configure("TEntry", fieldbackground=PANEL, foreground=TEXT, insertcolor=TEXT)
        s.configure("TCombobox", fieldbackground=PANEL, background=PANEL, foreground=TEXT, arrowcolor=TEXT)
        s.map("TCombobox", fieldbackground=[("readonly", PANEL)], foreground=[("readonly", TEXT)])
        s.configure("TScale", background=BG)
        s.configure("Vertical.TScrollbar", background=PANEL, troughcolor=BG, bordercolor=BG,
                    arrowcolor=TEXT, lightcolor=PANEL, darkcolor=PANEL, gripcount=0)
        s.map("Vertical.TScrollbar", background=[("active", ACCENT)])
        s.configure("Add.TButton", background=ACCENT, foreground="white", padding=(10, 5),
                    font=("Segoe UI", 9, "bold"))
        s.map("Add.TButton", background=[("active", "#2dd4bf")])
        s.configure("Del.TButton", background="#9f1d3f", foreground="white", padding=(10, 5),
                    font=("Segoe UI", 9, "bold"))
        s.map("Del.TButton", background=[("active", "#e11d48")])

    # --- layout
    def build(self):
        head = tk.Canvas(self, height=96, highlightthickness=0, bg=BG)
        head.pack(fill="x")

        def paint(e):  # banner chuyển màu
            head.delete("all")
            for x in range(0, e.width, 4):
                t = x / max(1, e.width)
                color = "#%02x%02x%02x" % (int(15 + 5 * t), int(40 + 100 * t), int(70 + 100 * t))
                head.create_rectangle(x, 0, x + 4, 96, fill=color, width=0)
            if self.bg_img:
                head.create_image(e.width // 2, 48, image=self.bg_img)
            head.create_text(24, 36, text="ST_MINILUMIA", anchor="w", fill="white", font=("Segoe UI", 26, "bold"))
            head.create_text(26, 70, text="Client PvP nhẹ  •  Tăng FPS  •  HUD riêng", anchor="w",
                             fill="#d1fae5", font=("Segoe UI", 10))

        head.bind("<Configure>", paint)

        def load_bg():
            self.bg_img = None
            try:
                img = tk.PhotoImage(file=self.cfg.get("bg_file", ""))
                step = max(1, img.width() // 1000)
                self.bg_img = img.subsample(step, step)
            except tk.TclError:
                pass

        def look_text():
            return "   ".join("%s %s" % (n, "✓" if os.path.isfile(self.cfg.get(k, "")) else "–")
                              for n, k in (("Skin", "skin_file"), ("Cape", "cape_file"), ("Nền", "bg_file")))

        def refresh_look():
            load_bg()
            head.event_generate("<Configure>", width=head.winfo_width())
            look_lbl.config(text=look_text())

        def choose(key, title):
            file = filedialog.askopenfilename(title=title, filetypes=[
                ("Ảnh", "*.png *.jpg *.jpeg *.webp") if key == "bg_file" else ("PNG", "*.png")])
            if not file:
                return
            if key == "skin_file":
                w, h = png_size(file)
                if not (w and w == h):
                    if not messagebox.askyesno(APP_NAME, "Skin chuẩn là 64x64 (skin cũ 64x32 sẽ bị lỗi hình).\n"
                                                         "Ảnh này là %dx%d. Vẫn dùng?" % (w, h)):
                        return
            if key == "cape_file":
                w, h = png_size(file)
                if not (w and (w * 32 == h * 64 or w * 17 == h * 22 or w * 22 == h * 46)):
                    if not messagebox.askyesno(APP_NAME, "Cape chuẩn có tỉ lệ 64x32 (hoặc 22x17).\n"
                                                         "Ảnh này là %dx%d. Vẫn dùng?" % (w, h)):
                        return
            try:
                file = to_png(file, "background.png")
                keep = os.path.join(ROOT, "look", key.replace("_file", "") + ".png")  # giữ bản sao
                os.makedirs(os.path.dirname(keep), exist_ok=True)
                if os.path.abspath(file) != os.path.abspath(keep):
                    shutil.copyfile(file, keep)
            except Exception as e:  # noqa
                messagebox.showerror(APP_NAME, "Không đổi được ảnh: %s" % e)
                return
            self.cfg[key] = keep
            save_cfg(self.cfg)
            refresh_look()

        def clear():
            for k in ("skin_file", "cape_file", "bg_file"):
                self.cfg[k] = ""
            save_cfg(self.cfg)
            refresh_look()

        load_bg()
        row = ttk.Frame(self)
        row.pack(anchor="w", padx=20, pady=(8, 0))
        ttk.Button(row, text="Chọn skin", command=lambda: choose("skin_file", "Chọn skin 64x64")).pack(side="left")
        ttk.Button(row, text="Chọn cape", command=lambda: choose("cape_file", "Chọn cape 64x32")).pack(side="left", padx=8)
        ttk.Button(row, text="Chọn hình nền", command=lambda: choose("bg_file", "Chọn hình nền")).pack(side="left")
        ttk.Button(row, text="Bỏ hết", command=clear).pack(side="left", padx=8)
        slim_var = tk.BooleanVar(value=bool(self.cfg.get("skin_slim")))

        def set_slim():
            self.cfg["skin_slim"] = slim_var.get()
            save_cfg(self.cfg)

        ttk.Checkbutton(row, text="Tay nhỏ", variable=slim_var, command=set_slim).pack(side="left", padx=4)
        look_lbl = ttk.Label(row, text=look_text(), style="Muted.TLabel")
        look_lbl.pack(side="left", padx=6)

        crow = ttk.Frame(self)
        crow.pack(anchor="w", padx=20, pady=(6, 0))
        ttk.Label(crow, text="Cape Microsoft:", style="Muted.TLabel").pack(side="left")
        self.cape_var = tk.StringVar(value=self.cape_label())
        self.cape_combo = ttk.Combobox(crow, textvariable=self.cape_var, state="readonly", width=20,
                                       values=[CAPE_KEEP, CAPE_NONE] + [x["alias"] for x in self.cfg.get("capes_cache", [])])
        self.cape_combo.pack(side="left", padx=8)
        self.cape_combo.bind("<<ComboboxSelected>>", self.on_cape_pick)
        ttk.Button(crow, text="Tải cape của tôi", command=self.on_load_capes).pack(side="left")
        ttk.Label(crow, text="(chỉ dành cho tài khoản Microsoft)", style="Muted.TLabel").pack(side="left", padx=8)

        self.client_var = tk.BooleanVar(value=self.cfg.get("use_client", True))
        ttk.Checkbutton(self, text="Dùng Lumia Client (HUD, menu mod, HUD nổi)",
                        variable=self.client_var).pack(anchor="w", padx=20, pady=(8, 0))

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)
        side = tk.Frame(body, bg=PANEL, width=170)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        area = ttk.Frame(body)
        area.pack(side="left", fill="both", expand=True)
        pages, navs = [], []

        def show(i):
            for n, (p, btn) in enumerate(zip(pages, navs)):
                p.pack_forget()
                btn.config(bg=ACCENT if n == i else PANEL)
            pages[i].pack(fill="both", expand=True)

        for i, name in enumerate(("▶  Chơi", "✦  Mod", "⌕  Tìm mod", "☑  Mod đã cài", "🖼  Pack & Map", "⚙  Cài đặt", "≡  Nhật ký")):
            pages.append(ttk.Frame(area))
            btn = tk.Button(side, text=name, anchor="w", bg=PANEL, fg=TEXT, relief="flat", bd=0, padx=18, pady=12,
                            activebackground="#2dd4bf", font=("Segoe UI", 11, "bold"), cursor="hand2",
                            command=lambda i=i: show(i))
            btn.pack(fill="x", pady=1)
            navs.append(btn)
        self.tab_play, self.tab_mods, self.tab_store, self.tab_have, self.tab_assets, self.tab_set, self.tab_log = pages
        self.build_play()
        self.build_mods()
        self.build_store()
        self.build_installed()
        self.build_assets()
        self.build_settings()
        self.build_log()
        show(0)

    def build_store(self):
        f = self.tab_store
        ttk.Label(f, text="Tìm mod trên Modrinth (theo phiên bản đang chọn). Cài thêm ít thôi để giữ FPS.",
                  style="Muted.TLabel").pack(anchor="w", padx=16, pady=(14, 6))
        top = ttk.Frame(f)
        top.pack(fill="x", padx=16)
        self.search_var = tk.StringVar()
        e = ttk.Entry(top, textvariable=self.search_var)
        e.pack(side="left", fill="x", expand=True)
        e.bind("<Return>", lambda _: self.search_mods())
        ttk.Button(top, text="Tìm", command=self.search_mods).pack(side="left", padx=(8, 0))

        # danh sách đã chọn nằm dưới cùng, luôn thấy đủ nút (pack trước khung kết quả)
        sel = ttk.Frame(f)
        sel.pack(side="bottom", fill="x", padx=16, pady=(4, 12))
        self.extra_title = ttk.Label(sel, text="", style="Muted.TLabel")
        self.extra_title.pack(anchor="w")
        lrow = ttk.Frame(sel)
        lrow.pack(fill="x", pady=4)
        self.extra_box = tk.Listbox(lrow, height=4, selectmode="extended", exportselection=False, bg=PANEL, fg=TEXT,
                                    relief="flat", highlightthickness=0, selectbackground=ACCENT,
                                    font=("Segoe UI", 10))
        sb = ttk.Scrollbar(lrow, orient="vertical", command=self.extra_box.yview)
        self.extra_box.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.extra_box.pack(side="left", fill="x", expand=True)
        self.extra_box.bind("<Delete>", lambda e: self.remove_mod())
        brow = ttk.Frame(sel)
        brow.pack(fill="x")
        ttk.Button(brow, text="✕  Loại bỏ mod đã chọn", style="Del.TButton", command=self.remove_mod).pack(side="left")
        ttk.Button(brow, text="Bỏ tất cả", command=self.clear_mods).pack(side="left", padx=8)
        ttk.Label(brow, text="Chọn dòng trong danh sách (hoặc bấm “Bỏ” trên thẻ mod)", style="Muted.TLabel").pack(side="left")

        res = ScrollFrame(f)
        res.pack(fill="both", expand=True, padx=(16, 4), pady=8)
        self.mod_results_frame = res.inner
        for c in range(4):
            res.inner.columnconfigure(c, weight=1, uniform="card")
        self.mod_result_images = []
        self.mod_btns = {}
        self.search_gen = 0
        self.refresh_extra()

    def search_mods(self):
        for w in self.mod_results_frame.winfo_children():
            w.destroy()
        self.mod_result_images.clear()
        self.mod_btns.clear()
        self.search_gen += 1
        gen = self.search_gen
        params = urllib.parse.urlencode({
            "query": self.search_var.get(), "limit": 24,
            "facets": json.dumps([["project_type:mod"], ["categories:fabric"], ["versions:" + self.ver_var.get()]])})

        def work():
            try:
                hits = get_json("https://api.modrinth.com/v2/search?" + params)["hits"]
            except Exception as ex:  # noqa
                self.q.put(("msg", ("error", "Không tìm được mod: %s" % ex)))
                return
            with ThreadPoolExecutor(max_workers=8) as ex:  # tải icon song song
                futs = [ex.submit(fetch_icon, h.get("icon_url")) for h in hits]
                for h, fu in zip(hits, futs):
                    if gen != self.search_gen:
                        return
                    self.q.put(("mod_card", (gen, h, fu.result())))

        threading.Thread(target=work, daemon=True).start()

    def add_mod_card(self, gen, hit, img_data):
        if gen != self.search_gen:
            return
        slug, title = hit["slug"], hit["title"]
        i = len(self.mod_results_frame.winfo_children())
        card, btn = make_card(self.mod_results_frame, hit, img_data, self.mod_result_images, "+ Thêm",
                              lambda: self.toggle_mod(slug, title))
        card.grid(row=i // 4, column=i % 4, padx=6, pady=6)
        self.mod_btns[slug] = btn
        self.refresh_extra()

    def toggle_mod(self, slug, title):
        if slug in self.cfg["extra_mods"]:
            self.drop_mods([slug])
            return
        self.cfg["extra_mods"].append(slug)
        self.cfg.setdefault("extra_names", {})[slug] = title
        save_cfg(self.cfg)
        self.refresh_extra()

    def drop_mods(self, slugs):
        for slug in slugs:
            if slug in self.cfg["extra_mods"]:
                self.cfg["extra_mods"].remove(slug)
            self.cfg.setdefault("extra_names", {}).pop(slug, None)
        save_cfg(self.cfg)
        try:
            delete_extra_jars(slugs)  # xoá file ngay, không đợi lần chạy sau
        except OSError:
            messagebox.showwarning(APP_NAME, "Game đang chạy nên chưa xoá được file. "
                                             "Mod sẽ được gỡ ở lần khởi động tới.")
        self.refresh_extra()

    def remove_mod(self):
        slugs = [self.cfg["extra_mods"][i] for i in self.extra_box.curselection()
                 if i < len(self.cfg["extra_mods"])]
        if not slugs:
            messagebox.showinfo(APP_NAME, "Hãy bấm chọn mod trong danh sách bên dưới rồi bấm Loại bỏ.")
            return
        self.drop_mods(slugs)

    def clear_mods(self):
        if self.cfg["extra_mods"] and messagebox.askyesno(APP_NAME, "Bỏ tất cả mod đã chọn thêm?"):
            self.drop_mods(list(self.cfg["extra_mods"]))

    def refresh_extra(self):
        extra, names = self.cfg["extra_mods"], self.cfg.get("extra_names", {})
        self.extra_box.delete(0, "end")
        for slug in extra:
            self.extra_box.insert("end", "%s  (%s)" % (names[slug], slug) if names.get(slug) else slug)
        self.extra_title.config(text="Mod đã chọn thêm (%d)" % len(extra))
        for slug, btn in list(self.mod_btns.items()):
            try:
                on = slug in extra
                btn.config(text="✕  Bỏ" if on else "+ Thêm", style="Del.TButton" if on else "Add.TButton")
            except tk.TclError:
                self.mod_btns.pop(slug, None)

    def build_play(self):
        f = self.tab_play
        ttk.Label(f, text="Chọn nhanh phiên bản", style="Muted.TLabel").pack(anchor="w", padx=16, pady=(16, 6))
        row = ttk.Frame(f)
        row.pack(anchor="w", padx=16)
        self.ver_var = tk.StringVar(value=self.cfg["version"])
        for v in QUICK_VERSIONS:
            ttk.Radiobutton(row, text=v, value=v, variable=self.ver_var, style="Ver.Toolbutton").pack(side="left", padx=(0, 8))

        ttk.Label(f, text="Hoặc chọn phiên bản khác", style="Muted.TLabel").pack(anchor="w", padx=16, pady=(18, 6))
        row2 = ttk.Frame(f)
        row2.pack(anchor="w", padx=16)
        self.combo = ttk.Combobox(row2, width=18, state="readonly", values=[])
        self.combo.pack(side="left")
        self.combo.bind("<<ComboboxSelected>>", lambda e: self.ver_var.set(self.combo.get()))
        self.snap_var = tk.BooleanVar(value=self.cfg["show_snapshots"])
        ttk.Checkbutton(row2, text="Hiện snapshot", variable=self.snap_var, command=self.refresh_combo).pack(side="left", padx=12)

        ttk.Label(f, text="Preset đồ hoạ", style="Muted.TLabel").pack(anchor="w", padx=16, pady=(18, 6))
        self.preset_var = tk.StringVar(value=self.cfg["preset"])
        ttk.Combobox(f, textvariable=self.preset_var, values=list(PRESETS), state="readonly", width=34).pack(anchor="w", padx=16)

        self.fabric_var = tk.BooleanVar(value=self.cfg["fabric"])
        ttk.Checkbutton(f, text="Dùng Fabric + mod tăng FPS (chỉ từ 1.14 trở lên)", variable=self.fabric_var).pack(anchor="w", padx=16, pady=(16, 0))

        bottom = ttk.Frame(f)
        bottom.pack(side="bottom", fill="x", padx=16, pady=16)
        self.status_var = tk.StringVar(value="Sẵn sàng.")
        ttk.Label(bottom, textvariable=self.status_var, style="Muted.TLabel").pack(anchor="w")
        self.pb = ttk.Progressbar(bottom, mode="determinate")
        self.pb.pack(fill="x", pady=8)
        r = ttk.Frame(bottom)
        r.pack(fill="x")
        self.play_btn = ttk.Button(r, text="KHỞI ĐỘNG", style="Accent.TButton", command=self.on_play)
        self.play_btn.pack(side="left", fill="x", expand=True)
        ttk.Button(r, text="Mở thư mục", command=lambda: self.open_dir(ROOT)).pack(side="left", padx=(8, 0), fill="y")

    def build_mods(self):
        f = self.tab_mods
        ttk.Label(f, text="Mod sẽ được tải tự động khi bấm Khởi động (Fabric, Modrinth).",
                  style="Muted.TLabel").pack(anchor="w", padx=16, pady=(14, 4))
        sf = ScrollFrame(f)
        sf.pack(fill="both", expand=True, padx=(16, 4), pady=(0, 8))
        box = sf.inner
        self.mod_vars = {}
        for slug, name, desc, _ in MODS:
            var = tk.BooleanVar(value=self.cfg["mods"].get(slug, False))
            self.mod_vars[slug] = var
            ttk.Checkbutton(box, text=name, variable=var).pack(anchor="w", padx=4, pady=(8, 0))
            ttk.Label(box, text=desc, style="Muted.TLabel", wraplength=520).pack(anchor="w", padx=28)
        ttk.Label(box, text="Fabric API luôn được cài. Mod nào chưa có bản cho phiên bản đang chọn sẽ tự bị bỏ qua.",
                  style="Muted.TLabel", wraplength=520).pack(anchor="w", padx=4, pady=12)

    def build_installed(self):
        f = self.tab_have
        ttk.Label(f, text="Mod đã cài cho phiên bản đang chọn. Bỏ tích để tắt (đừng tắt Fabric API).",
                  style="Muted.TLabel").pack(anchor="w", padx=16, pady=(14, 6))
        ttk.Button(f, text="Làm mới", command=lambda: self.refresh_installed()).pack(anchor="w", padx=16)
        self.have_box = tk.Text(f, bg=BG, bd=0, highlightthickness=0, cursor="arrow")
        self.have_box.pack(fill="both", expand=True, padx=16, pady=8)
        self.ver_var.trace_add("write", lambda *_: self.refresh_installed())
        f.bind("<Map>", lambda e: self.refresh_installed())

    def refresh_installed(self):
        mdir = os.path.join(INSTANCES, self.ver_var.get(), "mods")
        names = sorted(n for n in os.listdir(mdir) if n.endswith((".jar", ".jar.disabled"))) \
            if os.path.isdir(mdir) else []
        box = self.have_box
        box.configure(state="normal")
        box.delete("1.0", "end")
        if not names:
            box.insert("end", "Chưa có mod nào. Hãy bấm Khởi động phiên bản này một lần.")
        for n in names:
            var = tk.BooleanVar(value=n.endswith(".jar"))

            def toggle(n=n, var=var):
                off = set(self.cfg.get("disabled", []))
                off.discard(mod_key(n)) if var.get() else off.add(mod_key(n))
                self.cfg["disabled"] = sorted(off)
                save_cfg(self.cfg)
                try:
                    set_mod(mdir, n, var.get())
                except OSError:
                    messagebox.showwarning(APP_NAME, "Hãy đóng game rồi thử lại.")
                self.refresh_installed()

            box.window_create("end", window=ttk.Checkbutton(
                box, text=re.sub(r"\.disabled$", "", n), variable=var, command=toggle))
            box.insert("end", "\n")
        box.configure(state="disabled")

    def build_assets(self):
        f = self.tab_assets
        ttk.Label(f, text="Bấm “Tải” trên một gói: launcher tự tải đúng bản cho phiên bản đang chọn ở tab Chơi và cài luôn.",
                  style="Muted.TLabel", wraplength=600).pack(anchor="w", padx=16, pady=(14, 6))
        top = ttk.Frame(f)
        top.pack(fill="x", padx=16)
        self.asset_type = tk.StringVar(value="resourcepack")
        kind = ttk.Combobox(top, textvariable=self.asset_type, state="readonly", width=14,
                            values=["resourcepack", "datapack"])
        kind.pack(side="left")
        kind.bind("<<ComboboxSelected>>", lambda e: self.search_assets())
        self.asset_q = tk.StringVar()
        e = ttk.Entry(top, textvariable=self.asset_q)
        e.pack(side="left", fill="x", expand=True, padx=8)
        e.bind("<Return>", lambda _: self.search_assets())
        ttk.Button(top, text="Tìm", command=self.search_assets).pack(side="left")

        info = ttk.Frame(f)
        info.pack(fill="x", padx=16, pady=(8, 0))
        self.pack_ver_lbl = ttk.Label(info, text="", font=("Segoe UI", 10, "bold"), foreground=ACCENT)
        self.pack_ver_lbl.pack(side="left")
        ttk.Label(info, text="   Datapack cài vào:", style="Muted.TLabel").pack(side="left")
        self.world_var = tk.StringVar(value=ALL_WORLDS)
        self.world_combo = ttk.Combobox(info, textvariable=self.world_var, state="readonly", width=26, values=[ALL_WORLDS])
        self.world_combo.pack(side="left", padx=8)
        self.pack_status = ttk.Label(f, text="", style="Muted.TLabel", wraplength=600, justify="left")
        self.pack_status.pack(anchor="w", padx=16, pady=(4, 0))

        # bản đồ nằm dưới cùng
        mp = ttk.Frame(f)
        mp.pack(side="bottom", fill="x", padx=16, pady=(4, 12))
        ttk.Label(mp, text="Bản đồ: Modrinth không có bản đồ, hãy dán link tải trực tiếp (.zip) hoặc chọn file .zip đã tải. "
                           "Launcher tự tìm level.dat và cài vào đúng phiên bản.",
                  style="Muted.TLabel", wraplength=600, justify="left").pack(anchor="w")
        mrow = ttk.Frame(mp)
        mrow.pack(fill="x", pady=4)
        self.map_var = tk.StringVar()
        me = ttk.Entry(mrow, textvariable=self.map_var)
        me.pack(side="left", fill="x", expand=True)
        me.bind("<Return>", lambda _: self.on_map(self.map_var.get().strip()))
        ttk.Button(mrow, text="Tải từ link", style="Add.TButton",
                   command=lambda: self.on_map(self.map_var.get().strip())).pack(side="left", padx=6)
        ttk.Button(mrow, text="Chọn file .zip...", command=self.on_map_file).pack(side="left")
        brow = ttk.Frame(mp)
        brow.pack(fill="x")
        ttk.Button(brow, text="Planet Minecraft ↗", command=lambda: webbrowser.open("https://www.planetminecraft.com/maps/")).pack(side="left")
        ttk.Button(brow, text="MinecraftMaps ↗", command=lambda: webbrowser.open("https://www.minecraftmaps.com/")).pack(side="left", padx=6)
        ttk.Button(brow, text="Mở thư mục thế giới", command=lambda: self.open_dir(
            os.path.join(INSTANCES, self.ver_var.get(), "saves"))).pack(side="left")

        res = ScrollFrame(f)
        res.pack(fill="both", expand=True, padx=(16, 4), pady=8)
        self.asset_frame = res.inner
        for c in range(4):
            res.inner.columnconfigure(c, weight=1, uniform="card")
        self.asset_images = []
        self.pack_btns = {}
        self.asset_gen = 0
        self._assets_first = True
        self.ver_var.trace_add("write", lambda *_: self.sync_pack_ver())
        f.bind("<Map>", self.on_assets_show)
        self.sync_pack_ver()

    def on_assets_show(self, _=None):
        self.sync_pack_ver()
        if self._assets_first:  # lần đầu mở tab: hiện sẵn gói phổ biến
            self._assets_first = False
            self.search_assets()

    def sync_pack_ver(self):
        mc = self.ver_var.get()
        self.pack_ver_lbl.config(text="Cài cho Minecraft %s" % mc)
        worlds = list_worlds(mc)
        self.world_combo["values"] = [ALL_WORLDS] + worlds
        if self.world_var.get() not in [ALL_WORLDS] + worlds:
            self.world_var.set(ALL_WORLDS)

    def search_assets(self):
        for w in self.asset_frame.winfo_children():
            w.destroy()
        self.asset_images.clear()
        self.pack_btns.clear()
        self.asset_gen += 1
        gen, kind, mc, text = self.asset_gen, self.asset_type.get(), self.ver_var.get(), self.asset_q.get()
        self.pack_status.config(text="Đang tìm...")

        def query(with_version):
            facets = [["project_type:" + kind]] + ([["versions:" + mc]] if with_version else [])
            p = {"query": text, "limit": 24, "facets": json.dumps(facets)}
            if not text.strip():
                p["index"] = "downloads"
            return get_json("https://api.modrinth.com/v2/search?" + urllib.parse.urlencode(p))["hits"]

        def work():
            try:
                hits, note = query(True), ""
                if not hits:
                    hits = query(False)
                    note = "Không có gói nào ghi rõ hỗ trợ %s - hiện kết quả chung, launcher sẽ dùng bản gần nhất." % mc
            except Exception as ex:  # noqa
                self.q.put(("msg", ("error", "Không tìm được: %s" % ex)))
                return
            self.q.put(("pack_status", note or "%d kết quả cho Minecraft %s." % (len(hits), mc)))
            with ThreadPoolExecutor(max_workers=8) as ex:
                futs = [ex.submit(fetch_icon, h.get("icon_url")) for h in hits]
                for h, fu in zip(hits, futs):
                    if gen != self.asset_gen:
                        return
                    self.q.put(("asset", (gen, h, fu.result())))

        threading.Thread(target=work, daemon=True).start()

    def add_asset_card(self, gen, hit, img_data):
        if gen != self.asset_gen:
            return
        i = len(self.asset_frame.winfo_children())
        slug, title, holder = hit["slug"], hit["title"], []
        card, btn = make_card(self.asset_frame, hit, img_data, self.asset_images, "⬇  Tải",
                              lambda: self.install_asset(slug, title, holder[0]))
        holder.append(btn)
        card.grid(row=i // 4, column=i % 4, padx=6, pady=6)

    def install_asset(self, slug, title, btn):
        kind, mc = self.asset_type.get(), self.ver_var.get()
        world = self.world_var.get()
        btn.config(text="Đang tải...", state="disabled")
        self.pack_status.config(text="Đang tải %s cho %s..." % (title, mc))

        def work():
            try:
                msg = install_pack(kind, slug, mc, world, Ctx(self.q))
                self.q.put(("pack_btn", (btn, "✓ Đã cài", "normal")))
                self.q.put(("pack_status", msg))
                self.q.put(("worlds", None))
            except Exception as e:  # noqa
                self.q.put(("pack_btn", (btn, "Thử lại", "normal")))
                self.q.put(("pack_status", "Lỗi: %s" % e))

        threading.Thread(target=work, daemon=True).start()

    def on_map(self, src):
        if not src:
            messagebox.showinfo(APP_NAME, "Dán link tải trực tiếp (.zip) vào ô, hoặc bấm Chọn file .zip.")
            return
        mc = self.ver_var.get()
        self.pack_status.config(text="Đang cài bản đồ...")

        def work():
            try:
                self.q.put(("pack_status", install_map(src, mc, Ctx(self.q))))
                self.q.put(("worlds", None))
            except Exception as e:  # noqa
                self.q.put(("pack_status", "Lỗi: %s" % e))

        threading.Thread(target=work, daemon=True).start()

    def on_map_file(self):
        file = filedialog.askopenfilename(title="Chọn bản đồ (.zip)", filetypes=[("Zip", "*.zip")])
        if file:
            self.on_map(file)

    def build_settings(self):
        host = ScrollFrame(self.tab_set)
        host.pack(fill="both", expand=True)
        f = host.inner
        g = ttk.Frame(f)
        g.pack(fill="x", padx=16, pady=14)
        g.columnconfigure(1, weight=1)

        ttk.Label(g, text="Tên người chơi").grid(row=0, column=0, sticky="w", pady=6)
        self.user_var = tk.StringVar(value=self.cfg["username"])
        ttk.Entry(g, textvariable=self.user_var, width=24).grid(row=0, column=1, sticky="w", pady=6)

        mx = max(2048, total_ram_mb() - 1536)
        ttk.Label(g, text="RAM cho game").grid(row=1, column=0, sticky="w", pady=6)
        rf = ttk.Frame(g)
        rf.grid(row=1, column=1, sticky="we", pady=6)
        self.ram_var = tk.IntVar(value=int(self.cfg["ram_mb"]))
        self.ram_lbl = ttk.Label(rf, text="")
        ttk.Scale(rf, from_=1024, to=mx, variable=self.ram_var, command=self.on_ram).pack(side="left", fill="x", expand=True)
        self.ram_lbl.pack(side="left", padx=10)
        self.on_ram()

        ttk.Label(g, text="Tham số JVM thêm").grid(row=2, column=0, sticky="w", pady=6)
        self.jvm_var = tk.StringVar(value=self.cfg["jvm_extra"])
        ttk.Entry(g, textvariable=self.jvm_var).grid(row=2, column=1, sticky="we", pady=6)

        ttk.Label(g, text="Thư mục dữ liệu").grid(row=3, column=0, sticky="w", pady=6)
        ttk.Label(g, text=ROOT, style="Muted.TLabel").grid(row=3, column=1, sticky="w", pady=6)

        ttk.Label(g, text="Link GitHub (nhiều link cách nhau dấu phẩy)").grid(row=4, column=0, sticky="w", pady=6)
        self.repo_var = tk.StringVar(value=self.cfg.get("hud_repo") or DEFAULT_HUD_REPO)
        ttk.Entry(g, textvariable=self.repo_var).grid(row=4, column=1, sticky="we", pady=6)


        ttk.Separator(f).pack(fill="x", padx=16, pady=8)
        ttk.Label(f, text="Tài khoản Microsoft (tuỳ chọn - cần cho server premium)", style="Muted.TLabel").pack(anchor="w", padx=16)
        m = ttk.Frame(f)
        m.pack(fill="x", padx=16, pady=8)
        m.columnconfigure(1, weight=1)
        ttk.Label(m, text="Azure Client ID").grid(row=0, column=0, sticky="w", pady=4)
        self.cid_var = tk.StringVar(value=self.cfg["ms_client_id"])
        ttk.Entry(m, textvariable=self.cid_var).grid(row=0, column=1, sticky="we", pady=4)
        self.use_ms_var = tk.BooleanVar(value=self.cfg["use_ms"])
        ttk.Checkbutton(m, text="Dùng tài khoản Microsoft thay vì offline", variable=self.use_ms_var).grid(row=1, column=1, sticky="w", pady=4)
        self.ms_lbl = ttk.Label(m, text=("Đã đăng nhập: " + self.cfg["ms_name"]) if self.cfg["ms_refresh"] else "Chưa đăng nhập",
                                style="Muted.TLabel")
        self.ms_lbl.grid(row=2, column=1, sticky="w")
        ttk.Button(m, text="Đăng nhập Microsoft", command=self.on_ms_login).grid(row=3, column=1, sticky="w", pady=6)

        ttk.Separator(f).pack(fill="x", padx=16, pady=8)
        ttk.Label(f, text="Khởi động nhanh: launcher nhớ kết quả kiểm tra file/mod. Nếu game báo thiếu file, bấm nút dưới.",
                  style="Muted.TLabel", wraplength=560).pack(anchor="w", padx=16)
        ttk.Button(f, text="Kiểm tra & sửa file game (lần chạy tới)", command=self.on_reset_cache).pack(anchor="w", padx=16, pady=8)

    # --- cape
    def cape_label(self):
        ch = self.cfg.get("cape_choice")
        if ch is None:
            return CAPE_KEEP
        if ch == "":
            return CAPE_NONE
        return next((c["alias"] for c in self.cfg.get("capes_cache", []) if c["id"] == ch), CAPE_KEEP)

    def on_cape_pick(self, _=None):
        v = self.cape_var.get()
        if v == CAPE_KEEP:
            ch = None
        elif v == CAPE_NONE:
            ch = ""
        else:
            ch = next((c["id"] for c in self.cfg.get("capes_cache", []) if c["alias"] == v), None)
        self.cfg["cape_choice"] = ch
        save_cfg(self.cfg)

    def on_load_capes(self):
        cid = self.cid_var.get().strip()
        refresh = load_cfg().get("ms_refresh") or self.cfg.get("ms_refresh", "")
        ctx = Ctx(self.q)

        def work():
            try:
                if not (cid and refresh):
                    raise RuntimeError("Hãy đăng nhập Microsoft trước (mục phía trên).")
                t = ms_refresh(cid, refresh)
                if "access_token" not in t:
                    raise RuntimeError("Phiên Microsoft hết hạn - hãy đăng nhập lại.")
                disk = load_cfg()  # refresh token đổi mỗi lần dùng, phải lưu lại
                disk["ms_refresh"] = self.cfg["ms_refresh"] = t.get("refresh_token", refresh)
                save_cfg(disk)
                p = ms_to_minecraft(t["access_token"])
                prof = get_json(MC_PROFILE, headers={"Authorization": "Bearer " + p["token"]})
                self.q.put(("capes", [{"id": c["id"], "alias": c.get("alias") or c["id"][:6]}
                                      for c in prof.get("capes", [])]))
            except Exception as e:  # noqa
                ctx.msg("error", "Không tải được cape: %s" % e)

        threading.Thread(target=work, daemon=True).start()

    def on_reset_cache(self):
        clear_caches()
        messagebox.showinfo(APP_NAME, "Xong. Lần khởi động tới launcher sẽ kiểm tra lại toàn bộ file và mod (chậm hơn một chút, một lần).")

    def build_log(self):
        self.log_n = 0
        self.logbox = tk.Text(self.tab_log, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat",
                              font=("Consolas", 9), wrap="word")
        self.logbox.pack(fill="both", expand=True, padx=8, pady=8)

    # --- helpers
    def on_ram(self, _=None):
        v = int(round(float(self.ram_var.get()) / 256) * 256)
        self.ram_var.set(v)
        self.ram_lbl.config(text="%.2f GB" % (v / 1024))

    def open_dir(self, p):
        os.makedirs(p, exist_ok=True)
        try:
            if IS_WIN:
                os.startfile(p)  # noqa
            else:
                subprocess.Popen(["xdg-open" if sys.platform != "darwin" else "open", p])
        except Exception:
            pass

    def load_versions(self):
        try:
            self.q.put(("versions", get_manifest()["versions"]))
        except Exception as e:  # noqa
            self.q.put(("log", "Không tải được danh sách phiên bản: %s" % e))

    def refresh_combo(self):
        vs = [v["id"] for v in self.all_versions if self.snap_var.get() or v["type"] == "release"]
        self.combo["values"] = vs

    def set_busy(self, b):
        self.busy = b
        self.play_btn.config(state="disabled" if b else "normal", text="ĐANG CHẠY..." if b else "KHỞI ĐỘNG")

    def collect(self):
        name = self.user_var.get().strip()
        if not re.fullmatch(r"[A-Za-z0-9_]{3,16}", name):
            messagebox.showerror(APP_NAME, "Tên người chơi phải dài 3-16 ký tự, chỉ gồm chữ, số và dấu _.")
            return None
        c = self.cfg
        disk = load_cfg()  # giữ những gì tiến trình mở game đã lưu
        for key in ("applied", "of_asked", "skin_uploaded", "cape_applied", "ms_refresh"):
            if key in disk:
                c[key] = disk[key]
        c.update({
            "username": name, "version": self.ver_var.get(), "preset": self.preset_var.get(),
            "fabric": self.fabric_var.get(), "ram_mb": int(self.ram_var.get()),
            "jvm_extra": self.jvm_var.get(), "ms_client_id": self.cid_var.get().strip(),
            "use_ms": self.use_ms_var.get(), "hud_repo": self.repo_var.get().strip(), "use_client": self.client_var.get(), "show_snapshots": self.snap_var.get(),
            "mods": {k: v.get() for k, v in self.mod_vars.items()},
        })
        save_cfg(c)
        return json.loads(json.dumps(c))

    def on_play(self):
        if self.busy:
            return
        snap = self.collect()
        if not snap:
            return
        self.set_busy(True)
        self.pb["value"] = 0
        threading.Thread(target=run_game, args=(snap, Ctx(self.q)), daemon=True).start()

    def on_ms_login(self):
        cid = self.cid_var.get().strip()
        if not cid:
            messagebox.showinfo(APP_NAME, "Cần Azure Client ID của ứng dụng bạn tự đăng ký (portal.azure.com -> App registrations, "
                                          "hỗ trợ tài khoản cá nhân Microsoft, bật 'public client flows').")
            return
        ctx = Ctx(self.q)

        def work():
            try:
                t = ms_device_login(cid, ctx)
                prof = ms_to_minecraft(t["access_token"])
                self.cfg.update({"ms_client_id": cid, "ms_refresh": t.get("refresh_token", ""),
                                 "ms_name": prof["name"], "use_ms": True})
                save_cfg(self.cfg)
                self.q.put(("ms_ok", prof["name"]))
            except Exception as e:  # noqa
                ctx.log("Đăng nhập thất bại: %s" % e)
                ctx.msg("error", "Đăng nhập thất bại: %s" % e)

        threading.Thread(target=work, daemon=True).start()

    def pump(self):
        t0, n, see = time.time(), 0, False
        try:
            while time.time() - t0 < 0.03:  # tối đa ~30ms mỗi lượt để giao diện luôn mượt
                k, v = self.q.get_nowait()
                n += 1
                see |= self.handle(k, v)
        except queue.Empty:
            pass
        try:
            if see:
                self.logbox.see("end")
            self.after(15 if n else 100, self.pump)
        except tk.TclError:  # cửa sổ đã đóng (vd. đang tự cập nhật)
            pass

    def handle(self, k, v):
        if k == "log":
            self.logbox.insert("end", v + "\n")
            self.log_n += 1
            if self.log_n > 3000:  # nhật ký game rất dài, cắt bớt cho nhẹ
                self.logbox.delete("1.0", "1001.0")
                self.log_n -= 1000
            if not v.startswith(("[", " ")) and len(v) < 90:
                self.status_var.set(v)
            return True
        if k == "progress":
            d, t, label = v
            self.pb["maximum"] = t
            self.pb["value"] = d
            self.status_var.set("%s: %d/%d" % (label, d, t))
        elif k == "msg":
            (messagebox.showerror if v[0] == "error" else messagebox.showinfo)(APP_NAME, v[1])
        elif k == "versions":
            self.all_versions = v
            self.refresh_combo()
        elif k == "mod_card":
            self.add_mod_card(*v)
        elif k == "asset":
            self.add_asset_card(*v)
        elif k == "pack_btn":
            try:
                v[0].config(text=v[1], state=v[2])
            except tk.TclError:
                pass
        elif k == "pack_status":
            self.pack_status.config(text=v)
        elif k == "worlds":
            self.sync_pack_ver()
        elif k == "capes":
            self.cfg["capes_cache"] = v
            save_cfg(self.cfg)
            self.cape_combo["values"] = [CAPE_KEEP, CAPE_NONE] + [x["alias"] for x in v]
            if not v:
                messagebox.showinfo(APP_NAME, "Tài khoản này chưa có cape nào.")
        elif k == "ms_ok":
            self.ms_lbl.config(text="Đã đăng nhập: " + v)
            self.use_ms_var.set(True)
        elif k == "update_prompt":
            self.prompt_update(v)
        elif k == "quit":
            self.destroy()
        elif k == "done":
            self.set_busy(False)
            self.status_var.set("Sẵn sàng.")
        return False


def main():
    if tk is None:
        print("Python của bạn thiếu tkinter. Hãy cài lại Python từ python.org (giữ tick 'tcl/tk and IDLE').")
        return 1
    App().mainloop()
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--overlay":
        run_overlay(int(sys.argv[2]))
        sys.exit(0)
    sys.exit(main())
