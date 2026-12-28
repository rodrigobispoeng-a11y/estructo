"""AS.6h (D-3668 e D-3669): os encontros antigos do piso metálico. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import copy
import itertools
import math

import pytest

from estructo.aco import conferencia_modelo as cf
from estructo.aco.fabricacao import PARAFUSOS
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import embaixo_do_piso
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import macros_piso as mp
from estructo.modelo.pecas_soldadas import ParafusosMetalicos
from estructo.modelo.perfis_metalicos import perfil
from tests.test_abertura_poligonal_as6e import CIRCULO, _chapas, _com, _de_cima, _piso
from tests.test_macros_metalicas_met20d import _por
from tests.test_piso_metalico_as6 import CANTOS, COTA, PERFIL, _mezanino

ENCONTROS = (cf.CHOQUE, cf.BORDA, cf.CHAVE)
XADREZ = {"piso": cj.DE_XADREZ, "fixacao": cj.PARAFUSADO}


def _ret(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _atual(e, c):
    return next(x for x in e.conjuntos_metalicos if x.id == c.id)


def _verticais(e, c) -> list:
    """[(x, y)] dos parafusos da macro que atravessam a mesa."""
    ids = set(_atual(e, c).criadas.values())
    return [tuple(map(float, q[:2])) for g in e.parafusos_metalicos if g.id in ids and abs(g.direcao[2]) > 0.5 for q in g.lugares]


def _encontros(e, *conjuntos, mais=()) -> list:
    ids = {*mais, *(i for c in conjuntos for i in (*_atual(e, c).criadas.values(), *_atual(e, c).barras.values()))}
    return [(x.tipo, x.nomes, x.texto) for x in cf.conferir(e) if x.tipo in ENCONTROS and ids.issuperset(x.pecas)]


# --- D-3668: o grampo e o rodapé, e a chapinha -----------------------------------------------------------------------------------------
@pytest.mark.parametrize("d, mm", [('1/2"', 12.7), ('5/8"', 15.9)])
def test_ao_longo_da_abertura_o_grampo_vai_para_a_outra_meia_mesa(d, mm):
    """Viga em x = 1,50 m, mesa de 100 mm; abertura de x = 1,56 m, a 10 mm da mesa, e y de 1,10 a 2,00 m. O guarda-corpo corre em cima dela e o rodapé dele
    toma a meia mesa da direita, em que o grampo da peça da direita se prenderia (x = 1,525). Ao longo da abertura todos ficam em x = 1,475 m; longe dela,
    a peça da direita continua na meia mesa dela."""
    _p, e, c = _piso(_ret(1.56, 1.1, 2.4, 2.0), diametro=d)
    g = _por(e, cj.GUARDA_CORPO, base=[c.id], onde=cj.SO_ABERTURAS)
    na_viga = [q for q in _verticais(e, c) if abs(q[0] - 1.5) < 0.05]
    junto = [q for q in na_viga if 1.1 <= q[1] <= 2.0]
    assert len(junto) >= 2 and all(x == pytest.approx(1.475) for x, _y in junto)
    assert any(x == pytest.approx(1.525) for x, y in na_viga if y > 2.1)
    # a chave: soquete de três diâmetros e 3 mm, 1,5 · 12,7 + 3 = 22,05 mm e 1,5 · 15,9 + 3 = 26,85 mm até a face do rodapé
    from shapely.geometry import Point
    por_id = {x.id: x for x in e.chapas_metalicas}
    rodapes = [_de_cima(por_id[i]) for k, i in _atual(e, g).criadas.items() if ".RD" in k]
    assert rodapes and min(Point(q).distance(r) for q in junto for r in rodapes) * 1000 >= 1.5 * mm + 3 - 0.01
    assert _encontros(e, c, g) == []


def test_sem_guarda_corpo_por_perto_o_grampo_fica_na_meia_mesa_da_peca():
    """A abertura a 300 mm da viga não passa por cima da mesa: nada muda."""
    _p, e, c = _piso(_ret(1.8, 1.1, 2.4, 2.0), diametro='1/2"')
    s = mp.resolver(c, cj.conferir(c.tipo, c.parametros), e)
    apoio = next(x for x in s.apoios if abs(x.s - 1.5) < 1e-6)
    for p in s.pecas:
        x0, y0, x1, y1 = p.forma.bounds
        if x0 - 1e-6 <= 1.5 <= x1 + 1e-6:
            ((lado, _g),) = mp._lados(s, p.forma, apoio, y0, y1)  # noqa: SLF001
            assert lado == (1.0 if x1 - 1.5 >= 1.5 - x0 else -1.0)


@pytest.mark.parametrize("d, alt", [('3/8"', 40), ('1/2"', 40), ('5/8"', 45), ('3/4"', 50)])
def test_a_chapinha_cresce_com_o_parafuso(d, alt):
    """NBR 8800, 6.3.11: do centro do furo à borda, 22 mm no de 5/8" e 25 mm no de 3/4"; 2 · 22 = 44, que na medida de 5 em 5 dá 45 mm, e 2 · 25 = 50 mm.
    Até 1/2" o mínimo é 19 mm, e os 40 mm de sempre bastam."""
    assert tuple(1000 * x for x in mp._chapinha(d)) == pytest.approx((60, alt))  # noqa: SLF001


