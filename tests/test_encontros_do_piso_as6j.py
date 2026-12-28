"""AS.6j (D-4433 a D-4438): a abertura na junta das peças e o piso que se refaz por causa de outra peça. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import copy
import math

import pytest

from estructo.aco import conferencia_modelo as cf
from estructo.cargas import pisos_metalicos as pc
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import edicoes_no_piso as ep
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import macros_piso as mp
from estructo.modelo import pecas_soldadas as ps
from tests.test_abertura_poligonal_as6e import _com, _de_cima, _piso, _rodapes
from tests.test_encontros_antigos_do_piso_as6h import XADREZ, _atual, _encontros, _ligar_na_de_dentro, _ret, _verticais, _vigas_em_trechos
from tests.test_macros_metalicas_met20d import _por
from tests.test_piso_metalico_as6 import CANTOS, COTA, PERFIL, _mezanino, _pecas

# 4 m de piso em peças de até 1 m com 5 mm entre elas: quatro de (4 − 3 · 0,005) / 4 = 0,99625 m, com as juntas em 0,99625 a 1,00125; 1,9975 a 2,0025 e
# 2,99875 a 3,00375 m

def _resolvido(e, c):
    return mp.resolver(_atual(e, c), cj.conferir(c.tipo, c.parametros), e)


def _sem_rodape(s, e, c) -> float:
    """m do contorno das aberturas sem rodapé encostado."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    tem = unary_union([_de_cima(q).buffer(0.008) for q in _rodapes(e, _atual(e, c)).values()])
    return sum(Polygon([s.ponto(*p)[:2] for p in q.exterior.coords]).exterior.difference(tem).length for q in s.aberturas)


# --- D-4433: a borda da abertura na junta ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("v", [{}, XADREZ])
@pytest.mark.parametrize("marcada, fica, aviso", [(0.998, 1.00125, ""), (0.99625, 1.00125, ""), (0.970, 1.00125, "31 mm"), (0.940, 0.940, ""), (1.00125, 1.00125, "")])
def test_a_borda_de_cima_vai_ate_a_peca_do_outro_lado(marcada, fica, aviso, v):
    """Da borda em 0,970 à junta sobrariam 26 mm de peça: a borda anda 1001,25 − 970 = 31 mm. Em 0,940 sobram 56 mm, mais que os 50 mm do retalho, e nada muda."""
    _p, e, c = _piso(_ret(1.8, 0.4, 2.6, marcada), rodape=100.0, **v)
    s = _resolvido(e, c)
    assert s.aberturas[0].bounds == pytest.approx((1.8, 0.4, 2.6, fica), abs=1e-6)
    avisos = [a for a in s.avisos if "junta das peças" in a]
    assert [aviso in a for a in avisos] == ([True] if aviso else [])
    # a chapa em que o rodapé se solda fica logo atrás dele, em todo o contorno; só a espessura dele falta nos cantos
    assert _sem_rodape(s, e, c) < 0.02
    assert not [p for p in s.pecas for q in s.aberturas if p.forma.intersection(q).area > 1e-7]
    assert _encontros(e, c) == []


@pytest.mark.parametrize("marcada, fica", [(0.999, 0.99625), (1.030, 0.99625), (1.060, 1.060)])
def test_a_borda_de_baixo_vai_para_o_outro_lado(marcada, fica):
    _p, e, c = _piso(_ret(1.8, marcada, 2.6, 1.7), rodape=100.0)
    s = _resolvido(e, c)
    assert s.aberturas[0].bounds == pytest.approx((1.8, fica, 2.6, 1.7), abs=1e-6) and _sem_rodape(s, e, c) < 0.02


