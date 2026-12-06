"""D-1017 (T.10, Eng. Rodrigo, 05/12/2026: «em vigas faixa, a largura é considerável então deve ser possível distribuir
uma carga por m² sobre ela, como se fosse uma laje»): carga por área na viga, kN/m² sobre a largura em planta.

Oráculos à mão, no caso base do K.4a (vigas 20 × 50; V1 de (0, 0) a (4, 0)):
- V1 larga 1,00 m (faixa) com 1,5 kN/m² por área: carga linear 1,5 × 1,00 = 1,5 kN/m; total no somatório
  1,5 × 4,00 = 6,0 kN;
- a mesma carga só no trecho 1,0–3,0 m: 1,5 × 1,00 × 2,00 = 3,0 kN;
- seção por trecho com b = 1,20 m num trecho: vale a maior largura (hipótese conservadora da D-1017): 1,8 kN/m.
"""
import pytest

from estructo.cargas import somatorios as som
from estructo.desenho import cargas_planta as cp
from estructo.modelo import arquivo
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso

pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos")
TF = 9.80665


def _faixa():
    proj, ed, tipo, laje = _caso()
    v1 = tipo.vigas[0]
    v1.b = 1.00
    return proj, ed, tipo, v1


def _parcelas(proj, ed, tipo, viga_id, natureza="Permanente"):
    s = som.somar(proj, ed, tipo.id)
    return [p for p in s.parcelas if p.elemento_id == viga_id and p.caso == natureza]


def test_carga_por_area_vezes_a_largura_no_somatorio():
    proj, ed, tipo, v1 = _faixa()
    v1.cargas = [el.CargaAplicada("Permanente", 1.5, "revestimento", por_area=True)]
    assert el.carga_linear_da_viga(v1.cargas[0], v1) == pytest.approx(1.5)
    (p,) = _parcelas(proj, ed, tipo, "V1")
    assert p.intensidade == pytest.approx(1.5) and p.total == pytest.approx(6.0)
    assert "kN/m² × b = 1,00 m" in p.descricao


def test_carga_por_area_no_trecho():
    proj, ed, tipo, v1 = _faixa()
    v1.cargas = [el.CargaAplicada("Permanente", 1.5, "revestimento", trecho=(1.0, 3.0), por_area=True)]
    (p,) = _parcelas(proj, ed, tipo, "V1")
    assert p.total == pytest.approx(3.0)


def test_largura_maior_dos_trechos_conservadora():
    _proj, _ed, _tipo, v1 = _faixa()
    v1.pontos = [(0.0, 0.0), (2.0, 0.0), (4.0, 0.0)]
    v1.secoes_trecho = [{"trecho": 1, "b": 1.20, "h": 0.50}]
    assert el.carga_linear_da_viga(el.CargaAplicada("Permanente", 1.5, por_area=True), v1) == pytest.approx(1.8)


def test_linear_continua_igual():
    _proj, _ed, _tipo, v1 = _faixa()
    assert el.carga_linear_da_viga(el.CargaAplicada("Permanente", 5.0), v1) == 5.0


def test_gravada_e_lida_do_arquivo(tmp_path):
    proj, _ed, tipo, v1 = _faixa()
    v1.cargas = [el.CargaAplicada("Variável", 1.5, "uso", por_area=True)]
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "c.estr"))
    assert lido.edificios[0].pavimentos[1].vigas[0].cargas == v1.cargas


def test_rotulo_na_planta_como_a_laje():
    """«CD g/q» em tf/m² (3 casas), como a carga por área da laje; a linear continua «CL»."""
    area = [el.CargaAplicada("Permanente", 0.1 * TF, por_area=True), el.CargaAplicada("Variável", 0.15 * TF, por_area=True)]
    assert cp.rotulo_linear(area).startswith("CD ")
    assert cp.rotulo_linear([el.CargaAplicada("Permanente", 5.0)]).startswith("CL ")


def test_janela_da_viga_escolhe_por_area(qtbot):
    """Perfil SI: a linha da viga tem kN/m ou kN/m²; 1,5 kN/m² por área volta com por_area e o valor em kN/m²."""
    from PySide6.QtWidgets import QComboBox
    from estructo_ui.janelas.cargas_elemento import JanelaCargasElemento
    _proj, _ed, _tipo, v1 = _faixa()
    j = JanelaCargasElemento(v1, "Viga", "SI")
    qtbot.addWidget(j)
    j.adicionar()
    combo = j.tabela.cellWidget(0, 2)
    assert isinstance(combo, QComboBox) and [combo.itemText(k) for k in range(2)] == ["kN/m", "kN/m²"]
    combo.setCurrentIndex(1)
    j.tabela.item(0, 1).setText("1,5")
    (c,) = j.cargas()
    assert c.por_area and c.valor == pytest.approx(1.5)
    j2 = JanelaCargasElemento(v1.__class__(**{**v1.__dict__, "cargas": [c]}), "Viga", "SI")
    qtbot.addWidget(j2)
    assert j2.tabela.cellWidget(0, 2).currentIndex() == 1 and j2.cargas() == [c]


def test_carga_da_laje_na_faixa_fica_fora_com_a_laje_ate_o_eixo():
    """D-1017: com o critério «Contorno da laje (eixos das vigas)» (fixture deste arquivo), a laje já carrega a área até
    o eixo da faixa; a carga da laje vizinha posta na faixa pela importação não entra de novo. A digitada entra."""
    proj, ed, tipo, v1 = _faixa()
    v1.cargas = [el.CargaAplicada("Permanente", 1.5, "da L1", {"faixa_da_laje": "L1"}, por_area=True),
                 el.CargaAplicada("Permanente", 2.0, "revestimento", por_area=True)]
    (p,) = _parcelas(proj, ed, tipo, "V1")
    assert p.total == pytest.approx(2.0 * 1.0 * 4.0)
