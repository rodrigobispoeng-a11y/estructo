"""SE.10d: tempo da troca de combinação, do clique num pilar e da folga na bacia de recalques do visualizador de esforços.

medir_bacia_visualizador.py <raiz do repo> [<lado>]

Monta uma obra inventada de <lado> × <lado> pilares (padrão 10) a cada 5 m, um terço em blocos de 4 estacas e o resto em sapatas, com as cargas dadas
(sem resolver pórtico de vários pavimentos). Mede o relógio do comando e do 1º quadro. PERFIL=ligar, folga ou troca: o perfil. Rodar com xvfb-run e QT_QPA_PLATFORM=xcb."""
import copy
import os
import sys
import time

if __name__ == "__main__":
    raiz, lado = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    from PySide6.QtWidgets import QApplication
    app = QApplication([])
    from estructo.fundacoes.interacao import modelo_conjunto as mc
    from estructo.modelo import Sapata
    from estructo_ui import coleta_lixo
    from estructo_ui.janelas import visualizador_esforcos as vz
    from estructo_ui.tema.qt import aplicar_tema
    from tests.test_modelo_conjunto_se7 import resolver
    from tests.test_portico_bloco_no_unico_d1964 import _pilar
    from tests.test_portico_blocos_vizinhos_se3d import edificio, furo
    aplicar_tema(app)
    coleta_lixo.instalar(app)
    ed, projeto = edificio([furo("SP-01", 3.0, 10)])
    fund = ed.pavimentos[0]
    modelo_bloco, primeiro = fund.blocos[0], ed.pilares[0]
    cargas = []
    for k in range(lado * lado):
        x, y = 5.0 * (k % lado), 5.0 * (k // lado)
        p = primeiro if k == 0 else _pilar(ed, f"P{k + 1}", x, fund)
        p.y = y
        cargas.append(300.0 + 40.0 * (k * 7 % 11))
        if k and k % 3 == 0:
            b = copy.deepcopy(modelo_bloco)
            b.id, b.nome, b.pilares, b.origem = f"bloco{k}", f"B{k + 1}", [p.id], (x, y)
            fund.blocos.append(b)
        elif k:
            fund.sapatas.append(Sapata(f"S{k + 1}", origem=(x, y), altura=0.6, altura_borda=0.6, pilares=[p.id],
                                       contorno=[(-1, -1), (1, -1), (1, 1), (-1, 1)]))
    forcas = {"PP": [(0.0, q) for q in cargas], "Variável": [(0.0, 0.2 * q) for q in cargas]}
    resolvido = resolver(forcas)
    t = time.perf_counter()
    modelo = mc.calcular(projeto, ed, resolvido)
    print(f"{len(ed.pilares)} pilares, {len(modelo.elementos)} blocos; modelo em {time.perf_counter() - t:.1f} s", flush=True)
    j = vz.VisualizadorEsforcos(projeto, ed, "", "N", resolver=lambda *_: resolvido(projeto, ed), em_segundo_plano=False)
    mc.guardar(mc.chave(projeto, ed), modelo)
    j.resize(1500, 900)
    j.show()
    app.processEvents()
    t = time.perf_counter()
    if os.environ.get("PERFIL") == "ligar":
        import cProfile
        import pstats
        p = cProfile.Profile()
        p.runcall(j.acao_recalques.setChecked, True)
        pstats.Stats(p).sort_stats("tottime").print_stats(18)
        pstats.Stats(p).sort_stats("cumtime").print_stats(35)
        os._exit(0)
    j.acao_recalques.setChecked(True)
    print(f"ligar, com o modelo pronto: {time.perf_counter() - t:.2f} s; {j.titulo_dados.text()}", flush=True)

    def medir(nome, acoes):
        comando, quadro = [], []
        for acao in acoes:
            app.processEvents()
            t0 = time.perf_counter()
            acao()
            t1 = time.perf_counter()
            j.vista.desenhar_agora()
            comando.append(1000.0 * (t1 - t0))
            quadro.append(1000.0 * (time.perf_counter() - t1))
        c, q = sorted(comando), sorted(quadro)
        print(f"{nome}: comando {c[len(c) // 2]:.0f} ms (de {c[0]:.0f} a {c[-1]:.0f}), quadro {q[len(q) // 2]:.0f} ms", flush=True)
    n = j.combinacao_bacia.count()
    print(f"{n} combinações, {j.recalques.bacia.w.size} pontos", flush=True)
    trocas = [lambda i=i: j.combinacao_bacia.setCurrentIndex(i) for i in [*range(1, n), 0]]
    medir("combinação, 1ª vez", trocas[:-1])
    medir("combinação, de novo", trocas * 4)
    medir("clique num pilar", [lambda p=p: j.escolher(p.id) for p in ed.pilares[:12]])
    medir("folga", [lambda f=f: j.folga_recalques.setValue(f) for f in (1, 3, 5, 9, 14)])
    medir("quadro parado", [lambda: None] * 9)
    j._valores_mudaram("nenhum")
    medir("combinação, sem valores", trocas * 4)
    perfis = {"troca": trocas * 4, "folga": [lambda f=f: j.folga_recalques.setValue(f) for f in (2, 4, 6, 10, 15)]}
    if os.environ.get("PERFIL") in perfis:
        import cProfile
        import pstats
        p = cProfile.Profile()
        p.runcall(lambda: [t() for t in perfis[os.environ["PERFIL"]]])
        pstats.Stats(p).sort_stats("cumtime").print_stats(30)
    os._exit(0)
