"""Relação e resumo do aço da prancha (P.7d, D-265). Sem Qt.

A relação junta a tabela de ferros de cada documento que tem vista na folha, na ordem das vistas e sem renumerar:
cada elemento mantém as suas posições (N1, N2… do detalhe) debaixo do título dele. O resumo soma a prancha toda por
aço e bitola, ferro a ferro (como `relacao_ferros.resumo`, D-146), com o acréscimo de peso dos critérios de pranchas.

Os critérios mandam: `so_resumo` tira a relação; `relacao_por_prancha` desligado também a tira (a relação fica só no
detalhe de cada elemento). O desenho sai em mm de papel, no alto da área útil, encostado à esquerda da coluna de notas
(ou da moldura), a relação em cima e o resumo embaixo, no modelo do escritório (`tabela_aco`): uma tabela só com o
título de cada elemento sobre as posições dele.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import ferros as fe
from estructo.desenho import relacao_ferros as rf

FOLGA_MM = 5.0                 # entre a borda e a tabela, e entre os blocos


@dataclass
class BlocoRelacao:
    titulo: str
    documento_id: str
    linhas: list               # ferros.LinhaTabela


def documentos_da_folha(edificio, folha_id: str) -> list:
    """Os documentos com vista na folha, cada um uma vez, na ordem da primeira vista."""
    from estructo.desenho.folha import vistas_da_folha, vistas_impressas
    docs = {d.id: d for d in edificio.documentos}
    saida, vistos = [], set()
    folha = next((f for f in edificio.folhas if f.id == folha_id), None)
    # 25/11/2026: a vista inteira do lado de fora do papel não sai na emissão e não entra na relação do aço
    vistas = vistas_impressas(edificio, folha) if folha is not None else vistas_da_folha(edificio, folha_id)
    for v in vistas:
        if v.documento_id in docs and v.documento_id not in vistos:
            vistos.add(v.documento_id)
            saida.append(docs[v.documento_id])
    return saida


def relacao(edificio, folha_id: str, criterios=None) -> list[BlocoRelacao]:
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    if c.so_resumo or not c.relacao_por_prancha:
        return []
    saida = []
    for doc in documentos_da_folha(edificio, folha_id):
        m = _multiplicador(doc)
        linhas = rf.tabela(doc, doc.nome)
        if m > 1:
            # P.7n, prancha 005: «B40=B41   (X2)», a quantidade dos dois elementos e o total por ela
            linhas = [replace(x, quantidade=x.quantidade * m, comprimento_total_cm=x.comprimento_total_cm * m)
                      for x in linhas]
        if linhas:
            titulo = doc.nome.upper() + (f"   (X{m})" if m > 1 else "")
            saida.append(BlocoRelacao(titulo, doc.id, linhas))
    return saida


def _multiplicador(doc) -> int:
    """P.7n: quantos elementos iguais o detalhe vale (1 no documento sem o campo)."""
    m = getattr(doc, "multiplicador", 1)
    return m if isinstance(m, int) and m >= 1 else 1


def resumo(edificio, folha_id: str, criterios=None) -> fe.Resumo | None:
    """O resumo da prancha (None se nenhum documento dela tem ferro), com o acréscimo `acrescimo_peso` (%)."""
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    posicoes = []
    for doc in documentos_da_folha(edificio, folha_id):
        m = _multiplicador(doc)
        for k, (_, f) in enumerate(rf._ferros(doc)):
            posicoes.append(fe.Posicao(elemento=f"{doc.id}#{k}", marca=1, aco=f.aco, bitola_mm=float(f.bitola),
                                       quantidade=fdz.quantidade_total(f) * m, comprimento_cm=rf._comprimento_cm(f)))
        posicoes += rf._declaradas(doc, doc.id, m)         # T.8: desenho de reserva do TQS, aço da tabela do DXF
    if not posicoes:
        return None
    return fe.resumo_aco(posicoes, c.acrescimo_peso / 100.0)


def largura_mm() -> float:
    from estructo.desenho import tabela_aco as ta
    return ta.LARGURA_MM


def no_canto(folha, criterios=None) -> bool:
    """Prancha de armadura com a tabela geral no canto de cima à direita (no alto da coluna de notas)."""
    from estructo.desenho.folha import CONTEUDO_VIGAS_PROTENDIDAS, e_armadura
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    conteudo = getattr(folha, "conteudo", "")
    if conteudo == CONTEUDO_VIGAS_PROTENDIDAS and getattr(c, "notas_vigas_protendidas", None):
        return False         # 09/12/2026: a coluna do carimbo é das notas das protendidas; a relação, à esquerda dela
    return e_armadura(conteudo) and c.tabela_aco_no_canto_armaduras


def _limite_direito(folha, criterios=None) -> tuple[float, object]:
    """A borda direita da tabela: a moldura na prancha de armadura (canto de cima à direita), senão a coluna de notas."""
    from estructo.desenho.folha import papel_da_folha
    p = papel_da_folha(folha, criterios)
    reservas = p.reservas or {}
    if no_canto(folha, criterios) or "notas" not in reservas:
        return p.moldura[2], p
    return reservas["notas"][0], p


def _piso(folha, p, criterios=None) -> float | None:
    """y (mm) abaixo do qual a relação não desce: o topo do quadro de notas / OBSERVAÇÕES embaixo dela, com a folga,
    na prancha de armadura com a tabela no canto; None se não há nada embaixo (a relação desce até a moldura)."""
    notas = (p.reservas or {}).get("notas")
    if notas is None or not no_canto(folha, criterios):
        return None
    piso = notas[3] + FOLGA_MM
    # notas na coluna inteira (sem o quadro de observações no pé): a relação segue por cima delas, como antes
    return piso if piso < p.moldura[3] - FOLGA_MM - 50.0 else None


def coluna(folha, criterios=None) -> tuple[float, float, float, float]:
    """P.7e: a coluna da relação do aço, da moldura de baixo à de cima. A relação cresce para baixo a cada documento
    com ferro que entra na folha; as vistas novas ficam fora da coluna para não serem cobertas depois."""
    limite, p = _limite_direito(folha, criterios)
    return (limite - FOLGA_MM - largura_mm(), p.moldura[1], limite, p.moldura[3])


def _com_coluna_de_notas(folha, criterios=None) -> bool:
    """A folha das vigas protendidas com a coluna de notas da entrega 016 (09/12/2026)."""
    from estructo.desenho.folha import CONTEUDO_VIGAS_PROTENDIDAS
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    return getattr(folha, "conteudo", "") == CONTEUDO_VIGAS_PROTENDIDAS and bool(getattr(c, "notas_vigas_protendidas",
                                                                                         None))


def _abaixo_dos_detalhes(edificio, folha, x0: float, x1: float, criterios=None) -> float:
    """OBRA-3 R02, entrega 026 (09/12/2026): o detalhe largo no alto da folha passa por cima da coluna da relação, e
    a relação começa logo abaixo dele, encostada nas notas. Devolve o y (mm) mais baixo dos detalhes de armadura que
    cruzam a faixa x0–x1 (os típicos e as notas não contam); sem nenhum, o topo da moldura."""
    from estructo.desenho import folha as fl
    p = fl.papel_da_folha(folha, criterios)
    docs = {d.id: d for d in edificio.documentos}
    y = p.moldura[3]
    for v in fl.vistas_da_folha(edificio, folha.id):
        doc = docs.get(v.documento_id)
        if doc is None or getattr(doc, "tipo", "") == "detalhe_tipico":
            continue
        r = fl.caixa_no_papel(v, doc)
        if r is not None and r[0] < x1 and r[2] > x0:
            y = min(y, r[1])
    return y


def desenho(edificio, folha, criterios=None) -> rf.DesenhoTabela | None:
    """A relação e o resumo em mm de papel, no alto da área útil à esquerda das notas. None sem ferro."""
    c = criterios
    blocos, r = relacao(edificio, folha.id, c), resumo(edificio, folha.id, c)
    cabos = linhas_protensao(edificio, folha.id)
    if not blocos and r is None and not cabos:
        return None
    limite, p = _limite_direito(folha, c)
    x = limite - FOLGA_MM - largura_mm()
    y = p.moldura[3] - FOLGA_MM
    if _com_coluna_de_notas(folha, c):
        y = min(y, _abaixo_dos_detalhes(edificio, folha, x, limite, c) - FOLGA_MM)
    from estructo.desenho import tabela_aco as ta
    tabela = [(b.titulo, b.linhas) for b in blocos]
    piso = _piso(folha, p, c)
    resumo_mm = (ta.SEPARACAO_RESUMO_MM + ta.altura_resumo_mm(r)) if r is not None and r.linhas else 0.0
    if piso is not None and tabela and ta.altura_tabela_mm(tabela) + resumo_mm > y - piso + 1e-9:
        # tabela dupla (Eng. Rodrigo, 05/12/2026): a relação não passa por cima das OBSERVAÇÕES; as colunas crescem
        # para a esquerda e o resumo fica centrado embaixo delas
        colunas = ta.dividir_em_colunas(tabela, max(y - piso - resumo_mm, ta.CABECALHO_MM))
        d = ta.desenho_em_colunas(colunas, r, (limite - FOLGA_MM - len(colunas) * largura_mm(), y), 1000.0)
    else:
        d = ta.desenho(tabela, r, (x, y), 1000.0)
    if cabos:                                   # W.6: a tabela e o resumo de protensão, 10 mm abaixo do resumo de aço
        from estructo.protensao import tabela as ptab
        cx = caixa(d)
        y_p = (cx[1] - ta.SEPARACAO_RESUMO_MM) if cx else y
        t = ptab.desenho(cabos, (x, y_p), 1000.0)
        d.linhas += t.linhas
        d.textos += t.textos
    return d


def linhas_protensao(edificio, folha_id: str) -> list:
    """W.6: as linhas da tabela de protensão dos documentos da folha (viga protendida detalhada), com o multiplicador
    do detalhe (vigas iguais) na quantidade de cabos e os cabos chamados C1, C2… na ordem da folha (Eng. Rodrigo,
    23/11/2026)."""
    from estructo.protensao import tabela as ptab
    saida = []
    for doc in documentos_da_folha(edificio, folha_id):
        info = (getattr(doc, "aplicacao", None) or {}).get("protensao") or {}
        m = _multiplicador(doc)
        for l in ptab.linhas_de_dicts(info.get("tabela")):
            if m > 1:
                l = replace(l, quantidade=l.quantidade * m, total=round(l.total * m, 1), ativas=l.ativas * m,
                            passivas=l.passivas * m, intermediarias=l.intermediarias * m)
            # LP.6: os cabos de laje levam o número da RPU (regra do Eng. Rodrigo de 05/12/2026), sem renumerar
            saida.append(l if info.get("nomes_fixos") else replace(l, cabo=f"C{len(saida) + 1}"))
    return saida


def caixa(d: rf.DesenhoTabela) -> tuple[float, float, float, float] | None:
    pontos = [q for l in d.linhas for q in l.pontos] + [t.pontos[0] for t in d.textos]
    if not pontos:
        return None
    xs, ys = [q[0] for q in pontos], [q[1] for q in pontos]
    return (min(xs), min(ys), max(xs), max(ys))
