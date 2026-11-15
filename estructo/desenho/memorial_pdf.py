"""P.9f: o memorial de cálculo do edifício em PDF, no fluxo de emissão. Sem Qt; reportlab (BSD).

FORMATO PROVISÓRIO (hipótese até o modelo do Eng. Rodrigo, D-267): todo o desenho do documento fica neste módulo,
para ser trocado sem mexer no resto. O conteúdo vem pronto de `estructo.memoria` (as memórias dos motores, P.9b) e
o que entra vem dos critérios de emissão do memorial (P.9e). Segue o `PADRAO-MEMORIAL-PDF` da família no essencial:
- A4 retrato, margens 25/20/22/23 mm, monocromático (#222222, #444444, fios #D8D8D8, cabeçalho de tabela #F0F0F0);
- cabeçalho e rodapé em todas as folhas: «ESTRUTURAS | MEMORIAL DE CÁLCULO | <edifício>» e «<código> · Rev. NN ·
  data» com «X / Y»;
- situação por extenso; dado ausente por extenso.
Diferença provisória: Helvetica (a métrica da Arial, sem embutir a fonte) em vez da Arial incorporada.

Estrutura: capa (identificação e revisões), 1. Síntese das verificações (quadro do `memoria.resumo`, por grupo),
2. Hipóteses e pendências, e no nível «Detalhado» 3. Memória por elemento, com as seções escolhidas nos critérios.
"""
from __future__ import annotations

from estructo import memoria as me

MM = 72.0 / 25.4
MARGENS = (25.0, 20.0, 22.0, 23.0)          # esquerda, direita, superior, inferior (mm)
COR_TEXTO, COR_SECUNDARIA, COR_FIO, COR_CABECALHO = "#222222", "#444444", "#D8D8D8", "#F0F0F0"
POR_TIPO, POR_PAVIMENTO = "Por tipo de elemento", "Por pavimento"
RESUMIDO, DETALHADO = "Resumido", "Detalhado"


def grupos(memorias, agrupamento: str, edificio) -> list[tuple[str, list]]:
    """As memórias em grupos, na ordem do edifício: por categoria (Fundações, Muros…) ou por pavimento (de cima para
    baixo, «Edifício» por último para os elementos sem pavimento)."""
    if agrupamento == POR_PAVIMENTO:
        ordem = [p.id for p in sorted(edificio.pavimentos, key=lambda p: -p.cota)] + [""]
        nomes = {p.id: p.nome for p in edificio.pavimentos}
        chave = lambda m: m.pavimento_id if m.pavimento_id in nomes else ""   # noqa: E731
        saida = []
        for pid in ordem:
            ms = [m for m in memorias if chave(m) == pid]
            if ms:
                saida.append((nomes.get(pid, "Edifício"), ms))
        return saida
    saida: dict[str, list] = {}
    for m in memorias:
        saida.setdefault(m.categoria, []).append(m)
    return list(saida.items())


def _estilos():
    from reportlab.lib.colors import HexColor
    from reportlab.lib.enums import TA_JUSTIFY
    from reportlab.lib.styles import ParagraphStyle
    base = ParagraphStyle("corpo", fontName="Helvetica", fontSize=12, leading=16, alignment=TA_JUSTIFY,
                          textColor=HexColor(COR_TEXTO))
    return {
        "corpo": base,
        "celula": ParagraphStyle("celula", parent=base, fontSize=10, leading=12, alignment=1),
        "h1": ParagraphStyle("h1", parent=base, fontName="Helvetica-Bold", fontSize=14, leading=18, spaceBefore=12,
                             spaceAfter=6, alignment=0, keepWithNext=1),
        "h2": ParagraphStyle("h2", parent=base, fontName="Helvetica-Bold", fontSize=12, leading=16, spaceBefore=8,
                             spaceAfter=4, alignment=0, keepWithNext=1),
        "nota": ParagraphStyle("nota", parent=base, fontSize=10, leading=13, textColor=HexColor(COR_SECUNDARIA)),
        "capa": ParagraphStyle("capa", parent=base, fontName="Helvetica-Bold", fontSize=22, leading=28, alignment=0),
        "topo": ParagraphStyle("topo", parent=base, fontSize=10, leading=13, alignment=0,
                               textColor=HexColor(COR_SECUNDARIA)),
    }


