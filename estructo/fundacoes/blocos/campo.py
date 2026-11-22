"""Q.7: dados do visualizador do campo de tensões do bloco sólido (R5). Sem Qt e sem VTK: só arrays, para a tela
desenhar (`estructo_ui/blocos/campo_tensoes.py`) e para os testes. kN, m; tensões em MPa (tração > 0).

Campos (como as telas de referência do All-Block, pasta privada REF-BLOCOS/visual-allblock):
- "σ3": compressão no concreto (menor tensão principal, mostrada em módulo, MPa);
- "σ1": tração no concreto (maior tensão principal, MPa);
- "σx", "σy", "σz", "τxz", "τyz": componentes;
- "von Mises": tensão equivalente (só como indicador de concentração).
Tensões principais por elemento (no centro): direção e valor de σ1 e σ3, para os traços.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from estructo.fundacoes.blocos import solido as so

CAMPOS = ("σ3", "σ1", "σx", "σy", "σz", "τxz", "τyz", "von Mises")
NOMES = {"σ3": "Compressão no concreto, σ3 (MPa)", "σ1": "Tração no concreto, σ1 (MPa)",
         "σx": "Tensão normal σx (MPa)", "σy": "Tensão normal σy (MPa)", "σz": "Tensão normal σz (MPa)",
         "τxz": "Cisalhamento τxz (MPa)", "τyz": "Cisalhamento τyz (MPa)", "von Mises": "von Mises (MPa)"}
VTK_DE_NAT = (0, 1, 3, 2, 4, 5, 7, 6)      # vértices do hexaedro na ordem do VTK a partir da ordem natural


def _tensor(s: np.ndarray) -> np.ndarray:
    """(n, 6) Voigt (xx, yy, zz, xy, yz, zx) → (n, 3, 3)."""
    t = np.zeros((len(s), 3, 3))
    t[:, 0, 0], t[:, 1, 1], t[:, 2, 2] = s[:, 0], s[:, 1], s[:, 2]
    t[:, 0, 1] = t[:, 1, 0] = s[:, 3]
    t[:, 1, 2] = t[:, 2, 1] = s[:, 4]
    t[:, 0, 2] = t[:, 2, 0] = s[:, 5]
    return t


def valores(s: np.ndarray, campo: str) -> np.ndarray:
    """Valor do campo (MPa) a partir das tensões (n, 6) em kPa."""
    s = np.asarray(s, float) / 1000.0
    if campo in ("σ1", "σ3"):
        ev = np.linalg.eigvalsh(_tensor(s))
        return ev[:, 2] if campo == "σ1" else -np.minimum(ev[:, 0], 0.0)
    j = {"σx": 0, "σy": 1, "σz": 2, "τxz": 5, "τyz": 4}.get(campo)
    if j is not None:
        return s[:, j]
    if campo == "von Mises":
        return np.sqrt(0.5 * ((s[:, 0] - s[:, 1]) ** 2 + (s[:, 1] - s[:, 2]) ** 2 + (s[:, 2] - s[:, 0]) ** 2)
                       + 3 * (s[:, 3] ** 2 + s[:, 4] ** 2 + s[:, 5] ** 2))
    raise ValueError(f"campo desconhecido: {campo}")


@dataclass
class Campo:
    pontos: np.ndarray              # (nn, 3) nós de canto (m)
    hexaedros: np.ndarray           # (ne, 8) índices em `pontos`, ordem do VTK
    deslocamentos: np.ndarray       # (nn, 3) m
    tensoes: np.ndarray             # (nn, 6) kPa, média nodal
    centros: np.ndarray             # (ne, 3)
    tensoes_centro: np.ndarray      # (ne, 6) kPa

    def valores(self, campo: str) -> np.ndarray:
        return valores(self.tensoes, campo)

    def principais_centro(self) -> tuple[np.ndarray, np.ndarray]:
        """(valores (ne, 3) crescentes em MPa, direções (ne, 3, 3), coluna k = direção do valor k)."""
        ev, vec = np.linalg.eigh(_tensor(self.tensoes_centro / 1000.0))
        return ev, vec

    def extremo(self, campo: str) -> tuple[int, float]:
        """(índice do ponto, valor) do máximo do campo (o maior módulo, no cisalhamento)."""
        v = self.valores(campo)
        i = int(np.argmax(np.abs(v) if campo.startswith("τ") else v))
        return i, float(v[i])


def montar(r: so.ResultadoSolido) -> Campo:
    m = r.malha
    cantos = m.elementos[:, :8]
    usados = np.unique(cantos)
    novo = -np.ones(len(m.nos), dtype=int)
    novo[usados] = np.arange(len(usados))
    hexa = novo[cantos][:, list(VTK_DE_NAT)]
    u = r.u.reshape(-1, 3)
    centros = m.nos[m.elementos[:, :8]].mean(axis=1)
    # tensão no centro do elemento (ξ = η = ζ = 0) direto do campo de deslocamentos
    D = so.matriz_d(r.modulo, r.nu)
    _N, dN = so.forma((0.0, 0.0, 0.0))
    sc = np.zeros((len(m.elementos), 6))
    for e in range(len(m.elementos)):
        dx, dy, dz = m.tamanho(e)
        B = so.matriz_b(dN * np.array([2 / dx, 2 / dy, 2 / dz]))
        gl = (3 * m.elementos[e][:, None] + np.arange(3)).ravel()
        sc[e] = D @ (B @ r.u[gl])
    return Campo(m.nos[usados], hexa, u[usados], r.tensoes[usados], centros, sc)
