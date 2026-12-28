"""PRE.13m (D-3705): a armadura do painel π em «Ferros em 3D», no IFC e no Viewer.

Oráculo: contas à mão. Painel de 2,50 × 8,00 m, 60 cm de altura, mesa de 5 e capa de 5, nervuras de 12 a 18 cm a 1,25 m uma da outra,
cobrimento de 2 cm: os eixos das nervuras ficam a 62,5 e 187,5 cm da borda. Laje de 10 × 8 m com o topo no nível 4,00."""
import copy
import json
import math
from collections import Counter

import pytest

from estructo.aplicacoes import painel_pi_desenho as ppd
from estructo.bim import posicao_detalhe as pd
from estructo.bim.exportar_ifc import barras_do_edificio
from estructo.colisao import barra3d as b3
from estructo.colisao import colocacao as co
from estructo.colisao import painel_pi_3d as p3
from estructo.colisao import propostas as pr
from estructo.geometria.solidos import solidos_da_laje_na_vista
from estructo.lajes.nervurada import TELAS_Q
from tests.test_laje_pi_edificio_pre23 import com_paineis


@pytest.fixture(scope="module")
def pronto():
    _p, e, pav = com_paineis()
    e.documentos = ppd.documentos(e)
    pd.gravar_posicoes(e, e.documentos)
    return e, pav


def _tela(barras, sigla):
    return [b for b in barras if b.id.startswith(sigla)]


def test_as_duas_nervuras_com_as_quantidades_da_prancha(pronto):
    e, _pav = pronto
    for doc in e.documentos:
        d = doc.aplicacao["modelo_3d"]
        assert json.loads(json.dumps(d)) == d
        c = co.do_documento(doc)
        na_prancha = Counter()
        for o in doc.objetos:
            if o.ferro is not None:
                na_prancha[o.ferro.marca] += o.ferro.quantidade
        assert Counter(b.marca for b in c.barras if b.marca is not None) == na_prancha
        assert c.origem == "painel_pi" and all(c.grupos[b.id] for b in c.barras if b.marca is not None)


def test_lugar_das_nervuras_e_das_telas(pronto):
    """Barras de cada nervura a menos de 9 − 2 cm do eixo dela. Tela Q196 (ø5 a 10) no meio da mesa, a 57,5 cm do fundo, com folga de 4 mm para passar pelos
    estribos; Q159 (ø4,5 a 10) na capa: 65 − 2 − 0,45 = 62,55 entre as duas camadas. De 2 a 798 cm cabem 80 fios e de 2 a 248, 25."""
    e, _pav = pronto
    doc = next(d for d in e.documentos if d.nome == "LP2")
    barras = co.do_documento(doc).barras
    eixos = Counter()
    for b in barras:
        if b.marca is not None:
            y = sum(p[1] for p in b.pontos) / len(b.pontos)
            eixo = min((0.625, 1.875), key=lambda v: abs(v - y))
            assert all(abs(p[1] - eixo) < 0.07 or b.papel == "estribo" for p in b.pontos)
            eixos[eixo] += 1
    assert eixos[0.625] == eixos[1.875] > 0
    assert doc.aplicacao["telas"] == {"mesa": "Q196", "capa": "Q159"} and (TELAS_Q["Q196"][:2], TELAS_Q["Q159"][:2]) == ((5.0, 10), (4.5, 10))
    for sigla, meio, folga in (("TELA-MESA", 0.575, 0.0041), ("TELA-CAPA", 0.6255, 1e-6)):
        fios = _tela(barras, sigla)
        assert Counter(b.id[len(sigla) + 1] for b in fios) == {"T": 80, "L": 25}
        alturas = {b.id[len(sigla) + 1]: b.pontos[0][2] for b in fios}
        assert sum(alturas.values()) / 2 == pytest.approx(meio, abs=folga)
        assert abs(alturas["T"] - alturas["L"]) == pytest.approx(fios[0].bitola / 1000)
        for b in fios:
            (xa, ya, _), (xb, yb, _) = b.pontos
            assert sorted((xa, xb)) == pytest.approx([0.02, 7.98]) if "-L#" in b.id else sorted((ya, yb)) == pytest.approx([0.02, 2.48])


def test_nenhuma_barra_atravessa_outra(pronto):
    """Só avisos leves, os do cobrimento medido na nervura da barra."""
    e, _pav = pronto
    for doc in e.documentos:
        c = co.do_documento(doc)
        itens = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens]
        assert not [i.mensagem for i in itens if i.severidade != "leve"]


