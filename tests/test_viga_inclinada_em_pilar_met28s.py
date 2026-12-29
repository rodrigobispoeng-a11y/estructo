"""MET.28s: a viga inclinada que chega ao pilar, na mesa ou na alma dele, com chapa de topo ou soldada (D-4376).

Contas à mão com a inclinação de 7 em 24: sen θ = 0,28 e cos θ = 0,96. Medidas do catálogo, em mm: W 410 × 38,8 (d 399, bf 140, tw 6,4, tf 8,8),
W 310 × 38,7 (d 310, bf 165, tw 5,8, tf 9,7) e W 360 × 64,0 (d 347, bf 203, tw 7,7, tf 13,5)."""
from __future__ import annotations

import math
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from test_ligacoes_do_projeto_met29 import chapa, do_projeto, galpao, importar, macro
from test_ligacoes_do_projeto_met29d import aprovada

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacao_metalica_desenho as dsn
from estructo.aplicacoes import ligacoes_da_biblioteca as lb
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from estructo.geometria.solidos import solidos_do_elemento
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_projeto as lgp

A, W31, W41, HP = "ASTM A572 Gr. 50", "W 310 × 38,7", "W 410 × 38,8", "W 360 × 64,0"
TAN, SEN, COS = 7 / 24, 0.28, 0.96
FACE = {lt.MESA: 347 / 2, lt.ALMA: 7.7 / 2}                  # mm, do eixo do pilar à face em que a viga encosta
APOIOS = (lt.MESA, lt.ALMA)
TIPOS = (lt.TOPO, lt.SOLDADA)


def ligacao(tipo: str, apoio: str, sobe: float = TAN, viga: str = W41, caso=(-10.0, 0.0, -30.0, 0.0, 0.0, 0.0)) -> lt.Parametros:
    p = lt.sugerir(tipo, replace(gd.barra("Viga", viga, A), sobe=sobe), gd.barra("Pilar", HP, A), apoio=apoio)
    p.casos = {"A": caso}
    return p


def vertices(g: lm.Ligacao, peca: str) -> np.ndarray:
    return 1000 * np.vstack(g.peca(peca).poligonos)


# --- a geometria ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("sobe", (TAN, -TAN))
@pytest.mark.parametrize("apoio", APOIOS)
@pytest.mark.parametrize("tipo", TIPOS)
def test_a_viga_segue_a_inclinacao_e_se_corta_a_prumo(tipo, apoio, sobe):
    """O eixo cruza a face do pilar em z = 0. O meio de cada mesa está a 199,5 − 4,4 = 195,1 do eixo, que a prumo são 195,1/0,96 = 203,23; na chapa de topo de espessura t,
    tudo já subiu 7t/24."""
    p = ligacao(tipo, apoio, sobe)
    g = lt.montar(p)
    x0 = FACE[apoio] + (p.t_chapa if tipo == lt.TOPO else 0.0)
    subiu = (x0 - FACE[apoio]) * sobe
    for mesa, lado in (("mesa superior", 1), ("mesa inferior", -1)):
        q = vertices(g, f"Viga {mesa}")
        comeco = q[np.isclose(q[:, 0], q[:, 0].min(), atol=1e-6)]
        assert comeco[:, 0] == pytest.approx(x0, abs=0.06) and comeco[:, 2] == pytest.approx(subiu + lado * 203.229, abs=0.05)
        assert np.abs(g.peca(f"Viga {mesa}").normal) == pytest.approx((SEN, 0.0, COS))
    [e] = [e for e in g.extremos if not e.preso]
    s = math.copysign(SEN, sobe)
    assert e.eixos == pytest.approx(np.array([(COS, 0, s), (0, 1, 0), (-s, 0, COS)])) and 1000 * e.aplicacao == pytest.approx((FACE[apoio], 0, 0), abs=0.06)
    lm.malhar(g)


@pytest.mark.parametrize("apoio", APOIOS)
@pytest.mark.parametrize("tipo", TIPOS)
def test_os_enrijecedores_ficam_na_altura_das_mesas_inclinadas(tipo, apoio):
    """Onde o meio de cada mesa fura a face do pilar: ±195,1/0,96 = ±203,23 mm, e não ±195,1."""
    g = lt.montar(ligacao(tipo, apoio))
    alturas = sorted({round(float(z), 2) for q in g.pecas if q.nome.startswith("Enrijecedor ") for z in 1000 * np.vstack(q.poligonos)[:, 2]})
    assert alturas == pytest.approx([-203.23, 203.23], abs=0.02)


