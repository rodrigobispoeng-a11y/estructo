"""D-1884 (placar VI.10e): blocos e sapatas comparados pelo aço NECESSÁRIO calculado do TQS (regra do Eng. Rodrigo,
11/12/2026: nunca o detalhado), contra o As calculado do Estructo, antes do detalhe.

Listagens sintéticas no formato das do TQS V22.13.2 (BLOCO.LST e DIMSAP.LST), sem o cabeçalho do licenciado.

Oráculos à mão:
- leitura: os números escritos nas listagens abaixo (DIMSAP: o As necessário é a coluna As,det da tabela
  «Armaduras Calculadas», a 9ª; a sapata «S5/S6» repetida vale para os dois nomes);
- Estructo, blocos: faixas x em y = −0,6 (14,0 cm²) e y = +0,6 (15,0 cm²), malha uniforme x 20,0 cm², distribuição x
  3,0 cm² → maior linha x = 15,0; total x = max(14 + 15, 20, 3) = 29,0; em y uma faixa de 8,0 e distribuição 2,0 →
  linha 8,0, total 8,0;
- tolerância (TOLERANCIAS v1, item 13, sem piso de grupo): |E − T| ≤ 0,05 + 0,03·|T| cm²:
  Prin.X 15,2 (c) × a maior linha 15,0 → limite 0,05 + 0,456 = 0,506, |Δ| = 0,2 dentro;
  Prin.Y 6,0 (d) × o total 8,0 → limite 0,05 + 0,18 = 0,23, |Δ| = 2,0 fora;
  sapata S5 X: T = 7,3, E = 7,0 → limite 0,05 + 0,219 = 0,269, |Δ| = 0,3 fora; Y: T = 5,2, E = 5,3 → limite
  0,05 + 0,156 = 0,206, |Δ| = 0,1 dentro.
"""
from __future__ import annotations

from types import SimpleNamespace as NS

from estructo.fundacoes.blocos.armacao import Faixa, Necessidades
from estructo.tqs import comparar_fundacoes as cf
from estructo.tqs import placar
from estructo.tqs import resultados_fundacoes as rf
from estructo.tqs.comparar_vigas import FORA, INFO, OK, SEM_PAR

DIMSAP = """\
 Sapata: S1                           Número     =    1   Repetições:   1

 VERIFICAÇÕES:
 Armaduras Calculadas [tf.m, cm2]:
   *** AVISO: Sapata considerada "Quadrada" (diferença de dimensões):  0.0 <=  9.0 cm
              Armaduras igualadas pela maior.
   rho(%): 0.150
   Sentido       Msd     Mdmin   As,calc   As,calc,corr   Area,sec   As,min,rho   As,min,crit   As,det
         X      1.18      5.84      3.90           3.90     3000.0         4.50          1.50      4.4
         Y      0.91      5.84      4.10           4.10     2945.0         4.42          1.50      4.4

 Armaduras Detalhadas [cm2, cm]:
   Sentido    As,det  As,det/m     nf    bit    esp   Observação
         X       4.4       5.5      7   10.0   12.0
         Y       4.4       5.5      7   10.0   12.0
---------------------------------------------------------------------------------------

 Sapata: S5/S6                        Número     =    5   Repetições:   2

 VERIFICAÇÕES:
 Armaduras Calculadas [tf.m, cm2]:
   rho(%): 0.150
   Sentido       Msd     Mdmin   As,calc   As,calc,corr   Area,sec   As,min,rho   As,min,crit   As,det
         X      5.50      9.41      6.70           6.70     4850.0         7.28          1.50      7.3
         Y      5.53      7.14      4.80           4.80     3470.0         5.21          1.50      5.2

 Armaduras Detalhadas [cm2, cm]:
   Sentido    As,det  As,det/m     nf    bit    esp   Observação
         X       9.9       5.6     11   10.0   12.0
         Y       9.9       5.5      8   10.0   12.0
"""

