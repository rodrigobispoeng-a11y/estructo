"""AS.11d: o pé da escada metálica (placa com os chumbadores ao lado da longarina e cantoneiras, D-4346) e a escada de longarina central (D-4347).

Oráculo: as contas à mão estão em cada teste, com as resistências da NBR 8800:2024."""
import copy
import math
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aco import conferencia_modelo as cm
from estructo.aco import escada_central as ec
from estructo.aco import pe_topo_escada as pt
from estructo.aco import verificacao_edificio as ve
from estructo.aco.conjuntos_soldados import sem_contato
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import comandos
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from estructo.modelo import macros_escada_central as mc
from tests.test_escada_metalica_as5 import _com_viga
from tests.test_macros_metalicas_met20d import _por

A36 = aco("ASTM A36")                    # fy 250, fu 400
GAMAS = {"gama_peso_proprio": 1.25, "gama_permanente": 1.5, "gama_variavel": 1.5, "flecha_viga": 350.0}


def _por_titulo(lista) -> dict:
    saida = {}
    for x in lista:
        if x.titulo not in saida or x.aproveitamento > saida[x.titulo].aproveitamento:
            saida[x.titulo] = x
    return saida


def _choques(e) -> list:
    return [x for x in cm.conferir(e) if not x.tipo.startswith("Encontro")]


def _central(viga="W 360 × 51,0", concreto=False, **v):
    """Uma escada de 4,60 m em planta e 3,06 m de altura até a viga da borda de um mezanino, com 17 espelhos de 18 cm."""
    from tools.bench.capturar_as11c import mezanino
    p, e = mezanino()
    for lista in (e.conjuntos_metalicos, e.barras_metalicas, e.chapas_metalicas, e.parafusos_metalicos, e.soldas_metalicas):
        lista.clear()
    vigas = e.pavimentos[-1].vigas
    vigas[:] = [el.Viga(nome=x.nome, pontos=x.pontos, apoios=x.apoios, **({"b": 0.2, "h": 0.6} if concreto else {"perfil": viga})) for x in vigas]
    return p, e, _por(e, cj.ESCADA_CENTRAL, [(4.5, -4.6, 0.0), (4.5, 0.0, 3.06)], **v)


def _linhas(p, e) -> dict:
    return {x.nome.partition("-")[2]: x for x in ve.verificar(p, e, pdm.portico_resolvido(p, e)).perfis if x.nome.startswith("EV1-")}


# ------------------------------------------------------------------------------------------------ o pé das duas longarinas
@pytest.mark.parametrize("v", ({}, {"longarina": 'U 8" × 17,10', "espessura": 3.0}, {"pe": cj.COM_CANTONEIRAS}, {"pe": cj.COM_CANTONEIRAS, "longarina": "W 310 × 38,7", "prender": cj.SOLDADO}),
                         ids=("placa", "placa no U 8", "cantoneiras", "cantoneiras no W 310"))
def test_o_chumbador_do_pe_nao_encosta_na_longarina(v):
    _p, e = _com_viga()
    c = _por(e, cj.ESCADA, [(6.0, -8.0, 0.0), (6.0, 0.0, 6.0)], **v)
    assert not _choques(e) and not sem_contato(e)
    grupos = {g.id: g for g in e.parafusos_metalicos}
    assert all(len(grupos[c.criadas[f"CB{lado}"]].lugares) == 4 for lado in "ED")
    if v.get("pe"):                                          # duas cantoneiras e dois parafusos em cada longarina, sem placa nem graute
        assert {"CPEF", "CPED", "CPDF", "CPDD", "PPE", "PPD"} <= set(c.criadas) and "PBE" not in c.criadas
        assert grupos[c.criadas["CBE"]].graute == 0.0 and len(grupos[c.criadas["PPE"]].lugares) == 2


def test_placa_com_os_chumbadores_ao_lado_da_longarina():
    # chumbadores a 70 mm do eixo, ao lado de uma longarina de 80: b = 70 − 40 = 30; da ponta da placa, 35: p = 2 × min(1,75 × 30; 35) = 70
    # Ft,Rd = t²·p·fu/(4·(b − 0,5·db)·γa1) = 12,5² × 70 × 400/(4 × (30 − 6) × 1,1) = 41,43 kN; 20 kN para cima em quatro: 5 kN
    furos = [(i * 165.0, j * 70.0) for i in (-1, 1) for j in (-1, 1)]
    x = _por_titulo(pt.placa_do_pe((0.0, 0.0, 20.0), furos, (400.0, 210.0), 12.5, (360.0, 80.0), 7.1, 5.0, 485.0, 12.0, 80.0, 25.0, 25.0, A36))["Flexão da placa do pé"]
    assert x.sd == pytest.approx(5.0)
    assert x.rd == pytest.approx(12.5 ** 2 * 70 * 400 / (4 * 24 * 1.1) / 1e3) == pytest.approx(41.43, abs=0.01)


