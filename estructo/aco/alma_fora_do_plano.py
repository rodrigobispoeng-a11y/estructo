"""MET.25n: a alma do pilar empurrada ou puxada por uma mesa soldada nela de través, e o enrijecedor por trás que leva essa força às mesas do pilar (D-4002). Sem Qt.

A NBR 8800:2024 não dá esta conta: a 5.7 trata da força nas mesas. A alma é uma placa comprida entre as duas mesas do pilar, e a resistência dela sai das linhas de
plastificação (Johansen), as mesmas da parede do tubo retangular com chapa de través (NBR 16239; CIDECT, guia 3), aqui com os lados só apoiados nas mesas.
MET.25p: os parafusos da chapa de topo, que puxam a alma pela cabeça ou pela porca (D-4004), com o mecanismo local de Gomes, Jaspart e Maquoi para a ligação no eixo
de menor inércia (IABSE, Istambul, 1996).
MET.25q: a chapa de topo soldada na alma, sem parafusos, que se dobra entre a mesa da viga e os filetes das bordas dela pelas mesmas linhas (D-4005).
MET.25r: a parede do tubo retangular, engastada nas paredes ao lado, pela Tabela 22 da NBR 16239, com a flexão da EN 1993-1-8 e da ISO 14346 (D-4006).
MET.25s: a mesma parede puxada pelos parafusos da chapa de topo (D-4007), e a do tubo redondo (D-4008).
Medidas em m, forças em kN."""
from __future__ import annotations

import math

from estructo.aco.barras import Passo
from estructo.aco.ligacoes import Conferencia
from estructo.aco.materiais import GAMA_A1, Aco, E

PLASTIFICACAO = "Linhas de plastificação"   # no lugar do item da norma, que não dá esta conta
KN = 1000.0                                  # de MN para kN: MPa × m²
# o que há ao lado da faixa: uma força contrária, uma no mesmo sentido, a ponta do pilar ou um enrijecedor, onde a alma não se move
OPOSTA, IGUAL, PONTA, APOIO = "oposta", "igual", "ponta", "apoio"
SOLTO = "solto"                              # a borda que não desce, mas gira: a da chapa presa só pelo filete

Vizinhos = tuple[tuple[str, float], ...]     # (o que é, m): de um lado da faixa


def flexao_da_alma(vao: float, tw: float, b: float, c: float, fy: float, acima: Vizinhos = (), abaixo: Vizinhos = (), engastada: bool = False) -> float:
    """kN de cálculo da faixa rígida `b` × `c` (na largura e na altura do pilar) no meio da alma de largura `vao`. `acima` e `abaixo`: o que há de cada lado dela. A
    distância às outras forças é de meio a meio das faixas; à ponta do pilar e ao enrijecedor, da borda da faixa.

    Com a = (vao − b)/2 e as linhas a x da faixa, o trabalho por unidade de deslocamento, em mp = fy·tw²/4, é (1 + k)·(c + x₁ + x₂)·2/a + 2·vao/x₁ + 2·vao/x₂,
    com k = 1 no lado engastado e 0 no apoiado; o menor sai em x = √(vao·a/(1 + k))."""
    a, k = (vao - min(b, vao)) / 2, 2.0 if engastada else 1.0
    if a < 1e-6:
        return math.inf                              # de mesa a mesa não há placa para dobrar: vale `puncao_da_alma`
    x = math.sqrt(vao * a / k)

    def lado(vizinhos: Vizinhos) -> float:
        ate = min((d for qual, d in vizinhos if qual == APOIO), default=math.inf)      # a linha de fora não passa do enrijecedor, nem o que há além dele conta
        if ate < 1e-3:
            return math.inf
        menor = 2 * k * min(x, ate) / a + 2 * vao / min(x, ate)
        for qual, d in vizinhos:
            if qual == APOIO or d >= ate:
                continue
            if qual == SOLTO:                        # sem a linha de lá
                menor = min(menor, 2 * k * d / a + vao / max(d, 1e-9))
            elif qual == PONTA:                      # a alma desce inteira com a faixa
                menor = min(menor, 2 * k * d / a)
            elif qual == OPOSTA:                     # a placa entre as duas gira em bloco, com o meio parado: sem a linha de lá
                menor = min(menor, k * d / a + 2 * vao / max(d, 1e-9))
            else:                                    # as duas descem juntas, e a placa entre elas também
                menor = min(menor, k * d / a)
        return menor
    return (2 * k * c / a + lado(acima) + lado(abaixo)) * fy * tw ** 2 / 4 / GAMA_A1 * KN


