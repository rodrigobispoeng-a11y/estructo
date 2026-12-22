"""VI.11b2: cabos escritos no VPR.DAT do V-PRO e resultados lidos dele (arquivo sintético, com a estrutura do programa)."""
import importlib.util
import sys
from pathlib import Path

import pytest

ARQ = Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte" / "vpro_no_tqs.py"
_esp = importlib.util.spec_from_file_location("vpro_no_tqs", ARQ)
vt = importlib.util.module_from_spec(_esp)
sys.modules["vpro_no_tqs"] = vt
_esp.loader.exec_module(vt)

VIGA = """<m_element><m_index>{i}</m_index><m_title>{t}</m_title><m_spans><m_span><m_lenght>16</m_lenght>
<m_support><m_title>P2</m_title><m_lenght>0.25</m_lenght></m_support>
<m_support><m_title>P10</m_title><m_lenght>0.25</m_lenght></m_support></m_span></m_spans>
<dataVPR><prestressing><tendons />
<p00><ArrayOfDouble><double>8.125</double><double>1000</double></ArrayOfDouble></p00><phases /></prestressing>
<passiveReinforcement><bottomReinforcementBending><ArrayOfDouble><double>8.125</double><double>0.003</double>
</ArrayOfDouble></bottomReinforcementBending></passiveReinforcement></dataVPR></m_element>"""
DAT = ('<?xml version="1.0"?>\n<TQS_RN_CLASSES><m_building><m_elements>' + VIGA.format(i=6, t="V6")
       + VIGA.format(i=7, t="V7") + "</m_elements></m_building></TQS_RN_CLASSES>")
CABO = {"nome": "C1", "n": 10, "pontos": [[5, 71.8, 0], [812.5, 8, 0], [1620, 71.8, 0]]}


def test_cabo_entra_so_na_viga_pedida():
    """À mão: 10 ø12,7 = 10 × 0,99 cm² = 9,9e-4 m² e 10 × 149 = 1490 kN; comprimento 16 + 0,25 = 16,25 m."""
    texto = vt.inserir_cabos(DAT, {"V7": [CABO]})
    res = vt.ler_resultados(texto)
    assert res["V6"]["cabos"] == [] and res["V7"]["cabos"] == [("C1", 10)]
    assert "<ap>0.00099</ap><pi>1490</pi>" in texto and "<x>8.125</x><y>0.08</y>" in texto
    assert "<x>16.25</x><y>0</y><tetaZ>NaN</tetaZ>" in texto
    assert texto.count("<PrestressPhase>") == 1 and "<string>C1</string>" in texto


def test_relancar_troca_o_cabo_em_vez_de_somar():
    texto = vt.inserir_cabos(vt.inserir_cabos(DAT, {"V6": [CABO]}), {"V6": [{**CABO, "n": 12}]})
    assert vt.ler_resultados(texto)["V6"]["cabos"] == [("C1", 12)]


def test_viga_que_nao_existe_e_recusada():
    with pytest.raises(ValueError, match="V9"):
        vt.inserir_cabos(DAT, {"V9": [CABO]})


def test_resultados_por_secao():
    r = vt.ler_resultados(DAT)["V6"]
    assert r["pinf"] == [[8.125, 1000.0]] and r["as_inf"] == [[8.125, 0.003]]
