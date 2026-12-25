"""MET.14: ligações prontas, por parâmetros, que viram peças, parafusos e soldas de `ligacao_mef`. Sem Qt.
O pilar fica no eixo Z, com as mesas voltadas para ±X; a viga chega pelo lado +X. Na placa de base, o concreto fica embaixo de Z = 0. Parâmetros em mm, geometria do modelo em m."""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import ancoragem as anc
from estructo.aco import base_pilar as bp
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacoes as lig
from estructo.aco.ligacao_mef import Aco, Ligacao, LigacaoInvalida, Parafuso, Peca, Solda
from estructo.aco.secoes import SecaoAco

X, Y, Z = np.eye(3)
MESAS_DO_PILAR = "mesa ligada", "mesa de trás"
MESAS_NA_BASE = "mesa direita", "mesa esquerda"
TOPO, CHAPA_SIMPLES, SOLDADA, EMENDA_TOPO, EMENDA_TALAS = "topo", "simples", "soldada", "emenda_topo", "emenda_talas"
CANTONEIRAS, BASE, TRELICA = "cantoneiras", "base", "trelica"
COM_PILAR = (TOPO, SOLDADA, CHAPA_SIMPLES, CANTONEIRAS, BASE, TRELICA)
SEM_VIGA = (BASE, TRELICA)
DOS_DOIS_LADOS = (TOPO, SOLDADA, CHAPA_SIMPLES, CANTONEIRAS)    # os que aceitam outra viga na outra mesa do pilar
VIGA_OPOSTA, OPOSTO = "Viga oposta", ", lado oposto"
CHAPA_DE_NO = "Chapa de nó"
COSTAS = (-1, "esq."), (1, "dir.")                          # as duas peças de uma barra composta, uma de cada lado da chapa
FORA_DO_PLANO = (False, True, False, True, False, True)     # as duas cantoneiras seguem unidas pelas chapas espaçadoras
TIPOS = {
    TOPO: "Chapa de topo na mesa do pilar",
    SOLDADA: "Viga soldada na mesa do pilar",
    CHAPA_SIMPLES: "Chapa simples na alma da viga",
    CANTONEIRAS: "Cantoneiras na alma da viga",
    EMENDA_TOPO: "Emenda de viga com chapas de topo",
    EMENDA_TALAS: "Emenda de viga com talas",
    BASE: "Placa de base com chumbadores",
    TRELICA: "Nó de treliça com chapa e cantoneiras",
}


@dataclass
class Barra:
    nome: str
    secao: SecaoAco
    aco: Aco


@dataclass
class Furacao:
    """Parafusos de um grupo: diâmetro, classe e posições (y, z) ou (x, z) em mm, da origem do grupo."""
    d: float = 20.0
    classe: str = "ASTM A325"
    folga: float = 1.5
    posicoes: list[tuple[float, float]] = field(default_factory=list)
    atrito: float = 0.0                                     # μ, com protensão; 0 = por contato


@dataclass
class Diagonal:
    """Barra de duas cantoneiras iguais, uma de cada lado da chapa de nó, com uma fila de parafusos (`furos` traz o diâmetro e a classe)."""
    barra: Barra                                            # a seção é a de uma cantoneira
    angulo: float                                           # graus com a perpendicular ao pilar ou banzo, para cima positivo
    n: int = 2
    gabarito: float | None = None                           # mm, da quina à linha dos furos; nada = 0,55 da aba


@dataclass
class Parametros:
    tipo: str = TOPO
    viga: Barra | None = None
    pilar: Barra | None = None
    aco_chapa: Aco = field(default_factory=lambda: Aco("ASTM A572 Gr. 50", 345.0, 450.0))
    t_chapa: float = 16.0
    sobra_sup: float = 10.0                                 # chapa de topo além da mesa de cima, da de baixo e dos lados
    sobra_inf: float = 10.0
    sobra_lat: float = 10.0
    altura_chapa: float = 200.0                             # chapa simples, tala da alma e cantoneiras
    largura_chapa: float = 100.0                            # da chapa simples, da face do pilar; da tala da alma, para cada lado; aba das cantoneiras
    t_tala: float = 12.5                                    # talas das mesas
    folga: float = 10.0                                     # entre as pontas (emenda) ou da viga à face do pilar
    solda_mesa: float = 5.0                                 # gargantas
    solda_alma: float = 4.0
    fw: float = 485.0
    furos: Furacao = field(default_factory=Furacao)
    furos_mesa: Furacao = field(default_factory=Furacao)    # talas das mesas: (x, y) da ponta da viga; cantoneiras no pilar: (y, z)
    enrijecedores: float = 0.0                              # espessura dos enrijecedores do pilar nas mesas da viga; 0 = sem
    # placa de base: dimensões na direção da alma (x) e das mesas (y); os chumbadores vão em `furos`, (x, y) do eixo do pilar
    placa_x: float = 400.0
    placa_y: float = 300.0
    embutimento: float = 450.0
    bloco_x: float = 800.0
    bloco_y: float = 800.0
    bloco_h: float = 800.0
    fck: float = 25.0
    argamassa: float = 40.0
    cortante: str = bp.ATRITO
    ancoragem: anc.Ancoragem | None = None                  # em J, parabolt ou químico (diâmetro e hef são os de `furos` e `embutimento`); nada = Tabela 18
    chave_altura: float = 120.0
    chave_largura: float = 150.0
    chave_t: float = 19.0
    # nó de treliça: `altura_chapa` é o comprimento soldado, `folga` separa as barras entre si e da mesa
    diagonais: list[Diagonal] = field(default_factory=list)
    entre_furos: float = 50.0
    ponta: float = 40.0                                     # do último furo à ponta da cantoneira e à borda da chapa
    no_x: float = 0.0                                       # do encontro dos eixos das barras à face do pilar ou banzo, para dentro dele
    # banzo de duas cantoneiras ou de dois perfis U, um de cada lado da chapa e parafusado nela com os furos `furos`; o de perfil I leva a chapa soldada na mesa
    n_banzo: int = 4                                        # parafusos por fila
    gabarito_banzo: float | None = None                     # da quina à linha dos furos na cantoneira; entre as duas filas no U, 0 = uma só no meio
    casos: dict[str, tuple[float, ...]] = field(default_factory=dict)       # N, Vy, Vz, Mx, My, Mz na viga ou no pilar da placa de base; na treliça, N por barra
    # MET.29b: a viga do outro lado do pilar, de mesmo perfil e mesmo detalhe, com os esforços dela nos mesmos casos; vazio = viga de um lado só
    casos_outro: dict[str, tuple[float, ...]] = field(default_factory=dict)
    distancia: float | None = None                          # do nó ao ponto de aplicação dos esforços; nada = face do pilar
    elemento: float = 35.0


