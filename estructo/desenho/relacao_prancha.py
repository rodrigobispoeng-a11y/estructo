"""Relação e resumo do aço da prancha (P.7d, D-265). Sem Qt.

A relação junta a tabela de ferros de cada documento que tem vista na folha, na ordem das vistas e sem renumerar:
cada elemento mantém as suas posições (N1, N2… do detalhe) debaixo do título dele. O resumo soma a prancha toda por
aço e bitola, ferro a ferro (como `relacao_ferros.resumo`, D-146), com o acréscimo de peso dos critérios de pranchas.

Os critérios mandam: `so_resumo` tira a relação; `relacao_por_prancha` desligado também a tira (a relação fica só no
detalhe de cada elemento). O desenho sai em mm de papel, no alto da área útil, encostado à esquerda da coluna de notas
(ou da moldura), a relação em cima e o resumo embaixo.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import ferros as fe
from estructo.desenho import relacao_ferros as rf

FOLGA_MM = 5.0                 # entre a borda e a tabela, e entre os blocos
ALTURA_TITULO_MM = 3.0         # título do elemento acima da tabela dele


@dataclass
class BlocoRelacao:
    titulo: str
    documento_id: str
    linhas: list               # ferros.LinhaTabela


def documentos_da_folha(edificio, folha_id: str) -> list:
    """Os documentos com vista na folha, cada um uma vez, na ordem da primeira vista."""
    from estructo.desenho.folha import vistas_da_folha
    docs = {d.id: d for d in edificio.documentos}
    saida, vistos = [], set()
    for v in vistas_da_folha(edificio, folha_id):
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
        linhas = rf.tabela(doc, doc.nome)
        if linhas:
            saida.append(BlocoRelacao(doc.nome.upper(), doc.id, linhas))
    return saida


def resumo(edificio, folha_id: str, criterios=None) -> fe.Resumo | None:
    """O resumo da prancha (None se nenhum documento dela tem ferro), com o acréscimo `acrescimo_peso` (%)."""
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    posicoes = []
    for doc in documentos_da_folha(edificio, folha_id):
        for k, (_, f) in enumerate(rf._ferros(doc)):
            posicoes.append(fe.Posicao(elemento=f"{doc.id}#{k}", marca=1, aco=f.aco, bitola_mm=float(f.bitola),
                                       quantidade=fdz.quantidade_total(f), comprimento_cm=rf._comprimento_cm(f)))
    if not posicoes:
        return None
    return fe.resumo_aco(posicoes, c.acrescimo_peso / 100.0)


def largura_mm() -> float:
    return max(sum(rf.LARGURAS_TABELA_MM), sum(rf.LARGURAS_RESUMO_MM))


def _limite_direito(folha, criterios=None) -> tuple[float, object]:
    from estructo.desenho.folha import papel
    p = papel(folha.formato, criterios)
    reservas = p.reservas or {}
    return (reservas["notas"][0] if "notas" in reservas else p.moldura[2]), p


def coluna(folha, criterios=None) -> tuple[float, float, float, float]:
    """P.7e: a coluna da relação do aço, da moldura de baixo à de cima. A relação cresce para baixo a cada documento
    com ferro que entra na folha; as vistas novas ficam fora da coluna para não serem cobertas depois."""
    limite, p = _limite_direito(folha, criterios)
    return (limite - FOLGA_MM - largura_mm(), p.moldura[1], limite, p.moldura[3])


def desenho(edificio, folha, criterios=None) -> rf.DesenhoTabela | None:
    """A relação e o resumo em mm de papel, no alto da área útil à esquerda das notas. None sem ferro."""
    c = criterios
    blocos, r = relacao(edificio, folha.id, c), resumo(edificio, folha.id, c)
    if not blocos and r is None:
        return None
    limite, p = _limite_direito(folha, c)
    x = limite - FOLGA_MM - largura_mm()
    y = p.moldura[3] - FOLGA_MM
    saida = rf.DesenhoTabela([], [])
    for b in blocos:
        saida.textos.append(fdz._texto(b.titulo, (x + sum(rf.LARGURAS_TABELA_MM) / 2, y - ALTURA_TITULO_MM), 0.0,
                                       ALTURA_TITULO_MM))
        y -= ALTURA_TITULO_MM + 2.0
        t = rf.desenho_tabela(b.linhas, (x, y), 1000.0)
        saida.linhas += t.linhas
        saida.textos += t.textos
        y -= rf.ALTURA_CABECALHO_MM + rf.ALTURA_LINHA_MM * len(b.linhas) + FOLGA_MM
    if r is not None:
        saida.textos.append(fdz._texto("RESUMO DO AÇO", (x + sum(rf.LARGURAS_RESUMO_MM) / 2, y - ALTURA_TITULO_MM),
                                       0.0, ALTURA_TITULO_MM))
        y -= ALTURA_TITULO_MM + 2.0
        t = rf.desenho_resumo(r, (x, y), 1000.0)
        saida.linhas += t.linhas
        saida.textos += t.textos
    return saida


def caixa(d: rf.DesenhoTabela) -> tuple[float, float, float, float] | None:
    pontos = [q for l in d.linhas for q in l.pontos] + [t.pontos[0] for t in d.textos]
    if not pontos:
        return None
    xs, ys = [q[0] for q in pontos], [q[1] for q in pontos]
    return (min(xs), min(ys), max(xs), max(ys))
