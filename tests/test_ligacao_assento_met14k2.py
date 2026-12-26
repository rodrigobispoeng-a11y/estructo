"""MET.14k2: duas vigas que se encontram em cima do apoio e viga inclinada em assento ou na tampa do pilar (D-4030, D-4031). Oráculos à mão nas docstrings."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import concordancia
from estructo.aco import ligacao_assento as ass
from estructo.aco import ligacao_guardada as lgd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
VIGA, PILAR = "W 310 × 38,7", "W 250 × 73,0"
A = ass.Assento
OUTRA = "Viga" + lt.OUTRO
DUAS = {"no topo": (lt.NO_TOPO, A(duas=True)), "no topo girado": (lt.NO_TOPO, A(duas=True, girado=True, enrijecedor=1)), "perfis diferentes": (lt.NO_TOPO, A(duas=True, outra="W 410 × 60,0")),
        "sobre viga": (lt.NA_MESA_DA_VIGA, A(duas=True, enrijecedor=1)), "sobre viga, com calço": (lt.NA_MESA_DA_VIGA, A(duas=True, calco=True, outra="W 200 × 31,3"))}
INCLINADAS = {"console": (lt.MESA, A(como=ass.CONSOLE)), "console em I": (lt.MESA, A(como=ass.CONSOLE, mesa_baixo=1)), "console de duas nervuras": (lt.MESA, A(como=ass.CONSOLE, nervuras=2, enrijecedor=1)),
              "chapa grossa": (lt.MESA, A(como=ass.CHAPA)), "chapa entre as mesas": (lt.ALMA, A(como=ass.CHAPA, nas_mesas=True)), "topo": (lt.NO_TOPO, A(enrijecedor=1)),
              "topo girado": (lt.NO_TOPO, A(girado=True, segue=False)), "topo com duas vigas": (lt.NO_TOPO, A(duas=True))}
PARES = [(VIGA, PILAR), ("W 150 × 18,0", "HP 200 × 53,0"), ("W 610 × 101,0", "HP 310 × 110,0")]


def _b(perfil: str, nome: str) -> lt.Barra:
    return lt.Barra(nome, se.secao(perfil), ACO)


def _p(apoio: str, q: ass.Assento, *caso, viga: str = VIGA, pilar: str = PILAR, **k) -> lt.Parametros:
    tipo = lt.ASSENTO if apoio in (lt.MESA, lt.ALMA) else lt.SOBRE
    p = lt.sugerir(tipo, _b(viga, "Viga"), _b(pilar, "Pilar"), apoio=apoio, assento=replace(q, **k))
    p.casos = {"A": caso or (0.0, 0.0, -40.0, 0.0, 0.0, 0.0) + ((0.0,) * 3 if tipo == lt.SOBRE and q.segue else ())}
    return p


def _calcular(p: lt.Parametros) -> lm.Resultado:
    g = lt.montar(p)
    g.flambagem = 0
    return lm.calcular(g, rigidez=False)


def _presos(r: lm.Resultado, em) -> tuple[np.ndarray, np.ndarray]:
    f = r.casos[0].reacoes.reshape(-1, 6)
    return f[:, :3].sum(axis=0), (np.cross(r.nos - np.array(em), f[:, :3]) + f[:, 3:]).sum(axis=0)


def _de_baixo(g: lm.Ligacao, viga: str, x: float) -> float:
    """z da face de baixo da viga na vertical de `x`: a mesa de baixo é um plano, e a meia espessura dela se mede na normal."""
    m = g.peca(f"{viga} mesa inferior")
    n, c = m.normal * math.copysign(1, m.normal[2]), m.poligonos[0][0] - m.t / 2 * m.normal * math.copysign(1, m.normal[2])
    return float(c[2] - (n[0] * (x - c[0])) / n[2])


# --- a geometria ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("viga,pilar", PARES)
@pytest.mark.parametrize("graus", [0.0, 10.0, -25.0])
@pytest.mark.parametrize("qual", [*DUAS, *INCLINADAS])
def test_a_medida_de_partida_monta_e_cumpre_as_distancias(qual, graus, viga, pilar):
    apoio, q = {**DUAS, **INCLINADAS}[qual]
    if graus and apoio == lt.NA_MESA_DA_VIGA :
        pytest.skip("inclinada sobre outra viga é recusada (D-4030)")
    g = lt.montar(_p(apoio, q, viga=viga, pilar=pilar, inclinacao=graus))
    lm.malhar(g)
    assert [f"{v.elemento}: {v.conferencia.titulo}" for v in lm._disposicao(g) if not v.conferencia.ok] == []


def test_as_duas_vigas_apoiam_no_mesmo_plano():
    """W 310 × 38,7 (h = 310) e W 410 × 60,0 (h = 407): as faces de baixo em z = −155 mm, e o eixo da segunda 48,5 mm acima do da primeira. Entre as pontas, 10 mm."""
    g = lt.montar(_p(*DUAS["perfis diferentes"]))
    assert _de_baixo(g, "Viga", 0.1) == pytest.approx(-0.155, abs=1e-6) == _de_baixo(g, OUTRA, -0.1)
    solta = {e.barra: e for e in g.extremos if not e.preso}
    assert solta[OUTRA].origem[2] - solta["Viga"].origem[2] == pytest.approx(0.0485, abs=5e-4)
    pontas = [[c[0] for p in g.pecas if p.barra == b for a in p.poligonos for c in a] for b in ("Viga", OUTRA)]
    assert min(pontas[0]) - max(pontas[1]) == pytest.approx(0.010, abs=1e-9)
    assert {OUTRA, "Viga"} <= set(concordancia.da_ligacao(_p(*DUAS["perfis diferentes"])))


@pytest.mark.parametrize("graus", [12.0, -12.0])
@pytest.mark.parametrize("qual", ["console", "chapa grossa", "topo"])
def test_o_assento_acompanha_a_viga_inclinada(qual, graus):
    """A 12°, a normal da chapa é (∓sen 12°; 0; cos 12°), e a face de cima dela é a de baixo da viga em toda a projeção."""
    g = lt.montar(_p(*INCLINADAS[qual], inclinacao=graus))
    chapa = g.peca(ass.TAMPA if qual == "topo" else ass.CHAPA_DO_ASSENTO)
    n = chapa.normal * math.copysign(1, chapa.normal[2])
    a = math.radians(graus)
    assert n == pytest.approx([-math.sin(a), 0, math.cos(a)], abs=1e-9)
    for c in chapa.poligonos[0]:
        alto = c + chapa.t / 2 * n
        assert alto[2] == pytest.approx(_de_baixo(g, "Viga", alto[0]), abs=1e-6)


def test_a_ponta_da_viga_fica_a_prumo():
    """A folga de 10 mm é a mesma da mesa de baixo à de cima."""
    p = _p(*INCLINADAS["console"], inclinacao=15.0)
    g, face = lt.montar(p), p.pilar.secao.h / 2
    for m in ("mesa superior", "mesa inferior", "alma"):
        assert min(c[0] for a in g.peca(f"Viga {m}").poligonos for c in a) == pytest.approx(face + 0.010, abs=1e-9)


# --- o equilíbrio -----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("qual", ["no topo", "perfis diferentes"])
def test_cada_viga_descarrega_no_meio_do_contato_dela(qual):
    """Tampa de 290 mm e 10 mm entre as vigas: o contato de cada uma vai de 5 a 145 mm, e o meio fica a 75 mm do eixo. Com 40 e 30 kN, o pilar devolve
    70 kN e (40 − 30)·0,075 = 0,75 kN·m."""
    p = _p(*DUAS[qual], 0, 0, -40, 0, 0, 0, 0, -30, 0)
    assert p.placa_x == 290 and ass.meio_do_contato(p) == 75
    f, m = _presos(_calcular(p), (0, 0, 0))
    assert f == pytest.approx([0, 0, 70], abs=0.05) and m == pytest.approx([0, -0.75, 0], abs=0.02)


def test_a_viga_descarregada_nao_segura_a_outra():
    """Só a da direita puxa para cima, 20 kN: os dois parafusos dela levam a força e a alavanca da mesa; os da esquerda, nada. Numa viga que passa os quatro trabalhariam."""
    r = _calcular(_p(*DUAS["no topo"], 0, 0, 20, 0, 0, 0, 0, 0, 0))
    t = {b.nome: r.casos[0].parafusos[b.nome].tracao for b in r.ligacao.parafusos}
    dela = [t[b.nome] for b in r.ligacao.parafusos if b.pecas[0].startswith("Viga mesa")]
    assert len(dela) == 2 and sum(dela) >= 20 and sum(t.values()) - sum(dela) < 0.5


@pytest.mark.parametrize("qual,graus", [("console", 15.0), ("console", -15.0), ("chapa grossa", 10.0)])
def test_a_reacao_vertical_da_viga_inclinada_chega_ao_pilar(qual, graus):
    """40 kN a prumo nos eixos da viga: N = −40·sen α, Vz = −40·cos α. O pilar devolve 40 kN para cima, nada na horizontal e, na face, 40·e, com o `e` do ponto de apoio."""
    a = math.radians(graus)
    p = _p(*INCLINADAS[qual], -40 * math.sin(a), 0, -40 * math.cos(a), 0, 0, 0, inclinacao=graus)
    f, m = _presos(_calcular(p), (p.pilar.secao.h / 2, 0, 0))
    assert f == pytest.approx([0, 0, 40], abs=0.05)
    e = 0.8 * p.assento.projecao if p.assento.como == ass.CONSOLE else (p.folga + p.assento.projecao) / 2
    assert m[1] == pytest.approx(-40 * e / 1000, abs=0.03)


def test_o_que_escorrega_fica_nos_parafusos():
    """O contato só empurra na normal: dos 40 kN da reação vertical a 20°, os 40·sen 20° = 13,7 kN ao longo da viga vão ao corte dos dois parafusos."""
    a = math.radians(20.0)
    r = _calcular(_p(*INCLINADAS["chapa grossa"], -40 * math.sin(a), 0, -40 * math.cos(a), 0, 0, 0, inclinacao=20.0))
    assert sum(b.corte for b in r.casos[0].parafusos.values()) == pytest.approx(40 * math.sin(a), rel=0.03)


def test_o_topo_inclinado_soma_os_dois_lados():
    """Viga contínua a 10°, 30 kN a prumo de cada lado: 60 kN no pilar, sem empuxo."""
    a = math.radians(10.0)
    n, v = 30 * math.sin(a), -30 * math.cos(a)
    f, _m = _presos(_calcular(_p(*INCLINADAS["topo"], -n, 0, v, 0, 0, 0, n, v, 0, inclinacao=10.0)), (0, 0, 0))
    assert f == pytest.approx([0, 0, 60], abs=0.05)


@pytest.mark.parametrize("graus", [-20.0, 30.0])
@pytest.mark.parametrize("escolhas", [A(enrijecedor=8.0), A(enrijecedor=8.0, girado=True), A(enrijecedor=8.0, duas=True)], ids=("segue", "girado", "duas"))
def test_o_topo_inclinado_guarda_o_momento_com_empuxo(escolhas, graus):
    """Com força horizontal a sobrar. À mão, por estática: em cada lado, F = N·u + Vz·n no ponto de apoio, que é o eixo do pilar na viga que segue e, com duas, o meio do contato
    de cada uma; o pilar devolve o contrário da soma, com o momento em torno de z = 0 no eixo dele."""
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    p = _p(lt.NO_TOPO, escolhas, 8.0, 0, -50.0, 0, 0, 0, -5.0, -20.0, 0, inclinacao=graus)
    x = (p.placa_x / 2 + 5) / 2000 if escolhas.duas else 0.0           # de 5 mm do eixo à borda da tampa
    n, u = np.array([-s, 0, c]), np.array([c, 0, s])
    forcas = [(np.array([x, 0, x * s / c]), 8.0 * u - 50.0 * n), (np.array([-x, 0, -x * s / c]), 5.0 * u - 20.0 * n)]     # N' puxa para o outro lado
    f, m = _presos(_calcular(p), (0, 0, 0))
    assert f == pytest.approx(-sum(q for _, q in forcas), abs=0.05)
    assert m[1] == pytest.approx(-sum(np.cross(r, q)[1] for r, q in forcas), abs=0.02)


def test_a_tampa_inclinada_fica_centrada_nos_furos():
    """Do meio dos furos ao meio da chapa só há a espessura: ao longo da inclinação, nada. Assim ela serve montada dos dois jeitos."""
    a = math.radians(25.0)
    g = lt.montar(_p(*INCLINADAS["topo"], inclinacao=25.0))
    furos, meio = np.mean([b.centro for b in g.parafusos], axis=0), g.peca(ass.TAMPA).poligonos[0].mean(axis=0)
    assert (furos - meio) @ np.array([math.cos(a), 0, math.sin(a)]) == pytest.approx(0, abs=1e-9)


# --- o que não se monta e o que se guarda --------------------------------------------------------------------------------------
@pytest.mark.parametrize("apoio,q,muda,porque", [
    (lt.NA_MESA_DA_VIGA, A(), dict(inclinacao=5.0), "calço em cunha"), (lt.MESA, A(), dict(inclinacao=5.0), "abas em esquadro"), (lt.MESA, A(como=ass.CONSOLE), dict(inclinacao=35.0), "vai até 30°"),
    (lt.MESA, A(como=ass.CONSOLE), dict(inclinacao=-28.0, altura=40.0), "aumente a altura"), (lt.NO_TOPO, A(duas=True), dict(entre_vigas=170.0), "ponta de uma das duas"),
    (lt.NO_TOPO, A(duas=True), dict(enrijecedor=8.0, enrijecedor_x=0.0), "não cabe no eixo"), (lt.NO_TOPO, A(duas=True), dict(segue=False), "siga para o outro lado")])
def test_o_que_nao_se_monta_diz_por_que(apoio, q, muda, porque):
    p = _p(apoio, q)
    with pytest.raises(lm.LigacaoInvalida, match=porque):
        lt.montar(replace(p, assento=replace(p.assento, **muda)))


def test_a_mesa_estreita_nao_recebe_duas_vigas():
    """Mesa de 100 mm, 40 entre as vigas e parafuso de 12,7: 20 + 25 = 45 mm do eixo à fila, e só 5 até a borda."""
    with pytest.raises(lm.LigacaoInvalida, match="é estreita para os parafusos de duas vigas"):
        _p(*DUAS["sobre viga"], pilar="W 200 × 15,0", entre_vigas=40.0)


def test_a_cantoneira_vira_console_na_viga_inclinada_e_a_trava_sai():
    p = _p(lt.MESA, A(), inclinacao=8.0)
    assert p.assento.como == ass.CONSOLE and p.assento.trava == ass.PARAFUSADA
    assert not any(x.barra == ass.TRAVA for x in lt.montar(p).pecas)


@pytest.mark.parametrize("qual", [*DUAS, *INCLINADAS])
def test_a_ligacao_guardada_volta_igual(qual):
    p = _p(*{**DUAS, **INCLINADAS}[qual], **({} if qual in DUAS else {"inclinacao": 7.5}))
    volta = lgd.ler(lgd.guardar(p))
    assert volta.assento == p.assento and volta.furos == p.furos and volta.casos == p.casos


def test_a_ligacao_guardada_antes_abre_na_horizontal():
    d = lgd.guardar(_p(lt.NO_TOPO, A()))
    for c in ("inclinacao", "duas", "entre_vigas", "outra"):
        del d["assento"][c]
    assert (q := lgd.ler(d).assento).inclinacao == 0.0 and not q.duas
