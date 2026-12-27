"""PRE.23d e PRE.23g (D-3883 e D-4100): a alça de içamento em «Ferros em 3D», no IFC, no Viewer e no Tekla. Sem Qt.

Eixos (m): x ao longo da peça, y na largura e z da face de baixo para a de cima, por onde o laço sai. Cada alça fica no lugar da prancha e anda
o preciso para não cair num estribo nem numa barra. Quem a chama põe as outras barras antes."""
from __future__ import annotations

from estructo.colisao import barra3d as b3
from estructo.concreto import alca_icamento as ai
from estructo.geometria.poligonos import distancia_ponto_segmento

ALCA = "ALÇA"
ATRAVESSAM = ("estribo", "bainha")
FOLGA = 0.002                                   # m, às barras que correm ao lado dela
APERTADAS = (FOLGA, 0.001, 0.0005, 0.0002)      # m: na alma estreita com barra no meio, a maior que cabe entre ela e a do canto (PRE.23p)
ANDA, FOLGA_DO_GANCHO = 0.04, 0.008             # m: o mais que ela anda e o que o gancho do estribo toma ao lado dele


def colocar(a: dict, lugares, comprimento: float, altura: float, barras, elemento: str) -> list[b3.Barra3D]:
    """`a`: {"lugar": m das pontas, "phi", "desce", "perna"}; `lugares`: [(y, na ponta final?, lado preferido ±1)], um por alça."""
    phi, raio = a["phi"] / 1000.0, ai.pino(a["phi"]) / 2000.0
    r, saida = raio + phi / 2, []                                       # no eixo; as duas pernas ficam a 2·r uma da outra
    fundo, alto, ponta = altura - a["desce"], altura + ai.FORA, r + a["perna"]
    lado = [(r, alto), (r, fundo), (ponta + r, fundo), (ponta + r, fundo + 2 * r), (ponta - 2 * phi, fundo + 2 * r)]
    para_fora = max(a["lugar"] - (ponta + r + phi / 2 + ai.ATE_A_PONTA), 0.0)
    for y, no_fim, prefere in lugares:
        da_ponta, sentido = (comprimento, -1.0) if no_fim else (0.0, 1.0)
        v = y + _ao_lado_das_barras(phi, da_ponta + sentido * a["lugar"], y, fundo, barras, prefere)
        x = da_ponta + sentido * _entre_os_estribos(a["lugar"], r, phi, para_fora, _estribos(barras, y, da_ponta),
                                                    lado[1:], _travessas(barras, v, phi, da_ponta))
        pontos = [(x - u, v, z) for u, z in reversed(lado)] + [(x + u, v, z) for u, z in lado]
        saida.append(b3.Barra3D(f"{ALCA}#{len(saida) + 1}", tuple(pontos), bitola=a["phi"], aco=b3.ACO_LISO, pino=ai.pino(a["phi"]),
                                envolvente=a["phi"], elemento=elemento, sai_por=(0.0, 0.0, 1.0, altura)))
    return saida


def _ao_lado_das_barras(phi: float, x: float, y: float, fundo: float, barras, prefere: float) -> float:
    """m que a alça sai do lugar para não atravessar uma barra que corra nele: o menor, dentro dos estribos. Sem lugar com a `FOLGA`, ela fica
    quase encostada nas barras, amarrada nelas."""
    ocupado = [(q, b.diametro() / 2000.0) for b in barras for q in
               ((min(p[1] for p in b.pontos), max(p[1] for p in b.pontos)) if b.papel == "estribo" else {p[1] for p in b.pontos})
               if b.papel == "estribo" or (max(p[2] for p in b.pontos[1:-1] or b.pontos) + b.bitola / 1000.0 > fundo and min(p[0] for p in b.pontos) < x < max(p[0] for p in b.pontos))]
    tentativas = sorted((k * 0.001 for k in range(-round(ANDA * 1000), round(ANDA * 1000) + 1)), key=lambda v: (abs(v), -v * prefere))
    return next((v for folga in APERTADAS for v in tentativas if all(abs(y + v - q) >= phi / 2 + r + folga for q, r in ocupado)), 0.0)


def _estribos(barras, y: float, ponta: float) -> set[tuple[float, float]]:
    """(m até a ponta da peça, raio) dos estribos que passam pelos dois lados de `y`."""
    return {(round(abs(b.pontos[0][0] - ponta), 6), b.bitola / 2000.0) for b in barras
            if b.papel in ATRAVESSAM and min(p[1] for p in b.pontos) < y < max(p[1] for p in b.pontos)}


def _travessas(barras, y: float, phi: float, ponta: float) -> list[tuple[float, float, float]]:
    """(m até a ponta da peça, z, raio) de onde os ramos deitados dos estribos cruzam o plano da alça."""
    saida = []
    for b in barras:
        if b.papel not in ATRAVESSAM:
            continue
        r = b.diametro() / 2000.0
        perto, pontos = phi / 2 + r + FOLGA, list(b.pontos)
        for p, q in zip(pontos, pontos[1:] + pontos[:1] if b.fechada else pontos[1:]):
            lados = sorted((p[1], q[1]))
            if lados[0] < y + perto and lados[1] > y - perto and lados[1] - lados[0] > 2 * r:
                t = min(max((y - p[1]) / (q[1] - p[1]), 0.0), 1.0)
                saida.append((abs(p[0] - ponta), p[2] + t * (q[2] - p[2]), r))
    return saida


def _entre_os_estribos(x: float, r: float, phi: float, para_fora: float, estribos, perna, travessas) -> float:
    """O lugar mais perto de `x` (m da ponta) em que as duas pernas em pé passam ao lado dos estribos e as deitadas (`perna`, no plano da
    alça) não encontram as `travessas`; `para_fora`: o que o gancho deixa ir para a ponta."""
    perto = [t for t in travessas if abs(t[0] - x) < max(u for u, _z in perna) + 2 * ANDA]

    def falta(q: float) -> float:
        em_pe = max((phi / 2 + re + FOLGA_DO_GANCHO - abs(q + lado * r - xe) for xe, re in estribos for lado in (-1.0, 1.0)), default=0.0)
        deitada = max((phi / 2 + re + FOLGA - min(distancia_ponto_segmento((abs(xe - q), ze), a, b) for a, b in zip(perna, perna[1:])) for xe, ze, re in perto),
                      default=0.0)
        return max(em_pe, deitada)
    passos = range(-int(min(para_fora, ANDA) * 1000 + 1e-6), round(ANDA * 1000) + 1)
    tentativas = sorted((k * 0.001 for k in passos), key=lambda dx: (abs(dx), -dx))
    return x + next((dx for dx in tentativas if falta(x + dx) <= 0.0), min(tentativas, key=lambda dx: falta(x + dx)))