def test_o_concreto_tem_o_volume_do_painel_e_da_capa(pronto):
    """LP2, sem recorte: (2,50 × 0,05 + 2 × 0,15 × 0,55 + 2,50 × 0,05) × 8 = 3,32 m³."""
    from estructo.geometria.secoes_pecas import area
    e, _pav = pronto
    doc = next(d for d in e.documentos if d.nome == "LP2")
    assert sum(area(p.contorno) * p.comprimento for p in p3.concreto(doc.aplicacao["modelo_3d"])) == pytest.approx(3.32, rel=1e-6)


def test_o_corte_da_horizontal():
    """Linha de (0, 0) a (1, 1) com 0,1 de cada lado, na altura 0,5: 0,5 ± 0,1·√2. Deitada, na altura 0,06: as pontas avançam √(0,01 − 0,0036) = 0,08."""
    assert p3._corte((0.0, 0.0), (1.0, 1.0), 0.1, 0.5) == pytest.approx((0.5 - 0.1 * math.sqrt(2), 0.5 + 0.1 * math.sqrt(2)))
    assert p3._corte((0.0, 0.0), (1.0, 0.0), 0.1, 0.06) == pytest.approx((-0.08, 1.08))
    assert p3._corte((0.0, 0.0), (1.0, 0.0), 0.1, 0.11) is None


def test_tela_recortada_com_o_painel(pronto):
    """Um canto de 30 × 40 cm tirado: o fio da borda para 2 cm antes do recorte e nenhum entra nele."""
    e, _pav = pronto
    d = copy.deepcopy(next(x for x in e.documentos if x.nome == "LP2").aplicacao["modelo_3d"])
    d["planta"] = [[0.4, 0.0], [8.0, 0.0], [8.0, 2.5], [0.0, 2.5], [0.0, 0.3], [0.4, 0.3]]
    barras, concreto, _contatos = p3.colocar(d)
    fios = [b for b in barras if b.id.startswith("TELA")]
    assert {round(min(p[0] for p in b.pontos), 6) for b in fios if "-L#" in b.id and b.pontos[0][1] < 0.31} == {0.42}
    assert not [b.id for b in fios for x, y, _z in b.pontos if x < 0.42 - 1e-6 and y < 0.32 - 1e-6]
    assert sum(1 for h in concreto if ":mesa" in h.id) == 2


def test_no_modelo_cada_painel_no_seu_lugar(pronto):
    """Os painéis correm em y; o primeiro, de x = 7,30 a 9,80, e o cortado, de 0,20 a 2,30. O fundo fica a 4,00 − 0,65 = 3,35."""
    e, pav = pronto
    laje = pav.lajes[0]
    barras, avisos = barras_do_edificio(e, solidos_da_laje_na_vista(e, laje, pav.id), {laje.id: "L1"})
    assert not avisos and {b.elemento_id for b in barras} == {laje.id}
    for nome, vezes, x0, x1 in (("LP1", 1, 7.30, 9.80), ("LP2", 2, 2.30, 7.30), ("LP3", 1, 0.20, 2.30)):
        dele = [b for b in barras if b.posicao.startswith(nome + " ")]
        c = co.do_documento(next(d for d in e.documentos if d.nome == nome))
        assert len([b for b in dele if b.uso != p3.CANTONEIRA]) == vezes * len(c.barras)
        assert len([b for b in dele if b.uso == p3.CANTONEIRA]) == vezes * len(c.cantoneiras)
        fios = [p for b in dele if "TELA" in b.posicao for p in b.pontos]
        assert (min(p[0] for p in fios), max(p[0] for p in fios)) == pytest.approx((x0 + 0.02, x1 - 0.02), abs=1e-6)
        assert (min(p[1] for p in fios), max(p[1] for p in fios)) == pytest.approx((0.02, 7.98), abs=1e-6)
        de_baixo = min(p[2] for b in dele if b.uso != "estribo" for p in b.pontos)
        assert 3.35 + 0.02 < de_baixo < 3.35 + 0.05
    assert {"LP1 N1", "LP2 N1", "LP1 TELA-MESA-T"} <= {b.posicao for b in barras}
    assert len({b.chave for b in barras}) == len(barras)


