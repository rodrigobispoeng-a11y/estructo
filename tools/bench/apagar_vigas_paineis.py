"""Diagnóstico: a planta continua desenhável depois de mover pilares e apagar/mover vigas (15/12/2026).

Faz, sem tela, a sequência da validação do IU.F105 nos 3 pavimentos com mais vigas e lajes de cada obra: move alguns
pilares, apaga uma viga de cada quatro (com `propagar` e `ajustar_lajes`, como o programa), desfaz e move a viga.
Depois de cada comando confere que todo painel (`planta.paineis`) e todo contorno de laje triangulam e que
`planta.vazios` não quebra. Uso: `python tools/bench/apagar_vigas_paineis.py <raiz> <obra.estr> [...]`."""
import os
import sys

RAIZ = sys.argv[1]
sys.path.insert(0, RAIZ)

from estructo import planta as pl                                       # noqa: E402
from estructo.geometria.triangulacao import triangular                  # noqa: E402
from estructo.modelo import arquivo, comandos as cm                     # noqa: E402
from estructo.modelo.contorno_lajes import ajustar_lajes                # noqa: E402


def _conferir(ed, pav_id, rotulo, falhas):
    fig = pl.figuras_da_planta(ed, pav_id)
    eixos = [f.eixo for f in fig if f.camada == "ativo" and f.tipo in ("Viga", "Bordo") and len(f.eixo) > 1]
    lajes = [f.contornos[0] for f in fig if f.camada == "ativo" and f.tipo == "Laje" and f.contornos]
    for nome, contornos in (("painel", pl.paineis(eixos)), ("laje", lajes)):
        for c in contornos:
            try:
                triangular(list(c))
            except ValueError:
                falhas.append((rotulo, nome, len(c)))
    try:
        pl.vazios(fig)
    except Exception as e:  # noqa: BLE001 (diagnóstico: registrar qualquer quebra)
        falhas.append((rotulo, "vazios", repr(e)))


def main():
    total = 0
    falhas: list = []
    for arq in sys.argv[2:]:
        pr = arquivo.abrir(arq)
        ed = pr.edificios[0]
        for pav in sorted(ed.pavimentos, key=lambda p: -(len(p.vigas) + len(p.lajes)))[:3]:
            h = cm.Historico(pr)
            ativos = {f.elemento_id for f in pl.figuras_da_planta(ed, pav.id) if f.camada == "ativo"}
            pil = [p for p in ed.pilares if p.id in ativos]
            passos = [("mover pilar", lambda p=p: h.executar(ajustar_lajes(ed, cm.mover(ed, [p.id], 0.05, 0.0))))
                      for p in pil[::max(1, len(pil) // 4)]]
            for vg in pav.vigas[1::max(1, len(pav.vigas) // 4)]:
                passos += [
                    (f"apagar {vg.nome}", lambda vg=vg: h.executar(ajustar_lajes(ed, cm.apagar(ed, [vg.id], propagar=True)))),
                    ("desfazer", h.desfazer),
                    (f"mover {vg.nome}", lambda vg=vg: h.executar(ajustar_lajes(ed, cm.mover(ed, [vg.id], 0.03, 0.0)))),
                ]
            for nome, passo in passos:
                try:
                    passo()
                except cm.ComandoRecusado:
                    continue
                total += 1
                _conferir(ed, pav.id, f"{os.path.basename(arq)} {pav.nome} {nome}", falhas)
    for f in falhas:
        print("FALHA", *f)
    print("comandos", total, "falhas", len(falhas))
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
