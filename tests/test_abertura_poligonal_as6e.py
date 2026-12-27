"""AS.6e: abertura poligonal e circular no piso metálico, com o rodapé, o requadro e o guarda-corpo dela. As contas de referência estão feitas à mão em
cada teste.

O mezanino dos testes tem vigas na direção y a cada 1,50 m, de 0 a 6,00 m, e o piso vai de (0, 0) a (6,00, 4,00) com a face de cima delas a 3,000 m."""
from __future__ import annotations

import copy
import itertools
import math

import pytest
from shapely.geometry import LineString, Polygon

from estructo.aco import conjuntos_soldados as cs
from estructo.aplicacoes import exportar_cnc
from estructo.cargas import pisos_metalicos as pc
from estructo.modelo import arquivo_provisorio as arq
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import macros_piso as mp
from estructo.modelo import pecas_soldadas as ps
from tests.test_macros_metalicas_met20d import _por
from tests.test_piso_metalico_as6 import CANTOS, COTA, PERFIL, _abertura, _janela, _mezanino, _pecas, _resolvido

R = 0.40
CIRCULO = [(2.25, 1.5), (2.25 + R, 1.5)]
HEXAGONO = [(2.25 + 0.5 * math.cos(k * math.pi / 3), 1.6 + 0.5 * math.sin(k * math.pi / 3)) for k in range(6)]
FORMAS = {"círculo": CIRCULO, "círculo em três tiras": [(3.0, 2.0), (3.6, 2.3)], "hexágono": HEXAGONO,
          "losango com a junta das peças no canto": [(2.2, 1.0), (2.8, 1.6), (2.2, 2.2), (1.6, 1.6)], "triângulo": [(1.7, 1.1), (2.8, 1.1), (2.2, 2.2)],
          "L": [(1.7, 1.1), (2.9, 1.1), (2.9, 1.6), (2.2, 1.6), (2.2, 2.3), (1.7, 2.3)],
          "canto de 6 graus": [(1.277, 1.673), (1.154, 0.973), (1.248, 0.927)],
          "lados curtos": [(3.569, 1.59), (3.519, 1.505), (3.358, 1.472), (3.379, 1.473), (3.305, 1.357), (3.375, 1.295), (3.423, 1.143), (3.429, 1.196)]}


def _na_cota(pontos):
    return [(x, y, COTA) for x, y in pontos]


def _piso(*formas, **v):
    """O piso com uma abertura por lista de pontos: dois são o centro e a borda do círculo."""
    p, e = _mezanino()
    for k, y in enumerate((0.0, 4.0)):                       # as duas bordas sem viga ganham uma, para o guarda-corpo
        e.barras_metalicas.append(bm.BarraMetalica(f"BB{k}", inicio=(0.0, y, COTA - 0.10), fim=(6.0, y, COTA - 0.10), perfil=PERFIL, funcao="Barra"))
    c = _por(e, cj.PISO, CANTOS, **{"requadro": cj.SEMPRE, **v})
    return p, e, _com(e, c, *formas)


def _com(e, c, *formas):
    cm.aplicar(e, cj.lancar(e, cj.com_aberturas(c, _na_cota(q for f in formas for q in f), [len(f) for f in formas])))
    return next(x for x in e.conjuntos_metalicos if x.id == c.id)


def _chapas(e, c) -> dict:
    por = {x.id: x for x in e.chapas_metalicas}
    return {k: por[i] for k, i in c.criadas.items() if i in por}


def _rodapes(e, c) -> dict:
    return {k: q for k, q in _chapas(e, c).items() if k.startswith("PL") and "R" in k}


def _de_cima(q):
    """A chapa em planta: a peça do piso e a tira curvada, pelo contorno; a chapa em pé, pela face de baixo."""
    if abs(q.normal[2]) > 0.5:
        return Polygon([q.ponto(*p)[:2] for p in q.contorno])
    xs, t = [x for x, _y in q.contorno], q.espessura / 2000
    return Polygon([q.ponto(x, 0.0, z)[:2] for x, z in ((min(xs), -t), (max(xs), -t), (max(xs), t), (min(xs), t))])


