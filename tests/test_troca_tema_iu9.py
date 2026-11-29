"""IU.9 (29/11/2026): trocar o tema com o programa aberto recolore tudo, sem reabrir.

Antes, 131 telas gravavam a cor do tema na criação (`setStyleSheet(f"color:{CORES.x}")`): depois da troca, o texto
secundário, os avisos e as faixas ficavam com as cores do tema anterior até a próxima abertura (a dica do Ver dizia
«vale nas próximas aberturas»). Agora a folha própria de cada widget nasce de `estructo_ui.tema.qt.pintar`, guardada
no widget e refeita em `aplicar_tema`."""
import ast
import re
from pathlib import Path

from estructo_ui.tema import TEMAS

RAIZ = Path(__file__).resolve().parents[1] / "estructo_ui"
HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")


def _so_do(tema: str, outro: str) -> set[str]:
    """Cores que existem num tema e não no outro: se sobram na tela depois da troca, a tela não recoloriu."""
    def valores(nome):
        return {getattr(TEMAS[nome], f).upper() for f in TEMAS[nome].__dataclass_fields__}
    return valores(tema) - valores(outro)


def _cores_velhas(janelas, tema_anterior: str, tema_novo: str) -> list[str]:
    """Só as janelas abertas pelo teste: com os testes em paralelo, sobram no processo widgets de outros testes."""
    from PySide6.QtWidgets import QWidget
    velhas = _so_do(tema_anterior, tema_novo)
    achados = []
    for w in [x for j in janelas for x in (j, *j.findChildren(QWidget))]:
        restos = {h.upper() for h in HEX.findall(w.styleSheet())} & velhas
        if restos:
            achados.append(f"{type(w).__name__}#{w.objectName()}: {sorted(restos)}")
    return achados


def test_pintar_refaz_a_folha_na_troca_de_tema(qtbot, qapp):
    from PySide6.QtWidgets import QLabel
    from estructo_ui.tema import CORES
    from estructo_ui.tema.qt import aplicar_tema, pintar
    rotulo, avulso = QLabel("a"), QLabel("b")
    qtbot.addWidget(rotulo)
    qtbot.addWidget(avulso)
    pintar(rotulo, lambda: f"color:{CORES.texto_secundario};")
    pintar(avulso, lambda: f"color:{CORES.vermelho};")
    avulso.setStyleSheet("")                       # a tela tirou o vermelho por conta própria: a troca respeita
    assert rotulo.styleSheet() == f"color:{TEMAS['claro'].texto_secundario};"
    aplicar_tema(qapp, "escuro")
    assert rotulo.styleSheet() == f"color:{TEMAS['escuro'].texto_secundario};"
    assert avulso.styleSheet() == ""
    aplicar_tema(qapp, "claro")
    assert rotulo.styleSheet() == f"color:{TEMAS['claro'].texto_secundario};"


def test_janelas_abertas_recolorem_sem_reabrir(qtbot, qapp):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.criterios import JanelaCriterios
    from estructo_ui.janelas.durabilidade import JanelaDurabilidade
    from estructo_ui.janelas.edificio import JanelaEdificio
    from estructo_ui.janelas.materiais import JanelaMateriais
    from estructo_ui.janelas.secoes import JanelaSecoes
    from tools.exemplo_3d import projeto_exemplo
    projeto = projeto_exemplo(recursos_recentes=False)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(projeto)
    abertas = [JanelaEdificio(projeto.edificios[0], projeto=projeto), JanelaMateriais(projeto),
               JanelaSecoes(projeto), JanelaDurabilidade(projeto), JanelaCriterios(projeto)]
    for w in abertas:
        qtbot.addWidget(w)
        w.show()
    j.trocar_tema("escuro")
    assert not _cores_velhas([j, *abertas], "claro", "escuro")
    j.trocar_tema("claro")
    assert not _cores_velhas([j, *abertas], "escuro", "claro")


def test_nenhuma_tela_grava_cor_do_tema_na_criacao():
    """Toda folha de estilo própria que lê os tokens do tema passa por `pintar` (com uma função), para a troca de tema
    refazer. Exceções: cores escolhidas pelo usuário (botões de cor) e a página de amostra dos tokens."""
    excecoes = {"amostra_tema.py", "janelas/estilos_3d.py"}
    achados = []
    for arquivo in sorted(RAIZ.rglob("*.py")):
        rel = arquivo.relative_to(RAIZ).as_posix()
        if rel in excecoes:
            continue
        fonte = arquivo.read_text(encoding="utf-8")
        for no in ast.walk(ast.parse(fonte)):
            if (isinstance(no, ast.Call) and isinstance(no.func, ast.Attribute) and no.func.attr == "setStyleSheet"
                    and no.args and re.search(r"\bCORES\.|tokens\(\)", ast.get_source_segment(fonte, no.args[0]))):
                achados.append(f"{rel}:{no.lineno}")
    assert not achados, "use pintar(widget, lambda: ...):\n" + "\n".join(achados)
