"""Barra de aço em qualquer posição (MET.20c, pedido do Eng. Rodrigo de 25/12/2026): contraventamento, terça, banzo,
montante, viga inclinada de cobertura. Sem Qt.

O pilar e a viga continuam sendo do pavimento; esta barra é do edifício e guarda as duas pontas em coordenadas do
edifício (x, y e cota). O eixo passa pelo centro da caixa do perfil, salvo o que a posição da MET.32 desloca: a linha lançada não muda, e
`eixo_montado` diz onde o perfil fica.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field

from estructo.modelo.elementos import _novo_id

Ponto3 = tuple[float, float, float]
FUNCOES = ("Barra", "Contraventamento", "Terça", "Viga de cobertura", "Banzo", "Banzo inferior", "Montante", "Diagonal", "Tirante", "Pilar",
           "Corrente", "Longarina", "Montante de fechamento", "Mão-francesa", "Longarina de escada", "Travessa de escada", "Guarda-corpo",
           "Escada marinheiro", "Escada helicoidal")
CORRENTE, LONGARINA, MONTANTE, MAO, LONGARINA_DE_ESCADA, TRAVESSA_DE_ESCADA, GUARDA_CORPO, MARINHEIRO, HELICOIDAL = FUNCOES[-9:]
DA_ESCADA = (LONGARINA_DE_ESCADA, TRAVESSA_DE_ESCADA, GUARDA_CORPO, MARINHEIRO, HELICOIDAL)          # AS.5 e AS.10
FORA_DO_PORTICO = (GUARDA_CORPO, MARINHEIRO, HELICOIDAL)  # pesam no apoio (D-3633, D-3712) ou no piso (D-3717)
FECHAMENTO = (LONGARINA, MONTANTE)
SECUNDARIAS = (CORRENTE, LONGARINA, MONTANTE, MAO)            # MET.20e: não partem o pilar em lances nem criam nó de terça na cobertura
PASSAM = ("Contraventamento", "Tirante")      # passam por outra barra sem se ligar a ela; só estas podem trabalhar só à tração
NAO_CRUZAM = (*PASSAM, *SECUNDARIAS, *DA_ESCADA)          # as que só se ligam pelas pontas
PILAR = "Pilar"                               # MET.20g: a barra de prumo que recebe o vento como o pilar do pavimento
PREFIXO = "B"
COMPRIMENTO_MINIMO = 0.05        # m
# MET.32: onde o perfil fica em relação à linha lançada, para quem olha do início para o fim; na barra de prumo, em planta, com X à direita e
# Y para cima
MEIO, ESQUERDA, DIREITA, ACIMA, ABAIXO = "Meio", "Esquerda", "Direita", "Acima", "Abaixo"
NO_PLANO, NA_ALTURA = (MEIO, ESQUERDA, DIREITA), (MEIO, ACIMA, ABAIXO)
POSICAO = {"pos_plano": MEIO, "pos_altura": MEIO, "desloc_lateral": 0.0, "desloc_altura": 0.0, "ponta_inicio": 0.0, "ponta_fim": 0.0}
DESLOCAMENTO_MAXIMO = 5.0        # m
_MESMO_PONTO = 0.02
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
    so_tracao: bool = False          # MET.21c: a diagonal que não conta à compressão; vale no par em X (`pares_em_x`)
    grupo_perfil: str = ""           # MET.21h: peças de aço com as mesmas propriedades (`modelo.grupos_de_perfis`)

    pos_plano: str = MEIO            # MET.32: de que lado da linha fica o perfil
    pos_altura: str = MEIO
    desloc_lateral: float = 0.0      # m além disso, para a direita
    desloc_altura: float = 0.0       # m, para cima
    ponta_inicio: float = 0.0        # m que o perfil passa da ponta da linha; negativo, para antes dela
    ponta_fim: float = 0.0

    @property
    def comprimento(self) -> float:
        """Da linha lançada; o do perfil é `comprimento_montado`."""
        return math.dist(self.inicio, self.fim)


def construir_barra(dados: dict, construir) -> BarraMetalica:
    dados = {**dados, **{c: tuple(dados[c]) for c in ("inicio", "fim") if isinstance(dados.get(c), list)}}
    return construir(BarraMetalica, dados, "barra")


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
    if b.funcao not in FUNCOES:
        erro("funcao", f"função desconhecida ({b.funcao}).")
    if not isinstance(b.so_tracao, bool):
        erro("so_tracao", "«só à tração» deve ser verdadeiro ou falso.")
    if not isinstance(b.angulo, (int, float)) or not math.isfinite(b.angulo):
        erro("angulo", "giro da seção inválido.")
    if b.pos_plano not in NO_PLANO or b.pos_altura not in NA_ALTURA:
        erro("posicao", "posição do perfil desconhecida.")
    medidas = (b.desloc_lateral, b.desloc_altura, b.ponta_inicio, b.ponta_fim)
    if not all(isinstance(q, (int, float)) and math.isfinite(q) and abs(q) <= DESLOCAMENTO_MAXIMO for q in medidas):
        erro("posicao", "deslocamento do perfil inválido ou maior que 5 m.")
    elif validos and b.comprimento >= COMPRIMENTO_MINIMO > comprimento_montado(b):
        erro("posicao", "as pontas recuadas deixam o perfil com menos de 5 cm.")
    if not all(isinstance(q, (int, float)) and math.isfinite(q) for q in (b.carga_permanente, b.carga_variavel)):
        erro("cargas", "carga inválida.")
    return saida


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


def deslocamento(b: BarraMetalica, t: float = 0.5) -> Ponto3:
    """O vetor da linha lançada ao eixo do perfil na fração `t` da barra, nos eixos do edifício."""
    d, c = deslocamento_na_secao(b, t)
    if not d and not c:
        return (0.0, 0.0, 0.0)
    direita, cima, _q = quadro_da_posicao(b.inicio, b.fim, b.angulo)
    return tuple(d * p + c * q for p, q in zip(direita, cima))


def fracao(b: BarraMetalica, s: float) -> float:
    """A fração do perfil, de 0 a 1, na abscissa `s` (m) da linha lançada."""
    return min(1.0, max(0.0, (s + b.ponta_inicio) / max(comprimento_montado(b), 1e-9)))


def comprimento_montado(b: BarraMetalica) -> float:
    return b.comprimento + b.ponta_inicio + b.ponta_fim


def eixo_montado(b: BarraMetalica) -> tuple[Ponto3, Ponto3]:
    """As duas pontas do perfil: a linha lançada com o deslocamento da posição e o que as pontas avançam ou recuam."""
    return _levar(b, b.inicio, b.fim, 1.0)


def linha_de(b: BarraMetalica, inicio, fim) -> tuple[Ponto3, Ponto3]:
    """O contrário de `eixo_montado`: a linha da barra `b` quando o perfil dela está de `inicio` a `fim`."""
    from dataclasses import replace
    return _levar(replace(b, inicio=tuple(inicio), fim=tuple(fim)), inicio, fim, -1.0)


def _levar(b: BarraMetalica, inicio, fim, sinal: float) -> tuple[Ponto3, Ponto3]:
    d, e1 = deslocamento(b, 0.0), deslocamento(b, 1.0)
    if not any(d) and not any(e1) and not b.ponta_inicio and not b.ponta_fim:
        return tuple(inicio), tuple(fim)
    n = math.dist(inicio, fim)
    x = [(q - p) / n for p, q in zip(inicio, fim)] if n > 0.0 else [0.0] * 3
    return (tuple(p + sinal * (e - b.ponta_inicio * c) for p, e, c in zip(inicio, d, x)),
            tuple(p + sinal * (e + b.ponta_fim * c) for p, e, c in zip(fim, e1, x)))


def posicao_de(b: BarraMetalica) -> tuple:
    """Os campos da posição, vazio na barra com o perfil no meio da linha: a assinatura dela fica a de antes da MET.32."""
    valores = tuple(getattr(b, c) for c in POSICAO)
    return () if valores == tuple(POSICAO.values()) else valores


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
    b.articulada_inicio, b.articulada_fim = b.articulada_fim, b.articulada_inicio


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


def massa(barra) -> float:
    """kg, pela massa por metro do catálogo e pelo comprimento do perfil, com o que as pontas avançam ou recuam."""
    from estructo.modelo.perfis_metalicos import perfil
    return perfil(barra.perfil).massa * comprimento_montado(barra)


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
def transladar(b: BarraMetalica, dx: float, dy: float, dz: float = 0.0) -> None:
    b.inicio, b.fim = (tuple(c + d for c, d in zip(p, (dx, dy, dz))) for p in (b.inicio, b.fim))


def transformar_em_planta(b: BarraMetalica, ponto, espelho: bool = False) -> None:
    """`ponto`: (x, y) → (x, y). A cota fica; no espelho a seção também se reflete, e o U e a cantoneira viram para o outro lado (D-4241)."""
    vertical = math.hypot(b.fim[0] - b.inicio[0], b.fim[1] - b.inicio[1]) < 1e-9
    antes, d = eixos_locais(b.inicio, b.fim, b.angulo)[1], deslocamento(b)
    p0 = ponto((0.0, 0.0))
    q = ponto(d[:2])
    d = (q[0] - p0[0], q[1] - p0[1], d[2])
    b.inicio, b.fim = ((*ponto(p[:2]), p[2]) for p in (b.inicio, b.fim))
    if espelho:
        giro = _giro_do_espelho(b, vertical)
        if giro is None:
            b.inicio, b.fim = b.fim, b.inicio
            b.articulada_inicio, b.articulada_fim = b.articulada_fim, b.articulada_inicio
            b.ponta_inicio, b.ponta_fim = b.ponta_fim, b.ponta_inicio
        else:
            b.angulo = giro - b.angulo
        b.pos_plano = {ESQUERDA: DIREITA, DIREITA: ESQUERDA}.get(b.pos_plano, b.pos_plano)
        b.desloc_lateral = -b.desloc_lateral + 0.0
    if vertical:                                        # a referência da vertical é fixa: o giro leva a seção junto
        q = ponto(antes[:2])
        alvo = (q[0] - p0[0], q[1] - p0[1], 0.0)
        _x, largura, altura = eixos_locais(b.inicio, b.fim, 0.0)
        b.angulo = math.atan2(sum(a * c for a, c in zip(alvo, altura)), sum(a * c for a, c in zip(alvo, largura)))
        b.angulo += giro if espelho else 0.0
    b.angulo = math.remainder(b.angulo, 2 * math.pi)
    if math.dist(deslocamento(b), d) > 1e-9:
        _manter_lugar(b, d)


def _giro_do_espelho(b: BarraMetalica, vertical: bool) -> float | None:
    """O giro (rad) a somar para a barra espelhada ter a seção refletida; zero na simétrica e None quando é a troca das pontas que a reflete.

    O reflexo troca os lados da seção e deixa em cima o que estava em cima: na barra vista da outra ponta é o que acontece, e as medidas das
    ligações, contadas de cima, continuam valendo. A vertical não troca o pé pelo topo, nem a longarina da escada, que a macro lê do pé."""
    from estructo.modelo.perfis_metalicos import catalogo
    p = catalogo().get(b.perfil)
    forma = p.forma if p is not None else ""
    if vertical:
        return {"2L": math.pi, "L": -math.pi / 2}.get(forma, 0.0)
    if forma in ("U", "Ue", "L"):
        return {"L": math.pi / 2}.get(forma, math.pi) if b.funcao == "Longarina de escada" else None
    return 0.0
