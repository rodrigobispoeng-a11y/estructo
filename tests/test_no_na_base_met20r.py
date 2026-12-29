"""MET.20r: a chapa de nó do contraventamento na conta da placa de base, e a chapa nas bases com chumbador no plano dela (D-3558, D-3559).

Oráculos: equilíbrio à mão (a força da barra levada ao eixo do pilar, a soma e o momento das trações nos chumbadores), a trigonometria da ponta do tubo no galpão da
MET.21b e a reação do pé somada barra por barra.
"""
import copy
import math
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from estructo import unidades as un
from estructo.aco import base_do_no as bn
from estructo.aco import base_pilar as bp
from estructo.aco import fabricacao as fb
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacao_metalica_desenho as de
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes import nos_na_base as nb
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import Criterio
from estructo.modelo import ligacoes_projeto as lgp

sys.path.insert(0, str(Path(__file__).parents[1] / "tools" / "bench"))
from capturar_met21b import galpao  # noqa: E402

A572 = "ASTM A572 Gr. 50"
ACO = lm.Aco(A572, 345.0, 450.0)
RAIO = 88.9 / 2


# --- a conta ------------------------------------------------------------------------------------------------------------
def _p(barra: float = 0.0, reacao=(0.0,) * 6, no: bool = True, **k) -> lt.Parametros:
    """W 310 × 52,0 numa placa de 520 × 260 × 38 com quatro chumbadores a ±210 e ±70; a chapa de nó no plano das mesas, com a barra 3-4-5 saindo do pé."""
    p = lt.Parametros(tipo=lt.BASE, casos={"ELU": reacao}, pilar=gd.barra("Pilar", "W 310 × 52,0", A572), aco_chapa=ACO, placa_x=520.0, placa_y=260.0,
                      t_chapa=38.0, argamassa=50.0, solda_mesa=8.0, solda_alma=6.0, cortante=bp.ARRUELAS, embutimento=600.0, elemento=40.0,
                      furos=lt.Furacao(25.4, "ASTM A36", posicoes=[(i * 210.0, j * 70.0) for i in (-1, 1) for j in (-1, 1)]))
    if no:
        d, z0 = (0.0, 0.8, 0.6), -88.0
        no_eixo = lambda s: (0.0, 0.8 * s, z0 + 0.6 * s)  # noqa: E731
        contorno = ((0.0, 3.8, 0.0), (0.0, 120.0, 0.0), (0.0, 330.0, 80.0), (0.0, 240.0, 200.0), (0.0, 3.8, 200.0))
        b = lt.BarraNaBase("B1", (0.0, 0.0, z0), d, no_eixo(270.0), (36.39, 50.0), {"ELU": barra})
        p.nos = (lt.NoNaBase(lt.NO_DO_PE, contorno, 12.5, ACO, 8.0, (b,)),)
    return replace(p, **k)


def test_chapa_de_no_digitada_com_a_do_modelo_e_recusada():
    """MET.14j com a MET.20r: a base não leva duas chapas de nó, e a digitada só se assenta em pilar I ou H."""
    from estructo.aco import ligacao_contravento as cv
    diagonal = lt.Diagonal(gd.barra("D7", 'L 4" × 1/4"', "ASTM A36"), 50.0)
    digitada = {"contra": cv.Contravento(), "diagonais": [diagonal], "casos": {"ELU": (0.0,) * 7}}
    with pytest.raises(lm.LigacaoInvalida, match="já tem a chapa de nó"):
        lt.montar(_p(100.0, **digitada))
    with pytest.raises(lm.LigacaoInvalida, match="só vale com pilar I ou H"):
        lt.montar(_p(no=False, pilar=gd.barra("Pilar", "U 150 × 60 × 3,00", A572), **digitada))


def test_o_pilar_leva_a_reacao_menos_a_barra():
    """Barra com 100 kN de tração na direção (0; 0,8; 0,6), por um ponto do eixo do pilar 88 mm abaixo do topo da placa. No eixo do pilar, no topo dela: força
    (0; 80; 60) e momento (0; 0; −0,088) × (0; 80; 60) = (7,04; 0; 0). Nos eixos da base, N é Z, Vy é −Y e Mz é em volta de X: (60; −80; 0; 0; 0; 7,04). Os esforços se
    dão na face de baixo da placa, 38 mm abaixo do topo: o momento lá é 80·0,050 = 4,00."""
    g = lt.montar(_p(100.0, (10.0, 5.0, 7.0, 0.0, 2.0, 1.0)))
    barra, pilar = g.extremos
    assert barra.esforcos["ELU"] == pytest.approx((100.0, 0, 0, 0, 0, 0)) and barra.eixos[0] == pytest.approx((0.0, 0.8, 0.6))
    assert pilar.esforcos["ELU"] == pytest.approx((10 - 60.0, 5 + 80.0, 7.0, 0.0, 2.0, 1 - 80 * (0.088 - 0.038)))
    # o caso sem a força da barra vai inteiro pelo pilar
    sem = lt.montar(replace(_p(100.0), casos={"outro": (10.0, 5.0, 7.0, 0.0, 2.0, 1.0)}))
    assert sem.extremos[0].esforcos["outro"] == (0.0,) * 6 and sem.extremos[1].esforcos["outro"] == pytest.approx((10.0, 5.0, 7.0, 0.0, 2.0, 1.0))


@pytest.fixture(scope="module")
def arrancada():
    """Só a barra puxa, com 120 kN: 72 kN para cima, 96 kN de cortante e, na face de baixo da placa, 96·0,050 = 4,8 kN·m."""
    reacao = (72.0, -96.0, 0.0, 0.0, 0.0, 4.8)
    return {no: lm.calcular(lt.montar(_p(120.0 if no else 0.0, reacao, no=no)), rigidez=False) for no in (True, False)}


def test_a_forca_da_barra_chega_aos_chumbadores(arrancada):
    """Equilíbrio da placa: as trações menos a pressão dão os 72 kN. Os momentos delas em volta de X, no plano médio da placa, em que a
    casca recebe o corte dos chumbadores, dão 96·(0,050 + 0,019) = 6,624 kN·m, com os chumbadores de +Y mais tracionados."""
    for r in arrancada.values():
        c, = r.casos
        t = {b.nome: (c.base.chumbadores[b.nome][0], b.centro[1]) for b in r.ligacao.base.chumbadores}
        assert c.fator == 1.0
        assert sum(q for q, _y in t.values()) - c.base.compressao == pytest.approx(72.0, abs=0.3)
        assert sum(q * y for q, y in t.values()) - c.base.compressao * c.base.centro[1] == pytest.approx(6.624, rel=0.005)
        assert t["B2"][0] == pytest.approx(t["B4"][0], rel=0.01) and t["B2"][0] > 3 * t["B1"][0]


def test_a_placa_dobra_onde_a_chapa_de_no_puxa(arrancada):
    """Com a força entrando na borda da placa, ela trabalha mais do que com a mesma reação descendo pelo pilar, e a chapa de nó e as soldas dela aparecem nas contas."""
    deformacao = {no: float(r.casos[0].deformacao[[r.ligacao.pecas[i].nome == "Placa de base" for i in r.peca_do_elemento]].max()) for no, r in arrancada.items()}
    assert deformacao[True] > 1.5 * deformacao[False]
    nomes = {v.elemento for v in arrancada[True].verificacoes}
    assert {f"{lt.NO_DO_PE} {onde}, {lado}" for onde in ("na placa", "no pilar") for lado in ("frente", "trás")} <= nomes
    assert not any(n.startswith(lt.NO_DO_PE) for n in {v.elemento for v in arrancada[False].verificacoes})


def test_solda_so_onde_a_chapa_encosta():
    """O pé vai de 3,8 a 120, e a placa acaba em 130; com a placa de 200, a solda para em 100. No pilar, da placa ao topo da chapa: 200 mm. A que não encosta no
    pilar é recusada."""
    comprimento = lambda g, onde: {round(1000 * math.dist(s.a, s.b), 1) for s in g.soldas if s.nome.startswith(f"{lt.NO_DO_PE} {onde}")}  # noqa: E731
    g = lt.montar(_p())
    assert comprimento(g, "na placa") == {116.2} and comprimento(g, "no pilar") == {200.0}
    estreita = _p(placa_y=200.0, furos=lt.Furacao(25.4, "ASTM A36", posicoes=[(i * 210.0, j * 50.0) for i in (-1, 1) for j in (-1, 1)]))
    assert comprimento(lt.montar(estreita), "na placa") == {96.2}
    longe = _p()
    no, = longe.nos
    longe.nos = (replace(no, contorno=tuple((x, max(y, 6.0), z) for x, y, z in no.contorno)),)
    with pytest.raises(lm.LigacaoInvalida, match="não encosta no pilar"):
        lt.montar(longe)


