"""Ponte com o Tekla (TK.5): as ligações metálicas na ida, na volta e no «Atualizar pelo Tekla».

Oráculos: as contas de geometria de `test_macros_de_ligacao_met28`, feitas à mão com as seções do catálogo, e os próprios elementos lançados."""
import copy
import math

import pytest
from shapely.geometry import Polygon
from test_macros_de_ligacao_met28 import fazer, galpao

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cmd
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.tekla import atualizar_ligacoes as al
from estructo.tekla import ligacoes as lt
from estructo.tekla.atualizar import planejar
from estructo.tekla.casar import casar
from estructo.tekla.componentes import equivalente
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.marca import LIMITE, espessura_da_chapa, iguais, marca
from estructo.tekla.marca import cantos as desenhados
from estructo.tekla.receber import tekla_para_edificio
from tekla_de_mentira import leitura


@pytest.fixture
def g():
    return galpao()


def _do(envio, nome, lista="pecas"):
    return next(d for d in envio[lista] if d["nome"] == nome)


def _de(envio, elemento, lista="pecas"):
    return [d for d in envio[lista] if d["id"].split(":")[0] == elemento.id]


def _registrar(e, lido):
    e.ponte_tekla = {"envios": [], "pecas": {d["guid"]: {"ids": [d["id"]], "envio": "", "marca": None} for d in lido["pecas"]}}


# --- ida ----------------------------------------------------------------------------------------------------------------
def test_placa_de_base_com_chumbadores(g):
    [x] = fazer(g, lgm.BASE, g.p1, largura=360.0, comprimento=480.0, espessura=25.0, graute=50.0, borda=55.0, na_largura=2, no_comprimento=2, diametro='1"',
                embutimento=500.0, furos_graute="2", diametro_graute=50.0)
    envio = edificio_para_tekla(g.e)
    chapa = _de(envio, next(c for c in g.e.chapas_metalicas if c.id == x.criadas["CH"]))[0]
    assert (chapa["classe"], chapa["perfil"], chapa["material"]) == ("ContourPlate", "PL25", "A36")
    # de 50 a 75 mm acima da fundação: o plano do meio a 62,5
    assert {q[2] for q in chapa["contorno"]} == {62.5}
    assert sorted({abs(q[0]) for q in chapa["contorno"]}) == [180.0] and sorted({abs(q[1]) for q in chapa["contorno"]}) == [240.0]
    # dois furos de graute de 50 mm e quatro de chumbador: 1" fura 27 mm
    assert sorted(c["perfil"] for c in chapa["cortes"]) == ["D27"] * 4 + ["D50"] * 2
    assert min(d["inicio"][2] for d in _de(envio, g.p1)) == 75.0
    barras = [d for d in envio["pecas"] if d["tipo"] == "Chumbador"]
    assert len(barras) == 4 and {b["perfil"] for b in barras} == {"D25.4"} and {b["classe"] for b in barras} == {"PolyBeam"}
    for b in barras:
        topo, pe, curva, ponta = b["contorno"]
        assert abs(topo[0]) == 125.0 and abs(topo[1]) == 185.0
        assert pe[2] == pytest.approx(-500.0 + 25.4 / 2)                   # 500 mm abaixo do concreto, na cota 0, menos meia barra
        # NBR 6118, 9.4.2.3: no aço liso, pino de 5·ø a partir de 20 mm; no eixo da barra, raio de 3·ø. A ponta reta tem 2·ø
        # menos 0,05 mm: com os dois arcos exatos no trecho, o arredondamento do contorno faz o Tekla ficar sem o sólido
        assert b["raio"] == pytest.approx(3 * 25.4 - 0.05) and 2 * b["raio"] < math.dist(pe, curva) - 0.05
        assert math.dist(pe, curva) == pytest.approx(6 * 25.4, abs=0.01) and math.hypot(*curva[:2]) < math.hypot(*pe[:2])       # para dentro
        assert ponta[2] - curva[2] == pytest.approx(5 * 25.4, abs=0.01)
    [solda] = envio["soldas"]
    assert (solda["principal"], solda["secundaria"]) == (min(_de(envio, g.p1), key=lambda d: d["inicio"][2])["id"], chapa["id"])
    assert solda["lados"] == ps.CONTORNO and not solda["obra"]


def test_chapa_de_topo_com_parafusos(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=16.0)
    envio = edificio_para_tekla(g.e)
    [grupo] = [d for d in envio["parafusos"]]
    macro = next(q for q in g.e.parafusos_metalicos if q.id == x.criadas["PF"] or q.nome.startswith(x.nome))
    assert len(grupo["pontos"]) == len(macro.lugares)
    chapa = next(c for c in g.e.chapas_metalicas if c.id == x.criadas["CH"])
    assert set(i.split(":")[0] for i in grupo["pecas"]) == {chapa.id, g.p1.id}
    # aperta a chapa de 16 mm e a mesa ou a alma do HP 250 × 62,0 (tf 10,7; tw 10,5)
    assert (grupo["diametro"], grupo["folga"], grupo["norma"], grupo["pega"]) == (19.05, 1.95, "A325", 26.5)
    # a viga começa atrás da chapa: meia alma, 5,25 mm, e 16 mm
    assert min(d["inicio"][0] for d in _de(envio, g.v1)) == pytest.approx(21.25)


def test_viga_em_viga_leva_o_recorte_das_mesas(g):
    fazer(g, lgm.SIMPLES, g.v3, g.v1)
    [viga] = _de(edificio_para_tekla(g.e), g.v3)
    recorte = g.e.ligacoes_metalicas[0].recortes[0]
    [corte] = [c for c in viga["cortes"] if c["classe"] == "ContourPlate"]
    zs = [q[2] for q in corte["contorno"]]
    # as duas vigas têm o topo a 4,00 m; o recorte passa 20 mm para fora do perfil
    assert max(zs) == pytest.approx(4020.0) and min(zs) == pytest.approx(3900.0 + 1000 * recorte[3], abs=0.01)
    assert max(q[1] for q in corte["contorno"]) == pytest.approx(1000 * max(recorte[1][1], recorte[2][1]), abs=0.01)


