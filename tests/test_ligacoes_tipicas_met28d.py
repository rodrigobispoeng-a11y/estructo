"""MET.28d: a ligação típica dos critérios na viga inclinada e no pilar de perfil U, montada pelas macros só para a fabricação e as pranchas.

Medidas à mão, em mm, com o catálogo Gerdau: W 310 × 38,7 (d 310, bf 165, tw 5,8), HP 250 × 62,0 (bf 256, tw 10,5) e U 10" × 29,76 (bf 69,6,
tw 9,63). Padrões dos critérios: chapa de topo de 16, chapa simples de 9,5, folga de 10 e parafusos de 3/4".
"""
from __future__ import annotations

import copy
import math

import pytest
from test_macros_de_ligacao_met28 import fazer, galpao
from test_macros_de_ligacao_met28c import ALMA, inclinar, pilar_u

from estructo.aco import fabricacao as fb
from estructo.aco import ligacoes_tipicas as lt
from estructo.aco import nos_tipicos as nt
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import pecas_e_conjuntos as pc
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_modelo as lgm


@pytest.fixture
def g():
    return galpao()


def tipicas(f) -> dict[str, lgm.LigacaoMetalica]:
    return {x.nome: x for x in f.edificio.ligacoes_metalicas if x.id.startswith("tipica:") and not x.id.startswith(nt.DO_NO)}


def comprimentos(f, ident: str) -> list[float]:
    """mm, em planta, de cada trecho do perfil."""
    saida = []
    for m in f.marcas:
        for p in m.pecas:
            if p.elemento_id != ident:
                continue
            a, b = p.geometria.do_perfil if hasattr(p, "geometria") else (p.s0, p.s1)
            saida.append(b - a)
    return sorted(saida)


def test_viga_inclinada_ganha_a_chapa_de_topo_em_cada_pilar(g):
    """tan θ = 0,1. Entre as almas 6000 − 10,5 e entre as chapas mais 2 · 16 a menos: 5957,5 em planta; no eixo, vezes √1,01, mais 2 · 15,5 das
    pontas a prumo."""
    inclinar(g, g.v2, 1.2)
    antes = copy.deepcopy(g.e)
    f = fb.fabricacao(g.e)
    assert g.e == antes                                                              # o modelo não ganha ligação
    assert {n: x.tipo for n, x in tipicas(f).items()} == {f"V2 com P{k}": lgm.TOPO for k in (4, 5, 6)}
    assert comprimentos(f, g.v2.id) == pytest.approx([5957.5 * math.sqrt(1.01) + 31.0] * 2, abs=0.3)
    chapas = [c for c in f.edificio.chapas_metalicas if c.id.startswith("tipica:") and not c.id.startswith(nt.DO_NO)]
    assert len(chapas) == 4 and {c.espessura for c in chapas} == {16.0}
    assert not any("sem lugar para a ligação típica" in a for a in f.avisos)
    assert fb.SEM_RESISTENCIA in f.avisos


def test_viga_articulada_sai_com_a_chapa_simples(g):
    inclinar(g, g.v2, 1.2)
    g.v2.articulacoes = [{"s": 0.0, "lado": "inicio", "flexao": 0.0}]
    f = fb.fabricacao(g.e)
    x = tipicas(f)["V2 com P4"]
    assert x.tipo == lgm.SIMPLES and x.parametros["espessura"] == 9.5
    assert tipicas(f)["V2 com P6"].tipo == lgm.TOPO


@pytest.mark.parametrize("angulo, face", [(math.pi, ALMA), (0.0, -34.8)])
def test_no_pilar_u_a_chapa_de_topo_fica_na_alma(g, angulo, face):
    """Aberto para a viga, a chapa encosta na face de dentro da alma; de costas, na de fora."""
    pilar_u(g, angulo)
    f = fb.fabricacao(g.e)
    x = tipicas(f)["V1 com P3"]
    assert x.tipo == lgm.TOPO
    c = next(c for c in f.edificio.chapas_metalicas if c.id == x.criadas["CH"])
    assert 1000 * (c.origem[0] - 12.0) == pytest.approx(face - 8.0, abs=0.2)
    assert not any("fora do esquadro" in a for a in f.avisos)