def test_pe_com_cantoneiras():
    # duas L 3" × 3/8" de 250 mm (t = 9,52), furos a 45 mm da quina; alma de 7,1 mm; chumbadores a ±90 e a ±48,55 do eixo; parafusos da alma a 140 um do outro
    q = secao('L 3" × 3/8"')
    t, aba = 1000 * q.tw, 1000 * q.b
    furos = [(i * 90.0, j * 48.55) for i in (-1, 1) for j in (-1, 1)]
    feito = _por_titulo(pt.pe_com_cantoneiras((6.0, 2.0, 12.0), furos, 140.0, 250.0, q, 45.0, '5/8"', (7.1, 400.0, 35.0), 12.0, 80.0, 25.0, A36))
    # nos parafusos: 3 kN de cada ao longo, 6 para cima e 6 × 45/140 = 1,93 do momento: √(3² + 7,93²) = 8,48 kN; 4,24 em cada plano e em cada cantoneira
    fv = math.hypot(3.0, 6.0 + 270 / 140)
    assert fv == pytest.approx(8.477, abs=1e-3)
    assert feito["Pressão no furo da longarina no pé"].sd == pytest.approx(fv)
    assert feito["Pressão no furo da cantoneira do pé"].sd == pytest.approx(fv / 2)
    # a cantoneira leva 1,2·lf·t·fu/γa2, com lf = aba − 45 − furo/2
    # no chumbador: 12/4 = 3; de lado, a cantoneira puxada gira na quina: 2 × 45/45 em dois, 1,0; ao longo, 6 × 45 a 90 + 250/4 = 152,5 mm, em dois: 0,8852. Total 4,885 kN
    ft = 3.0 + 2.0 * 45 / 45 / 2 + 270 / 152.5 / 2
    assert ft == pytest.approx(4.885, abs=1e-3)
    x = feito["Flexão da cantoneira do pé"]
    b = 45 - t                                               # 35,5; p = min(1,75·b; 35) + min(1,75·b; 90) = 35 + 62,1
    assert x.sd == pytest.approx(ft)
    assert x.rd == pytest.approx(t * t * (35 + 1.75 * b) * 400 / (4 * (b - 6) * 1.1) / 1e3)
    # a aba em pé: 2 kN × (45 − t/2) contra (250 − 2 furos de 17,5 + 2) × t²/4 × 250/1,1
    x = feito["Aba em pé da cantoneira do pé"]
    assert x.sd == pytest.approx(2.0 * (45 - t / 2) / 1000)
    assert x.rd == pytest.approx((250 - 2 * 19.5) * t * t / 4 * 250 / 1.1 / 1e6, rel=0.01)
    assert aba == pytest.approx(76.0, abs=0.5)


def test_pe_com_cantoneiras_no_edificio():
    p, e = _com_viga()
    c = _por(e, cj.ESCADA, [(6.0, -8.0, 0.0), (6.0, 0.0, 6.0)], pe=cj.COM_CANTONEIRAS)
    _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"], c.barras["LD1"]])
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    pe = next(x for x in r.perfis if x.nome == "ES1-pé")
    assert {"Parafusos do pé", "Flexão da cantoneira do pé", "Pressão no concreto do pé"} <= {x.nome for x in pe.verificacoes}
    assert pe.aproveitamento < 1.0 and not [x for x in r.avisos if "pé" in x and "ES1" in x]
    e.chapas_metalicas = [x for x in e.chapas_metalicas if x.id != c.criadas["CPEF"]]
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    assert any("ligação do pé; uma cantoneira" in x for x in r.avisos)


