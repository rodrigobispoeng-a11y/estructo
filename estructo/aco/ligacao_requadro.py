"""AS.9u2: cantoneira de chapa dobrada, parafusada, que liga a alma do barrote, da travessa ou da terça cortada à alma do perfil dobrado em que a peça
termina, no vão da cobertura. Sem Qt.

Cada aba tem dois parafusos, um em cima do outro. A peça que chega pelo lado aberto do U para antes das mesas, e a aba comprida vence a largura delas.
A ligação gira na face da alma do apoio: os parafusos da peça levam a cortante com a excentricidade até ali, e os do apoio, a de um lado só da
cantoneira. Resistências dos parafusos e dos furos pela NBR 14762:2010 (10.3) e da chapa pela NBR 8800:2024. Hipóteses na D-4040.

Medidas em m, forças em kN, tensões em MPa. Forças na ponta da peça: `n` ao longo dela, `l` perpendicular à alma dela e `v` na altura dela.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import dobrados as do
from estructo.aco import ligacoes as lg
from estructo.aco import parafusos_transpasse as pt
from estructo.aco.barra_carregada import Verificacao, _Pior
from estructo.aco.barras import KN, NaoPrevisto, Passo
from estructo.aco.materiais import GAMA_A1, GAMA_A2, Aco, E
from estructo.aco.secoes import SecaoAco

FOLGA = 0.010                               # m, da ponta da peça ao perfil que a apoia
GRAMIL = 0.040                              # m, da dobra aos parafusos da aba do apoio
BORDAS = (0.030, 0.025, 0.020)              # m, do furo à borda da chapa, a primeira em que os dois furos cabem
SOBRA = 0.005                               # m, da chapa ao enrijecedor das mesas, em cima e embaixo
K_BALANCO = 2.1                             # a aba comprida solta na ponta, a favor da segurança
A_MAIS = 0.002                              # m no diâmetro do furo, na área líquida (8800, 5.2.4.1)
NA_PECA, NO_APOIO = "Parafusos na peça", "Parafusos no apoio"
FURO_DA_ABA, FURO_DA_PECA, FURO_DO_APOIO = "Furos da cantoneira", "Furos da peça", "Furos do apoio"
ABA_DA_PECA, ABA_DO_APOIO = "Cantoneira, aba da peça", "Cantoneira, aba do apoio"
CORTANTE, BLOCO = "Cortante na cantoneira", "Rasgamento em bloco da cantoneira"
ALMA, ALMA_DA_PECA = "Flexão da alma do apoio", "Flexão da alma da peça"


@dataclass(frozen=True)
class Cantoneira:
    aco: Aco
    espessura: float
    altura: float                           # ao longo da altura dos perfis
    entre: float                            # m entre os dois parafusos de cada aba
    borda: float                            # do furo às bordas da chapa
    excentricidade: float                   # da face da alma do apoio aos parafusos da peça
    gramil: float = GRAMIL
    fora_da_peca: float = 0.0               # do meio da altura da peça ao meio da cantoneira
    fora_do_apoio: float = 0.0              # e do meio da altura do apoio

    @property
    def aba_da_peca(self) -> float:
        return self.excentricidade + self.borda

    @property
    def aba_do_apoio(self) -> float:
        return self.gramil + self.borda

    @property
    def medidas(self) -> str:
        mm = " × ".join(f"{1000 * x:.0f}" for x in (self.aba_da_peca, self.aba_do_apoio, self.altura))
        return mm + f" × {1000 * self.espessura:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def faixa_comum(peca: SecaoAco, apoio: SecaoAco, aberto: bool, desnivel: float = 0.0) -> tuple[float, float]:
    """(embaixo, em cima), do meio da altura do apoio, em que as duas almas são planas."""
    no_apoio, na_peca = do.alma_plana(apoio) / 2, do.alma_plana(peca) / 2
    if aberto:                                                                             # entre os enrijecedores das mesas
        no_apoio = min(no_apoio, apoio.h / 2 - max(apoio.enrijecedor, apoio.raio) - SOBRA)
    return max(-no_apoio, desnivel - na_peca), min(no_apoio, desnivel + na_peca)


def cantoneira(peca: SecaoAco, apoio: SecaoAco, aberto: bool, d: float, borda_da_peca: float, aco: Aco, espessura: float,
               desnivel: float = 0.0) -> Cantoneira:
    """A do encontro. `aberto`: a peça chega pelo lado aberto do apoio, e não pelas costas da alma; `borda_da_peca`: do furo à ponta da peça; `desnivel`: quanto o
    meio da altura da peça está acima do meio do apoio. A chapa fica no meio da altura em que as duas almas são planas."""
    pt.conferir_furos(d, 1, 0.0, borda_da_peca, do.alma_plana(peca))
    baixo, alto = faixa_comum(peca, apoio, aberto, desnivel)
    cabe, meio = alto - baixo, (alto + baixo) / 2
    minima = max(lg.borda_minima(d * 1000) / 1000, d + pt.furo_padrao(d) / 2)
    menor = max(2 * d + pt.furo_padrao(d), 2.7 * d)
    for borda in BORDAS:
        entre = min(pt.ENTRE_PADRAO, math.floor((cabe - 2 * borda) / pt.ENTRE_PASSO + 1e-6) * pt.ENTRE_PASSO)
        if borda >= minima - 1e-9 and entre >= menor - 1e-9:
            e = (apoio.b - apoio.tw if aberto else 0.0) + FOLGA + borda_da_peca
            return Cantoneira(aco, espessura, entre + 2 * borda, entre, borda, e, GRAMIL, abs(meio - desnivel), abs(meio))
    raise NaoPrevisto(f"dois parafusos de {1000 * d:.1f} mm não cabem na altura que as duas almas têm em comum".replace(".", ","))


def _mrd_no_plano(c: Cantoneira, furos: float) -> tuple[float, float]:
    """(Mrd, módulo) da aba comprida em pé, elástica na seção líquida, com a flambagem lateral da seção retangular (8800, Anexo G)."""
    t, h = c.espessura, c.altura
    w = t * (h ** 3 / 12 - 2 * (furos * (c.entre / 2) ** 2 + furos ** 3 / 12)) / (h / 2)
    lambda_ = c.excentricidade / (t / math.sqrt(12))
    mcr = 2.0 * E * math.sqrt(h * t ** 3 / 3 * h * t) / lambda_
    return min(w * c.aco.fy, mcr) / GAMA_A1 * KN, w


def _faixa_da_alma(s: SecaoAco, aco: Aco, c: Cantoneira, fora: float, d: float, ponta: float = math.inf) -> tuple[float, float, float, float]:
    """(Rd em kN por parafuso, quanto do binário entre os dois conta, faixa, distância do parafuso à mesa) da alma puxada: cada parafuso dobra uma faixa que se abre a 45° até a mesa, com a alma apoiada nas duas
    mesas. `fora`: do meio da altura do perfil ao da cantoneira; `ponta`: do parafuso à ponta do perfil, em que a faixa acaba. Com um
    parafuso puxando e o outro empurrando, a faixa dobra menos."""
    plana = do.alma_plana(s)
    perto, longe = (plana / 2 - c.entre / 2 + k * fora for k in (-1, 1))
    a, dobra = max(((x, x * (1 + (y - x) / plana)) for x, y in ((perto, longe), (longe, perto))), key=lambda q: q[1] / (q[0] + min(q[0], ponta) + d))
    faixa = a + min(a, ponta) + d
    # as reações do binário F·entre nas mesas são F·entre/plana, e o momento sob cada parafuso, isso vezes a distância dele
    binario = max(x * c.entre / plana / (x * (1 + (y - x) / plana)) for x, y in ((perto, longe), (longe, perto)))
    return faixa * s.tw ** 2 / 4 * aco.fy / GAMA_A1 * KN / dobra, binario, faixa, a


def verificar(c: Cantoneira, peca: SecaoAco, aco_da_peca: Aco, apoio: SecaoAco, aco_do_apoio: Aco, d: float, classe: str, borda_da_peca: float,
              n, l, v, nomes: Sequence[str], t=0.0, segura=0.0) -> dict[str, Verificacao]:  # noqa: E741
    """O pior caso de cada verificação. `n`, `l`, `v`: uma força por combinação; o sinal não conta. `t`: a torção na ponta da peça, em
    volta do eixo dela (kN·m, D-4041): um binário entre os dois parafusos, que puxa os da peça e corta os do apoio. `segura`: o
    momento (kN·m) em volta do eixo do apoio com que a ligação impede o giro dele, levando a força da peça da face da alma ao centro de torção."""
    n, l, v, gira, segura = np.broadcast_arrays(*(np.abs(np.asarray(x, float)) for x in (n, l, v, t, segura)))  # noqa: E741
    pior, t, fy, fu = _Pior(), c.espessura, c.aco.fy, c.aco.fu
    e, g, b, s, h = c.excentricidade, c.gramil, c.borda, c.entre, c.altura

    def anotar(nome: str, sd, rd: float, unidade: str, item: str, modo: str = "", passos=lambda k: ()) -> None:
        k = int(np.argmax(sd))
        if sd[k] > 1e-9:
            pior(Verificacao(nome, float(sd[k]), rd, unidade, float(sd[k]) / rd, nomes[k], modo, None, item, tuple(passos(k))))

    # parafusos: a cortante excêntrica gira o par, e a força perpendicular à alma da peça abre as duas abas
    no_plano = v * e + n * c.fora_da_peca + segura
    na_peca = np.hypot(v / 2, n / 2 + no_plano / s)
    de_lado = l * (0.5 + c.fora_da_peca / s)
    no_apoio = np.hypot(v / 2, de_lado + v * g / s + gira / s)
    par_peca, par_apoio = gira / s, segura / s * (g + b) / b                                 # binários: um parafuso puxa e o outro empurra
    puxa_peca, puxa_apoio = de_lado, (n * (g + b) / b * (1 + 2 * c.fora_da_peca / s) + l * e / min(g, b)) / 2
    r_corte = pt.corte(d, classe)
    r_tracao = 0.75 * math.pi * d ** 2 / 4 * pt.fub(classe, d) / pt.GAMA_PARAFUSO * KN       # 14762, 10.3.6
    for nome, corte, tracao in ((NA_PECA, na_peca, puxa_peca + par_peca), (NO_APOIO, no_apoio, puxa_apoio + par_apoio)):
        anotar(nome, (corte / r_corte.rd) ** 2 + (tracao / r_tracao) ** 2, 1.0, "", "14762, 10.3.8", "Tração e corte no parafuso",
               lambda k, corte=corte, tracao=tracao: (
                   Passo("Força na altura da peça", float(v[k]), "kN"), Passo("Força ao longo da peça", float(n[k]), "kN"), Passo("Força de lado", float(l[k]), "kN"),
                   Passo("Torção na ponta da peça", float(gira[k]), "kN·m"), Passo("Momento que segura o giro do apoio", float(segura[k]), "kN·m"),
                   Passo("Corte no parafuso", float(corte[k]), "kN"), Passo("Fv,rd", r_corte.rd, "kN"), Passo("Tração no parafuso", float(tracao[k]), "kN"),
                   Passo("Ft,rd", r_tracao, "kN")))

    # furos, com a menor distância livre em qualquer direção
    livre = s - pt.furo_padrao(d) / 2
    for nome, forca, chapa, fu_, borda, fina in (
            (FURO_DA_ABA, na_peca, t, fu, min(b, livre), min(t, peca.tw)), (FURO_DA_ABA, no_apoio, t, fu, min(b, livre), min(t, apoio.tw)),
            (FURO_DA_PECA, na_peca, peca.tw, aco_da_peca.fu, min(borda_da_peca, livre), min(t, peca.tw)),
            (FURO_DO_APOIO, no_apoio, apoio.tw, aco_do_apoio.fu, livre, min(t, apoio.tw))):
        r = pt.furo(d, chapa, fu_, borda, fina)
        anotar(nome, forca, r.rd, "kN", "14762, 10.3.4 e 10.3.5", r.modo, lambda k, r=r: r.passos)

    # a chapa das duas abas
    dh = pt.furo_padrao(d) + A_MAIS
    mrd, _w = _mrd_no_plano(c, dh)
    fora, fora_liquida = (x * t ** 2 / 4 * fy / GAMA_A1 * KN for x in (h, h - 2 * dh))
    nt = min(h * t * fy / GAMA_A1, (h - 2 * dh) * t * fu / GAMA_A2) * KN
    ne = math.pi ** 2 * E * h * t ** 3 / 12 / (K_BALANCO * e) ** 2 * KN
    nrd = min(nt, ba.fator_chi(math.sqrt(h * t * fy * KN / ne)) * h * t * fy / GAMA_A1 * KN)
    trd = h * t ** 2 / 3 * 0.6 * fy / GAMA_A1 * KN                                            # chapa fina, elástica (8800, 5.5.2.3)
    anotar(ABA_DA_PECA, n / nrd + np.maximum(no_plano / mrd, l * e / fora) + gira / trd, 1.0, "", "8800, 5.5.1.2", "Flexão da aba com a força da peça", lambda k: (
        Passo("Da face do apoio aos parafusos", 1000 * e, "mm"), Passo("M no plano da aba", float(no_plano[k]), "kN·m"), Passo("Mrd no plano", mrd, "kN·m", "Anexo G"),
        Passo("M fora do plano", float(l[k] * e), "kN·m"), Passo("Mrd fora do plano", fora, "kN·m"), Passo("Torção", float(gira[k]), "kN·m"),
        Passo("Trd", trd, "kN·m", "5.5.2.3"), Passo("Nrd", nrd, "kN")))
    anotar(ABA_DO_APOIO, (v * g + gira) / mrd + ((n + 2 * segura / s) * g + l * e) / fora_liquida, 1.0, "", "8800, 5.5.1.2", "Flexão da aba na linha de furos", lambda k: (
        Passo("Da dobra aos parafusos", 1000 * g, "mm"), Passo("M no plano da aba", float(v[k] * g + gira[k]), "kN·m"), Passo("Mrd no plano", mrd, "kN·m"),
        Passo("M fora do plano", float((n[k] + 2 * segura[k] / s) * g + l[k] * e), "kN·m"), Passo("Mrd fora do plano", fora_liquida, "kN·m")))
    anotar(CORTANTE, np.hypot(v, np.maximum(n, l)), min(0.6 * h * t * fy / GAMA_A1, 0.6 * (h - 2 * dh) * t * fu / GAMA_A2) * KN, "kN", "8800, 5.4.3 e 6.5.5")
    agv = (h - b) * t * 1e6
    bloco = lg.rasgamento_em_bloco(0.0, agv, agv - 1.5 * dh * t * 1e6, (b - dh / 2) * t * 1e6, fy, fu)
    anotar(BLOCO, v, bloco.rd, "kN", "8800, 6.5.6", "", lambda k: bloco.passos)

    # as almas puxadas pelos parafusos
    for nome, s_, aco, fora_, ponta, forca, par in ((ALMA, apoio, aco_do_apoio, c.fora_do_apoio, math.inf, puxa_apoio, par_apoio), (ALMA_DA_PECA, peca, aco_da_peca, c.fora_da_peca, borda_da_peca, puxa_peca, par_peca)):
        rd, binario, faixa, a = _faixa_da_alma(s_, aco, c, fora_, d, ponta)
        anotar(nome, forca + binario * par, rd, "kN", "8800, 5.4.2", "Dobra da alma com a tração do parafuso", lambda k, faixa=faixa, a=a: (
            Passo("Faixa da alma", 1000 * faixa, "mm"), Passo("Do parafuso à mesa", 1000 * a, "mm"), Passo("Força ao longo da peça", float(n[k]), "kN"),
            Passo("Força de lado", float(l[k]), "kN"), Passo("Torção na ponta da peça", float(gira[k]), "kN·m"),
            Passo("Momento que segura o giro do apoio", float(segura[k]), "kN·m")))
    return pior.itens
