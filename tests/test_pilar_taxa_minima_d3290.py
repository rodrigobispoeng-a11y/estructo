"""D-3290 (25/12/2026): taxa mínima dos pilares como critério `pilares_taxa_minima` (17.3.5.3.1; padrão 0,4 %) e a taxa da obra
lida do TQS para o placar (`comparar_pilares.taxa_minima_da_obra`; o TQS das obras do escritório usa 0,5 %).

Caso à mão: 20 × 50 cm, Ac = 1000 cm²; 6 φ 10 = 6·0,7854 = 4,712 cm²; Nd = 100 kN → 0,15·100/43,48 = 0,345 cm²:
- 0,4 %·Ac = 4,00 cm² ≤ 4,712 → passa;
- 0,5 %·Ac = 5,00 cm² > 4,712 → reprova.
Nd = 1600 kN → 0,15·1600/43,48 = 5,52 cm², maior que os dois: a taxa não muda o mínimo.
"""
from __future__ import annotations

import math

import pytest

from estructo.concreto.secao import Barra
from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios
from estructo.pilares.verificacao import verificar_arranjo
from tests.test_pilar_verificacao import por_item, secao

SEIS_10 = [Barra(x, y, 10.0) for x in (-0.06, 0.06) for y in (-0.20, 0.0, 0.20)]


@pytest.mark.parametrize("taxa, limite, ok, texto", [(0.004, 4.00, True, "0,4%·Ac"), (0.005, 5.00, False, "0,5%·Ac")])
def test_taxa_minima_na_verificacao(taxa, limite, ok, texto):
    v = por_item(verificar_arranjo(secao(SEIS_10), [("C1", 100.0, 0.0, 0.0)], taxa_minima=taxa))["17.3.5.3.1"]
    assert v.limite * 1e4 == pytest.approx(limite)
    assert v.ok is ok and texto in v.porque


@pytest.mark.parametrize("taxa", [0.004, 0.005])
def test_parcela_da_normal_continua_valendo(taxa):
    v = por_item(verificar_arranjo(secao(SEIS_10), [("C1", 1600.0, 0.0, 0.0)], taxa_minima=taxa))["17.3.5.3.1"]
    assert v.limite * 1e4 == pytest.approx(5.52, abs=0.005)


def test_padrao_continua_0_4_por_cento():
    v = por_item(verificar_arranjo(secao(SEIS_10), [("C1", 100.0, 0.0, 0.0)]))["17.3.5.3.1"]
    assert v.limite * 1e4 == pytest.approx(4.0)
    assert opcoes_dos_criterios().taxa_minima == pytest.approx(0.004) == OpcoesPilar().taxa_minima


def test_criterio_vai_ao_arranjo():
    from estructo.modelo import Criterio
    o = opcoes_dos_criterios([Criterio("pilares_taxa_minima", 0.5)])
    assert o.taxa_minima == pytest.approx(0.005) and o.kw_arranjo()["taxa_minima"] == pytest.approx(0.005)


@pytest.mark.parametrize("forma, area", [("retangular", 0.20 * 0.50),
                                         ("circular", 48 / 2 * 0.20 ** 2 * math.sin(2 * math.pi / 48))])
def test_necessario_do_pilar_pouco_carregado_e_a_taxa_vezes_ac(forma, area):
    """Nd = 100 kN, sem momento além do mínimo: governa o As,mín, 0,4 %·Ac ou 0,5 %·Ac (retângulo: 4,00 e 5,00 cm²).
    A seção circular do modelo é o polígono inscrito de 48 lados: Ac = n/2·r²·sen(2π/n)."""
    from estructo.pilares.as_necessario import as_necessario
    from estructo.pilares.calculadora import DadosPilar, calcular
    geo = dict(b=0.20, h=0.50) if forma == "retangular" else dict(b=0.40, h=0.40, forma="circular")
    necessarios = []
    for taxa in (0.004, 0.005, 0.004):                      # a volta a 0,4 % não pode vir da memória da rodada de 0,5 %
        r = calcular(DadosPilar(comprimento=2.8, le_x=2.8, le_y=2.8, fck=30.0, cobrimento=0.03, estribo_mm=5.0, n=100.0,
                                opcoes=OpcoesPilar(taxa_minima=taxa), **geo))
        assert r.escolha.arranjo.area >= taxa * area - 1e-12
        necessarios.append(as_necessario(r.escolha).as_nec)
    assert necessarios == pytest.approx([0.004 * area, 0.005 * area, 0.004 * area], rel=2e-3)