def test_o_painel_girado_de_180_graus_e_a_mesma_peca(pronto):
    """O recorte da peça tem de cair no recorte do painel montado, também no que entrou girado."""
    e, pav = pronto
    laje = pav.lajes[0]
    paineis = {q.id: q for q in solidos_da_laje_na_vista(e, laje, pav.id) if q.tipo == "Painel"}
    from shapely.geometry import Polygon
    for doc in e.documentos:
        for p in doc.posicao_modelo["elementos"]:
            c, s = math.cos(p["angulo"]), math.sin(p["angulo"])
            posta = Polygon([(p["x"] + c * x - s * y, p["y"] + s * x + c * y) for x, y in doc.aplicacao["modelo_3d"]["planta"]])
            assert posta.symmetric_difference(Polygon(paineis[p["chave"]].contorno)).area < 0.005
    girada = copy.deepcopy(next(d for d in e.documentos if d.nome == "LP1"))
    planta = girada.aplicacao["modelo_3d"]["planta"]
    L, b = (max(q[k] for q in planta) for k in (0, 1))
    girada.aplicacao["modelo_3d"]["planta"] = [[L - x, b - y] for x, y in planta]
    antes, depois = (pd.posicao_analitica(e, d)["elementos"][0] for d in (next(d for d in e.documentos if d.nome == "LP1"), girada))
    assert abs(math.remainder(antes["angulo"] - depois["angulo"], 2 * math.pi)) == pytest.approx(math.pi)


def test_laje_mudada_avisa(pronto):
    e, pav = pronto
    outro = copy.deepcopy(e)
    laje = outro.pavimentos[1].lajes[0]
    laje.nervura.paineis = laje.nervura.paineis[1:]
    _barras, avisos = barras_do_edificio(outro, solidos_da_laje_na_vista(outro, laje, pav.id), {laje.id: "L1"})
    assert any("mudou de lugar" in a for a in avisos)


def test_recorte_pequeno_feito_depois_do_desenho_avisa(pronto):
    """Recorte de 13 × 13 cm na planta da peça: ela não é mais o painel do modelo."""
    e, _pav = pronto
    doc = copy.deepcopy(next(d for d in e.documentos if d.nome == "LP2"))
    doc.aplicacao["modelo_3d"]["planta"] = [[0.13, 0.0], [8.0, 0.0], [8.0, 2.5], [0.0, 2.5], [0.0, 0.13], [0.13, 0.13]]
    assert pd.posicao_analitica(e, doc) == {}


def test_desenho_antigo_pede_para_refazer(pronto):
    doc = copy.deepcopy(pronto[0].documentos[0])
    del doc.aplicacao["modelo_3d"]
    with pytest.raises(ValueError, match="refaça o detalhe"):
        co.do_documento(doc)


# --- PRE.23d (D-3883): a alça e o conector das mesas -----------------------------------------------------------------------
def test_quatro_alcas_no_eixo_das_nervuras(pronto):
    """LP2: a peça tem 60 cm; o laço passa 10 cm da face de cima (70) e as pernas deitadas ficam a `desce` dela. Cada barra tem o comprimento da
    prancha: 2 × (desce + 10 + perna + gancho) + abertura pelas medidas externas, menos o que as quatro dobras de 90° encurtam no eixo."""
    e, _pav = pronto
    for doc in e.documentos:
        d = doc.aplicacao["modelo_3d"]
        a, barras = d["alca"], co.do_documento(doc).barras
        dobra = 4 if a["phi"] < 20 else 5                                       # NBR 6118, tabela 9.1, a coluna do CA-25
        alcas = _tela(barras, "ALÇA")
        assert len(alcas) == 4 and {(b.aco, b.bitola, b.pino) for b in alcas} == {("A36", a["phi"], dobra * a["phi"])}
        lugares = []
        for b in alcas:
            assert {round(p[1], 6) for p in b.pontos} <= {round(y, 6) for y in d["eixos"]}
            xs, zs = [p[0] for p in b.pontos], [p[2] for p in b.pontos]
            assert (min(zs), max(zs)) == pytest.approx((0.60 - a["desce"], 0.70))
            lugares.append((sum(xs) / len(xs), b.pontos[0][1]))
            assert min(xs) > 0.05 and max(xs) < 7.95
            r, phi = (dobra + 1) / 2 * a["phi"] / 1000, a["phi"] / 1000
            eixo = sum(t.comprimento if isinstance(t, b3.Reto) else t.raio * t.angulo for t in b3.curva(b))
            # do alto do laço: 2 quartos em cima, 2 embaixo, 2 semicírculos e 2 pontas de 2·φ
            em_pe, deitada = a["desce"] + 0.10 - 2 * r, a["perna"] - r
            assert eixo == pytest.approx(2 * (em_pe + deitada + math.pi * r + math.pi * r + 2 * phi), abs=1e-6)
        assert sorted(y for _x, y in lugares) == pytest.approx(sorted(d["eixos"] * 2))
        assert all(min(abs(x - v) for v in (a["lugar"], 8.0 - a["lugar"])) <= 0.04 + 1e-9 for x, _y in lugares)


