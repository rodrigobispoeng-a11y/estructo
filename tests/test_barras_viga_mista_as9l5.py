"""AS.9l5: as barras da laje ao longo das vigas mistas, sobre os pilares (D-4229). Oráculos: contas à mão com a NBR 8800:2024, L.2.2.2, L.2.4, L.2.5.7,
L.5.2 e 4.11.6, e pórticos inteiros resolvidos por elementos de barra."""
import itertools
import math

import numpy as np
import pytest

from estructo.aco import armadura_laje_mista as al
from estructo.aco import barras_viga_mista as bv
from estructo.aco import viga_mista as vm
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from tests.test_macros_metalicas_met20d import H, _galpao, _por
from tests.test_prancha_steel_deck_as9j import _doc, _textos
from tests.test_viga_mista_as9g import _laje, _resultado
from tests.test_viga_mista_continua_as9l3 import _portico

LARGO, COMUM = "W 200 × 86,0", "W 200 × 15,0"
ACO = aco("ASTM A572 Gr. 50")


def _solta(vao):
    return [{"s": 0.0, "lado": "inicio", "flexao": 0.0}, {"s": vao, "lado": "fim", "flexao": 0.0}]


def piso(perfil=LARGO, areas=((0.0, 15.0),), soltas=False, sentido=cj.HORIZONTAL_DA_VISTA, **v):
    """12 × 15 m sobre oito pilares: V1 e V2 nas bordas, contínuas em três vãos de 5 m; secundárias a cada 3 m e principais a cada 5 m, articuladas."""
    p, e = _galpao(porticos=4)
    pav = e.pavimentos[-1]
    for q in pav.vigas:
        q.perfil = perfil
        el.sincronizar_perfil(q)
        if soltas:
            q.articulacoes = _solta(15.0)
    for x, j in itertools.product((3.0, 6.0, 9.0), range(3)):
        pav.vigas.append(el.Viga(nome=f"S{x:g}{j}", pontos=[(x, 5.0 * j), (x, 5.0 * j + 5)], perfil="W 310 × 21,0", articulacoes=_solta(5.0)))
    for j in range(4):
        pav.vigas.append(el.Viga(nome=f"T{j}", pontos=[(0.0, 5.0 * j), (12.0, 5.0 * j)], perfil="W 460 × 52,0", articulacoes=_solta(12.0)))
    for a, b in areas:
        _por(e, cj.AREA, [(-0.2, a, H), (12.2, a, H), (12.2, b, H), (-0.2, b, H)], normal=(0.0, 0.0, 1.0), sentido=sentido,
             **{"espessura": "0,95 mm", "viga_mista": True, **v})
    return p, e


def _nas_vigas(e):
    return sorted((b for x in al.do_edificio(e) for b in x.nas_vigas), key=lambda b: (b.barra.nome, b.pontas[0][0].p))


# --- as contas ------------------------------------------------------------------------------------------------------
def test_momento_com_as_barras_a_mao():
    """W 200 × 86 (d 22,2, bf 20,9, tw 1,3, tf 2,06, A 110,9 cm²), 4 ø8 a 11,34 cm da face de cima. Tds = 2,0106·43,478 = 87,42 kN; área comprimida
    (110,9 + 87,42/31,364)/2 = 56,844 cm²: a mesa, 43,054, e 10,607 cm de alma; centro a 2,567 cm da face de baixo. A parte tracionada, 54,056 cm², a
    20,074 cm. M = 54,056·31,364·(20,074 − 2,567) + 87,42·(22,2 + 11,34 − 2,567) = 29.681 + 2.708 = 32.389 kN·cm."""
    r = bv.resistencia(secao(LARGO), ACO, 4 * math.pi * 0.16, 0.1134)
    assert ACO.fy == 345 and r.forca == pytest.approx(87.42, abs=0.01) and r.alma == pytest.approx(0.10607, abs=1e-4)
    assert r.mrd == pytest.approx(323.89, abs=0.05)


