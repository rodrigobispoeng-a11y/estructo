"""Escada lisa no 3D (frente «Detalhe de armadura em 3D», P.4e3d2e, fatia 5a, 24/11/2026): a armação da rotina de
escadas do Eng. Rodrigo (D-541) colocada em 3D, com o lance e os apoios do corte A-A (D-554). Oráculos à mão no próprio
teste, na escada E1 do edifício-modelo (as contas da armação estão em `test_escada_rotina_d541.py`)."""
import math

import pytest

from estructo.aplicacoes import escada_aplicacao as ea
from estructo.colisao import colocacao as co
from estructo.colisao import ocorrencias as oc


def _plano(pontos):
    return [c for p in pontos for c in p]


@pytest.fixture(scope="module")
def e1():
    from tools.exemplo_3d import projeto_exemplo
    e = projeto_exemplo().edificios[0]
    pav = next(p for p in e.pavimentos if p.escadas)
    return co.do_documento(ea.novo(ea.dados_da_escada(e, pav, pav.escadas[0])))


def test_principal_e_negativa_a_mao(e1):
    """E1: b = 1,20, h = 0,12, c = 0,025; N1 e N3 ø8, 9 barras cada (1 + ⌈115/15⌉). Eixo x = s do corte A-A, y na
    largura, z do perfil. À mão:
    - N1 de y = c + ø/2 = 0,029 a 1,20 − 0,029 = 1,171, os pontos da rotina: gancho para cima no pé
      (−0,071; −0,021), (−0,071; −0,091), (0,026727; −0,091), (4,546; 2,814247) e gancho para baixo (4,546; 2,744247);
    - N3 (negativa do pé): as pernas das pontas caem no mesmo s da N1 (xa = −0,071); cada N3 fica ao lado da N1 da
      mesma posição, (8 + 8)/2 + 1 (folga da corda das dobras) = 9 mm: y = 0,029 + 0,009 = 0,038; a última pelo
      outro lado, 1,171 − 0,009 = 1,162."""
    b = {x.id: x for x in e1.barras}
    assert len([k for k in b if k.startswith("N1#")]) == 9 and len([k for k in b if k.startswith("N3#")]) == 9
    esperado = [(-0.071, -0.021), (-0.071, -0.091), (0.026727, -0.091), (4.546, 2.814247), (4.546, 2.744247)]
    assert _plano(b["N1#1"].pontos) == pytest.approx(_plano([(s, 0.029, z) for s, z in esperado]), abs=1e-9)
    assert b["N1#9"].pontos[0][1] == pytest.approx(1.171)
    assert b["N3#1"].pontos[0] == pytest.approx((-0.071, 0.038, -0.099), abs=1e-9)
    assert b["N3#9"].pontos[0][1] == pytest.approx(1.162)


def test_distribuicao_apoiada_na_principal_a_mao(e1):
    """N2 ø6,3: 26 barras na linha do eixo da N1 de s = 0 à face da V7 (4,425), a meio passo das pontas:
    s = 0,5 × 4,425/26 = 0,0850962, z = s·tg α − (h − a)·u = 0,0850962 × 0,642857 − 0,091 × 1,188808 = −0,0534774;
    centro a (8 + 6,3)/2 = 7,15 mm na normal (−sen α; cos α) = (−0,540758; 0,841178): (0,0812297; −0,0474625);
    de fora a fora 1,15 (y de 0,02815 a 1,17185 no eixo); ganchos de 5 cm para cima: perna no eixo 5 − 0,63 = 4,37 →
    (0,0812297 − 0,0236311; −0,0474625 + 0,0367595) = (0,0575986; −0,0107030)."""
    n2 = [x for x in e1.barras if x.marca == 2]
    assert len(n2) == 26
    p = n2[0].pontos
    assert _plano(p) == pytest.approx([0.0575986, 0.02815, -0.0107030, 0.0812297, 0.02815, -0.0474625,
                                       0.0812297, 1.17185, -0.0474625, 0.0575986, 1.17185, -0.0107030], abs=2e-6)
    tg = 18 / 28
    assert math.dist(p[1], p[0]) == pytest.approx(0.0437, abs=1e-9)
    assert (p[1][2] - p[0][2]) / (p[0][0] - p[1][0]) == pytest.approx(1 / tg, rel=1e-6)    # perna na normal


def test_lance_e_apoios_numa_peca_sem_conflito(e1):
    """O lance e os apoios (V6, L4 no pé; V7, L5 no topo) numa peça só, como no corte do detalhe; a armação da rotina
    sem conflito grave (ponta do gancho da N1 no pé a 2,1 cm do topo: aceito, 1,5 cm nas lajes, D-554 item 4)."""
    assert [h.id for h in e1.hospedeiros] == ["E1"]
    assert [o for o in oc.verificar(e1.barras, e1.hospedeiros, e1.contatos) if o.severidade != "leve"] == []