def largura_efetiva(vao: float, tw: float, b: float, fy: float | None = None, t: float = 0.0, fy_mesa: float = 1.0) -> float:
    """m, da mesa de largura `b` que leva a força para a alma, mais flexível no meio (CIDECT, guia 3, chapa de través no tubo): 10·tw/b₀·b na punção e, com a mesa de
    espessura `t`, vezes fy·tw/(fy_mesa·t) nela e na solda. b₀ é a largura de fora do tubo de mesma parede."""
    b = min(b, vao)
    return min(10 * tw / (vao + 2 * tw) * (1.0 if fy is None else fy * tw / (fy_mesa * t)) * b, b)


def puncao_da_alma(vao: float, tw: float, b: float, c: float, fy: float) -> float:
    """kN de cálculo ao corte da alma no contorno da faixa, com as bordas de través na largura efetiva."""
    return 0.6 * fy / GAMA_A1 * tw * (2 * c + 2 * largura_efetiva(vao, tw, b)) * KN


def conferir_a_alma(forca: float, vao: float, tw: float, b: float, c: float, aco: Aco, acima: Vizinhos, abaixo: Vizinhos) -> list[Conferencia]:
    P = abs(forca)
    dela = (Passo("Força da mesa na alma", P, "kN"), Passo("Vão da alma entre as mesas", 1000 * vao, "mm"), Passo("tw", 1000 * tw, "mm"),
            Passo("Largura da mesa", 1000 * b, "mm"), Passo("fy", aco.fy, "MPa"))
    puncao = Conferencia("Alma do pilar, à punção da mesa", "6.5.5", P, puncao_da_alma(vao, tw, b, c, aco.fy), "kN",
                         passos=(*dela, Passo("Largura efetiva da mesa", 1000 * largura_efetiva(vao, tw, b), "mm")))
    if math.isinf(rd := flexao_da_alma(vao, tw, b, c, aco.fy, acima, abaixo)):
        return [puncao]
    perto = [d for lado in (acima, abaixo) for qual, d in lado if qual != PONTA]
    if perto:
        dela = (*dela, Passo("Até a outra mesa mais perto", 1000 * min(perto), "mm"))
    return [Conferencia("Alma do pilar, à flexão entre as mesas dele", PLASTIFICACAO, P, rd, "kN", passos=dela), puncao]


# -- a parede do tubo retangular (D-4006)
CHAPA_NO_TUBO = "EN 1993-1-8, Tabela 7.13"   # a flexão: a Tabela 22 da NBR 16239 não a dá para a chapa de través
TABELA_22 = "NBR 16239, Tabela 22"
LARGA = 0.85                                 # β a partir do qual a força dos parafusos chega também direto às paredes ao lado
DE_TUBO = "TR", "TC"


def gama_n(fy: float) -> float:
    """O que divide as resistências das ligações com tubo de aço acima de 350 MPa (NBR 16239, 6.1.2 g)."""
    return 1.1 if fy > 350.0 else 1.0


def reducao_da_normal(n: float, beta: float) -> float:
    """kn: quanto da flexão da parede sobra com a compressão `n` = σ/fy que o pilar já tem nela; na tração, tudo (NBR 16239, 6.1.3.3 f)."""
    return min(max(1.3 - 0.4 * n / beta, 0.0), 1.0) if n > 0 else 1.0


