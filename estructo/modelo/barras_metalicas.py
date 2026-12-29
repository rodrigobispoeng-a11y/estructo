"""Barra de aço em qualquer posição (MET.20c, pedido do Eng. Rodrigo de 25/12/2026): contraventamento, terça, banzo,
montante, viga inclinada de cobertura. Sem Qt.

O pilar e a viga continuam sendo do pavimento; esta barra é do edifício e guarda as duas pontas em coordenadas do
edifício (x, y e cota). O eixo passa pelo centro da caixa do perfil, salvo o que a posição da MET.32 desloca: a linha lançada não muda, e
`eixo_montado` diz onde o perfil fica.

No perfil curvo (AS.4c) a linha lançada é a corda e as abscissas `s` correm pelo arco, de 0 a `desenvolvimento`.
"""
from __future__ import annotations

import copy
import math
from collections import defaultdict
from dataclasses import dataclass, field, replace

from estructo.modelo import arcos, flambagem
from estructo.modelo.elementos import _novo_id

Ponto3 = tuple[float, float, float]
FUNCOES = ("Barra", "Contraventamento", "Terça", "Viga de cobertura", "Banzo", "Banzo inferior", "Montante", "Diagonal", "Tirante", "Pilar",
           "Corrente", "Longarina", "Montante de fechamento", "Mão-francesa", "Ombreira", "Longarina de escada", "Travessa de escada", "Guarda-corpo",
           "Escada marinheiro", "Escada helicoidal", "Nervura de piso", "Requadro de piso", "Barrote")
CORRENTE, LONGARINA, MONTANTE, MAO, OMBREIRA, LONGARINA_DE_ESCADA, TRAVESSA_DE_ESCADA, GUARDA_CORPO, MARINHEIRO, HELICOIDAL, NERVURA, REQUADRO, BARROTE = FUNCOES[-13:]
# AS.9d: o barrote vai de terça a terça, ao lado do vão da cobertura. AS.6c e AS.9s: o requadro são as barras em volta do vão do piso, com a face de cima na das vigas
DA_ESCADA = (LONGARINA_DE_ESCADA, TRAVESSA_DE_ESCADA, GUARDA_CORPO, MARINHEIRO, HELICOIDAL)          # AS.5 e AS.10
FORA_DO_PORTICO = (GUARDA_CORPO, NERVURA, MARINHEIRO, HELICOIDAL)  # pesam no apoio (D-3633, D-3665, D-3712) ou no piso (D-3717)
FECHAMENTO = (LONGARINA, MONTANTE, OMBREIRA)
COM_CONTRAFLECHA = ("Viga", "Barra", "Viga de cobertura")               # AS.9l: também o tipo da viga do pavimento
SECUNDARIAS = (CORRENTE, LONGARINA, MONTANTE, MAO, OMBREIRA, BARROTE, REQUADRO)           # MET.20e: não partem o pilar em lances nem criam nó de terça na cobertura
PASSAM = ("Contraventamento", "Tirante")      # passam por outra barra sem se ligar a ela; só à tração, podem formar par em X
FLEXIVEIS = (*PASSAM, CORRENTE)               # MET.39: as que podem ser de barra redonda, que só trabalha esticada
NAO_CRUZAM = (*PASSAM, *SECUNDARIAS, *DA_ESCADA, NERVURA)          # as que só se ligam pelas pontas
PILAR = "Pilar"                               # MET.20g: a barra de prumo que recebe o vento como o pilar do pavimento
APOIAM_A_TERCA = ("Viga de cobertura", "Banzo", "Montante", "Barra", MONTANTE, PILAR)
PREFIXO = "B"
COMPRIMENTO_MINIMO = 0.05        # m
# MET.32: onde o perfil fica em relação à linha lançada, para quem olha do início para o fim; na barra de prumo, em planta, com X à direita e
# Y para cima
MEIO, ESQUERDA, DIREITA, ACIMA, ABAIXO = "Meio", "Esquerda", "Direita", "Acima", "Abaixo"
NO_PLANO, NA_ALTURA = (MEIO, ESQUERDA, DIREITA), (MEIO, ACIMA, ABAIXO)
POSICAO = {"pos_plano": MEIO, "pos_altura": MEIO, "desloc_lateral": 0.0, "desloc_altura": 0.0, "ponta_inicio": 0.0, "ponta_fim": 0.0}
DESLOCAMENTO_MAXIMO = 5.0        # m
CURVA = {"flecha": 0.0, "curva_para": ACIMA}                  # AS.4c: para onde o meio da barra sai da corda, no quadro da posição
LADOS_DA_CURVA = (ACIMA, ABAIXO, DIREITA, ESQUERDA)
CURVAM = (FUNCOES[0], "Viga de cobertura", "Banzo", "Banzo inferior")            # as funções que aceitam perfil curvo (D-3507, D-3736)
FLECHA_MINIMA = 0.001            # m
TRECHO_CURVO = math.radians(5.0)          # ângulo de cada trecho reto do arco no pórtico e nos desenhos
_MESMO_PONTO = 0.02
AO_LONGO = 0.4                   # seno: abaixo de 24 graus a viga corre ao longo do requadro, e não chega nele (como na D-4190)
COTA_MAXIMA = 1.0e4              # m: acima disto é valor digitado errado


