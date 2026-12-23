"""Nervurada unidirecional × TQS (VI.11e3g, D-2555): negativo de cada nervura e de cada faixa maciça das pontas do Estructo
ao lado das faixas negativas do TQS (FAN), pela posição: Md no apoio (kN·m) e As necessário por barra da grelha (cm²).
O As do Estructo sai do Md da própria nervura no retângulo b × h com o d do TQS e da mínima refeita com a seção do
Estructo (a da camada é conferida em `tests/test_laje_nervurada_uni_d2552.py`). Mesma montagem e mesmo CSV do `nervurada_uni_faixas_tqs.py`.

Uso: python tools/bench/nervurada_uni_negativos_tqs.py <pasta TQS> <faixas.csv> <planta>
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
TF = 9.80665


def main(argv=None) -> int:
    pasta, faixas, planta = (argv or sys.argv[1:])[:3]
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    import validar_obra as vo
    from estructo import execucao_global as eg
    from estructo.lajes import dimensionamento as dm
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
              if q["planta"] == planta and q["sinal"] == "-"]
    par = pl.parametros(proj, ed, pav)
    pior_m, difs = 0.0, []
    print("laje lado coord   b(cm)  Md Estructo × TQS (kN·m)   As nec. Estructo × TQS (cm²)   dif.")
    for lp in sorted(proc.lajes.values(), key=lambda x: x.nome):
        nd = lp.nervurada
        if nd is None or not nd.unidirecional:
            print(lp.nome, lp.erro or "não é nervurada unidirecional")
            continue
        for lado, fs in sorted(lp.momentos.faixas.items()):
            if lado not in lp.painel.apoios:
                continue
            d = lado[0]
            sec = nd.secoes.get(d)
            for f in sorted(fs, key=lambda q: q.coord):
                t = [q for q in linhas if q["dir"] == d.upper()
                     and abs(float(q["y_meio" if d == "x" else "x_meio"]) / 100 - f.coord) < 0.02
                     and abs(float(q["x_meio" if d == "x" else "y_meio"]) / 100 - getattr(lp.painel, lado)) < 0.55]
                if not t:
                    print(f"{lp.nome} {lado} {f.coord:.3f} sem faixa no TQS (Md {f.m * f.largura:.3f})")
                    continue
                b_t = float(t[0]["b"]) / 100
                md, md_t = f.m * f.largura, 1.4 * abs(float(t[0]["Mk"])) * b_t * TF
                h, b = lp.painel.h, sec.bw if sec else b_t
                rho = dm.rho_min_tabela(par.fck) * 1e4
                as_min = rho * (b * h if sec is None or sec.minima_alma else sec.area_por_metro * sec.intereixo)
                as_e = max(b * dm.as_flexao(md / b, h, float(t[0]["d"]) / 100, par.fck_flexao, par.fyk_flexao), as_min)
                as_t = float(t[0]["As_gravado"])
                pior_m = max(pior_m, abs(md - md_t))
                difs.append(100 * (as_e / as_t - 1))
                print(f"{lp.nome:4} {lado} {f.coord:7.3f} {b * 100:5.1f} {md:8.3f} {md_t:8.3f} {as_e:8.4f} {as_t:8.4f} "
                      f"{difs[-1]:+6.2f} %")
    if difs:
        print(f"{len(difs)} faixas; maior diferença de Md {pior_m:.3f} kN·m; As de {min(difs):+.2f} a {max(difs):+.2f} %")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
