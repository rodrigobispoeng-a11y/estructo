"""MET.29m: o nó de treliça com banzo ou pilar em tubo na lista de ligações, no 3D, no detalhe em DXF, no ajuste e na calculadora (D-3522). O 3D se confere contra a
geometria da análise, que é outro código (`conferir_no_3d`)."""
from __future__ import annotations

import math
from collections import defaultdict
from types import SimpleNamespace

import numpy as np
import pytest
from test_ligacoes_do_projeto_met29 import importar, leitura
from test_no_de_trelica_no_3d_met29h import L2, NO_PLANO, PERPENDICULAR, aprovada, com_pilar, conferir_no_3d, nos, trocar

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import parede_do_tubo as pt
from estructo.aco import secoes as se
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import ligacoes_projeto as lgp

TC, TQ, TR = "TC 114,30 × 6,30", "TQ 100 × 4,75", "TR 150 × 100 × 6,30"
D48, A36 = "TC 48,30 × 3,00", "ASTM A36"


def _meio(g):
    return [x for x in nos(g) if 0.1 < x.ponto[2] < 5.9]


# --- a lista e o 3D -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("banzo, alma, apoio", ((TC, PERPENDICULAR, lt.MESA), (TQ, NO_PLANO, lt.MESA), (TQ, PERPENDICULAR, lt.MESA), (TR, PERPENDICULAR, lt.ALMA), (TR, NO_PLANO, lt.MESA)))
def test_o_detalhe_calculado_e_o_do_3d(banzo, alma, apoio):
    """No tubo retangular, a chapa que chega à face da largura é a «alma»; no quadrado e no redondo só há um apoio."""
    g = com_pilar(alma, banzo=banzo, diagonal=D48)
    meio = _meio(g)
    assert len(meio) == 9 and all((x.apoio, x.perfis) == (apoio, (D48, banzo)) for x in meio)
    x = aprovada(g, lj.nova(leitura(g), meio))
    r = importar(g)
    assert not r.fora and r.lugares == 9
    x = next(y for y in g.e.ligacoes_projeto if y.id == x.id)
    for k in (0, 4, 8):
        conferir_no_3d(g, x, k)
    assert il.situacao(g.e, x).nome == il.NO_3D


def test_detalhe_mudado_na_calculadora():
    g = com_pilar(NO_PLANO, banzo=TQ, diagonal=D48)
    x = aprovada(g, trocar(lj.nova(leitura(g), _meio(g)[:1]), t_chapa=9.5, altura_chapa=320.0, cobre=90.0))
    assert not importar(g).fora
    conferir_no_3d(g, next(y for y in g.e.ligacoes_projeto if y.id == x.id))


def test_a_diagonal_nao_vira_apoio_das_outras():
    """Todas as peças são tubos do mesmo nó: só o banzo recebe chapa."""
    for banzo in (TQ, D48):
        g = com_pilar(NO_PLANO, banzo=banzo, diagonal=D48, travessa=D48)
        nome = {b.id: b.nome for b in g.e.barras_metalicas}
        assert {nome[x.pecas[0]] for x in lp.lugares(g.e) if x.barras and 0.1 < x.ponto[2] < 5.9} == {"PT1-BZ1", "PT1-BZ2"}


def test_barra_de_uma_cantoneira_diz_o_motivo():
    fora = [x for x in nos(com_pilar(banzo=TQ), False) if 0.1 < x.ponto[2] < 5.9]
    assert len(fora) == 9 and all("use duas peças ou tubo" in x.motivo and x.perfis == (L2, TQ) for x in fora)