@pytest.mark.parametrize("apoio", APOIOS)
def test_os_filetes_da_soldada_acompanham_o_corte_a_prumo(apoio):
    """No corte a prumo a viga tem 399/0,96 = 415,625: os cordões de fora das mesas ficam a ±207,81. O diedro das mesas com a face é de 90° ± 16,26°."""
    g = lt.montar(ligacao(lt.SOLDADA, apoio))
    na = f"Pilar {'mesa ligada' if apoio == lt.MESA else 'alma'}"
    soldas = [s for s in g.soldas if s.de.startswith("Viga")]
    assert soldas and {s.na for s in soldas} <= {na, lt._no_apoio(ligacao(lt.SOLDADA, apoio))}
    for s in soldas:
        assert 1000 * s.a[0] == pytest.approx(FACE[apoio], abs=0.06) and s.a[0] == pytest.approx(s.b[0])
    da_alma = [s for s in soldas if s.de == "Viga alma"]
    assert len(da_alma) == 2 and all(abs(s.a[1] - s.b[1]) < 1e-9 for s in da_alma)
    das_mesas = [lm.canto(g, s).diedro for s in soldas if s.de != "Viga alma"]
    assert len(das_mesas) == 6 and sorted({round(d, 2) for d in das_mesas}) == [73.74, 106.26]


@pytest.mark.parametrize("apoio", APOIOS)
@pytest.mark.parametrize("tipo", TIPOS)
def test_sem_inclinacao_e_a_mesma_ligacao(tipo, apoio):
    a, b = (lt.montar(ligacao(tipo, apoio, s)) for s in (0.0, 1e-9))
    for q in a.pecas:
        r = b.peca(q.nome)
        assert np.vstack(q.poligonos).min(axis=0) == pytest.approx(np.vstack(r.poligonos).min(axis=0), abs=1e-6), q.nome
        assert np.vstack(q.poligonos).max(axis=0) == pytest.approx(np.vstack(r.poligonos).max(axis=0), abs=1e-6), q.nome
    assert [s.nome for s in a.soldas] == [s.nome for s in b.soldas] and len(a.parafusos) == len(b.parafusos)
    for s, r in zip(a.soldas, b.soldas):
        assert np.array([s.a, s.b]) == pytest.approx(np.array([r.a, r.b]), abs=1e-6)


def _joelho(p: lt.Parametros) -> lt.Parametros:
    """A mesma ligação na conta do joelho de pórtico, que já se comparou com o CYPE: chapa em pé, sem mísula e o pilar seguindo para cima."""
    q = po.Portico(angulo=math.degrees(math.atan(p.viga.sobe)), chapa=po.VERTICAL, misula=po.NENHUMA, fim=po.CONTINUA, tampa=0.0, parafusada=p.tipo == lt.TOPO)
    return replace(p, tipo=lt.JOELHO, viga=replace(p.viga, sobe=0.0), portico=q)


@pytest.mark.parametrize("tipo", TIPOS)
def test_na_mesa_e_a_ligacao_do_joelho_sem_misula(tipo):
    p = ligacao(tipo, lt.MESA)
    a, b = lt.montar(p), lt.montar(_joelho(p))
    for nome in ("Viga alma", "Viga mesa superior", "Viga mesa inferior", *(["Chapa de topo"] if tipo == lt.TOPO else [])):
        u, v = vertices(a, nome), vertices(b, nome)
        assert u[:, 0].min() == pytest.approx(v[:, 0].min(), abs=0.1)
        perto = lambda q: q[np.isclose(q[:, 0], q[:, 0].min(), atol=0.1)][:, 2]  # noqa: E731
        assert (perto(u).min(), perto(u).max()) == pytest.approx((perto(v).min(), perto(v).max()), abs=0.1), nome
    assert sorted(tuple(np.round(1000 * q.centro, 1)) for q in a.parafusos) == sorted(tuple(np.round(1000 * q.centro, 1)) for q in b.parafusos)
    da_viga = lambda g: sorted(1000 * float(np.linalg.norm(s.b - s.a)) for s in g.soldas if s.de.startswith("Viga"))  # noqa: E731
    assert da_viga(a) == pytest.approx(da_viga(b), abs=0.6)          # por dentro da mesa, o joelho não divide o raio de 12,07 pelo cosseno: 12,07·(1/0,96 − 1) = 0,5


