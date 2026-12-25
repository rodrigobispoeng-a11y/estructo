"""VI.11f4e (25/12/2026): três diferenças da OBRA-10 com o TQS. Listagens e LDF sintéticos, no layout do TQS; contas à mão.

D-2987: «TRANSIC» no DIMENSOES do LDF é o «viga de transição: sim» do TQS, que vira a marca «Sempre» da viga.
D-2988: o pedaço curto da viga além do pilar da ponta não é balanço na mesa colaborante (NBR 6118, 14.6.2.2).
- Pórtico: viga 15 × 50 entre pilares de 40 cm com centros em 0 e 12,00 m, laje de um lado, ℓ entre os centros. Sem
  continuidade a = ℓ = 12,00 e a aba é 0,1·a = 1,20 m; com um balanço a = 0,75·ℓ = 9,00 e a aba é 0,90 m.
- Dimensionamento (caso da D-2305): zona de negativos k = 2 pontos de 0,50 m, a = 2·1,00 e aba do extremo 0,1·a = 0,20 m; se o
  pedaço contasse como balanço, o apoio não seria extremo e ficaria a aba do vão, 0,40 m.
D-2989: o RELGER e o VGESFS numeram o balanço «1B» e «3B», com um bloco próprio de flexão, e o «Asw[C+T]» do RELGER
soma a suspensão «AsSus»: 7,1 − 3,9 = 3,2 cm²/m; nunca abaixo da mínima.
"""
import math
from dataclasses import replace

import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Pavimento
from estructo.modelo import elementos as el
from estructo.tqs import comparar_vigas as cv
from estructo.tqs import resultados_vigas as rv
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf
from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, VIGA, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

from test_importar_ldf import BASE, FATOR, TOPO
from test_portico_espacial import _pilar, _projeto, _secao

CURTA = "portico_mesa_ponta_curta"


# ---------------------------------------------------------------------------------------------------------- D-2987
def _transicoes(dims_vt1):
    topo = TOPO.replace("VT1 S1 15.0/50.0 S2 12.0/30.0 TOR 100.00", dims_vt1)
    assert dims_vt1 in topo
    ed, _ = edificio_de_ldf("Teste", [PlantaTQS("Topo", "Cobertura", 3.0, 2.0, ler_ldf(topo, FATOR)),
                                      PlantaTQS("Base", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR))], 25.0)
    return {v.nome: v.transicao for p in ed.pavimentos for v in p.vigas}


def test_transic_do_ldf_vira_sempre():
    marcas = _transicoes("VT1 S1 15.0/50.0 S2 12.0/30.0 TOR 100.00 TRANSIC")
    assert marcas["VT1"] == "Sempre"
    assert {m for n, m in marcas.items() if n != "VT1"} == {el.TRANSICAO_VIGA[0]}


def test_sem_a_marca_fica_pela_geometria():
    assert set(_transicoes("VT1 S1 15.0/50.0 S2 12.0/30.0 TOR 100.00").values()) == {el.TRANSICAO_VIGA[0]}


