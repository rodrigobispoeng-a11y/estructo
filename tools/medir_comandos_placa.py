"""Mede, por fases, os comandos da planta do modelador (mover pilar 5 cm e Ctrl+Z) com e sem a placa de vídeo (M1c).

Uso (Windows, notebook):  .venv\\Scripts\\python tools\\medir_comandos_placa.py <obra.estr> <pasta_saida> [qt|placa|ambos]
                          [--pavimentos TÉRREO,GARAGEM,LAZER] [--n 15] [--perfil] [--cursor]
Uso (nuvem, sem placa):   xvfb-run -a -s "-screen 0 1920x1080x24" python tools/medir_comandos_placa.py ...

Cada modo roda num processo novo. Em cada pavimento: espera a placa montar a cena, 2 rodadas de aquecimento e `n`
rodadas medidas sem perfilador. Fases de cada comando (ms):
- comando: a chamada do comando (executar + planta.aplicar);
- eventos: `processEvents` logo depois (a cena processa os itens sujos; a vista pode pintar aqui);
- quadro: `repaint` da vista;
- total = comando + eventos + quadro (o que o usuário espera até ver o resultado);
- e, dentro de eventos + quadro, a soma do que a placa fez (atualizar, desenhar, Qt pintando no lugar dela) e quantas
  pinturas houve.
Grava <pasta>/<modo>-comandos.json com P50/P95 de cada fase. Com --perfil, roda mais `n` rodadas com o cProfile e
grava <modo>-<pavimento>-perfil.txt (o cProfile infla 2–5×: serve só para repartir). Com --cursor, o cursor do mouse fica
parado no meio da planta (como o usuário com a mão no mouse); sem ele, fica onde estiver.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _p(valores: list, q: float) -> float:
    v = sorted(valores)
    if not v:
        return 0.0
    k = (len(v) - 1) * q / 100.0
    i = int(k)
    j = min(i + 1, len(v) - 1)
    return round(v[i] + (v[j] - v[i]) * (k - i), 2)


def _filho(obra: str, saida: str, modo: str, pavimentos: list[str], n: int, perfil: bool, cursor: bool) -> None:
    os.environ["ESTRUCTO_PLANTA_PLACA"] = "1" if modo == "placa" else "0"
    os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
    sys.path.insert(0, RAIZ)
    os.chdir(RAIZ)
    from PySide6.QtCore import QEventLoop
    from PySide6.QtGui import QSurfaceFormat
    from PySide6.QtWidgets import QApplication
    fmt = QSurfaceFormat.defaultFormat()            # sem vsync (a troca de buffers prenderia o quadro em 16,7 ms)
    fmt.setSwapInterval(0)
    QSurfaceFormat.setDefaultFormat(fmt)
    app = QApplication.instance() or QApplication([])
    from estructo_ui import coleta_lixo
    coleta_lixo.instalar(app)
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app, "claro")
    from estructo.modelo import arquivo
    from estructo_ui.desenho2d import placa as pl
    from estructo_ui.janela_principal import JanelaPrincipal

    # o que a placa fez entre duas leituras
    soma: dict[str, float] = {}
    original = pl.PintorPlaca.pintar

    def pintar(self, evento):
        t = time.perf_counter()
        original(self, evento)
        soma["pinturas"] = soma.get("pinturas", 0) + 1
        soma["pintar_ms"] = soma.get("pintar_ms", 0.0) + (time.perf_counter() - t) * 1000
        for k, v in self.medidas.items():
            if k.endswith("_ms"):
                soma[k] = soma.get(k, 0.0) + v
        if "qt_ms" in self.medidas:
            soma["pinturas_pelo_qt"] = soma.get("pinturas_pelo_qt", 0) + 1
    pl.PintorPlaca.pintar = pintar
    original_refazer = pl.CenaNaPlaca._refazer_por

    def refazer_por(self, quantos):
        soma["remontagens"] = soma.get("remontagens", 0) + 1
        return original_refazer(self, quantos)
    pl.CenaNaPlaca._refazer_por = refazer_por
    # quem suja tanto: amostra das regiões quando a placa desiste (itens com a caixa igual à região)
    from estructo_ui.desenho2d import placa_tracos as ptr
    original_atualizar = pl.CenaNaPlaca.atualizar

    def atualizar(self):
        regioes = list(self.pendentes)
        r = original_atualizar(self)
        if not self.pronta and regioes:
            from PySide6.QtCore import QRectF, Qt
            amostra: dict = {}
            passo = max(1, len(regioes) // 60)
            for reg in regioes[::passo]:
                for it in self.cena.items(QRectF(reg), Qt.ItemSelectionMode.IntersectsItemBoundingRect):
                    c = it.sceneBoundingRect()
                    if abs(c.width() - reg.width()) < 1e-3 * max(reg.width(), 1e-6) + 1e-6 and \
                            abs(c.left() - reg.left()) < 1e-3 * max(reg.width(), 1) + 1e-6:
                        k = (type(it).__name__, str(it.data(1)), round(it.zValue(), 2), ptr.tipo_do_item(it))
                        amostra[str(k)] = amostra.get(str(k), 0) + 1
            soma.setdefault("_amostra", {}).update({k: soma.get("_amostra", {}).get(k, 0) + v
                                                   for k, v in amostra.items()})
            soma["_n_regioes"] = len(regioes)
        return r
    pl.CenaNaPlaca.atualizar = atualizar
    original_mudou = pl.CenaNaPlaca._mudou

    def mudou(self, regioes):
        if not self.pronta and self._montagem is not None and regioes:
            soma["_regioes_na_montagem"] = soma.get("_regioes_na_montagem", 0) + len(regioes)
            from PySide6.QtCore import QRectF, Qt
            for reg in list(regioes)[:5]:
                for it in self.cena.items(QRectF(reg), Qt.ItemSelectionMode.IntersectsItemBoundingRect)[:3]:
                    k = str((type(it).__name__, str(it.data(1)), round(it.zValue(), 2)))
                    am = soma.setdefault("_amostra_montagem", {})
                    am[k] = am.get(k, 0) + 1
        return original_mudou(self, regioes)
    pl.CenaNaPlaca._mudou = mudou
    original_refazer_tudo = pl.CenaNaPlaca.refazer_tudo

    def refazer_tudo(self):
        import traceback
        quem = " < ".join(f"{q.name}" for q in reversed(traceback.extract_stack(limit=5)[:-1]))
        soma.setdefault("_refazer_tudo", []).append(quem)
        return original_refazer_tudo(self)
    pl.CenaNaPlaca.refazer_tudo = refazer_tudo

    def bombear(ms: float) -> None:
        fim = time.perf_counter() + ms / 1000
        while time.perf_counter() < fim:
            app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
            time.sleep(0.002)

    projeto = arquivo.abrir(obra)
    janela = JanelaPrincipal()
    janela.abrir_janela_insercao = lambda j: True
    janela.resize(1600, 900)
    janela.show()
    app.processEvents()
    janela.definir_projeto(projeto, obra)
    ed = projeto.edificios[0]
    escolhidos = []
    for nome in pavimentos:
        pav = next((p for p in ed.pavimentos if nome.upper() in p.nome.upper()), None)
        if pav is None:
            print("pavimento não achado:", nome, flush=True)
        else:
            escolhidos.append(pav)
    janela.configuracoes.setValue("interface/arranjo", "Só planta")
    janela.abrir_modelador(("pavimento", ed.id, escolhidos[0].id))
    bombear(500)
    janela.definir_arranjo("Só planta")
    bombear(2000)
    planta = janela._planta_de_trabalho()
    cv = planta.canvas
    vp = cv.viewport()
    pintor = getattr(cv, "_pintor_placa", None)
    R: dict = {"modo": modo, "obra": os.path.basename(obra), "n": n}
    if pintor is not None:
        from PySide6.QtGui import QOpenGLContext
        vp.makeCurrent()
        ctx = QOpenGLContext.currentContext()
        if ctx is not None:
            f = ctx.functions()
            R["GL"] = " | ".join(str(f.glGetString(c)) for c in (0x1F00, 0x1F01, 0x1F02))
            print("GL:", R["GL"], flush=True)
        vp.doneCurrent()

    def esperar_placa() -> None:
        fim = time.perf_counter() + 30
        while pintor is not None and time.perf_counter() < fim:
            vp.repaint()
            bombear(50)
            if pintor.cena_placa is not None and pintor.cena_placa.pronta:
                break
        bombear(300)

    for pav in escolhidos:
        tag = pav.nome
        janela._ir_para_pavimento(pav.id)
        app.processEvents()
        bombear(800)
        planta.enquadrar()
        esperar_placa()
        if cursor:                  # o cursor parado em cima da planta (o usuário com a mão no mouse)
            from PySide6.QtGui import QCursor
            QCursor.setPos(vp.mapToGlobal(vp.rect().center()))
            bombear(300)
        pilares = [p for p in ed.pilares if p.id in planta.itens] or ed.pilares
        pil = pilares[len(pilares) // 2]
        series: dict[str, list] = {}

        def uma(medir: bool, prof=None) -> None:
            janela._selecao_3d = frozenset([pil.id])
            planta.selecionar(frozenset([pil.id]))
            app.processEvents()
            vp.repaint()
            bombear(150)
            for nome, acao in (("mover pilar", lambda: janela._mover(planta, (pil.x, pil.y), (pil.x + 0.05, pil.y))),
                               ("Ctrl+Z", janela.pilha_desfazer.undo)):
                soma.clear()
                if prof is not None:
                    prof.enable()
                t0 = time.perf_counter()
                acao()
                t1 = time.perf_counter()
                app.processEvents()
                t2 = time.perf_counter()
                vp.repaint()
                t3 = time.perf_counter()
                if prof is not None:
                    prof.disable()
                if medir:
                    for chave in ("_amostra", "_amostra_montagem"):
                        for k, v in soma.pop(chave, {}).items():
                            d = R.setdefault(tag + " | " + chave[1:], {})
                            d[k] = d.get(k, 0) + v
                    for chave in ("_n_regioes", "_regioes_na_montagem"):
                        if chave in soma:
                            R.setdefault(tag + " | " + chave[1:], []).append(soma.pop(chave))
                    quem = soma.pop("_refazer_tudo", [])
                    for q in quem:
                        motivos = R.setdefault(tag + " | refazer_tudo (quem chamou)", {})
                        motivos[q] = motivos.get(q, 0) + 1
                    if pintor is not None:
                        if pintor.falhou:
                            R[tag + " | placa falhou"] = pintor.falhou
                        cp = pintor.cena_placa
                        if cp is not None:
                            R[tag + " | última atualização da placa"] = {
                                k: (round(v, 2) if isinstance(v, float) else v) for k, v in cp.medidas.items()}
                    linha = {"comando": (t1 - t0) * 1000, "eventos": (t2 - t1) * 1000, "quadro": (t3 - t2) * 1000,
                             "total": (t3 - t0) * 1000, **soma}
                    for k, v in linha.items():
                        series.setdefault(nome + " | " + k, []).append(v)
                bombear(250)

        for _ in range(2):
            uma(False)
        for _ in range(n):
            uma(True)
        for k, v in series.items():
            v = [x for x in v if isinstance(x, (int, float))]
            R[tag + " | " + k] = _p(v, 50)
            R[tag + " | " + k + " P95"] = _p(v, 95)
        for k in (" | placa falhou", " | refazer_tudo (quem chamou)", " | última atualização da placa", " | amostra",
                  " | amostra_montagem", " | n_regioes", " | regioes_na_montagem"):
            if tag + k in R:
                print(f"{modo:6s} {tag:16s}{k}: {R[tag + k]}", flush=True)
        for nome in ("mover pilar", "Ctrl+Z"):
            print(f"{modo:6s} {tag:16s} {nome:12s} total P50 {R.get(tag + ' | ' + nome + ' | total', 0):8.1f}"
                  f"  P95 {R.get(tag + ' | ' + nome + ' | total P95', 0):8.1f}   comando "
                  f"{R.get(tag + ' | ' + nome + ' | comando', 0):7.1f}  eventos {R.get(tag + ' | ' + nome + ' | eventos', 0):7.1f}"
                  f"  quadro {R.get(tag + ' | ' + nome + ' | quadro', 0):7.1f}", flush=True)
        if perfil:
            import cProfile
            import io
            import pstats
            prof = cProfile.Profile()
            for _ in range(n):
                uma(False, prof)
            texto = io.StringIO()
            pstats.Stats(prof, stream=texto).sort_stats("cumulative").print_stats(60)
            pstats.Stats(prof, stream=texto).sort_stats("tottime").print_stats(40)
            with open(os.path.join(saida, f"{modo}-{tag}-perfil.txt"), "w", encoding="utf-8") as arq:
                arq.write(texto.getvalue())
        with open(os.path.join(saida, f"{modo}-comandos.json"), "w", encoding="utf-8") as arq:
            json.dump(R, arq, indent=1, ensure_ascii=False)
    janela.close()


def main() -> None:
    args = sys.argv[1:]
    if len(args) < 2:
        print(__doc__)
        sys.exit(2)
    obra, saida = os.path.abspath(args[0]), os.path.abspath(args[1])
    modo = args[2] if len(args) > 2 and not args[2].startswith("--") else "ambos"
    pavimentos = ["TÉRREO", "GARAGEM", "LAZER"]
    n, perfil = 15, "--perfil" in args
    if "--pavimentos" in args:
        pavimentos = args[args.index("--pavimentos") + 1].split(",")
    if "--n" in args:
        n = int(args[args.index("--n") + 1])
    if os.environ.get("_MEDIR_COMANDOS_FILHO"):
        _filho(obra, saida, modo, pavimentos, n, perfil, "--cursor" in args)
        os._exit(0)                     # sem o fecho do PySide (wrappers soltos derrubam a saída)
    os.makedirs(saida, exist_ok=True)
    modos = ["qt", "placa"] if modo == "ambos" else [modo]
    for m in modos:
        env = dict(os.environ, _MEDIR_COMANDOS_FILHO="1")
        extras = [a for i, a in enumerate(args) if i >= 2 and (a.startswith("--") or args[i - 1].startswith("--"))]
        cmd = [sys.executable, os.path.abspath(__file__), obra, saida, m, *extras]
        subprocess.run(cmd, env=env, check=False)


if __name__ == "__main__":
    main()