def test_grampo_de_cinco_oitavos_tem_borda():
    _p, e, c = _piso(diametro='5/8"')
    chapinhas = [_de_cima(q) for k, q in _chapas(e, c).items() if k.startswith("PL") and "G" in k]
    assert chapinhas and all(sorted((q.bounds[2] - q.bounds[0], q.bounds[3] - q.bounds[1])) == pytest.approx([0.045, 0.060]) for q in chapinhas)
    assert all(a.intersection(b).area < 1e-7 for a, b in itertools.combinations(chapinhas, 2))
    assert _encontros(e, c) == []


def test_o_furo_da_xadrez_guarda_a_borda_da_abertura_circular():
    """Abertura de 530 mm de raio. O parafuso que ficaria em (3,025; 1,036) está a √(0,449² + 0,313²) = 547,3 mm do centro, a 17,3 mm da borda: ele se afasta até
    os 22 mm do parafuso de 5/8", medidos do corte da chapa, que é um polígono até 2 mm por dentro do círculo."""
    c0, borda = (2.576, 1.349), (3.106, 1.349)
    _p, e, c = _piso([c0, borda], diametro='5/8"', passo_fixacao=0.15, requadro=cj.SEMPRE, **XADREZ)
    raio = math.dist(c0, borda)
    assert min(math.dist(q, c0) for q in _verticais(e, c)) >= raio + 0.020
    assert _encontros(e, c) == []


@pytest.mark.parametrize("forma", [_ret(1.56, 1.1, 2.4, 2.0), _ret(0.54, 1.635, 2.074, 2.379), _ret(1.8, 1.1, 2.7, 2.0)])
@pytest.mark.parametrize("d", ['1/2"', '5/8"'])
def test_a_chapinha_nao_entra_no_montante_soldado(forma, d):
    """O montante soldado sobe pela grade; a chapinha fica em cima dela, e as duas não ocupam o mesmo lugar em planta."""
    from shapely.geometry import box
    _p, e, c = _piso(forma, diametro=d, passo_fixacao=0.15)
    g = _atual(e, _por(e, cj.GUARDA_CORPO, base=[c.id], onde=cj.BORDAS_E_ABERTURAS, fixacao=cj.EM_CIMA, vao_poste=0.5))
    postes = [b for b in e.barras_metalicas if b.id in g.barras.values() and abs(b.fim[2] - b.inicio[2]) > 0.5]
    assert postes and all(b.perfil == "TQ 50 × 3,00" for b in postes)
    quadrados = [box(b.inicio[0] - 0.025, b.inicio[1] - 0.025, b.inicio[0] + 0.025, b.inicio[1] + 0.025) for b in postes]
    chapinhas = [_de_cima(q) for k, q in _chapas(e, _atual(e, c)).items() if k.startswith("PL") and "G" in k]
    assert chapinhas and all(a.intersection(b).area < 1e-7 for a in chapinhas for b in quadrados)


# --- D-3669: o que chega por baixo da mesa ---------------------------------------------------------------------------------------------
def test_o_parafuso_do_montante_fora_da_ligacao_do_requadro():
    """As medidas do `test_choques_do_piso_as6g`, agora com o parafuso de 1/2" da placa do montante: alma de 1,04785 a 1,05215 m e chapa até 1,0585. De um lado
    a chave, 1,5 · 12,7 + 3 = 22,05 mm: 1,0585 + 0,02205 = 1,08055 m. Do outro a arruela e a porca do parafuso da ligação, 21,5 mm, e a porca do montante,
    0,92 · 12,7 = 11,68 mm: 1,04785 − 0,0215 − 0,01168 = 1,01467 m."""
    _p, e, c = _piso(CIRCULO)
    s = mp.resolver(c, cj.conferir(c.tipo, c.parametros), e)
    apoio = next(x for x in s.apoios if abs(x.s - 1.5) < 1e-6)
    faixa = mp._nas_ligacoes(s, embaixo_do_piso.do_piso(s, e), apoio, 1.0, '1/2"')[0]  # noqa: SLF001
    assert faixa == pytest.approx((1.01467, 1.08055), abs=1e-5)


