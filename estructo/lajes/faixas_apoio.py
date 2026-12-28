"""Faixas do negativo de continuidade das lajes maciças como as FAN do TQS (VI.11e3d5, 22/12/2026; D-2468). Sem Qt;
kN·m/m, m.

Sobre a viga comum a duas lajes, cada linha da malha da grelha tem um momento (o maior das duas lajes) e um comprimento
(o trecho com tração em cima, somado nas duas). O TQS agrupa as linhas em duas passadas (docs.tqs.com.br 3897 e 3597), com
percentuais próprios dos negativos, lidos nos critérios dele:

1. comprimentos: C̄ = maior(%C1 · Cmáx; média); a linha com C > C̄·(1 + %C2) sai para uma faixa própria. São as linhas junto
   dos apoios perpendiculares, em que o canto da laje fica tracionado em cima até mais longe;
2. momentos, dentro de cada grupo de comprimento: M̄ = maior(%M1 · Mmáx; média, cada linha com pelo menos o Md,mín); do
   primeiro ao último m > M̄·(1 + %M2) é a zona do pico, com Md = Mmáx; de cada lado dela, o M̄ das linhas do lado. Sem linha
   acima do limite, o grupo é uma faixa só, com M̄.

As médias são ponderadas pela largura das linhas. O detalhamento junta as faixas (`homogeneizar`): um lado só ganha
armadura própria quando passa da largura mínima e a economia compensa, como nos positivos (D-444)."""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field

from estructo.lajes.faixas import Faixa

PICO, MEDIA = "pico", "média"


@dataclass(frozen=True)
class Percentuais:
    """%M1, %M2, %C1 e %C2 das faixas negativas (critérios `lajes_faixas_negativas_*`)."""
    m1: float = 0.50
    m2: float = 0.20
    c1: float = 0.50
    c2: float = 0.20


@dataclass(frozen=True)
class FaixaApoio:
    """Uma faixa do apoio: linhas vizinhas da malha com o mesmo Md."""
    linhas: tuple                # Faixa, em ordem de coord
    md: float                    # kN·m/m
    tipo: str = MEDIA            # PICO: Md = Mmáx da zona do pico; MEDIA: M̄
    m_lim: float = 0.0           # o limite que separou a zona do pico do grupo
    media: float = 0.0

    @property
    def largura(self) -> float:
        return sum(f.largura for f in self.linhas)


@dataclass
class ApoioAgrupado:
    """O negativo de continuidade sobre uma viga, em faixas. `lados`: as que o detalhe separa da central."""
    faixas: list                                 # FaixaApoio em ordem de coord
    c_lim: float = 0.0
    percentuais: Percentuais = Percentuais()
    piso: float = 0.0
    lados: dict = field(default_factory=dict)    # "antes"/"depois" → dimensionamento.Camada com armadura própria
    motivo: str = ""

    @property
    def principal(self) -> int:
        return max(range(len(self.faixas)), key=lambda i: self.faixas[i].md)

    @property
    def md(self) -> float:
        return self.faixas[self.principal].md

    def do_lado(self, lado: str) -> list:
        i = self.principal
        return self.faixas[:i] if lado == "antes" else self.faixas[i + 1:]

    def trechos(self) -> list[tuple]:
        """[(lado ou "", linhas, t0, t1)] como o detalhe arma: a faixa central (com os lados não separados) e cada lado
        separado; vizinhos se encontram no meio entre as bordas das linhas."""
        partes = [("antes", self.do_lado("antes")), ("", [self.faixas[self.principal]]), ("depois", self.do_lado("depois"))]
        grupos: list = []
        for lado, fs in partes:
            nome = lado if lado in self.lados else ""
            linhas = [f for z in fs for f in z.linhas]
            if not linhas:
                continue
            if grupos and grupos[-1][0] == nome:
                grupos[-1][1].extend(linhas)
            else:
                grupos.append((nome, linhas))
        bordas = [(ls[0].coord - ls[0].largura / 2, ls[-1].coord + ls[-1].largura / 2) for _n, ls in grupos]
        saida = []
        for k, (nome, ls) in enumerate(grupos):
            t0 = bordas[k][0] if k == 0 else (bordas[k - 1][1] + bordas[k][0]) / 2
            t1 = bordas[k][1] if k == len(grupos) - 1 else (bordas[k][1] + bordas[k + 1][0]) / 2
            saida.append((nome, ls, t0, t1))
        return saida

    def trechos_ate_as_faces(self, face0: float, face1: float) -> list[tuple]:
        """Os `trechos` com as faixas das pontas até a face da viga: a grelha começa na face do pilar, e as linhas sem tração
        em cima não vêm na lista (a barra vai de face a face, como sem os lados separados)."""
        ts = self.trechos()
        if len(ts) < 2:
            return ts
        return [(nome, ls, face0 if k == 0 else t0, face1 if k == len(ts) - 1 else t1) for k, (nome, ls, t0, t1) in enumerate(ts)]


