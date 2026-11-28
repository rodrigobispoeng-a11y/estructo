"""P.9f: o memorial de cálculo do edifício em PDF, no fluxo de emissão. Sem Qt; reportlab (BSD).

FORMATO PROVISÓRIO (hipótese até o modelo do Eng. Rodrigo, D-267): todo o desenho do documento fica neste módulo,
para ser trocado sem mexer no resto. O conteúdo vem pronto de `estructo.memoria` (as memórias dos motores, P.9b) e
o que entra vem dos critérios de emissão do memorial (P.9e). Segue o `PADRAO-MEMORIAL-PDF` da família no essencial:
- A4 retrato, margens 25/20/22/23 mm, monocromático (#222222, #444444, fios #D8D8D8, cabeçalho de tabela #F0F0F0);
- cabeçalho e rodapé em todas as folhas: «ESTRUTURAS | MEMORIAL DE CÁLCULO | <edifício>» e «<código> · Rev. NN ·
  data» com «X / Y»;
- situação por extenso; dado ausente por extenso.
Diferença provisória: Helvetica (a métrica da Arial, sem embutir a fonte) em vez da Arial incorporada.

Estrutura (P.9c, ordem do padrão, seção 6): capa, sumário, objeto, síntese com a conclusão condicionada, dados de
entrada e premissas do edifício (uma vez), no «Detalhado» a memória por elemento com as seções escolhidas nos
critérios, conclusão e pendências para liberação com a assinatura, e observações e referências em folha nova.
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
        chave = lambda m: m.pavimento_id if m.pavimento_id in nomes else ""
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
        "h3": ParagraphStyle("h3", parent=base, fontName="Helvetica-Bold", spaceBefore=4, alignment=0,
                             keepWithNext=1),
        "nota": ParagraphStyle("nota", parent=base, fontSize=10, leading=13, textColor=HexColor(COR_SECUNDARIA)),
        "capa": ParagraphStyle("capa", parent=base, fontName="Helvetica-Bold", fontSize=22, leading=28, alignment=0),
        "referencia": ParagraphStyle("referencia", parent=base, textColor=HexColor("#000000"), spaceAfter=14,
                                     alignment=0),
        "topo": ParagraphStyle("topo", parent=base, fontSize=10, leading=13, alignment=0,
                               textColor=HexColor(COR_SECUNDARIA)),
    }


# Helvetica (provisória) não tem estes glifos: troca pelo equivalente legível até a fonte embutida do padrão
_SEM_GLIFO = str.maketrans({"ℓ": "l", "⌀": "Ø", "Δ": "D"})
# M.1 (28/11/2026): letras gregas e sinais de comparação do passo a passo na Symbol, uma das 14 fontes-base do PDF
# (sem embutir; o texto latino continua em Helvetica e legível nos testes)
_SIMBOLOS = set("αβγδεζηθικλμνξπρστυφχψωΓΘΛΞΠΣΦΨΩ≤≥→≠≈∞√")


def _e(texto) -> str:
    from xml.sax.saxutils import escape
    t = escape(str(texto).translate(_SEM_GLIFO))
    return "".join(f'<font face="Symbol">{c}</font>' if c in _SIMBOLOS else c for c in t)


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
        return [_verificacoes([b], est, largura), Spacer(1, 6)]
    return []


def _calculo(v) -> str:
    """O passo com os números: o da memória ou, nas memórias sem ele, solicitante / resistente = razão."""
    if v.calculo:
        return v.calculo
    if v.solicitante is None or v.resistente is None:
        return v.observacao or "—"
    u = f" {v.unidade}" if v.unidade else ""
    r = v.razao
    return (f"{v.solicitante:.2f}{u} / {v.resistente:.2f}{u}".replace(".", ",")
            + ("" if r is None else f" = {r:.2f}".replace(".", ",")))


def _verificacoes(vs, est, largura):
    """M.1 (passo a passo no estilo do CYPE 3D): «Verificação | Condição | Cálculo | Situação», uma linha por passo.
    O passo que não atende sai em negrito, com fundo cinza e moldura (monocromático, padrão da família), para ser
    achado na hora."""
    from reportlab.lib.colors import HexColor
    from reportlab.platypus import Paragraph, Table, TableStyle
    cel = est["celula"].clone("passo", alignment=0, fontSize=9, leading=11)
    cab = est["celula"].clone("passo_cab", fontSize=9, leading=11)

    def p(t, negrito=False, estilo=cel):
        return Paragraph(f"<b>{_e(t)}</b>" if negrito else _e(t), estilo)
    dados = [[p(c, True, cab) for c in ("Verificação", "Condição", "Cálculo", "Situação")]]
    estilo = [("BACKGROUND", (0, 0), (-1, 0), HexColor(COR_CABECALHO)),
              ("LINEBELOW", (0, 0), (-1, 0), 0.6, HexColor(COR_SECUNDARIA)),
              ("LINEBELOW", (0, 1), (-1, -1), 0.5, HexColor(COR_FIO)),
              ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]
    for k, v in enumerate(vs, 1):
        falha = v.situacao == me.NAO_ATENDE
        nome = v.nome + (f" ({v.combinacao})" if v.combinacao and v.combinacao not in v.nome else "")
        condicao = v.expressao or "—"
        ref = me.limpar(v.referencia)
        dados.append([p(nome, falha), None,
                      p(_calculo(v), falha), p(v.situacao, True)])
        if ref:
            dados[-1][1] = Paragraph(f"{'<b>' if falha else ''}{_e(condicao)}{'</b>' if falha else ''}"
                                     f"<br/><font size=7>{_e(ref)}</font>", cel)
        if falha:
            estilo += [("BACKGROUND", (0, k), (-1, k), HexColor(COR_CABECALHO)),
                       ("BOX", (0, k), (-1, k), 1.2, HexColor(COR_TEXTO))]
    t = Table(dados, colWidths=[largura * 0.22, largura * 0.27, largura * 0.37, largura * 0.14], repeatRows=1)
    t.setStyle(TableStyle(estilo))
    return t


def _blocos_da_secao(blocos, est, largura) -> list:
    """Os blocos de uma seção, com as verificações seguidas numa tabela só."""
    from reportlab.platypus import Spacer
    saida, junto = [], []
    for b in list(blocos) + [None]:
        if isinstance(b, me.Verificacao):
            junto.append(b)
            continue
        if junto:
            saida += [_verificacoes(junto, est, largura), Spacer(1, 6)]
            junto = []
        if b is not None:
            saida += _bloco(b, est, largura)
    return saida


def _passo_a_passo(sec) -> bool:
    """Seção que o critério «seções de cada elemento» (P.9e) não lista, como as do passo a passo do M.1 («Térreo:
    flexão composta oblíqua (17.2)»): sai sempre; o critério só escolhe entre as seções que ele conhece."""
    from estructo.criterios.catalogo.emissao import SECOES_MEMORIAL
    return sec.titulo not in SECOES_MEMORIAL


def falhas_com_numero(grupos_, numero_memoria: str | None) -> list[str]:
    """M.1: «a indicação exatamente do passo que não atende» (Eng. Rodrigo, 28/11/2026): cada passo NÃO ATENDE com
    o elemento, o número da subseção do memorial detalhado (quando há) e a conta com os números."""
    saida, i = [], 0
    for _nome, ms in grupos_:
        for m in ms:
            i += 1
            for k, titulo, v in m.falhas():
                onde = f"item {numero_memoria}.{i}.{k}, " if numero_memoria else ""
                saida.append(f"{m.elemento}, {onde}{titulo}: {v.nome} — {_calculo(v)} ({me.limpar(v.referencia)})")
    return saida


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


def _numeradas(nivel: str) -> list[str]:
    """Os títulos de primeiro nível na ordem do padrão (seção 6), sem a seção que não se aplica (renumeradas)."""
    titulos = ["Objeto, escopo e documentos", "Síntese dos resultados e condições de uso",
               "Dados de entrada e premissas"]
    if nivel == DETALHADO:
        titulos.append("Memória por elemento")
    return titulos + ["Conclusão condicionada e pendências", "Observações e referências"]


def gerar_pdf(projeto, edificio, folha, memorias, caminho, nivel: str = RESUMIDO, agrupamento: str = POR_TIPO,
              secoes=None, avisos=()) -> None:
    """Grava o memorial em `caminho`. `folha`: o item «Memorial de cálculo» da lista de emissão (título, código e
    revisões, já com a revisão desta emissão); `secoes`: as seções do detalhado (None = todas).

    P.9c (ordem do `PADRAO-MEMORIAL-PDF`, seção 6, só a parte de cálculo; a parte descritiva espera a D-267): capa;
    sumário; objeto; síntese com a conclusão condicionada; dados de entrada e premissas do edifício, uma vez
    (`aplicacoes.memorias.secoes_gerais`); no detalhado, a memória por elemento; conclusão e pendências para
    liberação com a assinatura; observações e referências em folha nova."""
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

    from estructo.aplicacoes import memorias as mm
    from estructo.desenho import carimbo as cb
    est = _estilos()
    dados = cb.dados_do_carimbo(projeto, edificio, folha)
    e, d, s, i = (v * MM for v in MARGENS)
    largura = A4[0] - e - d
    cabecalho = f"ESTRUTURAS | MEMORIAL DE CÁLCULO | {edificio.nome}".upper()
    rev = f"{folha.revisao:02d}" if folha.revisao >= 0 else "--"          # memorial por seleção: fora da lista
    rodape = f"{dados['codigo']} · Rev. {rev} · {folha.data_emissao or me.NAO_INFORMADO}"
    titulos = _numeradas(nivel)
    num = {t: f"{k + 1}. {t}" for k, t in enumerate(titulos)}
    grupos_ = grupos(memorias, agrupamento, edificio)
    rotulo, texto_conclusao, pendencias = mm.conclusao(memorias, avisos)

    def h1(titulo):
        return Paragraph(_e(num[titulo]), est["h1"])

    def capa_e_sumario(paginas):
        linhas = [[num[t], str(paginas.get(num[t], "—"))] for t in titulos]
        return [Paragraph("ESTRUTURAS / MEMORIAL DE CÁLCULO", est["topo"]), Spacer(1, 30),
                Paragraph(f"Memorial de cálculo<br/>{_e(edificio.nome)}", est["capa"]), Spacer(1, 12),
                Paragraph(f"MEMORIAL DE CÁLCULO · REVISÃO {rev} · NÍVEL {nivel.upper()}", est["topo"]),
                Spacer(1, 18),
                _tabela(["Identificação", "Informação"],
                        [["Obra", dados["obra"] or me.NAO_INFORMADO],
                         ["Cliente", dados["cliente"] or me.NAO_INFORMADO],
                         ["Local", dados["local"] or me.NAO_INFORMADO],
                         ["Responsável técnico", dados["autores"] or me.NAO_INFORMADO],
                         ["Documento", dados["codigo"]], ["Elementos", str(len(memorias))],
                         ["Cálculo", "Estructo"]],
                        est, [largura * 0.35, largura * 0.65], esquerda=True),
                Spacer(1, 14),
                Paragraph("Natureza do documento: memória de cálculo dos elementos do edifício gerada pelo programa "
                          "a partir do modelo; elemento sem verificação calculada aparece como NÃO VERIFICADO.",
                          est["nota"]),
                Spacer(1, 14),
                _tabela(["Revisão", "Data", "Descrição"],
                        [list(r) for r in dados["revisoes"]] or [["—", "—", "—"]],
                        est, [largura * 0.15, largura * 0.2, largura * 0.65]),
                PageBreak(),
                Paragraph("Sumário", est["h2"]),
                _tabela(["Seção", "Folha"], linhas, est, [largura * 0.8, largura * 0.2], esquerda=True),
                PageBreak()]

    corpo: list = [h1("Objeto, escopo e documentos"),
                   Paragraph(f"Memória de cálculo dos elementos detalhados do edifício {_e(edificio.nome)}: "
                             f"{len(memorias)} elemento(s), agrupados {agrupamento.lower()}. O memorial junta, num "
                             "documento só, a memória que cada motor do programa entrega; a parte descritiva do "
                             "projeto fica para o modelo do escritório.", est["corpo"]),
                   Paragraph("Formato provisório: a disposição deste documento segue o padrão editorial da família "
                             "EstructoCalc até o modelo do escritório.", est["nota"]),
                   h1("Síntese dos resultados e condições de uso")]
    numero_memoria = (str(titulos.index("Memória por elemento") + 1) if "Memória por elemento" in titulos
                      else None)
    for nome, ms in grupos_:
        corpo.append(Paragraph(_e(nome), est["h2"]))
        r = me.sintese(ms)
        corpo += [_tabela(r.colunas, r.linhas, est, [largura * f for f in (0.18, 0.18, 0.36, 0.1, 0.18)]),
                  Spacer(1, 6)]
    if not memorias:
        corpo.append(Paragraph("Nenhum elemento detalhado no edifício.", est["corpo"]))
    falhas = falhas_com_numero(grupos_, numero_memoria)
    if falhas:
        corpo.append(Paragraph("Passos que não atendem", est["h2"]))
        corpo += [Paragraph(f"• {_e(x)}", est["corpo"]) for x in falhas]
    corpo.append(Paragraph(f"<b>{rotulo}</b> {_e(texto_conclusao)}", est["corpo"]))
    corpo.append(h1("Dados de entrada e premissas"))
    k = titulos.index("Dados de entrada e premissas") + 1
    for j, sec in enumerate(mm.secoes_gerais(projeto, edificio), 1):
        corpo.append(Paragraph(f"{k}.{j} {_e(sec.titulo)}", est["h2"]))
        for b in sec.blocos:
            corpo += _bloco(b, est, largura)
    if nivel == DETALHADO:
        corpo.append(h1("Memória por elemento"))
        escolhidas = set(secoes) if secoes is not None else None
        n_el = 0                         # (não usar «i»: é a margem inferior, lida no montar)
        for nome, ms in grupos_:
            for m in ms:
                n_el += 1
                corpo.append(Paragraph(f"{numero_memoria}.{n_el} {_e(m.elemento)} — {m.situacao}", est["h2"]))
                for k, sec in enumerate(m.secoes, 1):
                    # M.1: a numeração conta todas as seções, mesmo as que os critérios escondem, para o número do
                    # passo que não atende (síntese e pendências) ser o mesmo em qualquer seleção
                    if escolhidas is not None and sec.titulo not in escolhidas and not _passo_a_passo(sec):
                        continue
                    corpo.append(Paragraph(f"{numero_memoria}.{n_el}.{k} {_e(sec.titulo)}", est["h3"]))
                    corpo += _blocos_da_secao(sec.blocos, est, largura)
                if (escolhidas is None or "Hipóteses e pendências" in escolhidas) and (m.hipoteses or m.pendencias):
                    corpo.append(Paragraph("<b>Hipóteses e pendências</b>", est["corpo"]))
                    corpo += [Paragraph(f"• {_e(x)}", est["corpo"]) for x in (*m.hipoteses, *m.pendencias)]
    corpo += [h1("Conclusão condicionada e pendências"),
              Paragraph(f"<b>{rotulo}</b> {_e(texto_conclusao)}", est["corpo"]),
              Paragraph("Pendências para liberação", est["h2"])]
    pendencias = [f"Não atende: {x}" for x in falhas] + list(pendencias)
    corpo += [Paragraph(f"• {_e(x)}", est["corpo"]) for x in pendencias or ["Nenhuma."]]
    autores = dados["autores"]
    corpo += [Spacer(1, 40), _assinatura(autores, est, largura), PageBreak(),
              h1("Observações e referências")]
    corpo += [Paragraph(f"{_e(edificio.norma if n == 'NBR 6118' else n)}: {_e(a)}.", est["referencia"])
              for n, a in mm.NORMAS_DO_MEMORIAL]

    def montar(total, paginas):
        from reportlab.platypus import SimpleDocTemplate as _Base

        class Doc(_Base):
            def afterFlowable(self, f):
                if isinstance(f, Paragraph) and f.style.name == "h1":
                    self.marcas[f.getPlainText()] = self.page
        doc = Doc(str(caminho), pagesize=A4, leftMargin=e, rightMargin=d, topMargin=s, bottomMargin=i,
                  title=f"Memorial de cálculo — {edificio.nome}", author="Estructo")
        doc.total_paginas = total
        doc.marcas = {}
        pagina = _pagina(cabecalho, rodape)
        import copy
        doc.build(capa_e_sumario(paginas) + copy.deepcopy(corpo), onFirstPage=pagina, onLaterPages=pagina)
        return doc.page, doc.marcas
    del SimpleDocTemplate
    total, marcas = montar("?", {})         # duas passadas: a primeira conta as páginas e acha as seções
    montar(total, marcas)


def _assinatura(autores: str, est, largura):
    """`PADRAO-MEMORIAL-PDF`, seção 8: linha de 90 mm e, centralizados, o responsável e o registro."""
    from reportlab.platypus import Paragraph, Table, TableStyle
    centro = est["celula"].clone("assinatura", fontSize=10, leading=13)
    nome = (f"<b>{_e(autores)}</b>" if autores else "Responsável técnico: não informado")
    t = Table([[Paragraph(nome, centro)], [Paragraph("Responsável técnico", centro)],
               [Paragraph("Registro profissional: não informado", centro)]], colWidths=[90 * MM])
    t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.6, "#222222")]))
    t.hAlign = "CENTER"
    return t
