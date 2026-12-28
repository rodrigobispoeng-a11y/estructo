"""MET.29w: o nó de treliça em que o banzo de duas peças acaba, na cumeeira ou onde ele muda de inclinação (D-4460).

Contas à mão, em mm e kN, com o catálogo: L 3" × 1/4" tem aba de 76,2 e centro de gravidade a 21,4 da quina; as duas águas a 10 % fazem 5,71° com a horizontal,
e a outra metade do banzo, 90 − 2 · 5,71 = 78,58° com a perpendicular à primeira.
"""
from __future__ import annotations

import copy
import math

import numpy as np
import pytest
from shapely.geometry import MultiPoint, Polygon
from test_ligacoes_do_projeto_met29 import importar, macro
from test_no_de_trelica_duas_pecas_met29j import BANZO, conferir, leitura, tesoura
from test_no_de_trelica_no_3d_met29h import aprovada, trocar

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacao_metalica_desenho as de
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import ligacoes_modelo as lgm

L3, L2, TC, U6 = 'L 3" × 1/4"', 'L 2" × 3/16"', "TC 48,30 × 3,00", 'U 6" × 12,20'
AGUA = math.degrees(math.atan(0.10))
CUMEEIRA = 90 - 2 * AGUA                                    # 78,58°


def no(casos, outra: float = CUMEEIRA, alma=(-AGUA,), perfil: str = L3, da_alma: str = L2, **muda) -> lt.Parametros:
    """B1 é a metade presa, B2 a outra, e D1, D2... as barras da alma."""
    peca = lambda nome, qual: gd.barra(nome, qual, "ASTM A36")  # noqa: E731
    barras = [lt.Diagonal(peca("B2", perfil), outra), *(lt.Diagonal(peca(f"D{k}", da_alma), a, pecas=1 if da_alma[0] == "T" else 2) for k, a in enumerate(alma, 1))]
    p = lt.sugerir(lt.TRELICA, None, peca("B1", perfil), diagonais=barras, banzo_acaba=True)
    p.no_x, p.t_chapa, p.casos = 500 * p.pilar.secao.h, 8.0, {"ELU": casos}               # as linhas lançadas passam no meio da altura
    for k, v in muda.items():
        setattr(p, k, v)
    return p


def nos_parafusos(r: lm.Resultado, barra: str) -> list[float]:
    """kN em cada parafuso da barra, os dois planos de corte juntos, do nó para fora."""
    g = r.ligacao
    u = next(e.eixos[0] for e in g.extremos if e.barra == barra)
    dela = sorted((b for b in g.parafusos if any(g.peca(k).barra == barra for k in b.pecas)), key=lambda b: float(u @ b.centro))
    return [2 * r.casos[0].parafusos[b.nome].corte for b in dela]


# --- a conta ------------------------------------------------------------------------------------------------------------
def test_a_forca_do_banzo_passa_inteira_pela_chapa():
    """100 kN de compressão nas duas metades. No montante, na bissetriz: 2 · 100 · sen 5,71° = 19,9 kN de tração.

    B2, elástico: 100/3 = 33,3 kN por parafuso e, com a linha dos furos a 40 − 21,4 = 18,6 mm do eixo, M = 1,86 kN·m, que os parafusos das pontas, a 80 mm um do
    outro, levam com 1,86/0,08 = 23,2 kN: √(33,3² + 23,2²) = 40,6 kN neles e 33,3 no do meio.
    """
    p = no((-100.0, 2 * 100 * math.sin(math.radians(AGUA))))
    assert p.n_banzo == p.diagonais[0].n == 3 and p.entre_furos == 40.0 and p.gabarito_banzo == p.diagonais[0].gabarito == 40.0
    r = lm.calcular(lt.montar(p), rigidez=False)
    assert r.ok
    assert nos_parafusos(r, "B2") == pytest.approx([40.6, 33.3, 40.6], rel=0.04)
    # a metade presa leva o mesmo por equilíbrio: 100 · cos 11,42° + 19,9 · sen 5,71° = 100 kN
    assert nos_parafusos(r, "B1") == pytest.approx(nos_parafusos(r, "B2"), rel=0.04)
    # D1, L 2" com o eixo a 14,5 da quina e os furos a 30: 19,9/2 = 9,95 e 19,9 · 0,0155/0,04 = 7,7, juntos 12,6
    assert nos_parafusos(r, "D1") == pytest.approx([12.6, 12.6], rel=0.04)