def chapa_no_tubo(b0: float, t: float, b: float, fy: float) -> float:
    """kN de cálculo da chapa de través de largura `b` na face de largura `b0` do tubo de parede `t`: fy·t²·(2 + 2,8β)/√(1 − 0,9β). A tabela a pede até β = 0,85; acima, aqui ela
    continua, a favor da segurança."""
    beta = min(b / b0, 1.0)
    return fy * t ** 2 * (2 + 2.8 * beta) / math.sqrt(1 - 0.9 * beta) / GAMA_A1 * KN


def flexao_da_parede(vao: float, t: float, b: float, c: float, fy: float, acima: Vizinhos = (), abaixo: Vizinhos = ()) -> float:
    """kN de cálculo, sem a normal do pilar: a menor entre a tabela e as linhas de plastificação da placa engastada, diminuída na proporção do que há ao lado, que a tabela não conta."""
    da_tabela, livre = chapa_no_tubo(vao + 2 * t, t, b, fy), flexao_da_alma(vao, t, b, c, fy, engastada=True)
    if math.isinf(livre):
        return da_tabela
    return min(da_tabela, livre) * min(flexao_da_alma(vao, t, b, c, fy, acima, abaixo, True) / livre, 1.0)


MESA_ESTREITA, MESA_LARGA = "Largura mínima da mesa em relação ao tubo", "Largura máxima da mesa em relação ao tubo"
MAIS_FINA = 0.0025                           # m, a menor parede de tubo da NBR 16239 (6.1.2 h)
PAREDE_FINA, PAREDE_GROSSA = "Espessura mínima da parede do tubo", "Espessura máxima da parede do tubo"
VIGA_ALTA = "Altura máxima da viga em relação ao tubo"


def conferir_a_parede(forca: float, vao: float, t: float, b: float, c: float, aco: Aco, acima: Vizinhos, abaixo: Vizinhos, n: float = 0.0, lado: float = 0.0, forma: str = "") -> list[Conferencia]:
    """A parede do tubo com a força de uma mesa. `n`: a compressão do pilar nela, sobre fy; `lado`: m, o outro lado do tubo; `forma`: a do perfil da viga soldada direto nela, que
    dá a faixa de largura em que a norma vale; vazia, há uma chapa no meio."""
    P, b0, gn = abs(forca), vao + 2 * t, gama_n(aco.fy)
    kn = reducao_da_normal(n, min(b / b0, 1.0))
    dela = (Passo("Força da mesa na parede", P, "kN"), Passo("Largura do tubo", 1000 * b0, "mm"), Passo("t", 1000 * t, "mm"), Passo("Largura da mesa", 1000 * b, "mm"),
            Passo("fy", aco.fy, "MPa"), *((Passo("γn", gn, ""),) if gn > 1 else ()))
    com_a_normal = (*dela, Passo("Compressão do pilar na parede, sobre fy", max(n, 0.0), ""), Passo("kn", kn, ""))
    raiz = math.sqrt(E / aco.fy)
    if forma in DE_TUBO:                             # Tabela 7, ligações T e X
        minima, item = max(b0, lado) / min(36.0, 1.45 * raiz), "NBR 16239, Tabela 7"
    else:                                            # e compacto na face: 1,12·√(E/fy) na parte plana, b0 − 3t (NBR 8800)
        minima, item = max(b0 / min(30.0, 1.12 * raiz + 3), lado / 35), "NBR 16239, 6.5.1.2"
    saida = [Conferencia(PAREDE_FINA, item, 1000 * t, 1000 * max(minima, MAIS_FINA), "mm", False)]
    if forma:
        item, parte = ("NBR 16239, Tabela 7", 0.25) if forma in DE_TUBO else (TABELA_22, 0.5)
        saida += [Conferencia(MESA_ESTREITA, item, 1000 * b, 1000 * parte * b0, "mm", False), Conferencia(MESA_LARGA, item, 1000 * b, 1000 * b0, "mm")]
    saida.append(Conferencia("Parede do pilar, à flexão", CHAPA_NO_TUBO, P, kn * flexao_da_parede(vao, t, b, c, aco.fy, acima, abaixo) / gn, "kN", passos=com_a_normal))
    if b < vao:                                      # modo D; mais larga, a mesa já está sobre as paredes ao lado: modo B
        saida.append(Conferencia("Parede do pilar, à punção da mesa", TABELA_22, P, 1.1 * puncao_da_alma(vao, t, b, c, aco.fy) / gn, "kN",
                                 passos=(*dela, Passo("Largura efetiva da mesa", 1000 * largura_efetiva(vao, t, b), "mm"))))
    else:
        saida.append(Conferencia("Paredes do pilar ao lado da mesa, ao escoamento", TABELA_22, P, 1.1 * aco.fy * t * (2 * c + 10 * t) / GAMA_A1 / gn * KN, "kN", passos=dela))
    return saida