def test_a_chapa_fora_dos_eixos_da_base_fica_no_plano_dela():
    """O contorno guardado a 0,01 mm tira o eixo da barra do plano da chapa: o ponto da força vai para o plano, sem momento fora dele, e a conta chega a 100 %."""
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    gira = lambda q: tuple(round(v, 2) for v in (q[0] * c - q[1] * s, q[0] * s + q[1] * c, q[2]))  # noqa: E731
    p = _p(30.0, (18.0, -24.0 * c, -24.0 * s, 0.0, 0.0, 0.0))
    no = p.nos[0]
    b = no.barras[0]
    b = replace(b, eixo=(0.004, 0.003, b.eixo[2]), direcao=(-0.8 * s, 0.8 * c, 0.6), inicio=gira(b.inicio))
    p.nos = (replace(no, contorno=tuple(gira(q) for q in no.contorno[1:-1]) + ((-3.8 * math.tan(math.radians(30)), 3.8, 200.0), (-3.8 * math.tan(math.radians(30)), 3.8, 0.0)),
                     barras=(b,)),)
    g = lt.montar(p)
    barra = g.extremos[0]
    assert float((barra.aplicacao - barra.origem) @ barra.eixos[1]) == pytest.approx(0.0, abs=1e-9)
    assert lm.calcular(g, rigidez=False).casos[0].fator == pytest.approx(1.0)


@pytest.mark.parametrize("alto", (30.0, 45.0, 60.0, 75.0))
def test_duas_barras_na_mesma_chapa_dividem_a_faixa_na_bissetriz(alto):
    """Duas barras do pé, a 20° e a `alto` do chão, com a linha da força a 270 mm e 50 mm de faixa para cada lado. A bissetriz corta a faixa a 270·tan(metade do ângulo entre
    elas); as peças não se sobrepõem, a malha sai e a soma do pilar com as barras é a reação."""
    from shapely.geometry import Polygon
    p, baixo = _p(0.0), 20.0
    direcoes = [np.array([0.0, math.cos(math.radians(a)), math.sin(math.radians(a))]) for a in (baixo, alto)]
    barras = tuple(lt.BarraNaBase(f"B{k}", (0.0, 0.0, 0.0), tuple(d), tuple(270.0 * d), (50.0, 50.0), {"ELU": f}) for k, (d, f) in enumerate(zip(direcoes, (80.0, -50.0)), 1))
    p.nos = (replace(p.nos[0], contorno=((0.0, 3.8, 0.0), (0.0, 120.0, 0.0), (0.0, 420.0, 60.0), (0.0, 420.0, 420.0), (0.0, 3.8, 420.0)), barras=barras),)
    p.casos = {"ELU": (-100.0, 3.0, 5.0, 0.0, 7.0, 2.0)}
    g = lt.montar(p)
    planas = [Polygon([(q[1], q[2]) for q in x.poligonos[0]]) for x in g.pecas if x.nome.startswith(lt.NO_DO_PE)]
    assert len(planas) == 3 and all(x.is_valid for x in planas)
    assert max(planas[i].intersection(planas[j]).area for i in range(3) for j in range(i)) < 1e-8
    meia = min(50.0, 270.0 * math.tan(math.radians((alto - baixo) / 2)))
    assert [x.area * 1e6 for x in planas[1:]] == pytest.approx([(50 + meia) * 30.0] * 2, rel=2e-3)
    lm.malhar(g)
    F = sum(np.array(x.esforcos["ELU"][:3]) @ x.eixos for x in g.extremos)
    assert F == pytest.approx(np.array([-100.0, 3.0, 5.0]) @ lt.EIXOS_DA_BASE)


def test_o_chumbador_debaixo_da_ponta_da_chapa_nao_bate():
    """A chapa que passa por cima do chumbador, acima da ponta dele, não impede a base; a que desce até a placa, sim."""
    seis = lt.Furacao(25.4, "ASTM A36", posicoes=[(i * 100.0, j * 100.0) for i in (-1, 1) for j in (-1, 1)] + [(0.0, -105.0), (0.0, 105.0)])
    baixa = _p(placa_y=300.0, furos=seis)
    with pytest.raises(lm.LigacaoInvalida):
        lm.malhar(lt.montar(baixa))
    no, = baixa.nos
    alta = replace(no, contorno=((0.0, 3.8, 0.0), (0.0, 40.0, 0.0), (0.0, 40.0, 130.0), (0.0, 330.0, 130.0), (0.0, 240.0, 200.0), (0.0, 3.8, 200.0)))
    barra = replace(no.barras[0], eixo=(0.0, 0.0, 60.0), inicio=(0.0, 120.0, 150.0), lados=(20.0, 30.0))
    lm.malhar(lt.montar(replace(baixa, nos=(replace(alta, barras=(barra,)),))))


def test_guardar_e_ler():
    p = _p(100.0)
    assert gd.ler(gd.guardar(p)).nos == p.nos
    assert "nos" not in gd.guardar(_p(no=False))                      # as ligações de antes não perdem o resultado


def test_o_desenho_mostra_a_chapa_inteira(arrancada):
    """A análise corta a chapa onde a força entra; o detalhe e a lista a levam inteira, sem a ponta à parte."""
    r = arrancada[True]
    assert any(n.nome.endswith("ponta de B1") for n in r.ligacao.pecas)
    g = de._como_se_fabrica(r.ligacao)
    assert [p.nome for p in g.pecas if p.nome.startswith(lt.NO_DO_PE)] == [lt.NO_DO_PE] and [e.barra for e in g.extremos] == ["Pilar"]
    # polígono (3,8; 0) (120; 0) (330; 80) (240; 200) (3,8; 200): 44.924 mm² pela fórmula do agrimensor
    q = np.array([(3.8, 0), (120, 0), (330, 80), (240, 200), (3.8, 200)])
    area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, np.roll(q, -1, axis=0)))) / 2
    peso = next(x for x in de.lista_de_materiais(g) if lt.NO_DO_PE in x.descricao).peso
    assert peso == pytest.approx(area * 12.5 * 7.85e-6, rel=1e-3)
    assert de.documento(r, "LG1") is not None


def test_o_ajuste_diz_quem_muda_a_chapa_de_no(arrancada):
    """A chapa de nó e as soldas dela são as do detalhe metálico: o ajuste não as muda e diz qual critério muda."""
    p = _p(120.0)
    p.nos = (replace(p.nos[0], perna=3.0),)                             # menos que o filete mínimo
    a = aj._Ajustador(p)
    assert "chapas simples" in a.acertar() and a.p.nos == p.nos
    r = arrancada[True]
    v = next(v for v in r.verificacoes if v.grupo == "Soldas" and v.elemento.startswith(lt.NO_DO_PE))
    v = replace(v, conferencia=replace(v.conferencia, sd=2 * v.conferencia.rd))
    assert aj._Ajustador(_p(120.0)).crescer(replace(r, verificacoes=[v])).endswith("a espessura das chapas simples")


# --- os casos que governam ----------------------------------------------------------------------------------------------
def test_o_extremo_de_cada_barra_entra_nos_casos():
    """Duas combinações com a mesma reação: a de maior força na barra não sai por ser igual à outra; a que a primeira cobre, sai."""
    rd = lp.resistencias("W 310 × 52,0", 345.0)
    v = np.array([(-100.0, 0, 0, 0, 0, 0), (-100.0, 0, 0, 0, 0, 0), (-100.0, 0, 0, 0, 0, 0)])
    d = {"P1": lp.Demanda(["A", "B", "C"], v)}
    assert list(lp.casos_de_calculo(d, rd)) == ["A"]
    casos, barras = lp.casos_de_calculo(d, rd, das_barras={"P1": np.array([[10.0], [80.0], [-60.0]])})
    assert barras == {"B": (80.0,), "C": (-60.0,)} and set(casos) == {"B", "C"}


# --- do modelo ----------------------------------------------------------------------------------------------------------
def _leitura(p, e, esforcos=None, modelo=""):
    return lj.Leitura(p, e, lp.lugares(e), esforcos, modelo)


def _bases(lida, *nomes):
    ids = {q.id: q.nome for q in lida.edificio.pilares}
    return [x for x in lida.lugares if x.no == lgp.BASE and ids[x.pecas[0]] in nomes]


