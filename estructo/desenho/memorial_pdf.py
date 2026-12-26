"""P.9f: o memorial de cálculo do edifício em PDF, no fluxo de emissão. Sem Qt; reportlab (BSD).

FORMATO PROVISÓRIO (hipótese até o modelo do Eng. Rodrigo, D-267): todo o desenho do documento fica neste módulo,
para ser trocado sem mexer no resto. O conteúdo vem pronto de `estructo.memoria` (as memórias dos motores, P.9b) e
o que entra vem dos critérios de emissão do memorial (P.9e). Segue o `PADRAO-MEMORIAL-PDF` da família no essencial:
- A4 retrato, margens 25/20/22/23 mm, monocromático (#222222, #444444, fios #D8D8D8, cabeçalho de tabela #F0F0F0);
- cabeçalho e rodapé em todas as folhas: «ESTRUTURAS | MEMORIAL DE CÁLCULO | <edifício>» e «<código> · Rev. NN ·
  data» com «X / Y»;
- situação por extenso; dado ausente por extenso.
Fonte (M.8, 28/11/2026): Liberation Sans embutida (a métrica da Arial, SIL OFL 1.1, em `desenho/fontes/`), com as
letras gregas e os sinais do passo a passo na própria fonte; sem os arquivos, cai na Helvetica com a Symbol.

Estrutura (P.9c, ordem do padrão, seção 6): capa, sumário, objeto, síntese com a conclusão condicionada, dados de
entrada e premissas do edifício (uma vez), no «Detalhado» a memória por elemento com as seções escolhidas nos
critérios, conclusão e pendências para liberação com a assinatura, e observações e referências em folha nova.
"""
from __future__ import annotations

from dataclasses import replace

from estructo import memoria as me
from estructo import memoria_enxuta as mx

MM = 72.0 / 25.4
MARGENS = (25.0, 20.0, 22.0, 23.0)          # esquerda, direita, superior, inferior (mm)
COR_TEXTO, COR_SECUNDARIA, COR_FIO, COR_CABECALHO = "#222222", "#444444", "#D8D8D8", "#F0F0F0"
POR_TIPO, POR_PAVIMENTO = "Por tipo de elemento", "Por pavimento"
# Níveis de informação (pedido do Eng. Rodrigo, 28/11/2026: «uma opção que permita escolher o nível de informações:
# básico, intermediário, completo»). Básico: síntese, premissas e conclusão, sem a memória por elemento (o antigo
# «Resumido»). Intermediário: a memória por elemento enxuta (sem repetição; disposições construtivas que atendem numa
# linha; seções em tabela; o passo que não atende abre com a conta). Completo: o passo a passo inteiro (o antigo
# «Detalhado»).
BASICO, INTERMEDIARIO, COMPLETO = "Básico", "Intermediário", "Completo"
ANEXO_AUDITORIA = "Anexo A — Auditoria do processamento"
NIVEIS = (BASICO, INTERMEDIARIO, COMPLETO)
RESUMIDO, DETALHADO = BASICO, COMPLETO               # nomes antigos (P.9c), mesmos níveis
_NIVEIS_ANTIGOS = {"Resumido": BASICO, "Detalhado": COMPLETO}


def nivel_valido(nivel: str) -> str:
    """O nível pelo nome atual; os nomes antigos («Resumido», «Detalhado») de arquivos e critérios gravados antes."""
    nivel = _NIVEIS_ANTIGOS.get(nivel, nivel)
    return nivel if nivel in NIVEIS else INTERMEDIARIO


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


PASTA_FONTES = __import__("pathlib").Path(__file__).parent / "fontes"
_FONTES = {"LiberationSans": "LiberationSans-Regular.ttf", "LiberationSans-Bold": "LiberationSans-Bold.ttf",
           "LiberationSans-Italic": "LiberationSans-Italic.ttf",
           "LiberationSans-BoldItalic": "LiberationSans-BoldItalic.ttf"}
_REGISTRADAS: list[bool] = []


def fontes() -> tuple[str, str]:
    """(normal, negrito) do memorial: a Liberation Sans embutida quando os arquivos estão no pacote (registrada uma
    vez, com a família para o <b> e o <i> dos parágrafos); senão a Helvetica das 14 fontes-base."""
    if not _REGISTRADAS:
        try:
            from reportlab.lib.fonts import addMapping
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            for nome, arquivo in _FONTES.items():
                pdfmetrics.registerFont(TTFont(nome, str(PASTA_FONTES / arquivo)))
            for negrito, italico, nome in ((0, 0, "LiberationSans"), (1, 0, "LiberationSans-Bold"),
                                           (0, 1, "LiberationSans-Italic"), (1, 1, "LiberationSans-BoldItalic")):
                addMapping("LiberationSans", negrito, italico, nome)
            _REGISTRADAS.append(True)
        except Exception:                     # noqa: BLE001 (sem a fonte, o memorial sai na Helvetica)
            _REGISTRADAS.append(False)
    return ("LiberationSans", "LiberationSans-Bold") if _REGISTRADAS[0] else ("Helvetica", "Helvetica-Bold")