@pytest.mark.parametrize("perfil", ["W 200 × 15,0", "U 200 × 75 × 4,75"])
@pytest.mark.parametrize("angulo", [0.0, math.pi])
def test_recorte_da_barra_de_cabeca_para_baixo(g, perfil, angulo):
    """Com o topo no nível da V1, o recorte tira a mesa de cima, qualquer que seja o giro da barra: a virada tem em cima a mesa de baixo dela."""
    h = pf.perfil(perfil).h / 1000
    b = bm.BarraMetalica("B9", inicio=(4.5, 0.0, 4.0 - h / 2), fim=(4.5, 5.0, 4.0 - h / 2), perfil=perfil, angulo=angulo)
    g.e.barras_metalicas.append(b)
    fazer(g, lgm.SIMPLES, b, g.v1)
    [d] = _de(edificio_para_tekla(g.e), b)
    cortes = [c for c in d["cortes"] if c["classe"] == "ContourPlate"]
    assert cortes and all(max(q[2] for q in c["contorno"]) == pytest.approx(4020.0) and min(q[2] for q in c["contorno"]) > 4000 - 500 * h for c in cortes)


# --- MET.28i: o raio do canto do recorte ----------------------------------------------------------------------------------
DUAS_MESAS = {"recorte_cima": 35.0, "recorte_baixo": 30.0, "recorte_comprimento": 90.0}


def _cantos_com_raio(d):
    """[(ponto, raio)] dos cantos arredondados dos recortes da peça."""
    return [(q, r) for c in d["cortes"] if c["classe"] == "ContourPlate" for q, r in zip(c["contorno"], c.get("raios", ()), strict=False) if r]


def test_canto_de_dentro_do_recorte_vai_arredondado(g):
    """W 200 × 15,0 com o topo a 4,00 m e o fundo a 3,80: a borda da alma fica a 3965 e a 3830, e o recorte acaba 90 mm depois da face da alma da V1 (2,9 mm).
    Os outros cantos do corte ficam fora da viga ou na ponta dela, e vão vivos."""
    fazer(g, lgm.SIMPLES, g.v3, g.v1, recorte_raio=20.0, **DUAS_MESAS)
    [viga] = _de(edificio_para_tekla(g.e), g.v3)
    cantos = _cantos_com_raio(viga)
    assert sorted(round(q[2], 1) for q, _r in cantos) == [3830.0, 3965.0]
    assert all(r == 20.0 and q[1] == pytest.approx(92.9, abs=0.05) for q, r in cantos)


def test_arco_do_corte_deixa_na_alma_o_que_o_3d_deixa(g):
    """O corte de canto redondo tira (400 − 100π) = 85,8 mm² menos da alma do que o de canto vivo. A área aqui é a do contorno que a leitura refaz, com o
    arco em quatro lados: a flecha de cada um tira 2,6 % do setor de 100π."""
    fazer(g, lgm.SIMPLES, g.v3, g.v1, recorte_raio=20.0, **DUAS_MESAS)
    lido = leitura(edificio_para_tekla(g.e))
    viga = next(p for p in lido["pecas"] if p["id"].startswith(g.v3.id))
    for c in (c for c in viga["cortes"] if c["classe"] == "ContourPlate"):
        redondo, vivo = (Polygon([(q[1], q[2]) for q in pontos]).area for pontos in (desenhados(c["contorno"]), [q["p"] for q in c["contorno"]]))
        assert vivo - redondo == pytest.approx(400 - 100 * math.pi + 0.0255 * 100 * math.pi, abs=0.5)


def test_raio_zero_vai_vivo(g):
    fazer(g, lgm.SIMPLES, g.v3, g.v1, recorte_raio=0.0, **DUAS_MESAS)
    [viga] = _de(edificio_para_tekla(g.e), g.v3)
    assert not any("raios" in c for c in viga["cortes"])


@pytest.mark.parametrize(("nome", "cima", "raio", "no_tekla"), [
    ("W 200 × 15,0", 20.0, 10.0, 10.0),                # 20 − 5,2 − 10 = 4,8 mm até a mesa
    ("W 200 × 15,0", 25.5, 20.0, 19.05),               # 25,5 − 5,2 − 1,25
    ("U 200 × 75 × 4,75", 20.0, 15.0, 14.0),           # 20 − 4,75 − 1,25; com 15, a 0,25 mm da mesa, a rodada de 27/12/2026 deixou mesa
    ("U 200 × 75 × 4,75", 40.0, 10.0, 10.0)])
def test_arco_nao_acaba_rente_a_mesa(g, nome, cima, raio, no_tekla):
    """Entre o fim do arco e a mesa ficam pelo menos 1,25 mm: o raio que não cabe com essa folga vai menor, e o recorte não muda."""
    z = 4.0 - pf.perfil(nome).h / 2000
    b = bm.BarraMetalica("B9", inicio=(4.5, 0.0, z), fim=(4.5, 5.0, z), perfil=nome)
    g.e.barras_metalicas.append(b)
    fazer(g, lgm.SIMPLES, b, g.v1, recorte_cima=cima, recorte_baixo=0.0, recorte_raio=raio)
    [d] = _de(edificio_para_tekla(g.e), b)
    [corte] = [c for c in d["cortes"] if c["classe"] == "ContourPlate"]
    assert [r for _q, r in _cantos_com_raio(d)] == [no_tekla]
    assert min(q[2] for q in corte["contorno"]) == pytest.approx(4000.0 - cima, abs=0.01)