def test_a_junta_atravessada_ao_vao():
    """Peças de até 3 m num piso de 6 m: a emenda fica no eixo da viga do meio, em x = 3,00, com a junta de 2,9975 a 3,0025 m."""
    _p, e, c = _piso(_ret(1.8, 1.2, 2.97, 1.8), comprimento=3.0, rodape=100.0)
    s = _resolvido(e, c)
    assert s.aberturas[0].bounds == pytest.approx((1.8, 1.2, 3.0025, 1.8), abs=1e-6)


def test_o_circulo_e_o_lado_de_vies_ficam_onde_estao():
    for forma in ([(2.2, 0.7), (2.2, 0.998)], [(1.8, 0.4), (2.6, 0.4), (2.6, 0.990), (1.8, 0.940)]):
        _p, e, c = _piso(forma)
        assert not [a for a in _resolvido(e, c).avisos if "junta das peças" in a]


def test_as_cargas_continuam_na_area_que_sobra():
    """A abertura de 0,8 m por 0,57 m passa a 0,8 · 0,60125. Área das peças: 6 · (4 − 0,015) − (0,8 · (0,99625 − 0,4)) = 23,433 m², e toda ela pesa nas vigas."""
    _p, e, c = _piso(_ret(1.8, 0.4, 2.6, 0.970), comprimento=6.0)
    area = lambda: sum(q.area for q in _pecas(e, _atual(e, c)).values())
    assert area() == pytest.approx(23.433, abs=0.001)
    _por(e, cj.GUARDA_CORPO, base=[c.id])                     # os montantes recortam a peça, e a conta das cargas olha a abertura marcada
    assert sum(x.total("Variável") for x in pc.cargas(e)) == pytest.approx(cj.conferir(cj.PISO, c.parametros)["variavel"] * area(), rel=1e-6)


# --- D-4434: o requadro de perfil trocado à mão --------------------------------------------------------------------------------------------
def _levar(e, sobe, tambem=()):
    """Todas as vigas do `_vigas_em_trechos` `sobe` m para cima, num comando só, com as barras de ids `tambem`."""
    entradas = []
    for b in e.barras_metalicas:
        if b.nome.startswith(("BB", "M")) or b.id in tambem:
            n = copy.deepcopy(b)
            n.inicio, n.fim = ((*p[:2], round(p[2] + sobe, 6)) for p in (b.inicio, b.fim))
            entradas.append(cm.Entrada(b.id, "BarraMetalica", "", antes=copy.deepcopy(b), depois=n))
    return cm.Diferenca("Mover", e.id, (), tuple(entradas), ())


@pytest.mark.parametrize("junto", [False, True])
@pytest.mark.parametrize("sobe", [0.10, -0.05])
def test_o_requadro_de_perfil_trocado_acompanha_o_piso(sobe, junto):
    """W 200 no lugar do W 150 da macro, de eixo a 100 mm da face de cima das vigas: em 3,00 m ele está em 2,90, e o piso leva os dois. Movida também a barra, no
    mesmo comando, ela não sobe duas vezes."""
    e = _vigas_em_trechos(PERFIL, PERFIL)
    c = _com(e, _por(e, cj.PISO, CANTOS, requadro=cj.SEMPRE), _ret(1.8, 1.1, 2.5, 2.0))
    ids = [_atual(e, c).barras[k] for k in ("A1L1", "A1T1")]
    barras = lambda: [next(b for b in e.barras_metalicas if b.id == i) for i in ids]
    for b in barras():
        b.perfil, b.inicio, b.fim = PERFIL, (*b.inicio[:2], COTA - 0.10), (*b.fim[:2], COTA - 0.10)
    cm.aplicar(e, lm.ajustar_ligacoes(e, _levar(e, sobe, ids if junto else ())))
    assert _resolvido(e, c).O[2] == pytest.approx(COTA + sobe)
    for b in barras():
        assert b.perfil == PERFIL and b.inicio[2] == b.fim[2] == pytest.approx(COTA + sobe - 0.10, abs=1e-6)


