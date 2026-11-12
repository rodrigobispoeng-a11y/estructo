"""J.26 (pedidos do Eng. Rodrigo, 11/11/2026 22h42 e 22h46): primeiro número no padrão de títulos (V101, V201,
PC526…) e Renumerar só nos selecionados. Oráculos à mão numa malha de quatro pilares:
A (0; 4), B (5; 4), C (0; 0), D (5; 0) → ordem de leitura A, B, C, D."""
import pytest

from estructo.modelo import Edificio
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import numeracao as nu
from estructo.modelo.titulos import PadraoTitulo, proximo_titulo


def _malha(nomes=("X1", "X2", "X3", "X4")):
    e = Edificio("E")
    for nome, x, y in zip(nomes, (0.0, 5.0, 0.0, 5.0), (4.0, 4.0, 0.0, 0.0)):
        e.pilares.append(el.Pilar(nome, x=x, y=y, lances=[el.LancePilar("t", 0.2, 0.2)]))
    return e


def test_titulo_e_proximo_a_partir_do_primeiro_numero():
    v = PadraoTitulo("Viga", "V", inicio=101)
    assert proximo_titulo(v, []) == "V101"
    assert proximo_titulo(v, ["V101", "V102", "V104", "V7"]) == "V103"      # V7 fica abaixo do início: não conta
    pc = PadraoTitulo("Pilar", "PC", inicio=526)
    assert proximo_titulo(pc, ["PC526"]) == "PC527"
    assert PadraoTitulo("Pilar", "P", digitos=3, inicio=1).titulo(1) == "P001"


def test_renumerar_comeca_no_primeiro_numero():
    e = _malha()
    cm.aplicar(e, nu.renumerar(e, "Pilar", padroes=[PadraoTitulo("Pilar", "PC", inicio=526)]))
    assert [p.nome for p in e.pilares] == ["PC526", "PC527", "PC528", "PC529"]


def test_renumerar_so_selecionados_a_partir_do_inicio():
    """Fora da seleção: A = P101 e D = P103. Selecionados B e C: números livres a partir de 101 → 102 e 104;
    B (linha de cima) = P102, C = P104."""
    e = _malha(("P101", "P9", "P8", "P103"))
    a, b, c, d = e.pilares
    cm.aplicar(e, nu.renumerar(e, "Pilar", padroes=[PadraoTitulo("Pilar", "P", inicio=101)], somente=[b.id, c.id]))
    assert [p.nome for p in e.pilares] == ["P101", "P102", "P104", "P103"]


@pytest.mark.parametrize("inicio, ok", [(1, True), (101, True), (99999, True), (0, False), (100000, False)])
def test_validacao_do_primeiro_numero(inicio, ok):
    assert (not PadraoTitulo("Viga", "V", inicio=inicio).validar()) == ok


def test_janela_de_padroes_tem_o_primeiro_numero(qtbot):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janelas.titulos import JanelaPadroesTitulo
    j = JanelaPadroesTitulo(Projeto(obra=Obra("X", autores=["A"])), "Viga")
    qtbot.addWidget(j)
    j.campos["Viga"]["inicio"].setValue(201)
    assert j.campos["Viga"]["exemplo"].text().strip() == "V201, V202…"
    assert next(p for p in j.padroes() if p.tipo == "Viga").inicio == 201
    assert j.barra.botao_aplicar.isEnabled()


def test_primeiro_numero_grava_e_volta(tmp_path):
    from estructo.modelo import Obra, Projeto
    from estructo.modelo import arquivo
    proj = Projeto(obra=Obra("X", autores=["A"]))
    next(p for p in proj.padroes_titulo if p.tipo == "Viga").inicio = 301
    caminho = tmp_path / ("t" + arquivo.EXTENSAO)
    arquivo.salvar(proj, caminho)
    lido = arquivo.abrir(caminho) if hasattr(arquivo, "abrir") else arquivo.ler(caminho)
    assert next(p for p in lido.padroes_titulo if p.tipo == "Viga").inicio == 301


def test_botao_renumerar_com_selecao_so_mexe_nela(qtbot):
    """Pedido de 22h46: com pilares selecionados, Renumerar Pilares mexe só neles; sem seleção, em todos."""
    from estructo.modelo import Obra, Projeto, Pavimento
    from estructo_ui.janela_principal import JanelaPrincipal
    e = _malha(("P4", "P9", "P8", "P1"))
    e.pavimentos = [Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 3.0, "Tipo")]
    for p in e.pilares:
        p.nasce_pavimento_id, p.morre_pavimento_id = e.pavimentos[0].id, e.pavimentos[1].id
        p.lances = []
        el.sincronizar_lances(e, p)
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[e]))
    a, b, c, d = e.pilares
    janela._selecao_3d = frozenset({b.id, c.id})
    ok = janela.renumerar("Pilar")
    assert ok, janela.statusBar().currentMessage()
    assert [p.nome for p in e.pilares] == ["P4", "P2", "P3", "P1"]      # livres fora da seleção: 2 e 3
    janela._selecao_3d = frozenset()
    assert janela.renumerar("Pilar")
    assert [p.nome for p in e.pilares] == ["P1", "P2", "P3", "P4"]
