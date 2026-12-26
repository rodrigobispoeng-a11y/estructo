"""Planta de fôrmas e corte esquemático como desenhos da folha (pedido do Eng. Rodrigo, 27/11/2026 12h35 Cuiabá, opção
«Desenhos na folha (como os detalhes)»).

Oráculos: a planta sintética é um retângulo de 10 m × 6 m (10 000 × 6 000 mm do modelo) e o corte, um de 30 m × 40 m.
- planta a 1:50 → 200 × 120 mm de papel, no primeiro lugar livre da área útil (o mesmo `lugar_livre` dos detalhes);
- o corte cabe na área reservada (A1: 90 × 150 mm, menos meia folga de cada lado) na menor escala da lista em que
  30 000/N ≤ largura e 40 000/N ≤ altura: com a área útil de 80 × 140 mm (afastamento 10 → 5 de cada lado),
  N = 300 (100 × 133 mm não cabe em 80 de largura; 400 → 75 × 100 cabe) → 1:400, centrado na área.
"""
from __future__ import annotations

import ezdxf
import pytest

from estructo.desenho import folha as fl
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import planta_folha as plf
from estructo.modelo import comandos as cm
from estructo.modelo.pranchas import CriteriosPranchas


def _retangulo(largura_mm: float, altura_mm: float, camada: str = "FORMA"):
    dxf = ezdxf.new("R2018")
    dxf.layers.add(camada, color=1)
    dxf.modelspace().add_lwpolyline([(0, 0), (largura_mm, 0), (largura_mm, altura_mm), (0, altura_mm)], close=True,
                                    dxfattribs={"layer": camada})
    return dxf


def _edificio():
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from tests.test_elementos_fisicos import _edificio as ed_base
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, ed_base())
    return projeto, ed, sorted(ed.pavimentos, key=lambda p: -p.cota)[0], cm.Historico(projeto)


def _gerar(ed, pav, hist, criterios):
    pedidos = []

    def planta(pid):
        pedidos.append(("planta", pid))
        return _retangulo(10000, 6000), 50

    def corte(pid):
        pedidos.append(("corte", pid))
        return _retangulo(30000, 40000, "CORTE")
    r = gf.gerar(ed, {"formas"}, [pav.id], criterios, planta=planta, corte=corte)
    ed.folhas.extend(r.novas)
    if not r.diferenca.vazia:
        hist.executar(r.diferenca)
    return r, pedidos


def test_gerar_formas_poe_planta_e_corte_na_folha():
    projeto, ed, pav, hist = _edificio()
    c = CriteriosPranchas()
    r, pedidos = _gerar(ed, pav, hist, c)
    assert pedidos == [("corte", pav.id), ("planta", pav.id)]      # o corte primeiro: a área dele pode crescer
    folha = r.novas[0]
    docs = {d.id: d for d in ed.documentos}
    vistas = {docs[v.documento_id].tipo: v for v in fl.vistas_da_folha(ed, folha.id)}
    assert set(vistas) == {"planta_formas", "corte_esquematico"}
    vp, vc = vistas["planta_formas"], vistas["corte_esquematico"]
    assert vp.escala == 50
    cp = fl.caixa_no_papel(vp, docs[vp.documento_id])
    assert (cp[2] - cp[0], cp[3] - cp[1]) == pytest.approx((200.0, 120.0))
    p = fl.papel_da_folha(folha, c)
    area = p.reservas["corte"]
    assert (area[2] - area[0], area[3] - area[1]) == pytest.approx((90.0, 150.0))
    assert vc.escala == 400
    cc = fl.caixa_no_papel(vc, docs[vc.documento_id])
    assert (cc[2] - cc[0], cc[3] - cc[1]) == pytest.approx((75.0, 100.0))
    assert ((cc[0] + cc[2]) / 2, (cc[1] + cc[3]) / 2) == pytest.approx(((area[0] + area[2]) / 2,
                                                                       (area[1] + area[3]) / 2))
    assert fl.problemas_da_folha(ed, folha, c) == []                 # o corte no lugar dele não é conflito
    assert all(not fl.conflitos_da_posicao(ed, folha, v.id, v.posicao, criterios=c) for v in vistas.values())
    # o DXF da vista é o desenho guardado (mm do modelo), não o retângulo da caixa
    from estructo.desenho import saida_folha as sf
    dxf = sf.dxf_da_vista(docs[vp.documento_id], c)
    assert [e.dxf.layer for e in dxf.modelspace()] == ["FORMA"]
    # gerar de novo não repete: a folha já tem os dois
    r2, pedidos2 = _gerar(ed, pav, hist, c)
    assert not r2.novas and r2.diferenca.vazia and pedidos2 == []


def test_folha_de_formas_que_ja_existe_recebe_os_dois_e_desfaz_numa_acao():
    from estructo.modelo.emissao import Folha
    projeto, ed, pav, hist = _edificio()
    ed.folhas.append(Folha("Planta de fôrmas", "Formas", "A1", pav.id))
    r, _ = _gerar(ed, pav, hist, CriteriosPranchas())
    assert not r.novas
    assert len(fl.vistas_da_folha(ed, ed.folhas[0].id)) == 2 and len(ed.documentos) == 2
    hist.desfazer()
    assert ed.vistas_folha == [] and ed.documentos == []


def test_trocar_o_desenho_guardado():
    projeto, ed, pav, hist = _edificio()
    _gerar(ed, pav, hist, CriteriosPranchas())
    planta = next(d for d in ed.documentos if plf.e_planta(d))
    assert plf.mesmo_desenho(planta, _retangulo(10000, 6000))
    maior = _retangulo(12000, 6000)
    assert not plf.mesmo_desenho(planta, maior)
    hist.executar(plf.trocar_dxf(ed, planta.id, maior))
    planta = next(d for d in ed.documentos if plf.e_planta(d))
    from estructo.desenho import documento as dd
    assert dd.caixa(planta) == pytest.approx((0.0, 0.0, 12.0, 6.0))
    assert plf.mesmo_desenho(planta, maior)


def test_em_mm_e_escala_que_cabe():
    dxf = plf.em_mm(_retangulo(3, 4), 1000.0)                      # um DXF em metros
    assert plf._caixa_mm(dxf) == pytest.approx((0.0, 0.0, 3000.0, 4000.0))
    assert plf.escala_que_cabe(30000, 40000, 80, 140) == 400
    assert plf.escala_que_cabe(1000, 1000, 80, 140) == 50
