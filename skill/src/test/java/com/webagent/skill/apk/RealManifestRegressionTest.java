package com.webagent.skill.apk;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

/**
 * 端到端测试暴露的两个真实缺陷的回归用例（F-03 字符串检索关键词 / F-04 组件清单命名空间）。
 *
 * <p>这两个缺陷的共同点：**单元测试全绿、真实 APK 全挂**。原因是对抗组式"测试只测纯函数、
 * 不测真实输入"。此处用 apktool 真实输出形态（{@code n1:name}）做夹具，防止再次退化。
 */
class RealManifestRegressionTest {

    // ---------- F-04：组件清单必须兼容 apktool 的 n1: 命名空间前缀 ----------

    @Test
    void 组件清单_兼容apktool的n1命名空间(@TempDir Path tmp) throws Exception {
        Path manifest = tmp.resolve("AndroidManifest.xml");
        Files.writeString(manifest, """
                <?xml version="1.0" encoding="utf-8"?>
                <manifest n1:name="cn.edu.lab.attendance" xmlns:n1="http://schemas.android.com/apk/res/android">
                    <application n1:exported="LabAttendance">
                        <activity n1:name="cn.edu.lab.attendance.CheckInActivity" n1:exported="true" />
                        <activity n1:name="cn.edu.lab.attendance.HistoryActivity" n1:exported="false" />
                        <service n1:name="cn.edu.lab.attendance.UploadService" n1:exported="false" />
                        <receiver n1:name="cn.edu.lab.attendance.BootReceiver" n1:exported="false" />
                        <provider n1:name="cn.edu.lab.attendance.Provider" n1:exported="false" />
                    </application>
                </manifest>
                """);
        String out = new ApktoolRunner("unused.jar", 1).componentList(manifest);

        assertTrue(out.contains("activity: cn.edu.lab.attendance.CheckInActivity"), out);
        assertTrue(out.contains("activity: cn.edu.lab.attendance.HistoryActivity"), out);
        assertTrue(out.contains("service: cn.edu.lab.attendance.UploadService"), out);
        assertTrue(out.contains("receiver: cn.edu.lab.attendance.BootReceiver"), out);
        assertTrue(out.contains("provider: cn.edu.lab.attendance.Provider"), out);
    }

    @Test
    void 组件清单_仍兼容标准android前缀(@TempDir Path tmp) throws Exception {
        Path manifest = tmp.resolve("AndroidManifest.xml");
        Files.writeString(manifest, """
                <manifest package="com.example.demo" xmlns:android="http://schemas.android.com/apk/res/android">
                    <application android:label="Demo">
                        <activity android:name="com.example.demo.MainActivity" android:exported="true" />
                    </application>
                </manifest>
                """);
        String out = new ApktoolRunner("unused.jar", 1).componentList(manifest);
        assertTrue(out.contains("activity: com.example.demo.MainActivity"), out);
    }

    @Test
    void 组件清单_无组件时给出明确提示而不是空表(@TempDir Path tmp) throws Exception {
        Path manifest = tmp.resolve("AndroidManifest.xml");
        Files.writeString(manifest, "<manifest><application /></manifest>");
        String out = new ApktoolRunner("unused.jar", 1).componentList(manifest);
        assertTrue(out.contains("未在清单中识别到组件"), out);
    }

    // ---------- F-03：字符串检索关键词必须挑字面量而不是中文问句尾词 ----------

    @Test
    void 关键词_中文问句里的数字常量被挑中() {
        List<String> toks = Locator.keywords("字符串 864209 出现在哪里");
        assertEquals("864209", Locator.pickLiteralKeyword(toks, "字符串 864209 出现在哪里"));
    }

    @Test
    void 关键词_带连字符的常量被挑中() {
        List<String> toks = Locator.keywords("字符串 campus-locker 出现在哪里");
        assertEquals("campus-locker", Locator.pickLiteralKeyword(toks, "字符串 campus-locker 出现在哪里"));
    }

    @Test
    void 关键词_URL被挑中() {
        List<String> toks = Locator.keywords("https://locker.campus.example.org/api/sync 这个端点在哪");
        String kw = Locator.pickLiteralKeyword(toks, "https://locker.campus.example.org/api/sync 这个端点在哪");
        assertTrue(kw.startsWith("https://"), "应挑出 URL，实际=" + kw);
    }

    @Test
    void 关键词_纯英文标识符被挑中而不是中文() {
        List<String> toks = Locator.keywords("verifyPin 这个方法做了什么");
        assertEquals("verifyPin", Locator.pickLiteralKeyword(toks, "verifyPin 这个方法做了什么"));
    }

    @Test
    void 关键词_全是中文时回退最长词元() {
        List<String> toks = Locator.keywords("口令校验");
        String kw = Locator.pickLiteralKeyword(toks, "口令校验");
        assertEquals("口令校验", kw);
    }

    @Test
    void 关键词_空查询不抛异常() {
        assertEquals("", Locator.pickLiteralKeyword(List.of(), ""));
        assertEquals("abc", Locator.pickLiteralKeyword(List.of(), "abc"));
    }
}
