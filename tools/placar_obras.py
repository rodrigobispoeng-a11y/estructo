"""Placar geral Estructo × TQS (VI.10): junta os relatório.json das obras e grava a tabela-resumo.

Uso (na pasta do repositório):
    python tools/placar_obras.py <saída> <pasta da obra 1> [<pasta da obra 2> ...]
Cada pasta de obra é a saída do `tools/validar_obra.py` (relatorio.json). Grava <saída>/PLACAR.md e PLACAR.json.
Os arquivos têm dados das obras: só no material privado, nunca no repositório (CLAUDE.md).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _pct(x, casas=0):
    return "—" if x is None else f"{100 * x:.{casas}f} %".replace(".", ",")


def montar(pastas) -> tuple[str, dict]:
    from estructo.tqs import placar as pl
    obras = []
    for p in pastas:
        arq = Path(p) / "relatorio.json"
        if not arq.exists():
            obras.append({"obra": Path(p).name, "erro": "sem relatorio.json"})
            continue
        d = json.loads(arq.read_text(encoding="utf-8"))
        obras.append({"obra": d["obra"], "data": d.get("data", ""), "versao": d.get("versao_estructo", ""),
                      "dentro_v1": sum(r["dentro"] for r in d["resumo"]), "fora_v1": sum(r["fora"] for r in d["resumo"]),
                      "placar": [pl.de_dict(x) for x in d.get("placar", ())], "fora_meta": d.get("fora_meta", []),
                      "estabilidade": d.get("estabilidade", "")})
    total = {g: pl.PlacarGrandeza(g, pl.METAS[g]) for g in pl.GRANDEZAS}
    for o in obras:
        for p in o.get("placar", ()):
            for k, q in enumerate(p.faixas):
                total[p.grandeza].faixas[k] += q
    out = ["# Placar geral Estructo × TQS (VI.10)", "",
           "Faixas do Q.3f (1 %, 5 %, 10 %); metas por grandeza D-1880; diferença relativa D-1881 "
           "(|E − T| / max(|T|, 5 % do maior |T| da grandeza na obra)). TQS = referência de comparação, não gabarito.",
           "", "## Dentro da meta, por obra e grandeza", "",
           "| Obra | " + " | ".join(f"{g} (meta {_pct(pl.METAS[g])})" for g in pl.GRANDEZAS) + " | v1 dentro/fora |",
           "|---|" + "---:|" * len(pl.GRANDEZAS) + "---:|"]
    for o in obras:
        if "erro" in o:
            out.append(f"| {o['obra']} | " + " | ".join("—" for _ in pl.GRANDEZAS) + f" | {o['erro']} |")
            continue
        d = {p.grandeza: p for p in o["placar"]}
        cel = []
        for g in pl.GRANDEZAS:
            p = d.get(g)
            cel.append(f"{p.dentro_meta}/{p.n} ({_pct(p.fracao)})" if p and p.n else "não se aplica")
        out.append(f"| {o['obra']} | " + " | ".join(cel) + f" | {o['dentro_v1']}/{o['fora_v1']} |")
    cel = [f"{p.dentro_meta}/{p.n} ({_pct(p.fracao)})" if p.n else "—" for p in total.values()]
    out.append("| **Total** | " + " | ".join(cel) + " | |")
    out += ["", "## Faixas, todas as obras", ""] + pl.tabela_md(list(total.values())) + [""]
    out += ["## Fora da meta: as 15 maiores de cada obra e grandeza", ""]
    for o in obras:
        if "erro" in o or not o["fora_meta"]:
            continue
        out += [f"### {o['obra']} ({len(o['fora_meta'])} fora da meta)", "",
                "| Grandeza | Área | Elemento | Vão/lance | Linha | TQS | Estructo | Dif. |",
                "|---|---|---|---:|---|---:|---:|---:|"]
        for g in pl.GRANDEZAS:
            fs = sorted((f for f in o["fora_meta"] if f["grandeza"] == g), key=lambda f: -f["diferenca"])[:15]
            for f in fs:
                out.append(f"| {g} | {f['area']} | {f['elemento']} | {'' if f['vao'] is None else f['vao']} | "
                           f"{f['linha']} | {f['tqs']:.2f} | {f['estructo']:.2f} | "
                           f"{100 * f['diferenca']:.1f} % |".replace(".", ","))
        out.append("")
    js = {"obras": [{k: (v if k != "placar" else [vars(p) for p in v]) for k, v in o.items() if k != "fora_meta"}
                    for o in obras],
          "total": [vars(p) for p in total.values()]}
    return "\n".join(out) + "\n", js


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) < 2:
        print(__doc__)
        return 2
    destino = Path(argv[0])
    destino.mkdir(parents=True, exist_ok=True)
    md, js = montar(argv[1:])
    (destino / "PLACAR.md").write_text(md, encoding="utf-8")
    (destino / "PLACAR.json").write_text(json.dumps(js, ensure_ascii=False, indent=1), encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
