"""Somatório de reações do modelo (visualizador de esforços, como o painel «Somatório de reações» do TQS V26, captura
12 do levantamento de 28/11/2026). Sem Qt.

Para a combinação (ou o caso) escolhida, com as reações r_i = (Fx, Fy, Fz, Mx, My, Mz) de cada nó vinculado (força que o
apoio faz na estrutura, eixos globais, kN e kN·m, `ResultadoSnapshot.reacoes`) e a posição p_i do nó:

    F = Σ f_i                         (equilíbrio de forças)
    M = Σ (m_i + (p_i − o) × f_i)      (equilíbrio de momentos em torno da origem o; mecânica vetorial, Beer & Johnston,
                                        «Mecânica vetorial para engenheiros: estática», cap. 3, momento de uma força)

Pelo equilíbrio, F e M são o simétrico da resultante das cargas aplicadas. A origem padrão é a do modelo (0, 0, 0);
o TQS não diz em torno de que ponto soma os momentos (HIPÓTESE, D-727), e por isso o painel diz qual é a origem.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Somatorio:
    fx: float
    fy: float
    fz: float
    mx: float
    my: float
    mz: float
    apoios: int                       # nós com reação
    origem: tuple[float, float, float] = (0.0, 0.0, 0.0)

    def componentes(self) -> tuple[tuple[str, float, str], ...]:
        """(nome, valor interno, grandeza física) na ordem do painel do TQS."""
        return (("Fx", self.fx, "forca"), ("Fy", self.fy, "forca"), ("Fz", self.fz, "forca"),
                ("Mx", self.mx, "momento"), ("My", self.my, "momento"), ("Mz", self.mz, "momento"))


def somatorio(posicoes: dict[str, tuple[float, float, float]], reacoes: dict[str, tuple[float, ...]],
              origem: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> Somatorio:
    """F e M das reações (ver o cabeçalho). `posicoes`: nó → (x, y, z) em m; nós sem posição ficam de fora."""
    fx = fy = fz = mx = my = mz = 0.0
    n = 0
    ox, oy, oz = origem
    for no, r in reacoes.items():
        if no not in posicoes or not any(abs(c) > 0.0 for c in r[:6]):
            continue
        x, y, z = posicoes[no][0] - ox, posicoes[no][1] - oy, posicoes[no][2] - oz
        f1, f2, f3, m1, m2, m3 = (float(c) for c in r[:6])
        fx, fy, fz = fx + f1, fy + f2, fz + f3
        mx += m1 + (y * f3 - z * f2)                  # (p × f)x = y·fz − z·fy
        my += m2 + (z * f1 - x * f3)                  # (p × f)y = z·fx − x·fz
        mz += m3 + (x * f2 - y * f1)                  # (p × f)z = x·fy − y·fx
        n += 1
    return Somatorio(fx, fy, fz, mx, my, mz, n, tuple(map(float, origem)))


def do_snapshot(snap, reacoes: dict[str, tuple[float, ...]], origem=(0.0, 0.0, 0.0)) -> Somatorio:
    """O somatório com as posições dos nós do snapshot analítico."""
    return somatorio({no.id: (no.x, no.y, no.z) for no in snap.nos}, reacoes, origem)
