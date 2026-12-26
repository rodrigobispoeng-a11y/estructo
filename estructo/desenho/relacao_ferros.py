"""Tabela de ferros, resumo de aço e conferência tirados dos ferros do documento (P.3g1). Sem Qt.

O documento é a fonte: a tabela e o resumo não guardam nada, saem de novo dos ferros a cada pedido, então ficam sempre
iguais ao desenho (ROADMAP P.3g). Os ferros com a mesma marca formam uma posição; a quantidade é a soma (a faixa conta
pela `distribuicao`), o comprimento é o da chamada, pelas medidas externas em cm inteiros (D-139). Tabela e resumo
seguem `docs/desenho/PADRAO-DESENHO-ARMACAO.md` 7.1 e 7.2 pelo módulo `ferros` (F.3); o desenho deles é o do modelo
do escritório, no módulo único `tabela_aco` (pedido do Eng. Rodrigo de 14/11/2026, para todos os elementos).

Conferência contínua: cada aviso aponta os objetos do documento.
- MARCA-DIVERGENTE: ferros diferentes com a mesma marca. Hipótese (D-146): o resumo de aço soma ferro a ferro, cada
  um na sua bitola e no seu aço (o peso é o do desenho); a linha da tabela é a do ferro de maior massa por barra, com a
  quantidade da marca toda.
- ESPACAMENTO-DIVERGENTE: a mesma marca com faixas de espaçamentos diferentes (a chave da D-144 não olha a faixa).
- MESMA-FORMA: o mesmo ferro (critério da renumeração, D-144) com marcas diferentes; o Renumerar resolve.
- ESTRIBO-SEM-GANCHOS: estribo fechado sem os ganchos do item 9.4.6.1 da NBR 6118 no eixo (D-143).
- BARRA: o que `barra.verificar` acusa (pino abaixo do mínimo dos itens 9.4.2.3 e 9.4.6.1, trecho curto para a dobra).
- INVALIDO: ferro que não forma barra; fica fora da tabela.
"""
from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass, field

from estructo.desenho import barra as br
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import ferros as fe


@dataclass(frozen=True)
class Aviso:
    codigo: str
    mensagem: str
    ids: tuple                    # objetos do documento


@dataclass
class DesenhoTabela:
    linhas: list                  # dt.Primitiva "Linha": a grade
    textos: list                  # elementos.DesenhoPlanta "Texto" em Romans; o ponto é o meio da base (centro-baixo)
    # 09/12/2026: as caixas (mm) das tabelas postas cada uma num lugar (folha das protendidas); vazio = uma caixa só
    pedacos: list = field(default_factory=list)


def _ferros(doc) -> list:
    """(id, ferro) dos ferros que formam barra, na ordem do documento."""
    saida = []
    for o in doc.objetos:
        # a vista do ferro na elevação (`vinculo`) não conta: conta a cópia cotada a que ela se liga (22/11/2026)
        if o.ferro is not None and not o.ferro.vinculo and not fdz.validar_ferro(o.ferro):
            saida.append((o.id, o.ferro))
    return saida


def _comprimento_cm(f) -> int:
    return fdz.comprimento_cm(f)          # meio cm sobe, como a chamada; o declarado pela aplicação, se houver (P.6c4)


def _chave(f) -> tuple:
    from estructo.desenho.comandos_documento import _chave_do_ferro
    return _chave_do_ferro(f)


def _massa_unitaria(f) -> float:
    return fe.massa_linear(f.bitola) * _comprimento_cm(f)


def _cm(v: float) -> int:
    return math.floor(round(v * 100, 6) + 0.5)        # meio cm sobe; o round limpa o ruído (0,175 → 18)


def posicoes(doc, elemento: str = "") -> list[fe.Posicao]:
    """Uma `ferros.Posicao` por marca, na ordem das marcas. Na marca com ferros diferentes (D-146), a linha é a do
    ferro de maior massa por barra, com a quantidade da marca toda. O desenho de reserva do TQS (T.8, sem ferros)
    dá as posições declaradas na tabela de ferros do DXF."""
    from estructo.tqs.reserva_dxf import e_reserva, posicoes_declaradas
    if e_reserva(doc):
        return posicoes_declaradas(doc, elemento)
    por_marca: dict[int, list] = {}
    for _, f in _ferros(doc):
        por_marca.setdefault(f.marca, []).append(f)
    saida = []
    for marca in sorted(por_marca):
        fs = por_marca[marca]
        maior = max(fs, key=_massa_unitaria)
        # espaçamento nominal da faixa, o mesmo que o texto da faixa escreve (D-141)
        esp = {_cm(f.faixa[2]) if f.faixa is not None else None for f in fs}
        espacamento = esp.pop() if len(esp) == 1 else None
        saida.append(fe.Posicao(elemento=elemento, marca=marca, aco=maior.aco, bitola_mm=float(maior.bitola),
                                quantidade=sum(fdz.quantidade_total(f) for f in fs),
                                comprimento_cm=_comprimento_cm(maior),
                                espacamento_cm=espacamento if espacamento else None))
    return saida


