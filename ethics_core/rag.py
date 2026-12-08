"""本地知识库：文献解析（PDF/Markdown/TXT）、段落切块、jieba + BM25 检索。

不依赖向量数据库与 embedding 模型，离线可运行；如需语义检索可在此基础上替换 search 实现。
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import jieba

SKIP_PREFIXES = ("00_", ".")
SUPPORTED_SUFFIXES = {".md", ".txt", ".pdf"}

STOPWORDS = set(
    """
    的 了 和 与 或 及 并 而 在 是 为 对 从 被 把 将 就 都 又 很 有 中 这 那 之 其 于 不 没 也
    我 你 他 她 它 们 我们 你们 他们 一个 一些 什么 如何 怎么 怎样 因为 所以 但是 如果 虽然
    吗 呢 吧 啊 呀 哦 嗯 一种 这个 那个
    """.split()
)

_PUNCT_RE = re.compile(r"[\W_]+", re.UNICODE)


@dataclass
class Chunk:
    id: int
    source: str
    page: Optional[int]
    text: str
    tokens: List[str] = field(default_factory=list)

    @property
    def cite(self) -> str:
        name = f"《{self.source}》"
        return f"{name}第{self.page}页" if self.page else name


def tokenize(text: str) -> List[str]:
    lowered = text.lower()
    tokens: List[str] = []
    for word in jieba.cut(lowered):
        word = word.strip()
        if len(word) < 2 or word in STOPWORDS:
            continue
        if _PUNCT_RE.fullmatch(word):
            continue
        tokens.append(word)
    tokens.extend(re.findall(r"[a-z][a-z\-]{1,}", lowered))
    return tokens


def chunk_text(text: str, size: int = 450, overlap: int = 80) -> List[str]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paragraphs:
        return []
    chunks: List[str] = []
    buffer = ""
    for para in paragraphs:
        while len(para) > size:
            if buffer:
                chunks.append(buffer)
                buffer = ""
            chunks.append(para[:size])
            para = para[size - overlap:]
        if not para:
            continue
        if len(buffer) + len(para) + 1 <= size:
            buffer = (buffer + "\n" + para).strip()
        else:
            if buffer:
                chunks.append(buffer)
            buffer = para
    if buffer:
        chunks.append(buffer)
    return chunks


class _BM25:
    """Lucene 式平滑 IDF 的 BM25：小语料下不会出现 IDF 为 0 导致检索失效的问题。"""

    def __init__(self, docs_tokens: List[List[str]], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.n_docs = len(docs_tokens)
        self.doc_freqs = [Counter(tokens) for tokens in docs_tokens]
        self.doc_len = [len(tokens) for tokens in docs_tokens]
        self.avgdl = sum(self.doc_len) / self.n_docs if self.n_docs else 0.0
        term_df: Counter = Counter()
        for freq in self.doc_freqs:
            term_df.update(freq.keys())
        self.df = dict(term_df)

    def get_scores(self, query_tokens: List[str]) -> List[float]:
        scores = [0.0] * self.n_docs
        if not self.n_docs or self.avgdl == 0:
            return scores
        query_terms = set(query_tokens)
        for i in range(self.n_docs):
            freq = self.doc_freqs[i]
            dl = self.doc_len[i]
            total = 0.0
            for term in query_terms:
                tf = freq.get(term, 0)
                if tf == 0:
                    continue
                df = self.df.get(term, 0)
                idf = math.log(1 + (self.n_docs - df + 0.5) / (df + 0.5))
                denom = tf + self.k1 * (1 - self.b + self.b * dl / self.avgdl)
                total += idf * (tf * (self.k1 + 1)) / denom
            scores[i] = total
        return scores


class KnowledgeBase:
    def __init__(
        self,
        kb_dir: Path,
        chunk_size: int = 450,
        overlap: int = 80,
        min_score: float = 0.25,
    ):
        self.kb_dir = Path(kb_dir)
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.min_score = min_score
        self.chunks: List[Chunk] = []
        self.file_count = 0
        self._indexed: List[Chunk] = []
        self._bm25: Optional[_BM25] = None
        self._load()

    def _load(self) -> None:
        if not self.kb_dir.exists():
            return
        for path in sorted(self.kb_dir.rglob("*")):
            if not path.is_file():
                continue
            if path.name.startswith(SKIP_PREFIXES):
                continue
            if path.suffix.lower() not in SUPPORTED_SUFFIXES:
                continue
            try:
                pages = self._read_file(path)
            except Exception:  # noqa: BLE001 - 单个文件解析失败不影响整体
                continue
            self.file_count += 1
            for page, text in pages:
                for piece in chunk_text(text, self.chunk_size, self.overlap):
                    chunk = Chunk(
                        id=len(self.chunks),
                        source=str(path.relative_to(self.kb_dir)),
                        page=page,
                        text=piece,
                    )
                    chunk.tokens = tokenize(piece)
                    self.chunks.append(chunk)
        self._indexed = [c for c in self.chunks if c.tokens]
        if self._indexed:
            self._bm25 = _BM25([c.tokens for c in self._indexed])

    @staticmethod
    def _read_file(path: Path) -> List[Tuple[Optional[int], str]]:
        if path.suffix.lower() == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(str(path))
            pages: List[Tuple[Optional[int], str]] = []
            for page_no, page in enumerate(reader.pages, start=1):
                text = page.extract_text() or ""
                if text.strip():
                    pages.append((page_no, text))
            return pages
        text = path.read_text(encoding="utf-8", errors="ignore")
        return [(None, text)]

    @property
    def is_empty(self) -> bool:
        return not self.chunks

    def stats(self) -> Dict[str, int]:
        return {"files": self.file_count, "chunks": len(self.chunks)}

    def search(self, query: str, top_k: int = 3) -> List[Tuple[Chunk, float]]:
        if self._bm25 is None or not query.strip():
            return []
        query_tokens = tokenize(query)
        if not query_tokens:
            return []
        scores = self._bm25.get_scores(query_tokens)
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        results: List[Tuple[Chunk, float]] = []
        for i in order[: max(1, top_k)]:
            score = float(scores[i])
            if score < self.min_score:
                continue
            results.append((self._indexed[i], score))
        return results

    @staticmethod
    def format_passages(results: List[Tuple[Chunk, float]]) -> str:
        blocks = []
        for i, (chunk, _score) in enumerate(results, start=1):
            blocks.append(f"### 资料 {i} · {chunk.cite}\n{chunk.text}")
        return "\n\n".join(blocks)