def test_o_piso_que_nao_muda_de_cota_nao_mexe_na_altura_dada_a_mao():
    _p, e, c = _piso(_ret(0.3, 1.1, 1.1, 2.0))
    b = next(q for q in e.barras_metalicas if q.id == c.barras["A1L1"])
    b.perfil, b.inicio, b.fim = PERFIL, (*b.inicio[:2], 2.88), (*b.fim[:2], 2.88)
    antes = _verticais(e, c)
    _ligar_na_de_dentro(e)
    b = next(q for q in e.barras_metalicas if q.id == b.id)
    assert _verticais(e, c) != antes and (b.perfil, b.inicio[2], b.fim[2]) == (PERFIL, 2.88, 2.88)


# --- D-4435: o aviso do grampo ---------------------------------------------------------------------------------------------------------------
def _tira(**v):
    """Abertura de fora a fora, de y = 0,095 a 0,80 m: a primeira peça é uma tira de 95 mm com um parafuso em cada viga, no meio dela."""
    e = _mezanino()[1]
    return e, _com(e, _por(e, cj.PISO, CANTOS, **{**XADREZ, "requadro": cj.SEM_REQUADRO, **v}), _ret(-0.1, 0.095, 6.1, 0.80))


def _lancar_viga(e, y):
    b = bm.BarraMetalica("VS", inicio=(1.5, y, COTA - 0.10), fim=(3.0, y, COTA - 0.10), perfil=PERFIL, funcao="Barra")
    e.barras_metalicas.append(b)
    viga = next(q.id for q in e.pavimentos[1].vigas if q.pontos[0][0] == 1.5)
    dif = lm.ajustar_ligacoes(e, lm.lancar(e, [lm.LigacaoMetalica(tipo=lm.SIMPLES, pecas=[b.id, viga], parametros={"diametro": '1/2"'})]))
    cm.aplicar(e, dif)
    return dif


def test_a_ligacao_que_tira_o_lugar_do_parafuso_avisa():
    """A alma e a chapa da ligação tomam da tira de 95 mm o único lugar do parafuso dela na viga de x = 1,50 m."""
    e, c = _tira()
    antes = len([q for q in _verticais(e, c) if q[1] < 0.095])
    dif = _lancar_viga(e, 0.0475)
    assert len([q for q in _verticais(e, c) if q[1] < 0.095]) == antes - 1
    assert dif.avisos == ("PM1 ficou sem lugar para 1 parafuso em PL1.1: prenda essa ponta na obra.",)
    assert dif.inversa().avisos == ()


def test_sem_perder_parafuso_nao_ha_aviso():
    e, _c = _tira()
    dif = _lancar_viga(e, 2.5)                                # os de lá andam para o lado
    assert any(x.tipo == "ParafusosMetalicos" for x in dif.alterados) and dif.avisos == ()


def test_quem_ja_estava_sem_lugar_nao_avisa_de_novo():
    e, _c = _tira()
    _lancar_viga(e, 0.0475)
    assert _lancar_viga(e, 2.5).avisos == ()


def test_o_piso_que_nao_se_refaz_avisa(monkeypatch):
    e, _c = _tira()
    monkeypatch.setattr(mp, "piso", lambda *_a: (_ for _ in ()).throw(cj.ConjuntoInvalido("sem apoio")))
    assert _lancar_viga(e, 0.0475).avisos == ("PM1 ficou como estava: sem apoio.",)


