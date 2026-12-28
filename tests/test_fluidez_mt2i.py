"""MT.2i: a laje de painéis até os 50 ms. Oráculo: o caminho geral de cada conta (o GEOS, o laço, a cópia funda comum) e a planta desenhada inteira."""
from __future__ import annotations

import copy
import random

import numpy as np
import pytest
from shapely.geometry import Polygon
from test_alveolar_fluidez_mt2 import obra  # noqa: F401  (fixture)

from estructo import planta as pl
from estructo.geometria import solidos_alveolares as sa
from estructo.modelo import alveolares as al
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import pecas_alveolares as pa

SECAO = al.secao_por_medidas("Teste 20", 1.20, 0.20, 6, 0.15, 0.14)


def _anel(sorte, x0, y0, x1, y1) -> list:
    """O retângulo a partir de um canto ao acaso, em qualquer sentido."""
    c, k = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], sorte.randrange(4)
    c = c[k:] + c[:k]
    return c[::-1] if sorte.random() < 0.5 else c


# --- as contas do retângulo -------------------------------------------------------------------------------------------
def test_distribuir_do_retangulo_e_o_do_caminho_geral(monkeypatch):
    sorte, casos = random.Random(11), []
    for _ in range(400):
        casas = sorte.choice([2, 6, 15])
        x, y, l, b = (round(sorte.uniform(*de), casas) for de in ((-30, 60), (-30, 60), (2, 12), (2, 12)))
        w = [sorte.choice([0.15, 0.2, 0.3, 0.6]) / 2 for _ in range(4)]
        e = [sorte.choice([0.0, 0.0, 0.05, -0.05]) for _ in range(4)]
        vigas = [(x - 3, y + e[0] - w[0], x + l + 3, y + e[0] + w[0]), (x - 3, y + b + e[1] - w[1], x + l + 3, y + b + e[1] + w[1]),
                 (x + e[2] - w[2], y, x + e[2] + w[2], y + b), (x + l + e[3] - w[3], y, x + l + e[3] + w[3], y + b)]
        if sorte.random() < 0.2:
            vigas.pop(sorte.randrange(4))
        pilares = [(x - 0.1, y - 0.2, x + 0.1, y + 0.2)] if sorte.random() < 0.2 else []
        casos.append((_anel(sorte, x, y, x + l, y + b), sorte.choice([1.2, 1.25, 2.5]), sorte.choice([0.0, 90.0, 180.0, 270.0, 30.0]),
                      al.CriteriosPaineis(lado=sorte.choice(list(al.LADOS))), [], [_anel(sorte, *v) for v in vigas], [_anel(sorte, *p) for p in pilares]))
    usado, original = [], al._livre_reto
    monkeypatch.setattr(al, "_livre_reto", lambda *a: usado.append(original(*a)) or usado[-1])
    feitas = [repr(al.distribuir(*c)) for c in casos]
    monkeypatch.setattr(al, "_livre_reto", lambda *_a: None)
    assert feitas == [repr(al.distribuir(*c)) for c in casos]
    assert 100 < sum(u is not None for u in usado) < 400                         # os dois caminhos passaram


