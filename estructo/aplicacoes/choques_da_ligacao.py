"""Em que a ligação que se está mudando bate (MET.36b, pedido do Eng. Rodrigo de 26/12/2026). Sem Qt.

O critério é o da conferência do modelo de aço (`aco.conferencia_modelo`, AS.1), aqui só com o que está em volta da ligação, para responder enquanto a
alça anda: as chapas e os parafusos dela contra os perfis, as outras chapas e os outros parafusos. O choque aceito na conferência não aparece.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import conferencia_modelo as cf
from estructo.geometria import pecas_de_aco as pa
from estructo.geometria.ligacoes_metalicas import Feito
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_modelo as lm

EM_VOLTA = 0.30                  # m, em volta das chapas e dos parafusos: cabe a haste mais comprida


@dataclass(frozen=True)
class Choque:
    com: str                     # o nome da outra peça
    texto: str                   # o tamanho da parte em comum
    ponto: tuple                 # m
    linhas: tuple                # m, as arestas da parte em comum
    chaves: tuple[str, ...]      # as peças da ligação que batem


def da_ligacao(edificio, x: lm.LigacaoMetalica, feito: Feito) -> list[Choque]:
    """Os choques das peças de `feito`, do pior para o melhor. `x` pode ainda não estar no edifício."""
    chaves = {x.criadas.get(k) or f"{x.id}/{k}": k for k in (*feito.chapas, *feito.parafusos)}
    if not chaves:
        return []
    perto = _em_volta(edificio, x, feito, {k: i for i, k in chaves.items()})
    with pa.lendo(perto):
        c = cf._Conferencia(perto)  # noqa: SLF001
        c.choques()
        for q in c.parafusos:
            c._choca(q)  # noqa: SLF001
        c.entre_parafusos()
    saida: dict[tuple, Choque] = {}
    for caso in sorted(cf.marcar(edificio, c.achados), key=lambda q: -q.medida):
        minhas = [i for i in caso.pecas if i in chaves]
        if caso.tipo not in (cf.CHOQUE, cf.REPETIDA) or caso.ignorado or not minhas:
            continue
        outras = [n for i, n in zip(caso.pecas, caso.nomes) if i not in chaves] or [caso.nomes[-1]]
        chave = tuple(outras), tuple(chaves[i] for i in minhas)
        if chave in saida:
            saida[chave] = replace(saida[chave], linhas=(*saida[chave].linhas, *caso.linhas))
        else:
            saida[chave] = Choque(outras[0], caso.texto, caso.ponto, caso.linhas, chave[1])
    return list(saida.values())


def _em_volta(edificio, x, feito: Feito, ids: dict[str, str]):
    """O edifício só com o que está perto, e com as peças de `feito` no lugar das que a ligação tem."""
    pontos = np.array([*(c.ponto(*q, z) for c in feito.chapas.values() for q in c.contorno for z in c.faixa), *(p for g in feito.parafusos.values() for p in g.lugares)])
    lo, hi = pontos.min(0) - EM_VOLTA, pontos.max(0) + EM_VOLTA

    def toca(*ps_, folga: float = 0.0) -> bool:
        q = np.array(ps_, float)
        n = q.shape[1]
        return bool(np.all(q.min(0) <= hi[:n] + folga) and np.all(q.max(0) >= lo[:n] - folga))
    novo, minhas = copy.copy(edificio), set(x.criadas.values())
    # a folga é a meia altura do perfil mais alto, com sobra
    novo.pilares = [p for p in edificio.pilares if p.id in x.pecas or toca((p.x, p.y), folga=1.0)]
    novo.barras_metalicas = [b for b in edificio.barras_metalicas if b.id in x.pecas or toca(*bm.linha(b), folga=1.0)]
    novo.pavimentos = []
    for pav in edificio.pavimentos:
        p = copy.copy(pav)
        p.vigas = [v for v in pav.vigas if v.id in x.pecas or toca(*(q[:2] for q in v.pontos), folga=1.0)]
        novo.pavimentos.append(p)
    novo.chapas_metalicas = [c for c in edificio.chapas_metalicas if c.id not in minhas and toca(*(c.ponto(*q) for q in c.contorno))]
    novo.parafusos_metalicos = [g for g in edificio.parafusos_metalicos if g.id not in minhas and g.lugares and toca(*g.lugares)]
    novo.chapas_metalicas += [replace(c, id=ids[k], nome=f"{x.nome}.{k}") for k, c in feito.chapas.items()]
    novo.parafusos_metalicos += [replace(g, id=ids[k], nome=f"{x.nome}.{k}") for k, g in feito.parafusos.items()]
    novo.soldas_metalicas = []
    # as que ficam continuam a cortar os perfis; esta corta como `feito` diz
    esta = replace(copy.copy(x), cortes=list(feito.cortes), recortes=list(feito.recortes), desvios=list(feito.desvios), bocas=list(feito.bocas), aberturas=list(feito.aberturas))
    novo.ligacoes_metalicas = [q for q in edificio.ligacoes_metalicas if q.id != x.id] + [esta]
    return novo


def nomes(choques) -> str:
    """«V3 e CT1.PF»."""
    quem = list(dict.fromkeys(c.com for c in choques))
    if len(quem) > 3:
        return f"{', '.join(quem[:3])} e mais {len(quem) - 3}"
    return " e ".join(q for q in (", ".join(quem[:-1]), quem[-1] if quem else "") if q)
