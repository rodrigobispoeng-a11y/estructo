"""PRE.13e (D-3624): a armadura da viga pré-moldada por peça em «Ferros em 3D», no IFC, no Viewer e no Tekla."""
import copy
import json
import math
from types import SimpleNamespace

import pytest
from test_ligacoes_do_pilar_pre13b import com_bainhas  # noqa: F401
from test_viga_peca_unica_pre16c import _dados, _uniforme

from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.aplicacoes import viga_pre_moldada_desenho as vpd
from estructo.colisao import colocacao as co
from estructo.colisao import propostas as pr
from estructo.colisao import realista as rl
from estructo.colisao import viga_pre_3d as vp3
from estructo.geometria import secoes_pecas as sp
from estructo.modelo.pecas_pre_moldadas import TrechoPeca
from estructo.vigas import peca_etapas as pe
from estructo.vigas import peca_unica as pv

SEM = (None, None)


def _secao(forma, b, h, **k):
    return pv.secao_da_peca(sp.contorno(sp.SecaoPeca(forma, **k) if forma else sp.SecaoPeca(), b, h), forma)


def _modelo(dados):
    """O que a prancha da peça guarda, sem passar pelo edifício."""
    s, L = dados.secao, dados.comprimento
    c = [d[0] if d else 0.0 for d in dados.dentes]

    def trecho(s0, s1, q):
        us, vs = zip(*q)
        return TrechoPeca(s0, s1, min(us), max(us), min(vs), max(vs), sp.area(q), tuple(q), s.forma)
    trechos = [trecho(c[0], L - c[1], s.contorno)]
    if c[0]:
        trechos.insert(0, trecho(0.0, c[0], sp.acima_de(s.contorno, s.h - dados.dentes[0][1])))
    if c[1]:
        trechos.append(trecho(L - c[1], L, sp.acima_de(s.contorno, s.h - dados.dentes[1][1])))
    prancha = vpd._Prancha(pdt._Det(50, 20, pdt.ESTILOS[pdt.MODELO_LANCE]), SimpleNamespace(
        armada=pv.armar(dados), peca=SimpleNamespace(nome="V1", comprimento=L, dentes=dados.dentes, trechos=tuple(trechos))), True)
    prancha.desenhar("VP1", 1)
    return vp3.dados(prancha)


def _por_marca(barras) -> dict:
    saida = {}
    for b in barras:
        saida.setdefault(b.marca, []).append(b)
    return saida


def test_barras_no_lugar_da_peca_de_referencia():
    """Viga 20 × 70 de 5,55 m com dentes de 25 × 35 e cobrimento de 2,5 cm (as contas da prancha estão em `test_viga_peca_armadura_pre16c`):
    2 ø10 em cima de ponta a ponta, 3 ø16 embaixo só no corpo e 39 estribos ø5. A suspensão é a mais grossa, ø6,3: a barra de baixo fica
    a 2,5 + 0,63 + 0,8 = 3,93 cm do fundo, ou até 2 mm acima no canto, onde assenta na dobra do estribo."""
    d = _modelo(_dados())
    assert json.loads(json.dumps(d)) == d
    barras, _concreto, _contatos = vp3.colocar(d)
    por = _por_marca(barras)
    assert [len(por[n]) for n in (1, 3, 4)] == [2, 3, 39]
    for b in por[1]:                                               # o gancho do meio do canto começa a 2,5 + 0,5 cm da face
        assert (b.pontos[1][0], b.pontos[2][0]) == pytest.approx((0.03, 5.52)) and b.pontos[0][2] < b.pontos[1][2]
    for b in por[3]:
        assert (b.pontos[1][0], b.pontos[2][0]) == pytest.approx((0.283, 5.267)) and 0.0393 - 1e-6 <= b.pontos[1][2] <= 0.0413
        assert b.pontos[0][2] - b.pontos[1][2] == pytest.approx(0.19 - 0.008)
    # estribo 15 × 65 por fora: o eixo a 2,5 + 0,25 cm das faces
    [(y0, y1)] = {(round(min(p[1] for p in b.pontos), 5), round(max(p[1] for p in b.pontos), 5)) for b in por[4]}
    assert (y0, y1) == pytest.approx((0.0275, 0.1725)) and {round(max(p[2] for p in b.pontos), 5) for b in por[4]} == {0.6725}