def test_o_aviso_aparece_na_barra_depois_do_texto_do_comando(qtbot):
    """O texto de quem deu o comando sai na hora e o aviso vem em seguida, também para as outras janelas."""
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    p, e = _mezanino()
    c = _com(e, _por(e, cj.PISO, CANTOS, **{**XADREZ, "requadro": cj.SEM_REQUADRO}), _ret(-0.1, 0.095, 6.1, 0.80))
    b = bm.BarraMetalica("VS", inicio=(1.5, 0.0475, COTA - 0.10), fim=(3.0, 0.0475, COTA - 0.10), perfil=PERFIL, funcao="Barra")
    e.barras_metalicas.append(b)
    j.definir_projeto(p)
    viga = next(q.id for q in e.pavimentos[1].vigas if q.pontos[0][0] == 1.5)
    textos = []
    j.ligacoes.avisou.connect(textos.append)
    assert j._executar_dominio(lm.lancar(e, [lm.LigacaoMetalica(tipo=lm.SIMPLES, pecas=[b.id, viga], parametros={"diametro": '1/2"'})]))  # noqa: SLF001
    j.statusBar().showMessage("Criar ligação")
    aviso = f"{c.nome} ficou sem lugar para 1 parafuso em PL1.1: prenda essa ponta na obra."
    qtbot.waitUntil(lambda: textos == [aviso], timeout=3000)
    assert j.statusBar().currentMessage() == aviso


# --- D-4436: a chapa mudada à mão ------------------------------------------------------------------------------------------------------------
def test_o_aco_e_os_furos_dados_a_mao_ficam():
    """Um furo de 60 mm em (4,20; 2,40) da planta, um oblongo em (4,60; 2,40) e o aço de uma peça e de todos os rodapés: tudo continua no lugar."""
    _p, e, c = _piso(_ret(0.3, 1.1, 1.1, 2.0), rodape=100.0)
    peca = next(q for q in _pecas(e, c).values() if q.origem[0] < 4.2 and q.origem[1] < 2.4 < q.origem[1] + 1.0)
    no_piso = lambda q, x, y: (x - q.origem[0], y - q.origem[1])
    peca.aco, peca.furos, peca.oblongos = "ASTM A572 Gr. 50", [(*no_piso(peca, 4.2, 2.4), 60.0)], [(*no_piso(peca, 4.6, 2.4), 14.0, 40.0, 0.0)]
    for q in _rodapes(e, c).values():
        q.aco = "ASTM A572 Gr. 50"
    antes, da_peca = _verticais(e, c), peca.id
    dif = _ligar_na_de_dentro(e)
    assert _verticais(e, c) != antes and dif.avisos == ()
    agora = _atual(e, c)
    q = next(x for x in e.chapas_metalicas if x.id == da_peca)
    assert q.aco == "ASTM A572 Gr. 50" and [x.aco for x in _pecas(e, agora).values()].count("ASTM A572 Gr. 50") == 1
    assert [(q.origem[0] + x, q.origem[1] + y, d) for x, y, d in q.furos] == [pytest.approx((4.2, 2.4, 60.0))]
    assert [(q.origem[0] + x, q.origem[1] + y, *r) for x, y, *r in q.oblongos] == [pytest.approx((4.6, 2.4, 14.0, 40.0, 0.0))]
    assert {x.aco for x in _rodapes(e, agora).values()} == {"ASTM A572 Gr. 50"}


def test_o_furo_sobe_com_o_piso():
    e = _vigas_em_trechos(PERFIL, PERFIL)
    c = _por(e, cj.PISO, CANTOS)
    q = next(iter(_pecas(e, c).values()))
    q.furos = [(0.7, 0.5, 60.0)]
    dif = lm.ajustar_ligacoes(e, _levar(e, 0.10))
    cm.aplicar(e, dif)
    assert next(x for x in e.chapas_metalicas if x.id == q.id).furos == [(0.7, 0.5, 60.0)] and dif.avisos == ()


