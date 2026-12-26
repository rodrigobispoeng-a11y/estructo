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