@pytest.mark.parametrize("sobe", (0.05, -0.15, TAN, -TAN, 0.57))
@pytest.mark.parametrize("apoio", APOIOS)
@pytest.mark.parametrize("viga", (W31, W41, "W 200 × 15,0"))
def test_a_porca_nao_bate_na_mesa_inclinada(viga, apoio, sobe):
    """As medidas de partida: a porca, de 0,866d da linha do parafuso à quina e com 1,6d para fora da chapa, não toca a face da mesa, que sobe ou desce `sobe` por metro."""
    p = ligacao(lt.TOPO, apoio, sobe, viga)
    g = lt.montar(p)
    k, h, tf, d = math.hypot(1, sobe), 1000 * p.viga.secao.h, 1000 * p.viga.secao.tf, p.furos.d
    assert len({z for _y, z in p.furos.posicoes}) >= 2
    for _y, z in p.furos.posicoes:
        for x in (p.t_chapa, p.t_chapa + 1.6 * d):
            v = z - x * sobe                                # do eixo da viga, a prumo
            for borda in (h / 2 * k, -h / 2 * k):           # a faixa que a mesa ocupa a prumo, da face de fora à de dentro
                dentro = borda - math.copysign(tf * k, borda)
                assert not min(borda, dentro) - 0.866 * d < v < max(borda, dentro) + 0.866 * d, (z, x)
    for q in g.parafusos:
        lm.pontas_do_parafuso(g, q)
    lm.malhar(g)
    assert all(v.conferencia.ok for v in lm._disposicao(g))


# --- o cálculo ------------------------------------------------------------------------------------------------------------
@pytest.mark.lento
@pytest.mark.parametrize("tipo, apoio", ((lt.TOPO, lt.MESA), (lt.TOPO, lt.ALMA), (lt.SOLDADA, lt.MESA), (lt.SOLDADA, lt.ALMA)))
def test_equilibrio_com_os_esforcos_nos_eixos_da_viga(tipo, apoio):
    """N = −10 e Vz = −30 nos eixos inclinados: na horizontal, −10·0,96 + 30·0,28 = −1,2 kN; na vertical, −10·0,28 − 30·0,96 = −31,6 kN. As reações são o contrário. O momento
    My = 8 kN·m entra em volta do ponto em que o eixo cruza a face, por onde as forças passam: em volta dele as reações somam −8."""
    p = replace(ligacao(tipo, apoio, caso=(-10.0, 0.0, -30.0, 0.0, 8.0, 0.0)), elemento=60.0)
    r = lm.calcular(lt.montar(p), rigidez=False)
    [caso] = r.casos
    assert caso.fator == 1.0
    q = np.asarray(caso.reacoes).reshape(-1, 6)
    assert q[:, :3].sum(axis=0) == pytest.approx((1.2, 0.0, 31.6), abs=1e-3)
    braco = np.asarray(r.nos) - (FACE[apoio] / 1000, 0.0, 0.0)
    assert (np.cross(braco, q[:, :3]) + q[:, 3:]).sum(axis=0) == pytest.approx((0.0, -8.0, 0.0), abs=0.01)


@pytest.mark.lento
@pytest.mark.parametrize("tipo", TIPOS)
def test_o_resultado_e_o_do_joelho(tipo):
    """Momento que traciona a mesa de cima e cortante: a tração nos parafusos e o uso das soldas da viga saem iguais aos da conta do joelho sem mísula."""
    p = replace(ligacao(tipo, lt.MESA, caso=(-10.0, 0.0, -40.0, 0.0, 30.0, 0.0)), elemento=45.0)
    a, b = (lm.calcular(lt.montar(q), rigidez=False) for q in (p, _joelho(p)))
    if tipo == lt.TOPO:
        trac = [sum(e.tracao for e in r.casos[0].parafusos.values()) for r in (a, b)]
        assert trac[0] > 30 and trac[0] == pytest.approx(trac[1], rel=0.03)
    uso = [r.maximos()["Soldas"].conferencia.aproveitamento for r in (a, b)]
    assert uso[0] == pytest.approx(uso[1], rel=0.05)


@pytest.mark.lento
@pytest.mark.parametrize("apoio", APOIOS)
def test_equilibrio_com_vigas_dos_dois_lados(apoio):
    """Esta leva (−1,2; −31,6) kN ao pilar, como acima. A outra sai para −X descendo 7 em 24, na direção (−0,96; −0,28); o esquadro dela, para cima, é (−0,28; 0,96), e
    Vz = −20 dá (5,6; −19,2). A soma é (4,4; −50,8), e as reações, o contrário."""
    p = replace(ligacao(lt.TOPO, apoio), elemento=60.0)
    p = lt.sugerir_outra(p, replace(p.viga, sobe=-TAN))
    p.outra.casos = {"A": (0.0, 0.0, -20.0, 0.0, 0.0, 0.0)}
    [caso] = lm.calcular(lt.montar(p), rigidez=False).casos
    assert np.asarray(caso.reacoes).reshape(-1, 6)[:, :3].sum(axis=0) == pytest.approx((-4.4, 0.0, 50.8), abs=1e-3)