def test_a_espessura_e_a_forma_voltam_com_aviso():
    _p, e, c = _piso(_ret(0.3, 1.1, 1.1, 2.0), rodape=100.0)
    pecas = list(_pecas(e, c).values())
    grossa, cortada = pecas[-1], pecas[-2]
    era, forma = grossa.espessura, list(cortada.contorno)
    x1, y1 = (max(p[k] for p in forma) for k in (0, 1))
    grossa.espessura = 2 * era
    cortada.contorno = [q for p in forma for q in ([(x1 - 0.1, y1), (x1, y1 - 0.1)] if p == (x1, y1) else [p])]
    dif = _ligar_na_de_dentro(e)
    assert dif.avisos == (f"{grossa.nome}: a espessura mudada à mão se perdeu ao refazer o piso.", f"{cortada.nome}: a forma mudou ao refazer o piso. Se ela tinha sido alterada à mão, confira.")
    por_id = {x.id: x for x in e.chapas_metalicas}
    assert por_id[grossa.id].espessura == era and por_id[cortada.id].contorno == forma


@pytest.mark.parametrize("v", [{}, XADREZ, {"comprimento": 3.0}])
def test_o_piso_intocado_nao_avisa_nada(v):
    """O guarda-corpo recorta as peças nos montantes e a viga que anda muda a emenda e o vão: nada disso foi feito à mão."""
    e = _vigas_em_trechos(PERFIL, PERFIL)
    c = _com(e, _por(e, cj.PISO, CANTOS, **v), _ret(1.8, 1.1, 2.5, 2.0))
    g = cj.ConjuntoMetalico("GC1", cj.GUARDA_CORPO, [], base=[c.id], parametros={"onde": cj.BORDAS_E_ABERTURAS})
    for passo in (0.0, 0.8):                                  # lançado e depois mudado
        g = copy.deepcopy(g)
        g.parametros.update({"vao_poste": passo} if passo else {})
        dif = cj.lancar(e, g)
        assert dif.avisos == () and any(x.tipo == "ChapaMetalica" for x in dif.alterados)
        cm.aplicar(e, dif)
        g = _atual(e, g)
    entradas = []
    for b in e.barras_metalicas:
        n = copy.deepcopy(b)
        for ponta in ("inicio", "fim") if b.nome.startswith(("BB", "M")) else ():
            if abs((p := getattr(n, ponta))[0] - 3.0) < 1e-6:
                setattr(n, ponta, (3.1, *p[1:]))
        if n != b:
            entradas.append(cm.Entrada(b.id, "BarraMetalica", "", antes=copy.deepcopy(b), depois=n))
    dif = lm.ajustar_ligacoes(e, cm.Diferenca("Mover", e.id, (), tuple(entradas), ()))
    assert any(x.tipo == "ConjuntoMetalico" for x in dif.alterados) and not [a for a in dif.avisos if "à mão" in a]


def test_a_forma_mudada_a_mao_avisa_tambem_ao_lancar_o_guarda_corpo():
    _p, e, c = _piso()
    q = list(_pecas(e, c).values())[-1]
    x1, y1 = (max(p[k] for p in q.contorno) for k in (0, 1))
    q.contorno = [r for p in q.contorno for r in ([(x1 - 0.3, y1), (x1, y1 - 0.3)] if p == (x1, y1) else [p])]
    dif = cj.lancar(e, cj.ConjuntoMetalico("GC1", cj.GUARDA_CORPO, [], base=[c.id], parametros={}))
    assert dif.avisos == (f"{q.nome}: a forma mudou ao refazer o piso. Se ela tinha sido alterada à mão, confira.",)


