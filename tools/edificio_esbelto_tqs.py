"""Edifício alto e esbelto para as rodadas de validação contra o TQS V26 (pedido do Eng. Rodrigo, 29/11/2026 01h19:
«prever outros testes, para verificar casos extremos e de fronteira»). Serve para levar o γz para perto do limite de
1,30 (15.5.3) e comparar, nos dois programas, o γz, o FAVt, o P-Δ e a parada do dimensionamento acima do limite.

Planta de 10 × 5 m (2 vãos de 5 m em x, 1 vão de 5 m em y), 6 pilares 30 × 30, vigas 15/50 no contorno e na linha do
meio, laje maciça de 12 cm; `andares` pisos de 3,00 m (padrão 12: 36 m, esbeltez 36/5 = 7,2 na direção y). Cargas
0,20 tf/m² permanente e 0,30 tf/m² acidental; vento NBR 6123 V0 30 m/s, categoria IV, classe B (maior dimensão entre
20 e 50 m), S1 = S3 = 1, Ca 1,30 em y e 1,00 em x, sem excentricidade. A altura é parâmetro para a rodada achar, no
TQS, o número de pisos com γz perto de 1,30 (o γz do Estructo e o do TQS não batem ainda: é um dos achados).

Nada aqui é projeto: são dados de entrada de teste, com valores redondos em tf.

Uso: python -m tools.edificio_esbelto_tqs [destino.estr] [--andares=N] [--pilar=B,H] [--p-delta]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto, arquivo
from estructo.modelo.elementos import CargaAplicada, Laje, Pilar, Viga, sincronizar_lances
from estructo.modelo.vento import CasoVento

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Edificio-esbelto-TQS" + arquivo.EXTENSAO)
NOME = "Teste Esbelto"                         # no TQS: EST-TESTE-ESBELTO-<andares>
TF = 9.80665
G_LAJE, Q_LAJE = 0.20, 0.30                    # tf/m²
XS, YS = (0.0, 5.0, 10.0), (0.0, 5.0)


def edificio_esbelto(andares: int = 12, pilar: tuple[float, float] = (0.30, 0.30)) -> Edificio:
    if andares < 2:
        raise ValueError("o edifício esbelto precisa de pelo menos 2 pisos")
    pavs = [Pavimento("Fundação", 0.0, 0.0, "Fundação")]
    pavs += [Pavimento(f"Piso {i}", 3.0 * i, 3.0, "Tipo") for i in range(1, andares)]
    pavs.append(Pavimento("Cobertura", 3.0 * andares, 3.0, "Cobertura"))
    e = Edificio(NOME, "Residencial", pavimentos=pavs)
    n = 0
    for y in YS:
        for x in XS:
            n += 1
            p = Pilar(f"P{n}", x=x, y=y, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[-1].id)
            sincronizar_lances(e, p)
            for lc in p.lances:
                lc.b, lc.h = pilar
            e.pilares.append(p)
    for pav in pavs[1:]:
        pav.vigas += [Viga("V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (10.0, 0.0)]),
                      Viga("V2", b=0.15, h=0.50, pontos=[(0.0, 5.0), (10.0, 5.0)]),
                      Viga("V3", b=0.15, h=0.50, pontos=[(0.0, 0.0), (0.0, 5.0)]),
                      Viga("V4", b=0.15, h=0.50, pontos=[(5.0, 0.0), (5.0, 5.0)]),
                      Viga("V5", b=0.15, h=0.50, pontos=[(10.0, 0.0), (10.0, 5.0)])]
        for nome, x0 in (("L1", 0.0), ("L2", 5.0)):
            laje = Laje(nome, contorno=[(x0, 0.0), (x0 + 5.0, 0.0), (x0 + 5.0, 5.0), (x0, 5.0)], espessura=0.12)
            laje.cargas += [CargaAplicada("Permanente", G_LAJE * TF), CargaAplicada("Variável", Q_LAJE * TF)]
            pav.lajes.append(laje)
    v = e.vento
    v.v0, v.origem_v0 = 30.0, "valor de teste (edifício esbelto)"
    v.s1, v.s3, v.categoria, v.classe = 1.0, 1.0, "IV", "B"
    v.excentricidade = 0.0
    v.casos = [CasoVento(math.radians(a), ca=1.30 if a in (90.0, 270.0) else 1.00) for a in (90.0, 270.0, 0.0, 180.0)]
    return e


def projeto_esbelto(andares: int = 12, pilar: tuple[float, float] = (0.30, 0.30), p_delta: str = "nunca") -> Projeto:
    e = edificio_esbelto(andares, pilar)
    proj = Projeto(obra=Obra("Rodadas de validação TQS: esbelto"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    proj.criterios.append(Criterio("p_delta_aplicar", p_delta, "edifício", e.id))
    return proj


def _opcao(argv, nome, padrao):
    for a in argv:
        if a.startswith(f"--{nome}="):
            return a.split("=", 1)[1]
    return padrao


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    destino = Path(args[0]) if args else DESTINO
    andares = int(_opcao(argv, "andares", "12"))
    b, h = (float(t) for t in _opcao(argv, "pilar", "0.30,0.30").split(","))
    proj = projeto_esbelto(andares, (b, h), "sempre" if "--p-delta" in argv else "nunca")
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        destino.unlink()
    print(f"Gravado: {arquivo.salvar(proj, destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
