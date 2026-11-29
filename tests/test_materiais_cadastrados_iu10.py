"""IU.10 (29/11/2026): o edifício-modelo abre com os materiais cadastrados.

Antes `tools/exemplo_3d.py` gravava o projeto sem nenhum material e a janela Materiais abria vazia. Oráculo à mão:
o modelo usa fck = 30 MPa nos elementos, pilares e fundações (Edificio padrão) e nenhuma planta protendida, então
basta a biblioteca padrão (C25, C30, C35, C40, CA-50, CA-60), com γ = 25 kN/m³ no concreto armado
(NBR 6118:2023, 8.2.2) e 78,5 kN/m³ no aço (8.3.3)."""
from estructo.modelo import Edificio, Pavimento, validar
from estructo.modelo.biblioteca_materiais import fcks_do_edificio, materiais_do_projeto


def test_modelo_abre_com_materiais_cadastrados():
    from tools.exemplo_3d import projeto_exemplo
    projeto = projeto_exemplo()
    nomes = [m.nome for m in projeto.materiais]
    assert nomes == ["C25", "C30", "C35", "C40", "CA-50", "CA-60"]
    assert {m.peso_especifico for m in projeto.materiais if m.tipo == "concreto"} == {25.0}
    assert {m.peso_especifico for m in projeto.materiais if m.tipo != "concreto"} == {78.5}
    assert len({m.id for m in projeto.materiais}) == 6
    assert not [p for p in validar(projeto) if p.caminho.startswith("materiais")]


def test_modelo_gravado_traz_os_materiais(tmp_path):
    from estructo.modelo import arquivo
    from tools.exemplo_3d import projeto_exemplo
    destino = tmp_path / ("m" + arquivo.EXTENSAO)
    arquivo.salvar(projeto_exemplo(recursos_recentes=False), destino)
    assert [m.nome for m in arquivo.abrir(destino).materiais][:2] == ["C25", "C30"]


def test_fck_fora_da_biblioteca_ganha_concreto_proprio():
    e = Edificio("E")
    e.fck_pilares = 45.0
    e.pavimentos = [Pavimento("Tipo", 3.0, 3.0, "Tipo", fck=27.0), Pavimento("Cob", 6.0, 3.0, "Cobertura",
                                                                              protendido=True)]
    e.fck_protendidos = 50.0
    assert fcks_do_edificio(e) == [27.0, 30.0, 45.0, 50.0]
    nomes = [m.nome for m in materiais_do_projeto([e])]
    assert nomes == ["C25", "C27", "C30", "C35", "C40", "C45", "C50", "CA-50", "CA-60"]


def test_janela_materiais_do_modelo_nao_abre_vazia(qtbot):
    from estructo_ui.janelas.materiais import JanelaMateriais
    from tools.exemplo_3d import projeto_exemplo
    j = JanelaMateriais(projeto_exemplo(recursos_recentes=False))
    qtbot.addWidget(j)
    j.show()
    assert j.tabela.modelo.rowCount() == 6 and not j.orientacao.isVisible()