@pytest.mark.parametrize("eixo", [((10.0, 0.0), (10.0, 1.0)), ((0.0, 10.0), (1.0, 10.0))])
def test_o_piso_espelhado_guarda_os_furos_e_nao_avisa(eixo):
    """Furo em (4,20; 2,40), oblongo a 30° de X em (4,60; 2,40) e um escareado por cima. No espelho em x = 10 vão para x = 20 − 4,20 = 15,80 e 15,40 m, com o oblongo
    a 150°; no de y = 10, para y = 17,60 m, também a 150°."""
    _p, e, c = _piso(_ret(0.3, 1.1, 1.1, 2.0))
    q = next(q for q in _pecas(e, c).values() if q.origem[0] < 4.2 and q.origem[1] < 2.4 < q.origem[1] + 1.0)
    x, y = 4.2 - q.origem[0], 2.4 - q.origem[1]
    q.furos, q.oblongos, q.escareados = [(x, y, 20.0)], [(x + 0.4, y, 14.0, 40.0, 30.0)], [(x, y, 40.0, 90.0, ps.CHANFRO_NA_FRENTE)]
    tudo = [o.id for lista in (e.barras_metalicas, e.chapas_metalicas, e.parafusos_metalicos, e.soldas_metalicas, e.conjuntos_metalicos, e.pilares, e.pavimentos[1].vigas) for o in lista]
    cm.aplicar(e, cm.espelhar(e, tudo, *eixo, True))
    c = next(o for o in e.conjuntos_metalicos if o.tipo == cj.PISO)

    def furos():
        q = next(q for q in _pecas(e, _atual(e, c)).values() if q.furos)
        (a, b, d), (m, n, _l, _c, g), (*_onde, face) = q.furos[0], q.oblongos[0], q.escareados[0]
        rumo = [math.cos(math.radians(g)) * u + math.sin(math.radians(g)) * v for u, v in zip(q.u, q.v)]
        return (*q.ponto(a, b)[:2], *q.ponto(m, n)[:2], d, math.degrees(math.atan2(rumo[1], rumo[0])) % 180.0, q.normal[2] * (1 if face == ps.CHANFRO_NA_FRENTE else -1))
    onde = (15.8, 2.4, 15.4, 2.4) if eixo[0][0] else (4.2, 17.6, 4.6, 17.6)
    assert furos() == pytest.approx((*onde, 20.0, 150.0, furos()[-1]), abs=1e-5)
    face = furos()[-1]
    dif = cj.lancar(e, cj.ConjuntoMetalico("GC1", cj.GUARDA_CORPO, [], base=[c.id], parametros={}))
    cm.aplicar(e, dif)
    assert dif.avisos == () and furos() == pytest.approx((*onde, 20.0, 150.0, face), abs=1e-5)


def test_o_piso_ao_lado_que_se_refaz_tambem_avisa():
    """Os dois pisos dividem a barra do requadro da divisa; sem ela, o segundo se refaz e a espessura dada à mão volta à da macro."""
    e = _mezanino()[1]
    um = _com(e, _por(e, cj.PISO, [(0.0, 0.0, COTA), (6.0, 0.0, COTA), (6.0, 1.5, COTA), (0.0, 1.5, COTA)], requadro=cj.SEMPRE), _ret(1.8, 0.7, 2.6, 1.5))
    dois = _com(e, _por(e, cj.PISO, [(0.0, 1.5, COTA), (6.0, 1.5, COTA), (6.0, 4.0, COTA), (0.0, 4.0, COTA)], requadro=cj.SEMPRE), _ret(1.8, 1.5, 2.6, 2.3))
    q = list(_pecas(e, dois).values())[-1]
    q.espessura *= 2
    um = copy.deepcopy(_atual(e, um))
    um.parametros["requadro"] = cj.SEM_REQUADRO
    assert cj.lancar(e, um).avisos == (f"{q.nome}: a espessura mudada à mão se perdeu ao refazer o piso.",)


def test_o_chanfro_fica_na_peca_igual_e_avisa_na_que_mudou():
    """O guarda-corpo só da abertura recorta as peças em volta dela; a última, longe dela, não muda."""
    _p, e, c = _piso(_ret(1.8, 1.1, 2.5, 1.8))
    pecas = list(_pecas(e, c).values())
    chanfro = (0, 45.0, 3.0, ps.CHANFRO_NA_FRENTE)
    for q in pecas:
        q.bordas = [chanfro]
    dif = cj.lancar(e, cj.ConjuntoMetalico("GC1", cj.GUARDA_CORPO, [], base=[c.id], parametros={"onde": cj.SO_ABERTURAS}))
    cm.aplicar(e, dif)
    por_id = {x.id: x for x in e.chapas_metalicas}
    perderam = [q.nome for q in pecas if not por_id[q.id].bordas]
    assert por_id[pecas[-1].id].bordas == [chanfro] and perderam
    assert dif.avisos == (f"{', '.join(perderam)}: os chanfros mudados à mão se perderam ao refazer o piso.",)


