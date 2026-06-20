"""语义匹配器 v0.1 - 无LLM版本"""

import re

from app.config import NEGATION_PATTERNS


def normalize(text: str) -> str:
    """大小写及全半角标准化，中英文标点清洗"""
    text = text.lower().strip()
    # 全角转半角（排除 U+3000 全角空格，另作处理）
    fullwide_chars = "！＂＃＄％＆＇（）＊＋，－．／：；＜＝＞？＠［＼］＾＿｀｛｜｝～"
    fullwide_map = {ord(c): ord(c) - 0xFEE0 for c in fullwide_chars}
    text = text.translate(fullwide_map)
    # 处理中文全角空格（U+3000）转为普通空格
    text = text.replace("\u3000", " ")
    # 保留中英文和空格
    text = re.sub(r"[^\u4e00-\u9fff\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    # 折叠中文之间的空格
    text = re.sub(r"([\u4e00-\u9fff])\s+([\u4e00-\u9fff])", r"\1\2", text)
    return text.strip()


def segment_terms(text: str) -> list[str]:
    """简单分词：先按中文标点分句，再每句内做 n-gram，禁止跨句生成碎片"""
    # 先按中文标点分句
    clauses = re.split(r"[,，。！!；;？?\s]+", text)
    terms = []
    for clause in clauses:
        clause = clause.strip()
        if not clause:
            continue
        # 中文按字符级拆分（2-4字窗口），仅在当前短句内
        if re.search(r"[\u4e00-\u9fff]", clause):
            chars = list(clause)
            for sz in [4, 3, 2]:
                for i in range(len(chars) - sz + 1):
                    terms.append("".join(chars[i:i + sz]))
            # 单字
            for c in chars:
                terms.append(c)
        else:
            if len(clause) >= 2:
                terms.append(clause)
    # 去重保持顺序
    seen = set()
    result = []
    for t in terms:
        if t not in seen:
            seen.add(t)
            result.append(t)
    return result


def detect_negation(text: str) -> list[str]:
    """
    否定识别：对否定词后面的内容标记为 negated。
    对于"不"等单字否定，同时捕获前后字符以构建完整否定词。
    简单规则：否定词后直到逗号/句号前的内容。
    """
    negated = []
    segments = re.split(r"[,，。！!；;]", text)
    for seg in segments:
        seg = seg.strip()
        for neg_pat in NEGATION_PATTERNS:
            # 尝试匹配 "否定词 + 内容" 模式
            m = re.search(re.escape(neg_pat) + r"(.{1,15})", seg)
            if m:
                negated_term = m.group(1).strip()
                # 对于单字否定（如"不"），同时捕获前面一个中文字形成完整词
                if len(neg_pat) == 1:
                    prev_m = re.search(r"([\u4e00-\u9fff])" + re.escape(neg_pat), seg)
                    if prev_m:
                        negated_term = normalize(prev_m.group(1) + negated_term)
                if negated_term and len(negated_term) >= 1:
                    negated.append(normalize(negated_term))
    return list(set(negated))


def match_alias_terms(terms: list[str], alias_map: dict[str, list[dict]]) -> dict:
    """AliasTerm 精确匹配"""
    matched = {}
    normalized_terms = [normalize(t) for t in terms]
    for alias_key, aliases in alias_map.items():
        alias_norm = normalize(alias_key)
        for t in normalized_terms:
            if alias_norm == t or t in alias_norm or alias_norm in t:
                if alias_key not in matched:
                    matched[alias_key] = aliases
    return matched
