"""MET.33: a curva entre a alma e a mesa, ou entre as abas, nos perfis que a ligação guarda como chapas planas pelo plano médio.

Só o desenho a usa: a malha da análise continua nas chapas, sem os raios. Sem Qt. A seção do encontro fica no plano (x, y), com a origem no
cruzamento dos planos médios, x ao longo da mesa e y ao longo da alma, em m.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import NamedTuple

import numpy as np

from estructo.aco.secoes import SecaoAco
from estructo.modelo import perfis_metalicos as pf



class Curva(NamedTuple):
    """As curvas da seção da barra (m). `dobra`: o raio vai também por fora. MET.33b: `inclina` é quanto a mesa do U laminado engrossa para a
    alma, e `ponta` o raio da ponta da mesa ou da aba, por dentro."""
    raio: float = 0.0
    dobra: bool = False
    inclina: float = 0.0
    ponta: float = 0.0


def _arco(de: float, ate: float) -> np.ndarray:
    a = np.linspace(de, ate, max(1, math.ceil(math.degrees(abs(ate - de)) / pf.PASSO_DO_ARCO - 1e-9)) + 1)
    return np.column_stack([np.cos(a), np.sin(a)])


def da_secao(s: SecaoAco) -> Curva:
    """As curvas do perfil da barra."""
    p = pf.catalogo().get(s.nome[1:] if s.forma == "2L" else s.nome)
    if p is None:
        return Curva(s.raio)
    r, fora = pf.raios(p)
    dobra = p.familia in (pf.U_DOBRADO, pf.UE_DOBRADO)
    return Curva(r, dobra, pf.inclinacao_da_mesa(p) if p.familia == pf.U_LAMINADO else 0.0,
                 fora if p.familia in (pf.U_LAMINADO, pf.CANTONEIRA) else 0.0)


def da_ligacao(p) -> dict[str, Curva]:
    """As curvas de cada barra dos `Parametros` da ligação e as das cantoneiras dela, pelo nome."""
    barras = [b for b in (p.viga, p.pilar, p.contra and p.contra.segunda, *(d.barra for d in p.diagonais)) if b is not None]
    r = pf.raio_da_cantoneira(p.largura_chapa) / 1000
    aba = Curva(r, ponta=r / 2)
    raios = {**dict.fromkeys(("Cantoneira esq.", "Cantoneira dir."), aba), **{b.nome: da_secao(b.secao) for b in barras}}
    if p.assento is not None:                                # as cantoneiras de assento e de trava (MET.14k)
        from estructo.aco import ligacao_assento as ass
        if p.assento.duas:
            b = ass.outra_viga(p)
            raios[b.nome] = da_secao(b.secao)
        for nome, lado in ((ass.ASSENTO, min(p.assento.projecao, p.assento.altura)), (ass.TRAVA, p.assento.trava_aba)):
            r = pf.raio_da_cantoneira(lado) / 1000
            raios[nome] = Curva(r, ponta=r / 2)
    if p.emenda is not None and p.viga.secao.forma == "L":   # a barra que segue e a cobrejunta, da mesma aba (MET.14l)
        from estructo.aco import ligacao_emendas as le
        from estructo.aco.ligacao_tipos import OUTRO
        raios[p.viga.nome + OUTRO], r = da_secao(p.viga.secao), pf.raio_da_cantoneira(1000 * p.viga.secao.h) / 1000
        raios[le.COBREJUNTA] = Curva(r, ponta=r / 2)
    if p.outra is not None:                                  # a viga do outro lado do apoio (MET.29b)
        from estructo.aco.ligacao_tipos import OUTRO
        raios |= {nome + OUTRO: r for nome, r in da_ligacao(replace(p.outra, outra=None, pilar=None)).items()}
        raios[p.viga.nome + OUTRO] = da_secao(p.outra.viga.secao)
    return raios


def _centro(raio: float, tx: float, ty: float, inclina: float, sobe: float) -> np.ndarray:
    """O centro do arco tangente à face da alma e à da mesa."""
    return np.array([tx / 2 + raio, ty / 2 + sobe + raio * (math.hypot(1.0, inclina) - inclina)])


def celulas(raio: float, dobra: bool, tx: float, ty: float, quina: bool, inclina: float = 0.0, sobe: float = 0.0) -> list[np.ndarray]:
    """Os pedaços convexos (k, 2) que faltam às duas chapas no quadrante x, y > 0; `tx` e `ty` são as espessuras da alma e da mesa.
    `quina`: nenhuma das duas passa do encontro, e o canto de fora também falta. A face da mesa sai da alma `sobe` acima da
    espessura nominal e desce `inclina` (m/m)."""
    centro, arco = _centro(raio, tx, ty, inclina, sobe), _arco(math.pi, math.pi + math.atan2(1.0, inclina))
    dentro = centro + raio * arco
    if dobra:
        fora = centro + (raio + tx) * arco
        return [np.array([fora[k], fora[k + 1], dentro[k + 1], dentro[k]]) for k in range(len(arco) - 1)]
    r = [np.array([(tx / 2, ty / 2 + sobe), dentro[k + 1], dentro[k]]) for k in range(len(arco) - 1)] if raio > 0 else []
    return [*r, np.array([(-tx / 2, -ty / 2), (0, -ty / 2), (0, 0), (-tx / 2, 0)])] if quina else r


@dataclass
class Encontro:
    """A linha em que duas chapas de uma barra se cruzam. `dirs`: para cada chapa, os sentidos em que ela segue a partir da linha."""
    chapas: tuple[int, int]                                 # a que leva o desenho da curva (a alma) primeiro
    dirs: tuple[list[np.ndarray], list[np.ndarray]]
    raio: float
    dobra: bool
    quina: bool
    inclina: float = 0.0
    ponta: float = 0.0
    larguras: tuple[float, float] = (0.0, 0.0)              # de cada chapa, da linha até a borda livre

    def _sobe(self, t: tuple[float, float]) -> float:
        """Quanto a mesa que afina passa da espessura nominal, a do meio do trecho livre, na face da alma."""
        return self.inclina * (self.larguras[1] - t[0] / 2) / 2

    def face(self, k: int, x, t: tuple[float, float]):
        """Do plano médio à face de dentro da chapa `k`, à distância `x` da linha."""
        return t[k] / 2 + (self._sobe(t) - self.inclina * (x - t[0] / 2) if k else 0.0 * x)

    def centro(self, t: tuple[float, float]) -> np.ndarray:
        return _centro(self.raio, *t, self.inclina, self._sobe(t))

    def fim(self, k: int, t: tuple[float, float]) -> float:
        """A distância da linha em que a curva acaba na chapa `k`."""
        c = self.centro(t)
        return float(c[1] if k == 0 else c[0] - self.raio * self.inclina / math.hypot(1.0, self.inclina))

    def arco_da_ponta(self, k: int, t: tuple[float, float]) -> np.ndarray | None:
        """(n, 2) a curva da borda livre da chapa `k`, da face de dentro até a borda: (distância da linha, do plano médio); nada se não tem."""
        if not self.quina or self.ponta <= 0 or self.inclina and not k:
            return None
        m, fim = self.inclina if k else 0.0, self.larguras[k]
        r = min(self.ponta, 0.9 * float(t[k] / 2 + self.face(k, fim, t)))
        c = np.array([fim - r, self.face(k, fim - r, t) - r * math.hypot(1.0, m)])
        return c + r * _arco(math.atan2(1.0, m), 0.0)

    def secao(self, k: int, t: tuple[float, float]) -> np.ndarray | None:
        """(n, 2) a seção da chapa `k`, da linha à borda livre, quando ela não é um retângulo."""
        arco = self.arco_da_ponta(k, t)
        if arco is None:
            return None
        return np.array([(0.0, -t[k] / 2), (self.larguras[k], -t[k] / 2), *arco[::-1], (0.0, self.face(k, 0.0, t))])

    def recuo(self, k: int, t: tuple[float, float]) -> float:
        """Quanto a chapa `k` recua da linha para a dobra tomar o lugar dela."""
        return self.raio + t[1 - k] / 2 if self.dobra else 0.0

    def pedacos(self, t: tuple[float, float]) -> list[tuple[np.ndarray, np.ndarray, np.ndarray]]:
        """[(sentido x, sentido y, célula)] da curva inteira."""
        return [(dx, dy, c) for dy in self.dirs[0] for dx in self.dirs[1] for c in self.celulas(t)]

    def celulas(self, t: tuple[float, float], canto: bool = True) -> list[np.ndarray]:
        """`canto`: também o canto de fora da quina, que falta às chapas que param na linha."""
        return celulas(self.raio, self.dobra, *t, self.quina and canto, self.inclina, self._sobe(t))


def encontro(i: int, j: int, dirs_i: list, dirs_j: list, curva: Curva, outras: bool = False,
             larguras: tuple[float, float] = (0.0, 0.0)) -> Encontro | None:
    """O encontro das chapas `i` e `j`; nada quando não há o que desenhar. `outras`: há mais chapas da barra na mesma linha.
    No U laminado a primeira é a alma."""
    quina = len(dirs_i) == len(dirs_j) == 1 and not outras
    if not dirs_i or not dirs_j or (curva.raio <= 0 and not quina):
        return None
    if len(dirs_i) > len(dirs_j):
        i, j, dirs_i, dirs_j, larguras = j, i, dirs_j, dirs_i, larguras[::-1]
    so_na_quina = (curva.inclina, curva.ponta) if quina else (0.0, 0.0)
    return Encontro((i, j), (dirs_i, dirs_j), curva.raio, curva.dobra and quina, quina, *so_na_quina, larguras)
