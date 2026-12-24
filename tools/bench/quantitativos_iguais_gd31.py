"""GD.31 (24/12/2026): os quantitativos das plantas de fôrmas com o recorte só do pavimento × com o do edifício inteiro
(a conta de antes), peça a peça, por pavimento e por elemento, e o tempo de cada um. Tem de dizer «iguais» em cada obra.
Uso: python tools/bench/quantitativos_iguais_gd31.py <obra.estr> [...]"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from estructo.desenho import quantitativos_planta as qp  # noqa: E402
from estructo.geometria.encontros import recortar_encontros  # noqa: E402
from estructo.geometria.solidos import solidos_do_edificio  # noqa: E402
from estructo.modelo import arquivo  # noqa: E402


def conferir(ed) -> tuple[bool, float, float]:
    do_pavimento = qp._recortados
    t = time.perf_counter()
    agora = qp.quantitativos_do_edificio(ed), qp.quantitativos_por_elemento(ed)
    t_agora = time.perf_counter() - t
    t = time.perf_counter()
    todos = [p for lista in solidos_do_edificio(ed).values() for p in lista]
    inteiro = [p for lista in recortar_encontros(todos).values() for p in lista
               if p.tipo in qp.GRUPO_DO_TIPO and p.ocorrencia == 1]
    qp._recortados = lambda _e, pid, _solidos=None: [p for p in inteiro if p.pavimento_id == pid]
    try:
        antes = qp.quantitativos_do_edificio(ed), qp.quantitativos_por_elemento(ed)
    finally:
        qp._recortados = do_pavimento
    t_antes = time.perf_counter() - t
    pecas = all(do_pavimento(ed, p.id) == [q for q in inteiro if q.pavimento_id == p.id] for p in ed.pavimentos)
    return pecas and antes == agora, t_antes, t_agora


if __name__ == "__main__":
    for caminho in sys.argv[1:]:
        for ed in arquivo.abrir(caminho).edificios:
            igual, antes, agora = conferir(ed)
            print(f"{os.path.basename(caminho)}: {len(ed.pavimentos)} pavimentos, "
                  f"{'iguais' if igual else 'DIFERENTES'}, {antes:.2f} s → {agora:.2f} s", flush=True)
