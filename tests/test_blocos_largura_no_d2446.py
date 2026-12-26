"""D-2446: nó sob o pilar limitado a 0,85 da largura do bloco no MBT do TQS (blocos de 2 estacas do EST-OP-TRANS-5).

Oráculo: BLOCO.LST do TQS V26.8.42 (rodada de 20/12/2026), 2 estacas ø40 a 120 cm, bloco 190 × 70, estaca 5 cm no bloco,
fck 300 kgf/cm², aço 50A, γn 1,2, COEFRED 0,90. FEq, peso próprio, «y» (o x do nó), z e Prin.X como listados.

Conta à mão do B1 (tf, cm): pilar 30 × 40, y = 11,2: a + 2y = 52,4 e b + 2y = 62,4 > 0,85·70 = 59,5. Força 1,2·1,4·(111,1 −
1,8) = 183,6 tf; sen²(37,26°) = 0,3666; 183,6/(52,4·59,5·0,3666) = 0,1606 tf/cm² ≈ TensLimP 160,3 kgf/cm² (com 62,4 daria
153,2 e o nó pararia antes). z = 0,9·(55 − 5 − 5,6) = 39,96 (TQS 39,9); As = 1,2·1,4·55,55·(60 − 7,5)/39,96/4,348 = 28,2
(TQS 28,2). B4 e B8: nem com x = h/2 = 27,5 a tensão cabe (TensPil 163,4 e 172,6 > 160,3) e o nó para em h/2.
"""
from types import SimpleNamespace

import pytest

from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos import mbt_tqs as mb
from estructo.fundacoes.blocos.bielas import braco_tqs
from estructo.fundacoes.blocos.cargas import ELU, Combinacao
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.criterios import parametros
from estructo.normas import materiais_6118 as pm
from estructo.tqs import comparar_fundacoes as cf

TF = 9.80665
# nome: (pilar X, Y, altura (m), FEq, peso próprio (tf), y, z (cm), Prin.X (cm²))
CASOS = {"B1": (0.30, 0.40, 0.55, 111.1, 1.8, 11.2, 39.9, 28.2), "B3": (0.30, 0.40, 0.55, 109.1, 1.8, 10.5, 40.3, 27.5),
         "B4": (0.25, 0.50, 0.55, 126.5, 1.8, 27.5, 32.6, 40.3), "B8": (0.25, 0.50, 0.55, 133.5, 1.8, 27.5, 32.6, 42.5),
         "B9": (0.30, 0.30, 0.55, 65.1, 1.8, 5.5, 42.5, 15.5), "B10": (0.50, 0.25, 0.60, 122.3, 2.0, 7.5, 46.1, 24.3),
         "B11": (0.50, 0.25, 0.60, 115.7, 2.0, 6.7, 46.5, 22.8)}


def _bloco(a, b, h, pp):
    return Bloco("B", ((-0.95, -0.35), (0.95, -0.35), (0.95, 0.35), (-0.95, 0.35)), h,
                 (Estaca("E1", -0.6, 0.0, 0.40), Estaca("E2", 0.6, 0.0, 0.40)),
                 (PilarNoBloco("P", 0.0, 0.0, retangulo(a, b)),), embutimento=0.05, cobrimento=0.03,
                 fck=pm.fck_kgf_tqs(30.0), fyk=pm.fyk_kgf_tqs(500.0), gama=pp * TF / (1.90 * 0.70 * h))


def _car(n, pp=True, f=1.4):
    return Carregamento("ELU", {"P": Esforcos(N=f * n * TF)}, com_peso_proprio=pp, fator_peso_proprio=1.4)


@pytest.mark.parametrize("nome", CASOS)
def test_no_e_tirante_como_o_bloco_lst(nome):
    a, b, h, feq, pp, y, z, as_tqs = CASOS[nome]
    bl = _bloco(a, b, h, pp)
    x, braco = braco_tqs(bl, _car(feq - pp, False, 1.68), h - 0.075, 0.9, 0.85)
    assert (100 * x, 100 * braco) == (pytest.approx(y, abs=0.15), pytest.approx(z, abs=0.1))
    (f,) = mb.faixas(bl, [Combinacao("ELU", ELU, (), _car(feq - pp), False)], 1.2, 0.9, h - 0.075, 0.85)
    assert f.direcao == "x" and f.as_cm2 == pytest.approx(as_tqs, rel=0.005)


def test_sem_o_limite_o_b4_ficava_abaixo_do_tqs():
    a, b, h, feq, pp, *_, as_tqs = CASOS["B4"]
    comb = [Combinacao("ELU", ELU, (), _car(feq - pp), False)]
    (f,) = mb.faixas(_bloco(a, b, h, pp), comb, 1.2, 0.9, h - 0.075)
    assert f.as_cm2 < 0.85 * as_tqs


def test_criterio_e_malha_de_reserva():
    a, b, h, feq, pp, *_, as_tqs = CASOS["B4"]
    p = parametros()
    assert p.largura_no == 0.85
    nec = p.mbt_tqs(_bloco(a, b, h, pp), ar.Necessidades(as_uniforme_x=30.0),
                    [Combinacao("ELU", ELU, (), _car(feq - pp), False)])
    assert nec.as_uniforme_x == pytest.approx(as_tqs, rel=0.005)


def test_placar_nao_conta_a_malha_uniforme_do_bloco_em_faixas():
    nec = ar.Necessidades(faixas=(ar.Faixa("x", 0.0, 22.8),), as_uniforme_x=25.6, as_dist_x=4.6)
    a, b, h, _feq, pp, *_ = CASOS["B11"]
    res = SimpleNamespace(bloco=_bloco(a, b, h, pp), envoltoria=None)

    def _total(avisos):
        item = SimpleNamespace(nome="B11", resultado=res, combinacoes=(), necessidades=nec, ok=True, erro="",
                               armacao=SimpleNamespace(pecas=(), avisos=avisos))
        return cf.blocos_do_estructo(SimpleNamespace(blocos={"B11": item}))["B11"].as_total["x"]
    assert _total(()) == 22.8
    assert _total(("não coube: armado com malha uniforme no fundo (D-2077)",)) == 25.6


def test_b8_continua_com_trelica_e_armadura():
    """O limite não entra no braço da treliça: com ele o B8 (nó em h/2) virava mecanismo e ficava sem armadura."""
    from estructo.fundacoes.blocos.calculo import calcular_bloco
    a, b, h, _feq, pp, *_, as_tqs = CASOS["B8"]
    crit = parametros()
    # caso 15 («Dim») do BLOCO.LST, tf e tf·m: N 128,40, Mx 0,87, My 1,31, Fx 1,204, Fy −0,476
    esf = Esforcos(**{k: 1.4 * v * TF for k, v in dict(N=128.40, Mx=0.87, My=1.31, Vx=1.204, Vy=-0.476).items()})
    car = Carregamento("ELU", {"P": esf}, com_peso_proprio=True, fator_peso_proprio=1.4)
    comb = [Combinacao("ELU", ELU, (), car, False)]
    res = calcular_bloco(_bloco(a, b, h, pp), comb, crit)
    assert [c.erro for c in res.combinacoes] == [None]
    nec = crit.mbt_tqs(res.bloco, ar.necessidades(res, mult_malha=crit.mult_malha), comb)
    assert sum(f.as_cm2 for f in nec.faixas) == pytest.approx(as_tqs, rel=0.005)
