"""AS.2o (D-4169): o que é a peça de vários perfis soldados que o IFC traz inteira: escada, treliça ou outra. Só o nome dela nas listas. Sem Qt.

O arquivo não diz o que a peça é. A escada tem degraus, que sobem de um em um, ou duas longarinas de rampa lado a lado; a treliça tem diagonais que vão de uma
barra a outra no mesmo plano. Tudo no lugar da peça no edifício, em mm.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations, pairwise

import numpy as np

from estructo.aco.pecas_exatas import eixo_do_perfil
from estructo.modelo import pecas_detalhadas as pd

ESCADA, TRELICA, OUTRA = pd.ESCADA, "Treliça", pd.AVULSA
DEGRAUS = 3
ESPELHO, PISO = (100.0, 400.0), 400.0        # a subida de um degrau ao outro e o maior avanço; na marinheiro ele é zero
GIRO = 0.7                                   # cosseno: o que o avanço vira de um degrau ao outro na helicoidal
SEM_AVANCO = 100.0                           # menos que isto é marinheiro
LARGURA, ALTURA = 300.0, 250.0               # do degrau: a menor largura e a maior altura do corpo dele
DA_MARINHEIRO = (250.0, 900.0)               # o comprimento do degrau dela; o do guarda-corpo e do portão é maior
MONTANTE = 2.5                               # vezes o degrau: a menor altura dos dois montantes da marinheiro
DE_RAMPA = (25.0, 50.0)                      # graus da longarina
ENTRE_LONGARINAS = (400.0, 3500.0)
DE_LANCE = 1800.0                            # mm: a menor longarina
QUASE_A_MAIOR = 0.9                          # a longarina é das barras mais compridas da peça; a escora de um consolo, não
OBLIQUA = (15.0, 75.0)                       # graus da diagonal com o banzo
DE_NO = 300.0                                # a ponta da diagonal para antes do nó, na chapa dele
DA_ALTURA = 0.5                              # a diagonal cruza pelo menos esta parte da altura; a mão-francesa, não
NO_PLANO = 200.0
DE_PRUMO = 0.98


@dataclass(frozen=True)
class _Barra:
    a: np.ndarray
    b: np.ndarray

    @property
    def comprimento(self) -> float:
        return float(np.linalg.norm(self.b - self.a))

    @property
    def direcao(self) -> np.ndarray:
        return (self.b - self.a) / self.comprimento

    def longe(self, ponto) -> float:
        t = np.clip((ponto - self.a) @ self.direcao, 0.0, self.comprimento)
        return float(np.linalg.norm(ponto - self.a - t * self.direcao))


def nome(peca: pd.PecaDetalhada) -> str:
    """Pilar, viga, escada, treliça ou avulsa. A de um perfil só é o que a leitura disse; a avulsa, o que o arquivo diz que ela é (AS.2y)."""
    o_que = _nome(peca)
    return peca.nome or o_que if o_que == OUTRA else o_que


def _nome(peca: pd.PecaDetalhada) -> str:
    if peca.elemento in (pd.PILAR, pd.VIGA) or not peca.partes or peca.partes[0].tipo != pd.PERFIL or sum(p.tipo == pd.PERFIL for p in peca.partes) < 2:
        return peca.elemento
    R = peca.lugares[0].R if peca.lugares else np.eye(3)
    corpos = [(p, faces) for p in peca.partes if p.tipo in (pd.PERFIL, pd.CHAPA) and (faces := [np.asarray(f, float) @ R.T for f in p.faces if len(f)])]
    barras = [x for p, faces in corpos if p.tipo == pd.PERFIL and (x := _barra(faces)).comprimento > 1.0]
    if len(barras) < 2:
        return peca.elemento
    if _degraus(corpos) or _marinheiro(barras) or _longarinas(barras) and not _trelica(barras, de_prumo=True):
        return ESCADA
    return TRELICA if _trelica(barras) else OUTRA


def _barra(faces) -> _Barra:
    """O eixo do perfil, pelo meio da caixa dele; no calandrado, a corda."""
    d = eixo_do_perfil(faces)
    lado = np.cross(d, np.eye(3)[int(np.argmin(np.abs(d)))])
    lado /= np.linalg.norm(lado)
    M = np.column_stack([d, lado, np.cross(d, lado)])
    q = np.vstack(faces) @ M
    lo, hi = q.min(0), q.max(0)
    meio = (lo + hi) / 2
    return _Barra(M @ np.array([lo[0], *meio[1:]]), M @ np.array([hi[0], *meio[1:]]))


def _sobem(meios: list[np.ndarray], avanco: tuple[float, float]) -> bool:
    """Os corpos iguais sobem de um em um, com o mesmo espelho e o mesmo piso."""
    meios = sorted(meios, key=lambda c: c[2])
    seguidos = []
    for d in (b - a for a, b in pairwise(meios) if b[2] - a[2] > 1.0):
        piso = float(np.hypot(*d[:2]))
        if not (ESPELHO[0] <= d[2] <= ESPELHO[1] and avanco[0] <= piso <= avanco[1]):
            seguidos = []
            continue
        era = seguidos[-1] if seguidos else d
        do_era = float(np.hypot(*era[:2]))
        igual = abs(d[2] - era[2]) < 20.0 and abs(piso - do_era) < 20.0 and (piso <= SEM_AVANCO or d[:2] @ era[:2] > GIRO * piso * do_era)
        seguidos = [*seguidos, d] if igual else [d]
        if len(seguidos) >= DEGRAUS - 1:
            return True
    return False


def _degraus(corpos) -> bool:
    iguais = defaultdict(list)
    for p, faces in corpos:
        q = np.vstack(faces)
        lo, hi = q.min(0), q.max(0)
        if np.hypot(*(hi - lo)[:2]) >= LARGURA and hi[2] - lo[2] <= ALTURA:
            iguais[p.tipo, p.nome].append((lo + hi) / 2)
    return any(_sobem(x, (SEM_AVANCO, PISO)) for meios in iguais.values() for x in (meios, _por_nivel(meios)))


def _por_nivel(meios: list[np.ndarray]) -> list[np.ndarray]:
    """Um ponto por nível: o degrau de duas cantoneiras, a da frente e a de trás."""
    niveis = defaultdict(list)
    for c in meios:
        niveis[round(float(c[2]) / 5.0)].append(c)
    return [np.mean(x, axis=0) for x in niveis.values()]


def _marinheiro(barras: list[_Barra]) -> bool:
    """Degraus curtos um em cima do outro, entre dois montantes de prumo."""
    degraus = [x for x in barras if abs(x.direcao[2]) < 0.1 and DA_MARINHEIRO[0] <= x.comprimento <= DA_MARINHEIRO[1]]
    if len(degraus) < DEGRAUS:
        return False
    alto = MONTANTE * max(x.comprimento for x in degraus)
    fora = np.cross(degraus[0].direcao, (0.0, 0.0, 1.0))
    obliquas = [x for x in barras if 0.2 < abs(x.direcao[2]) < DE_PRUMO and abs(x.direcao @ fora) < 0.2]             # no plano dos degraus: é treliça em pé
    return not obliquas and sum(abs(x.direcao[2]) > DE_PRUMO and x.comprimento >= alto for x in barras) >= 2 and _sobem([(x.a + x.b) / 2 for x in degraus], (0.0, SEM_AVANCO))


def _longarinas(barras: list[_Barra]) -> bool:
    """Dois perfis de rampa iguais, lado a lado: a escada com os degraus aparafusados, que vêm noutras peças."""
    maior = max(x.comprimento for x in barras)
    rampa = [x for x in barras if x.comprimento >= max(DE_LANCE, QUASE_A_MAIOR * maior) and DE_RAMPA[0] <= _graus(abs(x.direcao[2]), seno=True) <= DE_RAMPA[1]]
    for x, y in combinations(rampa, 2):
        d = (y.a + y.b - x.a - x.b) / 2
        if abs(x.direcao @ y.direcao) > 0.999 and abs(x.comprimento - y.comprimento) < 50.0 and abs(d[2]) < 50.0 and abs(d @ x.direcao) < 50.0 \
                and ENTRE_LONGARINAS[0] <= np.linalg.norm(d) <= ENTRE_LONGARINAS[1]:
            return True
    return False


def _trelica(barras: list[_Barra], de_prumo: bool = False) -> bool:
    """Duas diagonais ou mais, cada uma de uma barra a outra no plano dela com o banzo. `de_prumo`: só as dos planos de prumo, que
    o X entre as longarinas da escada não é."""
    # o banzo é da direção que soma mais; a mais comprida de um quadro pode ser a única diagonal dele
    banzo = max(barras, key=lambda x: (round(sum(y.comprimento ** 1.5 for y in barras if abs(x.direcao @ y.direcao) > 0.996)), x.comprimento))
    quantas = 0
    for x in barras:
        if x is banzo or abs(x.direcao[2]) > DE_PRUMO or not OBLIQUA[0] <= _graus(abs(x.direcao @ banzo.direcao)) <= OBLIQUA[1]:
            continue                                         # de prumo num perfil inclinado: o montante do guarda-corpo da escada
        n = np.cross(banzo.direcao, x.direcao)
        n /= np.linalg.norm(n)
        if de_prumo and abs(n[2]) > 0.1:
            continue
        no_plano = [y for y in barras if y is not x and abs(y.direcao @ n) < 0.1 and abs((y.a - x.a) @ n) < NO_PLANO]
        if not any(y is banzo for y in no_plano):
            continue
        acima = np.cross(n, banzo.direcao)
        alturas = [float(p @ acima) for y in (*no_plano, x) for p in (y.a, y.b)]
        cruza = abs(float((x.b - x.a) @ acima)) >= DA_ALTURA * (max(alturas) - min(alturas))
        nas_pontas = [{id(y) for y in no_plano if y.longe(p) < min(DE_NO, x.comprimento / 3)} for p in (x.a, x.b)]
        quantas += cruza and all(nas_pontas) and len(nas_pontas[0] | nas_pontas[1]) > 1
    return quantas >= 2


def _graus(v: float, seno: bool = False) -> float:
    v = min(v, 1.0)
    return float(np.degrees(np.arcsin(v) if seno else np.arccos(v)))
