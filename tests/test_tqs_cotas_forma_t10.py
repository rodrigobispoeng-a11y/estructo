"""T.10 (aceite G11T): as cotas da fôrma do TQS, lidas do DXF ou da cotagem associativa do DWG nativo (IPOCOT), levadas
para a planta do Estructo (decisão do Eng. Rodrigo, 06/12/2026, cartão «Trazer as cotas do TQS»).

Formato do bloco do IPOCOT (`estructo.tqs.formas_dwg`), decifrado no FOR0004 do edifício de conferência (117 cotas,
todas iguais às do DXF que o próprio TQS exportou; os arquivos não vão ao repositório): os blocos dos testes são
escritos à mão com ele.

Caso: o da grelha do pavimento (P1 a P4 20 × 20 com o centro nos cantos de 400 × 250 cm, sem vigas). Oráculos (à mão):
- cota da face direita do P1 (x = 10) à esquerda do P2 (x = 390), na linha y = −5: 380 cm, «380», horizontal; os dois
  pontos são vértices dos pilares (amarrados): com o P2 3 cm à direita, a cota mede 383;
- a mesma cota até x = 168,5 (sem pilar ali): fica de fora, com aviso;
- cota de 158,5 cm (10 → 168,5): o TQS escreve «158.5» (uma casa, sem «.0» quando inteira: «380»);
- cota oblíqua de (0; 0) a (300; 400) ao longo dela (53,13°): 500 cm; do canto do P1 (10; 10) ao do P3 (390; 240) ao
  longo dela: «Cota alinhada» de √(380² + 230²) cm, amarrada aos dois cantos;
- duas cotas na mesma linha (380 e 400 de centro a centro, y = −60): uma cadeia; uma cota sozinha: sem cadeia;
- eixos A (y = 0) e B (y = 250) só na fôrma do TQS: entram no edifício (horizontais, grupo da direção) e a cota 250
  entre eles, por fora da planta (x = −50), é trazida.
"""
import math
import struct

import ezdxf
import pytest
from test_grelha_pavimento import _caso
from test_tqs_formas_dwg_t4g import _dwg

from estructo.desenho import cotas as ct
from estructo.modelo import elementos as el
from estructo.tqs import cotas_forma as cf
from estructo.tqs import formas_dxf as fd
from estructo.tqs.formas_dwg import entidades_dwg


def _ipocot(a, b, meio, angulo, texto, nivel=221, bloco=None):
    """Uma cotagem associativa como o TQS grava (cm, graus)."""
    if bloco is None:
        b1, b2 = b"TQS Modelador Estrutural", b"Cotagem Associativa"
        bloco = bytearray(struct.pack("<i", len(b1)) + b1 + struct.pack("<i", len(b2)) + b2
                          + struct.pack("<3i", 0, 375, 100))
        o = len(bloco)
        bloco += bytes(375 - o)
        struct.pack_into("<6d", bloco, o, *a, *b, *meio)
        struct.pack_into("<d", bloco, o + 64, angulo)
        struct.pack_into("<2d", bloco, o + 248, *texto)
        struct.pack_into("<d", bloco, o + 272, angulo)
        bloco = bytes(bloco)
    cab = bytearray(264)
    cab[0] = 22
    struct.pack_into("<HH", cab, 2, 264, nivel)
    cab[8:14] = b"IPOCOT"
    return bytes(cab) + struct.pack("<i", len(bloco)) + bloco


def _formas_dwg(*cotas):
    return fd.formas_das_entidades(entidades_dwg(_dwg(b"".join(cotas))))


def test_cotagem_associativa_do_dwg():
    f = _formas_dwg(_ipocot((10, -10), (390, -10), (200, -60), 0.0, (190, -57)),
                    _ipocot((10, -10), (168.5, -10), (89.25, -60), 0.0, (80, -57)),
                    _ipocot((0, 0), (300, 400), (90, 230), math.degrees(math.atan2(400, 300)), (95, 235)))
    c1, c2, c3 = f.cotas
    assert (c1.texto, c1.valor, c1.a, c1.b) == ("380", pytest.approx(3.80), (0.10, -0.10), (3.90, -0.10))
    assert c1.direcao == pytest.approx((1.0, 0.0))
    assert c1.linha == pytest.approx((2.0, -0.6)) and c1.posicao == pytest.approx((1.9, -0.57))
    assert (c2.texto, c2.valor) == ("158.5", pytest.approx(1.585))
    assert (c3.texto, c3.valor) == ("500", pytest.approx(5.0))
    assert c3.direcao == pytest.approx((0.6, 0.8))
    assert f.cotas_ilegiveis == ()