# --- a compressão que já corre no tubo -----------------------------------------------------------------------------------
def _esforcos(perfil: str, antes, depois):
    """O tubo de (0, 0, 0) a (0, 0, 2) em duas barras, com o nó na emenda, e os esforços constantes de cada uma: N, Vy, Vz, T, My, Mz."""
    e = lp.Esforcos.__new__(lp.Esforcos)
    e.xyz = {k: np.array([0.0, 0.0, float(k)]) for k in range(3)}
    e.da_peca, e._prontos = defaultdict(list, {"b": [0]}), {}
    barras = [SimpleNamespace(id="b1", no_i=0, no_j=1), SimpleNamespace(id="b2", no_i=1, no_j=2)]
    ests = [SimpleNamespace(barra=b, x=x) for b in ("b1", "b2") for x in (0.0, 1.0)]
    e.v = SimpleNamespace(pecas=[SimpleNamespace(barras=barras)], _estacoes=[(ests,)], esforcos_nas_ligacoes=lambda _k: (np.array([[antes, antes, depois, depois]], float), ["ELU1"]))
    x = lp.Lugar(("b", "d"), lgp.TRELICA, (0.0, 0.0, 1.0), ("", perfil), barras=(lp.BarraDoNo(D48, 0.0),))
    return e, x


@pytest.mark.parametrize("perfil, antes, depois, tensao", (
    ("TQ 100 × 4,75", (-100, 0, 0, 0, 1, 2), (-60, 0, 0, 0, 1, 2), lambda a, w: 100 / a + 3 / w),          # no retangular os dois momentos somam no canto
    ("TC 114,30 × 6,30", (50, 0, 0, 0, 3, 4), (-20, 0, 0, 0, 3, 4), lambda a, w: 20 / a + 5 / w),            # no redondo, a resultante deles
    ("TC 114,30 × 6,30", (50, 0, 0, 0, 0, 0), (90, 0, 0, 0, 0, 0), lambda a, w: 0.0)))                       # só tração
def test_compressao_no_tubo(perfil, antes, depois, tensao, monkeypatch):
    monkeypatch.setattr(lp, "aco_do_perfil", lambda *_: A36)
    e, x = _esforcos(perfil, antes, depois)
    e.projeto = e.edificio = None
    s = lp.secao(perfil)
    assert e.compressao(x) == pytest.approx(tensao(s.area, s.wx) / (250000 / 1.1))
    assert e.compressao(lp.replace(x, pecas=("outra", "d"))) is None


def test_a_compressao_entra_na_ligacao_do_projeto(monkeypatch):
    g = com_pilar(NO_PLANO, banzo=TQ, diagonal=D48)
    lida, meio = leitura(g), _meio(g)[:2]
    casos = {meio[0].pecas: (20.0, -20.0), meio[1].pecas: (15.0, -15.0)}
    monkeypatch.setattr(lida.esforcos, "no_lugar", lambda x, _todos=(): lp.Demanda(["ELU"], np.array([casos.get(x.pecas, (1.0, 1.0))])))
    usos = {meio[0].pecas: 0.204, meio[1].pecas: 0.357}
    monkeypatch.setattr(lida.esforcos, "compressao", lambda x: usos.get(x.pecas, 0.0))
    x = lj.nova(lida, meio)
    assert x.origem == lgp.DO_PORTICO and x.entrada["uso_do_apoio"] == 36.0
    usos[meio[1].pecas] = 0.5
    assert lj.reler(lida, x).entrada["uso_do_apoio"] == 50.0
    x.origem = lgp.DIGITADOS                                        # quem digitou os esforços manda também na compressão, até pedir os do pórtico
    assert lj.reler(lida, x).entrada["uso_do_apoio"] == 36.0 and lj.reler(lida, x, do_portico=True).entrada["uso_do_apoio"] == 50.0


def _na_parede(v, angulos, h0: float, h1: float, z: float) -> np.ndarray:
    """O que a flexão e a punção pedem, a menos da resistência: N + 2M/h1 no retangular, (N + √(N² + 4·(M/0,8h1)²))/2 no redondo e √((N + 6M/h1)² + V²), com o momento de V na meia altura do tubo e o de N a `z` do centro da solda."""
    a = np.radians(angulos)
    n, w = v @ np.cos(a), v @ np.sin(a)
    m = np.abs(w * h0 / 2 + n * z)
    return np.stack([np.abs(n) + 2 * m / h1, (np.abs(n) + np.hypot(n, 2 * m / (0.8 * h1))) / 2, np.hypot(np.abs(n) + 6 * m / h1, w)])