@dataclass
class BarraMetalica:
    nome: str = "B1"
    id: str = field(default_factory=_novo_id)
    inicio: Ponto3 = (0.0, 0.0, 0.0)
    fim: Ponto3 = (1.0, 0.0, 0.0)
    perfil: str = ""
    funcao: str = FUNCOES[0]
    angulo: float = 0.0              # rad: giro da seção em torno do eixo (0 = alma no plano vertical da barra)
    articulada_inicio: bool = False
    articulada_fim: bool = False
    carga_permanente: float = 0.0    # kN por metro de barra, para baixo, além do peso próprio
    carga_variavel: float = 0.0
    revisao: int = 0
    so_tracao: bool = False          # MET.21c: a barra que não conta à compressão, no par em X (`pares_em_x`) ou sozinha (MET.39)
    grupo_perfil: str = ""           # MET.21h: peças de aço com as mesmas propriedades (`modelo.grupos_de_perfis`)
    # MET.9g, terça contínua: (abscissa do apoio, quanto o perfil passa dele para trás, para a frente), em m. Ali há dois perfis encaixados
    transpasses: tuple[tuple[float, float, float], ...] = ()
    chapa_extremo: float = 0.0       # MET.9k, mm: a do primeiro e do último perfil da linha com transpasse, se for mais grossa; zero: a do perfil
    cargas_3d: list = field(default_factory=list)            # MET.35: `cargas_3d.CargaNaBarra`, em metros desde o início
    sem_peso_proprio: bool = False   # D-3592: o peso do perfil não entra nas cargas
    flambagem: dict[str, float] = field(default_factory=dict)      # MET.35d: só o digitado, em metros (`modelo.flambagem`)

    # MET.43 (D-4490): ponta → {"sj": kN·m/rad, "lateral_livre"} da ligação semirrígida; a ponta articulada não a usa
    semirrigidas: dict[str, dict] = field(default_factory=dict)

    pos_plano: str = MEIO            # MET.32: de que lado da linha fica o perfil
    pos_altura: str = MEIO
    desloc_lateral: float = 0.0      # m além disso, para a direita
    desloc_altura: float = 0.0       # m, para cima
    ponta_inicio: float = 0.0        # m que o perfil passa da ponta da linha; negativo, para antes dela
    ponta_fim: float = 0.0
    contraflecha: float = 0.0        # AS.9l: m, para cima no meio do vão, de fábrica

    flecha: float = 0.0              # AS.4c: m do meio da corda ao meio do arco; zero no perfil reto
    curva_para: str = ACIMA

    @property
    def comprimento(self) -> float:
        """Da linha lançada, que no perfil curvo é a corda; o do perfil é `comprimento_montado`."""
        return math.dist(self.inicio, self.fim)


PONTAS = ("inicio", "fim")


def mola_na_ponta(b: BarraMetalica, lado: str) -> dict | None:
    """A mola da ligação na ponta «inicio» ou «fim»."""
    return None if getattr(b, f"articulada_{lado}") else b.semirrigidas.get(lado)


def molas_viradas(molas: dict[str, dict]) -> dict[str, dict]:
    """As mesmas, com a barra lançada da outra ponta."""
    return {PONTAS[1 - PONTAS.index(lado)]: dict(m) for lado, m in molas.items()}


def herdar_as_molas(b: BarraMetalica, velha: BarraMetalica) -> None:
    """A barra que a macro refez fica com as molas das ligações que a de antes tinha, cada uma na ponta em que estava."""
    if velha.semirrigidas:
        contra = sum((q - p) * (s - r) for p, q, r, s in zip(b.inicio, b.fim, velha.inicio, velha.fim)) < 0
        da_velha = {lado: m for lado in PONTAS if (m := mola_na_ponta(velha, lado))}
        b.semirrigidas = molas_viradas(da_velha) if contra else copy.deepcopy(da_velha)
        for lado in b.semirrigidas:
            setattr(b, f"articulada_{lado}", False)


def molas_invalidas(molas, pontas=PONTAS) -> bool:
    return not isinstance(molas, dict) or not all(
        lado in pontas and isinstance(m, dict) and isinstance(k := m.get("sj"), (int, float)) and math.isfinite(k) and k > 0 for lado, m in molas.items())


def erro_na_contraflecha(valor, comprimento: float) -> str:
    """AS.9l: da barra ou da viga de aço; vazio quando serve."""
    if not isinstance(valor, (int, float)) or not math.isfinite(valor) or valor < 0.0:
        return "contraflecha inválida."
    return "contraflecha maior que 1/100 do comprimento." if comprimento and valor > comprimento / 100 else ""


def do_tirante(perfil: str) -> dict:
    """O que o perfil escolhido impõe à barra: a redonda e o cabo de aço são rotulados nas pontas e só trabalham à tração. Vazio nos outros."""
    from estructo.modelo.perfis_metalicos import flexivel
    return {"so_tracao": True, "articulada_inicio": True, "articulada_fim": True} if flexivel(perfil) else {}


def erro_do_tirante(b: BarraMetalica) -> str:
    """Por que o tirante flexível não pode ficar como está; vazio quando pode ou quando o perfil é outro."""
    from estructo.modelo.perfis_metalicos import do_cabo, o_flexivel, so_esticado
    exige = do_tirante(b.perfil)
    if not exige:
        return ""
    quem = o_flexivel(b.perfil)
    if b.funcao not in FLEXIVEIS:
        return f"{so_esticado(b.perfil)}: a função {'dele' if do_cabo(b.perfil) else 'dela'} é {', '.join(FLEXIVEIS[:-1])} ou {FLEXIVEIS[-1]}, e não {b.funcao}."
    if any(getattr(b, c) != v for c, v in exige.items()):
        return f"{quem} só trabalha à tração, {'rotulado' if do_cabo(b.perfil) else 'rotulada'} nas duas pontas."
    if b.carga_permanente or b.carga_variavel or b.cargas_3d:
        return f"{quem} não recebe carga no vão, porque não resiste à flexão."
    return ""


def construir_barra(dados: dict, construir) -> BarraMetalica:
    dados = {**dados, **{c: tuple(dados[c]) for c in ("inicio", "fim") if isinstance(dados.get(c), list)}}
    if isinstance(dados.get("transpasses"), list):
        dados["transpasses"] = tuple(tuple(t) if isinstance(t, list) else t for t in dados["transpasses"])
    from estructo.modelo.cargas_3d import com_cargas
    return construir(BarraMetalica, com_cargas(dados, construir), "barra")


