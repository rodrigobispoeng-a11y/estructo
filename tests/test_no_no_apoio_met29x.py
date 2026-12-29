"""MET.29x: o nó da treliça no montante ou no pilar do apoio, em perfil I que acaba logo acima da chapa (D-4461).

O nó dos testes: montante W 150 × 22,5 (d = b = 152 mm, tw = 5,8, tf = 6,6), com o banzo 2L 3" × 1/4" a 5,71° (10 %) e a diagonal a −18,43° (−1:3) chegando à alma
dele, e chapa de 8 mm. O banzo ocupa 2 · 76,2 + 8 = 160,4 mm na normal da chapa e não cabe nos 152 − 2 · 6,6 = 138,8 mm entre as mesas: para antes da ponta delas."""
from __future__ import annotations

import math
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from test_ligacoes_do_projeto_met29 import importar, macro
from test_macros_metalicas_met20d import _galpao, _tesoura
from test_no_de_trelica_duas_pecas_met29j import BANZO, DUPLA, conferir, galpao, leitura, tesoura
from test_no_de_trelica_no_3d_met29h import aprovada
from test_no_do_apoio_do_banzo_curvo_as4r import NO_PILAR, sem_choque, solidos_do_elemento, topo

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacao_metalica_desenho as de
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_modelo as lgm

L3, L2, TC, W150 = 'L 3" × 1/4"', 'L 2" × 3/16"', "TC 48,30 × 3,00", "W 150 × 22,5"
AGUA, DESCE = math.degrees(math.atan(0.10)), -math.degrees(math.atan(1 / 3))
EM_TUBO = {"diagonal": TC, "montante": TC}


def no(casos=(-60.0, 40.0), da_alma: str = L2, apoio: str = W150, fim: float | None = 10.0, **muda) -> lt.Parametros:
    peca = lambda nome, qual: gd.barra(nome, qual, "ASTM A36")  # noqa: E731
    p = lt.sugerir(lt.TRELICA, None, peca("M1", apoio), apoio=lt.ALMA,
                   diagonais=[lt.Diagonal(peca("Banzo", L3), AGUA), lt.Diagonal(peca("D1", da_alma), DESCE, pecas=1 if da_alma[0] == "T" else 2)])
    return replace(p, **{"t_chapa": 8.0, "fim_do_pilar": fim, "casos": {"ELU": casos}, **muda})


def do_apoio(g):
    return [x for x in lp.lugares(g.e) if x.barras and x.fim_do_pilar is not None]


# --- a conta ------------------------------------------------------------------------------------------------------------
def test_o_banzo_mais_largo_que_o_vao_para_na_ponta_das_mesas():
    """A quina de cima do banzo é a mais perto: r · cos a − 21,4 · sen a ≥ 76 + 15 → r ≥ (91 + 2,13)/0,995 = 93,6, de 5 em 5 mm: 95. Com a cantoneira de 2" (109,6 mm) no
    lugar dele, a barra entra: r ≥ (2,9 + 15 + 14,5 · 0,0995)/0,995 = 19,4 → 20."""
    p = no()
    assert lt.comeco_das_barras(p)[0] == pytest.approx(95.0)
    estreito = replace(p, diagonais=[replace(p.diagonais[0], barra=replace(p.diagonais[0].barra, secao=p.diagonais[1].barra.secao)), p.diagonais[1]])
    assert lt.comeco_das_barras(estreito)[0] == pytest.approx(20.0)
    # num apoio mais alto o banzo de 160,4 mm cabe entre as mesas e chega perto da alma
    alto = no(apoio="W 310 × 38,7")
    assert lt.comeco_das_barras(alto)[0] < 40.0


