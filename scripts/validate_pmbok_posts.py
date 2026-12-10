#!/usr/bin/env python3
"""Static validation for the 70 PMBOK Blogger HTML fragments.

Usage: python scripts/validate_pmbok_posts.py
Checks structural consistency; not an official PMI, accessibility, or Blogger test.
"""
from __future__ import annotations

from collections import Counter
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
POSTS = ROOT / "blog" / "posts"
NAME = re.compile(r"(\d{3})-pmbok-[a-z0-9-]+\.html$")
QUIZ = re.compile(r'<div class="pmbok-quiz">([\s\S]*?)</div>')
CHOICE = re.compile(r"<li>([\s\S]*?)</li>")
ANSWER = re.compile(r"<strong>正解：</strong>([ABCD])")
TAG = re.compile(r"<[^>]+>")
COMMENT = re.compile(r"<!--[\s\S]*?-->")
ASIDE = re.compile(r"<aside\b[^>]*>[\s\S]*?</aside>")
PARAGRAPH = re.compile(r"<p(?:\s[^>]*)?>([\s\S]*?)</p>")
VOID = set("area base br col embed hr img input link meta param source track wbr".split())


class TagBalance(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        pass

    def handle_endtag(self, tag: str) -> None:
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"unexpected closing tag </{tag}> (open={self.stack[-1] if self.stack else 'none'})")
            return
        self.stack.pop()


def readable(html: str) -> str:
    return re.sub(r"\s+", "", unescape(TAG.sub("", html)))


def sixgrams(text: str) -> set[str]:
    value = re.sub(r"\s+", "", text)
    return {value[i:i + 6] for i in range(max(0, len(value) - 5))}


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []
    counts: Counter[str] = Counter()
    lengths: list[int] = []
    files = sorted(POSTS.glob("*-pmbok-*.html"))
    actual = [int(NAME.fullmatch(p.name).group(1)) for p in files if NAME.fullmatch(p.name)]
    if len(files) != 70 or len(actual) != 70 or actual != list(range(1, 71)):
        errors.append(f"expected consecutive 001..070 articles; found {len(files)} matching candidates: {actual}")
    for p in files:
        html = p.read_text(encoding="utf-8")
        quiz = QUIZ.findall(html)
        if len(quiz) != 3:
            errors.append(f"{p.name}: found {len(quiz)} quizzes, expected 3")
        for number, q in enumerate(quiz, start=1):
            options = [readable(m) for m in CHOICE.findall(q)]
            answer = ANSWER.search(q)
            if len(options) != 4 or any(not x for x in options) or len(set(options)) != 4:
                errors.append(f"{p.name}: question {number} must have four distinct nonempty options")
            if not answer or "<details>" not in q or "<summary>" not in q:
                errors.append(f"{p.name}: question {number} missing answer or collapsible explanation")
            elif not re.search(r"<p>[^<]{8,}</p>", q[q.find("</summary>") + 10:]):
                warnings.append(f"{p.name}: question {number} has a short/missing explanation")
            if answer:
                counts[answer.group(1)] += 1
        for field, expected in [
            ("ファイル名", p.name),
            ("パーマリンク", p.stem),
            ("slug", p.stem),
        ]:
            if not re.search(rf"^{re.escape(field)}:\s*{re.escape(expected)}\s*$", html, re.M):
                errors.append(f"{p.name}: {field} does not match filename")
        if "第6稿・公開前確認待ち" not in html:
            warnings.append(f"{p.name}: draft-status metadata differs from sixth draft")
        fragment = ASIDE.sub("", COMMENT.sub("", html))
        length = len(readable(fragment))
        lengths.append(length)
        if not (3000 <= length <= 6000):
            errors.append(f"{p.name}: {length} readable characters, required 3000..6000")
        parser = TagBalance()
        parser.feed(COMMENT.sub("", html))
        parser.close()
        if parser.errors or parser.stack:
            errors.append(f"{p.name}: tag nesting errors {parser.errors[:2]} open={parser.stack[:5]}")
        if any(f"<{tag}" in html for tag in ("html", "head", "body", "h1")):
            warnings.append(f"{p.name}: check HTML fragment-only rule")
        pre_quiz = fragment.split("<h2>理解度チェック</h2>")[0]
        paragraphs = [readable(x) for x in PARAGRAPH.findall(pre_quiz)]
        paragraphs = [x for x in paragraphs if len(x) > 75]
        sets = [sixgrams(x) for x in paragraphs]
        for i, a in enumerate(sets):
            for j in range(i + 1, len(sets)):
                b = sets[j]
                if a and b and len(a & b) / min(len(a), len(b)) >= .54:
                    warnings.append(f"{p.name}: similar long paragraphs {i + 1}, {j + 1}")
    print(f"Articles: {len(files)} | Quizzes: {sum(counts.values())} | Answers: {dict(counts)}")
    if lengths:
        print(f"Characters: {sum(lengths)} total; min {min(lengths)}, max {max(lengths)}")
    print(f"Errors: {len(errors)} | Warnings: {len(warnings)}")
    for message in errors:
        print("ERROR:", message)
    for message in warnings:
        print("WARN:", message)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