BLOCO = """\
BLOCO:    7 - B7                                                Retang. (   1x)
| Estacas=  4  fi  =  60.0 | FN=   306.9 | TensLimP=  204.0 |                  |
| Prin.X:   15.2 =   5 {20.0 C/   8.6(c) Prin.Y:    6.0 =   8 {10.0 C/  12.0(d)|
| Susp.X:   25.1 =  24 {12.5 C/  10.0(d) Susp.Y:   25.1 =  24 {12.5 C/  10.0(d)|

BLOCO:    8 - B8                                                Retang. (   1x)
| Estacas=  1  fi  =  40.0 | FN=    13.3 | TensLimP=  343.1 | dmin   =   15.8  |
| Prin.X:    1.1 =   3 {10.0 C/  25.0(d) Prin.Y:    1.1 =   3 {10.0 C/  25.0(d)|
"""


def test_le_as_necessario_da_dimsap():
    s = rf.ler_dimsap(DIMSAP)
    assert set(s) == {"S1", "S5", "S6"}
    assert s["S5"] is s["S6"] and s["S5"].nomes == ("S5", "S6")
    x = s["S1"].aco["X"]
    assert (x.msd_tfm, x.as_calc, x.as_calc_corr, x.as_min_rho, x.as_min_crit, x.as_necessaria) == \
        (1.18, 3.90, 3.90, 4.50, 1.50, 4.4)
    # a tabela detalhada (9,9) não entra: o necessário é o As,det da tabela calculada
    assert s["S5"].aco["X"].as_necessaria == 7.3 and s["S5"].aco["Y"].as_necessaria == 5.2


def test_aco_necessario_do_estructo_por_direcao():
    nec = Necessidades(as_dist_x=3.0, as_dist_y=2.0, as_uniforme_x=20.0,
                       faixas=(Faixa("x", -0.6, 14.0), Faixa("x", 0.6, 15.0), Faixa("y", 0.0, 8.0)))
    a = cf.aco_necessario(nec)
    assert a["as_linha"] == {"x": 15.0, "y": 8.0}
    assert a["as_total"] == {"x": 29.0, "y": 8.0}


def _linhas(comp, grupo):
    return {ln.grandeza: ln for ln in comp.linhas if ln.grupo == grupo}


def test_bloco_concentrada_pela_linha_e_distribuida_pelo_total():
    t = rf.ler_bloco_lst(BLOCO)["B7"]
    e = cf.BlocoEstructo("B7", estacas=4, as_linha={"x": 15.0, "y": 8.0}, as_total={"x": 29.0, "y": 8.0})
    lin = _linhas(cf.comparar_bloco(t, None, e, 0.0), "Aço necessário")
    px = lin["Principal X (uma linha, concentrada)"]
    py = lin["Principal Y (total, distribuída)"]
    assert (px.tqs, px.estructo, px.situacao) == (15.2, 15.0, OK)
    assert (py.tqs, py.estructo, py.situacao) == (6.0, 8.0, FORA)
    assert placar.grandeza("Fundações", "Aço necessário") == "Aço necessário"


def test_bloco_de_uma_estaca_e_sem_par_ficam_fora_do_placar():
    t = rf.ler_bloco_lst(BLOCO)["B8"]
    e = cf.BlocoEstructo("B8", estacas=1, as_linha={"x": 0.0, "y": 0.0}, as_total={"x": 0.0, "y": 0.0})
    assert {ln.situacao for ln in _linhas(cf.comparar_bloco(t, None, e, 0.0), "Aço necessário").values()} == {INFO}
    sem = _linhas(cf.comparar_bloco(rf.ler_bloco_lst(BLOCO)["B7"], None, None, 0.0), "Aço necessário")
    assert {ln.situacao for ln in sem.values()} == {SEM_PAR}


def _sapata(nome, x, y):
    env = {"envoltoria": {"exigido": {"inferior_x": {"req": x}, "inferior_y": {"req": y},
                                      "superior_x": {"req": 99.0}}}}
    return NS(nome=nome, ok=True, erro=None, resultado=NS(motor=env))