@pytest.mark.parametrize("sobe", (0.5, -0.5))
def test_o_reforco_da_alma_do_pilar_acompanha_as_mesas_inclinadas(sobe):
    """Sem enrijecedores a chapa passa 150 mm do meio das mesas no pilar: 195,1·√(1 + 0,25) = 218,13 → ±368,13."""
    g = lt.montar(replace(ligacao(lt.SOLDADA, lt.MESA, sobe), enrijecedores=0.0, reforco_pilar=9.5))
    q = vertices(g, "Reforço do pilar direito")
    assert (q[:, 2].min(), q[:, 2].max()) == pytest.approx((-368.13, 368.13), abs=0.1)
    lm.malhar(g)


@pytest.mark.lento
def test_o_ajuste_termina_atendendo():
    r = aj.ajustar(replace(ligacao(lt.TOPO, lt.ALMA, -0.25, caso=(0.0, 0.0, -90.0, 0.0, 35.0, 0.0)), elemento=60.0), 5.0, 6.0)
    assert r.ok and r.resultado.ok and r.parametros.viga.sobe == -0.25


# --- vigas dos dois lados --------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("sobe, viga", ((-0.15, W41), (0.15, W41), (0.0, W41), (-0.10, W31), (0.10, W31), (0.0, W31)))
@pytest.mark.parametrize("apoio", APOIOS)
@pytest.mark.parametrize("tipo", TIPOS)
def test_vigas_dos_dois_lados(tipo, apoio, sobe, viga):
    """A outra na mesma reta, em cumeeira, nivelada ou mais baixa: a ligação se monta, os parafusos da alma são os das duas e nenhuma porca bate na outra chapa ou viga."""
    p = ligacao(tipo, apoio, 0.15)
    p = lt.sugerir_outra(p, replace(gd.barra("Viga", viga, A), sobe=sobe))
    g = lt.montar(p)
    la = next(e for e in g.extremos if e.barra == "Viga" + lt.OUTRO)
    assert la.eixos[0] == pytest.approx(np.array((-1, 0, sobe)) / math.hypot(1, sobe))
    for q in g.parafusos:
        lm.pontas_do_parafuso(g, q)
    lm.malhar(g)
    if tipo == lt.TOPO and apoio == lt.ALMA:
        assert sum(any(lt.OUTRO in n for n in b.pecas) and "Chapa de topo" in b.pecas for b in g.parafusos) >= 4


# --- o que não se aceita e o ajuste -----------------------------------------------------------------------------------------
@pytest.mark.parametrize("mudar, motivo", (
    ({"tipo": lt.CHAPA_SIMPLES}, "chapa de topo ou soldada"), ({"tipo": lt.CANTONEIRAS}, "chapa de topo ou soldada"),
    ({"viga": replace(gd.barra("Viga", W41, A), sobe=0.60)}, "mais de 30°"), ({"pilar": replace(gd.barra("Pilar", HP, A), sobe=0.1)}, "a inclinação é a da viga")))
def test_o_que_nao_se_aceita(mudar, motivo):
    with pytest.raises(lm.LigacaoInvalida, match=motivo):
        lt.montar(replace(ligacao(lt.TOPO, lt.MESA), **mudar))


def test_com_contraventamento_no_canto_nao_se_aceita():
    from estructo.aco import ligacao_contravento as cv
    p = ligacao(lt.TOPO, lt.MESA, 0.0)
    p = cv.sugerir(p, [lt.Diagonal(gd.barra("Diagonal", 'L 3" × 1/4"', A), 45.0)])
    p.casos = {"A": (0.0,) * 7}
    lt.montar(p)
    with pytest.raises(lm.LigacaoInvalida, match="contraventamento"):
        lt.montar(replace(p, viga=replace(p.viga, sobe=TAN)))


def test_a_fila_que_o_ajuste_poe_embaixo_livra_a_mesa_inclinada():
    """O momento que traciona a mesa de baixo: a fila de fora se repete embaixo, além da mesa como ela está no corte a prumo."""
    p = ligacao(lt.TOPO, lt.MESA, 0.2, caso=(0.0, 0.0, -20.0, 0.0, -60.0, 0.0))
    fora = max(z for _y, z in p.furos.posicoes)
    assert fora > 199.5 * math.hypot(1, 0.2)
    a = aj._Ajustador(p)
    g = lt.montar(p)
    de_baixo = min(g.parafusos, key=lambda b: b.centro[2]).nome
    assert a._fila_de_baixo([SimpleNamespace(elemento=de_baixo, caso="A", grupo="Parafusos")], g, "teste")
    nova = min(z for _y, z in a.p.furos.posicoes)
    assert nova < -199.5 * math.hypot(1, 0.2) - 0.866 * p.furos.d
    lm.malhar(lt.montar(a.p))


