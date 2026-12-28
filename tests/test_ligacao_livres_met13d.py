"""MET.13d: enrijecedores, aberturas e recortes livres na calculadora de ligações (D-3351). Oráculos à mão nas docstrings: escoamento da seção líquida, a
geometria do enrijecedor dobrado pelas medidas do perfil, e os enrijecedores que a ligação já sabia montar."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ligacao_livres as ll
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
X, Y, Z = np.eye(3)


def _b(nome: str, perfil: str) -> lt.Barra:
    return lt.Barra(nome, se.secao(perfil), ACO)


def _p(tipo: str = lt.TOPO, enrijecedores: float = 0.0, **k) -> lt.Parametros:
    p = lt.sugerir(tipo, _b("Viga", "W 360 × 44,6"), _b("Pilar", "W 360 × 64,0"))
    p.casos = {"A": (0.0, 0.0, -40.0, 0.0, 60.0, 0.0)}
    return replace(p, enrijecedores=enrijecedores, **k)


def _comprimento(g: lm.Ligacao, *partes: str) -> float:
    return sum(float(np.linalg.norm(s.b - s.a)) for s in g.soldas if all(x in s.nome for x in partes))


@pytest.mark.parametrize("chanfro", [0.0, 25.0])
def test_na_altura_das_mesas_e_igual_ao_que_a_ligacao_ja_montava(chanfro):
    """Quatro chapas nas mesas da viga: as peças e os cordões têm de sair no mesmo lugar dos enrijecedores do pilar, já conferidos com o programa de referência."""
    fixo = lt.montar(_p(enrijecedores=9.5, chanfro=chanfro, cantos_vivos=not chanfro))
    alturas = sorted({round(1000 * float(q.poligonos[0][:, 2].mean()), 4) for q in fixo.pecas if q.nome.startswith("Enrijecedor")})
    livre = lt.montar(_p(chanfro=chanfro, livres=[ll.Enrijecedor("Pilar", z, z, 9.5) for z in alturas]))
    cantos = lambda g: sorted(tuple(sorted(map(tuple, np.round(q.poligonos[0], 6) + 0.0))) for q in g.pecas if q.nome.startswith("Enrijecedor"))  # noqa: E731
    cordoes = lambda g: sorted((*sorted((tuple(np.round(s.a, 6) + 0.0), tuple(np.round(s.b, 6) + 0.0))), tuple(np.round(s.lado, 6) + 0.0), round(s.garganta, 4), s.na)  # noqa: E731
                               for s in g.soldas if s.de.startswith("Enrijecedor"))
    assert len(cantos(fixo)) == 4 and cantos(fixo) == cantos(livre)
    assert cordoes(fixo) == cordoes(livre)


def test_morris_dobra_na_medida_certa():
    """W 360 × 64: h = 347, tf = 13,5, tw = 7,7, b = 203. Entre as mesas há 347 − 27 = 320 mm e, da alma à borda, (203 − 7,7)/2 = 97,65 mm. Com a dobra a 105 mm
    e a outra ponta 215 mm abaixo, o trecho inclinado mede √(215² + 215²) = 304,06 mm, a 45°."""
    g = lt.montar(_p(chanfro=0.0, livres=[ll.Enrijecedor("Pilar", 160.0, -55.0, 8.0, reto=105.0)]))
    dele = [q for q in g.pecas if q.nome.startswith(ll.NOME)]
    assert len(dele) == 4 and {q.barra for q in dele} == {"Enrijecedor livre 1 esquerdo", "Enrijecedor livre 1 direito"}
    for q in dele:
        i, f, fv, iv = q.poligonos[0]
        assert 1000 * np.linalg.norm(iv - i) == pytest.approx(97.65, abs=0.01)
        assert 1000 * np.linalg.norm(f - i) == pytest.approx(105.0 if "reto" in q.nome else 304.056, abs=0.01)
        if "inclinado" in q.nome:
            assert abs((f - i) @ X) == pytest.approx(abs((f - i) @ Z))
    # na alma, dois cordões em cada trecho, dos dois lados; em cada mesa, dois por chapa
    assert 1000 * _comprimento(g, ll.NOME, "na alma") == pytest.approx(4 * (105 + 304.056), abs=0.1)
    assert 1000 * _comprimento(g, ll.NOME, "mesa ligada") == pytest.approx(4 * 97.65, abs=0.1) == 1000 * _comprimento(g, ll.NOME, "mesa de trás")
    # a 45° com a outra mesa: 45° por um lado e 135° pelo outro, fora do filete; na mesa ligada, 90°
    assert {round(lm.canto(g, s).diedro) for s in g.soldas if ll.NOME in s.nome and "mesa de trás" in s.nome} == {45, 135}
    assert {round(lm.canto(g, s).diedro) for s in g.soldas if ll.NOME in s.nome and "mesa ligada" in s.nome} == {90}


def _barra_furada(forca: float, corte: ll.Corte | None) -> lm.Ligacao:
    """Um W 360 × 44,6 de 1,2 m preso em uma ponta e puxado na outra."""
    v = _b("Viga", "W 360 × 44,6")
    p = lt.Parametros(tipo=lt.EMENDA_TOPO, viga=v, cortes=[corte] if corte else [])
    g = lm.Ligacao(casos=["A"], elemento=0.035)
    g.pecas = lt.perfil_i(v, 0 * X, 1.2 * X, Y, Z)
    g.extremos = [lm.Extremo("Viga", 0 * X, np.array([-X, -Y, Z]), True), lm.Extremo("Viga", 1.2 * X, np.array([X, Y, Z]), esforcos={"A": (forca, 0, 0, 0, 0, 0)})]
    ll.aplicar(p, g)
    return g


@pytest.mark.lento
def test_barra_com_abertura_escoa_na_secao_liquida():
    """Seção do modelo: 2·171·9,8 + 6,9·(352 − 9,8) = 5.713 mm². Abertura de 160 mm no meio da alma tira 6,9·160 = 1.104 mm². Restam 4.609 mm², que escoam com
    4.609·345/1,10 = 1.445 kN. Com 95 % passa; com 110 %, menos que os 1.792 kN da seção inteira, reprova."""
    s = se.secao("W 360 × 44,6")
    liquida = 1e6 * (2 * s.b * s.tf + s.tw * (s.h - s.tf) - 0.160 * s.tw)
    assert liquida == pytest.approx(4609, rel=0.002)
    ny = liquida * 345 / 1.10 / 1000
    corte = ll.Corte("Viga alma", 600.0, 0.0, ll.RETANGULAR, 120.0, 160.0)
    assert lm.calcular(_barra_furada(0.95 * ny, corte)).ok
    assert not lm.calcular(_barra_furada(1.10 * ny, corte)).ok
    assert lm.calcular(_barra_furada(1.10 * ny, None)).ok


def test_corte_redondo_tira_a_area_do_circulo_e_a_malha_respeita():
    """π·150²/4 = 17.671 mm² a menos na alma, na região e na malha."""
    inteira, cortada = _barra_furada(1.0, None), _barra_furada(1.0, ll.Corte("Viga alma", 600.0, 0.0, ll.REDONDA, 150.0))
    area = lambda g: lm._regiao(g.peca("Viga alma"))[0].area  # noqa: E731
    assert 1e6 * (area(inteira) - area(cortada)) == pytest.approx(math.pi * 150**2 / 4, rel=1e-3)

    def da_malha(g):
        _, _, m, peca = lm.malhar(g)
        x = m.nos[m.quads[peca == 2]]
        return float(np.linalg.norm(np.cross(x[:, 2] - x[:, 0], x[:, 3] - x[:, 1]), axis=1).sum()) / 2
    assert 1e6 * (da_malha(inteira) - da_malha(cortada)) == pytest.approx(math.pi * 150**2 / 4, rel=1e-3)


def test_corte_na_borda_encurta_a_solda():
    """A mesa da viga recortada junto da chapa, 60 mm no meio da largura dela: o cordão da mesa perde esses 60 mm."""
    p = _p(lt.SOLDADA)
    antes = lt.montar(p)
    g = lt.montar(replace(p, cortes=[ll.Corte("Viga mesa superior", 0.0, 0.0, ll.RETANGULAR, 80.0, 60.0)]))
    por_fora = [s.nome for s in antes.soldas if s.de == "Viga mesa superior" and "por fora" in s.nome]
    assert por_fora
    tirou = _comprimento(antes, "mesa superior", "por fora") - _comprimento(g, "mesa superior", "por fora")
    assert 1000 * tirou == pytest.approx(60.0, abs=1.5)
    assert g.peca("Viga mesa superior").recortada


@pytest.mark.parametrize("corte, texto", [
    (ll.Corte("Viga alma", 300.0, 0.0, ll.RETANGULAR, 50.0, 400.0), "parte a peça"),
    (ll.Corte("Viga alma", 300.0, 150.0, ll.REDONDA, 40.0), "sobram menos"),
    (ll.Corte("Viga alma", 300.0, 900.0), "cai fora"),
    (ll.Corte("Nada", 0.0, 0.0), "não tem a peça"),
    (ll.Corte("Viga alma", 300.0, 0.0, ll.REDONDA, 5.0), "10 mm ou mais"),
])
def test_corte_que_nao_monta_diz_o_motivo(corte, texto):
    with pytest.raises(lm.LigacaoInvalida, match=texto):
        lt.montar(_p(cortes=[corte]))


@pytest.mark.parametrize("e, texto", [
    (ll.Enrijecedor("Pilar", 0.0, 900.0), "30"), (ll.Enrijecedor("Pilar", 5000.0, 5000.0), "sai do trecho"), (ll.Enrijecedor("Outra", 0.0, 0.0), "não tem a barra"),
    (ll.Enrijecedor("Pilar", 0.0, 0.0, 0.0), "espessura"), (ll.Enrijecedor("Pilar", 0.0, 0.0, largura=300.0), "largura"),
    (ll.Enrijecedor("Pilar", 0.0, -200.0, reto=315.0), "dobra"), (ll.Enrijecedor("Pilar", 0.0, 0.0, mesas=ll.PRIMEIRA, altura=400.0), "altura"),
])
def test_enrijecedor_que_nao_monta_diz_o_motivo(e, texto):
    with pytest.raises(lm.LigacaoInvalida, match=texto):
        lt.montar(_p(livres=[e]))


def test_morris_de_partida_pede_a_barra_que_recebe():
    p = lt.sugerir(lt.EMENDA_TOPO, _b("Viga", "W 360 × 44,6"))
    p.casos = {"A": (0.0, 0.0, -40.0, 0.0, 60.0, 0.0)}
    with pytest.raises(lm.LigacaoInvalida, match="nenhuma recebe"):
        ll.enrijecedor_de_partida(p, lt.montar(p), morris=True)


def test_enrijecedor_no_lugar_de_outro_e_recusado():
    p = _p(enrijecedores=9.5)
    z = next(1000 * float(q.poligonos[0][:, 2].mean()) for q in lt.montar(p).pecas if q.nome.startswith("Enrijecedor"))
    with pytest.raises(lm.LigacaoInvalida, match="bate na peça"):
        lt.montar(replace(p, livres=[ll.Enrijecedor("Pilar", z + 4, z + 4)]))


@pytest.mark.lento
def test_equilibrio_com_morris_e_abertura():
    """As reações do pilar equilibram os esforços aplicados, com tudo que se acrescentou."""
    p = _p()
    p = replace(p, livres=[ll.enrijecedor_de_partida(p, lt.montar(p), morris=True)], cortes=[ll.Corte("Viga alma", 250.0, 0.0, ll.REDONDA, 100.0)])
    c = lm.calcular(lt.montar(p)).casos[0]
    assert c.fator == 1.0 and np.abs(c.reacoes[:, :3].sum(axis=0) - [0, 0, 40.0]).max() < 1e-2


@pytest.mark.parametrize("tipo", [lt.JOELHO, lt.CUMEEIRA])
def test_partida_monta_no_portico(tipo):
    base = po.Portico() if tipo == lt.JOELHO else po.Portico(angulo=-po.INCLINACAO_USUAL, chapa=po.DIAGONAL)
    p = po.sugerir(tipo, _b("Viga", "W 360 × 44,6"), _b("Pilar", "W 360 × 64,0"), base)
    p.casos = {"A": (0.0,) * 6}
    g = lt.montar(p)
    e, c = ll.enrijecedor_de_partida(p, g), ll.corte_de_partida(p, g)
    h = lt.montar(replace(p, livres=[e], cortes=[c]))
    assert len(h.pecas) == len(g.pecas) + 2 and h.peca(c.peca).aberturas
    lm.malhar(h)


@pytest.mark.parametrize("peca, outro, x, y", [
    ("Viga alma", ll.Corte("Viga alma", 0.0, 0.0, ll.RETANGULAR, 100.0, 60.0), 200.0, 0.0),
    ("Chapa de topo", ll.Corte("Chapa de topo", 0.0, 1000.0, ll.RETANGULAR, 400.0, 1.0), 60.0, 0.0),
])
def test_um_corte_nao_muda_o_lugar_do_outro(peca, outro, x, y):
    """O dente na ponta da alma, ou a faixa tirada de cima da chapa, antes ou depois da abertura: ela fica no mesmo lugar."""
    abertura = ll.Corte(peca, x, y, ll.REDONDA, 30.0, 30.0)
    if peca == "Chapa de topo":                             # 20 mm a menos em cima, sem chegar aos parafusos
        q = lt.montar(_p()).peca(peca)
        meia = 500 * float(np.ptp(np.concatenate(q.poligonos)[:, 2]))
        outro = replace(outro, y=meia, altura=20.0)
    centro = lambda *cortes: lt.montar(_p(cortes=list(cortes))).peca(peca).aberturas[0].mean(axis=0)  # noqa: E731
    so = centro(abertura)
    assert centro(outro, abertura) == pytest.approx(so, abs=1e-9) and centro(abertura, outro) == pytest.approx(so, abs=1e-9)


def test_partida_do_morris_na_ligacao_soldada_e_na_mesa_de_cima():
    p = _p(lt.SOLDADA)
    e = ll.enrijecedor_de_partida(p, lt.montar(p), morris=True)
    assert 1000 * p.viga.secao.h / 2 - 20 < e.x1 <= 1000 * p.viga.secao.h / 2


def test_livres_vao_ao_arquivo_do_projeto_e_voltam():
    """Guardada em JSON e lida de volta, a ligação monta as mesmas peças; a macro do 3D, que não os repete, recusa com o motivo."""
    import json

    from estructo.aco import ligacao_guardada as gd
    from estructo.aplicacoes import importar_ligacoes as il
    p = _p(livres=[ll.Enrijecedor("Pilar", 170.0, -80.0, reto=80.0)], cortes=[ll.Corte("Viga alma", 250.0, 10.0, ll.REDONDA, 100.0)])
    volta = gd.ler(json.loads(json.dumps(gd.guardar(p))))
    assert volta.livres == p.livres and volta.cortes == p.cortes
    a, b = lt.montar(p), lt.montar(volta)
    assert [q.nome for q in a.pecas] == [q.nome for q in b.pecas] and np.allclose(a.peca("Viga alma").aberturas, b.peca("Viga alma").aberturas)
    assert "livres" not in gd.guardar(_p()) and gd.ler(gd.guardar(_p())).livres == []
    with pytest.raises(il.NaoVaiAo3D, match="livres"):
        il.parametros(p)


def test_enrijecedor_encosta_na_mesa_inclinada_da_barra_de_altura_variavel():
    """Pilar de 300 a 800 mm de altura em 6 m, com uma mesa reta: a 100 mm do pé tem 308,33 e a 300 mm, 325. Por dentro das mesas de 12,5, a inclinada a 4,76 graus,
    são 308,33 − 12,5 − 12,54 = 283,29 e 299,96 mm."""
    p = lt.sugerir(lt.BASE, None, lt.barra_do_perfil("Pilar", "IV 300/800 × 200 × 8 × 12,5", ACO, 0, 6.0))
    p.casos = {"A": (-60.0, 0.0, 20.0, 0.0, 0.0, 0.0)}
    g = lt.montar(replace(p, chanfro=0.0, livres=[ll.Enrijecedor("Pilar", x, x) for x in (100.0, 300.0)]))
    for k, comp in ((1, 283.29), (2, 299.96)):
        assert 1000 * _comprimento(g, f"{ll.NOME} {k} esquerdo", "na alma, por fora") == pytest.approx(comp, abs=0.1)
        nas_mesas = [s for s in g.soldas if s.nome.startswith(f"{ll.NOME} {k} ") and "na mesa" in s.nome]
        assert len(nas_mesas) == 8
        for s in nas_mesas:                                 # na face de dentro da mesa, a meia espessura do plano médio
            m = g.peca(s.na)
            assert max(abs(abs((q - m.poligonos[0][0]) @ m.normal) - m.t / 2) for q in (s.a, s.b)) < 1e-6