@pytest.mark.parametrize("tipo", [lgm.SIMPLES, lgm.CANTONEIRAS, lgm.TOPO])
@pytest.mark.parametrize("ponta", ["começo", "fim"])
def test_raio_nas_tres_macros_e_nas_duas_pontas(g, tipo, ponta):
    """A V3 vai de y = 0 a y = 5 m; na V2 o recorte cresce no outro sentido: o canto de dentro é sempre o mais longe da viga de apoio."""
    apoio, y0 = (g.v1, 0.0) if ponta == "começo" else (g.v2, 5000.0)
    [x] = fazer(g, tipo, g.v3, apoio, recorte_raio=20.0, **DUAS_MESAS)
    [viga] = _de(edificio_para_tekla(g.e), g.v3)
    cantos, cortes = _cantos_com_raio(viga), [c for c in viga["cortes"] if c["classe"] == "ContourPlate"]
    assert len(cantos) == len(cortes) == len(x.recortes) == 2
    for q, r in cantos:
        assert r == 20.0
        assert abs(q[1] - y0) == pytest.approx(max(abs(p[1] - y0) for c in cortes for p in c["contorno"]))
        assert min(abs(q[2] - 3965.0), abs(q[2] - 3830.0)) < 0.05


@pytest.mark.parametrize("angulo", [0.0, math.pi])
def test_raio_na_barra_de_cabeca_para_baixo(g, angulo):
    h = pf.perfil("W 200 × 15,0").h / 1000
    b = bm.BarraMetalica("B9", inicio=(4.5, 0.0, 4.0 - h / 2), fim=(4.5, 5.0, 4.0 - h / 2), perfil="W 200 × 15,0", angulo=angulo)
    g.e.barras_metalicas.append(b)
    fazer(g, lgm.SIMPLES, b, g.v1)
    [d] = _de(edificio_para_tekla(g.e), b)
    [corte] = [c for c in d["cortes"] if c["classe"] == "ContourPlate"]
    [(q, _r)] = _cantos_com_raio(d)
    assert q[2] == min(p[2] for p in corte["contorno"]) and q[1] == max(p[1] for p in corte["contorno"])


@pytest.mark.parametrize("virada", [False, True])
@pytest.mark.parametrize("sobe", [-0.5, 0.0, 0.03, 0.5])
@pytest.mark.parametrize("de_lado", [0.0, 0.1])
def test_raio_na_ponta_fora_do_esquadro(g, sobe, de_lado, virada):
    """Na viga inclinada ou oblíqua o envio alonga a peça até o plano que a corta. O canto redondo continua no fim do recorte e na borda da alma, e o corte passa
    da ponta alongada, sem deixar um toco de mesa."""
    z = 4.0 - pf.perfil("W 200 × 15,0").h / 2000
    pontas = [(4.5, 0.0, z), (4.5 + de_lado, 5.0, z + sobe)]
    inicio, fim = pontas[::-1] if virada else pontas
    b = bm.BarraMetalica("B9", inicio=inicio, fim=fim, perfil="W 200 × 15,0")
    g.e.barras_metalicas.append(b)
    [x] = fazer(g, lgm.SIMPLES, b, g.v1, recorte_raio=20.0, **DUAS_MESAS)
    [d] = _de(edificio_para_tekla(g.e), b)
    eixo = [q - p for p, q in zip(*pontas, strict=True)]
    comprimento = math.hypot(*eixo)
    u = [c / comprimento for c in eixo]                                    # da V1 para fora
    ao_longo = lambda q: sum((c - 1000 * o) * k for c, o, k in zip(q, pontas[0], u, strict=True))      # noqa: E731
    ponta = min(ao_longo(d["inicio"]), ao_longo(d["fim"]))
    cortes = [c for c in d["cortes"] if c["classe"] == "ContourPlate"]
    assert len(cortes) == len(_cantos_com_raio(d)) == len(x.recortes) == 2
    for q, _r in _cantos_com_raio(d):
        fins = [[1000 * c for c in r[2]] for r in x.recortes]              # o fim de cada recorte, no eixo da viga; a borda da alma fica a 65 e a 70 dele
        assert any(min(abs(math.dist(q, f) - k) for k in (65.0, 70.0)) < 0.05 and ao_longo(q) == pytest.approx(ao_longo(f), abs=0.01) for f in fins)
    for c in cortes:
        assert min(map(ao_longo, c["contorno"])) == pytest.approx(ponta - 20.0, abs=0.05)


def test_recorte_mais_fundo_que_a_metade_da_viga(g):
    """120 mm em cima, na viga de 200: a borda da alma fica a 4000 − 120 = 3880, e o corte passa 20 mm do topo."""
    fazer(g, lgm.SIMPLES, g.v3, g.v1, recorte_cima=120.0, recorte_baixo=0.0, recorte_comprimento=90.0, linhas=1, altura=60.0)
    [viga] = _de(edificio_para_tekla(g.e), g.v3)
    [corte] = [c for c in viga["cortes"] if c["classe"] == "ContourPlate"]
    zs = [q[2] for q in corte["contorno"]]
    assert (min(zs), max(zs)) == (pytest.approx(3880.0, abs=0.01), pytest.approx(4020.0, abs=0.01))


@pytest.mark.parametrize("identificada", [True, False])
def test_raio_nao_muda_o_que_se_le_de_volta(g, identificada):
    """Com o canto vivo ou redondo no Tekla, a leitura traz o mesmo edifício e não acusa mudança."""
    lidas = []
    for raio in (0.0, 20.0):
        h = galpao()
        fazer(h, lgm.SIMPLES, h.v3, h.v1, recorte_raio=raio, **DUAS_MESAS)
        envio = edificio_para_tekla(h.e)
        lido = leitura(envio, identificada)
        novo, avisos = tekla_para_edificio(lido)
        lidas.append(([(v.nome, v.perfil, v.pontos) for p in novo.pavimentos for v in p.vigas], [(c.nome, c.contorno, c.furos) for c in novo.chapas_metalicas],
                      [(b.nome, b.inicio, b.fim) for b in novo.barras_metalicas], [(x.tipo, x.parametros) for x in novo.ligacoes_metalicas], avisos))
        if identificada:
            for d, p in zip(envio["pecas"], lido["pecas"], strict=True):
                assert iguais(marca(d), marca(p))
    assert lidas[0] == lidas[1]


def test_troca_do_diametro_por_um_vizinho_e_vista(g):
    """De 3/4" (19,05 mm) para M20 no Tekla, com a mesma norma: é outro parafuso."""
    fazer(g, lgm.TOPO, g.v1, g.p1)
    lido = leitura(edificio_para_tekla(g.e))
    [grupo] = lido["parafusos"]
    assert not lt.mudou_no_tekla(grupo)
    assert lt.mudou_no_tekla({**grupo, "diametro": 20.0})