def test_a_combinacao_que_mais_carrega_a_parede_nao_se_perde():
    """Achado da revisão. TQ 100 com 260 mm soldados e barras a ±45°: N = −5,68 e V = 94,5 kN em A; −20,5 e 78,6 em B; −22,3 e −26,5 em C. A tem a maior soma, mas na parede,
    5,68 + 94,5·0,385 = 42,0 contra 20,5 + 78,6·0,385 = 50,8 kN: é B que governa."""
    v = np.array([(-70.84, 62.81), (-70.07, 41.03), (2.97, -34.54)])
    assert int(_na_parede(v, (45.0, -45.0), 100, 260, 0.0)[0].argmax()) == 1
    assert "B" in lp.casos_da_trelica({"nó": lp.Demanda(list("ABC"), v)}, np.array([90.0, 90.0]), (45.0, -45.0), na_parede=True)


def test_no_de_montante_com_uma_diagonal():
    """Segundo achado da revisão: a 0° e −45° os eixos se encontram longe do centro da solda, e B, que não é a maior em nada, governa a parede calculada."""
    combinacoes = {"A": (35.0, -71.25), "B": (27.5, 10.0), "C": (11.25, 41.25)}
    p = lt.sugerir(lt.TRELICA, None, gd.barra("Pilar", TQ, A36), diagonais=[lt.Diagonal(gd.barra(f"D{k + 1}", D48, A36), a, pecas=1) for k, a in enumerate((0.0, -45.0))])
    p.casos = combinacoes
    g = lt.montar(p)
    uso = {k: pt.verificar(g.apoio.parede, *g.apoio.forcas(g, k))[0].aproveitamento for k in combinacoes}
    assert max(uso, key=uso.get) == "B" and uso["B"] > 1 > uso["C"]
    assert "B" in lp.casos_da_trelica({"nó": lp.Demanda(list("ABC"), np.array(list(combinacoes.values())))}, np.array([90.0, 90.0]), (0.0, -45.0), na_parede=True)


@pytest.mark.parametrize("angulos", ((45.0, -45.0), (0.0, -45.0), (0.0, 60.0), (-60.0, -45.0), (50.0, 0.0, -50.0), (0.0, 40.0, -60.0)))
def test_os_casos_escolhidos_cobrem_a_parede(angulos):
    """Combinações sorteadas, com chapas e excentricidades variadas: a pior das escolhidas chega a 99 % da pior de todas."""
    sorteio, rd = np.random.default_rng(29), np.full(len(angulos), 90.0)
    for _ in range(150):
        v = sorteio.normal(size=(12, len(angulos))) * 40
        casos = np.array(list(lp.casos_da_trelica({"nó": lp.Demanda([f"C{k}" for k in range(12)], v)}, rd, angulos, na_parede=True).values()))
        for h0, h1, z in [(a, b, c) for a in (60, 150) for b in (120, 200, 330) for c in (-200, -60, 0, 60, 200)]:
            assert np.all(_na_parede(casos, angulos, h0, h1, z).max(axis=1) >= 0.99 * _na_parede(v, angulos, h0, h1, z).max(axis=1))


def test_tubo_que_nao_se_le_no_portico(monkeypatch):
    """A sugestão das outras ligações segue; esta fica com esforços de exemplo, que a lista acusa."""
    lida = leitura(g := com_pilar(NO_PLANO, banzo=TQ, diagonal=D48))
    monkeypatch.setattr(lida.esforcos, "no_lugar", lambda x, _todos=(): lp.Demanda(["ELU"], np.full((1, len(x.barras)), 20.0)) if x.barras else None)
    monkeypatch.setattr(lida.esforcos, "compressao", lambda _x: None)
    novas, _saem = lj.sugerir_grupos(lida)
    assert g.e and novas and {x.origem for x in novas if x.entrada["pilar"]["perfil"] == TQ} == {lgp.DE_EXEMPLO}


