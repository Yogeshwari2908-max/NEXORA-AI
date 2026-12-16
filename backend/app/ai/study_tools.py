import json
import re
import uuid
from typing import Any

import numpy as np

from app.ai.embeddings import cosine_similarity, embed_query, embed_texts
from app.ai.llm_client import llm_client
from app.ai.nlp import extract_keywords_and_concepts, extractive_summary, split_sentences
from app.models.knowledge import Document
from app.schemas.ai import DefinitionItem, NotesSection, QuizQuestion


async def generate_document_summary(doc: Document, mode: str = "detailed") -> tuple[str, list[str]]:
    text = (doc.extracted_text or "").strip()
    if not text:
        return "Document has no extracted text available.", []

    num_sent = 3 if mode == "short" else 7
    extractive = extractive_summary(text, num_sentences=num_sent)
    takeaways = split_sentences(extractive)[:5]

    if llm_client.is_configured:
        instruction = (
            "Provide a concise 3-sentence summary and 4 bullet key takeaways."
            if mode == "short"
            else "Provide a comprehensive structured summary and 5 concrete key takeaways."
        )
        llm_out = await llm_client.generate(
            "Summarize strictly using the provided document text. Never add external facts.",
            f"Document: {doc.title}\nTask: {instruction}\nReturn JSON with keys 'summary' (string) and 'key_takeaways' (list of strings).\n\nContent:\n{text[:10000]}",
            temperature=0.2,
        )
        if llm_out:
            try:
                match = re.search(r"\{.*\}", llm_out, re.DOTALL)
                if match:
                    parsed = json.loads(match.group(0))
                    return str(parsed.get("summary", extractive)), [
                        str(x) for x in parsed.get("key_takeaways", takeaways)
                    ]
            except Exception:
                return llm_out, takeaways

    return extractive, takeaways


async def generate_structured_notes(doc: Document, focus_topic: str | None = None) -> dict[str, Any]:
    text = (doc.extracted_text or "").strip()
    if not text:
        return {"sections": [], "definitions": [], "highlighted_concepts": []}

    nlp_info = extract_keywords_and_concepts(text, top_k=10)
    concepts = nlp_info["concepts"] or [k.title() for k in nlp_info["keywords"][:6]]

    if llm_client.is_configured:
        focus_clause = f"Focus especially on: {focus_topic}." if focus_topic else ""
        llm_out = await llm_client.generate(
            "Convert the source document into structured study notes grounded strictly in the text.",
            (
                f"Document: {doc.title}. {focus_clause}\n"
                "Return valid JSON: {\"sections\": [{\"heading\": str, \"bullets\": [str]}], "
                "\"definitions\": [{\"term\": str, \"definition\": str}], "
                "\"highlighted_concepts\": [str]}.\n\nContent:\n" + text[:10000]
            ),
            temperature=0.2,
        )
        if llm_out:
            try:
                match = re.search(r"\{.*\}", llm_out, re.DOTALL)
                if match:
                    parsed = json.loads(match.group(0))
                    return {
                        "sections": [NotesSection(**s) for s in parsed.get("sections", [])],
                        "definitions": [DefinitionItem(**d) for d in parsed.get("definitions", [])],
                        "highlighted_concepts": [str(c) for c in parsed.get("highlighted_concepts", concepts)],
                    }
            except Exception:
                pass

    # Deterministic grounded notes extraction
    sentences = split_sentences(text)
    if focus_topic and sentences:
        f_vec = np.asarray(embed_query(focus_topic), dtype=np.float32)
        s_vecs = np.asarray(embed_texts(sentences[:60]), dtype=np.float32)
        scored = sorted(zip(s_vecs @ f_vec, sentences[:60]), key=lambda x: x[0], reverse=True)
        sentences = [s for _, s in scored]

    sections: list[NotesSection] = []
    overview_bullets = sentences[:4] if sentences else [text[:300]]
    sections.append(NotesSection(heading="Core Overview", bullets=overview_bullets))

    # Group supporting sentences by extracted topics/concepts
    for concept in (nlp_info["topics"] + concepts)[:3]:
        matched = [s for s in sentences if concept.lower() in s.lower()][:4]
        if matched:
            sections.append(NotesSection(heading=concept, bullets=matched))

    if len(sections) == 1 and len(sentences) > 4:
        sections.append(NotesSection(heading="Detailed Points", bullets=sentences[4:9]))

    # Extract "X is Y" or "X: Y" definitions from text
    definitions: list[DefinitionItem] = []
    seen_terms: set[str] = set()
    for s in sentences:
        m = re.match(r"^([A-Z][A-Za-z0-9\-\s]{2,40})\s+(?:is|are|refers to|means)\s+(.{15,220})$", s)
        if m:
            term = m.group(1).strip()
            if term.lower() not in seen_terms:
                definitions.append(DefinitionItem(term=term, definition=s))
                seen_terms.add(term.lower())
        if len(definitions) >= 5:
            break

    if not definitions:
        for kw in concepts[:4]:
            match_s = next((s for s in sentences if kw.lower() in s.lower()), None)
            if match_s:
                definitions.append(DefinitionItem(term=kw, definition=match_s))

    return {
        "sections": sections,
        "definitions": definitions,
        "highlighted_concepts": concepts[:8],
    }


