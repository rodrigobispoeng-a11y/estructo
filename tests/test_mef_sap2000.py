"""MF.10: modelos inteiros da calculadora de elementos finitos contra os resultados do SAP2000 v24 guardados em
`tests/dados/sap2000_*.npz`, tirados pela API com `tools/bench/sap2000_mf10.py`, na mesma malha: apoio elástico em faces de
sólidos e de áreas (D-2658), momento dentro do trecho de barra em segunda ordem e frequências com a massa das cargas."""
from pathlib import Path

import numpy as np
import pytest

from estructo.mef import analise as an
from estructo.mef import exemplos as ex
from estructo.mef import modal as md
from estructo.mef import modelo as mo
from tools.bench import sap2000_comparar as sc
from tools.bench import sap2000_mf10 as b

DADOS = Path(__file__).parent / "dados"
# a segunda ordem é iterativa nos dois programas: o SAP2000 para em 1e-8 da força e a calculadora em 1e-6 do deslocamento
CASOS = {"solo_solidos": (b.bloco_no_solo, 1e-8), "solo_areas": (b.radier, 1e-8), "p_delta": (b.portico_3d, 2e-5)}


@pytest.mark.parametrize("nome", CASOS)
def test_igual_ao_sap2000(nome):
    modelo, tol = CASOS[nome]
    sap = np.load(DADOS / f"sap2000_{nome}.npz")
    m = modelo()
    r = an.calcular(m)
    assert np.allclose(r.malha.nos, sap["nos"], atol=1e-9)
    linhas = sc.comparar(r, b.caso_ultimo(m), sap)
    assert len(linhas) >= 9
    assert {g: d / v for g, v, d in linhas if d > tol * v} == {}


def test_frequencias_iguais_as_do_sap2000():
    """Pórtico com viga articulada: a massa da viga vai para as pontas como a reação de engastamento da carga dela."""
    m = ex.pilar_esbelto()
    m.p_delta = False
    sap = np.load(DADOS / "sap2000_frequencias.npz")["f"]
    assert md.calcular(m, len(sap)).frequencias == pytest.approx(sap, rel=1e-6)


def test_momento_em_segunda_ordem_no_meio_do_trecho():
    """Pilar biapoiado, N de compressão e carga uniforme: M no meio = q/k²·(sec(k·L/2) − 1), k² = N/EI (Timoshenko e Gere). A conta à
    mão usa a flecha exata; a da calculadora, a dos momentos do trecho: com oito trechos, menos de 0,1 %."""
    m = mo.Modelo("Pilar", mo.PLANO, p_delta=True, cortante_barras=False)
    m.secoes = [mo.SecaoBarra("S", "C30", "retangular", {"b": 0.2, "h": 0.2})]
    m.casos = [mo.Caso("Q")]
    v = m.nova_barra((0, 0, 0), (0, 0, 4), "S")
    m.ponto(1).vinculo, m.ponto(2).vinculo = (True, True, True, True, False, True), (True, True, False, True, False, True)
    m.cargas_ponto = [mo.CargaPonto("Q", 2, (0, 0, -400.0, 0, 0, 0))]
    m.cargas_barra = [mo.CargaBarra("Q", v.id, (5.0, 0, 0))]
    m.combinacoes = [mo.Combinacao("U", mo.ELU, {"Q": 1.0})]
    r = an.calcular(m)
    ei = m.material("C30").e * 1000.0 * 0.2 ** 4 / 12
    k = np.sqrt(400.0 / ei)
    s, d = r.diagrama(v.id, "U")
    exato = 5.0 / k ** 2 * (np.cos(k * (s - 2.0)) / np.cos(k * 2.0) - 1)
    assert np.abs(np.abs(d["My"]) - exato).max() <= 1e-3 * exato.max()
    m.p_delta = False
    primeira = an.calcular(m, r.malha).diagrama(v.id, "Q")[1]["My"]
    assert np.allclose(r.diagrama(v.id, "Q")[1]["My"], primeira, rtol=0, atol=1e-9 * exato.max())      # o caso isolado não muda