def test_momento_por_lamelas():
    """As mesmas barras até a linha neutra entrar na mesa de cima, contra a soma de lamelas de 0,01 mm do perfil sem os raios."""
    from dataclasses import replace
    s = secao(LARGO)
    s = replace(s, area=2 * s.b * s.tf + (s.h - 2 * s.tf) * s.tw)
    y = (np.arange(22200) + 0.5) * 1e-5
    da = np.where((y < s.tf) | (y > s.h - s.tf), s.b, s.tw) * 1e-5
    for area in (2.0, 12.0, 60.0):
        t = area * 1e-4 * vm.FSD * 1000 / (ACO.fy / 1.1 * 1000)
        sinal = 1.0 - 2.0 * np.clip(((da.sum() + t) / 2 - np.cumsum(da) + da) / da, 0.0, 1.0)         # a lamela da linha neutra se divide
        m = ACO.fy / 1.1 * 1000 * (np.sum(sinal * da * y) + t * (s.h + 0.10))
        assert bv.resistencia(s, ACO, area, 0.10).mrd == pytest.approx(m, rel=2e-4)


def test_distorcao_a_mao():
    """h0 = 20,14 cm: √(1 + 1,3·20,14/(4·20,9·2,06)) = 1,07333; [(345/(200000·1,92))²·(20,14/1,3)³·2,06/20,9]^¼ = 0,13115; λdist = 2·1,07333·0,13115."""
    assert bv.esbeltez_da_distorcao(secao(LARGO), 345, 1.92) == pytest.approx(0.2815, abs=2e-4)
    assert bv.esbeltez_da_distorcao(secao(LARGO), 345, 1.0) == pytest.approx(0.2815 * math.sqrt(1.92), abs=3e-4)
    # biengastada: ψ = (1/12)/(1/8) = 0,667, entre 1,92 e 1,67; com 20 % a mais, 0,8, entre 1,67 e 1,53
    x = np.linspace(0.0, 8.0, 81)
    m = 10 * x * (8 - x) / 2 - 10 * 64 / 12
    assert bv.cdist(x, m, 8.0, True) == pytest.approx(1.7533, abs=1e-3) and bv.cdist(x, m, 8.0, True, 1.2) == pytest.approx(1.642, abs=1e-3)
    assert bv.cdist(x, m, 8.0, False) == 1.0


def test_armadura_da_fissura_com_a_tela():
    """tc 7,5 cm, C30, ø8: σ = 416·0,3^0,6·√(30/8) = 391,2 MPa e As = 0,72·3·75000/391,2 = 414 mm²/m; a Q75 dá 75,6 e faltam 3,385 cm²/m, que o ø8
    dá a cada 12,5 cm (4,02). Com ø10, σ = 349,9 e As = 463; faltam 3,87, que ele dá a cada 20 cm (3,93), com menos aço."""
    assert 416 * 0.3 ** 0.6 * math.sqrt(30 / 8) == pytest.approx(391.2, abs=0.1)
    assert bv.armadura(0.075, 30, 0.3, 0.756) == (10.0, 0.20)
    # sem a tela: ø8 pede 4,14 (c/ 10, 5,03), ø10 4,63 (c/ 15, 5,24; 17,5 dá 4,49), ø12,5 5,18 (c/ 20, 6,14)
    assert bv.armadura(0.075, 30, 0.3, 0.0) == (8.0, 0.10)
    # fissura de 0,2 mm pede mais
    assert bv.armadura(0.075, 30, 0.2, 0.756)[1] < 0.20 or bv.armadura(0.075, 30, 0.2, 0.756)[0] > 10


def test_ancoragem_a_mao():
    """ø8, C30: fbd = 2,25·0,7·0,3·30^(2/3)/1,4 = 3,2585 MPa; 0,8/4·434,78/3,2585 = 26,7 cm, mais que 25ø = 20."""
    assert bv.ancoragem(8.0, 30) == pytest.approx(0.2669, abs=2e-4)