def tabela(doc, elemento: str = "") -> list[fe.LinhaTabela]:
    return fe.tabela_ferros(posicoes(doc, elemento))


def resumo(doc, elemento: str = "", perdas: float = fe.PERDAS_PADRAO, vezes: int = 1) -> fe.Resumo:
    """Resumo de aço (7.2) ferro a ferro: cada ferro entra no seu aço e na sua bitola, com a sua quantidade e o seu
    comprimento, mesmo numa marca com ferros diferentes (D-146); assim o peso é sempre o do desenho."""
    linhas = [fe.Posicao(elemento=f"{elemento}#{k}", marca=1, aco=f.aco, bitola_mm=float(f.bitola),
                         quantidade=fdz.quantidade_total(f) * vezes, comprimento_cm=_comprimento_cm(f))
              for k, (_, f) in enumerate(_ferros(doc))]
    linhas += _declaradas(doc, elemento, vezes)
    return fe.resumo_aco(linhas, perdas)


def _declaradas(doc, prefixo: str, vezes: int = 1) -> list:
    """T.8: as posições declaradas na tabela do DXF do TQS (desenho de reserva, sem ferros), para o resumo."""
    from dataclasses import replace
    from estructo.tqs.reserva_dxf import posicoes_declaradas
    return [replace(p, elemento=f"{prefixo}#d{p.marca}", marca=1, quantidade=p.quantidade * vezes)
            for p in posicoes_declaradas(doc)]


def conferir(doc) -> list[Aviso]:
    avisos = []
    for o in doc.objetos:
        if o.ferro is not None and fdz.validar_ferro(o.ferro):
            avisos.append(Aviso("INVALIDO", "; ".join(fdz.validar_ferro(o.ferro)), (o.id,)))
    ferros = _ferros(doc)
    chaves = {i: _chave(f) for i, f in ferros}
    por_marca: dict[int, list] = {}
    por_chave: dict[tuple, list] = {}
    for i, f in ferros:
        por_marca.setdefault(f.marca, []).append(i)
        por_chave.setdefault(chaves[i], []).append((i, f.marca))
    for marca in sorted(por_marca):
        ids = por_marca[marca]
        if len({chaves[i] for i in ids}) > 1:
            avisos.append(Aviso("MARCA-DIVERGENTE", f"N{marca}: ferros diferentes com a mesma marca; a tabela usa o "
                                                    "ferro de maior massa", tuple(ids)))
        else:
            esp = {None if f.faixa is None else _cm(f.faixa[2]) for i, f in ferros if f.marca == marca}
            if len(esp) > 1:
                avisos.append(Aviso("ESPACAMENTO-DIVERGENTE", f"N{marca}: faixas com espaçamentos diferentes na "
                                                              "mesma marca; a chamada fica sem espaçamento",
                                    tuple(ids)))
    for itens in por_chave.values():
        marcas = sorted({m for _, m in itens})
        if len(marcas) > 1:
            nomes = ", ".join(f"N{m}" for m in marcas)
            avisos.append(Aviso("MESMA-FORMA", f"{nomes}: o mesmo ferro com marcas diferentes; use Renumerar",
                                tuple(i for i, _ in itens)))
    for i, f in ferros:
        if f.uso == "estribo" and f.fechada and not f.ganchos_no_eixo:
            avisos.append(Aviso("ESTRIBO-SEM-GANCHOS", f"N{f.marca}: estribo sem ganchos (NBR 6118 9.4.6.1)", (i,)))
        real = fdz.barra_real(f)
        for problema in br.verificar(real):
            avisos.append(Aviso("BARRA", f"N{f.marca}: {problema}", (i,)))
        if f.comprimento_cm is not None and not f.esquematico:
            # o declarado soma cada trecho reto para cima em cm (até 1 cm por trecho) e o total para cima: o eixo
            # editado que se afasta disso deixou o número velho (P.6c4)
            b = real
            eixo = br.comprimento(b, "eixo") * 100
            # o C das peças soma as medidas externas dos trechos (convenção do escritório e do TQS): com pino grande
            # (ø ≥ 20, 8ø da Tabela 9.1) passa do eixo em mais de 1 cm por dobra, então o teto é o das externas
            externas = br.comprimento(b, "externas") * 100
            folga = len(br._trechos(b.pontos, b.fechada)) + 1.0
            if not (-0.5 <= f.comprimento_cm - eixo and f.comprimento_cm - max(eixo, externas) <= folga + 0.5):
                avisos.append(Aviso("COMPRIMENTO-DECLARADO", f"N{f.marca}: C declarado de {f.comprimento_cm} cm não "
                                    f"confere com o eixo desenhado ({eixo:.1f} cm); refaça o desenho da aplicação", (i,)))
    return avisos