def test_sapatas_pela_area_requerida_da_malha_inferior():
    proc = NS(sapatas={"a": _sapata("S5", 7.0, 5.3), "b": _sapata("S9", 1.0, 1.0)})
    est = cf.sapatas_do_estructo(proc)
    assert est["S5"] == {"situacao": "atende", "X": 7.0, "Y": 5.3}
    comps, avisos = cf.comparar_sapatas(rf.ler_dimsap(DIMSAP), est)
    por_nome = {c.nome: c for c in comps}
    assert set(por_nome) == {"S1", "S5", "S6"} and avisos == ["Sapatas só no Estructo: S9"]
    lin = _linhas(por_nome["S5"], "Aço necessário")
    ax, ay = lin["As X (barras paralelas a X)"], lin["As Y (barras paralelas a Y)"]
    assert (ax.tqs, ax.estructo, ax.situacao) == (7.3, 7.0, FORA)
    assert (ay.tqs, ay.estructo, ay.situacao) == (5.2, 5.3, OK)
    # S1 e S6 sem par no Estructo: não entram no placar
    assert {ln.situacao for ln in _linhas(por_nome["S1"], "Aço necessário").values()} == {SEM_PAR}
    assert placar.grandeza("Fundações", "Aço necessário") == "Aço necessário"


# --- lajes (D-1884, decisão do Eng. Rodrigo em 11/12/2026: As/m calculado no pico, sem o consumo) ---------------------
# Oráculo à mão: L102 maciça, TQS +X 8,708 × Estructo max(7,9; 8,6) = 8,6 cm²/m → limite 0,05 + 0,03·8,708 = 0,311,
# |Δ| = 0,108 dentro; −X 6,171 × 5,2 → limite 0,235, |Δ| = 0,971 fora; L101 nervurada fica informativa; L103 sem laje
# no Estructo, sem par.
LAJES_CSV = """\
planta;laje;sinal;dir;As_cm2_m;tipo;intereixo;As_gravado;unid_gravado;Mk;b;d;gama;x_meio;y_meio;angulo;comprimento;largura
02-COBERTURA;L101;+;X;2.372;nervura_T;49.0;1.1621;cm2/nervura;7.3424;9.0;18.594;1.4;1782.5;1959.7;0.0;658.3;695.0
02-COBERTURA;L102;+;X;8.708;macica;;8.7078;cm2/m;3.0655;100.0;12.375;1.4;1329.4;1058.1;0.0;248.0;158.8
02-COBERTURA;L102;-;X;6.171;macica;;6.171;cm2/m;-2.2544;100.0;12.5;1.4;1329.4;1120.0;0.0;248.0;35.0
02-COBERTURA;L103;+;Y;3.000;macica;;3.0;cm2/m;1.0;100.0;8.0;1.4;0;0;90.0;100.0;50.0
"""


def _camada(face, direcao, as_calc, as_min):
    return NS(face=face, direcao=direcao, as_necessaria=max(as_calc, as_min))


def test_lajes_pelo_as_por_metro_no_pico():
    from estructo.tqs import comparar_lajes as cl
    t = cl.ler_csv(LAJES_CSV)
    assert len(t) == 4 and t[1] == cl.AsLajeTQS("02-COBERTURA", "L102", "+", "X", 8.708, "macica", 3.0655)
    dim = NS(camadas=[_camada("inferior", "x", 7.9, 1.5), _camada("inferior", "x", 8.6, 1.5),
                      _camada("superior", "x", 4.0, 5.2), _camada("inferior", "y", 2.0, 2.5)])
    proc = NS(lajes={"a": NS(nome="L102", dimensionamento=dim), "b": NS(nome="L101", dimensionamento=dim),
                     "c": NS(nome="L104", dimensionamento=None)})
    est = cl.lajes_do_estructo(proc)
    assert est["L102"] == {("+", "X"): 8.6, ("-", "X"): 5.2, ("+", "Y"): 2.5} and "L104" not in est
    comps = {c.nome: c for c in cl.comparar_planta("02-COBERTURA", t, est)}
    l102 = _linhas(comps["02-COBERTURA · L102"], "Aço necessário")
    assert l102["As/m positivo X (pico da laje)"].situacao == OK
    assert l102["As/m negativo X (pico da laje)"].situacao == FORA
    assert {ln.situacao for ln in comps["02-COBERTURA · L101"].linhas} == {INFO}
    assert {ln.situacao for ln in comps["02-COBERTURA · L103"].linhas} == {SEM_PAR}
    assert placar.grandeza("Lajes", "Aço necessário") == "Aço necessário"