def test_o_que_a_laje_toca_e_o_que_o_geos_diz():
    """Nas caixas ou no GEOS, a laje toca o que cruza o contorno dela com 2 cm em volta: longe, perto, no limite, de canto e inclinado."""
    sorte, total = random.Random(13), 0
    vaos = [0.0, 1e-9, -1e-9, 0.02, 0.02 + 1e-9, 0.02 - 1e-9, 0.0199, 0.0201, 0.0141, 0.01415, 0.014, 0.3, -0.1, 0.02 + 5e-7]

    def torto(c):
        a = sorte.choice([0.001, 0.3, 0.7])
        return [(x * np.cos(a) - y * np.sin(a), x * np.sin(a) + y * np.cos(a)) for x, y in c] if sorte.random() < 0.15 else c
    for _ in range(400):
        x, y, l, b = sorte.choice([0, 1.1, 35.2]), sorte.choice([0, 2.3]), sorte.choice([4, 0.5, 7.03]), sorte.choice([5, 3.33])
        lajes = [torto(_anel(sorte, x, y, x + l, y + b)), [(x, y), (x + l, y), (x + l, y + b / 2), (x + l / 2, y + b / 2), (x + l / 2, y + b), (x, y + b)]]
        contornos = []
        for _k in range(12):
            p, q = sorte.choice([0.3, 2, 20]), sorte.choice([0.3, 0.2, 9])
            x0 = sorte.choice([x + l + sorte.choice(vaos), x - p - sorte.choice(vaos), x + sorte.uniform(-3, 3)])
            y0 = sorte.choice([y + b + sorte.choice(vaos), y - q - sorte.choice(vaos), y + sorte.uniform(-3, 3)])
            contornos.append(torto(_anel(sorte, x0, y0, x0 + p, y0 + q))[:sorte.choice([3, 4, 4, 4])])
        lajes, contornos = ([tuple(map(tuple, c)) for c in g] for g in (lajes, contornos))
        obstaculos = al._Obstaculos(tuple(contornos))
        for laje in lajes:
            certo = [k for k, c in enumerate(contornos) if Polygon(laje).buffer(0.02).intersects(Polygon(c))]
            assert obstaculos.que_tocam(laje, lambda: lajes) == certo
            total += len(certo)
    assert 1000 < total < 8000


