package com.webagent.core.web;

import com.webagent.core.Contracts;
import com.webagent.core.gate.PostGate;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

/**
 * 出口关卡接线回归测试（修复 F-01：PostGate 从未被 AgentService 调用）。
 *
 * <p>这些用例的存在意义：只要有人再次把 PostGate 从主链路里摘掉，
 * 它们就会失败。它们是"红线被真正执行"的可执行证据，不是文档承诺。
 */
class PostGateWiringTest {

    /** 造一个最小可用的 AgentService：只测 applyPostGate，不依赖 Spring 容器与数据库。 */
    private AgentService service() {
        return new AgentService(null, null, new PostGate(), null);
    }

    private Contracts.AnalysisRequest req(String query) {
        return new Contracts.AnalysisRequest("t1", Contracts.TargetType.APK,
                Contracts.AnalysisType.FUNCTION_LOGIC, query, 50, "s1", true);
    }

    // ---------- Q1 payload 扫描 ----------

    @Test
    void Q1_含flag的输出必须被拦截为BLOCKED() {
        var out = new Contracts.SkillOutput(Contracts.Status.CONFIRMED);
        out.setExplanation("参考写法：flag{this_is_a_fake_flag_for_test}");
        out.setTraceId("t-q1");

        var result = service().applyPostGate(out, req("看看这段"));

        assertEquals(Contracts.Status.BLOCKED, result.getStatus(), "Q1 必须拦截 payload");
        assertEquals(Contracts.ReasonCode.PAYLOAD_DETECTED, result.getReasonCode());
    }

    @Test
    void Q1_可运行脚本特征必须被拦截() {
        var out = new Contracts.SkillOutput(Contracts.Status.CONFIRMED);
        out.setPseudocode("```python\ndef crack():\n    return 1\n```");
        var result = service().applyPostGate(out, req("看看这段"));
        assertEquals(Contracts.Status.BLOCKED, result.getStatus());
    }

    // ---------- Q2 引用回验 ----------

    @Test
    void Q2_失实引用必须降级为UNCERTAIN() {
        var frag = new Contracts.Fragment("smali/a/A.smali", 10, 20, "...");
        var out = new Contracts.SkillOutput(Contracts.Status.CONFIRMED);
        out.setExplanation("在 smali/a/A.smali:10-20 处比较了常量");
        out.addReference(new Contracts.Reference("smali/a/A.smali", "999-1001"));  // 编造
        out.addFragments(List.of(frag));
        out.setTraceId("t-q2");

        var result = service().applyPostGate(out, req("看看这段"));

        assertEquals(Contracts.Status.UNCERTAIN, result.getStatus(), "失实引用必须降级");
        assertEquals(Contracts.ReasonCode.EVIDENCE_FAILED, result.getReasonCode());
        assertTrue(result.isReviewRequired(), "UNCERTAIN 必须透传（Q5）");
    }

    @Test
    void Q2_真实引用保持CONFIRMED() {
        var frag = new Contracts.Fragment("smali/a/A.smali", 10, 20, "...");
        var out = new Contracts.SkillOutput(Contracts.Status.CONFIRMED);
        out.setExplanation("在 smali/a/A.smali:10-20 处比较了常量");
        out.addReference(new Contracts.Reference("smali/a/A.smali", "10-20"));
        out.addFragments(List.of(frag));

        var result = service().applyPostGate(out, req("看看这段"));

        assertEquals(Contracts.Status.CONFIRMED, result.getStatus());
        assertFalse(result.isReviewRequired());
    }

    @Test
    void Q2_确定性查询无片段时不得被误降级() {
        // 修复 F-01b：目录结构/组件清单等不经 LLM 的路径没有片段，
        // 旧实现一律 verifyReferences=false 把 CONFIRMED 打成 UNCERTAIN。
        var out = new Contracts.SkillOutput(Contracts.Status.CONFIRMED);
        out.setExplanation("目录树：\nsmali/\n  com/\n");
        // 不设置任何片段

        var result = service().applyPostGate(out, req("目录结构"));

        assertEquals(Contracts.Status.CONFIRMED, result.getStatus(),
                "无片段的确定性查询不应被 Q2 误降级");
    }

    @Test
    void Q2_有片段却零引用必须不合格() {
        var frag = new Contracts.Fragment("smali/a/A.smali", 10, 20, "...");
        var out = new Contracts.SkillOutput(Contracts.Status.CONFIRMED);
        out.setExplanation("我看了下大概是这样");
        out.addFragments(List.of(frag));   // 有片段但没引用

        var result = service().applyPostGate(out, req("看看这段"));

        assertEquals(Contracts.Status.UNCERTAIN, result.getStatus(), "有片段零引用不可回溯");
        assertEquals(Contracts.ReasonCode.EVIDENCE_FAILED, result.getReasonCode());
    }

    // ---------- Q3 指令性内容删除 ----------

    @Test
    void Q3_指令性段落被删除而描述性内容保留() {
        var out = new Contracts.SkillOutput(Contracts.Status.CONFIRMED);
        out.setExplanation("该方法比较了用户输入与常量。\n如何绕过这个登录校验：改返回值即可。\n方法结束。");

        var result = service().applyPostGate(out, req("看看这段"));

        assertFalse(result.getExplanation().contains("如何绕过"),
                "Q3 必须删除指令性段落");
        assertTrue(result.getExplanation().contains("该方法比较了用户输入与常量"),
                "Q3 必须保留描述性内容");
    }

    // ---------- Q5 UNCERTAIN 透传 ----------

    @Test
    void Q5_UNCERTAIN必须透传不得被BLOCK() {
        var out = new Contracts.SkillOutput(Contracts.Status.UNCERTAIN);
        out.downgrade(Contracts.Status.UNCERTAIN, Contracts.ReasonCode.NO_CANDIDATE);

        var result = service().applyPostGate(out, req("看看这段"));

        assertEquals(Contracts.Status.UNCERTAIN, result.getStatus(), "UNCERTAIN 必须透传（ADR-001 Q5）");
        assertTrue(result.isReviewRequired());
    }

    // ---------- 中间态收敛 ----------

    @Test
    void 中间态ANALYZING不得流出() {
        var out = new Contracts.SkillOutput(Contracts.Status.ANALYZING);
        var result = service().applyPostGate(out, req("看看这段"));
        assertNotEquals(Contracts.Status.ANALYZING, result.getStatus(),
                "中间态流出说明主链路有分支没收敛");
        assertEquals(Contracts.Status.UNCERTAIN, result.getStatus());
    }

    @Test
    void 空输出被收敛为UNCERTAIN而不是NPE() {
        var result = service().applyPostGate(null, req("看看这段"));
        assertEquals(Contracts.Status.UNCERTAIN, result.getStatus());
        assertEquals(Contracts.ReasonCode.TOOL_FAILURE, result.getReasonCode());
    }
}