def _faixa(p0, p1, v) -> np.ndarray:
    """Retângulo do segmento p0–p1 até ele mais `v`."""
    p0, p1, v = (np.asarray(x, float) for x in (p0, p1, v))
    return np.array([p0, p1, p1 + v, p0 + v])


def _faixas(canto, v, lado, livre: float, largura: float) -> list[np.ndarray]:
    """A aba da cantoneira: o trecho `livre` em faixas de cerca de `FAIXA` e o resto, com os furos, numa peça só."""
    n = max(0, round(livre / FAIXA)) if livre < largura else 0
    x = [*(livre * j / n for j in range(n)), livre, largura] if n else [0.0, largura]
    return [_faixa(canto + a * v, canto + b * v, lado) for a, b in zip(x, x[1:])]


def perfil_i(b: Barra, a: np.ndarray, c: np.ndarray, y: np.ndarray, z: np.ndarray,
             mesas: tuple[str, str] = ("mesa superior", "mesa inferior")) -> list[Peca]:
    """Mesas e alma de um I de `a` a `c` (no centro da altura), com a alma na direção `z` e as mesas na `y`. Cada mesa em duas metades,
    para a alma casar com ela na malha."""
    s = b.secao
    if s.forma != "I":
        raise LigacaoInvalida(f"a barra «{b.nome}» tem de ser um perfil I ou H")
    (bs, ts), (bi, ti) = s.mesas or ((s.b, s.tf), (s.b, s.tf))
    a, c = np.asarray(a, float), np.asarray(c, float)
    zs, zi = (s.h / 2 - ts / 2) * z, (-s.h / 2 + ti / 2) * z
    return [Peca(f"{b.nome} {mesas[0]}", [_faixa(a + zs, c + zs, k * bs / 2 * y) for k in (1, -1)], ts, b.aco, lm.PERFIL, b.nome),
            Peca(f"{b.nome} {mesas[1]}", [_faixa(a + zi, c + zi, k * bi / 2 * y) for k in (1, -1)], ti, b.aco, lm.PERFIL, b.nome),
            Peca(f"{b.nome} alma", [_faixa(a + zi, c + zi, zs - zi)], s.tw, b.aco, lm.PERFIL, b.nome)]


def soldas_de_topo(p: Parametros, b: Barra, ponta: np.ndarray, na: str, prefixo: str, alma: np.ndarray = Z,
                   mesas: tuple[str, str] = ("mesa superior", "mesa inferior")) -> list[Solda]:
    """Filetes em volta do I cortado em `ponta` contra a face da peça `na`: por fora e por dentro das mesas e dos dois lados da alma, que tem
    a direção `alma`."""
    s, r = b.secao, []
    (bs, ts), (bi, ti) = s.mesas or ((s.b, s.tf), (s.b, s.tf))
    raio = s.raio
    for nome, larg, z0, k in ((mesas[0], bs, s.h / 2 - ts / 2, 1), (mesas[1], bi, -s.h / 2 + ti / 2, -1)):
        c, peca = ponta + z0 * alma, f"{b.nome} {nome}"
        r.append(Solda(f"{prefixo}{nome}, por fora", peca, na, c - larg / 2 * Y, c + larg / 2 * Y, k * alma, p.solda_mesa, p.fw))
        for lado, txt in ((-1, "esquerda"), (1, "direita")):
            r.append(Solda(f"{prefixo}{nome}, por dentro, {txt}", peca, na, c + lado * (s.tw / 2 + raio) * Y, c + lado * larg / 2 * Y, -k * alma,
                           p.solda_mesa, p.fw))
    for lado, txt in ((-1, "esquerda"), (1, "direita")):
        r.append(Solda(f"{prefixo}alma, {txt}", f"{b.nome} alma", na, ponta - (s.h / 2 - ti - raio) * alma, ponta + (s.h / 2 - ts - raio) * alma, lado * Y,
                       p.solda_alma, p.fw))
    return r


def _pilar(p: Parametros, g: Ligacao) -> float:
    """Pilar preso nas duas pontas, com 2,5 alturas da viga além dela; devolve o x da face."""
    s, h = p.pilar.secao, p.altura_chapa / 1000 if p.viga is None else p.viga.secao.h
    H = max(h + 2 * 1.25 * s.h, 4 * s.h) / 2
    g.pecas += perfil_i(p.pilar, -H * Z, H * Z, Y, X, MESAS_DO_PILAR)
    eixos = np.array([Z, Y, -X])
    g.extremos += [lm.Extremo(p.pilar.nome, H * Z, eixos, True), lm.Extremo(p.pilar.nome, -H * Z, -eixos, True)]
    if p.enrijecedores > 0 and p.viga is not None:
        (bs, ts), (bi, ti) = p.viga.secao.mesas or ((p.viga.secao.b, p.viga.secao.tf),) * 2
        for nome, z0 in (("superior", h / 2 - ts / 2), ("inferior", -h / 2 + ti / 2)):
            for lado, txt in ((-1, "esquerdo"), (1, "direito")):
                larg, alt = (s.b - s.tw) / 2, s.h / 2 - s.tf
                peca = f"Enrijecedor {nome} {txt}"
                a, c, y0 = -alt * X + z0 * Z, alt * X + z0 * Z, lado * s.tw / 2 * Y
                g.pecas.append(Peca(peca, [_faixa(a + y0, c + y0, lado * larg * Y)], p.enrijecedores / 1000, p.aco_chapa))
                for k, face in ((1, "em cima"), (-1, "embaixo")):
                    g.soldas.append(Solda(f"{peca}, na alma, {face}", peca, f"{p.pilar.nome} alma", a + y0, c + y0, k * Z, p.solda_alma, p.fw))
                    for q, mesa in ((c, MESAS_DO_PILAR[0]), (a, MESAS_DO_PILAR[1])):
                        onde = "na mesa da viga" if q is c else "na outra mesa"
                        g.soldas.append(Solda(f"{peca}, {onde}, {face}", peca, f"{p.pilar.nome} {mesa}", q + y0, q + y0 + lado * larg * Y, k * Z,
                                              p.solda_alma, p.fw))
    return s.h / 2


def _ponta_da_viga(p: Parametros, g: Ligacao, x0: float, face: float) -> None:
    """A viga de x0 até uma altura e meia depois do nó, com os esforços aplicados na `distancia`."""
    x1 = x0 + max(1.1 * p.viga.secao.h, 0.25)
    g.pecas += perfil_i(p.viga, x0 * X, x1 * X, Y, Z)
    apl = face if p.distancia is None else p.distancia / 1000
    g.extremos.append(lm.Extremo(p.viga.nome, x1 * X, np.eye(3), False, apl * X, dict(p.casos)))


