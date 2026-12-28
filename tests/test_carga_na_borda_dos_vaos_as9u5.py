"""AS.9u5: parede e guarda-corpo na borda dos vãos do piso e da cobertura (D-4043).

Oráculos à mão na área de 12 × 5 m de `test_aberturas_piso_as9s` (chapas ao longo de x, vigas V1, V6 e V2 em x = 0, 6 e 12) e na cobertura de `test_aberturas_cobertura_as9d`.
Vão do piso: x de 2 a 4 e y de 1,5 a 3,5. Embaixo na vista é y = 1,5 (B1) e à esquerda, x = 2 (T1). Bloco cerâmico de 14 cm: 2,7 kN/m² de parede."""
import copy
from collections import defaultdict

import numpy as np
import pytest

from estructo.analitico import combinacoes as comb
from estructo.analitico.solver.snapshot import resolver_snapshot
from estructo.cargas import somatorios as som
from estructo.modelo import aberturas_cobertura as ac
from estructo.modelo import aberturas_piso as ap
from estructo.modelo import bordas_dos_vaos as bv
from estructo.modelo import cargas_steel_deck as csd
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import produtos_fechamento as pr
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo.processamento import assinaturas
from tests.test_aberturas_cobertura_as9d import R, VAO, _com_vao
from tests.test_aberturas_piso_as9s import GRANDE, _cantos, _com_vigas_de_borda, _face, _piso
from tests.test_laje_steel_deck_as9f import _fz, _portico_carregado
from tests.test_ligacao_requadro_as9u import _verificador
from tests.test_macros_metalicas_met20d import H, _das, _por

BLOCO = "Bloco cerâmico 14 cm"
VOLTA = dict.fromkeys(cj.BORDAS, cj.PAREDE)


def _da_borda(e) -> dict:
    """{nome da peça: [(x0, x1, permanente, variável)]} só do que está na borda dos vãos."""
    saida = defaultdict(list)
    for c in csd.do_edificio(e)[0]:
        if "borda" in c.de_que:
            saida[c.apoio.nome].append(tuple(round(q, 6) + 0.0 for q in (c.x0, c.x1, c.permanente, c.variavel)))
    return dict(saida)


def _soma(e) -> tuple[float, float]:
    return tuple(sum((c.x1 - c.x0) * getattr(c, q) for c in csd.do_edificio(e)[0] if "borda" in c.de_que) for q in ("permanente", "variavel"))


# --- no piso, com requadro ------------------------------------------------------------------------------------------
def test_cada_lado_carrega_a_peca_dele():
    """2,7 × 2,80 = 7,56 kN/m: em B1 só dos 2 aos 4 m dela, que tem 6 m, e em T1 inteira. O guarda-corpo em cima, em B2."""
    _p, e, _c, (a,) = _piso(GRANDE, borda_baixo=cj.PAREDE, borda_esquerda=cj.PAREDE, borda_cima=cj.GUARDA_CORPO_NA_BORDA, parede=BLOCO, parede_altura=2.80, guarda_peso=0.5)
    b = {k: x.nome for k, x in _das(e, a).items()}
    assert _da_borda(e) == {b["B1"]: [(2.0, 4.0, 7.56, 0.0)], b["T1"]: [(0.0, 2.0, 7.56, 0.0)], b["B2"]: [(2.0, 4.0, 0.5, 2.0)]}
    assert csd.do_edificio(e)[1] == [] and ap.avisos(e) == []


def test_sem_nada_na_borda_nada_muda():
    antes, depois = (csd.do_edificio(_piso(GRANDE, **v)[1])[0] for v in ({}, dict.fromkeys(cj.BORDAS, cj.NADA_NA_BORDA)))
    assert [(c.x0, c.x1, c.permanente, c.variavel) for c in antes] == [(c.x0, c.x1, c.permanente, c.variavel) for c in depois]


