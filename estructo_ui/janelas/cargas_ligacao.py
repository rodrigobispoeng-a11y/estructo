"""MET.13e e MET.13f: as cargas do caso em 3D na ligação metálica e a reação nas barras presas: setas da normal e dos cortantes e arcos com seta
dos fletores e do torsor.

Sem Qt. A seta aponta para onde a barra puxa ou empurra a ligação, e o arco gira pela regra da mão direita nos eixos da barra
(convenção de `ligacao_mef.Extremo`: N positivo é tração, My positivo traciona o lado +z). Tudo fica na seção em que a barra foi cortada, que é
onde a análise aplica as cargas; os esforços são dados na ligação, e o momento chega ao corte somado do que o cortante faz até lá.
A reação segue a mesma convenção: é o que o resto da barra presa aplica na ligação, no corte dela, e com as cargas fecha o equilíbrio.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from estructo.aco import ligacao_mef as lm

ESFORCOS = ("N", "Vy", "Vz", "Mx", "My", "Mz")
NORMAL, CORTANTES, MOMENTOS, REACAO = TIPOS = ("Normal", "Cortantes", "Fletores e torsor", "Reação nas barras presas")
CORES = {NORMAL: (0.02, 0.27, 0.62), CORTANTES: (0.76, 0.05, 0.42), MOMENTOS: (0.40, 0.17, 0.72), REACAO: (0.42, 0.25, 0.08)}      # fora das cores do aproveitamento
TAMANHO = 0.20                              # da maior seta, fração da maior medida da ligação
MENOR = 0.45                                # a menor seta, fração da maior: carga pequena continua legível
NULA = 1e-6                                 # kN, kN·m
DESPREZIVEL = 0.01                          # reação menor que isto da maior carga ou reação não se desenha: é a folga da análise
LADOS, VOLTA = 16, 1.45 * np.pi             # faces do tubo e abertura do arco


@dataclass
class Carga:
    barra: str
    esforco: str                                            # N, Vy, Vz, Mx, My ou Mz
    valor: float                                            # kN ou kN·m na seção de corte
    dado: float                                             # o mesmo esforço no ponto em que foi dado, como na tabela; na reação, igual a `valor`
    tipo: str
    p: np.ndarray                                           # (n, 3)
    faces: np.ndarray                                       # (m, 4)
    texto: np.ndarray                                       # (3,), onde vai o valor
    direcao: np.ndarray                                     # (3,), da força, ou do vetor do momento
    corte: np.ndarray                                       # (3,), o centro da seção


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
           medida: float | None = None, reacoes: list[tuple[lm.Extremo, np.ndarray]] = ()) -> list[Carga]:
    """As do `caso`, uma por esforço que não é nulo, em todas as barras carregadas. `parcela` da carga encolhe as setas e os valores;
    `u` e `escala` são os da deformada, que elas acompanham; `medida` (m), a do que se vê, dá o tamanho delas; `reacoes`: as barras presas com
    a de cada uma nesta parcela, de `lm.reacao`."""
    barras = [(x, np.asarray(e, float), lm.no_corte(x, e)) for x in g.extremos if not x.preso and (e := x.esforcos.get(caso))]
    if not barras or parcela <= 0:
        return []
    L = TAMANHO * (medida or float((nos.max(axis=0) - nos.min(axis=0)).max()))
    barras += [(x, e / parcela, e / parcela) for x, e in reacoes]                            # como na carga toda, para o tamanho seguir o das cargas
    maior = [max(max(float(np.abs(e[k]).max()) for *_, e in barras), NULA) for k in (slice(0, 3), slice(3, 6))]
    r, saida = 0.026 * L, []
    for x, dados, e in barras:
        eixos = np.asarray(x.eixos, float)
        corte = x.origem if u is None or not escala else x.origem + escala * u[int(np.argmin(((nos - x.origem) ** 2).sum(axis=1))), :3]
        for k, v in enumerate(e):
            if abs(v) <= (max(NULA, DESPREZIVEL * maior[k // 3]) if x.preso else NULA):
                continue
            eixo, sentido = eixos[k % 3], np.sign(v) * eixos[k % 3]
            tam = L * parcela * (MENOR + (1 - MENOR) * abs(v) / maior[k // 3])
            if k == 0:                                      # tração sai da seção; compressão chega nela
                perto, longe = corte + 0.06 * L * eixo, corte + (0.06 * L + tam) * eixo
                p, f = _seta(*((perto, longe) if v > 0 else (longe, perto)), r)
                texto = longe + 0.08 * L * eixo
            elif k < 3:
                p, f = _seta(corte, corte + tam * sentido, r)
                texto = corte + (tam + 0.08 * L) * sentido
            else:
                meio = {3: eixos[2] - eixos[1], 4: eixos[0] + eixos[2], 5: eixos[0] - eixos[1]}[k] / 2 ** 0.5
                raio = (0.5 if k == 3 else 0.62) * tam
                p, f = _arco(corte, sentido, meio, raio, r)
                texto = corte + (raio + 0.08 * L) * meio
            saida.append(Carga(x.barra, ESFORCOS[k], float(v) * parcela, float(dados[k]) * parcela,
                               REACAO if x.preso else NORMAL if k == 0 else CORTANTES if k < 3 else MOMENTOS, p, f, texto, sentido, corte))
    return saida
