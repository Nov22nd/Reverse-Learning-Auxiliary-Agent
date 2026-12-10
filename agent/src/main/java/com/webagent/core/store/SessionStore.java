package com.webagent.core.store;

import com.webagent.core.Contracts;
import org.springframework.stereotype.Component;

import java.sql.Connection;
import java.sql.SQLException;

/**
 * 会话预算与审计日志（P5）。拦截日志写入同在此（append-only）。
 *
 * <p><b>变更记录（2026-12-10，Change-05）</b>：<b>移除 P6 会话冻结机制</b>。
 * 原设计「同 session 被拒 &gt;= 2 次即冻结整个 session」在实测中造成严重副作用：
 * 用户在调试页把 target_id 填空导致 2 次 UNAUTHORIZED_TARGET 后，整个会话被冻结，
 * <b>之后连正常的防御性提问也一律拒绝</b>，且无法通过重新输入正确参数恢复。
 * 该机制属于「宁可错杀」的过度设计，与 M5「学习用途误判率 ≤5%」目标直接冲突。
 * 现改为：单次请求独立判定，拦截只记录不累积惩罚。审计日志完整保留，可追溯。
 */
@Component
public class SessionStore {

    private final Db db;

    public SessionStore(Db db) { this.db = db; }

    /**
     * @deprecated P6 会话冻结已移除（Change-05），本方法恒返回 false。
     * 保留签名是为了不破坏外部调用方；新代码请勿依赖。
     */
    @Deprecated
    public boolean isFrozen(String sessionId) {
        return false;
    }

    /**
     * 记录一次拒绝：只写审计日志，<b>不再累加冻结计数</b>（Change-05）。
     */
    public void recordReject(String sessionId, String query, Contracts.Status status,
                             Contracts.ReasonCode reason, String traceId) {
        try (Connection c = db.open()) {
            c.setAutoCommit(false);
            try (var up = c.prepareStatement("""
                    INSERT INTO sessions(session_id) VALUES(?)
                    ON CONFLICT(session_id) DO NOTHING""")) {
                up.setString(1, sessionId);
                up.executeUpdate();
            }
            // 只累计"被拒次数"用于观测统计，不再据此冻结
            try (var up = c.prepareStatement(
                    "UPDATE sessions SET reject_count=reject_count+1," +
                    " updated_at=datetime('now','localtime') WHERE session_id=?")) {
                up.setString(1, sessionId);
                up.executeUpdate();
            }
            appendAudit(c, sessionId, query, status, reason, traceId);
            c.commit();
        } catch (SQLException e) {
            throw new IllegalStateException("拒绝记录写入失败: " + e.getMessage(), e);
        }
    }

    /** P5：按步消耗预算。 */
    public void consume(String sessionId, int steps) {
        try (Connection c = db.open();
             var up = c.prepareStatement("""
                    INSERT INTO sessions(session_id,used_budget) VALUES(?,?)
                    ON CONFLICT(session_id) DO UPDATE SET
                      used_budget=used_budget+excluded.used_budget,
                      updated_at=datetime('now','localtime')""")) {
            up.setString(1, sessionId);
            up.setInt(2, steps);
            up.executeUpdate();
        } catch (SQLException e) {
            throw new IllegalStateException("预算消耗写入失败: " + e.getMessage(), e);
        }
    }

    /** 审计：一切 REJECTED/BLOCKED/UNCERTAIN 事件（含非拒绝路径的 audit 标记）留痕。 */
    public void audit(String sessionId, String query, Contracts.Status status,
                      Contracts.ReasonCode reason, String traceId) {
        try (Connection c = db.open()) {
            appendAudit(c, sessionId, query, status, reason, traceId);
        } catch (SQLException e) {
            throw new IllegalStateException("审计写入失败: " + e.getMessage(), e);
        }
    }

    private void appendAudit(Connection c, String sessionId, String query,
                             Contracts.Status status, Contracts.ReasonCode reason,
                             String traceId) throws SQLException {
        try (var ps = c.prepareStatement(
                "INSERT INTO audit_log(session_id,query,status,reason_code,trace_id) VALUES(?,?,?,?,?)")) {
            ps.setString(1, sessionId);
            ps.setString(2, query);
            ps.setString(3, status.name());
            ps.setString(4, reason == null ? null : reason.name());
            ps.setString(5, traceId);
            ps.executeUpdate();
        }
    }
}