def test_barra_esquadrejada_e_encostada_na_chapa(g):
    fazer(g, lgm.TOPO, g.p3, g.vc)
    fazer(g, lgm.NO, g.p1, g.d1)
    envio = edificio_para_tekla(g.e)
    [vc] = _de(envio, g.vc)
    [((_x, y, _z), n)] = vc["planos"]
    assert n == [0.0, -1.0, 0.0] and vc["inicio"][1] < y                    # corte no prumo, com a barra passando dele
    [d1] = _de(envio, g.d1)
    [desvio] = [d for x in g.e.ligacoes_metalicas for i, _p, d in x.desvios if i == g.d1.id]
    a, b = (1000 * c for c in g.d1.inicio[:2]), (1000 * c for c in desvio[:2])
    assert d1["inicio"][1] == pytest.approx(sum(list(q)[1] for q in (a, b)), abs=2.0)


def test_emenda_com_talas_prende_os_dois_trechos(g):
    fazer(g, lgm.TALAS, g.v2)
    envio = edificio_para_tekla(g.e)
    trechos = {d["id"] for d in _de(envio, g.v2)}
    presos = {i for p in envio["parafusos"] for i in p["pecas"]} & trechos
    assert len(presos) == 2 and len(trechos) > 2
    for p in envio["parafusos"]:
        assert len(set(p["pecas"]) & trechos) == 1                         # cada grupo num lado só da emenda


def test_norma_do_catalogo():
    from estructo.tekla.ligacoes import norma_no_tekla
    catalogo = {"parafusos": [{"norma": "A325N", "diametro": 19.05}, {"norma": "A325X-TC", "diametro": 19.05}, {"norma": "A490", "diametro": 25.4}]}
    assert norma_no_tekla("ASTM A325", 19.05, catalogo) == "A325N" and norma_no_tekla("ASTM A307", 19.05, catalogo) == "A307"


# --- volta --------------------------------------------------------------------------------------------------------------
@pytest.fixture
def com_ligacoes(g):
    fazer(g, lgm.BASE, g.p1, furos_graute="2")
    fazer(g, lgm.TOPO, g.v1, g.p1)
    fazer(g, lgm.SIMPLES, g.v3, g.v1)
    fazer(g, lgm.NO, g.p1, g.d1)
    return g


@pytest.mark.parametrize("identificada", (True, False))
def test_ligacoes_voltam_iguais(com_ligacoes, identificada):
    e = com_ligacoes.e
    novo, avisos = tekla_para_edificio(leitura(edificio_para_tekla(e), identificada))
    assert len(novo.chapas_metalicas) == len(e.chapas_metalicas)
    for c in e.chapas_metalicas:
        [igual] = [q for q in novo.chapas_metalicas if al.mesma_chapa(c, q)]
        assert (igual.espessura, igual.aco) == (c.espessura, c.aco)
    parafusos = [p for p in e.parafusos_metalicos if not p.chumbador]
    volta = [p for p in novo.parafusos_metalicos if not p.chumbador]
    assert sum(len(p.lugares) for p in volta) == sum(len(p.lugares) for p in parafusos)
    assert {(p.diametro, p.classe) for p in volta} == {(p.diametro, p.classe) for p in parafusos}
    assert sum(len(s.secundarias) for s in novo.soldas_metalicas) == sum(len(s.secundarias) for s in e.soldas_metalicas)
    assert {(s.tipo, s.lados, s.uniao) for s in novo.soldas_metalicas} == {(s.tipo, s.lados, s.uniao) for s in e.soldas_metalicas}
    assert not any("chapas de aço" in a or "parafusos sem" in a for a in avisos)
    if identificada:
        [a], [b] = ([p for p in x.parafusos_metalicos if p.chumbador] for x in (e, novo))
        assert (b.tipo, b.diametro, len(b.lugares)) == (a.tipo, a.diametro, len(a.lugares))
        assert b.embutimento == pytest.approx(a.embutimento + a.graute - 25.4 / 2, abs=0.2)      # o graute não se lê: conta como embutimento


def _feita_no_tekla(d, **campos):
    """Uma chapa como o Tekla a lê, feita lá."""
    d = {**copy.deepcopy(d), "guid": "NOVA", "id": "", "tipo": "", "pavimento": "", "base": None, "cortes": [], **campos}
    return d


def test_chapa_com_cantos_chanfrados_e_plano_na_face(com_ligacoes):
    lido = leitura(edificio_para_tekla(com_ligacoes.e))
    z = 9000.0
    cantos = [("CHAMFER_LINE", 30.0, 20.0), ("CHAMFER_NONE", 0, 0), ("CHAMFER_ROUNDING", 50.0, 0), ("CHAMFER_NONE", 0, 0)]
    contorno = [{"p": [x, y, z], "chanfro": t, "x": a, "y": b} for (x, y), (t, a, b) in zip(((0, 0), (400, 0), (400, 300), (0, 300)), cantos)]
    lido["pecas"].append(_feita_no_tekla(next(p for p in lido["pecas"] if p["perfil"].startswith("PL")), nome="CH9", perfil="PL20", height=300.0, width=20.0, volume=2.35e6,
                                         contorno=contorno, centro=[200.0, 150.0, z + 10.0]))
    novo, _a = tekla_para_edificio(lido)
    c = next(q for q in novo.chapas_metalicas if q.nome == "CH9")
    # 0,40 × 0,30 menos o triângulo de 30 × 20 e o canto de raio 50, com o arco em quatro cordas: r² − 4 · r² · sen(22,5°) / 2
    assert c.area == pytest.approx(0.12 - 0.0003 - 0.0025 * (1 - 2 * math.sin(math.pi / 8)), abs=1e-6)
    assert sorted(1000 * c.ponto(0, 0, k)[2] for k in c.faixa) == pytest.approx([9000.0, 9020.0])