def test_a_conta_que_falha_no_meio_nao_fica_guardada(monkeypatch):
    laje, viga = ((0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)), ((-1.0, -0.1), (5.0, -0.09), (5.0, 0.11), (-1.0, 0.1))
    obstaculos = al._Obstaculos((viga,))
    with monkeypatch.context() as m:
        m.setattr(al, "_folgado", lambda _c: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            obstaculos.que_tocam(laje, list)
    assert obstaculos.que_tocam(laje, list) == [0]


def test_posicao_e_eixo_do_painel_retangular():
    sorte, torta = random.Random(12), copy.deepcopy(SECAO)
    torta.contorno[0] = (torta.contorno[0][0] + 0.05, torta.contorno[0][1])      # sem simetria: o girado de 180° é outra peça
    secoes = [pa._da_secao(SECAO), pa._da_secao(torta)]
    assert [pa._simetrica(s[2], s[3]) for s in secoes] == [True, False]
    for _ in range(1500):
        casas = sorte.choice([1, 4, 6])
        x, y, l, b = (round(sorte.uniform(*de), casas) for de in ((-50, 50), (-50, 50), (0.3, 12), (0.3, 12)))
        q = el.PainelLaje(_anel(sorte, x, y, x + l, y + b), [], sorte.choice([0.0, 0.3]), sorte.choice([1.2, 0.9]))
        angulo, secao = sorte.choice([0.0, 90.0, 180.0, 270.0]), sorte.choice(secoes)
        (chave, planta, cortes), geral = pa._forma(q, angulo, secao), pa._forma_guardada(tuple(q.contorno), (), q.corte_0, q.corte_1, angulo, secao)
        assert (chave, cortes, planta.wkt) == (geral[0], geral[2], geral[1].wkt)
        assert al.eixo_do_painel(tuple(q.contorno), angulo) == al.medidas(q, angulo).eixo
        x0, y0, x1, y1 = al._girado(Polygon(q.contorno), angulo).bounds
        assert al._girado_reto(al._anel_reto(q.contorno), angulo) == (x0, y0, x1, y1)


def test_retangulos_com_area_em_comum():
    sorte, sim = random.Random(13), 0
    for _ in range(500):
        a, b = (_anel(sorte, x, y, x + sorte.randint(1, 4), y + sorte.randint(1, 4)) for x, y in ((sorte.randint(0, 5), sorte.randint(0, 5)) for _k in range(2)))
        assert pl._reto(a) and pl._area_em_comum(a, b) == (pl.area_em_comum(a, b) > 1e-6)
        sim += pl._area_em_comum(a, b)
    assert 50 < sim < 450
    assert not pl._reto([(0, 0), (4, 0), (5, 3), (0, 3)])


@pytest.mark.parametrize("contorno, furos", [
    ([(0, 0), (6, 0), (6, 1.2), (0, 1.2)], []), ([(0, 0), (6, 0), (5.7, 1.2), (0, 1.2)], []),
    ([(0, 0.2), (0.3, 0.2), (0.3, 0), (6, 0), (6, 1.2), (0, 1.2)], [[(2, 0.3), (2.4, 0.3), (2.4, 0.7), (2, 0.7)]])])
def test_arestas_do_painel_no_3d(contorno, furos):
    """A conta de antes, lado por lado."""
    pytest.importorskip("manifold3d")
    vertices, triangulos, arestas, _volume = sa.malha_local(tuple(contorno), tuple(map(tuple, furos)), tuple(map(tuple, SECAO.contorno)),
                                                            tuple(tuple(map(tuple, a)) for a in SECAO.alveolos), 0.0)
    v, normais, lados = np.array(vertices), [], {}
    for t, (i, j, k) in enumerate(triangulos):
        n = np.cross(v[j] - v[i], v[k] - v[i])
        normais.append(n / max(np.linalg.norm(n), 1e-30))
        for a, b in ((i, j), (j, k), (k, i)):
            lados.setdefault((min(a, b), max(a, b)), []).append(t)
    certas = tuple(e for e, ts in lados.items() if (len(ts) != 2 or float(normais[ts[0]] @ normais[ts[1]]) < sa.QUINA)
                   and not sa._sem_traco(v[e[0]], v[e[1]], SECAO.altura))
    assert arestas == certas and len(arestas) > 50


# --- a seção lida e as cópias -----------------------------------------------------------------------------------------
def test_secao_lida_segue_a_secao_que_muda():
    s = copy.deepcopy(SECAO)
    assert al.problemas_da_secao(s) == [] and al.tipo_da_secao(s) == al.ALVEOLAR
    s.alveolos[0] = [(x + 5.0, y) for x, y in s.alveolos[0]]
    assert al.problemas_da_secao(s)
    s.alveolos[0] = [(x - 5.0, y) for x, y in s.alveolos[0]]
    assert al.problemas_da_secao(s) == []


def _mutaveis(x, vistos=None) -> set:
    """Os ids de tudo o que se pode mudar dentro de `x`."""
    vistos = set() if vistos is None else vistos
    if isinstance(x, (list, dict)) or hasattr(x, "__dict__"):
        vistos.add(id(x))
    for y in x if isinstance(x, (list, tuple)) else x.values() if isinstance(x, dict) else vars(x).values() if hasattr(x, "__dict__") else ():
        _mutaveis(y, vistos)
    return vistos


def test_copias_da_laje_sao_iguais_e_nao_dividem_nada(obra):  # noqa: F811
    _e, pav, _h = obra
    laje = pav.lajes[0]
    laje.nervura.paineis[0].furos = [[(1, 1), (2, 1), (2, 2)]]                    # o painel com abertura vai pelo caminho comum
    laje.nervura.paineis[1].contorno = laje.nervura.paineis[2].contorno           # e um contorno dividido continua dividido na cópia
    outra = copy.deepcopy(laje)
    assert outra == laje and not _mutaveis(outra) & _mutaveis(laje)
    assert outra.nervura.paineis[1].contorno is outra.nervura.paineis[2].contorno
    for nome in vars(laje):
        valor = getattr(laje, nome)
        copia = el.copia_do_campo(nome, valor)
        assert copia == valor and not _mutaveis(copia) & _mutaveis(valor), nome
    rasa = copy.copy(laje)
    assert type(rasa) is type(laje) and vars(rasa) == vars(laje) and rasa.nervura is laje.nervura


# --- a planta ---------------------------------------------------------------------------------------------------------
def test_planta_mantem_os_paineis_das_lajes_que_nao_mudaram(qtbot, obra):  # noqa: F811
    from test_duas_etapas_iu_f105 import _igual_a_inteira

    from estructo_ui.planta import VistaPlanta
    e, pav, h = obra
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(900, 600)
    vista.carregar(e, pav.id)

    def paineis() -> dict:
        por_laje: dict = {}
        for item in vista.itens_paineis:
            assert item.scene() is vista.cena
            por_laje.setdefault(item.data(2), []).append(item)
        assert sum(i.data(1) == "painel" for i in vista.cena.items()) == len(vista.itens_paineis)
        return por_laje

    def comando(dif) -> set:
        """As lajes que ficaram com os mesmos itens."""
        antes = paineis()
        vista.aplicar(dif)
        vista._completar_etapa2()
        _igual_a_inteira(vista)
        depois = paineis()
        assert set(depois) == {x.id for x in pav.lajes if al.e_de_paineis(x)}
        return {i for i, itens in depois.items() if antes.get(i) == itens}
    ids = [x.id for x in pav.lajes]
    assert comando(h.executar(cm.mover(e, [pav.vigas[3].id], 0.13, 0.0))) == set(ids[:2])          # a viga entre a 3ª e a 4ª
    assert comando(h.desfazer()) == set(ids[:2])
    # entre a 1ª e a 2ª: as posições «LA» se renumeram, e as outras lajes mudam de texto
    assert comando(h.executar(cm.mover(e, [pav.vigas[1].id], 0.13, 0.0))) == set()
    h.desfazer()
    vista.redesenhar()
    assert comando(h.executar(al.alterar(e, ids, capa=0.08))) == set(ids)                          # a capa não muda os painéis
    assert comando(h.executar(al.alterar(e, [ids[3]], angulo=pav.lajes[3].nervura.angulo + 90.0))) == set(ids[:3])
    assert comando(h.executar(cm.apagar(e, [ids[3]]))) == set(ids[:3])
    assert ids[3] not in paineis()
    assert comando(h.desfazer()) == set(ids[:3])


@pytest.mark.parametrize("com_capiteis", [False, True])
def test_pilha_dos_paineis_com_cargas(qtbot, obra, com_capiteis):  # noqa: F811
    """As cargas levam os textos «LA» para antes da primeira carga mantida e as linhas dos painéis não vão junto: a laje refeita e os capitéis
    entram pelo item de mesmo Z (revisão de 28/12/2026)."""
    from test_duas_etapas_iu_f105 import _igual_a_inteira

    from estructo_ui.planta import VistaPlanta
    e, pav, h = obra
    xs = (0.0, 5.1, 11.3, 18.6, 27.0)                                              # vãos diferentes: a viga de um lado não renumera os outros
    pav.vigas = [el.Viga(f"V{k + 1}", pontos=[(x, 0), (x, 5)], b=0.30, h=0.50) for k, x in enumerate(xs)] \
        + [el.Viga(f"V{6 + 2 * k + j}", pontos=[(a, 5.0 * j), (b, 5.0 * j)], b=0.30, h=0.50) for k, (a, b) in enumerate(zip(xs, xs[1:])) for j in (0, 1)]
    pav.lajes = [el.Laje(f"L{k + 1}", contorno=[(a, 0), (b, 0), (b, 5), (a, 5)], espessura=0.12) for k, (a, b) in enumerate(zip(xs, xs[1:]))]
    ids = [x.id for x in pav.lajes]
    h.executar(al.distribuir_nas_lajes(e, ids, SECAO, 0.05, 0.0))
    for a, b in zip(xs, xs[1:]):
        h.executar(cm.criar(e, el.CargaPontual(f"C{a}", pontos=[((a + b) / 2, 1.0)], permanente=[0.0, 0.0, 10.0, 0.0, 0.0]), pav.id))
    if com_capiteis:
        for x, a in zip(pav.lajes[:2], xs):
            x.nervura.capiteis = [[(a + 1, 1), (a + 2, 1), (a + 2, 2), (a + 1, 2)]]
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(900, 600)
    vista.carregar(e, pav.id)
    mantidas = 0
    for k, dx in ((3, -0.21), (1, -0.21), (1, -0.07), (2, -0.07), (3, -0.07), (1, -0.07), (4, -0.07)):
        antes = {i.data(2): i for i in vista.itens_paineis if i.zValue() < vista.itens_paineis[1].zValue()}
        vista.aplicar(h.executar(cm.mover(e, [pav.vigas[k].id], dx, 0.0)))
        vista._completar_etapa2()
        _igual_a_inteira(vista)
        mantidas += sum(i in vista.itens_paineis for i in antes.values())
    assert 0 < mantidas < 28
