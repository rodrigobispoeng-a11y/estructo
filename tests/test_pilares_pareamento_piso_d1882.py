"""VI.10e (D-1882, 11/12/2026): o TQS numera o lance do pilar pelo PISO do edifício a que ele chega (L.1 = primeiro
piso acima da fundação, que é o piso 0); o P12 da OBRA-7 começa no L.3. A comparação pareia pelo piso, guarda os dados
do lance do Estructo sem par e lê a seção com nome entre aspas da SELEC («'013 '», com espaço).

Oráculos à mão:
- pisos nas cotas 0 (fundação), 3, 6, 9 e 12 m: topo em 6,00 m → piso 2; topo em 6,04 m → piso 2 (tolerância 5 cm);
  topo em 7,50 m → sem piso; cotas repetidas (duas plantas na mesma cota) contam um piso só;
- SELEC sintética do P12 com L.3 e L.4 (o pilar nasce no piso 2): o lance do Estructo do piso 3 pareia com o L.3,
  mesmo sendo o 2º lance dele (o 1º chega ao piso 2, que o TQS não tem);
- linha do P13 da OBRA-7 (copiada à mão, sem o cabeçalho): seção «013», 108 ø16, As 217,1 cm², estribo ø6,3 c/18.
"""
from __future__ import annotations

from estructo.tqs import comparar_pilares as cp
from estructo.tqs import resultados_pilares as rp
from estructo.tqs.comparar_vigas import OK, SEM_PAR

SELEC = """\
PILAR:P12                                                                                                 num: 12 Lances:  3 à   4
-----------------------------------------------------------------------------------------------------------------------------------
Lance  Título         Seção         Área   NFer  Bitola PDD      As   Taxa  Estr   C/  PP  fck   Cobr    T  Lbd    Ni  2OrdM
                       [cm]         [cm2]         [mm]  x y    [cm2]   [%]  [mm]  [cm]    (MPa)  (cm)
   4  TIPO 2          20.x  50.    1000.0    6    10.0  N N      4.7  0.47   5.0  12.0 N  25.0    2.5   4.5  56. 0.0251 ELOL KAPA
   3  TIPO 1          20.x  50.    1000.0    6    12.5  N N      7.4  0.74   6.3  14.0 N  25.0    2.5  51.5  54. 0.2881 ELOL KAPA
-----------------------------------------------------------------------------------------------------------------------------------
PILAR:P13                                                                                                 num: 13 Lances:  3 à  23
-----------------------------------------------------------------------------------------------------------------------------------
  23  RSV              '013 '     20650.0  108    16.0  N N    217.1  1.05   6.3  18.0 S  40.0    3.0   7.2  25. 0.0253 ELZD
"""


def test_piso_do_topo():
    cotas = [0.0, 3.0, 6.0, 9.0, 12.0, 6.0]          # a planta repetida na mesma cota conta uma vez
    assert cp.piso_do_topo(6.0, cotas) == 2
    assert cp.piso_do_topo(6.04, cotas) == 2
    assert cp.piso_do_topo(7.5, cotas) is None
    assert cp.piso_do_topo(0.0, cotas) == 0


def test_selec_com_secao_entre_aspas():
    s = rp.ler_selec(SELEC)["P13"][0]
    assert (s.numero, s.titulo, s.secao) == (23, "RSV", "013")
    assert (s.n_ferros, s.bitola_mm, s.as_cm2) == (108, 16.0, 217.1)
    assert (s.estribo_mm, s.s_cm) == (6.3, 18.0)


def _est(numero, nivel, piso, armadura="6 ø12,5", n=6, phi=12.5, n_topo=None):
    return cp.LanceEstructo(numero, nivel, 50.0, 20.0, n_topo, None, armadura, n, phi, 7.36, "ø6,3 c/14", 800.0,
                            True, "atende", piso=piso)


def test_pareamento_pelo_piso_e_lance_sem_par_guarda_os_dados():
    s = rp.ler_selec(SELEC)
    # o Estructo tem um lance a mais embaixo (chega ao piso 2); o 2º lance (piso 3) é o L.3 do TQS
    est = {"P12": [_est(1, "GAR", 2, "8 ø20", 8, 20.0, n_topo=500.0), _est(2, "TIPO 1", 3), _est(3, "TIPO 2", 4,
                                                                                               "6 ø10", 6, 10.0)]}
    comps, _ = cp.comparar_edificio({"P12": s["P12"]}, {}, {}, est)
    lin = {(x.vao, x.grandeza): x for x in comps[0].linhas}
    assert lin[(3, "Armadura longitudinal")].situacao == OK            # 6 ø12,5 × 6 ø12,5
    assert lin[(4, "Armadura longitudinal")].situacao == OK            # 6 ø10 × 6 ø10
    assert lin[(3, "Lance (título no TQS / nível no Estructo)")].texto_estructo == "TIPO 1"
    # o lance do piso 2, só no Estructo, mantém o N e a armadura
    assert lin[(2, "Lance")].situacao == SEM_PAR
    assert lin[(2, "N topo (G + Q)")].estructo == 500.0 and lin[(2, "N topo (G + Q)")].situacao == SEM_PAR
    assert lin[(2, "Armadura longitudinal")].texto_estructo == "8 ø20"
    assert any("pareado pelo piso" in a and "só no Estructo piso 2" in a for a in comps[0].avisos)


def test_sem_piso_continua_pela_ordem():
    s = rp.ler_selec(SELEC)
    est = {"P12": [_est(1, "TIPO 1", None), _est(2, "TIPO 2", None, "6 ø10", 6, 10.0)]}
    comps, _ = cp.comparar_edificio({"P12": s["P12"]}, {}, {}, est)
    # pela ordem, o 1º lance do Estructo vai para a chave 1, que o TQS não tem (o TQS começa no L.3)
    assert any(x.vao == 1 and x.situacao == SEM_PAR for x in comps[0].linhas)


def test_aco_necessario_do_pilar_pela_lispil_d1883():
    """D-1883, com a D-1885 (12/12/2026): o placar compara o aço NECESSÁRIO calculado pelo TQS, não a SELEC. Sem a
    ASFOCS na pasta, o necessário é o ASnec da LISPIL (o AS das Nb da D-1883 era o efetivo do arranjo).
    LISPIL do Mod-Padrão (tests/test_tqs_resultados_pilares.py): P1 L.1 bitola escolhida 12,5 com ASnec 5,1 cm².
    Limite item 13 = 0,03·5,1 + 0,05 = 0,203 cm²: Estructo 5,25 (|Δ| 0,15) → dentro; 5,40 (|Δ| 0,30) → fora."""
    import dataclasses

    from tests.test_tqs_resultados_pilares import CARPIL, LISPIL
    from tests.test_tqs_resultados_pilares import SELEC as SELEC_MP
    s, li, c = rp.ler_selec(SELEC_MP), rp.ler_lispil(LISPIL), rp.ler_carpil(CARPIL)
    base = cp.LanceEstructo(1, "Térreo", 50.0, 20.0, None, None, "6 ø12,5", 6, 12.5, 5.25, "ø6,3 c/14", 800.0, True,
                            "atende")
    for as_e, sit in ((5.25, OK), (5.40, "fora")):
        comps, _ = cp.comparar_edificio(s, li, c, {"P1": [dataclasses.replace(base, as_cm2=as_e)]})
        ln = next(x for x in comps[0].linhas if x.vao == 1 and x.grupo == "Aço necessário")
        assert ln.tqs == 5.1 and ln.estructo == as_e and ln.situacao == sit