def _furo(c) -> Polygon:
    (a,) = cj.aberturas(c)
    return Polygon([p[:2] for p in a.contorno])


# --- a abertura no projeto ----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("raio", [0.05, 0.40, 2.0])
def test_o_circulo_fica_a_dois_milimetros_dos_lados(raio):
    q = cj.circulo((1.0, 2.0, COTA), (1.0, 2.0 + raio, COTA))
    n = len(q)
    assert q[0] == pytest.approx((1.0, 2.0 + raio, COTA)) and n % 4 == 0
    assert all(math.dist(p[:2], (1.0, 2.0)) == pytest.approx(raio) for p in q)
    assert raio * (1 - math.cos(math.pi / n)) <= 0.002 + 1e-9
    assert Polygon([p[:2] for p in q]).area == pytest.approx(n / 2 * raio ** 2 * math.sin(2 * math.pi / n))


def test_vai_ao_arquivo_e_volta_e_a_retangular_fica_como_era(tmp_path):
    p, e, c = _piso(CIRCULO, HEXAGONO[:3], [q[:2] for q in _abertura(4.6, 1.0, 5.4, 1.6)])
    assert c.aberturas == [2, 3, 4] and len(c.pontos) == 4 + 9
    arq.salvar(p, tmp_path / "x.ecalc")
    lido = arq.abrir(tmp_path / "x.ecalc").edificios[0].conjuntos_metalicos[0]
    assert (lido.pontos, lido.aberturas) == (c.pontos, c.aberturas)
    # só retângulos: nada de novo no arquivo, que as versões de antes também leem
    so = _por(_mezanino()[1], cj.PISO, [*CANTOS, *_abertura(1.5, 1.2, 3.0, 1.8)])
    assert so.aberturas == [] and cj.quantos_por_abertura(so) == [4]
    assert cj.com_aberturas(c, c.pontos[-4:], [4]).aberturas == []


def test_aberturas_que_nao_batem_com_os_pontos():
    _p, e, c = _piso(HEXAGONO)
    ruim = copy.copy(c)
    ruim.aberturas = [5]
    assert cj.validar_conjuntos([ruim]) == [f"{c.nome}: aberturas inválidas."] and not cj.validar_conjuntos([c])
    with pytest.raises(cm.ComandoRecusado, match="faltam pontos"):
        cj.lancar(e, ruim)
    with pytest.raises(cm.ComandoRecusado, match="se cruza"):
        _com(e, c, [(1.7, 1.1), (2.8, 2.0), (2.8, 1.1), (1.7, 2.0)])


# --- as peças e as cargas -----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("nome", FORMAS)
@pytest.mark.parametrize("piso", [cj.DE_GRADE, cj.DE_XADREZ])
def test_nada_entra_na_abertura_nem_uma_chapa_na_outra(nome, piso):
    _p, e, c = _piso(FORMAS[nome], piso=piso)
    furo, pecas, rodapes = _furo(c), {k: _de_cima(q) for k, q in _pecas(e, c).items()}, {k: _de_cima(q) for k, q in _rodapes(e, c).items()}
    assert all(q.intersection(furo).area < 1e-6 for q in pecas.values())
    assert rodapes and all(furo.buffer(1e-5).contains(q) for q in rodapes.values())
    assert [(k, m) for (k, a), (m, b) in itertools.combinations(rodapes.items(), 2) if a.intersection(b).area > 2e-7] == []
    barras = {x.id: x for x in e.barras_metalicas}
    linhas = {k: LineString([barras[i].inicio[:2], barras[i].fim[:2]]) for k, i in c.barras.items() if i in barras}
    assert not [k for k, x in linhas.items() if x.intersection(furo.buffer(-0.001)).length > 0.0]
    # a carga das peças chega inteira às vigas
    area = sum(q.area for q in _pecas(e, c).values())
    assert sum(x.total("Variável") for x in pc.cargas(e)) == pytest.approx(cj.conferir(cj.PISO, c.parametros)["variavel"] * area, rel=1e-6)


