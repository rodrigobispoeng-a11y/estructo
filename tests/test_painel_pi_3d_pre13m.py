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
        assert len(dele) == vezes * len(co.do_documento(next(d for d in e.documentos if d.nome == nome)).barras)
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
    lisas = [b for b in barras if b.aco == "A36"]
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