def test_verificar_secao_e_memorial_usam_a_taxa():
    from estructo.pilares import verificar_secao as vs
    from estructo.pilares.memoria_pilar import _verificacao_arranjo
    barras = [(b.x, b.y, b.bitola_mm) for b in SEIS_10]
    s, casos = secao(SEIS_10), [("C1", 100.0, 0.0, 0.0, 0.0, 1.0)]
    assert vs.verificar(s, barras, casos).as_min * 1e4 == pytest.approx(4.0)
    assert vs.verificar(s, barras, casos, 0.08, 0.005).as_min * 1e4 == pytest.approx(5.0)
    for taxa, texto in ((0.004, "0,004·Ac)"), (0.005, "0,005·Ac)")):
        v = por_item(verificar_arranjo(s, [("C1", 100.0, 0.0, 0.0)], taxa_minima=taxa))["17.3.5.3.1"]
        assert _verificacao_arranjo(v).expressao.endswith(texto)


# --- a taxa da obra, da LISPIL do TQS ---------------------------------------------------------------------------------
def _lispil(pilar: str, taxas: list[float]) -> str:
    linhas = [f" PILAR:{pilar}"]
    for k, taxa in reversed(list(enumerate(taxas, 1))):
        linhas += [f"|L.  {k}  20.0  50.0 0.5   6 10.0  5.0   6   3   0   4.71 0.5   4.00|   77.2    55.9  |     4.8          17.6     0.0 |",
                   "|  Cobrimento[cm]   fck[MPa] GamaAço  GamaConcreto   AsMax[%]  AsMin[%]  GmapN  GmapM  GmavN Gmavm |",
                   f"|     2.5             25.0     1.15       1.40        9.00     {taxa:.2f}       1.40   1.40   1.40  1.40 |"]
    return "\n".join(linhas) + "\n"


def _obra(tmp_path, arquivos: dict[str, str]):
    for nome, texto in arquivos.items():
        arq = tmp_path / "PILAR" / nome
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text(texto, encoding="cp850")
    return tmp_path


def test_taxa_da_obra_junta_a_raiz_e_as_subpastas(tmp_path):
    from estructo.tqs.comparar_pilares import taxa_minima_da_obra
    pasta = _obra(tmp_path, {"LISPIL.LST": _lispil("P1", [0.5]), "0001/LISPIL.LST": _lispil("P1", [0.5]),
                             "0002/LISPIL.LST": _lispil("P2", [0.5, 0.5])})
    assert taxa_minima_da_obra(pasta) == (0.5, [])


def test_taxas_diferentes_ficam_com_a_maioria_e_avisam(tmp_path):
    from estructo.tqs.comparar_pilares import taxa_minima_da_obra
    pasta = _obra(tmp_path, {"0001/LISPIL.LST": _lispil("P1", [0.5, 0.5]), "0002/LISPIL.LST": _lispil("P2", [0.4])})
    taxa, avisos = taxa_minima_da_obra(pasta)
    assert taxa == 0.5 and len(avisos) == 1 and "0,4 % em 1 lances, 0,5 % em 2 lances" in avisos[0]


def test_obra_sem_listagem_de_pilares(tmp_path):
    from estructo.tqs.comparar_pilares import taxa_minima_da_obra
    assert taxa_minima_da_obra(tmp_path) == (None, [])


def test_importar_a_obra_nao_muda_o_padrao():
    """Decisão do Eng. Rodrigo (11/12/2026): o padrão do programa fica em 0,4 %; só o placar usa a taxa da obra."""
    import inspect

    from estructo.tqs import criterios_pasta, edificio_pasta
    assert "pilares_taxa_minima" not in inspect.getsource(edificio_pasta) + inspect.getsource(criterios_pasta)
