"""VI.11e3t3 (D-2733): nervuradas com o furo encostado na viga ou a 20 cm dela × TQS V26.8 (`python -m tools.obra_padrao_lajes_tqs
--furo-borda`, processado do zero no TQS em 23/12/2026).

Oráculos:
- grelha: trechos e seções b × h (cm; T = com a mesa) dos FOR0003M.GRE (Piso 1, bidirecional) e FOR0004M.GRE (Piso 2, unidirecional),
  lidos com `tools/bench/linhas_secoes_grelha_tqs.py`. Aqui só as linhas que não vão de viga a viga, e o total de linhas da laje;
- aço positivo: momentos e armaduras dos FOR0003.FAP e FOR0004.FAP, lidos com `tools/bench/faixas_nervuras_tqs.py --registros`.
  Md = Mk · 1,4 · 9,80665 · b; o mínimo à mão: 0,15 % · b · h, 37,2 × 30 → 1,674 cm²; 43,05 × 30 → 1,937 cm².

Diferenças assumidas (D-2733): na L4 do Piso 1 o TQS
liga as duas partes da faixa com quatro barras de 36 cm no meio das cubetas; na L6 há uma tira de 2,8 cm entre o furo e a faixa.
"""
import pytest

from estructo.lajes import dimensionamento as dm
from estructo.lajes import furos as fu
from estructo.lajes import macicos_bi as mb
from estructo.lajes import processamento as pl
from estructo.lajes.macicos_uni import malha
from estructo.modelo import Criterio
from tools.bench.linhas_secoes_grelha_tqs import _do_estructo, iguais, trechos
from tools.obra_padrao_lajes_tqs import projeto_lajes

TF = 9.80665
GRE_BI = {
    "L1": ((0, 5, 0, 5), 19, {
        ("x", 0.261): [(0.0, 1.833, "37.2x30"), (3.167, 5.0, "37.2x30")],
        ("x", 0.976): [(0.0, 1.833, "16.1x30T"), (3.167, 5.0, "16.1x30T")], ("x", 1.29): [(1.586, 3.414, "43.0x30")],
        ("y", 1.833): [(0.0, 1.586, "33.4x30")], ("y", 2.195): [(1.29, 5.0, "16.1x30T")],
        ("y", 2.805): [(1.29, 5.0, "16.1x30T")], ("y", 3.167): [(0.0, 1.586, "33.4x30")]}),
    "L2": ((5, 10, 0, 5), 19, {
        ("x", 1.833): [(5.0, 6.586, "33.4x30")], ("x", 2.195): [(6.29, 10.0, "16.1x30T")],
        ("x", 2.805): [(6.29, 10.0, "16.1x30T")], ("x", 3.167): [(5.0, 6.586, "33.4x30")],
        ("y", 5.261): [(0.0, 1.833, "37.2x30"), (3.167, 5.0, "37.2x30")],
        ("y", 5.976): [(0.0, 1.833, "16.1x30T"), (3.167, 5.0, "16.1x30T")], ("y", 6.29): [(1.586, 3.414, "43.0x30")]}),
    "L3": ((10, 15, 0, 5), 20, {                              # D-3372: a faixa partida no recorte do pilar, 7,5 + 29,7
        ("x", 0.113): [(10.25, 13.71, "7.5x30")], ("x", 0.298): [(10.0, 13.71, "29.7x30")], ("x", 0.976): [(10.0, 13.71, "16.1x30T")],
        ("x", 1.29): [(13.414, 15.0, "43.0x30")], ("y", 13.71): [(0.0, 1.586, "43.0x30")],
        ("y", 14.024): [(1.29, 5.0, "16.1x30T")], ("y", 14.701): [(1.29, 5.0, "29.7x30")],
        ("y", 14.887): [(1.29, 4.75, "7.5x30")]}),
    "L4": ((0, 5, 5, 10), 20, {
        ("x", 8.61): [(1.586, 3.414, "23.1x30")], ("x", 9.024): [(0.0, 1.833, "16.1x30T"), (3.167, 5.0, "16.1x30T")],
        ("x", 9.639): [(0.0, 1.833, "17.2x30"), (3.167, 5.0, "17.2x30")], ("y", 1.833): [(8.414, 10.0, "33.4x30")],
        ("y", 2.195): [(5.0, 8.61, "16.1x30T")], ("y", 2.805): [(5.0, 8.61, "16.1x30T")],
        ("y", 3.167): [(8.414, 10.0, "33.4x30")]}),
    "L5": ((5, 10, 5, 10), 19, {
        ("x", 5.261): [(5.0, 6.153, "37.2x30"), (8.847, 10.0, "37.2x30")],
        ("x", 5.976): [(5.0, 6.153, "16.1x30T"), (8.847, 10.0, "16.1x30T")], ("x", 6.29): [(5.976, 9.024, "43.0x30")],
        ("y", 6.153): [(5.0, 6.586, "19.4x30")], ("y", 6.586): [(6.29, 10.0, "16.1x30T")],
        ("y", 7.195): [(6.29, 10.0, "16.1x30T")], ("y", 7.805): [(6.29, 10.0, "16.1x30T")],
        ("y", 8.414): [(6.29, 10.0, "16.1x30T")], ("y", 8.847): [(5.0, 6.586, "19.4x30")]}),
    "L6": ((10, 15, 5, 10), 21, {
        ("x", 9.315): [(11.586, 13.414, "42.1x30")], ("x", 9.739): [(10.0, 12.288, "37.2x30"), (12.712, 15.0, "37.2x30")],
        ("y", 11.89): [(9.024, 10.0, "44.9x30")], ("y", 12.288): [(9.024, 10.0, "2.5x30")],
        ("y", 12.712): [(9.024, 10.0, "2.5x30")], ("y", 13.11): [(9.024, 10.0, "44.9x30")]})}
