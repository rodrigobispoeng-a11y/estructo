"""Monta um projeto do Estructo a partir dos LDF das plantas do TQS (K.7b, D-98) e lista os avisos.

Uso:
    python -m tools.importar_ldf saida.estr --nome "Edifício" --fck 25 \\
        "C:/pasta/Fundacao.LDF;Fundacao;Fundação;0;2.8" "C:/pasta/Tipo.LDF;Tipo;Tipo;2.8;2.8;2" ...

Cada planta: caminho do LDF; nome; tipo do pavimento (um de TIPOS_PAVIMENTO); cota (m); altura até a planta de
cima (m); repetições (opcional, 1). As cotas não estão no LDF: vêm da tela de dados do edifício do TQS. O arquivo
gerado vem de modelo do TQS e não entra no repositório.

Níveis auxiliares (PAX, K.9a3): `--pax "Tipo:1=1.40"` dá o desnível (m, para baixo) do PAX 1 da planta Tipo; sem ele,
a importação adota a altura dos lances de escada da planta (um só nível e lances iguais) ou, sem lance, a meia
altura da planta de baixo, e avisa.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from estructo.modelo import Criterio, Obra, Projeto, arquivo
from estructo.tqs.edificio_pasta import ELS_FATOR_MODULO_TQS
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf
from estructo.unidades import KN_POR_TF


def _planta(texto: str) -> PlantaTQS:
    partes = texto.split(";")
    if len(partes) not in (5, 6):
        raise SystemExit(f"planta inválida: {texto!r} (caminho;nome;tipo;cota;altura[;repetições])")
    caminho, nome, tipo, cota, altura = partes[:5]
    return PlantaTQS(nome, tipo, float(cota), float(altura), ler_ldf(Path(caminho).read_bytes(), KN_POR_TF),
                     int(partes[5]) if len(partes) == 6 else 1)


def _pax(texto: str) -> tuple[str, int, float]:
    """'Planta:n=desnível' → (planta, n, desnível em m)."""
    try:
        nome, resto = texto.rsplit(":", 1)
        n, desnivel = resto.split("=")
        return nome, int(n), float(desnivel.replace(",", "."))
    except ValueError:
        raise SystemExit(f"--pax inválido: {texto!r} (Planta:n=desnível)") from None


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("saida")
    ap.add_argument("plantas", nargs="+")
    ap.add_argument("--nome", default="Importado do TQS")
    ap.add_argument("--fck", type=float, required=True)
    ap.add_argument("--pax", action="append", default=[], help='desnível de nível auxiliar: "Planta:n=desnível_m"')
    a = ap.parse_args(argv)
    plantas = [_planta(t) for t in a.plantas]
    for nome, n, desnivel in (_pax(t) for t in a.pax):
        planta = next((p for p in plantas if p.nome == nome), None)
        if planta is None:
            raise SystemExit(f"--pax: planta {nome!r} não está entre as plantas")
        planta.niveis_auxiliares[n] = desnivel
    edificio, avisos = edificio_de_ldf(a.nome, plantas, a.fck)
    projeto = Projeto(obra=Obra(a.nome), edificios=[edificio])
    projeto.criterios.append(Criterio("els_fator_modulo", ELS_FATOR_MODULO_TQS, "edifício", edificio.id, "TQS (D-2603)"))
    destino = Path(a.saida)
    if destino.exists():
        destino.unlink()
    print(f"Gravado: {arquivo.salvar(projeto, destino)}")
    for aviso in avisos:
        print(f"aviso: {aviso}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
