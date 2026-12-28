"""AS.10f: torção das barras abertas e dos tubos com força axial, flexão e cortante (NBR 8800:2024, 5.5.2; D-3813). Sem Qt.

Na seção aberta a tensão depende de quem segura o giro e o empenamento nas pontas, que o modelo não sabe. A conta usa um limite que vale para qualquer
ponta. Com u = φ′ e a² = E·Cw/(G·J), a torção de Vlasov fica u − a²·u″ = T(x)/(G·J). Se |T| ≤ T* na peça toda, com a ponta livre para empenar (u′ = 0) ou
presa (u = 0), então |G·J·u| ≤ T* e o bimomento |E·Cw·u′| ≤ a·T*. O que sobra para o empenamento, T − G·J·u, não passa de 2·T*.

Forças em kN e kN·m; seções em m.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from itertools import product

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import monossimetricas as ms
from estructo.aco.materiais import E, G, GAMA_A1, Aco
from estructo.aco.parede_fina import propriedades_linha_media
from estructo.aco.quadro_da_escada import _hermite, _saint_venant
from estructo.aco.secoes import SecaoAco, linha_media_u

ABERTAS, TUBOS = ("I", "U", "Ue"), ("TR", "TC")
SEM_EFEITO = 0.20                        # de TRd: abaixo disso 5.5.2.2 dispensa a torção do tubo
MINIMA = 0.01                            # da tensão resistente: abaixo disto a torção do pórtico não entra na viga aberta (D-3777)
MAIOR = 0.95                             # teto do que amplia o empenamento: daí para cima a flexão sozinha já quase não passa


def tem_conta(s: SecaoAco) -> bool:
    return s.forma in TUBOS or s.forma in ABERTAS and len(set(s.mesas)) < 2


def centro_de_torcao(s: SecaoAco) -> float:
    """m, na largura, do meio da caixa da seção ao centro de torção; a alma do U fica do lado negativo."""
    return s.xg + s.x0 - s.b / 2 if s.forma in ("U", "Ue") else 0.0


def maior_torcao(t: np.ndarray, pontas, aplicados=()) -> float:
    """O T* de um elemento, de `t`: caso × estação, com `pontas` as estações dos extremos dele. Além da divisão entre as pontas que o pórtico dá, a de uma delas
    sem segurar nada: a outra leva tudo. `aplicados`: [(posição, torque por caso)] da escada nele, que chegam inteiros a uma ponta se as peças que o pórtico liga no
    meio, como a corrente, não segurarem o giro."""
    maior = max(float(np.abs(t).max()), *(float(np.abs(t - t[:, [k]]).max()) for k in pontas))
    if aplicados:
        soma = np.cumsum([q for _s, q in sorted(aplicados, key=lambda a: a[0])], axis=0)
        maior = max(maior, float(np.abs(soma).max()), float(np.abs(soma[-1] - soma).max()))
    return maior


@dataclass(frozen=True)
class PorTorcao:
    """Tensões em MPa para T* = 1 kN·m."""
    normal: float                        # do bimomento
    corte: float                         # de Saint-Venant mais a do empenamento
    a: float                             # m
    por_bimomento: float = 0.0           # MPa para 1 kN·m²
    livre: float = 0.0                   # MPa para 1 kN·m de Saint-Venant
    empenada: float = 0.0                # MPa para 1 kN·m do empenamento


@lru_cache(maxsize=4096)
def na_aberta(s: SecaoAco, polo: float = 0.0) -> PorTorcao:
    """`polo`: m acima do centro de torção, no prumo dele, em que a seção gira; a área setorial passa a ser a desse ponto."""
    cw = s.cw + polo ** 2 * s.iy
    a = math.sqrt(E * cw / (G * s.j))
    if s.forma == "I":
        omega = ((s.h - s.tf) / 2 + polo) * s.b / 2          # na ponta da mesa mais longe do polo
        setorial = omega * s.b / 4                           # S_ω/t, no meio dela
    else:
        nos = linha_media_u(s.h, s.b, s.tw, s.enrijecedor) if s.tw == s.tf else \
            [(s.b, s.tf / 2), (s.tw / 2, s.tf / 2), (s.tw / 2, s.h - s.tf / 2), (s.b, s.h - s.tf / 2)]
        ts = [s.tw] * (len(nos) - 1) if s.tw == s.tf else [s.tf, s.tw, s.tf]
        w = np.array(propriedades_linha_media(nos, [(i, i + 1, t) for i, t in enumerate(ts)]).omega)
        if polo:
            comp = np.array([t * math.dist(p, q) for p, q, t in zip(nos, nos[1:], ts)])
            x = np.array([p[0] for p in nos])
            w = w + polo * (x - float(comp @ (x[:-1] + x[1:])) / 2 / float(comp.sum()))
        omega = float(np.abs(w).max())
        soma, setorial = 0.0, 0.0
        for (p, q), t, w0, w1 in zip(zip(nos, nos[1:]), ts, w, w[1:]):
            d, r = math.dist(p, q), np.linspace(0.0, 1.0, 9)
            parcial = soma + t * d * (w0 * r + (w1 - w0) * r * r / 2)
            setorial = max(setorial, float(np.abs(parcial).max()) / t)
            soma = float(parcial[-1])
    return PorTorcao(a * omega / cw / 1e3, (max(s.tw, s.tf) / s.j + 2 * setorial / cw) / 1e3, a,
                     omega / cw / 1e3, max(s.tw, s.tf) / s.j / 1e3, setorial / cw / 1e3)


PRESO, TALVEZ = "preso", "talvez"          # o giro: seguro, ou por uma peça que pode ceder
CHAVES = 16                              # vínculos incertos em todas as combinações; com mais que isso, `_janelas` e a subida de `_subir`
JUNTO = 2e-3                             # m: posições mais perto que isto são o mesmo ponto; um trecho minúsculo estraga a conta


def empenamento(s: SecaoAco, comprimento: float, torques, nos, x, mola: float = 0.0, inteira: bool = False) -> tuple[np.ndarray, ...]:
    """(bimomento kN·m², T de Saint-Venant e T do empenamento, kN·m), em módulo e em cada `x`, da barra contínua de seção aberta com os `torques` [(posição, kN·m)].
    `nos`: [(posição, PRESO ou TALVEZ)] em que algo segura o giro. O que não se sabe, a peça que pode ceder e o empenamento nas pontas e nos apoios, entra nos dois
    extremos, livre e preso, em todas as combinações: cada esforço varia num só sentido com a rigidez de cada mola, e o maior deles fica num dos extremos.
    `mola`: kN·m/m por rad, a que segura o giro ao longo da barra toda; com ela sai também o giro, em rad. `inteira`: sai também, no fim, a
    torção inteira, que é menor que a soma dos maiores das duas partes."""
    ej, gj = 1e3 * E * s.cw, 1e3 * G * s.j
    malha = np.linspace(0.0, comprimento, math.ceil(comprimento / max(min(math.sqrt(ej / gj) / 3, comprimento / 12), comprimento / 120)) + 1)
    z: list[float] = []
    for p in (0.0, comprimento, *(p for p, _n in nos), *(p for p, _t in torques), *x, *malha):          # os vínculos e as forças ficam no lugar deles
        p = min(max(float(p), 0.0), comprimento)
        if all(abs(p - q) > JUNTO for q in z):
            z.append(p)
    z = np.sort(z)
    n, onde = len(z), lambda p: int(np.abs(z - p).argmin())
    k, f = np.zeros((2 * n, 2 * n)), np.zeros(2 * n)
    # de cada lado de cada nó: (bimomento, G·J·φ′, o resto da torção), do deslocamento dos nós
    saidas, no_da_saida = np.zeros((2 * (n - 1), 3 + bool(mola) + inteira, 2 * n)), np.repeat(np.arange(n), 2)[1:-1]
    for i, c in enumerate(np.diff(z)):
        m, g = _hermite(ej, c) + _saint_venant(gj, c) + mola * _apoiada(c), slice(2 * i, 2 * i + 4)
        k[g, g] += m
        for lado, sinal, j in ((0, -1.0, 0), (1, 1.0, 2)):
            q = saidas[2 * i + lado]
            q[1, 2 * (i + lado) + 1] = gj
            q[0, g], q[2, g] = m[j + 1], sinal * m[j]
            if inteira:
                q[-1] = q[2]
            q[2] -= q[1]
            if mola:
                q[3, 2 * (i + lado)] = 1.0
    for p, t in torques:
        f[2 * onde(p)] += t
    firmes = {2 * onde(p) for p, q in nos if q == PRESO}
    giros = {2 * onde(p) for p, q in nos if q == TALVEZ} - firmes
    chaves = sorted(giros | {g + 1 for g in giros | firmes} | {1, 2 * n - 1})
    if not firmes and not giros:
        raise ValueError("nada segura o giro da barra")
    gira, onde_x = np.array([c in giros for c in chaves]), [onde(p) for p in x]
    return tuple(pior_dos_vinculos(k, f, saidas, no_da_saida, firmes, chaves, np.array(chaves) // 2, None if firmes else lambda livre: (livre[..., gira] == 0.0).any(axis=-1), gira, onde_x)[:, onde_x])


def pior_dos_vinculos(k, f, saidas, no_da_saida, firmes, chaves, nos_da, serve, gira, onde_x) -> np.ndarray:
    """O maior de cada saída em cada nó, com cada vínculo incerto livre ou preso. `saidas`: lado de nó × saída × deslocamento; `chaves`: os deslocamentos incertos, ao longo da
    barra, e `nos_da` os nós deles; `serve`: diz, de um vetor de 1 (livre) e 0 (preso) por chave, se a barra fica segura com ele, ou None; `gira`: os que se juntam à parte fora da janela."""
    n = no_da_saida[-1] + 1
    # só ficam os vínculos incertos: os outros nós saem da conta uma vez
    dentro = np.setdiff1d(np.arange(len(f)), [*firmes, *chaves])
    lado_a_lado = np.linalg.solve(k[np.ix_(dentro, dentro)], np.column_stack([k[np.ix_(dentro, chaves)], f[dentro]])) if len(dentro) else np.zeros((0, len(chaves) + 1))
    K = k[np.ix_(chaves, chaves)] - k[np.ix_(chaves, dentro)] @ lado_a_lado[:, :-1]
    F = f[chaves] - k[np.ix_(chaves, dentro)] @ lado_a_lado[:, -1]
    por_chave = saidas[..., chaves] - saidas[..., dentro] @ lado_a_lado[:, :-1]
    fixo = saidas[..., dentro] @ lado_a_lado[:, -1]
    maior, melhor = np.zeros(saidas.shape[:2]), np.zeros((*saidas.shape[:2], len(chaves)))
    for de, janela, meio in _janelas(len(chaves)):
        # fora da janela, de cada lado, os giros juntos e os empenamentos juntos
        lugar = np.array([q - de if de <= q < de + janela else janela + 2 * int(q >= de) + int(gira[q]) for q in range(len(chaves))])
        usados, lugar = np.unique(lugar, return_inverse=True)
        livre = np.array(list(product((0.0, 1.0), repeat=len(usados))))[:, lugar]               # 1: livre
        if serve is not None:
            livre = livre[serve(livre)]
        # as seções do nó de cada chave do meio da janela, até a chave vizinha
        a, b = (0 if meio.start == 0 else nos_da[meio.start]), (n - 1 if meio.stop == len(chaves) else nos_da[meio.stop])
        aqui = np.flatnonzero((no_da_saida >= a) & (no_da_saida <= b))
        for bloco in np.array_split(livre, max(1, len(livre) // 2048)):
            valor = np.abs(np.tensordot(por_chave[aqui], _resolver(K, F, bloco).T, axes=(2, 0)) + fixo[aqui][..., None])
            qual = valor.argmax(axis=2)
            valor = np.take_along_axis(valor, qual[..., None], axis=2)[..., 0]
            troca = valor > maior[aqui]
            maior[aqui] = np.where(troca, valor, maior[aqui])
            melhor[aqui] = np.where(troca[..., None], bloco[qual], melhor[aqui])
    if len(chaves) > CHAVES:
        aqui = np.flatnonzero(np.isin(no_da_saida, onde_x))
        antes = -1.0
        while (soma := float(maior[aqui].sum())) > antes * (1 + 1e-9):
            antes, juntas = soma, np.unique(melhor[aqui].reshape(-1, len(chaves)), axis=0)       # a pior de uma seção serve de começo às outras
            valor = np.abs(np.tensordot(por_chave[aqui], _resolver(K, F, juntas).T, axes=(2, 0)) + fixo[aqui][..., None])
            maior[aqui], melhor[aqui] = _subir(K, F, por_chave[aqui], fixo[aqui], valor.max(axis=2), juntas[valor.argmax(axis=2)], serve)
    por_no = np.zeros((saidas.shape[1], n))
    for q, no in zip(maior, no_da_saida):
        por_no[:, no] = np.maximum(por_no[:, no], q)
    return por_no


def _apoiada(c: float) -> np.ndarray:
    """∫ NᵀN no trecho `c`: a mola contínua nos quatro deslocamentos de `_hermite`."""
    return c / 420 * np.array([[156, 22 * c, 54, -13 * c], [22 * c, 4 * c * c, 13 * c, -3 * c * c], [54, 13 * c, 156, -22 * c], [-13 * c, -3 * c * c, -22 * c, 4 * c * c]])


def do_diagrama(s: SecaoAco, x: np.ndarray, t: np.ndarray, presos, livres) -> tuple[np.ndarray, ...]:
    """D-4166: (bimomento kN·m², T de Saint-Venant, T do empenamento e T inteiro, kN·m), em módulo, combinação × estação, da barra contínua de seção aberta com o torçor `t` de um
    pórtico sem empenamento nas estações `x`, em ordem, as duas do torque concentrado na mesma posição. `presos`: onde algo segura o giro; `livres`: "i" e "j", as pontas soltas.

    Com τ = G·J·φ′, τ − a²·τ″ = t + c, e o bimomento é a²·τ′. Entre dois apoios o giro relativo é o do pórtico, o que dá a constante c; fora deles, c = 0. O empenamento
    de cada apoio fica livre ou preso, τ = 0, e vale o maior. O preso separa a barra: basta percorrer os pedaços entre dois deles."""
    a = na_aberta(s).a
    presos = sorted(presos)
    no = np.concatenate([[0], np.cumsum(np.diff(x) > 1e-6)])                                     # estação → nó
    z = x[np.concatenate([[True], np.diff(x) > 1e-6])]
    entre = np.flatnonzero(np.diff(x) > 1e-6)                                                    # o intervalo q vai da estação entre[q] à seguinte
    c, n = np.diff(z), len(z)
    perto = [int(np.abs(z - p).argmin()) for p in presos]
    vao = np.searchsorted(perto, np.arange(n - 1), side="right") - 1                             # do intervalo: o apoio antes dele
    vao = np.where((vao >= 0) & (vao < len(perto) - 1), vao, -1)
    C, S = 1.0 / np.tanh(c / a) / a, 1.0 / np.sinh(np.minimum(c / a, 700.0)) / a
    ti, tj = t[:, entre], t[:, entre + 1]
    reta = (tj - ti) / c
    maior = np.zeros((4, *t.shape))
    comecos = [(0, False)] * (0 not in perto or "i" not in livres) + [(p, True) for p in perto]
    fins = [(n - 1, False)] * (n - 1 not in perto or "j" not in livres) + [(p, True) for p in perto]
    for i, preso_i in comecos:
        for j, preso_j in fins:
            if j <= i:
                continue
            q, m = np.arange(i, j), j - i + 1                                                    # os intervalos e os nós do pedaço
            quais = sorted({int(v) for v in vao[q] if v >= 0})
            k, f = np.zeros((m + len(quais),) * 2), np.zeros((m + len(quais), len(t)))
            # τ′ no começo e no fim de cada intervalo: reta + (−C·h_i + S·h_j) e reta + (−S·h_i + C·h_j), com h = τ − t − c
            linhas = np.zeros((2, len(q), m + len(quais)))
            fixo = np.stack([reta[:, q] + C[q] * ti[:, q] - S[q] * tj[:, q], reta[:, q] + S[q] * ti[:, q] - C[q] * tj[:, q]])
            u = np.arange(len(q))
            linhas[0, u, u], linhas[0, u, u + 1], linhas[1, u, u], linhas[1, u, u + 1] = -C[q], S[q], -S[q], C[q]
            for r, v in enumerate(quais):
                dele = np.flatnonzero(vao[q] == v)
                linhas[0, dele, m + r], linhas[1, dele, m + r] = C[q[dele]] - S[q[dele]], S[q[dele]] - C[q[dele]]
            for g in range(m):                                                                   # τ′ contínua no nó, ou nula na ponta solta
                if g == 0 and preso_i or g == m - 1 and preso_j:
                    k[g, g] = 1.0
                    continue
                if g > 0:
                    k[g] += linhas[1, g - 1]
                    f[g] -= fixo[1][:, g - 1]
                if g < m - 1:
                    k[g] -= linhas[0, g]
                    f[g] += fixo[0][:, g]
            for r, v in enumerate(quais):                                                        # c·L + a²·[τ′] = 0: o giro relativo dos dois apoios
                dele = np.flatnonzero(vao[q] == v)
                de, ate = dele[0], dele[-1]
                k[m + r] = a * a * (linhas[1, ate] - linhas[0, de])
                k[m + r, m + r] += float(c[q[dele]].sum())
                f[m + r] = a * a * (fixo[0][:, de] - fixo[1][:, ate])
            y = np.linalg.solve(k, f)
            soma = np.where(vao[q] >= 0, np.vstack([y[m:], np.zeros((1, len(t)))])[[quais.index(v) if v >= 0 else -1 for v in vao[q]]].T, 0.0)           # c de cada intervalo
            for lado, (est, no_l, total) in enumerate(((entre[q], u, ti[:, q]), (entre[q] + 1, u + 1, tj[:, q]))):
                bim, tau = a * a * (fixo[lado] + (linhas[lado] @ y).T), y[no_l].T
                for parte, valor in enumerate((bim, tau, total + soma - tau, total + soma)):
                    maior[parte][:, est] = np.maximum(maior[parte][:, est], np.abs(valor))
    return tuple(maior)


def _resolver(K, F, livre) -> np.ndarray:
    """O deslocamento dos vínculos em cada linha de `livre` (1 livre, 0 preso)."""
    return np.linalg.solve(K * livre[:, :, None] * livre[:, None, :] + np.eye(len(F)) * (1.0 - livre)[:, None, :], (F * livre)[..., None])[..., 0]


def _subir(K, F, por_chave, fixo, maior, melhor, serve) -> tuple[np.ndarray, np.ndarray]:
    """O maior de cada saída e os vínculos em que ele se dá, trocando um vínculo de cada vez enquanto ela cresce, a partir do que as janelas acharam. `serve`: o de
    `pior_dos_vinculos`."""
    forma, m = maior.shape, len(F)
    por_chave, fixo, maior, melhor = por_chave.reshape(-1, m), fixo.ravel(), maior.ravel().copy(), melhor.reshape(-1, m).copy()
    ativas = np.arange(len(maior))
    while len(ativas):
        tentos = np.abs(melhor[ativas][:, None, :] - np.eye(m))                                 # saída × vínculo trocado × vínculo
        if serve is not None:
            solta = ~serve(tentos)
            tentos[solta] = np.broadcast_to(melhor[ativas][:, None, :], tentos.shape)[solta]
        d = np.concatenate([_resolver(K, F, q) for q in np.array_split(tentos.reshape(-1, m), max(1, len(ativas) * m // 2048))]).reshape(tentos.shape)
        valor = np.abs(np.einsum("ikj,ij->ik", d, por_chave[ativas]) + fixo[ativas][:, None])
        qual = valor.argmax(axis=1)
        sobe = valor.max(axis=1) > maior[ativas] * (1 + 1e-9) + 1e-12
        maior[ativas[sobe]], melhor[ativas[sobe]] = valor.max(axis=1)[sobe], tentos[sobe, qual[sobe]]
        ativas = ativas[sobe]
    return maior.reshape(forma), melhor.reshape(*forma, m)


def _janelas(n: int) -> list[tuple[int, int, slice]]:
    """[(começo, tamanho, as chaves do meio)]: as `n` chaves, de `CHAVES` em `CHAVES`, cada janela para as seções do meio dela."""
    if n <= CHAVES:
        return [(0, n, slice(0, n))]
    tamanho, saida, feito = CHAVES - 4, [], 0
    margem, de = tamanho // 3, 0
    while True:
        de = min(de, n - tamanho)
        ate = n if de + tamanho == n else de + tamanho - margem
        saida.append((de, tamanho, slice(feito, ate)))
        if ate == n:
            return saida
        feito, de = ate, ate - margem


def razoes(s: SecaoAco, aco: Aco, comprimento: float, my_rd: float) -> tuple[float, float, tuple]:
    """(normal, corte) sobre a resistência para T* = 1 kN·m, e os passos. `my_rd`: o de flexão nas mesas, que traz a flambagem local delas (5.5.2.3-c)."""
    if s.forma in TUBOS:
        r = ms.torcao(s, aco, comprimento)
        return 0.0, 1.0 / r.rd, (ba.Passo("TRd", r.rd, "kN·m", "5.5.2.1"),)
    q = na_aberta(s)
    sigma, tau = min(aco.fy / GAMA_A1, my_rd / s.wy / 1e3), 0.60 * aco.fy / GAMA_A1
    return q.normal / sigma, q.corte / tau, (ba.Passo("a", q.a, "m"), ba.Passo("σ resistente", sigma, "MPa", "5.5.2.3"), ba.Passo("τ resistente", tau, "MPa", "5.5.2.3"))


def flexoes(s: SecaoAco, aco: Aco, razao_x, mx, razao_y, my) -> np.ndarray:
    """Σ MSd/MRd dos dois planos. Na aberta, a tensão é a do regime elástico (5.5.2.3), e o módulo plástico que há em MRd não conta: vale a maior entre a razão e
    M/(W·fy/γa1)."""
    if s.forma in TUBOS:
        return razao_x + razao_y
    return sum(np.maximum(r, np.abs(m) * GAMA_A1 / (1e3 * w * aco.fy)) for r, m, w in ((razao_x, mx, s.wx), (razao_y, my, s.wy)))


def do_portico(s: SecaoAco, por_t: tuple[float, float], axial, momentos, corte, partes, critico) -> np.ndarray:
    """D-4166: a soma de 5.5.2 com a torção do pórtico, `partes` de `torcao_do_portico`. Na aberta o empenamento cresce como no Anexo A da EN 1993-6, 1/(1 − MSd/Mcr), com a
    força axial junto. `critico`: MSd/Mcr. Onde a torção não chega a `MINIMA`, zero: vale a linha sem ela. Cada parte é a maior entre os vínculos, e a soma fica a favor da segurança."""
    bim, livre, empenada = partes[:3]
    if s.forma in TUBOS:
        return com_flexao(s, livre, por_t, axial, momentos, corte)
    q = na_aberta(s)
    empena, cisalha = q.por_bimomento * bim * por_t[0] / q.normal, (q.livre * livre + q.empenada * empenada) * por_t[1] / q.corte
    return np.where(np.maximum(empena, cisalha) < MINIMA, 0.0, np.maximum(axial + momentos + empena / (1.0 - np.minimum(axial + critico, MAIOR)), corte + cisalha))


def com_flexao(s: SecaoAco, t, por_t: tuple[float, float], axial, momentos, corte, direta=(0.0, 0.0)) -> np.ndarray:
    """Tubo: axial + momentos + (cortante + torção)², de 5.5.2.2; com até 20 % de TRd, zero: vale a linha sem torção. Aberta: a maior entre as tensões normais somadas,
    que trazem a flambagem nas resistências, e as de cisalhamento somadas, de 5.5.2.3. O empenamento cresce com o giro de 2ª ordem, 1/(1 − soma das outras normais).
    `direta`: as razões (normal, corte) da torção que tem conta própria (`empenamento`), só na aberta."""
    t = np.abs(t)
    normais, torcao = axial + momentos, por_t[1] * t
    if s.forma in TUBOS:
        return np.where(torcao <= SEM_EFEITO, 0.0, normais + (corte + torcao) ** 2)
    empena, cisalha = por_t[0] * t + direta[0], torcao + direta[1]
    return np.where((t > 1e-3) | (np.add(*direta) > 1e-4), np.maximum(normais + empena / (1.0 - np.minimum(normais, MAIOR)), corte + cisalha), 0.0)
