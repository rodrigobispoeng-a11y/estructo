"""PRE.10b (D-3616): as etapas de montagem do pré-moldado na interação solo-estrutura. Sem Qt.

Cada etapa é um `ModeloConjunto` próprio, com as fundações dos pilares de pé, as molas refeitas com a carga dela e o recalque das vizinhas dela.
Ficam em `ModeloConjunto.etapas` do modelo da estrutura acabada, que verifica e arma pela envoltória; a combinação traz o nome da etapa. A bacia de
recalques, os pilares vizinhos e a distorção seguem só com a estrutura acabada.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from estructo.aplicacoes import etapas_no_calculo as ec


def calcular(projeto, edificio, checar=None, sapatas: bool = False) -> tuple[tuple, list[str]]:
    """([(nome da etapa, `ModeloConjunto`)], avisos). `projeto`: já com a fundação discretizada. A etapa que não fecha sai, com aviso."""
    from estructo.execucao_global import Cancelado
    from estructo.fundacoes.interacao import modelo_conjunto as mc
    if not ec.tem_etapas(edificio):
        return (), []
    modelos, avisos = [], []
    for etapa in edificio.pre_moldado.etapas:
        if checar is not None:
            checar()
        x = ec.projeto_da_etapa(projeto, edificio, etapa)
        if not (mc.muda_o_portico(x.edificio) if sapatas else mc.tem_fundacao_profunda(x.edificio)):
            continue                                                     # ainda sem pilar de pé sobre elas
        try:
            portico = ec.portico_da_etapa(x)
            modelos.append((etapa.nome, mc.calcular(x.projeto, x.edificio, lambda _p, _e, p=portico: p, checar, sapatas)))
        except Cancelado:
            raise
        except Exception as erro:                                          # noqa: BLE001 (a etapa que não monta não para as outras, D-3615)
            avisos.append(f"fundações {ec.SEM_A_ETAPA} «{etapa.nome}»: {str(erro)[:160]}")
    return tuple(modelos), avisos


def _das_etapas(modelo, ident: str, grupo: str) -> list:
    """[(nome da etapa, o elemento nela)]."""
    return [(nome, e) for nome, m in modelo.etapas for e in getattr(m, grupo) if e.id == ident]


def _casos(e, das_etapas) -> tuple:
    return (*e.casos, *(replace(c, combinacao=ec.marcada(c.combinacao, nome)) for nome, o in das_etapas for c in o.casos))


def nos_tubuloes(modelo) -> tuple:
    """Os tubulões com os casos da base de todas as etapas."""
    return tuple(replace(e, casos=_casos(e, _das_etapas(modelo, e.id, "tubuloes"))) for e in modelo.tubuloes)


def nas_sapatas(modelo) -> tuple:
    saida = []
    for e in modelo.sapatas_no_solo:
        das_etapas, vigas = _das_etapas(modelo, e.id, "sapatas_no_solo"), e.vigas
        for nome, o in das_etapas:
            vigas = tuple(_viga(v, w, nome) for v, w in zip(vigas, o.vigas)) if len(o.vigas) == len(vigas) else vigas
        saida.append(replace(e, casos=_casos(e, das_etapas), vigas=vigas))
    return tuple(saida)


def _viga(a, b, etapa: str):
    """A viga de rigidez da estrutura acabada (ou já com outra etapa) com a da `etapa`: o maior de cada esforço, com a armadura dele."""
    def momento(x, y, sinal):
        return replace(y, combinacao=y.combinacao and ec.marcada(y.combinacao, etapa)) if sinal * y.valor > sinal * x.valor else x

    def maior(campo, qual):
        return qual(getattr(a, campo), np.interp(a.s, b.s, getattr(b, campo)))
    v = {"v": b.v, "combinacao_v": ec.marcada(b.combinacao_v, etapa), "vrd2": b.vrd2} if b.v > a.v else {}
    return replace(a, inferior=momento(a.inferior, b.inferior, 1.0), superior=momento(a.superior, b.superior, -1.0), asw=max(a.asw, b.asw),
                   m_min=maior("m_min", np.minimum), m_max=maior("m_max", np.maximum), v_min=maior("v_min", np.minimum), v_max=maior("v_max", np.maximum),
                   faltas=tuple(dict.fromkeys((*a.faltas, *b.faltas))), **v)


def acoes_no_topo(modelo) -> dict:
    """{combinação de ELU: {pilar: `Esforcos`}} das etapas, para o contato do pilar no topo do tubulão."""
    return {ec.marcada(c, nome): por for nome, m in modelo.etapas for c, por in m.acoes_elu.items()}


__all__ = ["acoes_no_topo", "calcular", "nas_sapatas", "nos_tubuloes"]
