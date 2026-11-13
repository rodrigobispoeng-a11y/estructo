"""D.2L: tipos de cobertura e catálogo de reservatórios como dados (sem distribuição de carga)."""

import pytest

from estructo.cargas.cobertura import TipoCobertura
from estructo.cargas.reservatorios import ItemReservatorio, validar_catalogo


def test_tipo_de_cobertura_valido_e_invalido():
    assert TipoCobertura("Telhado 2 águas").validar() == []
    erros = TipoCobertura("X", estrutura="Bambu", aguas=3, telha="Palha", inclinacao=0.0, carga_informada=-1).validar()
    assert len(erros) == 5
    for trecho in ("estrutura", "águas", "telha", "inclinação", "negativa"):
        assert any(trecho in e for e in erros), trecho
    assert TipoCobertura("Y", carga_biblioteca="Telhas › Cerâmica", carga_informada=0.5).validar()


def test_area_em_planta_do_reservatorio():
    # cálculo manual: d = 1,20 m → π·1,2²/4 = 1,1310 m²; 1,50 × 2,00 = 3,00 m²
    assert ItemReservatorio("CX1", diametro=1.20).area_em_planta() == pytest.approx(1.1310, abs=1e-4)
    assert ItemReservatorio("CX2", forma="Retangular", largura=1.5, comprimento=2.0).area_em_planta() == 3.0
    assert ItemReservatorio("CX3").area_em_planta() is None


def test_carga_do_reservatorio_exige_origem_e_nomes_unicos():
    ok = ItemReservatorio("Caixa 1000 L", diametro=1.4, capacidade=1000, carga=11.0, origem="catálogo do fabricante")
    assert ok.validar() == []
    assert any("origem" in e for e in ItemReservatorio("A", diametro=1.0, carga=5.0).validar())
    assert any("diâmetro" in e for e in ItemReservatorio("B").validar())
    assert any("repetido" in e for e in validar_catalogo([ok, ok]))


def test_abas_de_lancamento_tem_os_comandos_pedidos(qtbot):
    """MOD-11 a MOD-16: comandos de lançamento por aba; os ainda não feitos avisam "em construção"."""
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.ribbon import ETAPAS
    ids = {a.nome: {i.id for g in a.grupos for i in g.itens} for a in ETAPAS[1].abas}
    assert {"modelagem.pilar", "pilares.dados", "pilares.secoes_por_planta"} <= ids["Pilares"]
    assert {"modelagem.viga", "vigas.dividir", "vigas.articular", "vigas.mover_face"} <= ids["Vigas"]
    assert {"modelagem.laje", "modelagem.abertura", "lajes.radier"} <= ids["Lajes"]
    assert {"modelagem.fundacao", "fundacoes.estacas"} <= ids["Fundações"]
    cargas = {i.id for g in ETAPAS[2].abas[0].grupos for i in g.itens}
    assert {"cargas.plano_cobertura", "cargas.reservatorios", "cargas.empuxo", "cargas.movel"} <= cargas
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.trocar_etapa(3)
    assert not j.ribbon.botoes["cargas.reservatorios"].isEnabled()   # P.10: bloqueado; o registro ainda avisa
    j.registro.executar("cargas.reservatorios")
    assert "em construção" in j.statusBar().currentMessage()
