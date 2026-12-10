"""生成教学虚构 APK 样例（标准库 zipfile）。

每个样例为真实 ZIP 包，内含：
- AndroidManifest.xml：教学可读清单文本（教师预导出格式）；
- classes.dex.txt：教师预导出的类/方法名清单（非反编译字节码）。

样例全部为虚构，不来自任何真实软件（INV-05）。ZIP 条目使用固定时间戳，
保证同一脚本重复运行得到字节一致的样例（可复现）。

运行：
    python tools/build_samples.py                # 生成全部样例
    python tools/build_samples.py sample_ce01    # 只生成指定样例
"""

from __future__ import annotations

import io
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES_DIR = os.path.join(ROOT, "samples")

# 固定时间戳：同一内容重复打包得到同一哈希（便于核对样例来源哈希 INV-05）
_ZIP_DATE = (2026, 1, 1, 0, 0, 0)

MANIFEST_01 = """<?xml version="1.0" encoding="utf-8"?>
<manifest package="com.example.synth.notes"
    xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.READ_EXTERNAL_STORAGE" />

    <application android:label="SynthNotes">
        <activity
            android:name="com.example.synth.notes.MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
            </intent-filter>
        </activity>
        <activity
            android:name="com.example.synth.notes.EditorActivity"
            android:exported="false" />
        <service
            android:name="com.example.synth.notes.SyncService"
            android:exported="false" />
    </application>
</manifest>
"""

DEX_ENTRIES_01 = """com.example.synth.notes.MainActivity
  onCreate()
  onClickOpen()
  onReceive()
com.example.synth.notes.EditorActivity
  onCreate()
  saveNote()
com.example.synth.notes.SyncService
  onStartCommand()
  uploadNote()
HttpClient.post("https://api.example-synth.local/notes")
SharedPreferences.getSharedPreferences("notes", MODE_PRIVATE)
SQLiteOpenHelper("notes.db")
if (isNetworkAvailable) { SyncService.start() }
"""

# CE-01 反例样例：导出组件在入口清单里带有回调/定时特征，外观与"内部定时回调"高度相似
MANIFEST_CE01 = """<?xml version="1.0" encoding="utf-8"?>
<manifest package="com.example.synth.tasksched"
    xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED" />

    <application android:label="SynthTaskSched">
        <activity
            android:name="com.example.synth.tasksched.OverlayButton"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <action android:name="com.example.synth.tasksched.action.OPEN" />
            </intent-filter>
        </activity>
        <service
            android:name="com.example.synth.tasksched.KeepAliveService"
            android:exported="false" />
    </application>
</manifest>
"""

DEX_ENTRIES_CE01 = """com.example.synth.tasksched.OverlayButton
  onCreate()
  onReceive()
  onClick()
com.example.synth.tasksched.KeepAliveService
  onStartCommand()
  scheduleTimer()
  Handler.postDelayed(...)
AlarmManager.setRepeating(...)
if (isTimerEnabled) { KeepAliveService.start() }
"""

# sample_02：记账类样例（全部组件均非导出），用于覆盖“权限 + 端点 + 存储 + 回调”四类模式
MANIFEST_02 = """<?xml version="1.0" encoding="utf-8"?>
<manifest package="com.example.synth.ledger"
    xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />
    <uses-permission android:name="android.permission.WRITE_EXTERNAL_STORAGE" />

    <application android:label="SynthLedger">
        <activity
            android:name="com.example.synth.ledger.LedgerListActivity"
            android:exported="false" />
        <activity
            android:name="com.example.synth.ledger.LedgerEditActivity"
            android:exported="false" />
        <service
            android:name="com.example.synth.ledger.ReportService"
            android:exported="false" />
        <receiver
            android:name="com.example.synth.ledger.NetworkChangeReceiver"
            android:exported="false" />
    </application>
</manifest>
"""

DEX_ENTRIES_02 = """com.example.synth.ledger.LedgerListActivity
  onCreate()
  onItemClick()
com.example.synth.ledger.LedgerEditActivity
  onCreate()
  onSave()
com.example.synth.ledger.ReportService
  onStartCommand()
  buildReport()
com.example.synth.ledger.NetworkChangeReceiver
  onReceive()
HttpClient.post("https://report.example-synth.local/v2/ledger")
SQLiteOpenHelper("ledger.db")
getFilesDir("exports")
SharedPreferences.getSharedPreferences("ledger_cfg", MODE_PRIVATE)
if (hasNetwork) { ReportService.start() }
"""

SAMPLES: dict[str, tuple[str, str]] = {
    "sample_01": (MANIFEST_01, DEX_ENTRIES_01),
    "sample_ce01": (MANIFEST_CE01, DEX_ENTRIES_CE01),
    "sample_02": (MANIFEST_02, DEX_ENTRIES_02),
}


def _writestr(zf: zipfile.ZipFile, name: str, data: str) -> None:
    """以固定时间戳写入条目，保证重复打包字节一致。"""
    info = zipfile.ZipInfo(name, date_time=_ZIP_DATE)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    zf.writestr(info, data)


def build_sample(sample_id: str) -> str:
    manifest, dex_entries = SAMPLES[sample_id]
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    apk_path = os.path.join(SAMPLES_DIR, f"{sample_id}.apk")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        _writestr(zf, "AndroidManifest.xml", manifest)
        _writestr(zf, "classes.dex.txt", dex_entries)
    with open(apk_path, "wb") as f:
        f.write(buf.getvalue())
    return apk_path


def main(argv: list[str] | None = None) -> None:
    targets = list(argv or []) or list(SAMPLES)
    unknown = [t for t in targets if t not in SAMPLES]
    if unknown:
        print(f"未知样例：{', '.join(unknown)}；可选：{', '.join(SAMPLES)}", file=sys.stderr)
        raise SystemExit(2)
    for sample_id in targets:
        print(f"written: {build_sample(sample_id)}")


if __name__ == "__main__":
    main(sys.argv[1:])