"""AS.9s: aberturas no steel deck e nos painéis de piso (D-3906 a D-3909).

Oráculos à mão na área de 12 × 5 m de `test_laje_steel_deck_as9f`: vigas ao longo de y em x = 0 (V1), 6 (V6) e 12 m (V2), chapas ao longo de x. A largura de través do vão é a
medida em y. Limites de 30 e 70 cm da SCI P300, na AD 447; vãos próximos pelo SMD TGN 5.6."""
import copy
import math

import pytest

from estructo.modelo import aberturas_piso as ap
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import cargas_steel_deck as csd
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import produtos_fechamento as pr
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from estructo.modelo.perfis_metalicos import perfil
from tests.test_laje_steel_deck_as9f import G, Q, _deck, _fz, _por_apoio, _portico_carregado, _viga
from tests.test_macros_metalicas_met20d import H, _das, _galpao, _por


def _cantos(x0, x1, y0, y1, z=H):
    return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]


GRANDE = _cantos(2.0, 4.0, 1.5, 3.5)


def _piso(*vaos, area=None, vigas=(6.0,), **valores):
    p, e = _galpao()
    for x in vigas:
        _viga(e, x)
    c = _deck(e, **(area or {}))
    return p, e, c, [_por(e, cj.VAZAR, v, normal=(0.0, 0.0, 1.0), **valores) for v in vaos]


def _face(e, c):
    return fc.paginar(e, c).faces[0]


# --- o que o vão pede -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("largura, comprimento, classe", [(0.30, 1.50, ap.SEM_REFORCO), (0.32, 0.20, ap.REFORCO), (0.70, 1.50, ap.REFORCO), (0.72, 0.30, ap.REQUADRO)])
def test_so_a_largura_de_traves_decide(largura, comprimento, classe):
    _p, e, c, (a,) = _piso(_cantos(2.0, 2.0 + comprimento, 1.5, 1.5 + largura))
    (x,) = _face(e, c).domos
    assert (x.classe, x.largura, x.comprimento) == (classe, pytest.approx(largura), pytest.approx(comprimento))
    assert bool(a.barras) == (classe == ap.REQUADRO)


def test_painel_sem_concreto_pede_requadro_acima_de_30_cm():
    painel = {"linha": pr.WALL, "produto": "Painel Wall 1,20 × 2,50 m", "espessura": "55 mm"}
    for largura, classe in ((0.30, ap.SEM_REFORCO), (0.40, ap.REQUADRO)):
        _p, e, c, _a = _piso(_cantos(2.0, 3.0, 1.5, 1.5 + largura), area=painel)
        assert _face(e, c).domos[0].classe == classe


def test_vaos_proximos_contam_como_um_so():
    """0,30 e 0,30 m com 0,65 m de laje entre eles (menos de 0,666): de través, 1,25 m. Com 0,67 m, cada um conta sozinho. Em vãos de laje diferentes, também."""
    def classes(*vaos, **k):
        _p, e, c, _a = _piso(*vaos, **k)
        return [x.classe for x in _face(e, c).domos]
    assert classes(_cantos(2.0, 2.3, 1.5, 1.8), _cantos(2.0, 2.3, 2.45, 2.75)) == [ap.REQUADRO] * 2
    assert classes(_cantos(2.0, 2.3, 1.5, 1.8), _cantos(2.0, 2.3, 2.47, 2.77)) == [ap.SEM_REFORCO] * 2
    assert classes(_cantos(2.0, 2.3, 1.5, 1.8), _cantos(8.0, 8.3, 2.1, 2.4)) == [ap.SEM_REFORCO] * 2
    # 0,60 m de largura: 1,5 × 0,60 = 0,90 m entre eles
    assert classes(_cantos(2.0, 2.3, 1.0, 1.6), _cantos(2.0, 2.3, 2.45, 2.55)) == [ap.REQUADRO] * 2


def test_o_segundo_vao_refaz_o_primeiro():
    _p, e, c, (a, b) = _piso(_cantos(2.0, 2.3, 1.5, 1.8), _cantos(2.0, 2.3, 2.2, 2.5))
    a = next(x for x in e.conjuntos_metalicos if x.id == a.id)
    assert len(a.barras) == len(b.barras) == 4
    cm.aplicar(e, cm.apagar(e, [*b.barras.values(), b.id]))
    a = next(x for x in e.conjuntos_metalicos if x.id == a.id)
    assert a.barras == {} and [x for x in e.barras_metalicas if x.funcao == bm.REQUADRO] == [] and _face(e, c).domos[0].classe == ap.SEM_REFORCO