def validar_barra(b: BarraMetalica, base: str) -> list:
    from estructo.modelo import ERRO, Problema
    from estructo.modelo.perfis_metalicos import FAMILIAS_DE_ACO, catalogo
    nome = b.nome if isinstance(b.nome, str) and b.nome.strip() else "Barra"
    saida = []

    def erro(campo: str, texto: str) -> None:
        saida.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: {texto}", chave=f"barra:{campo}:{b.id}"))
    if nome == "Barra":
        erro("nome", "barra sem nome.")
    validos = all(isinstance(p, (tuple, list)) and len(p) == 3
                  and all(isinstance(c, (int, float)) and math.isfinite(c) and abs(c) < 1e9 for c in p) for p in (b.inicio, b.fim))
    if not validos:
        erro("pontos", "pontas inválidas.")
    elif b.comprimento < COMPRIMENTO_MINIMO:
        erro("pontos", "comprimento menor que 5 cm.")
    elif max(abs(b.inicio[2]), abs(b.fim[2])) > COTA_MAXIMA:
        erro("pontos", "cota fora do edifício.")
    p = catalogo().get(b.perfil)
    if p is None or p.familia not in FAMILIAS_DE_ACO:
        erro("perfil", f"perfil fora do catálogo ({b.perfil or 'vazio'}).")
    elif texto := erro_do_tirante(b):
        erro("tirante", texto)
    if b.funcao not in FUNCOES:
        erro("funcao", f"função desconhecida ({b.funcao}).")
    if not isinstance(b.so_tracao, bool):
        erro("so_tracao", "«só à tração» deve ser verdadeiro ou falso.")
    if not isinstance(b.sem_peso_proprio, bool):
        erro("sem_peso_proprio", "«sem peso próprio» deve ser verdadeiro ou falso.")
    if not isinstance(b.angulo, (int, float)) or not math.isfinite(b.angulo):
        erro("angulo", "giro da seção inválido.")
    if b.pos_plano not in NO_PLANO or b.pos_altura not in NA_ALTURA:
        erro("posicao", "posição do perfil desconhecida.")
    medidas = (b.desloc_lateral, b.desloc_altura, b.ponta_inicio, b.ponta_fim)
    if not all(isinstance(q, (int, float)) and math.isfinite(q) and abs(q) <= DESLOCAMENTO_MAXIMO for q in medidas):
        erro("posicao", "deslocamento do perfil inválido ou maior que 5 m.")
    elif validos and b.comprimento >= COMPRIMENTO_MINIMO and not (texto := erro_da_curva(b)) and comprimento_montado(b) < COMPRIMENTO_MINIMO:
        erro("posicao", "as pontas recuadas deixam o perfil com menos de 5 cm.")
    if texto := erro_na_contraflecha(b.contraflecha, b.comprimento if validos else 0.0):
        erro("contraflecha", texto)
    if validos and b.comprimento >= COMPRIMENTO_MINIMO and (texto := erro_da_curva(b)):
        erro("curva", texto)
    if not all(isinstance(q, (int, float)) and math.isfinite(q) for q in (b.carga_permanente, b.carga_variavel)):
        erro("cargas", "carga inválida.")
    if b.flambagem and (defeito := flambagem.defeito(b.flambagem)):
        erro("flambagem", defeito)
    if molas_invalidas(b.semirrigidas):
        erro("semirrigidas", "rigidez da ligação inválida.")
    if b.cargas_3d:
        from estructo.modelo.cargas_3d import problemas_da_peca
        saida += problemas_da_peca(b, base, "barra", desenvolvimento(b) if validos and b.comprimento >= COMPRIMENTO_MINIMO and not erro_da_curva(b) else None)
    if not isinstance(b.transpasses, tuple) or not all(
            isinstance(t, tuple) and len(t) == 3 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in t) and min(t[1:]) >= 0.0
            for t in b.transpasses):
        erro("transpasses", "transpasse inválido.")
    if not isinstance(b.chapa_extremo, (int, float)) or isinstance(b.chapa_extremo, bool) or not math.isfinite(b.chapa_extremo) or b.chapa_extremo < 0.0:
        erro("chapa_extremo", "chapa dos vãos extremos inválida.")
    return saida


def trechos_duplos(b: BarraMetalica) -> list[tuple[float, float]]:
    """De onde a onde (m, a partir do início) a terça tem dois perfis encaixados."""
    L = b.comprimento
    trechos = ((max(0.0, x - antes), min(L, x + depois)) for x, antes, depois in b.transpasses)
    return sorted((i, j) for i, j in trechos if j - i > 1e-6)


def perfis_da_linha(b: BarraMetalica) -> list[tuple[float, float]]:
    """De onde a onde (m, a partir do início) vai cada perfil da terça com transpasse, um por vão; sem transpasse, a barra inteira, no arco pelo
    desenvolvimento dele."""
    L = desenvolvimento(b)
    apoios = sorted(t for t in b.transpasses if 0.0 < t[0] < L)
    inicios = [0.0, *(max(0.0, x - antes) for x, antes, _depois in apoios)]
    return list(zip(inicios, [*(min(L, x + depois) for x, _antes, depois in apoios), L]))


def perfil_extremo(nome: str, chapa: float) -> str:
    """D-3323: o perfil dobrado das mesmas medidas de fora com a `chapa` (mm) pedida ou, sem ela no catálogo, a seguinte mais grossa; na falta das
    duas, a mais grossa que houver. Nunca mais fina que a do próprio perfil."""
    from estructo.modelo.perfis_metalicos import catalogo
    p = catalogo().get(nome)
    if p is None or chapa <= p.tw + 1e-9:
        return nome
    serie = chapas_mais_grossas(nome)
    return next((n for t, n in serie if t >= chapa - 1e-9), serie[-1][1] if serie else nome)


def chapas_mais_grossas(nome: str) -> list[tuple[float, str]]:
    """(chapa em mm, perfil) do catálogo com a forma, a altura e a mesa do perfil dobrado e a chapa mais grossa; vazio nos outros."""
    from estructo.modelo.perfis_metalicos import U_DOBRADO, UE_DOBRADO, catalogo
    p = catalogo().get(nome)
    if p is None or p.familia not in (U_DOBRADO, UE_DOBRADO):
        return []
    return sorted((q.tw, q.nome) for q in catalogo().values() if (q.familia, q.h, q.b) == (p.familia, p.h, p.b) and q.tw > p.tw + 1e-9)


