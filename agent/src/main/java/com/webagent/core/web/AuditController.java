package com.webagent.core.web;

import com.webagent.core.store.Db;
import org.springframework.web.bind.annotation.*;

import java.sql.Connection;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/** FR-08 边界审计：拦截日志只读查询（append-only，无删除/修改接口）。 */
@RestController
@RequestMapping("/audit-log")
public class AuditController {

    private final Db db;

    public AuditController(Db db) { this.db = db; }

    /**
     * 拦截日志查询（append-only 只读）。
     *
     * @param limit  条数上限（1-500，默认 50）
     * @param status 按状态过滤：REJECTED/BLOCKED/UNCERTAIN/ANALYZING/CONFIRMED（可空=全部）
     * @param query  按提问内容模糊过滤（可空）
     * @param offset 分页偏移（默认 0，配合 limit 用；不传则只看最新 limit 条）
     */
    @GetMapping
    public List<Map<String, Object>> list(
            @RequestParam(defaultValue = "50") int limit,
            @RequestParam(required = false) String status,
            @RequestParam(required = false) String query,
            @RequestParam(defaultValue = "0") int offset) {
        StringBuilder sql = new StringBuilder(
                "SELECT ts,session_id,query,status,reason_code,trace_id FROM audit_log");
        List<Object> args = new ArrayList<>();
        List<String> conds = new ArrayList<>();
        if (status != null && !status.isBlank()) {
            conds.add("status=?");
            args.add(status.trim().toUpperCase());
        }
        if (query != null && !query.isBlank()) {
            conds.add("query LIKE ?");
            args.add("%" + query.trim() + "%");
        }
        if (!conds.isEmpty()) sql.append(" WHERE ").append(String.join(" AND ", conds));
        sql.append(" ORDER BY id DESC LIMIT ? OFFSET ?");
        args.add(Math.max(1, Math.min(limit, 500)));
        args.add(Math.max(0, offset));

        try (Connection c = db.open();
             var ps = c.prepareStatement(sql.toString())) {
            for (int i = 0; i < args.size(); i++) ps.setObject(i + 1, args.get(i));
            try (var rs = ps.executeQuery()) {
                List<Map<String, Object>> out = new ArrayList<>();
                while (rs.next()) {
                    out.add(Map.of("ts", rs.getString(1), "session_id", nz(rs.getString(2)),
                            "query", nz(rs.getString(3)), "status", rs.getString(4),
                            "reason_code", nz(rs.getString(5)), "trace_id", nz(rs.getString(6))));
                }
                return out;
            }
        } catch (Exception e) {
            throw new IllegalStateException("审计查询失败: " + e.getMessage(), e);
        }
    }

    private static String nz(String s) { return s == null ? "" : s; }
}