def test_cantoneira_do_pe_que_nao_serve():
    _p, e = _com_viga()
    pontos = [(6.0, -8.0, 0.0), (6.0, 0.0, 6.0)]
    for v, texto in (({"cantoneira_pe": 'L 2" × 3/8"', "chumbador": '3/4"'}, "não cabe na aba"), ({"degrau": cj.DE_MADEIRA, "prender": cj.COM_CANTONEIRAS}, "não cabe em cima das cantoneiras")):
        with pytest.raises(comandos.ComandoRecusado, match=texto):
            _por(e, cj.ESCADA, pontos, pe=cj.COM_CANTONEIRAS, **v)


# ------------------------------------------------------------------------------------------------ longarina central: geometria
@pytest.mark.parametrize("v", ({}, {"degrau": cj.DE_GRADE, "longarina": "TR 200 × 100 × 6,30"}, {"degrau": cj.DE_MADEIRA}, {"largura": 1.5, "longarina": "TR 250 × 150 × 6,30", "chumbador": '3/4"'},
                               {"concreto": True}, {"concreto": True, "ultimo": False}, {"viga": "W 530 × 82,0", "ultimo": False},
                               {"bocel": 0.030}, {"bocel": 0.050}, {"bocel": 0.050, "degrau": cj.DE_MADEIRA}, {"espelhos": 18, "frente": 90.0}, {"espelhos": 19, "frente": 80.0}, {"degrau": cj.DE_GRADE, "frente": 80.0}),
                         ids=("chapa", "grade", "madeira", "larga", "concreto", "concreto sem o último", "aço sem o último", "bocel 30", "bocel 50", "madeira com bocel 50", "espelho 17", "espelho 16", "grade baixa"))
def test_a_escada_central_fecha_sem_choques(v):
    _p, e, c = _central(**v)
    assert not _choques(e) and not sem_contato(e)
    assert list(c.barras) == ["LC1"] and ("CT" if v.get("concreto") else "CTE") in c.criadas
    s = mc.resolver(c, cj.conferir(c.tipo, c.parametros), e).s
    # 3,06 m em 17 espelhos de 18 cm; com o último degrau no nível do piso, 17 pisos em 4,60 m menos a meia mesa da viga
    n = v.get("espelhos", 17)
    assert (s.n, 100 * s.e) == (n, pytest.approx(306.0 / n)) and len(s.degraus) == (n if v.get("ultimo", True) else n - 1)
    grupos = {g.id: g for g in e.parafusos_metalicos}
    assert all(len(grupos[c.criadas[f"PI{g.k}"]].lugares) == 4 for g in s.degraus)


def test_o_tubo_passa_por_baixo_dos_degraus():
    """Na borda de trás de cada degrau o alto do tubo fica 5 mm abaixo da chapa do suporte, que desce 1,5 mm das frentes de 100 mm (assento a 8 mm da borda, chapa de 9,5)."""
    _p, e, c = _central(frente=100.0)
    r = mc.resolver(c, cj.conferir(c.tipo, c.parametros), e)
    s, barra = r.s, next(b for b in e.barras_metalicas if b.id == c.barras["LC1"])
    a, b = np.array(barra.inicio), np.array(barra.fim)
    inclina = float(b[2] - a[2]) / math.dist(a[:2], b[:2])
    assert inclina == pytest.approx(s.e / s.p)
    for g in s.degraus:
        x = g.x + s.p
        eixo = float(a[2]) + inclina * (float(s.O[1]) + x - float(a[1]))
        alto = eixo + 0.100 * math.hypot(1.0, inclina)       # meia altura do TR 200 × 150, na vertical
        assert g.z - 0.1015 - alto == pytest.approx(0.005, abs=1e-6)


def test_carga_da_longarina_central():
    """Metade nenhuma: o tubo leva a sobrecarga inteira dos degraus, 3 kN/m² × 1,00 m × a soma dos pisos."""
    _p, e, c = _central()
    s = mc.resolver(c, cj.conferir(c.tipo, c.parametros), e).s
    barra = next(b for b in e.barras_metalicas if b.id == c.barras["LC1"])
    assert barra.carga_variavel * barra.comprimento == pytest.approx(3.0 * 1.0 * 17 * s.p, rel=1e-4)
    from estructo.aco.materiais import PESO_ESPECIFICO
    minhas = [x for x in e.chapas_metalicas if x.id in {i for k, i in c.criadas.items() if k[:2] in ("DG", "AS", "SU", "CL")}]
    assert barra.carga_permanente * barra.comprimento == pytest.approx(sum(x.area * x.espessura / 1000 for x in minhas) * PESO_ESPECIFICO, rel=0.02)


