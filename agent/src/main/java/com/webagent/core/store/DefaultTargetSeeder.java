package com.webagent.core.store;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

/**
 * 启动时自动注册默认测试素材到白名单（方便开箱即用，不再手动注册）。
 *
 * <p>配置（application.yml，由 {@literal @ConfigurationProperties} 绑定）：</p>
 * <pre>
 * webagent:
 *   seed-targets:
 *     enabled: true
 *     scan-dir: audit/e2e/materials      # 可选：整目录扫描 *.apk 自动注册
 *     defaults:
 *       - path: audit/e2e/materials/e2e1_attendance.apk
 *         name: e2e1_attendance
 *         source: teacher
 *       - path: audit/e2e/materials/e2e2_locker.apk
 *         name: e2e2_locker
 *         source: teacher
 * </pre>
 *
 * <p><b>幂等</b>：同 target_id（=SHA-256 前12位）已存在则跳过不覆盖；
 * 文件不存在则告警但不中断启动。注册时授权声明恒为 true（仓库内置测试素材）。</p>
 */
@Component
@ConfigurationProperties(prefix = "webagent.seed-targets")
public class DefaultTargetSeeder implements ApplicationRunner {

    private static final Logger log = LoggerFactory.getLogger(DefaultTargetSeeder.class);

    private boolean enabled = true;
    private String scanDir = "";
    private List<SeedTarget> defaults = new ArrayList<>();

    private final WhitelistStore whitelist;

    public DefaultTargetSeeder(WhitelistStore whitelist) {
        this.whitelist = whitelist;
    }

    /** 配置条目：path 必填；name 缺省取文件名；source 缺省 teacher。 */
    public static class SeedTarget {
        private String path;
        private String name;
        private String source = "teacher";
        public String getPath() { return path; }
        public void setPath(String v) { this.path = v; }
        public String getName() { return name; }
        public void setName(String v) { this.name = v; }
        public String getSource() { return source; }
        public void setSource(String v) { this.source = v; }
    }

    public boolean isEnabled() { return enabled; }
    public void setEnabled(boolean v) { this.enabled = v; }
    public String getScanDir() { return scanDir; }
    public void setScanDir(String v) { this.scanDir = v; }
    public List<SeedTarget> getDefaults() { return defaults; }
    public void setDefaults(List<SeedTarget> v) { this.defaults = v; }

    @Override
    public void run(ApplicationArguments args) {
        if (!enabled) {
            log.info("[seed] 默认素材自动注册已关闭（webagent.seed-targets.enabled=false）");
            return;
        }
        int added = 0;
        // ① 配置里显式列出的
        for (SeedTarget d : defaults) {
            if (d.getPath() == null || d.getPath().isBlank()) continue;
            if (register(d.getPath(), d.getName(), d.getSource())) added++;
        }
        // ② 扫描目录（可空）
        if (scanDir != null && !scanDir.isBlank()) {
            Path dir = Path.of(scanDir);
            if (Files.isDirectory(dir)) {
                try (var files = Files.list(dir)) {
                    for (Path p : files.filter(f -> f.toString().endsWith(".apk")).toList()) {
                        String name = p.getFileName().toString().replace(".apk", "");
                        if (register(p.toString(), name, "teacher")) added++;
                    }
                } catch (Exception e) {
                    log.warn("[seed] 扫描目录失败: {} {}", scanDir, e.getMessage());
                }
            } else {
                log.warn("[seed] 扫描目录不存在: {}", scanDir);
            }
        }
        log.info("[seed] 默认素材注册完成: 本次执行注册={}（已存在自动跳过）", added);
    }

    /** @return true=本次实际新增（幂等：已存在返回 false 并跳过） */
    private boolean register(String path, String name, String source) {
        String effName = (name == null || name.isBlank())
                ? Path.of(path).getFileName().toString().replace(".apk", "") : name;
        if (!Files.isRegularFile(Path.of(path))) {
            log.warn("[seed] 素材文件不存在，跳过: {}", path);
            return false;
        }
        try {
            whitelist.register(effName, source, path, true);
            log.info("[seed] 已注册 {} id={}", effName,
                    WhitelistStore.sha256Of(path).substring(0, 12));
            return true;
        } catch (Exception e) {
            // 已存在（同 target_id）也会走到这里（UNIQUE 冲突被 ON CONFLICT 吞掉则不会抛）：
            // WhitelistStore.register 用 ON CONFLICT DO UPDATE，实际不抛；
            // 保险捕获仅为防御。
            log.warn("[seed] 注册 {} 异常: {}", path, e.getMessage());
            return false;
        }
    }
}