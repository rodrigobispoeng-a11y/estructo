"""O `global_assinatura.py` com um número fixo de processos de trabalho (RR.25, 15/12/2026), para simular na nuvem
(4 processadores) uma máquina com processador sobrando, como o notebook: `PROCESSOS=2` (padrão 2). `CEDO=0` desliga
o pórtico começado junto com as grelhas (`execucao_global._portico_cedo`), para o antes × depois.

    CEDO=0|1 PROCESSOS=2 PYTHONHASHSEED=0 python tools/bench/global_processos.py <raiz> <obra.estr> <saída>
"""
import os, sys, runpy
if __name__ == "__main__":
    raiz = sys.argv[1]
    sys.path.insert(0, raiz)
    from estructo import execucao_global as eg
    eg.processos_disponiveis = lambda fixo=0: int(os.environ.get("PROCESSOS", "2"))
    if os.environ.get("CEDO") == "0":
        eg._portico_cedo = lambda p: False
    sys.argv = [os.path.join(raiz, "tools/bench/global_assinatura.py")] + sys.argv[1:]
    runpy.run_path(sys.argv[0], run_name="__main__")