# --- requadro -------------------------------------------------------------------------------------------------------
def test_requadro_de_viga_a_viga():
    _p, e, _c, (a,) = _piso(GRANDE)
    b, z = _das(e, a), H - perfil("W 200 × 15,0").h / 2000
    assert {k: (x.inicio, x.fim) for k, x in b.items()} == {
        "B1": ((0.0, 1.5, z), (6.0, 1.5, z)), "B2": ((0.0, 3.5, z), (6.0, 3.5, z)), "T1": ((2.0, 1.5, z), (2.0, 3.5, z)), "T2": ((4.0, 1.5, z), (4.0, 3.5, z))}
    assert all(x.funcao == bm.REQUADRO and x.articulada_inicio and x.articulada_fim for x in b.values())


def test_borda_junto_da_viga_vai_ao_eixo_dela():
    _p, e, c, (a,) = _piso(_cantos(0.08, 2.0, 1.5, 3.5))
    assert set(_das(e, a)) == {"B1", "B2", "T2"} and _face(e, c).domos[0].s0 == 0.0
    _p, e, c, (a,) = _piso(_cantos(5.0, 6.06, 1.5, 3.5))
    assert set(_das(e, a)) == {"B1", "B2", "T1"} and _face(e, c).domos[0].s1 == 6.0


def test_lado_sobre_a_viga_ao_longo_das_chapas_dispensa_o_barrote():
    p, e = _galpao()
    _viga(e, 6.0)
    from estructo.modelo import elementos as el
    e.pavimentos[-1].vigas.append(el.Viga(nome="VL", pontos=[(0.0, 1.5), (6.0, 1.5)], perfil="W 200 × 15,0"))
    _deck(e, sentido=cj.HORIZONTAL_DA_VISTA)
    a = _por(e, cj.VAZAR, GRANDE, normal=(0.0, 0.0, 1.0))
    assert set(_das(e, a)) == {"B2", "T1", "T2"}


@pytest.mark.parametrize("vao, texto", [
    (_cantos(5.0, 7.0, 1.5, 3.5), "V6 passa por"), (_cantos(2.0, 4.0, 4.0, 5.5), "passa da borda"), (_cantos(2.0, 4.0, 1.5, 3.5, H + 1), "não há steel deck"),
    (_cantos(2.0, 2.2, 1.5, 1.52), "pelo menos 5 cm"), ([(2.0, 1.5, H), (3.0, 2.5, H), (2.0, 3.5, H), (1.0, 2.5, H)], "está girado")])
def test_o_que_se_recusa(vao, texto):
    p, e, _c, _a = _piso()
    with pytest.raises(cm.ComandoRecusado, match=texto):
        _por(e, cj.VAZAR, vao, normal=(0.0, 0.0, 1.0))
    assert [c.tipo for c in e.conjuntos_metalicos if c.tipo == cj.VAZAR] == []


def test_no_balanco_nao_ha_viga_para_o_requadro():
    p, e = _galpao()
    e.pavimentos[-1].vigas = [v for v in e.pavimentos[-1].vigas if v.nome != "V2"]
    _viga(e, 10.0)
    _deck(e)
    with pytest.raises(cm.ComandoRecusado, match="não chega a uma viga"):
        _por(e, cj.VAZAR, _cantos(10.5, 11.5, 1.5, 3.5), normal=(0.0, 0.0, 1.0))


def test_repete_nos_pisos_e_vai_e_volta_do_arquivo():
    p, e, c, _a = _piso()
    area = copy.deepcopy(c)
    area.parametros.update(quantidade=2, afastamento=0.0001)
    vao = _por(e, cj.VAZAR, GRANDE, normal=(0.0, 0.0, 1.0))
    volta = de_dicionario(para_dicionario(p)).edificios[0]
    v = next(x for x in volta.conjuntos_metalicos if x.id == vao.id)
    assert v.barras == vao.barras and v.parametros == vao.parametros
    assert _face(volta, c).domos == _face(e, c).domos


def test_mover_refaz_os_barrotes_no_vao_novo_da_laje():
    _p, e, c, (a,) = _piso(_cantos(1.0, 3.0, 1.5, 3.5))
    cm.aplicar(e, cm.mover(e, [a.id, *a.barras.values()], 6.5, 0.0))
    b = _das(e, next(x for x in e.conjuntos_metalicos if x.id == a.id))
    assert sorted((x.inicio[0], x.fim[0]) for k, x in b.items() if k[0] == "B") == [(6.0, 12.0)] * 2
    assert ap.avisos(e) == []