# ---------------------------------------------------------------------------------------------------------- D-2988
def _aba_do_vao(ponta, antes=0.0, criterio=None, p2=(0.40, 0.20, 0.0), em_viga=False):
    """m, a aba da barra do vão da viga que vai de −`antes` a `ponta`, com os pilares em 0 e 12,00."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (12.0, 0.0), (0.0, 2.0), (12.0, 2.0)), start=1):
        if i == 2 and em_viga:
            continue
        b, h, giro = p2 if i == 2 else (0.40, 0.20, 0.0)
        _pilar(ed, f"P{i}", x, y, b, h, fund, fund, angulo=giro)
    if em_viga:                                    # a V1 apoia na V3, entre o P5 e o P6
        for nome, y in (("P5", -1.0), ("P6", 1.0)):
            _pilar(ed, nome, 12.0, y, 0.20, 0.20, fund, fund)
        cob.vigas.append(el.Viga("V3", b=0.20, h=0.60, pontos=[(12.0, -1.0), (12.0, 1.0)]))
    va = el.Viga("V1", b=0.15, h=0.50, pontos=[(-antes, 0.0), (ponta, 0.0)])
    cob.vigas += [va, el.Viga("V2", b=0.15, h=0.50, pontos=[(0.0, 2.0), (12.0, 2.0)])]
    cob.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (12.0, 0.0), (12.0, 2.0), (0.0, 2.0)], espessura=0.10))
    if criterio is not None:
        proj.criterios.append(Criterio(CURTA, criterio, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert s.erros == []
    b = max((x for x in s.barras_de(va.id) if x.origem[0].intervalo), key=lambda x: x.origem[0].intervalo[1] - x.origem[0].intervalo[0])
    d = dict(_secao(s, b).dimensoes)
    return max(d["b_esq"], d["b_dir"])


@pytest.mark.parametrize("ponta, antes, aba", [
    (12.00, 0.0, 1.20),                  # termina no pilar
    (12.25, 0.0, 1.20),                  # 5 cm além da face
    (12.25, 0.25, 1.20),                 # nas duas pontas
    (12.91, 0.0, 0.90),                  # 71 cm: balanço de verdade
    (12.91, 0.25, 0.90),
])
def test_ponta_curta_nao_da_continuidade_no_portico(ponta, antes, aba):
    assert _aba_do_vao(ponta, antes) == pytest.approx(aba, abs=1e-6)


def test_criterio_zero_conta_sempre():
    assert _aba_do_vao(12.25, criterio=0.0) == pytest.approx(0.90, abs=1e-6)


def test_pilar_girado_mede_a_ponta_no_corte_do_eixo():
    """P2 de 20 × 160 a 45°: o eixo sai dele a 0,10·√2 = 0,14 m do centro, e a viga até 12,90 tem 0,76 m livres (> 0,50). Os cantos
    chegam a (0,80 + 0,10)/√2 = 0,64 m, e por eles sobrariam só 0,26 m."""
    assert _aba_do_vao(12.90, p2=(0.20, 1.60, math.pi / 4)) == pytest.approx(0.90, abs=1e-6)


@pytest.mark.parametrize("criterio", [0.0, 0.50])
def test_ponta_alem_de_uma_viga_segue_balanco_no_portico(criterio):
    assert _aba_do_vao(12.40, criterio=criterio, em_viga=True) == pytest.approx(0.90, abs=1e-6)


def _dimensionada(ponta_curta, tipo=PILAR):
    """A viga da D-2305, com 0,05 m livres antes do P1."""
    apoios = (ApoioViga("P1", tipo, -0.1, 0.1), ApoioViga("P2", PILAR, 5.9, 6.1))
    vaos = (VaoViga(0, -0.15, -0.1, None, apoios[0]), VaoViga(1, 0.1, 5.9, *apoios))
    ent = VigaEntrada("V1", "V1", 0.20, 0.50, 6.0, apoios, vaos, mesas=((-0.15, 6.0, 0.40, 0.10, 0.40, 0.10),),
                      ponta_curta=ponta_curta)
    xs = tuple(i / 64.0 for i in range(6 * 64 + 1))
    diag = DiagramaViga("ELU1", ELU, xs, tuple(20.0 * x * (6.0 - x) - 100.0 * (1.0 - x / 6.0) for x in xs),
                        tuple(0.0 for _x in xs))
    par = dm.ParametrosViga(fck=25.0)
    par = replace(par, crit=replace(par.crit, mesa_apoio_extremo_tqs=True))
    res = dm.dimensionar_viga(ent, EsforcoViga("V1", DIGITADO, (diag,)), par)
    return ent, min((s for s in res.flexao if s.md < 0), key=lambda s: abs(s.s)).resultado.sec


@pytest.mark.parametrize("ponta_curta, bf", [(0.50, 60.0), (0.0, 100.0)])
def test_ponta_curta_deixa_o_apoio_extremo_no_dimensionamento(ponta_curta, bf):
    ent, sec = _dimensionada(ponta_curta)
    assert (ent.vao_extremo(ent.apoios[0]) is None) == (ponta_curta == 0.0)
    assert sec.bf == pytest.approx(bf)


def test_ponta_alem_de_uma_viga_segue_balanco_no_dimensionamento():
    ent, sec = _dimensionada(0.50, VIGA)
    assert ent.vao_extremo(ent.apoios[0]) is None and sec.bf == pytest.approx(100.0)


# ---------------------------------------------------------------------------------------------------------- D-2989
def _vao(rotulo):
    return (f"Vao= {rotulo} /L=  2.00 /B= 0.14 /H=  0.50  /BCs= 0.00 /BCi= 0.00 /TpS=  1 /Esp.LS= 0.00 /Esp.LI= 0.00   [M]\n"
            "--Solicitações provenientes de modelo de grelha e/ou pórtico espacial---  Estrut. Nós FIXOS  --- DeltaE=1.00   DeltaD=1.00  ---\n\n")


def _balanco(lado, m, as_):
    return (f"FLEXAO  | M[-]=     {m:.2f} tf* m                | As =   {as_:.2f}   -SRAS-       [   4 B 10.0mm]\n"
            f"{lado} |                           x/d =0.13 | AsL=   0.00   -\n"
            "[tf,cm] | M[-]Min=  120.0      -  x/dMx =0.45 |                           CG=  5.5 cm          |\n"
            "[ cm  ] | Esp,bar=    4.8      -              | Asmin =    1.1 cm2\n\n")


CIS = ("CISALHAMENTO-  Xi    Xf    Vsd   VRd2 MdC Ang. Asw[C] Aswmin Asw[C+T]  Bit  Esp NR AsTrt AsSus            M E N S A G E M\n")

RELGER = ("CLIENTE FICTICIO                      R E L G E R   -  Relatorio geral de vigas         (V26.5.62   )     Pg   1\n"
          "Viga=    1  V1                             Eng.E=Nao /Eng.D=Nao /Repet= 1 /NAnd= 1 /Red V Ext=Nao /Fat.Alt=1.00 /Cob/S=2.5 0.0 CM\n\n"
          + _vao("1B") + _balanco("BAL.ESQ", 3.45, 2.63)
          + CIS + "[tf,cm]        0.- 190.   3.61  32.61   1  45.    0.0    1.6      1.6  5.0 22.0  2   0.0   0.8\n\n"
          + _vao("2 ") +
          "FLEXAO-| E S Q U E R D A                         | M E I O   D O    V A O                     | D I R E I T A\n"
          "       | M.[-] =      3.0 tf* m                  | M.[+] Max=      2.0 tf* m - Abcis.= 100    | M.[-] =      4.0  tf* m\n"
          "[tf,cm]| As =   2.40  -SRAS-   [  3 B 10.0mm]    | AsL=   0.00   ------                       | As =   3.10  -SRAS- [  4 B 10.0mm]\n"
          "       | AsL=   0.00  ------       x/d  =0.12    | As =   1.50   -SRAS-  [  2 B 10.0mm ]      | AsL=   0.00  ------     x/d  =0.15\n\n"
          + CIS + "[tf,cm]        0.- 100.   9.00  32.61   1  45.    3.2    1.6      7.1  6.3 10.0  2   0.0   3.9\n"
          "             100.- 200.   4.00  32.61   1  45.    0.5    1.6      1.6  5.0 22.0  2   0.0   0.0\n\n"
          + _vao("3B") + _balanco("BAL.DIR", 4.20, 3.25)
          + CIS + "[tf,cm]        0.- 190.   4.50  32.61   1  45.    0.0    1.6      9.9  5.0 22.0  2   0.0   0.0\n\n")


def test_relger_le_os_balancos_dos_dois_lados():
    vaos = rv.ler_relger(RELGER).vigas["V1"].vaos
    assert [(v.numero, v.balanco, v.comprimento, v.b, v.h) for v in vaos] == [
        (1, True, 2.0, 0.14, 0.50), (2, False, 2.0, 0.14, 0.50), (3, True, 2.0, 0.14, 0.50)]
    esq, meio, dir_ = vaos
    # o negativo do balanço da esquerda está no apoio da direita dele, e vice-versa
    assert (esq.esquerda, esq.vao, esq.direita.m, esq.direita.as_, esq.direita.barras) == (None, None, -3.45, 2.63, "4 B 10.0mm")
    assert (dir_.direita, dir_.vao, dir_.esquerda.m, dir_.esquerda.as_, dir_.esquerda.regime) == (None, None, -4.20, 3.25, "SRAS")
    assert (meio.esquerda.as_, meio.vao.as_, meio.direita.as_) == (2.40, 1.50, 3.10)
    # os trechos do balanço ficam nele: antes caíam no vão anterior (9,9 na «V1» vão 2)
    assert [[t.asw_ct for t in v.cisalhamento] for v in vaos] == [[1.6], [7.1, 1.6], [9.9]]


def test_vgesfs_le_o_balanco():
    def serie(x):
        return "  ".join(f"{x * i:8.3f}" for i in range(13))
    texto = ("CLIENTE FICTICIO                    V G E S F S   - Calculo de Esforcos Solicitantes em Vigas  (V12  )\n"
             "CAD / Vigas                 VIGA:        1   - V1\n"
             "   VAO    COMPRIM.  LARGURA    ALTURA  B COLAB.S.B COLAB.I.TIPO SECAO\n"
             "    1B      2.000     0.140     0.500     0.000     0.000     1.000\n"
             "    2       4.000     0.140     0.500     0.000     0.000     1.000\n\n"
             + "".join(f"{g} {c}. VAO= {n:<2} {serie(x)}\n\n" for n, x in (("1B", 0.1), ("2", 0.2)) for g in "QM" for c in ("MN", "MX")))
    v1, v2 = rv.ler_vgesfs(texto.encode("latin-1"))[0]["V1"].vaos
    assert (v1.numero, v1.comprimento, v1.m_min[12], v1.q_max[12]) == (1, 2.0, 1.2, 1.2)
    assert (v2.numero, v2.comprimento, v2.m_min[12]) == (2, 4.0, 2.4)


def test_asw_comparado_sem_a_suspensao():
    meio, balanco = rv.ler_relger(RELGER).vigas["V1"].vaos[1:]
    assert cv._asw_sem_suspensao(meio.cisalhamento[0]) == pytest.approx(3.2)             # 7,1 − 3,9
    assert cv._asw_sem_suspensao(meio.cisalhamento[1]) == pytest.approx(1.6)             # sem suspensão: como lido
    assert cv._asw_sem_suspensao(replace(meio.cisalhamento[0], as_suspensao=6.5)) == pytest.approx(1.6)   # mín
    assert cv._asw_sem_suspensao(balanco.cisalhamento[0]) == pytest.approx(9.9)