def _chapa_de_topo(p: Parametros, nome: str, x: float) -> Peca:
    s = p.viga.secao
    b = max([s.b, *(m[0] for m in s.mesas)]) / 2 + p.sobra_lat / 1000
    inf, sup = -s.h / 2 - p.sobra_inf / 1000, s.h / 2 + p.sobra_sup / 1000
    return Peca(nome, [_faixa(x * X - b * Y + inf * Z, x * X + b * Y + inf * Z, (sup - inf) * Z)], p.t_chapa / 1000, p.aco_chapa)


ABAS_COMERCIAIS = (50.8, 63.5, 76.2, 88.9, 101.6, 127.0, 152.4, 203.2)                  # cantoneiras de abas iguais
VAO = 2.0                                                   # m, trecho das barras da treliça que não pode cruzar o das outras
FAIXA = 0.010                                               # m, elementos na dobra da cantoneira
CHAPAS_COMERCIAIS = (6.3, 8.0, 9.5, 12.5, 16.0, 19.0, 22.4, 25.0, 31.5, 37.5)


def _chapa(t: float) -> float:
    return next((c for c in CHAPAS_COMERCIAIS if c >= t - 0.05), CHAPAS_COMERCIAIS[-1])


def sugerir(tipo: str, viga: Barra, pilar: Barra | None = None, d_max: float = 22.2, diagonais: list[Diagonal] | None = None) -> Parametros:
    """Ponto de partida para os perfis: medidas usuais de chapas, furos e pernas. Não é dimensionamento; quem decide é o cálculo."""
    if tipo == BASE:
        return _sugerir_base(pilar)
    if tipo == TRELICA:
        return _sugerir_trelica(pilar, diagonais or [])
    if tipo in (EMENDA_TOPO, EMENDA_TALAS):
        pilar = None
    s = viga.secao
    p = Parametros(tipo=tipo, viga=viga, pilar=pilar)
    h, tf, tw, b = 1000 * s.h, 1000 * s.tf, 1000 * s.tw, 1000 * s.b
    alma = max(1000 * (s.tw / 2 + s.raio), 0 if pilar is None else 1000 * (pilar.secao.tw / 2 + pilar.secao.raio))
    largura = b if pilar is None else min(b, 1000 * pilar.secao.b)
    for d in (22.2, 19.05, 15.9, 12.7):                                                  # o maior que cabe na mesa
        if d > d_max:
            continue
        gabarito = max(5 * round(0.55 * largura / 5), 2 * 5 * round((alma + 0.9 * d + 4) / 5 + 0.49))
        if d <= (15.9 if h < 230 else 19.05 if h < 450 else 22.2) and gabarito + 2 * lig.borda_minima(d) <= largura:
            break
    borda = 5 * round(1.75 * d / 5 + 0.49)
    entre = 5 * round(3 * d / 5 + 0.49)
    p.t_chapa, p.solda_mesa, p.solda_alma = 16.0, max(5.0, round(0.7 * tf)) / 2 ** 0.5, max(5.0, round(0.7 * tw)) / 2 ** 0.5
    reta = h - 2 * tf - 2000 * s.raio
    if tipo in (TOPO, EMENDA_TOPO):
        p.t_chapa = _chapa(0.8 * d)
        p.sobra_sup, p.sobra_inf, p.sobra_lat = 2 * borda + 10.0, 20.0, 10.0
        dentro = 5 * round((h / 2 - tf - borda - 10) / 5)
        zs = [-dentro, dentro, 5 * round((h / 2 + borda + 10) / 5)]
        if 2 * dentro < entre:
            zs = zs[2:] + [-zs[2]]
            p.sobra_inf = p.sobra_sup
        p.furos = Furacao(d, posicoes=[(y, z) for z in zs for y in (-gabarito / 2, gabarito / 2)])
    elif tipo in (CHAPA_SIMPLES, EMENDA_TALAS, CANTONEIRAS):
        n = max(1, min(6, int((reta - 2 * borda - 5) // entre) + 1))
        zs = [entre * (k - (n - 1) / 2) for k in range(n)]
        p.altura_chapa = (n - 1) * entre + 2 * borda
        p.t_chapa = _chapa(max(tw, 6.3) if tipo == CHAPA_SIMPLES else max(0.6 * tw, 6.3))
        p.largura_chapa = 10.0 + 2 * borda + 5
        x = borda if tipo == EMENDA_TALAS else 10.0 + borda
        p.furos = Furacao(d, posicoes=[(float(x), z) for z in zs])
        if tipo == CANTONEIRAS:
            y = 5 * round((tw / 2 + max(x, p.t_chapa + 1.67 * d + 1)) / 5 + 0.49)
            if 2 * (y + lig.borda_minima(d)) > 1000 * pilar.secao.b and d > 12.7:              # mesa estreita: parafuso menor
                return sugerir(tipo, viga, pilar, d - 0.1)
            aba = max(x, y - tw / 2) + lig.borda_minima(d)
            p.largura_chapa = next((a for a in ABAS_COMERCIAIS if a >= aba), ABAS_COMERCIAIS[-1])
            p.furos_mesa = Furacao(d, posicoes=[(float(k * y), z) for z in zs for k in (-1, 1)])
        if tipo == EMENDA_TALAS:
            p.t_tala = _chapa(tf)
            p.furos_mesa = Furacao(d, posicoes=[(float(x), y) for x in (borda, borda + entre, borda + 2 * entre) for y in (-gabarito / 2, gabarito / 2)])
    if tipo in (TOPO, SOLDADA):
        p.enrijecedores = _chapa(0.8 * tf)
    return p


def _conferir_ancoragem(a: anc.Ancoragem, posicoes) -> None:
    if a.d not in anc.DIAMETROS[a.tipo]:
        raise LigacaoInvalida("escolha um dos diâmetros da lista para este tipo de chumbador")
    if not 2 <= len(posicoes) <= 9 or any(len({q[k] for q in posicoes}) > 3 for k in (0, 1)):
        raise LigacaoInvalida("a base tem de ter de 2 a 9 chumbadores, em até três filas por direção: a EN 1992-4 só trata de grupos de até três por três")
    if a.d > a.aco.d_max:
        raise LigacaoInvalida(f"o aço {a.aco.nome} não vale para este diâmetro")
    if a.tipo == anc.GANCHO and a.reto <= 0:
        raise LigacaoInvalida("o embutimento não deixa trecho reto acima do gancho: aumente-o")
    if a.tipo == anc.PARABOLT and a.nrk_p <= 0:
        raise LigacaoInvalida("informe a resistência ao arrancamento do parabolt, do catálogo do fabricante")
    if a.tipo == anc.QUIMICO and not 0 < a.tau[1] <= a.tau[0]:
        raise LigacaoInvalida("a aderência da resina no concreto fissurado tem de ser positiva e não maior que a do concreto sem fissura")


def ancorar(p: Parametros, tipo: str) -> None:
    """Troca os chumbadores da base sugerida para `tipo`, com o diâmetro, o aço e o embutimento usuais dele."""
    if tipo == anc.NBR8800:
        return
    k = 0 if p.furos.d < 25 else 1 if p.furos.d < 30 else 2
    d = {anc.GANCHO: (19.05, 25.4, 31.8), anc.PARABOLT: (16.0, 20.0, 24.0), anc.QUIMICO: (19.05, 25.4, 31.8)}[tipo][k]
    hef = anc.PARABOLTS[d].hef if tipo == anc.PARABOLT else 10.0 * math.ceil((25 if tipo == anc.GANCHO else 12) * d / 10)
    p.ancoragem = anc.Ancoragem(tipo, d, anc.ACOS[tipo][0], hef, nrk_p=anc.PARABOLTS[d].nrk_p[1] if tipo == anc.PARABOLT else 0.0,
                                gama_inst=1.0 if tipo == anc.GANCHO else 1.2)
    p.furos.d, p.furos.classe, p.embutimento = d, p.ancoragem.aco.nome, hef
    p.bloco_h = max(p.bloco_h, 50.0 * math.ceil((hef + 100) / 50))


def _sugerir_base(pilar: Barra) -> Parametros:
    """Quatro chumbadores por fora das mesas (base tipo 1 da NBR 8800), nas medidas da Tabela 18."""
    s = pilar.secao
    h, b = 1000 * s.h, 1000 * max(s.b, *(m[0] for m in s.mesas or ((s.b, 0),)))
    d = 19.05 if h < 230 else 25.4 if h < 400 else 31.8
    q, c5 = bp.TABELA_18[d], lambda v: 5.0 * math.ceil(v / 5 - 1e-9)
    p = Parametros(tipo=BASE, pilar=pilar, t_chapa=_chapa(d - 0.5), argamassa=q.en, embutimento=q.h1, fck=max(25.0, q.fck))
    p.solda_mesa, p.solda_alma = max(5.0, round(700 * s.tf)) / 2 ** 0.5, max(5.0, round(700 * s.tw)) / 2 ** 0.5
    p.placa_x, p.placa_y = c5(h / 2 + 2 * q.a1) * 2, c5(max(b + 25, q.a2 + 2 * q.a1) / 2) * 2
    x, y = p.placa_x / 2 - q.a1, p.placa_y / 2 - q.a1
    p.furos = Furacao(d, bp.A36.nome, posicoes=[(i * x, j * y) for i in (-1, 1) for j in (-1, 1)])
    folga = 2 * (q.a3 - q.a1)
    p.bloco_x, p.bloco_y = max(q.nb, 50 * math.ceil((p.placa_x + folga) / 50)), 50.0 * math.ceil((p.placa_y + folga) / 50)
    p.bloco_h = max(50 * math.ceil((q.h1 + 150) / 50), p.bloco_x)
    p.chave_altura, p.chave_largura, p.chave_t = c5(q.en + 80), c5(0.8 * b), p.t_chapa
    return p


def _sugerir_trelica(pilar: Barra, diagonais: list[Diagonal]) -> Parametros:
    s = pilar.secao
    chapas = [d.barra.secao for d in diagonais] + [s] * (s.forma == "L")                 # as abas que levam os furos
    aba, t = min(1000 * c.b for c in chapas), max(1000 * c.tw for c in chapas)
    d = 12.7 if aba < 60 else 15.9 if aba < 75 else 19.05
    p = Parametros(tipo=TRELICA, pilar=pilar, diagonais=diagonais, t_chapa=_chapa(max(8.0, 1.25 * t)), folga=15.0, solda_alma=6.0 / 2 ** 0.5,
                   furos=Furacao(d), entre_furos=5.0 * math.ceil(3 * d / 5), ponta=5.0 * math.ceil(1.75 * d / 5), no_x=500 * s.h)
    if banzo_parafusado(p):
        p.no_x, p.gabarito_banzo = 1000 * _costas_do_banzo(s)[1], None
        x = filas_do_banzo(p)
        p.gabarito_banzo, p.n_banzo = 1000 * (x[0] + s.yg if s.forma == "L" else x[-1] - x[0]), max(2, math.ceil(max(d.n for d in diagonais) * 1.5 / len(x)))
        return p
    z = [b for q in _barras_na_chapa(p, pilar.secao.h / 2) for b in q.contorno().bounds[1::2]]
    p.altura_chapa = max(100.0, 10.0 * round(80 * (max(z) - min(z))))
    return p


def montar(p: Parametros) -> Ligacao:
    """As peças da ligação pronta; `LigacaoInvalida` com o motivo quando os parâmetros não fecham."""
    if p.tipo not in TIPOS:
        raise LigacaoInvalida(f"tipo de ligação desconhecido: {p.tipo}")
    if (p.viga is None and p.tipo not in SEM_VIGA) or (p.pilar is None and p.tipo in COM_PILAR):
        raise LigacaoInvalida("escolha os perfis da ligação")
    if not p.casos:
        raise LigacaoInvalida("informe ao menos um caso de carga")
    # comprimento de verificação da solda: 50 e 60 mm nos relatórios da referência; h/5 é a regra deduzida deles (D-3053)
    barra = p.pilar if p.tipo in SEM_VIGA else p.viga
    g = Ligacao(casos=list(p.casos), elemento=p.elemento / 1000, media_solda=min(0.060, max(0.050, barra.secao.h / 5)))
    {TOPO: _topo, SOLDADA: _soldada, CHAPA_SIMPLES: _simples, CANTONEIRAS: _cantoneiras, EMENDA_TOPO: _emenda_topo, EMENDA_TALAS: _emenda_talas, BASE: _base_de_pilar, TRELICA: _trelica}[p.tipo](p, g)
    if p.casos_outro and p.tipo in DOS_DOIS_LADOS:
        _outro_lado(p, g)
    if p.tipo not in (SOLDADA, BASE) and not g.parafusos:
        raise LigacaoInvalida("a ligação não tem parafusos")
    return g


def _outro_lado(p: Parametros, g: Ligacao) -> None:
    """A mesma viga com o mesmo detalhe, girada 180° em volta do eixo do pilar: X dela também sai do nó e Y também gira. O pilar e os enrijecedores,
    que são dos dois lados, não se repetem."""
    if set(p.casos_outro) - set(p.casos):
        raise LigacaoInvalida("a viga do outro lado tem esforços de um caso que a deste lado não tem")
    gira, viga, pilar = np.diag([-1.0, -1.0, 1.0]), p.viga.nome, p.pilar.nome
    if viga == VIGA_OPOSTA:
        raise LigacaoInvalida(f"mude o nome da viga: «{VIGA_OPOSTA}» é a do outro lado do pilar")
    comum = {q.nome for q in g.pecas if q.barra == pilar or q.nome.startswith("Enrijecedor ")}
    novo = {q.nome: q.nome if q.nome in comum else VIGA_OPOSTA + q.nome[len(viga):] if q.barra == viga else q.nome + OPOSTO for q in g.pecas}
    mesas = [f"{pilar} {m}" for m in MESAS_DO_PILAR]
    novo[mesas[0]], novo[mesas[1]] = mesas[1], mesas[0]
    n = len(g.parafusos)
    g.pecas += [replace(q, nome=novo[q.nome], poligonos=[a @ gira for a in q.poligonos], barra=VIGA_OPOSTA if q.barra == viga else q.barra and q.barra + OPOSTO)
                for q in g.pecas if q.nome not in comum]
    g.soldas += [replace(q, nome=q.nome + OPOSTO, de=novo[q.de], na=novo[q.na], a=q.a @ gira, b=q.b @ gira, lado=q.lado @ gira) for q in g.soldas if q.de not in comum]
    g.parafusos += [replace(q, nome=f"{q.nome[0]}{int(q.nome[1:]) + n}", centro=q.centro @ gira, eixo=q.eixo @ gira, pecas=tuple(novo[x] for x in q.pecas))
                    for q in g.parafusos]
    g.contatos += [(novo[a], novo[b]) for a, b in g.contatos]
    g.extremos += [replace(x, barra=VIGA_OPOSTA, origem=x.origem @ gira, eixos=x.eixos @ gira, aplicacao=x.aplicacao @ gira,
                           esforcos={c: tuple(p.casos_outro.get(c, (0.0,) * 6)) for c in p.casos}) for x in g.extremos if x.barra == viga]


def _mesa_do_pilar(p: Parametros) -> str:
    return f"{p.pilar.nome} {MESAS_DO_PILAR[0]}"


def _parafusos(p: Furacao, g: Ligacao, origem, u, v, eixo, pecas, prefixo: str = "P", feitos: int | None = None) -> None:
    """`feitos`: quantos vêm antes na numeração; nada = todos os da ligação."""
    n = len(g.parafusos) if feitos is None else feitos
    for k, (a, b) in enumerate(p.posicoes):
        if any(np.hypot(a - c, b - d) < p.d + p.folga for c, d in p.posicoes[:k]):
            raise LigacaoInvalida(f"há dois furos no mesmo lugar ou um sobre o outro ({a:g}; {b:g} mm): confira as filas e as colunas".replace(".", ","))
        g.parafusos.append(Parafuso(f"{prefixo}{n + k + 1}", origem + a / 1000 * u + b / 1000 * v, eixo, pecas, p.d, p.classe, p.folga, atrito=p.atrito))


def _topo(p: Parametros, g: Ligacao) -> None:
    face, t = _pilar(p, g), p.t_chapa / 1000
    mesa = _mesa_do_pilar(p)
    g.pecas.append(_chapa_de_topo(p, "Chapa de topo", face + t / 2))
    _ponta_da_viga(p, g, face + t, face)
    g.contatos.append((mesa, "Chapa de topo"))
    g.soldas += soldas_de_topo(p, p.viga, (face + t) * X, "Chapa de topo", "")
    _parafusos(p.furos, g, np.zeros(3), Y, Z, -X, ("Chapa de topo", mesa))


def _soldada(p: Parametros, g: Ligacao) -> None:
    face = _pilar(p, g)
    _ponta_da_viga(p, g, face, face)
    g.soldas += soldas_de_topo(p, p.viga, face * X, _mesa_do_pilar(p), "")


def _simples(p: Parametros, g: Ligacao) -> None:
    face, t, sv = _pilar(p, g), p.t_chapa / 1000, p.viga.secao
    h, larg = p.altura_chapa / 1000, p.largura_chapa / 1000
    if h > sv.h - 2 * sv.tf - 2 * sv.raio:
        raise LigacaoInvalida("a chapa é mais alta que a parte reta da alma da viga")
    _ponta_da_viga(p, g, face + p.folga / 1000, face)
    y = (sv.tw + t) / 2
    a = face * X + y * Y
    g.pecas.append(Peca("Chapa simples", [_faixa(a - h / 2 * Z, a + larg * X - h / 2 * Z, h * Z)], t, p.aco_chapa))
    g.contatos.append((f"{p.viga.nome} alma", "Chapa simples"))
    for lado, txt in ((-1, "esquerda"), (1, "direita")):
        g.soldas.append(Solda(f"Chapa simples, {txt}", "Chapa simples", _mesa_do_pilar(p), a - h / 2 * Z, a + h / 2 * Z, lado * Y, p.solda_alma, p.fw))
    _parafusos(p.furos, g, face * X, X, Z, Y, (f"{p.viga.nome} alma", "Chapa simples"))


def _cantoneiras(p: Parametros, g: Ligacao) -> None:
    """Duas cantoneiras de abas iguais, parafusadas na alma da viga e na mesa do pilar. Cada uma são duas chapas unidas no canto, sem o raio.
    Do canto ao aperto do parafuso a aba dobra num trecho curto: ele vai à malha em faixas, para a charneira não sair rígida demais."""
    face, t, sv = _pilar(p, g), p.t_chapa / 1000, p.viga.secao
    h, aba = p.altura_chapa / 1000, p.largura_chapa / 1000
    if h > sv.h - 2 * sv.tf - 2 * sv.raio:
        raise LigacaoInvalida("a cantoneira é mais alta que a parte reta da alma da viga")
    if aba <= 2 * t:
        raise LigacaoInvalida("a aba da cantoneira tem de ser maior que o dobro da espessura")
    if not p.furos.posicoes or not all(any(k * y > 0 for y, _ in p.furos_mesa.posicoes) for k in (1, -1)):
        raise LigacaoInvalida("as cantoneiras pedem parafusos na alma da viga e dos dois lados dela no pilar")
    _ponta_da_viga(p, g, face + p.folga / 1000, face)
    alma, mesa = f"{p.viga.nome} alma", _mesa_do_pilar(p)
    for k, lado in ((-1, "esq."), (1, "dir.")):
        canto = (face + t / 2) * X + k * (sv.tw + t) / 2 * Y - h / 2 * Z
        furo_viga = min((x for x, _ in p.furos.posicoes), default=1000 * aba) / 1000 - t / 2
        furo_pilar = min((k * y for y, _ in p.furos_mesa.posicoes if k * y > 0), default=1000 * aba) / 1000 - (sv.tw + t) / 2
        for nome, v, outra, furo in (("na viga", X, alma, furo_viga), ("no pilar", k * Y, mesa, furo_pilar)):
            peca = f"Aba {nome}, {lado}"
            g.pecas.append(Peca(peca, _faixas(canto, v, h * Z, furo - 0.75 * p.furos.d / 1000, aba - t / 2), t, p.aco_chapa, barra=f"Cantoneira {lado}"))
            g.contatos.append((outra, peca))
    _parafusos(p.furos, g, face * X, X, Z, Y, ("Aba na viga, esq.", alma, "Aba na viga, dir."), "A")
    for k, lado in ((-1, "esq."), (1, "dir.")):
        deste = replace(p.furos_mesa, posicoes=[q for q in p.furos_mesa.posicoes if q[0] * k > 0])
        _parafusos(deste, g, np.zeros(3), Y, Z, -X, (f"Aba no pilar, {lado}", mesa))


@dataclass
class _NaChapa:
    """Uma barra da treliça posta na chapa: `u` sai do nó pelo eixo dela e `n` aponta para a quina."""
    diagonal: Diagonal
    no: np.ndarray                                          # encontro dos eixos
    u: np.ndarray
    n: np.ndarray
    liga: float                                             # m, trecho sobre a chapa
    livre: float                                            # e o que segue além dela
    r: float = 0.0                                          # do nó ao começo da barra

    def contorno(self, alem: float = 0.0):
        """A aba vista de lado, no plano (x, z), com mais `alem` metros além da chapa."""
        from shapely.geometry import Polygon
        s = self.diagonal.barra.secao
        a, b = self.no + self.r * self.u, self.no + (self.r + self.liga + alem) * self.u
        return Polygon([(q[0], q[2]) for q in (a + (s.yg - s.b) * self.n, b + (s.yg - s.b) * self.n, b + s.yg * self.n, a + s.yg * self.n)])


def _barras_na_chapa(p: Parametros, face: float) -> list[_NaChapa]:
    """Cada barra começa no primeiro ponto do eixo dela em que fica à `folga` da mesa e das barras já postas."""
    if not p.diagonais:
        raise LigacaoInvalida("a treliça não tem barras")
    if len({d.barra.nome for d in p.diagonais}) < len(p.diagonais):
        raise LigacaoInvalida("há duas barras da treliça com o mesmo nome")
    r, folga = [], p.folga / 1000
    for d in p.diagonais:
        s, a, nome = d.barra.secao, math.radians(d.angulo), d.barra.nome
        if s.forma != "L" or abs(s.h - s.b) > 1e-6:
            raise LigacaoInvalida(f"a barra «{nome}» tem de ser cantoneira de abas iguais")
        if abs(d.angulo) > 85:
            raise LigacaoInvalida(f"o ângulo da barra «{nome}» tem de ficar entre −85° e 85°")
        if d.n < 2:
            raise LigacaoInvalida(f"a barra «{nome}» precisa de pelo menos dois parafusos: com um só ela gira na chapa")
        q = _NaChapa(d, (face - p.no_x / 1000) * X, np.array([math.cos(a), 0, math.sin(a)]), np.array([-math.sin(a), 0, math.cos(a)]),
                     (2 * p.ponta + (d.n - 1) * p.entre_furos) / 1000, max(2.0 * s.b, 0.10))
        while q.contorno().bounds[0] < face + folga - 1e-9 or any(q.contorno(VAO).distance(o.contorno(VAO)) < folga - 1e-9 for o in r):
            q.r += 0.0025
            if q.r > VAO / 2:
                raise LigacaoInvalida(f"a barra «{nome}» não cabe entre a mesa e as outras barras: mude o ângulo dela")
        r.append(q)
    return r


def _trelica(p: Parametros, g: Ligacao) -> None:
    """A chapa de nó no plano da alma, soldada na mesa do pilar ou banzo I ou parafusada no banzo de peças duplas, e as barras de duas cantoneiras
    parafusadas nela em corte duplo. A linha dos furos fica fora do eixo da barra, e essa excentricidade entra no cálculo."""
    from shapely.geometry import LineString, box
    from shapely.ops import unary_union
    t = p.t_chapa / 1000
    if banzo_parafusado(p):
        tras, face = _costas_do_banzo(p.pilar.secao)
        barras, meio = _barras_na_chapa(p, face), (2 * p.ponta + (p.n_banzo - 1) * p.entre_furos) / 2000
        contorno = unary_union([*(q.contorno() for q in barras), box(max(tras, filas_do_banzo(p)[0] - p.ponta / 1000), -meio, face, meio)]).convex_hull
        g.pecas.append(Peca(CHAPA_DE_NO, [np.array([x * X + z * Z for x, z in contorno.simplify(1e-4).exterior.coords[:-1]])], t, p.aco_chapa))
        _banzo(p, g, max(abs(contorno.bounds[1]), abs(contorno.bounds[3])))
        _barras_da_trelica(p, g, barras)
        return
    face, h = _pilar(p, g), p.altura_chapa / 1000
    barras = _barras_na_chapa(p, face)
    meio = float(np.mean([(q.no + q.r * q.u)[2] for q in barras]))
    contorno = unary_union([*(q.contorno() for q in barras), LineString([(face, meio - h / 2), (face, meio + h / 2)])]).convex_hull
    pe = [face * X + (meio + k * h / 2) * Z for k in (-1, 1)]
    if abs(meio) + h / 2 > g.extremos[0].origem[2]:
        raise LigacaoInvalida("a chapa de nó sai do trecho de pilar da análise: diminua o ângulo das barras")
    g.pecas.append(Peca(CHAPA_DE_NO, [np.array([x * X + z * Z for x, z in contorno.simplify(1e-4).exterior.coords[:-1]])], t, p.aco_chapa))
    for lado, txt in ((-1, "esquerda"), (1, "direita")):
        g.soldas.append(Solda(f"{CHAPA_DE_NO}, {txt}", CHAPA_DE_NO, _mesa_do_pilar(p), *pe, lado * Y, p.solda_alma, p.fw))
    _barras_da_trelica(p, g, barras)


def banzo_parafusado(p: Parametros) -> bool:
    return p.tipo == TRELICA and p.pilar.secao.forma in ("L", "U")


def _costas_do_banzo(s: SecaoAco) -> tuple[float, float]:
    """x (m) da borda de trás e da borda do lado das barras, a partir do eixo do banzo: o da cantoneira passa a `yg` da quina, que fica para trás."""
    return (-s.yg, s.b - s.yg) if s.forma == "L" else (-s.h / 2, s.h / 2)


def filas_do_banzo(p: Parametros) -> list[float]:
    """x (m) de cada fila de parafusos, a partir do eixo do banzo."""
    s, q = p.pilar.secao, p.gabarito_banzo
    if s.forma == "L":
        return [(gabarito_da_aba(s) if q is None else q / 1000) - s.yg]
    q = (0.0 if s.h < 0.150 else 0.005 * round(0.55 * s.h / 0.005)) if q is None else q / 1000
    return [-q / 2, q / 2] if q else [0.0]


def _banzo(p: Parametros, g: Ligacao, meia_chapa: float) -> None:
    """O banzo contínuo de duas cantoneiras ou dois U, preso nas duas pontas, com 1,25 altura dele além da chapa."""
    b, t = p.pilar, p.t_chapa / 1000
    s = b.secao
    if s.forma == "L" and abs(s.h - s.b) > 1e-6:
        raise LigacaoInvalida(f"o banzo «{b.nome}» tem de ser cantoneira de abas iguais")
    if p.n_banzo < 2:
        raise LigacaoInvalida(f"o banzo «{b.nome}» precisa de pelo menos dois parafusos por fila")
    H = meia_chapa + 1.25 * s.h
    if s.forma == "L":
        na_chapa = _duas_cantoneiras(b, g, -H * Z, H * Z, -X, t)
    else:
        na_chapa = []
        for lado, txt in COSTAS:
            y, x = lado * (t + s.tw) / 2 * Y, (s.h - s.tf) / 2 * X
            na_chapa.append(f"{b.nome} alma, {txt}")
            g.pecas.append(Peca(na_chapa[-1], [_faixa(-H * Z - x + y, H * Z - x + y, 2 * x)], s.tw, b.aco, lm.PERFIL, b.nome))
            for k, mesa in ((1, "de dentro"), (-1, "de fora")):
                g.pecas.append(Peca(f"{b.nome} mesa {mesa}, {txt}", [_faixa(-H * Z + k * x + y, H * Z + k * x + y, lado * (s.b - s.tw / 2) * Y)], s.tf, b.aco,
                                    lm.PERFIL, b.nome))
            g.contatos.append((CHAPA_DE_NO, na_chapa[-1]))
    z0 = -(p.n_banzo - 1) * p.entre_furos / 2
    furos = replace(p.furos, posicoes=[(z0 + i * p.entre_furos, 1000 * x) for i in range(p.n_banzo) for x in filas_do_banzo(p)])
    _parafusos(furos, g, np.zeros(3), Z, X, Y, (na_chapa[0], CHAPA_DE_NO, na_chapa[1]), f"{b.nome}-", 0)
    eixos = np.array([Z, Y, -X])
    g.extremos += [lm.Extremo(b.nome, H * Z, eixos, True), lm.Extremo(b.nome, -H * Z, -eixos, True)]


def _duas_cantoneiras(b: Barra, g: Ligacao, a, c, n, t: float) -> list[str]:
    """Duas cantoneiras costa a costa com a chapa de espessura `t` no meio, de `a` a `c` no eixo delas e com a quina para o lado `n`; devolve as abas que
    encostam na chapa."""
    s, abas = b.secao, []
    for lado, txt in COSTAS:
        quina = (s.yg - s.tw / 2) * n + lado * (t + s.tw) / 2 * Y                       # encontro dos planos médios das duas abas
        abas.append(f"{b.nome} aba na chapa, {txt}")
        g.pecas += [Peca(abas[-1], [_faixa(a + quina, c + quina, (s.tw / 2 - s.b) * n)], s.tw, b.aco, lm.PERFIL, b.nome),
                    Peca(f"{b.nome} aba livre, {txt}", [_faixa(a + quina, c + quina, lado * (s.b - s.tw / 2) * Y)], s.tw, b.aco, lm.PERFIL, b.nome)]
        g.contatos.append((CHAPA_DE_NO, abas[-1]))
    return abas


def _barras_da_trelica(p: Parametros, g: Ligacao, barras: list[_NaChapa]) -> None:
    t = p.t_chapa / 1000
    for k, q in enumerate(barras):
        barra, u, n = q.diagonal.barra, q.u, q.n
        s, nome, a, c = barra.secao, barra.nome, q.no + q.r * u, q.no + (q.r + q.liga + q.livre) * u
        gab = gabarito_da_aba(s) if q.diagonal.gabarito is None else q.diagonal.gabarito / 1000
        abas = _duas_cantoneiras(barra, g, a, c, n, t)
        furos = replace(p.furos, posicoes=[(p.ponta + i * p.entre_furos, 0.0) for i in range(q.diagonal.n)])
        _parafusos(furos, g, a + (s.yg - gab) * n, u, n, Y, (abas[0], CHAPA_DE_NO, abas[1]), f"{nome}-", 0)
        g.extremos.append(lm.Extremo(nome, c, np.array([u, np.cross(n, u), n]), False, q.no,
                                     {caso: (v[k] if k < len(v) else 0.0, 0.0, 0.0, 0.0, 0.0, 0.0) for caso, v in p.casos.items()}, FORA_DO_PLANO))


def gabarito_da_aba(s: SecaoAco) -> float:
    """m, da quina à linha dos furos."""
    return 0.005 * round(0.55 * s.b / 0.005)


def _outra_viga(p: Parametros, g: Ligacao, x0: float) -> Barra:
    """A viga do outro lado da emenda, presa na ponta."""
    b = Barra(f"{p.viga.nome} (outro lado)", p.viga.secao, p.viga.aco)
    x1 = x0 - max(1.1 * b.secao.h, 0.25)
    g.pecas += perfil_i(b, x1 * X, x0 * X, Y, Z)
    g.extremos.append(lm.Extremo(b.nome, x1 * X, np.diag([-1.0, -1.0, 1.0]), True))
    return b


def _emenda_topo(p: Parametros, g: Ligacao) -> None:
    t = p.t_chapa / 1000
    b = _outra_viga(p, g, -t)
    g.pecas += [_chapa_de_topo(p, "Chapa de topo", t / 2), _chapa_de_topo(p, "Chapa de topo (outro lado)", -t / 2)]
    _ponta_da_viga(p, g, t, 0.0)
    g.contatos.append(("Chapa de topo", "Chapa de topo (outro lado)"))
    g.soldas += soldas_de_topo(p, p.viga, t * X, "Chapa de topo", "") + soldas_de_topo(p, b, -t * X, "Chapa de topo (outro lado)", "Outro lado: ")
    _parafusos(p.furos, g, np.zeros(3), Y, Z, -X, ("Chapa de topo", "Chapa de topo (outro lado)"))


def _emenda_talas(p: Parametros, g: Ligacao) -> None:
    """Uma tala em cada mesa, por fora, e duas na alma. As posições dos furos são da ponta de cada viga e repetem-se do outro lado."""
    s, meia, t, tm = p.viga.secao, p.folga / 2000, p.t_chapa / 1000, p.t_tala / 1000
    b = _outra_viga(p, g, -meia)
    _ponta_da_viga(p, g, meia, 0.0)
    if p.furos_mesa.posicoes:
        comp = meia + max(x for x, _ in p.furos_mesa.posicoes) / 1000 + 1.75 * p.furos_mesa.d / 1000
        for k, nome in ((1, "superior"), (-1, "inferior")):
            z0 = k * (s.h / 2 + tm / 2) * Z
            tala = f"Tala {nome}"
            g.pecas.append(Peca(tala, [_faixa(-comp * X - s.b / 2 * Y + z0, comp * X - s.b / 2 * Y + z0, s.b * Y)], tm, p.aco_chapa))
            for lado, v in ((1, p.viga), (-1, b)):
                mesa = f"{v.nome} mesa {nome}"
                g.contatos.append((tala, mesa))
                _parafusos(p.furos_mesa, g, lado * meia * X, lado * X, Y, -k * Z, (tala, mesa), "M")
    if p.furos.posicoes:
        comp = meia + max(x for x, _ in p.furos.posicoes) / 1000 + 1.75 * p.furos.d / 1000
        h = p.altura_chapa / 1000
        if h > s.h - 2 * s.tf - 2 * s.raio:
            raise LigacaoInvalida("a tala da alma é mais alta que a parte reta da alma")
        for k, nome in ((1, "direita"), (-1, "esquerda")):
            y = k * (s.tw + t) / 2 * Y
            g.pecas.append(Peca(f"Tala da alma, {nome}", [_faixa(-comp * X - h / 2 * Z + y, comp * X - h / 2 * Z + y, h * Z)], t, p.aco_chapa))
            g.contatos += [(f"{v.nome} alma", f"Tala da alma, {nome}") for v in (p.viga, b)]
        for lado, v in ((1, p.viga), (-1, b)):
            _parafusos(p.furos, g, lado * meia * X, lado * X, Z, Y, ("Tala da alma, esquerda", f"{v.nome} alma", "Tala da alma, direita"), "A")


def _base_de_pilar(p: Parametros, g: Ligacao) -> None:
    """O pilar soldado na placa, com os esforços aplicados na face de baixo dela, e o bloco como apoio."""
    s, t, d = p.pilar.secao, p.t_chapa / 1000, p.furos.d
    lx, ly = p.placa_x / 1000, p.placa_y / 1000
    a = p.ancoragem and replace(p.ancoragem, d=d, hef=p.embutimento)
    if a:
        _conferir_ancoragem(a, p.furos.posicoes)
    if a is None and d not in bp.TABELA_18:
        raise LigacaoInvalida("o chumbador tem de ter um dos diâmetros da Tabela 18 da NBR 8800: de 3/4\" a 2\"")
    if not p.furos.posicoes:
        raise LigacaoInvalida("a placa de base não tem chumbadores")
    if a is None and not 4 <= len(p.furos.posicoes) <= 8:
        raise LigacaoInvalida("a base tem de ter de 4 a 8 chumbadores: fora disso a Tabela 18 da NBR 8800 não vale, e com ela o arrancamento")
    if lx < s.h + 2 * p.solda_mesa / 1000 or ly < max(s.b, *(m[0] for m in s.mesas or ((s.b, 0),))):
        raise LigacaoInvalida("a placa de base é menor que o perfil do pilar com a solda")
    if p.bloco_x < p.placa_x or p.bloco_y < p.placa_y:
        raise LigacaoInvalida("o bloco de concreto é menor que a placa de base")
    if any(abs(x) >= p.placa_x / 2 or abs(y) >= p.placa_y / 2 for x, y in p.furos.posicoes):
        raise LigacaoInvalida("há chumbador fora da placa de base")
    medida = bp.Chumbador("", np.zeros(3), (), d, p.embutimento, a)
    if any(math.dist(q, w) < medida.arruela[0] for i, q in enumerate(p.furos.posicoes) for w in p.furos.posicoes[:i]):
        raise LigacaoInvalida("as arruelas de dois chumbadores se sobrepõem: afaste-os")
    if p.embutimento > p.bloco_h - 50:
        raise LigacaoInvalida("o chumbador atravessa o bloco: aumente a altura do bloco ou diminua o embutimento")
    chave = None
    if p.cortante == bp.CHAVE:
        if p.chave_altura <= p.argamassa or p.chave_altura >= p.bloco_h:
            raise LigacaoInvalida("a placa de cisalhamento tem de passar da argamassa e caber no bloco")
        if p.chave_largura > p.placa_y:
            raise LigacaoInvalida("a placa de cisalhamento é mais larga que a placa de base")
        if any(max(abs(c[1]), abs(c[3])) > 1e-9 for c in p.casos.values()):
            raise LigacaoInvalida("a placa de cisalhamento só leva o cortante na direção da alma: com Vy ou Mx, escolha o atrito ou os chumbadores")
        if any(abs(x) < (p.chave_t + medida.furo) / 2 and abs(y) < (p.chave_largura + medida.furo) / 2 for x, y in p.furos.posicoes):
            raise LigacaoInvalida("há chumbador no lugar da placa de cisalhamento: afaste-o ou diminua a largura dela")
        chave = bp.Chave(p.chave_altura, p.chave_largura, p.chave_t, p.aco_chapa.fy)
    placa = "Placa de base"
    g.base = bp.Base(placa, p.placa_x, p.placa_y, p.t_chapa, p.bloco_x, p.bloco_y, p.bloco_h, p.fck, p.argamassa, p.cortante, [
        bp.Chumbador(f"B{k + 1}", x / 1000 * X + y / 1000 * Y, (placa,), d, p.embutimento, a) for k, (x, y) in enumerate(p.furos.posicoes)], chave, s.h * 1000, a,
        tuple(1000 * v for v in max(s.mesas or ((s.b, s.tf),))))
    H = t + max(1.1 * s.h, 0.25)
    g.pecas += [Peca(placa, [_faixa(-lx / 2 * X - ly / 2 * Y + t / 2 * Z, lx / 2 * X - ly / 2 * Y + t / 2 * Z, ly * Y)], t, p.aco_chapa),
                *perfil_i(p.pilar, t * Z, H * Z, Y, X, MESAS_NA_BASE)]
    g.soldas += soldas_de_topo(p, p.pilar, t * Z, placa, "", X, MESAS_NA_BASE)
    g.extremos.append(lm.Extremo(p.pilar.nome, H * Z, np.array([Z, -Y, X]), False, np.zeros(3), dict(p.casos)))