def test_bloco_proprio_que_nao_e_cota_continua_pulado():
    estranho = _ipocot((0, 0), (1, 0), (0, 0), 0.0, (0, 0), bloco=struct.pack("<i", 9999) + b"\x7f" * 40)
    f = _formas_dwg(estranho, _ipocot((10, -10), (390, -10), (200, -60), 0.0, (190, -57)))
    assert [c.texto for c in f.cotas] == ["380"]


def test_linha_de_cota_do_dxf(tmp_path):
    """No DXF a linha de cota vem antes do TEXT, com as chamadas (perpendiculares) e os tiques (oblíquos)."""
    d = ezdxf.new()
    m = d.modelspace()
    m.add_line((10, -60), (390, -60), dxfattribs={"layer": "COTAS"})                 # linha de cota
    m.add_line((10, -11), (10, -61.5), dxfattribs={"layer": "COTAS"})                # chamadas
    m.add_line((390, -11), (390, -61.5), dxfattribs={"layer": "COTAS"})
    m.add_line((9, -61), (11, -59), dxfattribs={"layer": "COTAS"})                   # tiques
    m.add_line((389, -61), (391, -59), dxfattribs={"layer": "COTAS"})
    m.add_text("380", dxfattribs={"layer": "COTAS", "insert": (190, -57)})
    m.add_line((10, -10), (10, -10), dxfattribs={"layer": "COTAS"})
    m.add_line((390, -10), (390, -10), dxfattribs={"layer": "COTAS"})
    d.saveas(tmp_path / "FOR0001.DXF")
    (c,) = fd.ler_formas(tmp_path / "FOR0001.DXF").cotas
    assert c.texto == "380" and c.linha == pytest.approx((2.0, -0.6))


def _cotas_no_caso(*cotas, eixos=None):
    _proj, ed, cob, _laje = _caso(vigas=())
    f = _formas_dwg(*cotas)
    if eixos:
        f = fd.FormasTQS(**{**f.__dict__, "eixos": eixos})
    return ed, cob, f


def test_cota_entre_pilares_vira_cota_parametrica():
    ed, cob, f = _cotas_no_caso(_ipocot((10, -5), (390, -5), (200, -60), 0.0, (190, -57)))
    (d,), avisos = cf.cotas_da_forma(ed, cob, f)
    assert avisos == []
    assert (d.tipo, d.orientacao, d.estilo, d.nome, d.cadeia) == ("Cota linear", "horizontal", "planta", "CT1", "")
    assert d.pontos == [pytest.approx((0.10, -0.05)), pytest.approx((3.90, -0.05)), pytest.approx((2.0, -0.60))]
    geo = ct.geometria(d.tipo, d.pontos, ct.ParametrosCota(), lambda v: v / 50.0, d.orientacao)
    assert geo.valor == pytest.approx(3.80)
    # os dois pontos caem no meio da face dos pilares (y = −0,05), não num vértice: a cota fica solta
    assert d.ancoras == []


def test_cota_nos_vertices_acompanha_o_pilar():
    ed, cob, f = _cotas_no_caso(_ipocot((10, -10), (390, -10), (200, -60), 0.0, (190, -57)))
    (d,), _ = cf.cotas_da_forma(ed, cob, f)
    assert all(d.ancoras[:2]) and d.ancoras[0].startswith(next(p.id for p in ed.pilares if p.nome == "P1"))
    next(p for p in ed.pilares if p.nome == "P2").x += 0.03
    pontos, perdida = ct.pontos_da_cota(d, ct.mapa_de_ancoras(ed, cob))
    geo = ct.geometria(d.tipo, pontos, ct.ParametrosCota(), lambda v: v / 50.0, d.orientacao)
    assert not perdida and geo.valor == pytest.approx(3.83)


def test_cota_sem_face_no_estructo_fica_de_fora():
    ed, cob, f = _cotas_no_caso(_ipocot((10, -10), (168.5, -10), (89.25, -60), 0.0, (80, -57)))
    desenhos, avisos = cf.cotas_da_forma(ed, cob, f)
    assert desenhos == []
    assert avisos == [("Cobertura: 1 cota(s) da fôrma do TQS medem de um ponto sem face, centro nem eixo do Estructo "
                       "e não foram trazidas: 158.5 em (0.80; -0.57) m")]