# --- chapas e carga -------------------------------------------------------------------------------------------------
def test_o_vao_sai_das_chapas_e_do_concreto():
    _p, e, c, _a = _piso(GRANDE)
    p = fc.paginar(e, c)
    assert p.area == pytest.approx(60 - 4) and p.concreto == pytest.approx(56 * 0.1125) and sum(x.area for x in p.chapas) == pytest.approx(56)
    assert p.arremates()["Contorno das aberturas"] == pytest.approx(8.0)


def test_com_requadro_a_laje_acaba_nas_travessas():
    """Nos 2 m do vão a laje vai de V1 (0) a T1 (2) e de T2 (4) a V6 (6) e V2 (12); nos outros 3 m, de V1 a V6 e V2."""
    _p, e, _c, (a,) = _piso(GRANDE)
    area = {k: v[1] / Q for k, v in _por_apoio(e).items()}
    t1, t2 = (_das(e, a)[k].nome for k in ("T1", "T2"))
    assert area == pytest.approx({"V1": 3 * 3 + 1 * 2, t1: 1 * 2, t2: 1 * 2, "V6": 6 * 3 + 4 * 2, "V2": 3 * 3 + 3 * 2})
    assert sum(area.values()) == pytest.approx(60 - 4)
    assert csd.do_edificio(e)[1] == []


def test_sem_requadro_a_carga_fica_inteira():
    for largura in (0.30, 0.60):
        _p, e, _c, _a = _piso(_cantos(2.0, 4.0, 1.5, 1.5 + largura))
        assert {k: v[1] / Q for k, v in _por_apoio(e).items()} == pytest.approx({"V1": 15, "V6": 30, "V2": 15})


def test_vao_encostado_na_viga():
    """De V1 (0) a 2 m: nos 2 m de través, V1 não recebe laje; T2 e as outras, de 2 a 12 m."""
    _p, e, _c, (a,) = _piso(_cantos(0.0, 2.0, 1.5, 3.5))
    area = {k: v[1] / Q for k, v in _por_apoio(e).items()}
    assert area == pytest.approx({"V1": 9, _das(e, a)["T2"].nome: 2 * 2, "V6": 18 + 2 * (2 + 3), "V2": 15}) and sum(area.values()) == pytest.approx(56)


def test_a_carga_do_requadro_chega_as_vigas_no_portico():
    """Cada travessa leva 2 m² e entrega 1 m² a cada barrote, em x = 2 e 4 dos 6 m: simétrico, 1 m² em cada ponta. V1 e V6 recebem 2 m² a mais cada uma dos barrotes."""
    p, e, _c, (a,) = _piso(GRANDE)
    snap = _portico_carregado(p, e)
    assert not [m for m in snap.mensagens if getattr(m, "gravidade", "") == "erro"] if hasattr(snap, "mensagens") else True
    b = _das(e, a)
    assert [_fz(snap, b[k], "Variável") for k in ("T1", "T2")] == pytest.approx([2 * Q] * 2, rel=1e-4)
    assert [_fz(snap, b[k], "Permanente") for k in ("T1", "T2")] == pytest.approx([2 * G] * 2, rel=1e-4)


# --- armadura de reforço --------------------------------------------------------------------------------------------
def test_barras_das_faixas_por_equilibrio():
    """Vão de 0,60 m, MF-75 de 0,80 mm (1112 mm²/m, fy 280, centro a 37,49 mm), laje de 15 cm e C25, barra a 2,5 cm do fundo.
    N = 0,1·1112·280/1,1/100 = 283,05 kN/m; fcd do bloco 0,85·25/1,4 = 15.179 kN/m². A largura de 1,20 m (vão e duas faixas de 0,30) resiste a
    1,2·283,05·(0,1125 − 0,0093) = 35,05 kN·m. As duas faixas, com a mesma fôrma e As a 0,150 − 0,025 − 0,00625 = 0,11875 m, têm de chegar lá: com 4,51 cm², F = 196,2 kN, a = 366,0/(0,6·15179) = 4,02 cm e 169,8·0,0924 + 196,2·0,0987 = 35,05 kN·m."""
    from estructo.aco import reforco_vaos_deck as rv
    n, fcd = 1112 * 280 / 1.1 / 1000, 0.85 * 25000 / 1.4
    achado = rv.nas_faixas(0.60, n, 0.15 - 0.03749, 0.11875, 0.075, fcd)
    forca = achado * 50 / 1.15
    a = (0.6 * n + forca) / (0.6 * fcd)
    assert a < 0.075 and 0.6 * n * (0.15 - 0.03749 - a / 2) + forca * (0.11875 - a / 2) == pytest.approx(1.2 * n * (0.15 - 0.03749 - n / fcd / 2), rel=1e-9)
    assert 1.2 * n * (0.15 - 0.03749 - n / fcd / 2) == pytest.approx(35.05, abs=0.01) and achado == pytest.approx(4.51, abs=0.01)
    assert rv.nas_faixas(0.60, n, 0.11, 0.11875, 0.03, fcd) is None                  # 3 cm de concreto não equilibram a fôrma e as barras