def test_o_momento_do_apoio_com_as_barras_contra_porticos_inteiros():
    """160 pórticos de 2 e 3 vãos, todas as alternâncias da sobrecarga (o permanente é 0,4 ou 0,6), pilares moles e rígidos, a viga com a laje fora dos 15 % junto dos
    apoios e o perfil com as barras neles. A envoltória do pórtico só com o perfil, vezes o acréscimo, cobre a do pórtico inteiro (D-4229)."""
    rng, folgas, sem = np.random.default_rng(11), [], []
    s = secao(LARGO)
    for _ in range(160):
        n, junto, perm = int(rng.integers(2, 4)), rng.uniform(1.0, 1.8), rng.choice([0.4, 0.6])
        vaos, razao = rng.uniform(0.8, 1.2, n), rng.uniform(junto / 0.8, 5.0)
        pilar, engastado = rng.choice([0.2, 1.0, 3.0, 10.0]), rng.random() < 0.5
        casos = [np.where(c, 1.0, perm) for c in itertools.product((0, 1), repeat=n)]
        so_perfil = [_portico(vaos, c, 1.0, False, pilar, engastado) for c in casos]
        # EI `junto` nos apoios: o pórtico inteiro dividido por ele, com 1 nos 15 % da ponta
        inteiros = [_portico(vaos, c, razao / junto, True, pilar / junto, engastado) for c in casos]
        # barras no eixo com a inércia que leva o perfil a `junto` vezes a dele
        area = 2.0
        braco = math.sqrt((junto - 1) * s.ix * (s.area + area * 1e-4) / (s.area * area * 1e-4))
        mais = bv.acrescimo(s, area, braco - s.h / 2)
        for v, w, k in [(v, v + d, -1 if d == 0 else 0) for v in range(n - 1) for d in (0, 1)]:
            meu, dele = (max(-q[w][0][k] for q in grupo) for grupo in (so_perfil, inteiros))
            if max(vaos[v] / vaos[v + 1], vaos[v + 1] / vaos[v]) <= 1.5:
                folgas.append((mais * meu - dele) / dele)
                sem.append(meu / dele)
    assert len(folgas) > 300 and min(folgas) > 0.0 and min(sem) < 1.0


# --- o lugar --------------------------------------------------------------------------------------------------------
def test_barras_sobre_os_pilares():
    """Vãos de 5 m: b de cada lado = (5 + 5)/4/8 = 0,3125 m para o lado de dentro e a borda de 0,2 m, menos o cobrimento de 2,5 cm, para o de fora;
    1/4 do vão, 1,25 m, para cada lado do pilar."""
    _p, e = piso()
    x, = al.do_edificio(e)
    barras = _nas_vigas(e)
    assert [b.barra.nome for b in barras] == ["V1"] * 4 + ["V2"] * 4
    for b, y in zip(barras[:4], (0.0, 5.0, 10.0, 15.0)):
        dentro = 0.0 < y < 15.0
        assert b.barra.s == pytest.approx(y) and b.barra.t0 == pytest.approx(0.025) and b.barra.t1 == pytest.approx(0.2 + 0.3125) and b.barra.paralela
        assert (b.barra.antes, b.barra.depois) == (1.25 if y > 0 else 0.0, 1.25 if y < 15 else 0.0)
        assert b.segue is dentro and b.vaos_parecidos is dentro and b.paralela
        assert b.barra.quantos == math.floor(0.4875 / b.barra.passo + 1e-6) + 1
    # as barras que já corriam no mesmo sentido, sobre as principais T1 e T2, param na faixa
    for a in (a for a in x.apoios if a.nome in ("T1", "T2")):
        assert a.t0 == pytest.approx(0.5125) and a.t1 == pytest.approx(12.4 - 0.5125) and a.quantos == math.floor((a.t1 - a.t0) / a.passo + 1e-6) + 1
    assert x.massa_barras == pytest.approx(sum(a.quantos * a.comprimento * math.pi / 4e6 * a.phi ** 2 * 7850 for a in [*x.apoios, *(b.barra for b in barras)]))