# --- no projeto -------------------------------------------------------------------------------------------------------------
def com(*vigas, girado: bool = False):
    """O galpão com barras que saem do eixo do pilar P1 para +X: (quanto sobe por metro, perfil). Sem girar, chegam à alma dele."""
    g = galpao(girado)
    g.e.pavimentos[1].vigas.clear()
    x, y = g.e.pilares[0].x, g.e.pilares[0].y
    for k, (sobe, lado, *perfil) in enumerate(vigas):
        g.e.barras_metalicas.append(bm.BarraMetalica(f"B{k + 7}", inicio=(x, y, 3.0), fim=(x + 4.8 * lado, y, 3.0 + 4.8 * sobe), perfil=(perfil or [W31])[0], funcao="Viga"))
    return g


def das_barras(g, lida=None):
    ids = {b.id for b in g.e.barras_metalicas}
    return [x for x in (lida.lugares if lida else lp.lugares(g.e)) if x.pecas[0] in ids and x.pecas[1] == g.e.pilares[0].id]


@pytest.mark.parametrize("lado", (1, -1))
@pytest.mark.parametrize("sobe", (0.2, -0.2))
def test_o_lugar_da_viga_inclinada_na_alma(sobe, lado):
    """O eixo parte do eixo do pilar no nível 3,00 e cruza a face da alma, a tw/2 dele."""
    g = com((sobe, lado))
    [x] = das_barras(g)
    meia = lt.na_altura(x.perfis[1], 0.5).tw / 2
    assert x.no == lgp.ALMA and x.calculavel and x.medida(0) == lp.Medida(W31, sobe=sobe)
    [p] = x.pontas
    assert p.o[2] == pytest.approx(3.0 + meia * sobe, abs=1e-6)
    k = math.hypot(1, sobe)
    assert p.X == pytest.approx((lado / k, 0.0, sobe / k)) and p.Z == pytest.approx((-lado * sobe / k, 0.0, 1 / k))
    assert lp.cabem(lgp.ALMA, *x.medidas, 0.0) == (TIPOS, "")


def test_o_que_segue_de_fora_no_pilar():
    [x] = das_barras(com((0.7, 1)))
    assert not x.calculavel and "mais de 30°" in x.motivo
    [x] = das_barras(com((0.01, 1)))
    assert x.calculavel and x.medidas == () and x.pontas[0].X == pytest.approx((1.0, 0.0, 0.0))


@pytest.mark.parametrize("fora", (0.02, 0.05))
def test_na_mesa_fora_do_eixo_do_pilar(fora):
    """A viga que chega à mesa sem estar no plano do pilar não é joelho: calcula-se como a nivelada, que já se aceitava, e os parafusos do 3D são os da conta."""
    g = com((0.2, 1), girado=True)
    b = g.e.barras_metalicas[-1]
    b.inicio, b.fim = (b.inicio[0], fora, b.inicio[2]), (b.fim[0], fora, b.fim[2])
    lida = lj.Leitura(g.projeto, g.e, lp.lugares(g.e), None)
    [x] = das_barras(g, lida)
    assert x.no == lgp.MESA and x.calculavel and x.medida(0).sobe == 0.2
    y, m = _no_3d(g, lj.nova(lida, [x]))
    assert y.entrada["tipo"] == lt.TOPO
    furos = sorted(tuple(np.round(p[1:], 5)) for q in g.e.parafusos_metalicos if q.id == m.criadas["PF"] for p in q.lugares)
    certos = sorted(tuple(np.round((x.pontas[0].o[1] + b.centro[1], x.pontas[0].o[2] + b.centro[2]), 5)) for b in gd.montar(y.entrada).parafusos)
    assert np.array(furos) == pytest.approx(np.array(certos), abs=6e-4)


def test_viga_nivelada_na_mesa_do_pilar_inclinado_segue_de_fora():
    g = com((0.0, 1), girado=True)
    b = g.e.barras_metalicas[-1]
    b.inicio, b.fim = (20.15, 20.0, 3.0), (24.95, 20.0, 3.0)
    q = bm.BarraMetalica("PB", inicio=(20.0, 20.0, 0.0), fim=(20.3, 20.0, 6.0), perfil="HP 250 × 62,0", funcao="Pilar")
    g.e.barras_metalicas.append(q)
    achados = [x for x in lp.lugares(g.e) if x.pecas == (b.id, q.id)]
    assert achados and all(not x.calculavel and "inclinad" in x.motivo for x in achados)