async def generate_flashcards_from_doc(doc: Document, count: int = 6) -> list[dict[str, str]]:
    text = (doc.extracted_text or "").strip()
    if not text:
        return []

    if llm_client.is_configured:
        llm_out = await llm_client.generate(
            "Create factual study flashcards grounded strictly in the provided source text.",
            (
                f"Generate {count} flashcards from '{doc.title}'. Return a JSON array of objects with keys "
                "'question', 'answer', and 'difficulty' ('easy'|'medium'|'hard').\n\nContent:\n" + text[:10000]
            ),
            temperature=0.25,
        )
        if llm_out:
            try:
                match = re.search(r"\[.*\]", llm_out, re.DOTALL)
                if match:
                    items = json.loads(match.group(0))
                    cleaned = []
                    for item in items[:count]:
                        if item.get("question") and item.get("answer"):
                            cleaned.append(
                                {
                                    "question": str(item["question"]),
                                    "answer": str(item["answer"]),
                                    "difficulty": str(item.get("difficulty", "medium")).lower()
                                    if str(item.get("difficulty", "")).lower() in {"easy", "medium", "hard"}
                                    else "medium",
                                }
                            )
                    if cleaned:
                        return cleaned
            except Exception:
                pass

    sentences = split_sentences(text)
    nlp_info = extract_keywords_and_concepts(text, top_k=count * 2)
    concepts = nlp_info["concepts"] + [k.title() for k in nlp_info["keywords"]]
    cards: list[dict[str, str]] = []
    used_sentences: set[str] = set()

    for concept in concepts:
        if len(cards) >= count:
            break
        match_s = next(
            (s for s in sentences if concept.lower() in s.lower() and s not in used_sentences),
            None,
        )
        if match_s:
            used_sentences.add(match_s)
            cards.append(
                {
                    "question": f"According to '{doc.title}', what is explained about {concept}?",
                    "answer": match_s,
                    "difficulty": "medium",
                }
            )

    for s in sentences:
        if len(cards) >= count:
            break
        if s not in used_sentences:
            used_sentences.add(s)
            words = s.split()
            topic_hint = " ".join(words[:4]).rstrip(",.;:")
            cards.append(
                {
                    "question": f"Explain the concept referenced in '{doc.title}' regarding \"{topic_hint}...\":",
                    "answer": s,
                    "difficulty": "easy" if len(words) < 22 else "hard",
                }
            )

    return cards[:count]