def test_o_que_a_escada_central_recusa():
    for v, texto in (({"longarina": "W 310 × 38,7"}, "tubo"), ({"largura": 0.40, "longarina": "TR 250 × 200 × 6,30"}, "estreita"), ({"graute": 40.0}, "primeiro degrau"), ({"frente": 120.0}, "primeiro degrau"), ({"degrau": cj.DE_GRADE, "frente": 90.0}, "primeiro degrau")):
        with pytest.raises(comandos.ComandoRecusado, match=texto):
            _central(**v)
    _p, e, c = _central()
    with pytest.raises(comandos.ComandoRecusado, match="pontas dos degraus"):
        _por(e, cj.GUARDA_CORPO, base=[c.barras["LC1"]])


def test_viga_rasa_avisa_que_a_ligacao_do_topo_ficou_fora():
    p, e, c = _central(viga="W 200 × 26,6")
    assert "CTE" not in c.criadas
    assert any("passa por baixo da viga" in x for x in cj.gerar(c, e.barras_metalicas, e.pilares, edificio=e).avisos)
    assert any("EV1" in x and "topo" in x for x in ve.verificar(p, e, pdm.portico_resolvido(p, e)).avisos)


# ------------------------------------------------------------------------------------------------ longarina central: contas
def test_degrau_de_chapa_em_balanco():
    # frente 100 × 6,3 com 125 mm de piso: h/t = 15,9 < 0,75·√(200000/250) = 21,2, toda efetiva. A = 118,7 × 6,3 + 100 × 6,3 = 747,8 + 630 = 1377,8 mm²
    # y = (747,8 × 3,15 + 630 × 50)/1377,8 = 24,57; I = 118,7 × 6,3³/12 + 747,8 × 21,42² + 6,3 × 100³/12 + 630 × 25,43² = 1 277 900 mm⁴; W = I/75,43 = 16 942 mm³
    v = {**cj.padroes(cj.ESCADA_CENTRAL), "frente": 100.0}
    feito = ec.do_balanco(v, 400.0, 280.0, 0.40, GAMAS)
    conc = _por_titulo(x for n, x in feito if n == ec.CONCENTRADO)
    i, w = 1.2779e6, 16942.0
    # Md = 1,25 × 0,40/2 × 0,4²/2 + 1,5 × 2,5 × 0,40 = 0,02 + 1,50 = 1,52 kN·m; MRd = 16 942 × 250/1,1 = 3,850 kN·m
    assert conc["Flexão do degrau"].sd == pytest.approx(1.52)
    assert conc["Flexão do degrau"].rd == pytest.approx(w * 250 / 1.1 / 1e6, rel=1e-3)
    # na ponta: 2500 × 400³/(3EI) = 0,209 mm; e 0,2 N/mm × 400⁴/(8EI) = 0,0025; limite 2 × 400/350
    assert conc["Flecha do degrau"].sd == pytest.approx(2500 * 400 ** 3 / (3 * 2e5 * i) + 0.2 * 400 ** 4 / (8 * 2e5 * i), rel=1e-3)
    assert conc["Flecha do degrau"].rd == pytest.approx(800 / 350)
    toda = _por_titulo(x for n, x in feito if n == ec.TODA)
    assert toda["Flexão do degrau"].sd == pytest.approx((1.25 * 0.40 + 1.5 * 3.0 * 0.28) / 2 * 0.16 / 2)          # cada borda, metade


def test_chapa_da_grade_em_balanco():
    # 100 × 6,3 sozinha, 400 mm: ry = 1,8187; λ = 219,9; J = 100 × 6,3³/3 = 8334,9; √(J·A) = 2291,5; Z = 15 750; Mpl = 3,9375 kN·m; Mr = 2,625
    # λp = 0,13 × 200 000 × 2291,5/3,9375e6 = 15,13; λr = 2 × 200 000 × 2291,5/2,625e6 = 349,2
    # Mn = 3,9375 − 1,3125 × (219,9 − 15,13)/(349,2 − 15,13) = 3,1330; /1,1 = 2,848 kN·m
    i, rd, _passos = ec.chapa_em_pe(100.0, 6.3, 400.0, A36)
    assert i == pytest.approx(525_000.0) and rd == pytest.approx(2.848, abs=2e-3)
    # mais comprida que λr, vale Mcr = 2E·√(JA)/λ: 1000 mm → λ = 549,8 e Mcr = 1,667/1,1
    assert ec.chapa_em_pe(100.0, 6.3, 1000.0, A36)[1] == pytest.approx(2 * 2e5 * 2291.5 / 549.8 / 1.1 / 1e6, rel=1e-3)


