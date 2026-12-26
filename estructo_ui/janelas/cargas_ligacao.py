"""MET.13e: as cargas do caso em 3D na ligação metálica: setas da normal e dos cortantes e arcos com seta dos fletores e do torsor.

Sem Qt. A seta aponta para onde a barra puxa ou empurra a ligação, e o arco gira pela regra da mão direita nos eixos da barra
(convenção de `ligacao_mef.Extremo`: N positivo é tração, My positivo traciona o lado +z). Os cortantes e os fletores ficam no ponto onde
foram dados; a normal e o torsor, que não mudam ao correr no eixo da barra, vão para a ponta dela, fora das chapas.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from estructo.aco import ligacao_mef as lm

ESFORCOS = ("N", "Vy", "Vz", "Mx", "My", "Mz")
NORMAL, CORTANTES, MOMENTOS = TIPOS = ("Normal", "Cortantes", "Fletores e torsor")
CORES = {NORMAL: (0.02, 0.27, 0.62), CORTANTES: (0.76, 0.05, 0.42), MOMENTOS: (0.40, 0.17, 0.72)}      # fora das cores do aproveitamento
TAMANHO = 0.30                              # da maior seta, fração da maior medida da ligação
MENOR = 0.45                                # a menor seta, fração da maior: carga pequena continua legível
NULA = 1e-6                                 # kN, kN·m
LADOS, VOLTA = 16, 1.45 * np.pi             # faces do tubo e abertura do arco


@dataclass
class Carga:
    barra: str
    esforco: str                                            # N, Vy, Vz, Mx, My ou Mz
    valor: float                                            # kN ou kN·m, com o sinal da tabela
    tipo: str
    p: np.ndarray                                           # (n, 3)
    faces: np.ndarray                                       # (m, 4)
    texto: np.ndarray                                       # (3,), onde vai o valor
    direcao: np.ndarray                                     # (3,), da força, ou do vetor do momento


def _tubo(centros, raios, a, b) -> tuple[np.ndarray, np.ndarray]:
    """Anéis de raio `raios` em volta de `centros`, no plano de `a` e `b` de cada um."""
    ang = 2 * np.pi * np.arange(LADOS) / LADOS
    p = centros[:, None] + raios[:, None, None] * (np.cos(ang)[None, :, None] * a[:, None] + np.sin(ang)[None, :, None] * b[:, None])
    i = (np.arange(len(centros) - 1)[:, None] * LADOS + np.arange(LADOS)).ravel()
    j = (np.arange(len(centros) - 1)[:, None] * LADOS + (np.arange(LADOS) + 1) % LADOS).ravel()
    return p.reshape(-1, 3), np.column_stack([i, j, j + LADOS, i + LADOS])


def _seta(de: np.ndarray, para: np.ndarray, r: float) -> tuple[np.ndarray, np.ndarray]:
    eixo = (para - de) / np.linalg.norm(para - de)
    a = np.cross(eixo, np.eye(3)[int(np.argmin(np.abs(eixo)))])
    a /= np.linalg.norm(a)
    r = min(r, 0.075 * float(np.linalg.norm(para - de)))    # com pouca carga a ponta encolhe junto e não passa da metade da seta
    base = para - 6.5 * r * eixo
    c = np.array([de, de, base, base, para])
    return _tubo(c, np.array([0, r, r, 2.4 * r, 0]), np.tile(a, (5, 1)), np.tile(np.cross(eixo, a), (5, 1)))


def _arco(centro: np.ndarray, w: np.ndarray, meio: np.ndarray, raio: float, r: float) -> tuple[np.ndarray, np.ndarray]:
    """Gira em torno de `w` pela mão direita, com o meio do arco na direção `meio`."""
    r = min(r, raio / 6.5)                                  # a ponta não passa de 1 rad: maior, o corpo giraria ao contrário
    lado, ponta = np.cross(w, meio), 6.5 * r / raio
    t = np.linspace(-VOLTA / 2, VOLTA / 2 - ponta, 40)
    t = np.concatenate([t[:1], t, t[-1:], [VOLTA / 2]])
    raios = np.concatenate([[0.0], np.full(40, r), [2.4 * r, 0.0]])
    fora = np.cos(t)[:, None] * meio + np.sin(t)[:, None] * lado
    return _tubo(centro + raio * fora, raios, fora, np.tile(w, (len(t), 1)))


def cargas(g: lm.Ligacao, nos: np.ndarray, caso: str, parcela: float = 1.0, u: np.ndarray | None = None, escala: float = 0.0,
           medida: float | None = None) -> list[Carga]:
    """As do `caso`, uma por esforço que não é nulo, em todas as barras carregadas. `parcela` da carga encolhe as setas e os valores;
    `u` e `escala` são os da deformada, que elas acompanham; `medida` (m), a do que se vê, dá o tamanho delas."""
    barras = [(x, np.asarray(x.esforcos.get(caso, ()) or np.zeros(6), float)) for x in g.extremos if not x.preso]
    if not barras or parcela <= 0:
        return []
    L = TAMANHO * (medida or float((nos.max(axis=0) - nos.min(axis=0)).max()))
    maior = [max(max(float(np.abs(e[k]).max()) for _, e in barras), NULA) for k in (slice(0, 3), slice(3, 6))]
    r, saida = 0.026 * L, []

    def no_lugar(c: np.ndarray) -> np.ndarray:
        return c if u is None or not escala else c + escala * u[int(np.argmin(((nos - c) ** 2).sum(axis=1))), :3]
    for x, e in barras:
        eixos = np.asarray(x.eixos, float)
        aplicacao = x.origem if x.aplicacao is None else np.asarray(x.aplicacao, float)
        ponta = no_lugar(aplicacao + eixos[0] * (eixos[0] @ (x.origem - aplicacao)))
        aplicacao = no_lugar(aplicacao)
        for k, v in enumerate(e):
            if abs(v) <= NULA:
                continue
            eixo, sentido = eixos[k % 3], np.sign(v) * eixos[k % 3]
            tam = L * parcela * (MENOR + (1 - MENOR) * abs(v) / maior[k // 3])
            if k == 0:                                      # tração sai da ponta da barra; compressão chega nela
                perto, longe = ponta + 0.06 * L * eixo, ponta + (0.06 * L + tam) * eixo
                p, f = _seta(*((perto, longe) if v > 0 else (longe, perto)), r)
                texto = longe + 0.08 * L * eixo
            elif k < 3:
                p, f = _seta(aplicacao, aplicacao + tam * sentido, r)
                texto = aplicacao + (tam + 0.08 * L) * sentido
            else:
                outros = {3: (eixos[2] - eixos[1]), 4: (eixos[0] + eixos[2]), 5: (eixos[0] - eixos[1])}[k] / 2 ** 0.5
                centro, raio = (ponta if k == 3 else aplicacao), (0.62 if k != 3 else 0.5) * tam
                p, f = _arco(centro, sentido, outros, raio, r)
                texto = centro + (raio + 0.08 * L) * outros
            saida.append(Carga(x.barra, ESFORCOS[k], float(v) * parcela, NORMAL if k == 0 else CORTANTES if k < 3 else MOMENTOS, p, f, texto, sentido))
    return saida