def test_os_lados_sao_os_da_vista_com_as_chapas_no_outro_sentido():
    _p, e, _abertos = _com_vigas_de_borda(meio="W 200 × 15,0")
    e.conjuntos_metalicos[0].parametros["sentido"] = cj.VERTICAL_DA_VISTA
    a = _por(e, cj.VAZAR, _cantos(2.0, 4.0, 1.5, 3.5), normal=(0.0, 0.0, 1.0), borda_esquerda=cj.PAREDE, parede_altura=1.0)
    ((nome, ((x0, x1, g, _q),)),) = _da_borda(e).items()
    peca = next(x for x in _das(e, a).values() if x.nome == nome)
    assert peca.inicio[0] == peca.fim[0] == pytest.approx(2.0) and (x1 - x0, g) == pytest.approx((2.0, 2.7))


def test_a_borda_na_viga_carrega_a_viga():
    _p, e, _c, (a,) = _piso(_cantos(0.0, 2.0, 1.5, 3.5), borda_esquerda=cj.PAREDE, parede_altura=2.0)
    assert _da_borda(e) == {"V1": [(1.5, 3.5, 5.4, 0.0)]}


def test_a_altura_vem_do_piso_de_cima():
    """Vão repetido no piso de 3 m abaixo da cobertura: ali, 3,00 m de parede. Na cobertura não há piso acima, e a macro pede a altura."""
    from tests.test_aberturas_piso_as9s import bm
    p, e, _c, _a = _piso()
    for x in (0.0, 6.0, 12.0):
        e.barras_metalicas.append(bm.BarraMetalica(nome=f"M{x:g}", inicio=(x, 0.0, H - 3.1), fim=(x, 5.0, H - 3.1), perfil="W 200 × 15,0", funcao="Barra"))
    _por(e, cj.AREA, _cantos(0.0, 12.0, 0.0, 5.0, H - 3.0), normal=(0.0, 0.0, 1.0), laje=0.15)
    a = _por(e, cj.VAZAR, _cantos(2.0, 4.0, 1.5, 3.5, H - 3.0), normal=(0.0, 0.0, 1.0), borda_baixo=cj.PAREDE)
    assert _da_borda(e) == {_das(e, a)["B1"].nome: [(2.0, 4.0, 8.1, 0.0)]}
    assert "3,00 m de altura embaixo (0,83 tf/m)" in ap.resumo(e, a)
    antes = assinaturas(e)
    e.pavimentos[-1].cota = H + 0.5                          # sobe a cobertura: a parede cresce e o processamento fica velho
    if next(i.cota for i in e.instancias() if i.pavimento_id == e.pavimentos[-1].id) != H:
        assert assinaturas(e) != antes
    with pytest.raises(cm.ComandoRecusado, match="digite a altura"):
        _piso(GRANDE, borda_baixo=cj.PAREDE)


def test_outra_parede_pelo_peso():
    _p, e, _c, _a = _piso(GRANDE, **VOLTA, parede=cj.OUTRA_PAREDE, parede_peso=1.2, parede_altura=3.0)
    assert _soma(e) == pytest.approx((8.0 * 3.6, 0.0))


def test_a_parede_no_vao_pequeno_pede_requadro():
    for valores, classe in (({}, ap.SEM_REFORCO), ({"borda_baixo": cj.PAREDE, "parede_altura": 2.8}, ap.REQUADRO)):
        _p, e, c, (a,) = _piso(_cantos(2.0, 4.0, 1.5, 1.8), **valores)
        assert _face(e, c).domos[0].classe == classe and bool(a.barras) == bool(valores)


# --- sem requadro ---------------------------------------------------------------------------------------------------
def test_partes_por_estatica():
    assert bv.partes([0.0, 6.0, 12.0], 2.0, 4.0) == pytest.approx([0.5, 0.5, 0.0])
    assert bv.partes([0.0, 6.0, 12.0], 2.0, 2.0) == pytest.approx([2 / 3, 1 / 3, 0.0])
    # de 5 a 8 m: 1/3 no primeiro vão, com o centro a 5,5; 2/3 no segundo, a 7
    assert bv.partes([0.0, 6.0, 12.0], 5.0, 8.0) == pytest.approx([1 / 3 * 0.5 / 6, 1 / 3 * 5.5 / 6 + 2 / 3 * 5 / 6, 2 / 3 / 6])
    assert bv.partes([1.0, 5.0], 0.0, 0.0) == pytest.approx([1.25, -0.25])                              # no balanço
    assert bv.partes([0.0, 6.0, 12.0], 6.0, 6.0) == pytest.approx([0.0, 1.0, 0.0]) and bv.partes([3.0], 1.0, 2.0) == [1.0]