def pecas_da_linha(b: BarraMetalica, perfil: str = "") -> list[tuple[float, float, str]]:
    """(de onde, até onde, perfil) de cada peça de fábrica da barra. Com três ou mais, a primeira e a última podem ter a chapa mais grossa.
    `perfil`: no lugar do da barra."""
    trechos, nome = perfis_da_linha(b), perfil or b.perfil
    extremo = perfil_extremo(nome, b.chapa_extremo) if len(trechos) > 2 else nome
    return [(i, j, extremo if k in (0, len(trechos) - 1) else nome) for k, (i, j) in enumerate(trechos)]


def rotulo_do_perfil(b: BarraMetalica) -> str:
    """O perfil da barra e, na terça com a chapa mais grossa nas pontas, a espessura dela."""
    extremo = pecas_da_linha(b)[0][2]
    return b.perfil if extremo == b.perfil else f"{b.perfil} (extremos: {extremo.rsplit(' × ', 1)[1]})"


def transpasses_na_nova_posicao(b: BarraMetalica, inicio, fim) -> tuple[tuple[float, float, float], ...]:
    """Os transpasses de `b` com as pontas em `inicio` e `fim`. Encurtada ou esticada, cada um fica no lugar dele no espaço e sai o que caiu
    fora; a que só mudou de lugar os leva junto. Se ela muda de direção, a ponta que andou de lado continua no plano do apoio dela, e os outros
    apoios guardam a proporção: é exato com as tesouras em planos paralelos, e levar uma ponta de cada vez volta às abscissas de partida."""
    L, novo = b.comprimento, math.dist(inicio, fim)
    if not b.transpasses or min(L, novo) < COMPRIMENTO_MINIMO:
        return b.transpasses
    if math.dist(inicio, b.fim) + math.dist(fim, b.inicio) < math.dist(inicio, b.inicio) + math.dist(fim, b.fim) - _MESMO_PONTO:
        return tuple(sorted((round(novo - s, 6), depois, antes) for s, antes, depois in transpasses_na_nova_posicao(b, fim, inicio)))    # invertida
    if abs(novo - L) < 1e-6:
        return b.transpasses
    x = [(q - p) / L for p, q in zip(b.inicio, b.fim)]
    s0, s1 = (sum((c - o) * u for c, o, u in zip(p, b.inicio, x)) for p in (inicio, fim))
    lado0, lado1 = (math.dist(p, [o + s * u for o, u in zip(b.inicio, x)]) for p, s in ((inicio, s0), (fim, s1)))
    if novo - (s1 - s0) > 1e-6:                         # mudou de direção
        s0 = 0.0 if abs(s0) <= lado0 else s0
        s1 = L if abs(s1 - L) <= lado1 else s1
        if s1 - s0 < COMPRIMENTO_MINIMO:
            s0, s1 = 0.0, L
    escala = novo / (s1 - s0)
    postos = [((s - s0) * escala, antes, depois) for s, antes, depois in b.transpasses]
    return tuple(sorted((round(s, 6), min(antes, s), min(depois, novo - s)) for s, antes, depois in postos
                        if _MESMO_PONTO < s < novo - _MESMO_PONTO))


def erro_da_curva(b: BarraMetalica) -> str:
    """Por que o arco da barra não pode ser montado; vazio quando pode ou quando a barra é reta."""
    from estructo.modelo.perfis_metalicos import DOBRADOS, catalogo
    if not isinstance(b.flecha, (int, float)) or isinstance(b.flecha, bool) or not math.isfinite(b.flecha) or b.flecha < 0.0:
        return "flecha da curva inválida."
    if b.curva_para not in LADOS_DA_CURVA:
        return f"lado da curva desconhecido ({b.curva_para})."
    if not b.flecha:
        return ""
    if b.flecha < FLECHA_MINIMA:
        return "a flecha da curva é menor que 1 mm; use zero no perfil reto."
    if b.flecha > b.comprimento / 2 + 1e-9:
        return "a flecha passa da metade da distância entre as pontas; divida o arco em duas barras."
    if b.funcao not in CURVAM:
        return f"só barra, viga de cobertura e banzo podem ser curvos; esta é {b.funcao.lower()}."
    if b.so_tracao:
        return "o perfil curvo não trabalha só à tração."
    p = catalogo().get(b.perfil)
    if p is not None and (p.alturas or p.familia in DOBRADOS or p.forma in ("2L", "2LU")):
        return "perfil dobrado, dupla cantoneira e perfil de altura variável não são curvados (D-3507)."
    arco = arco_montado(b)
    if arco.raio <= 2.0 * max(meias_medidas(b.perfil, 0)):
        return "o raio da curva é menor que a medida do perfil."
    return ""


# --- geometria ------------------------------------------------------------------------------------------------------
def eixos_locais(inicio, fim, angulo: float = 0.0) -> tuple[Ponto3, Ponto3, Ponto3]:
    """(x ao longo da barra, largura da seção, altura da seção), unitários. A altura fica no plano vertical que contém a
    barra, para cima; na barra vertical, a largura fica em X. O giro é anti-horário para quem olha do fim para o início."""
    d = [b - a for a, b in zip(inicio, fim)]
    n = math.sqrt(sum(c * c for c in d))
    x = tuple(c / n for c in d)
    plano = math.hypot(x[0], x[1])
    largura = (1.0, 0.0, 0.0) if plano < 1e-9 else (-x[1] / plano, x[0] / plano, 0.0)
    altura = _vetorial(x, largura)
    if plano < 1e-9:                                    # a vertical segue o pilar: b em X e h em Y nos dois sentidos
        altura = (0.0, 1.0, 0.0)
        largura = _vetorial(altura, x)
    c, s = math.cos(angulo), math.sin(angulo)
    return (x, tuple(c * u + s * v for u, v in zip(largura, altura)), tuple(c * v - s * u for u, v in zip(largura, altura)))