def test_o_piso_refeito_pelo_painel_volta_ao_que_a_macro_da():
    _p, e, c = _piso(_ret(0.3, 1.1, 1.1, 2.0))
    q = list(_pecas(e, c).values())[-1]
    q.furos = [(0.3, 0.3, 60.0)]
    cm.aplicar(e, cj.lancar(e, copy.deepcopy(_atual(e, c))))
    assert next(x for x in e.chapas_metalicas if x.id == q.id).furos == []


def test_lancar_o_guarda_corpo_guarda_o_furo_e_o_perfil():
    _p, e, c = _piso(_ret(1.8, 1.1, 2.5, 2.0))
    q = list(_pecas(e, c).values())[-1]
    q.furos = [(0.3, 0.3, 60.0)]
    b = next(x for x in e.barras_metalicas if x.id == c.barras["A1L1"])
    b.perfil = PERFIL
    _por(e, cj.GUARDA_CORPO, base=[c.id])
    assert next(x for x in e.chapas_metalicas if x.id == q.id).furos == [(0.3, 0.3, 60.0)]
    assert next(x for x in e.barras_metalicas if x.id == b.id).perfil == PERFIL


# --- D-4437: o montante e a ponta recortada -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("fixacao, longe", [(cj.COM_PLACA, 0.1305), (cj.EM_CIMA, 0.1305 + 0.025)])
@pytest.mark.parametrize("vao", [0.5, 0.8, 1.2])
def test_o_montante_fora_da_mesa_recortada(vao, fixacao, longe):
    """Principais W 200 × 46,1, mesa de 203 mm; o recorte da mesa das vigas da borda passa 10 mm da mesa delas: 203/2 + 10 = 111,5 mm do eixo. Mais os 19 mm de borda
    mínima do parafuso de 1/2", nenhum furo fica a menos de 130,5 mm; o montante TQ 50 soldado tem 25 mm para cada lado."""
    e = _vigas_em_trechos("W 200 × 46,1", PERFIL)
    base = [b.id for b in e.barras_metalicas if b.nome.startswith("BB0")]
    g = _por(e, cj.GUARDA_CORPO, base=base, diametro='1/2"', vao_poste=vao, fixacao=fixacao)
    ids = set(g.barras.values())
    postes = [b.inicio[0] for b in e.barras_metalicas if b.id in ids and abs(b.fim[2] - b.inicio[2]) > 0.5]
    xs = [q[0] for q in _verticais(e, g)] if fixacao == cj.COM_PLACA else postes
    assert len(xs) >= 6 and min(abs(x - 1.5 * k) for x in xs for k in range(5)) >= longe - 1e-6
    postes.sort()
    assert max(b - a for a, b in zip(postes, postes[1:])) <= vao + 1e-6 or vao == 0.5
    if fixacao == cj.COM_PLACA:
        assert [x for x in _encontros(e, g, mais=base) if x[0] == cf.BORDA] == []


def test_a_viga_curta_toda_recortada_ainda_leva_o_montante():
    """Uma viga de 0,24 m entre recortes de 0,11 m não deixa lugar nenhum: o montante vai no meio, como antes."""
    v = cj.conferir(cj.GUARDA_CORPO, {})
    import numpy as np

    from estructo.modelo import macros_guarda_corpo as mg
    x = mg.Apoio("B", np.array([0.0, 0.0, 2.9]), np.array([0.24, 0.0, 2.9]), 0.1, 0.1, PERFIL, 0.1, sem_mesa=((-0.05, 0.13), (0.11, 0.29)))
    assert mg._Pano([x], v).montantes(v) == [pytest.approx(0.12)]  # noqa: SLF001
    assert x.virado.sem_mesa == (pytest.approx((-0.05, 0.13)), pytest.approx((0.11, 0.29)))