@pytest.mark.parametrize("fim", (None, 10.0))
def test_forcas_nos_parafusos(fim):
    """Em cada barra, dois parafusos a s, com a linha deles a e do eixo: √((N/2)² + (N · e/s)²).

    Banzo: furos a 40 da quina e o eixo a 21,4, e = 18,6; 60 kN: √(30² + (60 · 18,6/40)²) = 41,0. Diagonal: 30 − 14,5 = 15,5; 40 kN: √(20² + 15,5²) = 25,3."""
    r = lm.calcular(lt.montar(no(fim=fim)), rigidez=False)
    assert r.ok
    corte = {b: 2 * v.corte for b, v in r.casos[0].parafusos.items()}
    assert [corte[f"Banzo-{k}"] for k in (1, 2)] == pytest.approx([41.0, 41.0], rel=0.02)
    assert [corte[f"D1-{k}"] for k in (1, 2)] == pytest.approx([25.3, 25.3], rel=0.02)


def test_o_montante_que_acaba_leva_tudo_para_baixo():
    """Sem montante acima da chapa, o pé leva a resultante inteira: H = −60 · cos 5,71° + 40 · cos 18,43° = −21,75 kN, V = −60 · sen 5,71° − 40 · sen 18,43° = −18,62 kN e,
    a 0,304 m do nó (metade de 4 alturas), M = 21,75 · 0,304 = 6,61 kN·m. Com o montante que segue, a parte de cima divide com ele."""
    r = lm.calcular(lt.montar(no()), rigidez=False)
    pe, = [e for e in r.ligacao.extremos if e.preso]
    assert pe.origem[2] == pytest.approx(-0.304)
    N, V, *_resto, M = lm.reacao(r.ligacao, r.nos, r.quads, r.peca_do_elemento, pe, r.casos[0].reacoes)
    assert (abs(N), abs(V), abs(M)) == pytest.approx((18.62, 21.75, 6.61), rel=0.005)
    assert len([e for e in lt.montar(no(fim=None)).extremos if e.preso]) == 2


@pytest.mark.parametrize("apoio, minimo", (("TQ 100 × 4,75", 100), ("T", 200)))
def test_tubo_e_t_que_acabam_pedem_uma_altura_acima_da_chapa(apoio, minimo):
    """O pé leva tudo, como no perfil I; a 1,25 altura (tubo) da chapa ou metade de 4 alturas, M = H · distância. No T, o nó fica no centro de gravidade, a 50,5 mm
    da mesa ((14,25 · 4,75 + 12,0 · 104,75)/26,25), e a reação conta do meio da altura: M = H · distância − V · 0,0495. Com menos de uma altura acima da chapa, é recusado."""
    p = no(apoio="TQ 100 × 4,75", casos=(-30.0, 20.0), fim=float(minimo))
    if apoio == "T":
        p.pilar = lt.Barra("M1", secoes.secao_t(0.2, 0.15, 0.0095, 0.0063), p.pilar.aco)
    p.apoio = lt.MESA
    g = lt.montar(p)
    pe, = [e for e in g.extremos if e.preso]
    chapa = 1000 * g.peca(lt.CHAPA_DE_NO).poligonos[0][:, 2].max()
    assert 1000 * max(c[2] for q in g.pecas if q.barra == "M1" for pol in q.poligonos for c in pol) == pytest.approx(chapa + minimo)
    r = lm.calcular(g, rigidez=False)
    N, V1, V2, _T, M1, M2 = lm.reacao(r.ligacao, r.nos, r.quads, r.peca_do_elemento, pe, r.casos[0].reacoes)
    assert (abs(N), math.hypot(V1, V2), math.hypot(M1, M2)) == pytest.approx((9.31, 10.88, 10.88 * -pe.origem[2] - (9.31 * 0.0495 if apoio == "T" else 0.0)), rel=0.01)
    with pytest.raises(lm.LigacaoInvalida, match=f"pelo menos {minimo} mm"):
        lt.montar(replace(p, fim_do_pilar=minimo - 5.0))


def test_ate_onde_vai_o_montante():
    g = lt.montar(no(fim=25.0))
    alto = max(c[2] for q in g.pecas if q.barra == "M1" for pol in q.poligonos for c in pol)
    assert 1000 * (alto - g.peca(lt.CHAPA_DE_NO).poligonos[0][:, 2].max()) == pytest.approx(25.0)
    with pytest.raises(lm.LigacaoInvalida, match="passa do topo do pilar"):
        lt.montar(no(fim=-5.0))