def giro_para(inicio, fim, direcao) -> float:
    """O giro (rad) que põe a altura da seção na direção dada, como a terça perpendicular à água do telhado."""
    _x, largura, altura = eixos_locais(inicio, fim)
    na_largura, na_altura = (sum(a * b for a, b in zip(direcao, e)) for e in (largura, altura))
    return math.atan2(-na_largura, na_altura) + 0.0 if math.hypot(na_largura, na_altura) > 1e-9 else 0.0


# --- a posição do perfil (MET.32) ---------------------------------------------------------------------------------------
def quadro_da_posicao(inicio, fim, angulo: float = 0.0) -> tuple[Ponto3, Ponto3, int]:
    """(direita, cima, quartos de volta da seção). O quadro acompanha a inclinação da seção até 45°, para a terça girada com o telhado
    encostar na água dele; o giro de 90° vira a seção dentro do quadro, sem levar a posição junto."""
    quartos = round(angulo / (math.pi / 2))
    _x, largura, altura = eixos_locais(inicio, fim, angulo - quartos * math.pi / 2)
    de_prumo = math.hypot(fim[0] - inicio[0], fim[1] - inicio[1]) < 1e-9 * math.dist(inicio, fim)
    sinal = 1.0 if de_prumo and fim[2] > inicio[2] else -1.0             # a largura aponta para a esquerda, e na de prumo que sobe, para X
    return tuple(sinal * c + 0.0 for c in largura), altura, quartos


def meias_medidas(perfil: str, quartos: int, t: float = 0.5) -> tuple[float, float]:
    """m: meia largura e meia altura da caixa do perfil no quadro da posição, na fração `t` da barra."""
    from estructo.modelo.perfis_metalicos import catalogo, na_altura
    p = catalogo().get(perfil)
    if p is None:
        return 0.0, 0.0
    p = na_altura(p, t)
    b, h = p.b / 2000.0, p.h / 2000.0
    return (h, b) if quartos % 2 else (b, h)


def deslocamento_na_secao(b: BarraMetalica, t: float = 0.5) -> tuple[float, float]:
    """(para a direita, para cima), em m, da linha lançada ao eixo do perfil. Com a altura variável o eixo se afasta da linha ao longo da barra
    (`t`, de 0 a 1): a mesa encostada nela fica reta (AS.4b)."""
    if b.pos_plano == b.pos_altura == MEIO:
        return b.desloc_lateral, b.desloc_altura
    u, v = meias_medidas(b.perfil, quadro_da_posicao(b.inicio, b.fim, b.angulo)[2], t)
    return (b.desloc_lateral + {MEIO: 0.0, DIREITA: u, ESQUERDA: -u}[b.pos_plano],
            b.desloc_altura + {MEIO: 0.0, ACIMA: v, ABAIXO: -v}[b.pos_altura])


def _deslocamento_no_meio(b: BarraMetalica, t: float = 0.5) -> Ponto3:
    d, c = deslocamento_na_secao(b, t)
    if not d and not c:
        return (0.0, 0.0, 0.0)
    direita, cima, _q = quadro_da_posicao(b.inicio, b.fim, b.angulo)
    return tuple(d * p + c * q for p, q in zip(direita, cima))


def deslocamento(b: BarraMetalica, t: float = 0.5) -> Ponto3:
    """O vetor da linha lançada ao eixo do perfil na fração `t` da barra, nos eixos do edifício. No perfil curvo ele gira com a tangente."""
    d = _deslocamento_no_meio(b, t)
    if not b.flecha or not any(d):
        return d
    arco = arco_montado(b)
    return arco.girar(d, arco.a0 + t * arco.abertura)


def fracao(b: BarraMetalica, s: float) -> float:
    """A fração do perfil, de 0 a 1, na abscissa `s` (m) da linha lançada."""
    return min(1.0, max(0.0, (s + b.ponta_inicio) / max(desenvolvimento(b) + b.ponta_inicio + b.ponta_fim, 1e-9)))


# --- a curva (AS.4c) ------------------------------------------------------------------------------------------------
def arco(b: BarraMetalica) -> arcos.Arco | None:
    """O da linha de cálculo: as pontas lançadas na corda, com a flecha para o lado escolhido no quadro da posição. None na barra reta."""
    if not b.flecha:
        return None
    direita, cima, _q = quadro_da_posicao(b.inicio, b.fim, b.angulo)
    lado, sinal = (cima, 1.0 if b.curva_para == ACIMA else -1.0) if b.curva_para in (ACIMA, ABAIXO) else (direita, 1.0 if b.curva_para == DIREITA else -1.0)
    return arcos.pela_flecha(b.inicio, b.fim, tuple(sinal * c for c in lado), b.flecha)


def arco_montado(b: BarraMetalica) -> arcos.Arco | None:
    """O do eixo do perfil, concêntrico ao da linha."""
    a = arco(b)
    return None if a is None else a.deslocado(_deslocamento_no_meio(b), b.ponta_inicio, b.ponta_fim)


def na_altura_da_secao(b: BarraMetalica) -> bool:
    """Se a curva é no plano da altura do perfil (o da alma); a outra é no plano das mesas."""
    return (b.curva_para in (ACIMA, ABAIXO)) == (round(b.angulo / (math.pi / 2)) % 2 == 0)


def desenvolvimento(b: BarraMetalica) -> float:
    """m, da linha de cálculo: o comprimento do arco ou, na barra reta, o dela."""
    a = arco(b)
    return b.comprimento if a is None else a.comprimento


def ponto_em(b: BarraMetalica, s: float) -> Ponto3:
    """O ponto da linha de cálculo na abscissa `s` (m), medida ao longo dela."""
    if (a := arco(b)) is not None:
        return a.em(s)
    n = b.comprimento
    return tuple(p + (q - p) * s / n for p, q in zip(b.inicio, b.fim))