@pytest.mark.parametrize("v, m, fora, meio", ((0.0, 1.0, 12.5, 0.0), (0.0, -1.0, 12.5, 0.0)))
def test_momento_na_outra_metade(v, m, fora, meio):
    """Só M = 1 kN·m: 1/0,08 = 12,5 kN em cada parafuso da ponta e nada no do meio. Positivo, ele gira a ponta livre para o lado da alma, porque traciona as costas."""
    r = lm.calcular(lt.montar(no((0.0, 0.0, v, m))), rigidez=False)
    e = next(x for x in r.ligacao.extremos if x.barra == "B2")
    assert np.sign(e.eixos[1] @ np.cross(e.eixos[0], (1.0, 0.0, 0.0))) == 1                    # +My leva a ponta para +X, que é o lado da alma
    a, b, c = nos_parafusos(r, "B2")
    assert (a, c) == pytest.approx((fora, fora), rel=0.05) and b == pytest.approx(meio, abs=0.6)


def test_cortante_na_outra_metade():
    """V = 6 kN na ponta livre da barra, a L do parafuso do meio: 6/3 = 2 em cada um, e 6 L/0,08 a mais ou a menos nos das pontas."""
    r = lm.calcular(lt.montar(no((0.0, 0.0, 6.0, 0.0))), rigidez=False)
    g = r.ligacao
    e = next(x for x in g.extremos if x.barra == "B2")
    u = e.eixos[0]
    meio = np.mean([b.centro for b in g.parafusos if any(g.peca(k).barra == "B2" for k in b.pecas)], axis=0)
    braco = float((np.asarray(e.aplicacao) - meio) @ u)
    a, b, c = nos_parafusos(r, "B2")
    assert b == pytest.approx(2.0, rel=0.15)
    assert sorted((a, c)) == pytest.approx(sorted(abs(2.0 + s * 6.0 * braco / 0.08) for s in (-1, 1)), rel=0.08)


@pytest.mark.parametrize("dados", ({}, {"alma": (40.0, -AGUA, -40.0 - 2 * AGUA)}, {"perfil": U6}, {"outra": 180 - CUMEEIRA, "alma": (AGUA,)}, {"outra": 90.0, "alma": (0.0,)}))
def test_chapa_simetrica_entre_as_duas_metades(dados):
    """No nó simétrico, com tubos na alma, a chapa também é, em múltiplos de 5 mm pela bissetriz, não passa das costas do banzo, e as metades param no mesmo lugar com a folga entre elas."""
    n = 2 + len(dados.get("alma", (0,)))
    p = no((0.0,) * (n + 1), da_alma=TC, **dados)
    cantos = np.array(lt.cantos_da_chapa(p))
    assert Polygon(cantos).symmetric_difference(Polygon(cantos * (1, -1))).area < 1.0
    trazidos = cantos - (cantos[:, 0].min(), 0.0)
    assert np.abs(trazidos / 5 - np.round(trazidos / 5)).max() < 0.02
    g = lt.montar(p)
    meio = [np.concatenate([q for x in g.pecas if x.barra == b for q in x.poligonos]) for b in ("B1", "B2")]
    a = math.radians(p.diagonais[0].angulo)
    face = lt._costas_do_banzo(p.pilar.secao)[1]  # noqa: SLF001
    ponto = np.array([face - p.no_x / 1000, 0.0, 0.0])
    inicio = [min((q - ponto) @ u) for q, u in zip(meio, (np.array([0, 0, -1.0]), np.array([math.cos(a), 0, math.sin(a)])))]
    assert inicio[0] == pytest.approx(inicio[1], abs=1e-6)
    vistas = [MultiPoint(q[:, [0, 2]]).convex_hull for q in meio]
    assert vistas[0].distance(vistas[1]) >= p.folga / 1000 - 1e-6
    # as costas, a meia altura da linha lançada: a chapa fica para dentro da reta das duas na cumeeira e, onde o banzo desce no meio, para dentro da de uma delas
    chapa = 1000 * (g.peca(lt.CHAPA_DE_NO).poligonos[0] - ponto)
    passa = np.array([chapa @ fora - 1000 * p.pilar.secao.h / 2 for fora in (np.array([-1.0, 0, 0]), np.array([-math.sin(a), 0, math.cos(a)]))])
    assert (passa.max(axis=0) if a <= math.pi / 2 else passa.min(axis=0)).max() <= 0.05


