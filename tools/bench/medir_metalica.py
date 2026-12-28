"""MT.1: tempo dos comandos novos da metálica num galpão grande, do comando até o quadro na tela (mediana e pior, em ms). Meta: 50 ms.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/medir_metalica.py <raiz> [porticos=13] [voltas=5]
SO="texto,texto" escolhe os comandos pelo nome; PERFIL=<pasta> grava um .prof de cada um; SAIDA=<arq.json> guarda as medidas.
SEM_PLACA=1 tira o Render do VTK da conta: na nuvem ele é feito por software (~70 ms por quadro).
Mede o que existir na versão de <raiz>: comando que ainda não entrou na main fica de fora com «-»."""
from __future__ import annotations

import cProfile
import gc
import json
import os
import statistics
import sys
import time


def galpao(porticos: int):
    """Vão de 12 m, pórtico a cada 5 m, com todas as macros: tesouras, terças, contraventamentos e, quando há, correntes, mãos-francesas e fechamento."""
    from estructo.modelo import conjuntos_metalicos as cj
    from tests.test_macros_metalicas_met20d import _galpao, _por, _superiores, _tesoura
    p, e = _galpao(porticos)
    e.vento.v0 = 35.0
    comprimento = 5.0 * (porticos - 1)
    t = _tesoura(e, quantidade=porticos, banzo_superior="U 200 × 75 × 4,75", banzo_inferior="U 200 × 75 × 4,75", diagonal='L 2.1/2" × 1/4"',
                 montante='L 2.1/2" × 1/4"')
    todos = [i for k in range(1, porticos + 1) for i in _superiores(t, k)]
    tercas = _por(e, cj.TERCAS, base=_superiores(t))
    _por(e, cj.COBERTURA, base=_superiores(t), perfil="TQ 60 × 2,00")
    _por(e, cj.VERTICAL, [(0.0, 0.0, 0.0), (0.0, 5.0, 0.0), (0.0, 5.0, 6.0), (0.0, 0.0, 6.0)], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0),
         quantidade=2, afastamento=12.0, perfil="TQ 80 × 2,00")
    if hasattr(cj, "CORRENTES"):
        _por(e, cj.CORRENTES, base=tercas.barras.values())
        _por(e, cj.MAOS, base=todos)
        _por(e, cj.FECHAMENTO, [(0.0, 0.0, 0.0), (0.0, comprimento, 0.0), (0.0, comprimento, 6.0), (0.0, 0.0, 6.0)], u=(0.0, 1.0, 0.0),
             normal=(1.0, 0.0, 0.0), quantidade=2, afastamento=12.0)
    return p, e