def test_onde_nao_vai_barra():
    soltas = _nas_vigas(piso(soltas=True)[1])                                 # articuladas nas pontas da linha: só os pilares de dentro
    assert len(soltas) == 4 and all(b.segue for b in soltas)
    assert not _nas_vigas(piso(barras_apoio="Nenhuma")[1])
    assert not _nas_vigas(piso(viga_mista=False)[1])


def test_duas_areas_que_se_encontram_no_pilar():
    """As mesmas barras com a laje em duas áreas: uma vez só no pilar da junta, inteiras para os dois lados."""
    uma, duas = (_nas_vigas(piso(areas=q)[1]) for q in (((0.0, 15.0),), ((0.0, 5.0), (5.0, 15.0))))
    assert len(duas) == 8 and [(b.barra.antes, b.barra.depois, b.barra.quantos, b.segue) for b in duas] == [(b.barra.antes, b.barra.depois, b.barra.quantos, b.segue) for b in uma]


def test_viga_ao_longo_das_nervuras():
    """Com as chapas ao longo da viga as barras ficam no mesmo lugar do espaço."""
    b = _nas_vigas(piso(sentido=cj.VERTICAL_DA_VISTA)[1])
    assert [(round(q.pontas[0][0].p[0]), round(q.pontas[0][0].p[1])) for q in b[:4]] == [(0, 0), (0, 5), (0, 10), (0, 15)]
    assert all(not q.barra.paralela and q.barra.t1 - q.barra.t0 == pytest.approx(0.4875) and q.barra.comprimento in (1.25, 2.5) for q in b)


# --- a resistência ----------------------------------------------------------------------------------------------------
PASSO = tuple(np.arange(0.15, 5.0, 0.274))


def _no_apoio(momentos, pinos=PASSO, do_outro=1e3):
    b, x = _nas_vigas(piso()[1])[1], np.linspace(0.0, 5.0, 51)
    m = np.atleast_2d(momentos(x))
    kn = bv.forca_dos_pinos(_laje(), pinos, x, m, 5.0, -1, 1.25, b.barra.phi)
    return x, b, bv.no_apoio(secao(LARGO), ACO, _laje(), x, m, 5.0, -1, b, True, kn, np.array([do_outro])), kn[0]


def _continua(x):
    """10 kN/m em 5 m, com 31,25 kN·m no apoio de x = 5: momento nulo a 1,25 m dele."""
    return 10 * x * (5 - x) / 2 - 10 * 25 / 8 * x / 5


def test_os_pinos_que_contam():
    """As barras andam 1,25 m e se ancoram em 26,7 cm: contam os pinos até 0,983 m do pilar. A 0,274 m, de 0,15 a 4,808 m, são os de 0,192, 0,466 e 0,740 m; no
    pilar contam três, a 0,4 m dois e a 0,8 m nenhum."""
    x, _b, (rd, r), kn = _no_apoio(_continua)
    um = vm.por_linha(_laje())
    assert kn[-1] == pytest.approx(3 * um) and kn[46] == pytest.approx(2 * um) and kn[42] == 0.0
    # e valem o momento com as barras só onde os pinos além da estação dão os 87 kN
    assert r is not None and rd[0][-1] == pytest.approx(r.mrd) and np.all((rd[0] > 0) == (kn >= r.forca))
    # um pino depois de onde a barra se ancora não lhe passa força, mesmo antes do momento nulo
    longe = _no_apoio(lambda x: _continua(x) - 60 * x / 5, pinos=(2.9, 3.0, 3.1, 3.9))
    assert not longe[3].any() and longe[2][1] is None


def test_as_barras_precisam_dos_dois_lados():
    assert _no_apoio(_continua, do_outro=50.0)[2][1] is None                   # menos que os 87 kN no outro vão
    assert _no_apoio(lambda x: 10 * x * (5 - x) / 2)[2][1] is None             # sem momento negativo