GRE_UNI = {
    "L1": ((0, 5, 0, 5), 16, {
        ("x", 1.565): [(0.0, 0.887, "48.0x30")], ("x", 2.062): [(0.0, 0.887, "27.5x30")],
        ("x", 2.465): [(0.887, 5.0, "12.0x30")], ("x", 2.902): [(0.0, 0.887, "20.5x30")],
        ("x", 3.365): [(0.0, 0.887, "48.0x30")], ("y", 0.237): [(0.0, 2.062, "32.5x30"), (2.902, 5.0, "32.5x30")],
        ("y", 0.588): [(1.265, 2.062, "37.5x30"), (2.902, 3.665, "37.5x30")], ("y", 0.887): [(1.265, 3.665, "22.5x30")]}),
    "L2": ((5, 10, 0, 5), 15, {
        ("x", 1.8): [(5.0, 6.935, "40.0x30")], ("x", 2.1): [(6.075, 6.935, "20.0x30")],
        ("x", 2.9): [(6.075, 6.935, "20.0x30")], ("x", 3.2): [(5.0, 6.935, "40.0x30")],
        ("y", 5.135): [(0.125, 1.8, "12.0x30"), (3.2, 4.8, "12.0x30")],
        ("y", 5.735): [(0.0, 1.8, "12.0x30"), (3.2, 5.0, "12.0x30")], ("y", 6.075): [(1.8, 3.2, "40.0x30")]}),
    "L3": ((10, 15, 0, 5), 16, {
        ("x", 0.1): [(10.25, 11.8, "5.0x30"), (13.2, 14.85, "5.0x30")],
        ("x", 0.665): [(10.0, 11.8, "12.0x30"), (13.2, 15.0, "12.0x30")], ("x", 1.04): [(11.8, 13.2, "33.0x30")],
        ("y", 11.8): [(0.0, 1.865, "40.0x30")], ("y", 12.1): [(1.04, 1.865, "20.0x30")],
        ("y", 12.9): [(1.04, 1.865, "20.0x30")], ("y", 13.2): [(0.0, 1.865, "40.0x30")]}),
    "L4": ((0, 5, 5, 10), 16, {
        ("x", 6.8): [(0.0, 1.935, "40.0x30")], ("x", 7.1): [(1.175, 1.935, "20.0x30")],
        ("x", 7.9): [(1.175, 1.935, "20.0x30")], ("x", 8.2): [(0.0, 1.935, "40.0x30")], ("y", 0.235): [(6.8, 8.2, "8.0x30")],
        ("y", 0.735): [(5.0, 6.8, "12.0x30"), (8.2, 10.0, "12.0x30")], ("y", 1.175): [(6.8, 8.2, "20.0x30")]}),
    "L5": ((5, 10, 5, 10), 17, {
        ("x", 6.565): [(8.662, 10.0, "48.0x30")], ("x", 6.963): [(8.662, 10.0, "7.5x30")],
        ("x", 7.465): [(5.0, 8.662, "12.0x30")], ("x", 8.002): [(8.662, 10.0, "0.5x30")],
        ("x", 8.365): [(8.662, 10.0, "48.0x30")], ("y", 8.662): [(6.265, 8.665, "52.5x30")],
        ("y", 8.963): [(6.265, 6.963, "7.5x30"), (8.002, 8.665, "7.5x30")],
        ("y", 9.3): [(6.265, 6.963, "60.0x30"), (8.002, 8.665, "60.0x30")],
        ("y", 9.762): [(5.0, 6.963, "32.5x30"), (8.002, 9.875, "32.5x30")]})}