# Helvetica (provisória) não tem estes glifos: troca pelo equivalente legível até a fonte embutida do padrão
_SEM_GLIFO = str.maketrans({"ℓ": "l", "≤": "<=", "≥": ">=", "⌀": "Ø"})


def _e(texto) -> str:
    from xml.sax.saxutils import escape
    return escape(str(texto).translate(_SEM_GLIFO))


def _tabela(colunas, linhas, est, larguras=None, total=None, esquerda=False):
    from reportlab.lib.colors import HexColor
    from reportlab.platypus import Paragraph, Table, TableStyle
    cel = est["celula"]
    estilo_esq = cel.clone("esq", alignment=0)

    def p(t, negrito=False):
        s = estilo_esq if esquerda else cel
        return Paragraph(f"<b>{_e(t)}</b>" if negrito else _e(t), s)
    dados = [[p(c, True) for c in colunas]] + [[p(c) for c in l] for l in linhas]
    if total:
        dados.append([p(c, True) for c in total])
    t = Table(dados, colWidths=larguras, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), HexColor(COR_CABECALHO)),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, HexColor(COR_SECUNDARIA)),
        ("LINEBELOW", (0, 1), (-1, -2), 0.5, HexColor(COR_FIO)),
        ("LINEBELOW", (0, -1), (-1, -1), 0.6, HexColor(COR_SECUNDARIA)),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return t


def _bloco(b, est, largura) -> list:
    from reportlab.platypus import Paragraph, Spacer
    if isinstance(b, me.Paragrafo):
        return [Paragraph(_e(b.texto), est["corpo"])]
    if isinstance(b, me.Aviso):
        return [Paragraph(f"<b>Aviso:</b> {_e(b.texto)}", est["nota"])]
    if isinstance(b, me.ChaveValor):
        return [_tabela(["Dado", "Valor"], [list(x) for x in b.pares], est, [largura * 0.45, largura * 0.55],
                        esquerda=True), Spacer(1, 6)]
    if isinstance(b, me.Formulas):
        return [_tabela(["Expressão", "Referência"], [list(x) for x in b.linhas], est,
                        [largura * 0.7, largura * 0.3]), Spacer(1, 6)]
    if isinstance(b, me.Tabela):
        return [_tabela(b.colunas, b.linhas, est, total=b.total), Spacer(1, 6)]
    if isinstance(b, me.Verificacao):
        r = me.resumo([me.Memoria("", "", "", secoes=[me.Secao("", [b])])])
        return [_tabela(r.colunas[1:], [l[1:] for l in r.linhas], est), Spacer(1, 6)]
    return []


def _pagina(cabecalho: str, rodape: str):
    def desenhar(c, doc):
        from reportlab.lib.colors import HexColor
        w, h = doc.pagesize
        e, d, s, i = (v * MM for v in MARGENS)
        c.saveState()
        c.setFont("Helvetica", 8)
        c.setFillColor(HexColor(COR_SECUNDARIA))
        c.drawString(e, h - s + 10, cabecalho)
        c.drawString(e, i - 16, rodape)
        c.drawRightString(w - d, i - 16, f"{doc.page} / {getattr(doc, 'total_paginas', '?')}")
        c.setStrokeColor(HexColor(COR_FIO))
        c.setLineWidth(0.6)
        c.line(e, h - s + 6, w - d, h - s + 6)
        c.line(e, i - 8, w - d, i - 8)
        c.restoreState()
    return desenhar


