"""CN.1 (16/12/2026, «verifique o botão Cancelar de forma geral, onde ele existir»): varredura do Cancelar de verdade.

Executa todos os comandos implementados num projeto pequeno (o `_modelo` dos testes) e, em cada janela que abrir,
CLICA no botão Cancelar (ou Fechar) como o usuário, em vez de chamar `reject()` como a varredura dos testes. Mede quanto
a janela leva para sumir depois do clique e marca:
  - TRAVOU: a janela continuou aberta 5 s depois do clique (a varredura então a fecha à força e segue);
  - SEM BOTÃO: a janela não tem Cancelar nem Fechar (só o X);
  - PERGUNTOU: o Cancelar abriu uma pergunta (respondida com Sim/Descartar).
As janelas soltas (calculadoras, 3D) que o comando deixar abertas são fechadas pelo botão Fechar, se tiverem, ou pelo X.

Uso (na nuvem, sem tela):  QT_QPA_PLATFORM=offscreen python tools/bench/varrer_cancelar.py [prefixo,prefixo...]
Saída: uma linha por janela; no fim, as que travaram, as lentas (> 0,5 s) e as sem botão.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ESTRUCTO_TEMPLATE_ESCRITORIO", "")
os.environ.setdefault("ESTRUCTO_MEMORIA_LANCES", "")
os.environ.setdefault("ESTRUCTO_MEMORIA_GLOBAL", "")

import shiboken6  # noqa: E402
from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtGui import QDesktopServices  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QAbstractButton, QApplication, QDialog, QDialogButtonBox, QFileDialog, QMessageBox, QWidget,
)

TEXTOS_CANCELAR = ("cancelar", "fechar", "cancel", "close", "sair")
TEXTOS_SIM = ("sim", "yes", "descartar", "discard", "&sim", "&yes", "não salvar")
FORA = {"arquivo.sair", "arquivo.fechar"}
LIMITE_S = 5.0


def _texto(b: QAbstractButton) -> str:
    return b.text().replace("&", "").strip().lower()


def botao_cancelar(janela: QWidget) -> QAbstractButton | None:
    """O botão que o usuário clicaria para desistir: papel Rejeitar da caixa de botões ou o texto Cancelar/Fechar."""
    for caixa in janela.findChildren(QDialogButtonBox):
        for b in caixa.buttons():
            if caixa.buttonRole(b) == QDialogButtonBox.ButtonRole.RejectRole and b.isVisible() and b.isEnabled():
                return b
    candidatos = [b for b in janela.findChildren(QAbstractButton) if b.isVisible() and b.isEnabled()
                  and _texto(b).split(" ")[0] in TEXTOS_CANCELAR]
    candidatos.sort(key=lambda b: TEXTOS_CANCELAR.index(_texto(b).split(" ")[0]))
    return candidatos[0] if candidatos else None


class Varredura:
    def __init__(self) -> None:
        self.linhas: list[tuple[str, str, str, float | None]] = []   # comando, janela, situação, tempo
        self.comando = ""
        self.pendente: tuple[QWidget, float, str] | None = None

    def registrar(self, janela: QWidget, situacao: str, tempo: float | None) -> None:
        nome = (f"{type(janela).__name__} «{janela.windowTitle()[:50]}»" if shiboken6.isValid(janela)
                else getattr(self, "_nome_pendente", "?"))
        self.linhas.append((self.comando, nome, situacao, tempo))
        t = "" if tempo is None else f" {tempo * 1000:.0f} ms"
        print(f"{self.comando:40s} {nome:70s} {situacao}{t}", flush=True)

    def bater(self) -> None:
        """Relógio: clica o Cancelar do modal novo e confere se o anterior fechou."""
        if self.pendente is not None:
            janela, inicio, situacao = self.pendente
            pergunta = QApplication.activeModalWidget()
            if isinstance(pergunta, QMessageBox) and pergunta is not janela:
                for b in pergunta.buttons():
                    if _texto(b) in TEXTOS_SIM:
                        QTest.mouseClick(b, Qt.MouseButton.LeftButton)
                        self.pendente = (janela, inicio, "PERGUNTOU")
                        return
                pergunta.reject()
                return
            if not shiboken6.isValid(janela) or not janela.isVisible():
                self.registrar(janela, situacao, time.monotonic() - inicio)
                self.pendente = None
            elif time.monotonic() - inicio > LIMITE_S:
                self.registrar(janela, "TRAVOU", None)
                self.pendente = None
                janela.reject() if isinstance(janela, QDialog) else janela.close()
            return
        janela = QApplication.activeModalWidget()
        if janela is None or janela.property("cn1_vista"):    # marca no objeto: o id() do Python se repete
            return
        if janela.objectName() in ("andamentoSegundoPlano", "andamentoPassos"):
            return
        janela.setProperty("cn1_vista", True)
        b = botao_cancelar(janela)
        if b is None:
            self.registrar(janela, "SEM BOTÃO (fechada pelo X)", None)
            janela.reject() if isinstance(janela, QDialog) else janela.close()
            return
        self._nome_pendente = f"{type(janela).__name__} «{janela.windowTitle()[:50]}»"
        self.pendente = (janela, time.monotonic(), f"ok [{b.text()}]")
        QTest.mouseClick(b, Qt.MouseButton.LeftButton)


def main(prefixos: tuple[str, ...] = ()) -> int:
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo_ui import coleta_lixo
    from estructo_ui.janela_principal import JanelaPrincipal
    from tests.test_elementos_fisicos import _modelo

    app = QApplication.instance() or QApplication(sys.argv)
    coleta_lixo.instalar(app)
    QDesktopServices.openUrl = staticmethod(lambda *a, **k: True)
    for nome in ("getOpenFileName", "getSaveFileName", "getOpenFileNames"):
        setattr(QFileDialog, nome, staticmethod(lambda *a, **k: ("", "")))
    QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: "")
    v = Varredura()
    relogio = QTimer()
    relogio.timeout.connect(v.bater)
    relogio.start(100)
    j = JanelaPrincipal()
    j.show()
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    adicionar_edificio(proj, _modelo())
    j.definir_projeto(proj, str(Path(os.environ.get("TMPDIR", "/tmp")) / "varrer-cancelar.estr"))
    ids = sorted(c.id for c in j.registro.todos() if j.registro.implementado(c.id) and c.id not in FORA)
    if prefixos:
        ids = [i for i in ids if i.startswith(prefixos)]
    for cid in ids:
        v.comando = cid
        antes = {id(w) for w in QApplication.topLevelWidgets() if shiboken6.isValid(w) and w.isVisible()}
        try:
            j.registro.executar(cid)
        except Exception as erro:   # noqa: BLE001 (a varredura segue)
            print(f"{cid}: ERRO {type(erro).__name__}: {erro}", flush=True)
        fim = time.monotonic() + LIMITE_S + 1
        while v.pendente is not None and time.monotonic() < fim:
            QApplication.processEvents()
            time.sleep(0.02)
        for w in QApplication.topLevelWidgets():          # janelas soltas que o comando deixou abertas
            if not shiboken6.isValid(w) or w is j or not w.isVisible() or id(w) in antes or w.windowType() == Qt.WindowType.Popup:
                continue
            if isinstance(w, QDialog) and w.isModal():
                continue
            b = botao_cancelar(w)
            inicio = time.monotonic()
            if b is not None:
                QTest.mouseClick(b, Qt.MouseButton.LeftButton)
            else:
                w.close()
            nome = f"{type(w).__name__} «{w.windowTitle()[:50]}»"
            rotulo = f"ok [{b.text()}]" if b is not None else "fechada pelo X"
            QApplication.processEvents()
            aberta = shiboken6.isValid(w) and w.isVisible()
            v.linhas.append((cid, nome, "solta: " + rotulo + (" CONTINUA ABERTA" if aberta else ""),
                             time.monotonic() - inicio))
            print(f"{cid:40s} {nome:70s} {v.linhas[-1][2]} {v.linhas[-1][3] * 1000:.0f} ms", flush=True)
            if aberta:
                w.hide()
        QApplication.processEvents()
    relogio.stop()
    travou = [x for x in v.linhas if x[2] == "TRAVOU" or "CONTINUA ABERTA" in x[2]]
    lentas = [x for x in v.linhas if x[3] is not None and x[3] > 0.5]
    sem = [x for x in v.linhas if x[2].startswith("SEM BOTÃO")]
    print(f"\n{len(v.linhas)} janelas; travaram {len(travou)}; lentas {len(lentas)}; sem botão {len(sem)}")
    for titulo, lista in (("TRAVARAM", travou), ("LENTAS (> 0,5 s)", lentas), ("SEM BOTÃO", sem)):
        print(f"\n{titulo}:")
        for c, n, s, t in lista:
            print(f"  {c}: {n} {s}" + ("" if t is None else f" {t:.2f} s"))
    return 1 if travou else 0


if __name__ == "__main__":
    sys.exit(main(tuple(sys.argv[1].split(",")) if len(sys.argv) > 1 else ()))
