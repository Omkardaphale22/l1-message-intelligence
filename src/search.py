"""
Part 3 - Semantic Search and Intelligent Assistant.

Design choice (disclosed in the README): rather than a real embeddings
model - which would mean either calling an external API (forbidden by the
brief) or bundling a multi-hundred-MB local model for a 20-topic corpus -
this assistant is built from two layers:

  1. A small set of INTENT RULES for the question shapes the brief itself
     lists as examples ("what's pending today", "what was completed",
     "why is X critical", etc.). These read directly from the structured
     outputs of Parts 1/2/3 (priority log, groups, routing decisions) -
     they never re-derive facts from scratch, so answers are always
     traceable to a concrete earlier decision.
  2. A LEXICAL FALLBACK (word-overlap search over group titles/summaries/
     message text) for anything else, e.g. "show messages about the
     project report" - a real keyword/TF-style local search, not an
     embeddings model, but local, fast, and fully explainable.

If neither layer finds strong enough evidence, the assistant says so
explicitly rather than fabricating an answer (a hard requirement of the
brief). This is what makes the "insufficient evidence" case (see
DQ08 in the L2 demo query set - a question about a subject that never
appears anywhere in the data) work correctly without being special-cased.

Also included: a naive O(n) linear scan and a precomputed inverted-index
lookup for the SAME lexical search, timed with time.perf_counter(), used
for the README's "before vs after" benchmark comparison. Numbers are
measured live against the actual corpus - never fabricated.
"""

import re
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

_WORD_RE = re.compile(r"[a-z0-9]+")
_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "of", "to", "on", "in",
    "for", "and", "or", "what", "which", "does", "do", "did", "this",
    "that", "it", "be", "has", "have", "had", "about", "with", "our",
}


def _tokenize(text: str) -> List[str]:
    return [w for w in _WORD_RE.findall((text or "").lower()) if w not in _STOPWORDS]


@dataclass
class QueryAnswer:
    query: str
    answer: str
    supporting_message_ids: List[str] = field(default_factory=list)
    group_ids: List[str] = field(default_factory=list)
    relevance_scores: Dict[str, float] = field(default_factory=dict)
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "query": self.query,
            "answer": self.answer,
            "supporting_message_ids": self.supporting_message_ids,
            "group_ids": self.group_ids,
            "relevance_scores": {k: round(v, 3) for k, v in self.relevance_scores.items()},
            "reason": self.reason,
        }


class LexicalIndex:
    """Naive vs optimized (inverted-index) lexical search over a small
    document set, used both by the assistant's fallback layer and by the
    README's benchmark section."""

    def __init__(self, documents: Dict[str, str]):
        # documents: doc_id -> full text to search over
        self.documents = documents
        self._doc_tokens = {doc_id: _tokenize(text) for doc_id, text in documents.items()}
        self._inverted: Dict[str, Set[str]] = None  # built lazily by build_index()

    def build_index(self):
        inverted = defaultdict(set)
        for doc_id, tokens in self._doc_tokens.items():
            for tok in set(tokens):
                inverted[tok].add(doc_id)
        self._inverted = inverted

    def search_naive(self, query: str, top_k: int = 3):
        """O(all documents) every call - no precomputed structures."""
        q_tokens = set(_tokenize(query))
        scores = {}
        for doc_id, tokens in self._doc_tokens.items():
            doc_set = set(tokens)
            if not doc_set or not q_tokens:
                continue
            overlap = len(q_tokens & doc_set)
            if overlap:
                scores[doc_id] = overlap / len(q_tokens)
        # Secondary sort key (doc_id) makes tied scores break deterministically,
        # so naive vs optimized agree even when several docs tie on score.
        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]
        return ranked

    def search_optimized(self, query: str, top_k: int = 3):
        """Uses the precomputed inverted index - only touches documents that
        share at least one token with the query, instead of scanning
        everything."""
        if self._inverted is None:
            self.build_index()
        q_tokens = set(_tokenize(query))
        if not q_tokens:
            return []
        candidate_counts = Counter()
        for tok in q_tokens:
            for doc_id in self._inverted.get(tok, ()):
                candidate_counts[doc_id] += 1
        scores = {doc_id: n / len(q_tokens) for doc_id, n in candidate_counts.items()}
        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]
        return ranked

    def benchmark(self, sample_queries: List[str]) -> dict:
        """Runs both search modes over sample_queries and reports real,
        measured timings + result agreement, for the README's benchmark
        section. No fabricated numbers."""
        t0 = time.perf_counter()
        for q in sample_queries:
            self.search_naive(q)
        naive_time = time.perf_counter() - t0

        self._inverted = None  # force a fresh build so the cost is actually measured
        t0 = time.perf_counter()
        self.build_index()
        index_build_time = time.perf_counter() - t0

        t0 = time.perf_counter()
        for q in sample_queries:
            self.search_optimized(q)
        optimized_time = time.perf_counter() - t0

        # Result quality: does the optimized top-1 match the naive top-1?
        agree = 0
        for q in sample_queries:
            n = self.search_naive(q)
            o = self.search_optimized(q)
            n_top = n[0][0] if n else None
            o_top = o[0][0] if o else None
            if n_top == o_top:
                agree += 1

        return {
            "documents_indexed": len(self.documents),
            "queries_benchmarked": len(sample_queries),
            "naive_total_seconds": round(naive_time, 6),
            "optimized_total_seconds": round(optimized_time, 6),
            "index_build_seconds": round(index_build_time, 6),
            "index_entries": sum(len(v) for v in self._inverted.values()) if self._inverted else 0,
            "top1_result_agreement": f"{agree}/{len(sample_queries)}",
            "note": (
                "Corpus is small (a few hundred grouped documents), so absolute "
                "savings are modest; the inverted index still avoids scanning "
                "every document per query and is what would matter at scale."
            ),
        }