# --- o rodapé -----------------------------------------------------------------------------------------------------------------------------
def test_rodape_da_abertura_circular_e_uma_tira_curvada_por_peca():
    """Raio de 400 mm e chapa de 4,75 mm. A junta de 5 mm entre as duas peças passa pelo centro: cada tira vence π − 2·asen(2,5/400) = 3,12909 rad.
    Pela linha do meio, (400 − 2,375)·3,12909 = 1.244,2 mm. A altura é a da grade, 30 mm, mais 100 mm."""
    _p, e, c = _piso(CIRCULO)
    r = list(_rodapes(e, c).values())
    assert len(r) == 2 and {q.calandrada for q in r} == {4.75}
    for q in r:
        assert (q.arco[0], q.arco[1], q.desenvolvida) == pytest.approx((0.400, 3.12909, 1.2442), abs=1e-4)
        assert q.descricao == "Calandrada 1.244,2 × 130 × 4,8"
        zs = [q.ponto(0, 0, z)[2] for z in q.faixa]
        assert zs == pytest.approx([COTA, COTA + 0.130])
        x = cs.chapa_exata(e, q)
        assert (x.largura, x.altura, x.t, x.calandrada) == (1244.2, 130.0, 4.75, 400.0)
        # massa do que se corta: 1,2442 · 0,130 · 0,00475 · 7850 = 6,031 kg; a do modelo, em lados retos, fica a menos de 0,5 % dela
        assert x.peso == pytest.approx(6.031, abs=0.002) and ps.massa(e, ps.CHAPA, q) == pytest.approx(6.031, rel=0.005)
    (linha,) = [x for x in exportar_cnc.linhas(e) if x.descricao.startswith("Calandrada")]
    assert linha.quantidade == 2 and (linha.peca.comprimento, linha.peca.medidas[0]) == (1244.2, 130.0)
    assert linha.avisos == ["calandrada com 400 mm de raio externo: sai desenvolvida, plana"]


def test_a_prancha_cota_o_arco_pelo_raio():
    """Meia volta de 400 mm num retângulo de 2.000 × 600, com as pontas do arco em x = 600 e 1.400: em vez dos cantos dos lados, as pontas e o raio."""
    from estructo.aplicacoes import metalica_conjuntos as mc
    arco = [(1000 - 400 * math.cos(math.radians(g)), 400 * math.sin(math.radians(g))) for g in range(0, 181, 10)]
    q = [(0.0, 0.0), *arco, (2000.0, 0.0), (2000.0, 600.0), (0.0, 600.0)]
    for k in (0, 7, 12):                                     # comece onde começar o contorno
        ((meio, raio),), cantos = mc._arcos(q[k:] + q[:k])
        assert raio == pytest.approx(400, abs=0.1) and meio == pytest.approx((1000, 400), abs=80)
        assert sorted(cantos) == [(0.0, 0.0), (0.0, 600.0), pytest.approx((600, 0)), pytest.approx((1400, 0)), (2000.0, 0.0), (2000.0, 600.0)]
    # o hexágono e a chapa comum não têm arco
    assert mc._arcos(HEXAGONO) == ([], HEXAGONO)
    # a chapa redonda, com as medidas arredondadas a décimos: só o raio
    for n, r in ((36, 150), (24, 300), (24, 60), (48, 150)):
        redonda = [(round(r + r * math.cos(2 * math.pi * k / n), 1), round(r + r * math.sin(2 * math.pi * k / n), 1)) for k in range(n)]
        ((_onde, raio),), cantos = mc._arcos(redonda)
        assert raio == pytest.approx(r, abs=0.2) and cantos == []
    # MET.42b: a meia volta em décimos, com a primeira corda mais curta, não é um canto redondo
    meia = [(1850.2, 0.0), (1857.7, 75.5), *((round(2250 + 400 * math.cos(math.radians(g)), 1), round(400 * math.sin(math.radians(g)) - 2.5, 1)) for g in range(158, 21, -11)),
            (2642.3, 75.5), (2649.8, 0.0)]
    assert mc._sem_arcos([(0.0, 0.0), *meia, (6000.0, 0.0), (6000.0, 495.0), (0.0, 495.0)])[1] == []
    p, e, _c = _piso(CIRCULO)
    from estructo.aplicacoes import metalica_desenho as md
    textos = {getattr(o.anotacao, "texto", "") for d in md.documentos(e, p.criterios)[0] for o in d.objetos}
    assert "R400" in textos and any("desenvolvida, raio externo 400" in t for t in textos)