def gerar_pdf(projeto, edificio, folha, memorias, caminho, nivel: str = RESUMIDO, agrupamento: str = POR_TIPO,
              secoes=None, avisos=()) -> None:
    """Grava o memorial em `caminho`. `folha`: o item «Memorial de cálculo» da lista de emissão (título, código e
    revisões, já com a revisão desta emissão); `secoes`: as seções do detalhado (None = todas)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

    from estructo.desenho import carimbo as cb
    est = _estilos()
    dados = cb.dados_do_carimbo(projeto, edificio, folha)
    e, d, s, i = (v * MM for v in MARGENS)
    largura = A4[0] - e - d
    cabecalho = f"ESTRUTURAS | MEMORIAL DE CÁLCULO | {edificio.nome}".upper()
    rev = f"{folha.revisao:02d}" if folha.revisao >= 0 else "--"          # memorial por seleção: fora da lista
    rodape = f"{dados['codigo']} · Rev. {rev} · {folha.data_emissao or me.NAO_INFORMADO}"

    h: list = [Paragraph("ESTRUTURAS / MEMORIAL DE CÁLCULO", est["topo"]), Spacer(1, 30),
               Paragraph(f"Memorial de cálculo<br/>{_e(edificio.nome)}", est["capa"]), Spacer(1, 12),
               Paragraph(f"MEMORIAL DE CÁLCULO · REVISÃO {rev} · NÍVEL {nivel.upper()}", est["topo"]),
               Spacer(1, 18),
               _tabela(["Identificação", "Informação"],
                       [["Obra", dados["obra"] or me.NAO_INFORMADO], ["Cliente", dados["cliente"] or me.NAO_INFORMADO],
                        ["Local", dados["local"] or me.NAO_INFORMADO],
                        ["Responsável técnico", dados["autores"] or me.NAO_INFORMADO],
                        ["Documento", dados["codigo"]], ["Elementos", str(len(memorias))]],
                       est, [largura * 0.35, largura * 0.65], esquerda=True),
               Spacer(1, 14),
               Paragraph("Natureza do documento: memória de cálculo dos elementos do edifício gerada pelo programa a "
                         "partir do modelo; elemento sem verificação calculada aparece como NÃO VERIFICADO.",
                         est["nota"]),
               Spacer(1, 14),
               _tabela(["Revisão", "Data", "Descrição"], [list(r) for r in dados["revisoes"]] or [["—", "—", "—"]],
                       est, [largura * 0.15, largura * 0.2, largura * 0.65]),
               PageBreak()]
    h.append(Paragraph("1. Síntese das verificações", est["h1"]))
    for nome, ms in grupos(memorias, agrupamento, edificio):
        h.append(Paragraph(_e(nome), est["h2"]))
        r = me.resumo(ms)
        h += [_tabela(r.colunas, r.linhas, est), Spacer(1, 6)]
    if not memorias:
        h.append(Paragraph("Nenhum elemento detalhado no edifício.", est["corpo"]))
    h.append(Paragraph("2. Hipóteses e pendências", est["h1"]))
    itens = [f"{m.elemento}: {x}" for m in memorias for x in (*m.hipoteses, *m.pendencias)] + list(avisos)
    for x in itens or ["Nenhuma."]:
        h.append(Paragraph(f"• {_e(x)}", est["corpo"]))
    if nivel == DETALHADO:
        h.append(Paragraph("3. Memória por elemento", est["h1"]))
        escolhidas = set(secoes) if secoes is not None else None
        for nome, ms in grupos(memorias, agrupamento, edificio):
            for m in ms:
                h.append(Paragraph(f"{_e(m.elemento)} — {m.situacao}", est["h2"]))
                for sec in m.secoes:
                    if escolhidas is not None and sec.titulo not in escolhidas:
                        continue
                    h.append(Paragraph(f"<b>{_e(sec.titulo)}</b>", est["corpo"]))
                    for b in sec.blocos:
                        h += _bloco(b, est, largura)
                if (escolhidas is None or "Hipóteses e pendências" in escolhidas) and (m.hipoteses or m.pendencias):
                    h.append(Paragraph("<b>Hipóteses e pendências</b>", est["corpo"]))
                    h += [Paragraph(f"• {_e(x)}", est["corpo"]) for x in (*m.hipoteses, *m.pendencias)]

    def montar(total):
        doc = SimpleDocTemplate(str(caminho), pagesize=A4, leftMargin=e, rightMargin=d, topMargin=s, bottomMargin=i,
                                title=f"Memorial de cálculo — {edificio.nome}", author="Estructo")
        doc.total_paginas = total
        pagina = _pagina(cabecalho, rodape)
        import copy
        doc.build(copy.deepcopy(h), onFirstPage=pagina, onLaterPages=pagina)
        return doc.page
    total = montar("?")                      # duas passadas: a primeira conta as páginas para o «X / Y»
    montar(total)
