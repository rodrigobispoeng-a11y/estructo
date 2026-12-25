"""SE.4: modelo de RADIER da validação Estructo × TQS. Radier de 12 × 7 m e 60 cm sobre o solo (kv 20.000 kN/m³), seis pilares
40 × 40 que nascem nele, dois pisos de vigas 20 × 50 e lajes maciças de 15 cm, C30, Modelo VI, sem vento. Nada aqui é projeto.

Uso: python -m tools.obra_padrao_radier_tqs [destino.estr] [bordo | estacas]
"""
from __future__ import annotations

import sys
from pathlib import Path

from estructo.modelo import Edificio, Obra, Pavimento, Projeto, arquivo
from estructo.modelo.elementos import CargaAplicada, EstacaRadier, Laje, Pilar, Viga, converter_pilar_antigo, sincronizar_lances

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Obra-padrao-radier-TQS" + arquivo.EXTENSAO)
NOME = "RADIER"                                # no TQS: EST-RADIER
TF = 9.80665                                   # kN por tf
KV, ESPESSURA, CARGA = 20000.0, 0.60, 1.0      # kN/m³, m, tf/m² (permanente e uso, cada um)


PILARES = tuple((x, y, 0.40, 0.40) for x in (1.0, 6.0, 11.0) for y in (1.0, 6.0))              # x, y, b, h (m), dois por eixo
# SE.4c (D-2815), no TQS EST-RADIER-3: pilares retangulares, recuados, faceado (P3) e a 20 cm do bordo (P4), radier de 14 × 8 m
PILARES_BORDO = ((2.0, 1.0, 0.30, 0.60), (2.0, 7.0, 0.60, 0.30), (7.0, 0.30, 0.40, 0.60), (7.0, 7.60, 0.40, 0.40),
                 (12.9, 0.90, 0.60, 0.40), (12.9, 7.0, 0.40, 0.80))


def projeto_radier(kv: float = KV, h: float = ESPESSURA, pilares=PILARES, lados=(12.0, 7.0), nome: str = NOME) -> Projeto:
    fund = Pavimento("Fundação", 0.0, 3.0, "Fundação")
    pisos = [Pavimento("Piso 1", 3.0, 3.0, "Tipo"), Pavimento("Cobertura", 6.0, 3.0, "Cobertura")]
    ed = Edificio(nome, "Residencial", pavimentos=[fund, *pisos])
    ed.fck, ed.modelo_estrutural = 30.0, "VI"
    for x, y, bp, hp in pilares:
        p = Pilar(f"P{len(ed.pilares) + 1}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=pisos[-1].id, nasce_em="Laje")
        converter_pilar_antigo(ed, p)
        sincronizar_lances(ed, p)
        for lance in p.lances:
            lance.b, lance.h = bp, hp
        ed.pilares.append(p)
    c = [(x, y) for x, y, _b, _h in pilares]
    if len({y for _x, y in c[::2]}) == len({y for _x, y in c[1::2]}) == 1:
        eixos = [[c[0], c[4]], [c[1], c[5]]]
    else:
        eixos = [[c[0], c[2], c[4]], [c[1], c[3], c[5]]]
    eixos += [[c[i], c[i + 1]] for i in (0, 2, 4)]
    for pav in pisos:
        pav.vigas += [Viga(f"V{i}", b=0.20, h=0.50, pontos=list(e)) for i, e in enumerate(eixos, 1)]
        for laje, i in (("L1", 0), ("L2", 2)):
            pav.lajes.append(Laje(laje, contorno=[c[i], c[i + 2], c[i + 3], c[i + 1]], espessura=0.15,
                                  cargas=[CargaAplicada("Permanente", CARGA * TF, ""), CargaAplicada("Variável", CARGA * TF, "")]))
    lx, ly = lados
    fund.lajes.append(Laje("L1", contorno=[(0.0, 0.0), (lx, 0.0), (lx, ly), (0.0, ly)], espessura=h, base_elastica_kv=kv))
    return Projeto(obra=Obra("Radier (validação TQS)"), edificios=[ed])


def projeto_radier_bordo() -> Projeto:
    return projeto_radier(pilares=PILARES_BORDO, lados=(14.0, 8.0), nome="RADIER-3")


def projeto_radier_estacas(horizontal: float = 0.0) -> Projeto:
    """SE.5g (D-2853): o radier estaqueado do EST-RADIER-EST, com seis estacas de 40 cm e 12 m e 5000 tf/m, para a ida ao TQS. A E2 fica num
    cruzamento da malha de propósito. Com `horizontal` (tf/m), as duas últimas têm 50 cm e molas em X e Y."""
    proj = projeto_radier(nome="RADIER-IDA")
    pontos = ((3.43, 1.07), (3.5, 3.5), (3.5, 6.0), (8.5, 1.0), (8.5, 3.5), (8.5, 6.0))
    proj.edificios[0].pavimentos[0].lajes[0].estacas = [
        EstacaRadier(f"E{i}", x=x, y=y, comprimento=12.0, mola_vertical=5000.0 * TF, mola_horizontal=horizontal * TF if i > 4 else 0.0,
                     diametro=0.50 if horizontal and i > 4 else 0.40) for i, (x, y) in enumerate(pontos, 1)]
    return proj


def main(argv: list[str]) -> int:
    destino = Path(argv[1]) if len(argv) > 1 else DESTINO
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.unlink(missing_ok=True)
    projeto = {"bordo": projeto_radier_bordo, "estacas": projeto_radier_estacas}.get(argv[2] if len(argv) > 2 else "", projeto_radier)()
    print(f"Gravado: {arquivo.salvar(projeto, destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
