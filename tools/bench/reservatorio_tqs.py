"""RS.5: os reservatórios de `tools/tqs_ponte/reservatorios_no_tqs.py` lado a lado com os do Estructo: momentos, normais e
As por peça (RESERV.LST) e as posições das folhas (ferros dos DWG).

    python tools/bench/reservatorio_tqs.py <pasta com ENT1, ENT2, ...> [casos]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from estructo.modelo import Edificio, Pavimento, Projeto  # noqa: E402
from estructo.modelo import comandos as cm  # noqa: E402
from estructo.modelo import comandos_reservatorio as cr  # noqa: E402
from estructo.modelo import modelos_reservatorio as mr  # noqa: E402
from estructo.piscinas import armacao_reservatorio as ar  # noqa: E402
from estructo.piscinas import processamento as pp  # noqa: E402
from estructo.tqs.dwg_ferros import ler_dwg_tqs  # noqa: E402

CASOS = {"ENT1": "Enterrado, 1 célula", "ENT2": "Enterrado, 2 células", "SEM1": "Semienterrado, 1 célula",
         "APO2": "Apoiado, 2 células", "SUS1": "Suspenso, 1 célula"}
_LADO = r"(\w+)\s*\(\s*\d+/\s*\d+\)\s*\|\s*([-\d.]+)\s+([-\d.]+)\s*\|\s*[\d.]+\s*\|\s*([\d.]+)"
LINHA = re.compile(rf"\s*{_LADO}.*?\|\|\s*{_LADO}")


def calcular(caso: str):
    e = Edificio(nome="A", pavimentos=[Pavimento(nome="T", cota=0.0, fck=30.0)])
    pav = e.pavimentos[0]
    cm.aplicar(e, cr.lancar(e, pav.id, mr.modelo(CASOS[caso]), (0.0, 0.0)))
    return pp.calcular(Projeto(edificios=[e]), e, pav, pav.piscinas[0])


def esforcos_do_tqs(lst: Path) -> None:
    peca = ""
    for linha in lst.read_text(encoding="cp850", errors="replace").splitlines():
        if "LAJE:" in linha:
            peca = linha.split("LAJE:")[1].strip()
        m = LINHA.match(linha)
        if m:
            g = m.groups()
            print(f"  TQS  {peca:16s}" + " |".join(
                f" {d} {lado:4s} M {float(M) * 9.807:6.1f} N {-float(N) * 9.807:6.0f} As {As}"
                for d, (lado, M, N, As) in (("X", g[:4]), ("Y", g[4:]))))


def ferros_do_tqs(dwg: Path) -> None:
    if not dwg.exists():
        return
    for t in dict.fromkeys(f"N{f.posicao} {f.multiplicador}x{f.quantidade} ø{f.bitola:g} C/{f.espacamento} "
                           f"{f.dobra_inicio:g}/{f.comprimento_reto:g}/{f.dobra_fim:g}"
                           for f in ler_dwg_tqs(dwg).ferros if f.posicao):
        print("  TQS  ", t)


def main() -> None:
    raiz, casos = Path(sys.argv[1]), sys.argv[2:] or list(CASOS)
    for caso in casos:
        c = calcular(caso)
        print(f"## {caso}: {CASOS[caso]}")
        esforcos_do_tqs(raiz / caso / "RESERV.lst")
        for a in c.dimensionamento.armaduras:
            print(f"  nosso {a.superficie:16s} {a.direcao} {a.rotulo:9s} M {a.pico_elu.get('Md', 0):6.1f} "
                  f"N {a.pico_elu.get('Nd', 0):6.0f} As {a.as_nec:.2f} {a.barra}")
        for k, arm in enumerate(ar.armar_paredes(c), 1):
            print(f"# {caso} PAR.{k}")
            ferros_do_tqs(raiz / caso / f"ARMPAR{k}.DWG")
            for p in arm.posicoes:
                print(f"  nosso {p.nome} {p.quantidade} ø{p.diametro:g} C/{p.espacamento * 100:g} {p.pernas} {p.papel}")
        for arm, nome in zip(ar.armar_lajes(c), ("ARMFUNDO", "ARMTAMPA")):
            print(f"# {caso} {nome}")
            ferros_do_tqs(raiz / caso / f"{nome}.DWG")
            for p in arm.armacao.posicoes:
                print(f"  nosso {p.nome} {p.quantidade} ø{p.diametro:g} {p.pernas}")


if __name__ == "__main__":
    main()