def test_na_mesa_do_pilar_continua_a_conta_do_joelho():
    [x] = das_barras(com((0.2, 1), girado=True))
    assert x.no == lgp.JOELHO


@pytest.mark.parametrize("articulada", (True, False))
def test_os_esforcos_vem_nos_eixos_da_viga(articulada):
    """Do P1 ao P2, com 10 kN/m. Articulada nas duas pontas, leva a cada pilar uma força a prumo: nos eixos dela, N/Vz = tan θ, com N = −R·sen θ e Vz = −R·cos θ."""
    g = com((0.2, 1))
    b = g.e.barras_metalicas[-1]
    b.fim = (6.0, 0.0, 4.2)                                  # no eixo do P2, a 6 m
    b.carga_permanente, b.articulada_inicio, b.articulada_fim = 10.0, articulada, articulada
    esforcos = lp.Esforcos(g.projeto, g.e, portico_resolvido(g.projeto, g.e, "teste", extras=False))
    x = next(x for x in lp.lugares(g.e) if x.pecas == (b.id, g.e.pilares[0].id))
    d = esforcos.no_lugar(x)
    k = int(d.valores[:, 2].argmin())
    p = x.pontas[0]
    no_mundo = d.valores[k, :3] @ np.array([p.X, p.Y, p.Z])
    assert no_mundo[2] < -20.0
    if articulada:
        assert d.rotulada and lp.tipo_de_partida(x, d) == lt.TOPO
        assert abs(no_mundo[0]) < 0.05 * abs(no_mundo[2])
        assert d.valores[k, 0] / d.valores[k, 2] == pytest.approx(0.2, rel=0.10)


def _no_3d(g, x):
    x = aprovada(g, x)
    s = il.situacao(g.e, x)
    assert (s.nome, s.motivo) == (il.PRONTA, "")
    r = importar(g)
    x = do_projeto(g, x.id)
    assert r.fora == [] and il.situacao(g.e, x).nome == il.NO_3D
    return x, macro(g, x, 0)


@pytest.mark.parametrize("sobe, lado", ((0.2, 1), (-0.2, 1), (0.25, -1)))
@pytest.mark.parametrize("tipo", TIPOS)
def test_o_3d_e_a_ligacao_calculada(tipo, sobe, lado):
    """A ponta da viga, a chapa de topo, os parafusos e os enrijecedores caem no mesmo lugar nas duas contas. Do ponto da calculadora (X = 0 no meio da alma) ao edifício."""
    g = com((sobe, lado))
    lida = lj.Leitura(g.projeto, g.e, lp.lugares(g.e), None)
    [lugar] = das_barras(g, lida)
    y = lj.nova(lida, [lugar], tipo)
    assert y.entrada["tipo"] == tipo and y.entrada["apoio"] == lt.ALMA and y.entrada["viga"]["sobe"] == sobe
    y, m = _no_3d(g, y)
    calculada = gd.montar(y.entrada)
    face = lt.na_altura(lugar.perfis[1], 0.5).tw / 2
    leva = lambda p: np.array(lugar.pontas[0].o) + np.array([lado * (p[0] - face), lado * p[1], p[2]])  # noqa: E731
    if tipo == lt.TOPO:
        c = chapa(g, m, "CH")
        q, certos = np.array([c.ponto(*a) for a in c.contorno]), np.array([leva(a) for a in calculada.peca("Chapa de topo").poligonos[0]])
        assert (*q[:, 1:].min(axis=0), *q[:, 1:].max(axis=0)) == pytest.approx((*certos[:, 1:].min(axis=0), *certos[:, 1:].max(axis=0)), abs=6e-4)
        furos = sorted(tuple(np.round(p[1:], 5)) for q in g.e.parafusos_metalicos if q.id == m.criadas["PF"] for p in q.lugares)
        assert np.array(furos) == pytest.approx(np.array(sorted(tuple(np.round(leva(b.centro)[1:], 5)) for b in calculada.parafusos)), abs=6e-4)
    feitos = sorted(np.mean([c.ponto(*a) for a in c.contorno], axis=0)[2] for k, i in m.criadas.items() if k.startswith("EN") for c in g.e.chapas_metalicas if c.id == i)
    certos = sorted(leva(np.vstack(q.poligonos).mean(axis=0))[2] for q in calculada.pecas if q.nome.startswith("Enrijecedor "))
    assert len(certos) == 2 and feitos == pytest.approx(certos, abs=1e-3)
    b = next(q for q in g.e.barras_metalicas if q.id == lugar.pecas[0])
    v = np.array([p for s in solidos_do_elemento(g.e, b.id) for p in s.vertices])
    ponta = v[np.isclose(lado * v[:, 0], (lado * v[:, 0]).min(), atol=1e-6)]
    da_conta = np.array([leva(p) for p in np.vstack(calculada.peca("Viga alma").poligonos)])
    no_corte = da_conta[np.isclose(lado * da_conta[:, 0], (lado * da_conta[:, 0]).min(), atol=1e-5)]
    assert ponta[0, 0] == pytest.approx(no_corte[0, 0], abs=1e-5)
    meia_mesa = 0.0097 / 2 * math.hypot(1, sobe)             # a alma da calculadora vai ao meio das mesas
    assert (ponta[:, 2].min(), ponta[:, 2].max()) == pytest.approx((no_corte[:, 2].min() - meia_mesa, no_corte[:, 2].max() + meia_mesa), abs=1e-4)


