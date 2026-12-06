"""Edição dos cabos em planta das lajes protendidas (LP.5b, aba «Cabos» do editor, como o EAGLPRO do TQS). Sem Qt.

Comandos do EAGLPRO (levantamento de 05/12/2026, captura 04/29): «Dados cabo» + «Inserir cabo» (cabo avulso, «Ident.
RPU −1»), «Inserir ponto»/«Remover ponto» (alinhamento), «Inserir intermediária»/«Remover intermediária» (ancoragem),
e o que os «Parâmetros de cabos» mostram: «Círculo/Interferência de cabos» e «Sobreposição de cabos». Mais o desvio
automático dos cabos em furos e pilares.

Regras de norma (NBR 6118:2023, iguais na 2014):
- 20.3.2.3: espaçamento mínimo de 5 cm entre cabos ou feixes (sobreposição em planta);
- 20.3.2.4: cobrimento mínimo de 7,5 cm do cabo à face de aberturas da laje (folga no furo);
- 20.3.2.5: desvio no plano da laje com inclinação máxima de 1/10 na corda do trecho, em curva parabólica em planta,
  e 5 cm entre cabos na região central da curva (os cabos desviados se empilham);
- 20.3.2.6: pelo menos dois cabos em cada direção passam por dentro da armadura longitudinal dos pilares (colapso
  progressivo): no desvio em pilares, os dois mais perto do centro do pilar ficam e só os outros desviam.
Hipóteses (D-1233): folga do cabo à face do pilar igual à dos furos (7,5 cm, a mais conservadora das duas da norma);
largura do feixe em planta = cordoalhas lado a lado com a capa de PEAD (Ø + 2·1,5 mm cada, a capa da D-1153);
interferência num cruzamento quando a diferença de altura dos eixos é menor que a soma dos raios com a capa.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Any, Sequence

from estructo.geometria import poligonos as pg
from estructo.modelo import protensao_lajes as pl

Ponto = tuple[float, float]

ESPACAMENTO_MINIMO = 0.05       # m, 20.3.2.3 e 20.3.2.5
FOLGA_FURO = 0.075              # m, 20.3.2.4
FOLGA_PILAR = 0.075             # m, HIPÓTESE D-1233 (igual à do furo)
INCLINACAO_DESVIO = 0.10        # 20.3.2.5: 1/10 na corda
INCLINACAO_GRIP = 1.0 / 12.0    # arrasto do grip em planta: 1/12 (regra do Eng. Rodrigo, 06/12/2026; critério)
CABOS_NO_PILAR = 2              # 20.3.2.6
CAPA_MM = 1.5                   # mm, capa de PEAD (D-1153)
PONTOS_TRANSICAO = 6            # pontos de cada meia parábola da transição do desvio
CRUZAMENTO, INTERFERENCIA, SOBREPOSICAO, SEM_ALTURA = "cruzamento", "interferência", "sobreposição", "sem altura"


# --- geometria ao longo do cabo --------------------------------------------------------------------------------------
def abscissa(pontos: Sequence[Ponto], p: Ponto) -> tuple[float, int, Ponto, float]:
    """(s, i, pé, distância): abscissa (m) do pé da perpendicular de `p` na polilinha, o índice do trecho e a distância."""
    melhor = (0.0, 0, tuple(pontos[0]), math.inf)
    s0 = 0.0
    for i, (a, b) in enumerate(zip(pontos, pontos[1:])):
        L = math.dist(a, b)
        t = 0.0 if L < 1e-12 else max(0.0, min(1.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1]))
                                              / (L * L)))
        q = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        d = math.dist(p, q)
        if d < melhor[3] - 1e-12:
            melhor = (s0 + t * L, i, q, d)
        s0 += L
    return melhor


def ponto_em(pontos: Sequence[Ponto], s: float) -> Ponto:
    """Ponto da polilinha na abscissa s (m), presa às pontas."""
    falta = max(s, 0.0)
    for a, b in zip(pontos, pontos[1:]):
        L = math.dist(a, b)
        if L >= falta and L > 0:
            t = falta / L
            return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        falta -= L
    return tuple(pontos[-1])


def largura_do_feixe(cabo) -> float:
    """m: as cordoalhas lado a lado em planta, cada uma com a capa (HIPÓTESE D-1233)."""
    return max(1, int(cabo.cordoalhas)) * (float(cabo.bitola) + 2.0 * CAPA_MM) / 1000.0


def raio_com_capa_cm(cabo) -> float:
    """cm: meia bitola mais a capa de PEAD (a mesma da D-1153 no e máx)."""
    return float(cabo.bitola) / 20.0 + CAPA_MM / 10.0


def altura_em(cabo, fracao: float) -> float | None:
    """Altura (cm) do eixo do cabo acima do fundo local na fração dada do comprimento; None sem `alturas`."""
    al = sorted(cabo.alturas or [])
    if not al:
        return None
    if fracao <= al[0][0]:
        return al[0][1]
    for (f0, h0), (f1, h1) in zip(al, al[1:]):
        if f0 <= fracao <= f1:
            return h0 if f1 - f0 < 1e-12 else h0 + (h1 - h0) * (fracao - f0) / (f1 - f0)
    return al[-1][1]


def alturas_da_elevacao(ev) -> list[tuple[float, float]]:
    """(fração, cm) da altura do eixo do cabo acima do fundo LOCAL da laje, pelas estações da elevação da RPU
    (`lajes.elevacao_rpu`): z do perfil (do fundo mais baixo) menos o degrau do fundo naquela estação."""
    L = float(ev.comprimento) or 1.0
    saida = []
    for s, sc in zip(ev.estacoes, ev.secoes):
        h = float(ev.cabo.z(s * 100.0)) - 100.0 * (float(sc.fundo) - float(ev.referencia))
        saida.append((round(s / L, 5), round(h, 2)))
    return saida


# --- comandos de alinhamento e de ancoragem ---------------------------------------------------------------------------
def com_ponto_inserido(cabo, p: Ponto) -> dict[str, Any]:
    """«Inserir ponto» do EAGLPRO: o pé de `p` no cabo vira um vértice (para arrastar pelo grip). Sem efeito na ponta."""
    pts = [tuple(q) for q in cabo.pontos]
    s, i, pe, _d = abscissa(pts, p)
    if s < 1e-3 or s > pg.comprimento(pts) - 1e-3 or any(math.dist(pe, q) < 1e-3 for q in pts):
        return {}
    pts.insert(i + 1, (round(pe[0], 4), round(pe[1], 4)))
    return {"pontos": pts, "alinhamento_editado": True}


def sem_ponto(cabo, p: Ponto) -> dict[str, Any]:
    """«Remover ponto»: tira o vértice interno mais perto de `p` (as pontas ficam; o cabo fica com 2 pontos ou mais)."""
    pts = [tuple(q) for q in cabo.pontos]
    if len(pts) <= 2:
        return {}
    i = min(range(1, len(pts) - 1), key=lambda k: math.dist(pts[k], p))
    del pts[i]
    return {"pontos": pts, "alinhamento_editado": True}


def ponto_no_limite_de_desvio(pontos: Sequence[Ponto], i: int, p: Ponto,
                               inclinacao: float = INCLINACAO_GRIP) -> Ponto:
    """O vértice `i` levado a `p` sem que os trechos vizinhos se inclinem mais que `inclinacao` (1/12, regra do Eng.
    Rodrigo, 06/12/2026) em relação ao eixo do cabo (a reta da 1ª à última ponta): no referencial do eixo (s ao
    longo, t transversal), t fica na faixa ±inclinacao·|Δs| de cada vizinho; com os vizinhos já fora do limite, o
    ponto mais perto dessa faixa. O s não muda (o grip anda livre ao longo do cabo)."""
    a, b = pontos[0], pontos[-1]
    if i in (0, len(pontos) - 1) and len(pontos) > 2:        # ponta: o eixo pelos outros pontos
        a, b = (pontos[1], pontos[-1]) if i == 0 else (pontos[0], pontos[-2])
    ux, uy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(ux, uy)
    if n < 1e-9 or inclinacao <= 0:
        return (float(p[0]), float(p[1]))
    ux, uy = ux / n, uy / n

    def st(q):
        return ((q[0] - a[0]) * ux + (q[1] - a[1]) * uy, -(q[0] - a[0]) * uy + (q[1] - a[1]) * ux)
    s, t = st(p)
    baixo, cima = -math.inf, math.inf
    for k in (i - 1, i + 1):
        if 0 <= k < len(pontos):
            sk, tk = st(pontos[k])
            folga = inclinacao * abs(s - sk)
            baixo, cima = max(baixo, tk - folga), min(cima, tk + folga)
    t = (baixo + cima) / 2.0 if baixo > cima else min(max(t, baixo), cima)
    return (a[0] + s * ux - t * uy, a[1] + s * uy + t * ux)


def com_vertice_movido(cabo, i: int, p: Ponto, inclinacao: float | None = None) -> dict[str, Any]:
    """Grip do vértice `i` levado a `p`; com `inclinacao`, preso ao limite de desvio (`ponto_no_limite_de_desvio`)."""
    pts = [tuple(q) for q in cabo.pontos]
    if inclinacao:
        p = ponto_no_limite_de_desvio(pts, i, p, inclinacao)
    pts[i] = (round(float(p[0]), 4), round(float(p[1]), 4))
    return {"pontos": pts, "alinhamento_editado": True}


def com_intermediaria(cabo, p: Ponto, minimo: float = 0.30) -> dict[str, Any]:
    """«Inserir intermediária»: ancoragem intermediária no pé de `p` (abscissa em m), a pelo menos `minimo` das pontas
    e das outras intermediárias (a placa e o macaco precisam de lugar; HIPÓTESE D-1233)."""
    s = abscissa(cabo.pontos, p)[0]
    L = pl.comprimento_do_cabo(cabo)
    if s < minimo or s > L - minimo or any(abs(s - x) < minimo for x in cabo.intermediarias):
        return {}
    return {"intermediarias": sorted([*cabo.intermediarias, round(s, 3)])}


def sem_intermediaria(cabo, p: Ponto) -> dict[str, Any]:
    """«Remover intermediária»: tira a intermediária mais perto de `p`."""
    if not cabo.intermediarias:
        return {}
    s = abscissa(cabo.pontos, p)[0]
    k = min(range(len(cabo.intermediarias)), key=lambda j: abs(cabo.intermediarias[j] - s))
    return {"intermediarias": [x for j, x in enumerate(cabo.intermediarias) if j != k]}


def numero_livre(pavimento) -> int:
    """Número do próximo cabo avulso: o seguinte ao maior número das RPUs e dos cabos do pavimento."""
    nums = [pl.numero_da_rpu(r) for r in getattr(pavimento, "rpus", []) or []]
    nums += [int(c.numero) for c in getattr(pavimento, "cabos_laje", []) or []]
    return max(nums, default=0) + 1


def direcao_da_linha(pontos: Sequence[Ponto]) -> str:
    """Principal quando a corda está mais perto de x, Secundária quando mais perto de y."""
    (x0, y0), (x1, y1) = pontos[0], pontos[-1]
    return pl.DIRECOES[0] if abs(x1 - x0) >= abs(y1 - y0) else pl.DIRECOES[1]


def cabo_avulso(pontos: Sequence[Ponto], modelo, numero: int, direcao: str | None = None):
    """«Inserir cabo» do EAGLPRO: cabo por 2 ou mais pontos, com os «Dados cabo» do próximo cabo (`modelo`), sem RPU
    («Ident. RPU −1»). A direção é a da corda (pedida pela direção ativa quando dada)."""
    pts = [(round(float(x), 4), round(float(y), 4)) for x, y in pontos]
    return replace(modelo, id=pl._novo_id(), rpu_id="", numero=int(numero), indice=1, nome=f"Cabo {numero}",
                   direcao=direcao or direcao_da_linha(pts), pontos=pts, alturas=list(modelo.alturas),
                   intermediarias=[], alinhamento_editado=True)


# --- desvio em furos e pilares ---------------------------------------------------------------------------------------
@dataclass
class Obstaculo:
    tipo: str               # "pilar" ou "furo"
    nome: str
    contorno: list[Ponto]


def obstaculos_do_pavimento(edificio, pavimento) -> list[Obstaculo]:
    """Pilares (ativos na planta) e furos das lajes (aberturas e anéis internos das lajes)."""
    from estructo import planta
    saida: list[Obstaculo] = []
    for f in planta.figuras_da_planta(edificio, pavimento.id):
        if f.camada != "ativo":
            continue
        if f.tipo == "Pilar":
            saida.extend(Obstaculo("pilar", f.titulo or f.nome, list(c)) for c in f.contornos if len(c) >= 3)
        elif f.tipo == "Abertura":
            saida.extend(Obstaculo("furo", f.titulo or f.nome, list(c)) for c in f.contornos if len(c) >= 3)
        elif f.tipo == "Laje":
            saida.extend(Obstaculo("furo", f"furo da {f.titulo or f.nome}", list(c)) for c in f.furos if len(c) >= 3)
    return saida


@dataclass
class Desvio:
    """Resultado do desvio: {id do cabo: campos novos} e os avisos."""
    campos: dict[str, dict[str, Any]] = field(default_factory=dict)
    avisos: list[str] = field(default_factory=list)


def _deslocamento(s: float, s0: float, s1: float, lt0: float, lt1: float, d: float) -> float:
    """Deslocamento lateral na abscissa s de um desvio de amplitude d com patamar [s0, s1] e transições parabólicas
    (duas meias parábolas, 20.3.2.5) de comprimento lt0 antes e lt1 depois."""
    if s0 <= s <= s1:
        return d
    if s < s0:
        if lt0 <= 1e-9 or s <= s0 - lt0:
            return 0.0
        xi = (s - (s0 - lt0)) / lt0
    else:
        if lt1 <= 1e-9 or s >= s1 + lt1:
            return 0.0
        xi = ((s1 + lt1) - s) / lt1
    return d * (2.0 * xi * xi if xi <= 0.5 else 1.0 - 2.0 * (1.0 - xi) ** 2)


def desviar(cabos: Sequence, obstaculos: Sequence[Obstaculo], folga_furo: float = FOLGA_FURO,
            folga_pilar: float = FOLGA_PILAR, inclinacao: float = INCLINACAO_DESVIO,
            espacamento: float = ESPACAMENTO_MINIMO, cabos_no_pilar: int = CABOS_NO_PILAR) -> Desvio:
    """Desvio em planta dos cabos que passam por furos e pilares (NBR 6118 20.3.2.4–20.3.2.6). Os cabos de uma mesma
    RPU (ou cada avulso) formam uma família paralela; em cada obstáculo atravessado, os cabos de cada lado do centro
    dele saem para o seu lado até a folga e se empilham a `espacamento` uns dos outros (os de fora só andam se
    preciso); o patamar cobre o obstáculo com a folga e as transições têm corda de inclinação `inclinacao`, em duas
    meias parábolas. Nos pilares, até `cabos_no_pilar` cabos cujo eixo já passa dentro do pilar (faces incluídas)
    ficam (os mais perto do centro); com menos que isso atravessando o pilar, aviso. As pontas não se movem; transição que não cabe antes da ponta vira aviso."""
    out = Desvio()
    familias: dict[str, list] = {}
    for c in cabos:
        if len(c.pontos) >= 2:
            familias.setdefault(c.rpu_id or c.id, []).append(c)
    for lista in familias.values():
        a, b = lista[0].pontos[0], lista[0].pontos[-1]
        L0 = math.dist(a, b) or 1.0
        u = ((b[0] - a[0]) / L0, (b[1] - a[1]) / L0)
        n = (-u[1], u[0])

        def st(p):
            return ((p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1], (p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1])
        info = {}
        for c in lista:
            ss = [st(p) for p in c.pontos]
            info[c.id] = (min(q[0] for q in ss), max(q[0] for q in ss), sum(q[1] for q in ss) / len(ss),
                          largura_do_feixe(c) / 2.0)
        bumps: dict[str, list[tuple[float, float, float, float, float]]] = {c.id: [] for c in lista}
        for ob in obstaculos:
            folga = folga_pilar if ob.tipo == "pilar" else folga_furo
            q = [st(p) for p in ob.contorno]
            o0, o1 = min(x for x, _ in q), max(x for x, _ in q)
            t0, t1 = min(y for _, y in q), max(y for _, y in q)
            tm = (t0 + t1) / 2.0
            atingidos = [c for c in lista
                         if info[c.id][0] < o1 + folga and info[c.id][1] > o0 - folga
                         and t0 - folga - info[c.id][3] < info[c.id][2] < t1 + folga + info[c.id][3]]
            if not atingidos:
                continue
            ficam: set[str] = set()
            if ob.tipo == "pilar" and cabos_no_pilar > 0:
                dentro = sorted((c for c in atingidos if t0 - 1e-6 <= info[c.id][2] <= t1 + 1e-6),
                                key=lambda c: abs(info[c.id][2] - tm))
                ficam = {c.id for c in dentro[:cabos_no_pilar]}
                if len(ficam) < cabos_no_pilar and info[lista[0].id][0] < o0 and info[lista[0].id][1] > o1:
                    out.avisos.append(f"{ob.nome}: só {len(ficam)} cabo(s) de {lista[0].nome.rsplit('.', 1)[0]} "
                                      f"passa(m) por dentro do pilar; a NBR 6118 (20.3.2.6) pede {cabos_no_pilar}")
            desviam = [c for c in atingidos if c.id not in ficam]
            if not desviam:
                continue
            s0, s1 = o0 - folga, o1 + folga
            for lado in (-1.0, 1.0):
                # cabos deste lado, do mais perto do obstáculo para fora (só os da faixa longitudinal do obstáculo)
                deste = [c for c in lista if ((info[c.id][2] >= tm) if lado > 0 else (info[c.id][2] < tm))
                         and info[c.id][0] < s1 and info[c.id][1] > s0 and c.id not in ficam]
                deste.sort(key=lambda c: (info[c.id][2] - tm) * lado)
                limite = (t1 + folga) if lado > 0 else (t0 - folga)
                anterior = None
                for c in deste:
                    t, w = info[c.id][2], info[c.id][3]
                    alvo = limite + lado * w if anterior is None else anterior[0] + lado * (anterior[1] + w + espacamento)
                    novo = max(t, alvo) if lado > 0 else min(t, alvo)
                    if c not in desviam and abs(novo - t) < 1e-9:
                        break                                   # daqui para fora ninguém precisa andar
                    d = novo - t
                    if abs(d) > 1e-9:
                        lt = abs(d) / inclinacao
                        bumps[c.id].append((s0, s1, lt, lt, d))
                        if s0 - lt < info[c.id][0] - 1e-6 or s1 + lt > info[c.id][1] + 1e-6:
                            out.avisos.append(f"{c.nome}: o desvio em {ob.nome} não cabe com inclinação 1/"
                                              f"{1.0 / inclinacao:g} antes da ponta (20.3.2.5)")
                    anterior = (novo, w)
        for c in lista:
            bs = bumps[c.id]
            if not bs:
                continue
            s_cab0 = info[c.id][0]
            # abscissas da nova linha: os vértices originais e os pontos das transições e dos patamares
            marcas = set()
            for s0, s1, lt0, lt1, _d in bs:
                for k in range(PONTOS_TRANSICAO + 1):
                    marcas.add(s0 - lt0 + lt0 * k / PONTOS_TRANSICAO)
                    marcas.add(s1 + lt1 * k / PONTOS_TRANSICAO)
            pts = [tuple(p) for p in c.pontos]
            Lc = pg.comprimento(pts)
            base = [abscissa(pts, p)[0] for p in pts]
            ss = sorted({*base, *(min(max(m - s_cab0, 0.0), Lc) for m in marcas)})
            novos = []
            conflito = False
            for s in ss:
                p = ponto_em(pts, s)
                sl = st(p)[0]
                ds = [_deslocamento(sl, *bb) for bb in bs]
                pos = max((x for x in ds if x > 0), default=0.0)
                neg = min((x for x in ds if x < 0), default=0.0)
                conflito = conflito or (pos > 0 and neg < 0)
                d = pos + neg
                q = (round(p[0] + d * n[0], 4), round(p[1] + d * n[1], 4))
                if not novos or math.dist(q, novos[-1]) > 1e-4:
                    novos.append(q)
            # tira os pontos alinhados (sobra só o que muda a linha)
            limpos = [novos[0]]
            for k in range(1, len(novos) - 1):
                p0, p1, p2 = limpos[-1], novos[k], novos[k + 1]
                if pg.distancia_ponto_segmento(p1, p0, p2) > 1e-4:
                    limpos.append(p1)
            limpos.append(novos[-1])
            if conflito:
                out.avisos.append(f"{c.nome}: dois desvios para lados opostos se sobrepõem; confira a linha")
            out.campos[c.id] = {"pontos": limpos, "alinhamento_editado": True}
    return out


# --- interferências ----------------------------------------------------------------------------------------------------
@dataclass
class Interferencia:
    tipo: str                    # CRUZAMENTO (sem problema), INTERFERENCIA, SOBREPOSICAO, SEM_ALTURA
    ponto: Ponto
    ids: tuple[str, str]
    texto: str
    alturas: tuple[float | None, float | None] = (None, None)


def _cruzamento(p1, p2, p3, p4) -> tuple[float, float] | None:
    """(t, u) do cruzamento dos segmentos p1–p2 e p3–p4 (0 ≤ t, u ≤ 1), ou None."""
    d = (p2[0] - p1[0]) * (p4[1] - p3[1]) - (p2[1] - p1[1]) * (p4[0] - p3[0])
    if abs(d) < 1e-12:
        return None
    t = ((p3[0] - p1[0]) * (p4[1] - p3[1]) - (p3[1] - p1[1]) * (p4[0] - p3[0])) / d
    w = ((p3[0] - p1[0]) * (p2[1] - p1[1]) - (p3[1] - p1[1]) * (p2[0] - p1[0])) / d
    return (t, w) if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= w <= 1 + 1e-9 else None


def _dist_segmentos(a, b, c, d) -> tuple[float, Ponto]:
    """Menor distância entre os segmentos a–b e c–d e o ponto médio dos pontos mais próximos."""
    if _cruzamento(a, b, c, d) is not None:
        t, _ = _cruzamento(a, b, c, d)
        return 0.0, (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
    opcoes = []
    for p, (q0, q1) in ((a, (c, d)), (b, (c, d)), (c, (a, b)), (d, (a, b))):
        s, _i, pe, dist = abscissa([q0, q1], p)
        opcoes.append((dist, ((p[0] + pe[0]) / 2.0, (p[1] + pe[1]) / 2.0)))
    return min(opcoes, key=lambda x: x[0])


def _caixa(c, margem: float = 0.0):
    xs, ys = [p[0] for p in c.pontos], [p[1] for p in c.pontos]
    return min(xs) - margem, min(ys) - margem, max(xs) + margem, max(ys) + margem


def interferencias(cabos: Sequence, espacamento: float = ESPACAMENTO_MINIMO) -> list[Interferencia]:
    """Cruzamentos e conflitos entre os cabos em planta:
    - cabos de direções diferentes que se cruzam: CRUZAMENTO com as alturas dos dois (cm, do fundo local); vira
      INTERFERENCIA quando a diferença de altura é menor que a soma dos raios com a capa (os dois não cabem um sobre o
      outro); SEM_ALTURA quando algum cabo não tem perfil (avulso);
    - cabos da mesma direção a menos de `espacamento` livre um do outro (20.3.2.3, descontada a meia largura dos
      feixes): SOBREPOSICAO, no ponto mais próximo."""
    saida: list[Interferencia] = []
    lista = [c for c in cabos if len(c.pontos) >= 2]
    caixas = {c.id: _caixa(c, 0.5) for c in lista}
    for i, c1 in enumerate(lista):
        for c2 in lista[i + 1:]:
            k1, k2 = caixas[c1.id], caixas[c2.id]
            if k1[0] > k2[2] or k2[0] > k1[2] or k1[1] > k2[3] or k2[1] > k1[3]:
                continue
            if c1.direcao != c2.direcao:
                L1, L2 = pl.comprimento_do_cabo(c1), pl.comprimento_do_cabo(c2)
                sa = 0.0
                for a, b in zip(c1.pontos, c1.pontos[1:]):
                    sb = 0.0
                    for c, d in zip(c2.pontos, c2.pontos[1:]):
                        x = _cruzamento(a, b, c, d)
                        if x is not None:
                            t, w = x
                            p = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
                            h1 = altura_em(c1, (sa + t * math.dist(a, b)) / L1)
                            h2 = altura_em(c2, (sb + w * math.dist(c, d)) / L2)
                            if h1 is None or h2 is None:
                                saida.append(Interferencia(SEM_ALTURA, p, (c1.id, c2.id),
                                                           f"{c1.nome} × {c2.nome}: cruzamento sem a altura de um dos "
                                                           "cabos (gere pela RPU para conferir)", (h1, h2)))
                            elif abs(h1 - h2) < raio_com_capa_cm(c1) + raio_com_capa_cm(c2) - 1e-9:
                                saida.append(Interferencia(
                                    INTERFERENCIA, p, (c1.id, c2.id),
                                    f"{c1.nome} × {c2.nome}: interferência no cruzamento em ({p[0]:.2f}; {p[1]:.2f}) m,"
                                    f" alturas {h1:.1f} e {h2:.1f} cm do fundo (diferença menor que "
                                    f"{raio_com_capa_cm(c1) + raio_com_capa_cm(c2):.2f} cm)", (h1, h2)))
                            else:
                                saida.append(Interferencia(CRUZAMENTO, p, (c1.id, c2.id),
                                                           f"{c1.nome} × {c2.nome}: alturas {h1:.1f} e {h2:.1f} cm",
                                                           (h1, h2)))
                        sb += math.dist(c, d)
                    sa += math.dist(a, b)
            else:
                minimo = (largura_do_feixe(c1) + largura_do_feixe(c2)) / 2.0 + espacamento
                melhor = (math.inf, (0.0, 0.0))
                for a, b in zip(c1.pontos, c1.pontos[1:]):
                    for c, d in zip(c2.pontos, c2.pontos[1:]):
                        x = _dist_segmentos(a, b, c, d)
                        if x[0] < melhor[0]:
                            melhor = x
                if melhor[0] < minimo - 1e-6:
                    livre = max(melhor[0] - (largura_do_feixe(c1) + largura_do_feixe(c2)) / 2.0, 0.0)
                    saida.append(Interferencia(
                        SOBREPOSICAO, melhor[1], (c1.id, c2.id),
                        f"{c1.nome} × {c2.nome}: {100.0 * livre:.1f} cm livres entre os feixes, menos que "
                        f"{100.0 * espacamento:.0f} cm (NBR 6118, 20.3.2.3)"))
    return saida
