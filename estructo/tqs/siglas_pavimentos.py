"""D-1602 (10/12/2026, OBRA-7 × entrega 100–112): a sigla do pavimento no código da folha vem da prancha de fôrmas da
entrega gravada na pasta da planta do TQS.

O escritório grava na pasta de cada planta a prancha de fôrmas entregue com o código dele, por exemplo
«101-SCO-PB-PLA-FOR-TER-R00.DXF» no Térreo, «104-…-PLA-FOR-TIPO1-R00» no Tipo 1, «106-…-PLA-FOR-TIPO3-A-R00» e
«107-…-TIPO3-B-R00» no Tipo 3 (planta em duas folhas: a letra é da folha, não do pavimento). A sigla do nome
(`modelo.sigla_do_nome`) dava SS, LAZ, TIP01, PEN01, TEL, CXA, TAM onde a entrega tem SUB, LZR, TIPO1, PTH1, TLD, RSV,
TMP. Na importação, o pavimento sem sigla editada recebe a da prancha; a de locação (LOC) não conta. Só lê a pasta.
"""
from __future__ import annotations

import re
from pathlib import Path

PADRAO = re.compile(r"\d+-.*-PLA-FOR-(?P<sigla>[A-Z0-9]+)(?:-[A-Z])?-R\d+\.(DXF|DWG)", re.IGNORECASE)


def sigla_da_pasta(pasta_planta: Path) -> str:
    """A sigla da prancha de fôrmas da entrega na pasta da planta («TER» de «101-SCO-PB-PLA-FOR-TER-R00.DXF»); a de
    locação não conta; "" sem nenhuma ou com siglas diferentes."""
    siglas = set()
    for f in Path(pasta_planta).iterdir():
        m = PADRAO.fullmatch(f.name) if f.is_file() else None
        if m and m["sigla"].upper() != "LOC":
            siglas.add(m["sigla"].upper())
    return siglas.pop() if len(siglas) == 1 else ""


def importar_siglas(edificio, pastas: dict[str, Path]) -> list[str]:
    """Na importação pela pasta do TQS: a sigla da prancha de fôrmas entregue em cada pavimento sem sigla editada."""
    trocadas = []
    for pav in edificio.pavimentos:
        pasta = pastas.get(pav.id)
        if getattr(pav, "sigla", "") or pasta is None or not Path(pasta).is_dir():
            continue
        sigla = sigla_da_pasta(Path(pasta))
        if sigla:
            pav.sigla = sigla
            trocadas.append(f"{pav.nome} → {sigla}")
    return [f"siglas dos pavimentos pelas pranchas de fôrmas da entrega: {', '.join(trocadas)}"] if trocadas else []