def test_componentes_do_tekla_sao_ditos(com_ligacoes):
    lido = leitura(edificio_para_tekla(com_ligacoes.e), False)
    for d in [p for p in lido["pecas"] if p["perfil"].startswith("PL")][:3]:
        d["componente"] = {"guid": "C1", "nome": "End plate", "numero": 144}
    _n, avisos = tekla_para_edificio(lido)
    assert any("1 × End plate (144), aqui «Chapa de topo»" in a for a in avisos)
    assert equivalente(34, "Shear plate") == lgm.SIMPLES and equivalente(34, "Two side end plate") == ""


# --- atualizar e reenviar -----------------------------------------------------------------------------------------------
def test_sem_mudanca_nada_vem(com_ligacoes):
    e = com_ligacoes.e
    lido = leitura(edificio_para_tekla(e))
    assert all(iguais(marca(p), p["base"]) for p in lido["pecas"])
    _registrar(e, lido)
    r = planejar(e, lido)
    assert r.diferenca.vazia and not r.conflitos and not r.apagados, r.linhas
    envio = edificio_para_tekla(e)
    pronto = casar(envio, envio, lido)
    assert len(pronto["parafusos"]) == len(envio["parafusos"]) and len(pronto["soldas"]) == len(envio["soldas"])
    assert all({"id", "guid"} >= set(q) for p in pronto["parafusos"] for q in p["pecas"])


def _chapa_solta(e):
    e.chapas_metalicas.append(ps.ChapaMetalica("C9", origem=(20.0, 0.0, 1.0), u=(0.0, 1.0, 0.0), v=(0.0, 0.0, 1.0), espessura=12.5))
    return e.chapas_metalicas[-1]


def test_chapa_mudada_no_tekla(com_ligacoes):
    e = com_ligacoes.e
    solta, da_macro = _chapa_solta(e), e.chapas_metalicas[0]
    lido = leitura(edificio_para_tekla(e))
    for c in (solta, da_macro):
        [d] = [p for p in lido["pecas"] if p["id"].startswith(c.id)]
        d["contorno"][1]["p"] = [q + 100.0 * k for q, k in zip(d["contorno"][1]["p"], c.u)]
    r = planejar(e, lido)
    assert [q[0] for q in r.linhas if da_macro.nome in q[1]] == ["Não veio"] and [q[0] for q in r.linhas if "chapa C9" in q[1]] == ["Muda"], r.linhas
    cmd.aplicar(e, r.diferenca)
    depois = next(c for c in e.chapas_metalicas if c.id == solta.id)
    assert depois.area == pytest.approx(0.2 * 0.2 + 0.1 * 0.2 / 2, abs=1e-6)     # um canto 100 mm para fora


def test_o_feito_no_tekla_entra_uma_vez_so(com_ligacoes):
    e = com_ligacoes.e
    p2 = com_ligacoes.p2
    lido = leitura(edificio_para_tekla(e))
    _registrar(e, lido)
    pilar = next(p for p in lido["pecas"] if p["id"].startswith(p2.id))
    chapa = _feita_no_tekla(next(p for p in lido["pecas"] if p["perfil"].startswith("PL")), nome="PLATE", perfil="PL10", height=200.0, width=10.0, volume=4e5, centro=[6133.0, 0.0, 2000.0],
                            contorno=[{"p": [6133.0, y, z]} for y, z in ((-100, 1900), (100, 1900), (100, 2100), (-100, 2100))])
    lido["pecas"].append(chapa)
    lido["parafusos"].append({"guid": "PF", "id": "", "nome": "", "diametro": 20.0, "norma": "ISO4014-8.8", "folga": 2.0, "marca": "", "resumo": "", "obra": True, "so_furo": False,
                              "pontos": [[6130.0, y, 2000.0] for y in (-50.0, 50.0)], "direcao": [1, 0, 0], "pecas": [pilar["guid"], "NOVA"]})
    lido["soldas"].append({"guid": "S", "id": "", "nome": "", "marca": "", "resumo": "", "principal": pilar["guid"], "secundaria": "NOVA", "obra": False,
                           "tipo": "WELD_TYPE_FILLET", "perna": 6.0, "perna_embaixo": 6.0, "contorno": False, "eletrodo": ""})
    r = planejar(e, lido)
    assert sorted(t.split()[0] for q, t in r.linhas if q == "Cria") == ["chapa", "parafusos", "solda"], r.linhas
    cmd.aplicar(e, r.diferenca)
    e.ponte_tekla = r.registro()
    c, p, s = e.chapas_metalicas[-1], e.parafusos_metalicos[-1], e.soldas_metalicas[-1]
    assert (c.nome, c.espessura, p.diametro, p.classe, len(p.lugares)) == ("PLATE", 10.0, '3/4"', "ASTM A325", 2)
    assert (s.principal, s.secundarias, s.perna, s.lados) == (p2.id, [c.id], 6.0, ps.DOIS_LADOS)
    r = planejar(e, lido)
    assert r.diferenca.vazia, r.linhas
    envio = edificio_para_tekla(e)
    pronto = casar(envio, envio, lido, conhecidas=e.ponte_tekla["pecas"])
    assert not {c.id, p.id, s.id} & {d["id"].split(":")[0] for k in ("pecas", "parafusos", "soldas") for d in pronto[k]}


def test_parafusos_e_soldas_mudados_no_tekla_ficam_no_reenvio(com_ligacoes):
    e = com_ligacoes.e
    lido = leitura(edificio_para_tekla(e))
    b, s = lido["parafusos"][0], lido["soldas"][0]
    b["pontos"] = b["pontos"][:-1]
    s["perna"] = 12.0
    r = planejar(e, lido)
    assert r.diferenca.vazia and sum(q == "Não veio" for q, _t in r.linhas) == 2, r.linhas
    envio = edificio_para_tekla(e)
    pronto = casar(envio, envio, lido)
    assert {b["id"], s["id"]} <= set(pronto["ligacoes"]) and not {b["id"], s["id"]} & {d["id"] for k in ("parafusos", "soldas") for d in pronto[k]}
    tudo = casar(envio, envio, lido, substituir=True)
    assert {b["id"], s["id"]} <= {d["id"] for k in ("parafusos", "soldas") for d in tudo[k]}


