"""Os dois símbolos próprios dos desenhos de estrutura metálica (MET.30, 25/12/2026): o símbolo de solda e a marca com moldura. Sem Qt.

São anotações («Solda» e «Marca», `modelo.elementos.TIPOS_DESENHO`) com a especificação em `conteudo`. A geometria sai de uma função só,
`partes`, e a tela e o DXF desenham o que ela devolve: o que se vê no editor é o que se imprime.

Símbolo de solda pela AWS A2.4 (a convenção da NBR 8800 e do escritório): o que está embaixo da linha de referência é do lado da seta e o que
está em cima é do outro lado; da esquerda para a direita, sempre: tamanho, símbolo, comprimento e passo, com o cateto em pé do filete à
esquerda; o círculo no joelho é a solda em todo o contorno, a bandeira é a solda de obra e a cauda traz a referência.

Tamanhos em mm de papel, proporcionais à altura do texto da anotação.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.desenho.fonte_romans import largura_do_texto
from estructo.modelo.elementos import TAG_MAX_PONTOS

Ponto = tuple[float, float]

TIPOS_SOLDA = ("Nenhuma", "Filete", "Chanfro reto", "Chanfro em V", "Meio V (bisel)", "Chanfro em U", "Chanfro em J", "V curvo", "Meio V curvo",
               "Bujão ou rasgo", "Ponto", "Costura", "Reverso ou cobre-junta", "Revestimento", "Pino")
FACES = ("", "Plana", "Convexa", "Côncava")
ACABAMENTOS = ("", "C", "G", "H", "M", "R", "U")             # rebarbar, esmerilhar, martelar, usinar, laminar, qualquer
PREFIXOS = ("", "a", "z", "s")                              # garganta, perna, penetração (ISO 2553)
CAMPOS_DO_LADO = ("tipo", "prefixo", "tamanho", "garganta", "raiz", "angulo", "face", "acabamento", "comprimento", "passo")
CAMPOS_DA_SOLDA = ("abaixo", "acima", "contorno", "obra", "alternada", "cauda", "setas", "sentido")
SENTIDOS = ("", "direita", "esquerda")                      # para onde o trecho horizontal sai do joelho; vazio: para longe da ponta
AJUSTES = ("setas", "sentido")                              # o que é do lugar do símbolo no desenho, e não da solda
CAMPOS_DA_MARCA = ("moldura", "origem", "modelo", "setas")      # `modelo`: o texto com os campos da peça, como «<marca>»; ver `setas`

MOLDURAS = ("Sem moldura", "Linha", "Retangular", "Redonda", "Círculo", "Losango", "Hexágono", "Triângulo", "Afiada", "Nível")

SETA_MM, MEIA_SETA_MM = 1.8, 0.5
LARGURA_DO_TEXTO_MM = 0.4       # folga entre um texto e o vizinho, em alturas
PASSOS_DO_ARCO = 8


@dataclass
class Partes:
    """O que se desenha, em m do documento. `textos`: (texto, ponto da base, altura em mm, «esquerda», «centro» ou «direita», ângulo em rad)."""
    linhas: list[list[Ponto]] = field(default_factory=list)
    cheios: list[list[Ponto]] = field(default_factory=list)
    circulos: list[tuple[Ponto, float]] = field(default_factory=list)
    textos: list[tuple[str, Ponto, float, str, float]] = field(default_factory=list)

    def caixa(self) -> tuple[float, float, float, float] | None:
        pts = [q for x in (*self.linhas, *self.cheios) for q in x]
        pts += [(c[0] + a * r, c[1] + a * r) for c, r in self.circulos for a in (-1, 1)]
        for _t, (x, y), _h, _al, _a in self.textos:
            pts.append((x, y))
        if not pts:
            return None
        return min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)


# --- a linha de chamada: os pontos --------------------------------------------------------------------------------------
def setas(d) -> int:
    """Quantas pontas a linha de chamada tem. Em `pontos` vêm as pontas, depois as dobras da linha e, no fim, o lugar do texto: assim tudo o que
    move, gira ou escala a anotação leva as setas junto."""
    return max(1, int((d.conteudo or {}).get("setas") or 1))


def dobras(d) -> list[Ponto]:
    return [tuple(q) for q in d.pontos[setas(d):-1]]


def ajustes(conteudo: dict | None) -> dict:
    """As setas e o sentido do trecho: ficam quando a especificação da solda é trocada."""
    return {k: v for k, v in (conteudo or {}).items() if k in AJUSTES}


def _antes(d) -> Ponto:
    """O ponto da linha vizinho do texto."""
    return (dobras(d) or [tuple(d.pontos[0])])[-1]


# --- a especificação --------------------------------------------------------------------------------------------------
def lado(tipo: str = "Nenhuma", **campos) -> dict:
    return {**{k: "" for k in CAMPOS_DO_LADO}, "tipo": tipo, **campos}


def solda(abaixo: dict | None = None, acima: dict | None = None, contorno: bool = False, obra: bool = False, alternada: bool = False,
          cauda: str = "") -> dict:
    return {"abaixo": abaixo or lado(), "acima": acima or lado(), "contorno": contorno, "obra": obra, "alternada": alternada, "cauda": cauda}


def completar(espec: dict) -> dict:
    """A especificação com todos os campos (o que falta fica no padrão)."""
    base = solda()
    return {**base, **{k: v for k, v in espec.items() if k not in ("abaixo", "acima")},
            **{k: {**base[k], **(espec.get(k) or {})} for k in ("abaixo", "acima")}}


def erros_da_solda(espec) -> list[str]:
    if not isinstance(espec, dict):
        return ["a solda não tem especificação"]
    erros = [f"campo desconhecido na solda ({k})" for k in espec if k not in CAMPOS_DA_SOLDA]
    for nome in ("abaixo", "acima"):
        q = espec.get(nome) or {}
        if not isinstance(q, dict):
            erros.append(f"solda {nome} da linha inválida")
            continue
        erros += [f"campo desconhecido na solda {nome} da linha ({k})" for k in q if k not in CAMPOS_DO_LADO]
        for campo, opcoes in (("tipo", TIPOS_SOLDA), ("prefixo", PREFIXOS), ("face", FACES), ("acabamento", ACABAMENTOS)):
            if q.get(campo, opcoes[0]) not in opcoes:
                erros.append(f"{campo} desconhecido na solda {nome} da linha ({q.get(campo)})")
        erros += [f"{k} da solda {nome} da linha deve ser texto" for k in ("tamanho", "garganta", "raiz", "angulo", "comprimento", "passo")
                  if not isinstance(q.get(k, ""), str)]
    if espec.get("sentido", "") not in SENTIDOS:
        erros.append(f"sentido desconhecido no símbolo de solda ({espec.get('sentido')})")
    if not erros and all((espec.get(k) or {}).get("tipo", TIPOS_SOLDA[0]) == TIPOS_SOLDA[0] for k in ("abaixo", "acima")) and not espec.get("cauda"):
        erros.append("escolha o tipo da solda abaixo ou acima da linha, ou escreva a referência da cauda")
    return erros


def erros_da_marca(conteudo, texto: str) -> list[str]:
    if not isinstance(conteudo, dict):
        return ["a marca não tem moldura"]
    erros = [f"campo desconhecido na marca ({k})" for k in conteudo if k not in CAMPOS_DA_MARCA]
    if conteudo.get("moldura", MOLDURAS[0]) not in MOLDURAS:
        erros.append(f"moldura desconhecida ({conteudo.get('moldura')})")
    if not str(texto or "").strip():
        erros.append("a marca precisa de texto")
    return erros


def erros(d) -> list[str]:
    """Os problemas de uma anotação «Solda» ou «Marca»."""
    saida = erros_da_solda(d.conteudo) if d.tipo == "Solda" else erros_da_marca(d.conteudo, d.texto)
    n = d.conteudo.get("setas", 1) if isinstance(d.conteudo, dict) else 1
    if not isinstance(n, int) or isinstance(n, bool) or n < 1 or n > 1 and n >= len(d.pontos):
        saida.append("cada seta da linha de chamada precisa de uma ponta")
    if len(d.pontos) > TAG_MAX_PONTOS:
        saida.append(f"a tag chegou ao limite de {TAG_MAX_PONTOS} setas e dobras")
    return saida


def descricao(espec: dict) -> str:
    """Uma linha para as listas e as propriedades: «Filete 6, 50-150, contorno, obra»."""
    e = completar(espec)
    partes_ = []
    for nome, onde in (("abaixo", "seta"), ("acima", "outro lado")):
        q = e[nome]
        if q["tipo"] != TIPOS_SOLDA[0]:
            partes_.append(" ".join(x for x in (q["tipo"], q["prefixo"] + q["tamanho"], _passo(q), f"({onde})") if x))
    partes_ += [t for k, t in (("contorno", "em todo o contorno"), ("obra", "de obra"), ("alternada", "alternada")) if e[k]]
    return ", ".join([*partes_, *([e["cauda"]] if e["cauda"] else [])])


# --- o símbolo de solda -------------------------------------------------------------------------------------------------
def _passo(q: dict) -> str:
    return "-".join(x for x in (q["comprimento"], q["passo"]) if x)


def _tamanho(q: dict) -> str:
    return q["prefixo"] + q["tamanho"] + (f"({q['garganta']})" if q["garganta"] else "")


def _arco(cx: float, cy: float, rx: float, ry: float, a0: float, a1: float) -> list[Ponto]:
    """Da direção a0 à a1 (graus), em volta de (cx, cy)."""
    n = PASSOS_DO_ARCO
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


def _traco(tipo: str) -> tuple[list[list[Ponto]], list[tuple[Ponto, float]]]:
    """(linhas, círculos) do símbolo num quadrado de lado 1, centrado em u = 0, com v crescendo para longe da linha de referência."""
    if tipo == "Filete":
        return [[(-0.5, 0), (-0.5, 1), (0.5, 0), (-0.5, 0)]], []
    if tipo == "Chanfro reto":
        return [[(-0.2, 0), (-0.2, 1)], [(0.2, 0), (0.2, 1)]], []
    if tipo == "Chanfro em V":
        return [[(-0.5, 1), (0, 0), (0.5, 1)]], []
    if tipo == "Meio V (bisel)":
        return [[(-0.25, 0), (-0.25, 1)], [(-0.25, 0), (0.45, 1)]], []
    if tipo == "Chanfro em U":
        return [[(0, 0), (0, 0.45)], _arco(0, 1, 0.5, 0.55, 180, 360)], []
    if tipo == "Chanfro em J":
        return [[(-0.25, 0), (-0.25, 1)], _arco(-0.25, 1, 0.6, 0.6, 270, 360)], []
    if tipo == "V curvo":
        return [_arco(0.6, 0, 0.5, 1, 180, 90), _arco(-0.6, 0, 0.5, 1, 0, 90)], []
    if tipo == "Meio V curvo":
        return [[(-0.25, 0), (-0.25, 1)], _arco(0.45, 0, 0.5, 1, 180, 90)], []
    if tipo == "Bujão ou rasgo":
        return [[(-0.5, 0), (-0.5, 0.6), (0.5, 0.6), (0.5, 0)]], []
    if tipo == "Ponto":
        return [], [((0, 0.5), 0.5)]
    if tipo == "Costura":
        return [[(-0.7, 0.35), (0.7, 0.35)], [(-0.7, 0.65), (0.7, 0.65)]], [((0, 0.5), 0.5)]
    if tipo == "Pino":                                       # AWS A2.4: o círculo com o X, só do lado da seta
        c = 0.5 * math.sqrt(0.5)
        return [[(-c, 0.5 - c), (c, 0.5 + c)], [(-c, 0.5 + c), (c, 0.5 - c)]], [((0, 0.5), 0.5)]
    if tipo == "Reverso ou cobre-junta":
        return [_arco(0, 0, 0.5, 0.5, 0, 180)], []
    if tipo == "Revestimento":
        return [_arco(-0.35, 0, 0.35, 0.45, 0, 180), _arco(0.35, 0, 0.35, 0.45, 0, 180)], []
    return [], []


ALTURA_DO_TRACO = {"Bujão ou rasgo": 0.6, "Reverso ou cobre-junta": 0.5, "Revestimento": 0.45}


def _sentido(d) -> float:
    """1 com o trecho horizontal para a direita do joelho, −1 para a esquerda."""
    qual = (d.conteudo or {}).get("sentido")
    if qual:
        return 1.0 if qual == "direita" else -1.0
    return 1.0 if d.pontos[-1][0] >= _antes(d)[0] else -1.0


def _comprimentos(e: dict, h: float) -> tuple[float, float, float, float]:
    """(do joelho ao que vem primeiro, do símbolo para a esquerda, para a direita, o trecho horizontal todo), em mm de papel."""
    s, folga = 1.7 * h, LARGURA_DO_TEXTO_MM * h

    def largura(t: str) -> float:
        return largura_do_texto(t, h) if t else 0.0
    lados = [e[k] for k in ("abaixo", "acima") if e[k]["tipo"] != TIPOS_SOLDA[0]]
    a_esquerda = max((largura(_tamanho(q)) + 2 * folga for q in lados), default=0.0) + s / 2
    a_direita = max((largura(_passo(q)) + 2 * folga for q in lados), default=0.0) + s / 2 + (0.6 * s if e["alternada"] else 0.0)
    joelho = (2.0 if e["obra"] else 0.9 if e["contorno"] else 0.5) * h
    return joelho, a_esquerda, a_direita, max(joelho + a_esquerda + a_direita + 0.5 * h, 6.0 * h)


def _comprimento(d, mm: float) -> float:
    return _comprimentos(completar(d.conteudo), float(d.altura_texto))[3] * mm


def meio_do_trecho(d, mm: float) -> Ponto:
    """O meio do trecho horizontal do símbolo de solda."""
    x, y = d.pontos[-1]
    return x + _sentido(d) * _comprimento(d, mm) / 2, y


def por_o_trecho(d, meio: Ponto, mm: float) -> None:
    """O trecho horizontal com o meio em `meio`, em qualquer lugar em volta da ponta, que não se move: a linha de chamada chega na extremidade do
    lado dela, e o trecho não pula de lado quando passa por cima da ponta."""
    dx = meio[0] - _antes(d)[0]
    s = _sentido(d) if abs(dx) < 1e-9 else math.copysign(1.0, dx)
    d.pontos = [*d.pontos[:-1], (meio[0] - s * _comprimento(d, mm) / 2, meio[1])]
    d.conteudo = {k: v for k, v in d.conteudo.items() if k != "sentido"}
    if _sentido(d) != s:                                     # o joelho ficou do outro lado da ponta
        d.conteudo["sentido"] = "direita" if s > 0 else "esquerda"


def _partes_da_solda(d, mm: float) -> Partes:
    e, h = completar(d.conteudo), float(d.altura_texto)
    s = 1.7 * h                                              # lado do quadrado do símbolo
    p = Partes()
    x0, y0 = d.pontos[-1]
    sentido = _sentido(d)
    _linhas_de_chamada(p, d, mm, lambda _para: (x0, y0))
    lados = {k: e[k] for k in ("abaixo", "acima") if e[k]["tipo"] != TIPOS_SOLDA[0]}
    folga = LARGURA_DO_TEXTO_MM * h
    # o joelho com o círculo ou a bandeira; o tamanho; o símbolo; o comprimento e o passo; a ponta com a cauda
    joelho, a_esquerda, a_direita, total = _comprimentos(e, h)
    centro = x0 / mm + (joelho + a_esquerda if sentido > 0 else -(joelho + a_direita))
    linha = y0 / mm

    def q_(u: float, v: float) -> Ponto:
        return u * mm, v * mm
    fim = x0 / mm + sentido * total
    p.linhas.append([(x0, y0), q_(fim, linha)])
    if e["contorno"]:
        p.circulos.append(((x0, y0), 0.45 * h * mm))
    if e["obra"]:
        topo = linha + 2.4 * h
        p.linhas.append([(x0, y0), q_(x0 / mm, topo)])
        p.cheios.append([q_(x0 / mm, topo), q_(x0 / mm, topo - 1.1 * h), q_(x0 / mm + sentido * 1.5 * h, topo - 0.55 * h)])
    if e["cauda"]:
        p.linhas.append([q_(fim + sentido * 1.1 * h, linha + 1.1 * h), q_(fim, linha), q_(fim + sentido * 1.1 * h, linha - 1.1 * h)])
        linhas = e["cauda"].split("\n")
        for k, t in enumerate(linhas):
            y = linha - h / 2 + ((len(linhas) - 1) / 2 - k) * 1.5 * h
            p.textos.append((t, q_(fim + sentido * 1.3 * h, y), h, "esquerda" if sentido > 0 else "direita", 0.0))
    for nome, q in lados.items():
        z = -1.0 if nome == "abaixo" else 1.0
        cx = centro + (0.6 * s if e["alternada"] and nome == "acima" else 0.0)
        ls, cs = _traco(q["tipo"])
        p.linhas += [[q_(cx + u * s, linha + z * v * s) for u, v in x] for x in ls]
        p.circulos += [(q_(cx + u * s, linha + z * v * s), r * s * mm) for (u, v), r in cs]
        meio = linha + z * 0.5 * s - h / 2
        if _tamanho(q):
            p.textos.append((_tamanho(q), q_(cx - s / 2 - folga, meio), h, "direita", 0.0))
        if _passo(q):
            p.textos.append((_passo(q), q_(cx + s / 2 + folga, meio), h, "esquerda", 0.0))
        alto = ALTURA_DO_TRACO.get(q["tipo"], 1.0) * s
        if q["raiz"]:                                        # dentro do chanfro
            p.textos.append((q["raiz"], q_(cx, linha + z * 0.78 * alto - 0.35 * h), 0.7 * h, "centro", 0.0))
        fora = alto
        if q["face"]:
            p.linhas.append([q_(cx + u, linha + z * v) for u, v in _face(q, s, h)])
            fora += 0.8 * h
        for t in (q["acabamento"], q["angulo"].rstrip("°") + "°" if q["angulo"] else ""):
            if t:
                y = linha + z * (fora + 0.3 * h + h / 2) - h / 2
                p.textos.append((t, q_(cx + (0.45 * s if q["tipo"] == "Filete" and q["face"] else 0.0), y), h, "centro", 0.0))
                fora += 1.4 * h
    return p


def _face(q: dict, s: float, h: float) -> list[Ponto]:
    """O traço da face da solda (plana, convexa ou côncava), por fora do símbolo; no filete, ao longo da hipotenusa."""
    alto = ALTURA_DO_TRACO.get(q["tipo"], 1.0) * s
    if q["tipo"] == "Filete":
        n = math.sqrt(0.5) * 0.45 * h
        a, b = (-s / 2 + n, s + n), (s / 2 + n, n)
        a, b = (a[0] + 0.2 * s, a[1] - 0.2 * s), (b[0] - 0.05 * s, b[1] + 0.05 * s)
    else:
        a, b = (-s / 2, alto + 0.35 * h), (s / 2, alto + 0.35 * h)
    if q["face"] == "Plana":
        return [a, b]
    flecha = 0.35 * h * (1.0 if q["face"] == "Convexa" else -1.0)
    n = math.dist(a, b)
    nx, ny = -(b[1] - a[1]) / n, (b[0] - a[0]) / n
    return [(a[0] + (b[0] - a[0]) * t + nx * flecha * 4 * t * (1 - t), a[1] + (b[1] - a[1]) * t + ny * flecha * 4 * t * (1 - t))
            for t in (k / PASSOS_DO_ARCO for k in range(PASSOS_DO_ARCO + 1))]


# --- a linha de chamada -------------------------------------------------------------------------------------------------
def _linhas_de_chamada(p: Partes, d, mm: float, inicio) -> None:
    """Do texto a cada ponta. `inicio(para)`: de onde a linha sai, indo para `para`. As setas a mais saem da última dobra, ou do texto."""
    meio = dobras(d)[::-1]
    pontas = [tuple(q) for q in d.pontos[:setas(d)]]
    _ponta(p, d, mm, [inicio((meio or pontas)[0]), *meio, pontas[0]])
    for q in pontas[1:]:
        _ponta(p, d, mm, [meio[0] if meio else inicio(q), q])


def _ponta(p: Partes, d, mm: float, pts: list[Ponto]) -> None:
    """A linha por `pts`, com a terminação da anotação no último."""
    alvo, antes = pts[-1], pts[-2]
    n = math.dist(alvo, antes)
    if n <= 1e-12:
        return
    u = ((antes[0] - alvo[0]) / n, (antes[1] - alvo[1]) / n)
    t = (getattr(d, "tamanho_seta", 0.0) or SETA_MM) * mm
    w = t * MEIA_SETA_MM / SETA_MM
    base = (alvo[0] + u[0] * t, alvo[1] + u[1] * t)
    asas = (base[0] - u[1] * w, base[1] + u[0] * w), (base[0] + u[1] * w, base[1] - u[0] * w)
    fim, qual = alvo, d.terminacao or "Seta cheia"
    if qual == "Seta cheia":
        p.cheios.append([alvo, *asas])
        fim = base
    elif qual == "Seta vazada":
        p.linhas.append([alvo, *asas, alvo])
        fim = base
    elif qual == "Seta aberta":
        p.linhas.append([asas[0], alvo, asas[1]])
    elif qual in ("Círculo", "Ponto"):
        r = t / 3
        if qual == "Círculo":
            p.circulos.append((alvo, r))
            fim = (alvo[0] + u[0] * r, alvo[1] + u[1] * r)
        else:
            p.cheios.append(_arco(alvo[0], alvo[1], r, r, 0, 360)[:-1])
    p.linhas.append([*pts[:-1], fim])


# --- a marca ------------------------------------------------------------------------------------------------------------
def _moldura(nome: str, w: float, h: float) -> list[Ponto]:
    """O contorno (mm, em volta do centro do texto de meia largura w e meia altura h)."""
    if nome == "Retangular":
        return [(-w, -h), (w, -h), (w, h), (-w, h)]
    if nome == "Redonda":
        r = h
        reto = max(w - 0.35 * h, 0.0)
        return [*_arco(reto, 0, r, r, -90, 90), *_arco(-reto, 0, r, r, 90, 270)]
    if nome == "Círculo":
        r = max(math.hypot(w, h) * 0.92, h)
        return [q for k in range(3) for q in _arco(0, 0, r, r, 120 * k, 120 * (k + 1))[:-1]]
    if nome == "Losango":
        return [(-(w + 1.6 * h), 0), (0, -(h + 0.55 * w)), (w + 1.6 * h, 0), (0, h + 0.55 * w)]
    if nome == "Hexágono":
        return [(-w, -h), (w, -h), (w + 0.7 * h, 0), (w, h), (-w, h), (-w - 0.7 * h, 0)]
    if nome == "Triângulo":
        r = max(w + 0.9 * h, 1.6 * h)
        return [(-1.35 * r, -1.15 * h), (1.35 * r, -1.15 * h), (0, 1.15 * h + 1.05 * r)]
    if nome == "Afiada":
        return [(-w, -h), (w, -h), (w + 0.9 * h, 0), (w, h), (-w, h)]
    return []


def _na_borda(contorno: list[Ponto], centro: Ponto, para: Ponto) -> Ponto:
    """Onde a linha do centro até `para` sai do contorno (`para`, se ele já está dentro)."""
    melhor, d = 1.0, (para[0] - centro[0], para[1] - centro[1])
    for a, b in zip(contorno, [*contorno[1:], contorno[0]]):
        e = (b[0] - a[0], b[1] - a[1])
        den = d[0] * e[1] - d[1] * e[0]
        if abs(den) < 1e-15:
            continue
        t = ((a[0] - centro[0]) * e[1] - (a[1] - centro[1]) * e[0]) / den
        s = ((a[0] - centro[0]) * d[1] - (a[1] - centro[1]) * d[0]) / den
        if -1e-9 <= s <= 1 + 1e-9 and 0 < t < melhor:
            melhor = t
    return centro[0] + d[0] * melhor, centro[1] + d[1] * melhor


def _partes_da_marca(d, mm: float) -> Partes:
    p, h = Partes(), float(d.altura_texto)
    nome = d.conteudo.get("moldura", MOLDURAS[0])
    linhas = str(d.texto).split("\n")
    w = max(largura_do_texto(t, h) for t in linhas)
    passo = 1.5 * h
    alto = h + (len(linhas) - 1) * passo
    x, y = (v / mm for v in d.pontos[-1])

    def escrever(cx: float, cy: float, alinhar: str) -> None:
        """As linhas com o meio do bloco em cy."""
        for k, t in enumerate(linhas):
            p.textos.append((t, (cx * mm, (cy + alto / 2 - h - k * passo) * mm), h, alinhar, 0.0))
    if nome == "Nível":
        t = 1.1 * h
        s = -1.0 if len(d.pontos) > 1 and _antes(d)[0] > d.pontos[-1][0] else 1.0
        fim = x + s * (2.4 * h + w)
        p.linhas.append([(x * mm, y * mm), (fim * mm, y * mm)])
        a = x + s * 1.2 * h
        p.cheios.append([(a * mm, y * mm), ((a - t / 1.3) * mm, (y + t) * mm), (a * mm, (y + t) * mm)])
        p.linhas.append([(a * mm, y * mm), ((a - t / 1.3) * mm, (y + t) * mm), ((a + t / 1.3) * mm, (y + t) * mm), (a * mm, y * mm)])
        escrever(a + s * 1.2 * h, y + 0.4 * h + alto / 2, "esquerda" if s > 0 else "direita")
        if len(d.pontos) > 1:
            _linhas_de_chamada(p, d, mm, lambda _para: tuple(d.pontos[-1]))
        return p
    if nome in ("Sem moldura", "Linha"):
        if len(d.pontos) == 1:
            escrever(x, y, "centro")
            if nome == "Linha":
                p.linhas.append([((x - w / 2) * mm, (y - alto / 2 - 0.4 * h) * mm), ((x + w / 2) * mm, (y - alto / 2 - 0.4 * h) * mm)])
            return p
        s = 1.0 if d.pontos[-1][0] >= _antes(d)[0] else -1.0
        if nome == "Linha":                                  # o texto apoiado no patamar
            p.linhas.append([d.pontos[-1], ((x + s * (w + 0.6 * h)) * mm, y * mm)])
            escrever(x + s * 0.3 * h, y + 0.4 * h + alto / 2, "esquerda" if s > 0 else "direita")
        else:
            p.linhas.append([d.pontos[-1], ((x + s * 0.8 * h) * mm, y * mm)])
            escrever(x + s * 1.2 * h, y, "esquerda" if s > 0 else "direita")
        _linhas_de_chamada(p, d, mm, lambda _para: tuple(d.pontos[-1]))
        return p
    margem = (float(d.margem) if d.margem > 0 else 0.6 * h) * 0.6
    contorno = [((x + u) * mm, (y + v) * mm) for u, v in _moldura(nome, w / 2 + margem, alto / 2 + margem)]
    p.linhas.append([*contorno, contorno[0]])
    escrever(x, y, "centro")
    if len(d.pontos) > 1:
        _linhas_de_chamada(p, d, mm, lambda para: _na_borda(contorno, d.pontos[-1], para))
    return p


def partes(d, mm: float) -> Partes:
    """O desenho da anotação «Solda» ou «Marca»; `mm`: metros do documento por mm de papel (escala / 1000)."""
    return _partes_da_solda(d, mm) if d.tipo == "Solda" else _partes_da_marca(d, mm)
