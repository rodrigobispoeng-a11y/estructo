"""S.7b2: malha analítica do muro de arrimo integrado em cascas (ADR-0012, D-193). Sem Qt e sem solver: devolve
objetos do contrato (`contrato.py`), que o gerador do pórtico junta ao snapshot (S.7b3).

Geometria (convenções da seção em `modelo/muros.py`, as do MuroCalc):
- fuste: superfície média vertical em x_m = a + (t_base + t_topo)/4 da seção (a média das faces no meio da altura do
  fuste; no fuste trapezoidal a face do aterro inclina e a superfície média vertical é hipótese, com a espessura de cada
  fileira de elementos tomada na altura do centro da fileira);
- base (sapata corrida): superfície média horizontal a h/2 do fundo, de x = 0 a x = B, espessura h; o fuste desce até
  ela e as duas se encontram na linha x = x_m (o nó é comum): é o encontro usual das superfícies médias, e o trecho do
  fuste dentro da base (h/2) fica com a espessura do pé;
- ao longo da linha do muro, cada trecho da polilinha é dividido em partes de até `tamanho` m; nos vértices internos
  os nós ficam na esquadria (`muros.paralela`), como o sólido do muro;
- o dente não entra na malha (só na estabilidade do S.7f, como no MuroCalc).

Origem das cascas (S.7c): `OrigemAnalitica.intervalo` guarda a faixa da casca na seção, em m: no fuste, (y0, y1)
acima do fundo da base; na base, (x0, x1) da face livre da ponta (x = 0) para o aterro. As cargas do aterro
(`empuxo_muro`) se acham por ela, sem refazer a geometria.

Orientação das cascas (para o empuxo do S.7c): no fuste, e3 aponta do aterro para o lado livre, então o empuxo é
pressão positiva; na base, e3 = +Z (pressão positiva para cima).

Apoio da base (D-193 item 3 e decisão do Eng. Rodrigo de 13/11/2026, 12h51 em Cuiabá: molas lineares no modelo global,
a falta de tração verificada por combinação no S.7f, com contato parcial pela fórmula de Das como no MuroCalc):
- apoio elástico de Winkler distribuído nas cascas da base (`CascaAnalitica.apoio_elastico` = (kh, kv), matriz
  consistente no elemento): a rotação de uma base rígida sai exata, M/(kv·I); a mola por área de influência nos nós
  superestimaria essa rigidez em 2·(Δx/B)². O apoio fica na superfície média da base (h/2 acima do fundo); a
  diferença de braço do apoio horizontal (h/2) é desprezada;
- kv padrão de Bowles (*Foundation Analysis and Design*, 5.ª ed., 1996, seção 9-6): ks = 40·FS·qa (kN/m³, qa em kPa),
  com FS = 3, a partir da tensão admissível do muro; kh = kv (hipótese, D-195);
- engaste só como opção explícita (`engastada`): sem a base, o fuste começa no topo da base com os nós presos nos 6 GL.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.analitico import contrato as ct
from estructo.modelo import muros as mu

FS_BOWLES = 3.0                 # fator de segurança de qa na correlação de Bowles (seção 9-6)
FATOR_BOWLES = 40.0             # ks = 40·FS·qa, kN/m³ com qa em kPa


def kv_de_bowles(tensao_admissivel: float, fs: float = FS_BOWLES) -> float:
    """Coeficiente de reação vertical (kN/m³) pela correlação de Bowles (1996, seção 9-6): ks = 40·FS·qa."""
    return FATOR_BOWLES * fs * float(tensao_admissivel)


@dataclass
class MalhaMuro:
    muro_id: str
    nos: list[ct.NoAnalitico] = field(default_factory=list)
    cascas: list[ct.CascaAnalitica] = field(default_factory=list)
    vinculos: list[ct.Vinculo] = field(default_factory=list)
    topo: list[str] = field(default_factory=list)          # nós do topo do fuste, na ordem da linha do muro
    pe: list[str] = field(default_factory=list)            # nós do pé do fuste (encontro com a base ou engaste)
    fuste: list[str] = field(default_factory=list)         # ids das cascas do fuste
    base: list[str] = field(default_factory=list)          # ids das cascas da base
    z_topo: float = 0.0
    z_pe: float = 0.0
    x_media: float = 0.0                                   # x da superfície média do fuste na seção


def _divisoes(comprimento: float, tamanho: float) -> int:
    return max(1, math.ceil(comprimento / tamanho - 1e-9))


def _cortes(a: float, b: float, tamanho: float) -> list[float]:
    n = _divisoes(b - a, tamanho)
    return [a + (b - a) * k / n for k in range(n + 1)]


def espessura_fuste(m: mu.Muro, y: float) -> float:
    """Espessura do fuste na altura y (do fundo da base); abaixo do topo da base, a do pé."""
    h, H = float(m.altura_base), float(m.altura)
    tb, tt = float(m.espessura_base), float(m.espessura_topo)
    if y <= h:
        return tb
    return tb + (tt - tb) * (y - h) / (H - h)


def _com_cortes(a: float, b: float, tamanho: float, obrigatorios) -> list[float]:
    """Cortes de a a b com lado até `tamanho`, passando pelos cortes obrigatórios que caem dentro de (a, b)."""
    pontos = sorted({a, b, *(c for c in obrigatorios if a + 1e-9 < c < b - 1e-9)})
    saida = [a]
    for p0, p1 in zip(pontos, pontos[1:]):
        saida += _cortes(p0, p1, tamanho)[1:]
    return saida


def x_media(m: mu.Muro) -> float:
    """x da seção (m, da ponta) da superfície média do fuste no modelo: a + (t_base + t_topo)/4 (média das espessuras
    do fuste trapezoidal)."""
    return float(m.ponta) + (float(m.espessura_base) + float(m.espessura_topo)) / 4.0


CORTE_MINIMO = 0.05                                       # m: cortes da linha mais próximos que isso se juntam


def _cortes_da_linha(linha, pontos) -> dict[int, list[float]]:
    """{trecho: [frações do trecho]} da projeção de cada ponto na polilinha `linha` (no trecho mais próximo),
    longe das pontas e uns dos outros pelo menos `CORTE_MINIMO`."""
    saida: dict[int, list[float]] = {}
    segs = list(zip(linha, linha[1:]))
    comprimentos = [math.dist(a, b) for a, b in segs]
    for p in pontos:
        melhor = None
        for k, (a, b) in enumerate(segs):
            dx, dy = b[0] - a[0], b[1] - a[1]
            L2 = dx * dx + dy * dy
            if L2 <= 0.0:
                continue
            t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
            d = math.hypot(a[0] + t * dx - p[0], a[1] + t * dy - p[1])
            if melhor is None or d < melhor[0] - 1e-12:
                melhor = (d, k, t * math.sqrt(L2), math.sqrt(L2))
        if melhor is None:
            continue
        _d, k, s, L = melhor
        if CORTE_MINIMO <= s <= L - CORTE_MINIMO:
            saida.setdefault(k, []).append(s)
    for k, lista in saida.items():
        juntos = []
        for s in sorted(lista):
            if not juntos or s - juntos[-1] >= CORTE_MINIMO:
                juntos.append(s)
        saida[k] = [s / comprimentos[k] for s in juntos]
    return saida


def malha_do_muro(m: mu.Muro, cota_planta: float, *, material_id: str, conjuntos: tuple[str, ...],
                  tamanho: float = 0.5, kv: float = 0.0, kh: float = 0.0, engastada: bool = False,
                  corpo: str = "", planta_id: str = "", ocorrencia: int = 0, cortes_fuste=(),
                  pontos_linha=()) -> MalhaMuro:
    """Nós, cascas e vínculos do muro `m` lançado numa planta de cota `cota_planta` (m). `kv` e `kh` em kN/m³ (só sem
    engaste; os dois > 0). Modificadores (1, 1) em cada conjunto de `conjuntos` (o gerador ajusta).

    S.7c: as fileiras do fuste passam pelo topo da base (y = h) e pelas alturas de `cortes_fuste` (m a partir do fundo
    da base: superfície do aterro, nível d'água), e as linhas da base pela face do aterro no pé do fuste
    (x = a + t_base): o empuxo, linear por trechos entre esses pontos, fica exato na interpolação bilinear da casca, e
    o solo sobre o talão começa numa linha da malha.

    S.7d: as divisões ao longo da linha passam pela projeção, na superfície média do fuste, de cada ponto de
    `pontos_linha` (planta: base de pilar e eixo de viga apoiados no topo), para que a peça ligue a um nó do topo
    na sua posição, e não ao nó vizinho da malha. Pontos a menos de `CORTE_MINIMO` de uma ponta do trecho ou de
    outro corte se juntam a ele (sem casca estreita)."""
    if tamanho <= 0:
        raise ValueError("tamanho da malha do muro deve ser positivo")
    trechos = mu._trechos(m.pontos)
    if not trechos:
        raise ValueError(f"muro {m.nome}: linha sem trecho")
    if not engastada and (kv <= 0 or kh <= 0):
        raise ValueError(f"muro {m.nome}: base sobre molas pede kv e kh positivos")
    H, h, B = float(m.altura), float(m.altura_base), float(m.largura_base)
    a = float(m.ponta)
    xm = x_media(m)
    z_topo = mu.cota_do_topo(m, cota_planta)
    z_fundo = z_topo - H
    y_pe = h if engastada else h / 2.0
    z_pe = z_fundo + y_pe
    saida = MalhaMuro(m.id, z_topo=z_topo, z_pe=z_pe, x_media=xm)
    mods = tuple((c, (1.0, 1.0)) for c in conjuntos)

    def origem(papel: str, motivo: str, intervalo=None):
        return (ct.OrigemAnalitica(m.id, m.revisao, papel, intervalo, ocorrencia, 1, motivo),)

    # divisões ao longo da linha: frações em cada trecho, pelos cortes da projeção dos pontos de apoio (S.7d)
    cortes_trecho = _cortes_da_linha(mu.paralela(m.pontos, mu.deslocamento_esquerda(m, xm)), pontos_linha)
    fracoes = []
    for k, (p0, p1) in enumerate(trechos):
        L = math.dist(p0, p1)
        fracoes.append([c / L for c in _com_cortes(0.0, L, tamanho, [f * L for f in cortes_trecho.get(k, ())])])

    def pontos_da_linha(x: float) -> list[tuple[float, float]]:
        par = mu.paralela(m.pontos, mu.deslocamento_esquerda(m, x))
        pts = []
        for k, fr in enumerate(fracoes):
            q0, q1 = par[k], par[k + 1]
            for j, f in enumerate(fr):
                if k > 0 and j == 0:
                    continue                    # vértice interno: o mesmo ponto do fim do trecho anterior
                pts.append((q0[0] + (q1[0] - q0[0]) * f, q0[1] + (q1[1] - q0[1]) * f))
        return pts

    nos: dict[tuple, str] = {}

    def no(chave: tuple, x: float, y: float, z: float) -> str:
        if chave not in nos:
            ident = ct.id_curto("NMU", m.id, ocorrencia, *chave)
            nos[chave] = ident
            saida.nos.append(ct.NoAnalitico(ident, ct.arred(x), ct.arred(y), ct.arred(z), ct.TODOS_GL, corpo,
                                            planta_id, ocorrencia, origem("no", "muro em casca (S.7b2)")))
        return nos[chave]

    # fuste: fileiras em z, do pé ao topo
    linha_m = pontos_da_linha(xm)
    zs = [z_fundo + y for y in _com_cortes(y_pe, H, tamanho, (h, *cortes_fuste))]
    ns = len(linha_m)
    ids_f = [[no(("F", j, k), *linha_m[k], zs[j]) for k in range(ns)] for j in range(len(zs))]
    saida.pe, saida.topo = list(ids_f[0]), list(ids_f[-1])
    esquerdo = m.lado_aterro == "Esquerdo"
    for j in range(len(zs) - 1):
        t = espessura_fuste(m, (zs[j] + zs[j + 1]) / 2.0 - z_fundo)
        for k in range(ns - 1):
            q = (ids_f[j][k], ids_f[j][k + 1], ids_f[j + 1][k + 1], ids_f[j + 1][k])
            # e3 = 2·(d × ẑ) aponta para a direita da linha; o aterro à esquerda: e3 do aterro para o lado livre
            if not esquerdo:
                q = (q[0], q[3], q[2], q[1])
            ident = ct.id_curto("CMU", m.id, ocorrencia, "F", j, k)
            saida.fuste.append(ident)
            faixa = (ct.arred(zs[j] - z_fundo), ct.arred(zs[j + 1] - z_fundo))
            saida.cascas.append(ct.CascaAnalitica(ident, q, ct.arred(t), material_id, mods,
                                                  origem("casca", "fuste do muro", faixa), "muro_fuste"))
    if engastada:
        for ident in saida.pe:
            saida.vinculos.append(ct.Vinculo(ct.id_curto("VMU", m.id, ocorrencia, ident), ident, ct.TODOS_GL, (), "kN/m", False,
                                             origem("apoio", "engaste do fuste no topo da base (opção explícita)")))
        return saida

    # base: linhas em x de 0 a B, com x_m entre elas (o nó do pé é comum ao fuste)
    face = a + float(m.espessura_base)                     # face do aterro no pé do fuste (início do talão)
    # P.6c9a: corte também na face livre (x = a, fim da ponta), para a ponta ter fileira dos dois lados da face, onde
    # o dimensionamento lê M e V (sem ele, com a malha de 0,5 m a ponta inteira vira uma fileira e o esforço da face
    # sai do centro dela, menor)
    ponta = _com_cortes(0.0, xm, tamanho, (a,))
    xs = (ponta[:-1] + _com_cortes(xm, B, tamanho, (face,)) if xm < B - 1e-9 else ponta)
    linhas = []
    for i, x in enumerate(xs):
        if abs(x - xm) < 1e-9:
            linhas.append(saida.pe)
        else:
            pts = pontos_da_linha(x)
            linhas.append([no(("B", i, k), *pts[k], z_pe) for k in range(ns)])
    coord = {n.id: (n.x, n.y) for n in saida.nos}
    for i in range(len(xs) - 1):
        for k in range(ns - 1):
            q = (linhas[i][k], linhas[i][k + 1], linhas[i + 1][k + 1], linhas[i + 1][k])
            p = [coord[n] for n in q]
            cruz = (p[2][0] - p[0][0]) * (p[3][1] - p[1][1]) - (p[2][1] - p[0][1]) * (p[3][0] - p[1][0])
            if cruz < 0:
                q = (q[0], q[3], q[2], q[1])
            ident = ct.id_curto("CMU", m.id, ocorrencia, "B", i, k)
            saida.base.append(ident)
            saida.cascas.append(ct.CascaAnalitica(ident, q, ct.arred(h), material_id, mods,
                                                  origem("casca", "base do muro sobre o solo (Winkler; D-193, D-195)",
                                                         (ct.arred(xs[i]), ct.arred(xs[i + 1]))),
                                                  "muro_base", (float(kh), float(kv))))
    return saida


__all__ = ["MalhaMuro", "malha_do_muro", "kv_de_bowles", "espessura_fuste", "FS_BOWLES"]
