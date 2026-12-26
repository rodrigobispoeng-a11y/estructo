"""VI.11l (D-2306, 14/12/2026): VSd do vão lido nos 13 pontos entre os eixos dos apoios, como o CAD/Vigas do TQS V26.

Achado (obra-padrão, RELGER × VGESFS): o «Vsd» de cada vão do RELGER é 1,4 × o maior |Q| dos 13 pontos da VGESFS, que
vão de eixo a eixo dos apoios (Tipo V5 vão 1: máx |Q| 3,922 tf no ponto 12 → Vsd 54,9 kN; Piso 2 V9 vão 1: 29,3 kN no
ponto 10). Por isso o TQS fica acima do Estructo onde o maior cortante está no eixo (o Estructo lia entre as faces) e
abaixo onde há um pico entre dois pontos (Tipo V9 vão 1: pico de 25,7 kN em y = 4,55, entre os pontos 10 e 11, que o
TQS não lê; Vsd 32,1 × 36,4 kN).

Caso de cálculo (oráculo à mão, kN e m): viga 20 × 50 biapoiada, eixos em 0 e 6,00 (P1 −0,10 a 0,10; P2 5,90 a 6,10),
ELU digitado V(x) = 40·(3 − x) mais uma carga concentrada de 30 kN em x = 0,75 (V salta de 30 ali).
1. Entre as faces (antes): o maior |V| é na face de P1, V(0,10) = 40·2,90 + 30 = 146 kN.
2. 13 pontos de eixo a eixo (L/12 = 0,50): ponto 0 (eixo de P1, lado de dentro) V(0+) = 120 + 30 = 150 kN; ponto 12,
   V(6−) = −120; o maior é 150 kN.
3. Sem a carga concentrada e com um pico estreito: ver `test_pico_entre_pontos_nao_e_lido`.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

PASSO = 1.0 / 64.0


def _entrada():
    apoios = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 5.9, 6.1))
    return VigaEntrada("V1", "V1", 0.20, 0.50, 6.0, apoios, (VaoViga(1, 0.1, 5.9, apoios[0], apoios[1]),))


def _esforco():
    xs = [i * PASSO for i in range(int(round(6.0 / PASSO)) + 1)]
    pts = []
    for x in xs:
        if abs(x - 0.75) < 1e-12:
            pts += [(x, 40.0 * (3.0 - x) + 30.0), (x, 40.0 * (3.0 - x))]
        else:
            pts.append((x, 40.0 * (3.0 - x) + (30.0 if x < 0.75 else 0.0)))
    diag = DiagramaViga("ELU1", ELU, tuple(p[0] for p in pts), tuple(0.0 for _p in pts), tuple(p[1] for p in pts))
    return EsforcoViga("V1", DIGITADO, (diag,))


def _vsd(pontos):
    par = replace(dm.ParametrosViga(fck=25.0), cortante_pontos_leitura=pontos)
    res = dm.dimensionar_viga(_entrada(), _esforco(), par)
    return res.cortante[0].vsd


def test_antes_entre_as_faces():
    assert _vsd(0) == pytest.approx(40.0 * 2.90 + 30.0, abs=1e-6)          # 146 kN


def test_treze_pontos_de_eixo_a_eixo():
    assert _vsd(13) == pytest.approx(150.0, abs=1e-3)                       # ponto 0, no eixo de P1


def test_pico_entre_pontos_nao_e_lido():
    ent = _entrada()
    xs = (0.0, 0.40, 0.45, 0.46, 0.60, 6.0)                                # pico de 200 só entre 0,45 e 0,46
    vs = (100.0, 100.0, 200.0, 100.0, 100.0, -100.0)
    env = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, xs, (0.0,) * 6, vs),)).envoltoria(ELU)
    v = ent.vaos[0]
    # pontos em 0, 0,5, 1,0 ...: em 0,5 V = 100 − (0,5 − 0,46)/(0,60 − 0,46)·0 = 100 (o pico fica entre os pontos 0 e 1)
    assert dm.vsd_nos_pontos(env, v, 13) == pytest.approx(100.0, abs=1e-6)


def test_ponta_sem_amostra_no_eixo_nao_mistura_o_vao_vizinho():
    """Envoltória sem amostra no eixo do apoio interno (6,00): a última do vão 1 em 5,85 (V = −100, inclinação −40/m)
    e a 1ª do vão 2 em 6,15 (+100). Interpolar por cima do apoio daria V(6,00) = 0; o valor certo no eixo é a reta do
    próprio vão: −100 − 40·0,15 = −106 kN (oráculo à mão)."""
    apoios = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 5.9, 6.1), ApoioViga("P3", PILAR, 11.9, 12.1))
    ent = VigaEntrada("V1", "V1", 0.20, 0.50, 12.0, apoios,
                      (VaoViga(1, 0.1, 5.9, apoios[0], apoios[1]), VaoViga(2, 6.1, 11.9, apoios[1], apoios[2])))
    xs = (0.0, 3.0, 5.45, 5.85, 6.15, 12.0)
    vs = (20.0, 0.0, -84.0, -100.0, 100.0, -20.0)
    env = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, xs, (0.0,) * 6, vs),)).envoltoria(ELU)
    assert dm.vsd_nos_pontos(env, ent.vaos[0], 13) == pytest.approx(106.0, abs=1e-6)


def test_ponto_em_cima_da_carga_le_os_dois_lados_do_salto():
    """Revisão de 26/12/2026. Viga de 6 m com 60 kN a 2,50 m (o ponto 5 dos 13, L/12 = 0,50), sem carga distribuída: V = 60·3,5/6 = 35 kN antes da
    carga e −25 kN depois. Com o trecho de antes zerado fora do salto, só a leitura dos dois lados acha os 35 kN, e a viga guardada ao contrário
    (carga a 3,50 m, 25 e −35 kN) dá o mesmo."""
    from types import SimpleNamespace as NS
    vao = _entrada().vaos[0]
    direta = NS(x=(0.0, 2.4, 2.5, 2.5, 2.6, 6.0), v_max=(0.0, 0.0, 35.0, 0.0, 0.0, 0.0), v_min=(0.0, 0.0, 0.0, -25.0, 0.0, 0.0))
    ao_contrario = NS(x=(0.0, 3.4, 3.5, 3.5, 3.6, 6.0), v_max=(0.0, 0.0, 25.0, 0.0, 0.0, 0.0), v_min=(0.0, 0.0, 0.0, -35.0, 0.0, 0.0))
    assert dm.vsd_nos_pontos(direta, vao, 13) == pytest.approx(35.0)
    assert dm.vsd_nos_pontos(ao_contrario, vao, 13) == pytest.approx(35.0)