def test_a_chapa_da_prancha_nos_eixos_da_base():
    """P1: a diagonal vai de (0; 0; 0) a (6,00; 0; 4,00), com o ponto de cima no eixo da viga, 3,845, e daí os 155 mm até a face dela (D-3751): 3,69. A placa sugerida
    tem 25 sobre 60 de argamassa, e a diagonal aponta para o topo dela, 0,085 (D-3752): atan(3,605/6,00) = 31,00°. O tubo fica 15 mm acima da placa:
    (15 + 44,45·cos)/sen = 53,10/0,5150 = 103,1, em múltiplo de 5: 105 mm do ponto de trabalho. A arruela do chumbador fica fora do
    caminho. O pé vai da alma, 3,8, até 10 mm da borda da placa de 200."""
    p, e = galpao()
    lida = _leitura(p, e)
    x, = _bases(lida, "P1")
    q = gd.ler(lj.nova(lida, [x]).entrada)
    assert (q.t_chapa, q.argamassa, q.placa_y) == (25.0, 60.0, 200.0)
    (no,), ids = nb.do_lugar(p, e, x, q)
    assert q.nos == (no,)
    b, = no.barras
    assert next(y for y in e.barras_metalicas if y.id == ids[0]).nome == b.nome == "B12"
    assert math.dist(b.eixo, b.inicio) == pytest.approx(105.0, abs=0.1) and b.eixo == pytest.approx((0, 0, 0), abs=0.1)
    ang = math.atan2(3.605, 6.0)
    assert (abs(b.direcao[1]), b.direcao[2]) == pytest.approx((math.cos(ang), math.sin(ang)), abs=2e-3) and b.direcao[0] == 0
    assert sorted(abs(y) for _x, y, z in no.contorno if z == 0) == pytest.approx([3.8, 90.0], abs=0.1)
    meia = RAIO + 15.0                                                 # Whitmore a 30° em 90 mm de solda passa da borda de baixo da chapa, que é paralela ao tubo a 15 mm
    assert min(b.lados) == pytest.approx(meia, abs=0.6)


def _abaixar(e, pe, z: float = 2.5) -> None:
    """A diagonal que chega a este pé passa a subir só até `z`."""
    b = next(b for b in e.barras_metalicas if b.funcao == "Contraventamento" and min(math.dist(b.inicio, pe.ponto), math.dist(b.fim, pe.ponto)) < 0.1)
    b.inicio, b.fim = ((*q[:2], z) if q[2] > 1.0 else q for q in (b.inicio, b.fim))


def test_as_bases_espelhadas_dividem_o_detalhe():
    """No galpão a diagonal sai para +X no P1 e no P4 e para −X no P2 e no P5; o P3 e o P6 não têm. Desde a MET.20y o pé espelhado entra girado (D-3759)."""
    p, e = galpao()
    lida = _leitura(p, e)
    grupos = [sorted(next(q.nome for q in e.pilares if q.id == y.pecas[0]) for y in g.lugares) for g in lp.agrupar(e, p, _bases(lida, *(f"P{k}" for k in range(1, 7))), None)]
    assert sorted(grupos) == [["P1", "P2", "P4", "P5"], ["P3", "P6"]]


def test_nos_diferentes_no_mesmo_detalhe_pedem_para_separar():
    p, e = galpao()
    lida = _leitura(p, e)
    _abaixar(e, _bases(lida, "P2")[0])
    x = lj.nova(lida, _bases(lida, "P1", "P2"))
    assert "nos" not in x.entrada
    x.origem, x.resultado = lgp.DIGITADOS, {"ok": True, "aproveitamento": 0.5, "assinatura": lgp.assinatura(x.entrada)}
    s = il.situacao(e, x, projeto=p)
    assert s.nome == il.DESATUALIZADA and s.motivo == nb.DIFERENTES


def test_o_resultado_vale_enquanto_a_chapa_de_no_for_a_mesma():
    p, e = galpao()
    lida = _leitura(p, e)
    x = lj.nova(lida, _bases(lida, "P1", "P4"))
    x.origem, x.resultado = lgp.DIGITADOS, {"ok": True, "aproveitamento": 0.5, "assinatura": lgp.assinatura(x.entrada)}
    assert il.situacao(e, x, projeto=p).nome == il.PRONTA
    assert lj.reler(lida, x).entrada == x.entrada
    # a guardada antes desta conta, sem a chapa de nó, pede para atualizar
    velha = copy.deepcopy(x)
    del velha.entrada["nos"]
    velha.resultado["assinatura"] = lgp.assinatura(velha.entrada)
    assert "chapa de nó do contraventamento" in il.situacao(e, velha, projeto=p).motivo
    assert lj.reler(lida, velha).entrada["nos"] == x.entrada["nos"]
    # e a barra que engrossa muda a chapa
    for b in e.barras_metalicas:
        if b.funcao == "Contraventamento":
            b.perfil = "TC 127,00 × 4,75"
    assert il.situacao(e, x, projeto=p).nome == il.DESATUALIZADA
    # sem contraventamento, a base volta a não ter chapa de nó
    e.barras_metalicas[:] = [b for b in e.barras_metalicas if b.funcao != "Contraventamento"]
    assert "nos" not in lj.reler(_leitura(p, e), x).entrada


@pytest.fixture(scope="module")
def com_portico():
    from estructo.execucao_global import portico_para_consulta
    p, e = galpao()
    return p, e, _leitura(p, e, lp.Esforcos(p, e, portico_para_consulta(p, e, "teste")), "m")


def test_a_reacao_e_a_do_pilar_mais_a_das_barras(com_portico):
    """A força da barra, projetada nos eixos da base e somada à do pilar sozinho, dá a reação do pé em cada combinação (falta o peso próprio da diagonal, 41 kg)."""
    p, e, lida = com_portico
    x, = _bases(lida, "P1")
    _nos, ids = nb.do_lugar(p, e, x, gd.ler(lj.nova(lida, [x]).entrada))
    n = lida.nas_barras(x, ids)
    so_pilar, tudo = lida.esforcos._na_ponta(x.pontas[0])[1], lida.demanda(x).valores
    barra = next(b for b in e.barras_metalicas if b.id == ids[0])
    d = np.array(barra.fim) - np.array(barra.inicio)
    d /= np.linalg.norm(d)
    esperado = so_pilar[:, :3] + n * (np.array([x.pontas[0].X, x.pontas[0].Y, x.pontas[0].Z]) @ d)
    assert np.abs(n).max() > 10 and np.abs(esperado - tudo[:, :3]).max() < 0.5


def test_a_diagonal_lancada_no_topo_da_placa_tambem_traz_a_forca():
    """Com o pé da diagonal 85 mm acima do pé do pilar, onde fica o topo da placa, ela tem um nó só dela. No nó, o que o pilar leva abaixo menos o que leva acima é a força da
    barra, em cada combinação. Faltam os pesos: metade da diagonal (0,22 kN) e 85 mm de pilar (0,04 kN), vezes 1,4: 0,37 kN."""
    from estructo.execucao_global import portico_para_consulta
    p, e = galpao()
    for b in e.barras_metalicas:
        if b.funcao == "Contraventamento" and b.inicio[2] == 0:
            b.inicio = (*b.inicio[:2], 0.085)
    lida = _leitura(p, e, lp.Esforcos(p, e, portico_para_consulta(p, e, "teste")), "m")
    x, = _bases(lida, "P1")
    y = lj.nova(lida, [x])
    _nos, ids = nb.do_lugar(p, e, x, gd.ler(y.entrada))
    n, tudo, ponta = lida.nas_barras(x, ids), lida.demanda(x), x.pontas[0]
    nomes, acima, _r = lida.esforcos._na_ponta(replace(ponta, o=(*ponta.o[:2], 0.085)))
    barra = next(b for b in e.barras_metalicas if b.id == ids[0])
    d = np.array(barra.fim) - np.array(barra.inicio)
    assert y.origem == lgp.DO_PORTICO and nomes == tudo.nomes and np.abs(n).max() > 10.0
    assert tudo.valores[:, :3] - acima[:, :3] == pytest.approx(n * (np.array([ponta.X, ponta.Y, ponta.Z]) @ (d / np.linalg.norm(d))), abs=0.37)


def test_os_casos_levam_a_forca_da_mesma_combinacao(com_portico):
    p, e, lida = com_portico
    dos = _bases(lida, "P1", "P4")
    x = lj.nova(lida, dos)
    q = gd.ler(x.entrada)
    f = nb.forcas(q.nos)
    assert x.origem == lgp.DO_PORTICO and set(f) == set(q.casos)
    lidos = [nb.do_lugar(p, e, y, q)[1] for y in dos]
    n = np.concatenate([lida.nas_barras(y, ids)[:, 0] for y, ids in zip(dos, lidos)])
    folga = 0.005 * lp.resistencias("W 310 × 52,0", 345.0)[2]          # a que não separa dois casos
    assert max(v for v, in f.values()) >= n.max() - folga and min(v for v, in f.values()) <= n.min() + folga
    linhas = np.concatenate([np.column_stack([lida.demanda(y).valores, lida.nas_barras(y, ids)]) for y, ids in zip(dos, lidos)])
    for nome, v in q.casos.items():
        assert np.abs(linhas - (*v, *f[nome])).max(axis=1).min() < 2e-3
    assert lj.reler(lida, x).entrada == x.entrada
    # a força que muda no pórtico muda a entrada, mesmo com a mesma reação
    y = copy.deepcopy(x)
    nb.guardar(y.entrada, nb.com_forcas(q.nos, {k: (v + 5.0,) for k, (v,) in f.items()}))
    assert lj.reler(lida, y).entrada["nos"] == x.entrada["nos"]


