"""Diagnóstico das lajes × TQS (VI.11e3c): camada a camada (Md, d, As) do Estructo numa planta, ao lado das faixas
FAP/FAN do TQS (Mk, d, As) do CSV do leitor do PLACAR3. Monta o projeto como o `tools/validar_obra.py` (mesmos
critérios do TQS, mesma semente), só com os passos das vigas (a grelha), e dimensiona as lajes da planta.

Uso: python tools/bench/camadas_lajes_tqs.py <pasta TQS> <faixas.csv> <planta> [--criterio NOME=VALOR ...]
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("faixas")
    ap.add_argument("planta")
    ap.add_argument("--criterio", action="append", default=[])
    a = ap.parse_args(argv)
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    import validar_obra as vo
    from estructo import criterios as cr
    from estructo import execucao_global as eg
    from estructo.lajes import processamento as pl
    from estructo.modelo import Criterio, Obra, Projeto
    from estructo.tqs import edificio_pasta as ep

    fck_v, fck_p = vo._fck_do_tqs(a.pasta)
    lido = ep.ler_pasta(a.pasta)
    edificio, _av = ep.importar(lido, fck_v or 25.0, semente_ids=f"VI.10:{Path(a.pasta).name}",
                                fck_vigas_por_planta=True)
    if fck_p:
        edificio.fck_pilares = fck_p
    projeto = Projeto(obra=Obra("diagnóstico", autores=["Eng. Rodrigo"]), edificios=[edificio],
                      criterios=ep.criterios_do_tqs(lido, edificio))
    for k, v in (c.split("=", 1) for c in a.criterio):
        d = cr.POR_CHAVE[k]
        projeto.criterios = [c for c in projeto.criterios if c.chave != k]
        projeto.criterios.append(Criterio(k, bool(float(v)) if d.tipo == "sim/não" else float(v), "edifício",
                                          edificio.id))
    r = eg.executar(projeto, edificio, vo.GRUPOS_VIGAS, processos=1)
    pav = vo._pavimento(edificio, a.planta)
    proc = pl.processar_pavimento(projeto, edificio, pav.id, proc=r.vigas[pav.id])
    print("== Estructo: laje papel lado dir face Md(kN·m/m) d(cm) As_calc As_min ø")
    for lp in sorted(proc.lajes.values(), key=lambda x: x.nome):
        dim = getattr(lp, "dimensionamento", None)
        if dim is None:
            continue
        for c in dim.camadas:
            print(f"{lp.nome:6} {c.papel:26} {c.lado:3} {c.direcao} {c.face:9} {c.md:7.3f} {c.d * 100:6.3f} "
                  f"{c.as_calc:6.3f} {c.as_min:6.3f} {c.bitola:g} c/{c.espacamento * 100:.1f} = {c.as_efetiva:.3f}")
    print("== Estructo: agrupamento dos positivos (Md kN·m/m): laje dir Mmáx média M̄ Mlim zona(b) demais(b)")
    for lp in sorted(proc.lajes.values(), key=lambda x: x.nome):
        mom = getattr(lp, "momentos", None)
        for d, g in sorted((getattr(mom, "agrupamentos", None) or {}).items()):
            print(f"{lp.nome:6} {d} {g.m_max:7.3f} {g.media:7.3f} {g.m_barra_media:7.3f} {g.m_lim:7.3f} "
                  f"{len(g.zona_max)}({sum(f.largura for f in g.zona_max):.2f}) "
                  f"{len(g.demais)}({sum(f.largura for f in g.demais):.2f})  "
                  + " ".join(f"{f.coord:.2f}:{f.m:.2f}/{f.largura:.3f}" for f in g.faixas))
            for t0, t1, md in g.divisoes:
                print(f"       faixa {t0:.3f} a {t1:.3f}: Md {md:.3f}")
    from estructo.lajes import dimensionamento as dm
    from estructo.lajes import furos as fu
    print("== Estructo: reforço dos furos: posições e déficit do pico (cm², por direção e lado; D-1142)")
    for lp in sorted(proc.lajes.values(), key=lambda x: x.nome):
        for furo in getattr(getattr(lp, "painel", None), "furos", None) or ():
            if getattr(lp, "momentos", None) is None or lp.dimensionamento is None:
                continue
            falta = fu.deficit(lp.momentos, lp.dimensionamento, furo)
            print(f"{lp.nome:6} furo {tuple(round(v, 3) for v in furo)}  "
                  + "; ".join(f"{k[0]} {k[1]} {k[2]:+.0f}: {v:.2f}" for k, v in falta.items()))
            for p in lp.armacao.posicoes:
                for f in p.faixas:
                    if getattr(f, "do_furo", False):
                        print(f"   {p.papel}: {p.face} {p.direcao} {f.quantidade} ø{p.bitola:g} = "
                              f"{f.quantidade * dm.area_barra(p.bitola):.2f} cm²  {[tuple(round(v, 2) for v in q) for q in f.eixo]}")
    print("== TQS: laje sinal dir Mk(kN·m/m) Md d(cm) As")
    with open(a.faixas, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f, delimiter=";"):
            if row["planta"] == a.planta and row["tipo"] == "macica":
                mk = float(row["Mk"]) * 9.80665
                print(f"{row['lajes']:8} {row['sinal']} {row['dir']} {mk:7.3f} {mk * float(row['gama']):7.3f} "
                      f"{float(row['d']):6.3f} {float(row['As_cm2_m']):6.3f}  ({row['x_meio']}, {row['y_meio']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