@pytest.fixture(scope="module")
def projeto():
    """O modelo com os critérios da obra no TQS: concreto armado a 2,5 tf/m³ e o volume da cubeta com duas casas (0,05 m³)."""
    proj = projeto_lajes(furo_borda=True)
    ed = proj.edificios[0]
    proj.criterios.append(Criterio("peso_especifico_concreto_armado", 2.5 * TF, "edifício", ed.id))
    for laje in ed.pavimentos[1].lajes:
        laje.nervura.forma.volume_vazio = 0.05
    return proj


def _grelha(projeto, piso):
    from estructo.vigas import processamento as vp
    ed = projeto.edificios[0]
    s = vp.grelha_carregada(projeto, ed, ed.pavimentos[piso].id)
    assert s.erros == []
    return s


def _lajes(projeto, piso):
    ed = projeto.edificios[0]
    return {lp.nome: lp for lp in pl.processar_pavimento(projeto, ed, ed.pavimentos[piso].id).lajes.values()}


@pytest.fixture(scope="module")
def grelhas(projeto):
    return {1: _grelha(projeto, 1), 2: _grelha(projeto, 2)}


@pytest.fixture(scope="module")
def bi(projeto):
    return _lajes(projeto, 1)


@pytest.fixture(scope="module")
def uni(projeto):
    return _lajes(projeto, 2)


@pytest.mark.parametrize("piso, laje", [(1, q) for q in GRE_BI] + [(2, q) for q in GRE_UNI])
def test_trechos_e_secoes_do_gre(grelhas, piso, laje):
    caixa, quantas, do_tqs = (GRE_BI if piso == 1 else GRE_UNI)[laje]
    linhas = trechos(_do_estructo(grelhas[piso], caixa))
    assert len(linhas) == quantas                                      # nenhuma linha a mais nem a menos que o .GRE
    for (d, c), esperado in do_tqs.items():
        achado = [v for (dd, cc), v in linhas.items() if dd == d and abs(cc - c) < 0.0015]
        assert len(achado) == 1 and iguais(esperado, achado[0]), (d, c, achado)


# (laje, direção, linha, meio do trecho em m, b em cm): (Mk em tf·m/m, As em cm²) do FAP
FAP_BI = {("L1", "x", 0.261, 1.0, 37.2): (1.7312, 1.674), ("L1", "x", 1.290, 2.5, 43.05): (1.9281, 1.9373),
          ("L1", "y", 1.833, 0.8, 33.4): (1.2802, 1.503), ("L2", "y", 6.290, 2.5, 43.05): (2.2262, 1.9373),
          ("L4", "x", 8.610, 2.5, 23.05): (2.1870, 1.0372), ("L4", "x", 9.639, 1.0, 17.2): (1.4119, 0.774),
          ("L4", "x", 9.825, 2.5, 20.0): (2.7857, 0.900), ("L6", "x", 9.315, 12.5, 42.1): (2.3446, 1.8945)}