@pytest.mark.parametrize("d", ['1/2"', '5/8"'])
def test_guarda_corpo_na_viga_a_que_o_requadro_chega(d):
    """Abertura rente à viga da borda: o requadro chega a ela, em y = 1,05 e 2,05 m, debaixo do guarda-corpo da borda."""
    for y0 in (1.1, 1.17, 1.24, 1.31):
        _p, e, c = _piso(_ret(0.3, y0, 1.1, y0 + 0.9), requadro=cj.SEMPRE)
        g = _por(e, cj.GUARDA_CORPO, base=[c.id], diametro=d, vao_poste=0.8)
        assert _encontros(e, c, g) == []


@pytest.mark.parametrize("quando", ["antes", "depois"])
@pytest.mark.parametrize("v", [{}, XADREZ])
def test_viga_do_pavimento_que_chega_por_baixo(quando, v):
    """A viga VS vai de x = 1,5 a 3 m, em y = 2,50 m, bem embaixo de um parafuso. A alma dela tem 4,3 mm e a chave do parafuso de 3/8" pede 17,25 mm: nenhum fica a
    menos de 2,15 + 17,25 = 19,4 mm do eixo dela. Tanto faz lançar a ligação antes ou depois do piso."""
    e = _mezanino()[1]
    y = 2.5
    b = bm.BarraMetalica("VS", inicio=(1.5, y, COTA - 0.10), fim=(3.0, y, COTA - 0.10), perfil=PERFIL, funcao="Barra")

    def ligar():
        e.barras_metalicas.append(b)
        vigas = {q.pontos[0][0]: q.id for q in e.pavimentos[1].vigas}
        xs = [lm.LigacaoMetalica(tipo=lm.SIMPLES, pecas=[b.id, vigas[x]], parametros={"diametro": '1/2"'}) for x in (1.5, 3.0)]
        dif = lm.ajustar_ligacoes(e, lm.lancar(e, xs))
        cm.aplicar(e, dif)
    if quando == "antes":
        ligar()
    c = _por(e, cj.PISO, CANTOS, **v)
    antes = _verticais(e, c)
    if quando == "depois":
        assert any(abs(q[1] - y) < 0.0194 and 1.5 < q[0] < 1.55 for q in antes)
        ligar()
    agora = _verticais(e, c)
    assert len(agora) == len(antes)
    assert all(abs(q[1] - y) >= 0.0194 - 1e-6 for q in agora if 1.5 < q[0] < 1.55 or 2.95 < q[0] < 3.0)
    daqui = {b.id, *(i for x in e.ligacoes_metalicas for i in x.criadas.values())}
    assert _encontros(e, c, mais=daqui) == []


def test_a_ordem_nao_muda_o_piso_e_um_desfazer_volta_tudo():
    feitos = []
    for quando in ("antes", "depois"):
        e = _mezanino()[1]
        b = bm.BarraMetalica("VS", inicio=(1.5, 2.5, COTA - 0.10), fim=(3.0, 2.5, COTA - 0.10), perfil=PERFIL, funcao="Barra")
        vigas = {q.pontos[0][0]: q.id for q in e.pavimentos[1].vigas}
        x = lm.LigacaoMetalica(tipo=lm.SIMPLES, pecas=[b.id, vigas[1.5]], parametros={"diametro": '1/2"'})
        if quando == "antes":
            e.barras_metalicas.append(b)
            cm.aplicar(e, lm.ajustar_ligacoes(e, lm.lancar(e, [x])))
        c = _por(e, cj.PISO, CANTOS)
        if quando == "depois":
            como_era = sorted(_verticais(e, c))
            assert any(1.5 < x < 1.55 and abs(y - 2.5) < 0.0194 for x, y in como_era)
            e.barras_metalicas.append(b)
            dif = lm.ajustar_ligacoes(e, lm.lancar(e, [x]))
            cm.aplicar(e, dif)
            feitos.append(sorted(_verticais(e, c)))
            assert feitos[-1] != como_era
            cm.aplicar(e, dif.inversa())
            assert sorted(_verticais(e, c)) == como_era and e.ligacoes_metalicas == []
        else:
            feitos.append(sorted(_verticais(e, c)))
    assert feitos[0] == feitos[1]