def _estilos():
    from reportlab.lib.colors import HexColor
    from reportlab.lib.enums import TA_JUSTIFY
    from reportlab.lib.styles import ParagraphStyle
    normal, negrito = fontes()
    base = ParagraphStyle("corpo", fontName=normal, fontSize=12, leading=16, alignment=TA_JUSTIFY,
                          textColor=HexColor(COR_TEXTO))
    return {
        "corpo": base,
        "celula": ParagraphStyle("celula", parent=base, fontSize=10, leading=12, alignment=1),
        "h1": ParagraphStyle("h1", parent=base, fontName=negrito, fontSize=14, leading=18, spaceBefore=12,
                             spaceAfter=6, alignment=0, keepWithNext=1),
        "h2": ParagraphStyle("h2", parent=base, fontName=negrito, fontSize=12, leading=16, spaceBefore=8,
                             spaceAfter=4, alignment=0, keepWithNext=1),
        "h3": ParagraphStyle("h3", parent=base, fontName=negrito, spaceBefore=4, alignment=0,
                             keepWithNext=1),
        "nota": ParagraphStyle("nota", parent=base, fontSize=10, leading=13, textColor=HexColor(COR_SECUNDARIA)),
        "capa": ParagraphStyle("capa", parent=base, fontName=negrito, fontSize=22, leading=28, alignment=0),
        "referencia": ParagraphStyle("referencia", parent=base, textColor=HexColor("#000000"), spaceAfter=14,
                                     alignment=0),
        "topo": ParagraphStyle("topo", parent=base, fontSize=10, leading=13, alignment=0,
                               textColor=HexColor(COR_SECUNDARIA)),
    }


# Helvetica (sem a fonte embutida) não tem estes glifos: troca pelo equivalente legível; a Liberation Sans só não tem
# o ⌀ e o ≅
_SEM_GLIFO = str.maketrans({"ℓ": "l", "⌀": "Ø", "Δ": "D"})
_SEM_GLIFO_LIBERATION = str.maketrans({"⌀": "Ø", "≅": "≈"})
# M.1 (28/11/2026): letras gregas e sinais de comparação do passo a passo na Symbol, uma das 14 fontes-base do PDF
# (sem embutir; o texto latino continua em Helvetica e legível nos testes)
_SIMBOLOS = set("αβγδεζηθικλμνξπρστυφχψωΓΘΛΞΠΣΦΨΩ≤≥→≠≈∞√")


def _e(texto) -> str:
    from xml.sax.saxutils import escape
    if fontes()[0] == "LiberationSans":                 # M.8: os símbolos na própria fonte embutida
        return escape(str(texto).translate(_SEM_GLIFO_LIBERATION))
    t = escape(str(texto).translate(_SEM_GLIFO))
    return "".join(f'<font face="Symbol">{c}</font>' if c in _SIMBOLOS else c for c in t)


