"""Índice espacial em grade do editor 2D (P.1e3, ADR-0007). Sem Qt.

Guarda a caixa de cada objeto em células quadradas de lado fixo e responde quais objetos podem tocar uma caixa de
consulta (os das células que ela cobre, conferidos pela caixa). Serve para o snap olhar só os objetos perto do cursor:
com 16 mil traços, refazer as referências do desenho inteiro a cada edição custava ~40 ms e passava do limite de
100 ms por edição da condição de revisão do ADR-0007. Inserir e remover custam o número de células da caixa.
"""
from __future__ import annotations

import math

LADO_PADRAO = 0.5               # m: a ordem de grandeza de um detalhe ou de um vão de armadura
CELULAS_MAX = 4096              # objeto maior que isso (em células) vai para a lista dos grandes, sempre consultada


class IndiceEspacial:
    def __init__(self, lado: float = LADO_PADRAO) -> None:
        if not (math.isfinite(lado) and lado > 0):
            raise ValueError("o lado da célula deve ser positivo")
        self.lado = float(lado)
        self._celulas: dict[tuple[int, int], set[str]] = {}
        self._caixas: dict[str, tuple[float, float, float, float]] = {}
        self._grandes: set[str] = set()

    def __len__(self) -> int:
        return len(self._caixas)

    def __contains__(self, ident: str) -> bool:
        return ident in self._caixas

    def _faixa(self, caixa):
        x0, y0, x1, y1 = caixa
        return (math.floor(x0 / self.lado), math.floor(y0 / self.lado),
                math.floor(x1 / self.lado), math.floor(y1 / self.lado))

    def inserir(self, ident: str, caixa) -> None:
        """Põe (ou troca) o objeto com a caixa (xmin, ymin, xmax, ymax)."""
        self.remover(ident)
        caixa = tuple(float(v) for v in caixa)
        self._caixas[ident] = caixa
        i0, j0, i1, j1 = self._faixa(caixa)
        if (i1 - i0 + 1) * (j1 - j0 + 1) > CELULAS_MAX:
            self._grandes.add(ident)
            return
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                self._celulas.setdefault((i, j), set()).add(ident)

    def remover(self, ident: str) -> None:
        caixa = self._caixas.pop(ident, None)
        if caixa is None:
            return
        if ident in self._grandes:
            self._grandes.discard(ident)
            return
        i0, j0, i1, j1 = self._faixa(caixa)
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                celula = self._celulas.get((i, j))
                if celula is not None:
                    celula.discard(ident)
                    if not celula:
                        del self._celulas[(i, j)]

    def consultar(self, caixa) -> set[str]:
        """Os objetos cuja caixa toca a caixa de consulta (borda inclusive)."""
        x0, y0, x1, y1 = (float(v) for v in caixa)
        i0, j0, i1, j1 = self._faixa((x0, y0, x1, y1))
        candidatos = set(self._grandes)
        if (i1 - i0 + 1) * (j1 - j0 + 1) > len(self._celulas):
            for chave, ids in self._celulas.items():
                if i0 <= chave[0] <= i1 and j0 <= chave[1] <= j1:
                    candidatos |= ids
        else:
            for i in range(i0, i1 + 1):
                for j in range(j0, j1 + 1):
                    candidatos |= self._celulas.get((i, j), set())
        return {k for k in candidatos
                if (c := self._caixas[k])[0] <= x1 and c[2] >= x0 and c[1] <= y1 and c[3] >= y0}