def test_a_alca_passa_ao_lado_dos_estribos(pronto):
    """Nenhum estribo no lugar das pernas em pé, com os ganchos já postos."""
    e, _pav = pronto
    for doc in e.documentos:
        c = co.do_documento(doc)
        alcas = {b.id for b in _tela(c.barras, "ALÇA")}
        itens = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens]
        assert not [i.mensagem for i in itens if alcas & set(i.ids) and i.classe in ("C1", "C5")]


def test_as_pernas_dos_conectores(pronto):
    """Duas a 45° por conector, nas duas bordas, a (15/2 − 3) = 4,5 cm do meio dele e a 5 mm da borda, com o comprimento de ancoragem."""
    e, _pav = pronto
    doc = next(d for d in e.documentos if d.nome == "LP2")
    d, c = doc.aplicacao["modelo_3d"], co.do_documento(doc)
    x = d["conector"]
    pernas = _tela(c.barras, "CONECTOR")
    lugares = [q[0] for q in x["lugares"] if q[1] == 0.0]
    assert len(pernas) == 2 * 2 * len(lugares) and lugares[0] == pytest.approx(0.40) and lugares[-1] == pytest.approx(7.60)
    esperados = sorted((round(v + s * 0.045, 6), y) for v in lugares for s in (-1, 1) for y in (0.005, 2.495))
    assert sorted((round(b.pontos[0][0], 6), round(b.pontos[0][1], 6)) for b in pernas) == esperados
    tela = max(b.pontos[0][2] + b.bitola / 2000 for b in _tela(c.barras, "TELA-MESA"))
    for b in pernas:
        (xa, ya, za), (xb, yb, zb) = b.pontos
        assert math.dist(*b.pontos) == pytest.approx(x["perna"]) and abs(xb - xa) == pytest.approx(abs(yb - ya)) and za == zb
        assert tela + 0.005 <= za <= 0.60 - 0.005 - 0.005 + 1e-9                 # em cima da tela e embaixo da aba deitada
    assert len(c.pecas) == 2 * 2 * len(lugares)                             # duas abas em cada um
    assert (min(q.z0 for q in c.pecas), max(q.z1 for q in c.pecas)) == pytest.approx((0.56, 0.60), abs=0.00051)


@pytest.mark.parametrize("mesa,capa,sigla", [(0.04, 0.08, "Q246"), (0.04, 0.10, "Q283"), (0.05, 0.05, "Q196")])
def test_as_pernas_nao_cruzam_a_tela_na_mesa_fina(pronto, mesa, capa, sigla):
    """Na mesa de 4 cm com tela de ø5,6 centrada, sobram 20 − 5,6 − 5 da aba = 9,4 mm para a barra de 10: a tela desce, até 4 mm."""
    d = copy.deepcopy(next(x for x in pronto[0].documentos if x.nome == "LP2").aplicacao["modelo_3d"])
    d["mesa"], d["capa"] = mesa, capa
    d["telas"][0].update(tela=sigla, z=0.60 - mesa / 2)
    barras, _concreto, _contatos = p3.colocar(d)
    tela, pernas = _tela(barras, "TELA-MESA"), _tela(barras, "CONECTOR")
    assert pernas and min(b.pontos[0][2] for b in pernas) - 0.005 >= max(b.pontos[0][2] + b.bitola / 2000 for b in tela)
    assert abs(sum({b.pontos[0][2] for b in tela}) / 2 - (0.60 - mesa / 2)) <= 0.004 + 1e-9
    assert max(b.pontos[0][2] for b in pernas) <= 0.60 - 0.005 - 0.005 + 1e-9