@pytest.mark.parametrize("muda, motivo", (
    ({"outra": 40.0, "alma": (-45.0,)}, "ângulo|45"), ({"n_banzo": 1}, "pelo menos dois parafusos"), ({"da_alma": TC, "alma": (-AGUA,), "cobre": 10.0}, "comprimento soldado")))
def test_recusas(muda, motivo):
    with pytest.raises(lm.LigacaoInvalida, match=motivo):
        lt.montar(no((0.0,) * 4, **muda))


def test_a_outra_metade_tem_o_perfil_do_banzo():
    p = no((0.0,) * 4)
    p.diagonais[0].barra.secao = gd.barra("B2", L2, "ASTM A36").secao
    with pytest.raises(lm.LigacaoInvalida):
        lt.montar(p)


# --- guardar ------------------------------------------------------------------------------------------------------------
def test_ligacao_guardada_antes_nao_muda():
    """O campo novo só vai para o arquivo quando vale: a assinatura das ligações já calculadas é a mesma."""
    p = no((0.0,) * 4)
    d = gd.guardar(p)
    assert d["banzo_acaba"] is True and gd.ler(d).banzo_acaba and gd.guardar(gd.ler(d)) == d
    peca = gd.barra("Banzo", L3, "ASTM A36")
    segue = lt.sugerir(lt.TRELICA, None, peca, diagonais=[lt.Diagonal(gd.barra("D1", L2, "ASTM A36"), 0.0)])
    assert "banzo_acaba" not in gd.guardar(segue) and not gd.ler(gd.guardar(segue)).banzo_acaba


# --- no modelo ----------------------------------------------------------------------------------------------------------
def a_cumeeira(g) -> lp.Lugar:
    [x] = [q for q in lp.lugares(g.e) if q.banzo_acaba]
    return x


def test_a_cumeeira_da_tesoura():
    """As duas metades e o montante do meio, no ponto mais alto; visto da outra metade é o mesmo nó."""
    g = tesoura()
    x = a_cumeeira(g)
    nome = {b.id: b.nome for b in g.e.barras_metalicas}
    assert sorted(nome[i] for i in x.pecas) == ["TS1-BS1", "TS1-BS2", "TS1-M5"] and x.calculavel and x.ponto[0] == pytest.approx(26.0)
    assert [q.angulo for q in x.barras] == pytest.approx([CUMEEIRA, -AGUA], abs=0.02) and x.perfis[1] == BANZO
    y = lp._virado(x)  # noqa: SLF001
    assert y.pecas == (x.pecas[1], x.pecas[0], x.pecas[2]) and [q.angulo for q in y.barras] == pytest.approx([CUMEEIRA, -AGUA], abs=0.02)
    volta = lp._virado(y)  # noqa: SLF001
    assert volta.pecas == x.pecas and np.array(volta.pontas[0].X) == pytest.approx(np.array(x.pontas[0].X))
    # a ligação feita pela outra metade continua valendo
    feita = lj.nova(leitura(g), [y])
    g.e.ligacoes_projeto.append(feita)
    assert a_cumeeira(g).pecas == y.pecas


@pytest.mark.parametrize("dados", ({"trelicado": "Howe", "diagonal": BANZO}, {"altura": 0.4, "inclinacao": 0.03, "diagonal": BANZO, "montante": BANZO},
                                   {"inferior": "Paralelo ao superior", "diagonal": BANZO, "montante": BANZO}))
