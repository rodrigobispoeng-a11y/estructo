"""AS.4n (D-3737): o banzo partido nos nós da tesoura flamba de lado como se fosse uma barra só. Vão de 12 m, painéis de 1,50 m e altura de 0,50 m no apoio;
os comprimentos são as somas dos painéis, feitas aqui."""
from __future__ import annotations

import math

import pytest

from estructo.aco import verificacao_edificio as ve
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.elementos import LancePilar, Pilar
from tests.test_macros_metalicas_met20d import PASSO, VAO, H, Pavimento, _galpao, _por, _superiores, _tesoura

R = (6.0 ** 2 + 1.5 ** 2) / (2 * 1.5)                           # 12,75 m


def _z(x: float) -> float:
    """O arco do banzo superior, com 6,50 m nos apoios e 8,00 m no meio."""
    return 8.0 - R + math.sqrt(R * R - (x - 6.0) ** 2)


NOS = [(1.5 * k, _z(1.5 * k)) for k in range(9)]
PAINEIS = [math.dist(p, q) for p, q in zip(NOS, NOS[1:])]
MEIO_ARCO, ARCO = sum(PAINEIS[:4]), sum(PAINEIS)


def _pronta(contorno, contraventada_em=None, tercas=True, **valores):
    """As quatro tesouras com terças e, em `contraventada_em` (m), uma diagonal do nó da primeira ao apoio da segunda. → (peças do banzo da 2ª, por chave)"""
    p, e = _galpao()
    t = _tesoura(e, contorno=contorno, **valores)
    if tercas:
        _por(e, cj.TERCAS, base=_superiores(t))
    if contraventada_em is not None:
        z = max(q[2] for b in e.barras_metalicas if b.funcao == "Banzo" for q in (b.inicio, b.fim) if math.dist(q[:2], (contraventada_em, 0.0)) < 1e-6)
        e.barras_metalicas.append(bm.BarraMetalica(nome="X1", inicio=(contraventada_em, 0.0, z), fim=(0.0, PASSO, H + 0.5), perfil='L 2" × 3/16"',
                                                   funcao="Contraventamento"))
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    ids = {i: k[2:] for k, i in t.barras.items() if k.startswith("2|B")}
    return {ids[x.elemento_id]: x for x in r.perfis if x.elemento_id in ids}


def test_o_arco_de_barras_retas_sem_contraventamento_flamba_inteiro():
    """As terças sozinhas não seguram: vale o arco todo, 12,49 m, e não o painel de 1,50 m a 1,65 m. No plano, cada painel segue entre os nós dele."""
    x = _pronta(cj.ARCO)
    for k, painel in enumerate(PAINEIS, 1):
        assert x[f"BS{k}"].flambagem == pytest.approx((painel, ARCO), abs=2e-3)
        assert x[f"BS{k}"].destravado == pytest.approx(ARCO, abs=2e-3) and not x[f"BS{k}"].ok


def test_contraventado_so_no_meio_flamba_na_metade():
    x = _pronta(cj.ARCO, contraventada_em=6.0)
    assert [x[f"BS{k}"].flambagem[1] for k in range(1, 9)] == pytest.approx([MEIO_ARCO] * 8, abs=2e-3)


def test_contraventado_fora_do_meio_cada_lado_tem_o_seu():
    x = _pronta(cj.ARCO, contraventada_em=3.0)
    dois, seis = sum(PAINEIS[:2]), sum(PAINEIS[2:])
    assert [x[f"BS{k}"].flambagem[1] for k in range(1, 9)] == pytest.approx([dois] * 2 + [seis] * 6, abs=2e-3)


def test_o_banzo_inferior_em_arco_nao_e_seguro_pelas_tercas():
    """Mesmo com a cobertura contraventada: nada chega de lado ao banzo de baixo."""
    x = _pronta(cj.ARCO, contraventada_em=6.0, inferior=cj.PARALELO)
    assert all(x[f"BI{k}"].flambagem[1] == pytest.approx(ARCO, abs=2e-3) for k in range(1, 9))