def test_na_mesa_estreita_do_u_vai_a_chapa_simples(g):
    pilar_u(g, math.pi / 2)
    f = fb.fabricacao(g.e)
    assert tipicas(f)["V1 com P3"].tipo == lgm.SIMPLES
    assert any("saíram com chapa simples" in a and "V1" in a for a in f.avisos)


def test_a_ligacao_do_modelo_vale_no_lugar_da_tipica(g):
    inclinar(g, g.v2, 1.2)
    fazer(g, lgm.SIMPLES, g.v2, g.e.pilares[3])
    f = fb.fabricacao(g.e)
    assert set(tipicas(f)) == {"V2 com P5", "V2 com P6"}


def test_a_vizinha_horizontal_do_mesmo_no_divide_os_parafusos(g):
    """A V2 horizontal até o P5 e outra viga que desce dele: as duas se prendem na mesma alma pelos mesmos parafusos."""
    from estructo.modelo import elementos as el
    g.v2.pontos = [(0.0, 5.0), (6.0, 5.0)]
    v = el.Viga(nome="V9", pontos=[(6.0, 5.0), (12.0, 5.0)], perfil=g.v2.perfil)
    inclinar(g, v, 0.006)                                    # 1 mm por metro: o desencontro nas chapas fica dentro do acerto
    g.mez.vigas.append(v)
    f = fb.fabricacao(g.e)
    t = tipicas(f)
    assert {"V2 com P5", "V9 com P5", "V9 com P6"} <= set(t) and "V2 com P4" not in t
    assert sum("PF" in t[n].criadas for n in ("V2 com P5", "V9 com P5")) == 1


def test_viga_que_chega_a_viga_inclinada(g):
    """A V3 chega à alma da V1, que desce pouco: chapa simples, com o recorte das mesas."""
    inclinar(g, g.v1, 0.12)
    f = fb.fabricacao(g.e)
    x = tipicas(f)["V3 com V1"]
    assert x.tipo == lgm.SIMPLES and x.recortes
    assert not any("sem lugar" in a for a in f.avisos)


def test_a_viga_da_ponta_do_pilar_nao_se_apoia_na_que_segue(g):
    from estructo.modelo import elementos as el
    g.v2.pontos = [(0.0, 5.0), (6.0, 5.0)]
    v = el.Viga(nome="V9", pontos=[(6.0, 5.0), (12.0, 5.0)], perfil=g.v2.perfil)
    inclinar(g, v, 1.2)
    g.mez.vigas.append(v)
    assert not any("V2 com V9" in n or "V9 com V2" in n for n in tipicas(fb.fabricacao(g.e)))


def test_sem_viga_inclinada_nem_pilar_u_nada_muda(g):
    f = fb.fabricacao(g.e)
    assert not tipicas(f)
    assert lt.montar(g.e, fb.regras(g.e)).edificio is g.e


def test_as_tipicas_saem_iguais_a_cada_vez(g):
    inclinar(g, g.v2, 1.2)
    a, b = (md.montar(g.e) for _ in range(2))
    assert a.ligacoes and [x.nome for x in a.ligacoes] == [x.nome for x in b.ligacoes]
    assert a.o.f.edificio.ligacoes_metalicas == b.o.f.edificio.ligacoes_metalicas


def test_numerar_com_ligacao_tipica_fica_em_dia(g):
    """As peças da típica não estão no modelo: a marca delas se guarda, e a lista não as leva ao desenho (AS.2)."""
    from estructo.aplicacoes import numerar_pecas as np_
    from estructo.modelo import comandos as cm
    inclinar(g, g.v2, 1.2)
    g.h.executar(np_.numerar(g.e))
    with pytest.raises(cm.ComandoRecusado, match="em dia"):
        np_.numerar(g.e)
    assert not any(i.startswith("tipica:") for x in np_.linhas(g.e) for i in x.ids)


