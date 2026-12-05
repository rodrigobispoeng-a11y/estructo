"""T.1d e T.5N3e — sapatas do TQS: geometria pelo LDF (`importar_ldf._sapatas`) e armadura pelo desenho DWG
(`tqs.armadura_sapatas`).

LDF e desenhos inventados com os números do edifício Guilherme-Anna (V22), que não vai ao repositório. Oráculos
independentes do código, conferidos à mão:
- DIMSAP.LST do mesmo edifício (listagem do dimensionamento do TQS), S1: Xpil 40, Ypil 40, colar 5; Xsap 100,
  Ysap 105, altura 40, H0x = H0y = 30, Exc 0; «Armaduras Detalhadas» X: 9 ø10 c/11, Y: 9 ø10 c/11;
- planta FOR0002.DXF do mesmo edifício, camada SAPATAS: a S12 (Xsap 120, Ysap 170, a 270°) desenhada com 170 cm em x e
  120 cm em y na planta, centrada no colar 80 × 29 (pilar 70 × 19 + 2 × 5);
- medidas das barras à mão: reta = lado − 2c (c = 3): 100 − 6 = 94 e 105 − 6 = 99; perna de baixo = h0 − 2c =
  30 − 6 = 24, a de cima 2ø menor = 22 (D-423); C = 22 + 94 + 22 = 138 e 24 + 99 + 24 = 147.
"""
import math

import pytest

from estructo.tqs import armadura_sapatas as ts
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

S1 = ("FUNDACAO 0 1 40.0 40.0 1 100.00 105.00 50.00 50.00 0.00 0.00 40.00 30.00 30.00 0.000 1.230 0.375")
S12 = ("FUNDACAO 0 0 19.0 70.0 1 120.00 170.00 29.00 80.00 0.00 0.00 40.00 30.00 30.00 270.000 1.900 0.600")

BASE = f"""GEOMETRIA
 1 0.0, 0.0
 2 500.0, 0.0
  P1 1 NAS AP8001
  P8001 'S1' 1 FUNDACAO RP1
  P12 2 NAS AP8012
  P8012 'S12' 2 FUNDACAO RP12
FIM
DIMENSOES
  P1 C 40.000 BASE -0.000000,0.000000 HFUN 40.000
  P8001 R 50.000/50.000 BASE 25.000000,25.000000 EMCONTSOL {S1}
  P12 R 19.000/70.000 ANG 270.000 BASE 9.500000,35.000000 HFUN 40.000
  P8012 R 29.000/80.000 ANG 270.000 BASE 14.500000,40.000000 EMCONTSOL {S12}
FIM
"""
TOPO = """GEOMETRIA
 1 0.0, 0.0
 2 500.0, 0.0
  P1 1 MOR
  P12 2 MOR
FIM
DIMENSOES
  P1 C 40.000 BASE -0.000000,0.000000
  P12 R 19.000/70.000 ANG 270.000 BASE 9.500000,35.000000
FIM
"""


def _edificio():
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(BASE, 9.80665)),
               PlantaTQS("Terreo", "Tipo", 3.0, 3.0, ler_ldf(TOPO, 9.80665))]
    return edificio_de_ldf("T", plantas, 25.0)


def _f(n, qtd, phi, reto, dobra, esp, faixa):
    return {"n": n, "tipo": "reto", "codigo": 0, "qtd": qtd, "mult": 1, "phi": phi, "reto": reto, "dobra_ini": dobra,
            "dobra_fim": dobra, "superior": False, "b": None, "h": None, "cobrimento": 3.0, "esp": esp,
            "variaveis": [], "poligono": [], "faixas": [faixa]}


# desenho 0001S001.DWG da S1: N1 com a faixa vertical (barras paralelas a x), N2 com a horizontal (paralelas a y)
DADOS_S1 = {"origem": "TQS", "arquivo": "0001S001.DWG", "avisos": [],
            "ferros": [_f(1, 9, 10.0, 94.0, 22.0, 11.0, [100.0, 3.0, 100.0, 102.0]),
                       _f(2, 9, 10.0, 99.0, 24.0, 11.0, [3.0, 0.0, 97.0, 0.0])]}


