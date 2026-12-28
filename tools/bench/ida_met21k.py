"""MET.21k: grava o ida.json das rodadas da sapata sob pilar em U e da carga menor no pórtico do TQS.

    python tools/bench/ida_met21k.py <pasta>
    (no Python do TQS) python tools/tqs_ponte/montar_no_tqs.py <pasta>/<caso>/ida.json --tudo --nome <edifício>

u-sapatas: o edifício da MET.21j (pilares U 12" × 30,80 a 0, 90, 180 e 270 graus) com sapata sob P1, P2 e P3 (a do P3 a 180°) e bloco de 2 estacas sob o P4.
andares: o da MET.21d (dois andares com laje), para medir a carga de cada caso no pórtico contra a das plantas.
sem-laje: o mesmo, sem a laje; so-laje: o mesmo, sem a carga por metro das vigas. Rodada de 25/12/2026: EST-MET-22 a 25 (D-3432 e D-3433).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from estructo.aplicacao import catalogo as cat
from estructo.modelo import Obra, Projeto, validar
from estructo.modelo import comandos as cm
from estructo.tqs import ida
from tools.bench.ida_met21d import edificio


def u_sapatas():
    from tools.bench.ida_met21j import com_u              # o roteiro da MET.21j (#2435)
    e = com_u()
    fund = e.pavimentos[0]
    for p in e.pilares[:3]:
        cm.aplicar(e, cat.criar_sapata(e, fund.id, [p.id], b=140.0, l=160.0))
    cm.aplicar(e, cat.criar_bloco(e, fund.id, [e.pilares[3].id], 2))
    return e


def andares(laje=True, cargas=True):
    e = edificio("MET21K andares", 2)
    if not laje:
        e.pavimentos[1].lajes.clear()
    if not cargas:
        for pav in e.pavimentos:
            for v in pav.vigas:
                v.cargas.clear()
    e.barras_metalicas.clear()
    return e


if __name__ == "__main__":
    casos = {"u-sapatas": u_sapatas(), "andares": andares(), "sem-laje": andares(laje=False), "so-laje": andares(cargas=False)}
    for nome, e in casos.items():
        projeto = Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[e])
        for problema in validar(projeto):
            if problema.severidade == "ERRO":
                print(nome, problema)
        pasta = Path(sys.argv[1]) / nome
        pasta.mkdir(parents=True, exist_ok=True)
        dados = ida.gravar(e, pasta / "ida.json", projeto)
        print(pasta / "ida.json", *dados["avisos"], sep="\n  ")
