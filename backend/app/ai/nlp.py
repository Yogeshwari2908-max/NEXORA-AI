import re
from collections import Counter
from typing import Any

import numpy as np

from app.ai.embeddings import embed_texts

STOPWORDS = {
    "a", "about", "above", "after", "again", "against", "all", "also", "am", "an", "and",
    "any", "are", "as", "at", "be", "because", "been", "before", "being", "below",
    "between", "both", "but", "by", "can", "could", "did", "do", "does", "doing", "down",
    "during", "each", "few", "for", "from", "further", "had", "has", "have", "having",
    "he", "her", "here", "hers", "herself", "him", "himself", "his", "how", "i", "if",
    "in", "into", "is", "it", "its", "itself", "just", "me", "more", "most", "my",
    "myself", "no", "nor", "not", "now", "of", "off", "on", "once", "only", "or", "other",
    "our", "ours", "ourselves", "out", "over", "own", "same", "she", "should", "so",
    "some", "such", "than", "that", "the", "their", "theirs", "them", "themselves",
    "then", "there", "these", "they", "this", "those", "through", "to", "too", "under",
    "until", "up", "very", "was", "we", "were", "what", "when", "where", "which", "while",
    "who", "whom", "why", "will", "with", "you", "your", "yours", "yourself", "yourselves",
    "using", "used", "use", "one", "two", "three", "may", "might", "must", "well", "many",
    "make", "made", "like", "way", "even", "new", "first", "second", "however", "therefore",
    "example", "examples", "including", "within", "without", "across", "based", "data",
    "system", "systems", "method", "methods", "approach", "result", "results", "paper",
    "document", "section", "page", "table", "figure",
}

TOPIC_TAXONOMY: dict[str, set[str]] = {
    "Machine Learning": {
        "machine learning", "supervised", "unsupervised", "regression", "classification",
        "clustering", "random forest", "gradient boosting", "decision tree", "xgboost",
        "scikit", "overfitting", "cross-validation", "feature engineering",
    },
    "Deep Learning & AI": {
        "deep learning", "neural network", "neural networks", "cnn", "rnn", "lstm",
        "transformer", "attention", "backpropagation", "llm", "rag", "embedding",
        "embeddings", "pytorch", "tensorflow", "diffusion", "generative",
    },
    "Data Science & Analytics": {
        "analytics", "forecasting", "time series", "statistics", "probability", "bayesian",
        "hypothesis", "correlation", "variance", "distribution", "visualization", "kpi",
        "demand prediction", "sales forecasting", "revenue",
    },
    "Software Engineering": {
        "architecture", "api", "fastapi", "react", "typescript", "database", "postgresql",
        "sql", "microservices", "docker", "kubernetes", "testing", "ci/cd", "backend",
        "frontend", "algorithm", "concurrency",
    },
    "Security & Privacy": {
        "authentication", "authorization", "encryption", "oauth", "jwt", "bcrypt",
        "vulnerability", "rbac", "firewall", "zero trust", "cryptography", "audit",
    },
    "Business & Strategy": {
        "strategy", "roadmap", "market", "revenue", "growth", "customer", "pricing",
        "okr", "stakeholder", "operations", "product", "retention",
    },
    "Research & Academia": {
        "abstract", "methodology", "experiment", "evaluation", "baseline", "benchmark",
        "ablation", "literature", "citation", "hypothesis", "conclusion",
    },
}


def split_sentences(text: str) -> list[str]:
    raw = re.split(r"(?<=[.!?])\s+|\n{2,}", text.strip())
    return [s.strip() for s in raw if len(s.strip()) >= 25]


