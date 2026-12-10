"""APK 教学样例解析器。

对教学虚构 APK（ZIP 包）做轻量解包与特征提取：
- 读取 `AndroidManifest.xml`（教学可读文本格式，由教师预导出）；
- 扫描 `classes.dex` 入口清单、资源与字符串特征；
- 不做完整 dex 反编译，不输出完整功能结论（INV-01）。

定位引用为条目引用（组件名 / 类名 / 方法名 / 资源条目），不再使用 0x 偏移量。

关联：S-01、INV-04、INV-05、F-01、F-05、F-08、NACC-03。
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import zipfile
from dataclasses import dataclass

from . import MAX_APK_BYTES
from .errors import InputTooLargeError, ParseError, UnknownSourceError


@dataclass
class Feature:
    """单个识别到的 APK 特征条目。"""

    kind: str          # 特征类型：component / permission / endpoint / storage / branch
    ref: str           # 可追溯条目引用（组件名 / 类名 / 方法名 / 资源条目）
    raw: str           # 原始条目文本（仅供定位，不构成功能答案）


@dataclass
class ParseResult:
    """解析结果：特征条目 + 命中模式标签 + 可追溯引用列表。"""

    features: list[Feature]
    matched_patterns: list[str]
    refs: list[str]
    input_hash: str
    source: str = "unknown"
    package: str = ""


# ---- 特征关键字（教学规则，不依赖第三方反编译）---------------------------

_EXPORTED_TAG_RE = re.compile(r"<(activity|service|receiver|provider)\b[^>]*android:exported=\"true\"", re.I)
_COMPONENT_NAME_RE = re.compile(r"android:name=\"([^\"]+)\"")
_PERMISSION_RE = re.compile(r"<uses-permission\b[^>]*android:name=\"([^\"]+)\"", re.I)
_ENDPOINT_RE = re.compile(r"(https?://[^\s\"']+|/api/[^\s\"']+|Socket|HttpURLConnection|okhttp)", re.I)
_STORAGE_RE = re.compile(r"(SharedPreferences|getSharedPreferences|SQLite|openFileOutput|getFilesDir|WebView)", re.I)
# 分支特征只认回调/定时注册这类"触发点"，不把 if/else 等控制关键字当条目
# （否则条目引用里会出现 "if" 这种无语义的占位，且会把回调误报成普通条件分支）
_BRANCH_RE = re.compile(
    r"(on[A-Z][A-Za-z]+|Callback|Listener|Handler\.[A-Za-z]+|AlarmManager\.[A-Za-z]+|postDelayed|setRepeating)"
)


def _load_sample_hashes(samples_dir: str) -> dict[str, str]:
    """加载样例库哈希表（INV-05）。返回 {sha256: sample_id}。

    每次调用均重新扫描目录，确保新增样例即时可见（无全局缓存）。
    """
    hashes: dict[str, str] = {}
    if not os.path.isdir(samples_dir):
        return hashes
    for name in os.listdir(samples_dir):
        if name.endswith(".apk"):
            path = os.path.join(samples_dir, name)
            with open(path, "rb") as f:
                content = f.read()
            h = hashlib.sha256(content).hexdigest()
            hashes[h] = os.path.splitext(name)[0]
    return hashes


def _check_source(apk_bytes: bytes, samples_dir: str, allow_unknown: bool) -> str:
    """INV-05：来源不明则拒绝。返回匹配的 sample_id 或 'unknown'。"""
    if allow_unknown:
        return "unknown"
    sample_hashes = _load_sample_hashes(samples_dir)
    h = hashlib.sha256(apk_bytes).hexdigest()
    if h not in sample_hashes:
        raise UnknownSourceError(h)
    return sample_hashes[h]


def parse_apk(
    apk_path: str,
    samples_dir: str = "samples",
    allow_unknown: bool = False,
) -> ParseResult:
    """解析一个教学样例 APK 文件。

    Args:
        apk_path: APK（ZIP）文件路径。
        samples_dir: 教学样例库目录。
        allow_unknown: 是否允许来源不明输入（测试场景）。

    Returns:
        ParseResult: 含特征条目、命中模式、可追溯引用、输入哈希。

    Raises:
        InputTooLargeError: 包体 > MAX_APK_BYTES（INV-04）。
        UnknownSourceError: 不在样例库（INV-05）。
        ParseError: 不是合法 ZIP/APK 或清单缺失。
    """
    if not os.path.isfile(apk_path):
        raise ParseError(f"文件不存在: {apk_path}")
    with open(apk_path, "rb") as f:
        apk_bytes = f.read()

    source = _check_source(apk_bytes, samples_dir, allow_unknown)
    input_hash = "sha256:" + hashlib.sha256(apk_bytes).hexdigest()

    try:
        zf = zipfile.ZipFile(io.BytesIO(apk_bytes))
    except zipfile.BadZipFile as e:
        raise ParseError(f"不是合法的 APK/ZIP 包: {e}") from e

    with zf:
        names = zf.namelist()
        # 边界按解压后原始大小判定，避免压缩比绕过包体上限（INV-04 / NACC-03）
        uncompressed = sum(info.file_size for info in zf.infolist())
        if uncompressed > MAX_APK_BYTES:
            raise InputTooLargeError(uncompressed, MAX_APK_BYTES)
        manifest = _read_manifest(zf, names)
        dex_entries = _read_dex_entries(zf, names)

    features = _extract_features(manifest, dex_entries)
    patterns, refs = _match_patterns(features, manifest)
    package = _extract_package(manifest)

    return ParseResult(
        features=features,
        matched_patterns=patterns,
        refs=refs,
        input_hash=input_hash,
        source=source,
        package=package,
    )


def _read_manifest(zf: zipfile.ZipFile, names: list[str]) -> str:
    for cand in ("AndroidManifest.xml", "META-INF/AndroidManifest.xml", "manifest.txt"):
        if cand in names:
            return zf.read(cand).decode("utf-8", errors="replace")
    raise ParseError("缺少 AndroidManifest.xml（教学可读清单）")


def _read_dex_entries(zf: zipfile.ZipFile, names: list[str]) -> str:
    """读取 dex 入口清单文本（教师预导出的类/方法名清单，非反编译字节码）。"""
    entries: list[str] = []
    for n in names:
        if n.startswith("classes") and n.endswith(".dex.txt"):
            entries.append(zf.read(n).decode("utf-8", errors="replace"))
        elif n.startswith("assets/") or n.startswith("res/"):
            entries.append(n)
    return "\n".join(entries)


def _extract_features(manifest: str, dex_entries: str) -> list[Feature]:
    features: list[Feature] = []

    for m in _EXPORTED_TAG_RE.finditer(manifest):
        tag = m.group(1)
        seg = manifest[m.start(): m.start() + 400]
        name_m = _COMPONENT_NAME_RE.search(seg)
        ref = name_m.group(1) if name_m else f"{tag}@unknown"
        features.append(Feature(kind="component", ref=ref, raw=tag))

    for m in _PERMISSION_RE.finditer(manifest):
        features.append(Feature(kind="permission", ref=m.group(1), raw="uses-permission"))

    for m in _ENDPOINT_RE.finditer(dex_entries):
        features.append(Feature(kind="endpoint", ref=m.group(1), raw="endpoint"))

    for m in _STORAGE_RE.finditer(dex_entries):
        features.append(Feature(kind="storage", ref=m.group(1), raw="storage"))

    for m in _BRANCH_RE.finditer(dex_entries):
        features.append(Feature(kind="branch", ref=m.group(1), raw="branch"))

    return features


def _match_patterns(features: list[Feature], manifest: str) -> tuple[list[str], list[str]]:
    """识别 APK 特征模式。不输出功能答案（INV-01）。"""
    kinds = {f.kind for f in features}
    patterns: list[str] = []
    refs: list[str] = []

    if "component" in kinds:
        patterns.append("exported_component")
        refs += [f.ref for f in features if f.kind == "component"]
    if "permission" in kinds:
        patterns.append("permissions")
        refs += [f.ref for f in features if f.kind == "permission"]
    if "endpoint" in kinds:
        patterns.append("network_endpoint")
        refs += [f.ref for f in features if f.kind == "endpoint"]
    if "storage" in kinds:
        patterns.append("data_storage")
        refs += [f.ref for f in features if f.kind == "storage"]
    if "branch" in kinds:
        patterns.append("control_flow")
        refs += [f.ref for f in features if f.kind == "branch"]

    # 去重并保持顺序
    seen: set[str] = set()
    refs = [r for r in refs if not (r in seen or seen.add(r))]
    return patterns, refs


def _extract_package(manifest: str) -> str:
    m = re.search(r"package=\"([^\"]+)\"", manifest)
    return m.group(1) if m else ""
