"""ES.6 (28/11/2026, otimização geral pedida pelo Eng. Rodrigo: «eliminação de bugs, travamentos»): varredura
automática. Executa todos os comandos implementados num projeto com um edifício, fecha toda janela modal que abrir (no
processamento global, é o Cancelar) e aperta Esc depois de cada um. Oráculo: nenhuma exceção chega ao Qt, a janela
principal continua aberta e nenhum comando volta a si mesmo sem fim (o laço Resultados ↔ Dimensionar das fundações,
achado na primeira varredura, no edifício-modelo)."""
import os
import sys
import traceback

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog

from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo_ui.janela_principal import JanelaPrincipal
from tests.test_elementos_fisicos import _modelo

FORA = {"arquivo.sair", "arquivo.fechar"}
# Os comandos vão em grupos pelo prefixo do id, uma janela principal por grupo: com os 200 e tantos comandos numa
# janela só, o plugin offscreen do Qt cai ao destruir as dezenas de molduras flutuantes que sobram (só nos testes).
GRUPOS = [
    ("analise", "armaduras", "bim", "calculadora", "cargas"),
    ("colocar", "comando", "desenho", "detalhamento", "dimensionamento"),
    ("documentacao", "edificio", "editar", "etapa", "ferramentas", "fundacoes"),
    ("geotecnia", "janela", "lajes", "material", "metalica", "modelagem", "modelo"),
    ("pavimento", "pilares", "piscinas", "premoldado", "programa", "projeto", "protensao", "secao"),
    ("ver", "vigas", "volumetria"),
]


@pytest.mark.lento
@pytest.mark.parametrize("grupo", GRUPOS, ids=lambda g: g[0])
def test_todos_os_comandos_sem_excecao(qtbot, monkeypatch, tmp_path, grupo):
    monkeypatch.setattr(QDesktopServices, "openUrl", staticmethod(lambda *a, **k: True))
    for nome in ("getOpenFileName", "getSaveFileName", "getOpenFileNames"):
        monkeypatch.setattr(QFileDialog, nome, staticmethod(lambda *a, **k: ("", "")))
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: ""))
    erros, atual = [], {"id": None}

    def ao_erro(tipo, valor, rastro):
        erros.append(f"{atual['id']}: {tipo.__name__}: {valor}\n{''.join(traceback.format_tb(rastro)[-3:])}")
    monkeypatch.setattr(sys, "excepthook", ao_erro)

    def fechar_modal():
        w = QApplication.activeModalWidget()
        if w is not None:
            w.reject() if isinstance(w, QDialog) else w.close()
    relogio = QTimer()
    relogio.timeout.connect(fechar_modal)
    relogio.start(100)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    adicionar_edificio(proj, _modelo())
    j.definir_projeto(proj, str(tmp_path / "p.estr"))
    ids = sorted(c.id for c in j.registro.todos() if j.registro.implementado(c.id) and c.id not in FORA)
    assert len(ids) > 100
    prefixos = {i.split(".")[0] for i in ids}
    assert prefixos <= {p for g in GRUPOS for p in g}, f"prefixo novo fora dos grupos: {prefixos}"
    ids = [i for i in ids if i.split(".")[0] in grupo]
    so = os.environ.get("ESTRUCTO_VARREDURA_SO")              # depuração: só os comandos com esses prefixos
    if so:
        ids = [i for i in ids if i.startswith(tuple(so.split(",")))]
    for cid in ids:
        atual["id"] = cid
        try:
            j.registro.executar(cid)
        except Exception as erro:                    # noqa: BLE001 (a varredura junta todos os erros)
            erros.append(f"{cid}: {type(erro).__name__}: {erro}")
        for _ in range(2):
            QApplication.processEvents()
            qtbot.keyClick(j, Qt.Key.Key_Escape)
        assert j.isVisible(), f"a janela principal fechou depois de {cid}"
    relogio.stop()
    assert not erros, "\n".join(erros)
