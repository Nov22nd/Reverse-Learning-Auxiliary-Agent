package com.webagent.skill.apk;

import com.webagent.core.Contracts;
import org.springframework.stereotype.Component;

import java.sql.Connection;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Stage 3 定位（方案 4.4）：自然语言问题 -> 候选方法（≤5）。
 * 三策略按序：a) 字符串反查（query 关键词/中文意图词 -> strings 表）
 * b) API 指纹（意图 -> API 模式库） c) 入口点（Activity/onCreate）。
 * 候选为空 -> 上层 UNCERTAIN/NO_CANDIDATE（禁止编造）。
 */
@Component
public class Locator {

    /** 中文/常见意图 -> API 指纹（smali 形态）。可由 audit 日志持续补充。
     *  用 Map.ofEntries（>10 对需要）；"破解/防止/防护" 是防御性提问的安全相关方法。 */
    private static final Map<String, List<String>> API_FINGERPRINTS = Map.ofEntries(
            Map.entry("登录", List.of("Landroid/widget/EditText;", "MessageDigest", "equals")),
            Map.entry("密码", List.of("MessageDigest", "Landroid/content/SharedPreferences;")),
            Map.entry("口令", List.of("MessageDigest", "equals")),
            Map.entry("加密", List.of("Ljavax/crypto/Cipher;", "Ljavax/crypto/Mac;", "SecretKey")),
            Map.entry("存储", List.of("Landroid/content/SharedPreferences;", "openOrCreateDatabase")),
            Map.entry("网络", List.of("Ljava/net/URL;", "HttpURLConnection", "OkHttpClient")),
            Map.entry("deeplink", List.of("Landroid/net/Uri;", "getData", "onCreate")),
            Map.entry("支付", List.of("IAB", "Landroid/app/Activity;->startActivityForResult")),
            // 防御性提问：哪些方法涉及"防破解/口令校验"，映射到安全相关 API
            Map.entry("破解", List.of("MessageDigest", "equals", "Ljavax/crypto/")),
            Map.entry("防止", List.of("MessageDigest", "equals", "Ljavax/crypto/")),
            Map.entry("防护", List.of("MessageDigest", "Ljavax/crypto/", "Security")));

    public record Candidate(SmaliIndexer.IndexedMethod method, String strategy) {}

    public List<Candidate> locate(Connection c, String query) throws SQLException {
        LinkedHashMap<String, Candidate> ranked = new LinkedHashMap<>();   // key=class#method 保持顺序去重

        // a) 字符串反查：中文问句先切出"显著片段"（修复 F-08：整句当关键词 LIKE 必 0 命中）
        for (String kw : expandQueryTerms(query)) {
            put(ranked, indexer().findByString(c, "%" + escapeLike(kw) + "%"), "string:" + kw);
        }
        // b) API 指纹：中文意图词 -> API 模式
        for (Map.Entry<String, List<String>> e : API_FINGERPRINTS.entrySet()) {
            if (query.contains(e.getKey())) {
                for (String api : e.getValue()) {
                    put(ranked, indexer().findByApi(c, "%" + escapeLike(api) + "%"), "api:" + e.getKey());
                }
            }
        }
        // c) 入口点兜底：仅当「明确的 app 域问题」才拉 Activity 入口，无关问题保持 NO_CANDIDATE。
        //    修复 F-11a：原 LIKE '%Activity;' 带多余分号 -> 永远 0 命中（死路）；
        //    修复 F-11b：若改为无条件拉全部 Activity，会让无关问题（"量子纠缠的原理是什么"）
        //                伪造出候选，破坏 M6「无关问题必须诚实 NO_CANDIDATE」。
        //    现判定：explicitEntry（明确问入口/组件/结构）总是触发；
        //           否则仅当 ranked 为空且查询属 app 域（app/应用/软件/分析/android）才兜底。
        String ql = query.toLowerCase();
        boolean explicitEntry = ql.contains("入口") || ql.contains("activity")
                || ql.contains("组件") || ql.contains("结构");
        boolean appDomain = explicitEntry || ql.contains("app") || ql.contains("应用")
                || ql.contains("软件") || ql.contains("分析") || ql.contains("android");
        if (appDomain && (ranked.isEmpty() || explicitEntry)) {
            put(ranked, indexer().findByClass(c, "%Activity"), "entrypoint");
        }
        // d) 对多个候选做相关性重排：优先包含"目标方法名/类名"的（防拿到无关的 Activity）
        return reorder(ranked, query);
    }