def test_ligacao_longe_do_piso_nao_o_refaz():
    e = _mezanino()[1]
    b = bm.BarraMetalica("VS", inicio=(1.5, 4.3, COTA - 0.10), fim=(3.0, 4.3, COTA - 0.10), perfil=PERFIL, funcao="Barra")
    e.barras_metalicas.append(b)
    _por(e, cj.PISO, CANTOS)
    vigas = {q.pontos[0][0]: q.id for q in e.pavimentos[1].vigas}
    dif = lm.ajustar_ligacoes(e, lm.lancar(e, [lm.LigacaoMetalica(tipo=lm.SIMPLES, pecas=[b.id, vigas[1.5]])]))
    assert not any(x.tipo == "ConjuntoMetalico" for x in dif.alterados)


def _ligar_na_de_dentro(e, y=2.5):
    b = bm.BarraMetalica("VS", inicio=(1.5, y, COTA - 0.10), fim=(3.0, y, COTA - 0.10), perfil=PERFIL, funcao="Barra")
    e.barras_metalicas.append(b)
    vigas = {q.pontos[0][0]: q.id for q in e.pavimentos[1].vigas}
    dif = lm.ajustar_ligacoes(e, lm.lancar(e, [lm.LigacaoMetalica(tipo=lm.SIMPLES, pecas=[b.id, vigas[1.5]], parametros={"diametro": '1/2"'})]))
    cm.aplicar(e, dif)
    return dif


@pytest.mark.parametrize("qual, novo", [("requadro", "W 200 × 15,0"), ("montante", "TQ 60 × 3,00")])
def test_a_ligacao_nao_desfaz_o_perfil_trocado_a_mao(qual, novo):
    _p, e, c = _piso(_ret(0.3, 1.1, 1.1, 2.0))
    g = _atual(e, _por(e, cj.GUARDA_CORPO, base=[c.id]))
    ids = set((c if qual == "requadro" else g).barras.values())
    b = next(q for q in e.barras_metalicas if q.id in ids and (q.funcao == bm.REQUADRO if qual == "requadro" else abs(q.fim[2] - q.inicio[2]) > 0.5))
    b.perfil = novo
    antes = _verticais(e, c)
    _ligar_na_de_dentro(e)
    assert _verticais(e, c) != antes                          # o piso se refez
    assert next(q.perfil for q in e.barras_metalicas if q.id == b.id) == novo


def test_o_perfil_que_o_proprio_comando_troca_fica():
    """Uma viga ligada à travessa do requadro; trocar o perfil da travessa refaz a ligação e, com ela, o piso, que não pode devolver o perfil dele."""
    _p, e, c = _piso(_ret(1.8, 0.4, 2.4, 2.6))
    alvo = next(q for q in e.barras_metalicas if q.id in c.barras.values() and abs(q.inicio[0] - 2.45) < 1e-3 and abs(q.fim[0] - 2.45) < 1e-3)
    v = bm.BarraMetalica("VS", inicio=(2.45, 0.9, COTA - 0.074), fim=(3.0, 0.9, COTA - 0.074), perfil="W 150 × 13,0", funcao="Barra")
    e.barras_metalicas.append(v)
    cm.aplicar(e, lm.ajustar_ligacoes(e, lm.lancar(e, [lm.LigacaoMetalica(tipo=lm.SIMPLES, pecas=[v.id, alvo.id], parametros={"diametro": '1/2"'})])))
    velha = copy.deepcopy(next(q for q in e.barras_metalicas if q.id == alvo.id))
    nova = copy.deepcopy(velha)
    nova.perfil, nova.inicio, nova.fim = PERFIL, (*velha.inicio[:2], COTA - 0.10), (*velha.fim[:2], COTA - 0.10)
    dif = cm.Diferenca("Trocar o perfil", e.id, (), (cm.Entrada(alvo.id, "BarraMetalica", "", antes=velha, depois=nova),), ())
    cm.aplicar(e, lm.ajustar_ligacoes(e, dif))
    ficou = next(q for q in e.barras_metalicas if q.id == alvo.id)
    assert (ficou.perfil, ficou.inicio, ficou.fim) == (nova.perfil, nova.inicio, nova.fim)


