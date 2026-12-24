"""VI.11e6: modelo da punção da LAJE LISA junto do bordo, da validação Estructo × TQS (no TQS: EST-OP-LAJES-PUN). Doze pilares de medidas
diferentes, dois circulares, e três pisos maciços de 22 cm sem nenhuma viga. O contorno da laje cresce de piso a piso, e com ele o recuo de cada pilar: do
faceado (Piso 1) ao recuo de mais de 1 m (Cobertura). C30, Modelo VI, sem vento. Nada aqui é projeto.

Uso: python -m tools.obra_padrao_puncao_tqs [destino.estr]
"""
from __future__ import annotations

import sys
from pathlib import Path

from estructo.modelo import Edificio, Obra, Pavimento, Projeto, arquivo
from estructo.modelo import sapatas as sp
from estructo.modelo.elementos import CargaAplicada, Laje, Pilar, converter_pilar_antigo, sincronizar_lances
from tools.obra_padrao_comum import TF

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Obra-padrao-lajes-puncao-TQS" + arquivo.EXTENSAO)
NOME = "OP Lajes Pun"                          # no TQS: EST-OP-LAJES-PUN
ESPESSURA = 0.22                               # m
CARGAS = (0.15, 0.30)                          # tf/m², permanente e uso
# x, y do centro, b (em x), h (em y), m
PILARES = ((0.15, 0.30, 0.30, 0.60), (6.00, 0.30, 0.40, 0.60), (12.00, 0.25, 0.50, 0.50), (17.60, 0.60, 0.40, 0.40),
           (0.50, 5.00, 0.40, 0.80), (6.00, 5.00, 0.50, 0.50), (12.00, 5.00, 0.40, 0.40), (17.85, 5.00, 0.30, 0.60),
           (0.60, 9.40, 0.60, 0.30), (6.00, 9.50, 0.60, 0.40), (12.00, 9.45, 0.50, 0.50), (17.30, 9.80, 0.40, 0.40))
CIRCULARES = (3, 11)                           # P3 e P11, ø 50
# piso → (x0, y0, x1, y1) da laje
LAJES = {"Piso 1": (0.0, 0.0, 18.0, 10.0), "Piso 2": (-0.30, -0.40, 18.50, 10.60), "Cobertura": (-1.0, -1.1, 19.2, 11.3)}


def recuos(piso: str, pilar: int) -> tuple[float, float, float, float]:
    """m das faces do pilar (1 a 12) aos bordos: (esquerda, direita, inferior, superior)."""
    x, y, b, h = PILARES[pilar - 1]
    x0, y0, x1, y1 = LAJES[piso]
    return tuple(round(v, 6) for v in (x - b / 2 - x0, x1 - x - b / 2, y - h / 2 - y0, y1 - y - h / 2))


def projeto_puncao() -> Projeto:
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    pisos = [Pavimento(nome, 3.0 * k, 3.0, "Cobertura" if nome == "Cobertura" else "Tipo") for k, nome in enumerate(LAJES, start=1)]
    ed = Edificio(NOME, "Residencial", pavimentos=[fund, *pisos])
    ed.fck, ed.modelo_estrutural = 30.0, "VI"
    for k, (x, y, b, h) in enumerate(PILARES, start=1):
        p = Pilar(f"P{k}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=pisos[-1].id)
        p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
        if k in CIRCULARES:
            p.forma = "Circular"
        converter_pilar_antigo(ed, p)
        sincronizar_lances(ed, p)
        for lance in p.lances:
            lance.b, lance.h = b, h
        ed.pilares.append(p)
    for piso in pisos:
        x0, y0, x1, y1 = LAJES[piso.nome]
        g, q = CARGAS
        piso.lajes.append(Laje("L1", contorno=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)], espessura=ESPESSURA,
                               cargas=[CargaAplicada("Permanente", g * TF), CargaAplicada("Variável", q * TF)]))
    for k, p in enumerate(ed.pilares, start=1):
        fund.sapatas.append(sp.sapata_sob_pilares(ed, fund.id, [p.id], "Isolada", aba=0.60, altura=0.60, nome=f"S{k}"))
    return Projeto(obra=Obra("Punção da laje lisa junto do bordo (validação TQS)"), edificios=[ed])


def main(argv: list[str]) -> int:
    destino = Path(argv[1]) if len(argv) > 1 else DESTINO
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.unlink(missing_ok=True)
    print(f"Gravado: {arquivo.salvar(projeto_puncao(), destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