FAP_UNI = {("L1", "y", 0.237, 1.0, 32.5): (5.1738, 2.1586), ("L1", "x", 2.062, 0.5, 27.5): (1.9621, 1.2375),
           ("L1", "y", 0.887, 2.4, 22.5): (3.6370, 1.0405), ("L1", "x", 2.465, 3.0, 12): (3.9938, 0.5800),
           ("L2", "y", 6.075, 2.5, 40): (1.5545, 1.8000), ("L2", "x", 1.8, 6.0, 40): (0.7620, 1.8000),
           ("L2", "y", 5.735, 1.0, 12): (3.5744, 0.5400), ("L3", "x", 1.04, 12.5, 33): (1.6426, 1.4850),
           ("L3", "y", 10.238, 2.5, 32.5): (4.8643, 2.0256), ("L4", "y", 0.235, 7.5, 8): (0.9013, 0.3600),
           ("L4", "y", 1.175, 7.5, 20): (2.6545, 0.9000), ("L5", "y", 8.662, 7.4, 52.5): (1.3891, 2.3625),
           ("L5", "y", 9.762, 9.0, 32.5): (3.9060, 1.6284), ("L5", "x", 6.565, 9.3, 48): (1.8141, 2.1600)}


@pytest.mark.parametrize("piso, chave", [(1, q) for q in FAP_BI] + [(2, q) for q in FAP_UNI])
def test_aco_positivo_do_fap(bi, uni, piso, chave):
    laje, d, c, u, b = chave
    mk, as_tqs = (FAP_BI if piso == 1 else FAP_UNI)[chave]
    lp = (bi if piso == 1 else uni)[laje]
    g0, g1 = lp.painel.faces(d)
    (n,) = [n for n in lp.nervurada.nervuras[d] if abs(n.coord - c) < 0.015
            and (g0 if n.pontas[0] is None else n.pontas[0]) < u < (g1 if n.pontas[1] is None else n.pontas[1])]
    assert n.md == pytest.approx(mk * 1.4 * 9.80665 * b / 100, rel=0.05, abs=0.2)
    assert n.as_necessaria == pytest.approx(as_tqs, rel=0.03)


def test_nenhuma_laje_recusada_e_nenhum_furo_sem_caso(bi, uni):
    for lp in [*bi.values(), *uni.values()]:
        assert lp.erro is None and not any("sem caso conferido" in v or "não são cortadas" in v for v in lp.avisos), (lp.nome, lp.avisos)


def _pontos(lp, p):
    """(x, y) a cada 5 cm das barras da posição, só na parte reta."""
    for f in p.faixas:
        d = f.direcao or p.direcao
        k = 0 if d == "x" else 1
        a, b = sorted((f.eixo[0][k], f.eixo[-1][k]))
        for t in fu.posicoes_na_faixa(f):
            n = int((b - a) / 0.05) + 1
            for i in range(n + 1):
                u = a + (b - a) * i / n
                yield (u, t) if d == "x" else (t, u)


@pytest.mark.parametrize("piso", [1, 2])
def test_nenhuma_barra_dentro_dos_furos(bi, uni, piso):
    lajes = (bi if piso == 1 else uni).values()
    furos = [f for lp in lajes for f in lp.painel.furos]
    assert len(furos) == (6 if piso == 1 else 5)
    for lp in lajes:
        for p in lp.armacao.posicoes:
            for x, y in _pontos(lp, p):
                dentro = any(x0 + 1e-3 < x < x1 - 1e-3 and y0 + 1e-3 < y < y1 - 1e-3 for x0, y0, x1, y1 in furos)
                assert not dentro, (lp.nome, p.marca, x, y)


# --- módulos puros ---------------------------------------------------------------------------------------------------
NERVURAS = {d: [0.976, 1.586, 2.195, 2.805, 3.414, 4.024] for d in "xy"}
BW, FACES = {"x": 0.1605, "y": 0.1605}, {d: (0.075, 4.925) for d in "xy"}


