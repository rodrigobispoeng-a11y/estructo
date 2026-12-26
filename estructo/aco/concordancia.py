"""MET.33: a curva entre a alma e a mesa, ou entre as abas, nos perfis que a ligação guarda como chapas planas pelo plano médio.

Só o desenho a usa: a malha da análise continua nas chapas, sem os raios. Sem Qt. A seção do encontro fica no plano (x, y), com a origem no
cruzamento dos planos médios, x ao longo da mesa e y ao longo da alma, em m.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco.secoes import SecaoAco
from estructo.modelo import perfis_metalicos as pf

VIVO = (0.0, False)
_ANGULOS = np.linspace(math.pi, 1.5 * math.pi, math.ceil(90 / pf.PASSO_DO_ARCO) + 1)
_ARCO = np.column_stack([np.cos(_ANGULOS), np.sin(_ANGULOS)])


def da_secao(s: SecaoAco) -> tuple[float, bool]:
    """(raio de dentro, m; se é dobra, com o raio também por fora) do perfil da barra."""
    p = pf.catalogo().get(s.nome[1:] if s.forma == "2L" else s.nome)
    return (pf.raios(p)[0], p.familia in (pf.U_DOBRADO, pf.UE_DOBRADO)) if p is not None else (s.raio, False)


def da_ligacao(p) -> dict[str, tuple[float, bool]]:
    """O raio de cada barra dos `Parametros` da ligação e o das cantoneiras dela, pelo nome."""
    barras = [b for b in (p.viga, p.pilar, *(d.barra for d in p.diagonais)) if b is not None]
    aba = (pf.raio_da_cantoneira(p.largura_chapa) / 1000, False)
    raios = {**dict.fromkeys(("Cantoneira esq.", "Cantoneira dir."), aba), **{b.nome: da_secao(b.secao) for b in barras}}
    if p.outra is not None:                                  # a viga do outro lado do apoio (MET.29b)
        from estructo.aco.ligacao_tipos import OUTRO
        raios |= {nome + OUTRO: r for nome, r in da_ligacao(replace(p.outra, outra=None, pilar=None)).items()}
        raios[p.viga.nome + OUTRO] = da_secao(p.outra.viga.secao)
    return raios


def celulas(raio: float, dobra: bool, tx: float, ty: float, quina: bool) -> list[np.ndarray]:
    """Os pedaços convexos (k, 2) que faltam às duas chapas no quadrante x, y > 0; `tx` e `ty` são as espessuras da alma e da mesa.
    `quina`: nenhuma das duas passa do encontro, e o canto de fora também falta."""
    centro = np.array([tx / 2 + raio, ty / 2 + raio])
    dentro = centro + raio * _ARCO
    if dobra:
        fora = centro + (raio + tx) * _ARCO
        return [np.array([fora[k], fora[k + 1], dentro[k + 1], dentro[k]]) for k in range(len(_ARCO) - 1)]
    r = [np.array([(tx / 2, ty / 2), dentro[k + 1], dentro[k]]) for k in range(len(_ARCO) - 1)] if raio > 0 else []
    return [*r, np.array([(-tx / 2, -ty / 2), (0, -ty / 2), (0, 0), (-tx / 2, 0)])] if quina else r


@dataclass
class Encontro:
    """A linha em que duas chapas de uma barra se cruzam. `dirs`: para cada chapa, os sentidos em que ela segue a partir da linha."""
    chapas: tuple[int, int]                                 # a que leva o desenho da curva (a alma) primeiro
    dirs: tuple[list[np.ndarray], list[np.ndarray]]
    raio: float
    dobra: bool
    quina: bool

    def recuo(self, k: int, t: tuple[float, float]) -> float:
        """Quanto a chapa `k` recua da linha para a dobra tomar o lugar dela."""
        return self.raio + t[1 - k] / 2 if self.dobra else 0.0

    def pedacos(self, t: tuple[float, float]) -> list[tuple[np.ndarray, np.ndarray, np.ndarray]]:
        """[(sentido x, sentido y, célula)] da curva inteira."""
        return [(dx, dy, c) for dy in self.dirs[0] for dx in self.dirs[1] for c in celulas(self.raio, self.dobra, t[0], t[1], self.quina)]


def encontro(i: int, j: int, dirs_i: list, dirs_j: list, raio: tuple[float, bool], outras: bool = False) -> Encontro | None:
    """O encontro das chapas `i` e `j`; nada quando não há o que desenhar. `outras`: há mais chapas da barra na mesma linha."""
    quina = len(dirs_i) == len(dirs_j) == 1 and not outras
    if not dirs_i or not dirs_j or (raio[0] <= 0 and not quina):
        return None
    if len(dirs_i) > len(dirs_j):
        i, j, dirs_i, dirs_j = j, i, dirs_j, dirs_i
    return Encontro((i, j), (dirs_i, dirs_j), raio[0], raio[1] and quina, quina)
