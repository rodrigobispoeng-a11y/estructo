"""VI.10e7: tempo do último clique do comando «Rampa» na janela, ao lado do de uma laje plana no mesmo lugar.

Uso: medir_rampa_vi10e7.py <raiz> <obra.estr> [laje] [repetições] [perfil]
Relança uma rampa da obra (a laje dada, ou a primeira inclinada) no lugar dela: apaga a original e mede, alternando,
`comando` (o clique até a chamada voltar) e `quadro` (até a tela repintar). Não grava a obra. `perfil`: cProfile do último.
Obra importada antes do VI.10e2 traz a laje plana: ela vale, com DESNIVEIS=pé,topo (m) e o primeiro lado como pé."""
import os
import sys
import time
from statistics import median

RAIZ, ARQ = sys.argv[1:3]
NOME = sys.argv[3] if len(sys.argv) > 3 else ""
N = int(sys.argv[4]) if len(sys.argv) > 4 else 9
PERFIL = "perfil" in sys.argv
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
sys.stdout.reconfigure(encoding="utf-8")

from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from estructo.modelo import arquivo, arquivo_provisorio, comandos as cmd  # noqa: E402
from estructo.modelo.niveis import NivelVinculado as Nivel  # noqa: E402
from estructo_ui import coleta_lixo, prioridade_tela  # noqa: E402
from estructo_ui.janela_principal import JanelaPrincipal  # noqa: E402
from estructo_ui.janelas.lancamento_rampa import DadosRampa  # noqa: E402
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402

aplicar_tema(app, "claro")
coleta_lixo.instalar(app)
prioridade_tela.instalar()

with open(ARQ, "rb") as fluxo:
    abrir = arquivo.abrir if fluxo.read(15) == b"SQLite format 3" else arquivo_provisorio.abrir
projeto = abrir(ARQ)
projeto = projeto[0] if isinstance(projeto, tuple) else projeto
ed = projeto.edificios[0]


def girar(segundos: float) -> None:
    fim = time.perf_counter() + segundos
    while time.perf_counter() < fim:
        app.processEvents()
        time.sleep(0.001)


j = JanelaPrincipal()
j.resize(1600, 900)
j.show()
j.definir_projeto(projeto)
j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
j.abrir_editor(j.vista_principal.alvo)
girar(1.0)
pav, laje = next((p, x) for p in ed.pavimentos for x in p.lajes if (x.nome == NOME if NOME else x.rampa))
j._ir_para_pavimento(pav.id)
girar(3.0)
planta = j.abas_centrais.currentWidget().plantas["Planta"]
planta.enquadrar()
girar(1.0)

pontos = [tuple(q) for q in laje.contorno]
if laje.rampa:
    pe, topo = max(laje.rampa), min(laje.rampa)
    no_pe = [abs(d - pe) < 1e-3 for d in laje.rampa]
    i0 = next(i for i in range(len(pontos)) if no_pe[i] and no_pe[(i + 1) % len(pontos)])
    pontos = pontos[i0:] + pontos[:i0]
else:
    pe, topo = (float(x) for x in os.environ["DESNIVEIS"].split(","))
print(f"{pav.nome} {laje.nome}: {len(pav.lajes)} lajes, {len(pav.vigas)} vigas, {len(ed.pavimentos)} pavimentos, "
      f"desníveis {pe:.2f} e {topo:.2f} m; 3D à vista: {sum(v.isVisible() for v in j._vistas_3d())}", flush=True)
j._executar_dominio(cmd.apagar(ed, [laje.id]))
girar(1.0)


vez = 0


def lancar(rampa: bool, perfil=None) -> tuple[float, float]:
    """Cada vez 1 mm ao lado da anterior: as guardadas por geometria não respondem pela peça nova."""
    global vez
    vez += 1
    lugar = [(x + 0.001 * vez, y) for x, y in pontos]
    if rampa:
        j.comecar_rampa(DadosRampa(Nivel(pav.id, pe), Nivel(pav.id, topo), "Poligonal", laje.espessura))
        girar(0.2)
        for q in lugar:
            planta.ponto_escolhido(q)
            girar(0.05)
    girar(0.5)
    antes = len(pav.lajes)
    if perfil:
        perfil.enable()
    t0 = time.perf_counter()
    if rampa:
        planta.botao_direito(None)
    else:
        from estructo.modelo import elementos as el
        j._executar_dominio(cmd.criar(ed, el.Laje("LX", contorno=[tuple(q) for q in lugar], espessura=laje.espessura), pav.id))
    t1 = time.perf_counter()
    if perfil:
        perfil.disable()
    app.processEvents()
    t2 = time.perf_counter()
    assert len(pav.lajes) == antes + 1, "a laje não entrou: " + j.statusBar().currentMessage()
    girar(1.0)
    j.pilha_desfazer.undo()
    girar(1.0)
    return 1000 * (t1 - t0), 1000 * (t2 - t0)


tempos: dict[bool, list] = {True: [], False: []}
lancar(True)            # a primeira aquece as guardadas
for _ in range(N):
    for rampa in (True, False):
        tempos[rampa].append(lancar(rampa))
for rampa, nome in ((True, "rampa"), (False, "laje plana")):
    comando, quadro = zip(*tempos[rampa])
    print(f"{nome}: comando P50 {median(comando):.0f} máx {max(comando):.0f} ms; quadro P50 {median(quadro):.0f} "
          f"máx {max(quadro):.0f} ms; amostras {[round(x) for x in comando]}", flush=True)
if PERFIL:
    import cProfile
    import pstats
    pr = cProfile.Profile()
    lancar(True, pr)
    pstats.Stats(pr).sort_stats("cumtime").print_stats(60)
sys.stdout.flush()
os._exit(0)     # sem a pergunta de salvar
