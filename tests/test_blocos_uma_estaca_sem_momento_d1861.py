"""D-1861 (11/12/2026, VI.10d9g): pilar sobre bloco de UMA estaca, com o momento não absorvido indo às vigas de
travamento (D-210, padrão): o bloco recebe só a normal, como o TQS; momento e forças horizontais vão às vigas.

Oráculo: FUNDAC/BLOCO.LST do TQS da OBRA-4 (pasta privada), BE1 (P901 «NAS AP8901», uma estaca ø40, 70 × 70 × 70):
«ERRO: Bloco INCOMPATÍVEL com esforço de flexão (ou sua direção). Momento(s) não considerado(s).» e o bloco é armado
com FN = 7,5 tf (Mx −2,2 tf·m e Fx −1,2 tf fora). No Estructo o momento saía da treliça (D-210), mas as barras de arranque do pilar
ficavam tracionadas sem comprimento para ancorar (BLO-06 «inf»). Caso: o edifício da D-1860 (P13–P15 sobre blocos de
uma estaca na planta N1, V1 contínua sobre eles, momento na base pela continuidade). Com só o momento tirado, a
força horizontal sozinha deixava a treliça de uma estaca sem solução com bielas comprimidas (OBRA-4 BE1, ELU6: Vx
12 kN com N 60 kN).
"""
import pytest

from estructo.fundacoes.blocos import processamento as pr
from estructo.modelo import Criterio, Obra, Projeto

from tests.test_portico_base_dfs_d1860 import _edificio


def _processar(criterio: str | None = None):
    e = _edificio()
    proj = Projeto(obra=Obra("T", autores=["x"]), edificios=[e])
    if criterio:
        proj.criterios.append(Criterio("blocos_momento_nao_absorvido", criterio, "edifício", e.id))
    return pr.processar(proj, e)


def _bloco(r, pilar_numero):
    return next(x for x in r.blocos.values() if x.nome.endswith(pilar_numero) or pilar_numero in x.nome)


def test_pilar_sobre_uma_estaca_passa_so_n():
    r = _processar()
    itens = [x for x in r.blocos.values() if x.combinacoes]
    assert len(itens) == 3, r.avisos
    for item in itens:
        assert all(f.Mx == f.My == f.Vx == f.Vy == f.T == 0.0 and f.N > 0.0
                   for c in item.combinacoes for f in c.carregamento.esforcos.values())
        assert all(f.Mx == 0.0 and f.My == 0.0 and f.Vx == 0.0 for c in item.frequentes for f in c.carregamento.esforcos.values())
        assert not any(a.codigo == "BLO-06" for a in item.avisos_central())
    # a V1 contínua dá momento na base de algum pilar: o aviso diz quanto foi às vigas de travamento
    assert any("D-1861" in a for x in itens for a in x.avisos)


def test_com_recusar_o_momento_continua():
    r = _processar("recusar")
    itens = [x for x in r.blocos.values() if x.combinacoes]
    assert any(f.Mx != 0.0 or f.My != 0.0 for x in itens for c in x.combinacoes for f in c.carregamento.esforcos.values())
    assert not any("D-1861" in a for x in itens for a in x.avisos)


def test_pilar_fora_do_eixo_da_estaca_calcula_com_n_no_eixo():
    """Decisão do Eng. Rodrigo (cartão de 11/12/2026, «como o TQS: só N no bloco»): o P901 da OBRA-4 está 22,5 cm fora
    do eixo da estaca e o N·e passava pelos arranques (BLO-06). Oráculo: o bloco B13 deslocado 22,5 cm sob o P13 (BASE
    do LDF) dá a mesma armação e as mesmas forças da treliça que o centrado; o aviso dá a excentricidade."""
    import tests.test_portico_base_dfs_d1860 as base
    centrado = _processar()
    original = base.N1
    try:
        base.N1 = original.replace("P8913 R 70.000/70.000 BASE 35.000000,35.000000",
                                   "P8913 R 70.000/70.000 BASE 35.000000,12.500000")
        fora = _processar()
    finally:
        base.N1 = original

    def b13(r):
        return next(x for x in r.blocos.values() if x.combinacoes and "13" in x.nome)
    a, b = b13(centrado), b13(fora)
    assert any("22.5 cm do eixo da estaca" in m for m in b.avisos)
    assert not any("cm do eixo da estaca" in m for m in a.avisos)
    assert not any(x.codigo == "BLO-06" for x in b.avisos_central())
    assert [(q.bitola_mm, q.quantidade) for q in b.armacao.posicoes()] == \
        [(q.bitola_mm, q.quantidade) for q in a.armacao.posicoes()]