def test_corrente_na_mesma_linha_e_cadeia():
    ed, cob, f = _cotas_no_caso(_ipocot((10, -10), (390, -10), (200, -60), 0.0, (190, -57)),
                                _ipocot((0, 0), (400, 0), (200, -90), 0.0, (190, -87)),
                                _ipocot((0, 0), (10, -10), (5, -90), 0.0, (5, -87)))
    d1, d2, d3 = cf.cotas_da_forma(ed, cob, f)[0]
    assert d1.cadeia == "" and d2.cadeia == d3.cadeia != ""
    assert [d.nome for d in (d1, d2, d3)] == ["CT1", "CT2", "CT3"]


def test_cota_alinhada():
    _proj, ed, cob, _laje = _caso(vigas=())
    f = _formas_dwg(_ipocot((10, 10), (390, 240), (190, 140), math.degrees(math.atan2(230, 380)), (190, 145)))
    (d,), avisos = cf.cotas_da_forma(ed, cob, f)
    assert avisos == [] and (d.tipo, d.orientacao) == ("Cota alinhada", "") and all(d.ancoras[:2])
    geo = ct.geometria(d.tipo, d.pontos, ct.ParametrosCota(), lambda v: v / 50.0)
    assert geo.valor == pytest.approx(math.hypot(3.80, 2.30))


def test_eixos_da_forma_e_cota_entre_eixos():
    eixos = (("A", ((-100.0 * 0.01, 0.0), (5.0, 0.0))), ("B", ((-1.0, 2.5), (5.0, 2.5))))
    ed, cob, f = _cotas_no_caso(_ipocot((-50, 0), (-50, 250), (-60, 125), 90.0, (-63, 125)), eixos=eixos)
    fund = ed.pavimentos[0]
    avisos = cf.importar_eixos(ed, {cob.id: f})
    assert [(e.nome, e.orientacao, e.grupo, e.ocultos) for e in ed.eixos] == [
        ("A", "Horizontal", "tqs-horizontal", [fund.id]), ("B", "Horizontal", "tqs-horizontal", [fund.id])]
    assert avisos == ["2 eixo(s) de locação trazidos das fôrmas do TQS: A, B"]
    (d,), avisos = cf.cotas_da_forma(ed, cob, f)
    assert avisos == [] and (d.tipo, d.orientacao) == ("Cota linear", "vertical")
    # os pontos medidos (x = −0,5) não são pontas dos eixos (x = −1 e 5): cota solta, na posição do TQS
    assert d.ancoras == [] and d.pontos == [pytest.approx((-0.5, 0.0)), pytest.approx((-0.5, 2.5)),
                                            pytest.approx((-0.6, 1.25))]


def test_edificio_com_eixos_nao_recebe_os_do_tqs():
    ed, cob, f = _cotas_no_caso(eixos=(("A", ((-1.0, 0.0), (5.0, 0.0))),))
    ed.eixos = [el.Eixo("1", pontos=[(0.0, -1.0), (0.0, 3.0)])]
    assert cf.importar_eixos(ed, {cob.id: f}) == []
    assert [e.nome for e in ed.eixos] == ["1"]


def test_mesmo_eixo_em_duas_plantas_cobre_as_duas():
    _proj, ed, cob, _laje = _caso(vigas=())
    fund = ed.pavimentos[0]
    vazio = _formas_dwg()
    f_fund = fd.FormasTQS(**{**vazio.__dict__, "eixos": (("A", ((0.0, 0.0), (4.0, 0.0))),)})
    f_cob = fd.FormasTQS(**{**vazio.__dict__, "eixos": (("A", ((-1.0, 0.0), (2.0, 0.0))),)})
    cf.importar_eixos(ed, {fund.id: f_fund, cob.id: f_cob})
    (a,) = ed.eixos
    assert a.pontos == [pytest.approx((-1.0, 0.0)), pytest.approx((4.0, 0.0))] and a.ocultos == []