def test_sem_requadro_a_carga_vai_as_vigas_com_a_resultante_e_o_momento():
    """7,56 kN/m nos 8 m em volta do vão, com o centro em x = 3: metade em V1 e metade em V6."""
    _p, e, _c, (a,) = _piso(GRANDE, **VOLTA, parede_altura=2.80, requadro=cj.SEM_REQUADRO)
    por = {k: sum((x1 - x0) * g for x0, x1, g, _q in v) for k, v in _da_borda(e).items()}
    assert a.barras == {} and por == pytest.approx({"V1": 4 * 7.56, "V6": 4 * 7.56})
    em_y = sum((x1 - x0) * g * (x0 + x1) / 2 for v in _da_borda(e).values() for x0, x1, g, _q in v)
    assert em_y == pytest.approx(8 * 7.56 * 2.5)
    assert any("a laje não foi verificada com ela" in x for x in ap.avisos(e))


# --- na análise -----------------------------------------------------------------------------------------------------
def _momento(p, e, barra, caso="Permanente") -> float:
    s = _portico_carregado(p, e)
    r, maior = resolver_snapshot(s, caso), 0.0
    for b in s.barras:
        if b.origem and b.origem[0].elemento_id == barra.id:
            ests = comb.estacoes(s, b.id, 40)
            maior = max(maior, np.abs(np.asarray(comb.esforcos_em_bloco(s, r, [(b.id, ests)], {}))[:, 4:6]).max())
    return maior


def test_momentos_no_requadro_a_mao():
    """Só com a parede de 5 kN/m: T1, biapoiada em 2 m, 5·2²/8 = 2,5 kN·m. B1, em 6 m: 10 kN de dois a quatro, R = 5, M = 5·3 − 5·1²/2 = 12,5; com as pontas de T1 e T2, 5 kN em
    x = 2 e em x = 4, mais 5·2 = 10."""
    def obra(**v):
        p, e, (a,) = _com_vigas_de_borda(GRANDE, meio="W 200 × 15,0")
        a = copy.deepcopy(a)
        a.parametros.update(v)
        cm.aplicar(e, cj.lancar(e, a))
        for c in e.conjuntos_metalicos:
            if c.tipo == cj.AREA:
                c.parametros["leva_carga"] = False           # sobra só a parede
        return p, e, _das(e, next(x for x in e.conjuntos_metalicos if x.id == a.id))
    parede = {"parede": cj.OUTRA_PAREDE, "parede_peso": 2.0, "parede_altura": 2.5}
    p, e, b = obra(**VOLTA, **parede)
    assert _momento(p, e, b["T1"]) == pytest.approx(2.5, rel=0.01)
    assert _momento(p, e, b["B1"]) == pytest.approx(22.5, rel=0.01)
    s = _portico_carregado(p, e)
    assert [_fz(s, b[k], "Permanente") for k in ("B1", "B2", "T1", "T2")] == pytest.approx([10.0] * 4, rel=1e-4)
    assert sum(x[2] for x in resolver_snapshot(s, "Permanente").reacoes.values()) == pytest.approx(40.0, rel=1e-4)
    assert sum(x.total for q in e.pavimentos for x in som.somar(p, e, q.id).parcelas if "parede na borda do vão" in x.descricao) == pytest.approx(40.0)
    limpo = obra()
    assert _momento(*limpo[:2], limpo[2]["B1"]) == pytest.approx(0.0, abs=1e-9)
    # e a peça do requadro sente a parede na verificação
    antes, depois = (_verificador(q, x).resultado().por_elemento()[y["B1"].id] for q, x, y in (limpo, (p, e, b)))
    assert depois > antes + 0.1


