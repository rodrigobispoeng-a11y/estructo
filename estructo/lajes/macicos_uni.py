"""Malha da nervurada unidirecional junto de furo e de capitel, como o TQS V26 (VI.11e3h, D-2556 e D-2557).

Lido no FOR0003M.GRE do Piso 1 do modelo-padrão `python -m tools.obra_padrao_lajes_tqs --uni-furo` (L2 e L5 com furo, L3 e
L6 com capitel de canto). A peça que falta vira região maciça de altura inteira, com barras retangulares nas duas direções.
Coordenadas: `s` ao longo das nervuras, `t` na transversal, m. Módulo puro: a grelha gira e aplica.

Furo (D-2556). As células sem peça formam uma região. As bordas das peças e as do furo dividem o comprimento dela em
faixas:
- faixa fora do vão do furo: uma transversal no meio, b = a faixa, da nervura antes à nervura depois das fileiras sem peça;
- faixa no vão do furo: só onde há fileira inteira sem peça ao lado dele, da nervura de fora até a tira junto do furo;
- fileira sem peça em duas colunas ou mais (a faixa da ponta conta), ou que o furo corta: uma longitudinal no meio, b = a fileira (ou a tira entre ela e o furo), da
  primeira à última transversal;
- a nervura cujo eixo cai no furo para na primeira transversal de cada lado.

Furo encostado na viga (D-2733), lido no FOR0004M.GRE do Piso 2 do modelo-padrão com `--furo-borda` (L1 a L5): a mesma regra, e do
lado da viga as barras da região vão até ela. Na viga em que as nervuras apoiam, a faixa da ponta para nas tiras dos dois
lados do furo; na viga paralela às nervuras, as transversais fora do vão do furo saem dela e a nervura da borda para no furo.

Capitel de canto, encostado na viga em que as nervuras apoiam e na viga paralela a elas (D-2557):
- longitudinais em cada nervura e em cada meio de fileira dentro do capitel, b = largura do capitel / (n − 1), metade nas
  duas de fora, da viga ao fim da última coluna de peças que cabe inteira nele;
- na transversal, a faixa da ponta e uma linha no meio de cada coluna sem peça. Dentro do capitel a largura é a média das
  larguras da faixa da ponta e das colunas inteiras; fora dele, e na coluna que ele só corta, a da própria coluna;
- as barras do capitel têm os divisores de rigidez do capitel (flexão 1,6 e torção 6 no .GRE); as outras, a torção ÷ 100.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

TOL = 1e-3
NA_FACE = 5e-3            # m: o furo a menos disso da face da viga está encostado nela


@dataclass
class MalhaMacica:
    """O que muda na malha: `novas` {(eixo, coordenada): [(de, até)]} (eixo "s" = barra ao longo da nervura), `larguras`
    {(eixo, coordenada): [(de, até, b, no capitel)]}, `cortadas` {t da nervura: [(de, até) sem barra]}, `nos` {(eixo, coordenada):
    [posição]} (nó sem linha cruzada, onde a seção muda), `pontas` {0 ou 1: [(de, até) sem barra]} da faixa junto da viga de cada
    ponta das nervuras."""
    novas: dict = field(default_factory=dict)
    larguras: dict = field(default_factory=dict)
    cortadas: dict = field(default_factory=dict)
    nos: dict = field(default_factory=dict)
    pontas: dict = field(default_factory=dict)

    def linha(self, eixo: str, c: float, de: float, ate: float, b: float, nova: bool = True, capitel: bool = False) -> None:
        chave = (eixo, round(c, 6))
        if nova:
            self.novas.setdefault(chave, []).append((de, ate))
        self.larguras.setdefault(chave, []).append((de, ate, b, capitel))


def _faixas(pares) -> list | None:
    """Os intervalos distintos, em ordem; None se dois diferentes se sobrepõem (peça cortada ou fora da malha)."""
    saida: list = []
    for a, b in sorted(pares):
        if saida and abs(a - saida[-1][0]) < TOL and abs(b - saida[-1][1]) < TOL:
            continue
        if saida and a < saida[-1][1] - TOL:
            return None
        saida.append((a, b))
    return saida


def _regioes(faltam: set) -> list[set]:
    """As células vizinhas (por um lado) juntas."""
    saida, restam = [], set(faltam)
    while restam:
        regiao, pilha = set(), [restam.pop()]
        while pilha:
            i, j = pilha.pop()
            regiao.add((i, j))
            for q in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)):
                if q in restam:
                    restam.remove(q)
                    pilha.append(q)
        saida.append(regiao)
    return saida


def _seguidos(indices) -> list[list[int]]:
    saida: list = []
    for i in sorted(indices):
        if saida and i == saida[-1][-1] + 1:
            saida[-1].append(i)
        else:
            saida.append([i])
    return saida


def malha(pecas, intereixo: float, furos=(), capiteis=(), faces=(None, None)) -> MalhaMacica | None:
    """A malha das regiões sem peça. `pecas`, `furos` e `capiteis`: caixas (s0, s1, t0, t1); `faces`: s das faces das vigas
    em que as nervuras apoiam (None: sem a face). None fora dos casos lidos no TQS: peça que falta sem furo nem capitel,
    furo entre a viga e a primeira peça sem encostar nela, capitel que não é de canto, furo e capitel juntos, furo de junta a junta."""
    colunas, fileiras = _faixas((p[0], p[1]) for p in pecas), _faixas((p[2], p[3]) for p in pecas)
    if not colunas or not fileiras:
        return None
    if any(abs(b[0] - a[1]) > TOL for a, b in zip(colunas, colunas[1:])) or \
            any(abs(b[0] - a[0] - intereixo) > TOL for a, b in zip(fileiras, fileiras[1:])):
        return None
    meia = (intereixo - (fileiras[0][1] - fileiras[0][0])) / 2

    def indice(faixas, a):
        return next(i for i, f in enumerate(faixas) if abs(f[0] - a) < TOL)
    ha = {(indice(fileiras, p[2]), indice(colunas, p[0])) for p in pecas}
    faltam = {(i, j) for i in range(len(fileiras)) for j in range(len(colunas))} - ha
    # a peça que ainda está debaixo do furo ou do capitel não é caso lido
    for s0, s1, t0, t1 in [*furos, *capiteis]:
        if any(colunas[j][0] < s1 - TOL and colunas[j][1] > s0 + TOL and fileiras[i][0] < t1 - TOL
               and fileiras[i][1] > t0 + TOL for i, j in ha):
            return None
    saida, usados = MalhaMacica(), 0
    for regiao in _regioes(faltam):
        ii, jj = [i for i, _j in regiao], [j for _i, j in regiao]
        s0, s1 = colunas[min(jj)][0], colunas[max(jj)][1]
        t0, t1 = fileiras[min(ii)][0] - meia, fileiras[max(ii)][1] + meia

        def toca(c):
            return c[0] < s1 - TOL and c[1] > s0 + TOL and c[2] < t1 - TOL and c[3] > t0 + TOL
        fs, cs = [f for f in furos if toca(f)], [c for c in capiteis if toca(c)]
        if len(fs) + len(cs) != 1:
            return None
        usados += 1
        na_ponta = min(jj) == 0 or max(jj) == len(colunas) - 1
        na_borda = min(ii) == 0 or max(ii) == len(fileiras) - 1
        if fs:
            f = fs[0]
            # D-2733: a região do furo que chega à viga de cada lado (ponta de baixo, de cima; borda de baixo, de cima)
            na_viga = (min(jj) == 0, max(jj) == len(colunas) - 1, min(ii) == 0, max(ii) == len(fileiras) - 1)
            if (na_viga[0] and na_viga[1]) or (na_viga[2] and na_viga[3]):
                return None                                      # de viga a viga
            if any(na_viga[k] and (faces[k] is None or abs(f[k] - faces[k]) > NA_FACE) for k in (0, 1)):
                return None                                      # na ponta das nervuras, sem encostar na viga
            if (f[0] < s0 - TOL and not na_viga[0]) or (f[1] > s1 + TOL and not na_viga[1]):
                return None
            if (f[2] < t0 - TOL and not na_viga[2]) or (f[3] > t1 + TOL and not na_viga[3]):
                return None
            if not _do_furo(saida, regiao, colunas, fileiras, meia, f, na_viga):
                return None
        elif not (na_ponta and na_borda and _do_capitel(saida, regiao, colunas, fileiras, meia, cs[0], faces)):
            return None
    return saida if usados == len(furos) + len(capiteis) else None


def _do_furo(m: MalhaMacica, regiao: set, colunas, fileiras, meia: float, furo, na_viga=(False,) * 4) -> bool:
    """`na_viga`: os lados (ponta de baixo e de cima, borda de baixo e de cima) em que a região chega à viga. False se o furo vai de junta a junta das peças: sem faixa maciça antes ou depois dele não há transversal, e a nervura
    cortada ficaria solta."""
    fs0, fs1, ft0, ft1 = furo
    jj = sorted({j for _i, j in regiao})
    cortes: list = []
    for v in sorted([v for j in jj for v in colunas[j]] + [v for v in (fs0, fs1) if colunas[jj[0]][0] < v < colunas[jj[-1]][1]]):
        if not cortes or v - cortes[-1] > TOL:
            cortes.append(v)
    faixas = [(a, b, next(j for j in jj if colunas[j][0] - 1e-6 <= (a + b) / 2 <= colunas[j][1] + 1e-6))
              for a, b in zip(cortes, cortes[1:])]

    def no_vao(a, b):
        return fs0 < (a + b) / 2 < fs1

    def tiras(i):
        """As partes maciças da fileira: ela inteira, ou o que sobra de cada lado do furo."""
        a, b = fileiras[i]
        if ft1 <= a + 1e-6 or ft0 >= b - 1e-6:
            return [(a, b)]
        return [(p, q) for p, q in ((a, ft0), (ft1, b)) if q - p > 1e-6]

    def meio(q):
        return (q[0] + q[1]) / 2
    for a, b, j in faixas:
        s = (a + b) / 2
        for grupo in _seguidos(i for i, jx in regiao if jx == j):
            antes = -math.inf if grupo[0] == 0 else fileiras[grupo[0]][0] - meia
            depois = math.inf if grupo[-1] == len(fileiras) - 1 else fileiras[grupo[-1]][1] + meia
            if not no_vao(a, b):
                m.linha("t", s, antes, depois, b - a)
                continue
            abaixo = [i for i in grupo if fileiras[i][1] <= ft0 + 1e-6]
            acima = [i for i in grupo if fileiras[i][0] >= ft1 - 1e-6]
            cortadas = [i for i in grupo if i not in abaixo and i not in acima]
            if abaixo:
                tira = [q for q in tiras(cortadas[0]) if q[1] <= ft0 + 1e-6] if cortadas else []
                m.linha("t", s, antes, meio(tira[0]) if tira else fileiras[abaixo[-1]][1] + meia, b - a)
            if acima:
                tira = [q for q in tiras(cortadas[-1]) if q[0] >= ft1 - 1e-6] if cortadas else []
                m.linha("t", s, meio(tira[0]) if tira else fileiras[acima[0]][0] - meia, depois, b - a)
    for i in sorted({i for i, _j in regiao}):
        for grupo in _seguidos(j for ix, j in regiao if ix == i):
            aqui = [(a, b) for a, b, j in faixas if j in grupo]
            pontas = grupo[0] == 0, grupo[-1] == len(colunas) - 1            # a faixa da ponta também é uma faixa dela
            cortada = fileiras[i][0] < ft1 - 1e-6 and fileiras[i][1] > ft0 + 1e-6
            if len(grupo) + sum(pontas) > 1 or (cortada and len(aqui) > 1):
                for q in tiras(i):
                    m.linha("s", meio(q), -math.inf if pontas[0] else meio(aqui[0]), math.inf if pontas[1] else meio(aqui[-1]),
                            q[1] - q[0])
    antes = [meio((a, b)) for a, b, _j in faixas if b <= fs0 + 1e-6]
    depois = [meio((a, b)) for a, b, _j in faixas if a >= fs1 - 1e-6]
    if not (antes or na_viga[0]) or not (depois or na_viga[1]):
        return False
    vao = max(antes, default=-math.inf), min(depois, default=math.inf)
    ultima = len(fileiras) - 1
    for t in sorted({round(v, 6) for i, _j in regiao for v in (fileiras[i][0] - meia, fileiras[i][1] + meia)}):
        # a nervura da borda só tem a parte fora da viga: para quando o furo chega nela
        na_borda = (t < fileiras[0][0] and ft0 < fileiras[0][0] - TOL) or (t > fileiras[ultima][1] and ft1 > fileiras[ultima][1] + TOL)
        if ft0 < t < ft1 or na_borda:
            m.cortadas.setdefault(t, []).append(vao)
    # a tira entre a viga e a primeira fileira, quando o eixo da nervura da borda cai na viga e ela não tem linha (5 cm na L3)
    for (a, b), fora in (((ft0, fileiras[0][0]), fileiras[0][0] - meia <= ft0 + TOL),
                         ((fileiras[ultima][1], ft1), fileiras[ultima][1] + meia >= ft1 - TOL)):
        if fora and b - a > TOL:
            for de, ate in ((-math.inf, vao[0]), (vao[1], math.inf)):
                if ate > de:
                    m.linha("s", (a + b) / 2, de, ate, b - a)
    for k, (chega, face) in enumerate(((fs0, colunas[0][0]), (fs1, colunas[-1][1]))):
        if not na_viga[k] or (chega >= face - TOL if k == 0 else chega <= face + TOL):
            continue                                     # o furo não chega à faixa da ponta
        cortadas = [i for i in range(len(fileiras)) if fileiras[i][0] < ft1 - 1e-6 and fileiras[i][1] > ft0 + 1e-6]
        baixo = [meio(q) for q in tiras(cortadas[0]) if q[1] <= ft0 + 1e-6] if cortadas else []
        cima = [meio(q) for q in tiras(cortadas[-1]) if q[0] >= ft1 - 1e-6] if cortadas else []
        if not cortadas:
            return False
        de = baixo[0] if baixo else -math.inf if cortadas[0] == 0 else fileiras[cortadas[0]][0] - meia
        ate = cima[0] if cima else math.inf if cortadas[-1] == ultima else fileiras[cortadas[-1]][1] + meia
        m.pontas.setdefault(k, []).append((de, ate))
    return True


def _do_capitel(m: MalhaMacica, regiao: set, colunas, fileiras, meia: float, cap, faces) -> bool:
    """Capitel no canto de duas vigas. As contas são feitas com o canto em s e t mínimos (`vira`) e devolvidas."""
    ii, jj = sorted({i for i, _j in regiao}), sorted({j for _i, j in regiao})
    if regiao != {(i, j) for i in ii for j in jj}:
        return False
    inicio, embaixo = jj[0] == 0, ii[0] == 0
    if (inicio and jj[-1] == len(colunas) - 1) or (embaixo and ii[-1] == len(fileiras) - 1):
        return False
    face = faces[0] if inicio else faces[1]
    if face is None:
        return False
    vs, vt = (1 if inicio else -1), (1 if embaixo else -1)

    def vira(a, b, v):
        return (a, b) if v > 0 else (-b, -a)
    cols = sorted(vira(*colunas[j], vs) for j in jj)
    fils = sorted(vira(*fileiras[i], vt) for i in ii)
    c0, c1 = vira(cap[0], cap[1], vs)
    d0, d1 = vira(cap[2], cap[3], vt)
    face *= vs
    # encostado nas duas vigas: passa da face em que as nervuras apoiam e da nervura de fora
    if c0 > face + TOL or d0 > fils[0][0] - meia + TOL:
        return False
    inteiras = [q for q in cols if q[1] <= c1 + TOL]
    fil_inteiras = [q for q in fils if q[1] <= d1 + TOL]
    if not inteiras or not fil_inteiras or len(cols) - len(inteiras) > 1 or len(fils) - len(fil_inteiras) > 1:
        return False
    s_fim = inteiras[-1][1]                                      # fim das colunas que cabem no capitel
    parcial = fils[-1] if len(fil_inteiras) < len(fils) else None
    nervura_fora = fils[-1][1] + meia                            # a primeira nervura depois das fileiras sem peça
    linhas = sorted({round(v, 6) for a, b in fils for v in (a - meia, (a + b) / 2, b + meia) if d0 - TOL <= v <= d1 + TOL})
    if len(linhas) < 2:
        return False
    b = (d1 - d0) / (len(linhas) - 1)

    def poe(eixo, c, de, ate, w, nova, capitel):
        va, vb = (vt, vs) if eixo == "s" else (vs, vt)
        m.linha(eixo, c * va, *vira(de, ate, vb), w, nova, capitel)

    def no(eixo, c, onde):
        va, vb = (vt, vs) if eixo == "s" else (vs, vt)
        m.nos.setdefault((eixo, round(c * va, 6)), []).append(onde * vb)
    centros = {round((p + q) / 2, 6) for p, q in fils}
    for k, t in enumerate(linhas):
        poe("s", t, -math.inf, s_fim, b / 2 if k in (0, len(linhas) - 1) else b, t in centros, True)
        if t not in centros:
            no("s", t, s_fim)
    ponta = inteiras[0][0] - face
    media = (s_fim - face) / (len(inteiras) + (ponta > 0.01))
    if ponta > 0.01:                                             # a faixa da ponta: a linha dela já existe na malha
        ate = parcial[1] if parcial else nervura_fora
        c = face + ponta / 2
        poe("t", c, -math.inf, ate, media, False, True)
        if parcial:
            no("t", c, ate)
    for p, q in inteiras:
        ate = parcial[0] if parcial else nervura_fora
        poe("t", (p + q) / 2, -math.inf, nervura_fora, q - p, True, False)
        m.larguras[("t", round((p + q) / 2 * vs, 6))] = [(*vira(-math.inf, ate, vt), media, True),
                                                             (*vira(ate, math.inf, vt), q - p, False)]
        if parcial:
            no("t", (p + q) / 2, ate)
    for p, q in cols[len(inteiras):]:
        poe("t", (p + q) / 2, -math.inf, nervura_fora, q - p, True, False)
    return True