def _extensao(s):
    c, sn = math.cos(s.angulo), math.sin(s.angulo)
    pts = [(s.origem[0] + c * x - sn * y, s.origem[1] + sn * x + c * y) for x, y in s.contorno]
    xs, ys = zip(*pts)
    return round(max(xs) - min(xs), 6), round(max(ys) - min(ys), 6)


def test_sapatas_do_ldf_viram_sapatas_do_estructo():
    e, avisos = _edificio()
    pav = e.pavimentos[0]
    assert not pav.blocos and not any("catálogo" in a for a in avisos)
    s1, s12 = (next(s for s in pav.sapatas if s.nome == n) for n in ("S1", "S12"))
    assert _extensao(s1) == pytest.approx((1.00, 1.05))
    assert _extensao(s12) == pytest.approx((1.70, 1.20))             # FOR0002.DXF: 170 em x, 120 em y
    assert s12.origem == pytest.approx((5.0, 0.0), abs=1e-9)
    for s in (s1, s12):
        assert (s.altura, s.altura_borda, s.folga, s.tipo) == pytest.approx((0.40, 0.30, 0.05, "Isolada"))
    p1 = next(p for p in e.pilares if p.nome == "P1")
    assert s1.pilares == [p1.id]


def test_armadura_da_sapata_pelo_desenho_do_tqs():
    from estructo.aplicacoes import do_modelo as dm
    from estructo.aplicacoes import sapata as sp
    e, _ = _edificio()
    pav = e.pavimentos[0]
    s1 = next(s for s in pav.sapatas if s.nome == "S1")
    s1.armadura_tqs = DADOS_S1
    d = dm.dados_da_sapata(e, pav.id, s1, sp.dados_iniciais())
    assert d.camada_externa == "y" and d.cobrimento == pytest.approx(0.03)
    arm = sp.detalhar(d)
    resumo = [(p.nome, p.direcao, p.quantidade, p.phi, p.espacamento, p.segmentos) for p in arm.posicoes]
    assert resumo == [("N1", "x", 9, 10.0, 11.0, [22, 94, 22]), ("N2", "y", 9, 10.0, 11.0, [24, 99, 24])]
    assert [p.comprimento for p in arm.posicoes] == [138, 147]
    assert arm.avisos[0] == "armadura importada do TQS (0001S001.DWG)"
    assert not any("o Estructo daria" in a for a in arm.avisos)       # a regra do Estructo dá as mesmas medidas
    assert sp.de_dict(sp.para_dict(d)).tqs == DADOS_S1


def test_desenho_sem_as_duas_malhas_fica_com_a_do_estructo():
    from estructo.aplicacoes import do_modelo as dm
    from estructo.aplicacoes import sapata as sp
    e, _ = _edificio()
    pav = e.pavimentos[0]
    s1 = next(s for s in pav.sapatas if s.nome == "S1")
    s1.armadura_tqs = {**DADOS_S1, "ferros": DADOS_S1["ferros"][:1]}
    d = dm.dados_da_sapata(e, pav.id, s1, sp.dados_iniciais())
    assert d.tqs == {}


def test_mapa_pelo_nomsapf(tmp_path):
    (tmp_path / "NOMSAPF.DAT").write_bytes(b"        1.00000\r\n   2\r\n    1\r\nS1\r\n  901\r\nSB1\r\n")
    for nome in ("0001S001.DWG", "0001S901.DWG", "0001S002.DWG", "S1_TS.DWG"):
        (tmp_path / nome).write_bytes(b"")
    assert {k: v.name for k, v in ts.mapa_de_sapatas(tmp_path).items()} == {"S1": "0001S001.DWG",
                                                                           "SB1": "0001S901.DWG"}


