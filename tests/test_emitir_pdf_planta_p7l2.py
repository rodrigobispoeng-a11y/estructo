"""P.7l2: o PDF da folha de fôrmas — a planta do pavimento (DXF da P.7l1, em cm) num bloco na escala da vista, dentro
da moldura, fora do carimbo e das áreas reservadas.

Oráculo (cálculo manual, folha A1 com os critérios padrão):
- papel 841 × 594, moldura (25, 10, 831, 584), carimbo (651, 10, 831, 130);
- reservas da folha de fôrmas: notas (651, 130, 831, 584), corte (561, 10, 651, 160), detalhes típicos
  (25, 10, 561, 110);
- as faixas livres (25, 130, 831, 584) e (25, 10, 651, 584), menos as reservas, dão dois retângulos máximos:
  A = (25, 110, 561, 584), 536 × 474, e B = (25, 160, 651, 584), 626 × 424;
- com o afastamento de 10 mm da moldura: A = (35, 120, 551, 574), 516 × 454, e B = (35, 170, 641, 574), 606 × 404.
- Planta 30 × 20 m em 1:50: 600 × 400 mm; não cabe em A (516 < 600), cabe em B; centro de B (338, 372).
  Fator do bloco: 1 cm do modelo = 10 mm / 50 = 0,2 mm de papel.
- Planta 40 × 20 m em 1:50: 800 × 400, não cabe; 1:75 (a usual seguinte): 533,3 × 266,7, cabe em B, não em A.
"""
from __future__ import annotations

from pathlib import Path

import ezdxf
import pytest

from estructo.desenho import emitir as emt
from estructo.desenho import folha as fl
from estructo.desenho import saida_folha as sf
from estructo.modelo import emissao as em
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_emitir_p7l import _montado


def _planta(largura_cm: float, altura_cm: float, x0: float = 1000.0, y0: float = -500.0):
    d = ezdxf.new("R2018")
    d.header["$INSUNITS"] = 5                               # cm, como a P.7l1
    d.header["$LTSCALE"] = 50.0
    d.layers.add("FORMAS", color=1)
    d.modelspace().add_lwpolyline([(x0, y0), (x0 + largura_cm, y0), (x0 + largura_cm, y0 + altura_cm),
                                   (x0, y0 + altura_cm)], close=True, dxfattribs={"layer": "FORMAS"})
    d.modelspace().add_text("P1", height=15.0, dxfattribs={"layer": "FORMAS"}).set_placement((x0 + 50, y0 + 50))
    return d


def test_areas_livres_e_escala():
    # P.7m5: oráculo do carimbo provisório (P.7b), que continua como opção nos critérios; o do escritório está em test_carimbo_escritorio_p7m5
    p = fl.papel("A1", CriteriosPranchas(modelo_carimbo="Provisório"), "Formas")
    livres = sorted(sf.areas_livres(p.faixas_livres, p.reservas.values()))
    assert livres == [(25.0, 110.0, 561.0, 584.0), (25.0, 160.0, 651.0, 584.0)]
    assert sf.escala_da_planta(30000.0, 20000.0, p, 50) == (50, (35.0, 170.0, 641.0, 574.0))
    with pytest.raises(sf.PlantaNaoCabe, match="permita reduzir a escala"):
        sf.escala_da_planta(40000.0, 20000.0, p, 50)
    c = CriteriosPranchas(permitir_reducao_escala=True, modelo_carimbo="Provisório")
    assert sf.escala_da_planta(40000.0, 20000.0, p, 50, c) == (75, (35.0, 170.0, 641.0, 574.0))


def test_folha_com_a_planta_no_bloco():
    projeto, e, s1 = _montado()
    formas = e.folhas[1]
    dxf, n = sf.dxf_da_folha_planta(projeto, e, formas, _planta(3000.0, 2000.0), 50)
    ins = dxf.modelspace().query("INSERT").first
    assert n == 50 and ins.dxf.name == sf.BLOCO_PLANTA
    assert ins.dxf.xscale == pytest.approx(0.2) and ins.dxf.yscale == pytest.approx(0.2)
    # o centro da planta (2500, 500) cm cai no centro de B (338, 372)
    assert ins.dxf.insert.x + 2500.0 * 0.2 == pytest.approx(338.0)
    assert ins.dxf.insert.y + 500.0 * 0.2 == pytest.approx(372.0)
    # a escala no carimbo; P.7m5: no do escritório, na terceira linha do assunto. OBRA-3 R02 folha 010 (09/12/2026):
    # na planta de fôrmas, como as da entrega, a terceira linha é «QUANTITATIVOS/DET. TÍPICO» (a escala fica no título
    # da planta)
    textos = {t.dxf.text for t in dxf.modelspace().query("TEXT")}
    assert "QUANTITATIVOS/DET. TÍPICO" in textos and "ESCALA 1:50" not in textos
    assert dxf.header["$LTSCALE"] == pytest.approx(50.0)
    assert len(dxf.blocks.get(sf.BLOCO_PLANTA).query("LWPOLYLINE")) == 1