def test_alma_com_o_perfil_do_banzo(dados):
    """Com tudo do mesmo perfil, cada nó sai uma vez, e as metades são as duas do banzo. Onde o banzo passa inteiro a chapa é a dele, também com diagonais quase na horizontal."""
    g = tesoura(**dados)
    nome = {b.id: b.nome for b in g.e.barras_metalicas}
    todos = [x for x in lp.lugares(g.e) if len(x.barras) and nome.get(x.pecas[0], "").startswith("TS1-B")]
    pontos = [tuple(np.round(x.ponto, 3)) for x in todos]
    assert len(pontos) == len(set(pontos))
    quebram = [sorted(nome[i] for i in x.pecas[:2]) for x in todos if x.banzo_acaba]
    assert sorted(quebram) == ([["TS1-BI1", "TS1-BI2"]] if "inferior" in dados else []) + [["TS1-BS1", "TS1-BS2"]]
    assert all(x.calculavel for x in todos if x.banzo_acaba)


def test_diagonais_de_mesmo_perfil_no_banzo_que_passa():
    """Dois U: no meio do banzo inferior as duas diagonais, a 7,6° com ele, ficam quase na mesma reta, e a chapa é a do banzo."""
    dois, tres = '2U 6" × 12,20 (8 mm)', '2U 3" × 6,10 (8 mm)'
    g = tesoura(banzo_superior=dois, banzo_inferior=dois, montante=tres, diagonal=tres, altura=0.4, inclinacao=0.03)
    nome = {b.id: b.nome for b in g.e.barras_metalicas}
    assert [nome[x.pecas[0]] for x in lp.lugares(g.e) if len(x.barras) and math.dist(x.ponto, (26.0, 0.0, 6.0)) < 0.05] == ["TS1-BI1"]


@pytest.mark.parametrize("perfil", (L3, U6))
@pytest.mark.parametrize("inclinacao", (0.001, 0.005, 0.01, 0.02, 0.025, 0.05, 0.20, 0.30))
def test_cumeeira_de_qualquer_inclinacao(perfil, inclinacao):
    """De quase reta a 30 %: a chapa fecha em medidas redondas e não passa das costas das duas metades, a meia altura da linha lançada."""
    a = math.atan(inclinacao)
    p = no((0.0,) * 4, 90 - 2 * math.degrees(a), (-math.degrees(a),), perfil, TC)
    cantos = np.array(lt.cantos_da_chapa(p))
    assert max(max(cantos @ (-math.cos(a), s * math.sin(a))) for s in (1, -1)) < 500 * p.pilar.secao.h


def test_cumeeira_de_pouca_inclinacao_no_modelo():
    assert a_cumeeira(tesoura(altura=0.4, inclinacao=0.02)).calculavel


def test_reler_com_o_banzo_trocado():
    """As duas metades ficam com a mesma linha de furos, a do perfil novo, e o nó volta à meia altura dele: 101,6/2 = 50,8."""
    g = tesoura()
    feita = lj.nova(leitura(g), [a_cumeeira(g)])
    g.e.ligacoes_projeto.append(feita)
    for b in g.e.barras_metalicas:
        if b.nome.startswith("TS1-BS"):
            b.perfil = '2L 4" × 3/8" (8 mm)'
    p = gd.ler(lj.reler(leitura(g), feita).entrada)
    assert p.pilar.secao.nome == p.diagonais[0].barra.secao.nome == 'L 4" × 3/8"'
    assert p.gabarito_banzo == p.diagonais[0].gabarito and p.no_x == pytest.approx(50.8)
    lt.montar(p)


def test_metades_de_perfis_diferentes_ficam_de_fora():
    g = tesoura()
    x = a_cumeeira(g)
    next(b for b in g.e.barras_metalicas if b.id == x.pecas[1]).perfil = '2L 2.1/2" × 1/4" (8 mm)'
    assert not [q for q in lp.lugares(g.e) if q.banzo_acaba]