def _vigas_em_trechos(principal, borda):
    """Principais contínuas em x = 0 a 6 m e as vigas das bordas em trechos de 1,5 m, com chapa simples nas pontas."""
    e, eixo = _mezanino((30.0, 31.5))[1], lambda p: COTA - perfil(p).h / 2000
    vs = [bm.BarraMetalica(f"M{k}", inicio=(1.5 * k, -0.5, eixo(principal)), fim=(1.5 * k, 4.5, eixo(principal)), perfil=principal, funcao="Barra") for k in range(5)]
    e.barras_metalicas += vs
    xs = []
    for k, y in enumerate((0.0, 4.0)):
        for j in range(4):
            b = bm.BarraMetalica(f"BB{k}{j}", inicio=(1.5 * j, y, eixo(borda)), fim=(1.5 * j + 1.5, y, eixo(borda)), perfil=borda, funcao="Barra")
            e.barras_metalicas.append(b)
            xs += [lm.LigacaoMetalica(tipo=lm.SIMPLES, pecas=[b.id, vs[j + w].id]) for w in (0, 1)]
    cm.aplicar(e, lm.ajustar_ligacoes(e, lm.lancar(e, xs)))
    return e


@pytest.mark.parametrize("novo", ["", PERFIL])
def test_a_barra_do_requadro_acompanha_a_viga_de_apoio_que_se_move(novo):
    """A principal de x = 3,00 m vai para 3,05 com as pontas das vigas das bordas: a barra do requadro chega ao eixo dela, em 3,05, com a chapa a 2,15 mm dele, na face
    da alma de 4,3 mm. O W 200 posto à mão no lugar do W 150 fica, com o eixo a 100 mm da face de cima."""
    e = _vigas_em_trechos(PERFIL, PERFIL)
    c = _com(e, _por(e, cj.PISO, CANTOS, requadro=cj.SEMPRE), _ret(1.8, 1.1, 2.5, 2.0))
    _por(e, cj.GUARDA_CORPO, base=[c.id])
    barra = lambda: next(b for b in e.barras_metalicas if b.id == _atual(e, c).barras["A1L1"])
    if novo:
        b = barra()
        b.perfil, b.inicio, b.fim = novo, (*b.inicio[:2], COTA - 0.10), (*b.fim[:2], COTA - 0.10)
    antes = copy.deepcopy(barra())
    entradas = []
    for b in e.barras_metalicas:
        n = copy.deepcopy(b)
        for ponta in ("inicio", "fim") if b.nome.startswith(("BB", "M")) else ():
            if abs((p := getattr(n, ponta))[0] - 3.0) < 1e-6:
                setattr(n, ponta, (3.05, *p[1:]))
        if n != b:
            entradas.append(cm.Entrada(b.id, "BarraMetalica", "", antes=copy.deepcopy(b), depois=n))
    cm.aplicar(e, lm.ajustar_ligacoes(e, cm.Diferenca("Mover", e.id, (), tuple(entradas), ())))
    b, chapa = barra(), next(x for x in e.chapas_metalicas if x.id == _atual(e, c).criadas["A1L1fCH"])
    assert (b.id, b.perfil) == (antes.id, antes.perfil)
    assert b.fim == pytest.approx((3.05, *antes.fim[1:])) and b.inicio == pytest.approx(antes.inicio)
    assert chapa.origem[0] == pytest.approx(3.05 - 0.00215, abs=1e-5)


@pytest.mark.parametrize("principal, borda, vao", [("W 200 × 46,1", PERFIL, 1.2), ("W 310 × 32,7", PERFIL, 0.8), ("W 310 × 32,7", PERFIL, 0.5),
                                                  ("U 200 × 50 × 3,00", "U 200 × 50 × 3,00", 0.8)])
def test_o_montante_longe_da_ponta_recortada_da_propria_viga(principal, borda, vao):
    e = _vigas_em_trechos(principal, borda)
    c = _por(e, cj.PISO, CANTOS)
    g = _por(e, cj.GUARDA_CORPO, base=[c.id], onde=cj.SO_BORDAS, vao_poste=vao)
    na_viga = {b.id for b in e.barras_metalicas if b.nome.startswith(("BB", "M"))}
    assert _verticais(e, g)
    assert [x for x in _encontros(e, c, g, mais=na_viga) if x[0] == cf.BORDA] == []