# -- a parede do tubo redondo (D-4008)
TABELA_3, FAIXA_DO_REDONDO = "NBR 16239, Tabela 3", "NBR 16239, 6.2.1"
PUNCAO_DA_MESA = "Parede do pilar, à punção da mesa"
AO_LADO = 0.67                               # μ da NBR 16239, Tabela 6 (XX): o que sobra quando as vigas da outra direção empurram ao contrário, no pior caso


def flexao_do_redondo(d0: float, t: float, b: float, fy: float, em_x: bool = False) -> float:
    """kN de cálculo da mesa de largura `b` na parede do tubo de diâmetro `d0`: fy·t²·(4,4 + 22β²) ou, com viga também do lado oposto, 5,5·fy·t²/(1 − 0,81β),
    se der menos: a de lá pode estar sem força. Sem o ganho 1 + 0,25η da
    viga inteira, que não entra no momento."""
    beta = min(b / d0, 1.0)
    k = 4.4 + 22 * beta ** 2
    return (min(k, 5.5 / (1 - 0.81 * beta)) if em_x else k) * fy * t ** 2 / GAMA_A1 / gama_n(fy) * KN


def conferir_o_redondo(forca: float, d0: float, t: float, b: float, c: float, aco: Aco, acima: Vizinhos, abaixo: Vizinhos, n: float = 0.0, ao_lado: bool = False,
                       por_fora: bool = False, em_x: bool = False, h: float = 0.0) -> list[Conferencia]:
    """A parede do tubo redondo com a força de uma mesa. Outra no mesmo sentido, a `d` dela: as duas juntas resistem (1 + 0,25η) vezes uma, com η = (d + c)/d0. Junto da ponta do pilar, a
    resistência diminui na proporção das linhas de plastificação da parede plana de mesma largura, a favor da segurança. `por_fora`: a viga de tubo ou Ue fura a parede só pela borda
    de fora da mesa; `em_x`: há viga do outro lado do tubo; `h`: m, a altura da viga."""
    P, vao, n, gn = abs(forca), d0 - 2 * t, max(n, 0.0), gama_n(aco.fy)
    juntas = min((min((1 + 0.25 * (d + c) / d0) / 2, 1.0) for lado in (acima, abaixo) for qual, d in lado if qual == IGUAL), default=1.0)
    pontas = [tuple(x for x in lado if x[0] == PONTA) for lado in (acima, abaixo)]
    livre = flexao_da_alma(vao, t, b, c, aco.fy, engastada=True)
    na_ponta = 1.0 if math.isinf(livre) else min(flexao_da_alma(vao, t, b, c, aco.fy, *pontas, True) / livre, 1.0)
    kp = max(1 - 0.3 * n * (1 + n), 0.01)
    dela = (Passo("Força da mesa na parede", P, "kN"), Passo("Diâmetro do tubo", 1000 * d0, "mm"), Passo("t", 1000 * t, "mm"), Passo("Largura da mesa", 1000 * b, "mm"),
            Passo("fy", aco.fy, "MPa"), *((Passo("γn", gn, ""),) if gn > 1 else ()))
    fatores = tuple(Passo(nome, k, "") for nome, k in (("Outra mesa no mesmo sentido", juntas), ("Ponta do pilar", na_ponta), ("Vigas da outra direção", AO_LADO if ao_lado else 1.0)) if k < 1)
    rd = kp * juntas * na_ponta * (AO_LADO if ao_lado else 1.0) * flexao_do_redondo(d0, t, b, aco.fy, em_x)
    punca = (1.1 if por_fora else 2.2) * t * 0.6 * aco.fy / GAMA_A1 / gn * min(b, d0) * KN
    return [Conferencia(PAREDE_FINA, FAIXA_DO_REDONDO, 1000 * t, 1000 * max(d0 / (40.0 if em_x else 50.0), MAIS_FINA), "mm", False),
            Conferencia(PAREDE_GROSSA, FAIXA_DO_REDONDO, 1000 * t, 100 * d0, "mm"),
            Conferencia(MESA_ESTREITA, TABELA_3, 1000 * b, 400 * d0, "mm", False),
            Conferencia(MESA_LARGA, FAIXA_DO_REDONDO, 1000 * b, 1000 * d0, "mm"),
            Conferencia(VIGA_ALTA, TABELA_3, 1000 * h, 4000 * d0, "mm"),
            Conferencia("Parede do pilar, à flexão", TABELA_3, P, rd, "kN", passos=(*dela, Passo("Compressão do pilar na parede, sobre fy", n, ""), Passo("kp", kp, ""), *fatores)),
            Conferencia(PUNCAO_DA_MESA, TABELA_3, P, punca, "kN", passos=dela)]


