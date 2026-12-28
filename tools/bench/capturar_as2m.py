"""Capturas da AS.2m (escada soldada do IFC como barras): xvfb-run python tools/bench/capturar_as2m.py <pasta> [arquivo.ifc], com QT_SCALE_FACTOR=2 para
a mensagem. Sem arquivo, o sintético do teste. `antes` mostra a escada só no detalhamento, como era até a AS.2l; `barras`, só o modelo; `depois`, as
peças exatas com uma longarina escolhida. As capturas de um arquivo de obra não vão para o repositório."""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str, arquivo: str = "") -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_ifc_advance_as2e import _Advance, _gravar
    from test_ifc_pecas_soldadas_as2m import escada

    from estructo.bim import leitura_aco_ifc as la
    from estructo.cena3d import Camera
    from estructo.modelo import Obra, Projeto
    from estructo.modelo.arquivo_provisorio import abrir, salvar
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    if not arquivo:
        a = _Advance()
        escada(a)
        arquivo = _gravar(a, Path(tempfile.mkdtemp()))

    def esperar(pronto) -> None:
        fim = time.monotonic() + 60.0
        while not pronto() and time.monotonic() < fim:
            QTest.qWait(50)
    mira, perto = None, 4.2
    for nome in ("depois", "antes"):
        crua = la.ler_sem_marcas(arquivo)
        if nome == "antes":
            crua.barras = []
        e, avisos = la.montar(la.dar_marcas(crua), "Escada")
        print(nome, len(e.barras_metalicas), avisos)
        j = JanelaPrincipal()
        j.resize(1360, 800)
        j.show()
        gravado = Path(tempfile.mkdtemp()) / "p.estructo"      # gravar leva ao projeto os perfis que o catálogo não tem
        salvar(Projeto(obra=Obra("Exemplo"), edificios=[e]), gravado)
        projeto = abrir(gravado)
        projeto = projeto[0] if isinstance(projeto, tuple) else projeto
        j.definir_projeto(projeto)
        j.definir_arranjo("Planta e 3D")
        j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
        v = j.vista_principal.vista3d
        esperar(lambda v=v: not v.cena.carga_pendente() and v.cena.por_elemento)
        if mira is None:
            b = max(e.barras_metalicas, key=lambda b: b.comprimento)
            mira = tuple((p + q) / 2 for p, q in zip(b.inicio, b.fim))

        def quadro(sufixo: str, v=v) -> None:
            v.renderer.definir_camera(Camera(alvo=mira, posicao=tuple(a + perto * d for a, d in zip(mira, (0.6, -1.6, 0.8))), escala_ortogonal=1.9))
            v.desenhar()
            QTest.qWait(1200)
            v.desenhar_agora()
            QTest.qWait(300)
            app.primaryScreen().grabWindow(v.winId()).save(str(saida / f"as2m-{sufixo}.png"))
        if nome == "depois":
            quadro("barras")
        j.pecas_exatas.alternar("pecas", True)
        j.pecas_exatas._colher(esperar=True)                    # noqa: SLF001 (sem placa de vídeo, a tela tira a vez da conta)
        esperar(lambda v=v: v.cena.detalhe is not None)
        if nome == "depois":
            v.selecionar([b.id])
        quadro(nome)
        j.hide()


if __name__ == "__main__":
    main(*sys.argv[1:])
