"""D-2537 (VI.11b2c3): 0,95·γz também acima de 1,3 nos pilares e fundações, como o MultH do TQS sem P-Δ.

Oráculo à mão (pilar 20 × 60 de 3 m do `test_estabilidade_favt._modelo`: EI = 9447,1 kN·m², 3EI/L³ = 1049,68 kN/m;
P = 400 kN, M = 5 kN·m e F = 10 kN no topo; combinação 1,4·Permanente + 0,84·Vento):
  u do vento = 0,84·10/1049,68 = 0,0080024 m; u das verticais = 1,4·5·3²/(2·9447,1) = 0,0033344 m;
  ΔM = 560·0,0113368 = 6,3486 kN·m; M1 = 0,84·10·3 = 25,2 kN·m; γz = 1/(1 − 6,3486/25,2) = 1,3368 > 1,3;
  momento na base = 1,4·5 + 0,95·1,3368·25,2 = 7 + 32,002 = 39,002 kN·m.
Conferência no TQS V26 (edifício de validação de 19 tipos, PORALF.LST): FAVt 1,527 → MultH 1,451 = 0,95·1,527.
"""
import math
from types import SimpleNamespace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import estabilidade as es
from estructo.analitico import p_delta as pd
from estructo.tqs.comparar_estabilidade import multh_nas_combinacoes
from test_estabilidade_favt import COMB, _modelo

pytestmark = pytest.mark.usefixtures("segunda_ordem_modulo_norma_antes_d2600")          # D-2600

PORALF = """Parâmetro de estabilidade (FAVt ) para combinações de ELU - vigas e lajes
=====
Caso   Ang     CTot       M2     CHor       M1    MultH   FAVt   Alfa  Obs
   5   90.   1000.0     10.0     50.0   1000.0    1.111   1.169 0.900
Parâmetro de estabilidade (FAVt ) para combinações de ELU - pilares e fundações
=====
Caso   Ang     CTot       M2     CHor       M1    MultH   FAVt   Alfa  Obs
  28  270.   1000.0    270.0     50.0   1000.0    1.451   1.527 1.392  AB DE
  29    0.   1000.0    160.0     40.0   1000.0    1.192   1.254 1.039   B D
Observações IMPORTANTES
"""


def test_acima_de_1_3_com_0_95_gama_z_a_mao():
    s, r = _modelo(P=400.0, M=5.0, F=10.0)
    gamas, mapa, ext, av = pd.segunda_ordem(s, r, [COMB], modo=pd.SEM_LIMITE)
    assert gamas[0].valor == pytest.approx(1.3368, abs=2e-4)
    assert ext == r                                                    # nenhum caso do P-Δ
    assert [a.split(":")[0] for a in av] == ["S11-GAMA-Z-SEM-LIMITE"]
    [e] = [x for x in cm.esforcos_de_pilares(s, ext, [COMB], mapa) if x.estacao == "base"]
    assert math.hypot(e.Mx, e.My) == pytest.approx(39.002, abs=0.01)
    assert e.N == pytest.approx(560.0, rel=1e-9)


def test_ate_1_3_igual_ao_padrao():
    s, r = _modelo(P=400.0, M=-5.0, F=10.0)
    padrao, sem = pd.segunda_ordem(s, r, [COMB]), pd.segunda_ordem(s, r, [COMB], modo=pd.SEM_LIMITE)
    assert sem[1] == padrao[1] and sem[3] == []


def test_instavel_continua_recusado():
    s, r = _modelo(P=4000.0, M=0.0, F=10.0)
    _g, mapa, _ext, av = pd.segunda_ordem(s, r, [COMB], modo=pd.SEM_LIMITE)
    assert mapa["ELU1"][0] is None and any(a.startswith("S11-PDELTA-INSTAVEL") for a in av)


def test_relatorio_sem_rm2m1_e_modos_iguais():
    assert es.P_DELTA_MODOS == pd.MODOS
    s, r = _modelo(P=400.0, M=5.0, F=10.0)
    [ln] = es.relatorio_combinacoes(s, r, [COMB], gama_q=1.4)
    [ln2] = es.com_p_delta(s, r, [ln], {COMB.nome: COMB}, pd.SEM_LIMITE)
    assert ln2.rm2m1 is None


def test_le_o_multh_so_da_tabela_dos_pilares():
    assert multh_nas_combinacoes(PORALF) == {28: (1.451, 1.527), 29: (1.192, 1.254)}
    for mult, favt in multh_nas_combinacoes(PORALF).values():
        assert mult == pytest.approx(0.95 * favt, abs=1e-3)
    assert multh_nas_combinacoes(PORALF.replace("(FAVt )", "(RM2M1)")) == {}


@pytest.mark.parametrize("texto, esperado", [(PORALF, ["0,95·γz sem limite"]),
                                             (PORALF.replace("(FAVt )", "(RM2M1)"), []), (None, [])])
def test_importador_liga_so_na_obra_sem_p_delta(tmp_path, texto, esperado):
    from estructo.tqs.edificio_pasta import criterios_do_tqs
    (tmp_path / "ESPACIAL").mkdir()
    if texto is not None:
        (tmp_path / "ESPACIAL" / "PORALF.LST").write_bytes(texto.encode("cp1252"))
    ed = SimpleNamespace(pasta=tmp_path, criterios_modelo=None)
    lidos = criterios_do_tqs(ed, SimpleNamespace(id="e"))
    assert [c.valor for c in lidos if c.chave == "p_delta_aplicar"] == esperado


def test_padrao_continua_o_do_adr_0015():
    from estructo.criterios import POR_CHAVE
    assert POR_CHAVE["p_delta_aplicar"].padrao == "γz > 1,3"


def test_pasta_sem_espacial_nao_falha(tmp_path):
    from estructo.tqs.edificio_pasta import criterios_do_tqs
    lidos = criterios_do_tqs(SimpleNamespace(pasta=tmp_path, criterios_modelo=None), SimpleNamespace(id="e"))
    assert [c.chave for c in lidos] == ["els_fator_modulo", "vigas_canto_desenhado_liga"]          # sempre 1,1 no importado (D-2603)