def test_rodape_no_canto_obliquo():
    """Lado de 500 mm e canto de 120°: a chapa que encosta começa depois do canto que a outra ocupa, a 4,75·sen 120° = 4,114 mm. A que chega passa."""
    _p, e, c = _piso(HEXAGONO)
    inteiros = [1000 * q.medidas[0] for q in _rodapes(e, c).values() if q.medidas[0] > 0.48]
    assert len(inteiros) == 4 and inteiros == pytest.approx([500 - 4.75 * math.sin(math.radians(120))] * 4, abs=0.02)


@pytest.mark.parametrize("canto, chega, sai", [
    (90, 0.0, 4.75),                                         # como no retângulo
    (60, 4.75 / math.tan(math.radians(60)), 4.75 / math.tan(math.radians(30))),
    (120, 0.0, 4.75 * math.sin(math.radians(120))),
    (225, 0.0, 0.0),                                         # avança para dentro da abertura: as duas abrem uma cunha
    (270, 0.0, -4.75)])                                      # a quina de fora em esquadro: a que sai cobre a ponta da outra
def test_recuos_no_canto(canto, chega, sai):
    """A chapa que chega no canto vem do oeste; a abertura fica à direita dela e a que sai gira `canto` a partir da que chega."""
    g = math.radians(180 + canto)
    assert mp._recuos((-1.0, 0.0), (0.0, 0.0), (math.cos(g), math.sin(g)), 0.00475) == pytest.approx((chega / 1000, sai / 1000), abs=1e-9)


# --- o requadro ---------------------------------------------------------------------------------------------------------------------------
def test_requadro_em_volta_do_circulo_e_a_carga_que_passa_da_travessa():
    """O retângulo do círculo vai de x = 1,85 a 2,65 e de y = 1,10 a 1,90. Com o W 150 × 13,0 (mesa de 100 mm), os eixos ficam a 5 cm dele.

    A travessa de x = 2,70 leva o piso até o meio do vão que sobra até a viga de 3,00: |2,65 − 2,85| = 0,20 m, mais o que passa dela até o arco. A tira com o
    balanço c num vão L = 0,30 pesa nela L/2 + c + c²/(2L), com c = 0,45 − √(r² − y²): a média de c é 0,45 − π·0,40/4 = 0,13584, e a de c²,
    0,2025 − 0,90·0,31416 + 2·0,16/3 = 0,026424. Os 5 cm da borda reta contam 0,05 e 0,0025: 0,20 + 0,08584 + 0,023924/0,60 = 0,3257 m."""
    _p, e, c = _piso(CIRCULO)
    s = _resolvido(e, c)
    assert not s.avisos
    barras = {b.id: b for b in e.barras_metalicas}
    planta = {k: sorted((round(x, 3), round(y, 3)) for x, y, _z in (barras[i].inicio, barras[i].fim)) for k, i in c.barras.items()}
    assert planta == {"A1L1": [(1.5, 1.05), (3.0, 1.05)], "A1L2": [(1.5, 1.95), (3.0, 1.95)],
                      "A1T1": [(1.8, 1.05), (1.8, 1.95)], "A1T2": [(2.7, 1.05), (2.7, 1.95)]}
    assert [b.faixa for b in s.requadro if "T" in b.chave] == pytest.approx([0.3257] * 2, abs=0.002)      # até 2 mm do arco aos lados


