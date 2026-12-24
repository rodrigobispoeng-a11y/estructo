"""SE.4: modelo de RADIER da validação Estructo × TQS. Radier de 12 × 7 m e 60 cm sobre o solo (kv 20.000 kN/m³), seis pilares
40 × 40 que nascem nele, dois pisos de vigas 20 × 50 e lajes maciças de 15 cm, C30, Modelo VI, sem vento. Nada aqui é projeto.

Uso: python -m tools.obra_padrao_radier_tqs [destino.estr]
"""
from __future__ import annotations

import sys
from pathlib import Path

from estructo.modelo import Edificio, Obra, Pavimento, Projeto, arquivo
from estructo.modelo.elementos import CargaAplicada, Laje, Pilar, Viga, converter_pilar_antigo, sincronizar_lances

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Obra-padrao-radier-TQS" + arquivo.EXTENSAO)
NOME = "RADIER"                                # no TQS: EST-RADIER
TF = 9.80665                                   # kN por tf
KV, ESPESSURA, CARGA = 20000.0, 0.60, 1.0      # kN/m³, m, tf/m² (permanente e uso, cada um)


def projeto_radier(kv: float = KV, h: float = ESPESSURA) -> Projeto:
    fund = Pavimento("Fundação", 0.0, 3.0, "Fundação")
    pisos = [Pavimento("Piso 1", 3.0, 3.0, "Tipo"), Pavimento("Cobertura", 6.0, 3.0, "Cobertura")]
    ed = Edificio(NOME, "Residencial", pavimentos=[fund, *pisos])
    ed.fck, ed.modelo_estrutural = 30.0, "VI"
    for x in (1.0, 6.0, 11.0):
        for y in (1.0, 6.0):
            p = Pilar(f"P{len(ed.pilares) + 1}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=pisos[-1].id, nasce_em="Laje")
            converter_pilar_antigo(ed, p)
            sincronizar_lances(ed, p)
            for lance in p.lances:
                lance.b = lance.h = 0.40
            ed.pilares.append(p)
    eixos = [[(1.0, 1.0), (11.0, 1.0)], [(1.0, 6.0), (11.0, 6.0)], *([(x, 1.0), (x, 6.0)] for x in (1.0, 6.0, 11.0))]
    for pav in pisos:
        pav.vigas += [Viga(f"V{i}", b=0.20, h=0.50, pontos=list(e)) for i, e in enumerate(eixos, 1)]
        for nome, x in (("L1", 1.0), ("L2", 6.0)):
            pav.lajes.append(Laje(nome, contorno=[(x, 1.0), (x + 5.0, 1.0), (x + 5.0, 6.0), (x, 6.0)], espessura=0.15,
                                  cargas=[CargaAplicada("Permanente", CARGA * TF, ""), CargaAplicada("Variável", CARGA * TF, "")]))
    fund.lajes.append(Laje("L1", contorno=[(0.0, 0.0), (12.0, 0.0), (12.0, 7.0), (0.0, 7.0)], espessura=h, base_elastica_kv=kv))
    return Projeto(obra=Obra("Radier (validação TQS)"), edificios=[ed])


def main(argv: list[str]) -> int:
    destino = Path(argv[1]) if len(argv) > 1 else DESTINO
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.unlink(missing_ok=True)
    print(f"Gravado: {arquivo.salvar(projeto_radier(), destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