def main() -> None:
    from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
    from PySide6.QtGui import QMouseEvent, QWheelEvent
    from PySide6.QtWidgets import QApplication, QMessageBox
    app = QApplication([])
    from estructo_ui import coleta_lixo, prioridade_tela
    from estructo_ui.tema.qt import aplicar_tema
    coleta_lixo.instalar(app)
    aplicar_tema(app)
    prioridade_tela.instalar()
    from estructo.modelo import comandos as cm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.vista_trabalho import quadro as qd
    porticos, voltas = (int(sys.argv[k]) if len(sys.argv) > k else d for k, d in ((2, 13), (3, 5)))
    so = [t.strip() for t in os.environ.get("SO", "").split(",") if t.strip()]
    pasta = os.environ.get("PERFIL")
    QMessageBox.exec = lambda *_a, **_k: QMessageBox.StandardButton.Ok
    if os.environ.get("SEM_PLACA"):
        from estructo_ui.vista3d.renderer_vtk import RendererVTK
        RendererVTK.desenhar = lambda *_a, **_k: None
    projeto, _e = galpao(porticos)
    j = JanelaPrincipal()
    j.resize(1700, 950)
    j.show()
    j.definir_projeto(projeto)
    ed = j.projeto.edificios[0]
    if hasattr(ed, "ligacoes_metalicas"):
        from estructo.geometria import ligacoes_metalicas as gl
        from estructo.modelo import ligacoes_modelo as lgm
        cm.aplicar(ed, lgm.lancar(ed, gl.candidatas(ed, lgm.BASE, [q.id for q in ed.pilares], {})))
    medidas: dict[str, list[float]] = {}

    def assentar(s: float = 0.4) -> None:
        fim = time.perf_counter() + s
        while time.perf_counter() < fim:
            app.processEvents()
            time.sleep(0.002)
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def medir(nome: str, fazer, alvo=None, desfazer=None, n: int = 0, espera: float = 0.25, clique: bool = False, na_vista: bool = False,
              antes=None) -> None:
        """`fazer(k)` e tudo o que ele deixou na fila, até o repintar de `alvo`. `clique`: até o quadro com o realce; o que
        vem depois dele (árvore, painéis e as outras telas) sai na linha seguinte. `na_vista`: o mesmo no comando dado na vista de trabalho, até o
        primeiro quadro dela com o resultado. `antes`: a escolha que já estava na tela quando o comando foi dado."""
        if so and not any(t in nome for t in so):
            return
        tempos, resto, perfil = [], [], cProfile.Profile() if pasta else None
        try:
            for k in range(n or voltas):
                if antes is not None:
                    antes(k)
                assentar(espera)
                gc.disable()
                if perfil:
                    perfil.enable()
                visto.update(versao=w.quadro._versao, quando=None) if na_vista else None
                t = time.perf_counter()
                fazer(k)
                if clique:
                    alvo().repaint()
                    tempos.append(1000 * (time.perf_counter() - t))
                    t = time.perf_counter()
                for _ in range(3):
                    app.processEvents()
                if alvo is not None:
                    alvo().repaint()
                fim = time.perf_counter()
                if na_vista and visto["quando"]:
                    tempos.append(1000 * (visto["quando"] - t))
                    t = visto["quando"]
                (resto if clique or na_vista and visto["quando"] else tempos).append(1000 * (fim - t))
                if perfil:
                    perfil.disable()
                gc.enable()
                if desfazer is not None:
                    desfazer(k)
        except (AttributeError, KeyError, StopIteration, ImportError) as erro:
            print(f"{nome:46s} -  ({type(erro).__name__}: {erro})", flush=True)
            return
        if perfil:
            os.makedirs(pasta, exist_ok=True)
            perfil.dump_stats(os.path.join(pasta, "".join(c if c.isalnum() else "_" for c in nome) + ".prof"))
        for texto, ms in ((nome, tempos), (nome + ", depois do quadro", resto)):
            if ms:
                medidas[texto] = ms
                print(f"{texto:46s} {statistics.median(ms):8.1f} {max(ms):8.1f}{'   ACIMA' if statistics.median(ms) > 50 else ''}", flush=True)

    def mouse(w, tipo, x, y, botao=Qt.MouseButton.NoButton, tecla=Qt.KeyboardModifier.NoModifier) -> None:
        q = QPointF(x, y)
        app.sendEvent(w, QMouseEvent(tipo, q, w.mapToGlobal(q), botao, botao if tipo != QEvent.Type.MouseButtonRelease else Qt.MouseButton.NoButton, tecla))

    def clicar(w, x, y) -> None:
        mouse(w, QEvent.Type.MouseButtonPress, x, y, Qt.MouseButton.LeftButton)
        mouse(w, QEvent.Type.MouseButtonRelease, x, y, Qt.MouseButton.LeftButton)

    def na_tela(w, sinal, *args) -> None:
        getattr(w, "clicando", lambda emitir, *a: emitir(*a))(sinal.emit, *args)

    def roda(w, sinal: int) -> None:
        q = QPointF(w.width() / 2, w.height() / 2)
        app.sendEvent(w, QWheelEvent(q, w.mapToGlobal(q), QPoint(), QPoint(0, 120 * sinal), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                                     Qt.ScrollPhase.NoScrollPhase, False))
    print(f"{porticos} pórticos: {len(ed.pilares)} pilares, {len(ed.barras_metalicas)} barras, {len(getattr(ed, 'chapas_metalicas', ()))} chapas")
    print(f"{'comando':46s} {'mediana':>8s} {'pior':>8s}")
    barras = {b.nome: b for b in ed.barras_metalicas}
    soltas = [b for b in ed.barras_metalicas if b.funcao == "Terça"]
    assentar(3.0)

    # --- a planta e o 3D do modelador
    if hasattr(j, "abrir_editor"):
        j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
        j.abrir_editor(j.vista_principal.alvo)
        j.definir_arranjo("Planta e 3D")
        j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(ed.pavimentos[-1].id))
        assentar(3.0)
        medir("modelador: selecionar barra", lambda k: j._selecionar_do_3d([soltas[k].id]), lambda: j)
        medir("modelador: selecionar 100 barras", lambda k: j._selecionar_do_3d([b.id for b in ed.barras_metalicas[k:k + 100]]), lambda: j)
        medir("modelador: trocar perfil de uma barra", lambda k: j._executar_dominio(cm.alterar(ed, soltas[k].id, perfil="Ue 200 × 75 × 25 × 3,00")), lambda: j,
              lambda _k: j.desfazer_modelo())
        medir("modelador: apagar uma barra", lambda k: j._executar_dominio(cm.apagar(ed, [soltas[k].id], propagar=True)), lambda: j, lambda _k: j.desfazer_modelo())
        j._selecionar_do_3d([])

    # --- a vista de trabalho
    abertas = []

    def abrir(_k):
        abertas.append(j.abrir_vista_de_trabalho())
        abertas[-1].resize(1600, 900)
    medir("vista de trabalho: abrir a janela", abrir, lambda: abertas[-1], lambda k: abertas[-1].close() if k < voltas - 1 else None)
    w = abertas[-1] if abertas else j.abrir_vista_de_trabalho()
    w.resize(1600, 900)
    visto, pintado = {"versao": 0, "quando": None}, getattr(qd, "DepoisDoQuadro", None) and qd.DepoisDoQuadro._pintado

    def quando_pintou(quadro) -> None:
        if visto["quando"] is None and quadro is w.quadro and quadro._versao != visto["versao"]:
            visto["quando"] = time.perf_counter()
        pintado(quadro)
    if pintado:
        qd.DepoisDoQuadro._pintado = quando_pintou
    de_pe = [v for v in w.vistas if "P1" in v.nome.replace(",", " ").split()]
    vistas = {"pórtico": min(de_pe, key=lambda v: len(v.nome)), "lateral": max(de_pe, key=lambda v: len(v.nome)),
              "planta": next(v for v in w.vistas if "Cobertura" in v.nome)}
    for nome, v in vistas.items():
        outra = vistas["lateral" if nome != "lateral" else "pórtico"]
        medir(f"vista {nome}: abrir", lambda _k, v=v: w.abrir_vista(v), lambda: w.quadro, lambda _k, o=outra: w.abrir_vista(o))
        w.abrir_vista(v)
        assentar(1.0)
        q = w.quadro
        for ferramenta, texto in ((qd.SELECIONAR, "mover o mouse"), (qd.BARRA, "mover o mouse lançando"), (getattr(qd, "CHAPA", None), "mover o mouse na chapa")):
            if ferramenta is None:
                continue
            w.usar(ferramenta)
            medir(f"vista {nome}: {texto}", lambda k: mouse(q, QEvent.Type.MouseMove, 300 + 37 * k, 260 + 11 * k), lambda: q, n=20, espera=0.01)
        w.usar(qd.SELECIONAR)
        medir(f"vista {nome}: roda do mouse", lambda k: roda(q, 1 if k % 2 else -1), lambda: q, n=12, espera=0.01)
        medir(f"vista {nome}: clicar numa peça", lambda k: na_tela(q, q.pecaClicada, q.conteudo.pecas[7 * k].peca.id, False), lambda: w, clique=True)
        w._peca_clicada("", False)
    w.abrir_vista(vistas["pórtico"])
    w.usar(qd.BARRA)
    medir("vista pórtico: lançar barra", lambda k: w.lancar((1.0 + k, 0.0, 1.0), (2.0 + k, 0.0, 3.3)), lambda: w, lambda _k: w.desfazer(), espera=0.6, na_vista=True)
    w.usar(qd.SELECIONAR)

    def escolher(k):
        w._peca_clicada(soltas[k].id, False)
        assentar(0.4)
    medir("vista pórtico: desfazer", lambda _k: w.desfazer(), lambda: w, lambda k: w.lancar((1.0 + k, 0.0, 1.0), (2.0 + k, 0.0, 3.3)), espera=0.6, na_vista=True) \
        if w.lancar((1.0, 0.0, 1.5), (2.0, 0.0, 3.3)) else None

    # --- a estrutura 3D da vista de trabalho
    medir("estrutura 3D: abrir", lambda _k: w.abrir_3d(), lambda: w.quadro, lambda _k: w.abrir_vista(vistas["pórtico"]))
    w.abrir_3d()
    assentar(1.0)
    q = w.quadro_3d
    centro = (q.width() / 2, q.height() / 2)
    for zoom, texto in ((0, "inteira"), (12, "de perto")):
        w.quadro_3d.enquadrar()
        assentar(0.2)
        for _ in range(zoom):
            roda(q, 1)
        medir(f"3D {texto}: mover o mouse", lambda k: mouse(q, QEvent.Type.MouseMove, 300 + 37 * k, 260 + 11 * k), lambda: q, n=20, espera=0.01)
        w.usar(qd.BARRA)
        medir(f"3D {texto}: mover o mouse lançando", lambda k: mouse(q, QEvent.Type.MouseMove, 300 + 37 * k, 260 + 11 * k), lambda: q, n=20, espera=0.01)
        w._esc()
        w.usar(qd.SELECIONAR)
        mouse(q, QEvent.Type.MouseButtonPress, *centro, Qt.MouseButton.RightButton)
        medir(f"3D {texto}: girar", lambda k: mouse(q, QEvent.Type.MouseMove, centro[0] + 9 * k + 9, centro[1], Qt.MouseButton.RightButton), lambda: q, n=20, espera=0.01)
        mouse(q, QEvent.Type.MouseButtonRelease, *centro, Qt.MouseButton.RightButton)
        medir(f"3D {texto}: roda do mouse", lambda k: roda(q, 1 if k % 2 else -1), lambda: q, n=12, espera=0.01)
        medir(f"3D {texto}: clicar", lambda k: clicar(q, centro[0] + 23 * k, centro[1] + 5 * k), lambda: w, clique=True)
    w.quadro_3d.enquadrar()
    medir("3D: escolher uma barra", lambda k: na_tela(q, q.pecaClicada, soltas[k].id, False), lambda: w, clique=True)
    medir("3D: escolher tudo", lambda _k: na_tela(q, q.janelaEscolheu, [b.id for b in ed.barras_metalicas], [], False), lambda: w, clique=True, desfazer=lambda _k: w._janela_escolheu([], [], False))
    w._janela_escolheu([], [], False)
    medir("3D: lançar barra", lambda k: w.lancar((1.0 + k, 0.0, 1.0), (2.0 + k, 0.0, 3.3)), lambda: w, lambda _k: w.desfazer(), espera=0.6, na_vista=True)
    medir("3D: apagar uma barra", lambda k: (w.definir_selecao([barras[soltas[k].nome].id]), w.apagar_escolhidos()), lambda: w, lambda _k: w.desfazer(), espera=0.6, na_vista=True)
    if hasattr(w, "selecionar_conjunto"):
        def escolher(k: int) -> None:
            na_tela(q, q.pecaClicada, ed.pilares[k].id, False)
        medir("3D: selecionar conjunto", lambda _k: w.selecionar_conjunto(), lambda: w, clique=True, antes=escolher)
        medir("3D: isolar conjunto", lambda _k: w.isolar_conjunto(), lambda: w, lambda _k: w.reexibir_pecas(), espera=0.6, clique=True, antes=escolher)
        w.definir_selecao(())
        janelas = []
        medir("abrir «Peças e conjuntos»", lambda _k: janelas.append(w.abrir_pecas_e_conjuntos()), lambda: janelas[-1], lambda _k: janelas[-1].close(), clique=True)
    if os.environ.get("SAIDA"):
        with open(os.environ["SAIDA"], "w", encoding="utf-8") as f:
            json.dump(medidas, f, ensure_ascii=False, indent=1)
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    raiz = os.path.abspath(sys.argv[1])
    sys.path[:0] = [raiz, os.path.join(raiz, "tests")]
    os.chdir(raiz)
    os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
    os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
    main()