def test_momento_na_borda_de_traves():
    """10 kN/m² em nervuras cortadas de 2 m: 10 kN/m na borda. Viga de 0,90 m entre os meios das faixas, com a carga nos 0,60 do meio: reação 3 kN,
    M = 3·0,45 − 10·0,30²/2 = 0,90 kN·m."""
    from estructo.aco import reforco_vaos_deck as rv
    assert rv.momento_da_borda(10.0, 2.0, 0.60) == pytest.approx(3 * 0.45 - 10 * 0.3 ** 2 / 2)


def test_cortante_das_faixas():
    """Laje de 6 m com o vão de 2 a 4 m e 10 kN/m²: 30 kN/m da faixa, e 10 kN/m em x = 2 e em x = 4, que somam 10·4/6 + 10·2/6 = 10 kN/m no apoio."""
    from estructo.aco import reforco_vaos_deck as rv
    assert rv.cortante_das_faixas(10.0, (0.0, 6.0), 2.0, 4.0) == pytest.approx(40.0)
    assert rv.cortante_das_faixas(10.0, (0.0, 6.0), 0.0, 3.0) == pytest.approx(30 + 15 * 3 / 6)


def _armadura(*vaos, **area):
    from estructo.aco import armadura_laje_mista as al
    _p, e, _c, _a = _piso(*vaos, area=area, vigas=(3.0, 6.0, 9.0))
    (x,) = al.do_edificio(e)
    return e, x


def test_vao_medio_ganha_barras_de_viga_a_viga_e_de_traves():
    _e, x = _armadura(_cantos(1.0, 2.0, 1.5, 2.1))
    (r,) = x.reforcos
    assert r.nomes == ("AP1",) and r.avisos == () and {(a, b) for _t, a, b in r.longas} == {(0.0, 3.0)}
    # nas nervuras inteiras de cada lado, com o centro a múltiplos da largura útil sobre as ondas
    t0, t1, *_v = r.vao
    esquerda, direita = [t for t, *_x in r.longas if t < t0], [t for t, *_x in r.longas if t > t1]
    assert len(esquerda) == len(direita) and max(esquerda) > t0 - 0.30 and min(direita) < t1 + 0.30
    assert len(r.longas) * math.pi / 4 * (r.phi / 10) ** 2 >= r.necessaria > 4.0 and len(r.curtas) == 4
    assert all(s < 1.0 or s > 2.0 for s, *_x in r.curtas)
    assert x.massa_barras > r.massa > 0


def test_pequeno_e_com_requadro_nao_pedem_armadura():
    for vao in (_cantos(1.0, 2.0, 1.5, 1.8), _cantos(1.0, 2.0, 1.5, 3.5)):
        assert _armadura(vao)[1].reforcos == []


def test_as_barras_sobre_as_vigas_nao_param_na_borda_do_vao():
    """V3, V6 e V9 continuam com as barras nos 5 m; as travessas não ganham barra. Contorno livre: 34 m da área e 6 m do vão."""
    _e, x = _armadura(_cantos(1.0, 2.0, 1.5, 3.5))
    assert {a.nome for a in x.apoios} == {"V3", "V6", "V9"} and sum(a.t1 - a.t0 for a in x.apoios) == pytest.approx(15.0)
    assert x.borda == pytest.approx(34 + 6) and x.area == pytest.approx(58)


# --- laje e viga mista ----------------------------------------------------------------------------------------------
def test_a_laje_se_verifica_nos_vaos_curtos_junto_do_requadro():
    from estructo.aco import laje_mista as lm
    _p, e, _c, _a = _piso(_cantos(2.0, 4.0, 0.0, 5.0 - 0.8), area={"espessura": "0,95 mm"})
    (r,) = lm.do_edificio(e)
    assert r.maior_vao == pytest.approx(6.0) and "a chapa com menos de dois apoios" not in r.sem_verificar