@pytest.mark.parametrize("contraventada, comprimento", [(None, 2 * math.hypot(6.0, 0.6)), (6.0, math.hypot(6.0, 0.6))])
def test_a_cumeeira_de_duas_aguas_so_trava_com_contraventamento(contraventada, comprimento):
    """Inclinação de 10 %: 6,03 m por água."""
    x = _pronta(cj.DUAS_AGUAS, contraventada)
    assert [x[k].flambagem[1] for k in ("BS1", "BS2")] == pytest.approx([comprimento] * 2, abs=2e-3)


@pytest.mark.parametrize("alma, eixo", [("De pé", 1), ("Deitada", 0)])
@pytest.mark.parametrize("inclinacao", [0.10, 0.20, 0.50, 1.20])
def test_a_cumeeira_ingreme_e_a_alma_deitada(alma, eixo, inclinacao):
    """Com a alma deitada, a flambagem de lado é no outro eixo da seção; com 120 %, os dois banzos fazem mais de 90° na cumeeira."""
    x = _pronta(cj.DUAS_AGUAS, alma=alma, inclinacao=inclinacao, banzo_superior="W 150 × 22,5")
    assert [x[k].flambagem[eixo] for k in ("BS1", "BS2")] == pytest.approx([2 * math.hypot(6.0, 6.0 * inclinacao)] * 2, abs=2e-3)


def test_o_arco_de_painel_longo_com_a_alma_deitada():
    """Flecha de 3 m em quatro painéis de 3 m: R = (6² + 3²)/6 = 7,5 m, e quinas de 24° a 30°. Passava com 3 m e, com o arco inteiro, não passa."""
    z = [3.0 - 7.5 + math.sqrt(7.5 ** 2 - (3.0 * k - 6.0) ** 2) for k in range(5)]
    arco = sum(math.hypot(3.0, b - a) for a, b in zip(z, z[1:]))
    x = _pronta(cj.ARCO, alma="Deitada", flecha=3.0, painel=3.0, inferior=cj.PARALELO, banzo_superior="W 150 × 13,0", banzo_inferior="W 150 × 13,0")
    assert [x[f"BS{k}"].flambagem[0] for k in range(1, 5)] == pytest.approx([arco] * 4, abs=2e-3)
    assert not x["BS1"].ok


def test_a_tesoura_de_altura_zero_acaba_no_apoio():
    """No encontro do banzo superior com o inferior a treliça acaba: um não continua o outro."""
    x = _pronta(cj.DUAS_AGUAS, altura=0.0, inclinacao=0.2)
    assert x["BS1"].flambagem[1] == pytest.approx(2 * math.hypot(6.0, 1.2), abs=2e-3) and x["BI1"].flambagem[1] == pytest.approx(VAO, abs=2e-3)


def test_a_ponta_solta_do_beiral_conta_como_balanco():
    """Sem terças, a ponta do beiral não tem nada: K = 2,1 (NBR 8800, Anexo E, valor recomendado do balanço) no trecho solto, que aqui é o
    banzo todo com os dois beirais."""
    beiral = 0.8 * PAINEIS[0] / 1.5                              # segue a inclinação do primeiro painel
    x = _pronta(cj.ARCO, tercas=False, beiral=0.8)
    assert [x[f"BS{k}"].flambagem[1] for k in (1, 4, 8)] == pytest.approx([2.1 * (ARCO + 2 * beiral)] * 3, abs=5e-3)


def test_o_pilar_no_meio_segura_o_banzo_que_ele_recebe():
    """O pilar que chega ao nó da emenda conta como ponta presa, como na ponta da tesoura."""
    p, e = _galpao()
    base, cobertura = e.pavimentos[0], e.pavimentos[1]
    topo = Pavimento("Topo", H + 1.5, 1.5, "Topo")
    e.pavimentos.append(topo)
    for j in range(4):
        q = Pilar(nome=f"M{j}", x=VAO / 2, y=j * PASSO, nasce_pavimento_id=base.id, morre_pavimento_id=topo.id)
        q.lances = [LancePilar(cobertura.id, perfil="HP 250 × 62,0"), LancePilar(topo.id, perfil="HP 250 × 62,0")]
        e.pilares.append(q)
    t = _tesoura(e, contorno=cj.ARCO, inferior=cj.PARALELO)
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    kl = {x.elemento_id: x.flambagem[1] for x in r.perfis}
    assert [kl[t.barras[f"2|BI{k}"]] for k in range(1, 9)] == pytest.approx([MEIO_ARCO] * 8, abs=2e-3)