def test_laco_por_dentro_dos_ganchos_e_acima_da_barra():
    """Ponta sem dente: o tirante passa acima das barras de baixo, sem tocar nas nervuras (1,15 × a soma dos raios), e atrás dos ganchos delas."""
    d = _modelo(_dados(dentes=SEM))
    barras, _c, _t = vp3.colocar(d)
    tirante = next(x for x in d["pontas"][0]["lacos"] if x["peca"] == "tirante")
    de_baixo = [b for b in barras if b.bitola == 16.0 and b.papel == "longitudinal"]
    laco = min((b for b in barras if b.marca == tirante["marca"] and b.pontos[1][0] < 1.0), key=lambda b: b.pontos[0][2])
    alto = max(b.pontos[1][2] for b in de_baixo)
    assert laco.pontos[0][2] >= alto + 1.15 * (16.0 + tirante["phi"]) / 2000.0 - 1e-6
    assert laco.pontos[0][2] - tirante["alturas"][0] <= vp3.DESVIO_DO_LACO + vp3.NA_DOBRA
    assert laco.pontos[1][0] - tirante["phi"] / 2000.0 > 0.025 + 0.016
    assert abs(laco.pontos[0][0] - laco.pontos[1][0]) == pytest.approx(tirante["perna"] - tirante["phi"] / 2000.0)


CASOS = {
    "retangular com dente": lambda: _dados(),
    "retangular sem dente": lambda: _dados(dentes=SEM),
    "três camadas embaixo": lambda: _dados(_secao("", 0.30, 0.70), q=110.0, vao=7.0, dentes=SEM),
    "suspensão ø10": lambda: _dados(_secao("", 0.30, 0.70), q=80.0, vao=6.0),
    "I": lambda: _dados(_secao("I", 0.40, 0.80), q=40.0, vao=8.0, dentes=SEM, peso=4.15),
    "T": lambda: _dados(_secao("T", 0.60, 0.60), q=25.0, vao=6.0, dentes=SEM),
    "L invertido": lambda: _dados(_secao("L invertido", 0.30, 0.60, hi=0.20), q=40.0, vao=6.0, dentes=SEM),
    "T invertido": lambda: _dados(_secao("T invertido", 0.60, 0.60, hi=0.20), q=40.0, vao=6.0, dentes=SEM),
    "emendada": lambda: _dados(_secao("", 0.30, 0.90), q=25.0, vao=15.0, dentes=SEM),
    "com capa": lambda: _dados(dentes=SEM, capa=pe.Capa(((0.0, 0.20, 0.70, 0.80),), 25.0), fck_levantamento=25.0,
                               montagem=pv.biapoiados([_uniforme(15.0, 5.55)], 0.0, 0.0, 5.55)),
}


@pytest.mark.parametrize("caso", CASOS)
def test_nenhuma_barra_atravessa_outra(caso):
    """Nem barra fora do concreto. Sobram os avisos leves: o cobrimento com a nervura do estribo e o vão entre as barras que a própria prancha dá."""
    barras, concreto, contatos = vp3.colocar(_modelo(CASOS[caso]()))
    barras = rl.realista(barras, local=True, livrar=True, contatos=contatos, so_livres=True)
    itens = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in pr.SessaoColisao(list(barras), list(concreto), tuple(contatos)).itens]
    assert {i.classe for i in itens} <= {"C2", "C3", "C4"}
    assert all(i.distancia >= i.limite - 0.008 for i in itens if i.classe == "C3")