# -- a chapa de topo parafusada na alma (D-4004)
NaAlma = tuple[tuple[str, float], ...]       # (o que é, a altura no pilar, m)


FOLGA_DO_FURO = 0.0015                       # m, do furo-padrão (NBR 8800, 6.3.6)


def diametro_da_cabeca(d: float) -> float:
    """O diâmetro médio da cabeça ou da porca sextavada, entre o das faces, 1,6·d, e o das quinas."""
    return 1.6 * d * (1 + 2 / math.sqrt(3)) / 2


def mecanismo_local(vao: float, tw: float, b: float, c: float, fy: float) -> float:
    """kN de cálculo do retângulo `b` × `c` que sai da alma, à flexão com a punção junto, com leques nos cantos: Gomes, Jaspart e Maquoi (1996), com as duas bordas da alma
    engastadas nas mesas do pilar. Sem a parcela da punção é k·tw²·fy·(π·√(L·a) + 2·c)/a, com a = L − b."""
    L, a = vao, vao - b
    k = 1.0 if (b + c) / L > 0.5 else 0.7 + 0.6 * (b + c) / L
    bm = max(L * (1 - 0.82 * tw ** 2 / c ** 2 * (1 + math.sqrt(1 + 2.8 * c ** 2 / (tw * L))) ** 2), 0.0)
    x = 0.0
    if b > bm:
        x0 = L * ((tw / L) ** (2 / 3) + 0.23 * c / L * (tw / L) ** (1 / 3)) * (b - bm) / (L - bm)
        x = max(-a + math.sqrt(max(a ** 2 - 1.5 * a * c + math.sqrt(3) / 2 * tw * (math.pi * math.sqrt(L * (a + x0)) + 4 * c), 0.0)), 0.0)
    ax = a + x
    if ax < 1e-6:
        return math.inf
    return k * tw ** 2 * fy * ((math.pi * math.sqrt(L * ax) + 2 * c) / ax + (1.5 * c * x + x ** 2) / (math.sqrt(3) * tw * ax)) / GAMA_A1 * KN