def _ret(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def test_moldura_encostada_a_mao():
    """Furo de 2 a 3 m encostado na viga de baixo: tiras de 1,666 a 2,000 (b = 33,4) da viga até a nervura 1,586; em cima dele, de 1,075 a
    1,586 − 0,080 (b = 43,05)."""
    m = mb.moldura(_ret(2, 3, 0.075, 1.075), NERVURAS, BW, [], FACES)
    assert m.limites["x"] == (-float("inf"), 1.586)
    tiras = sorted((d, round(c, 3), round(b, 4)) for d, c, _a, _z, b in m.tiras)
    assert tiras == [("x", 1.29, 0.4308), ("y", 1.833, 0.3337), ("y", 3.167, 0.3337)]
    assert m.bordas == [("x", 0, 0.0, pytest.approx(1.833, abs=1e-3), pytest.approx(3.167, abs=1e-3))]


def test_moldura_recusas():
    assert mb.moldura(_ret(2, 3, 0.075, 1.075), NERVURAS, BW, []) is None                      # sem a face da viga
    assert mb.moldura(_ret(2, 3, 0.0, 1.075), NERVURAS, BW, [], FACES) is None                 # entra na viga
    assert mb.moldura(_ret(2, 3, 0.075, 4.925), NERVURAS, BW, [], FACES) is None               # de viga a viga
    canto = [(3.925, 0.075), (4.85, 0.075), (4.85, 0.15), (4.925, 0.15), (4.925, 1.075), (3.925, 1.075)]
    assert mb.moldura(canto, NERVURAS, BW, [], FACES) is not None                              # a quina do pilar no canto de duas vigas
    solto = [(2.0, 1.7), (2.9, 1.7), (2.9, 1.8), (3.0, 1.8), (3.0, 2.7), (2.0, 2.7)]
    assert mb.moldura(solto, NERVURAS, BW, [], FACES) is None                                  # o mesmo recorte no meio da laje


PECAS = [(s, s + 0.6, t - 0.24, t + 0.24) for t in (0.365 + 0.6 * k for k in range(8)) for s in (0.4 + 0.6 * k for k in range(7))]


def _sem(furo, fora):
    return [p for i, p in enumerate(PECAS) if (i // 7, i % 7) not in fora], [furo]


def test_malha_uni_na_ponta_so_com_o_furo_encostado():
    fora = {(2, 0), (3, 0), (4, 0), (5, 0)}
    pecas, furos = _sem((0.075, 0.775, 2.2, 2.8), fora)
    m = malha(pecas, 0.6, furos, faces=(0.075, 4.925))
    assert m.pontas == {0: [(pytest.approx(2.0625), pytest.approx(2.9025))]}
    pecas, furos = _sem((0.275, 0.775, 2.2, 2.8), fora)
    assert malha(pecas, 0.6, furos, faces=(0.075, 4.925)) is None                              # a 20 cm da viga: sem caso no TQS


def test_reforco_da_ponta_solta_a_mao(bi):
    """L5 do Piso 1: os negativos em x das vigas de 1,00 m de cada lado do furo de 2,50 m vão da face (5,075) a 6,50
    e param no furo (6,25). Perdem
    0,25 de 1,425 m: contam 17,5 % do As. (6 × 0,3117 + 4 × 0,5027) × 0,175 × 2 lados = 1,36 cm² → 3 ø 8 do lado oposto à viga."""
    r = [p for p in bi["L5"].armacao.posicoes if p.papel == fu.PAPEL_REFORCO and p.direcao == "x" and p.face == dm.SUPERIOR]
    assert [(p.bitola, sum(f.quantidade for f in p.faixas)) for p in r] == [(8.0, 3)]


def test_furo_na_viga_sem_faixa_macica_do_lado_oposto():
    """A face do lado oposto ao furo só faz falta se ele também estiver sem nervura: None ali não pode quebrar a leitura."""
    linhas = {"x": [1.3, 1.9, 2.5], "y": [1.6, 2.2, 2.8, 3.4]}
    contorno = _ret(2.0, 3.0, 0.075, 1.075)
    faces = {"x": (0.075, 4.925), "y": (0.075, 4.925)}
    com = mb.moldura(contorno, linhas, {"x": 0.16, "y": 0.16}, [], faces)
    assert com is not None and com.bordas
    for d in ("x", "y"):
        assert mb.moldura(contorno, linhas, {"x": 0.16, "y": 0.16}, [], {**faces, d: (0.075, None)}) == com