def test_juntar_bases_digitadas_guarda_a_forca_de_cada_caso(com_portico):
    """P1 e P4 com a mesma reação e a diagonal com 0 numa e 120 kN na outra: são dois casos. O de outra reação leva a força dele, com o nome novo."""
    p, e, lida = com_portico
    e = copy.deepcopy(e)
    lida = _leitura(p, e, lida.esforcos, "m")
    R, S = [72.0, -96.0, 0.0, 0.0, 0.0, 4.8], [50.0, -60.0, 0.0, 0.0, 0.0, 3.0]
    duas = []
    for nome, casos, f in (("P1", {"ELU 1": R}, {"ELU 1": (0.0,)}), ("P4", {"ELU 1": R, "ELU 2": S}, {"ELU 1": (120.0,), "ELU 2": (70.0,)})):
        y = lj.nova(lida, _bases(lida, nome))
        y.origem, y.nome, y.entrada["casos"] = lgp.DIGITADOS, f"LG{nome}", {k: list(v) for k, v in casos.items()}
        nb.guardar(y.entrada, nb.com_forcas(gd.ler(y.entrada).nos, f))
        duas.append(y)
        e.ligacoes_projeto.append(y)
    z = lj.juntar(lida, duas).entrada
    f = nb.forcas(gd.ler(z).nos)
    tem = {(tuple(v), f[k]) for k, v in z["casos"].items()}
    assert {(tuple(R), (0.0,)), (tuple(R), (120.0,)), (tuple(S), (70.0,))} <= tem and set(f) == set(z["casos"])


def test_a_forca_digitada_nao_se_perde_ao_juntar_bases_diferentes(com_portico):
    """P1 e P2 têm a diagonal em inclinações diferentes: juntos não haveria chapa de nó na conta, e os 120 kN digitados sumiriam ao separar. Sem força digitada, juntam."""
    p, e, lida = com_portico
    e = copy.deepcopy(e)
    lida = _leitura(p, e, lida.esforcos, "m")
    _abaixar(e, _bases(lida, "P2")[0])

    def digitada(nome, kn):
        y = lj.nova(lida, _bases(lida, nome))
        y.origem, y.nome, y.entrada["casos"] = lgp.DIGITADOS, f"LG{nome}", {"ELU 1": [72.0, -96.0, 0.0, 0.0, 0.0, 4.8]}
        nb.guardar(y.entrada, nb.com_forcas(gd.ler(y.entrada).nos, {"ELU 1": (kn,)}))
        return y
    for kn in ((120.0, 0.0), (0.0, 120.0)):
        with pytest.raises(lm.LigacaoInvalida, match="contraventamento"):
            lj.juntar(lida, [digitada("P1", kn[0]), digitada("P2", kn[1])])
    assert len(lj.juntar(lida, [digitada("P1", 0.0), digitada("P2", 0.0)]).lugares) == 2


def _par_digitado():
    """P1 e P4 juntos, com 66 kN digitados na diagonal, e a diagonal do P4, que ainda se pode mudar."""
    p, e = galpao()
    lida = _leitura(p, e)
    x = lj.nova(lida, _bases(lida, "P1", "P4"))
    x.origem, x.nome, x.entrada["casos"] = lgp.DIGITADOS, "LG1", {"ELU 1": [39.6, -52.8, 0.0, 0.0, 0.0, 2.64]}
    nb.guardar(x.entrada, nb.com_forcas(gd.ler(x.entrada).nos, {"ELU 1": (66.0,)}))
    x.resultado = {"ok": True, "aproveitamento": 0.5, "assinatura": lgp.assinatura(x.entrada)}
    e.ligacoes_projeto.append(x)
    p4, = _bases(lida, "P4")
    return p, e, x, p4.pecas, next(b for b in e.barras_metalicas if b.funcao == "Contraventamento" and math.dist(b.inicio, p4.ponto) < 0.1)


_FORCAS = lambda y: nb.forcas(gd.ler(y.entrada).nos)  # noqa: E731


def test_a_diagonal_que_muda_num_dos_nos_nao_apaga_a_forca_digitada():
    """A diagonal do P4 passa a subir menos. Atualizar recusa e deixa a ligação como estava; separar, que é o que o aviso pede, deixa os 66 kN nas duas."""
    p, e, x, p4, diagonal = _par_digitado()
    diagonal.fim = (*diagonal.fim[:2], 3.0)
    lida = _leitura(p, e)
    assert il.situacao(e, x, projeto=p).motivo == nb.DIFERENTES
    with pytest.raises(lm.LigacaoInvalida, match="Separe os nós diferentes"):
        lj.reler(lida, x)
    fica, saiu = lj.separar(lida, x, [p4])
    assert _FORCAS(fica) == _FORCAS(saiu) == {"ELU 1": (66.0,)} and not lj.perdeu_a_forca(x, fica) and not lj.perdeu_a_forca(x, saiu)
    assert gd.ler(fica.entrada).nos[0].barras[0].direcao == gd.ler(x.entrada).nos[0].barras[0].direcao
    subida = gd.ler(saiu.entrada).nos[0].barras[0].direcao[2]
    assert subida < gd.ler(fica.entrada).nos[0].barras[0].direcao[2] - 0.05
    assert lj.reler(lida, saiu).entrada == saiu.entrada


def test_o_no_que_perdeu_a_diagonal_sai_sem_a_forca_e_a_lista_diz():
    p, e, x, p4, diagonal = _par_digitado()
    e.barras_metalicas.remove(diagonal)
    lida = _leitura(p, e)
    with pytest.raises(lm.LigacaoInvalida, match="mudou ou saiu"):
        lj.reler(lida, x)
    fica, saiu = lj.separar(lida, x, [p4])
    assert _FORCAS(fica) == {"ELU 1": (66.0,)} and "nos" not in saiu.entrada
    assert lj.perdeu_a_forca(x, saiu) and not lj.perdeu_a_forca(x, fica)


def _duas_diagonais(muda: str, qual: str, para: tuple[float, float]):
    """P2 e P5 juntos, cada um com uma diagonal baixa e uma alta para o mesmo lado; +66 kN digitados na baixa e −11 kN na alta. Depois, a `qual` de `muda` passa a
    chegar de `para` (x em relação ao pilar, z). Devolve as forças de cada pilar por diagonal, lidas depois de separar."""
    p, e = galpao()
    pilares = {q.nome: q for q in e.pilares}
    uma = next(b for b in e.barras_metalicas if b.funcao == "Contraventamento")
    e.barras_metalicas[:] = [b for b in e.barras_metalicas if b.funcao != "Contraventamento"]
    diagonais = {}
    for n in ("P2", "P5"):
        q = pilares[n]
        for k, z in (("baixa", 1.2), ("alta", 7.0)):
            b = copy.deepcopy(uma)
            b.id, b.nome, b.inicio, b.fim = f"{n}-{k}", f"{k}-{n}", (q.x, q.y, 0.0), (q.x + 6.0, q.y, z)
            e.barras_metalicas.append(b)
            diagonais[n, k] = b
    lida = _leitura(p, e)
    x = lj.nova(lida, _bases(lida, "P2", "P5"))
    x.origem, x.nome, x.entrada["casos"] = lgp.DIGITADOS, "LG1", {"ELU 1": [40.0, -50.0, 0.0, 0.0, 0.0, 2.0]}
    nomes = [b.nome for n in gd.ler(x.entrada).nos for b in n.barras]
    assert sorted(nomes) == ["alta-P2", "baixa-P2"]
    nb.guardar(x.entrada, nb.com_forcas(gd.ler(x.entrada).nos, {"ELU 1": tuple({"baixa-P2": 66.0, "alta-P2": -11.0}[n] for n in nomes)}))
    q, (dx, z) = pilares[muda], para
    diagonais[muda, qual].fim = (q.x + dx, q.y, z)
    lida = _leitura(p, e)
    p5, = _bases(lida, "P5")
    feitas = lj.separar(lida, x, [p5.pecas])
    return x, feitas, [{b.nome.split("-")[0]: b.forcas["ELU 1"] for n in gd.ler(y.entrada).nos for b in n.barras} for y in feitas]