def test_a_travessa_do_lado_obliquo_leva_a_carga_dela():
    """Triângulo de 1,60 × 3,00 m com o lado reto em x = 3,30, entre as vigas de 3,00 e de 6,00. A travessa do vértice fica em x = 4,95, a L = 1,05 m da
    viga; o balanço vai de 0,05 a 1,65 m. Média de c = 0,85 e de c² = 0,0025 + 0,08 + 2,56/3 = 0,93583: L/2 + 0,85 + (0,93583 − 0,0025)/(2·1,05) = 1,8194 m.
    A do lado reto fica com meio vão, 0,05 a mais: não há vão entre x = 3,25 e a viga para sobrar piso além da borda."""
    _p, e = _mezanino((0.0, 3.0, 6.0))
    c = _com(e, _por(e, cj.PISO, CANTOS, requadro=cj.SEMPRE), [(3.3, 0.5), (4.9, 0.5), (3.3, 3.5)])
    faixa = {round(b.a[0], 2): b.faixa for b in _resolvido(e, c).requadro if "T" in b.chave}
    assert faixa[4.95] == pytest.approx(1.8194, abs=0.002) and faixa.get(3.25, 0.175) == pytest.approx(0.175, abs=1e-6)


def test_o_balanco_pesa_na_barra_da_beira_pelo_braco():
    """Peça de 0 a 2,00 m com apoios em 0,50 e 1,50: cada ponta de 0,50 leva 0,50²/(2·1,00) = 0,125 m do outro apoio, e as duas se anulam. Com a ponta
    só de um lado, o da beira fica com c + L/2 + c²/(2L)."""
    assert pc._dos_balancos([0.5, 1.5], 0.0, 2.0, [True, True]) == pytest.approx([0.0, 0.0])
    assert pc._dos_balancos([0.0, 1.0], -0.05, 1.5, [True, True]) == pytest.approx([-0.125, 0.125])
    assert pc._dos_balancos([0.0, 1.0], -0.05, 1.10, [True, True]) == [0.0, 0.0]           # a beira na mesa do apoio
    assert pc._dos_balancos([0.0], -1.0, 1.0, [True, True]) == [0.0]


@pytest.mark.parametrize("y, r", [(0.399, 0.40), (0.3999, 0.40), (0.40, 0.40), (0.2985, 0.30), (0.99625 - 0.4001, 0.40)])
def test_circulo_que_encosta_na_borda_ou_na_junta(y, r):
    """Tangente ou 1 mm além: a peça se abre ali em vez de ficar presa por um fio, e o rodapé dá quase a volta."""
    _p, e, c = _piso([(2.25, y), (2.25 + r, y)])
    rodapes = list(_rodapes(e, c).values())
    assert sum(q.desenvolvida for q in rodapes) == pytest.approx(2 * math.pi * r, abs=0.15)
    assert all(q.arco[0] == pytest.approx(r, abs=1e-4) for q in rodapes) and all(_de_cima(q).is_valid for q in _pecas(e, c).values())


def test_grampo_nao_avanca_na_abertura():
    _p, e, c = _piso([(3.40, 1.50), (4.00, 1.50)], grade="25 × 3 / 30 × 100")
    furo = _furo(c)
    grampos = [_de_cima(q) for k, q in _chapas(e, c).items() if k.startswith("PL") and "G" in k]
    assert grampos and max(q.intersection(furo).area for q in grampos) < 1e-6


def test_no_automatico_a_abertura_pequena_dispensa_e_a_larga_pede():
    """O furo de 20 cm de diâmetro se pendura nas barras vizinhas da grade. O de 1,40 m corta a viga de x = 3,00 e deixa a peça solta."""
    _p, e, c = _piso([(2.25, 0.5), (2.35, 0.5)], requadro=cj.AUTOMATICO)
    assert not _resolvido(e, c).requadro
    _p, e, c = _piso([(2.25, 2.0), (2.80, 2.0)], requadro=cj.AUTOMATICO)
    assert {b.chave[2] for b in _resolvido(e, c).requadro} == {"L", "T"}


