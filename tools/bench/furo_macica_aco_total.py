"""VI.11e3u: aço positivo da maciça com furo, malha adotada + reforço do furo, contra Σ As·largura das faixas do FAP.

Uso: python tools/bench/furo_macica_aco_total.py <pasta do edifício TQS> <pavimento>
A soma é a do corte que passa pelo furo, por lado dele (cm²). Só leitura; nada do TQS vai para o repositório.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def main(pasta: str, nome: str) -> None:
    from PySide6.QtWidgets import QApplication
    _app = QApplication([])
    from estructo.lajes import dimensionamento as dm
    from estructo.lajes import furos as fu
    from estructo.lajes import processamento as pl
    from tools.bench.diag_grelha_regiao import _projeto
    from tools.bench.faixas_nervuras_tqs import registros

    fap = registros(next(Path(pasta, nome).glob("*.FAP")).read_bytes())
    projeto, ed = _projeto(pasta, {})
    pav = next(p for p in ed.pavimentos if p.nome == nome)
    r = pl.processar_pavimento(projeto, ed, pav.id)
    for lp in sorted(r.lajes.values(), key=lambda x: x.nome):
        pa = lp.painel
        if lp.erro or pa is None or not pa.furos:
            continue
        for furo in pa.furos:
            extra = fu.deficit(lp.momentos, lp.dimensionamento, furo)
            print(f"{lp.nome} furo {tuple(round(c, 2) for c in furo)}")
            for cam in lp.dimensionamento.camadas:
                if cam.face != dm.INFERIOR:
                    continue
                d = cam.direcao
                k = 1 if d == "x" else 0
                f0, f1 = pa.faces("y" if d == "x" else "x")
                as_ef = dm.area_barra(cam.bitola) / cam.espacamento
                exig = max(cam.as_calc, cam.as_min)
                for sinal, larg in ((-1.0, furo[k] - f0), (1.0, f1 - furo[k + 2])):
                    if larg < 0.05:
                        continue
                    borda = furo[k] if sinal < 0 else furo[k + 2]
                    tqs = 0.0
                    for q in fap:
                        if q["laje"] != int(lp.nome.strip("L")) or q["as_"] <= 0 or (q["ang"] == 0) != (d == "x"):
                            continue
                        c = (q["y"] if d == "x" else q["x"]) / 100.0
                        if (c - borda) * sinal > 0 and q["comp"] > 300:
                            tqs += q["as_"] * q["larg"] / 100.0
                    mais = extra.get((dm.INFERIOR, d, sinal), 0.0)
                    print(f"  {d} lado {sinal:+.0f} larg {larg:.2f}: malha calc {exig * larg:.2f} adotada {as_ef * larg:.2f}"
                          f" + pico {mais:.2f} | TQS {tqs:.2f}")
            for p in lp.armacao.posicoes:
                if p.papel == fu.PAPEL_REFORCO and p.face == dm.INFERIOR:
                    print("  reforço", p.direcao, f"ø {p.bitola}", [(f.lado_do_furo, round(f.quantidade * dm.area_barra(p.bitola), 2)) for f in p.faixas])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
