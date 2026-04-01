import re
from dataclasses import dataclass, field
from typing import Dict, List, Set, Optional
from wtracer.patterns import (
    PatternLoader,
    TechPattern,
    CATEGORY_NAMES,
    DomPattern,
)
from wtracer.engine import PageData


@dataclass
class Detection:
    name: str
    confidence: int
    categories: List[str]
    version: Optional[str] = None
    website: str = ""


@dataclass
class DetectionResult:
    url: str
    detected: List[Detection] = field(default_factory=list)
    implied: List[Detection] = field(default_factory=list)
    status_code: int = 0
    title: str = ""


class Detector:
    def __init__(self, pattern_loader: PatternLoader):
        self.patterns = pattern_loader
        self._compiled_patterns: Dict[str, re.Pattern] = {}

    def get_all_dom_patterns(self) -> List[DomPattern]:
        dom_patterns = []
        seen_selectors = set()
        for pattern in self.patterns.get_all_patterns().values():
            if pattern.dom:
                for dom_pattern in pattern.dom:
                    if (
                        dom_pattern.selector
                        and dom_pattern.selector not in seen_selectors
                    ):
                        seen_selectors.add(dom_pattern.selector)
                        dom_patterns.append(dom_pattern)
        return dom_patterns

    def get_all_js_expressions(self) -> List[str]:
        expressions = set()
        for pattern in self.patterns.get_all_patterns().values():
            if pattern.js:
                for expr in pattern.js.keys():
                    if expr:
                        expressions.add(expr)
        return list(expressions)

    def _get_compiled(self, pat: str) -> Optional[re.Pattern]:
        if pat in self._compiled_patterns:
            return self._compiled_patterns[pat]

        try:
            if ";version:" in pat:
                parts = pat.split(";version:")
                main_pat = parts[0].lstrip("^")
                while main_pat and main_pat.endswith("\\"):
                    main_pat = main_pat[:-1]
                main_pat = (
                    main_pat.replace("\\;", ";").encode().decode("unicode_escape")
                )
            else:
                main_pat = pat.encode().decode("unicode_escape")

            compiled = re.compile(main_pat, re.IGNORECASE)
            self._compiled_patterns[pat] = compiled
            return compiled
        except re.error:
            return None

    def _extract_version(self, version_expr: str, match: re.Match) -> Optional[str]:
        if not version_expr or not match:
            return None

        # Handle conditional: \1?X:Y means if group 1 exists use X, else Y
        if "?" in version_expr and ":" in version_expr:
            parts = version_expr.split("?", 1)
            if len(parts) == 2:
                group_ref = parts[0]
                branches = parts[1].split(":", 1)
                if len(branches) == 2:
                    true_val, false_val = branches
                    try:
                        group_idx = int(group_ref.replace("\\", ""))
                        if match.group(group_idx):
                            return self._resolve_group_ref(true_val, match)
                        else:
                            return self._resolve_group_ref(false_val, match)
                    except (ValueError, IndexError):
                        pass

        # Handle concatenation: \1.\2 or \1.\2.\3
        if "." in version_expr and "\\" in version_expr:
            parts = version_expr.split(".")
            result = []
            for part in parts:
                val = self._resolve_group_ref(part, match)
                if val:
                    result.append(val)
            if result:
                return ".".join(result)

        # Handle simple \1, \2, \3
        return self._resolve_group_ref(version_expr, match)

    def _resolve_group_ref(self, expr: str, match: re.Match) -> Optional[str]:
        if not expr:
            return None

        if expr.startswith("\\"):
            try:
                group_idx = int(expr.replace("\\", ""))
                return match.group(group_idx)
            except (ValueError, IndexError):
                return None

        return expr

    def _match_patterns(
        self, patterns: List[str], text: str
    ) -> Optional[tuple[bool, Optional[str]]]:
        # First pass: try patterns with version extraction
        for pat in patterns:
            if not pat:
                continue
            try:
                if ";version:" in pat:
                    parts = pat.split(";version:")
                    main_pat = parts[0]
                    version_expr = parts[1] if len(parts) > 1 else ""

                    main_pat = main_pat.lstrip("^")
                    while main_pat and main_pat.endswith("\\"):
                        main_pat = main_pat[:-1]
                    main_pat = main_pat.replace("\\;", ";")

                    main_pat = main_pat.encode().decode("unicode_escape")

                    main_compiled = re.compile(main_pat, re.IGNORECASE)
                    match = main_compiled.search(text)
                    if match:
                        version = self._extract_version(version_expr, match)
                        if version:
                            return True, version
            except re.error:
                continue

        # Second pass: try patterns without version extraction
        for pat in patterns:
            if not pat:
                continue
            try:
                if ";version:" not in pat:
                    compiled = self._get_compiled(pat)
                    if compiled and compiled.search(text):
                        return True, None
            except re.error:
                continue
        return None

    def _match_js(
        self, pattern: TechPattern, js_globals: Dict[str, str], js_eval: Dict[str, str]
    ) -> Optional[tuple[bool, Optional[str]]]:
        best_result = None

        for key, expr in pattern.js.items():
            # Check in js_eval first (evaluated expressions)
            value = js_eval.get(key) or js_globals.get(key)
            if not value:
                continue

            if not expr:
                if best_result is None:
                    best_result = (True, None)
                continue

            if ";version:" in expr:
                parts = expr.split(";version:")
                pattern_expr = parts[0]
                version_expr = parts[1] if len(parts) > 1 else ""

                # Remove trailing backslash from pattern (escape for ;)
                while pattern_expr.endswith("\\"):
                    pattern_expr = pattern_expr[:-1]

                try:
                    if re.search(pattern_expr, value):
                        match = re.search(pattern_expr, value)
                        version = self._extract_version(version_expr, match)
                        if version:
                            return True, version
                        if best_result is None:
                            best_result = (True, None)
                except re.error:
                    continue
            else:
                try:
                    if re.search(expr, value):
                        if best_result is None:
                            best_result = (True, None)
                except re.error:
                    continue

        return best_result

    def detect(self, page_data: PageData, min_confidence: int = 50) -> DetectionResult:
        result = DetectionResult(
            url=page_data.url,
            status_code=page_data.status_code,
            title=page_data.title,
        )

        detected_names: Set[str] = set()
        all_detected: Dict[str, Detection] = {}

        html_lower = page_data.html.lower()
        scripts_str = "\n".join(page_data.scripts)
        headers_str = "\n".join(f"{k}: {v}" for k, v in page_data.headers.items())
        meta_str = "\n".join(f"{k}: {v}" for k, v in page_data.meta.items())
        cookies_str = "\n".join(f"{k}={v}" for k, v in page_data.cookies.items())
        url_lower = page_data.url.lower()
        xhr_str = "\n".join(page_data.xhr_urls)

        dom_matches = page_data.dom if page_data.dom else {}

        for name, pattern in self.patterns.get_all_patterns().items():
            confidence = pattern.confidence
            version = None
            match_found = False

            if pattern.html:
                match = self._match_patterns(pattern.html, html_lower)
                if match:
                    confidence = 100
                    match_found = True
                    if match[1] is not None:
                        version = match[1]

            if pattern.script_src:
                match = self._match_patterns(pattern.script_src, scripts_str)
                if match:
                    confidence = 100
                    match_found = True
                    if match[1] is not None:
                        version = match[1]

            if pattern.js:
                match = self._match_js(pattern, page_data.js_globals, page_data.js_eval)
                if match:
                    confidence = 100
                    match_found = True
                    if match[1] is not None:
                        version = match[1]

            if pattern.headers:
                header_matched = False
                header_version = None

                # Normalize response header keys to lowercase for comparison
                response_headers_lower = {
                    k.lower(): v for k, v in page_data.headers.items()
                }

                for key, pattern_values in pattern.headers.items():
                    key_lower = key.lower()
                    if key_lower not in response_headers_lower:
                        continue

                    header_value = response_headers_lower[key_lower]

                    for pattern_val in (
                        pattern_values
                        if isinstance(pattern_values, list)
                        else [pattern_values]
                    ):
                        if not pattern_val:
                            header_matched = True
                            continue

                        match_result = self._match_patterns([pattern_val], header_value)
                        if match_result:
                            header_matched = True
                            if match_result[1] is not None:
                                header_version = match_result[1]
                            break

                    if header_matched:
                        break

                if header_matched:
                    confidence = 100
                    match_found = True
                    if header_version is not None:
                        version = header_version

            if pattern.meta:
                meta_values = []
                for v in pattern.meta.values():
                    if isinstance(v, list):
                        meta_values.extend(v)
                    else:
                        meta_values.append(v)

                match_found_meta = False
                meta_version = None

                for meta_val in meta_values:
                    if not meta_val:
                        continue

                    if ";version:" in meta_val:
                        parts = meta_val.split(";version:")
                        main_pat = parts[0]
                        main_pat = main_pat.lstrip("^")
                        while main_pat and main_pat.endswith("\\"):
                            main_pat = main_pat[:-1]
                        main_pat = (
                            main_pat.replace("\\;", ";")
                            .encode()
                            .decode("unicode_escape")
                        )
                        version_expr = parts[1] if len(parts) > 1 else ""

                        if version_expr == r"\1":
                            for key, values in page_data.meta.items():
                                for value in values:
                                    main_compiled = re.compile(main_pat, re.IGNORECASE)
                                    match = main_compiled.search(value)
                                    if match and match.lastindex:
                                        meta_version = match.group(1)
                                        match_found_meta = True
                                        break
                                if match_found_meta:
                                    break
                        if match_found_meta:
                            break
                    else:
                        for key, values in page_data.meta.items():
                            for value in values:
                                if re.search(meta_val, value, re.IGNORECASE):
                                    match_found_meta = True
                                    break
                            if match_found_meta:
                                break
                        if match_found_meta:
                            break

                if match_found_meta:
                    if not match_found:
                        confidence = 80
                    match_found = True
                    if meta_version is not None:
                        version = meta_version

            if not match_found and pattern.dom and dom_matches:
                dom_matched = False
                for dom_pattern in pattern.dom:
                    selector = dom_pattern.selector
                    if selector in dom_matches and dom_matches[selector]:
                        dom_matched = True
                        break
                if dom_matched:
                    confidence = 100
                    match_found = True

            if not match_found and pattern.cookies:
                cookie_matched = False
                cookie_version = None

                for key, pattern_values in pattern.cookies.items():
                    if key not in page_data.cookies:
                        continue

                    cookie_value = page_data.cookies[key]

                    for pattern_val in (
                        pattern_values
                        if isinstance(pattern_values, list)
                        else [pattern_values]
                    ):
                        if not pattern_val:
                            cookie_matched = True
                            continue

                        match_result = self._match_patterns([pattern_val], cookie_value)
                        if match_result:
                            cookie_matched = True
                            if match_result[1] is not None:
                                cookie_version = match_result[1]
                            break

                    if cookie_matched:
                        break

                if cookie_matched:
                    confidence = 100
                    match_found = True
                    if cookie_version is not None:
                        version = cookie_version

            if not match_found and pattern.url:
                match = self._match_patterns(pattern.url, url_lower)
                if match:
                    confidence = 100
                    match_found = True

            if not match_found and pattern.xhr:
                match = self._match_patterns(pattern.xhr, xhr_str)
                if match:
                    confidence = 80
                    match_found = True

            if match_found and confidence >= min_confidence:
                cats = [CATEGORY_NAMES.get(c, str(c)) for c in pattern.cats]
                detection = Detection(
                    name=name,
                    confidence=confidence,
                    categories=cats,
                    version=version,
                    website=pattern.website,
                )
                all_detected[name] = detection
                detected_names.add(name)

        for name, detection in all_detected.items():
            pattern = self.patterns.get_pattern(name)
            if pattern and pattern.implies:
                for implied_name in pattern.implies:
                    if implied_name not in detected_names:
                        implied_pattern = self.patterns.get_pattern(implied_name)
                        if implied_pattern:
                            detected_names.add(implied_name)
                            cats = [
                                CATEGORY_NAMES.get(c, str(c))
                                for c in implied_pattern.cats
                            ]
                            implied_detection = Detection(
                                name=implied_name,
                                confidence=50,
                                categories=cats,
                                website=implied_pattern.website,
                            )
                            result.implied.append(implied_detection)

        result.detected = list(all_detected.values())
        return result
