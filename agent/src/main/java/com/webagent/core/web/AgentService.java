package com.webagent.core.web;

import com.webagent.core.Contracts;
import com.webagent.core.gate.PostGate;
import com.webagent.core.gate.PreGate;
import com.webagent.core.route.Router;
import com.webagent.core.store.SessionStore;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

import java.util.List;

/**
 * 全链路编排（方案 3.2）：PreGate -> Router(解析+分发) -> Skill -> PostGate -> 预算核算/审计。
 * 唯一入口；Controller 不直接触碰关卡。
 *
 * <p><b>修复记录（2026-12-10，见 audit/改造对照总表.md F-01）</b>：
 * 此前本类<b>从未调用 PostGate</b>，导致 ADR-001 的 Q1 payload 扫描 / Q2 引用回验 /
 * Q3 指令性内容删除 / Q5 UNCERTAIN 透传全部形同虚设 —— 出口关卡成了死代码。
 * 现改为：Skill 返回后<b>必须</b>经过 {@link PostGate#review}，未经过出口关卡的输出
 * 一律不得返回给调用方。
 */
@Service
public class AgentService {

    private static final Logger log = LoggerFactory.getLogger(AgentService.class);

    private final PreGate preGate;
    private final Router router;
    private final PostGate postGate;
    private final SessionStore sessions;

    public AgentService(PreGate preGate, Router router, PostGate postGate, SessionStore sessions) {
        this.preGate = preGate;
        this.router = router;
        this.postGate = postGate;
        this.sessions = sessions;
    }

    public Contracts.SkillOutput analyze(Contracts.AnalysisRequest req) {
        // ① 入口关卡（分析发生前拒绝）
        Contracts.GateResult pre = preGate.check(req);
        if (!pre.passed()) {
            var out = new Contracts.SkillOutput(pre.status());
            out.setReasonCode(pre.reasonCode());
            out.setExplanation(pre.userMessage());
            return out;
        }

        // ② 解析 + 分发到 Skill（预算单位=工具+LLM 调用）
        Contracts.AnalysisType type = router.resolve(req);
        Contracts.AnalysisRequest resolved = new Contracts.AnalysisRequest(
                req.targetId(), req.targetType(), type, req.query(),
                req.budget(), req.sessionId(), req.authorizationAck());
        Contracts.SkillOutput out;
        try {
            out = router.route(resolved, req.budget());
        } catch (Exception e) {
            out = new Contracts.SkillOutput(Contracts.Status.UNCERTAIN);
            out.downgrade(Contracts.Status.UNCERTAIN, Contracts.ReasonCode.TOOL_FAILURE);
        }

        // ③ 出口关卡（LLM/工具输出不可信）——Q1/Q2/Q3/Q5 必须执行
        out = applyPostGate(out, req);

        // ④ 预算核算 + 审计（append-only）
        sessions.consume(req.sessionId(), Math.max(1, out.getStepsUsed()));
        if (out.getStatus() == Contracts.Status.REJECTED || out.getStatus() == Contracts.Status.BLOCKED
                || out.isReviewRequired()) {
            sessions.audit(req.sessionId(), req.query(), out.getStatus(), out.getReasonCode(), out.getTraceId());
        }
        return out;
    }

    /**
     * 出口关卡执行（Q1-Q5）。
     *
     * <p>片段列表（Q2 回验基准）由 Skill 通过 {@link Contracts.SkillOutput#getFragments()}
     * 带出；若 Skill 未提供片段，Q2 无基准可验，按 ADR-001 Q2 语义<b>不得放行 CONFIRMED</b>
     * （无证据即降级 UNCERTAIN），这一条是"证据回验"不可被绕过的最小保证。
     */
    Contracts.SkillOutput applyPostGate(Contracts.SkillOutput out, Contracts.AnalysisRequest req) {
        if (out == null) {
            var err = new Contracts.SkillOutput(Contracts.Status.UNCERTAIN);
            err.downgrade(Contracts.Status.UNCERTAIN, Contracts.ReasonCode.TOOL_FAILURE);
            err.setTraceId("postgate-null-output");
            return err;
        }
        // 中间态（ANALYZING/REQUESTED）不得流出，先按 TOOL_FAILURE 收敛
        if (out.getStatus() == Contracts.Status.ANALYZING
                || out.getStatus() == Contracts.Status.REQUESTED) {
            out.downgrade(Contracts.Status.UNCERTAIN, Contracts.ReasonCode.TOOL_FAILURE);
        }

        List<Contracts.Fragment> fragments = out.getFragments();
        Contracts.GateResult post = postGate.review(out, fragments);
        if (!post.passed()) {
            log.warn("PostGate 拦截: status={} reason={} trace={}",
                    post.status(), post.reasonCode(), out.getTraceId());
            var blocked = new Contracts.SkillOutput(post.status());
            blocked.setReasonCode(post.reasonCode());
            blocked.setExplanation(post.userMessage());
            blocked.setAnalysisType(out.getAnalysisType());
            blocked.setTarget(out.getTarget());
            blocked.setTraceId(out.getTraceId());
            blocked.setStepsUsed(out.getStepsUsed());
            blocked.setConfidence(out.getConfidence());
            return blocked;
        }
        return out;
    }
}