def test_alca_ao_lado_da_barra_do_eixo():
    """Nervura larga com três barras de cima: a do meio corre no eixo, e a alça passa ao lado dela, dentro dos estribos."""
    from estructo.modelo import alveolares as al
    s = al.secao_pi_por_medidas("P", largura=2.50, altura=0.40, mesa=0.05, entre=1.25, b_baixo=0.20, b_cima=0.24)
    _p, e, _pav = com_paineis(s)
    for doc in ppd.documentos(e):
        c = co.do_documento(doc)
        d = doc.aplicacao["modelo_3d"]
        if doc.nome == "LP3":                                                   # duas em cima: a alça fica no eixo
            assert all(min(abs(b.pontos[0][1] - y) for y in d["eixos"]) < 1e-9 for b in _tela(c.barras, "ALÇA"))
            continue
        alcas = {b.id: b for b in _tela(c.barras, "ALÇA")}
        assert any(b.marca == 1 and abs(b.pontos[1][1] - y) < 1e-6 for b in c.barras for y in d["eixos"])
        assert all(0.005 < min(abs(b.pontos[0][1] - y) for y in d["eixos"]) < 0.04 for b in alcas.values())
        itens = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens]
        assert not [i.mensagem for i in itens if set(alcas) & set(i.ids) and i.severidade != "leve"]


def test_alca_na_nervura_estreita_com_tres_barras_de_cima():
    """PRE.23p: nervura 12/18, mesa de 5 e altura de 50. As barras de cima ø6,3 ficam a 0 e a 2,96 cm do eixo; com o meio diâmetro das saliências
    (3,6 mm) e o da alça ø20, sobram 29,6 − 2 × (3,6 + 10) = 2,4 mm: a alça só cabe a 1,5 cm do eixo, entre as duas, quase encostada."""
    from estructo.modelo import alveolares as al
    s = al.secao_pi_por_medidas("P", largura=2.50, altura=0.50, mesa=0.05, entre=1.25, b_baixo=0.12, b_cima=0.18)
    _p, e, _pav = com_paineis(s)
    doc = next(d for d in ppd.documentos(e) if d.nome == "LP2")
    c, eixos = co.do_documento(doc), doc.aplicacao["modelo_3d"]["eixos"]
    alcas = _tela(c.barras, "ALÇA")
    assert {b.bitola for b in alcas} == {20.0} and any(b.marca == 1 and abs(b.pontos[1][1] - y) < 1e-6 for b in c.barras for y in eixos)
    assert [min(abs(b.pontos[0][1] - y) for y in eixos) for b in alcas] == pytest.approx([0.015] * 4)
    itens = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens]
    assert not [i.mensagem for i in itens if i.severidade != "leve"]


def test_a_alca_nao_tem_nervuras(pronto):
    from estructo.colisao.nervuras import Nervuras
    n, c = Nervuras(), co.do_documento(pronto[0].documentos[0])
    n.definir(c.barras)
    assert {b.id for b in c.barras} - set(n.barras) == {b.id for b in _tela(c.barras, "ALÇA")}


def test_documento_de_antes_da_alca_abre(pronto):
    e, _pav = pronto
    doc = copy.deepcopy(e.documentos[0])
    for k in ("alca", "conector"):
        del doc.aplicacao["modelo_3d"][k]
    c = co.do_documento(doc)
    assert c.barras and not c.pecas and not _tela(c.barras, "ALÇA") + _tela(c.barras, "CONECTOR")


def test_alca_e_conector_no_ifc(pronto, tmp_path):
    ifcopenshell = pytest.importorskip("ifcopenshell")
    from estructo.bim.exportar_ifc import exportar_ifc
    e, pav = pronto
    laje = pav.lajes[0]
    solidos = solidos_da_laje_na_vista(e, laje, pav.id)
    barras, _avisos = barras_do_edificio(e, solidos, {laje.id: "L1"})
    destino = tmp_path / "pi.ifc"
    exportar_ifc(solidos, destino, pavimentos=e.pavimentos, barras=barras)
    f = ifcopenshell.open(str(destino))
    lisas = [b for b in barras if b.aco == "A36" and b.uso != p3.CANTONEIRA]
    assert len(lisas) == 4 * 4 and {b.posicao for b in lisas} == {f"LP{k} ALÇA" for k in (1, 2, 3)}         # quatro painéis
    assert "Aço A36" in {m.Name for m in f.by_type("IfcMaterial")}
    assert {t.BarSurface for t in f.by_type("IfcReinforcingBarType") if "ALÇA" in t.Name} == {"PLAIN"}
    assert {t.BarSurface for t in f.by_type("IfcReinforcingBarType") if "CONECTOR" in t.Name} == {"TEXTURED"}


