import json
import re
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Union


@dataclass
class DomCondition:
    attributes: Dict[str, str] = field(default_factory=dict)
    text: Optional[str] = None
    exists: bool = False
    src: bool = False
    properties: Dict[str, str] = field(default_factory=dict)


@dataclass
class DomPattern:
    selector: str
    condition: DomCondition = field(default_factory=DomCondition)


@dataclass
class TechPattern:
    name: str
    cats: List[int] = field(default_factory=list)
    html: List[str] = field(default_factory=list)
    script_src: List[str] = field(default_factory=list)
    js: Dict[str, str] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)
    meta: Dict[str, str] = field(default_factory=dict)
    dom: List[DomPattern] = field(default_factory=list)
    cookies: Dict[str, str] = field(default_factory=dict)
    url: List[str] = field(default_factory=list)
    xhr: List[str] = field(default_factory=list)
    dns: Dict[str, str] = field(default_factory=dict)
    implies: List[str] = field(default_factory=list)
    description: str = ""
    website: str = ""
    icon: str = ""
    pricing: List[str] = field(default_factory=list)
    saas: bool = False
    oss: bool = False
    confidence: int = 100


CATEGORY_NAMES = {
    1: "CMS",
    2: "Message Boards",
    3: "Database",
    4: "Documentation",
    5: "Widgets",
    6: "Ecommerce",
    7: "Photo Galleries",
    8: "Wikis",
    9: "Hosting",
    10: "Analytics",
    11: "Blog",
    12: "JavaScript Frameworks",
    13: "UI Frameworks",
    14: "Video Players",
    15: "Comment Systems",
    16: "Security",
    17: "Search Engines",
    18: "Web Frameworks",
    19: "Webmail",
    20: "Website Builders",
    21: "LMS",
    22: "Web Servers",
    24: "Rich Text Editors",
    25: "Miscellaneous",
    27: "Flash",
    28: "Rich Search Results",
    29: "Search",
    30: "CDN",
    31: "Reverse Proxy",
    32: "Marketing Automation",
    33: "Customer Data Platform",
    36: "Advertising",
    37: "Native",
    40: "Payment",
    41: "Payment Processors",
    42: "Tag Managers",
    43: "Containers",
    47: "Dev Tool",
    51: "Page Builders",
    52: "Live Chat",
    53: "CRM",
    55: "Static Site Generator",
    56: "Surveys",
    57: "A/B Testing",
    58: "Performance",
    59: "JavaScript Libraries",
    60: "Hosting Panels",
    61: "PaaS",
    62: "IaaS",
    63: "Build/CI",
    64: "Translation",
    65: "Statistics",
    66: "Recruiting",
    67: "Cookie Consent",
    68: "Accessibility",
    69: "SSL/TLS",
    70: "Certificate Authority",
    71: "Affiliate",
    72: "Scheduling",
    73: "Food Delivery",
    74: "Testing",
    75: "Email",
    76: "Personalization",
    77: "Retargeting",
    78: "SEO",
    79: "Content Streaming",
    80: "Theme",
    81: "Font Scripts",
    82: "Edge Computing",
    84: "Other",
    85: "Serp",
    86: "Audience",
    87: "WordPress Plugin",
    88: "Hosting",
    89: "Server",
    90: "Linter",
    91: "Fintech",
    92: "Contact Center",
    93: "Business Tool",
    95: "DAM",
    96: "Knowledge Base",
    97: "Customer Success",
    98: "Editor",
    99: "Shipping",
    100: "Shopify App",
    101: "Pos",
    102: "Inventory Management",
    103: "Support",
    104: "Feedback",
    105: "Accounting",
    106: "Appointments",
    107: "Employee Benefits",
    108: "Lead Capture",
    109: "Data Management",
    110: "System",
    111: "Donations",
}


class PatternLoader:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.patterns: Dict[str, TechPattern] = {}
        self._load_all_patterns()

    def _load_all_patterns(self) -> None:
        for json_file in self.data_dir.glob("*.json"):
            self._load_file(json_file)

    def _load_file(self, path: Path) -> None:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        for name, tech in data.items():
            pattern = self._parse_tech(name, tech)
            self.patterns[name] = pattern

    def _parse_dom(self, dom_data: Any) -> List[DomPattern]:
        dom_patterns = []

        if not dom_data:
            return dom_patterns

        if isinstance(dom_data, str):
            dom_patterns.append(DomPattern(selector=dom_data))
            return dom_patterns

        if isinstance(dom_data, list):
            for item in dom_data:
                if isinstance(item, str):
                    dom_patterns.append(DomPattern(selector=item))
                elif isinstance(item, dict):
                    for selector, condition in item.items():
                        dom_patterns.append(
                            self._parse_dom_condition(selector, condition)
                        )
            return dom_patterns

        if isinstance(dom_data, dict):
            for selector, condition in dom_data.items():
                dom_patterns.append(self._parse_dom_condition(selector, condition))
            return dom_patterns

        return dom_patterns

    def _parse_dom_condition(self, selector: str, condition: Any) -> DomPattern:
        dom_condition = DomCondition()

        if not condition:
            dom_condition.exists = True
        elif isinstance(condition, dict):
            if "attributes" in condition:
                dom_condition.attributes = condition["attributes"]
            if "text" in condition:
                dom_condition.text = condition["text"]
            if "exists" in condition:
                dom_condition.exists = True
            if "src" in condition:
                dom_condition.src = True
            if "properties" in condition:
                dom_condition.properties = condition["properties"]

        return DomPattern(selector=selector, condition=dom_condition)

    def _parse_tech(self, name: str, data: Dict[str, Any]) -> TechPattern:
        implies = data.get("implies", [])
        if isinstance(implies, str):
            implies = [implies]

        html = data.get("html", [])
        if isinstance(html, str):
            html = [html]

        script_src = data.get("scriptSrc", [])
        if isinstance(script_src, str):
            script_src = [script_src]

        dom = self._parse_dom(data.get("dom", []))

        url = data.get("url", [])
        if isinstance(url, str):
            url = [url]

        xhr = data.get("xhr", [])
        if isinstance(xhr, str):
            xhr = [xhr]

        confidence = data.get("confidence", 100)

        return TechPattern(
            name=name,
            cats=data.get("cats", []),
            html=html,
            script_src=script_src,
            js=data.get("js", {}),
            headers=data.get("headers", {}),
            meta=data.get("meta", {}),
            dom=dom,
            cookies=data.get("cookies", {}),
            url=url,
            xhr=xhr,
            dns=data.get("dns", {}),
            implies=implies,
            description=data.get("description", ""),
            website=data.get("website", ""),
            icon=data.get("icon", ""),
            pricing=data.get("pricing", []),
            saas=data.get("saas", False),
            oss=data.get("oss", False),
            confidence=confidence,
        )

    def get_pattern(self, name: str) -> Optional[TechPattern]:
        return self.patterns.get(name)

    def get_all_patterns(self) -> Dict[str, TechPattern]:
        return self.patterns

    def get_patterns_by_category(self, category: int) -> Dict[str, TechPattern]:
        return {name: p for name, p in self.patterns.items() if category in p.cats}
