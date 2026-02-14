import re
from dataclasses import dataclass

from app.data.domain_knowledge import DOMAIN_KEYWORDS, SYNONYMS


@dataclass
class EnhancedQuery:
    original_query: str
    domain: str
    expanded_query: str
    extracted_parameters: dict[str, str]
    matched_terms: list[str]


class QueryProcessor:
    DOMAIN_ALIASES = {
        "radar": "radar",
        "communication": "communication",
        "comm": "communication",
        "navigation": "navigation",
        "nav": "navigation",
        "chip": "chip",
        "ic": "chip",
    }

    def detect_domain(self, query: str, preferred_domain: str | None = None) -> str:
        if preferred_domain:
            normalized = preferred_domain.strip().lower()
            if normalized in self.DOMAIN_ALIASES:
                return self.DOMAIN_ALIASES[normalized]
            if normalized in DOMAIN_KEYWORDS:
                return normalized

        lowered = query.lower()
        score: dict[str, int] = {name: 0 for name in DOMAIN_KEYWORDS}

        for alias, domain in self.DOMAIN_ALIASES.items():
            if alias in lowered:
                score[domain] += 1

        for domain, keywords in DOMAIN_KEYWORDS.items():
            for keyword in keywords:
                if keyword.lower() in lowered:
                    score[domain] += 1

        detected = max(score, key=score.get)
        if score[detected] == 0:
            return "general"
        return detected

    def expand_query(self, query: str) -> tuple[str, list[str]]:
        lowered = query.lower()
        matched_terms: list[str] = []
        expanded_parts = [query]

        for term, variants in SYNONYMS.items():
            if term in lowered:
                matched_terms.append(term)
                expanded_parts.extend(variants)
                continue
            if any(v.lower() in lowered for v in variants):
                matched_terms.append(term)
                expanded_parts.extend(variants)

        dedup: list[str] = []
        for part in expanded_parts:
            if part not in dedup:
                dedup.append(part)
        return " ; ".join(dedup), matched_terms

    def extract_parameters(self, query: str) -> dict[str, str]:
        # Define patterns with keyword requirements to avoid cross-matching
        # Priority: keyword-specific patterns first, then generic patterns
        pattern_variants = [
            # High priority: patterns with explicit keywords
            (r"带宽\S*?(\d+(?:\.\d+)?)\s*(Hz|kHz|MHz|GHz)", "bandwidth"),
            (r"(?:探测距离|范围)\S*?(\d+(?:\.\d+)?)\s*(km|m)", "distance"),
            (r"bandwidth\S*?(\d+(?:\.\d+)?)\s*(Hz|kHz|MHz|GHz)", "bandwidth"),
            (r"range\S*?(\d+(?:\.\d+)?)\s*(km|m)", "distance"),
            # Lower priority: generic patterns (only use if not already found)
            (r"(\d+(?:\.\d+)?)\s*(GHz|MHz|kHz)", "frequency"),
            (r"(20\d{2})\s*[-~至]\s*(20\d{2})", "year_range"),
            (r"SNR\s*[<>=]+\s*(-?\d+(?:\.\d+)?)\s*dB", "snr"),
        ]

        extracted: dict[str, str] = {}
        for pattern, name in pattern_variants:
            # Skip if this parameter type was already found
            if name in extracted:
                continue
            match = re.search(pattern, query, re.IGNORECASE)
            if match:
                # Remove spaces and concatenate groups
                parts = [part.strip() for part in match.groups() if part]
                extracted[name] = "".join(parts)
        return extracted

    def enhance(
        self,
        query: str,
        preferred_domain: str | None = None,
        history: list[str] | None = None,
    ) -> EnhancedQuery:
        history = history or []
        stitched_query = query
        if history:
            recent_context = " | ".join(history[-2:])
            stitched_query = f"{recent_context} | 当前问题: {query}"

        domain = self.detect_domain(stitched_query, preferred_domain)
        expanded, matched_terms = self.expand_query(stitched_query)
        parameters = self.extract_parameters(stitched_query)

        return EnhancedQuery(
            original_query=query,
            domain=domain,
            expanded_query=expanded,
            extracted_parameters=parameters,
            matched_terms=matched_terms,
        )