def test_retangulo_girado_ganha_requadro():
    g = math.radians(30)
    giro = [(2.25 + x * math.cos(g) - y * math.sin(g), 1.5 + x * math.sin(g) + y * math.cos(g)) for x, y in ((-.3, -.2), (.3, -.2), (.3, .2), (-.3, .2))]
    _p, e, c = _piso(giro)
    s = _resolvido(e, c)
    assert c.aberturas == [] and len(s.requadro) == 4 and not s.avisos
    # a caixa dele: 0,60·cos 30° + 0,40·sen 30° = 0,7196 m; os eixos das travessas, com a mesa de 100 mm, a 0,8196 m um do outro
    x = sorted(b.a[0] for b in s.requadro if "T" in b.chave)
    assert x[1] - x[0] == pytest.approx(0.8196, abs=1e-4)


# --- o guarda-corpo -----------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("forma", ["círculo", "hexágono", "triângulo"])
def test_guarda_corpo_em_cima_do_requadro_no_lugar_do_rodape(forma):
    _p, e, c = _piso(FORMAS[forma])
    assert _rodapes(e, c)
    g = _por(e, cj.GUARDA_CORPO, base=[c.id], onde=cj.SO_ABERTURAS)
    c = next(x for x in e.conjuntos_metalicos if x.id == c.id)
    barras, travessas = {b.id: b for b in e.barras_metalicas}, {k: i for k, i in c.barras.items() if k.startswith("A1")}
    eixos = [LineString([barras[i].inicio[:2], barras[i].fim[:2]]) for i in travessas.values()]
    montantes = [barras[i] for i in g.barras.values() if i in barras and math.dist(barras[i].inicio[:2], barras[i].fim[:2]) < 0.001]
    assert len(montantes) >= 4 and all(min(x.distance(LineString([b.inicio[:2], (b.inicio[0], b.inicio[1] + 1e-6)])) for x in eixos) < 0.01 for b in montantes)
    # fechado em volta: o rodapé dele basta, e a borda da abertura fica sem outro
    assert not _rodapes(e, c)


def test_guarda_corpo_so_nas_bordas_deixa_o_rodape_da_abertura():
    _p, e, c = _piso(CIRCULO)
    _por(e, cj.GUARDA_CORPO, base=[c.id], onde=cj.SO_BORDAS)
    assert len(_rodapes(e, next(x for x in e.conjuntos_metalicos if x.id == c.id))) == 2


def test_montante_encostado_no_lado_obliquo():
    """O montante do guarda-corpo do triângulo encosta o recorte dele no lado oblíquo: a peça não pode ficar presa por um fio."""
    _p, e, c = _piso([(1.7, 1.1), (2.8, 1.1), (2.2, 1.9)], [(4.5, 2.5), (4.9, 2.5)], piso=cj.DE_XADREZ)
    _por(e, cj.GUARDA_CORPO, base=[c.id])
    c = next(x for x in e.conjuntos_metalicos if x.id == c.id)
    pecas = [_de_cima(q) for q in _pecas(e, c).values()]
    assert pecas and all(q.is_valid and q.buffer(-0.002).geom_type == "Polygon" for q in pecas)


