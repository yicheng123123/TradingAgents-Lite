"""Compare FinQA page hints against one real report, with no training labels exported."""
from collections import Counter
import re
import unicodedata

from .retrieval_v8 import OUT, RUN, digest, read, write

PDF_URL = "https://www.annualreports.com/HostedData/AnnualReportArchive/a/NYSE_ADI_2009.pdf"


def normalized(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"\s+|(?<=\d),(?=\d)", "", text.replace("−", "-"))


def probe(source):
    import pypdfium2

    base = RUN / "discovery"
    rows = [row for row in read(base / "FinQA-train.json")
            if row["filename"].startswith("ADI/2009/")]
    pdf = pypdfium2.PdfDocument(source)
    pages = []
    for i in range(len(pdf)):
        page = pdf[i]
        textpage = page.get_textpage()
        pages.append(normalized(textpage.get_text_bounded()))
        textpage.close()
        page.close()
    pdf.close()
    counts = Counter()
    offsets = Counter()
    for row in rows:
        refs = row["qa"]["gold_inds"]
        evidence = []
        for tag, labeled_text in refs.items():
            if tag.startswith("text_") and len(normalized(labeled_text)) >= 24:
                evidence.append(normalized(labeled_text))
            elif tag.startswith("table_"):
                cells = row["table_ori"][int(tag.removeprefix("table_"))]
                line = normalized(" ".join(cells))
                if len(line) >= 24:
                    evidence.append(line)
        if not evidence or len(evidence) != len(refs):
            counts["uncheckable_exact_anchors"] += 1
            continue
        hits = [page for page, text in enumerate(pages) if all(a in text for a in evidence)]
        if len(hits) == 1:
            hint = int(row["filename"].rsplit("page_", 1)[1].split(".")[0])
            counts["unique_exact_anchor_match"] += 1
            offsets[str(hits[0] - hint)] += 1
        else:
            counts["no_exact_anchor_match" if not hits else "ambiguous_exact_anchor_match"] += 1
    return {
        "purpose": "locator feasibility only; no adjudicated positives or negatives",
        "source_url": PDF_URL, "source_sha256": digest(source), "cik": "0000006281",
        "accession_for_10k_text": "0000950123-09-065635", "pdf_pages": len(pages),
        "questions": len(rows), "exact_anchor_dispositions": counts,
        "physical_0_based_page_minus_finqa_hint": offsets,
        "eligible_training_queries": 0,
    }


if __name__ == "__main__":
    write(OUT / "pdf-locator-probe.json", probe(RUN / "discovery/ADI-2009-annualreports.pdf"))
