"""Listas em planilha do Excel: as folhas com cabeçalho, filtro e total (AS.8; as peças pré-moldadas, PRE.17). Sem Qt.

Os totais são fórmulas SUBTOTAL: ao filtrar uma coluna, o total passa a ser o das linhas à vista.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

INTEIRO, DECIMAL, DUAS, TEXTO = "inteiro", "decimal", "duas", "texto"      # o formato da coluna
EXTENSAO = ".xlsx"


@dataclass(frozen=True)
class Coluna:
    titulo: str
    formato: str = TEXTO
    largura: float = 12.0
    soma: bool = False


@dataclass
class Folha:
    nome: str
    colunas: tuple[Coluna, ...]
    linhas: list[tuple] = field(default_factory=list)
    nota: str = ""
    alerta: str = ""                # em vermelho, embaixo da nota


def gravar(caminho, titulo: str, sub: str, rodape: str, folhas: list[Folha], assunto: str) -> Path:
    """Grava as folhas em `caminho`, com a extensão da planilha. `titulo`: o da lista; `sub`: a linha embaixo dele; `assunto`: o das propriedades."""
    import xlsxwriter
    destino = Path(caminho)
    if destino.suffix.lower() != EXTENSAO:
        destino = destino.with_name(destino.name + EXTENSAO)
    livro = xlsxwriter.Workbook(str(destino), {"strings_to_formulas": False, "strings_to_numbers": False, "strings_to_urls": False})
    livro.set_properties({"title": assunto})
    base = {"font_name": "Calibri", "font_size": 10, "valign": "vcenter"}
    numeros = {INTEIRO: "#,##0", DECIMAL: "#,##0.0", DUAS: "#,##0.00", TEXTO: "General"}
    linha = {k: livro.add_format({**base, "num_format": n, "bottom": 1, "bottom_color": "#D9DEE3", **({"indent": 1} if k == TEXTO else {})}) for k, n in numeros.items()}
    total = {k: livro.add_format({**base, "num_format": n, "bold": True, "top": 1, "bg_color": "#EEF2F4", **({"indent": 1} if k == TEXTO else {})}) for k, n in numeros.items()}
    do_titulo = livro.add_format({**base, "bold": True, "font_size": 14})
    fraco = livro.add_format({**base, "font_color": "#5B6673"})
    alerta = livro.add_format({**base, "bold": True, "font_color": "#B3261E"})
    cabecalho = livro.add_format({**base, "bold": True, "font_color": "#FFFFFF", "bg_color": "#17605B", "text_wrap": True, "indent": 1})
    cabecalho_numero = livro.add_format({**base, "bold": True, "font_color": "#FFFFFF", "bg_color": "#17605B", "text_wrap": True, "align": "right"})
    for x in folhas:
        w = livro.add_worksheet(x.nome)
        w.hide_gridlines(2)
        w.write_string(0, 0, f"{titulo}: {x.nome.lower()}", do_titulo)
        w.write_string(1, 0, sub, fraco)
        if x.nota:
            w.write_string(2, 0, x.nota, fraco)
        if x.alerta:
            w.write_string(3, 0, x.alerta, alerta)
        topo = 4
        w.set_row(topo, 20)
        n = len(x.linhas)
        for c, col in enumerate(x.colunas):
            w.set_column(c, c, col.largura)
            w.write_string(topo, c, col.titulo, cabecalho if col.formato == TEXTO else cabecalho_numero)
            for r, valores in enumerate(x.linhas, topo + 1):
                v = valores[c]
                if col.formato == TEXTO:
                    w.write_string(r, c, str(v), linha[TEXTO])
                elif v is None:
                    w.write_blank(r, c, None, linha[col.formato])
                else:
                    w.write_number(r, c, float(v), linha[col.formato])
            if col.soma:
                letra = xlsxwriter.utility.xl_col_to_name(c)
                w.write_formula(topo + n + 1, c, f"=SUBTOTAL(109,{letra}{topo + 2}:{letra}{topo + n + 1})", total[col.formato], sum(v[c] or 0 for v in x.linhas))
            else:
                w.write_string(topo + n + 1, c, "Total" if c == 0 else "", total[TEXTO])
        w.autofilter(topo, 0, topo + n, len(x.colunas) - 1)
        w.freeze_panes(topo + 1, 1)
        w.set_landscape()
        w.set_paper(9)                                       # A4
        w.fit_to_pages(1, 0)
        w.repeat_rows(topo)
        w.set_footer("&L&8" + rodape.replace("&", "&&") + "&R&8&P/&N")
    try:
        livro.close()
    except xlsxwriter.exceptions.FileCreateError as erro:
        raise OSError(getattr(erro.args[0], "errno", 0) if erro.args else 0, getattr(erro.args[0], "strerror", None) or "não foi possível gravar") from erro
    return destino