def test_sapata_importada_gravada_e_travada(tmp_path):
    from types import SimpleNamespace

    from estructo.modelo import Obra, Projeto
    from estructo.modelo import arquivo as arq
    from estructo.tqs.trava import armadura_do_detalhe
    e, _ = _edificio()
    pav = e.pavimentos[0]
    s1 = next(s for s in pav.sapatas if s.nome == "S1")
    s1.armadura_tqs = DADOS_S1
    lido = arq.abrir(arq.salvar(Projeto(obra=Obra("x"), edificios=[e]), tmp_path / ("obra" + arq.EXTENSAO)))
    assert next(s for s in lido.edificios[0].pavimentos[0].sapatas if s.nome == "S1").armadura_tqs == DADOS_S1
    doc = SimpleNamespace(tipo="armadura_fundacao", nome="S1", pavimento_id=pav.id, aplicacao={"tipo": "sapata"})
    achada = armadura_do_detalhe(e, doc)
    assert achada.tipo == "sapata" and achada.elemento is s1


def test_espacamento_do_rotulo_do_tqs_com_as_barras_na_largura_util():
    """S5 do Guilherme-Anna (DIMSAP.LST: 110 × 125, Y: 9 ø10 c/13): 8 × 13 = 104 cm passa da largura útil
    110 − 2·3 − 1 = 103 cm; as barras ficam a 103/8 = 12,875 cm e o rótulo continua «C/13», como no TQS."""
    dados = {"arquivo": "0001S005.DWG", "avisos": [],
             "ferros": [_f(1, 10, 10.0, 104.0, 22.0, 13.0, [110.0, 3.0, 110.0, 122.0]),
                        _f(2, 9, 10.0, 119.0, 24.0, 13.0, [3.0, 0.0, 107.0, 0.0])]}
    malhas, externa, cob, avisos = ts.malhas_do_tqs(dados, 1.10, 1.25)
    assert (externa, cob, avisos) == ("y", pytest.approx(0.03), [])
    assert malhas["inferior_y"].s == pytest.approx(1.03 / 8)
    assert malhas["inferior_x"].s == pytest.approx(0.13)                 # 9 × 13 = 117 ≤ 125 − 6 − 1 = 118


def test_ferro_do_desenho_nao_importado_fica_avisado_no_detalhe():
    """Revisão de 28/11: a malha superior do desenho (ainda não importada) não pode sumir calada do detalhe."""
    from estructo.aplicacoes import do_modelo as dm
    from estructo.aplicacoes import sapata as sp
    e, _ = _edificio()
    pav = e.pavimentos[0]
    s1 = next(s for s in pav.sapatas if s.nome == "S1")
    superior = {**_f(3, 9, 8.0, 94.0, 10.0, 11.0, [100.0, 3.0, 100.0, 102.0]), "superior": True}
    s1.armadura_tqs = {**DADOS_S1, "ferros": [*DADOS_S1["ferros"], superior]}
    arm = sp.detalhar(dm.dados_da_sapata(e, pav.id, s1, sp.dados_iniciais()))
    assert [p.nome for p in arm.posicoes] == ["N1", "N2"]
    assert any(a.startswith("N3: ferro do tipo 0 do TQS na sapata ainda não importado") for a in arm.avisos)


def test_desenho_fora_do_arranjo_sem_trava_e_avisado():
    from types import SimpleNamespace

    from estructo.aplicacoes import detalhar as dtl
    from estructo.tqs.trava import armadura_do_detalhe
    e, _ = _edificio()
    pav = e.pavimentos[0]
    s1 = next(s for s in pav.sapatas if s.nome == "S1")
    s1.armadura_tqs = {**DADOS_S1, "ferros": DADOS_S1["ferros"][:1]}
    doc = SimpleNamespace(tipo="armadura_fundacao", nome="S1", pavimento_id=pav.id, aplicacao={"tipo": "sapata"})
    assert armadura_do_detalhe(e, doc) is None
    _feitos, avisos = dtl.dados_das_sapatas(e, pav)
    assert any(a.startswith("S1: desenho do TQS (0001S001.DWG) fora do arranjo") for a in avisos)


