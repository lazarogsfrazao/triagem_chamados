import argparse
import csv
import json
import logging
import sys
import zipfile
from collections import Counter
from datetime import datetime
from html import escape
from pathlib import Path


DEFAULT_COLUMN_ALIASES = {
    "id": ["id", "ticket_id", "chamado_id", "numero", "número"],
    "titulo": ["titulo", "título", "assunto", "subject"],
    "descricao": ["descricao", "descrição", "descricao_chamado", "detalhes"],
    "categoria": ["categoria", "categoria_chamado", "categoria_solicitacao", "tipo"],
    "prioridade": ["prioridade", "urgencia", "urgência", "impacto"],
    "status": ["status", "situacao", "situação", "estado"],
    "responsavel": ["responsavel", "responsável", "analista", "atendente"],
    "abertura": ["abertura", "data_abertura", "criado_em", "created_at"],
    "fechamento": ["fechamento", "data_fechamento", "encerrado_em", "closed_at"],
}

CATEGORY_RULES = {
    "Acesso": ("acesso", "senha", "login", "usuario", "usuário", "vpn"),
    "Infraestrutura": ("servidor", "rede", "internet", "wifi", "impressora", "equipamento"),
    "Incidente": ("erro", "falha", "indisponivel", "indisponível", "lentidao", "lentidão", "parado"),
    "Solicitação": ("solicitacao", "solicitação", "instalação", "instalar", "acesso novo"),
}


