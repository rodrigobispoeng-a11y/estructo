"""MET.14j2: diagonais dos dois lados do pilar e da base, e a chapa horizontal em volta do pilar (D-4020, D-4021). Oráculos à mão nas docstrings: equilíbrio e geometria."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest
from shapely.geometry import box
from test_ligacao_contravento_met14j import PILAR, VIGA, _b, _calcular, _canto, _diagonal, _presos, _redonda

from estructo.aco import ligacao_contravento as cv
from estructo.aco import ligacao_guardada as lgd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import ajustar_ligacao as aj

LA = lt.OUTRO


def _dos_dois(aqui: list, la: list, casos=None, casos_la=None, **k) -> lt.Parametros:
    p = lt.sugerir_outra(_canto(*aqui, **k))
    o = replace(p.outra, contra=None, diagonais=[])
    p.outra = cv.sugerir(o, la) if la else o
    p.casos = {"A": casos or (0.0,) * 6 + (100.0,) * len(aqui)}
    p.outra.casos = {"A": casos_la or (0.0,) * 6 + (100.0,) * len(la)}
    return p


def _contorno(angulo: float = 45.0, segunda: str = VIGA, d=None, **k) -> lt.Parametros:
    p = lt.Parametros(tipo=lt.CONTORNO, viga=_b(VIGA, "V1"), pilar=_b(PILAR, "Pilar"), contra=cv.Contravento(segunda=_b(segunda, "V2")))
    p = cv.sugerir(p, [d or _diagonal(angulo)], **k)
    p.casos = {"A": (100.0,)}
    return p


# --- vigas dos dois lados -----------------------------------------------------------------------------------------------------
def test_as_diagonais_dos_dois_lados_somam_se_no_pilar():
    """100 kN a 45° de um lado e 60 kN a 45° do outro, as duas para cima. Com as vigas soltas nas pontas, tudo chega ao pilar: (70,71 − 42,43; 70,71 + 42,43) = (28,28; 113,14) kN."""
    r = _calcular(_dos_dois([_diagonal(45)], [_diagonal(45)], casos_la=(0.0,) * 6 + (60.0,)))
    assert _presos(r) == pytest.approx([-28.28, 0, -113.14], abs=0.1) and r.casos[0].fator == 1.0
    f = r.casos[0].parafusos
    de = lambda barra: sum((x.no_furo[n] for x in f.values() for n in x.no_furo if n.startswith(lt.CHAPA_DE_NO) and (LA in n) is (LA in barra)), np.zeros(3))  # noqa: E731
    assert de("D1") == pytest.approx([70.71, 0, 70.71], abs=0.3)
    assert de("D1" + LA) == pytest.approx([-42.43, 0, 42.43], abs=0.3)


def test_dois_lados_iguais_dao_as_mesmas_soldas():
    """A ligação do outro lado é a deste girada de 180°: com as mesmas forças, os cordões das duas chapas de nó levam o mesmo."""
    r = _calcular(_dos_dois([_diagonal(45), _diagonal(-45, "D2")], [_diagonal(45), _diagonal(-45, "D2")]), media=1.0)
    f = r.casos[0].soldas
    daqui = {n: v.forca for n, v in f.items() if n.startswith(lt.CHAPA_DE_NO)}
    assert len(daqui) == 8
    for n, v in daqui.items():
        assert f[f"Outro lado: {n}"].forca == pytest.approx(v, rel=0.02)
    assert _presos(r) == pytest.approx([0, 0, 0], abs=0.1)


@pytest.mark.parametrize("apoio", [lt.MESA, lt.ALMA])
@pytest.mark.parametrize("tipo", [lt.CHAPA_SIMPLES, lt.CANTONEIRAS, lt.SOLDADA, lt.TOPO])
def test_todos_os_tipos_montam_dos_dois_lados(tipo, apoio):
    p = _dos_dois([_diagonal(45)], [_redonda(-45, "D7")], tipo=tipo, apoio=apoio)
    g = lt.montar(p)
    assert g.contraventos == ("D1", "D7" + LA) and [t.barra for t in g.tirantes] == ["D7" + LA]
    assert {g.tirantes[0].peca} <= {q.nome for q in g.pecas}
    assert len({q.nome for q in g.pecas}) == len(g.pecas) and len({b.nome for b in g.parafusos}) == len(g.parafusos)
    assert next(q for q in g.pecas if q.nome == lt.CHAPA_DE_NO + LA).poligonos[0][:, 0].max() < 0
    lm.malhar(g)


def test_a_diagonal_so_do_outro_lado_e_com_vigas_de_alturas_diferentes():
    """Topos no mesmo nível: W 310 × 38,7 (310 mm) e W 250 × 32,7 (258 mm); a chapa do outro lado assenta a 155 mm do eixo da primeira viga."""
    p = _canto(_diagonal(45))
    p.contra, p.diagonais = None, []
    p.casos = {"A": (0.0,) * 6}
    p = lt.sugerir_outra(p, _b("W 250 × 32,7", "Viga"))
    p.outra = replace(cv.sugerir(p.outra, [_diagonal(45)]), casos={"A": (0.0,) * 6 + (100.0,)})
    r = _calcular(p)
    assert r.ligacao.peca(lt.CHAPA_DE_NO + LA).poligonos[0][:, 2].min() == pytest.approx(0.155, abs=1e-6)
    assert _presos(r) == pytest.approx([70.71, 0, -70.71], abs=0.1)


def test_falta_a_forca_da_diagonal_do_outro_lado():
    with pytest.raises(lm.LigacaoInvalida, match="do outro lado.*todas as diagonais"):
        lt.montar(_dos_dois([_diagonal(45)], [_diagonal(45)], casos_la=(0.0,) * 6))


# --- a base ----------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("onde", [lt.MESA, lt.ALMA])
def test_base_com_diagonal_dos_dois_lados(onde):
    """300 kN de compressão, 80 kN de tração a 50° e 60 kN de compressão a 130°, que são 50° do outro lado. Vertical: 300 − 80·sen 50° + 60·sen 50° = 284,68 kN; horizontal: as duas
    puxam a base para o mesmo lado, (80 + 60)·cos 50° = 89,99 kN."""
    r = _calcular(_canto(_diagonal(50), _diagonal(130, "D2"), tipo=lt.BASE, onde=onde, casos=(-300.0, 0.0, 0.0, 0.0, 0.0, 0.0, 80.0, -60.0)))
    b = r.casos[0].base
    assert b.compressao - sum(t for t, _ in b.chumbadores.values()) == pytest.approx(284.68, rel=0.005)
    assert next(v.conferencia for v in r.verificacoes if v.conferencia.titulo.startswith("Cortante por atrito")).sd == pytest.approx(89.99, rel=0.01)
    k = 0 if onde == lt.MESA else 1
    direita, esquerda = (r.ligacao.peca(f"{lt.CHAPA_DE_NO} {x}").poligonos[0] for x in ("direita", "esquerda"))
    assert direita[:, k].min() > 0 > esquerda[:, k].max()
    assert sorted(-esquerda[:, k]) == pytest.approx(sorted(direita[:, k]), abs=1e-9)


def test_a_base_leva_uma_diagonal_por_lado():
    for angulos, trecho in (((50, 60), "cada lado do pilar"), ((130, 120), "cada lado do pilar"), ((50, 170), "ângulo")):
        p = _canto(_diagonal(50), tipo=lt.BASE)
        p.diagonais = [_diagonal(a, f"D{k}") for k, a in enumerate(angulos)]
        p.casos = {"A": (0.0,) * 8}
        with pytest.raises(lm.LigacaoInvalida, match=trecho):
            lt.montar(p)


# --- a chapa em volta do pilar -----------------------------------------------------------------------------------------------------
def test_na_chapa_em_volta_do_pilar_a_forca_vai_para_as_duas_vigas():
    """100 kN a 30° da primeira viga. A chapa não toca o pilar: os cordões das duas vigas somam (86,60; 50,00) kN, e o pilar fica sem esforço."""
    r = _calcular(_contorno(30), media=1.0)
    assert _presos(r) == pytest.approx([-86.60, -50.0, 0], abs=0.1) and r.casos[0].fator == 1.0
    g = r.ligacao
    do_pilar = [k for k, p in enumerate(g.pecas) if p.barra == "Pilar"]
    assert max(r.casos[0].von_mises[np.isin(r.peca_do_elemento, do_pilar)]) < 1e-6
    assert {s.na for s in g.soldas} == {"V1 alma", "V2 alma"}


def test_diagonal_a_45_graus_divide_se_por_igual():
    """Vigas iguais e o pilar quase quadrado (246 × 256 mm): pela simetria, cada viga leva 50 kN."""
    f = _calcular(_contorno(45), media=1.0).casos[0].soldas
    for v in ("V1", "V2"):
        assert sum(x.forca for n, x in f.items() if f"viga {v}" in n) == pytest.approx(50.0, rel=0.05)


@pytest.mark.parametrize("onde", [lt.MESA, lt.ALMA])
@pytest.mark.parametrize("angulo", [30.0, 45.0, 60.0])
def test_o_recorte_livra_o_pilar(angulo, onde):
    """HP 250 × 62: 246 × 256 mm. Com 15 mm de recorte, a chapa fica a 15 mm da caixa do pilar em toda a volta, também no canto, que é um arco de 15 mm. A barra passa a 10 mm ou
    mais das mesas das vigas (165 mm de largura)."""
    p = _contorno(angulo, onde=onde)
    c = cv.contorno_do_pilar(p)
    a, b = (0.123, 0.128) if onde == lt.MESA else (0.128, 0.123)
    pilar = box(-a, -b, a, b)
    assert c.contorno.distance(pilar) == pytest.approx(0.015, abs=6e-4)         # o arco é um polígono
    barra = cv._contorno(c.barra)
    assert barra.distance(box(0, -0.0825, 3, 0.0825).union(box(-0.0825, 0, 0.0825, 3))) >= 0.010 - 1e-6 and c.contorno.buffer(1e-6).contains(barra)
    assert c.contorno.bounds[:2] == pytest.approx((0.0029, 0.0029), abs=1e-6)       # das almas de 5,8 mm
    lm.malhar(lt.montar(p))


def test_a_segunda_viga_mais_baixa_tem_o_topo_no_nivel_da_primeira():
    """310 e 258 mm de altura: os eixos distam 26 mm. A chapa sai a 25 mm acima do eixo da primeira, perto do meio da segunda."""
    p = _contorno(45, "W 250 × 32,7")
    assert p.contra.no_z == 25.0
    g = lt.montar(p)
    topo = lambda n: max(q.poligonos[0][:, 2].max() + q.t / 2 for q in g.pecas if q.barra == n)  # noqa: E731
    assert topo("V1") == pytest.approx(0.155) == topo("V2")
    assert g.peca(lt.CHAPA_DE_NO).poligonos[0][:, 2] == pytest.approx(0.025)


def test_o_que_a_chapa_em_volta_do_pilar_recusa():
    for muda, trecho in ((lambda p: setattr(p.contra, "no_z", 150.0), "bate na mesa"), (lambda p: setattr(p.contra, "segunda", None), "segunda"), (lambda p: setattr(p.contra, "recorte", 0.0), "5 mm"),
                         (lambda p: p.diagonais.append(_diagonal(30, "D2")), "uma diagonal só"), (lambda p: setattr(p, "casos", {"A": ()}), "todas as diagonais"),
                         (lambda p: setattr(p.contra.segunda, "nome", "V1"), "mesmo nome")):
        p = _contorno()
        muda(p)
        with pytest.raises(lm.LigacaoInvalida, match=trecho):
            lt.montar(p)


# --- guardar e ajustar ----------------------------------------------------------------------------------------------------------------
def test_guardar_e_ler():
    for p in (_dos_dois([_diagonal(45)], [_redonda(-45, "D7")]), _canto(_diagonal(50), _diagonal(130, "D2"), tipo=lt.BASE), _contorno(40, "W 250 × 32,7")):
        d = lgd.guardar(p)
        q = lgd.ler(d)
        assert lgd.guardar(q) == d
        a, b = lt.montar(p), lgd.montar(d)
        assert [x.nome for x in a.pecas] == [x.nome for x in b.pecas]
        assert all(np.allclose(np.vstack(x.poligonos), np.vstack(y.poligonos)) for x, y in zip(a.pecas, b.pecas))


def test_ajustar_engrossa_so_a_chapa_do_lado_que_reprova():
    """Só a diagonal do outro lado é forte, com uma chapa de nó de 3 mm e cordões de 3 mm: crescem as medidas dela, e as deste lado ficam."""
    p = _dos_dois([_diagonal(45)], [_diagonal(45)], casos=(0.0,) * 6 + (50.0,), casos_la=(0.0,) * 6 + (150.0,))
    p.outra.contra.t = 4.75
    r = aj.ajustar(p, 5.0, 6.0)
    assert r.ok, r.motivo
    assert r.parametros.contra == p.contra and r.parametros.outra.contra.t > 4.75
    assert any(LA in m.o_que for m in r.mudancas)


def test_o_angulo_da_diagonal_e_medido_da_primeira_viga():
    g = lt.montar(_contorno(30))
    u = next(e for e in g.extremos if not e.preso).eixos[0]
    assert u == pytest.approx([math.cos(math.radians(30)), 0.5, 0.0], abs=1e-9)


def test_a_macro_do_3d_recusa_a_chapa_de_no_de_qualquer_lado():
    from estructo.aplicacoes import importar_ligacoes as il
    p = _dos_dois([_diagonal(45)], [_diagonal(45)])
    so_la = replace(p, contra=None, diagonais=[], casos={"A": (0.0,) * 6})
    for q in (p, so_la):
        with pytest.raises(il.NaoVaiAo3D, match="chapa de contraventamento"):
            il.parametros(q)


def test_as_mesas_das_duas_vigas_nao_se_cruzam():
    """HP 250 × 62 (246 × 256 mm), com as vigas a 10 mm dele: mesas de 305 mm (W 310 × 97) têm 152,5 mm de cada lado, mais que 123 + 10 e que 128 + 10. As de 165 mm têm 82,5 e cabem."""
    assert lt.montar(_contorno())
    larga = _b("W 310 × 97,0", "V1")
    with pytest.raises(lm.LigacaoInvalida, match="se encontram junto do pilar"):
        cv.sugerir(lt.Parametros(tipo=lt.CONTORNO, viga=larga, pilar=_b(PILAR, "Pilar"), contra=cv.Contravento(segunda=replace(larga, nome="V2"))), [_diagonal(45)])


@pytest.mark.parametrize("recorte", [5.0, 10.0, 25.0])
def test_o_cordao_fica_todo_na_alma_da_viga(recorte):
    p = _contorno()
    p.contra.recorte = recorte
    g = lt.montar(cv.sugerir(p, p.diagonais))
    for k, v in enumerate(("V1", "V2")):
        alma = g.peca(f"{v} alma").poligonos[0][:, k]
        for s in (s for s in g.soldas if s.na == f"{v} alma"):
            assert alma.min() - 1e-9 <= min(s.a[k], s.b[k]) and max(s.a[k], s.b[k]) <= alma.max()


def test_o_nome_de_uma_diagonal_pode_ser_o_comeco_do_da_outra():
    p = _dos_dois([_diagonal(45, "Diagonal"), _redonda(-45, "Diagonal 2")], [_redonda(45, "Diagonal"), _diagonal(-45, "Diagonal 2")])
    g = lt.montar(p)
    donos = {x.barra for x in g.pecas if x.barra.startswith("Diagonal")}
    assert donos == {"Diagonal", "Diagonal 2", "Diagonal" + LA, "Diagonal 2" + LA} == set(g.contraventos)
    assert all(x.nome.startswith(f"{x.barra} ") for x in g.pecas if x.barra in donos)
    assert {f"Diagonal 2 {cv.PONTA}", f"Diagonal{LA} {cv.PONTA}"} <= {x.nome for x in g.pecas}


def test_a_mesa_inclinada_nao_recebe_a_chapa_do_contraventamento():
    """A chapa de nó se monta no esquadro da viga e do pilar: na mesa inclinada da altura variável ela ficaria fora do lugar."""
    p = replace(_dos_dois([_diagonal(45)], []), outra=None)
    cone = "IV 300/800 × 200 × 8 × 12,5"
    for barra in ({"viga": lt.barra_do_perfil("Viga", cone, p.viga.aco, 0, 6.0)}, {"pilar": lt.barra_do_perfil("Pilar", cone, p.pilar.aco, 0, 6.0)}):
        with pytest.raises(lm.LigacaoInvalida, match="altura variável"):
            cv.nos(replace(p, **barra))