def test_tubo_soldado_com_o_banzo_parafusado():
    """O banzo de duas peças vai parafusado na mesma chapa em que o tubo se solda. A cantoneira única e o banzo que passa inteiro continuam sem mistura."""
    p = no(da_alma=TC)
    g = lt.montar(p)
    assert {b.nome.split("-")[0] for b in g.parafusos} == {"Banzo"} and [q.barra for q in g.tubos] == ["D1"]
    assert [e.barra for e in g.extremos] == ["M1", "Banzo", "D1"]
    r = lm.calcular(g, rigidez=False)
    # Ø 3/4 a 60 mm: √(30² + (60 · 18,6/60)²) = 35,3
    assert p.furos.d == pytest.approx(19.05) and [2 * v.corte for v in r.casos[0].parafusos.values()] == pytest.approx([35.3, 35.3], rel=0.02)
    with pytest.raises(lm.LigacaoInvalida, match="o nó mistura tubos"):
        lt.montar(replace(p, diagonais=[replace(p.diagonais[0], pecas=1), p.diagonais[1]]))
    with pytest.raises(lm.LigacaoInvalida, match="o nó mistura tubos"):
        lt.montar(replace(p, pilar=gd.barra("B", L3, "ASTM A36"), apoio=lt.MESA, fim_do_pilar=None))


def test_guardar_e_ler():
    p = no()
    assert gd.guardar(p)["fim_do_pilar"] == 10.0 and gd.ler(gd.guardar(p)).fim_do_pilar == 10.0
    assert "fim_do_pilar" not in gd.guardar(no(fim=None))


# --- do modelo ao 3D ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("valores", ({}, EM_TUBO), ids=("cantoneiras", "tubos"))
def test_do_modelo_ao_3d(valores):
    """Os dois apoios são o mesmo detalhe. A chapa, os furos e as barras do 3D são os da conta, e o montante sobe até 10 mm acima da chapa, de 5 em 5."""
    g = tesoura(**valores)
    xs = do_apoio(g)
    assert [round(x.ponto[0], 3) for x in xs] == [20.0, 32.0] and all(x.ponto[2] == 6.5 and x.apoio == lt.ALMA and x.calculavel for x in xs) and xs[0].iguais == xs[1].iguais
    assert [b.perfil for b in xs[0].barras] == [BANZO, valores.get("diagonal", DUPLA)] and [b.angulo for b in xs[0].barras] == pytest.approx([AGUA, DESCE], abs=0.01)
    y = lj.nova(leitura(g), xs)
    assert y.entrada["fim_do_pilar"] == 10.0 and [d["nome"] for d in y.entrada["diagonais"]] == ["Banzo", "D1"]
    y = aprovada(g, y)
    assert not importar(g).fora
    alto = 1000 * lt.montar(gd.ler(y.entrada)).peca(lt.CHAPA_DE_NO).poligonos[0][:, 2].max()
    for k, x in enumerate(xs):
        m = macro(g, y, k)
        if valores:                                          # os furos e a chapa; `conferir` confere também o banzo e o tubo
            assert m.parametros["prender"] == lgm.NO_BANZO_DUPLO and "SB" in m.criadas
        conferir(g, y, k)
        assert topo(g, x.pecas[0]) == pytest.approx(6.5 + 0.001 * 5 * math.ceil((alto + 10.0) / 5 - 1e-6), abs=1e-6)
    sem_choque(g)
    assert not il.mudou_no_lugar(y, next(q for q in lp.lugares(g.e) if q.pecas == xs[0].pecas))


def _poste(perfil: str = W150, sobra: float = 0.0, funcao: str = "Banzo superior", z: float = 6.5):
    """Um montante solto, com o topo `sobra` m acima do nó (20; 0; z), e o banzo e a diagonal chegando nele."""
    g = galpao()
    por = lambda n, a, b, p, f: g.e.barras_metalicas.append(bm.BarraMetalica(n, inicio=a, fim=b, perfil=p, funcao=f))  # noqa: E731
    por("M", (20.0, 0.0, z - 3), (20.0, 0.0, z + sobra), perfil, "Montante")
    por("B1", (20.0, 0.0, z), (26.0, 0.0, z + 0.6), BANZO, funcao)
    por("D1", (20.0, 0.0, z), (26.0, 0.0, z - 2), DUPLA, "Diagonal")
    return g