def test_viga_ligada_movida_no_tekla_anda_o_mesmo(com_ligacoes):
    """A viga de aço vai cortada na chapa: o que vem é o quanto ela andou, e não a ponta cortada."""
    e = com_ligacoes.e
    lido = leitura(edificio_para_tekla(e))
    d1 = com_ligacoes.d1
    antes = copy.deepcopy(d1)
    [d] = [p for p in lido["pecas"] if p["id"].startswith(d1.id)]
    d["inicio"], d["fim"] = ([a, b, c + 50.0] for a, b, c in (d["inicio"], d["fim"]))
    d["linha"] = [d["inicio"], d["fim"]]
    r = planejar(e, lido)
    cmd.aplicar(e, r.diferenca)
    depois = next(b for b in e.barras_metalicas if b.id == d1.id)
    assert [round(q - p, 5) for p, q in zip((*antes.inicio, *antes.fim), (*depois.inicio, *depois.fim))] == [0, 0, 0.05, 0, 0, 0.05]


# --- o que a revisão achou ----------------------------------------------------------------------------------------------
def test_placa_de_base_sobre_bloco_feito_no_tekla(g):
    """O bloco de concreto debaixo da placa não é a placa."""
    [x] = fazer(g, lgm.BASE, g.p1)
    envio = edificio_para_tekla(g.e)
    lido = leitura(envio)
    chapa = next(p for p in lido["pecas"] if p["id"].startswith(x.criadas["CH"]))
    lido["pecas"].remove(chapa)
    cantos = [{"p": [a, b, -200.0], "chanfro": "CHAMFER_NONE"} for a, b in ((-600, -600), (600, -600), (600, 600), (-600, 600))]
    lido["pecas"].append(_feita_no_tekla(chapa, nome="BLOCO", perfil="400", height=400.0, material="C25", tipo_material="CONCRETE", contorno=cantos,
                                         minimo=[-600, -600, -400], maximo=[600, 600, 0]))
    pronto = casar(envio, envio, lido)
    assert chapa["id"] in {p["id"] for p in pronto["pecas"]} and not pronto["feitas_la"]


@pytest.mark.parametrize("mudanca", ("maior", "furo", "canto"))
def test_mudanca_pequena_na_chapa_e_vista(g, mudanca):
    c = _chapa_solta(g.e)
    c.furos = [(0.05, 0.05, 20.0), (0.15, 0.15, 20.0)]
    envio = edificio_para_tekla(g.e)
    lido = leitura(envio)
    [d] = [p for p in lido["pecas"] if p["id"].startswith(c.id)]
    if mudanca == "maior":                                                 # 200 × 200 para 220 × 220, com o mesmo centro
        for q in d["contorno"]:
            q["p"] = [q["p"][0], 1.1 * q["p"][1] - 10.0, 1.1 * q["p"][2] - 110.0]
    elif mudanca == "furo":
        for k in ("inicio", "fim"):
            d["cortes"][0][k][1] += 50.0
        d["cortes"][0]["linha"] = [d["cortes"][0]["inicio"], d["cortes"][0]["fim"]]
    else:
        d["contorno"][0].update(chanfro="CHAMFER_LINE", x=60.0, y=60.0)
    assert d["id"] in casar(envio, envio, lido)["manter"]
    cmd.aplicar(g.e, planejar(g.e, lido).diferenca)
    depois = next(q for q in g.e.chapas_metalicas if q.id == c.id)
    assert depois.area == pytest.approx({"maior": 0.0484, "furo": 0.04, "canto": 0.04 - 0.0018}[mudanca], abs=1e-6)
    assert len(depois.furos) == 2
    if mudanca == "furo":
        assert sorted(f[:2] for f in depois.furos) == [pytest.approx((0.10, 0.05)), pytest.approx((0.15, 0.15))]


def test_espessura_da_chapa_lida():
    """Como o Tekla 2025 leu a placa de base de 480 × 360 × 25 com seis furos: a altura é o lado menor, e a largura, a espessura."""
    d = {"classe": "ContourPlate", "height": 360.0, "width": 25.0, "plate_thickness": 0.0, "volume": 4169654.0,
         "contorno": [{"p": [x, y, 62.5]} for x, y in ((0, 0), (480, 0), (480, 360), (0, 360))]}
    for perfil in ("PL25", "PL360*25", "CHAPA"):
        assert espessura_da_chapa({**d, "perfil": perfil}) == 25.0


def _base_solta(g, **campos):
    """Uma placa de 300 × 300 × 20 com quatro chumbadores, sem ligação."""
    c = ps.ChapaMetalica("C9", origem=(20.0, 0.0, 0.06), u=(1.0, 0.0, 0.0), v=(0.0, 1.0, 0.0), contorno=[(0.0, 0.0), (0.3, 0.0), (0.3, 0.3), (0.0, 0.3)], espessura=20.0)
    p = ps.ParafusosMetalicos("PF9", lugares=[(20.0 + a, b, 0.06) for a in (0.05, 0.25) for b in (0.05, 0.25)], direcao=(0.0, 0.0, -1.0), diametro='1"',
                              classe="ASTM A36", tipo=ps.GANCHO, embutimento=500.0, graute=50.0, **campos)
    g.e.chapas_metalicas.append(c)
    g.e.parafusos_metalicos.append(p)
    return c, p


def test_chumbador_movido_guarda_o_embutimento_e_o_furo_nao_vira_da_chapa(g):
    c, p = _base_solta(g)
    lido = leitura(edificio_para_tekla(g.e))
    for d in lido["pecas"]:
        if d["id"].startswith((c.id, p.id)):
            for q in d["contorno"]:
                q["p"] = [q["p"][0] + 10.0, *q["p"][1:]]
            for corte in d["cortes"]:
                for k in ("inicio", "fim"):
                    corte[k] = [corte[k][0] + 10.0, *corte[k][1:]]
                corte["linha"] = [corte["inicio"], corte["fim"]]
    r = planejar(g.e, lido)
    assert sum(q == "Muda" for q, _t in r.linhas) == 2, r.linhas
    cmd.aplicar(g.e, r.diferenca)
    [q] = [x for x in g.e.parafusos_metalicos if x.id == p.id]
    [d] = [x for x in g.e.chapas_metalicas if x.id == c.id]
    assert (q.embutimento, q.graute) == (500.0, 50.0) and q.lugares[0] == pytest.approx((20.06, 0.05, 0.06))
    assert d.furos == [] and min(d.ponto(*x)[0] for x in d.contorno) == pytest.approx(20.01)


