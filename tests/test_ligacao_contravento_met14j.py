"""MET.14j: chapa de nó no canto (viga e pilar, base), cruzamento do X e barra redonda com esticador (D-3354 a D-3356). Oráculos à mão nas docstrings: equilíbrio da
chapa de nó, da viga e da base, geometria do canto, áreas do círculo e a conversão da carga de trabalho do esticador."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest
from shapely.geometry import box

from estructo.aco import ligacao_contravento as cv
from estructo.aco import ligacao_guardada as lgd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il

ACO, A36 = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0), lm.Aco("ASTM A36", 250.0, 400.0)
VIGA, PILAR, L = "W 310 × 38,7", "HP 250 × 62,0", 'L 2.1/2" × 1/4"'


def _b(perfil: str, nome: str) -> lt.Barra:
    return lt.Barra(nome, se.secao(perfil), ACO)


def _diagonal(angulo: float, nome: str = "D1", pecas: int = 2) -> lt.Diagonal:
    return lt.Diagonal(cv.barra(nome, L, A36), angulo, 3, pecas=pecas)


def _redonda(angulo: float, nome: str = "D1", perfil: str = 'Ø 3/4"') -> lt.Diagonal:
    b = cv.barra(nome, perfil, A36)
    return lt.Diagonal(b, angulo, 2, pecas=1, redonda=cv.ponta_usual(round(1000 * b.secao.h, 2)))


def _canto(*diagonais: lt.Diagonal, tipo: str = lt.CHAPA_SIMPLES, casos=None, **k) -> lt.Parametros:
    onde = k.pop("onde", lt.MESA)
    p = lt.sugerir(tipo, None if tipo == lt.BASE else _b(VIGA, "Viga"), _b(PILAR, "Pilar"), **k)
    p = cv.sugerir(p, list(diagonais), onde=onde)
    p.casos = {"A": casos or (0.0,) * 6 + (100.0,) * len(diagonais)}
    return p


def _cruz(como: str = cv.POR_CHAPA, pecas: int = 2, casos=(80.0, -70.0)) -> lt.Parametros:
    p = cv.sugerir(lt.Parametros(tipo=lt.CRUZAMENTO), [_diagonal(45, "D1", pecas), _diagonal(-45, "D2", pecas)], como)
    if como == cv.POR_PARAFUSO:
        p.diagonais = [replace(d, n=1) for d in p.diagonais]
    p.casos = {"A": tuple(casos)}
    return p


def _calcular(p: lt.Parametros, media: float | None = None) -> lm.Resultado:
    g = lt.montar(p)
    g.flambagem = 0
    for s in g.soldas:
        s.media = media or s.media
    return lm.calcular(g, rigidez=False)


def _nos_furos(r: lm.Resultado, peca: str) -> np.ndarray:
    """A resultante dos parafusos sobre a peça."""
    return sum((f.no_furo[peca] for f in r.casos[0].parafusos.values() if peca in f.no_furo), np.zeros(3))


def _presos(r: lm.Resultado) -> np.ndarray:
    return r.casos[0].reacoes.reshape(-1, 6)[:, :3].sum(axis=0)


# --- o canto entre a viga e o pilar ---------------------------------------------------------------------------------------
def test_a_forca_da_diagonal_divide_se_entre_o_pilar_e_a_viga():
    """Só a diagonal, com 100 kN de tração a 45° para cima: a chapa de nó recebe (70,71; 0; 70,71) kN. A viga está solta na outra ponta, então o que a chapa lhe entrega só sai
    pelos parafusos da chapa simples; o resto passa pelos cordões do pilar. As três parcelas fecham, e o pilar devolve (−70,71; −70,71)."""
    r = _calcular(_canto(_diagonal(45)), media=1.0)         # a média no cordão inteiro dá a força toda dele
    f, u = r.casos[0].soldas, 100 * math.sqrt(0.5) * np.array([1.0, 0.0, 1.0])
    pela_viga = -_nos_furos(r, "Viga alma")                  # o que os parafusos da chapa simples tiram da viga
    na_viga, no_pilar = (sum(f[f"Chapa de nó, {onde}, {k}"].forca for k in ("esquerda", "direita")) for onde in ("na viga", "no pilar"))
    assert na_viga == pytest.approx(np.linalg.norm(pela_viga), rel=0.02)
    assert no_pilar == pytest.approx(np.linalg.norm(u - pela_viga), rel=0.02)
    assert _presos(r) == pytest.approx(-u, abs=0.05)
    assert min(na_viga, no_pilar) > 15.0                    # nenhuma das duas bordas fica sem trabalhar
    na_chapa = _nos_furos(r, "Chapa de nó")
    assert na_chapa == pytest.approx(u, rel=0.01, abs=0.2)


def test_as_duas_diagonais_opostas_se_equilibram_no_pilar():
    """+100 kN a 45° e −100 kN a −45°: (70,71 − 70,71; 70,71 + 70,71) = (0; 141,42) kN no pilar."""
    r = _calcular(_canto(_diagonal(45), _diagonal(-45, "D2"), casos=(0.0,) * 6 + (100.0, -100.0)))
    assert _presos(r) == pytest.approx([0, 0, -141.42], abs=0.1) and r.casos[0].fator == 1.0


@pytest.mark.parametrize("tipo", [lt.CHAPA_SIMPLES, lt.CANTONEIRAS, lt.SOLDADA, lt.TOPO])
@pytest.mark.parametrize("angulo", [30.0, 45.0, 60.0])
def test_a_barra_e_a_chapa_ficam_fora_dos_perfis(tipo, angulo):
    """HP 250 × 62: h = 246 mm, face a 123 mm do eixo. W 310 × 38,7: h = 310 mm, topo a 155 mm. A barra fica a pelo menos 10 mm dos dois, com o eixo passando
    pelo encontro dos eixos do pilar e da viga, e a chapa não entra em nenhum."""
    p = _canto(_diagonal(angulo), tipo=tipo)
    (no,) = cv.nos(p)
    pilar, viga = box(-1, -1, 0.123, 1), box(0.123, -0.155, 2, 0.155)
    barra = cv._contorno(no.barra)
    assert 0.010 - 1e-6 <= barra.distance(pilar.union(viga)) < 0.0126
    assert no.barra.no == pytest.approx([0, 0, 0], abs=1e-9)
    assert no.contorno.intersection(pilar.union(viga)).area < 1e-9 and no.contorno.buffer(1e-6).contains(barra)
    if tipo == lt.TOPO:                                     # a chapa de topo passa `sobra_sup` da mesa
        t = p.t_chapa / 1000
        assert no.contorno.intersection(box(0.123, -1, 0.123 + t, 0.155 + p.sobra_sup / 1000)).area < 1e-9
    lm.malhar(lt.montar(p))


def test_o_que_o_canto_recusa():
    for p, trecho in ((_canto(_diagonal(45)), "não recebe"), (_canto(_diagonal(45)), "dois lados"), (_canto(_diagonal(45)), "ângulo"), (_canto(_diagonal(45)), "cada canto"),
                      (_canto(_diagonal(45)), "outra viga")):
        if trecho == "não recebe":
            p.tipo = lt.EMENDA_TOPO
        elif trecho == "dois lados":
            p.outra = replace(p, contra=None, diagonais=[])
        elif trecho == "ângulo":
            p.diagonais = [_diagonal(10)]
        elif trecho == "cada canto":
            p.diagonais.append(_diagonal(60, "D2"))
        else:
            p.apoio = lt.VIGA
        with pytest.raises(lm.LigacaoInvalida, match=trecho):
            lt.montar(p)


# --- a base ------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("onde", [lt.MESA, lt.ALMA])
def test_base_com_diagonal_na_mesa_e_na_alma(onde):
    """300 kN de compressão no pilar e 80 kN de tração na diagonal a 50°: a argamassa recebe 300 − 80·sen 50° = 238,7 kN e a base passa 80·cos 50° = 51,42 kN de cortante, na
    direção das mesas quando a chapa sai da alma."""
    r = _calcular(_canto(_diagonal(50), tipo=lt.BASE, onde=onde, casos=(-300.0, 0.0, 0.0, 0.0, 0.0, 0.0, 80.0)))
    b = r.casos[0].base
    assert b.compressao - sum(t for t, _ in b.chumbadores.values()) == pytest.approx(238.7, rel=0.005)
    corte = next(v.conferencia for v in r.verificacoes if v.conferencia.titulo.startswith("Cortante por atrito"))
    assert corte.sd == pytest.approx(51.42, rel=0.02)
    chapa = r.ligacao.peca("Chapa de nó")
    assert abs(chapa.normal @ np.eye(3)[0 if onde == lt.ALMA else 1]) == pytest.approx(1.0)


# --- o cruzamento -----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("pecas", [2, 1])
def test_no_cruzamento_cada_diagonal_leva_a_forca_dela_de_ponta_a_ponta(pecas):
    """D1 contínua com 80 kN e D2 interrompida com −70 kN: na ponta presa de D1 reagem 80 kN, os parafusos de cada metade de D2 passam 70 kN à chapa, e as duas metades se
    equilibram nela, de modo que a chapa não entrega força a D1."""
    r = _calcular(_cruz(pecas=pecas))
    u1, u2 = np.array([1, 0, 1]) * math.sqrt(0.5), np.array([1, 0, -1]) * math.sqrt(0.5)
    assert _presos(r) == pytest.approx(-80 * u1, abs=0.1)
    f = r.casos[0].parafusos
    metade = lambda nome: sum((x.no_furo["Chapa de nó"] for n, x in f.items() if n.rpartition("-")[0] == nome), np.zeros(3))  # noqa: E731
    assert metade("D2") == pytest.approx(-70 * u2, abs=1.0) and metade("D2" + cv.METADE) == pytest.approx(70 * u2, abs=1.0)
    assert np.linalg.norm(metade("D1")) < 1.0


def test_cruzamento_com_um_parafuso_quase_nao_passa_forca():
    """As duas são contínuas e cada uma leva a própria força até a ponta presa: 80 e −70 kN. O parafuso só acompanha a diferença de alongamento entre elas: menos de 10 % de 70 kN."""
    r = _calcular(_cruz(cv.POR_PARAFUSO, 1))
    u1, u2 = np.array([1, 0, 1]) * math.sqrt(0.5), np.array([1, 0, -1]) * math.sqrt(0.5)
    assert len(r.ligacao.parafusos) == 1 and _presos(r) == pytest.approx(-80 * u1 + 70 * u2, abs=0.1)
    assert r.casos[0].parafusos["P1"].corte < 7.0


def test_o_que_o_cruzamento_recusa():
    p = _cruz()
    p.diagonais = p.diagonais[:1]
    with pytest.raises(lm.LigacaoInvalida, match="duas diagonais"):
        lt.montar(p)
    p = _cruz()
    p.diagonais = [_diagonal(45), _diagonal(60, "D2")]
    with pytest.raises(lm.LigacaoInvalida, match="30° entre elas"):
        lt.montar(p)
    p = _cruz()
    p.diagonais = [_diagonal(45), _redonda(-45, "D2")]
    with pytest.raises(lm.LigacaoInvalida, match="redondas se cruzam sem"):
        lt.montar(p)
    with pytest.raises(lm.LigacaoInvalida, match="uma peça só"):
        lt.montar(_cruz(cv.POR_PARAFUSO, 2))


# --- a barra redonda ----------------------------------------------------------------------------------------------------------
def test_conferencias_da_barra_redonda():
    """Ø 3/4" = 19,05 mm em A36, com 30 kN: Ag = π·19,05²/4 = 285,02 mm²; escoamento 285,02·250/1,10 = 64,78 kN; rosca 0,75·285,02·400/1,35 = 63,34 kN; esticador de 5.200 lbf:
    1,5·5.200·4,4482 N = 34,70 kN. Nos quatro cordões de garganta a e comprimento L, 7,5 kN cada um, contra 0,6·485·a·L/1,35."""
    d = _redonda(45)
    r = _calcular(_canto(d, casos=(0.0, 0.0, -20.0, 0.0, 0.0, 0.0, 30.0)))
    c = {v.conferencia.titulo: v.conferencia for v in r.verificacoes if v.elemento in ("D1 barra redonda", "D1 na chapa de ponta")}
    assert c["Escoamento da barra redonda"].rd == pytest.approx(64.78, abs=0.01)
    assert c["Ruptura na rosca da barra redonda"].rd == pytest.approx(63.34, abs=0.01)
    assert c["Esticador"].rd == pytest.approx(34.70, abs=0.01) and c["Esticador"].sd == 30.0
    solda = c["Solda da barra na chapa de ponta, um dos quatro cordões"]
    assert solda.sd == 7.5 and solda.rd == pytest.approx(0.6 * 485 * d.redonda.solda * d.redonda.solda_comprimento / 1.35 / 1000)
    assert r.casos[0].fator == 1.0 and _nos_furos(r, "D1 chapa de ponta") == pytest.approx(-30 * math.sqrt(0.5) * np.array([1, 0, 1]), abs=0.3)


def test_a_tira_que_faz_o_papel_da_barra_tem_a_area_dela():
    for nome in cv.nomes_das_redondas():
        g = lt.montar(_canto(_redonda(45, perfil=nome)))
        x, s = g.peca("D1 barra redonda"), cv.secao_redonda(nome)
        largura = np.linalg.norm(x.poligonos[0][2] - x.poligonos[0][1])
        assert x.t * largura == pytest.approx(s.area, rel=1e-6) and s.area == pytest.approx(math.pi * s.h ** 2 / 4)
        lm.malhar(g)


def test_barra_redonda_so_a_tracao_e_sem_forca_minima():
    """6.1.5.2 dispensa as barras redondas dos 45 kN; a cantoneira com a mesma força, não."""
    with pytest.raises(lm.LigacaoInvalida, match="só trabalha à tração"):
        lt.montar(_canto(_redonda(45), casos=(0.0,) * 6 + (-1.0,)))
    casos = (0.0, 0.0, -60.0, 0.0, 0.0, 0.0, 20.0)
    assert lm.abaixo_do_minimo(lt.montar(_canto(_redonda(45), casos=casos))) == []
    assert [n for n, _ in lm.abaixo_do_minimo(lt.montar(_canto(_diagonal(45), casos=casos)))] == ["D1"]


def test_resistencia_do_esticador_informada_vale():
    d = _redonda(45)
    d.redonda.esticador_rd = 50.0
    t = lt.montar(_canto(d, casos=(0.0,) * 6 + (30.0,))).tirantes[0]
    assert next(c.rd for _, _, c in t.verificar("A") if c.titulo == "Esticador") == 50.0
    d.redonda.esticador = False                             # sem esticador não há rosca
    t = lt.montar(_canto(d, casos=(0.0,) * 6 + (30.0,))).tirantes[0]
    assert [c.titulo for _, _, c in t.verificar("A")][0] == "Escoamento da barra redonda" and len(t.verificar("A")) == 3


# --- no projeto e no ajuste ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("p", [_canto(_diagonal(45), _redonda(-40, "D2")), _canto(_diagonal(50), tipo=lt.BASE, onde=lt.ALMA), _cruz()], ids=["canto", "base", "cruzamento"])
def test_guarda_e_le_no_projeto(p):
    import json
    q = lgd.ler(json.loads(json.dumps(lgd.guardar(p))))
    assert q.contra == p.contra and q.diagonais == p.diagonais and q.casos == p.casos
    a, b = lt.montar(p), lt.montar(q)
    assert [x.nome for x in a.pecas] == [x.nome for x in b.pecas] and all(np.allclose(x.poligonos[0], y.poligonos[0]) for x, y in zip(a.pecas, b.pecas))
    with pytest.raises(il.NaoVaiAo3D):
        il.parametros(p)


def test_o_ajuste_cresce_so_o_que_reprova():
    """230 kN em três parafusos de 1/2" A325 em corte duplo: 38,3 kN por plano contra 0,4·126,7·825/1,35 = 31,0 kN. Com 3/4" são 69,7 kN: o diâmetro cresce, e os da viga ficam."""
    from estructo.aplicacoes import ajustar_ligacao as aj
    p = _canto(_diagonal(45), casos=(0.0, 0.0, -30.0, 0.0, 0.0, 0.0, 230.0))
    p.contra.furos.d = 12.7
    a = aj.ajustar(p, 5.0, 6.0)
    feitas = {m.o_que for m in a.mudancas}
    assert "Parafusos das diagonais" in feitas and "Parafusos" not in feitas and a.parametros.contra.furos.d > 15.0, (a.motivo, a.mudancas)
    assert a.parametros.furos == p.furos and p.contra.furos.d == 12.7


# ------------------------------------------------------------------------------------------------ o que a revisão achou
def _canto_topo(n: float):
    p = cv.sugerir(lt.sugerir(lt.TOPO, lt.Barra("Viga", se.secao("W 310 × 38,7"), lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)),
                              lt.Barra("Pilar", se.secao("HP 250 × 62,0"), lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0))),
                   [lt.Diagonal(cv.barra("D1", 'L 2.1/2" × 1/4"', lm.Aco("ASTM A36", 250.0, 400.0)), 45, 3)])
    p.casos, p.elemento = {"ELU 1": (0.0, 0.0, 0.0, 0.0, 40.0, 0.0, n)}, 60.0
    return p


def test_rigidez_da_viga_nao_depende_da_forca_da_diagonal():
    """A secante é ao momento: com ou sem a diagonal carregada, a mesma."""
    a, b = (lm.calcular(lt.montar(_canto_topo(n))).casos[0].rigidez for n in (0.0, -60.0))
    assert [q.barra for q in a] == [q.barra for q in b] and b[0].sj == pytest.approx(a[0].sj, rel=0.01)


def test_caso_sem_a_forca_da_diagonal_e_recusado():
    p = _canto_topo(0.0)
    p.casos = {"ELU 1": (0.0, 0.0, 0.0, 0.0, 40.0, 0.0)}
    with pytest.raises(lm.LigacaoInvalida, match="não tem a força"):
        lt.montar(p)


def test_base_de_altura_variavel_recusa_a_chapa_na_mesa_inclinada():
    aco = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
    p = lt.sugerir(lt.BASE, None, lt.barra_do_perfil("Pilar", "IV 300/800 × 200 × 8 × 12,5", aco, 0, 6.0))
    d = [lt.Diagonal(cv.barra("D1", 'L 2.1/2" × 1/4"', lm.Aco("ASTM A36", 250.0, 400.0)), 50, 3)]
    with pytest.raises(lm.LigacaoInvalida, match="inclinada"):
        cv.sugerir(p, d)
    q = cv.sugerir(p, d, onde=lt.ALMA)
    q.casos = {"ELU 1": (-300.0, 0.0, 0.0, 0.0, 0.0, 0.0, 60.0)}
    assert lt.montar(q).pecas


@pytest.mark.parametrize("d", list(cv.CARGA_DO_ESTICADOR))
def test_perna_usual_no_rasgo_cumpre_a_minima(d):
    """Tabela 10: até 6,35 mm, 3; até 12,5, 5; até 19, 6; acima, 8. Vale a mais fina das duas, a chapa de ponta ou a barra."""
    q = cv.ponta_usual(d)
    fina = min(q.t, d)
    assert q.solda * 2 ** 0.5 >= (3 if fina <= 6.35 else 5 if fina <= 12.5 else 6 if fina <= 19 else 8) - 1e-9


def test_ajuste_nao_confunde_os_parafusos_da_viga_com_os_da_diagonal():
    p = _canto_topo(60.0)
    p.diagonais[0].barra.nome = "V"
    a = aj._Ajustador(p)
    g = lt.montar(p)
    assert {b.nome.startswith("V-"): a._dos_furos(b) for b in g.parafusos} == {True: "contra.furos", False: "furos"}