# --- D-4438: o piso gerado uma vez só ---------------------------------------------------------------------------------------------------------
def _estado(e) -> tuple:
    return (sorted((b.nome, b.perfil, b.inicio, b.fim, b.angulo) for b in e.barras_metalicas),
            sorted((q.nome, q.origem, q.u, q.v, tuple(q.contorno), q.espessura) for q in e.chapas_metalicas),
            sorted((g.nome, tuple(g.lugares)) for g in e.parafusos_metalicos))


def _com_abertura_a_mais(e, c):
    cm.aplicar(e, cj.lancar(e, cj.com_aberturas(_atual(e, c), [*_atual(e, c).pontos[4:], *((x, y, COTA) for x, y in _ret(3.4, 2.2, 4.1, 2.8))], [4, 4])))


def _outra_direcao(e, c):
    x = copy.deepcopy(_atual(e, c))
    x.parametros["direcao"] = cj.NA_HORIZONTAL if x.parametros.get("direcao") != cj.NA_HORIZONTAL else cj.NA_VERTICAL
    cm.aplicar(e, cj.lancar(e, x))


MUDANCAS = [lambda e, c: _ligar_na_de_dentro(e), _com_abertura_a_mais, _outra_direcao, lambda e, c: _com(e, _atual(e, c), _ret(1.9, 1.1, 2.6, 2.0))]


@pytest.mark.parametrize("muda", range(len(MUDANCAS)))
@pytest.mark.parametrize("como", ["", "requadro", "nervura"])
def test_sem_gerar_de_novo_o_resultado_e_o_mesmo(muda, como, monkeypatch):
    """O mesmo edifício pelo caminho curto e pelo de sempre, com as barras como a macro as pôs e com uma travessa ou uma nervura de cantoneira virada à mão."""
    feitos = []
    for curto in (True, False):
        e = _mezanino()[1]
        c = _com(e, _por(e, cj.PISO, CANTOS, requadro=cj.SEMPRE, **{**XADREZ, "nervura": cj.CANTONEIRA}), _ret(1.8, 1.1, 2.5, 2.0))
        if como:
            chave = "A1T1" if como == "requadro" else next(k for k in c.barras if "N" in k)
            b = next(x for x in e.barras_metalicas if x.id == c.barras[chave])
            bm.inverter(b)
            b.angulo += bm.giro_do_espelho(b.perfil)
        if not curto:
            monkeypatch.setattr(ep, "nada_virado", lambda *_a: False)
        MUDANCAS[muda](e, c)
        feitos.append(_estado(e))
        monkeypatch.undo()
    assert feitos[0] == feitos[1]


@pytest.mark.parametrize("virada, vezes", [(False, 1), (True, 2)])
def test_o_piso_se_gera_uma_vez_so(virada, vezes, monkeypatch):
    _p, e, c = _piso(_ret(0.3, 1.1, 1.1, 2.0))
    if virada:
        bm.inverter(next(b for b in e.barras_metalicas if b.id == c.barras["A1T1"]))
    contas, de_fato = [], mp.piso
    monkeypatch.setattr(mp, "piso", lambda *a: contas.append(1) or de_fato(*a))
    _ligar_na_de_dentro(e)
    assert len(contas) == vezes


def test_tipo_da_chapa_pela_chave():
    assert [ep.grupo(k) for k in ("PL1.2", "PL1.2R3", "PL12.10G14", "PL1.1N2", "A1L1iCH")] == ["PL", "R", "G", "N", "CH"]