def _partes(lugares: list[tuple[float, float]]) -> list[list[tuple[float, float]]]:
    """Os grupos de parafusos que podem sair da alma antes dos outros: linhas seguidas, inteiras ou só com as colunas de dentro."""
    linhas: list[list[tuple[float, float]]] = []
    for q in sorted(lugares):
        if linhas and q[0] - linhas[-1][0][0] < 0.005:
            linhas[-1].append(q)
        else:
            linhas.append([q])
    meio = (min(z for _s, z in lugares) + max(z for _s, z in lugares)) / 2
    metades = sorted({round(abs(z - meio), 3) for _s, z in lugares})
    saida = []
    for i in range(len(linhas)):
        for j in range(i, len(linhas)):
            for m in metades:
                parte = [q for linha in linhas[i:j + 1] for q in linha if abs(q[1] - meio) < m + 0.001]
                if len(parte) > 1 or len(lugares) == 1:
                    saida.append(parte)
    return saida or [list(lugares)]


def tubo_nos_furos(b0: float, t: float, gabarito: float, passo: float, linhas: int, furo: float, fy: float) -> float:
    """kN de cálculo da parede do tubo puxada por duas colunas de parafusos a `gabarito`, com `linhas` numa altura `passo` da primeira à última: 8·mp/(1 − β)·(η + 2·√(1 − β)·√(1 − γ)), com
    as linhas de plastificação pelos eixos deles e os furos descontados (SCI P358, verificação 15, onde o 2 é 1,5 porque já traz a compressão do pilar: aqui ela entra no kn)."""
    L = b0 - 3 * t
    if (beta := gabarito / L) >= 1.0 - 1e-6:
        return math.inf
    eta = (passo - linhas * furo / 2) / L
    return 2 * fy * t ** 2 / (1 - beta) * (eta + 2 * math.sqrt(1 - beta) * math.sqrt(max(1 - furo / L, 0.0))) / GAMA_A1 * KN


def flexao_nos_parafusos(vao: float, tw: float, lugares: list[tuple[float, float]], dm: float, fy: float, ao_lado: NaAlma = (), n: float | None = None, furo: float = 0.0) -> tuple[float, float, float]:
    """(kN de cálculo, a largura e a altura, m, do retângulo que governa) dos parafusos em `lugares`, (altura no pilar, posição na largura da alma), todos com a mesma força.
    O retângulo passa por fora das cabeças, de diâmetro médio `dm`: 0,9·dm além dos eixos. Vale a menor entre a placa de lados apoiados, com o que há em volta, e o mecanismo
    local, que diminui a outra na mesma proporção com vizinho ou sem ele. Com `n`, a compressão do pilar sobre fy, é a parede do tubo: engastada nas do lado, com o kn dela e a conta
    de `tubo_nos_furos`, se der menos (D-4007)."""
    pior, engastada = (math.inf, 0.0, 0.0), n is not None
    for parte in _partes(lugares):
        s0, s1, z0, z1 = min(q[0] for q in parte), max(q[0] for q in parte), min(q[1] for q in parte), max(q[1] for q in parte)
        b, c, meio = z1 - z0 + 0.9 * dm, s1 - s0 + 0.9 * dm, (s0 + s1) / 2
        lados: dict[bool, list] = {True: [], False: []}
        for qual, s in ao_lado:
            d = abs(s - meio)
            # as iguais descem com a alma entre as bordas dos dois trechos, tomados da mesma altura
            lados[s > meio].append((qual, max(d - (c / 2 if qual in (PONTA, APOIO) else c if qual == IGUAL else 0.0), 0.0)))
        livre = flexao_da_alma(vao, tw, b, c, fy, engastada=engastada)
        rd = flexao_da_alma(vao, tw, b, c, fy, tuple(lados[True]), tuple(lados[False]), engastada)
        if math.isinf(rd):
            continue
        sozinhos = mecanismo_local(vao, tw, b, c, fy)
        if engastada and z1 > z0:
            sozinhos = min(sozinhos, tubo_nos_furos(vao + 2 * tw, tw, z1 - z0, s1 - s0, len({round(q[0], 3) for q in parte}), furo, fy))
        rd *= min(sozinhos / livre, 1.0) * len(lugares) / len(parte) * (1.0 if n is None else reducao_da_normal(n, min(b / (vao + 2 * tw), 1.0)))
        pior = min(pior, (rd, b, c))
    return pior