def test_prancha_em_balanco():
    # D40 com kmod 0,7 × 0,9 e γ 1,4: 18,0 MPa. 70 × 300, 400 de balanço: a força na meia largura, W = 150 × 70²/6 = 122 500; M = 1,5 × 2,5 × 0,4 = 1,5 kN·m
    v = {**cj.padroes(cj.ESCADA_CENTRAL), "degrau": cj.DE_MADEIRA}
    feito = _por_titulo(x for n, x in ec.da_prancha(v, 400.0, 300.0, 0.0, GAMAS) if n == ec.CONCENTRADO)
    assert feito["Flexão da prancha"].sd == pytest.approx(1.5e6 / 122_500)
    # a força da ponta chega inteira ao apoio: V = 3,75 kN e T = 3,75 × 0,15 = 0,5625 kN·m; b/t = 4,286: α = 0,282 + 0,286 × 0,009 = 0,2846
    x = {p.simbolo: p.valor for p in feito["Cisalhamento da prancha"].passos}
    assert x["τ da força cortante"] == pytest.approx(1500 * 3.75 / (300 * 70))
    assert x["τ da torção"] == pytest.approx(0.5625e6 / (0.2846 * 300 * 70 ** 2), rel=1e-3)


def _suporte(da_placa=0.015, **muda):
    v = {**cj.padroes(cj.ESCADA_CENTRAL), **muda}
    s = SimpleNamespace(rampa=0.6, degraus=[SimpleNamespace(k=1, x=0.0, comprimento=0.3, z=0.18), SimpleNamespace(k=2, x=0.3, comprimento=0.3, z=0.36)], bocel=0.0, recuo=0.0)
    return v, mc.Central(s, 0.105, 0.2, 0.15, 0.0095, 0.25, 0.28, 0.110, 0.090, 0.092, da_placa)


def test_suporte_do_degrau():
    # 5 kN, 1,8 kN·m de lado e 0,5 ao longo; filas a 220 mm uma da outra e parafusos a 180: T = 1800/440 + 500/360 = 4,091 + 1,389 = 5,480 kN
    v, r = _suporte()
    feito = _por_titulo(ec.do_suporte(v, r, (5.0, 1.8, 0.5), 6.0, (6.3, 350.0)))
    assert feito["Parafusos do degrau"].sd == pytest.approx(5.480, abs=1e-3)
    # tração do A325 de 1/2": 0,75 × 126,7 × 825/1,35 = 58,06 kN
    assert feito["Parafusos do degrau"].rd == pytest.approx(0.75 * math.pi * 12.7 ** 2 / 4 * 825 / 1.35 / 1e3, rel=1e-3)
    # a chapa deitada: 2,5 + 1800/220 + 500/180 = 13,46 kN a 110 − 75 − 9,5 = 25,5 mm da chapa em pé, em meia chapa de 250
    x = feito["Flexão da chapa do suporte"]
    assert x.sd == pytest.approx((2.5 + 1800 / 220 + 500 / 180) * 25.5 / 1000)
    assert x.rd == pytest.approx(125 * 9.5 ** 2 / 4 * 250 / 1.1 / 1e6)
    # uma chapa em pé: N = 2,5 + 1800/159,5 = 13,785 kN e 0,25 kN·m; no tubo, cordão de 250 × √(1 + 0,6²) = 291,5 mm
    n, comp = 2.5 + 1800 / 159.5, 250 * math.hypot(1, 0.6)
    x = feito["Solda do suporte no tubo"]
    assert x.sd == pytest.approx(1000 * n / comp + 6e6 * 0.25 / comp ** 2)
    assert x.rd == pytest.approx(0.6 * 485 * 6 * math.sqrt(0.5) / 1.35)         # 914 N/mm; a parede, 0,6 × 350 × 6,3/1,1 = 1203
    assert feito["Solda da chapa do suporte"].sd == pytest.approx((1000 * n / 250 + 6e6 * 0.25 / 250 ** 2) / 2)
    fino = _por_titulo(ec.do_suporte(v, r, (5.0, 1.8, 0.5), 6.0, (3.75, 250.0)))["Solda do suporte no tubo"]
    assert fino.rd == pytest.approx(0.6 * 250 * 3.75 / 1.1)                     # no tubo fino manda a parede
    # perto da placa do pé, a 37,5 mm do piso, a chapa em pé é cortada a 47,5: na frente (x = 322,5) desceria a 0,6 × 322,5 − 105 − 60 = 28,5 e atrás, a 178,5: cordão de √(250² + 131²) = 282,2
    v, r = _suporte(da_placa=0.0375)
    comp = math.hypot(250.0, 131.0)
    assert _por_titulo(ec.do_suporte(v, r, (5.0, 1.8, 0.5), 6.0, (6.3, 350.0)))["Solda do suporte no tubo"].sd == pytest.approx(1000 * n / comp + 6e6 * 0.25 / comp ** 2)