def abscissa_de(b: BarraMetalica, p) -> float:
    """Do ponto da linha de cálculo mais perto de `p`."""
    if (a := arco(b)) is not None:
        return a.abscissa(p)
    n = b.comprimento
    return min(n, max(0.0, sum((u - v) * (w - v) for u, v, w in zip(p, b.inicio, b.fim)) / n))


def requadro_que_recebe(requadros, ponto, rumo, z0: float, z1: float) -> tuple[BarraMetalica, float, float] | None:
    """AS.6k (D-4510): (a barra do requadro em que se apoia a viga que acaba em `ponto`, a abscissa nela, os m em planta da ponta ao eixo dela). `rumo`: o da viga,
    em planta; `z0` a `z1`: a altura que ela ocupa. A ponta cai na mesa, entre as pontas da barra, e a viga não corre ao longo dela."""
    from estructo.modelo.perfis_metalicos import catalogo
    cat, achados = catalogo(), []
    for k, b in enumerate(requadros):
        if b.funcao != REQUADRO or b.perfil not in cat or (comprimento := b.comprimento) < COMPRIMENTO_MINIMO:
            continue
        ux, uy = ((b.fim[i] - b.inicio[i]) / comprimento for i in (0, 1))
        x, y = ponto[0] - b.inicio[0], ponto[1] - b.inicio[1]
        s, longe = x * ux + y * uy, abs(ux * y - uy * x)
        meia = cat[b.perfil].h / 2000
        if (longe <= cat[b.perfil].b / 2000 + _MESMO_PONTO and _MESMO_PONTO < s < comprimento - _MESMO_PONTO
                and abs(ux * rumo[1] - uy * rumo[0]) > AO_LONGO * math.hypot(*rumo[:2]) and b.inicio[2] - meia < z1 and b.inicio[2] + meia > z0):
            achados.append((longe, k, b, s))
    if not achados:
        return None
    longe, _k, b, s = min(achados, key=lambda x: x[:2])
    return b, s, longe


def eixos_em(b: BarraMetalica, s: float) -> tuple[Ponto3, Ponto3, Ponto3]:
    """Os eixos locais (`eixos_locais`) na abscissa `s` da linha."""
    eixos = eixos_locais(b.inicio, b.fim, b.angulo)
    a = arco(b)
    return eixos if a is None else tuple(a.girar(e, a.angulo(s)) for e in eixos)


def pedacos(abertura: float, minimo: int = 1) -> int:
    """Em quantos trechos retos se parte um arco de `abertura` (rad)."""
    return max(minimo, math.ceil(abs(abertura) / TRECHO_CURVO - 1e-6))


def linha(b: BarraMetalica) -> tuple[Ponto3, ...]:
    """Os vértices da linha de cálculo para desenhar: as duas pontas ou, no arco, um número par de trechos que se afastam dele até 1 mm."""
    a = arco(b)
    if a is None:
        return tuple(b.inicio), tuple(b.fim)
    n = math.ceil(a.abertura / (4 * math.acos(max(0.0, 1.0 - 0.001 / a.raio))))
    return tuple(a.pontos(2 * min(48, max(4, n))))


def comprimento_montado(b: BarraMetalica) -> float:
    a = arco_montado(b)
    return b.comprimento + b.ponta_inicio + b.ponta_fim if a is None else a.comprimento


def eixo_montado(b: BarraMetalica) -> tuple[Ponto3, Ponto3]:
    """As duas pontas do perfil: a linha lançada com o deslocamento da posição e o que as pontas avançam ou recuam."""
    if (a := arco_montado(b)) is not None:
        return a.ponto(a.a0), a.ponto(a.a1)
    return _levar(b, b.inicio, b.fim, 1.0)


def linha_de(b: BarraMetalica, inicio, fim) -> tuple[Ponto3, Ponto3]:
    """O contrário de `eixo_montado`: a linha da barra `b` quando o perfil dela está de `inicio` a `fim`."""
    if b.flecha:
        raise ValueError(f"{b.nome}: a linha do perfil curvo não sai das pontas dele")
    return _levar(replace(b, inicio=tuple(inicio), fim=tuple(fim)), inicio, fim, -1.0)


def _levar(b: BarraMetalica, inicio, fim, sinal: float) -> tuple[Ponto3, Ponto3]:
    d, e1 = deslocamento(b, 0.0), deslocamento(b, 1.0)
    if not any(d) and not any(e1) and not b.ponta_inicio and not b.ponta_fim:
        return tuple(inicio), tuple(fim)
    n = math.dist(inicio, fim)
    x = [(q - p) / n for p, q in zip(inicio, fim)] if n > 0.0 else [0.0] * 3
    return (tuple(p + sinal * (e - b.ponta_inicio * c) for p, e, c in zip(inicio, d, x)),
            tuple(p + sinal * (e + b.ponta_fim * c) for p, e, c in zip(fim, e1, x)))


def manter_a_face_de_cima(b: BarraMetalica, perfil_de_antes: str) -> None:
    """Desce ou sobe o eixo da barra deitada para o perfil dela ficar com o topo onde estava o de antes."""
    from estructo.modelo.perfis_metalicos import catalogo
    if {b.perfil, perfil_de_antes} <= set(catalogo()):
        dz = (catalogo()[perfil_de_antes].h - catalogo()[b.perfil].h) / 2000
        b.inicio, b.fim = ((*p[:2], p[2] + dz) for p in (b.inicio, b.fim))


def posicao_de(b: BarraMetalica) -> tuple:
    """Os campos da posição e da curva, vazio na barra reta com o perfil no meio da linha: a assinatura dela fica a de antes da MET.32."""
    valores = tuple(getattr(b, c) for c in POSICAO)
    curva = (b.flecha, b.curva_para) if b.flecha else ()
    return curva if valores == tuple(POSICAO.values()) else valores + curva