def test_no_viewer_so_a_alca_vai_sem_nervuras(pronto):
    from types import SimpleNamespace
    from estructo.bim import viewer
    e, pav = pronto
    laje = pav.lajes[0]
    cena = SimpleNamespace(exibidos=dict(enumerate(solidos_da_laje_na_vista(e, laje, pav.id))))
    b, _todas = viewer._barras(e, cena, {laje.id: "L1"}, {}, [])
    assert b["lisas"] == [k for k, posicao in enumerate(b["pos"]) if posicao.endswith("ALÇA")] and len(b["lisas"]) == 16


# --- PRE.23f: a cantoneira dos conectores no IFC e no Viewer ---------------------------------------------------------------------
def _do_modelo(e, pav):
    laje = pav.lajes[0]
    solidos = solidos_da_laje_na_vista(e, laje, pav.id)
    return solidos, barras_do_edificio(e, solidos, {laje.id: "L1"})[0]


def test_uma_cantoneira_por_conector_com_a_aba_para_dentro(pronto):
    """Na borda y = 0 do LP2 a quina fica a 7,5 cm de cada lado do conector, no topo da mesa (0,60), e a aba deitada vai 4 cm para dentro."""
    doc = next(d for d in pronto[0].documentos if d.nome == "LP2")
    d, c = doc.aplicacao["modelo_3d"], co.do_documento(doc)
    assert len(c.cantoneiras) == len(d["conector"]["lugares"]) == len(_tela(c.barras, "CONECTOR")) / 2
    x, y, s = d["conector"]["lugares"][0]
    q = c.cantoneiras[0].pontos
    assert (x, y, s) == (0.40, 0.0, 1.0)
    assert q == (pytest.approx((0.475, 0.0, 0.60)), pytest.approx((0.325, 0.0, 0.60)), pytest.approx((0.325, 0.04, 0.60)))


def test_cantoneira_no_ifc(pronto, tmp_path):
    """L40 × 5 de 15 cm: (4,0 × 0,5 + 3,5 × 0,5) × 15 = 56,25 cm³, dentro do painel, com a face de cima no topo dele: 5 cm de capa abaixo de 4,00."""
    ifcopenshell = pytest.importorskip("ifcopenshell")
    import ifcopenshell.geom as geom
    from estructo.bim.exportar_ifc import exportar_ifc
    e, pav = pronto
    solidos, barras = _do_modelo(e, pav)
    destino = tmp_path / "pi.ifc"
    exportar_ifc(solidos, destino, pavimentos=e.pavimentos, barras=barras)
    f = ifcopenshell.open(str(destino))
    pecas = [p for p in f.by_type("IfcDiscreteAccessory") if p.ObjectType == "Cantoneira do conector"]
    das_barras = [b for b in barras if b.uso == p3.CANTONEIRA]
    pernas = [b for b in f.by_type("IfcReinforcingBar") if "CONECTOR" in b.Name]
    assert len(pecas) == len(das_barras) == len(pernas) / 2 > 0 and len({p.GlobalId for p in pecas}) == len(pecas)
    assert not [b for b in f.by_type("IfcReinforcingBar") if "CANTONEIRA" in b.Name]
    assert {"Aço A36"} == {r.RelatingMaterial.Name for r in f.by_type("IfcRelAssociatesMaterial") if pecas[0] in r.RelatedObjects}
    ajuste = geom.settings()
    ajuste.set("use-world-coords", True)
    contorno = [q for p in solidos for q in p.contorno]
    x0, x1, y0, y1 = (g(q[k] for q in contorno) for k in (0, 1) for g in (min, max))
    for peca, b in zip(pecas, das_barras, strict=True):
        forma = geom.create_shape(ajuste, peca).geometry
        v = [forma.verts[k:k + 3] for k in range(0, len(forma.verts), 3)]
        t = [forma.faces[k:k + 3] for k in range(0, len(forma.faces), 3)]
        volume = sum(v[i][0] * (v[j][1] * v[k][2] - v[j][2] * v[k][1]) - v[i][1] * (v[j][0] * v[k][2] - v[j][2] * v[k][0])
                     + v[i][2] * (v[j][0] * v[k][1] - v[j][1] * v[k][0]) for i, j, k in t) / 6
        assert volume == pytest.approx(56.25e-6, rel=1e-3)
        zs = [q[2] for q in v]
        assert (min(zs), max(zs)) == pytest.approx((3.91, 3.95), abs=1e-5)
        assert all(x0 - 1e-6 <= q[0] <= x1 + 1e-6 and y0 - 1e-6 <= q[1] <= y1 + 1e-6 for q in v)
        for ponto in b.pontos:                                          # a quina e o fim da aba são vértices dela
            assert min(math.dist(ponto, q) for q in v) < 1e-5