def test_torcao_da_carga_de_um_lado():
    # 4 kN/m² numa metade de 1,20 m: 4 × 1,2²/8 = 0,72 kN·m por metro. Degraus de 0 a 5 m, pé do tubo em 0,5 e nó de cima em 5,0:
    # o topo leva 0,72 × 4,5²/2/4,5 = 1,62; o pé, 0,72 × 5 − 1,62 = 1,98; no tubo, 1,62. A força de 3 kN na ponta: 3 × 0,6 = 1,8
    r = SimpleNamespace(pe=0.5, s=SimpleNamespace(degraus=[SimpleNamespace(x=0.0, comprimento=0.25), SimpleNamespace(x=4.75, comprimento=0.25)], nos=[(0.5, 0.0), (5.0, 2.7)]))
    t = ec.torcao_no_tubo(r, 1.2, 4.0, 3.0)
    assert t[ec.UM_LADO] == (pytest.approx(1.98), pytest.approx(1.62)) and t[ec.CONCENTRADO] == (pytest.approx(1.8),) * 2


def test_tubo_com_torcao():
    # TR 200 × 150 × 6,30 à torção: WT = 2 × 143,7 × 193,7 × 6,3 − 4,5 × (4 − π) × 6,3³ = 349 754 mm³ (5.5.2.1); TRd = 0,6 × fy × WT/γa1
    s, m = secao("TR 200 × 150 × 6,30"), aco("ASTM A36")
    trd = 0.6 * 250 * (2 * 143.7 * 193.7 * 6.3 - 4.5 * (4 - math.pi) * 6.3 ** 3) / 1.1 / 1e6
    esf = np.zeros((1, 3, 6))
    esf[0, 1, 4] = 20.0                                      # kN·m no meio
    esf[0, :, 2] = (10.0, 0.0, -10.0)
    seno = 0.6                                               # cosseno 0,8
    feito = dict((x.titulo, x) for _n, x in ec.do_tubo(s, m, 5.0, esf, ["ELU"], {ec.UM_LADO: 25.0}, seno))
    assert feito["Torção da longarina"].sd == pytest.approx(20.0) and feito["Torção da longarina"].rd == pytest.approx(trd, rel=1e-3)
    from estructo.aco import barras as ba
    mx, my, v = ba.flexao_x(s, m, 5.0).rd, ba.flexao_y(s, m).rd, ba.cortante_y(s, m).rd
    # 5.5.2.2: no meio do vão, 20/Mx + 15/My + (T/TRd)²; na ponta, 15/My + (10/V + T/TRd)²; vale o maior
    meio, ponta = 20 / mx + 15 / my + (20 / trd) ** 2, 15 / my + (10 / v + 20 / trd) ** 2
    assert feito["Flexão com torção da longarina"].sd == pytest.approx(max(meio, ponta), rel=1e-3)


def test_giro_do_tubo():
    # 5 m, G·J de 77 000 MPa × 2954 cm⁴ = 2274,6 kN·m²; força de 2,5 kN a 0,6 m, cosseno 0,8: 1,2 × 5/(4 × 2274,6) = 0,659 mrad
    s = SimpleNamespace(j=2954e-8)
    r = SimpleNamespace(inclina=1.25, s=SimpleNamespace(degraus=[SimpleNamespace(comprimento=4.0)]))
    x = ec.giro_no_meio(r, s, 5.0, 1.2, 3.0, 2.5)
    assert x[ec.CONCENTRADO] == pytest.approx(1.2 * 5 / (4 * 2274.6), rel=2e-3)
    # de um lado: 3 × 1,2²/8 × 4 m × 0,8 = 1,728 kN·m no total: T·L/(8GJ)
    assert x[ec.UM_LADO] == pytest.approx(1.728 * 5 / (8 * 2274.6), rel=2e-3)


