"""Mede a planta do modelador pintada pelo Qt (hoje) e pela placa de vídeo (M1c, ADR-0018) numa obra.

Uso (Windows, notebook):  .venv\\Scripts\\python tools\\medir_planta_placa.py <obra.estr> <pasta_saida> [qt|placa|ambos]
Uso (nuvem, sem placa):   xvfb-run -a -s "-screen 0 1920x1080x24" python tools/medir_planta_placa.py ...

Para cada modo roda um processo novo (a chave ESTRUCTO_PLANTA_PLACA é lida ao criar a planta), abre o modelador «Só
planta» nos três pavimentos com mais elementos e mede, sem perfilador:
- quadro inteiro (repaint, mediana de 30), zoom e arrasto (repaint depois do passo);
- montar a cena na placa ao trocar de pavimento (só placa);
- passar o mouse (10 movimentos), mover pilar 5 cm e Ctrl+Z: tempo do comando e do quadro seguinte;
- captura da planta enquadrada (PNG) para comparar os dois modos pixel a pixel.
Com MEDIR_PAVIMENTOS=TÉRREO,GARAGEM (variável de ambiente) mede esses pavimentos em vez dos três maiores.
Com MEDIR_DIAG=1 guarda também a memória da placa em 3 momentos do quadro (placa-*-memoria-fundo/placa/fim.png).
Com ESTRUCTO_PLACA_SEM=tracejado,divisor,fundo desliga correções da IU.F77 uma a uma (para achar o que um driver recusa).
Grava <pasta_saida>/<modo>.json e <modo>-<pavimento>.png; com «ambos», compara as capturas (comparacao.json).
Não grava nada na obra.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _filho(obra: str, saida: str, modo: str) -> None:
    os.environ["ESTRUCTO_PLANTA_PLACA"] = "1" if modo == "placa" else "0"
    os.environ["ESTRUCTO_PLACA_MEDIR"] = "1"          # glFinish no fim do desenho da placa: mede o trabalho dela
    os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
    sys.path.insert(0, RAIZ)
    os.chdir(RAIZ)
    from PySide6.QtCore import QEventLoop, QPoint, QPointF
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from PySide6.QtGui import QSurfaceFormat
    fmt = QSurfaceFormat.defaultFormat()       # a troca de buffers é da janela de cima: sem vsync, o custo do quadro
    fmt.setSwapInterval(0)
    QSurfaceFormat.setDefaultFormat(fmt)
    app = QApplication.instance() or QApplication([])
    from estructo_ui import coleta_lixo
    coleta_lixo.instalar(app)                          # como o programa: coleta automática desligada
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app, "claro")
    from estructo.modelo import arquivo
    from estructo_ui.janela_principal import JanelaPrincipal

    def bombear(ms: float) -> None:
        fim = time.perf_counter() + ms / 1000
        while time.perf_counter() < fim:
            app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
            time.sleep(0.002)

    R: dict = {"modo": modo, "obra": os.path.basename(obra)}

    def med(nome: str, f, n: int = 10) -> float:
        ts = []
        for _ in range(n):
            t = time.perf_counter()
            f()
            ts.append((time.perf_counter() - t) * 1000)
        R[nome] = _p(ts, 50)
        R[nome + " P95"] = _p(ts, 95)
        print(f"{modo:6s} {nome:62s} P50 {R[nome]:9.2f}  P95 {R[nome + ' P95']:9.2f} ms", flush=True)
        return R[nome]

    projeto = arquivo.abrir(obra)
    janela = JanelaPrincipal()
    janela.abrir_janela_insercao = lambda j: True
    janela.resize(1600, 900)
    janela.show()
    app.processEvents()
    janela.definir_projeto(projeto, obra)
    ed = projeto.edificios[0]
    pavs = sorted(ed.pavimentos, key=lambda p: -(len(p.vigas) + len(p.lajes) + len(p.pilares if hasattr(p, "pilares") else [])))[:3]
    if os.environ.get("MEDIR_PAVIMENTOS"):         # nomes (parte do nome) separados por vírgula, em vez dos 3 maiores
        nomes = [n.strip().upper() for n in os.environ["MEDIR_PAVIMENTOS"].split(",")]
        pavs = [p for n in nomes for p in ed.pavimentos if n in p.nome.upper()][:len(nomes)]
    janela.configuracoes.setValue("interface/arranjo", "Só planta")
    janela.abrir_modelador(("pavimento", ed.id, pavs[0].id))
    bombear(500)
    janela.definir_arranjo("Só planta")
    bombear(2000)
    planta = janela._planta_de_trabalho()
    cv = planta.canvas
    vp = cv.viewport()
    pintor = getattr(cv, "_pintor_placa", None)
    if pintor is not None:
        from PySide6.QtGui import QOpenGLContext
        vp.makeCurrent()
        ctx = QOpenGLContext.currentContext()
        if ctx is not None:
            f = ctx.functions()
            R["GL"] = " | ".join(str(f.glGetString(c)) for c in (0x1F00, 0x1F01, 0x1F02))
            fmt_ctx = ctx.format()
            R["GL perfil"] = f"{fmt_ctx.profile().name} {fmt_ctx.majorVersion()}.{fmt_ctx.minorVersion()}"
            R["GL erro ao começar"] = int(f.glGetError())
            print("GL perfil:", R["GL perfil"], flush=True)
            print("GL:", R["GL"], flush=True)
        vp.doneCurrent()

    def esperar_a_placa() -> None:
        """IU.F77: a captura e o quadro inteiro só depois de a placa montar a cena (enquanto monta, o Qt pinta)."""
        if pintor is None:
            return
        fim = time.perf_counter() + 20
        while time.perf_counter() < fim and not (pintor.cena_placa is not None and pintor.cena_placa.pronta):
            bombear(50)
            vp.update()

    def capturar(nome: str) -> None:
        """Captura da tela (o grab do QOpenGLWidget repinta pelo paintGL, que a vista não usa). Com a placa, também
        o que está na memória dela em 3 momentos do quadro (`PintorPlaca.diag`): fundo, placa e fim."""
        topo = vp.window()
        o = vp.mapTo(topo, vp.rect().topLeft())
        if pintor is not None and os.environ.get("MEDIR_DIAG", "") not in ("", "0"):
            pintor.diag = {}
            pintor.diag_ligado = True
            vp.repaint()
            pintor.diag_ligado = False
            for k, v in pintor.diag.items():
                if hasattr(v, "save"):
                    v.save(os.path.join(saida, f"{nome}-memoria-{k}.png"))
                else:
                    R[nome + " | memória da placa: " + k] = v
            R[nome + " | quadro pela placa"] = "qt_ms" not in pintor.medidas
            bombear(200)
        app.primaryScreen().grabWindow(topo.winId(), o.x(), o.y(), vp.width(), vp.height()).save(
            os.path.join(saida, nome + ".png"))

    def px(x: float, y: float) -> QPoint:
        p = cv.mapFromScene(QPointF(x, y))
        return QPoint(p.x(), p.y())

    for pav in pavs:
        tag = pav.nome
        t = time.perf_counter()
        janela._ir_para_pavimento(pav.id)
        app.processEvents()
        R[tag + " | trocar pavimento: comando (ms)"] = round((time.perf_counter() - t) * 1000, 1)
        t = time.perf_counter()
        vp.repaint()
        R[tag + " | trocar pavimento: 1º quadro (ms)"] = round((time.perf_counter() - t) * 1000, 1)
        if pintor is not None:
            R[tag + " | placa: montar a cena (ms)"] = round(pintor.cena_placa.medidas.get("montar_tudo_ms", 0.0), 1)
        bombear(1500)
        planta.enquadrar()
        bombear(300)
        esperar_a_placa()
        R[tag + " | itens"] = len(cv.scene().items())
        med(tag + " | quadro inteiro (repaint)", vp.repaint, 30)
        if pintor is not None:
            vp.repaint()
            for k, v in pintor.medidas.items():
                R[tag + " | placa: " + k] = round(v, 3)
        bombear(200)
        capturar(f"{modo}-{tag}")

        # de perto: 4× em volta do pilar do meio (a escala de trabalho), também para comparar
        pilares = [p for p in ed.pilares if any(getattr(l, "pavimento", None) == pav.id for l in p.lances)] or ed.pilares
        pil = pilares[len(pilares) // 2]
        planta._mover_centro(pil.x, pil.y)
        for _ in range(15):
            planta.zoom_em(QPointF(vp.rect().center()), 1.1)
        bombear(400)
        esperar_a_placa()
        vp.repaint()
        bombear(200)
        capturar(f"{modo}-{tag}-perto")
        planta.enquadrar()
        bombear(300)

        def zoom():
            planta.zoom_em(QPointF(vp.rect().center()), 1.1)
            vp.repaint()
        med(tag + " | zoom: passo + quadro", zoom, 10)
        planta.enquadrar()
        bombear(200)

        def pan():
            planta.arrastar(7, 4)
            vp.repaint()
        med(tag + " | arrasto: passo + quadro", pan, 10)
        planta.enquadrar()
        bombear(300)

        cx, cy = pil.x, pil.y

        def hover():
            for i in range(10):
                QTest.mouseMove(vp, px(cx + 0.3 * i, cy + 0.2 * i))
                app.processEvents()
                vp.repaint()
        R[tag + " | passar o mouse: 10 movimentos com quadro (ms)"] = med(tag + " | passar o mouse (10)", hover, 3)

        def mover():
            janela._selecao_3d = frozenset([pil.id])
            planta.selecionar(frozenset([pil.id]))
            t0 = time.perf_counter()
            janela._mover(planta, (pil.x, pil.y), (pil.x + 0.05, pil.y))
            t1 = time.perf_counter()
            app.processEvents()
            vp.repaint()
            t2 = time.perf_counter()
            janela.pilha_desfazer.undo()
            app.processEvents()
            vp.repaint()
            t3 = time.perf_counter()
            mover.vals.append(((t1 - t0) * 1000, (t2 - t1) * 1000, (t3 - t2) * 1000))
        mover.vals = []
        for _ in range(7):
            mover()
            bombear(400)
        for i, nome in enumerate(("mover pilar: comando (ms)", "mover pilar: eventos + 1º quadro (ms)",
                                  "Ctrl+Z com quadro (ms)")):
            serie = [v[i] for v in mover.vals]
            R[tag + " | " + nome] = _p(serie, 50)
            R[tag + " | " + nome + " P95"] = _p(serie, 95)
        if pintor is not None:
            R[tag + " | placa: itens refeitos no último quadro"] = pintor.cena_placa.medidas.get("itens_refeitos", 0)
            R[tag + " | placa: atualizar no último comando (ms)"] = round(
                pintor.cena_placa.medidas.get("atualizar_ms", 0.0), 2)
        print(modo, tag, {k.split(" | ")[1]: v for k, v in R.items() if k.startswith(tag + " | ")}, flush=True)
        with open(os.path.join(saida, f"{modo}.json"), "w", encoding="utf-8") as arq:
            json.dump(R, arq, indent=1, ensure_ascii=False)
    janela.close()


def _p(valores: list, q: float) -> float:
    """Percentil q (interpolação linear entre vizinhos), arredondado a 0,01 ms."""
    v = sorted(valores)
    if not v:
        return 0.0
    k = (len(v) - 1) * q / 100.0
    i = int(k)
    j = min(i + 1, len(v) - 1)
    return round(v[i] + (v[j] - v[i]) * (k - i), 2)


def _lado_a_lado(a, b, d, caminho: str) -> None:
    """Qt | placa | diferença (> 48 em vermelho), numa imagem só, para anexar."""
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QColor, QFont, QImage, QPainter
    import numpy as np
    w, h = a.width(), a.height()
    dif = QImage(w, h, QImage.Format.Format_RGB32)
    dif.fill(QColor("white"))
    m = np.zeros((h, w, 4), np.uint8)
    m[..., 3] = 255
    m[..., :3] = 235
    m[d > 16] = (160, 160, 255, 255)
    m[d > 48] = (0, 0, 220, 255)                       # BGRA: vermelho
    dif = QImage(m.tobytes(), w, h, w * 4, QImage.Format.Format_RGB32).copy()
    saida = QImage(3 * w + 20, h + 40, QImage.Format.Format_RGB32)
    saida.fill(QColor("white"))
    p = QPainter(saida)
    p.setFont(QFont("Arial", 14))
    for i, (img, titulo) in enumerate(((a, "Qt (hoje)"), (b, "Placa de vídeo (M1c)"), (dif, "Diferença"))):
        x = i * (w + 10)
        p.drawText(QRect(x, 0, w, 36), 0x84, titulo)
        p.drawImage(x, 40, img)
    p.end()
    saida.save(caminho)


def _comparar(saida: str) -> dict:
    from PySide6.QtGui import QGuiApplication, QImage
    import numpy as np
    _app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841 (as fontes do título pedem a aplicação)
    out = {}
    for nome in sorted(os.listdir(saida)):
        if not (nome.startswith("qt-") and nome.endswith(".png")):
            continue
        a, b = QImage(os.path.join(saida, nome)), QImage(os.path.join(saida, "placa-" + nome[3:]))
        if a.isNull() or b.isNull():
            continue
        # As capturas podem diferir em 1 px (arredondamento do DPI da janela): compara a área comum
        lw, lh = min(a.width(), b.width()), min(a.height(), b.height())
        a = a.copy(0, 0, lw, lh).convertToFormat(QImage.Format.Format_RGB32)
        b = b.copy(0, 0, lw, lh).convertToFormat(QImage.Format.Format_RGB32)
        na = np.frombuffer(bytes(a.constBits()), np.uint8).reshape(a.height(), a.bytesPerLine())[:, :a.width() * 4]
        nb = np.frombuffer(bytes(b.constBits()), np.uint8).reshape(b.height(), b.bytesPerLine())[:, :b.width() * 4]
        d = np.abs(na.astype(int) - nb.astype(int)).reshape(a.height(), a.width(), 4)[..., :3].max(axis=2)
        out[nome[3:-4]] = {"pixels_diferentes_>48": round(float((d > 48).mean()) * 100, 3),
                           "pixels_diferentes_>16": round(float((d > 16).mean()) * 100, 3)}
        _lado_a_lado(a, b, d, os.path.join(saida, "lado-" + nome[3:]))
    with open(os.path.join(saida, "comparacao.json"), "w", encoding="utf-8") as arq:
        json.dump(out, arq, indent=1, ensure_ascii=False)
    return out


def main() -> None:
    obra, saida = sys.argv[1], sys.argv[2]
    modo = sys.argv[3] if len(sys.argv) > 3 else "ambos"
    os.makedirs(saida, exist_ok=True)
    if modo in ("qt", "placa") and os.environ.get("_MEDIR_FILHO"):
        _filho(obra, saida, modo)
        return
    for m in (("qt", "placa") if modo == "ambos" else (modo,)):
        env = dict(os.environ, _MEDIR_FILHO="1")
        subprocess.run([sys.executable, os.path.abspath(__file__), obra, saida, m], env=env, check=False)
    if modo == "ambos":
        print(json.dumps(_comparar(saida), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