@pytest.mark.parametrize("muda", ["P2", "P5"])
@pytest.mark.parametrize("qual, z", [("baixa", 1.2), ("alta", 7.0)])
def test_a_forca_fica_na_sua_diagonal_quando_uma_muda_de_lado(muda, qual, z):
    """A baixa que passa para o outro lado do pilar troca de lugar com a alta na lista das barras; os 66 kN continuam na baixa, e a lista pede a conferência."""
    x, feitas, forcas = _duas_diagonais(muda, qual, (-6.0, z))
    assert forcas == [{"baixa": 66.0, "alta": -11.0}] * 2
    assert not any(lj.perdeu_a_forca(x, y) for y in feitas)
    assert [nb.mudaram_de_direcao(x.entrada, y.entrada) for y in feitas] == [muda == "P2", muda == "P5"]


def test_a_diagonal_que_fica_sem_chapa_leva_so_a_forca_dela():
    """A alta do P5 desce até bater na baixa, e a fabricação não detalha a chapa dela: saem os −11 kN dela, os 66 kN ficam, e a perda parcial aparece."""
    x, (fica, saiu), forcas = _duas_diagonais("P5", "alta", (6.0, 2.0))
    assert forcas == [{"baixa": 66.0, "alta": -11.0}, {"baixa": 66.0}]
    assert lj.perdeu_a_forca(x, saiu) and not lj.perdeu_a_forca(x, fica)


def test_quando_as_duas_diagonais_mudam_a_forca_sai_e_a_lista_diz():
    """Com as duas em outra direção e com outros nomes, não há como saber qual é qual: as forças saem, em vez de irem para a errada."""
    barra = lambda nome, *direcao: lt.BarraNaBase(nome, (0.0, 0.0, 0.0), direcao, (0.0, 0.0, 0.0), (50.0, 50.0))  # noqa: E731
    no = lambda bs: (lt.NoNaBase("", (), 8.0, None, 6.0, bs),)  # noqa: E731
    antes, depois = (barra("a", 0.8, 0.0, 0.6), barra("b", 0.6, 0.0, 0.8)), (barra("c", 0.7, 0.0, 0.714), barra("d", -0.8, 0.0, 0.6))
    assert nb._pares(no(antes), no(depois), a_que_sobra=True) == [None, None]
    assert nb._pares(no(antes), no((antes[1], depois[1])), a_que_sobra=True) == [1, 0]
    assert nb._pares(no(antes), no((antes[1], depois[1]))) == [1, None]
    # nomes: duas que mudaram seguem o nome, menos quando cada uma ficou mais perto da outra; o nome que passou para outra barra não vale
    assert nb._pares(no(antes), no((barra("b", 0.55, 0.0, 0.835), barra("a", 0.85, 0.0, 0.527)))) == [1, 0]
    assert nb._pares(no(antes), no((barra("a", 0.55, 0.0, 0.835), barra("b", 0.85, 0.0, 0.527))), a_que_sobra=True) == [None, None]
    assert nb._pares(no(antes), no((barra("a", 0.6, 0.0, 0.8), barra("b", 0.85, 0.0, 0.527))), a_que_sobra=True) == [None, None]
    assert nb._pares(no(antes), no((barra("a", 0.6, 0.0, 0.8), barra("b", 0.8, 0.0, 0.6)))) == [1, 0]


def _redesenhar(e, x, z_da_baixa):
    """As duas diagonais do pé da ligação `x`, apagadas e lançadas de novo com os nomes trocados, como quando a alta é a primeira a voltar."""
    pe = next(q for q in e.pilares if q.id == x.lugares[0].pecas[0])
    minhas = [b for b in e.barras_metalicas if b.funcao == "Contraventamento" and math.dist(b.inicio[:2], (pe.x, pe.y)) < 0.1]
    um, outro = minhas
    um.nome, outro.nome = outro.nome, um.nome
    for b in minhas:
        b.perfil = "TC 101,60 × 3,00"
        if b.fim[2] < 5.0:
            b.fim = (*b.fim[:2], z_da_baixa)
    return {("baixa" if b.fim[2] < 5.0 else "alta"): b.nome for b in minhas}


@pytest.fixture
def redesenhada():
    p, e = galpao()
    pe = next(q for q in e.pilares if q.nome == "P2")
    uma = next(b for b in e.barras_metalicas if b.funcao == "Contraventamento")
    e.barras_metalicas[:] = [b for b in e.barras_metalicas if b.funcao != "Contraventamento"]
    for k, z in (("B12", 1.2), ("B13", 7.0)):
        b = copy.deepcopy(uma)
        b.id, b.nome, b.inicio, b.fim = k, k, (pe.x, pe.y, 0.0), (pe.x + 6.0, pe.y, z)
        e.barras_metalicas.append(b)
    lida = _leitura(p, e)
    x = lj.nova(lida, _bases(lida, "P2"))
    x.origem, x.nome, x.entrada["casos"] = lgp.DIGITADOS, "LG1", {"ELU 1": [40.0, -50.0, 0.0, 0.0, 0.0, 2.0]}
    nomes = [b.nome for n in gd.ler(x.entrada).nos for b in n.barras]
    nb.guardar(x.entrada, nb.com_forcas(gd.ler(x.entrada).nos, {"ELU 1": tuple({"B12": 66.0, "B13": -11.0}[n] for n in nomes)}))
    return p, e, x


def test_redesenhar_com_os_nomes_trocados_nao_troca_as_forcas(redesenhada):
    """O nome livre volta a ser usado: a baixa era B12 e passa a B13. No mesmo lugar, a força fica com ela, e o pilar continua com a mesma parcela da reação."""
    p, e, x = redesenhada
    antes = lt.montar(gd.ler(x.entrada)).extremos
    nomes = _redesenhar(e, x, 1.2)
    assert nomes == {"baixa": "B13", "alta": "B12"}
    y = lj.reler(_leitura(p, e), x)
    assert {b.nome: b.forcas["ELU 1"] for n in gd.ler(y.entrada).nos for b in n.barras} == {"B13": 66.0, "B12": -11.0}
    assert not nb.mudaram_de_direcao(x.entrada, y.entrada)
    for a, b in zip(antes, lt.montar(gd.ler(y.entrada)).extremos):
        assert b.esforcos["ELU 1"] == pytest.approx(a.esforcos["ELU 1"], abs=0.5)


@pytest.mark.parametrize("z", [0.8, 1.6])
def test_redesenhar_com_os_nomes_trocados_e_outra_inclinacao_recusa(redesenhada, z):
    """Nome e direção se contradizem: atualizar recusa, em vez de adivinhar de quem é a força."""
    p, e, x = redesenhada
    _redesenhar(e, x, z)
    with pytest.raises(lm.LigacaoInvalida, match="mudou ou saiu"):
        lj.reler(_leitura(p, e), x)


def test_a_diagonal_que_so_muda_de_inclinacao_leva_a_forca(redesenhada):
    p, e, x = redesenhada
    e.barras_metalicas[-2].fim = (*e.barras_metalicas[-2].fim[:2], 1.6)
    y = lj.reler(_leitura(p, e), x)
    assert {b.nome: b.forcas["ELU 1"] for n in gd.ler(y.entrada).nos for b in n.barras} == {"B12": 66.0, "B13": -11.0}
    assert nb.mudaram_de_direcao(x.entrada, y.entrada)


def test_ajustar_recusa_quando_a_forca_da_diagonal_se_perderia(redesenhada, monkeypatch):
    """Ajustar logo depois de redesenhar, sem atualizar antes: sem par certo para a força, nada se calcula. No mesmo lugar, a conta segue com as forças certas."""
    p, e, x = redesenhada
    vistos = []

    def motor(q, *_a, **_k):
        vistos.append({b.nome: b.forcas["ELU 1"] for n in q.nos for b in n.barras})
        return aj.Ajuste(q, None, True)
    monkeypatch.setattr(lj.aj, "ajustar", motor)
    monkeypatch.setattr(lj, "resumo", lambda *_a: {})
    _redesenhar(e, x, 1.6)
    with pytest.raises(lm.LigacaoInvalida, match="Atualize os esforços antes"):
        lj.ajustar(x, leitura=_leitura(p, e))
    assert not vistos
    baixa = next(b for b in e.barras_metalicas if b.funcao == "Contraventamento" and b.fim[2] < 5.0)
    baixa.fim = (*baixa.fim[:2], 1.2)
    y, a = lj.ajustar(x, leitura=_leitura(p, e))
    assert a.ok and vistos[-1] == {"B13": 66.0, "B12": -11.0}
    assert {b.nome: b.forcas["ELU 1"] for n in gd.ler(y.entrada).nos for b in n.barras} == vistos[-1]