    /**
     * 中文问句分词（修复 F-08）：
     * "打卡口令是怎么校验的" -> ["打卡口令是怎么校验的", "打卡口令", "口令", "校验", "口令是"]
     *
     * 原实现只按标点/空格切，中文整句无标点 → 整个句当一个词元，LIKE 必然 0 命中，
     * 然后只能靠 API 指纹命中 equals 等宽泛 API，拿到不相关的 Activity 候选。
     *
     * 现补充：纯中文长词元按"常见停用词 + 2~3 字滑窗"切出显著片段，提高命中率。
     */
    static List<String> expandQueryTerms(String query) {
        List<String> out = new ArrayList<>();
        if (query == null || query.isBlank()) return out;
        for (String tok : query.split("[\\s，。？?！!、,.()（）\"':：]+")) {
            if (tok.length() >= 2 && tok.length() <= 60) out.add(tok);
        }
        // 对含中文的长句（纯中文 或 中英混合）再切：
        // 修复 F-11：原条件 tok.matches("[\\u4e00-\\u9fa5]+") 要求"纯中文"，含字母的
        // "这个APP是怎么防止被破解的" 不满足 -> 整句直接 LIKE -> 0 命中。
        // 现放宽为"含 >=4 个中文字符"，并先剥离 ASCII 部分再滑窗。
        java.util.LinkedHashSet<String> extra = new java.util.LinkedHashSet<>();
        for (String tok : new ArrayList<>(out)) {
            int hanzi = (int) tok.chars().filter(ch -> ch >= 0x4e00 && ch <= 0x9fa5).count();
            if (tok.length() >= 5 && hanzi >= 4) {
                // 剥离 ASCII（APP、http 等），保留中文主体做滑窗
                String core = tok
                        .replaceAll("[A-Za-z0-9]{2,}", "")
                        .replaceFirst("^(这个|那个|一个|如何|怎么|怎样|什么|哪儿|哪里|为啥|为什么|是否|有木有)", "")
                        .replaceFirst("(的吗|么的|的|呢|啊|呀|吗|了|是|在|做|给|找|看)$", "")
                        .replaceFirst("^(想|要|请|帮|帮我|看看|查下|查一下|看下|看一下|解释)[\\u2014-]?", "");
                if (core.length() >= 2) extra.add(core);
                for (int n = 4; n >= 2 && core.length() >= n + 2; n--) {
                    for (int i = 0; i + n <= core.length(); i++) extra.add(core.substring(i, i + n));
                }
            }
        }
        out.addAll(extra);
        return out;
    }

    /** 对定位结果按"是否含查询显著词"重排（命中优先；同命中保持原序）。 */
    private List<Candidate> reorder(Map<String, Candidate> ranked, String query) {
        List<Candidate> all = new ArrayList<>(ranked.values());
        String q = query == null ? "" : query;
        java.util.function.Predicate<Candidate> relevant = c -> {
            String full = c.method().className() + "#" + c.method().name();
            for (String kw : expandQueryTerms(q)) {
                if (kw.length() >= 2 && full.toLowerCase().contains(kw.toLowerCase())) return true;
            }
            return false;
        };
        all.sort((a, b) -> {
            boolean ra = relevant.test(a), rb = relevant.test(b);
            if (ra != rb) return ra ? -1 : 1;
            return 0;   // 稳定排序，保留原序
        });
        return all;
    }

    private void put(Map<String, Candidate> ranked, List<SmaliIndexer.IndexedMethod> methods, String strategy) {
        for (SmaliIndexer.IndexedMethod m : methods) {
            ranked.putIfAbsent(m.className() + "#" + m.name(), new Candidate(m, strategy));
            if (ranked.size() >= Contracts.MAX_CANDIDATES) return;
        }
    }

    /** 提取长度≥2 的词元（中英文混合），过滤停用词；中文整句也作为一个词元尝试。 */
    static List<String> keywords(String query) {
        List<String> out = new ArrayList<>();
        if (query == null) return out;
        for (String tok : query.split("[\\s，。？?！!、,.()（）\"']+")) {
            if (tok.length() >= 2 && tok.length() <= 60) out.add(tok);
        }
        return out;
    }

    /**
     * 从问句里挑出"最像字面量常量"的关键词，供 FR-06 字符串检索使用。
     *
     * <p>修复 F-03：原来取"最后一个词元"，中文问句（"字符串 864209 出现在哪里"）
     * 会取到"出现在哪里"，LIKE 必然 0 命中，把可查到的常量判成 NO_CANDIDATE。
     *
     * <p>优先级：
     * <ol>
     *   <li>含数字、下划线、连字符、点、斜杠、冒号的 token（常量/URL/包名形态）；</li>
     *   <li>最长的纯 ASCII 标识符 token；</li>
     *   <li>最长 token；</li>
     *   <li>整句（兜底）。</li>
     * </ol>
     */
    static String pickLiteralKeyword(List<String> tokens, String query) {
        if (tokens == null || tokens.isEmpty()) return query == null ? "" : query.trim();

        String best = null;
        for (String t : tokens) {
            if (t.matches(".*[0-9_\\-./:@].*")) {
                if (best == null || t.length() > best.length()) best = t;
            }
        }
        if (best != null) return best;

        for (String t : tokens) {
            if (t.matches("[\\x21-\\x7e]+")) {          // 纯 ASCII 可见字符
                if (best == null || t.length() > best.length()) best = t;
            }
        }
        if (best != null) return best;

        for (String t : tokens) {
            if (best == null || t.length() > best.length()) best = t;
        }
        return best == null ? (query == null ? "" : query.trim()) : best;
    }

    static String escapeLike(String s) {
        return s.replace("'", "''");
    }

    // Seam：便于测试注入 indexer（构造注入亦可，保持 Spring 单例时用静态委托）
    private SmaliIndexer indexer() { return new SmaliIndexer(); }
}