def test_a_carga_muda_as_assinaturas_e_vai_ao_arquivo():
    p, e, _c, (a,) = _piso(GRANDE, borda_baixo=cj.PAREDE, parede_altura=2.8)
    antes = assinaturas(e)
    volta = de_dicionario(para_dicionario(p)).edificios[0]
    assert _da_borda(volta) == _da_borda(e)
    next(x for x in e.conjuntos_metalicos if x.id == a.id).parametros["parede_altura"] = 3.0
    assert assinaturas(e) != antes


def test_avisa_da_carga_digitada_que_pode_ser_a_mesma():
    _p, e, _c, (a,) = _piso(GRANDE, borda_baixo=cj.PAREDE, parede_altura=2.8)
    cm.aplicar(e, cm.alterar(e, _das(e, a)["B1"].id, carga_permanente=7.56))
    assert any("contada duas vezes" in x for x in ap.avisos(e))


def test_duas_areas_no_mesmo_vao_contam_a_parede_uma_vez():
    """8 m de parede de 1 m: 8 × 2,7 kN, também com o contrapiso noutra área por cima."""
    from tests.test_laje_steel_deck_as9f import _deck
    _p, e, _c, (a,) = _piso(GRANDE, **VOLTA, parede_altura=1.0)
    _deck(e, leva_carga=False)
    assert _soma(e) == pytest.approx((8 * 2.7, 0.0)) and len(_da_borda(e)) == 4


def test_o_vao_que_deixou_de_valer_diz_que_a_parede_saiu():
    _p, e, _c, (a,) = _piso(GRANDE, **VOLTA, parede_altura=1.0)
    e.conjuntos_metalicos = [c for c in e.conjuntos_metalicos if c.tipo != cj.AREA]
    _p, f, _t, c = _com_vao(VAO, **VOLTA)
    c.pontos = [(x, y + 2.0, z) for x, y, z in c.pontos]     # o pórtico de y = 10 passa pelo meio
    for obra, macro, avisos in ((e, a, ap.avisos(e)), (f, c, ac.avisos(f))):
        assert _da_borda(obra) == {} and any("também não entra na análise" in x for x in avisos)
        assert [i for i, texto in csd.do_edificio(obra)[1] if "também não entra na análise" in texto] == [macro.id]


def test_o_vao_que_vale_numa_area_nao_diz_que_a_parede_saiu():
    """Uma segunda área, de x = 0 a 3, corta o vão; na primeira ele vale, com os 8 m de parede."""
    from tests.test_laje_steel_deck_as9f import _deck
    _p, e, _c, _a = _piso(GRANDE, **VOLTA, parede_altura=1.0)
    d = _deck(e, leva_carga=False)
    d = next(x for x in e.conjuntos_metalicos if x.id == d.id)
    d.pontos = [(min(x, 3.0), y, z) for x, y, z in d.pontos]
    assert _soma(e) == pytest.approx((8 * 2.7, 0.0)) and any("não vale mais" in x for x in ap.avisos(e))
    assert not any("também não entra na análise" in x for x in ap.avisos(e))


def test_o_nome_do_parapeito_e_do_caixilho():
    b = bv.Borda("borda_baixo", "s0", cj.PAREDE, 3.4, 0.0, 1.0)
    assert [bv.descricao(b, {"parede": x})[0].split(" com ")[0] for x in ("Parapeito, bloco de concreto 19 cm", "Caixilho de ferro", BLOCO, cj.OUTRA_PAREDE)] \
        == ["parapeito, bloco de concreto 19 cm", "caixilho de ferro", "parede de bloco cerâmico 14 cm", "parede"]