def test_ligacao_antiga_em_perfil_i_nao_muda(monkeypatch):
    """Guardada antes deste campo existir: atualizar os esforços não o cria, e o resultado continua valendo."""
    lida = leitura(g := com_pilar())
    monkeypatch.setattr(lida.esforcos, "no_lugar", lambda _x, _todos=(): lp.Demanda(["ELU"], np.array([(20.0, -20.0)])))
    x = lj.nova(lida, _meio(g)[:1])
    del x.entrada["uso_do_apoio"]
    assert "uso_do_apoio" not in lj.reler(lida, x).entrada


def test_trocar_o_tubo_com_esforcos_digitados(monkeypatch):
    """A compressão digitada era a do tubo antigo: no novo vale a maior entre ela e a do pórtico."""
    lida = leitura(g := com_pilar(NO_PLANO, banzo=TQ, diagonal=D48))
    monkeypatch.setattr(lida.esforcos, "no_lugar", lambda _x, _todos=(): lp.Demanda(["ELU"], np.array([(20.0, -20.0)])))
    monkeypatch.setattr(lida.esforcos, "compressao", lambda _x: 0.56)
    x = lj.nova(lida, _meio(g)[:1])
    x.origem, x.entrada["uso_do_apoio"] = lgp.DIGITADOS, 36.0
    assert lj.reler(lida, x).entrada["uso_do_apoio"] == 36.0
    x.entrada["pilar"]["perfil"] = "TQ 100 × 6,30"                   # o que estava guardado; no modelo é o TQ 100 × 4,75
    assert lj.reler(lida, x).entrada["uso_do_apoio"] == 56.0


# --- o ajuste -------------------------------------------------------------------------------------------------------------
def _no(pilar: str = TQ, forcas=(30.0, -30.0), **campos) -> lt.Parametros:
    p = lt.sugerir(lt.TRELICA, None, gd.barra("Pilar", pilar, A36), diagonais=[lt.Diagonal(gd.barra(f"D{k + 1}", D48, A36), a, pecas=1) for k, a in enumerate((45.0, -45.0))])
    p.casos = {"ELU 1": tuple(forcas)}
    for k, v in campos.items():
        assert hasattr(p, k)
        setattr(p, k, v)
    return p


def test_ajuste_alonga_a_chapa():
    """TQ 100 × 4,75 com 60 kN·cos 45° ao longo dele: M = 42,4 × 0,05 = 2,12 kN·m. Com 100 mm, 2·2120/100 = 42,4 kN contra 250·4,75²/0,92·(2 + 4·√0,92)/1000 = 35,8: falta chapa."""
    antes = _no(altura_chapa=100.0)
    r = aj.ajustar(antes, 5.0, 5.0)
    assert r.ok, r.motivo
    assert r.parametros.altura_chapa > 100 and "Comprimento soldado da chapa de nó" in [m.o_que for m in r.mudancas]


def test_ajuste_diz_quando_e_o_tubo_da_barra():
    p = _no("W 200 × 46,1", no_x=101.5)
    fino = lt.Barra("D1", se.secao_tubo_circular(0.1016, 0.002), p.pilar.aco)
    p.diagonais = [lt.Diagonal(fino, 0.0, pecas=1)]
    p.casos = {"ELU 1": (20.0,)}
    r = aj.ajustar(p, 5.0, 5.0)
    assert not r.ok and "Troque o tubo da barra" in r.motivo


def test_perna_na_parede_do_tubo_vai_ate_a_da_chapa():
    """Um cordão resiste a 0,6·485·0,7071·w/1,35 por mm, sem o ganho com o ângulo; o escoamento da chapa de 8 mm, 8·250/1,1 = 1818 N/mm, pede w = 11,9 mm. No perfil I, com
    o ganho de 1,5, bastam 7,95 mm."""
    for pilar, face, perna in ((TQ, 50.0, 12.0), ("W 200 × 46,1", 101.5, 8.0)):
        a = aj._Ajustador(_no(pilar, no_x=face, t_chapa=8.0, solda_alma=5.0 / math.sqrt(2), aco_chapa=lm.Aco("ASTM A36", 250.0, 400.0)))  # noqa: SLF001
        g = lt.montar(a.p)
        s = next(q for q in g.soldas if q.de == lt.CHAPA_DE_NO)
        assert s.fw == 485.0 and a._perna("solda_alma", 30.0, s, g.peca(s.de), "teste")  # noqa: SLF001
        assert a.p.solda_alma * math.sqrt(2) == pytest.approx(perna)