def test_sapata_girada_pelo_desenho_no_sistema_local():
    """S12 (Xsap 120, Ysap 170, a 270°), desenho 0001S012.DWG: N1 14 ø10 c/12 reta 120 − 6 = 114 (paralela a x local),
    N2 10 ø10 c/12 reta 170 − 6 = 164 — DIMSAP.LST: X 14 ø10 c/12, Y 10 ø10 c/12."""
    from estructo.aplicacoes import do_modelo as dm
    from estructo.aplicacoes import sapata as sp
    e, _ = _edificio()
    pav = e.pavimentos[0]
    s12 = next(s for s in pav.sapatas if s.nome == "S12")
    s12.armadura_tqs = {"arquivo": "0001S012.DWG", "avisos": [],
                        "ferros": [_f(1, 14, 10.0, 114.0, 22.0, 12.0, [120.0, 3.0, 120.0, 167.0]),
                                   _f(2, 10, 10.0, 164.0, 24.0, 12.0, [3.0, 0.0, 117.0, 0.0])]}
    d = dm.dados_da_sapata(e, pav.id, s12, sp.dados_iniciais())
    assert (round(d.B, 6), round(d.L, 6)) == (1.20, 1.70)
    arm = sp.detalhar(d)
    assert [(p.nome, p.direcao, p.quantidade, p.comprimento) for p in arm.posicoes] == [
        ("N1", "x", 14, 22 + 114 + 22), ("N2", "y", 10, 24 + 164 + 24)]


def test_reta_maior_que_o_lado_recusa_o_desenho():
    dados = {**DADOS_S1, "ferros": [_f(1, 9, 10.0, 104.0, 22.0, 11.0, [100.0, 3.0, 100.0, 102.0]),
                                    DADOS_S1["ferros"][1]]}
    with pytest.raises(ValueError, match="não cabe"):
        ts.malhas_do_tqs(dados, 1.00, 1.05)


S17 = ("FUNDACAO 0 0 14.0 30.0 1 90.00 120.00 24.00 40.00 33.00 0.00 60.00 40.00 40.00 180.000 1.900 0.600")


def test_sapata_excentrica_do_lado_certo():
    """T.10j (aceite do G11T, S17 do Ronaldo): colar 24 × 40 a 180° com centro em (0; 0), sapata 90 × 120 com ExcX 33.
    Na FOR0002 do TQS a sapata vai de x = −12 a +78 cm (centro em +33 no x global, o lado oposto ao −x local do colar):
    a excentricidade é a do pilar em relação à sapata no sistema local → centro = colar − R(180°)·(33; 0) = (+0,33; 0)."""
    base = f"""GEOMETRIA
 1 0.0, 0.0
  P17 1 NAS AP8017
  P8017 'S17' 1 FUNDACAO RP17
FIM
DIMENSOES
  P17 R 14.000/30.000 ANG 180.000 BASE 7.000000,15.000000 HFUN 60.000
  P8017 R 24.000/40.000 ANG 180.000 BASE 12.000000,20.000000 EMCONTSOL {S17}
FIM
"""
    topo = "GEOMETRIA\n 1 0.0, 0.0\n  P17 1 MOR\nFIM\nDIMENSOES\n  P17 R 14.000/30.000 ANG 180.000 BASE 7.000000,15.000000\nFIM\n"
    e, avisos = edificio_de_ldf("T", [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(base, 9.80665)),
                                      PlantaTQS("Terreo", "Tipo", 3.0, 3.0, ler_ldf(topo, 9.80665))], 25.0)
    s17 = e.pavimentos[0].sapatas[0]
    assert s17.origem == pytest.approx((0.33, 0.0), abs=1e-6)
    assert _extensao(s17) == pytest.approx((0.90, 1.20))
    assert any("S17 com excentricidade (33; 0)" in a for a in avisos)