@pytest.mark.parametrize("alma", ({}, {"diagonal": TC, "montante": TC}))
def test_a_cumeeira_no_3d(alma):
    """A chapa, os furos e as barras do 3D contra os da análise, também com o detalhe mudado; a ligação desatualiza quando o banzo muda."""
    g = tesoura(**alma)
    x = trocar(lj.nova(leitura(g), [a_cumeeira(g)]), n_banzo=4)
    p = gd.ler(x.entrada)
    p.diagonais[0].n = 4
    x = copy.deepcopy(x)
    x.entrada = gd.guardar(p)
    aprovada(g, x)
    r = importar(g)
    assert not r.fora and r.lugares == 1
    x = g.e.ligacoes_projeto[0]
    m = conferir(g, x)
    assert {"CH", "PB"} <= set(m.criadas) and il.situacao(g.e, x).nome == il.NO_3D
    assert len(next(q for q in g.e.parafusos_metalicos if q.id == m.criadas["PB"]).lugares) == 4
    g.h.desfazer()
    assert not g.e.chapas_metalicas


def test_macro_a_mao_na_cumeeira():
    """Sem a calculadora: a macro do nó de treliça com as medidas dela, a chapa no meio do afastamento e as duas metades com os mesmos furos."""
    g = tesoura()
    x = a_cumeeira(g)
    [m] = gl.candidatas(g.e, lgm.NO, x.pecas)
    assert m.parametros["espessura"] == 8.0
    f = gl.gerar(g.e, m)
    assert not f.soldas and "CH" in f.chapas and "PB" in f.parafusos
    n = [len(q.lugares) for q in f.parafusos.values()]
    assert len(n) == 3 and sorted(n)[-1] == sorted(n)[-2] and f.auto["n_banzo"] == sorted(n)[-1]
    # nada passa por cima das mesas das cantoneiras, que ficam meia aba acima da linha lançada
    c = f.chapas["CH"]
    assert max(c.ponto(u, v, 0.0)[2] for u, v in c.contorno) < x.ponto[2] + 0.0762 / 2 / math.cos(math.radians(AGUA))
    m.parametros["prender"] = lgm.SOLDADA
    with pytest.raises(lgm.LigacaoInvalida):
        gl.gerar(g.e, m)


def test_barra_redonda_na_cumeeira_e_recusada():
    """A chapa de ponta da barra redonda (MET.39b) não vai na chapa em que o banzo acaba: recusa, em vez de furar a barra."""
    g = tesoura()
    x = a_cumeeira(g)
    [m] = gl.candidatas(g.e, lgm.NO, x.pecas)
    assert x.pecas[2] in m.pecas
    next(b for b in g.e.barras_metalicas if b.id == x.pecas[2]).perfil = 'Ø 3/4"'
    with pytest.raises(lgm.LigacaoInvalida, match="barra redonda"):
        gl.gerar(g.e, m)