def test_ajuste_diz_quando_e_do_tubo():
    r = aj.ajustar(_no("TQ 100 × 2,00"), 5.0, 5.0)
    assert not r.ok and "Troque o tubo do banzo ou pilar" in r.motivo


# --- o detalhe em DXF e a calculadora ------------------------------------------------------------------------------------------
def test_o_tubo_redondo_e_um_corpo_so_no_desenho():
    """As arestas entre as faces planas são da malha: não vão ao desenho."""
    from estructo.aplicacoes import ligacao_metalica_desenho as de
    g = lt.montar(_no(TC))
    assert g.redondos == {"Pilar", "D1", "D2"}
    assert [x.barra for x in de.solidos(g)].count("Pilar") == 1 and [x.barra for x in de.solidos(lt.montar(_no(TQ)))].count("Pilar") == 4


@pytest.fixture
def calc(qtbot):
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    c = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    c.tipo.setCurrentIndex(c.tipo.findData(lt.TRELICA))
    return c


def test_escolher_tubo_na_calculadora(calc):
    for forma, perfil in (("TR", TQ), ("TC", TC), ("I", "W 250 × 73,0")):
        calc.banzo.setCurrentIndex(calc.banzo.findData(forma))
        p = calc.dados()
        assert (p.pilar.secao.nome, p.apoio, p.no_x) == (perfil, lt.MESA, pytest.approx(500 * p.pilar.secao.h, abs=0.06))
        assert calc.uso_do_apoio.isHidden() is (forma == "I") and calc.apoio.isHidden() is (forma != "I")
        assert (lt.montar(p).apoio is None) is (forma == "I")
    calc.banzo.setCurrentIndex(calc.banzo.findData("TR"))
    calc.pilar.setCurrentText(TR)
    assert not calc.apoio.isHidden() and [calc.apoio.itemText(i) for i in range(2)] == ["Face da largura do tubo", "Face da altura do tubo"]
    calc.apoio.setCurrentIndex(1)
    assert (calc.dados().apoio, calc.dados().no_x) == (lt.ALMA, 50.0)


def test_barras_em_tubo_no_pilar_de_perfil_i(calc):
    """Sem tubo no apoio, o resumo não tem a linha da parede dele."""
    calc.abrir_dados(_no("W 200 × 46,1", no_x=101.5), 5.0, 5.0)
    calc.calcular()
    linhas = [calc.resumo.item(i, 0).text() for i in range(calc.resumo.rowCount())]
    assert "Chapas" in linhas and "Parede do banzo ou pilar em tubo" not in linhas


def test_abrir_calcular_e_ver_a_parede(calc):
    p = _no(TR, apoio=lt.ALMA, no_x=50.0, uso_do_apoio=40.0)
    p.solda_mesa = p.solda_alma
    calc.abrir_dados(p, 5.0, 5.0)
    assert gd.guardar(calc.dados()) == gd.guardar(p)
    calc.calcular()
    linhas = {calc.resumo.item(i, 0).text(): (calc.resumo.item(i, 1).text(), calc.resumo.item(i, 3).text()) for i in range(calc.resumo.rowCount())}
    # face de 150: 2·30·sen 45° × 0,05 × 2/h1, com n = 0,4/1,1 da tensão de escoamento e km = 1,3·(1 − 0,3636) = 0,8273
    h = p.altura_chapa
    sd, rd = 2 * 60 * math.sin(math.pi / 4) * 50 / h * 1.0, 0.8273 * p.pilar.aco.fy * 6.3 ** 2 / 1000 / (1 - p.t_chapa / 150) * (2 * h / 150 + 4 * math.sqrt(1 - p.t_chapa / 150))
    assert linhas["Parede do banzo ou pilar em tubo"] == (f"{100 * sd / rd:.1f} %".replace(".", ","), "✓")
    assert "40 % de compressão" in calc.nota.text()