# --- na vista de trabalho -----------------------------------------------------------------------------------------------------------------
def test_marcar_o_poligono_e_o_circulo_na_planta(qtbot):
    from estructo_ui.vista_trabalho import quadro as qd
    p, e = _mezanino()
    w = _janela(qtbot, p, e)
    w.abrir_vista(next(v for v in w.vistas if v.em_planta))
    _por(e, cj.PISO, CANTOS)
    w.recarregar()
    w._mostrar_macro(e.conjuntos_metalicos[0])
    w.painel.forma_abertura.setCurrentText(cj.POLIGONAL)
    w.marcar_abertura()
    assert "vértices" in w.rotulo_instrucao.text()
    for q in _na_cota(HEXAGONO):
        w.quadro.marcar(q)
    assert w.quadro.fechar_contorno()                        # o Enter
    (c,) = e.conjuntos_metalicos
    assert c.aberturas == [6] and w.quadro.ferramenta == qd.SELECIONAR and w.macro is c
    # o que se cruza avisa e deixa marcar de novo
    w.marcar_abertura()
    for q in _na_cota([(4.0, 1.0), (5.0, 2.0), (5.0, 1.0), (4.0, 2.0)]):
        w.quadro.marcar(q)
    w.quadro.fechar_contorno()
    assert e.conjuntos_metalicos[0].aberturas == [6] and w._abertura == cj.POLIGONAL
    w._esc()
    w.painel.forma_abertura.setCurrentText(cj.CIRCULAR)
    w.marcar_abertura()
    assert "centro" in w.rotulo_instrucao.text()
    centro, borda = _na_cota([(4.5, 2.5), (4.9, 2.5)])
    assert len(w._previa_do_traco(centro, borda)) == len(cj.circulo(centro, borda))
    w.quadro.marcar(centro)
    w.quadro.marcar(borda)
    assert e.conjuntos_metalicos[0].aberturas == [6, 2]
    w.tirar_abertura()
    assert e.conjuntos_metalicos[0].aberturas == [6] and len(e.conjuntos_metalicos[0].pontos) == 10
    w.tirar_abertura()
    assert (e.conjuntos_metalicos[0].aberturas, len(e.conjuntos_metalicos[0].pontos)) == ([], 4) and w.painel.botao_sem_abertura.isHidden()


def test_propriedades_da_chapa_curvada():
    from estructo_ui.janelas import elementos as je
    _p, e, c = _piso(CIRCULO)
    q = next(iter(_rodapes(e, c).values()))
    o = je.AtributosChapaMetalica(q, e)
    lidas = {p.rotulo: p.calcular(o) for p in je.descricao_chapa_metalica([o]).propriedades if p.grupo == "Chapa" and p.calcular}
    assert {k: lidas[k] for k in ("Espessura", "Comprimento aberta", "Largura", "Raio externo")} == \
        {"Espessura": "4,75 mm", "Comprimento aberta": "1.244,2 mm", "Largura": "130,0 mm", "Raio externo": "400,0 mm"}


def test_tira_pendurada_nao_faz_braco():
    """Passarela de 6,00 × 1,00 m, vigas em x = 0, 3 e 6 m, e uma barra em pé na viga da ponta. A tira que a barra tirou da viga se pendura nas vizinhas
    (D-3662), sem aliviar a primeira viga: ela leva meio vão, 1,50 m × 1,00 m × 3 kN/m² = 4,50 kN de sobrecarga."""
    assert pc._dos_balancos([0.0, 3.0], 0.0, 5.884, [True, False]) == [0.0, 0.0]
    _p, e = _mezanino((0.0, 3.0, 6.0))
    e.barras_metalicas.append(bm.BarraMetalica("B1", inicio=(6.0, 0.5, 0.0), fim=(6.0, 0.5, 6.0), perfil="W 200 × 46,1", funcao="Barra"))
    c = _por(e, cj.PISO, _abertura(0.0, 0.0, 6.0, 1.0))
    assert any(any(f.pende) for q in _resolvido(e, c).pecas for f in q.faixas)
    primeira = next(v.id for v in e.pavimentos[1].vigas if v.nome == "V1")
    assert sum(x.total("Variável") for x in pc.cargas(e) if x.id == primeira) == pytest.approx(4.50, abs=0.03)


@pytest.mark.parametrize("pontos", [
    [(3.00, 0.40), (3.65, 0.0), (4.05, 0.35)], [(3.00, 3.60), (3.65, 4.0), (4.05, 3.65)],
    [(3.00, 0.59625), (3.65, 0.99625), (4.05, 0.64625)], [(2.6, 0.5), (3.1, 0.0), (3.6, 0.5), (3.1, 0.99625)]])