def linhas_do_apoio(faixas_a: list[Faixa], faixas_b: list[Faixa]) -> list[Faixa]:
    """As linhas da malha sobre a viga comum: o maior momento das duas lajes e a soma dos comprimentos negativos."""
    linhas: dict = {}
    for f in (*faixas_a, *faixas_b):
        k = round(f.coord, 3)
        v = linhas.get(k)
        linhas[k] = f if v is None else dataclasses.replace(f if f.m > v.m else v, comprimento=f.comprimento + v.comprimento)
    return [linhas[k] for k in sorted(linhas)]


def _media(linhas, valor) -> float:
    b = sum(f.largura for f in linhas)
    return sum(valor(f) * f.largura for f in linhas) / b if b > 0 else max(valor(f) for f in linhas)


def _seguidas(itens, chave) -> list[list]:
    grupos: list = []
    for x in itens:
        if grupos and chave(grupos[-1][-1]) == chave(x):
            grupos[-1].append(x)
        else:
            grupos.append([x])
    return grupos


def agrupar(linhas: list[Faixa], pct: Percentuais, piso: float = 0.0) -> ApoioAgrupado:
    """As faixas do apoio (ver o cabeçalho). `piso`: Md,mín de cada linha na média."""
    if not linhas:
        raise ValueError("apoio sem linha da grelha")
    c_lim = max(pct.c1 * max(f.comprimento for f in linhas), _media(linhas, lambda f: f.comprimento)) * (1 + pct.c2)

    def m_barra(fs):
        return max(pct.m1 * max(f.m for f in fs), _media(fs, lambda f: max(f.m, piso)))

    def pela_media(fs, m_lim):
        return FaixaApoio(tuple(fs), min(m_barra(fs), max(f.m for f in fs)), MEDIA, m_lim, m_barra(fs))

    faixas = []
    for grupo in _seguidas(linhas, lambda f: f.comprimento > c_lim + 1e-9):
        m_lim = m_barra(grupo) * (1 + pct.m2)
        acima = [i for i, f in enumerate(grupo) if f.m > m_lim + 1e-12]
        if not acima:
            faixas.append(pela_media(grupo, m_lim))
            continue
        i0, i1 = acima[0], acima[-1] + 1
        if i0:
            faixas.append(pela_media(grupo[:i0], m_lim))
        faixas.append(FaixaApoio(tuple(grupo[i0:i1]), max(f.m for f in grupo[i0:i1]), PICO, m_lim, m_barra(grupo)))
        if grupo[i1:]:
            faixas.append(pela_media(grupo[i1:], m_lim))
    return ApoioAgrupado(faixas, c_lim, pct, piso)


def homogeneizar(ap: ApoioAgrupado, cam, dimensionar, largura_minima: float, economia_minima: float) -> None:
    """Escolhe os lados com armadura própria, pela regra dos positivos: largura ≥ `largura_minima` e economia ≥
    `economia_minima` do aço do apoio com a armadura `cam` da faixa central em tudo. `dimensionar(md)` → Camada."""
    total = sum(f.largura for f in ap.faixas)
    ganho, lados = 0.0, {}
    for lado in ("antes", "depois"):
        fs = ap.do_lado(lado)
        largura = sum(f.largura for f in fs)
        if not fs or largura < largura_minima - 1e-9:
            continue
        c = dimensionar(max(f.md for f in fs))
        if c.as_efetiva < cam.as_efetiva - 1e-9:
            lados[lado] = c
            ganho += largura * (cam.as_efetiva - c.as_efetiva)
    economia = ganho / (total * cam.as_efetiva) if total * cam.as_efetiva > 0 else 0.0
    pct = f"{economia * 100:.1f} %".replace(".", ",")
    if not lados:
        ap.motivo = "uma armadura só no apoio: os lados são estreitos ou dariam a mesma armadura"
    elif economia < economia_minima - 1e-12:
        ap.motivo = f"uma armadura só no apoio: separar economizaria {pct} do aço"
    else:
        ap.lados, ap.motivo = lados, f"lados separados: economia de {pct} do aço do apoio"