def test_a_diagonal_nova_com_o_nome_da_antiga_nao_leva_a_forca_dela(redesenhada):
    """Só a B12 baixa, com 66 kN; apagada, a alta nova é que se chama B12, e a baixa nova, em outra inclinação, B13."""
    p, e, x = redesenhada
    baixa, alta = e.barras_metalicas[-2:]
    e.barras_metalicas.remove(alta)
    x = lj.nova(_leitura(p, e), _bases(_leitura(p, e), "P2"))
    x.origem, x.nome, x.entrada["casos"] = lgp.DIGITADOS, "LG1", {"ELU 1": [40.0, -50.0, 0.0, 0.0, 0.0, 2.0]}
    nb.guardar(x.entrada, nb.com_forcas(gd.ler(x.entrada).nos, {"ELU 1": (66.0,)}))
    alta.nome, baixa.nome, baixa.fim = "B12", "B13", (*baixa.fim[:2], 1.6)
    e.barras_metalicas.append(alta)
    with pytest.raises(lm.LigacaoInvalida, match="do pé mudou ou saiu"):
        lj.reler(_leitura(p, e), x)


def test_renomear_a_diagonal_troca_o_nome_e_o_resultado_continua_valendo(redesenhada):
    p, e, x = redesenhada
    x.resultado = {"ok": True, "aproveitamento": 0.5, "assinatura": lgp.assinatura(x.entrada)}
    baixa, alta = e.barras_metalicas[-2:]
    baixa.nome, alta.nome = "B13", "B12"
    y = lj.reler(_leitura(p, e), x)
    assert {b.nome: b.forcas["ELU 1"] for n in gd.ler(y.entrada).nos for b in n.barras} == {"B13": 66.0, "B12": -11.0}
    assert lgp.assinatura(y.entrada) == x.resultado["assinatura"]
    trocadas = nb.com_forcas(gd.ler(y.entrada).nos, {"ELU 1": (-11.0, 66.0)})
    outra = copy.deepcopy(y.entrada)
    nb.guardar(outra, trocadas)
    assert lgp.assinatura(outra) != x.resultado["assinatura"]


def test_a_chapa_que_cresce_sobre_a_placa_muda_a_conta():
    """A placa que passa de 200 para 260 leva a ponta fina da chapa mais longe: a solda na placa muda, embora o contorno mal se afaste.
    O limite passa a 130 − 10 = 120 mm do eixo, e a chapa vai de 5 em 5 mm a partir da alma (MET.22b11): 3,8 + 115 = 118,8."""
    p, e = galpao()
    lida = _leitura(p, e)
    x, = _bases(lida, "P1")
    q = gd.ler(lj.nova(lida, [x]).entrada)
    maior, _ids = nb.do_lugar(p, e, x, replace(q, placa_y=q.placa_y + 60.0))
    assert max(abs(v[1]) for v in maior[0].contorno if v[2] == 0) == pytest.approx(118.8, abs=0.1)
    assert not nb.iguais(q.nos, maior)


# --- o chumbador no plano da chapa ----------------------------------------------------------------------------------------
@pytest.mark.parametrize("quantos, pe", [("6", 73.8), ("8", 98.8)])
def test_com_chumbador_no_plano_a_chapa_desce_ate_a_placa_ao_lado_dele(quantos, pe):
    """Topo da placa a 75 mm e ponta do chumbador de 1" a 9,5 + 3·25,4 + 20 = 105,7 acima dela: com mais 5 mm, o que passa por cima dele não desce de 185,7. O pé, entre o
    pilar e a arruela de 80, para a 56,6 + 5 = 61,6 do eixo do chumbador, a 140 do pilar. Com seis, 78,4: 3,8 + 70 = 73,8. Com oito, os do meio estão a 53,3 do plano da
    chapa de 9,5: √(61,6² − 48,6²) = 37,8, 102,2 e 3,8 + 95 = 98,8."""
    p, e = galpao()
    chave = "metalicas_detalhe_chumbadores"
    p.criterios[:] = [c for c in p.criterios if c.chave != chave] + [Criterio(chave, quantos, "edifício", e.id)]
    t = fb.nos_da_fabricacao(e, p.criterios)
    assert not t.sem_no
    pilares = {q.id: q for q in e.pilares}
    do_pe = [(f, no, f.chapas[no.chave]) for f in t.contraventamentos for no in f.nos if no.apoios[0][0] in pilares and f.chapas[no.chave].origem[2] < 1.0]
    assert len(do_pe) == 4
    for f, no, c in do_pe:
        assert [q[0] for q in no.apoios] == [no.apoios[0][0], gl.NA_BASE]
        for _i, a, _b, n in f.cortes:
            assert 1000 * (a[2] - RAIO / 1000 * math.hypot(n[0], n[1])) >= 185.7 + 14.9
        pontos = [(1000 * abs(q[0] - pilares[no.apoios[0][0]].x), 1000 * q[2]) for q in (c.ponto(*v) for v in c.contorno)]
        assert [x for x, z in pontos if abs(z - 75.0) < 0.1] == pytest.approx([pe, 3.8], abs=0.1)
        assert min(z for x, z in pontos if x > pe + 29.0) >= 185.7


def test_a_chapa_recortada_aguenta_a_forca_minima():
    """A borda de baixo passa a 189,2 mm e o eixo da barra bem abaixo: a chapa acima do recorte leva a normal e o momento da excentricidade. Ela cresce no pilar até aguentar os
    45 kN da 6.1.5.2, e com 5 mm a menos não aguentava. As duas soldas passam com folga."""
    from estructo.aco import verificacao_chapas_de_no as vc
    from estructo.aco import verificacao_edificio as ve
    from estructo.execucao_global import portico_para_consulta
    p, e = galpao()
    chave = "metalicas_detalhe_chumbadores"
    p.criterios[:] = [c for c in p.criterios if c.chave != chave] + [Criterio(chave, "6", "edifício", e.id)]
    pecas = [x for x in vc.verificar(ve.Verificador(p, e, portico_para_consulta(p, e, "t")), p, e)[0] if "chapa de base" in x.nome]
    assert len(pecas) == 4
    for x in pecas:
        usos = {a.nome: a.aproveitamento for a in x.verificacoes}
        assert 0.90 < usos["Chapa no recorte do chumbador"] <= 1.0
        assert usos["Solda da chapa nos perfis"] < 0.5 and usos["Chapa junto da solda nos perfis"] < 0.5


def _prismas(e):
    from estructo.geometria.pecas_de_aco import prismas
    return prismas(e)


def _com_seis(placa_y: float, afasta: float):
    p, e = galpao()
    lida = _leitura(p, e)
    x, = _bases(lida, "P1")
    q = replace(gd.ler(lj.nova(lida, [x]).entrada), placa_y=placa_y,
                furos=lt.Furacao(25.4, "ASTM A36", posicoes=[(i * 210.0, j * afasta) for i in (-1, 1) for j in (-1, 1)] + [(0.0, -afasta), (0.0, afasta)]))
    return q, nb.do_lugar(p, e, x, q)[0]


def test_a_base_com_chumbador_no_plano_leva_a_chapa_recortada():
    """Chumbador do meio a 130 mm: o pé para em 130 − 61,6 = 68,4, isto é, 3,8 + 60 = 63,8. A barra puxa 66 kN e o pilar leva o resto, com a soma igual à reação: a barra
    sobe 66·0,515 = 34,0 kN e empurra 66·0,857 = 56,6 kN de lado. As duas soldas aparecem na conta, a da placa com os 60 mm do pé."""
    q, nos = _com_seis(340.0, 130.0)
    no, = nos
    assert max(abs(v[1]) for v in no.contorno if v[2] == 0) == pytest.approx(63.8, abs=0.1)
    q = replace(q, nos=nb.com_forcas(nos, {"ELU": (66.0,)}), casos={"ELU": (34.0, 56.6, 0.0, 0.0, 0.0, 0.0)})
    g = lt.montar(q)
    assert {round(1000 * math.dist(s.a, s.b)) for s in g.soldas if s.nome.startswith(f"{lt.NO_DO_PE} na placa")} == {60}
    barra, pilar = g.extremos
    assert barra.esforcos["ELU"][0] == 66.0 and pilar.esforcos["ELU"][:3] == pytest.approx((0.0, 0.0, 0.0), abs=0.05)
    r = lm.calcular(g, rigidez=False)
    assert r.casos[0].fator == 1.0
    assert {f"{lt.NO_DO_PE} {onde}, {lado}" for onde in ("na placa", "no pilar") for lado in ("frente", "trás")} <= {v.elemento for v in r.verificacoes}