def extract_keywords_and_concepts(text: str, top_k: int = 10) -> dict[str, Any]:
    """Extract grounded keywords, capitalized concepts, and matching topics from text."""
    lower = text.lower()
    words = re.findall(r"\b[a-z][a-z0-9\-]{2,}\b", lower)
    filtered = [w for w in words if w not in STOPWORDS]

    unigram_counts = Counter(filtered)
    bigram_counts: Counter[str] = Counter()
    for i in range(len(words) - 1):
        w1, w2 = words[i], words[i + 1]
        if w1 not in STOPWORDS and w2 not in STOPWORDS:
            bigram_counts[f"{w1} {w2}"] += 1

    # Capitalized multi-word phrases (e.g., "Neural Networks", "Gradient Descent")
    cap_phrases = re.findall(r"\b(?:[A-Z][a-zA-Z0-9\-]+(?:\s+[A-Z][a-zA-Z0-9\-]+){1,3})\b", text)
    cap_counts = Counter(p.strip() for p in cap_phrases if len(p.strip()) > 3)

    concepts: list[str] = []
    seen_lower: set[str] = set()

    for phrase, count in cap_counts.most_common(top_k):
        if count >= 1 and phrase.lower() not in seen_lower and len(phrase) <= 60:
            concepts.append(phrase)
            seen_lower.add(phrase.lower())

    for bg, count in bigram_counts.most_common(top_k * 2):
        if len(concepts) >= top_k:
            break
        if count >= 2 and bg not in seen_lower:
            concepts.append(bg.title())
            seen_lower.add(bg)

    keywords: list[str] = []
    for kw, _ in unigram_counts.most_common(top_k * 2):
        if kw not in seen_lower and len(keywords) < top_k:
            keywords.append(kw)
            seen_lower.add(kw)

    # Identify topics supported by lexical matches
    topics: list[str] = []
    topic_scores: list[tuple[str, int]] = []
    for topic, terms in TOPIC_TAXONOMY.items():
        hits = sum(1 for t in terms if t in lower)
        if hits >= 2:
            topic_scores.append((topic, hits))
    topic_scores.sort(key=lambda x: x[1], reverse=True)
    topics = [t for t, _ in topic_scores[:4]]

    if not topics and concepts:
        topics = concepts[:2]

    suggested_tags = []
    for item in (topics + keywords)[:6]:
        tag = re.sub(r"[^a-z0-9\- ]", "", item.lower()).strip().replace(" ", "-")
        if tag and tag not in suggested_tags and len(tag) >= 2:
            suggested_tags.append(tag[:40])

    return {
        "keywords": keywords[:top_k],
        "concepts": concepts[:top_k],
        "topics": topics,
        "suggested_tags": suggested_tags[:6],
    }


def extractive_summary(text: str, num_sentences: int = 5) -> str:
    """Compute a grounded extractive summary using embedding centrality + MMR diversity."""
    sentences = split_sentences(text)
    if not sentences:
        return text[:400].strip()
    if len(sentences) <= num_sentences:
        return " ".join(sentences)

    # Cap sentences for speed on huge documents
    candidates = sentences[:60]
    vecs = np.asarray(embed_texts(candidates), dtype=np.float32)
    centroid = np.mean(vecs, axis=0)
    c_norm = float(np.linalg.norm(centroid))
    if c_norm > 0:
        centroid /= c_norm

    scores = vecs @ centroid
    selected_indices: list[int] = []
    remaining = list(range(len(candidates)))

    while remaining and len(selected_indices) < num_sentences:
        best_idx = None
        best_mmr = -1e9
        for idx in remaining:
            rel = float(scores[idx])
            pos_bonus = 0.08 if idx < 3 else 0.0
            redundancy = 0.0
            if selected_indices:
                sims = [float(np.dot(vecs[idx], vecs[s])) for s in selected_indices]
                redundancy = max(sims)
            mmr = 0.72 * (rel + pos_bonus) - 0.28 * redundancy
            if mmr > best_mmr:
                best_mmr = mmr
                best_idx = idx
        if best_idx is None:
            break
        selected_indices.append(best_idx)
        remaining.remove(best_idx)

    selected_indices.sort()
    return " ".join(candidates[i] for i in selected_indices)


def suggest_title(filename: str, text: str, title_hint: str | None = None) -> str:
    """Derive a clean, meaningful document title from metadata or opening heading."""
    if title_hint and len(title_hint.strip()) >= 3 and title_hint.strip().lower() not in {"untitled", "document"}:
        return title_hint.strip()[:200]

    for line in text.splitlines()[:8]:
        cleaned = line.strip().lstrip("#").strip()
        if 5 <= len(cleaned) <= 110 and not cleaned.endswith("."):
            return cleaned

    stem = filename.rsplit(".", 1)[0]
    stem = re.sub(r"[_\-]+", " ", stem).strip()
    return stem.title() if stem else filename