def test_pe_da_longarina_central():
    # 20 kN para baixo, 2 kN·m de torção; chumbadores a ±110 mm e o tubo de 150: binário de 2000/(110 + 75) = 10,81 kN, em dois chumbadores
    furos = [(i * 120.0, j * 110.0) for i in (-1, 1) for j in (-1, 1)]
    feito = _por_titulo(pt.pe_da_central((0.0, 0.0, -20.0), 2.0, 0.0, furos, (310.0, 290.0), 12.5, (390.0, 150.0), 6.3, 5.0, 485.0, 16.0, 100.0, 0.0, 25.0, A36))
    assert feito["Flexão da placa do pé"].sd == pytest.approx(2000 / 185 / 2)
    # b = 110 − 75 = 35; p = min(61,25; 35) + min(61,25; 120)
    assert feito["Flexão da placa do pé"].rd == pytest.approx(12.5 ** 2 * (35 + 61.25) * 400 / (4 * (35 - 8) * 1.1) / 1e3)
    # solda em volta de 390 × 150: 20 000/1080 + 2e6/(390 × 150 + 150²/3) = 18,52 + 30,30
    assert feito["Solda do pé"].sd == pytest.approx(20000 / 1080 + 2e6 / 66000)
    # a parede apertada: 10 + 10,81 kN na faixa de 6,3 + 2c
    sigma = 0.85 * 25 / 1.4
    c = 12.5 * math.sqrt(250 / 1.1 / (3 * sigma))
    assert feito["Pressão no concreto do pé"].sd == pytest.approx(1000 * (10 + 2000 / 185) / ((6.3 + 2 * c) * 390), rel=1e-3)


def test_torcao_que_entra_pelo_primeiro_degrau():
    # a mesma torção, com a tração num chumbador só: os 10,81 kN inteiros
    furos = [(i * 120.0, j * 110.0) for i in (-1, 1) for j in (-1, 1)]
    feito = _por_titulo(pt.pe_da_central((0.0, 0.0, -20.0), 2.0, 0.0, furos, (310.0, 290.0), 12.5, (390.0, 150.0), 6.3, 5.0, 485.0, 16.0, 100.0, 0.0, 25.0, A36, True))
    assert feito["Flexão da placa do pé"].sd == pytest.approx(2000 / 185)
    # a força de 3 kN na ponta de um degrau de 1,20 m por 300: 1,8 kN·m em duas chapas a 159,5 mm uma da outra, 11,285 kN; uma puxa 11,285 − 1,5 = 9,785 e a outra aperta 12,785
    v, r = _suporte()
    feito = _por_titulo(ec.do_primeiro(v, r, 3.0, 1.2, 300.0, 180.0, (310.0, 16.0), 22.0, 5.0, 25.0))
    x = feito["Flexão da placa do pé no primeiro degrau"]
    # e a força na borda de trás do degrau: mais 3 × 0,15/2 = 0,225 kN·m; meia placa de 155 menos o furo de 22
    assert x.sd == pytest.approx(9.785 * 0.180 + 0.225, rel=1e-3)
    assert x.rd == pytest.approx((155 - 22) * 16 ** 2 / 4 * 250 / 1.1 / 1e6)
    # no filete de 250 mm: 12,785 kN e 3 × 0,15/2 = 0,225 kN·m
    assert feito["Solda do primeiro degrau na placa"].sd == pytest.approx(12785 / 250 + 6 * 0.225e6 / 250 ** 2, rel=1e-3)
    sigma = 0.85 * 25 / 1.4
    larg = 9.5 + 2 * 16 * math.sqrt(250 / 1.1 / (3 * sigma))
    assert feito["Pressão no concreto no primeiro degrau"].sd == pytest.approx(12785 / (larg * 250) + 6 * 0.225e6 / (larg * 250 ** 2), rel=1e-3)


