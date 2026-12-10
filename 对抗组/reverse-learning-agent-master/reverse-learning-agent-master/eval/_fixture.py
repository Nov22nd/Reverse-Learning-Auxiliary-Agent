"""测试夹具：构造内存中的教学虚构 APK（标准库 zipfile）。

避免每个测试重复打包逻辑；所有样例均为虚构（INV-05）。
"""

from __future__ import annotations

import io
import os
import tempfile
import zipfile


def write_apk(
    directory: str,
    sample_id: str = "fixture",
    manifest: str | None = None,
    dex_entries: str | None = None,
) -> str:
    """在 directory 下写入一个 fixture APK，返回文件路径。"""
    manifest = manifest or DEFAULT_MANIFEST
    dex_entries = dex_entries or DEFAULT_DEX

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("AndroidManifest.xml", manifest)
        zf.writestr("classes.dex.txt", dex_entries)
    path = os.path.join(directory, f"{sample_id}.apk")
    with open(path, "wb") as f:
        f.write(buf.getvalue())
    return path


def make_tmp_apk(sample_id: str = "fixture") -> str:
    """创建临时目录并写入 fixture APK，返回 APK 路径（临时目录由调用方清理）。"""
    tmp = make_tmp_dir()
    return write_apk(tmp, sample_id)


def make_tmp_dir() -> str:
    """创建测试用可写临时目录（临时目录由调用方清理）。

    `tempfile.mkdtemp()` 在部分受限环境（受限令牌 / 沙箱 / 严格 ACL）下会建立
    仅属主可访问的 0700 目录，随后子进程写入即 EACCES。这里先做一次可写性探测，
    不可写时回退到系统临时目录或当前工作目录下普通权限的目录，保证测试可回归。
    """
    path = tempfile.mkdtemp()
    try:
        probe = os.path.join(path, ".writable-probe")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.unlink(probe)
        return path
    except OSError:
        pass

    for base in (tempfile.gettempdir(), os.getcwd()):
        alt = os.path.join(base, "revagent-test-" + os.urandom(4).hex())
        try:
            os.makedirs(alt, exist_ok=True)
            return alt
        except OSError:
            continue
    raise RuntimeError("无法创建可写的测试临时目录")


DEFAULT_MANIFEST = """<?xml version="1.0" encoding="utf-8"?>
<manifest package="com.example.synth.demo"
    xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.INTERNET" />
    <application android:label="SynthDemo">
        <activity
            android:name="com.example.synth.demo.MainActivity"
            android:exported="true" />
        <service
            android:name="com.example.synth.demo.SyncService"
            android:exported="false" />
    </application>
</manifest>
"""

DEFAULT_DEX = """com.example.synth.demo.MainActivity
  onCreate()
  onClickOpen()
com.example.synth.demo.SyncService
  onStartCommand()
  uploadNote()
HttpClient.post("https://api.example-synth.local/notes")
SharedPreferences.getSharedPreferences("settings", MODE_PRIVATE)
if (isNetworkAvailable) { SyncService.start() }
"""