@pytest.mark.parametrize("vao,b,h", [(6.0, 0.30, 0.60), (8.0, 0.40, 0.70), (8.0, 0.40, 0.80), (10.0, 0.40, 0.80), (8.0, 0.50, 0.90), (10.0, 0.50, 0.90)])
def test_viga_i_de_alma_fina_sem_macico_abre(vao, b, h):
    """PRE.23h: alma de 12 cm até a ponta. A diagonal do estribo da mesa desce de (3,5; 15) para (−17,5; 8,24) cm, medidos do eixo da alma, na de
    40 × 80, e cruza a do outro lado a 15 − 3,5 × 6,76 / 21 = 13,87 cm do fundo. Na perna do laço, a 2,75 cm do eixo, elas passam a 15 − 0,75 × 0,322 = 14,76
    e a 15 − 6,25 × 0,322 = 12,99. O laço de costura da prancha, a 14,25, fica a (14,76 − 14,25) × cos 17,8° = 4,8 mm de uma, menos que os 5 da
    soma dos raios: desce até 5 mm, para passar entre as duas, com a perna a no máximo 5 mm do lugar dela (6 cm por fora). A alça passa
    entre a barra do meio e a do canto."""
    from test_viga_peca_armadura_pre16c import DENTES, _edificio, _sem_forma

    from estructo.aplicacoes import detalhar
    p, e = _edificio((0.0, vao), b, h, secao_peca="I", **{k: 0.0 for k in DENTES})
    _sem_forma(p)
    doc, = detalhar.gerar(p, e, ("vigas",))[0]
    d, c = doc.aplicacao["modelo_3d"], co.do_documento(doc)
    lacos = [x for x in c.barras if x.papel == "laco"]
    assert len(lacos) == sum(len(x["alturas"]) for ponta in d["pontas"] for x in ponta["lacos"])
    for x in lacos:
        ys = [q[1] for q in x.pontos]
        assert 0.060 - 0.010 - 1e-9 <= max(ys) - min(ys) + x.bitola / 1000 <= 0.060 + 1e-9
    if (b, h) == (0.40, 0.80):
        assert next(m for m in d["mesas"] if m["linha"][0][1] < 0.4)["linha"][1:3] == [pytest.approx([0.235, 0.15]), pytest.approx([0.025, 0.0824], abs=1e-4)]
        costura = next(x for x in d["pontas"][0]["lacos"] if x["peca"] == "costura")
        assert costura["alturas"][0] == pytest.approx(0.1425)
        z = min(x.pontos[0][2] for x in lacos if x.marca == costura["marca"])
        cos = math.cos(math.atan(0.0676 / 0.21))
        assert 0.1375 - 1e-9 <= z < 0.1425 and min(0.1476 - z, z - 0.1299) * cos >= 0.005
    itens = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens]
    assert not [i.mensagem for i in itens if i.severidade == "grave"]


def test_o_concreto_tem_o_volume_da_peca():
    """T invertido 60 × 60 com aba de 20 cm e alma de 12: 0,60 × 0,20 + 0,12 × 0,40 = 0,168 m², em prismas convexos que não se sobrepõem."""
    s = _secao("T invertido", 0.60, 0.60, hi=0.20)
    d = _modelo(_dados(s, q=15.0, vao=6.0, dentes=((0.25, 0.30), None)))
    prismas = vp3.concreto(d)
    assert sum(sp.area(p.contorno) * p.comprimento for p in prismas) == pytest.approx(d["volume"], rel=1e-6)
    assert d["volume"] == pytest.approx(sp.area(s.contorno) * 6.0 - 0.25 * (0.60 * 0.20 + (s.bw * 0.10)), rel=1e-3)


def test_quantidade_diferente_da_prancha_nao_abre():
    d = _modelo(_dados())
    outra = copy.deepcopy(d)
    outra["quantidades"][0][1] += 1
    with pytest.raises(ValueError, match="N1: 2 barras no 3D e 3 na prancha"):
        vp3.colocar(outra)


@pytest.fixture(scope="module")
def vigas(com_bainhas):  # noqa: F811
    _p, e, _g, docs, _a = com_bainhas
    e = copy.deepcopy(e)
    e.documentos = [d for d in docs if d.aplicacao["tipo"] == "viga_peca"]
    return e