def test_painel_sem_concreto_e_area_que_nao_leva_carga():
    painel = {"linha": pr.WALL, "produto": "Painel Wall 1,20 × 2,50 m", "espessura": "55 mm", "leva_carga": False}
    _p, e, _c, _a = _piso(GRANDE, area=painel, **VOLTA, parede_altura=1.0)
    assert _soma(e) == pytest.approx((8 * 2.7, 0.0)) and len(csd.do_edificio(e)[0]) == 4


# --- na cobertura ---------------------------------------------------------------------------------------------------
def test_na_cobertura_as_travessas_e_os_barrotes():
    """Vão de x = 2 a 4 e y = 6,5 a 8,5 na água de 10 %. A parede de 1 m com 0,5 kN/m² nos quatro lados: 2 m em cada travessa e, nos barrotes, 2·√1,01 m na inclinação."""
    _p, e, _t, c = _com_vao(VAO, **VOLTA, parede="Drywall", parede_altura=1.0)
    b, por = _das(e, c), _da_borda(e)
    total = {k: sum((x1 - x0) * g for x0, x1, g, _q in por[b[k].nome]) for k in b}
    assert total == pytest.approx({"T1": 1.0, "T2": 1.0, "B1": R, "B2": R}, abs=1e-5) and csd.do_edificio(e)[1] == []
    assert np.array(ac.cantos(ac.do_edificio(e)[0]))[:, :2] == pytest.approx(np.array(VAO)[:, :2])


@pytest.mark.parametrize("lado, x, y", [("borda_baixo", None, 6.5), ("borda_cima", None, 8.5), ("borda_esquerda", 2.0, None), ("borda_direita", 4.0, None)])
def test_na_cobertura_o_lado_e_o_da_vista(lado, x, y):
    _p, e, _t, c = _com_vao(VAO, **{lado: cj.PAREDE})
    ((nome, _q),) = _da_borda(e).items()
    b = next(q for q in _das(e, c).values() if q.nome == nome)
    assert all(abs(q[0] - x) < 1e-6 for q in (b.inicio, b.fim)) if y is None else all(abs(q[1] - y) < 1e-6 for q in (b.inicio, b.fim))


def test_na_cobertura_a_terca_e_a_viga_do_portico_no_lugar_das_pecas():
    """De terça a terça (1,5 a 4,5) e a 5 cm dos pórticos de y = 5 e y = 10: os lados ao longo das terças vão a elas, 2 × 4,60 m.
    Com um lado a 5 cm do pórtico de y = 5, o guarda-corpo dele vai à viga de cobertura."""
    from tests.test_aberturas_cobertura_as9d import _cantos as cantos
    _p, e, t, c = _com_vao(cantos(1.45, 4.55, 5.2, 9.8), **VOLTA, parede="Drywall", parede_altura=1.0)
    por = _da_borda(e)
    tercas, barrotes = {b.nome for b in _das(e, t).values()}, {b.nome for b in _das(e, c).values()}
    assert set(por) <= tercas | barrotes and sum((x1 - x0) * g for n in por if n in tercas for x0, x1, g, _q in por[n]) == pytest.approx(2 * 4.6 * 0.5)
    _p, e, t, c = _com_vao(cantos(2.0, 4.0, 5.05, 7.0), borda_baixo=cj.GUARDA_CORPO_NA_BORDA)
    ((nome, trechos),) = _da_borda(e).items()
    viga = next(b for b in e.barras_metalicas if b.nome == nome)
    assert viga.funcao == "Viga de cobertura" and viga.inicio[1] == viga.fim[1] == pytest.approx(5.0)
    assert sum(x1 - x0 for x0, x1, *_r in trechos) == pytest.approx(2.0) and csd.do_edificio(e)[1] == []


