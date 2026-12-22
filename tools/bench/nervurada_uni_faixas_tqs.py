"""Nervurada unidirecional × TQS (VI.11e3e3, D-2552): As necessário de cada nervura e de cada faixa maciça das pontas do
Estructo ao lado das faixas positivas do TQS (FAP), pela posição. Monta o projeto como o `tools/validar_obra.py`, só
com os passos das vigas (a grelha), e dimensiona as lajes da planta. O CSV é o `faixas.csv` do leitor do PLACAR3
(separado por vírgula ou ponto e vírgula).

Uso: python tools/bench/nervurada_uni_faixas_tqs.py <pasta TQS> <faixas.csv> <planta>
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main(argv=None) -> int:
    pasta, faixas, planta = (argv or sys.argv[1:])[:3]
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    import validar_obra as vo
    from estructo import execucao_global as eg
    from estructo.lajes import processamento as pl
    from estructo.modelo import Obra, Projeto
    from estructo.tqs import edificio_pasta as ep

    fck_v, fck_p = vo._fck_do_tqs(pasta)
    lido = ep.ler_pasta(pasta)
    ed, _a = ep.importar(lido, fck_v or 25.0, semente_ids=f"VI.10:{Path(pasta).name}", fck_vigas_por_planta=True)
    if fck_p:
        ed.fck_pilares = fck_p
    proj = Projeto(obra=Obra("diagnóstico", autores=["Eng. Rodrigo"]), edificios=[ed],
                   criterios=ep.criterios_do_tqs(lido, ed))
    r = eg.executar(proj, ed, vo.GRUPOS_VIGAS, processos=1)
    pav = vo._pavimento(ed, planta)
    proc = pl.processar_pavimento(proj, ed, pav.id, proc=r.vigas[pav.id])
    texto = Path(faixas).read_text(encoding="utf-8")
    linhas = [q for q in csv.DictReader(texto.splitlines(), delimiter=";" if ";" in texto.splitlines()[0] else ",")
              if q["planta"] == planta and q["sinal"] == "+"]
    difs = []
    print("laje dir coord  b(cm)  Md Estructo × TQS (kN·m)   As nec. Estructo × TQS (cm²)   dif.")
    for lp in sorted(proc.lajes.values(), key=lambda x: x.nome):
        if lp.nervurada is None or not lp.nervurada.unidirecional:
            print(lp.nome, lp.erro or "não é nervurada unidirecional")
            continue
        for d in lp.nervurada.ordem:
            for n in lp.nervurada.nervuras[d]:
                t = next((q for q in linhas if q["lajes"] == lp.nome and q["dir"] == d.upper()
                          and abs(float(q["y_meio" if d == "x" else "x_meio"]) / 100 - n.coord) < 0.02), None)
                if t is None:
                    print(f"{lp.nome} {d} {n.coord:.3f} sem faixa no TQS")
                    continue
                md = 1.4 * float(t["Mk"]) * float(t["b"]) / 100 * 9.80665
                as_t = float(t["As_gravado"])
                difs.append(100 * (n.as_necessaria / as_t - 1))
                print(f"{lp.nome:4} {d} {n.coord:7.3f} {float(t['b']):5.1f} {n.md:8.3f} {md:8.3f} "
                      f"{n.as_necessaria:8.4f} {as_t:8.4f} {difs[-1]:+6.2f} %")
    if difs:
        print(f"{len(difs)} faixas; diferença de {min(difs):+.2f} a {max(difs):+.2f} %")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
