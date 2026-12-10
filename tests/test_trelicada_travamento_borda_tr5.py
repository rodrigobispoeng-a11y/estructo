"""TR.5 (D-1450): a faixa sem bloco por dentro da qual passa um lado do contorno da laje paralelo a ela é a sobra até a
viga desse lado, não nervura de travamento (VI.10b9, D-1280).

Achado: OBRA-3 R02, Cobertura, L309 (treliçada recortada, canto reentrante em x = 2,053, y = −2,619). O bloco de canto
da fileira do degrau (x 1,658–2,028, y −2,524 a −2,404) se juntava à coluna de blocos do retângulo vizinho (y −2,804 a
−2,404, blocos a partir de x = 2,123) e a folga de 2,028 a 2,123, que é a viga x = 2,053, virava um travamento em
x = 2,075. Na grelha ele virava um toco de 16 cm da quina das vigas até a vigota y = −2,36, que apoiava a vigota ali:
V = 18,8 kN na ponta dela (ELU), contra 8 kN das vizinhas, e a laje era recusada (V 23,5 > VRd1 15,7 kN por vigota).
O .GRE do TQS da R02 não tem barra transversal em x = 2,075 e a vigota y = −2,36 tem 0,574 tf característico (CTNM)
na ponta, como as vizinhas (0,580 e 0,592 tf). Depois da correção: 8,9 kN, a L309 passa.

Casos à mão (vigotas em x, linhas de travamento em y; blocos de 0,40 de largura na transversal):
1. Laje em L, como a L309: contorno (1,0; 0) (4; 0) (4; 2) (0,5; 2) (0,5; 1,0) (1,0; 1,0); o lado x = 1,0 vai de y = 0
   a 1,0 (viga do degrau). Colunas de blocos: B1 y 0,05–0,45 e B2 y 0,75–1,15 com blocos x 1,07–2,00 e 2,10–4,00; bloco
   de canto y 1,05–1,15, x 0,57–0,97 (junta-se à B2, que atravessa o degrau); C1 y 1,25–1,65 com 0,57–2,00 e 2,10–4,00.
   Vigotas em y = 0,50, 1,20 e 1,70.
   - sem o contorno (regra da D-1280): início dos blocos da laje a0 = 0,57; B1 deixa 0,57–1,07 livre, B2 deixa
     0,97–1,07 (entre o bloco de canto e o primeiro bloco); juntas (sobreposição 0,10 ≥ metade de 0,10) dão a faixa
     0,97–1,07: c = 1,02, b = 0,10, de B1 a B2, limites (0,05 — sem vigota antes —; 1,20); a nervura real 2,00–2,10
     atravessa todas as colunas: c = 2,05, b = 0,10, de viga a viga (None);
   - com o contorno: o lado x = 1,0 passa por dentro de 0,97–1,07 (0,975 < 1,0 < 1,065) de y = 0 a 1,0; sobra o trecho
     1,0–1,20, que só toca a vigota de 1,20 (uma ponta): sai. Fica só c = 2,05.
2. Lado do contorno ao longo de parte da nervura (FERNANDO Superior L206 no TQS: a linha do travamento vai só até onde
   começa o lado): contorno (0; 0) (4; 0) (4; 2) (2,05; 2) (2,05; 1,5) (0; 1,5); colunas y 0,05–0,45, 0,55–0,95,
   1,05–1,45 com blocos x 0,07–2,00 e 2,10–3,93 e a coluna y 1,55–1,95 só com 2,10–3,93; vigotas em 0,50, 1,00 e 1,50.
   - sem o contorno: a coluna de cima deixa 0,07–2,10 livre; junta-se à nervura 2,00–2,10 das outras: c = 2,05,
     b = 0,10, None;
   - com o contorno: o lado x = 2,05 (de y = 1,5 a 2,0) está dentro de 2,00–2,10: a linha fica de −∞ (a viga de baixo)
     a 1,5, que liga a viga e as vigotas 0,50, 1,00 e 1,50.
"""
import math

import pytest

from estructo.lajes import trelicada as tl


class _Bloco:
    def __init__(self, x0, x1, y0, y1):
        self.contorno = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _laje_em_l():
    contorno = [(1.0, 0.0), (4.0, 0.0), (4.0, 2.0), (0.5, 2.0), (0.5, 1.0), (1.0, 1.0)]
    blocos = [_Bloco(x0, x1, y0, y1) for y0, y1 in ((0.05, 0.45), (0.75, 1.15)) for x0, x1 in ((1.07, 2.0), (2.1, 4.0))]
    blocos.append(_Bloco(0.57, 0.97, 1.05, 1.15))                         # bloco de canto da fileira do degrau
    blocos += [_Bloco(x0, x1, 1.25, 1.65) for x0, x1 in ((0.57, 2.0), (2.1, 4.0))]
    return contorno, blocos, (0.50, 1.20, 1.70)


def test_canto_reentrante_sem_travamento_sobre_a_viga_do_degrau():
    contorno, blocos, vigotas = _laje_em_l()
    sem = tl.travamentos_dos_enchimentos(blocos, "x", vigotas)
    assert sem == [(1.02, pytest.approx(0.10), (0.05, 1.20)), (2.05, pytest.approx(0.10), None)]   # a regra antiga
    com = tl.travamentos_dos_enchimentos(blocos, "x", vigotas, contorno=contorno)
    assert com == [(2.05, pytest.approx(0.10), None)]


def test_lado_ao_longo_de_parte_da_nervura_corta_a_linha():
    contorno = [(0.0, 0.0), (4.0, 0.0), (4.0, 2.0), (2.05, 2.0), (2.05, 1.5), (0.0, 1.5)]
    blocos = [_Bloco(x0, x1, y0, y1) for y0, y1 in ((0.05, 0.45), (0.55, 0.95), (1.05, 1.45))
              for x0, x1 in ((0.07, 2.0), (2.1, 3.93))]
    blocos.append(_Bloco(2.1, 3.93, 1.55, 1.95))
    vigotas = (0.50, 1.00, 1.50)
    assert tl.travamentos_dos_enchimentos(blocos, "x", vigotas) == [(2.05, pytest.approx(0.10), None)]
    com = tl.travamentos_dos_enchimentos(blocos, "x", vigotas, contorno=contorno)
    assert len(com) == 1
    c, b, (lo, hi) = com[0]
    assert (c, b, lo, hi) == (2.05, pytest.approx(0.10), -math.inf, pytest.approx(1.5))


def test_laje_retangular_nao_muda():
    """Sem lado do contorno por dentro da faixa, o resultado é o da D-1280 (o caso do VI.10b9)."""
    contorno = [(0.0, 0.0), (2.6, 0.0), (2.6, 2.0), (0.0, 2.0)]
    blocos = [_Bloco(x0, x1, y0, y1) for y0, y1 in ((0.05, 0.45), (0.55, 0.95), (1.05, 1.45), (1.55, 1.95))
              for x0, x1 in ((0.07, 1.25), (1.35, 2.53))]
    vigotas = (0.50, 1.00, 1.50)
    assert tl.travamentos_dos_enchimentos(blocos, "x", vigotas, contorno=contorno) == \
        tl.travamentos_dos_enchimentos(blocos, "x", vigotas) == [(1.3, pytest.approx(0.10), None)]