# --- esforços do pórtico -------------------------------------------------------------------------------------------------
def test_esforcos_do_portico_no_no_equilibram():
    """No plano da chapa, as normais do montante e da outra metade com o cortante dela dão a força da metade presa, lida na barra dela."""
    from test_ligacoes_do_projeto_met29 import portico_resolvido

    from estructo.modelo import nos_metalicos as nm
    g = tesoura()
    g.e.nos_metalicos += [nm.NoMetalico(ponto=(x, 0.0, z), vinculo=nm.ENGASTADO) for x in (20.0, 32.0) for z in (6.0, 6.5)]
    g.e.nos_metalicos += [nm.NoMetalico(ponto=(x, 0.0, 6.5 + 0.1 * min(x - 20, 32 - x)), cargas=[nm.CargaNoNo(fz=20.0)]) for x in (22.0, 30.0)]
    x = a_cumeeira(g)
    esforcos = lp.Esforcos(g.projeto, g.e, portico_resolvido(g.projeto, g.e, "teste", extras=False))
    d, outra = esforcos.no_lugar(x), esforcos.no_lugar(lp._virado(x))  # noqa: SLF001
    assert d.valores.shape[1] == 4 == outra.valores.shape[1]
    nb, nm_, v, _m = d.valores.T
    a, b = math.radians(CUMEEIRA), math.radians(-AGUA)
    ao_longo = nb * math.sin(a) + nm_ * math.sin(b) + v * math.cos(a)                    # na direção da metade presa, para fora do nó
    assert np.abs(ao_longo).max() > 20.0
    assert ao_longo == pytest.approx(outra.valores[:, 0], abs=0.02 * np.abs(ao_longo).max() + 0.5)

    def em_vetores(lugar, v):
        """(força, momento) da outra metade, nos eixos dela, como a análise os aplica."""
        X, Y, Z = (np.array(q) for q in (lugar.pontas[0].X, lugar.pontas[0].Y, lugar.pontas[0].Z))
        return v[0] * X + v[2] * Z, v[3] * Y
    k = int(np.abs(d.valores[:, 3]).argmax())
    virado = lp._virado(x)  # noqa: SLF001
    (f1, m1), (f2, m2) = em_vetores(x, d.valores[k]), em_vetores(virado, outra.valores[k])
    assert f1 + f2 + d.valores[k, 1] * np.array(x.pontas[1].X) == pytest.approx(np.zeros(3), abs=0.05)
    assert np.abs(m1).max() > 0.01 and m1 + m2 == pytest.approx(np.zeros(3), abs=0.005)              # sem carga no nó, o momento passa inteiro


# --- desenho ------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("dados", ({}, {"alma": (40.0, -AGUA, -40.0 - 2 * AGUA), "da_alma": TC}, {"perfil": U6}))
def test_folha_da_chapa_pela_bissetriz(dados):
    """A chapa sai de pé pela bissetriz, com medidas de 5 em 5 mm, e as duas metades com a mesma furação, desenhada uma vez."""
    p = no((0.0,) * (3 + len(dados.get("alma", (0,)))), **dados)
    g = lt.montar(p)
    x = de.folha(g, g.peca(lt.CHAPA_DE_NO))
    medidas = 1000 * np.array(x.contorno) / 5
    assert np.abs(medidas - np.round(medidas)).max() < 0.02
    filas = 2 if dados.get("perfil") == U6 else 1
    assert len(x.metades) == 2 * filas and not x.banzo and all(len(q) == p.n_banzo for q in x.metades)
    ys = sorted(q[0][1] for q in x.metades)
    assert ys[0] + ys[-1] == pytest.approx(x.altura, abs=1e-4)                            # uma metade é o espelho da outra
    assert len(x.cotas_das_metades()) == 2 * (p.n_banzo - 1)
    furacoes = [nome for nome, _f in de.pontas_furadas(g)]
    assert sum("B1" in n for n in furacoes) == 1 and next(n for n in furacoes if "B1" in n).endswith("(B1 e B2)")
    vazio = np.zeros(0)
    doc = de.documento(lm.Resultado(g, vazio, vazio, vazio, [], []), "LM1", de.perfis_dos(p))
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    assert any(t.startswith("B1 - 2 ") for t in textos) and any(t.startswith("B2 - 2 ") for t in textos)


def test_ajustar_sozinho():
    """Com M = −3 kN·m, que soma ao da excentricidade: 23,2 + 3/0,08 = 60,7 kN e 33,3 da normal, 69 kN no parafuso de 1/2", que resiste a 62 em corte duplo. O ajuste passa a parafuso mais forte nas duas metades."""
    from estructo.aplicacoes import ajustar_ligacao as aj
    p = no((-100.0, 19.9, 0.0, -3.0))
    antes = lm.calcular(lt.montar(p), rigidez=False)
    assert not antes.ok
    a = aj.ajustar(p, 5.0, 5.0, resultado=antes)
    f = a.parametros.furos
    assert a.ok and a.resultado.ok and (f.d, f.classe) > (p.furos.d, p.furos.classe) and a.parametros.banzo_acaba
    assert {(b.d, b.classe) for b in lt.montar(a.parametros).parafusos} == {(f.d, f.classe)}