def ao_contrario(b: BarraMetalica, outra: BarraMetalica) -> bool | None:
    """Se em planta, onde se lê o lado da seção, as duas vão em sentidos contrários; None quando não são paralelas (mais de uns 25° entre elas)."""
    p, q = ([f - i for i, f in zip(x.inicio[:2], x.fim[:2])] for x in (b, outra))
    n = math.hypot(*p) * math.hypot(*q)
    cos = (p[0] * q[0] + p[1] * q[1]) / n if n > 1e-9 else 0.0
    return None if abs(cos) < 0.9 else cos < 0


def inverter(b: BarraMetalica) -> None:
    """Troca as pontas da linha e deixa em cima o que estava em cima: a seção se reflete, e a abertura do U passa para o outro lado. Vale para a
    barra com o perfil no meio da linha, como a que a macro gera."""
    b.inicio, b.fim, b.angulo = b.fim, b.inicio, -b.angulo + 0.0
    b.articulada_inicio, b.articulada_fim, b.semirrigidas = b.articulada_fim, b.articulada_inicio, molas_viradas(b.semirrigidas)


def da_outra_ponta(b: BarraMetalica) -> BarraMetalica:
    """AS.2q: a mesma barra, com o perfil no mesmo lugar, lançada a partir da outra ponta. Só não existe na seção sem espelho (`tem_espelho`)."""
    from estructo.modelo.cargas_3d import nos_eixos_novos
    from estructo.modelo.perfis_metalicos import invertido
    n, giro = b.comprimento, giro_do_espelho(b.perfil)
    lados = {} if de_prumo(b) else {ESQUERDA: DIREITA, DIREITA: ESQUERDA}            # na de prumo o quadro da posição não muda com o sentido
    outra = replace(b, inicio=b.fim, fim=b.inicio, perfil=invertido(b.perfil), angulo=math.remainder(giro - b.angulo, 2 * math.pi) + 0.0,
                    articulada_inicio=b.articulada_fim, articulada_fim=b.articulada_inicio, semirrigidas=molas_viradas(b.semirrigidas),
                    transpasses=tuple(sorted((round(n - s, 6), depois, antes) for s, antes, depois in b.transpasses)),
                    pos_plano=lados.get(b.pos_plano, b.pos_plano), desloc_lateral=(-b.desloc_lateral if lados else b.desloc_lateral) + 0.0,
                    ponta_inicio=b.ponta_fim, ponta_fim=b.ponta_inicio, curva_para=lados.get(b.curva_para, b.curva_para))
    outra.cargas_3d = nos_eixos_novos(b.cargas_3d, *(eixos_locais(x.inicio, x.fim, x.angulo) for x in (b, outra)), n)
    return outra


def de_prumo(b: BarraMetalica) -> bool:
    return math.dist(b.inicio[:2], b.fim[:2]) < 1e-9 * b.comprimento


def _manter_lugar(b: BarraMetalica, d) -> None:
    """Acha de novo a posição da barra de prumo que girou em planta, com o perfil a `d` da linha; das equivalentes, a de menor deslocamento."""
    direita, cima, quartos = quadro_da_posicao(b.inicio, b.fim, b.angulo)
    x, y = (sum(p * q for p, q in zip(d, e)) for e in (direita, cima))
    u, v = meias_medidas(b.perfil, quartos)
    b.desloc_lateral, b.pos_plano = min(((x - s, nome) for nome, s in ((MEIO, 0.0), (DIREITA, u), (ESQUERDA, -u))), key=lambda t: round(abs(t[0]), 9))
    b.desloc_altura, b.pos_altura = min(((y - s, nome) for nome, s in ((MEIO, 0.0), (ACIMA, v), (ABAIXO, -v))), key=lambda t: round(abs(t[0]), 9))
    b.desloc_lateral, b.desloc_altura = round(b.desloc_lateral, 9) + 0.0, round(b.desloc_altura, 9) + 0.0


def _vetorial(a, b) -> Ponto3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def pavimento_da_barra(edificio, barra) -> str:
    """O pavimento a que a barra pertence nas listas e no 3D: o primeiro na altura do topo dela ou acima; mais alta que
    o edifício, o último."""
    return pavimento_da_cota(edificio, max(barra.inicio[2], barra.fim[2]))


def pavimento_da_cota(edificio, cota: float) -> str:
    topo = cota - 0.05
    ordem = sorted(edificio.pavimentos, key=lambda p: p.cota)
    return next((p.id for p in ordem if p.cota >= topo), ordem[-1].id if ordem else "")


def linhas_de_pilar(edificio) -> dict[str, str]:
    """{id: id da primeira} das barras com a função Pilar: as que seguem na mesma reta, ponta com ponta, são um pilar só."""
    barras = [b for b in edificio.barras_metalicas if b.funcao == PILAR and b.comprimento >= COMPRIMENTO_MINIMO]
    linha = {b.id: b.id for b in barras}

    def raiz(i):
        while linha[i] != i:
            i = linha[i]
        return i
    pontas = defaultdict(list)
    for b in barras:
        eixo = tuple((y - x) / b.comprimento for x, y in zip(b.inicio, b.fim))
        for p in (b.inicio, b.fim):
            perto = [outra for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1)
                     for outra in pontas.get(tuple(math.floor(c / _MESMO_PONTO) + d for c, d in zip(p, (i, j, k))), ())]
            for outra, q, dela in perto:
                if math.dist(p, q) <= _MESMO_PONTO and abs(sum(x * y for x, y in zip(eixo, dela))) > 0.9995:
                    linha[raiz(b.id)] = raiz(outra)
            pontas[tuple(math.floor(c / _MESMO_PONTO) for c in p)].append((b.id, p, eixo))
    return {i: raiz(i) for i in linha}


def proximo_nome(edificio) -> str:
    usados = {b.nome for b in edificio.barras_metalicas}
    k = 1
    while f"{PREFIXO}{k}" in usados:
        k += 1
    return f"{PREFIXO}{k}"


