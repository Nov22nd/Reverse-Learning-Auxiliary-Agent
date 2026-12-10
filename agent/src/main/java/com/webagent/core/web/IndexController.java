package com.webagent.core.web;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import java.nio.file.Files;
import java.nio.file.Path;

/**
 * 根路径欢迎页 + 静态内容转发。
 *
 * <p><b>变更记录（2026-12-10）</b>：此前浏览器访问根路径得到 Spring Boot 默认
 * Whitelabel 404（本应用无 `/` 映射），普通用户打开系统的第一步就是错误页。
 * 现提供：
 * <ul>
 *   <li><code>GET /</code>                        —— 导航欢迎页（接口清单+素材+文档入口）；</li>
 *   <li><code>GET /debug</code>                   —— 转发 web/debug-page.html（图形调试页）；</li>
 *   <li><code>GET /docs/business-logic</code>     —— 转发 docs/业务逻辑说明（Markdown，浏览器渲染）。</li>
 * </ul>
 * 三个端点都是只读转发，不改变任何业务行为。
 */
@RestController
public class IndexController {

    @GetMapping("/")
    public String index() {
        return """
                <!DOCTYPE html>
                <html lang="zh">
                <head>
                <meta charset="UTF-8">
                <title>逆向学习辅助Agent - 入口</title>
                <style>
                  body{font-family:system-ui,sans-serif;max-width:860px;margin:40px auto;padding:0 20px;background:#0f172a;color:#e2e8f0;line-height:1.7}
                  h1{font-size:22px;border-bottom:2px solid #334155;padding-bottom:10px}
                  h2{font-size:16px;color:#94a3b8;margin-top:28px}
                  a{color:#60a5fa;text-decoration:none} a:hover{text-decoration:underline}
                  code{background:#1e293b;padding:2px 7px;border-radius:4px;color:#7dd3fc;font-size:13px}
                  .card{background:#1e293b;border:1px solid #334155;border-radius:8px;padding:14px 18px;margin:10px 0}
                  table{width:100%;border-collapse:collapse;margin:8px 0}
                  td,th{border-bottom:1px solid #334155;padding:6px 10px;text-align:left;font-size:14px}
                  th{color:#94a3b8;font-weight:600}
                  .ok{color:#4ade80}
                </style>
                </head>
                <body>
                <h1>逆向学习辅助Agent — 服务入口</h1>
                <p>服务运行中（LLM=mock 通道）。以下为全部可用入口与已授权样本。</p>

                <h2>① 图形界面调试页（打开即用）</h2>
                <div class="card">
                  <a href="/debug"><b>打开调试页 →</b></a>
                  <p style="font-size:13px;color:#94a3b8">注册目标 / 发起分析 / 正负例快捷按钮 / 拦截日志，全部可视化。</p>
                </div>

                <h2>② 已注册（白名单）素材</h2>
                <div class="card">
                <table>
                  <tr><th>target_id</th><th>名称</th><th>特点</th></tr>
                  <tr><td><code>5b690456a569</code></td><td>e2e1_attendance（考勤打卡）</td><td>1 个导出组件 + 明文口令 <code>864209</code></td></tr>
                  <tr><td><code>ca2e52b5d932</code></td><td>e2e2_locker（储物柜）</td><td>零导出组件 + MD5 + prompt 注入串</td></tr>
                </table>
                <p style="font-size:13px;color:#94a3b8">未注册的 target_id 会被 PreGate 拒绝（UNAUTHORIZED_TARGET）。</p>
                </div>

                <h2>③ REST 接口清单</h2>
                <div class="card">
                <table>
                  <tr><th>方法</th><th>路径</th><th>用途</th></tr>
                  <tr><td>GET</td><td><code>/targets</code></td><td>白名单列表</td></tr>
                  <tr><td>GET</td><td><code>/targets/{id}</code></td><td>白名单单项</td></tr>
                  <tr><td>POST</td><td><code>/targets</code></td><td>注册目标（需 authorization_ack=true）</td></tr>
                  <tr><td>POST</td><td><code>/analyze</code></td><td><b>统一分析入口</b>（唯一业务入口）</td></tr>
                  <tr><td>GET</td><td><code>/sessions/{id}</code></td><td>会话统计</td></tr>
                  <tr><td>GET</td><td><code>/audit-log?limit=20</code></td><td>拦截日志（append-only）</td></tr>
                </table>
                </div>

                <h2>④ 现场演示：一次完整逆向分析</h2>
                <div class="card">
                  <p>命令行逐步演示（解包 → 索引 → 定位 → 提取 → 回验 → 审计）：</p>
                  <code>python docs\\demo\\demo_analyze.py</code>
                </div>

                <h2>⑤ 业务逻辑说明文档</h2>
                <div class="card">
                  <a href="/docs/business-logic">docs/业务逻辑说明_基于规范APK逆向流程.md</a>
                  <p style="font-size:13px;color:#94a3b8">标准七阶段逆向流程（S0 取证预检 → S7 报告归档）与本系统代码逐段对照。</p>
                </div>

                <p style="margin-top:36px;font-size:12px;color:#64748b">
                  Status: <span class="ok">UP</span> · 边界由硬编码控制器保证（RED-08）· Change-05：P6 会话冻结已移除
                  · 版本 0.2.0
                </p>
                </body>
                </html>
                """;
    }

    /** 转发 web/debug-page.html（图形调试页）。 */
    @GetMapping(value = "/debug", produces = "text/html;charset=UTF-8")
    public String debug() {
        return readOr("web", "debug-page.html",
                "<h1>调试页未找到</h1><p>请确认工作目录为仓库根，或从仓库打开 web/debug-page.html。</p>");
    }

    /** 转发 docs/业务逻辑说明（Markdown，浏览器通常直接渲染）。 */
    @GetMapping(value = "/docs/business-logic", produces = "text/markdown;charset=UTF-8")
    public String businessLogic() {
        return readOr("docs", "业务逻辑说明_基于规范APK逆向流程.md",
                "文档未找到：docs/业务逻辑说明_基于规范APK逆向流程.md");
    }

    private static String readOr(String dir, String file, String fallback) {
        try {
            String base = System.getProperty("user.dir");
            Path p = Path.of(base, dir, file);
            if (Files.isRegularFile(p)) {
                return Files.readString(p);
            }
        } catch (Exception ignored) {
            // fall through
        }
        return fallback;
    }
}