def _no_do_poste(g) -> lp.Lugar:
    x, = [x for x in lp.lugares(g.e) if x.barras and x.ponto[2] == 6.5]
    return x


@pytest.mark.parametrize("funcao", ("Banzo superior", "Barra"))
def test_a_sobra_e_medida_no_modelo(funcao):
    """O alto da chapa fica 40 mm acima do nó: com o topo a 100 mm dele sobram 60, seja qual for a função do banzo. A partir de duas
    alturas (304 mm), a sobra fica em 305, e o que passa mais de 2 m segue."""
    for sobra, fim in ((0.1, 60.0), (0.3, 260.0), (0.4, 305.0), (1.5, 305.0), (2.5, None)):
        x = _no_do_poste(_poste(sobra=sobra, funcao=funcao))
        assert x.calculavel and x.fim_do_pilar == fim
    # rente ao nó, só o que recebe o banzo cresce
    x = _no_do_poste(_poste(funcao=funcao))
    assert (x.motivo, x.fim_do_pilar) == (("", 10.0) if funcao != "Barra" else ("a chapa de nó passaria da ponta de M", None))


def test_a_sobra_conta_da_chapa_do_calculo():
    """A chapa mais alta que a sugerida deixa menos montante acima dela, e a ligação guardada fica desatualizada."""
    g = _poste(sobra=0.1)
    y = lj.nova(leitura(g), [_no_do_poste(g)])
    assert y.entrada["fim_do_pilar"] == 60.0 and not il.mudou_no_lugar(y, _no_do_poste(g))
    p = gd.ler(y.entrada)
    y.entrada = {**y.entrada, "altura_chapa": p.altura_chapa + 60.0}
    assert max(z for _x, z in lt.cantos_da_chapa(gd.ler(y.entrada))) > 45.0
    assert il.mudou_no_lugar(y, _no_do_poste(g)).endswith("e o cálculo usou 60 mm")
    y = aprovada(g, lj.reler(leitura(g), y))
    assert y.entrada["fim_do_pilar"] < 60.0 and not il.mudou_no_lugar(y, _no_do_poste(g)) and not importar(g).fora


def test_chapa_maior_no_apoio_que_acaba_longe():
    """A partir de duas alturas, a chapa que cresce não muda a conta."""
    g = _poste(sobra=1.0)
    y = lj.nova(leitura(g), [_no_do_poste(g)])
    y.entrada = {**y.entrada, "altura_chapa": gd.ler(y.entrada).altura_chapa + 60.0}
    y = aprovada(g, y)
    assert not il.mudou_no_lugar(y, _no_do_poste(g)) and not importar(g).fora


def test_chapa_que_passa_do_topo_no_banzo_ingreme():
    """A 26,6°, a chapa sobe mais para fora do apoio do que na solda: a que passa do topo é recusada, e a do que cresce, não."""
    g = _poste(sobra=0.1, funcao="Barra")
    b = next(b for b in g.e.barras_metalicas if b.nome == "B1")
    b.fim = (26.0, 0.0, 9.5)
    assert _no_do_poste(g).motivo == "a chapa de nó passaria da ponta de M"
    b.funcao = "Banzo superior"
    assert _no_do_poste(g).fim_do_pilar == 10.0 and _no_do_poste(g).cresce


def test_na_tela_o_campo_acompanha_a_chapa(qtbot):
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    g = _poste(sobra=0.1)
    x = _no_do_poste(g)
    p = gd.ler(lj.nova(leitura(g), [x]).entrada)
    calc = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(calc)
    calc.sobra_do_apoio = lambda q: lp.sobra_dos([x], q)
    calc.abrir_dados(p, 1.0, 1.0)
    assert calc.dados().fim_do_pilar == 60.0
    calc.altura_chapa.setValue(p.altura_chapa + 60.0)
    assert calc.dados().fim_do_pilar == calc.fim_do_pilar.value() == lp.sobra_dos([x], calc.dados()) < 60.0


