"""PB.8b (OBRA-3 V902): cargas em trecho sobrepostas cujo valor muda sobre um pilar.

Cálculo à mão. Viga de 0 a 1000 cm, pilar de 30 cm centrado em 500 (vão 485–515, regra da PB.5b). No Estructo,
G 0,0225 tf/m em [0; 500] e G 0,0225 em [0; 1000]: soma 0,045 em [0; 500] e 0,0225 em [500; 1000]. O TQS corta a
linear na face do pilar e grava 2 casas: 0,02 + 0,02 em [0; 485] e 0,02 em [515; 1000]. Por pedaço: [0; 485] 0,045 ×
0,04 (diferença 0,005 ≤ 2 × 0,005); [515; 1000] 0,0225 × 0,02 (0,0025); [485; 500] 0,045 × 0 e [500; 515] 0,0225 × 0
caem sobre o pilar, onde o TQS não tem carga: não se comparam. Iguais. Sem o pilar, [485; 515] difere (0,045 × 0)."""
from estructo.tqs import atualizar_original as ao

ESTRUCTO = [("G", 0.045, 0.0, 500.0), ("G", 0.0225, 500.0, 1000.0)]
TQS = [("G", 0.04, 0.0, 485.0), ("G", 0.02, 515.0, 1000.0)]


def test_valor_que_muda_sobre_o_pilar_nao_conta_o_vao_do_pilar():
    assert ao._cargas_trecho_iguais(ESTRUCTO, TQS, [(485.0, 515.0)])


def test_sem_o_pilar_o_vao_difere():
    assert not ao._cargas_trecho_iguais(ESTRUCTO, TQS)


def test_diferenca_real_fora_do_pilar_continua_diferenca():
    assert not ao._cargas_trecho_iguais(ESTRUCTO, [("G", 0.06, 0.0, 485.0), ("G", 0.02, 515.0, 1000.0)],
                                        [(485.0, 515.0)])