class Assistant:
    def __init__(self, engine, routing_decisions: List[dict], message_texts: Dict[str, str]):
        self.engine = engine
        self.routing_by_id = {r["message_id"]: r for r in routing_decisions}
        self.message_texts = message_texts

        # Build the lexical corpus: one "document" per group.
        docs = {}
        for g in engine.groups.values():
            text = g.title + " " + g.summary() + " " + " ".join(
                message_texts.get(mid, "") for mid in g.related_message_ids
            )
            docs[g.group_id] = text
        self.index = LexicalIndex(docs)
        self.index.build_index()

        # Latest priority decision per item_id, for quick lookup.
        self.latest_priority: Dict[str, dict] = {}
        for entry in engine.priority_log:
            self.latest_priority[entry["item_id"]] = entry  # log is chronological -> last wins

    # -- intent handlers -----------------------------------------------------
    def _pending_high_priority(self, levels, scope_ids=None) -> QueryAnswer:
        hits = []
        for item_id, decision in self.latest_priority.items():
            if scope_ids is not None and decision["message_id"] not in scope_ids:
                continue
            if decision["priority"] not in levels:
                continue
            item = self.engine.items[item_id]
            if item.status in ("completed", "cancelled"):
                continue
            hits.append((item, decision))
        if not hits:
            return QueryAnswer(
                query="", answer=f"No items are currently at {'/'.join(levels)} priority and still pending.",
                reason="Checked the priority log for the requested levels; none matched an open item.",
            )
        answer = "; ".join(f"'{it.title}' ({d['priority']}, item {it.item_id})" for it, d in hits)
        return QueryAnswer(
            query="",
            answer=f"{len(hits)} item(s) are {'/'.join(levels)} priority and still pending: {answer}.",
            supporting_message_ids=[d["message_id"] for _, d in hits],
            group_ids=[self.engine.item_to_group[it.item_id] for it, _ in hits],
            relevance_scores={d["message_id"]: d["confidence"] for _, d in hits},
            reason="Latest priority-log entry for each item was checked; only open (non-completed/cancelled) items are included.",
        )

    def _became_priority(self, levels, scope_ids=None) -> QueryAnswer:
        """Historical question ('which task BECAME critical') - scans the
        full priority-log history rather than only the latest decision per
        item, since a later, calmer message can lower an item's *current*
        priority without erasing the fact that it once spiked."""
        hits = [d for d in self.engine.priority_log
                if d["priority"] in levels and (scope_ids is None or d["message_id"] in scope_ids)]
        if not hits:
            return QueryAnswer(
                query="", answer=f"No item reached {'/'.join(levels)} priority in the messages checked.",
                reason="Scanned the full priority-log history for the requested levels; none matched.",
            )
        parts = []
        for d in hits:
            item = self.engine.items.get(d["item_id"])
            title = item.title if item else d["item_id"]
            parts.append(f"'{title}' (via {d['message_id']}: {d['reason']})")
        return QueryAnswer(
            query="",
            answer=f"{len(hits)} item(s) reached {'/'.join(levels)} priority: " + "; ".join(parts),
            supporting_message_ids=[d["message_id"] for d in hits],
            group_ids=[self.engine.item_to_group.get(d["item_id"], "") for d in hits],
            relevance_scores={d["message_id"]: d["confidence"] for d in hits},
            reason="Scanned the full priority-log history (not just the latest decision), since priority can rise and later fall.",
        )

    def _rescheduled(self, scope_ids=None) -> QueryAnswer:
        hits = [g for g in self.engine.groups.values() if g.had_reschedule_event
                and (scope_ids is None or set(g.related_message_ids) & scope_ids)]
        if not hits:
            return QueryAnswer(query="", answer="No meetings/events were rescheduled.",
                                reason="Checked every group's reschedule-event flag; none were set.")
        parts = []
        for g in hits:
            when = g.latest_deadline + (f" at {g.latest_time}" if g.latest_time else "")
            note = "" if g.status == "rescheduled" else f" (current status is now '{g.status}')"
            parts.append(f"'{g.title}' -> {when}{note}")
        return QueryAnswer(
            query="",
            answer=f"{len(hits)} meeting(s)/event(s) were rescheduled: " + "; ".join(parts) + ".",
            supporting_message_ids=[mid for g in hits for mid in g.related_message_ids],
            group_ids=[g.group_id for g in hits],
            reason="Matched groups where a 'moved to DATE at TIME' or 'the time is now TIME' message was seen at any point.",
        )

    def _by_status(self, statuses, scope_ids=None) -> QueryAnswer:
        hits = []
        for g in self.engine.groups.values():
            if g.status not in statuses:
                continue
            if scope_ids is not None and not (set(g.related_message_ids) & scope_ids):
                continue
            hits.append(g)
        if not hits:
            return QueryAnswer(query="", answer=f"No items currently have status: {'/'.join(statuses)}.",
                                reason="Checked every related-message group's status field; none matched.")
        answer = "; ".join(f"'{g.title}' ({g.status}, {g.group_id})" for g in hits)
        return QueryAnswer(
            query="",
            answer=f"{len(hits)} item(s) match status {'/'.join(statuses)}: {answer}.",
            supporting_message_ids=[mid for g in hits for mid in g.related_message_ids],
            group_ids=[g.group_id for g in hits],
            relevance_scores={g.group_id: g.confidence() for g in hits},
            reason="Matched by the group's tracked status field, which is updated chronologically as new messages arrive.",
        )

    def _by_route(self, route, scope_ids=None) -> QueryAnswer:
        hits = [r for r in self.routing_by_id.values() if r["route"] == route
                and (scope_ids is None or r["message_id"] in scope_ids)]
        if not hits:
            return QueryAnswer(query="", answer=f"No messages are currently routed as '{route}'.",
                                reason="Checked privacy-routing decisions for every message in scope.")
        ids = [h["message_id"] for h in hits]
        return QueryAnswer(
            query="",
            answer=f"{len(hits)} message(s) are routed as '{route}': {', '.join(ids)}.",
            supporting_message_ids=ids,
            reason=f"Each message's privacy-routing decision (derived from Part 3 sensitivity detection) was '{route}'.",
        )

    def _status_of_referenced_message(self, query: str) -> Optional[QueryAnswer]:
        m = re.search(r"\b([A-Z]+_\d+)\b", query)
        if not m:
            return None
        ref_id = m.group(1)
        text = self.message_texts.get(ref_id)
        if text is None:
            return QueryAnswer(query="", answer=f"'{ref_id}' was not found in the loaded data.",
                                reason="No message with that ID exists in the currently loaded dataset.")
        match = self.engine.index.match(text.lower())
        if match is None:
            return QueryAnswer(
                query="", answer=f"'{ref_id}' does not clearly reference any tracked task or event.",
                supporting_message_ids=[ref_id],
                reason="No key-phrase match was found linking this message to an existing tracked item.",
            )
        item_id, _ = match
        group_id = self.engine.item_to_group[item_id]
        group = self.engine.groups[group_id]
        return QueryAnswer(
            query="",
            answer=f"The task/event referenced by {ref_id} ('{group.title}') currently has status: {group.status}.",
            supporting_message_ids=group.related_message_ids,
            group_ids=[group_id],
            reason=f"{ref_id} was linked to item {item_id} via key-phrase matching; status reflects the latest message affecting that item.",
        )

    def _why_priority(self, query: str) -> Optional[QueryAnswer]:
        if "why" not in query.lower() or "critical" not in query.lower() and "high" not in query.lower() and "priority" not in query.lower():
            return None
        m = re.search(r"\b([A-Z]+_\d+)\b", query)
        target_item = None
        if m:
            text = self.message_texts.get(m.group(1))
            if text:
                match = self.engine.index.match(text.lower())
                if match:
                    target_item = match[0]
        if target_item is None:
            crit = [d for d in self.latest_priority.values() if d["priority"] in ("critical", "high")]
            if not crit:
                return QueryAnswer(query="", answer="No item is currently marked critical or high priority.",
                                    reason="Checked the priority log; nothing matched.")
            d = crit[0]
            target_item = d["item_id"]
        d = self.latest_priority.get(target_item)
        if d is None:
            return QueryAnswer(query="", answer="Insufficient evidence to explain a priority for that item.",
                                reason="No priority-log entry exists for the referenced item.")
        return QueryAnswer(
            query="", answer=d["reason"],
            supporting_message_ids=[d["message_id"]],
            group_ids=[self.engine.item_to_group.get(target_item, "")],
            relevance_scores={d["message_id"]: d["confidence"]},
            reason="Directly quoting the most recent priority-log decision and its signals for this item.",
        )

    def _conflicting_deadlines(self, scope_ids=None) -> QueryAnswer:
        hits = [g for g in self.engine.groups.values() if g.had_conflict
                and (scope_ids is None or set(g.related_message_ids) & scope_ids)]
        if not hits:
            return QueryAnswer(query="", answer="No conflicting or uncertain deadlines were found.",
                                reason="Checked every group's conflict flag; none were set.")
        answer = "; ".join(f"'{g.title}' ({g.group_id})" for g in hits)
        return QueryAnswer(
            query="",
            answer=f"{len(hits)} item(s) had a reported deadline conflict: {answer}.",
            supporting_message_ids=[mid for g in hits for mid in g.related_message_ids],
            group_ids=[g.group_id for g in hits],
            reason="A conflict was flagged whenever a message stated a new due date 'although the earlier message listed another date'.",
        )

    def _fallback_lexical(self, query: str) -> QueryAnswer:
        results = self.index.search_optimized(query, top_k=3)
        if not results or results[0][1] < 0.34:
            return QueryAnswer(
                query="", answer="Insufficient evidence in the processed messages to answer this confidently.",
                reason="No group's title/summary/messages had enough keyword overlap with the query to support an answer.",
            )
        best_group_id, best_score = results[0]
        group = self.engine.groups[best_group_id]
        return QueryAnswer(
            query="",
            answer=group.summary(),
            supporting_message_ids=group.related_message_ids,
            group_ids=[gid for gid, _ in results],
            relevance_scores={gid: score for gid, score in results},
            reason=f"Matched via keyword overlap between the query and this group's title/messages (top score {best_score:.2f}).",
        )

    # -- main entry point ------------------------------------------------
    def answer(self, query: str, scope_ids: Optional[Set[str]] = None) -> QueryAnswer:
        q = query.lower()

        if "became" in q and ("critical" in q or "high" in q):
            levels = []
            if "critical" in q:
                levels.append("critical")
            if "high" in q:
                levels.append("high")
            result = self._became_priority(levels, scope_ids)
        elif "today" in q and ("task" in q or "complete" in q or "pending" in q):
            result = self._pending_high_priority(["critical", "high", "medium", "low"], scope_ids)
        elif ("critical" in q or "high" in q or "high-priority" in q) and "why" not in q:
            levels = []
            if "critical" in q:
                levels.append("critical")
            if "high" in q:
                levels.append("high")
            result = self._pending_high_priority(levels or ["critical", "high"], scope_ids)
        elif "why" in q:
            result = self._why_priority(query)
            if result is None:
                result = self._fallback_lexical(query)
        elif "reschedul" in q or "moved" in q:
            result = self._rescheduled(scope_ids)
        elif "complet" in q or "cancel" in q:
            statuses = set()
            if "complet" in q:
                statuses.add("completed")
            if "cancel" in q:
                statuses.add("cancelled")
            result = self._by_status(statuses, scope_ids)
        elif "conflict" in q or "uncertain" in q or "deadlines have changed" in q or "deadline changed" in q:
            result = self._conflicting_deadlines(scope_ids)
        elif "block" in q:
            result = self._by_route("blocked", scope_ids)
        elif "confirm" in q and ("require" in q or "before" in q or "which message" in q):
            result = self._by_route("confirm", scope_ids)
        elif re.search(r"\b[A-Z]+_\d+\b", query) and ("status" in q or "latest" in q):
            result = self._status_of_referenced_message(query)
            if result is None:
                result = self._fallback_lexical(query)
        else:
            result = self._fallback_lexical(query)

        result.query = query
        return result