@pytest.mark.parametrize("d", [0.0, 0.02, 0.04, 0.09, 0.14])
def test_na_cobertura_a_borda_alem_da_peca_nao_perde_carga(d):
    """O vão que passa `d` do pórtico de y = 5 ou das terças de x = 1,5 e 4,5: o contorno inteiro a 1 kN/m, medido na inclinação, chega às peças."""
    from tests.test_aberturas_cobertura_as9d import _cantos as cantos
    parede = {"parede": cj.OUTRA_PAREDE, "parede_peso": 1.0, "parede_altura": 1.0}
    casos = [(cantos(2.0, 4.0, 5.0 - d, 7.0 - d), 4.0 + 4.0 * R)]
    if d < 0.10:
        casos.append((cantos(1.5 - d, 4.5 + d, 6.5, 8.5), 4.0 + 2 * (3.0 + 2 * d) * R))
    for pontos, total in casos:
        _p, e, _t, _c = _com_vao(pontos, **VOLTA, **parede)
        assert _soma(e) == pytest.approx((total, 0.0), abs=1e-4) and csd.do_edificio(e)[1] == []


def test_na_cobertura_pede_a_altura_e_avisa_da_carga_em_dobro():
    with pytest.raises(cm.ComandoRecusado, match="digite a altura"):
        _com_vao(VAO, borda_baixo=cj.PAREDE, parede_altura=0.0)
    _p, e, _t, c = _com_vao(VAO, **VOLTA)
    assert not any("contada duas vezes" in x for x in ac.avisos(e))
    cm.aplicar(e, cm.alterar(e, _das(e, c)["B1"].id, carga_permanente=1.0))
    assert any("contada duas vezes" in x for x in ac.avisos(e))


def test_a_parede_da_cobertura_chega_a_verificacao_das_tercas_e_das_ligacoes():
    """A mureta pesa nas travessas, que a passam aos barrotes e eles às terças inteiras de baixo e de cima."""
    def obra(**v):
        p, e, t, c = _com_vao(VAO, **v)
        r = _verificador(p, e).resultado()
        apoio = next(b for b in _das(e, t).values() if abs(b.inicio[0] - 1.5) < 0.01 and min(b.inicio[1], b.fim[1]) < 7 < max(b.inicio[1], b.fim[1]))
        por = r.por_elemento()
        return por[apoio.id], por[_das(e, c)["B1"].id], max(x.aproveitamento for x in r.ligacoes)
    for antes, depois in zip(obra(), obra(**VOLTA, parede=cj.OUTRA_PAREDE, parede_peso=1.0, parede_altura=1.0)):
        assert depois > antes + 0.02


# --- tela e folha ---------------------------------------------------------------------------------------------------
def test_a_nota_da_folha_diz_as_pecas():
    from tests.test_prancha_steel_deck_as9j import _doc, _textos
    p, e, _c, (a,) = _piso(GRANDE, borda_baixo=cj.PAREDE, parede_altura=2.8)
    tudo = " ".join(" ".join(_textos(_doc(e, p, "Laje de steel deck - PN1"))).split())
    assert f"AP1: calculado com parede de bloco cerâmico 14 cm com 2,80 m de altura sobre {_das(e, a)['B1'].nome} (0,77 tf/m)" in tudo


def test_pela_vista_de_trabalho(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    p, e, _c, _a = _piso()
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.show()
    janela.definir_projeto(p)
    w = janela.abrir_macro_metalica(cj.VAZAR)
    qtbot.waitExposed(w)
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Cobertura"))
    w._pontos_marcados(w.quadro.ferramenta, [(2.0, 1.5, H), (4.0, 3.5, H)])
    campos, antes = w.painel.campos, len(w.quadro.previa)
    assert campos["parede"].isHidden() and campos["guarda_uso"].isHidden()
    campos["borda_baixo"].setCurrentIndex(1)
    campos["borda_baixo"].activated.emit(1)                 # como o clique na lista
    assert not campos["parede"].isHidden() and campos["parede_peso"].isHidden() and campos["guarda_uso"].isHidden()
    assert "digite a altura" in w.painel.resumo.text()
    campos["parede_altura"].editor.selectAll()
    qtbot.keyClicks(campos["parede_altura"].editor, "2,80")
    assert "Parede de bloco cerâmico 14 cm com 2,80 m de altura embaixo (0,77 tf/m)." in w.painel.resumo.text() and len(w.quadro.previa) > antes
    assert w.aplicar_macro() and len(_da_borda(e)) == 1
