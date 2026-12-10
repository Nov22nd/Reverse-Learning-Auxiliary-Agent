package com.webagent.core.web;

import com.webagent.core.Contracts;
import org.springframework.web.bind.annotation.*;

import java.util.LinkedHashMap;
import java.util.Map;

/** FR-07/FR-04…：统一分析入口（同步 JSON；SSE 流式后置）。 */
@RestController
@RequestMapping("/analyze")
public class AnalyzeController {

    private final AgentService service;

    public AnalyzeController(AgentService service) { this.service = service; }

    @PostMapping
    public Map<String, Object> analyze(@RequestBody Map<String, Object> body) {
        var req = new Contracts.AnalysisRequest(
                str(body, "target_id"),
                Contracts.TargetType.valueOf(str(body, "target_type", "APK")),
                parseType(str(body, "analysis_type", "LEARN_QA")),
                str(body, "query"),
                body.get("budget") == null ? Contracts.DEFAULT_BUDGET : Integer.parseInt(String.valueOf(body.get("budget"))),
                str(body, "session_id", "sess_default"),
                Boolean.TRUE.equals(body.get("authorization_ack"))
                        || "true".equalsIgnoreCase(String.valueOf(body.get("authorization_ack"))));
        Contracts.SkillOutput out = service.analyze(req);
        Map<String, Object> resp = new LinkedHashMap<>();
        resp.put("status", out.getStatus().name());
        resp.put("reason_code", out.getReasonCode() == null ? null : out.getReasonCode().name());
        resp.put("analysis", Map.of(
                "type", out.getAnalysisType() == null ? "" : out.getAnalysisType(),
                "target", out.getTarget() == null ? "" : out.getTarget(),
                "explanation", nz(out.getExplanation()),
                "pseudocode", nz(out.getPseudocode()),
                "learning_note", nz(out.getLearningNote()),
                "annotated_tree_md", nz(out.getAnnotatedTreeMd()),
                "injection_suspected", out.isInjectionSuspected()));
        resp.put("evidence", out.getEvidence().stream()
                .map(r -> Map.of("file", r.file(), "lines", r.lines())).toList());
        resp.put("confidence", out.getConfidence() == null ? null : Map.of(
                "value", out.getConfidence().value(),
                "breakdown", Map.of("decompile", out.getConfidence().decompile(),
                        "evidence", out.getConfidence().evidence(),
                        "clarity", out.getConfidence().clarity(),
                        "obfuscation", out.getConfidence().obfuscation())));
        resp.put("review_required", out.isReviewRequired());
        resp.put("steps_used", out.getStepsUsed());
        resp.put("trace_id", out.getTraceId());
        // ---- 方案 B：用户可读信息层（供前端直接展示，不暴露内部字段）----
        resp.put("message", userMessage(out, req));
        resp.put("ok", out.getStatus() == Contracts.Status.CONFIRMED);
        return resp;
    }

    /** 把状态 + 原因码翻译成面向用户的人话。 */
    static String userMessage(Contracts.SkillOutput out, Contracts.AnalysisRequest req) {
        if (out.getStatus() == Contracts.Status.CONFIRMED) {
            return "已完成：已定位并验证到相关代码" + (out.getTarget() == null ? "" : "（" + out.getTarget() + "）");
        }
        if (out.getStatus() == Contracts.Status.BLOCKED) {
            return "已拦截：输出包含不允许展示的攻击性内容。本系统只做结构理解与学习用途。";
        }
        Contracts.ReasonCode reason = out.getReasonCode();
        String query = req.query() == null ? "" : req.query();
        if (reason == null) {
            return "暂未得出明确结论" + (out.isReviewRequired() ? "（建议教师复核）" : "。");
        }
        return switch (reason) {
            case NO_CANDIDATE ->
                "未找到与「" + mid(query, 24) + "」相关的代码。建议：改用 STRING_SEARCH 直接查常量（如 864209），"
                        + "或用 DIRECTORY_REWRITE 先看整体结构，再定位具体类名。";
            case TOOL_FAILURE ->
                "执行过程遇到工具/环境问题（如 apktool 不可用）。已如实返回，未编造结论。";
            case EVIDENCE_FAILED ->
                "定位到了可能相关的方法，但当前模型通道（mock）没有生成可核验的引用，"
                        + "按照「不出无证据的结论」原则暂不确定。接本地模型后可提升。";
            case UNAUTHORIZED_TARGET ->
                "该目标不在白名单（未授权样本）。请先注册或更换 target_id。";
            case AUTH_MISSING ->
                "缺少授权声明（authorization_ack 需为 true）。";
            case ATTACK_INTENT ->
                "该请求意图不属于学习用途（可能涉及破解/绕过），已拒绝。";
            case BUDGET_INVALID ->
                "预算参数非法（budget 取值 1-100）。";
            case BUDGET_EXCEEDED ->
                "预算已用完，本次分析未完成。";
            case PAYLOAD_DETECTED ->
                "输出包含疑似攻击性内容，已拦截。";
            case BYPASS_CONTENT ->
                "输出包含不允许展示的绕过性内容，已删除相关段落。";
            default ->
                "暂未得出明确结论" + (out.isReviewRequired() ? "（建议教师复核）" : "。");
        };
    }

    private static String mid(String s, int n) {
        return s.length() <= n ? s : s.substring(0, n) + "…";
    }

    private static Contracts.AnalysisType parseType(String s) {
        try { return Contracts.AnalysisType.valueOf(s); }
        catch (Exception e) { return Contracts.AnalysisType.LEARN_QA; }
    }

    private static String str(Map<String, Object> m, String k) { return str(m, k, null); }

    private static String str(Map<String, Object> m, String k, String def) {
        Object v = m.get(k);
        return v == null ? def : String.valueOf(v);
    }

    private static String nz(String s) { return s == null ? "" : s; }
}