def test_cantoneira_no_viewer(pronto):
    """Vai fora das bitolas e das barras lisas, na ficha com as medidas; o perfil desenhado fecha no volume da peça (meio milímetro acima)."""
    import re
    import shutil
    import subprocess
    from pathlib import Path
    from types import SimpleNamespace
    from estructo.bim import viewer
    e, pav = pronto
    laje = pav.lajes[0]
    cena = SimpleNamespace(exibidos=dict(enumerate(solidos_da_laje_na_vista(e, laje, pav.id))))
    ficha = {"grupos": [["Elemento", []]]}
    b, _todas = viewer._barras(e, cena, {laje.id: "L1"}, {f"{laje.id}|{pav.id}": ficha}, [])
    assert {b["pos"][k] for k in b["L"]["i"]} == {f"LP{k} CANTONEIRA" for k in (1, 2, 3)} and "40" not in b["cores"]
    linhas = dict(next(g[1] for g in ficha["grupos"] if g[0] == "Armadura"))
    assert linhas["LP2 CANTONEIRA"].endswith(" × L40 × 5, 15 cm") and "LP2 ALÇA" in linhas
    if shutil.which("node") is None:
        pytest.skip("sem Node")
    texto = (Path(viewer.__file__).parent / "viewer.html").read_text(encoding="utf-8")
    js = re.search(r"// <perfilL>\n(.*?)// </perfilL>", texto, re.S)[1]
    q = next(x for x in _do_modelo(e, pav)[1] if x.uso == p3.CANTONEIRA).pontos
    saida = subprocess.run(["node", "-e", js + f"const p=[],n=[],t=[];perfilL({json.dumps(q)},{json.dumps(b['L']['secao'])},"
                            "(a,b)=>{p.push(a);n.push(b);},t,0);console.log(JSON.stringify([p,n,t]));"], capture_output=True, text=True, check=True).stdout
    p, n, t = json.loads(saida)
    p = [[c - o for c, o in zip(x, q[0])] for x in p]
    volume = 0.0
    for i, j, k in (t[a:a + 3] for a in range(0, len(t), 3)):
        u, w = ([p[m][c] - p[i][c] for c in range(3)] for m in (j, k))
        normal = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
        volume += sum(a * c for a, c in zip(p[i], normal)) / 6
        assert sum(a * c for a, c in zip(normal, n[i])) > 0             # a normal da face sai do aço
    assert volume == pytest.approx(56.25e-6, rel=1e-6)
    assert max(x[2] for x in p) == pytest.approx(0.0005)


def test_na_nervura_larga_a_tela_so_encosta_nos_estribos():
    """Nervura de 20 a 24 cm em painel de 40: o ramo de cima dos estribos ø5 tem o eixo a 40 − 2 − 0,25 = 37,75 cm, e o fio ø5 que passa por baixo
    dele cabe até 37,75 − 0,5 = 37,25. Com a folga das saliências ele não cabia e entrava 0,5 mm."""
    from estructo.modelo import alveolares as al
    s = al.secao_pi_por_medidas("P", largura=2.50, altura=0.40, mesa=0.05, entre=1.25, b_baixo=0.20, b_cima=0.24)
    c = co.do_documento(next(d for d in ppd.documentos(com_paineis(s)[1]) if d.nome == "LP2"))
    assert {round(b.pontos[0][2], 6) for b in _tela(c.barras, "TELA-MESA-L")} == {0.3725}
    itens = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens]
    assert not [i.mensagem for i in itens if i.classe == "C1" and any("TELA" in k for k in i.ids)]
    estribos = [b for b in c.barras if b.papel == "estribo"]            # preso na tela, o estribo ia à vista só com os quatro cantos
    assert len(estribos) == 150 and min(len(b.pontos) for b in estribos) > 4


