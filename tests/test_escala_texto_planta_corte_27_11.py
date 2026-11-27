"""Escala da planta e do corte na folha pelos textos (pedidos do Eng. Rodrigo, 27/11/2026 12h50 Cuiabá):
«para o corte, a escala deve ser de tal forma que os textos tenham pelo menos 2 mm impresso» e «na planta de fôrmas,
alterar a escala na folha, aumentar também os textos de forma proporcional».

Oráculos (cálculo manual; altura impressa = altura no modelo / N):
- corte 30 × 40 m com texto de 400 mm: o texto pede N ≤ 400/2 = 200; a área útil reservada (A1) é 80 × 140 mm e em
  1:200 o corte tem 150 × 200 mm → não cabe; o texto manda: 1:200, em outro lugar da folha (150 × 200 mm de papel).
- corte 10 × 20 m com texto de 400 mm: N ≤ 200; 1:125 → 80 × 160 (não cabe em 140 de altura); 1:150 → 66,7 × 133,3
  cabe → 1:150, centrado na área; texto impresso 400/150 = 2,67 mm ≥ 2.
- critério de 3 mm: N ≤ 400/3 = 133,3 → a maior da lista ≤ 133 é 125.
- planta 10 × 6 m com texto de 2,5 mm de papel: a 1:50 o texto tem 125 mm no modelo; trocada para 1:100 na folha, a
  tela refaz a planta e o texto passa a 250 mm (250/100 = 2,5 mm impressos, a mesma altura).
"""
from __future__ import annotations

import ezdxf
import pytest

from estructo.desenho import folha as fl
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import planta_folha as plf
from estructo.modelo import comandos as cm
from estructo.modelo.pranchas import CriteriosPranchas

TEXTO_PAPEL = 2.5          # mm impressos dos textos da planta sintética


def _desenho(largura_mm: float, altura_mm: float, texto_mm: float | None, camada: str = "FORMA"):
    dxf = ezdxf.new("R2018")
    dxf.layers.add(camada, color=1)
    msp = dxf.modelspace()
    msp.add_lwpolyline([(0, 0), (largura_mm, 0), (largura_mm, altura_mm), (0, altura_mm)], close=True,
                       dxfattribs={"layer": camada})
    if texto_mm is not None:
        msp.add_text("P1", height=texto_mm, dxfattribs={"layer": camada, "insert": (largura_mm / 2, altura_mm / 2)})
    return dxf


def _edificio():
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from tests.test_elementos_fisicos import _edificio as ed_base
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, ed_base())
    return ed, sorted(ed.pavimentos, key=lambda p: -p.cota)[0], cm.Historico(projeto)


def _gerar(ed, pav, hist, criterios, corte_mm, texto_corte):
    def planta(pid, escala=None):
        n = escala or 50
        return _desenho(10000, 6000, TEXTO_PAPEL * n), n

    def corte(pid):
        return _desenho(*corte_mm, texto_corte, "CORTE")
    r = gf.gerar(ed, {"formas"}, [pav.id], criterios, planta=planta, corte=corte)
    ed.folhas.extend(r.novas)
    if not r.diferenca.vazia:
        hist.executar(r.diferenca)
    return r


def _vistas(ed, folha):
    docs = {d.id: d for d in ed.documentos}
    return docs, {docs[v.documento_id].tipo: v for v in fl.vistas_da_folha(ed, folha.id)}


def test_escala_do_corte_pelo_texto():
    assert plf.escala_do_corte(30000, 40000, 80, 140, 400.0, 2.0) == (200, False)
    assert plf.escala_do_corte(10000, 20000, 80, 140, 400.0, 2.0) == (150, True)
    assert plf.escala_do_corte(10000, 20000, 80, 140, 400.0, 3.0) == (125, False)
    assert plf.escala_do_corte(30000, 40000, 80, 140, None, 2.0) == (400, True)      # sem texto: só a área
    assert plf.escala_do_corte(1000, 1000, 80, 140, 50.0, 2.0) == (50, True)         # texto pequeno: a maior escala
    assert plf.menor_texto_mm(_desenho(1000, 1000, 400.0)) == pytest.approx(400.0)
    assert plf.menor_texto_mm(_desenho(1000, 1000, None)) is None


def test_corte_que_nao_cabe_com_texto_de_2mm_vai_para_outro_lugar():
    ed, pav, hist = _edificio()
    c = CriteriosPranchas()
    r = _gerar(ed, pav, hist, c, (30000, 40000), 400.0)
    folha = r.novas[0]
    docs, vistas = _vistas(ed, folha)
    vc = vistas["corte_esquematico"]
    assert vc.escala == 200
    cc = fl.caixa_no_papel(vc, docs[vc.documento_id])
    assert (cc[2] - cc[0], cc[3] - cc[1]) == pytest.approx((150.0, 200.0))
    assert 400.0 / vc.escala >= c.texto_minimo_corte
    assert any("não coube na área reservada" in linha for linha in r.resumo)
    assert fl.problemas_da_folha(ed, folha, c) == []
    assert len(ed.documentos) == 2                     # nenhum documento solto das tentativas


def test_corte_que_cabe_com_texto_de_2mm_fica_centrado_na_area():
    ed, pav, hist = _edificio()
    c = CriteriosPranchas()
    r = _gerar(ed, pav, hist, c, (10000, 20000), 400.0)
    folha = r.novas[0]
    docs, vistas = _vistas(ed, folha)
    vc = vistas["corte_esquematico"]
    assert vc.escala == 150
    area = fl.papel_da_folha(folha, c).reservas["corte"]
    cc = fl.caixa_no_papel(vc, docs[vc.documento_id])
    assert ((cc[0] + cc[2]) / 2, (cc[1] + cc[3]) / 2) == pytest.approx(((area[0] + area[2]) / 2,
                                                                       (area[1] + area[3]) / 2))


def test_criterio_do_menor_texto():
    ed, pav, hist = _edificio()
    c = CriteriosPranchas(texto_minimo_corte=3.0)
    r = _gerar(ed, pav, hist, c, (10000, 20000), 400.0)
    _docs, vistas = _vistas(ed, r.novas[0])
    assert vistas["corte_esquematico"].escala == 125


def test_trocar_a_escala_da_planta_refaz_os_textos_na_proporcao():
    ed, pav, hist = _edificio()
    r = _gerar(ed, pav, hist, CriteriosPranchas(), (10000, 20000), 400.0)
    docs, vistas = _vistas(ed, r.novas[0])
    vp = vistas["planta_formas"]
    planta = docs[vp.documento_id]
    assert plf.menor_texto_mm(plf.dxf_do_documento(planta)) / vp.escala == pytest.approx(TEXTO_PAPEL)
    hist.executar(plf.trocar_escala(ed, vp.id, 100, _desenho(10000, 6000, TEXTO_PAPEL * 100)))
    docs, vistas = _vistas(ed, r.novas[0])
    vp, planta = vistas["planta_formas"], docs[vistas["planta_formas"].documento_id]
    assert vp.escala == 100 and planta.escala == 100
    assert plf.menor_texto_mm(plf.dxf_do_documento(planta)) / vp.escala == pytest.approx(TEXTO_PAPEL)
    hist.desfazer()                                     # um Ctrl+Z volta a escala e o desenho
    docs, vistas = _vistas(ed, r.novas[0])
    vp, planta = vistas["planta_formas"], docs[vistas["planta_formas"].documento_id]
    assert vp.escala == 50 and plf.menor_texto_mm(plf.dxf_do_documento(planta)) == pytest.approx(TEXTO_PAPEL * 50)