# --- T.10n, OBRA-1 00-TOPO-FUND (FOR0002.DWG): eixos no nível 105 e cotas até o eixo do bloco (nível 139) -------------
def test_eixos_no_nivel_105_com_titulo_na_ponta():
    E = fd.EntidadeForma
    formas = fd.formas_das_entidades([
        E("105", "LINE", ((-100.0, 0.0), (500.0, 0.0))),
        E("105", "LINE", ((0.0, -100.0), (0.0, 600.0))),
        E("105", "LINE", ((50.0, 50.0), (80.0, 50.0))),        # linha do 105 sem título: não é eixo
        E("TITEIXOS", "TEXT", ((-160.0, 0.0),), texto="A"),     # 60 cm da ponta (até 1 m)
        E("TITEIXOS", "TEXT", ((0.0, 680.0),), texto="1"),      # 80 cm da ponta
    ])
    assert formas.eixos == (("A", ((-1.0, 0.0), (5.0, 0.0))), ("1", ((0.0, -1.0), (0.0, 6.0))))


def test_linha_do_105_nao_conta_quando_ha_eixos_no_205():
    E = fd.EntidadeForma
    formas = fd.formas_das_entidades([
        E("EIXOS", "LINE", ((-100.0, 0.0), (500.0, 0.0))),
        E("105", "LINE", ((0.0, -100.0), (0.0, 600.0))),
        E("TITEIXOS", "TEXT", ((-160.0, 0.0),), texto="A"),
        E("TITEIXOS", "TEXT", ((0.0, 680.0),), texto="1"),
    ])
    assert [n for n, _s in formas.eixos] == ["A"]


def test_cota_do_eixo_ate_o_eixo_do_bloco():
    """Oráculo à mão: bloco B1 com origem (2; 5) e contorno ±0,5 × ±0,3 m; o eixo do bloco em x vai de 2 − 0,5 − 1 = 0,5
    a 2 + 0,5 + 1 = 3,5 m (margem de 1 m, D-1213). A cota de 500 cm do eixo A (y = 0) ao ponto (2,8; 5) cai nele e
    entra; a de (4; 5) passa do eixo do bloco e fica de fora."""
    from estructo.fundacoes.blocos.contrato import Estaca
    eixos = (("A", ((-1.0, 0.0), (5.0, 0.0))),)
    ed, cob, f = _cotas_no_caso(_ipocot((280, 0), (280, 500), (300, 250), 90.0, (303, 250)),
                                _ipocot((400, 0), (400, 500), (420, 250), 90.0, (423, 250)), eixos=eixos)
    cob.blocos.append(el.BlocoEstacas(nome="B1", origem=(2.0, 5.0),
                                      contorno=[(-0.5, -0.3), (0.5, -0.3), (0.5, 0.3), (-0.5, 0.3)],
                                      estacas=[Estaca("E1", 0.0, 0.0, 0.30)]))
    cf.importar_eixos(ed, {cob.id: f})
    (d,), avisos = cf.cotas_da_forma(ed, cob, f)
    assert d.pontos[:2] == [pytest.approx((2.8, 0.0)), pytest.approx((2.8, 5.0))]
    assert len(avisos) == 1 and "1 cota(s)" in avisos[0] and "500 em (4.23; 2.50)" in avisos[0]


# --- estilo de fôrma: uma casa só quando a medida pede (Eng. Rodrigo, 06/12/2026, cartão «Uma casa só quando houver») --
# Oráculos à mão: 1,585 m = 158,5 cm → «158,5»; 0,19 m = 19 cm → «19»; 380,02 cm (ruído de 0,02 < 0,05 da casa) →
# «380»; 158,47 → «158,5»; sem a opção, 158,5 arredonda o meio para cima → «159» (o `format` do Python dava «158»).
def test_casa_decimal_so_quando_a_medida_pede():
    assert ct.casas_da_medida(158.5, 0, True) == 1 and ct.casas_da_medida(19.0, 0, True) == 0
    assert ct.casas_da_medida(380.02, 0, True) == 0 and ct.casas_da_medida(158.47, 0, True) == 1
    assert ct.casas_da_medida(158.5, 0, False) == 0
    assert ct.numero(158.5, 0) == "159" and ct.numero(158.5, 1) == "158,5" and ct.numero(-0.0001, 1) == "0,0"
    par = ct.ParametrosCota()
    assert ct.formatar("Cota linear", 1.585, par) == "158,5" and ct.formatar("Cota linear", 0.19, par) == "19"
    assert ct.formatar("Cota alinhada", 1.585, par) == "158,5"
    sem = ct.ParametrosCota(casa_se_fracionaria=False)
    assert ct.formatar("Cota linear", 1.585, sem) == "159"
    assert ct.formatar("Cota de raio", 0.305, par) == "R31"                      # arco, raio, diâmetro: a precisão


