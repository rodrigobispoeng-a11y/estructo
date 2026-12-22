"""«Gerar detalhamento» pela janela, sem renderizar as perspectivas, com o tempo e a CPU do processo principal.

    medir_gerar_detalhamento.py <raiz> <obra.estr> <saida.estr>

GLOBAL=1 só roda o global e grava a obra processada em <saida>, para as medidas seguintes. CRONOS=mod:func,... cronometra
funções; PYSPY=<arquivo> grava o perfil. A impressão do código fica fixa (`ESTRUCTO_RAIZ_MEDIDA` leva a raiz aos processos
filhos): a memória das grelhas vale entre duas versões do código, o que só serve para comparar o tempo delas."""
import os
import subprocess
import sys
import time

if __name__ == "__main__":
    os.environ["ESTRUCTO_RAIZ_MEDIDA"] = os.path.abspath(sys.argv[1])
sys.path.insert(0, os.environ["ESTRUCTO_RAIZ_MEDIDA"])
from estructo.pilares import memoria_lances  # noqa: E402

memoria_lances._IMPRESSAO = b"medida-g"

if __name__ == "__main__":
    raiz, obra, saida = sys.argv[1:4]
    os.chdir(raiz)
    import multiprocessing
    multiprocessing.set_start_method("spawn", force=True)
    from estructo.desenho import etapas_detalhamento, gerar_folhas
    from estructo.modelo import arquivo
    from estructo.processamento import GRUPOS
    from estructo_ui.janelas import gerar_detalhamento
    from tools import emitir_obra

    etapas_detalhamento.renderizar_perspectivas = lambda *a, **k: 0
    tempos = {}

    def cronometrar(obj, nome):
        original = getattr(obj, nome)

        def medida(*a, **k):
            t = time.perf_counter()
            try:
                return original(*a, **k)
            finally:
                tempos.setdefault(nome, []).append(round(time.perf_counter() - t, 2))
        setattr(obj, nome, medida)

    cronos = None
    if os.environ.get("CRONOS"):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import cronos
        cronos.instalar([tuple(x.split(":")) for x in os.environ["CRONOS"].split(",")])
    cronometrar(etapas_detalhamento, "protensao")
    cronometrar(gerar_folhas, "gerar")
    projeto = arquivo.abrir(obra)
    edificio = projeto.edificios[0]
    janela = emitir_obra.janela_sem_dialogos(projeto, edificio)
    if os.environ.get("GLOBAL"):
        t = time.perf_counter()
        janela.processar_global(tuple(g[0] for g in GRUPOS), edificio=edificio, detalhar=True)
        print("global", round(time.perf_counter() - t, 1), flush=True)
        arquivo.salvar(projeto, saida)
        os._exit(0)
    for nome in ("encomendar_textos_lajes", "otimizar_textos_lajes", "_etapa_protensao", "_executar_dominio"):
        cronometrar(janela, nome)
    gerar_detalhamento.JanelaGerarDetalhamento.exec = \
        lambda self: [c.setChecked(True) for c in self.caixas.values()] or True
    perfil = None
    if os.environ.get("PYSPY"):
        perfil = subprocess.Popen([os.path.join(os.path.dirname(sys.executable), "py-spy"), "record", "-f", "raw", "-r",
                                   "200", "-o", os.environ["PYSPY"], "-p", str(os.getpid())])
        time.sleep(2)
    t, cpu = time.perf_counter(), time.process_time()
    janela.gerar_detalhamento()
    t, cpu = time.perf_counter() - t, time.process_time() - cpu
    if perfil:
        perfil.send_signal(2)
        perfil.wait()
    print(f"gerar {t:.2f} s, CPU do principal {cpu:.2f} s", tempos, flush=True)
    if cronos:
        print(cronos.relatorio().replace("; ", "\n"))
    arquivo.salvar(projeto, saida)
    os._exit(0)