def test_a_conta_da_ponta_recortada():
    """Principal W 200 × 46,1, mesa de 203 mm, em x = 0; o recorte da mesa da viga da borda passa 10 mm da mesa dela: 203/2 + 10 = 111,5 mm. Parafuso de 1/2": mais
    19 mm de borda mínima, e ele só entra a partir de 130,5 mm. A chapa e a alma pedem menos que isso."""
    e = _vigas_em_trechos("W 200 × 46,1", PERFIL)
    c = _por(e, cj.PISO, CANTOS)
    s = mp.resolver(c, cj.conferir(c.tipo, c.parametros), e)
    faixas = embaixo_do_piso.do_piso(s, e).faixas((0.0, 0.0), (1.0, 0.0), (0.0, 1.0), 0.05, 0.025, '1/2"')
    assert next(ate for de, ate in faixas if de < 0.1115 < ate) == pytest.approx(0.1305, abs=1e-6)


def test_o_parafuso_da_alma_aparece_dos_dois_lados_dela():
    """Parafuso de 3/4" através da alma, com o ponto dele 8 mm do outro lado: a porca de um tem 0,92 · 19,1 = 17,6 mm e a do montante de 5/8" 0,92 · 15,9 = 14,6 mm.
    Entre os eixos, ao longo da viga, 32,2 mm."""
    grupo = ParafusosMetalicos(lugares=[(1.0, -0.008, 2.94)], direcao=(0.0, 1.0, 0.0), diametro='3/4"')
    em = embaixo_do_piso.Embaixo([], [], [grupo], COTA, (0.0, -1.0, 2.0, 1.0))
    r = 0.92 * (PARAFUSOS['3/4"'][0] + PARAFUSOS['5/8"'][0]) / 1000
    assert r == pytest.approx(0.0322, abs=3e-4)
    for lado in (1.0, -1.0):
        assert em.faixas((0.0, 0.0), (1.0, 0.0), (0.0, lado), 0.025, 0.0, '5/8"') == [pytest.approx((1 - r, 1 + r))]


# --- D-3669: as placas dos montantes no canto ------------------------------------------------------------------------------------------
@pytest.mark.parametrize("d, canto, placa", [('1/2"', 0.13, 0.075), ('5/8"', 0.14, 0.085)])
def test_as_placas_dos_montantes_no_canto(d, canto, placa):
    """Montante TQ 50 e parafuso de 5/8": do montante ao parafuso, 25 + 15,9 + 10 = 50,9, que vira 55 mm, e mais 30 mm de borda (1,75 · 15,9 = 27,8): a placa vai a
    85 mm do montante. A do outro lado toma 50 mm da linha dele. Com 5 mm entre as duas, o montante fica a 85 + 50 + 5 = 140 mm do canto. Com 1/2" são
    25 + 12,7 + 10 = 47,7, que vira 50 mm, e mais 25: 75 mm, e bastam os 130 mm de sempre. As linhas da abertura passam em x = 1,75 e 2,75 m e y = 1,05 m."""
    _p, e, c = _piso(_ret(1.8, 1.1, 2.7, 2.0), requadro=cj.SEMPRE)
    g = _atual(e, _por(e, cj.GUARDA_CORPO, base=[c.id], onde=cj.SO_ABERTURAS, diametro=d))
    por_id = {x.id: x for x in e.chapas_metalicas}
    placas = [_de_cima(por_id[i]) for k, i in g.criadas.items() if ".PL" in k and i in por_id]
    embaixo = sorted(q.bounds for q in placas if abs(q.centroid.y - 1.05) < 1e-6)
    assert [x for b in embaixo for x in (b[0], b[2])] == pytest.approx([1.75 + canto - placa, 1.75 + canto + placa, 2.75 - canto - placa, 2.75 - canto + placa], abs=1e-6)
    assert embaixo[0][0] >= 1.75 + 0.05 + 0.005 - 1e-6
    assert all(a.distance(b) >= 0.005 - 1e-6 for a, b in itertools.combinations(placas, 2))
    assert _encontros(e, c, g) == []


# --- os sorteios -----------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("semente", [3, 29, 80, 129, 130])
def test_pisos_sorteados_sem_encontros(semente):
    """Sementes do `tools/bench/sortear_encontros_do_piso.py`; em 80 e 129 há uma tira estreita em que o grampo ainda cabe."""
    from tools.bench.sortear_encontros_do_piso import caso
    _n, como, achados, avisos = caso(semente)
    assert (achados, avisos) == ([], []), como
