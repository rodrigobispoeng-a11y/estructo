"""VI.11d3c8 (D-2454, 22/12/2026): lote de vigas isoladas para tirar do TQS a regra do yg do cortante (d = h − yg).

As listagens das obras-padrão só têm 15 × 50 e 20 × 60 com um fck; aqui b, h e fck variam um de cada vez. Seis edifícios
(fck 30, 25 e 40 MPa; larguras e cobrimentos a mais) e uma seção por planta. Cada planta tem 40 vigas isoladas de um vão de 8 m entre dois pilares
40 × 80, sem laje (seção retangular) e com a carga em 20 degraus de 10 %:

- V1 a V20: pontas contínuas nos pilares (negativo nas duas pontas, positivo no meio);
- V21 a V40: pontas articuladas (só positivo).

Os degraus vão de Md/(b·d²·fcd) = 0,05 a 0,31 (o limite x/d = 0,45 fica em 0,25), e de 0,12 a 1,03 no 2.º lote. Quem lê as listagens é o
`tools/bench/yg_faixas_reldtvet.py`, pelos momentos do próprio TQS: a carga só precisa cobrir a faixa. Nada aqui é
projeto: são dados de entrada de validação, em kN e m.

Uso: python -m tools.vigas_yg_tqs [pasta_destino]   (grava um .estr por edifício)
"""
from __future__ import annotations

import sys
from pathlib import Path

from estructo.modelo import Edificio, Obra, Pavimento, Projeto, arquivo
from estructo.modelo.elementos import CargaAplicada, Pilar, Viga, sincronizar_lances

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / "vigas-yg-tqs"
VAO, PE_DIREITO = 8.0, 3.0                    # m
PASSO_X, PASSO_Y, COLUNAS = 12.0, 3.0, 5      # m entre vigas; vigas por fileira
DEGRAUS = tuple(0.05 * 1.10 ** k for k in range(20))
# 2.º lote: mais larguras e cobrimento, e momentos até três vezes o limite x/d = 0,45, para o trecho de várias camadas
DEGRAUS_ALTOS = tuple(0.12 * 1.12 ** k for k in range(20))
# edifício → (fck em MPa, seções b × h em m, uma por planta)
LOTE = {
    "YG 30": (30.0, ((0.12, 0.50), (0.15, 0.40), (0.15, 0.50), (0.15, 0.80), (0.20, 0.60), (0.30, 0.60))),
    "YG 25": (25.0, ((0.15, 0.50), (0.20, 0.60))),
    "YG 40": (40.0, ((0.15, 0.50), (0.20, 0.60))),
    "YG 30B": (30.0, ((0.14, 0.50), (0.17, 0.50), (0.25, 0.50), (0.40, 0.50), (0.15, 0.60), (0.20, 0.40))),
    "YG 30C25": (30.0, ((0.15, 0.50), (0.20, 0.60))),
    "YG 30C40": (30.0, ((0.15, 0.50), (0.20, 0.60))),
}
COBRIMENTO = {"YG 30C25": 25.0, "YG 30C40": 40.0}        # mm em vigas e pilares; os outros ficam com o da tabela 7.2 (30 mm)


def degraus(nome: str) -> tuple[float, ...]:
    return DEGRAUS_ALTOS if nome.startswith("YG 30") and nome != "YG 30" else DEGRAUS


def carga(b: float, h: float, fck: float, kmd: float, articulada: bool) -> float:
    """Carga permanente (kN/m), fora o peso próprio, que dá Md = kmd·b·d²·fcd no apoio engastado (q·L²/12) ou no meio
    do vão biapoiado (q·L²/8), com γf = 1,4 e d = h − 4,5 cm."""
    mk = kmd * b * (h - 0.045) ** 2 * fck * 1000 / 1.4 / 1.4
    return max(0.5, round(mk * (8 if articulada else 12) / VAO ** 2 - 25.0 * b * h, 2))


def edificio(nome: str) -> Edificio:
    fck, secoes = LOTE[nome]
    pavs = [Pavimento("Fundação", 0.0, 0.0, "Fundação")]
    pavs += [Pavimento(f"S{b * 100:.0f}x{h * 100:.0f}", PE_DIREITO * k, PE_DIREITO, "Tipo")
             for k, (b, h) in enumerate(secoes, start=1)]
    e = Edificio(nome, "Residencial", pavimentos=pavs)
    e.fck, e.fck_pilares = fck, 40.0
    if nome in COBRIMENTO:
        e.cobrimentos_usuario = {"viga/pilar": COBRIMENTO[nome]}
        e.justificativa_cobrimento = "validação do yg do cortante"
    n = 2 * len(degraus(nome))
    eixos = []
    for k in range(n):
        x, y = PASSO_X * (k % COLUNAS), PASSO_Y * (k // COLUNAS)
        eixos.append(((x, y), (x + VAO, y)))
        for px in (x, x + VAO):
            p = Pilar(f"P{len(e.pilares) + 1}", x=px, y=y, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[-1].id)
            sincronizar_lances(e, p)
            for lc in p.lances:
                lc.b, lc.h = 0.80, 0.40
            e.pilares.append(p)
    for pav, (b, h) in zip(pavs[1:], secoes):
        for k, eixo in enumerate(eixos):
            articulada = k >= n // 2
            v = Viga(f"V{k + 1}", b=b, h=h, pontos=list(eixo))
            v.cargas.append(CargaAplicada("Permanente", carga(b, h, fck, degraus(nome)[k % (n // 2)], articulada)))
            if articulada:
                v.articulacoes = [{"s": 0.0, "lado": "inicio", "flexao": 0.0}, {"s": VAO, "lado": "fim", "flexao": 0.0}]
            pav.vigas.append(v)
    return e


def main(argv: list[str]) -> int:
    destino = Path(argv[1]) if len(argv) > 1 else DESTINO
    destino.mkdir(parents=True, exist_ok=True)
    for nome in LOTE:
        alvo = destino / (nome.replace(" ", "-") + arquivo.EXTENSAO)
        alvo.unlink(missing_ok=True)
        print(f"Gravado: {arquivo.salvar(Projeto(obra=Obra('Vigas do yg (validação TQS)'), edificios=[edificio(nome)]), alvo)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