def _da_nervura_larga(altura, mesa, nome="LP2"):
    from estructo.modelo import alveolares as al
    s = al.secao_pi_por_medidas("P", largura=2.50, altura=altura, mesa=mesa, entre=1.25, b_baixo=0.20, b_cima=0.24)
    c = co.do_documento(next(d for d in ppd.documentos(com_paineis(s)[1]) if d.nome == nome))
    itens = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens]
    return c, [i.mensagem for i in itens if i.severidade != "leve"], {k: {round(b.pontos[0][2], 6) for b in _tela(c.barras, f"TELA-MESA-{k}")} for k in "TL"}


@pytest.mark.parametrize("altura,nome", [(0.40, "LP2"), (0.60, "LP3")])
def test_na_mesa_de_4_a_tela_assenta_nos_estribos(altura, nome):
    """PRE.23k. Ramo de cima dos estribos ø5 com o eixo a 2 + 0,25 = 2,25 cm do topo. Os fios ø5 ao longo do painel assentam nele, a 2,25 − 0,5 = 1,75 cm
    do topo, e os de través ficam embaixo deles, a 2,25: o meio da tela é o da mesa, 2,0. O topo dela, a 1,5 cm, deixa 1,0 cm até a aba deitada da
    cantoneira (0,5 cm), a barra ø10 do conector. No LP3 de 60, um fio desvia da alça ø25 e fica ao lado dela, sem tocar."""
    c, graves, z = _da_nervura_larga(altura, 0.04, nome)
    assert z == {"T": {round(altura - 0.0225, 6)}, "L": {round(altura - 0.0175, 6)}}
    assert {round(b.pontos[0][2], 6) for b in _tela(c.barras, "CONECTOR")} == {round(altura - 0.010, 6)}
    assert not graves
    assert min(len(b.pontos) for b in c.barras if b.papel == "estribo") > 4      # todos com os ganchos


def test_na_mesa_de_6_a_tela_passa_por_cima_das_barras():
    """PRE.23k. Barras de cima ø10, embaixo do ramo dos estribos (de 37,5 a 38,0 cm); a tela é a Q246, de ø5,6. Os fios ao longo do painel cabem até
    37,5 − 0,28 = 37,22, e os de través, soldados neles, até 37,78. Com 4 mm de folga em volta do meio da mesa (37,0) eles paravam em 37,68 e
    cruzavam as barras de canto; com 5 mm passam."""
    c, graves, z = _da_nervura_larga(0.40, 0.06)
    (zt,), (zl,) = z["T"], z["L"]
    assert zt - zl == pytest.approx(0.0056) and zl <= 0.3722 + 1e-9
    de_cima = [b for b in c.barras if b.marca == 1]
    assert len(de_cima) == 6 and {b.bitola for b in de_cima} == {10.0} and all(zt - b.pontos[1][2] >= 0.005 + 0.0028 - 1e-9 for b in de_cima)
    assert not graves and min(len(b.pontos) for b in c.barras if b.papel == "estribo") > 4


@pytest.mark.parametrize("sigla,phi", [("Q246", 0.0056), ("Q283", 0.0060)])
def test_tela_mais_grossa_na_mesa_de_4_passa_por_baixo_dos_estribos(sigla, phi):
    """PRE.23k. Por cima, 1,75 − 0,28 = 1,47 cm menos a barra ø10 dão 0,47, menos que os 0,5 da aba da cantoneira. Por baixo do ramo dos estribos,
    que acaba em 37,5 cm, o fio ao longo do painel fica a até 37,5 − ø/2 e o de través, a até 37,5 + ø/2."""
    from estructo.modelo import alveolares as al
    s = al.secao_pi_por_medidas("P", largura=2.50, altura=0.40, mesa=0.04, entre=1.25, b_baixo=0.20, b_cima=0.24)
    doc = next(d for d in ppd.documentos(com_paineis(s)[1]) if d.nome == "LP2")
    doc.aplicacao["modelo_3d"]["telas"][0]["tela"] = sigla
    c = co.do_documento(doc)
    assert {round(b.pontos[0][2], 6) for b in _tela(c.barras, "TELA-MESA-L")} == {round(0.375 - phi / 2, 6)}
    assert {round(b.pontos[0][2], 6) for b in _tela(c.barras, "TELA-MESA-T")} == {round(0.375 + phi / 2, 6)}
    itens = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens]
    assert not [i.mensagem for i in itens if i.severidade != "leve"]