def normalize(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def portable_path(path: Path) -> str:
    base = Path(__file__).resolve().parent
    try:
        return path.resolve().relative_to(base).as_posix()
    except ValueError:
        return path.name


def normalize_columns(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    if not rows:
        return rows
    source_keys = {}
    for key in rows[0]:
        normalized_key = normalize(key).lower().replace("-", "_").replace(" ", "_")
        source_keys[normalized_key] = key

    normalized = []
    for row in rows:
        item = {
            key: normalize(row.get(original_key))
            for key, original_key in source_keys.items()
        }
        normalized.append(item)

    for canonical, aliases in DEFAULT_COLUMN_ALIASES.items():
        if any(canonical in row for row in normalized):
            continue
        match = next((alias for alias in aliases if any(alias in row for row in normalized)), None)
        if match:
            for row in normalized:
                row[canonical] = row.pop(match, "")
    return normalized


def parse_datetime(value: object):
    text = normalize(value)
    if not text:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def classify_category(row: dict[str, str]) -> str:
    text = " ".join(
        normalize(row.get(column))
        for column in ("titulo", "descricao", "categoria")
    ).lower()
    for category, terms in CATEGORY_RULES.items():
        if any(term in text for term in terms):
            return category
    return normalize(row.get("categoria")) or "Não categorizado"


def normalize_priority(value: object) -> str:
    priority = normalize(value).lower()
    if priority in {"1", "crítica", "critica", "critico", "crítico", "p1", "alta"}:
        return "Alta"
    if priority in {"2", "moderada", "media", "média", "p2"}:
        return "Média"
    if priority in {"3", "baixa", "p3"}:
        return "Baixa"
    return "Não definida"


def calculate_status(row: dict[str, str], now: datetime) -> str:
    status = normalize(row.get("status")).lower()
    if status in {"fechado", "encerrado", "resolvido", "concluido", "concluído"}:
        return "Encerrado"
    abertura = parse_datetime(row.get("abertura"))
    if abertura is None:
        return "Em análise"
    age_hours = (now - abertura).total_seconds() / 3600
    return "Atenção" if age_hours > 72 else "Em atendimento"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, headers: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def configure_logger(log_path: Path) -> logging.Logger:
    logger = logging.getLogger("triagem")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    handler = logging.FileHandler(log_path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(handler)
    logger.addHandler(logging.StreamHandler(sys.stdout))
    return logger


def excel_column_name(index: int) -> str:
    name = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        name = chr(65 + remainder) + name
    return name


def sheet_xml(headers: list[str], rows: list[list[object]]) -> str:
    all_rows = [headers] + rows
    lines = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
        '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>',
        '<sheetFormatPr defaultRowHeight="15"/><cols>',
    ]
    for column_index in range(1, len(headers) + 1):
        width = max(
            10,
            min(
                60,
                max(len(normalize(row[column_index - 1] if len(row) >= column_index else "")) for row in all_rows) + 2,
            ),
        )
        lines.append(f'<col min="{column_index}" max="{column_index}" width="{width}" customWidth="1"/>')
    lines.append('</cols><sheetData>')

    for row_index, row in enumerate(all_rows, start=1):
        lines.append(f'<row r="{row_index}">')
        for column_index, value in enumerate(row, start=1):
            reference = f"{excel_column_name(column_index)}{row_index}"
            text = escape(normalize(value))
            style = ' s="1"' if row_index == 1 else ""
            lines.append(f'<c r="{reference}" t="inlineStr"{style}><is><t>{text}</t></is></c>')
        lines.append("</row>")
    lines.append(
        '</sheetData><autoFilter ref="A1:' +
        excel_column_name(len(headers)) +
        str(len(all_rows)) +
        '"/></worksheet>'
    )
    return "".join(lines)


def build_excel(headers: list[str], rows: list[list[object]], summary_rows: list[list[object]], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
</Types>"""
    rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""
    workbook = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<sheets><sheet name="Chamados" sheetId="1" r:id="rId1"/><sheet name="Resumo" sheetId="2" r:id="rId2"/></sheets>
</workbook>"""
    workbook_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>
</Relationships>"""
    styles = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<fonts count="2"><font/><font><b/><color rgb="FFFFFFFF"/></font></fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF1F4E78"/></patternFill></fill></fills>
<borders count="1"><border/></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" applyFont="1" applyFill="1"/></cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0"/></cellStyles>
</styleSheet>"""
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        archive.writestr("xl/styles.xml", styles)
        archive.writestr("xl/worksheets/sheet1.xml", sheet_xml(headers, rows))
        archive.writestr("xl/worksheets/sheet2.xml", sheet_xml(["Indicador", "Valor"], summary_rows))


def run(input_csv: Path, data_dir: Path, logs_dir: Path, excel_path: Path) -> dict:
    data_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = logs_dir / "execucao.log"
    logger = configure_logger(log_path)

    if not input_csv.exists():
        logger.error("Arquivo de entrada não encontrado: %s", portable_path(input_csv))
        raise FileNotFoundError(input_csv)

    logger.info("Iniciando triagem do arquivo %s", portable_path(input_csv))
    raw = normalize_columns(read_csv(input_csv))
    quarantine_headers = list(raw[0].keys()) if raw else ["id", "titulo", "descricao"]
    quarantine_headers = [header for header in quarantine_headers if header != "motivo_quarentena"]
    quarantine_headers.append("motivo_quarentena")

    clean = []
    quarantine = []
    for row in raw:
        missing_fields = []
        if not normalize(row.get("id")):
            missing_fields.append("id ausente")
        if not normalize(row.get("titulo")):
            missing_fields.append("titulo ausente")

        if missing_fields:
            quarantine_row = dict(row)
            quarantine_row["motivo_quarentena"] = "; ".join(missing_fields)
            quarantine.append(quarantine_row)
        else:
            clean.append(row)

    for row in clean:
        for column in ("id", "titulo", "descricao", "categoria", "prioridade", "status", "responsavel", "abertura", "fechamento"):
            row.setdefault(column, "")
        row["categoria"] = classify_category(row)
        row["prioridade"] = normalize_priority(row["prioridade"])
        row["status_triagem"] = calculate_status(row, datetime.now())

    output_columns = [
        "id", "titulo", "descricao", "categoria", "prioridade",
        "status", "status_triagem", "responsavel", "abertura", "fechamento",
    ]
    treated_path = data_dir / "tratado.csv"
    write_csv(treated_path, output_columns, clean)

    quarantine_headers = list(dict.fromkeys(quarantine_headers))
    quarantine_path = logs_dir / "quarentena.csv"
    write_csv(quarantine_path, quarantine_headers, quarantine)

    category_counts = Counter(row["categoria"] for row in clean)
    priority_counts = Counter(row["prioridade"] for row in clean)
    status_counts = Counter(row["status_triagem"] for row in clean)
    summary = {
        "executado_em": datetime.now().isoformat(timespec="seconds"),
        "arquivo_entrada": portable_path(input_csv),
        "total_lidos": len(raw),
        "total_processados": len(clean),
        "total_quarentena": len(quarantine),
        "por_categoria": dict(category_counts),
        "por_prioridade": dict(priority_counts),
        "por_status_triagem": dict(status_counts),
        "arquivos": {
            "tratado": portable_path(treated_path),
            "quarentena": portable_path(quarantine_path),
            "excel": portable_path(excel_path),
        },
    }
    (logs_dir / "resumo.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    excel_headers = output_columns
    excel_rows = [[row.get(column, "") for column in excel_headers] for row in clean]
    dominant_category = category_counts.most_common(1)[0][0] if category_counts else ""
    excel_summary = [
        ["Total de chamados", len(clean)],
        ["Com prioridade alta", priority_counts["Alta"]],
        ["Categoria dominante", dominant_category],
    ]
    build_excel(excel_headers, excel_rows, excel_summary, excel_path)

    logger.info("Triagem concluída: %d processados, %d em quarentena", len(clean), len(quarantine))
    logger.info("Saídas geradas em %s", portable_path(data_dir))
    return summary


def parse_args() -> argparse.Namespace:
    base = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="Automação de triagem de chamados")
    parser.add_argument("--input", type=Path, default=base / "data" / "raw_chamados.csv")
    parser.add_argument("--data-dir", type=Path, default=base / "data")
    parser.add_argument("--logs-dir", type=Path, default=base / "logs")
    parser.add_argument("--excel", type=Path, default=base / "triagem_chamados.xlsx")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    try:
        run(args.input.resolve(), args.data_dir.resolve(), args.logs_dir.resolve(), args.excel.resolve())
    except Exception as exc:
        print(f"Erro na execução da triagem: {exc}", file=sys.stderr)
        sys.exit(1)