def test_chapa_e_chumbador_na_direcao_x(g):
    c = _chapa_solta(g.e)
    c.furos = [(0.1, 0.1, 30.0)]                                           # a normal da C9 é x
    g.e.parafusos_metalicos.append(ps.ParafusosMetalicos("PF9", lugares=[(20.0, 0.05, 1.05)], direcao=(1.0, 0.0, 0.0), classe="ASTM A36", tipo=ps.QUIMICO,
                                                         embutimento=150.0))
    r = planejar(g.e, leitura(edificio_para_tekla(g.e)))
    assert r.diferenca.vazia, r.linhas


def test_classe_do_parafuso_e_tipo_da_solda_trocados_no_tekla(g):
    c = _chapa_solta(g.e)
    d = ps.ChapaMetalica("C10", origem=(20.0125, 0.0, 1.0), u=(0.0, 1.0, 0.0), v=(0.0, 0.0, 1.0), espessura=12.5)
    g.e.chapas_metalicas.append(d)
    p = ps.ParafusosMetalicos("PF9", lugares=[(20.0, 0.1, 1.1)], direcao=(1.0, 0.0, 0.0))
    s = ps.SoldaMetalica("S9", principal=c.id, secundarias=[d.id], perna=6.0)
    g.e.parafusos_metalicos.append(p)
    g.e.soldas_metalicas.append(s)
    lido = leitura(edificio_para_tekla(g.e))
    lido["parafusos"][0]["norma"], lido["soldas"][0]["tipo"] = "A490", "WELD_TYPE_BEVEL_GROOVE_SINGLE_BEVEL_BUTT"
    cmd.aplicar(g.e, planejar(g.e, lido).diferenca)
    assert g.e.parafusos_metalicos[-1].classe == "ASTM A490" and g.e.soldas_metalicas[-1].tipo == ps.TOTAL


def _retangular(e, a, b, furos=()):
    c = ps.ChapaMetalica("C9", origem=(20.0, 0.0, 1.0), u=(0.0, 1.0, 0.0), v=(0.0, 0.0, 1.0), contorno=[(0.0, 0.0), (a, 0.0), (a, b), (0.0, b)], espessura=12.5)
    c.furos = list(furos)
    e.chapas_metalicas.append(c)
    return c


def _girar(p, em):
    """90° no plano y-z em torno de `em`, em mm."""
    return [p[0], em[0] - (p[2] - em[1]), em[1] + (p[1] - em[0])]


@pytest.mark.parametrize("mudanca", ("canto", "comprida", "diametro", "girada", "furos girados", "mesma area"))
def test_mudanca_da_chapa_que_nao_muda_a_area_nem_o_centro(g, mudanca):
    c = _retangular(g.e, *((0.5, 0.1) if mudanca == "comprida" else (0.3, 0.2)), [(0.1, 0.1, 20.0), (0.2, 0.1, 20.0)] if mudanca != "comprida" else ())
    envio = edificio_para_tekla(g.e)
    lido = leitura(envio)
    [d] = [p for p in lido["pecas"] if p["id"].startswith(c.id)]
    if mudanca == "canto":
        d["contorno"][0].update(chanfro="CHAMFER_LINE", x=20.0, y=20.0)
    elif mudanca == "comprida":                                            # +10 mm
        for k in (1, 2):
            d["contorno"][k]["p"][1] += 10.0
    elif mudanca == "diametro":
        for corte in d["cortes"]:
            corte.update(perfil="D33", height=33.0, width=33.0)
    elif mudanca == "girada":
        for q in d["contorno"]:
            q["p"] = _girar(q["p"], (150.0, 1100.0))
    elif mudanca == "furos girados":
        for corte in d["cortes"]:
            corte["inicio"], corte["fim"] = (_girar(corte[k], (150.0, 1100.0)) for k in ("inicio", "fim"))
            corte["linha"] = [corte["inicio"], corte["fim"]]
    else:                                                                  # 300 × 200 para 400 × 150
        for q in d["contorno"]:
            q["p"] = [q["p"][0], 150.0 + (q["p"][1] - 150.0) * 4 / 3, 1100.0 + (q["p"][2] - 1100.0) * 0.75]
    assert d["id"] in casar(envio, envio, lido)["manter"]
    r = planejar(g.e, lido)
    assert [q for q, _t in r.linhas] == ["Resultado", "Muda"], r.linhas
    cmd.aplicar(g.e, r.diferenca)
    depois = next(q for q in g.e.chapas_metalicas if q.id == c.id)
    assert depois.area == pytest.approx({"canto": 0.06 - 0.0002, "comprida": 0.051}.get(mudanca, 0.06), abs=1e-7)
    if mudanca == "diametro":
        assert [f[2] for f in depois.furos] == [33.0, 33.0]


@pytest.mark.parametrize("perfil", ("PL12.5", "CH12.5", "FL12.5", "12.5"))
def test_chapa_igual_feita_no_tekla_nao_e_criada_de_novo(g, perfil):
    c = _retangular(g.e, 0.3, 0.2)
    envio = edificio_para_tekla(g.e)
    lido = leitura(envio)
    [d] = [p for p in lido["pecas"] if p["id"].startswith(c.id)]
    lido["pecas"].remove(d)
    lido["pecas"].append(_feita_no_tekla(d, perfil=perfil, tipo_material="STEEL"))
    assert d["id"] not in {p["id"] for p in casar(envio, envio, lido)["pecas"]}


