"""VI.11z6 (D-2328): o peso específico do concreto armado do TQS lido do CRESCRIT.DAT da raiz, em kN/m³
(1 tf = 9,80665 kN, D-17). Obra-padrão: «2.500 $ Peso específico do concreto armado (2,5 tf/m³)» → 2,5·9,80665 =
24,516625 kN/m³; a barra de viga 15 × 50 do FOR0004M.GRE leva 0,15·0,50·2,5 = 0,1875 tf/m («.188»).
Arquivo sintético (cp1252, como o TQS grava). Aplicado na obra importada desde a D-2330 (VI.11z7: o peso próprio do
pórtico pela seção, que era a diferença compensada pelos 25 kN/m³)."""
import pytest

from estructo.tqs.criterios_pasta import CriteriosModeloPasta, _ler_gama_concreto, ler_criterios_modelo

LINHA = "        2.500    $ Peso específico do concreto armado (2,5 tf/m³)\r\n"


def _grava(pasta, texto):
    (pasta / "CRESCRIT.DAT").write_bytes(texto.encode("cp1252"))


def _ler(pasta):
    r = CriteriosModeloPasta()
    _ler_gama_concreto(pasta, r)
    return r


def test_gama_do_crescrit_em_kn_por_m3(tmp_path):
    _grava(tmp_path, "        1.000    $ outra linha\r\n" + LINHA + "        2.000    $ Peso específico do solo (tf/m³)\r\n")
    v, arq = _ler(tmp_path).valores["peso_especifico_concreto_armado"]
    assert v == pytest.approx(2.5 * 9.80665, rel=1e-12)
    assert v == pytest.approx(24.516625, rel=1e-12)
    assert arq == "CRESCRIT.DAT"


def test_sem_a_linha_fica_o_padrao(tmp_path):
    _grava(tmp_path, "        2.000    $ Peso específico do solo (tf/m³)\r\n")
    assert "peso_especifico_concreto_armado" not in _ler(tmp_path).valores


def test_linha_repetida_avisa_e_fica_o_padrao(tmp_path):
    _grava(tmp_path, LINHA + LINHA)
    r = _ler(tmp_path)
    assert "peso_especifico_concreto_armado" not in r.valores
    assert any("2 vezes" in a for a in r.avisos)


def test_vai_aos_criterios_da_obra_importada(tmp_path):
    _grava(tmp_path, LINHA)
    v, arq = ler_criterios_modelo(tmp_path).valores["peso_especifico_concreto_armado"]
    assert v == pytest.approx(24.516625, rel=1e-12) and arq == "CRESCRIT.DAT"
