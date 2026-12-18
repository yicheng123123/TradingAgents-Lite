"""Source-span extraction from the frozen V6 PDF layout implementation."""
import re

METRICS = {
    "revenue": ("income", "revenue", "revenues", "net sales", "total sales"),
    "gross profit": ("income", "gross profit", "gross income"),
    "gross margin": ("income", "gross margin", "gross profit margin"),
    "operating income": ("income", "operating income", "income from operations", "operating profit"),
    "ebit": ("income", "ebit", "earnings before interest and taxes"),
    "ebitda": ("income", "ebitda", "earnings before interest taxes depreciation and amortization"),
    "net income": ("income", "net income", "net earnings", "net profit", "net loss"),
    "operating cash flow": ("cash flow", "operating cash flow", "cash flow from operations",
                           "net cash provided by operating activities", "cash from operating activities",
                           "net cash used in operating activities"),
    "capital expenditure": ("cash flow", "capital expenditure", "capital expenditures", "capex",
                            "purchases of property plant and equipment", "additions to property plant and equipment",
                            "purchases of property and equipment"),
    "free cash flow": ("cash flow", "free cash flow", "fcf"),
    "total assets": ("balance", "total assets"),
    "total liabilities": ("balance", "total liabilities"),
    "equity": ("balance", "shareholders equity", "stockholders equity", "total equity", "shareowners equity"),
    "cash and cash equivalents": ("balance", "cash and cash equivalents", "cash equivalents"),
    "debt": ("balance", "debt", "borrowings", "long term debt", "short term debt"),
    "accounts receivable": ("balance", "accounts receivable", "trade receivables", "receivables"),
    "inventory": ("balance", "inventory", "inventories"),
    "eps": ("income", "eps", "earnings per share", "net income per share", "net earnings per share"),
    "research and development": ("income", "research and development", "r d", "research development"),
    "selling general and administrative": ("income", "selling general and administrative", "sg a", "s g a",
                                            "selling general administrative"),
}


STATEMENTS = {
    "income": ("statement of operations", "statements of operations", "statement of income",
               "statements of income", "statement of earnings", "statements of earnings", "income statement"),
    "cash flow": ("statement of cash flows", "statements of cash flows", "cash flow statement"),
    "balance": ("balance sheet", "balance sheets", "statement of financial position", "statements of financial position"),
}


YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")


def clean(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold().replace("’", "").replace("'", "")))


def find_metrics(text):
    normalized = clean(text)
    matches = []
    for metric, (_, *aliases) in METRICS.items():
        for alias in aliases:
            for match in re.finditer(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", normalized):
                matches.append((metric, *match.span()))
    accepted = []
    for metric, start, end in sorted(matches, key=lambda m: (m[1], -(m[2]-m[1]), m[0])):
        if not any(start < b and end > a for _, a, b in accepted):
            accepted.append((metric, start, end))
    return tuple(dict.fromkeys(metric for metric, _, _ in accepted))


def statements(text):
    normal = " " + clean(text) + " "
    return {key for key, names in STATEMENTS.items() if any(" " + name + " " in normal for name in names)}

PERIOD = re.compile(r"\b(?:years? ended|months? ended|as of|fiscal year)\b", re.I)


SCALE = re.compile(r"\b(?:in (?:thousands|millions|billions)|USD|EUR|GBP)\b|[$£€]", re.I)


NUMERIC_CELL = re.compile(
    r"(?:[$£€]\s*)?\(\s*[$£€]?\s*[−+\-]?\d[\d,]*(?:\.\d+)?\s*%?\s*\)"
    r"|[$£€]?\s*[−+\-]?\d[\d,]*(?:\.\d+)?\s*%?|[—–-]"
)


def fields(line):
    return [(match.group().strip(), match.start(), match.end())
            for match in re.finditer(r"\S(?:.*?\S)?(?=\s{2,}|$)", line)]


def positioned_lines(layout):
    positions = []
    offset = 0
    for line in layout.splitlines(keepends=True):
        without_end = line.rstrip("\r\n")
        if without_end.strip():
            positions.append((offset, offset+len(without_end), without_end))
        offset += len(line)
    return positions


def header_binding(header, row, *, tolerance=9):
    """Require a one-to-one ordered alignment of cell right edges in layout text."""
    header_cells = [(value, start, end) for value, start, end in fields(header) if YEAR.search(value)]
    row_cells = [(value, start, end) for value, start, end in fields(row)[1:] if NUMERIC_CELL.fullmatch(value)]
    years = [YEAR.findall(value) for value,_,_ in header_cells]
    if (len(row_cells) < 2 or len(row_cells) != len(header_cells)
            or any(len(found)!=1 for found in years) or len({y[0] for y in years}) != len(years)):
        return []
    for index, ((_,_,header_end), (_,_,value_end)) in enumerate(zip(header_cells,row_cells,strict=True)):
        offsets = [abs(value_end-end) for _,_,end in header_cells]
        if offsets[index] > tolerance or offsets.count(min(offsets))!=1 or offsets[index]!=min(offsets):
            return []
    return [{"period": year[0], "header_columns": [a,b], "row_columns": [c,d]}
            for year,(_,a,b),(_,c,d) in zip(years,header_cells,row_cells,strict=True)]


def source_units(layout):
    lines = positioned_lines(layout)
    if not lines:
        return []
    heading = next((i for i,(_,_,text) in enumerate(lines[:30]) if statements(text) and len(text.strip())<135),None)
    if heading is None:
        return []
    heading_line = lines[heading]
    page_statement = sorted(statements(heading_line[2]))
    rows = []
    for index,(start,end,line) in enumerate(lines):
        cells = fields(line)
        if len(cells)<3 or not find_metrics(cells[0][0]):
            continue
        if len(line.split())>120 or sum(bool(NUMERIC_CELL.fullmatch(value)) for value,_,_ in cells[1:])<2:
            continue
        prior = lines[max(heading,index-12):index]
        header = None
        binding = []
        for hs,he,htext in reversed(prior):
            check = header_binding(htext,line)
            if check and (PERIOD.search(htext) or any(PERIOD.search(ln) for _,_,ln in prior)):
                header = [hs,he]
                binding = check
                break
        scale = next(([a,b] for a,b,ln in reversed(prior) if SCALE.search(ln)
                      and re.search(r"\b(?:thousands|millions|billions)\b",ln,re.I)), None)
        meta = {"statement":page_statement, "header_span":header, "column_binding":binding,
                "unit_span":scale, "binding_status":"verified_layout_alignment" if binding else "uncertain"}
        rows.append(([start,end],"row",meta,index))
    units = []
    # Bounded line windows keep whitespace and original source order.
    offset = 0
    while offset<len(lines):
        end = offset+1
        while end<len(lines) and len(layout[lines[offset][0]:lines[end][1]].split())<=190:
            end+=1
        units.append(([lines[offset][0],lines[end-1][1]],"paragraph",{"statement":page_statement},None))
        offset = max(offset+1,end-3) if end<len(lines) else end
    units.extend(rows)
    for (left,_,meta,index),(right,_,_,next_index) in zip(rows,rows[1:]):
        if next_index-index<=4 and len(layout[left[0]:right[1]].split())<=100:
            units.append(([left[0],right[1]],"block",{"statement":page_statement,
                          "binding_status":"uncertain","header_span":meta["header_span"]},None))
    return units