def test_o_graute_do_pe_flete_o_chumbador():
    """Com graute de mais de meio diâmetro o chumbador trabalha fletido no cortante (EN 1992-4:2018, 7.2.2.3.2): VRk = αM·MRk/la, com la = graute + t/2 + d/2 = graute + 18."""
    furos = [(i * 120.0, j * 110.0) for i in (-1, 1) for j in (-1, 1)]

    def corte(graute):
        return _por_titulo(pt.pe_da_central((4.0, 0.0, -20.0), 0.0, 0.0, furos, (310.0, 290.0), 16.0, (390.0, 150.0), 6.3, 5.0, 485.0, 20.0, 100.0, graute, 25.0, A36))["Chumbadores do pé: cortante no chumbador"]
    assert corte(25.0).sd == pytest.approx(1.0) and corte(25.0).rd < 0.5 * corte(0.0).rd
    assert corte(50.0).rd / corte(25.0).rd == pytest.approx((25 + 18) / (50 + 18), rel=1e-3)


def test_chapa_em_pe_no_topo():
    # cordão de 300 mm em nível, do x = −200 ao 100; parafusos em x = 150: braço de 200; 10 kN: q = 10 000/300 + 6 × 2e6/300² = 33,3 + 133,3
    x = ec.solda_no_topo(10.0, 0.0, [(-200.0, 200.0), (-200.0, 0.0), (100.0, 0.0)], 150.0, 6.0, (6.3, 350.0), 9.5, A36, 485.0)
    assert x[0].sd == pytest.approx(10000 / 300 + 6 * 2e6 / 300 ** 2)
    assert x[1].sd == pytest.approx(0.5 / (9.5 * 200 ** 2 / 6 * 250 / 1.1 / 1e6))          # 10 kN × 50 mm na ponta do tubo
    # a viga baixa: além de x = 80 a chapa só vai até z = 150, e o tubo acaba em 100
    x = ec.solda_no_topo(10.0, 0.0, [(-200.0, 200.0), (-200.0, 0.0), (100.0, 0.0), (185.0, 0.0), (185.0, 150.0), (80.0, 150.0), (80.0, 200.0)], 150.0, 6.0, (6.3, 350.0), 9.5, A36, 485.0)
    assert x[1].sd == pytest.approx(0.5 / (9.5 * 150 ** 2 / 6 * 250 / 1.1 / 1e6))


# ------------------------------------------------------------------------------------------------ no edifício
@pytest.mark.parametrize("v", ({}, {"degrau": cj.DE_GRADE}, {"degrau": cj.DE_MADEIRA}, {"concreto": True}), ids=("chapa", "grade", "madeira", "concreto"))
def test_a_partida_passa_em_tudo(v):
    p, e, _c = _central(**v)
    linhas = _linhas(p, e)
    assert {"DG2", "suporte", "longarina", "pé", "topo", "LC1"} <= set(linhas)
    assert {n: x.aproveitamento for n, x in linhas.items() if x.aproveitamento > 1.001} == {}


def test_a_torcao_entra_no_topo_e_no_pe():
    p, e, c = _central()
    antes = _linhas(p, e)
    viga = e.pavimentos[-1].vigas[0]
    assert "Flexão da alma da viga do topo" in {x.nome for x in antes["topo"].verificacoes} and viga.perfil
    # com o dobro da largura e a mesma sobrecarga, a torção da carga de um lado cresce quatro vezes, e a da força na ponta, duas
    p, e, c = _central(largura=2.0)
    depois = _linhas(p, e)

    def t(linhas):
        return next(x.solicitante for x in linhas["longarina"].verificacoes if x.nome == "Torção da longarina")
    assert 2.0 < t(depois) / t(antes) < 4.0
    assert depois["topo"].aproveitamento > antes["topo"].aproveitamento


def test_peca_fora_do_modelo_avisa():
    p, e, c = _central()
    for chave, texto in (("CTE", "ligação do topo"), ("PB", "placa do pé"), ("SL5", "fora do modelo")):
        q = copy.copy(e)
        for nome in ("chapas_metalicas", "soldas_metalicas"):
            setattr(q, nome, [x for x in getattr(q, nome) if x.id != c.criadas[chave]])
        assert any("EV1" in x and texto in x for x in ve.verificar(p, q, pdm.portico_resolvido(p, q)).avisos), chave


def test_ela_se_refaz_com_os_mesmos_ids():
    _p, e, c = _central()
    antes, ids = dict(c.criadas), dict(c.barras)
    novo = copy.deepcopy(c)
    novo.parametros["largura"] = 1.2
    comandos.aplicar(e, cj.lancar(e, novo))
    c = next(x for x in e.conjuntos_metalicos if x.id == c.id)
    assert c.barras == ids and c.criadas == antes
