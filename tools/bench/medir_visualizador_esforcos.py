"""Visualizador de esforços e deslocamentos (pórtico espacial e grelhas dos pavimentos), frente VE (16/12/2026, pedido
do Eng. Rodrigo: «notei grandes gargalos no visualizador de grelha e pórtico espacial, principalmente com
transparência»). Mede, sem perfilador, do gesto até o quadro desenhado:

- abrir a janela (pórtico e cada grelha) até o 1º quadro;
- trocar caso/combinação (1ª vez e as seguintes), trocar a grandeza (My, Fz, D...);
- trocar o modelo (pórtico → grelha de cada pavimento);
- girar (órbita como o arrasto) e zoom com o «Modelo 3D» desligado e ligado (transparência), e mexer no deslizante
  de transparência;
- selecionar uma barra pelo clique (`vista.clicar`) até o quadro.

O cálculo (pórtico e grelhas) fica FORA da medida: resolvido uma vez antes (`GUARDAR=<arq.pk>` grava,
`LER=<arq.pk>` lê para as rodadas seguintes; sem eles resolve na hora). A janela recebe um `resolver` que devolve o
guardado.

Uso: xvfb-run -a -s "-screen 0 1920x1080x24" python medir_visualizador_esforcos.py <raiz> <obra.estr> <saida.json>
     [pavimentos=nome1,nome2|-] [n_giros=30]
Variáveis: SO=abrir,comb,grandeza,girar,solido,zoom,clicar,modelo (filtra); PORTICO=0 pula o pórtico; COLETA=auto deixa a
  coleta de lixo automática do Python (o padrão é a do app.py, pelo temporizador).
Na nuvem o OpenGL é por software (llvmpipe): os absolutos são maiores que no notebook; vale a comparação A/B."""
import gc
import json
import os
import pickle
import sys
import time

RAIZ, ARQ, SAIDA = sys.argv[1:4]
PAVS = [] if len(sys.argv) <= 4 or sys.argv[4] == "-" else sys.argv[4].split(",")
NG = int(sys.argv[5]) if len(sys.argv) > 5 else 30
SO = set(filter(None, os.environ.get("SO", "").split(",")))
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")

R: dict = {}


def quer(etapa: str) -> bool:
    return not SO or etapa in SO


def pq(v, q):
    v = sorted(v)
    if not v:
        return None
    k = (len(v) - 1) * q / 100.0
    i = int(k)
    j = min(i + 1, len(v) - 1)
    return round(v[i] + (v[j] - v[i]) * (k - i), 1)


def gravar():
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(R, f, indent=1, ensure_ascii=False)