def test_inclinar_a_viga_nao_muda_a_conta_dos_parafusos(g):
    """Seis por chapa de topo, com os do P5 comuns às duas pontas, na horizontal e na inclinada."""
    g.mez.vigas.remove(g.v3)

    def parafusos():
        return sum(i.quantidade for i in pc.quadro(g.e).grupos[pc.PARAFUSOS] if i.peca == "Parafuso")
    antes = parafusos()
    inclinar(g, g.v2, 1.2)
    assert parafusos() == antes
    docs, _avisos = md.documentos(g.e)
    assert docs


def test_aco_fora_da_lista_das_macros_vale_nas_chapas(g):
    """O critério aceita aços que a macro não oferece: as típicas saem do mesmo jeito, com ele nas chapas."""
    inclinar(g, g.v2, 0.6)
    r = fb.Regras(aco_chapas="NBR 7007 AR 350")
    assert r.aco_chapas not in lgm.ACOS
    x = lt.montar(g.e, r)
    assert not x.sem_lugar and not x.sem_topo and len(x.edificio.ligacoes_metalicas) == 3               # a V2 com P4, P5 e P6
    assert {c.aco for c in x.edificio.chapas_metalicas} == {"NBR 7007 AR 350"}


@pytest.mark.parametrize("baixa, alta, tipo", [("W 310 × 38,7", "W 410 × 60,0", lgm.TOPO), ("W 200 × 26,6", "W 250 × 32,7", lgm.SIMPLES)])
def test_vigas_de_alturas_diferentes_no_mesmo_no_nao_sobrepoem_furos(g, baixa, alta, tipo):
    """Nas duas faces da alma do P2 em U, as linhas usuais de parafusos cairiam a poucos milímetros umas das outras. Com lugar para isso, a segunda chapa de
    topo se acerta pelas filas da primeira (D-4200); sem lugar, uma das duas vai de chapa simples, que não atravessa a alma, e a fabricação avisa."""
    for lance in g.p2.lances:
        lance.perfil = 'U 10" × 29,76'
    g.v1.perfil, g.v1.pontos = baixa, [(0.0, 0.0), (6.0, 0.0)]
    g.mez.vigas.append(el.Viga(nome="V9", pontos=[(6.0, 0.0), (12.0, 0.0)], perfil=alta))
    f = fb.fabricacao(g.e)
    no = {n: x.tipo for n, x in tipicas(f).items() if n.endswith("com P2")}
    assert sorted(no.values()) == sorted([lgm.TOPO, tipo])
    assert any("chapa simples, que não transmite momento" in a for a in f.avisos) == (tipo == lgm.SIMPLES)
    assert not any("furo cortando" in a or "sem furo" in a for a in f.avisos)
    for c in f.edificio.chapas_metalicas:
        q = [(x, y) for x, y, *_r in pa.furos_dos_parafusos(f.edificio, c)]
        assert all(math.dist(a, b) * 1000 > 2.7 * 19.05 - 0.1 for i, a in enumerate(q) for b in q[:i])


@pytest.mark.parametrize("torta", [False, True])
def test_o_aviso_diz_por_que_a_tipica_nao_coube(g, torta):
    """MET.28e: parafuso de 1" numa viga de 76,2 mm. Duas bordas mínimas de 1,25 d somam 63,5; sem as duas mesas, de 6,9, a alma tem 62,4."""
    pilar_u(g, math.pi)
    g.v1.perfil = 'U 3" × 6,10'
    if torta:
        inclinar(g, g.v1, 1.2)
    f = fb.fabricacao(g.e, [Criterio("metalicas_detalhe_parafuso", '1"', "edifício", g.e.id)])
    aviso = next(a for a in f.avisos if "sem lugar para a ligação típica" in a)
    assert "V1 (não cabe parafuso" in aviso and "V1 com" not in aviso