def test_poucos_pinos_no_edificio():
    """Um pino a cada duas ondas, 56,8 kN cada um, e a barra ancorada até 0,949 m do pilar. Em y = 5 há dois pinos de um lado (0,08 e 0,627 m) e um do outro
    (0,467; o seguinte a 1,013): os dois vãos ficam sem as barras. Em y = 10, dois de cada lado (0,16 e 0,707; 0,387 e 0,933): 113,6 kN, mais que 87."""
    p, e = piso(conector_passo=2)
    contam = [(q.nome[-1], [("x = 5" in a, "contadas" in a) for a in q.avisos if a.startswith("Barras no apoio")]) for q in _resultado(p, e).perfis if q.nome.startswith("V1")]
    assert contam == [("1", [(False, False), (True, False)]), ("2", [(False, False), (True, True)]), ("3", [(False, True), (True, False)])]


def test_barras_mais_fortes_que_o_perfil_nao_param_a_conta():
    from dataclasses import replace
    x, b, _r, kn = _no_apoio(_continua)
    b = replace(b, barra=replace(b.barra, quantos=40, phi=12.5))               # 49 cm²: 2.134 kN contra 29 × 31,36 = 910 kN do W 150 × 22,5
    assert bv.no_apoio(secao("W 150 × 22,5"), ACO, _laje(), x, np.atleast_2d(_continua(x)), 5.0, -1, b, True, np.full((1, len(x)), 1e4), np.array([1e4]))[1] is None


def test_dois_pisos_de_barras_metalicas_na_mesma_planta():
    """Vigas lançadas como barras em z = 3 e 6 m, com o pilar do meio só embaixo: as barras param nos pilares de cada piso, em qualquer ordem."""
    from estructo.modelo.barras_metalicas import BarraMetalica
    for ordem in (1, -1):
        _p, e = _galpao(porticos=4)
        e.pavimentos[-1].vigas.clear()
        e.pilares.clear()
        for z in (3.0, 6.0)[::ordem]:
            for x in (0.0, 3.0, 6.0, 9.0, 12.0):
                e.barras_metalicas.append(BarraMetalica(nome=f"B{x:g}z{z:g}", inicio=(x, 0, z), fim=(x, 10, z), funcao="Viga de cobertura",
                                                        perfil=LARGO if x in (0.0, 12.0) else "W 310 × 21,0"))
            for x, y in itertools.product((0.0, 12.0), (0.0, 5.0, 10.0) if z == 3.0 else (0.0, 10.0)):
                e.barras_metalicas.append(BarraMetalica(nome=f"C{x:g}{y:g}{z:g}", inicio=(x, y, z - 3), fim=(x, y, z), perfil="W 200 × 46,1", funcao="Pilar"))
            _por(e, cj.AREA, [(-0.2, 0, z + 0.15), (12.2, 0, z + 0.15), (12.2, 10, z + 0.15), (-0.2, 10, z + 0.15)], normal=(0.0, 0.0, 1.0),
                 sentido=cj.HORIZONTAL_DA_VISTA, espessura="0,95 mm", viga_mista=True)
        onde = {nome: [(round(b.pontas[0][0].p[1], 1), b.barra.comprimento) for b in _nas_vigas(e) if b.barra.nome == nome] for nome in ("B0z3", "B0z6")}
        assert onde == {"B0z3": [(0.0, 1.25), (5.0, 2.5), (10.0, 1.25)], "B0z6": [(0.0, 2.5), (10.0, 2.5)]}, ordem


def test_condicoes_do_perfil_e_dos_vaos():
    from dataclasses import replace
    b, s = _nas_vigas(piso()[1])[1], secao(LARGO)
    assert bv.porque_nao(s, ACO, b) == ""
    assert "4.11.7" in bv.porque_nao(s, ACO, replace(b, vaos_parecidos=False)) and "L.2.5.3" in bv.porque_nao(s, ACO, replace(b, paralela=False))
    assert "dois lados" in bv.porque_nao(s, ACO, replace(b, segue=False))
    assert "L.2.4.1.1" in bv.porque_nao(secao(COMUM), ACO, b)              # bf/2tf = 9,6 > 0,38·√(200000/345) = 9,15
    assert "4.11.6" in bv.porque_nao(secao("W 310 × 38,7"), ACO, b)        # λdist perto de 0,69 (D-4126)


