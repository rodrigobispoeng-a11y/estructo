"""D-3913 (VI.11j5, 26/12/2026): a linha da laje que chega ao eixo da viga acaba nele quando o pilar do outro lado é circular.

Oráculo do TQS V25: FOR0005MSE.GRE da OBRA-9 (só no material privado): junto do P26 (Ø 40), a linha da laje termina no eixo da
V207; a regra da D-2405, de seguir até a face do pilar, foi medida no pilar retangular girado.

Caso da D-2405 com o P5 Ø 60 em (2,90; 2,80) e a V5 em y = 3 (faces em 2,925 e 3,075): na linha x = 3,15, a 0,25 do centro, o
círculo vai de 2,80 − 0,1658 a 2,80 + 0,1658 = 2,9658 (√(0,30² − 0,25²) = 0,1658), do outro lado do eixo da viga e com a face
dela dentro do pilar. Com a regra, a linha que vem de cima não tem nó na face do pilar."""
import math

from estructo import criterios as cr
from estructo.modelo import Criterio
from test_grelha_laje_alem_do_eixo_ate_pilar_d2405 import CENTRO, X, _caso
from tests.test_grelha_pavimento import _gerar


def _na_face(sem_circular):
    proj, ed, cob = _caso(True)
    p5 = next(p for p in ed.pilares if p.nome == "P5")
    p5.forma, p5.y, p5.angulo = "Circular", 2.80, 0.0
    for lc in p5.lances:
        lc.b = lc.h = 0.60
    proj.criterios.append(Criterio("grelha_alem_do_eixo_sem_circular", sem_circular, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    face = 2.80 + math.sqrt(0.30 ** 2 - (X - CENTRO[0]) ** 2)
    return [n for n in s.nos if abs(n.x - X) < 1e-6 and abs(n.y - face) < 0.002]      # o círculo desenhado é um polígono


def test_criterio_ligado_por_padrao():
    assert cr.POR_CHAVE["grelha_alem_do_eixo_sem_circular"].padrao == 1.0


def test_a_linha_acaba_no_eixo_da_viga():
    assert _na_face(1.0) == []


def test_sem_o_criterio_a_linha_segue_ate_o_pilar():
    assert len(_na_face(0.0)) == 1