def test_emitir_folha_de_formas_em_pdf(tmp_path):
    projeto, e, s1 = _montado()
    formas = e.folhas[1]

    def gravar(pav, caminho, largura=3000.0):
        _planta(largura, 2000.0).saveas(caminho)
        return 50.0

    r = emt.emitir(projeto, e, [formas.id], tmp_path / "a", "14/11/2026", gravar_planta=gravar)
    assert sorted(Path(p).suffix for p in r.arquivos) == [".dxf", ".pdf"] and r.avisos == []
    assert r.emitidas == [formas.id]
    pdf = next(Path(p) for p in r.arquivos if p.endswith(".pdf"))
    assert pdf.name.endswith("-R00.pdf") and pdf.read_bytes().startswith(b"%PDF")
    r = emt.emitir(projeto, e, [formas.id], tmp_path / "b", "14/11/2026", ["pdf"], gravar_planta=gravar)
    assert [Path(p).suffix for p in r.arquivos] == [".pdf"] and sorted(x.name for x in (tmp_path / "b").iterdir()) \
        == [Path(r.arquivos[0]).name]                                               # a planta temporária some
    r = emt.emitir(projeto, e, [formas.id], tmp_path / "c", "14/11/2026", ["pdf"],
                   gravar_planta=lambda pav, caminho: gravar(pav, caminho, 4000.0))
    assert r.arquivos == [] and r.emitidas == [] and "não cabe na folha A1" in r.avisos[0]
    projeto.criterios_pranchas.permitir_reducao_escala = True
    r = emt.emitir(projeto, e, [formas.id], tmp_path / "d", "14/11/2026", ["pdf"],
                   gravar_planta=lambda pav, caminho: gravar(pav, caminho, 4000.0),
                   criterios=projeto.criterios_pranchas)
    assert len(r.arquivos) == 1 and r.avisos == ["Fôrmas do Tipo: a planta não cabe na folha em 1:50; o PDF saiu em 1:75."]
    assert formas.status == em.EM_EDICAO                                            # o edifício não muda aqui


def test_hachura_cinza_da_planta():
    # ACI 9 = (192, 192, 192) e ACI 253 são tons de cinza; ACI 4 (ciano) não
    assert sf._e_cinza("#c0c0c0") and sf._e_cinza("#c0c0c0ff") and not sf._e_cinza("#00ffff")


def test_tabela_de_consumo_vai_para_baixo_quando_ao_lado_nao_cabe():
    """T.10f (OBRA-2 02-COBERTURA, 1015 × 508 mm na A0 a 1:50): a tabela «CONSUMO PREVISTO DE MATERIAIS» à direita
    não deixa a planta caber; embaixo dela, sim, na escala da vista.
    Oráculo (A1, retângulo B = 606 × 404 mm com o afastamento): planta 25 × 15 m → 500 × 300 mm; tabela de
    136 × 35 mm (680 × 175 cm) a 20 mm (100 cm) à direita: 500 + 20 + 136 = 656 > 606, não cabe. Embaixo, alinhada
    pela direita (x de 3500 − 680 = 2820 a 3500 cm) e com o topo 100 cm abaixo da planta (y0 = −500 → topo −600):
    500 × (300 + 20 + 35) = 500 × 355 mm, cabe em 1:50."""
    projeto, e, s1 = _montado()
    planta = _planta(2500.0, 1500.0)
    planta.layers.add("NOTA-CAIXA")
    planta.modelspace().add_lwpolyline([(3600.0, 1000.0), (4280.0, 1000.0), (4280.0, 825.0), (3600.0, 825.0)],
                                       close=True, dxfattribs={"layer": "NOTA-CAIXA"})
    dxf, n = sf.dxf_da_folha_planta(projeto, e, e.folhas[1], planta, 50)
    assert n == 50
    caixa = planta.modelspace().query('LWPOLYLINE[layer=="NOTA-CAIXA"]').first
    xs = [p[0] for p in caixa.get_points()]
    ys = [p[1] for p in caixa.get_points()]
    assert (min(xs), max(xs), max(ys), min(ys)) == pytest.approx((2820.0, 3500.0, -600.0, -775.0))


def test_tabela_fica_ao_lado_quando_cabe():
    projeto, e, s1 = _montado()
    planta = _planta(2000.0, 1500.0)
    planta.layers.add("NOTA-CAIXA")
    planta.modelspace().add_lwpolyline([(3100.0, 1000.0), (3780.0, 1000.0), (3780.0, 825.0), (3100.0, 825.0)],
                                       close=True, dxfattribs={"layer": "NOTA-CAIXA"})
    dxf, n = sf.dxf_da_folha_planta(projeto, e, e.folhas[1], planta, 50)       # 400 + 20 + 136 = 556 ≤ 606
    caixa = planta.modelspace().query('LWPOLYLINE[layer=="NOTA-CAIXA"]').first
    assert n == 50 and min(p[0] for p in caixa.get_points()) == pytest.approx(3100.0)