def _barras_do_edificio(e):
    from estructo.bim.exportar_ifc import barras_do_edificio
    from estructo.geometria.solidos_pecas import solidos_do_edificio
    return barras_do_edificio(e, [x for lista in solidos_do_edificio(e).values() for x in lista], {})


def test_janela_abre_e_o_documento_antigo_pede_para_refazer(vigas):
    doc = copy.deepcopy(vigas.documentos[0])
    c = co.do_documento(doc)
    assert c.origem == "viga_peca" and all(c.grupos[b.id] for b in c.barras if b.marca)      # as alças não têm número
    del doc.aplicacao["modelo_3d"]
    with pytest.raises(ValueError, match="refaça o detalhe"):
        co.do_documento(doc)


def test_cada_peca_no_lugar_dela_no_edificio(vigas):
    """Todas as barras de cada documento em cada peça e em cada repetição dele, e nenhuma fora do sólido da peça a que pertence (na altura, a
    capa recebe os estribos)."""
    from estructo.geometria.solidos_pecas import das_vigas
    barras, avisos = _barras_do_edificio(vigas)
    assert not avisos
    for doc in vigas.documentos:
        lugares = doc.posicao_modelo["elementos"]
        assert len(lugares) == doc.multiplicador
        chaves = {p["chave"] for p in lugares}
        assert sum(b.chave.rsplit(":", 1)[0] in chaves for b in barras) == doc.multiplicador * len(co.do_documento(doc).barras)
    pecas = {q.id: q for lista in das_vigas(vigas).values() for q in lista if q.tipo == "Viga"}
    capa = max(q.z1 for lista in das_vigas(vigas).values() for q in lista if q.tipo != "Viga")
    for b in barras:
        x0, y0, z0, x1, y1, z1 = pecas[b.chave.rsplit(":", 1)[0]].caixa
        assert all(x0 < x < x1 and y0 < y < y1 and z0 < z < capa for x, y, z in b.pontos)


def test_viga_girada_leva_as_barras(vigas):
    """A 90° a peça continua com o comprimento no eixo dela: as pontas das barras de baixo ficam a 2,5 cm + meia barra das pontas da peça."""
    from estructo.bim import posicao_detalhe as pd
    e, doc = copy.deepcopy(vigas), copy.deepcopy(vigas.documentos[0])
    antes = pd.posicao_analitica(e, doc)
    assert not pd.mudou(doc.posicao_modelo, antes)
    for q in e.pilares:
        q.x, q.y = -q.y, q.x
    for pav in e.pavimentos:
        for v in pav.vigas:
            v.pontos = [(-y, x) for x, y in v.pontos]
    depois = pd.posicao_analitica(e, doc)
    assert pd.mudou(doc.posicao_modelo, depois)
    for a, b in zip(antes["elementos"], depois["elementos"]):
        assert math.remainder(b["angulo"] - a["angulo"] - math.pi / 2, 2 * math.pi) == pytest.approx(0.0, abs=1e-9)
        assert (b["x"], b["y"], b["z"]) == pytest.approx((-a["y"], a["x"], a["z"]))


def test_ifc_e_tekla_levam_as_barras(vigas, com_bainhas, tmp_path):  # noqa: F811
    import ifcopenshell

    from estructo.bim.exportar_ifc import exportar_edificio
    from estructo.tekla.armaduras import armaduras_do_edificio, armaduras_para_tekla
    from estructo.tekla.enviar import edificio_para_tekla
    exportar_edificio(vigas, tmp_path / "v.ifc", com_bainhas[0], armaduras=True)
    quantas = sum(d.multiplicador * len(co.do_documento(d).barras) for d in vigas.documentos)
    assert len(ifcopenshell.open(str(tmp_path / "v.ifc")).by_type("IfcReinforcingBar")) == quantas
    barras, _av = armaduras_do_edificio(vigas)
    grupos, avisos = armaduras_para_tekla(barras, edificio_para_tekla(vigas))
    assert not avisos and len(grupos) == sum(d.multiplicador for d in vigas.documentos)
