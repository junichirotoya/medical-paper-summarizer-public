"""
素材メール出力モジュール

選出した論文の書誌情報と抄録を、プレーンテキストのメール本文として出力する。
要約はこのシステムでは行わず、メールを受け取ったClaudeの定期実行が担当する。
"""

import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pubmed_searcher import Paper

logger = logging.getLogger(__name__)

JST = timezone(timedelta(hours=9))
SEPARATOR = "=" * 60


def _authors(paper: Paper) -> str:
    if not paper.authors:
        return "N/A"
    suffix = " et al." if len(paper.authors) > 5 else ""
    return ", ".join(paper.authors[:5]) + suffix


def render(papers: list[Paper], theme: list[str]) -> str:
    now = datetime.now(JST)
    lines = [
        "このメールは論文要約の素材です。翌朝、Claudeが日本語の要約メールにまとめます。",
        f"作成日時: {now:%Y-%m-%d %H:%M}（日本時間）",
        f"検索テーマ: {', '.join(theme) if theme else 'N/A'}",
        f"論文数: {len(papers)}",
    ]
    for i, p in enumerate(papers, 1):
        lines += [
            "",
            SEPARATOR,
            f"論文 {i}/{len(papers)}",
            f"タイトル: {p.title}",
            f"著者: {_authors(p)}",
            f"ジャーナル: {p.journal}",
            f"出版日: {p.pub_date or 'N/A'}",
            f"論文タイプ: {', '.join(p.pub_types) if p.pub_types else 'N/A'}",
            f"DOI: {p.doi or 'N/A'}",
            f"PMID: {p.pmid}",
            f"URL: https://pubmed.ncbi.nlm.nih.gov/{p.pmid}/",
            f"優先度スコア: {p.priority_score:.1f}",
            "抄録:",
            p.abstract.strip(),
        ]
    lines += ["", SEPARATOR, "素材ここまで"]
    return "\n".join(lines) + "\n"


def generate(papers: list[Paper], theme: list[str], output_dir: Path) -> Path:
    output_dir.mkdir(exist_ok=True)
    path = output_dir / "material.txt"
    path.write_text(render(papers, theme), encoding="utf-8")
    logger.info(f"素材メール本文を生成しました: {path}（{len(papers)}本）")
    return path