async def generate_quiz_from_doc(
    doc: Document,
    num_questions: int = 5,
    include_short_answer: bool = True,
) -> list[QuizQuestion]:
    text = (doc.extracted_text or "").strip()
    if not text:
        return []

    if llm_client.is_configured:
        llm_out = await llm_client.generate(
            "Create an educational quiz strictly grounded in the source document.",
            (
                f"Generate {num_questions} questions from '{doc.title}' "
                f"({'include both mcq and short_answer' if include_short_answer else 'mcq only'}). "
                "Return JSON array of objects: "
                "{\"question_type\": \"mcq\"|\"short_answer\", \"question\": str, \"options\": [str], "
                "\"correct_answer\": str, \"explanation\": str, \"source_excerpt\": str}.\n\nContent:\n"
                + text[:10000]
            ),
            temperature=0.25,
        )
        if llm_out:
            try:
                match = re.search(r"\[.*\]", llm_out, re.DOTALL)
                if match:
                    items = json.loads(match.group(0))
                    parsed_qs: list[QuizQuestion] = []
                    for item in items[:num_questions]:
                        parsed_qs.append(
                            QuizQuestion(
                                id=uuid.uuid4().hex[:8],
                                question_type="short_answer"
                                if item.get("question_type") == "short_answer"
                                else "mcq",
                                question=str(item["question"]),
                                options=[str(o) for o in item.get("options", [])],
                                correct_answer=str(item["correct_answer"]),
                                explanation=str(item.get("explanation", "")),
                                source_excerpt=item.get("source_excerpt"),
                            )
                        )
                    if parsed_qs:
                        return parsed_qs
            except Exception:
                pass

    sentences = split_sentences(text)
    nlp_info = extract_keywords_and_concepts(text, top_k=max(10, num_questions * 3))
    term_pool = list(dict.fromkeys(nlp_info["concepts"] + [k.title() for k in nlp_info["keywords"]]))
    if len(term_pool) < 4:
        term_pool.extend(["Gradient Descent", "Feature Scaling", "Cross Validation", "Model Evaluation"])

    questions: list[QuizQuestion] = []
    for idx, s in enumerate(sentences):
        if len(questions) >= num_questions:
            break
        matched_term = next((t for t in term_pool if t.lower() in s.lower()), None)
        if not matched_term:
            continue

        is_short = include_short_answer and (idx % 3 == 2)
        if is_short:
            questions.append(
                QuizQuestion(
                    id=uuid.uuid4().hex[:8],
                    question_type="short_answer",
                    question=f"Based on '{doc.title}', summarize what the text states about {matched_term}.",
                    options=[],
                    correct_answer=s,
                    explanation=f"Supported directly by the document excerpt: \"{s}\"",
                    source_excerpt=s,
                )
            )
        else:
            distractors = [t for t in term_pool if t.lower() != matched_term.lower()][:3]
            options = [matched_term] + distractors
            # Deterministic rotation so correct answer isn't always index 0
            shift = idx % len(options)
            options = options[shift:] + options[:shift]
            masked = re.sub(re.escape(matched_term), "______", s, count=1, flags=re.IGNORECASE)
            questions.append(
                QuizQuestion(
                    id=uuid.uuid4().hex[:8],
                    question_type="mcq",
                    question=f"Complete the statement from '{doc.title}': {masked}",
                    options=options,
                    correct_answer=matched_term,
                    explanation=f"In '{doc.title}', the exact statement reads: \"{s}\"",
                    source_excerpt=s,
                )
            )

    # Guarantee at least 1 question if document had text
    if not questions and sentences:
        s0 = sentences[0]
        questions.append(
            QuizQuestion(
                id=uuid.uuid4().hex[:8],
                question_type="short_answer",
                question=f"What is the main point introduced at the start of '{doc.title}'?",
                options=[],
                correct_answer=s0,
                explanation=f"From '{doc.title}': \"{s0}\"",
                source_excerpt=s0,
            )
        )

    return questions


