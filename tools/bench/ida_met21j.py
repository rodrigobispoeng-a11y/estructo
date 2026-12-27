"""MET.21j: grava o ida.json do edifício de aço com perfis U, para a rodada da ponte com o TQS (D-3361).

    python tools/bench/ida_met21j.py <pasta>
    (no Python do TQS) python tools/tqs_ponte/montar_no_tqs.py <pasta>/perfis-u/ida.json --tudo --nome EST-MET-15

4 pilares U 12" × 30,80 a 0, 90, 180 e 270 graus e 4 vigas U 10" × 22,77 com 0,5 tf/m, 6 × 4 m, 4 m de altura.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from estructo.modelo import Obra, Projeto, validar
from estructo.modelo import elementos as el
from estructo.tqs import ida
from tools.bench.ida_met21d import edificio

PILAR, VIGA = 'U 12" × 30,80', 'U 10" × 22,77'


def com_u():
    e = edificio("MET21J perfis U", 1)
    for k, p in enumerate(e.pilares):
        p.angulo = k * math.pi / 2
        for lance in p.lances:
            lance.perfil = PILAR
            el.sincronizar_perfil(lance)
    for v in e.pavimentos[-1].vigas:
        v.perfil = VIGA
        el.sincronizar_perfil(v)
    return e


if __name__ == "__main__":
    e = com_u()
    projeto = Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[e])
    for problema in validar(projeto):
        if problema.severidade == "ERRO":
            print(problema)
    pasta = Path(sys.argv[1]) / "perfis-u"
    pasta.mkdir(parents=True, exist_ok=True)
    dados = ida.gravar(e, pasta / "ida.json", projeto)
    print(pasta / "ida.json", *dados["avisos"], sep="\n  ")