def test_sem_lugar_para_o_pe_a_conta_da_base_nao_muda():
    """Chumbador do meio a 100 mm: 100 − 61,6 − 3,8 = 34,6, menos que o pé mínimo de 40. A chapa fica só no pilar e entrega a força a ele, com a reação inteira nele."""
    assert _com_seis(300.0, 100.0)[1] == ()


# --- o desenho em 3D ----------------------------------------------------------------------------------------------------
def _corpos_da_vista(q, u=None, escala=0.0):
    pytest.importorskip("PySide6")
    from estructo_ui.janelas import vista_ligacao as vl
    g = lt.montar(q)
    _, _, malha, peca = lm.malhar(g)
    d = None if u is None else u(malha.nos)
    return vl, g, vl.corpos(g, malha.nos, malha.quads, peca, d, escala)


def _de_frente(c) -> float:
    """m²: a soma das faces do corpo viradas para um dos lados da chapa, que fica no plano x = 0."""
    q = c.p[c.faces]
    n = (np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]) + np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 0])) / 2
    return float(np.clip(n[:, 0], 0.0, None).sum())


@pytest.mark.parametrize("quantas", [1, 2])
def test_o_3d_mostra_a_chapa_inteira_e_a_ponta_do_tubo(redesenhada, quantas):
    """A área de frente soma a do contorno de fábrica (fórmula do agrimensor), sem linha no meio; o tubo de 88,9 começa onde a ligação começa e segue a diagonal."""
    p, e, x = redesenhada
    if quantas == 1:
        e.barras_metalicas.pop()
        x = lj.nova(_leitura(p, e), _bases(_leitura(p, e), "P2"))
    q = gd.ler(x.entrada)
    vl, g, corpos = _corpos_da_vista(q)
    no, = q.nos
    y, z = (np.array([v[k] for v in no.contorno]) / 1000 for k in (1, 2))
    area = abs(float((y * np.roll(z, -1) - z * np.roll(y, -1)).sum())) / 2
    da_chapa = [c for c in corpos if c.nome.startswith(no.nome) and c.grupo == vl.CHAPAS]
    assert sum(map(_de_frente, da_chapa)) == pytest.approx(area, rel=1e-3)
    lados = [(a, b) for a, b in zip(np.column_stack([y, z + q.t_chapa / 1000]), np.roll(np.column_stack([y, z + q.t_chapa / 1000]), -1, axis=0))]
    for c in da_chapa:
        for r in c.p[c.linhas].mean(axis=1)[:, 1:]:
            assert min(np.linalg.norm(r - a - np.clip((r - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1) * (b - a)) for a, b in lados) < 3e-4
    tubos = {c.nome: c for c in corpos if c.grupo == vl.PERFIS and c.nome in g.presas}
    assert len(tubos) == quantas == len(no.barras)
    for b in no.barras:
        r = tubos[b.nome].p - np.array(b.inicio) / 1000 - [0.0, 0.0, q.t_chapa / 1000]
        s = r @ np.array(b.direcao)
        assert s.min() == pytest.approx(0.0, abs=1e-3) and s.max() == pytest.approx(b.vista.presa / 1000 + vl.ALEM_DA_LIGACAO, abs=1e-3)
        raio = np.linalg.norm(r - s[:, None] * np.array(b.direcao), axis=1)
        assert raio.max() == pytest.approx(0.04445, abs=1e-3) and raio.min() == pytest.approx(0.04145, abs=1e-3)


def test_na_deformada_a_ponta_acompanha_a_chapa(redesenhada):
    """Um movimento de corpo rígido da malha toda leva a chapa e o tubo junto: 2 mm para o lado e 0,001 rad em torno de z."""
    _p, _e, x = redesenhada
    q = gd.ler(x.entrada)

    def u(nos):
        giro = np.array([0.0, 0.0, 0.001])
        return np.column_stack([[0.002, 0.0, 0.0] + np.cross(giro, nos), np.tile(giro, (len(nos), 1))])
    vl, g, antes = _corpos_da_vista(q)
    _vl, _g, depois = _corpos_da_vista(q, u, 1.0)
    vistos = 0
    for a, b in zip(antes, depois):
        if a.nome in g.presas or a.nome.startswith(q.nos[0].nome) and a.grupo == vl.CHAPAS:
            assert b.p == pytest.approx(a.p + [0.002, 0.0, 0.0] + np.cross([0.0, 0.0, 0.001], a.p), abs=2e-6)
            vistos += 1
    assert vistos == 5


def test_o_desenho_da_ponta_nao_entra_na_conta(redesenhada):
    p, e, x = redesenhada
    q = gd.ler(x.entrada)
    assert gd.guardar(q, 100.0, 5.0)["nos"] == x.entrada["nos"] and q.nos[0].barras[0].vista.perfil == "TC 88,90 × 3,00"
    sem = replace(q, nos=tuple(replace(n, barras=tuple(replace(b, vista=None) for b in n.barras)) for n in q.nos))
    outra = copy.deepcopy(x.entrada)
    nb.guardar(outra, sem.nos)
    assert "vista" not in outra["nos"][0]["barras"][0] and lgp.assinatura(outra) == lgp.assinatura(x.entrada)
    a, b = lt.montar(q), lt.montar(sem)
    assert [k.nome for k in a.pecas] == [k.nome for k in b.pecas] and all(np.array_equal(r, s) for k, m in zip(a.pecas, b.pecas) for r, s in zip(k.poligonos, m.poligonos))
    vl, g, corpos = _corpos_da_vista(sem)                    # sem o perfil, a chapa sai inteira do mesmo jeito
    assert not any(c.grupo == vl.PERFIS and c.nome in g.presas for c in corpos)
    assert nb.guardar(outra, q.nos) is None and lj.reler(_leitura(p, e), replace(x, entrada=outra)).entrada["nos"] == x.entrada["nos"]


def test_a_forca_do_chumbador_nao_vai_para_a_barra_de_mesmo_nome(redesenhada):
    """Chumbadores e barras metálicas são numerados de B1 em diante: a etiqueta fica só junto do chumbador."""
    _p, _e, x = redesenhada
    q = gd.ler(x.entrada)
    no, = q.nos
    q = replace(q, nos=(replace(no, barras=tuple(replace(b, nome=f"B{k + 1}") for k, b in enumerate(no.barras))),))
    vl, _g, corpos = _corpos_da_vista(q)
    assert {(vl.PERFIS, "B1"), (vl.CHUMBADORES, "B1")} <= {(c.grupo, c.nome) for c in corpos}
    assert [(c.grupo, c.nome) for c in vl.com_etiqueta(corpos, {"B1": "x", "B2": "y"})] == [(vl.CHUMBADORES, "B1"), (vl.CHUMBADORES, "B2")]


def test_a_ponta_da_barra_fica_fora_da_conta_e_o_chumbador_diz_que_e_um(redesenhada, monkeypatch):
    """MET.20za: a barra só aparece no desenho. Não leva a cor de «até 60 %», que é da peça verificada, e a legenda diz o que é a cor dela."""
    _p, _e, x = redesenhada
    q = gd.ler(x.entrada)
    no, = q.nos
    vl, _g, corpos = _corpos_da_vista(replace(q, nos=(replace(no, barras=tuple(replace(b, nome=f"B{k + 1}") for k, b in enumerate(no.barras))),)))
    uso = {(c.grupo, c.nome): 0.0 for c in corpos if (c.grupo, c.nome) not in ((vl.PERFIS, "B1"), (vl.PERFIS, "B2"), (vl.CONCRETO, "Argamassa"))}
    cores = {(c.grupo, c.nome): vl.cor_da_peca(c, uso) for c in corpos}
    assert {k for k, cor in cores.items() if cor == vl.FORA_DA_CONTA} == {(vl.PERFIS, "B1"), (vl.PERFIS, "B2")}
    assert vl.FORA_DA_CONTA not in {cor for _, cor, _ in vl.FAIXAS_USO} and cores[vl.CHUMBADORES, "B1"] == vl.cor_do_uso(0.0)
    textos = []
    monkeypatch.setattr(vl.cena, "com_textos", lambda pontos, t, com=vl.cena.com_textos: textos.extend(t) or com(pontos, t))
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    v = vl.VistaLigacao()
    try:
        v.mostrar(corpos, uso)
        legenda = [a.GetInput() for a in v._legenda_atores if hasattr(a, "GetInput")]  # noqa: SLF001
        assert "fora da conta" in legenda
        v.mostrar([c for c in corpos if (c.grupo, c.nome) in uso], uso)
        assert "fora da conta" not in [a.GetInput() for a in v._legenda_atores if hasattr(a, "GetInput")]  # noqa: SLF001
        v.mostrar(corpos, uso)
        v.escrever({"B1": "B1: 10 kN"})
        assert textos == [" Chumbador B1: 10 kN "]
    finally:
        v.close()


# --- a tela -------------------------------------------------------------------------------------------------------------
def test_a_calculadora_vinculada_mostra_e_guarda_a_chapa_de_no(qtbot):
    pytest.importorskip("PySide6")
    from estructo_ui.janela_principal import JanelaPrincipal
    p, e = galpao()
    j = JanelaPrincipal()
    qtbot.addWidget(j)                                        # viva, o filtro do Esc dela engole a tecla nos testes seguintes
    j.definir_projeto(p)
    lida = j.ligacoes.leitura(com_esforcos=False)
    x = lj.nova(lida, _bases(lida, "P1", "P4"))
    x.entrada["casos"], x.origem = {"ELU 1": [60.0, 0.0, -20.0, 0.0, 25.0, 0.0]}, lgp.DIGITADOS
    j.ligacoes.guardar(x)
    v = j.ligacoes.abrir(x.id)
    try:
        assert "com a chapa de nó de B12" in v.calc.faixa.texto.text()
        assert v.entrada()["nos"] == x.entrada["nos"]
        # a força da diagonal fica na linha do caso: não troca com o nome, sai com a linha, e a linha nova começa em zero
        c = v.calc
        escreve = lambda i, j, t: c.casos.item(i, j).setText(t)  # noqa: E731
        forcas = lambda: nb.forcas(gd.ler(v.entrada()).nos)  # noqa: E731
        assert c.casos.columnCount() == 8 and c.casos.horizontalHeaderItem(7).text().startswith("N B12")
        fator = 1.0 if c.u_f == "kN" else un.para_interna(1.0, "forca", c.u_f)
        escreve(0, 7, "5")
        assert forcas() == {"ELU 1": (pytest.approx(5 * fator),)} and v.mudada
        assert v.guardar() and v.x.origem == lgp.DIGITADOS and nb.forcas(gd.ler(v.x.entrada).nos) == {"ELU 1": (pytest.approx(5 * fator),)}
        c.acrescentar_caso()
        escreve(1, 7, "-3")
        escreve(0, 0, "Vento")
        escreve(1, 0, "ELU 1")
        assert forcas() == {"Vento": (pytest.approx(5 * fator),), "ELU 1": (pytest.approx(-3 * fator),)}
        c.casos.setCurrentCell(1, 0)
        c.tirar_caso()
        c.acrescentar_caso()
        assert forcas() == {"Vento": (pytest.approx(5 * fator),), "ELU 2": (0.0,)}
        assert v.entrada()["casos"]["Vento"] == x.entrada["casos"]["ELU 1"]
        # a força que muda no projeto entra na tela aberta
        assert v.guardar()
        y = copy.deepcopy(j.ligacoes.ligacao(x.id))
        nb.guardar(y.entrada, nb.com_forcas(gd.ler(y.entrada).nos, {"Vento": (77.0,), "ELU 2": (0.0,)}))
        c.t_chapa.setValue(c.t_chapa.value() + 3)
        j.ligacoes.guardar(y)
        v.modelo_mudou()
        assert forcas()["Vento"] == (77.0,)
        # a diagonal renomeada no modelo muda o título da coluna, sem perder a edição nem virar mudança por guardar
        assert v.guardar()
        pe = j.ligacoes.leitura(com_esforcos=False).por_pecas()[tuple(v.x.lugares[0].pecas)]
        minha = next(b for b in j.ligacoes.edificio.barras_metalicas if b.funcao == "Contraventamento" and math.dist(b.inicio, pe.ponto) < 0.1)
        velho, minha.nome = minha.nome, "B99"
        v.modelo_mudou()
        assert c.casos.horizontalHeaderItem(7).text().startswith("N B99") and not v.mudada and forcas()["Vento"] == (77.0,)
        assert "N B99" in c.nota_esforcos.text() and velho not in c.nota_esforcos.text()
        # renomear enquanto a conta corre não descarta o resultado
        v._vai_calcular()  # noqa: SLF001
        minha.nome = "B98"
        v.modelo_mudou()
        guardou = []
        v._gravar, gravar = lambda *q: guardou.append(q), v._gravar  # noqa: SLF001
        resumo, lj.resumo = lj.resumo, lambda *_a: {}
        try:
            v._calculada(None)  # noqa: SLF001
        finally:
            lj.resumo, v._gravar = resumo, gravar  # noqa: SLF001
        assert guardou and not v.mensagem
        minha.nome = velho
        v.modelo_mudou()
        # na lista, atualizar todas não apaga a força quando a diagonal de um dos nós saiu, e separar avisa a que ficou sem ela
        from estructo_ui.janelas.ligacoes_do_projeto import PAPEL, JanelaLigacoesDoProjeto
        v.guardar()
        ed = j.ligacoes.edificio
        p4, = _bases(j.ligacoes.leitura(com_esforcos=False), "P4")
        ed.barras_metalicas.remove(next(b for b in ed.barras_metalicas if b.funcao == "Contraventamento" and math.dist(b.inicio, p4.ponto) < 0.1))
        lida = j.ligacoes.leitura(com_esforcos=False)
        w, avisos = JanelaLigacoesDoProjeto(j.ligacoes), []
        j.ligacoes.leitura = lambda *_a, **_k: replace(lida, esforcos=object())
        j.ligacoes.avisou.connect(avisos.append)
        w.arvore.clearSelection()
        assert not w.atualizar_esforcos() and "Separe os nós diferentes" in avisos[-1]
        assert nb.forcas(gd.ler(j.ligacoes.ligacao(x.id).entrada).nos)["Vento"] == (77.0,)
        pais = [w.arvore.topLevelItem(k) for k in range(w.arvore.topLevelItemCount())]
        next(i for q in pais for i in map(q.child, range(q.childCount())) if tuple(i.data(0, PAPEL)) == p4.pecas).setSelected(True)
        assert w.separar() and "a força digitada nele saiu" in avisos[-1]
        w.close()
    finally:
        j.ligacoes.fechar()


@pytest.mark.parametrize("origem", [lgp.DIGITADOS, lgp.DO_PORTICO])
def test_a_calculadora_abre_depois_de_renomear_ou_inclinar_a_diagonal(redesenhada, monkeypatch, origem, qtbot):
    """Renomeada com a janela fechada, abre com o nome novo e fecha sem perguntar. Inclinada, «Ajustar» leva a força digitada e pede a conferência."""
    pytest.importorskip("PySide6")
    from estructo_ui.janela_principal import JanelaPrincipal
    p, e, x = redesenhada
    x.origem = origem
    j = JanelaPrincipal()
    qtbot.addWidget(j)                                        # viva, o filtro do Esc dela engole a tecla nos testes seguintes
    j.definir_projeto(p)
    j.ligacoes.guardar(x)
    baixa = next(b for b in j.ligacoes.edificio.barras_metalicas if b.nome == "B12")
    baixa.nome = "DX1"
    v = j.ligacoes.abrir(x.id)
    try:
        titulos = {v.calc.casos.horizontalHeaderItem(k).text().split("\n")[0] for k in (7, 8)}
        assert titulos == {"N DX1", "N B13"} and not v.mudada and v.pode_fechar()
        baixa.nome, baixa.fim = "B12", (*baixa.fim[:2], 1.6)
        monkeypatch.setattr(lj.aj, "ajustar", lambda q, *_a, **_k: aj.Ajuste(q, None, True))
        monkeypatch.setattr(lj, "resumo", lambda entrada, _r: {"ok": True, "aproveitamento": 0.5, "governa": "", "caso": "", "assinatura": lgp.assinatura(entrada)})
        from estructo_ui.janelas import em_segundo_plano
        monkeypatch.setattr(em_segundo_plano, "executar", lambda conta, *_a, **_k: conta(type("Aviso", (), {"__call__": lambda *_a: None, "cancelar": lambda _s: False})()))
        avisos = []
        j.ligacoes.avisou.connect(avisos.append)
        passou = j.ligacoes.ajustar([x.id])
        if origem == lgp.DO_PORTICO:
            assert not any("chega em outra direção" in a for a in avisos)
        else:
            assert passou == 1
            assert "chega em outra direção" in avisos[-1]
            depois = {b.nome: b.forcas["ELU 1"] for n in gd.ler(j.ligacoes.ligacao(x.id).entrada).nos for b in n.barras}
            assert depois == {"B12": 66.0, "B13": -11.0}
    finally:
        j.ligacoes.fechar()