def test_vertice_que_encosta_na_borda_ou_na_junta(pontos):
    """O vértice exatamente na borda do piso ou da peça: ela se abre 4 mm ali, e o rodapé segue as bordas da abertura."""
    _p, e, c = _piso(pontos)
    assert all(_de_cima(q).is_valid for q in _pecas(e, c).values())
    assert not any(_de_cima(q).intersection(_furo(c)).area > 1e-6 for q in _pecas(e, c).values())
    # em cada canto de ângulo A sobram t/tan A da chapa que passa, com a ponta em esquadro, e t/sen A + t/tan A da que encosta nela;
    # onde o vértice toca a borda (canto obtuso ou reto), só os 2 mm de cada lado da fenda
    t, n, total = 0.00475, len(pontos), 0.0
    for k, b in enumerate(pontos):
        a, d = pontos[k - 1], pontos[(k + 1) % n]
        total += math.dist(a, b)
        A = abs(math.remainder(math.atan2(a[1] - b[1], a[0] - b[0]) - math.atan2(d[1] - b[1], d[0] - b[0]), 2 * math.pi))
        if A < math.pi / 2 - 1e-9:
            total -= t / math.sin(A) + 2 * t / math.tan(A)
    assert sum(q.medidas[0] for q in _rodapes(e, c).values()) == pytest.approx(total, abs=0.02)


@pytest.mark.parametrize("pontos", [[(2.75, 0.05), (3.17, 0.05), (2.956, 1.175)], [(4.17, 0.83), (4.82, 0.83), (4.494, 3.005)], [(4.1, 2.2), (4.9, 2.2), (4.5, 3.9)]])
def test_grampos_nao_se_sobrepoem(pontos):
    """O grampo que sai de cima da abertura não cai no lugar de outro."""
    _p, e, c = _piso(pontos, requadro=cj.AUTOMATICO)
    grampos = [_de_cima(q) for k, q in _chapas(e, c).items() if "G" in k and k.startswith("PL")]
    assert len(grampos) > 10
    assert all(a.intersection(b).area < 1e-7 for a, b in itertools.combinations(grampos, 2))
    assert not any(a.intersection(_furo(c)).area > 1e-6 for a in grampos)


def test_recorte_alem_da_ultima_viga():
    """Piso de 5,00 × 1,00 m, vigas em x = 0, 2 e 4 m, abertura de 4,30 a 4,60 m em 0,60 m da largura, 3 kN/m². Momentos em relação à viga do meio, com o
    vão de 2,00 m: meio vão (2,00/2 = 1,00 m²) mais o balanço inteiro 1,00 × 2,50/2 = 1,25 m² menos o recorte 0,18 × 2,45/2 = 0,2205 m²."""
    _p, e = _mezanino((0.0, 2.0, 4.0))
    c = _por(e, cj.PISO, [*_abertura(0.0, 0.0, 5.0, 1.0), *_abertura(4.30, 0.20, 4.60, 0.80)], requadro=cj.SEM_REQUADRO)
    nomes = {v.id: v.nome for v in e.pavimentos[1].vigas}
    tem = dict.fromkeys(nomes.values(), 0.0)
    for x in pc.cargas(e):
        tem[nomes[x.id]] += x.total("Variável")
    area = sum(_de_cima(q).area for q in _pecas(e, c).values())
    assert sum(tem.values()) == pytest.approx(3 * area, abs=1e-3)
    assert tem["V3"] == pytest.approx(3 * (1.00 + 1.25 - 0.2205), abs=0.04)


def test_o_apoio_de_dentro_so_cede_o_que_tem():
    mais = pc._dos_balancos([0.0, 0.84], -0.01, 0.80, [True, True])
    assert mais == [0.0, 0.0]
    mais = pc._dos_balancos([-0.01, 0.84], -2.0, 0.60, [True, False])         # o de dentro só tem de 0,415 a 0,60
    assert mais == pytest.approx([0.185, -0.185])