def test_tubo_que_acaba_perto_da_chapa():
    curto, longo = _no_do_poste(_poste("TQ 100 × 4,75", 0.05)), _no_do_poste(_poste("TQ 100 × 4,75", 0.3))
    assert "o tubo tem de passar dela pelo menos 100 mm" in curto.motivo and longo.fim_do_pilar == 200.0
    assert "pelo menos 143 mm" in _no_do_poste(_poste("TC 114,30 × 6,30", 0.1)).motivo                 # 1,25 · 114,3 = 142,9


@pytest.mark.parametrize("dois_pilares", (False, True))
def test_pilar_que_segue_no_lance_de_cima(dois_pilares):
    """O nó fica na emenda dos lances (z = 4 m). No mesmo pilar, ele segue inteiro depois de importar; no que nasce em cima de outro, o nó é recusado."""
    g = galpao()
    q = g.e.pilares[0]
    if dois_pilares:
        meio, alto = (la.pavimento_id for la in q.lances)
        outro = el.Pilar(nome="P99", x=q.x, y=q.y, nasce_pavimento_id=meio, morre_pavimento_id=alto)
        outro.lances, q.lances, q.morre_pavimento_id = [q.lances[1]], q.lances[:1], meio
        g.e.pilares.append(outro)
    for n, fim, perfil, funcao in (("B1", (q.x - 6, q.y, 4.6), BANZO, "Banzo"), ("D1", (q.x - 6, q.y, 2.0), DUPLA, "Diagonal")):
        g.e.barras_metalicas.append(bm.BarraMetalica(n, inicio=(q.x, q.y, 4.0), fim=fim, perfil=perfil, funcao=funcao))
    antes = [(s.z0, s.z1) for s in solidos_do_elemento(g.e, q.id)]
    xs = [x for x in lp.lugares(g.e) if x.barras]
    if dois_pilares:
        assert xs and all(x.motivo.startswith("a chapa de nó passaria da ponta de P") for x in xs)
        return
    x, = xs
    assert x.calculavel and x.fim_do_pilar is None
    aprovada(g, lj.nova(leitura(g), [x]))
    assert not importar(g).fora and [(s.z0, s.z1) for s in solidos_do_elemento(g.e, q.id)] == antes


def test_o_que_muda_no_apoio_desatualiza():
    g = tesoura()
    x = do_apoio(g)[0]
    y = lj.nova(leitura(g), [x])
    y.entrada.pop("fim_do_pilar")
    assert il.mudou_no_lugar(y, x) == "o apoio acaba 10 mm acima da chapa de nó, e o cálculo usou o que segue"
    assert lj.reler(leitura(g), y).entrada["fim_do_pilar"] == 10.0
    # outra barra que segue 1,5 m para cima do montante: ele não acaba mais ali, e também não cresce
    g.e.barras_metalicas.append(bm.BarraMetalica("P9", inicio=(20.0, 0.0, 6.5), fim=(20.0, 0.0, 8.0), perfil=W150, funcao="Barra"))
    agora = next(q for q in lp.lugares(g.e) if q.pecas == x.pecas)
    assert agora.fim_do_pilar == 305.0 and not agora.cresce


def test_o_banzo_de_baixo_no_pe_do_montante():
    """A chapa passaria do pé: o motivo diz o que fazer."""
    x = next(q for q in lp.lugares(tesoura().e) if q.ponto[0] == 20.0 and q.ponto[2] == 6.0)
    assert x.motivo == "a chapa de nó passaria da ponta de TS1-M1: no lugar deste montante, leve o pilar até o banzo de cima"