def conferir_nos_parafusos(forca: float, vao: float, tw: float, lugares: list[tuple[float, float]], d: float, aco: Aco, ao_lado: NaAlma = (),
                           titulo: str = "Alma do pilar, à flexão nos parafusos") -> list[Conferencia]:
    """A alma puxada pelos parafusos de diâmetro `d`, m, à flexão e à punção em volta das cabeças. Sem o efeito de alavanca."""
    P, dm, n = abs(forca), diametro_da_cabeca(d), len(lugares)
    passos = (Passo("Força nos parafusos da mesa", P, "kN"), Passo("Parafusos", n, ""), Passo("Vão da alma entre as mesas", 1000 * vao, "mm"), Passo("tw", 1000 * tw, "mm"),
              Passo("Diâmetro médio da cabeça", 1000 * dm, "mm"), Passo("fy", aco.fy, "MPa"))
    saida = [Conferencia("Alma do pilar, à punção dos parafusos", "6.5.5", P, n * math.pi * dm * tw * 0.6 * aco.fy / GAMA_A1 * KN, "kN", passos=passos)]
    rd, b, c = flexao_nos_parafusos(vao, tw, lugares, dm, aco.fy, ao_lado)
    if not math.isinf(rd):
        saida.insert(0, Conferencia(titulo, PLASTIFICACAO, P, rd, "kN", passos=(*passos, Passo("Largura do trecho que sai", 1000 * b, "mm"),
                                                                               Passo("Altura do trecho que sai", 1000 * c, "mm"))))
    return saida


def conferir_a_parede_nos_parafusos(forca: float, vao: float, t: float, lugares: list[tuple[float, float]], d: float, aco: Aco, ao_lado: NaAlma = (), n: float = 0.0) -> list[Conferencia]:
    """A parede do tubo retangular puxada pelos parafusos de diâmetro `d`, m, com a cabeça ou a porca por dentro dela (D-4007). `n`: a compressão do pilar nela, sobre fy."""
    P, dm, quantos, b0, gn = abs(forca), diametro_da_cabeca(d), len(lugares), vao + 2 * t, gama_n(aco.fy)
    passos = (Passo("Força nos parafusos da mesa", P, "kN"), Passo("Parafusos", quantos, ""), Passo("Largura do tubo", 1000 * b0, "mm"), Passo("t", 1000 * t, "mm"),
              Passo("Diâmetro médio da cabeça", 1000 * dm, "mm"), Passo("fy", aco.fy, "MPa"))
    com_a_normal = (*passos, Passo("Compressão do pilar na parede, sobre fy", max(n, 0.0), ""))
    saida = [Conferencia("Parede do pilar, à punção dos parafusos", "6.5.5", P, quantos * math.pi * dm * t * 0.6 * aco.fy / GAMA_A1 / gn * KN, "kN", passos=passos)]
    rd, b, c = flexao_nos_parafusos(vao, t, lugares, dm, aco.fy, ao_lado, n, d + FOLGA_DO_FURO)
    if not math.isinf(rd):
        kn = reducao_da_normal(n, min(b / b0, 1.0))
        saida.insert(0, Conferencia("Parede do pilar, à flexão nos parafusos", PLASTIFICACAO, P, rd / gn, "kN", passos=(
            *com_a_normal, Passo("Largura do trecho que sai", 1000 * b, "mm"), Passo("Altura do trecho que sai", 1000 * c, "mm"), Passo("kn", kn, ""))))
    larga = max(z for _s, z in lugares) - min(z for _s, z in lugares) + 0.9 * dm
    if larga >= LARGA * b0:                          # a força chega também direto às paredes ao lado, em cada linha
        linhas = len({round(s, 3) for s, _z in lugares})
        kn = reducao_da_normal(n, min(larga / b0, 1.0))
        saida.append(Conferencia("Paredes do pilar ao lado dos parafusos, ao escoamento", CHAPA_NO_TUBO, P, kn * aco.fy * t * (2 * linhas * 0.9 * dm + 10 * t) / GAMA_A1 / gn * KN, "kN",
                                 passos=com_a_normal))
    return saida


