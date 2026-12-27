"""D-3944: quanto muda o momento das lajes de uma obra do Modelo VI do pórtico espacial para a grelha isolada do pavimento.

Lê a pasta do edifício no TQS (já processado), roda o global das vigas, dimensiona as lajes de cada planta das duas formas e lista, por laje, o maior
momento positivo de cada direção e o maior negativo de cada lado (kN·m/m, de cálculo). Serve para dizer quais obras precisam ser processadas de novo.

Uso: python tools/bench/lajes_portico_x_grelha.py PASTA_TQS [SAIDA.csv]
"""
from __future__ import annotations

import csv
import os
import statistics
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools")]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def medir(pasta: str) -> list[dict]:
    import validar_obra as vo
    from estructo import execucao_global as eg
    from estructo.lajes import do_portico as ldp
    from estructo.lajes import processamento as pl
    from estructo.modelo import Criterio, Obra, Projeto
    from estructo.tqs import edificio_pasta as ep
    fv, fp = vo._fck_do_tqs(pasta)
    lido = ep.ler_pasta(pasta)
    ed, _avisos = ep.importar(lido, fv or 25.0, fck_vigas_por_planta=True)
    if fp:
        ed.fck_pilares = fp
    proj = Projeto(obra=Obra("medida"), edificios=[ed], criterios=ep.criterios_do_tqs(lido, ed))
    print(f"Modelo {ed.modelo_estrutural}")
    if not ldp.vale_no_edificio(proj, ed):
        return []
    t = time.monotonic()
    r = eg.executar(proj, ed, vo.GRUPOS_VIGAS, processos=1)
    print(f"global: {time.monotonic() - t:.0f} s; esforços das lajes guardados: {ldp.em_dia(proj, ed)}; erros: {r.erros} {r.erros_vigas}")
    linhas: list[dict] = []
    for pav in ed.pavimentos:
        if not pav.lajes or pav.id not in r.vigas:
            continue
        medidas = {}
        for modo in ("pórtico", "grelha"):
            desligar = Criterio(ldp.CRITERIO, False, "edifício", ed.id)
            if modo == "grelha":
                proj.criterios.append(desligar)
            t = time.monotonic()
            try:
                medidas[modo] = pl.processar_pavimento(proj, ed, pav.id, proc=r.vigas[pav.id])
            finally:
                if modo == "grelha":
                    proj.criterios.remove(desligar)
            print(f"{pav.nome}, {modo}: {time.monotonic() - t:.1f} s {medidas[modo].avisos[:2]}")
        for ident, novo in medidas["pórtico"].lajes.items():
            antigo = medidas["grelha"].lajes[ident]
            if novo.erro != antigo.erro:
                print(f"  {pav.nome} {novo.nome}: {antigo.erro} -> {novo.erro}")
            if novo.momentos is None or antigo.momentos is None:
                continue
            for sinal, a, b in (("+", antigo.momentos.positivo, novo.momentos.positivo), ("-", antigo.momentos.negativo, novo.momentos.negativo)):
                linhas += [{"planta": pav.nome, "laje": novo.nome, "sinal": sinal, "onde": k, "grelha": round(float(a.get(k, 0.0)), 2),
                            "portico": round(float(b.get(k, 0.0)), 2)} for k in b]
            for modo, lp in (("grelha", antigo), ("portico", novo)):
                for f in lp.faixas_pilar:
                    chave = {"planta": pav.nome, "laje": lp.nome, "sinal": "pilar", "onde": f"{f.pilar}:{f.direcao}"}
                    linha = next((x for x in linhas if all(x[k] == v for k, v in chave.items())), None)
                    if linha is None:
                        linha = {**chave, "grelha": 0.0, "portico": 0.0}
                        linhas.append(linha)
                    linha[modo] = max(linha[modo], round(float(f.camada.md), 2))
    return linhas


def main(argv: list[str]) -> int:
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    linhas = medir(argv[1])
    for sinal in ("+", "-", "pilar"):
        razoes = [x["portico"] / x["grelha"] for x in linhas if x["sinal"] == sinal and x["grelha"] > 5.0]
        if razoes:
            print(f"{sinal}: {len(razoes)} valores, pórtico/grelha mediana {statistics.median(razoes):.2f}, de {min(razoes):.2f} a {max(razoes):.2f}; "
                  f"{sum(q > 1.05 for q in razoes)} acima de 5 % a mais")
    if len(argv) > 2:
        with open(argv[2], "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, ["planta", "laje", "sinal", "onde", "grelha", "portico"], delimiter=";")
            w.writeheader()
            w.writerows(linhas)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