def _tabela(colunas, linhas, est, larguras=None, total=None, esquerda=False, compacta=False):
    """`compacta` (RE.3): letra 8,5 e folga menor, para a tabela de dez colunas não quebrar palavra."""
    from reportlab.lib.colors import HexColor
    from reportlab.platypus import Paragraph, Table, TableStyle
    cel = est["celula"].clone("compacta", fontSize=8.5, leading=10.5) if compacta else est["celula"]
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
        *([("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)] if compacta else []),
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
        larguras = [largura * x for x in b.larguras] if getattr(b, "larguras", None) else None
        return [_tabela(b.colunas, b.linhas, est, larguras, total=b.total), Spacer(1, 6)]
    if isinstance(b, me.Verificacao):
        return [_verificacoes([b], est, largura), Spacer(1, 6)]
    if isinstance(b, me.Figura):
        return _figura(b, est)
    if isinstance(b, me.Desenho):
        return _desenho(b, est, largura)
    return []


ALTURA_DESENHO_MM = 200.0          # altura máxima do desenho da prancha numa página A4 do memorial


def escala_no_memorial(largura_mm: float, altura_mm: float, menor_texto_mm, escala_da_folha: int,
                       largura_pagina_mm: float, texto_minimo: float, altura_pagina_mm: float = ALTURA_DESENHO_MM) -> int:
    """U.15e: a escala 1:N do desenho da prancha no memorial. A da folha, se ele cabe na página; senão a regra da folha
    (`planta_folha.escala_do_corte`: o menor texto com pelo menos `texto_minimo` mm, a menor escala que cabe) e, se nem
    assim cabe, a menor escala da lista que cabe (o texto fica menor que o mínimo)."""
    from estructo.desenho import planta_folha as plf
    if escala_da_folha and largura_mm / escala_da_folha <= largura_pagina_mm + 1e-6 and \
            altura_mm / escala_da_folha <= altura_pagina_mm + 1e-6:
        return int(escala_da_folha)
    n, cabe = plf.escala_do_corte(largura_mm, altura_mm, largura_pagina_mm, altura_pagina_mm, menor_texto_mm,
                                  texto_minimo)
    return n if cabe else plf.escala_que_cabe(largura_mm, altura_mm, largura_pagina_mm, altura_pagina_mm)


def _desenho(b, est, largura) -> list:
    """U.15e: o desenho da prancha (o corte esquemático) com o desenho do PDF da folha (`saida_folha`), na escala da
    folha quando cabe; a legenda diz a escala."""
    from estructo.desenho.caixa_ezdxf import bbox
    from reportlab.platypus import Flowable, Paragraph, Spacer

    from estructo.desenho import planta_folha as plf
    from estructo.desenho import saida_folha as sf
    if not b.dxf:
        return []
    dxf = plf.dxf_do_texto(b.dxf)
    caixa = bbox.extents(dxf.modelspace(), fast=True)
    if not caixa.has_data:
        return []
    n = escala_no_memorial(caixa.size.x, caixa.size.y, plf.menor_texto_mm(dxf), b.escala, largura / MM,
                           b.texto_minimo)
    w, h = sf.no_papel(dxf, n)
    criterios = est.get("criterios_pranchas")

    class _Dxf(Flowable):
        def wrap(self, *_a):
            return w * MM, h * MM

        def draw(self):
            sf.desenhar_no_canvas(self.canv, dxf, criterios)

    f = _Dxf()
    f.hAlign = "CENTER"
    return [Spacer(1, 4), f, Paragraph(f"<i>{_e(b.legenda)}, escala 1:{n}</i>",
                                       est["nota"].clone("legenda", alignment=1)), Spacer(1, 6)]


def _figura(f, est) -> list:
    """A figura com a legenda sempre na mesma folha (`_partes_da_figura`)."""
    from reportlab.platypus import KeepTogether, Spacer
    partes = _partes_da_figura(f, est)
    return [KeepTogether(partes), Spacer(1, 6)] if partes else []


def _partes_da_figura(f, est) -> list:
    """U.15r: a figura em escala, com o lado maior em `largura_mm`, centrada; contornos e estribo em traço fino, barras
    cheias, cotas na fonte do memorial; monocromática (padrão da família). A legenda vai embaixo, em itálico."""
    from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, String
    from reportlab.lib.colors import black, white
    from reportlab.platypus import Paragraph, Spacer
    pts = [p for pol in f.poligonos for p in pol] + [(c[0], c[1]) for c in f.circulos] + \
        [(l[0], l[1]) for l in f.linhas] + [(l[2], l[3]) for l in f.linhas]
    if not pts:
        return []
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    escala = f.largura_mm * MM / max(x1 - x0, y1 - y0, 1e-9)
    folga = 16.0                                     # espaço das cotas
    w, h = (x1 - x0) * escala + 2 * folga, (y1 - y0) * escala + 2 * folga
    fonte = fontes()[0]

    def xy(x, y):
        return folga + (x - x0) * escala, folga + (y - y0) * escala

    d = Drawing(w, h)
    for k, pol in enumerate(f.poligonos):
        d.add(Polygon([v for p in pol for v in xy(*p)], strokeColor=black, strokeWidth=0.8,
                      fillColor=None if k == 0 else white))
    for a, b, c, e in f.linhas:
        d.add(Line(*xy(a, b), *xy(c, e), strokeColor=black, strokeWidth=0.4))
    for x, y, r, cheio in f.circulos:
        d.add(Circle(*xy(x, y), max(r * escala, 1.2), strokeColor=black, strokeWidth=0.4,
                     fillColor=black if cheio else None))
    for t in f.textos:          # (x, y, texto[, «abaixo»/«acima»/«direita»]); sem a âncora: cota embaixo (y no
        x, y, texto = t[:3]     # mínimo) ou à direita
        px, py = xy(x, y)
        ancora = t[3] if len(t) > 3 else ("abaixo" if abs(y - y0) < 1e-9 else "direita")
        if ancora == "abaixo":
            d.add(String(px, py - 11, texto, fontName=fonte, fontSize=8, textAnchor="middle"))
        elif ancora == "acima":
            d.add(String(px, py + 4, texto, fontName=fonte, fontSize=8, textAnchor="middle"))
        else:
            d.add(String(px + 4, py - 3, texto, fontName=fonte, fontSize=8, textAnchor="start"))
    d.hAlign = "CENTER"
    return [Spacer(1, 4), d, Paragraph(f"<i>{_e(f.legenda)}</i>", est["nota"].clone("legenda", alignment=1))]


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
        nome = v.nome + (f" ({mx.combinacoes_curtas(v.combinacao)})" if v.combinacao and v.combinacao not in v.nome else "")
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


def _verificacoes_curtas(vs, est, largura):
    """Intermediário: «Verificação | Cálculo | Situação» (a condição com símbolos sai só no passo que não atende,
    junto da conta; o item da norma fica sob o nome)."""
    from reportlab.lib.colors import HexColor
    from reportlab.platypus import Paragraph, Table, TableStyle
    cel = est["celula"].clone("passo_curto", alignment=0, fontSize=9, leading=11)
    cab = est["celula"].clone("passo_curto_cab", fontSize=9, leading=11)
    dados = [[Paragraph(f"<b>{t}</b>", cab) for t in ("Verificação", "Cálculo", "Situação")]]
    estilo = [("BACKGROUND", (0, 0), (-1, 0), HexColor(COR_CABECALHO)),
              ("LINEBELOW", (0, 0), (-1, 0), 0.6, HexColor(COR_SECUNDARIA)),
              ("LINEBELOW", (0, 1), (-1, -1), 0.5, HexColor(COR_FIO)),
              ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]
    for k, v in enumerate(vs, 1):
        falha = v.situacao == me.NAO_ATENDE
        b0, b1 = ("<b>", "</b>") if falha else ("", "")
        nome = v.nome + (f" ({mx.combinacoes_curtas(v.combinacao)})" if v.combinacao and v.combinacao not in v.nome else "")
        ref = me.limpar(v.referencia)
        conta = _e(_calculo(v)) + (f"<br/>Condição: {_e(v.expressao)}" if falha and v.expressao else "")
        dados.append([Paragraph(f"{b0}{_e(nome)}{b1}" + (f"<br/><font size=7>{_e(ref)}</font>" if ref else ""), cel),
                      Paragraph(f"{b0}{conta}{b1}", cel), Paragraph(f"<b>{_e(v.situacao)}</b>", cel)])
        if falha:
            estilo += [("BACKGROUND", (0, k), (-1, k), HexColor(COR_CABECALHO)),
                       ("BOX", (0, k), (-1, k), 1.2, HexColor(COR_TEXTO))]
    t = Table(dados, colWidths=[largura * 0.32, largura * 0.52, largura * 0.16], repeatRows=1)
    t.setStyle(TableStyle(estilo))
    return t


def _enxuto(blocos) -> list:
    """Intermediário: sem os blocos marcados só para o Completo, sem os passos de pouco peso que atendem
    (`Verificacao.detalhe`) e com as disposições construtivas que atendem numa linha só (com os itens da norma)."""
    saida, construtivas = [], []
    for b in blocos:
        if getattr(b, "completo", False):
            continue
        if isinstance(b, me.Verificacao) and b.situacao == me.ATENDE:
            if b.detalhe:
                continue
            if b.construtiva:
                construtivas.append(b)
                continue
        saida.append(b)
    if construtivas:
        itens = []
        for v in construtivas:
            r = me.limpar(v.referencia).replace("NBR 6118:2023", "").strip(" ,")
            if r and r not in itens:
                itens.append(r)
        nomes = "; ".join(dict.fromkeys(v.nome.lower() for v in construtivas))
        saida.append(me.Verificacao("Disposições construtivas", None, None, "", "NBR 6118:2023 " + ", ".join(itens),
                                    me.ATENDE, calculo=f"atendem: {nomes}", construtiva=True))
    return saida


def _blocos_da_secao(blocos, est, largura, nivel: str = COMPLETO) -> list:
    """Os blocos de uma seção, com as verificações seguidas numa tabela só. No Intermediário, os blocos já vêm enxutos
    (`_secoes_do_elemento`)."""
    from reportlab.platypus import Spacer
    tabela = _verificacoes_curtas if nivel == INTERMEDIARIO else _verificacoes
    saida, junto = [], []
    diagramas = [b for b in blocos if _diagrama(b)]
    if nivel == INTERMEDIARIO and len(diagramas) > 1:          # RE.3: momentos e cortantes lado a lado
        k = next(i for i, b in enumerate(blocos) if _diagrama(b))
        blocos = [*blocos[:k], [_meia_largura(b) for b in diagramas], *[b for b in blocos[k:] if not _diagrama(b)]]
    for b in list(blocos) + [None]:
        if isinstance(b, me.Verificacao):
            junto.append(b)
            continue
        if junto:
            saida += [tabela(junto, est, largura), Spacer(1, 6)]
            junto = []
        if isinstance(b, list):
            saida += [*_figuras_lado_a_lado(b, est, largura), Spacer(1, 6)]
        elif b is not None:
            saida += _bloco(b, est, largura)
    return saida


def _sufixo(titulo: str) -> str:
    """«Térreo: dimensões mínimas (13.2.3)» → «dimensões mínimas (13.2.3)»."""
    return titulo.split(": ", 1)[1] if ": " in titulo else titulo


def _pior(sec) -> str:
    vs = [b for b in sec.blocos if isinstance(b, me.Verificacao)]
    return max((v.situacao for v in vs), key=me.SITUACOES.index, default="—") if vs else "—"


def _figuras_lado_a_lado(figuras: list, est, largura) -> list:
    """RE.1: as seções dos lances em duas por linha, na mesma escala de antes."""
    from reportlab.platypus import Table, TableStyle
    pares = [figuras[k:k + 2] for k in range(0, len(figuras), 2)]
    if len(figuras) < 2 or any(f.largura_mm > 70 for f in figuras):
        return [x for f in figuras for x in _figura(f, est)]
    t = Table([[_partes_da_figura(f, est) for f in par] + [""] * (2 - len(par)) for par in pares], colWidths=[largura / 2] * 2)
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    return [t]


def _diagrama(b) -> bool:
    """A envoltória ao longo do eixo (só linhas), sem contorno nem barras: a altura dela não está em escala com o vão."""
    return isinstance(b, me.Figura) and not b.poligonos and not b.circulos


LARGURA_SECAO_MM = 45.0             # RE.3: o lado maior da seção do lance (60 no Completo)
LARGURA_DIAGRAMA_MM = 70.0          # RE.3: a envoltória com outra ao lado
ALTURA_DIAGRAMA = 1.5               # as ordenadas em relação às da figura de largura inteira, para a curva não achatar


def _meia_largura(f) -> me.Figura:
    k = ALTURA_DIAGRAMA
    return replace(f, largura_mm=LARGURA_DIAGRAMA_MM, linhas=[[a, b * k, c, d * k] for a, b, c, d in f.linhas],
                   textos=[[t[0], t[1] * k, *t[2:]] for t in f.textos])


def _so_construtiva(blocos) -> bool:
    """RE.3: seção com o texto do critério e só disposições construtivas que atendem: cabe numa linha."""
    vs = [b for b in blocos if isinstance(b, me.Verificacao)]
    return (len(vs) == 1 and vs[0].construtiva and vs[0].situacao == me.ATENDE and bool(vs[0].calculo) and len(blocos) > 1
            and all(isinstance(b, (me.Verificacao, me.Paragrafo)) for b in blocos))


def _linha_construtiva(numero: str, sec, blocos, iguais: list[str]) -> str:
    textos = [b.texto.rstrip(". ") for b in blocos if isinstance(b, me.Paragrafo)]
    v = next(b for b in blocos if isinstance(b, me.Verificacao))
    conta = v.calculo.removeprefix("atendem: ")
    conta = conta[:1].upper() + conta[1:]
    itens = f"{numero} e {iguais[0]}" if len(iguais) == 1 else (
        f"{numero}, {', '.join(iguais[:-1])} e {iguais[-1]}" if iguais else numero)
    titulo = _sufixo(sec.titulo) if iguais else sec.titulo
    return f"<b>{_e(itens)} {_e(titulo[:1].upper() + titulo[1:] if iguais else titulo)}:</b> {_e('; '.join(textos))}. {_e(conta)}: <b>{v.situacao}</b>."


def _uma_verificacao(blocos) -> bool:
    """Seção que, enxuta, ficou só com uma verificação: junta-se às vizinhas numa tabela (RE.1)."""
    return len(blocos) == 1 and isinstance(blocos[0], me.Verificacao)


def _conta_enxuta(v, notas, numero: str) -> str:
    """A conta do passo que atende com as notas repetidas trocadas pelo item; o que não atende ou não foi verificado sai
    inteiro."""
    texto = v.calculo or v.observacao
    return notas.conta(texto, numero) if v.situacao == me.ATENDE else texto


def _secoes_do_elemento(m, prefixo: str, nivel: str, escolhidas, est, largura, notas=None) -> list:
    """A memória de um elemento no nível pedido. A numeração conta todas as seções da memória (as que o nível ou os
    critérios escondem também), para o número do passo que não atende ser o mesmo em qualquer nível.

    Intermediário: seção igual a uma anterior do mesmo elemento (ex.: as dimensões mínimas de lances com a mesma
    seção) vira uma linha no fim do elemento, «4.1.10 e 4.1.18 (…): iguais a 4.1.2»; as seções com `resumo` de mesmas colunas (dados dos lances, flexão e flecha das vigas)
    viram uma tabela no lugar da primeira delas; o texto explicativo que se repete sai só na primeira vez.
    RE.1 (24/12/2026): a mesma verificação em várias combinações sai na que governa; as seções seguidas com uma
    verificação só ficam numa tabela, com o número do item em cada linha; o critério ou a nota já escritos em outro
    elemento (`notas`, do documento) viram «ver 4.1.6».
    RE.3: dados e esbeltez dos lances numa tabela; a seção só de disposições construtivas que atendem numa linha, com os
    itens iguais a ela."""
    from reportlab.platypus import CondPageBreak, Paragraph, Spacer
    notas = notas if notas is not None else mx.NotasDoDocumento()
    numeradas = [(f"{prefixo}.{k}", sec) for k, sec in enumerate(m.secoes, 1)
                 if escolhidas is None or sec.titulo in escolhidas or _passo_a_passo(sec)]
    if nivel != INTERMEDIARIO:
        saida: list = []
        for numero, sec in numeradas:
            saida.append(Paragraph(f"{numero} {_e(sec.titulo)}", est["h3"]))
            saida += _blocos_da_secao(sec.blocos, est, largura, nivel)
        return saida
    numeradas = [(n, s) for n, s in numeradas if not s.completo]
    grupos: dict[tuple, list] = {}
    for numero, sec in numeradas:
        if sec.resumo:
            grupos.setdefault(tuple(sec.resumo[0]), []).append((numero, sec))
    chaves = list(grupos)
    juntas: dict[tuple, tuple] = {}            # RE.3: colunas do primeiro grupo → (o segundo grupo, a tabela dos dois)
    if len(chaves) > 1 and (unida := mx.juntar_colunas(grupos[chaves[0]], grupos[chaves[1]])):
        juntas[chaves[0]] = (grupos[chaves[1]], unida)
    absorvidos = {n for g, _u in juntas.values() for n, _s in g}
    saida = []
    construtivas: list[tuple[str, me.Secao, list]] = []
    vistos: dict[str, str] = {}
    iguais: dict[str, list[str]] = {}          # item que se repete → os itens iguais a ele
    combinacoes = {c for v in m.verificacoes() for c in mx.nomes_das_combinacoes(v.combinacao)}
    textos: set[str] = set()
    comuns: list[str] = []                     # itens de outro elemento com os critérios de cálculo deste
    soltas: list[tuple[str, me.Secao, me.Verificacao]] = []

    def fechar_soltas():
        if not soltas:
            return
        titulo = (_e(f"{soltas[0][0]} {soltas[0][1].titulo}") if len(soltas) == 1 else
                  _e(f"{_faixa([n for n, _s, _v in soltas])} Verificações"))
        vs = [v if len(soltas) == 1 else replace(v, nome=f"{n} {v.nome}") for n, _s, v in soltas]
        # a tabela longa começa na folha em que está (título e primeiras linhas juntos), sem empurrar tudo para a outra
        saida.extend([CondPageBreak(40 * MM), Paragraph(titulo, est["h3"].clone("h3_solto", keepWithNext=0)), _verificacoes_curtas(vs, est, largura), Spacer(1, 6)])
        soltas.clear()

    for numero, sec in numeradas:
        if sec.resumo:
            if any(not v.construtiva for _n, _s, v in soltas):      # as construtivas esperam as outras do elemento
                fechar_soltas()
            grupo = grupos[tuple(sec.resumo[0])]
            if grupo[0][0] == numero:
                if numero in absorvidos:
                    continue
                saida += _tabela_do_grupo(grupo, est, largura, juntas.get(tuple(sec.resumo[0])))
                # U.15r: as figuras das seções do grupo (ex.: a seção de cada lance), cada desenho diferente uma vez
                # com os lances (o começo do título da seção) que têm aquele desenho
                figuras: dict[str, tuple[me.Figura, list[str]]] = {}
                for _n, s in grupo:
                    for b in s.blocos:
                        if isinstance(b, me.Figura):
                            _f, quais = figuras.setdefault(repr((b.poligonos, b.circulos, b.linhas)), (b, []))
                            quais.append(s.titulo.split(": ", 1)[0])
                desenhos = []
                for b, quais in figuras.values():
                    rot = quais[0] if len(quais) == 1 else ", ".join(quais[:-1]) + f" e {quais[-1]}"
                    desenhos.append(replace(b, largura_mm=min(b.largura_mm, LARGURA_SECAO_MM), legenda=f"{b.legenda}; {'lance' if len(quais) == 1 else 'lances'} {rot}"))
                saida += _figuras_lado_a_lado(desenhos, est, largura)
            continue
        assinatura = _sufixo(sec.titulo) + repr(sec.blocos)
        if assinatura in vistos:
            iguais.setdefault(vistos[assinatura], []).append(numero)
            continue
        vistos[assinatura] = numero
        blocos = []
        for b in sec.blocos:                # o texto explicativo que se repete de lance a lance sai só na 1ª vez
            onde = None
            if isinstance(b, me.Paragrafo) and not b.completo:
                if b.texto in textos:
                    continue
                textos.add(b.texto)
                if sec is not m.secoes[0]:              # os dados do elemento saem sempre
                    onde = notas.criterio(b.texto, numero)
            elif isinstance(b, me.ChaveValor) and sec is not m.secoes[0]:
                onde = notas.item(repr(b.pares), numero)
            if onde is not None:
                if not onde.startswith(f"{prefixo}.") and onde not in comuns:
                    comuns.append(onde)
                continue
            blocos.append(b)
        blocos = [replace(b, combinacao=mx.combinacoes_curtas(b.combinacao, combinacoes)) if isinstance(b, me.Verificacao)
                  else b for b in mx.so_a_que_governa(_enxuto(blocos),
                                                      lambda v, n=numero: _conta_enxuta(v, notas, n))]
        if _so_construtiva(blocos):
            construtivas.append((numero, sec, blocos))
            continue
        if _uma_verificacao(blocos):
            soltas.append((numero, sec, blocos[0]))
            continue
        fechar_soltas()
        if not blocos:                      # tudo o que a seção tinha está em outro item ou só no Completo
            continue
        saida.append(Paragraph(f"{numero} {_e(sec.titulo)}", est["h3"]))
        saida += _blocos_da_secao(blocos, est, largura, nivel)
    fechar_soltas()
    if construtivas:
        saida.append(Spacer(1, 4))
        saida += [Paragraph(_linha_construtiva(n, s, bs, iguais.pop(n, [])), est["nota"]) for n, s, bs in construtivas]
    if comuns:
        saida.append(Paragraph(f"Critérios de cálculo: ver {', '.join(comuns)}.", est["nota"]))
    titulos = dict(numeradas)
    for alvo, numeros in iguais.items():       # uma linha por passo repetido, no fim do elemento
        lista = numeros[0] if len(numeros) == 1 else ", ".join(numeros[:-1]) + f" e {numeros[-1]}"
        verbo = "igual" if len(numeros) == 1 else "iguais"
        saida.append(Paragraph(f"{lista} ({_e(_sufixo(titulos[alvo].titulo))}, demais lances): {verbo} a {alvo}.",
                               est["corpo"]))
    return saida


def _faixa(numeros: list[str]) -> str:
    """«4.1.2 a 4.1.4» quando seguidos; senão «4.1.1, 4.1.9 e 4.1.17»."""
    finais = [int(n.rsplit(".", 1)[1]) for n in numeros]
    if len(numeros) == 1:
        return numeros[0]
    if finais == list(range(finais[0], finais[0] + len(finais))):
        return f"{numeros[0]} a {numeros[-1]}"
    if len(numeros) == 2:
        return f"{numeros[0]} e {numeros[1]}"
    return f"{numeros[0]} … {numeros[-1]}"          # os números de cada linha estão na coluna «Item»


def _larguras(cabecalho, linhas, largura, corpo: float = 10, folga: float = 13) -> list[float]:
    """Larguras pelas palavras mais longas de cada coluna (um número ou «ATENDE» não quebra); a sobra vai para as
    colunas de texto (as de mais de 14 caracteres)."""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    normal, negrito = fontes()
    natural = []
    for j, c in enumerate(cabecalho):
        textos = [str(c), *[str(lin[j]) for lin in linhas]]
        palavra = max(stringWidth(w, negrito if k == 0 else normal, corpo) for k, t in enumerate(textos)
                      for w in t.split() or [""])
        frase = max((len(str(lin[j])) for lin in linhas), default=0)          # só o conteúdo, sem o cabeçalho
        curta = (max((stringWidth(str(lin[j]), normal, corpo) for lin in linhas), default=0)
                 if frase <= 14 else 0)                                     # «-1,00 a 0,00» numa linha só
        natural.append((max(palavra, curta, 24) + folga, frase))
    minimos = [n for n, _f in natural]
    sobra = largura - sum(minimos)
    if sobra <= 0:
        return [largura * n / sum(minimos) for n in minimos]
    longas = [f if f > 14 else 0 for _n, f in natural] if any(f > 14 for _n, f in natural) else [1] * len(natural)
    return [n + sobra * peso / sum(longas) for n, peso in zip(minimos, longas, strict=True)]


def _tabela_do_grupo(grupo, est, largura, junta=None) -> list:
    """Seções com `resumo` de mesmas colunas (dados dos lances, flexão e flecha das vigas) numa tabela, com o item na
    primeira coluna; os passos delas que não atendem abrem embaixo com a conta. `junta`: (outro grupo, colunas dos dois), RE.3."""
    from reportlab.platypus import Paragraph, Spacer
    cols = grupo[0][1].resumo[0]
    resumo = grupo[0][1].resumo
    titulo = resumo[2] if len(resumo) > 2 else _sufixo(grupo[0][1].titulo)
    if junta:
        outro, (colunas, valores, notas) = junta
        titulo += f"; {_sufixo(outro[0][1].titulo)}"
        cabecalho = ["Item", *colunas]
        linhas = [[n, *v] for (n, _s), v in zip(grupo, valores, strict=True)]
        avisos = mx.juntar_por_texto((n, b.texto) for n, s in (*grupo, *outro) for b in s.blocos
                                     if isinstance(b, me.Aviso) and not b.completo)
        return [Paragraph(f"{_faixa([n for n, _s in grupo])} {_e(titulo[:1].upper() + titulo[1:])}", est["h3"]),
                _tabela(cabecalho, linhas, est, _larguras(cabecalho, linhas, largura, 8.5, 7), compacta=True),
                Paragraph(_e(f"{_faixa([n for n, _s in outro])} ({_sufixo(outro[0][1].titulo)}): "
                             + "; ".join(["na mesma tabela", *notas]) + "."), est["nota"]),
                *[Paragraph(f"<b>Aviso ({', '.join(quais)}):</b> {_e(t)}", est["nota"]) for quais, t in avisos], Spacer(1, 6)]
    saida = [Paragraph(f"{_faixa([n for n, _s in grupo])} {_e(titulo[:1].upper() + titulo[1:])}", est["h3"])]
    tem_verif = any(isinstance(b, me.Verificacao) for _n, s in grupo for b in s.blocos)
    linhas = [[n, *sec.resumo[1], *([_pior(sec)] if tem_verif else [])] for n, sec in grupo]
    cabecalho = ["Item", *cols, *(["Situação"] if tem_verif else [])]
    saida += [_tabela(cabecalho, linhas, est, _larguras(cabecalho, linhas, largura)), Spacer(1, 6)]
    falhas = [me.Verificacao(**{**v.__dict__, "nome": f"{n} {v.nome}"}) for n, sec in grupo
              for v in sec.blocos if isinstance(v, me.Verificacao) and v.situacao == me.NAO_ATENDE]
    if falhas:
        saida += [_verificacoes_curtas(falhas, est, largura), Spacer(1, 6)]
    extras = [(n, s.resumo_extra) for n, s in grupo if s.resumo_extra]
    if extras:
        cabecalho = ["Item", *extras[0][1][1]]
        linhas = [[n, *x[2]] for n, x in extras]
        saida += [Paragraph(_e(f"{_faixa([n for n, _x in extras])} {extras[0][1][0].capitalize()}"), est["h3"]),
                  _tabela(cabecalho, linhas, est, _larguras(cabecalho, linhas, largura)), Spacer(1, 6)]
    avisos = mx.juntar_por_texto((n, b.texto) for n, s in grupo for b in s.blocos
                                 if isinstance(b, me.Aviso) and not b.completo)
    saida += [Paragraph(f"<b>Aviso ({', '.join(quais)}):</b> {_e(t)}", est["nota"]) for quais, t in avisos]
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
        c.setFont(fontes()[0], 8)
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
    if nivel_valido(nivel) != BASICO:
        titulos.append("Memória por elemento")
    return titulos + ["Conclusão condicionada e pendências", "Observações e referências"]


def gerar_pdf(projeto, edificio, folha, memorias, caminho, nivel: str = RESUMIDO, agrupamento: str = POR_TIPO,
              secoes=None, avisos=(), estabilidade=None, corte=None) -> None:
    """Grava o memorial em `caminho`. `folha`: o item «Memorial de cálculo» da lista de emissão (título, código e
    revisões, já com a revisão desta emissão); `secoes`: as seções do detalhado (None = todas); `corte`: o DXF do corte
    esquemático da tela (U.15e; None = o guardado no edifício).

    P.9c (ordem do `PADRAO-MEMORIAL-PDF`, seção 6): capa; sumário; objeto (M.2: introdução do escritório ou gerada
    do modelo); síntese com a conclusão condicionada; dados de entrada e premissas do edifício, uma vez, na ordem da
    referência do escritório (M.2, D-267: `aplicacoes.memorial_descritivo.secoes_descritivas`); no detalhado, a memória por elemento; conclusão e pendências para
    liberação com a assinatura; observações e referências em folha nova."""
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

    from estructo.aplicacoes import memorial_descritivo as md
    from estructo.aplicacoes import memorias as mm
    from estructo.desenho import carimbo as cb
    nivel = nivel_valido(nivel)
    est = _estilos()
    est["criterios_pranchas"] = getattr(projeto, "criterios_pranchas", None)     # U.15e: o corte como na folha
    dados = cb.dados_do_carimbo(projeto, edificio, folha)
    e, d, s, i = (v * MM for v in MARGENS)
    largura = A4[0] - e - d
    cabecalho = f"ESTRUTURAS | MEMORIAL DE CÁLCULO | {edificio.nome}".upper()
    rev = f"{folha.revisao:02d}" if folha.revisao >= 0 else "--"          # memorial por seleção: fora da lista
    rodape = f"{dados['codigo']} · Rev. {rev} · {folha.data_emissao or me.NAO_INFORMADO}"
    titulos = _numeradas(nivel)
    num = {t: f"{k + 1}. {t}" for k, t in enumerate(titulos)}
    titulos.append(ANEXO_AUDITORIA)                   # U.15r3: o anexo vai no sumário, sem número de seção
    num[ANEXO_AUDITORIA] = ANEXO_AUDITORIA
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
                   *[Paragraph(_e(t), est["corpo"]) for t in md.introducao(projeto, edificio).split("\n") if t.strip()],
                   Paragraph(f"Escopo: {len(memorias)} elemento(s) detalhado(s), agrupados {agrupamento.lower()}. "
                             "Os dados de entrada e as premissas vêm uma vez para o edifício todo; a memória de cada "
                             "elemento é a que o motor do programa entrega, passo a passo.", est["corpo"]),
                   h1("Síntese dos resultados e condições de uso")]
    numero_memoria = (str(titulos.index("Memória por elemento") + 1) if "Memória por elemento" in titulos
                      else None)
    for nome, ms in grupos_:
        corpo.append(Paragraph(_e(nome), est["h2"]))
        r = me.sintese(ms)
        corpo += [_tabela(r.colunas, r.linhas, est, [largura * f for f in (0.22, 0.17, 0.31, 0.09, 0.21)]),
                  Spacer(1, 6)]
    if not memorias:
        corpo.append(Paragraph("Nenhum elemento detalhado no edifício.", est["corpo"]))
    falhas = falhas_com_numero(grupos_, numero_memoria)
    if falhas:
        corpo.append(Paragraph("Passos que não atendem", est["h2"]))
        corpo += [Paragraph(f"• {_e(x)}", est["corpo"]) for x in falhas]
    # a conclusão sai uma vez, na seção dela (níveis do memorial, 28/11/2026: era repetida aqui)
    corpo.append(Paragraph(f"<b>{rotulo}</b> Ver {_e(num['Conclusão condicionada e pendências'])}.", est["corpo"]))
    corpo.append(h1("Dados de entrada e premissas"))
    k = titulos.index("Dados de entrada e premissas") + 1
    for j, sec in enumerate(md.secoes_descritivas(projeto, edificio, estabilidade, corte), 1):
        corpo.append(Paragraph(f"{k}.{j} {_e(sec.titulo)}", est["h2"]))
        for b in sec.blocos:
            corpo += _bloco(b, est, largura)
    if nivel != BASICO:
        corpo.append(h1("Memória por elemento"))
        escolhidas = set(secoes) if secoes is not None else None
        notas = mx.NotasDoDocumento()
        n_el = 0                         # (não usar «i»: é a margem inferior, lida no montar)
        hipoteses_vistas: dict[str, str] = {}
        for nome, ms in grupos_:
            # RE.3: os dados iguais em todos os elementos do tipo saem uma vez (no Completo, em cada elemento)
            com_dados = nivel != COMPLETO and (escolhidas is None or all(
                m.secoes[0].titulo in escolhidas or _passo_a_passo(m.secoes[0]) for m in ms if m.secoes))
            tabelas_comuns, ms = mx.dados_comuns(ms) if com_dados else ({}, ms)
            for j_el, m in enumerate(ms):
                n_el += 1
                if j_el in tabelas_comuns:
                    titulo_comuns, pares = tabelas_comuns[j_el]
                    corpo += [Paragraph(_e(titulo_comuns), est["h2"]),
                              *_bloco(me.ChaveValor(pares), est, largura)]
                corpo.append(Paragraph(f"{numero_memoria}.{n_el} {_e(m.elemento)} — {m.situacao}", est["h2"]))
                # M.1: a numeração conta todas as seções, mesmo as que os critérios ou o nível escondem, para o número
                # do passo que não atende (síntese e pendências) ser o mesmo em qualquer seleção e nível
                corpo += _secoes_do_elemento(m, f"{numero_memoria}.{n_el}", nivel, escolhidas, est, largura, notas)
                proprias = [*m.hipoteses, *m.pendencias]
                if nivel != COMPLETO:              # RE.1: o motivo já escrito na verificação não se repete embaixo
                    motivos = {v.observacao for v in m.verificacoes() if v.situacao == me.NAO_VERIFICADO and v.observacao}
                    proprias = [x for x in proprias if not any(x.endswith(t) for t in motivos)]
                if (escolhidas is None or "Hipóteses e pendências" in escolhidas) and proprias:
                    if nivel != COMPLETO:
                        proprias = mx.hipoteses_uma_vez(proprias, m.elemento, f"{numero_memoria}.{n_el}", hipoteses_vistas)
                    corpo.append(Paragraph("<b>Hipóteses e pendências</b>", est["corpo"].clone("hip", keepWithNext=1)))
                    corpo += [Paragraph(f"• {_e(x)}", est["corpo"]) for x in proprias]
    corpo += [h1("Conclusão condicionada e pendências"),
              Paragraph(f"<b>{rotulo}</b> {_e(texto_conclusao)}", est["corpo"]),
              Paragraph("Pendências para liberação", est["h2"])]
    # RE.1: os passos que não atendem saem uma vez, na síntese; a pendência igual em vários elementos, numa linha
    n_sintese = titulos.index("Síntese dos resultados e condições de uso") + 1
    listadas = ([f"{'O passo que não atende, listado' if len(falhas) == 1 else f'Os {len(falhas)} passos que não atendem, listados'}"
                   f" no item {n_sintese}."] if falhas else []) + mx.pendencias_juntas(pendencias, [m.elemento for m in memorias])
    pendencias = [f"Não atende: {x}" for x in falhas] + list(pendencias) if nivel == COMPLETO else listadas
    corpo += [Paragraph(f"• {_e(x)}", est["corpo"]) for x in pendencias or ["Nenhuma."]]
    autores = dados["autores"]
    corpo += [Spacer(1, 40), _assinatura(autores, est, largura), Spacer(1, 24),
              h1("Observações e referências")]
    # as normas estão em «Dados de entrada e premissas» (níveis do memorial, 28/11/2026: eram listadas duas vezes)
    corpo += [Paragraph(f"Normas de referência: ver {k}.2. Documento gerado pelo Estructo a partir do modelo do "
                        f"edifício, no nível {_e(nivel.lower())} de informação; um elemento sem verificação calculada "
                        "aparece como NÃO VERIFICADO.", est["corpo"])]
    importados = importados_do_tqs(memorias)
    if importados:                     # T.9 (R16): a origem «importado do TQS» também nas observações
        corpo.append(Paragraph("Armaduras importadas do TQS: " + _e(", ".join(importados)) + ". O detalhamento "
                               "destes elementos é o do TQS, sem dimensionamento nem verificação do Estructo; a "
                               "responsabilidade pela armadura é do projetista.", est["corpo"]))
    corpo += [PageBreak(), h1(ANEXO_AUDITORIA)]
    from estructo.conferencia import secoes_do_memorial as conferencia_do_projeto    # FR.1 (D-1060)
    for j, sec in enumerate(mm.auditoria_do_memorial(getattr(edificio, "processamento", None), memorias)
                            + conferencia_do_projeto(projeto, edificio, enxuto=nivel != COMPLETO), 1):
        corpo.append(Paragraph(f"A.{j} {_e(sec.titulo)}", est["h2"]))
        for b in sec.blocos:
            corpo += _bloco(b, est, largura)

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


def importados_do_tqs(memorias) -> list[str]:
    """T.9: os elementos cuja memória tem a pendência de armadura importada do TQS (`tqs.forma_importada`)."""
    return [m.elemento for m in memorias if any(p.startswith("armadura importada do TQS") for p in m.pendencias)]


def _assinatura(autores: str, est, largura):
    """`PADRAO-MEMORIAL-PDF`, seção 8: linha de 90 mm e, centralizados, o responsável e o registro."""
    from reportlab.platypus import KeepTogether, Paragraph, Table, TableStyle
    centro = est["celula"].clone("assinatura", fontSize=10, leading=13)
    nome = (f"<b>{_e(autores)}</b>" if autores else "Responsável técnico: não informado")
    t = Table([[Paragraph(nome, centro)], [Paragraph("Responsável técnico", centro)],
               [Paragraph("Registro profissional: não informado", centro)]], colWidths=[90 * MM])
    t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.6, "#222222")]))
    t.hAlign = "CENTER"
    return KeepTogether(t)
