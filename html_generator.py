"""
HTMLメール出力モジュール

論文要約を、メール本文にそのまま表示できるインラインスタイルのHTMLとして出力する。
（Word添付ではなく、メール画面で直接読めるようにするため）
"""

import html
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Optional

from pubmed_searcher import Paper
from word_generator import WordGenerator

logger = logging.getLogger(__name__)

WEEKDAYS_JA = ["月", "火", "水", "木", "金", "土", "日"]

FONT = "'Hiragino Sans','Yu Gothic',Meiryo,sans-serif"
NAVY = "#1f4e79"
BORDER = "#cfd8e3"
TH_STYLE = (
    f"padding:6px 8px;border:1px solid {BORDER};background:{NAVY};"
    "color:#fff;font-size:12px;text-align:left;"
)
TD_STYLE = f"padding:6px 8px;border:1px solid {BORDER};font-size:12px;vertical-align:top;"


def _esc(text: str) -> str:
    return html.escape(text or "", quote=True)


def _inline(text: str) -> str:
    """HTMLエスケープ後、**太字** を <b> に変換する"""
    escaped = _esc(text)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)


class HtmlGenerator:
    """HTMLメール本文生成クラス"""

    def __init__(self, config: dict):
        self.config = config
        self.specialty_name = config.get("specialty_name", "医学")
        self.output_config = config.get("output", {})
        # 要約テキストからの抽出ロジックはWord版と共通
        self._helper = WordGenerator(config)

    # ------------------------------------------------------------------
    def generate(self, papers: list[Paper], output_path: Optional[str] = None) -> str:
        if output_path is None:
            output_dir = Path(self.output_config.get("directory", "output"))
            output_dir.mkdir(exist_ok=True)
            date_str = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = str(output_dir / f"医学論文レビュー_{date_str}.html")

        body = self.render(papers)
        Path(output_path).write_text(body, encoding="utf-8")
        logger.info(f"HTMLメール本文を生成しました: {output_path}")
        return output_path

    def failed_count(self, papers: list[Paper]) -> int:
        return sum(
            1 for p in papers
            if not p.summary.get("content") or "要約の生成に失敗" in p.summary.get("content", "")
        )

    # ------------------------------------------------------------------
    def render(self, papers: list[Paper]) -> str:
        now = datetime.now()
        wd = WEEKDAYS_JA[now.weekday()]
        parts = [
            '<div style="max-width:720px;margin:0 auto;'
            f"font-family:{FONT};font-size:14px;line-height:1.7;color:#222;\">",
            f'<div style="background:{NAVY};color:#fff;padding:16px 20px;border-radius:6px 6px 0 0;">'
            f'<div style="font-size:12px;opacity:.85;">{_esc(self.specialty_name)}</div>'
            '<div style="font-size:20px;font-weight:bold;">医学論文レビュー</div>'
            f'<div style="font-size:13px;">{now.year}年{now.month}月{now.day}日（{wd}）／ 新着論文 {len(papers)}本</div>'
            "</div>",
        ]

        failed = self.failed_count(papers)
        if failed:
            parts.append(
                '<div style="background:#fdecea;border-left:4px solid #c0392b;padding:10px 14px;'
                'margin:12px 0;font-size:13px;">'
                f"<b>注意：</b>{len(papers)}本中{failed}本でAI要約の生成に失敗しました。"
                "該当の論文は書誌情報のみ表示しています。</div>"
            )

        parts.append(self._index(papers))
        for paper in papers:
            parts.append(self._paper(paper))
        parts.append(self._summary_table(papers))
        parts.append(self._references(papers))
        parts.append(
            '<div style="background:#f4f4f4;border-radius:4px;padding:10px 14px;margin-top:16px;'
            'font-size:12px;color:#444;"><b>ご留意：</b>本内容はPubMedの抄録に基づくAI生成の要約です。'
            "全文は未確認のため、引用・臨床応用の前に必ず原文をご確認ください。</div>"
        )
        parts.append(
            '<div style="margin-top:10px;font-size:11px;color:#888;">自動生成: GitHub Actions</div>'
        )
        parts.append("</div>")
        return "\n".join(parts)

    # ------------------------------------------------------------------
    def _h2(self, text: str) -> str:
        return (
            f'<h2 style="color:{NAVY};border-bottom:2px solid {NAVY};padding-bottom:4px;'
            f'font-size:17px;margin:22px 0 10px;">{_esc(text)}</h2>'
        )

    def _index(self, papers: list[Paper]) -> str:
        out = [self._h2("サマリーインデックス")]
        for i, paper in enumerate(papers, 1):
            info = self._helper._extract_index_info(paper)
            out.append(
                f'<div style="margin:0 0 10px;"><b>{i}. 【{_esc(info["importance"])}】 {_esc(paper.title)}</b>'
                f'<div style="margin-left:14px;font-size:13px;"><b>結論</b>：{_inline(info["conclusion"])}<br>'
                f'<b>実用</b>：{_inline(info["practical"])}</div></div>'
            )
        return "\n".join(out)

    def _paper(self, paper: Paper) -> str:
        info = self._helper._extract_index_info(paper)
        authors = ", ".join(paper.authors[:5]) + (" et al." if len(paper.authors) > 5 else "")
        rows = [
            ("著者", authors),
            ("ジャーナル", paper.journal),
            ("出版日", paper.pub_date),
            ("論文タイプ", ", ".join(paper.pub_types) if paper.pub_types else "N/A"),
            ("DOI", paper.doi or "N/A"),
        ]
        table = "".join(
            f'<tr><td style="{TD_STYLE}background:#e8f0f8;width:90px;"><b>{_esc(k)}</b></td>'
            f'<td style="{TD_STYLE}">{_esc(v)}</td></tr>'
            for k, v in rows
        )
        out = [
            '<div style="border:1px solid ' + BORDER + ';border-radius:6px;padding:14px;margin:16px 0;">',
            f'<div style="background:#e8f0f8;padding:6px 10px;font-weight:bold;">'
            f'#{paper.priority_rank} 【{_esc(info["importance"])}】 {_esc(paper.title)}</div>',
            f'<table style="border-collapse:collapse;width:100%;margin:8px 0;">{table}</table>',
        ]
        reason = getattr(paper, "_selection_reason", "")
        if reason:
            out.append(f'<div style="font-size:12px;color:#555;font-style:italic;">{_esc(reason)}</div>')
        content = (paper.summary or {}).get("content", "")
        out.append(self._markdown(content) if content else "<p>要約は生成されませんでした。</p>")
        out.append("</div>")
        return "\n".join(out)

    def _markdown(self, content: str) -> str:
        out, in_list = [], False

        def close():
            nonlocal in_list
            if in_list:
                out.append("</ul>")
                in_list = False

        for raw in content.split("\n"):
            line = raw.strip()
            if not line:
                continue
            if line.startswith("### "):
                close()
                out.append(f'<h4 style="margin:10px 0 2px;color:#2e6da4;">{_inline(line[4:])}</h4>')
            elif line.startswith("## "):
                close()
                out.append(
                    f'<h3 style="margin:14px 0 4px;color:{NAVY};font-size:15px;'
                    f'border-left:4px solid #2e86c1;padding-left:8px;">{_inline(line[3:])}</h3>'
                )
            elif line.startswith("- ") or line.startswith("* "):
                if not in_list:
                    out.append('<ul style="margin:4px 0;padding-left:22px;">')
                    in_list = True
                out.append(f"<li>{_inline(line[2:])}</li>")
            else:
                close()
                out.append(f'<p style="margin:4px 0;">{_inline(line)}</p>')
        close()
        return "\n".join(out)

    def _summary_table(self, papers: list[Paper]) -> str:
        head = "".join(
            f'<th style="{TH_STYLE}">{h}</th>'
            for h in ["優先度", "論文", "ジャーナル / デザイン", "一言要約", "実臨床への影響"]
        )
        rows = []
        for i, paper in enumerate(papers):
            bg = "#f5f9fc" if i % 2 else "#fff"
            title = paper.title if len(paper.title) <= 70 else paper.title[:70] + "..."
            pub_type = paper.pub_types[0] if paper.pub_types else "N/A"
            cells = [
                ("★ " if paper.priority_rank <= 3 else "") + f"#{paper.priority_rank}",
                title,
                f"{paper.journal}<br>{pub_type}",
                self._helper._extract_one_liner(paper),
                self._helper._extract_clinical_impact(paper),
            ]
            tds = []
            for j, c in enumerate(cells):
                text = _esc(c) if j != 2 else _esc(paper.journal) + "<br>" + _esc(pub_type)
                tds.append(f'<td style="{TD_STYLE}background:{bg};">{text}</td>')
            rows.append("<tr>" + "".join(tds) + "</tr>")
        return (
            self._h2("今週の論文一覧")
            + f'<table style="border-collapse:collapse;width:100%;"><tr>{head}</tr>{"".join(rows)}</table>'
        )

    def _references(self, papers: list[Paper]) -> str:
        items = []
        for i, paper in enumerate(papers, 1):
            authors = ", ".join(paper.authors[:3]) + (" et al." if len(paper.authors) > 3 else "")
            ref = f"{i}. {authors}. {paper.title}. {paper.journal}. {paper.pub_date}."
            if paper.doi:
                ref += f" doi: {paper.doi}"
            ref += f" PMID: {paper.pmid}"
            items.append(f'<div style="font-size:11px;margin:3px 0;">{_esc(ref)}</div>')
        return self._h2("参考文献") + "".join(items)
