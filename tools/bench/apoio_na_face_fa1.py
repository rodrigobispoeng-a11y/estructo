"""FA.1 (17/12/2026): quanto a viga apoiada na face muda os painéis e quanto custa. Para cada planta da obra: ligações
pela face achadas, painéis e vazios sem e com elas, e o tempo de `ligacoes_pela_face` (melhor de 5).
Uso: `python tools/bench/apoio_na_face_fa1.py <raiz> <obra.estr> [...]`."""
import sys
import time

RAIZ = sys.argv[1]
sys.path.insert(0, RAIZ)

from estructo import planta as pl                                       # noqa: E402
from estructo.modelo import arquivo                                     # noqa: E402


def main():
    for arq in sys.argv[2:]:
        ed = arquivo.abrir(arq).edificios[0]
        print(arq)
        for pav in ed.pavimentos:
            fig = pl.figuras_da_planta(ed, pav.id)
            lin = [f for f in pl.figuras_ativas(fig, ("Viga", "Bordo")) if len(f.eixo) > 1]
            eixos = [f.eixo for f in lin]
            pil = [tuple(f.contornos[0]) for f in pl.figuras_ativas(fig, ("Pilar",)) if f.contornos]
            fx = [(k, tuple(c)) for k, f in enumerate(lin) if f.tipo == "Viga" for c in f.contornos if len(c) >= 3]
            melhor = 1e9
            for _ in range(5):
                t0 = time.perf_counter()
                lig = pl.ligacoes_pela_face(eixos, pil, fx)
                melhor = min(melhor, time.perf_counter() - t0)
            antes, depois = len(pl.paineis(eixos)), len(pl.paineis(eixos + [list(s) for s in lig]))
            print(f"  {pav.nome:24s} vigas {len(lin):4d} pilares {len(pil):4d} ligações {len(lig):3d} "
                  f"painéis {antes:3d} → {depois:3d} vazios {len(pl.vazios(fig)):3d}  {melhor * 1e3:6.1f} ms")


if __name__ == "__main__":
    main()
