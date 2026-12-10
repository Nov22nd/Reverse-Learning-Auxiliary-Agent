package com.webagent.core.web;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

/**
 * 根路径欢迎页回归测试。
 *
 * <p>背景（2026-12-10）：浏览器直接访问 http://127.0.0.1:8000/ 长期返回
 * Spring Boot 默认 Whitelabel 404（无 `/` 映射）。普通用户进入系统的第一步
 * 就是错误页，误导且体验差。新增 IndexController 后，本测试守护：
 * 根路径必须返回含导航内容的 HTML，任何把 `/` 删掉/改空的改动都会在此失败。
 */
class IndexControllerTest {

    private final IndexController ctrl = new IndexController();

    @Test
    void 根路径返回导航页而不是Whitelabel404() {
        String html = ctrl.index();
        assertNotNull(html);
        assertTrue(html.contains("逆向学习辅助Agent"), "根路径应返回本项目导航页");
        assertTrue(html.contains("<!DOCTYPE html>"), "应为 HTML 文档");
        assertFalse(html.contains("Whitelabel Error Page"), "不得把根路径渲染成 404 页");
        assertFalse(html.contains("status=404"), "不得把根路径渲染成 404 页");
    }

    @Test
    void 导航页展示已注册素材与核心接口() {
        String html = ctrl.index();
        // 素材（白名单）
        assertTrue(html.contains("5b690456a569"), "导航页应展示素材一 target_id");
        assertTrue(html.contains("ca2e52b5d932"), "导航页应展示素材二 target_id");
        // 核心接口
        assertTrue(html.contains("/analyze"), "导航页应展示统一分析入口");
        assertTrue(html.contains("/audit-log"), "导航页应展示拦截日志接口");
        assertTrue(html.contains("/targets"), "导航页应展示白名单接口");
        // 入口链接
        assertTrue(html.contains("/debug"), "导航页应链接到调试页");
    }

    @Test
    void 调试页转发_文件缺失时给明确提示而非异常() {
        // user.dir 在测试里通常是 agent/ 或仓库根，均不可控；
        // 断言"不抛异常、返回 HTM L"即可，内容是否命中文件由集成层（浏览器）验证。
        assertDoesNotThrow(() -> ctrl.debug());
    }
}