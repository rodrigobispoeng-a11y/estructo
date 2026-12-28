"""AS.10b: a escada helicoidal metálica. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import copy
import math
from collections import Counter

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import helicoidal as ah
from estructo.aco.conjuntos_soldados import sem_contato
from estructo.aco.marinheiro import resolver
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.cargas import guarda_corpos as gcs
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import arquivo_provisorio as arq
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import macros_helicoidal as mh
from estructo.modelo import validar
from tests.test_barras_no_portico_met20c2 import _snap
from tests.test_macros_metalicas_met20d import _das, _galpao, _por

GAMAS = {"gama_peso_proprio": 1.25, "gama_permanente": 1.50, "gama_variavel": 1.50}
P5000 = lambda _nome: aco("ASTM A500 Gr. B")  # noqa: E731


def _escada(e, **v):
    """Na planta: centro em (3, 3) e o primeiro degrau na direção de +x."""
    return _por(e, cj.HELICOIDAL, [(3.0, 3.0, 0.0), (4.0, 3.0, 0.0)], **v)


def _s(c):
    v = cj.conferir(c.tipo, c.parametros)
    return mh.resolver(c, v), v


def _pecas(e, c) -> dict:
    por_id = {x.id: x for x in e.chapas_metalicas}
    return {k: por_id[i] for k, i in c.criadas.items() if i in por_id}


def _verificar(e, c, faltas=None):
    chapas, barras = {x.id: x for x in e.chapas_metalicas}, {x.id: x for x in e.barras_metalicas}
    return {x.nome: x for x in ah.verificar(c, chapas, barras, P5000, GAMAS, {} if faltas is None else faltas)}


# --- geometria ------------------------------------------------------------------------------------------------------
def test_espelhos_giro_e_altura_livre():
    _p, e = _galpao(2)
    c = _escada(e)
    s, _v = _s(c)
    # 3,00/0,19 = 15,8 → 16 espelhos de 18,75 cm; 13 degraus por volta: 27,69° cada
    assert len(s.degraus) == 16 and s.e == pytest.approx(0.1875) and math.degrees(s.giro) == pytest.approx(360 / 13)
    # os 15 degraus giram 15 · 27,69° = 415,4° e a chegada, mais 45°
    assert math.degrees(s.degraus[-1].nervuras[-1]) == pytest.approx(415.38 + 45, abs=0.01)
    # os 45° da chegada, mais que os 27,69° de um degrau, ainda cobrem o degrau 4, que fica 12 espelhos abaixo dela: 12 · 0,1875 − 0,00635 − 0,120
    assert s.livre == pytest.approx(2.12365, abs=1e-6)
    b = _das(e, c)
    assert b["PO"].fim[2] == pytest.approx(3.0 + 1.10) and b["PO"].inicio[:2] == pytest.approx((3.0, 3.0))


@pytest.mark.parametrize("sentido, sinal", [(cj.ANTI_HORARIO, 1.0), (cj.HORARIO, -1.0)])
def test_sentido_de_quem_sobe(sentido, sinal):
    _p, e = _galpao(2)
    c = _escada(e, sentido=sentido)
    d = [np.array(_pecas(e, c)[f"DG{k}"].origem) for k in (1, 2)]
    meio = [np.mean([p[:2] for p in pa.da_chapa(_pecas(e, c)[f"DG{k}"]).caixa], axis=0) - (3.0, 3.0) for k in (1, 2)]
    # em planta, o segundo degrau fica à esquerda do primeiro na escada anti-horária
    assert math.copysign(1.0, meio[0][0] * meio[1][1] - meio[0][1] * meio[1][0]) == sinal
    assert d[1][2] - d[0][2] == pytest.approx(0.1875)


def test_na_vista_de_lado_a_altura_vem_dos_pontos():
    _p, e = _galpao(2)
    c = _por(e, cj.HELICOIDAL, [(3.0, 3.0, 3.6), (3.0, 3.0, 0.0)])
    s, _v = _s(c)
    assert s.H == pytest.approx(3.6) and len(s.degraus) == 19 and s.O[2] == 0.0


@pytest.mark.parametrize("v", [{}, {"sentido": cj.HORARIO, "chegada": 2.0}, {"diametro_total": 2.4, "por_volta": 18, "poste": "TC 219,10 × 6,30"},
                               {"guarda": False, "altura": 4.5}, {"fechar": cj.ABERTO, "montante": "TC 33,70 × 3,00"}])
def test_tudo_encosta(v):
    p, e = _galpao(2)
    _escada(e, **v)
    assert not [x for x in validar(p) if x.severidade == "erro"]
    assert sem_contato(e) == []
    with pa.lendo(e):
        assert [x.nome for x in e.chapas_metalicas if pa.furos_na_borda(e, x)] == []


@pytest.mark.parametrize("v", [{}, {"diametro_total": 2.4, "por_volta": 18, "chegada": 2.0}, {"diametro_total": 1.3, "por_volta": 12}])
def test_guarda_corpo_corre_por_fora_dos_degraus(v):
    """Nenhum tubo entra num degrau e nenhum degrau de cima entra no guarda-corpo do de baixo."""
    _p, e = _galpao(2)
    c = _escada(e, **v)
    s, par = _s(c)
    n, forcados = np.linspace(0.02, 0.98, 25), 0
    for ch, b in _das(e, c).items():
        if ch == "PO":
            continue
        raio = secao(b.perfil).h / 2
        for t in n:
            x, y, z = np.array(b.inicio) + t * (np.array(b.fim) - np.array(b.inicio)) - (3.0, 3.0, 0.0)
            for g in s.degraus:
                if not g.z - s.alt - raio < z < g.z + raio:
                    continue
                a = math.atan2(y, x)
                for m in g.meios:
                    volta = (a - m + math.pi) % (2 * math.pi) - math.pi
                    if abs(volta) < g.meia:                  # dentro da fatia: a distância até a face de fora da chapa de ponta
                        forcados += 1
                        assert math.hypot(x, y) * math.cos(volta) - raio > s.corda(g) - 1e-4, (ch, g.k)
    assert forcados > 0


@pytest.mark.parametrize("por_volta, sentido", [(8, cj.HORARIO), (13, cj.ANTI_HORARIO)])
def test_chumbadores_livres_do_primeiro_degrau(por_volta, sentido):
    """O fundo do primeiro degrau passa abaixo da ponta dos chumbadores: em planta, a porca fica a mais de 20 mm da nervura."""
    _p, e = _galpao(2)
    c = _escada(e, por_volta=por_volta, sentido=sentido)
    s, _v = _s(c)
    grupo = next(g for g in e.parafusos_metalicos if g.id in c.criadas.values())
    pontos = [np.array(q) - (3.0, 3.0, 0.0) for q in grupo.lugares]
    assert len(pontos) == 4
    for q in pontos:
        for a in s.degraus[0].nervuras:
            r = s.rumo(a)
            if float(q @ r) > 0:
                assert abs(float(q @ s.de_lado(a))) > 0.020 + 0.00475


def test_recusas():
    _p, e = _galpao(2)
    with pytest.raises(cm.ComandoRecusado, match="mesma prumada"):
        _por(e, cj.HELICOIDAL, [(3.0, 3.0, 0.0), (4.0, 3.0, 3.0)])
    with pytest.raises(cm.ComandoRecusado, match="50 cm de largura"):
        _escada(e, diametro_total=1.10)
    with pytest.raises(cm.ComandoRecusado, match="no meio do degrau"):
        _escada(e, por_volta=20)
    with pytest.raises(cm.ComandoRecusado, match="tubo redondo"):
        _escada(e, montante="TQ 50 × 3,00")
    with pytest.raises(cm.ComandoRecusado, match="placa do pé"):
        _escada(e, graute=50.0)                              # 187,5 − 126,35 = 61 mm de fundo contra 19 + 50 = 69
    with pytest.raises(cm.ComandoRecusado, match="bate no corrimão"):
        _escada(e, chegada=math.pi)
    assert not e.barras_metalicas


def test_o_primeiro_degrau_passa_por_cima_da_placa_do_pe():
    _p, e = _galpao(2)
    c = _escada(e)
    q = {k: pa.da_chapa(x).caixa for k, x in _pecas(e, c).items() if k in ("PB", "RB1A", "RB1B", "EX1A")}
    assert min(q[k][0][2] for k in ("RB1A", "RB1B", "EX1A")) - q["PB"][1][2] == pytest.approx(0.1875 - 0.12635 - 0.044, abs=1e-6)


def test_aviso_de_altura_livre():
    _p, e = _galpao(2)
    c = _escada(e, por_volta=11)
    feitas = cj.gerar(c, e.barras_metalicas, **cj.entorno(e))
    assert any("m livres embaixo de um degrau" in a for a in feitas.avisos)


def test_vai_e_volta_do_arquivo(tmp_path):
    p, e = _galpao(2)
    _escada(e)
    arq.salvar(p, tmp_path / "x.json")
    q = arq.abrir(tmp_path / "x.json").edificios[0]
    assert q.conjuntos_metalicos == e.conjuntos_metalicos and q.chapas_metalicas == e.chapas_metalicas


def test_degraus_iguais_na_lista():
    _p, e = _galpao(2)
    _escada(e)
    assert any(m.marca.startswith("EH") for m in fb.fabricacao(e).marcas)
    iguais = Counter(x.texto() for m in fb.fabricacao(e).marcas if hasattr(m.peca, "geometria") for _parte, x in m.peca.geometria.chapas)
    # 15 degraus iguais: duas nervuras, um piso e uma chapa de ponta em cada; a chegada e a placa do pé são à parte
    assert sorted(iguais.values())[-3:] == [15, 15, 30]


# --- cargas ---------------------------------------------------------------------------------------------------------
def test_fora_do_portico_com_aviso_do_peso():
    p, e = _galpao(2)
    c = _escada(e)
    barras, chapas = _das(e, c), _pecas(e, c).values()
    # área × comprimento de cada tubo e contorno × espessura de cada chapa, a 77 kN/m³
    total = 77.0 * (sum(secao(b.perfil).area * b.comprimento for b in barras.values()) + sum(x.area * x.espessura / 1000 for x in chapas))
    assert gcs.peso_da_macro(c, {b.id: b for b in barras.values()}, {x.id: x for x in chapas}) == pytest.approx(total)
    assert gcs.em_parede(e) == [] and gcs.pesos(e) == {} and gcs.soltos(e) == []
    snap = _snap(p, e)
    assert not [x for x in snap.barras if x.origem and x.origem[0].elemento_id in c.barras.values()]


# --- verificação ----------------------------------------------------------------------------------------------------
def _resolvida(e, **v):
    s, par = _s(_escada(e, **v))
    return ah.Modelada(s, par)


def test_area_dos_degraus_e_equilibrio():
    _p, e = _galpao(2)
    x = _resolvida(e, topo=cj.LIVRE)
    s = x.s
    # o degrau é a fatia do polígono de raio 0,80 menos a do poste: com meia = (27,69° + 2,15°)/2, área = (0,8² · sen·cos − 0,07065² · meia) aproximada
    # pela do círculo de raio 0,80, que a contém
    g = s.degraus[0]
    area = sum(a for _n, a in x.areas[1])
    # meia fatia: (27,6923° + 0,0375 rad)/2 = 0,26041 rad; 0,26041 · (0,64 − 0,004991) = 0,16536 m²
    assert area == pytest.approx(0.16536, rel=1e-4) and area > 0.80 ** 2 * math.sin(g.meia) * math.cos(g.meia) - 0.07065 ** 2 * g.meia
    _nome, _r, q = x.casos()[0]
    _f, r = resolver(x.m, [{n: tuple(y) for n, y in q.items()}])
    total = 3.0 * sum(a for k in x.areas for _n, a in x.areas[k])
    assert r[x.pe][0][2] == pytest.approx(total, rel=1e-9)
    # o momento no pé é o das cargas em volta do poste
    mx = sum(-y[2] * x.m.nos[n][1] for n, y in q.items())
    assert abs(r[x.pe][0][3]) == pytest.approx(abs(mx), rel=1e-6)


def test_coeficientes_do_peso_e_da_permanente():
    """Peso das peças com 1,25 e o que vai além dele, 2,0 kN/m² nos degraus, com 1,50."""
    _p, e = _galpao(2)
    x = _resolvida(e, permanente=2.0, topo=cj.LIVRE)
    _f, r = resolver(x.m, [x.com_peso(0.0, {}, GAMAS)])
    area = sum(a for k in x.areas for _n, a in x.areas[k])
    assert r[x.pe][0][2] == pytest.approx(1.25 * sum(x.m.peso.values()) + 1.50 * 2.0 * area, rel=1e-9)
    s, v = x.s, x.v
    c = ah.do_piso(s, v, aco("ASTM A36"), GAMAS)[1]
    L = 2 * (s.corda(s.degraus[0]) - 0.0095) * math.tan(s.degraus[0].meia)
    assert c.sd == pytest.approx((1.25 * 0.00635 * 77.0 + 1.50 * 2.0 + 1.50 * 3.0) * L * L / 8, rel=1e-6)


def test_peso_a_favor_governa_os_chumbadores():
    """O peso aperta a placa: com 1,0 no lugar de 1,25 e 1,50, a mesma força de lado puxa mais os chumbadores."""
    _p, e = _galpao(2)
    r = _verificar(e, _escada(e, permanente=2.0, chumbador='1/2"'))["EH1-pé"]
    q = next(x for x in r.verificacoes if x.nome == "Chumbadores do pé: arrancamento")
    assert q.combinacao.endswith("com o peso a favor")
    assert max(x.aproveitamento for x in r.verificacoes) > 1.0


def test_peso_do_modelo_perto_do_das_pecas():
    """O modelo de barras pesa o mesmo que as peças, a menos dos encontros, em que ele vai de eixo a eixo."""
    _p, e = _galpao(2)
    x = _resolvida(e)
    q = gcs.peso_da_macro(e.conjuntos_metalicos[0], {b.id: b for b in e.barras_metalicas}, {x.id: x for x in e.chapas_metalicas})
    assert sum(x.m.peso.values()) == pytest.approx(q, rel=0.04)


def test_nervura_em_balanco_a_mao():
    """2,5 kN na ponta da nervura do meio da escada: V·L na raiz, com L da face do poste ao eixo da chapa de ponta."""
    _p, e = _galpao(2)
    x = _resolvida(e, guarda=False)
    s, k = x.s, 8
    g = s.degraus[k - 1]
    f, _r = resolver(x.m, [{x.pontas[k, 0]: (0.0, 0.0, -2.5, 0.0, 0.0, 0.0)}])
    da_vez = [i for i, (t, el) in enumerate(zip(x.m.tipos, x.m.elementos)) if t == ah.NERVURA and abs(x.m.nos[el.i][2] - (g.z - s.alt + 0.060)) < 1e-6]
    raizes = [i for i in da_vez if math.hypot(*x.m.nos[x.m.elementos[i].i][:2]) == pytest.approx(s.r0, abs=1e-4)]
    L = (s.corda(g) - 0.00475) / math.cos(g.meia) - s.r0
    # a nervura vizinha só recebe o pouco que passa pela chapa de ponta, que gira com ela
    assert sum(f[0, i, 2] for i in raizes) == pytest.approx(math.copysign(2.5, f[0, raizes[0], 2]), rel=1e-6)
    assert 0.9 * 2.5 * L < abs(f[0, raizes[0], 4]) <= 2.5 * L * 1.001


def test_flexao_da_chapa_em_pe_a_mao():
    """120 × 9,5 em A36, Lb = 0,70 m: J = 34.295 mm⁴ (b·t³/3), A = 1.140 mm², √(J·A) = 6.252,7 mm³; ry = 2,742; λ = 255,3.
    Mpl = 9,5 · 120²/4 · 250 = 8,55 kN·m; Mr = 0,7 · 5,70 = 3,99; λp = 0,13 · 200.000 · 6.252,7/8,55e6 = 19,01; λr = 2 · 200.000 · 6.252,7/3,99e6 = 626,8;
    M = 8,55 − 4,56 · (255,3 − 19,0)/(626,8 − 19,0) = 6,777; dividido por 1,10, 6,161 kN·m."""
    assert ah.momento_da_chapa(ah._Chata(0.120, 0.0095), aco("ASTM A36"), 0.70) == pytest.approx(6.161, rel=2e-3)


def test_solda_e_parede_do_poste_a_mao():
    f = np.array([[0.0, 0.0, 4.0, 0.0, 3.0, 0.0]])
    # dois filetes de 120 mm: 3 · 3,0e6/120² = 625 N/mm na flexão e 4.000/240 = 16,7 no corte
    c = ah.duas_linhas("", f, 120.0, 9.5, 6.0, 485.0)
    assert c.sd == pytest.approx(math.hypot(625.0, 16.667), rel=1e-4) and c.rd == pytest.approx(0.6 * 485 * 6 * math.sqrt(0.5) / 1.35)
    # TC 141,30 × 4,75, η = 120/141,3 = 0,8493: N = 5 · 290 · 4,75² · 1,2123 = 39,66 kN, com o 1,1 da NBR 16239 cancelando o γa1; M = 0,8 · 0,120 · 39,66 = 3,808 kN·m
    c = ah.parede_do_tubo("", f, secao("TC 141,30 × 4,75"), 120.0, 40.0, aco("ASTM A500 Gr. B"), 0.0)[0]
    assert c.aproveitamento == pytest.approx(3.0 / 3.808, rel=1e-3)
    # com meia tensão no poste, kp = 1 − 0,3 · 0,5 · 1,5 = 0,775
    assert ah.parede_do_tubo("", f, secao("TC 141,30 × 4,75"), 120.0, 40.0, aco("ASTM A500 Gr. B"), 0.5)[0].aproveitamento == pytest.approx(3.0 / 3.808 / 0.775, rel=1e-3)


def test_puncao_e_par_de_nervuras_a_mao():
    """TC 141,30 × 4,75 com fy 290: a chapa de 120 × 9,5 com 3 kN·m puxa 6 · 3e6/120² = 1.250 N/mm na ponta, e os 4 kN ao longo do poste, 33; a parede aguenta
    2 · 4,75 · 0,6 · 290/1,10 = 1.503 N/mm. O par de 45,5 mm, β = 0,322: 4 + 20 · 0,322² = 6,074 e
    η = 0,8493: N = 6,074 · 290 · 4,75² · 1,2123 = 48,18 kN; no perfil I, M = 0,120 · 48,18/1,2123 = 4,769 kN·m. Na punção, os 6 kN·m das duas
    contra os mesmos dois planos: 2.500 N/mm, com 67 ao longo."""
    f = np.array([[0.0, 0.0, 4.0, 0.0, 3.0, 0.0]])
    p = secao("TC 141,30 × 4,75")
    q = ah.parede_do_tubo("Parede do poste", f, p, 120.0, 40.0, aco("ASTM A500 Gr. B"), 0.0)[1]
    assert q.titulo == "Punção na parede do poste" and (q.sd, q.rd) == (pytest.approx(math.hypot(1.25, 4 / 120)), pytest.approx(1.5027, abs=5e-4))
    par, sai = ah.parede_no_par("Parede", f, f, p, 120.0, 45.5, aco("ASTM A500 Gr. B"), 0.0)
    assert par.aproveitamento == pytest.approx(6.0 / 4.769, rel=1e-3) and (sai.sd, sai.rd) == (pytest.approx(math.hypot(2.5, 8 / 120)), pytest.approx(1.5027, abs=5e-4))
    # a escada de 1,80 m com parede de 4,75 não passa na punção
    _p, e = _galpao(2)
    faltas: dict = {}
    r = _verificar(e, _escada(e, diametro_total=1.80, poste="TC 141,30 × 4,75"), faltas)["EH1-degrau"]
    assert any("fora a conta que já reprova" in k[1] for k in faltas)
    assert next(x for x in r.verificacoes if x.nome == "Punção na parede do poste na nervura").aproveitamento > 1.0


def test_montante_a_mao():
    """1 kN/m no corrimão: o montante leva o vão em planta entre dois deles, a 1,10 m do piso menos o raio do tubo, até o eixo da nervura."""
    _p, e = _galpao(2)
    x = _resolvida(e)
    r = _verificar(e, e.conjuntos_metalicos[-1])["EH1-guarda-corpo"]
    vao = x.leva[1]
    # o tubo encosta na chapa de ponta (0,80 · cos da meia fatia) e termina com ela, 14,75 mm além do eixo da nervura; entre dois, a corda de 27,69°
    meia = (math.radians(360 / 13) + 0.03 / 0.80) / 2
    raio = math.hypot(0.80 * math.cos(meia) + 0.0211, 0.80 * math.sin(meia) + 0.01475 / math.cos(meia) - 0.0211)
    assert vao == pytest.approx(2 * raio * math.sin(math.pi / 13), rel=1e-6)
    braco = 1.10 - 0.0211 + 0.00635 + 0.060
    pior = next(q for q in r.verificacoes if q.nome == "Flexão com força axial do montante")
    m = next(p.valor for p in pior.passos if p.simbolo == "Mx")
    assert m == pytest.approx(1.5 * vao * braco, rel=0.01)


def test_placa_do_pe_a_mao():
    """Poste de 141,3 com 10 kN·m e sem força para baixo, chumbadores a 95 mm do centro nos dois eixos."""
    v = cj.conferir(cj.HELICOIDAL, {})
    lado, a = mh.pe_do_poste(v)
    assert (lado, a) == (pytest.approx(2 * (a + 45.0), abs=11.0), pytest.approx(95.0, abs=5.0))
    por = {}
    for q in ah.placa_do_pe(v, secao("TC 141,30 × 4,75"), aco("ASTM A36"), 0.0, 10.0, 0.0, 485.0):
        if q.titulo not in por or q.sd > por[q.titulo].sd:
            por[q.titulo] = q
    aperta = 70.65 * math.sin(math.pi / 4) / (math.pi / 4)                        # 63,6 mm
    de_frente = 10000 / (2 * (a + aperta))
    longe = math.sqrt(2) * a + aperta
    diagonal = 10000 * longe / (longe ** 2 + 2 * aperta ** 2)                     # os três que ficam do lado que puxa
    assert por["Chumbadores do pé: arrancamento"].sd == pytest.approx(max(de_frente, diagonal), rel=1e-6)
    # 40 kN para baixo tiram 40 · 63,6 mm do momento que puxa os chumbadores
    com_peso = max(q.sd for q in ah.placa_do_pe(v, secao("TC 141,30 × 4,75"), aco("ASTM A36"), 40.0, 10.0, 0.0, 485.0) if q.titulo == "Chumbadores do pé: arrancamento")
    assert com_peso == pytest.approx(max(de_frente, diagonal) * (10000 - 40 * aperta) / 10000, rel=1e-6)
    # solda em volta: M/(π·r²)
    assert por["Solda do poste na placa"].sd == pytest.approx(10e6 / (math.pi * 70.65 ** 2), rel=1e-6)


def test_segunda_ordem_a_mao():
    # TC 141,30 × 4,75: I = π/64 · (141,3⁴ − 131,8⁴) = 475,6 cm⁴; Ne = π² · 200.000 · 475,6e4/6.300² = 236,5 kN; N = 40: 1/(1 − 40/201,0) = 1,248
    assert ah.segunda_ordem(40.0, secao("TC 141,30 × 4,75"), 6.3) == pytest.approx(1.248, abs=2e-3)


def test_piso_a_mao():
    """Faixa de 6,35 em A36: 6,35²/4 · 250/1,1 = 2,291 kN·m/m."""
    _p, e = _galpao(2)
    s, v = _s(_escada(e))
    c, _sobre = ah.do_piso(s, v, aco("ASTM A36"), GAMAS)
    assert c.rd == pytest.approx(2.291, abs=1e-3)
    g = s.degraus[0]
    L = 2 * (0.80 * math.cos(g.meia) - 0.0095) * math.tan(g.meia)
    pp = 1.25 * 0.00635 * 77.0 * L * L / 8
    assert c.sd == pytest.approx(pp + 1.5 * 2.5 * (L / 4 - 0.10 / 8) / (0.10 + L / 2), rel=1e-6)


def test_a_de_partida_passa_e_a_livre_diz_que_o_pe_nao_aguenta():
    _p, e = _galpao(2)
    faltas: dict = {}
    r = _verificar(e, _escada(e), faltas)
    assert set(r) == {"EH1-poste", "EH1-degrau", "EH1-guarda-corpo", "EH1-pé"}
    assert all(q.aproveitamento <= 1.0 for x in r.values() for q in x.verificacoes)
    assert any("ligação da chegada" in k[1] for k in faltas) and any("laje ou fundação" in k[1] for k in faltas)
    # a nervura sozinha, nos limites da NBR 16239, diz que atende; duas vizinhas e o montante, soldado na ponta dele, saem em aviso, com o número
    assert {q.nome for x in r.values() for q in x.verificacoes if "arede do" in q.nome} == {"Parede do poste na nervura", "Punção na parede do poste na nervura"}
    parede, ponta = sorted((k[1] for k in faltas if k[1].startswith("parede do poste")), key=lambda k: "na ponta dele" in k)
    assert "50 % (parede do montante na solda)" in ponta
    assert "87 % (punção na parede do poste nas duas nervuras)" in parede
    _p, e = _galpao(2)
    faltas = {}
    r = _verificar(e, _escada(e, topo=cj.LIVRE), faltas)
    assert max(q.aproveitamento for q in r["EH1-pé"].verificacoes) > 1.0
    assert any("mm de lado" in k[1] for k in faltas)


def test_peca_mudada_a_mao_nao_se_verifica():
    _p, e = _galpao(2)
    c = _escada(e)
    next(x for x in e.chapas_metalicas if x.id == c.criadas["DG3"]).espessura = 4.75
    faltas: dict = {}
    assert _verificar(e, c, faltas) == {}
    assert "como a macro as faz" in next(iter(faltas))[1]


def test_no_processamento_e_na_assinatura():
    from estructo.aco import verificacao_edificio as ve
    from estructo.aplicacoes import pilares_do_modelo as pdm
    p, e = _galpao(2)
    c = _escada(e)
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    minhas = [x for x in r.perfis if x.tipo == ah.TIPO]
    assert len(minhas) == 4 and all(x.verificado for x in minhas)
    assert any("Escada helicoidal (EH1)" in a for a in r.avisos)
    antes = copy.deepcopy(gcs.lidas_pelo_calculo(e))
    c.parametros["variavel"] = 4.0
    assert gcs.lidas_pelo_calculo(e) != antes