def main():
    from PySide6.QtCore import QEventLoop
    from PySide6.QtGui import QSurfaceFormat
    from PySide6.QtWidgets import QApplication
    fmt = QSurfaceFormat.defaultFormat()
    fmt.setSwapInterval(0)
    QSurfaceFormat.setDefaultFormat(fmt)
    app = QApplication.instance() or QApplication([])
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app, "claro")
    if os.environ.get("COLETA", "app") == "app":
        # como o app.py: coleta de lixo só pelo temporizador da linha da interface (adiada com a mão no mouse)
        from estructo_ui import coleta_lixo
        coleta_lixo.instalar(app)
    try:
        from estructo_ui import prioridade_tela
        prioridade_tela.instalar()
    except Exception:  # noqa: BLE001 (versões antigas)
        pass
    from estructo.analitico import vista as va
    from estructo.modelo import arquivo
    from estructo_ui import coleta_lixo
    from estructo_ui.janelas import visualizador_esforcos as vz
    from estructo_ui.vista3d import widget as w3

    R["main"] = os.popen(f"git -C {RAIZ} rev-parse --short HEAD").read().strip()
    R["obra"] = os.path.basename(ARQ)

    def bombear(ms=300):
        fim = time.perf_counter() + ms / 1000
        maior = 0.0
        while time.perf_counter() < fim:
            t = time.perf_counter()
            app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
            maior = max(maior, (time.perf_counter() - t) * 1000)
            time.sleep(0.002)
        return maior

    t = time.perf_counter()
    projeto = arquivo.abrir(ARQ)
    ed = projeto.edificios[0]
    R["abrir obra s"] = round(time.perf_counter() - t, 1)
    if os.environ.get("COLETA", "app") == "app":
        # VE.13: como o app.py e a janela principal: o projeto aberto sai das coletas de ciclos (M11)
        coleta_lixo.congelar_projetos()
        coleta_lixo.congelar_projeto(projeto)
    # VE.13: cada coleta de lixo (geração, ms), para ver as completas que param a tela
    coletas: list = []
    inicio_coleta: list = [0.0]

    def _na_coleta(fase, info):
        if fase == "start":
            inicio_coleta[0] = time.perf_counter()
        else:
            coletas.append((info["generation"], (time.perf_counter() - inicio_coleta[0]) * 1000))
    gc.callbacks.append(_na_coleta)
    modelos = va.modelos_do_edificio(ed)
    chaves = [("Pórtico", "")] if os.environ.get("PORTICO", "1") != "0" else []
    for rotulo, chave in modelos:
        if not chave:
            continue
        pav_id = va.chave_da_grelha(chave)[0]
        pav = next((p for p in ed.pavimentos if p.id == pav_id), None)
        if pav is not None and (not PAVS and len(chaves) < 3 or pav.nome in PAVS) and not va.chave_da_grelha(chave)[1]:
            chaves.append((rotulo, chave))
    R["modelos"] = [r for r, _c in chaves]
    print(R["modelos"], flush=True)

    # --- cálculo fora da medida -------------------------------------------------------------------------------------
    guardados: dict = {}
    if os.environ.get("LER"):
        with open(os.environ["LER"], "rb") as f:
            guardados = pickle.load(f)
    for rotulo, chave in chaves:
        if chave in guardados:
            continue
        t = time.perf_counter()
        if not chave:
            from estructo.execucao_global import portico_para_consulta
            guardados[chave] = portico_para_consulta(projeto, ed, "visualizador",
                                                     processos=int(os.environ.get("PROCESSOS", "2")))
        else:
            guardados[chave] = vz.resolver_modelo(projeto, ed, chave)
        R.setdefault("resolver s", {})[rotulo] = round(time.perf_counter() - t, 1)
        print("resolvido", rotulo, R["resolver s"][rotulo], flush=True)
    if os.environ.get("GUARDAR"):
        with open(os.environ["GUARDAR"], "wb") as f:
            pickle.dump(guardados, f, protocol=pickle.HIGHEST_PROTOCOL)
    gravar()
    gc.collect()

    def resolver(_p, _e, chave):
        return guardados[chave]

    def medir_janela(rotulo, chave):
        r = R.setdefault(rotulo, {})
        coletas.clear()
        t0 = time.perf_counter()
        j = vz.VisualizadorEsforcos(projeto, ed, chave, "My", resolver=resolver, em_segundo_plano=False)
        t1 = time.perf_counter()
        j.show()
        app.processEvents()
        j.vista.desenhar_agora()
        t2 = time.perf_counter()
        r["abrir: construir ms"] = round((t1 - t0) * 1000)
        r["abrir: até 1º quadro ms"] = round((t2 - t0) * 1000)
        r["abrir: ocupado depois ms"] = round(bombear(1500))
        vista = j.vista
        ren = vista.renderer.ren
        snap = j.dados[0]
        r["barras"] = len(snap.barras)
        r["nós"] = len(snap.nos)

        def quadro():
            t = time.perf_counter()
            vista.desenhar_agora(completo=False)
            return (time.perf_counter() - t) * 1000

        def gesto(f, n=1):
            """f() e o quadro: o tempo do gesto até a imagem na tela. A parte da CPU (o gesto sem o quadro, que na
            nuvem é OpenGL por software) fica em `cpu`, para a chave «… CPU ms» (VE.11)."""
            ts = []
            for _ in range(n):
                t = time.perf_counter()
                f()
                cpu.append((time.perf_counter() - t) * 1000)
                app.processEvents()
                vista.desenhar_agora(completo=False)
                ts.append((time.perf_counter() - t) * 1000)
            return ts

        cpu: list = []

        def so_cpu(chave_r):
            r[chave_r] = pq(cpu, 50)
            cpu.clear()

        r["quadro parado ms"] = pq([quadro() for _ in range(5)], 50)
        if quer("comb"):
            n = j.combinacao.count()
            idx = [i for i in (1, 2, 3, n // 2, n - 1, 0) if 0 <= i < n]
            ts = []
            for i in idx:
                ts += gesto(lambda i=i: j.combinacao.setCurrentIndex(i))
            r["trocar combinação ms (por troca)"] = [round(x) for x in ts]
            r["trocar combinação P50 ms"] = pq(ts, 50)
            so_cpu("trocar combinação CPU P50 ms")
            r["combinações"] = n
        if quer("grandeza"):
            ts = {}
            for g in ("Vz", "My", "Mz", "N", "D", "My"):
                i = j.resultado.findData(g)
                if i < 0:
                    continue
                ts.setdefault(g, []).append(round(gesto(lambda i=i: j.resultado.setCurrentIndex(i))[0]))
            r["trocar grandeza ms"] = ts
            so_cpu("trocar grandeza CPU P50 ms")
            bombear(200)
        cam = ren.GetActiveCamera()
        cam0 = (cam.GetPosition(), cam.GetFocalPoint(), cam.GetViewUp(), cam.GetViewAngle())

        def girar(chave_r):
            gs = []
            for _ in range(NG):
                vista._camera_andando()
                w3.orbitar_turntable(cam, 2.0, 0.0)
                ren.ResetCameraClippingRange()
                gs.append(quadro())
                app.processEvents()
            r[f"girar {chave_r} quadro P50 ms"], r[f"girar {chave_r} quadro P95 ms"] = pq(gs, 50), pq(gs, 95)

        def zoom(chave_r):
            zs = []
            for _ in range(8):
                t = time.perf_counter()
                vista._camera_andando()                   # como a roda do mouse (`_zoom_no_cursor`)
                w3.zoom_no_ponto(cam, cam.GetFocalPoint(), 1.3)
                ren.ResetCameraClippingRange()
                vista._camera_mudou()
                vista.desenhar()
                app.processEvents()
                vista.desenhar_agora(completo=False)
                zs.append((time.perf_counter() - t) * 1000)
            r[f"zoom {chave_r} passo P50 ms"], r[f"zoom {chave_r} passo P95 ms"] = pq(zs, 50), pq(zs, 95)
            cam.SetPosition(*cam0[0]); cam.SetFocalPoint(*cam0[1]); cam.SetViewUp(*cam0[2])
            ren.ResetCameraClippingRange()

        if quer("girar"):
            girar("sem modelo 3D")
        if quer("zoom"):
            zoom("sem modelo 3D")
        if quer("solido"):
            ts = gesto(lambda: j.acao_solido.setChecked(True))
            r["ligar modelo 3D ms"] = round(ts[0])
            cpu.clear()
            r["ligar modelo 3D: ocupado depois ms"] = round(bombear(1500))
            r["quadro parado com modelo 3D ms"] = pq([quadro() for _ in range(5)], 50)
            girar("com modelo 3D")
            zoom("com modelo 3D")
            v0 = j.transparencia.value()
            ts = []
            for v in (v0 - 10, v0 - 20, v0 - 5, v0):
                ts += gesto(lambda v=v: j.transparencia.setValue(v))
            r["deslizante transparência do modelo P50 ms"] = pq(ts, 50)
            so_cpu("deslizante transparência do modelo CPU P50 ms")
            r["deslizante transparência do modelo máx ms"] = round(max(ts))
            if quer("comb"):
                n = j.combinacao.count()
                ts = []
                for i in [i for i in (1, 2, n - 1, 0) if 0 <= i < n]:
                    ts += gesto(lambda i=i: j.combinacao.setCurrentIndex(i))
                r["trocar combinação com modelo 3D P50 ms"] = pq(ts, 50)
                so_cpu("trocar combinação com modelo 3D CPU P50 ms")
            j.acao_solido.setChecked(False)
            bombear(300)
        if quer("diagrama"):
            ts = []
            for v in (30, 60, 10, 0):
                ts += gesto(lambda v=v: j.transparencia_diagrama.setValue(v))
            r["deslizante transparência dos diagramas P50 ms"] = pq(ts, 50)
            so_cpu("deslizante transparência dos diagramas CPU P50 ms")
        if quer("clicar"):
            tracos = [t_ for t_ in (vista.cena_analitica.tracos if vista.cena_analitica else ())
                      if t_.tipo in ("viga", "pilar")]
            ts, quem = [], []
            for t_ in tracos[:: max(1, len(tracos) // 6)][:6]:
                meio = tuple((t_.a[k] + t_.b[k]) / 2 for k in range(3))
                x, y = vista.pixel_do_ponto(meio)
                t = time.perf_counter()
                el = vista.clicar(int(round(x)), int(round(y)))
                cpu.append((time.perf_counter() - t) * 1000)
                app.processEvents()
                vista.desenhar_agora(completo=False)
                ts.append((time.perf_counter() - t) * 1000)
                quem.append(bool(el))
            r["clicar barra ms"] = [round(x) for x in ts]
            r["clicar barra P50 ms"] = pq(ts, 50)
            so_cpu("clicar barra CPU P50 ms")
            r["clicar achou"] = sum(quem)
        completas = [ms for g, ms in coletas if g == 2]
        r["coletas completas (nº, maior ms, soma ms)"] = [len(completas), round(max(completas, default=0)),
                                                          round(sum(completas))]
        r["coletas parciais maior ms"] = round(max((ms for g, ms in coletas if g < 2), default=0))
        print(rotulo, r, flush=True)
        gravar()
        return j

    janela = None
    for rotulo, chave in chaves:
        if janela is not None:
            janela.close()
            bombear(300)
        janela = medir_janela(rotulo, chave)
    # trocar o modelo na mesma janela (o combo «Modelo»): pórtico → grelhas → pórtico
    if quer("modelo") and janela is not None and len(chaves) > 1:
        ts = {}
        for rotulo, chave in [*chaves[1:], chaves[0], *chaves[1:]]:
            i = janela.modelo.findData(chave)
            t = time.perf_counter()
            janela.modelo.setCurrentIndex(i)
            app.processEvents()
            janela.vista.desenhar_agora()
            ts.setdefault(rotulo, []).append(round((time.perf_counter() - t) * 1000))
        R["trocar modelo ms (1ª, 2ª)"] = ts
    gravar()
    print("FIM", json.dumps(R, ensure_ascii=False)[:4000], flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