@pytest.mark.parametrize("outra", (-0.2, 0.2, 0.0))
def test_vigas_dos_dois_lados_no_projeto(outra):
    """Na mesma reta, em cumeeira ou com a do outro lado nivelada. A soldada e a de topo servem às duas."""
    g = com((0.2, 1), (outra, -1))
    lida = lj.Leitura(g.projeto, g.e, lp.lugares(g.e), None)
    meus = das_barras(g, lida)
    assert len(meus) == 2 and all(x.calculavel for x in meus)
    [grupo] = [q for q in lp.agrupar(g.e, g.projeto, lida.lugares, None) if q.lugares[0].pecas in {x.pecas for x in meus}]
    assert len(grupo.lugares) == 2 and (grupo.diferentes is not None) == (outra != 0.2)
    x, _m = _no_3d(g, lj.nova(lida, grupo.lugares, grupo.tipo))
    assert "outra" in x.entrada and x.dois_detalhes == (outra != 0.2)


PARES = pytest.mark.parametrize("vigas", (((0.2, W31), (0.0, W41)), ((0.2, W41), (-0.1, W31))))


def par(vigas):
    g = com(*((sobe, lado, perfil) for (sobe, perfil), lado in zip(vigas, (1, -1))))
    lida = lj.Leitura(g.projeto, g.e, lp.lugares(g.e), None)
    return g, lida, das_barras(g, lida)


@PARES
def test_as_vigas_opostas_de_alturas_diferentes_dividem_os_parafusos_a_partir_da_menor(vigas):
    """A partir da mais alta as filas não se acertam. Nada passa sozinho à soldada, que é rígida e fica à escolha."""
    g, lida, meus = par(vigas)
    [grupo] = [q for q in lp.agrupar(g.e, g.projeto, lida.lugares, None) if q.lugares[0].pecas in {x.pecas for x in meus}]
    assert grupo.tipo == lt.TOPO and grupo.diferentes is not None
    x = aprovada(g, lj.nova(lida, meus))
    assert x.entrada["tipo"] == lt.TOPO and x.entrada["viga"]["perfil"] == W31
    sobe = {perfil: q for q, perfil in vigas}                   # os eixos se cruzam no do pilar, a meia alma (10,5 mm) das faces; o desnível se arredonda a 1 mm
    assert lt.altura_da_outra(gd.ler(x.entrada)) == pytest.approx((sobe[W41] - sobe[W31]) * 0.0105 / 2, abs=6e-4)
    montada = gd.montar(x.entrada)
    juntos = [b for b in montada.parafusos if any(q.endswith(lt.OUTRO) for q in b.pecas) and any(q.startswith("Chapa") and not q.endswith(lt.OUTRO) for q in b.pecas)]
    assert len(juntos) >= 4
    assert il.importar(g.e).ligacoes == [x.nome]
    assert lj.nova(lida, meus, lt.SOLDADA).entrada["tipo"] == lt.SOLDADA


@PARES
def test_detalhes_separados_que_se_chocam_na_alma_nao_vao_ao_3d(vigas):
    g, lida, meus = par(vigas)
    for k, m in enumerate(meus):
        x = lj.nova(lida, [m])
        x.nome, x.entrada["enrijecedores"] = f"L{k}", 0.0
        aprovada(g, x)
    r = il.importar(g.e)
    assert not r.ligacoes and len(r.fora) == 2 and all("do outro lado da alma do pilar" in motivo for _n, motivo in r.fora)


@pytest.mark.parametrize("sobe", (0.0, 0.2))
def test_detalhes_separados_com_os_furos_no_mesmo_lugar_vao_ao_3d(sobe):
    """Vigas iguais que sobem o mesmo tanto para lados opostos: os eixos chegam às faces na mesma altura, e os furos coincidem."""
    g, lida, meus = par(((sobe, W31), (sobe, W31)))
    for k, m in enumerate(meus):
        x = lj.nova(lida, [m])
        x.nome, x.entrada["enrijecedores"] = f"L{k}", 0.0
        aprovada(g, x)
    r = il.importar(g.e)
    assert sorted(r.ligacoes) == ["L0", "L1"] and not r.fora