def test_chapas_encostadas_sao_duas(g):
    """Emenda com duas chapas de topo de 12,5 mm: só uma está no Tekla, e a outra vai."""
    c = _retangular(g.e, 0.3, 0.2)
    d = ps.ChapaMetalica("C10", origem=(20.0125, 0.0, 1.0), u=c.u, v=c.v, contorno=list(c.contorno), espessura=12.5)
    g.e.chapas_metalicas.append(d)
    envio = edificio_para_tekla(g.e)
    lido = leitura(envio)
    fica = next(p for p in lido["pecas"] if p["id"].startswith(c.id))
    lido["pecas"] = [p for p in lido["pecas"] if not p["id"].startswith((c.id, d.id))] + [_feita_no_tekla(fica, tipo_material="STEEL")]
    vao = {p["id"].split(":")[0] for p in casar(envio, envio, lido)["pecas"]}
    assert d.id in vao and c.id not in vao


def test_chumbador_inclinado_no_tekla_vem_com_a_direcao(g):
    _c, p = _base_solta(g)
    lido = leitura(edificio_para_tekla(g.e))
    for d in lido["pecas"]:
        if d["id"].startswith(p.id):
            topo = d["contorno"][0]["p"][2]
            for q in d["contorno"]:                                        # 30° no plano x-z, em torno da ponta de cima de cada um
                x0, dz = d["contorno"][0]["p"][0], q["p"][2] - topo
                dx = q["p"][0] - x0
                q["novo"] = [x0 + dx * math.cos(math.pi / 6) - dz * math.sin(math.pi / 6), q["p"][1], topo + dx * math.sin(math.pi / 6) + dz * math.cos(math.pi / 6)]
            for q in d["contorno"]:
                q["p"] = q.pop("novo")
    cmd.aplicar(g.e, planejar(g.e, lido).diferenca)
    [q] = [x for x in g.e.parafusos_metalicos if x.id == p.id]
    acima = topo - 60.0                                                     # da ponta de cima ao plano da chapa: na inclinada, dividido por cos 30°
    assert q.direcao == pytest.approx((0.5, 0.0, -math.sqrt(0.75)), abs=1e-5)
    assert q.embutimento == pytest.approx(500.0 - acima * (1 / math.cos(math.pi / 6) - 1), abs=0.2)
    assert q.lugares[0][2] == pytest.approx(0.06, abs=1e-5)


@pytest.mark.parametrize("sobe_topo, sobe_pe, sobe_chapa, embutimento", (
    (-40, -40, 0, 540.0), (40, 40, 0, 460.0), (30, 0, 0, 500.0), (0, -100, 0, 600.0), (-100, -100, -100, 500.0), (0, 0, 50, 550.0)))
@pytest.mark.parametrize("tipo", (ps.GANCHO, ps.QUIMICO))
def test_embutimento_vai_da_chapa_ao_fundo(g, tipo, sobe_topo, sobe_pe, sobe_chapa, embutimento):
    c, p = _base_solta(g)
    p.tipo = tipo
    envio = edificio_para_tekla(g.e)
    lido = leitura(envio)
    for d in lido["pecas"]:
        if d["id"].startswith(c.id):
            for q in d["contorno"]:
                q["p"] = [*q["p"][:2], q["p"][2] + sobe_chapa]
            for corte in d["cortes"]:
                corte["inicio"], corte["fim"] = ([*corte[k][:2], corte[k][2] + sobe_chapa] for k in ("inicio", "fim"))
        elif d["id"].startswith(p.id):
            pontas = [q["p"] for q in d["contorno"]] if d.get("contorno") else [d["inicio"], d["fim"]]
            novas = [[*q[:2], q[2] + (sobe_topo if k == 0 else sobe_pe)] for k, q in enumerate(pontas)]
            if d.get("contorno"):
                for q, n in zip(d["contorno"], novas):
                    q["p"] = n
            else:
                d["inicio"], d["fim"] = novas
                d["linha"] = novas
    cmd.aplicar(g.e, planejar(g.e, lido).diferenca)
    [q] = [x for x in g.e.parafusos_metalicos if x.id == p.id]
    assert q.embutimento == pytest.approx(embutimento, abs=0.1) and q.graute == 50.0
    assert q.lugares[0][2] == pytest.approx(0.06 + sobe_chapa / 1000.0)
    r = planejar(g.e, lido)
    assert r.diferenca.vazia and not [t for t in r.linhas if t[0] in ("Muda", "Conflito")], r.linhas


def test_um_chumbador_diferente_dos_outros_e_dito(g):
    _c, p = _base_solta(g)
    lido = leitura(edificio_para_tekla(g.e))
    d = next(d for d in lido["pecas"] if d["id"].startswith(p.id))
    for q in d["contorno"][1:]:
        q["p"] = [*q["p"][:2], q["p"][2] - 100.0]
    r = planejar(g.e, lido)
    assert r.diferenca.vazia and "Não veio" in [k for k, _t in r.linhas]


def test_eletrodo_que_nao_existe_aqui_e_dito(g):
    c = _retangular(g.e, 0.3, 0.2)
    d = ps.ChapaMetalica("C10", origem=(20.0125, 0.0, 1.0), u=c.u, v=c.v, espessura=12.5)
    g.e.chapas_metalicas.append(d)
    g.e.soldas_metalicas.append(ps.SoldaMetalica("S9", principal=c.id, secundarias=[d.id], perna=6.0))
    lido = leitura(edificio_para_tekla(g.e))
    lido["soldas"][0]["eletrodo"] = "WELD_ELECTRODE_CLASSIFICATION_E90XX"
    assert [q for q, _t in planejar(g.e, lido).linhas] == ["Resultado", "Não veio"]


def test_marca_da_chapa_cabe_na_propriedade_do_tekla():
    longe = [[-98765.4 + a, -98765.4 + b, -98765.4 - (a + b) * 0.7] for a, b in ((0, 0), (2000, 0), (2000, 2000), (0, 2000))]
    furos = [{"inicio": [q[0] + 10, q[1] + 10, q[2]], "fim": [q[0] + 10, q[1] + 10, q[2] + 20], "perfil": "D50"} for q in longe] * 10
    assert len(marca({"classe": "ContourPlate", "perfil": "PL25", "contorno": longe, "cortes": furos})[0]) <= LIMITE