def test_estilo_de_forma_e_do_projeto_com_a_casa():
    from estructo.desenho import estilos_cota as ec
    from estructo.estilo_planta import EstiloPlanta
    assert ec.FORMA.casa_se_fracionaria and not ec.DETALHE.casa_se_fracionaria
    assert EstiloPlanta().cota_casa_se_fracionaria
    assert ct.ParametrosCota.do_estilo(EstiloPlanta()).casa_se_fracionaria
    assert not ec.parametros(ec.DETALHE).casa_se_fracionaria


def test_dxf_da_planta_com_a_casa_por_cota():
    """158,5 cm sai com DIMDEC 1 e 19 cm com DIMDEC 0 (o DIMZIN 8 do estilo já tira os zeros); vírgula decimal."""
    from estructo.desenho import planta_dxf as pd
    tracos = [pd.Traco("Cota", "linha", "cota", (((0.0, 0.0), (1.585, 0.0), (0.8, 0.5)),), padrao="linear"),
              pd.Traco("Cota", "linha", "cota", (((0.0, 0.0), (0.0, 0.19), (-0.5, 0.1)),), padrao="linear",
                       orientacao="vertical")]
    dxf, _rel = pd.gravar(tracos, None, escala=50.0)
    d1, d2 = dxf.modelspace().query("DIMENSION")
    assert d1.get_measurement() == pytest.approx(158.5) and d1.override().get("dimdec") == 1
    assert d2.get_measurement() == pytest.approx(19.0) and d2.override().get("dimdec") == 0
    assert d1.override().get("dimdsep") == ord(",")


def test_tique_da_cota_no_dxf_tem_o_tamanho_do_estilo():
    """Oráculo à mão: escala 1:50, o milímetro de papel = 5 cm do desenho; o tique de 1,5 mm do estilo de fôrma é um
    traço a 45° de 7,5 cm de comprimento (antes saía de 15 × √2 = 21,2 cm, 2,8× maior)."""
    from estructo.desenho import planta_dxf as pd
    tracos = [pd.Traco("Cota", "linha", "cota", (((0.0, 0.0), (1.585, 0.0), (0.8, 0.5)),), padrao="linear")]
    dxf, _rel = pd.gravar(tracos, None, escala=50.0)
    (d,) = dxf.modelspace().query("DIMENSION")
    tiques = list(dxf.blocks.get(d.dxf.geometry).query("INSERT"))
    assert len(tiques) == 2
    for i in tiques:
        (linha,) = dxf.blocks.get(i.dxf.name).query("LINE")
        comp = (linha.dxf.end - linha.dxf.start).magnitude * i.dxf.xscale
        assert comp == pytest.approx(7.5, abs=1e-6)


def test_ponto_medido_no_prolongamento_da_face():
    """OBRA-3 R02 (09/12/2026, folha 010): a FOR0003.DWG do Térreo cota o P24 14/40 (faces x 3,83 e 4,23, y −10,284 a
    −10,144) com os pontos 14,5 cm abaixo dele, em y −10,429: vale a face na mesma coordenada com o ponto ao lado
    dela, a até 20 cm (D-1335); a 32 cm não vale, nem o centro do pilar (só faces)."""
    from estructo.tqs import cotas_forma as cf
    from estructo.tqs import formas_dxf as fd
    linhas = [("pilar P24", ((3.83, -10.284), (3.83, -10.144))), ("pilar P24", ((4.23, -10.284), (4.23, -10.144))),
              ("centro do pilar P9", ((5.0, -10.2), (5.0, -10.2)))]
    coords = fd._coordenadas(linhas, (1.0, 0.0))
    assert not fd._referencia((3.83, -10.429), (1.0, 0.0), coords, fd.TOLERANCIA_M)[0]
    assert cf._face_ao_lado((3.83, -10.429), (1.0, 0.0), coords, fd.TOLERANCIA_M)
    assert cf._face_ao_lado((4.23, -10.429), (1.0, 0.0), coords, fd.TOLERANCIA_M)
    assert not cf._face_ao_lado((3.83, -10.60), (1.0, 0.0), coords, fd.TOLERANCIA_M)
    assert not cf._face_ao_lado((5.0, -10.35), (1.0, 0.0), coords, fd.TOLERANCIA_M)