def test_a_biblioteca_recusa_o_detalhe_em_que_a_porca_bate_na_mesa():
    """Os furos da viga nivelada não servem à que sobe 50 %."""
    def de(sobe):
        g = com((sobe, 1, W41))
        lida = lj.Leitura(g.projeto, g.e, lp.lugares(g.e), None)
        return g, lj.nova(lida, das_barras(g, lida), lt.TOPO)
    g, nivelada = de(0.0)
    d = lb.da_ligacao(g.e, nivelada)
    assert lb.com_detalhe(de(0.1)[1], d).entrada["viga"]["sobe"] == 0.1
    with pytest.raises(lm.LigacaoInvalida, match="porca"):
        lb.com_detalhe(de(0.5)[1], d)


def test_mudar_a_inclinacao_desatualiza_e_reler_acerta():
    g = com((0.2, 1))
    lida = lj.Leitura(g.projeto, g.e, lp.lugares(g.e), None)
    x, _m = _no_3d(g, lj.nova(lida, das_barras(g, lida)))
    b = g.e.barras_metalicas[-1]
    b.fim = (b.fim[0], b.fim[1], 3.0 + 4.8 * 0.25)
    s = il.situacao(g.e, x)
    assert s.nome == il.DESATUALIZADA and "a inclinação da viga no nó é +25,0 %, e o cálculo usou +20,0 %" in s.motivo
    assert lj.reler(lj.Leitura(g.projeto, g.e, lp.lugares(g.e), None), x).entrada["viga"]["sobe"] == 0.25
    b.fim = (b.fim[0], b.fim[1], 3.0)
    s = il.situacao(g.e, x)
    assert s.nome == il.DESATUALIZADA and "a inclinação da viga no nó é nenhuma, e o cálculo usou +20,0 %" in s.motivo


# --- o detalhe e a tela -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("apoio", APOIOS)
@pytest.mark.parametrize("tipo", TIPOS)
def test_o_detalhe_sai_com_o_corte_rente_a_ponta(tipo, apoio):
    p = ligacao(tipo, apoio)
    g = lt.montar(p)
    f = dsn._Prancha(dsn.ESCALA, dsn.ESCALA_CHAPA, dsn.pd.ESTILOS[dsn.pd.MODELO_LANCE])
    q = dsn._elevacao(f, g, dsn.solidos(g))
    dsn._cotas_da_elevacao(f, g, q)
    _vista, ponto = dsn._plano_do_corte(g)
    assert 1000 * ponto[0] == pytest.approx(FACE[apoio] + (p.t_chapa if tipo == lt.TOPO else 0.0) + 1000 * dsn.RENTE, abs=0.1)


def _calculadora(qtbot):
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    return c, c.secoes[cj.VIGA].layout_conteudo.itemAt(0).layout(), lambda campo, v: campo.setCurrentIndex(campo.findData(v))


@pytest.mark.parametrize("apoio", APOIOS)
def test_na_tela_a_inclinacao_vale_no_pilar(qtbot, apoio):
    c, form, por = _calculadora(qtbot)
    por(c.tipo, lt.TOPO)
    por(c.apoio, apoio)
    assert form.isRowVisible(c.sobe_viga)
    c.sobe_viga.setValue(20.0)
    assert c.dados().viga.sobe == pytest.approx(0.20) and c.atualizar_previa(), c.erro.text()
    por(c.tipo, lt.SOLDADA)                                  # a soldada também a tem, e ela fica
    assert form.isRowVisible(c.sobe_viga) and c.dados().viga.sobe == pytest.approx(0.20) and c.atualizar_previa(), c.erro.text()
    por(c.tipo, lt.CHAPA_SIMPLES)
    assert not form.isRowVisible(c.sobe_viga) and c.dados().viga.sobe == 0.0


def test_a_tela_abre_as_duas_vigas_inclinadas(qtbot):
    c, _form, por = _calculadora(qtbot)
    p = ligacao(lt.TOPO, lt.MESA)
    p = replace(p, outra=lt.sugerir_outra(p, replace(p.viga, sobe=-TAN)).outra)
    c.abrir_dados(p, 5.0, 6.0)
    assert c.sobe_viga.value() == pytest.approx(29.2) and c.dados().viga.sobe == TAN and c.dados().outra.viga.sobe == -TAN
    por(c.tipo, lt.SOLDADA)
    assert (c.dados().viga.sobe, c.dados().outra.viga.sobe) == (TAN, -TAN)