# -- a chapa de topo soldada na alma (D-4005)
def conferir_a_chapa_soldada(forca: float, largura: float, t: float, b: float, c: float, aco: Aco, acima: Vizinhos, abaixo: Vizinhos) -> list[Conferencia]:
    """A chapa de `largura` × `t` puxada pela mesa `b` × `c` da viga, com as bordas presas só pelo filete no apoio: à flexão entre a mesa e elas, e ao corte em volta da mesa."""
    P, b = abs(forca), min(b, largura)
    passos = (Passo("Força que a mesa puxa", P, "kN"), Passo("Largura da chapa", 1000 * largura, "mm"), Passo("t", 1000 * t, "mm"), Passo("Largura da mesa", 1000 * b, "mm"),
              Passo("fy", aco.fy, "MPa"))
    corte = Conferencia("Chapa de topo, ao corte em volta da mesa", "6.5.5", P, 0.6 * aco.fy / GAMA_A1 * t * 2 * (b + c) * KN, "kN", passos=passos)
    if math.isinf(rd := flexao_da_alma(largura, t, b, c, aco.fy, acima, abaixo)):
        return [corte]
    perto = min(d for lado in (acima, abaixo) for _qual, d in lado)
    return [Conferencia("Chapa de topo, à flexão entre a mesa e as soldas", PLASTIFICACAO, P, rd, "kN", passos=(*passos, Passo("Da mesa à borda ou mesa mais perto", 1000 * perto, "mm"))),
            corte]


def esbelto(largura: float, t: float, aco: Aco) -> bool:
    """A borda livre do enrijecedor pode flambar antes de escoar (NBR 8800, anexo da flambagem local, elementos apoiados numa borda)."""
    return largura / t > 0.56 * math.sqrt(E / aco.fy)


def conferir_o_enrijecedor(forca: float, vao: float, b: float, largura: float, junto_da_mesa: float, t: float, aco: Aco, fora: float = 0.0) -> list[Conferencia]:
    """A chapa por trás da alma como uma viga entre as mesas do pilar, sozinha, com a força espalhada na largura `b` da mesa que chega. `largura`: da alma à borda dela, na
    menor seção; `junto_da_mesa`: o que encosta em cada mesa do pilar; `fora`: do meio da mesa que chega ao da alma, que muda a reação e pouco o momento, a favor da segurança."""
    P = abs(forca)
    momento, w = P * (2 * vao - min(b, vao)) / 8, t * largura ** 2 / 6
    dela = Passo("Força da mesa na alma", P, "kN"), Passo("Vão entre as mesas do pilar", 1000 * vao, "mm"), Passo("t", 1000 * t, "mm")
    return [Conferencia("Enrijecedor atrás da alma, à flexão", "5.4.2", momento, w * aco.fy / GAMA_A1 * KN, "kN·m",
                        passos=(*dela, Passo("Largura da chapa", 1000 * largura, "mm"), Passo("W", w * 1e6, "cm³"), Passo("fy", aco.fy, "MPa"))),
            Conferencia("Enrijecedor atrás da alma, ao corte", "6.5.5", P * min(0.5 + fora / vao, 1.0), 0.6 * aco.fy / GAMA_A1 * t * junto_da_mesa * KN, "kN",
                        passos=(*dela, Passo("Encosto na mesa do pilar", 1000 * junto_da_mesa, "mm"), Passo("fy", aco.fy, "MPa")))]