def test_no_edificio():
    """O W 200 × 86 conta com 4 ø8 e o W 200 × 15 só as usa para a fissura; o relatório diz os dois."""
    def apoio(perfil):
        p, e = piso(perfil)
        q = next(q for q in _resultado(p, e).perfis if q.nome.startswith("V1") and "vão 2" in q.nome)
        return next(v for v in q.verificacoes if v.nome.startswith("Flexão no plano da alma")), " ".join(q.avisos)
    v, notas = apoio(LARGO)
    assert v.modo == "Perfil com as barras da laje" and v.resistente == pytest.approx(323.9, abs=0.3) and "contadas na resistência" in notas
    v, notas = apoio(COMUM)
    assert v.modo != "Perfil com as barras da laje" and "só para a fissura" in notas and "a mais, que elas puxam" in notas


def test_na_prancha():
    p, e = piso()
    textos = " ".join(_textos(_doc(e, p, "Laje de steel deck - PN1")))
    assert "ao longo das vigas mistas, sobre os pilares" in textos
    x, = al.do_edificio(e)
    # N1 sobre as vigas da laje, N2 nas pontas da linha e N3 nos pilares de dentro
    assert [b.barra.comprimento for b in x.nas_vigas[:2]] == [1.25, 2.5]
    assert textos.count("N2 ø8 c/12,5 C=125") == 4 and textos.count("N3 ø8 c/12,5 C=250") == 4


def test_a_memoria_do_processamento_ve_as_barras():
    """Mudar o perfil não muda as barras; trocar o vão, a articulação ou a tela, sim."""
    a, b, c = (bv.assinatura(piso(**k)[1]) for k in ({}, {"soltas": True}, {"laje": 0.18}))
    assert a and a != b and a != c


def test_as_barras_param_antes_do_vao_da_laje():
    """Um vão de 25 × 30 cm a 25 cm do eixo da V1, a 30 cm do pilar (o alcance é 1,25 m): desse lado sobram 25 cm menos o cobrimento, e não os
    10/4/8 = 31,25 cm da largura efetiva. Os outros pilares não mudam."""
    def larguras(*vaos):
        _p, e = piso()
        for x0, x1, y0, y1 in vaos:
            _por(e, cj.VAZAR, [(x0, y0, H), (x1, y0, H), (x1, y1, H), (x0, y1, H)], normal=(0.0, 0.0, 1.0))
        (cobrimento,) = {x.cobrimento for x in al.do_edificio(e)}
        return {(b.barra.nome, round(b.pontas[0][0].p[1])): (b.barra.t0, b.barra.t1) for b in _nas_vigas(e)}, cobrimento
    (antes, _c), (depois, c) = larguras(), larguras((0.25, 0.50, 5.3, 5.6))
    mudaram = [k for k in antes if depois[k] != pytest.approx(antes[k])]
    assert mudaram == [("V1", 5)]
    eixo = antes["V1", 5][1] - 10 / 4 / 8
    assert 0.25 - c - 0.05 <= depois["V1", 5][1] - eixo <= 0.25 - c + 1e-6


def test_na_prancha_as_barras_dos_vaos_tem_outra_posicao():
    """Com as barras ao longo das vigas e as de reforço de um vão médio na mesma laje, cada uma tem o seu N."""
    from estructo.aplicacoes import metalica_steel_deck as sd
    _p, e = piso()
    _por(e, cj.VAZAR, [(4.0, 6.5, H), (5.0, 6.5, H), (5.0, 7.1, H), (4.0, 7.1, H)], normal=(0.0, 0.0, 1.0))
    (x,) = al.do_edificio(e)
    das_vigas, dos_vaos = {sd.posicao(x, a) for a in x.barras}, {n for n, _chave in sd._posicoes_dos_vaos(x)}  # noqa: SLF001
    assert x.nas_vigas and dos_vaos and not das_vigas & dos_vaos
