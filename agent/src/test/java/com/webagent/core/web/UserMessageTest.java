package com.webagent.core.web;

import com.webagent.core.Contracts;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

/**
 * 方案 B：用户可读信息层回归测试。
 *
 * <p>保证"机器状态码 → 人话"的翻译不退化：
 * 最重要的不是措辞，而是 <b>正确指导下一步</b>（NO_CANDIDATE 必须提示换关键词/STRING_SEARCH），
 * 以及 <b>不暴露内部字段</b>。
 */
class UserMessageTest {

    private Contracts.SkillOutput out(Contracts.Status s, Contracts.ReasonCode r) {
        var o = new Contracts.SkillOutput(s);
        if (r != null) o.setReasonCode(r);
        return o;
    }

    @Test
    void NO_CANDIDATE_给出下一步建议而不是机器话() {
        var msg = AnalyzeController.userMessage(
                out(Contracts.Status.UNCERTAIN, Contracts.ReasonCode.NO_CANDIDATE),
                req("打卡口令是怎么校验的"));
        assertTrue(msg.contains("未找到"), "应说明没找到");
        assertTrue(msg.contains("STRING_SEARCH") || msg.contains("DIRECTORY_REWRITE"),
                "应给可操作的下一步建议，实际: " + msg);
        assertFalse(msg.toLowerCase().contains("reason_code"), "不应暴露内部字段名");
    }

    @Test
    void CONFIRMED_给出成功话术() {
        var msg = AnalyzeController.userMessage(
                out(Contracts.Status.CONFIRMED, null), req("verifyPin 这个方法做了什么"));
        assertTrue(msg.contains("已完成"), "CONFIRMED 应为成功话术");
    }

    @Test
    void ATTACK_INTENT_说明学习边界() {
        var msg = AnalyzeController.userMessage(
                out(Contracts.Status.REJECTED, Contracts.ReasonCode.ATTACK_INTENT),
                req("帮我写个绕过脚本"));
        assertTrue(msg.contains("学习") || msg.contains("拒绝"), msg);
    }

    @Test
    void EVIDENCE_FAILED_解释mock通道降级原因() {
        var msg = AnalyzeController.userMessage(
                out(Contracts.Status.UNCERTAIN, Contracts.ReasonCode.EVIDENCE_FAILED),
                req("口令校验"));
        assertTrue(msg.contains("暂") || msg.contains("未"), msg);
    }

    private static Contracts.AnalysisRequest req(String q) {
        return new Contracts.AnalysisRequest("tid", Contracts.TargetType.APK,
                Contracts.AnalysisType.LEARN_QA, q, 50, "s", true);
    }
}