async def compare_two_documents(doc_a: Document, doc_b: Document) -> dict[str, Any]:
    text_a = (doc_a.extracted_text or "").strip()
    text_b = (doc_b.extracted_text or "").strip()

    vecs = embed_texts([text_a[:4000] or doc_a.title, text_b[:4000] or doc_b.title])
    sim = round(max(0.0, cosine_similarity(vecs[0], vecs[1])), 4) if len(vecs) == 2 else 0.0

    info_a = extract_keywords_and_concepts(text_a, top_k=12)
    info_b = extract_keywords_and_concepts(text_b, top_k=12)

    terms_a = {t.lower(): t for t in info_a["concepts"] + info_a["keywords"]}
    terms_b = {t.lower(): t for t in info_b["concepts"] + info_b["keywords"]}

    shared_keys = set(terms_a.keys()) & set(terms_b.keys())
    only_a = [terms_a[k] for k in list(set(terms_a.keys()) - shared_keys)[:5]]
    only_b = [terms_b[k] for k in list(set(terms_b.keys()) - shared_keys)[:5]]
    shared_concepts = [terms_a[k] for k in list(shared_keys)[:8]]

    if llm_client.is_configured:
        llm_out = await llm_client.generate(
            "Compare two documents strictly based on their actual content.",
            (
                f"Document A ({doc_a.title}):\n{text_a[:5000]}\n\n"
                f"Document B ({doc_b.title}):\n{text_b[:5000]}\n\n"
                "Return JSON: {\"similarities\": [str], \"differences\": [str], "
                "\"potential_conflicts\": [str], \"synthesis\": str}"
            ),
            temperature=0.2,
        )
        if llm_out:
            try:
                match = re.search(r"\{.*\}", llm_out, re.DOTALL)
                if match:
                    parsed = json.loads(match.group(0))
                    return {
                        "semantic_similarity": sim,
                        "shared_concepts": shared_concepts,
                        "similarities": [str(x) for x in parsed.get("similarities", [])],
                        "differences": [str(x) for x in parsed.get("differences", [])],
                        "potential_conflicts": [str(x) for x in parsed.get("potential_conflicts", [])],
                        "synthesis": str(parsed.get("synthesis", "")),
                    }
            except Exception:
                pass

    similarities = [
        f"Overall semantic similarity score between '{doc_a.title}' and '{doc_b.title}' is {sim:.2f}."
    ]
    if shared_concepts:
        similarities.append(f"Both documents cover: {', '.join(shared_concepts[:6])}.")
    else:
        similarities.append("The two documents share minimal direct keyword overlap.")

    differences = []
    if only_a:
        differences.append(f"'{doc_a.title}' uniquely emphasizes: {', '.join(only_a)}.")
    if only_b:
        differences.append(f"'{doc_b.title}' uniquely emphasizes: {', '.join(only_b)}.")
    differences.append(
        f"Length comparison: '{doc_a.title}' has {doc_a.word_count} words vs. '{doc_b.title}' with {doc_b.word_count} words."
    )

    # Check for numeric or negation divergence on shared concepts
    sents_a = split_sentences(text_a)
    sents_b = split_sentences(text_b)
    conflicts: list[str] = []
    for concept in shared_concepts[:3]:
        sa = next((s for s in sents_a if concept.lower() in s.lower()), None)
        sb = next((s for s in sents_b if concept.lower() in s.lower()), None)
        if sa and sb:
            neg_a = bool(re.search(r"\b(not|never|cannot|no|without|less)\b", sa.lower()))
            neg_b = bool(re.search(r"\b(not|never|cannot|no|without|less)\b", sb.lower()))
            if neg_a != neg_b:
                conflicts.append(
                    f"Potential framing difference on '{concept}': '{doc_a.title}' states \"{sa[:120]}...\" while '{doc_b.title}' states \"{sb[:120]}...\""
                )

    if not conflicts:
        conflicts.append("No explicit factual contradictions were detected across shared terms.")

    synthesis = (
        f"'{doc_a.title}' and '{doc_b.title}' share a semantic similarity of {sim:.2f}. "
        + (f"Common themes include {', '.join(shared_concepts[:4])}. " if shared_concepts else "")
        + "Review the unique concepts above to combine complementary insights."
    )

    return {
        "semantic_similarity": sim,
        "shared_concepts": shared_concepts,
        "similarities": similarities,
        "differences": differences,
        "potential_conflicts": conflicts,
        "synthesis": synthesis,
    }