def test_negativo_de_continuidade_conta_nas_duas_lajes_do_apoio():
    """D-2462 (VI.11e3b): a faixa negativa do TQS sobre o apoio entre duas lajes entra no máximo das duas (Cobertura do
    EST-OP-LAJES, TQS V25: a faixa Y de x = 227,5 sobre a V de y = 5 vale para a L1 e a L4); o Estructo guarda o
    negativo de continuidade numa só (a L1, lado y1), e o comparador o conta também na vizinha."""
    from estructo.lajes import dimensionamento as dm
    from estructo.tqs import comparar_lajes as cl
    cont = NS(face="superior", direcao="y", as_necessaria=3.0, papel=dm.NEGATIVA_CONTINUIDADE, lado="y1")
    borda = NS(face="superior", direcao="y", as_necessaria=1.5, papel=dm.NEGATIVA_BORDA, lado="y1")
    l1 = NS(laje_id="a", nome="L1", dimensionamento=NS(camadas=[cont]),
            painel=NS(apoios={"y1": NS(vizinha_id="b")}))
    l4 = NS(laje_id="b", nome="L4", dimensionamento=NS(camadas=[borda]),
            painel=NS(apoios={"y0": NS(vizinha_id="a")}))
    est = cl.lajes_do_estructo(NS(lajes={"a": l1, "b": l4}))
    assert est["L1"] == {("-", "Y"): 3.0} and est["L4"] == {("-", "Y"): 3.0}


def test_negativo_do_capitel_da_nervurada_entra_no_pico_d4330():
    """D-4330: o negativo sobre o pilar da laje lisa nervurada fica na região maciça, e não nas camadas da laje. Cobertura do EST-OP-LAJES-C50
    (TQS V26.8): FAN de 15,820 cm²/m em X sobre o P6; a borda pede a mínima de 6,240. À mão: máx(6,24; 15,75; 8,08) = 15,75,
    limite 0,05 + 0,03·15,82 = 0,525 e |Δ| = 0,07, dentro; só com a borda, |Δ| = 9,58, fora. Em Y, o pilar que tem um negativo só."""
    from estructo.tqs import comparar_lajes as cl
    x = NS(as_necessaria=5.5, negativo=None, negativos_pilar=[NS(negativo=_camada("superior", "x", 15.75, 6.24)),
                                                             NS(negativo=_camada("superior", "x", 8.08, 6.24))])
    y = NS(as_necessaria=5.7, negativo=_camada("superior", "y", 9.71, 6.24), negativos_pilar=[])
    lp = NS(nome="L1", dimensionamento=NS(camadas=[_camada("superior", "x", 0.24, 6.24)]),
            nervurada=NS(regioes=[NS(direcoes={"x": x, "y": y})]))
    est = cl.lajes_do_estructo(NS(lajes={"a": lp}))
    assert {k: v for k, v in est["L1"].items() if k[0] == "-"} == {("-", "X"): 15.75, ("-", "Y"): 9.71}
    t = [cl.AsLajeTQS("Cobertura", "L1", "-", "X", 15.82, "macica", -12.561)]
    assert cl.comparar_planta("Cobertura", t, est)[0].linhas[0].situacao == OK
    lp.nervurada = None
    assert cl.comparar_planta("Cobertura", t, cl.lajes_do_estructo(NS(lajes={"a": lp})))[0].linhas[0].situacao == FORA