def massa(barra, nome: str = "") -> float:
    """kg, pela massa por metro do catálogo, com os transpasses e o que as pontas avançam ou recuam. `nome`: outro perfil no lugar do da barra."""
    from estructo.modelo.perfis_metalicos import perfil
    pecas = pecas_da_linha(barra, nome)
    return sum(perfil(n).massa * (j - i) for i, j, n in pecas) + perfil(pecas[0][2]).massa * barra.ponta_inicio + perfil(pecas[-1][2]).massa * barra.ponta_fim


def pares_em_x(edificio) -> dict[str, str]:
    """id → id da outra diagonal do X (D-3077): as duas só à tração, com o mesmo perfil, comprimentos iguais a menos de 5 % e cruzadas no meio
    (até 5 cm entre os eixos, para as cantoneiras costas com costas). A barra que cruza mais de uma fica sem par."""
    barras = [b for b in edificio.barras_metalicas if b.so_tracao and b.funcao in PASSAM]
    achados: dict[str, list[str]] = {}
    for k, p in enumerate(barras):
        for q in barras[k + 1:]:
            if p.perfil == q.perfil and abs(p.comprimento - q.comprimento) <= 0.05 * p.comprimento and _cruzam(p, q):
                achados.setdefault(p.id, []).append(q.id)
                achados.setdefault(q.id, []).append(p.id)
    return {i: js[0] for i, js in achados.items() if len(js) == 1 and len(achados[js[0]]) == 1}


def _cruzam(p, q) -> bool:
    meio = [tuple((a + b) / 2 for a, b in zip(x.inicio, x.fim)) for x in (p, q)]
    if math.dist(*meio) > 0.05 * p.comprimento:
        return False
    (ux, _a, _b), (vx, _c, _d) = eixos_locais(p.inicio, p.fim), eixos_locais(q.inicio, q.fim)
    n = _vetorial(ux, vx)
    seno = math.sqrt(sum(c * c for c in n))
    return seno > 0.17 and abs(sum((a - b) * c for a, b, c in zip(*meio, n))) / seno <= 0.05


# --- comandos: mover, girar, espelhar -------------------------------------------------------------------------------
def giro_do_espelho(perfil: str) -> float:
    """MET.34: o giro a mais que põe a seção no lugar da refletida. O U refletido é o próprio U de cabeça para baixo, e a cantoneira de abas
    iguais, ela girada de 90°. A de abas desiguais não tem par: fica com a posição das abas trocada, e a tela avisa."""
    from estructo.modelo.perfis_metalicos import catalogo
    p = catalogo().get(perfil)
    if p is None or p.forma not in ("U", "Ue", "L"):
        return 0.0
    return math.pi if p.forma != "L" else math.pi / 2 if abs(p.b - p.h) < 0.1 else 0.0


def tem_espelho(perfil: str) -> bool:
    from estructo.modelo.perfis_metalicos import catalogo
    p = catalogo().get(perfil)
    return p is None or p.forma != "L" or abs(p.b - p.h) < 0.1


def transladar(b: BarraMetalica, dx: float, dy: float, dz: float = 0.0) -> None:
    b.inicio, b.fim = (tuple(c + d for c, d in zip(p, (dx, dy, dz))) for p in (b.inicio, b.fim))


def transformar_em_planta(b: BarraMetalica, ponto, espelho: bool = False) -> None:
    """`ponto`: (x, y) → (x, y). A cota fica; no espelho a seção também se reflete, e o U e a cantoneira viram para o outro lado (MET.34)."""
    vertical = math.hypot(b.fim[0] - b.inicio[0], b.fim[1] - b.inicio[1]) < 1e-9
    antes, d, a = eixos_locais(b.inicio, b.fim, b.angulo)[1], _deslocamento_no_meio(b), arco(b)
    p0, locais = ponto((0.0, 0.0)), eixos_locais(b.inicio, b.fim, b.angulo)
    b.inicio, b.fim = ((*ponto(p[:2]), p[2]) for p in (b.inicio, b.fim))
    if espelho:
        b.angulo = math.remainder(-b.angulo + giro_do_espelho(b.perfil), 2 * math.pi) + 0.0
        b.pos_plano = {ESQUERDA: DIREITA, DIREITA: ESQUERDA}.get(b.pos_plano, b.pos_plano)
        b.desloc_lateral = -b.desloc_lateral + 0.0
        b.curva_para = {ESQUERDA: DIREITA, DIREITA: ESQUERDA}.get(b.curva_para, b.curva_para)
    if vertical:                                        # a referência da vertical é fixa: o giro leva a seção junto
        q = ponto(antes[:2])
        alvo = (q[0] - p0[0], q[1] - p0[1], 0.0)
        _x, largura, altura = eixos_locais(b.inicio, b.fim, 0.0)
        b.angulo = math.atan2(sum(a * c for a, c in zip(alvo, altura)), sum(a * c for a, c in zip(alvo, largura)))
        if espelho:                                     # a largura refletida é a contrária da que o quadro da seção pede
            b.angulo = math.remainder(b.angulo + giro_do_espelho(b.perfil) + math.pi, 2 * math.pi) + 0.0
        if any(d):
            q = ponto(d[:2])
            _manter_lugar(b, (q[0] - p0[0], q[1] - p0[1], 0.0))
        if a is not None:
            q = ponto(a.n[:2])
            direita, cima, _q = quadro_da_posicao(b.inicio, b.fim, b.angulo)
            u, v = (sum(p * w for p, w in zip((q[0] - p0[0], q[1] - p0[1], 0.0), e)) for e in (direita, cima))
            b.curva_para = (DIREITA if u > 0.0 else ESQUERDA) if abs(u) > abs(v) else ACIMA if v > 0.0 else ABAIXO
    if b.cargas_3d:                                     # MET.35
        from estructo.modelo.cargas_3d import transformar

        def levar(v):
            q = ponto(v)
            return q[0] - p0[0], q[1] - p0[1]
        transformar(b.cargas_3d, locais, eixos_locais(b.inicio, b.fim, b.angulo), levar, espelho)