def test_no_pilar_que_vai_ate_o_banzo_de_cima():
    """Sem montante, o pilar HP 250 recebe os dois banzos: o de baixo com ele inteiro, o de cima no topo, que sobe até cobrir a chapa."""
    p, e = _galpao()
    c = _tesoura(e, quantidade=1, banzo_superior=BANZO, banzo_inferior=BANZO, montante=DUPLA, diagonal=DUPLA, **NO_PILAR)
    g = SimpleNamespace(projeto=p, e=e, h=cm.Historico(p), c=c)
    dele = [x for x in lp.lugares(e) if x.barras and x.pecas[0] == e.pilares[0].id]
    alto = topo(g, e.pilares[0].id)
    baixo, cima = sorted(dele, key=lambda x: x.ponto[2])
    assert (cima.motivo, cima.fim_do_pilar, cima.cresce) == ("", 10.0, True) and not baixo.motivo and not baixo.cresce and 300 < baixo.fim_do_pilar < 1000 * (alto - baixo.ponto[2])
    y, z = (aprovada(g, lj.nova(leitura(g), [x])) for x in (cima, baixo))
    # o de baixo é cortado antes do topo do pilar: o desenho leva a ruptura, e não a sobra
    assert lt.montar(gd.ler(z.entrada)).cortado and not lt.montar(gd.ler(y.entrada)).cortado
    assert not importar(g).fora
    for lig in (y, z):
        conferir(g, lig)
    assert alto + 0.03 < topo(g, e.pilares[0].id) < alto + 0.12


# --- o desenho ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("da_alma", (L2, TC))
def test_desenho(da_alma):
    """A sobra do montante acima da chapa sai cotada, e meia espessura da alma, não. Com o tubo, os furos do banzo levam as cotas deles na chapa."""
    p = no(da_alma=da_alma)
    r = lm.Resultado(lt.montar(p), np.zeros(0), np.zeros(0), np.zeros(0), [], [])
    doc = de.documento(r, "LM1", de.perfis_dos(p))
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "10" in textos and "Banzo - 2 L 3\"x1/4\"" in textos and ("2,9" in textos) is (da_alma == TC)      # no detalhe do tubo, ele vai do ponto de trabalho à borda
    x = min(1000 * b.centro[0] - 2.9 for b in r.ligacao.parafusos if b.nome.startswith("Banzo"))
    assert f"{x:.1f}".replace(".", ",") in textos


# --- a calculadora ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("da_alma", (L2, TC))
def test_calculadora_abre_e_devolve_o_mesmo(qtbot, da_alma):
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    calc = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(calc)
    calc.abrir_dados(no(da_alma=da_alma, aco_chapa=no().pilar.aco, solda_mesa=no().solda_alma), 1.0, 1.0)
    form = calc.secoes[cj.PILAR].layout_conteudo.itemAt(0).layout()
    assert form.isRowVisible(calc.fim_do_pilar) and form.labelForField(calc.fim_do_pilar).text() == "Topo acima da chapa de nó"
    p = calc.dados()
    assert p.fim_do_pilar == 10.0 and [d.barra.nome for d in p.diagonais] == ["Banzo", "D1"] and p.furos.d == no(da_alma=da_alma).furos.d
    assert calc._tem_parafusos() and calc.atualizar_previa(), calc.erro.text()  # noqa: SLF001
    calc.fim_do_pilar.setValue(cj.SEM_FIM)
    assert calc.dados().fim_do_pilar is None
    calc.fim_do_pilar.setValue(10)
    calc.banzo.setCurrentIndex(calc.banzo.findData("TR"))
    assert form.isRowVisible(calc.fim_do_pilar)
    calc.banzo.setCurrentIndex(calc.banzo.findData("L"))    # o banzo que passa inteiro não tem topo
    assert not form.isRowVisible(calc.fim_do_pilar) and calc.dados().fim_do_pilar is None


def test_ajustar_ate_passar_com_tubo():
    from estructo.aplicacoes import ajustar_ligacao as aj
    fraco = no((-110.0, 104.0), da_alma="TC 73,00 × 3,75", furos=lt.Furacao(12.7))
    assert not lm.calcular(lt.montar(fraco), rigidez=False).ok
    r = aj.ajustar(fraco, 1.0, 6.0)
    assert r.ok and r.mudancas and r.parametros.fim_do_pilar == 10.0, r.motivo