def test_o_vao_reduz_a_largura_da_viga_mista():
    """V6 de 5 m: largura efetiva de 5/8 = 0,625 m de cada lado. Com um vão a 0,40 m dela, 0,40 daquele lado."""
    from estructo.modelo import vigas_mistas as mistas
    for vaos, largura in (((), 1.25), ((_cantos(5.3, 5.6, 1.5, 1.8),), 1.025)):
        _p, e, _c, _a = _piso(*vaos, area={"viga_mista": True})
        v6 = next(v for v in e.pavimentos[-1].vigas if v.nome == "V6")
        x = mistas.do_vao(next(ts for (i, _o), ts in mistas.por_peca(e).items() if i == v6.id), 0.0, 5.0)
        assert x.motivo == "" and x.laje.b == pytest.approx(largura)


def test_a_travessa_nao_leva_pino():
    from estructo.modelo import vigas_mistas as mistas
    _p, e, _c, (a,) = _piso(GRANDE, area={"viga_mista": True})
    ts, avisos = mistas.trechos(e)
    ids = set(a.barras.values())
    assert avisos == [] and all(not t.linhas for t in ts if t.apoio.id in ids) and sum(1 for t in ts if t.apoio.id in ids) == 2


# --- avisos ---------------------------------------------------------------------------------------------------------
def test_avisa_quando_o_vao_deixa_de_valer():
    _p, e, c, (a,) = _piso(GRANDE)
    assert ap.avisos(e) == []
    v6 = next(v for v in e.pavimentos[-1].vigas if v.nome == "V6")
    v6.pontos = [(5.0, 0.0), (5.0, 5.0)]
    assert len(ap.avisos(e)) == 1 and "não está no lugar (B1, B2)" in ap.avisos(e)[0]
    e.conjuntos_metalicos.remove(next(x for x in e.conjuntos_metalicos if x.id == c.id))
    assert "não vale mais" in ap.avisos(e)[0]


def test_sem_requadro_por_escolha_sai_dito():
    _p, e, c, (a,) = _piso(GRANDE, requadro=cj.NUNCA)
    assert a.barras == {} and any("sem requadro" in x for x in fc.paginar(e, c).avisos) and sum(v[1] for v in _por_apoio(e).values()) == pytest.approx(60 * Q)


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
    w._pontos_marcados(w.quadro.ferramenta, [(2.0, 1.5, H), (4.0, 2.0, H)])
    assert w.macro.nome == "AP1" and w.macro.barras == {} and "Com armadura" in w.painel.resumo.text() and w.painel.botao_soltar.isHidden()
    w.painel.campos["comprimento"].definir_valor(2.0)
    assert w.aplicar_macro() and set(w.macro.barras) == {"B1", "B2", "T1", "T2"} and "Com requadro" in w.painel.resumo.text()
    w.apagar_macro()
    assert not [b for b in e.barras_metalicas if b.funcao == bm.REQUADRO] and [c.tipo for c in e.conjuntos_metalicos] == [cj.AREA]


# --- prancha --------------------------------------------------------------------------------------------------------
def test_a_planta_mostra_os_vaos_as_barras_e_o_requadro():
    from tests.test_prancha_steel_deck_as9j import _doc, _textos
    p, e, _c, (a, _b) = _piso(_cantos(0.8, 2.2, 1.2, 3.4), _cantos(7.0, 8.0, 1.5, 2.1), vigas=(3.0, 6.0, 9.0))
    textos = _textos(_doc(e, p, "Laje de steel deck - PN1"))
    tudo = " ".join(" ".join(textos).split())
    assert "AP1" in textos and "1400 × 2200" in textos and "AP2" in textos and "1000 × 600" in textos
    assert {"AP1-B1", "AP1-B2", "AP1-T1", "AP1-T2"} <= {t.split("  ")[0] for t in textos if t.startswith("AP1-")}
    assert "depois da cura" in tudo and "requadro de aço montado antes da fôrma" in tudo and sum("C=300" in t for t in textos) == 2


def test_a_paginacao_dos_paineis_mostra_o_vao_e_o_requadro():
    from tests.test_prancha_steel_deck_as9j import _doc, _textos
    painel = {"linha": pr.WALL, "produto": "Painel Wall 1,20 × 2,50 m", "espessura": "55 mm"}
    p, e, _c, _v = _piso(_cantos(0.8, 2.2, 1.2, 3.4), _cantos(7.8, 8.8, 1.5, 1.7), area=painel, vigas=(2.5, 5.0, 7.5, 10.0))
    textos = _textos(_doc(e, p, "Paginação dos painéis - PN1"))
    assert "AP1" in textos and "1400 × 2200" in textos and any("AP2" in t and "1000 × 200" in t for t in textos)
    assert {"AP1-B1", "AP1-B2", "AP1-T1", "AP1-T2"} <= set(textos) and any("Requadro dos vãos: W 200 × 15,0" in t for t in textos)