# --- a tabela como objeto do documento (P.3g2) ----------------------------------------------------------------------
TIPOS_TABELA = ("ferros", "resumo", "tabela_resumo")   # tabela_resumo: a tabela e, embaixo, o resumo (23/11/2026)


@dataclass
class TabelaFerros:
    """A tabela de ferros ("ferros") ou o resumo de aço ("resumo") no documento. Só guarda onde ela fica (o canto de
    cima à esquerda, m), o nome do elemento e as perdas do resumo; o conteúdo sai dos ferros do documento a cada
    desenho (`desenho_do_objeto`), então acompanha qualquer mudança neles."""
    tipo: str = "ferros"
    origem: tuple = (0.0, 0.0)
    elemento: str = ""
    perdas: float = fe.PERDAS_PADRAO
    formato: str = ""                 # "familia": o desenho do SapataCalc (D-149); vazio: o do Estructo


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validar_tabela(t) -> list[str]:
    if not isinstance(t, TabelaFerros):
        return ["tabela inválida"]
    erros = []
    if t.tipo not in TIPOS_TABELA:
        erros.append(f"tipo de tabela desconhecido ({t.tipo}); ferros, resumo ou tabela_resumo")
    if not (isinstance(t.origem, (tuple, list)) and len(t.origem) == 2 and all(_numero(c) for c in t.origem)):
        erros.append("origem da tabela deve ser um ponto (x, y)")
    if not isinstance(t.elemento, str):
        erros.append("elemento da tabela deve ser texto")
    if not (_numero(t.perdas) and 0.0 <= t.perdas < 1.0):
        erros.append("perdas da tabela devem ser fração entre 0 e 1")
    if t.formato not in ("", "familia"):
        erros.append("formato da tabela deve ser vazio ou familia")
    return erros


def tabela_de_dict(dados, caminho: str = "tabela") -> TabelaFerros:
    if not isinstance(dados, dict):
        raise ValueError(f"{caminho}: esperado objeto")
    desconhecidos = set(dados) - {"tipo", "origem", "elemento", "perdas", "formato"}
    if desconhecidos:
        raise ValueError(f"{caminho}: campos desconhecidos {sorted(desconhecidos)}")
    t = TabelaFerros(**dados)
    if isinstance(t.origem, list):
        t.origem = tuple(t.origem)
    return t


def nome_do_elemento(doc) -> str:
    """O nome do elemento do detalhe: o do documento ou, sem ele, o texto do título («V4»)."""
    nome = (getattr(doc, "nome", "") or "").strip()
    if nome:
        return nome
    from estructo.desenho.comandos_documento import titulo_do_detalhe
    tit = titulo_do_detalhe(doc)
    return (tit.anotacao.texto or "").strip() if tit is not None else ""


def desenho_do_objeto(t: TabelaFerros, doc, escala: float) -> DesenhoTabela:
    """O desenho da tabela com os ferros do documento de agora, no modelo do escritório (`tabela_aco`, pedido do Eng.
    Rodrigo de 14/11/2026 para todos os elementos; vale para os dois formatos)."""
    from estructo.desenho import tabela_aco as ta
    # multiplicador do detalhe (pedido do Eng. Rodrigo, 23/11/2026): «a tabela de quantitativo sai multiplicada»; como
    # a relação da prancha (P.7n), as quantidades e os comprimentos totais vezes N e «(xN)» no nome
    m = getattr(doc, "multiplicador", 1)
    m = m if isinstance(m, int) and m > 1 else 1
    # o nome do elemento sempre na tabela (pedido do Eng. Rodrigo, 24/11/2026: saía só «(x2)»): o da tabela ou, sem
    # ele, o do detalhe
    elemento = (t.elemento or "").strip() or nome_do_elemento(doc)
    nome = elemento + (f" (x{m})" if m > 1 else "")
    linhas = [dataclasses.replace(x, quantidade=x.quantidade * m, comprimento_total_cm=x.comprimento_total_cm * m)
              for x in tabela(doc, elemento)]
    if t.tipo == "resumo":
        return ta.desenho_resumo(resumo(doc, elemento, t.perdas, m), tuple(t.origem), escala)
    if t.tipo == "tabela_resumo":                 # pedido do Eng. Rodrigo (23/11/2026): «tabela + resumo»
        return ta.desenho([(nome, linhas)], resumo(doc, elemento, t.perdas, m), tuple(t.origem), escala)
    return ta.desenho_tabela([(nome, linhas)], tuple(t.origem), escala)


def caixa_do_objeto(t: TabelaFerros, doc, escala: float) -> tuple[float, float, float, float]:
    """A caixa (xmin, ymin, xmax, ymax) em m da tabela desenhada agora: a grade, que no modelo do escritório
    (`tabela_aco`) envolve todos os textos."""
    rep = desenho_do_objeto(t, doc, escala)
    xs = [p[0] for l in rep.linhas for p in l.pontos]
    ys = [p[1] for l in rep.linhas for p in l.pontos]
    return (min(xs), min(ys), max(xs), max(ys))
