"""Cargas lançadas nas barras e em planos da estrutura metálica (MET.35, pedido do Eng. Rodrigo de 26/12/2026: cargas em nó, barra e plano como
no CYPE 3D). Sem Qt.

A carga na barra fica na própria peça (`cargas_3d` da barra, da viga e do pilar), medida em metros a partir do começo dela: o primeiro ponto da
barra e da viga e a base do pilar. A carga em plano é do edifício (`cargas_de_plano`): um polígono no espaço e a carga por m², que a análise
reparte pelas peças do plano (`analitico.cargas_em_planos`). As cargas dos nós ficam em `nos_metalicos`.

Sinais: a vertical é positiva para baixo, como na carga do nó (D-3182); X e Y, no sentido dos eixos do edifício. Na peça, a altura da seção é
positiva para baixo e o eixo, do começo para o fim.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field, replace

from estructo.modelo.barras_metalicas import _vetorial, eixos_locais
from estructo.modelo.elementos import NATUREZAS_CARGA, _novo_id

Ponto3 = tuple[float, float, float]
UNIFORME, FAIXA, TRIANGULAR, TRAPEZOIDAL, CONCENTRADA, MOMENTO = TIPOS = (
    "Uniforme", "Em faixa", "Triangular", "Trapezoidal", "Concentrada", "Momento")
PONTUAIS = (CONCENTRADA, MOMENTO)
VERTICAL, X, Y = GLOBAIS = ("Vertical (Z)", "Horizontal X", "Horizontal Y")
NO_EIXO, NA_LARGURA, NA_ALTURA = LOCAIS = ("No eixo da peça", "Na largura da seção", "Na altura da seção")
DIRECOES = (*GLOBAIS, *LOCAIS)
NORMAL = "Perpendicular ao plano"
DIRECOES_DO_PLANO = (VERTICAL, NORMAL, X, Y)
PREFIXO = "CP"
PLANO = 0.02                     # m: até isto os pontos ainda são de um plano só
AUTOMATICA = -1                  # repartição para o lado mais curto entre as peças


@dataclass
class CargaNaBarra:
    tipo: str = UNIFORME
    valor: float = 0.0               # kN/m; kN na concentrada; kN·m no momento
    valor_fim: float = 0.0           # da trapezoidal, no fim do trecho
    inicio: float = 0.0              # m desde o começo da peça: o ponto da carga ou o começo do trecho
    fim: float | None = None         # None: até o fim da peça
    pico: float | None = None        # da triangular; None: no meio do trecho
    direcao: str = VERTICAL          # no momento, o eixo em volta do qual ele gira
    giro: float = 0.0                # rad: de X e Y em planta, quando a peça gira com a carga
    projetada: bool = False          # por metro do comprimento projetado, como a neve; só com direção global
    natureza: str = NATUREZAS_CARGA[0]
    caso: str = ""                   # id do caso do usuário; vazio: o padrão da natureza (D-460)

    @property
    def nula(self) -> bool:
        return not (self.valor or self.tipo == TRAPEZOIDAL and self.valor_fim)


@dataclass
class CargaDePlano:
    nome: str = "CP1"
    id: str = field(default_factory=_novo_id)
    pontos: list[Ponto3] = field(default_factory=list)
    valor: float = 0.0               # kN/m²
    direcao: str = VERTICAL
    giro: float = 0.0
    projetada: bool = False          # por m² da projeção perpendicular à direção
    reparticao: int = AUTOMATICA     # ou o lado (0 = do 1º ao 2º ponto) a que as faixas ficam paralelas
    recebem: str = ""                # função das barras que recebem ("Terça"…), "Viga" ou "Pilar"; vazio: todas as do plano
    nao_recebem: list[str] = field(default_factory=list)        # MET.35c, D-4310: ids das peças do plano tiradas da carga à mão
    recebem_tambem: list[str] = field(default_factory=list)     # e das que a função deixaria de fora
    natureza: str = NATUREZAS_CARGA[0]
    caso: str = ""
    revisao: int = 0

    @property
    def nula(self) -> bool:
        return not self.valor


# --- geometria ------------------------------------------------------------------------------------------------------
def _escalar(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def horizontal(direcao: str, giro: float) -> Ponto3:
    c, s = math.cos(giro), math.sin(giro)
    return (c, s, 0.0) if direcao == X else (-s, c, 0.0)


def vetor(carga: CargaNaBarra, eixos) -> Ponto3:
    """O unitário da carga positiva nos eixos do edifício (Z para cima); no momento, o eixo dele pela regra da mão direita."""
    if carga.direcao == VERTICAL:
        return (0.0, 0.0, 1.0 if carga.tipo == MOMENTO else -1.0)
    if carga.direcao in (X, Y):
        return horizontal(carga.direcao, carga.giro)
    e = eixos[LOCAIS.index(carga.direcao)]
    return tuple(-c for c in e) if carga.direcao == NA_ALTURA and carga.tipo != MOMENTO else tuple(e)


def fator_projetado(carga: CargaNaBarra, eixo) -> float:
    """O comprimento projetado, perpendicular à carga, por metro de peça."""
    if not carga.projetada or carga.direcao not in GLOBAIS or carga.tipo in PONTUAIS:
        return 1.0
    return math.sqrt(max(0.0, 1.0 - _escalar(vetor(carga, ()), eixo) ** 2))


def trechos(carga: CargaNaBarra, comprimento: float) -> list[tuple[float, float, float, float]]:
    """[(s0, w0, s1, w1)]: os trechos em que a carga distribuída varia em linha reta, dentro da peça."""
    if carga.tipo in PONTUAIS:
        return []
    if carga.tipo == UNIFORME:
        return [(0.0, carga.valor, comprimento, carga.valor)]
    a, b = carga.inicio, comprimento if carga.fim is None else carga.fim
    if carga.tipo == TRIANGULAR:
        p = (a + b) / 2 if carga.pico is None else carga.pico
        partes = [(a, 0.0, p, carga.valor), (p, carga.valor, b, 0.0)]
    else:
        partes = [(a, carga.valor, b, carga.valor if carga.tipo == FAIXA else carga.valor_fim)]
    return [q for q in (_recortado(p, 0.0, comprimento) for p in partes) if q is not None]


def _recortado(trecho, a: float, b: float):
    s0, w0, s1, w1 = trecho
    t0, t1 = max(s0, a), min(s1, b)
    if t1 - t0 < 1e-9:
        return None

    def w(s):
        return w0 + (w1 - w0) * (s - s0) / (s1 - s0)
    return t0, w(t0), t1, w(t1)


def total(carga: CargaNaBarra, comprimento: float, eixo) -> float:
    """kN na direção da carga; 0 no momento."""
    if carga.tipo == MOMENTO:
        return 0.0
    if carga.tipo == CONCENTRADA:
        return carga.valor if 0.0 <= carga.inicio <= comprimento + PLANO else 0.0
    return fator_projetado(carga, eixo) * sum((w0 + w1) / 2 * (s1 - s0) for s0, w0, s1, w1 in trechos(carga, comprimento))


def fora_da_peca(carga: CargaNaBarra, comprimento: float) -> bool:
    fins = [] if carga.tipo == UNIFORME else [carga.inicio] if carga.tipo in PONTUAIS else [carga.inicio, *([carga.fim] if carga.fim is not None else [])]
    return any(s > comprimento + PLANO for s in fins)


def normal(pontos) -> Ponto3:
    """A do polígono, pela ordem dos pontos (fórmula de Newell)."""
    n = [0.0, 0.0, 0.0]
    for p, q in zip(pontos, [*pontos[1:], pontos[0]]):
        for k in range(3):
            i, j = (k + 1) % 3, (k + 2) % 3
            n[k] += (p[i] - q[i]) * (p[j] + q[j])
    m = math.sqrt(_escalar(n, n))
    return tuple(c / m for c in n) if m > 1e-9 else (0.0, 0.0, 0.0)


def area(pontos) -> float:
    o = pontos[0]
    soma = [0.0, 0.0, 0.0]
    for p, q in zip(pontos[1:], pontos[2:]):
        soma = [a + b for a, b in zip(soma, _vetorial([x - y for x, y in zip(p, o)], [x - y for x, y in zip(q, o)]))]
    return math.sqrt(_escalar(soma, soma)) / 2


def vetor_do_plano(carga: CargaDePlano) -> Ponto3:
    if carga.direcao == NORMAL:
        return normal(carga.pontos)
    return (0.0, 0.0, -1.0) if carga.direcao == VERTICAL else horizontal(carga.direcao, carga.giro)


def fator_do_plano(carga: CargaDePlano) -> float:
    return abs(_escalar(vetor_do_plano(carga), normal(carga.pontos))) if carga.projetada and carga.direcao != NORMAL else 1.0


def orientado(pontos) -> list[Ponto3]:
    """Na ordem em que a carga perpendicular positiva desce. Na parede, vale a ordem dada."""
    pontos = [tuple(float(c) for c in p) for p in pontos]
    return pontos[::-1] if normal(pontos)[2] > 1e-6 else pontos


def desvio_do_plano(pontos) -> float:
    n = normal(pontos)
    return max(abs(_escalar([a - b for a, b in zip(p, pontos[0])], n)) for p in pontos)


# --- arquivo e validação --------------------------------------------------------------------------------------------
def com_cargas(dados: dict, construir) -> dict:
    """As cargas da peça lidas do arquivo, de dicionário para `CargaNaBarra`."""
    if not isinstance(dados, dict) or not isinstance(dados.get("cargas_3d"), list):
        return dados
    return {**dados, "cargas_3d": [construir(CargaNaBarra, c, "cargas_3d") if isinstance(c, dict) else c for c in dados["cargas_3d"]]}


def construir_carga_de_plano(dados: dict, construir) -> CargaDePlano:
    if isinstance(dados, dict) and isinstance(dados.get("pontos"), list):
        dados = {**dados, "pontos": [tuple(p) if isinstance(p, list) else p for p in dados["pontos"]]}
    return construir(CargaDePlano, dados, "carga de plano")


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def defeito(c) -> str:
    """O que há de errado numa carga de barra, para a janela e a validação; vazio quando está certa."""
    if not isinstance(c, CargaNaBarra) or c.tipo not in TIPOS or c.direcao not in DIRECOES or c.natureza not in NATUREZAS_CARGA:
        return "carga inválida"
    if not all(_numero(v) for v in (c.valor, c.valor_fim, c.inicio, c.giro)) or not all(v is None or _numero(v) for v in (c.fim, c.pico)):
        return "carga com número inválido"
    if c.tipo != UNIFORME and c.inicio < 0.0:
        return "a posição da carga é medida do começo da peça e não pode ser negativa"
    if c.tipo in (FAIXA, TRIANGULAR, TRAPEZOIDAL) and c.fim is not None and c.fim - c.inicio < 1e-3:
        return "o fim do trecho da carga precisa vir depois do começo"
    if c.tipo == TRIANGULAR and c.pico is not None and not (c.inicio - 1e-9 <= c.pico and (c.fim is None or c.pico <= c.fim + 1e-9)):
        return "o pico da carga triangular precisa ficar dentro do trecho"
    return ""


def problemas_da_peca(peca, base: str, chave: str, comprimento: float | None = None) -> list:
    from estructo.modelo import AVISO, ERRO, Problema
    saida, cargas = [], getattr(peca, "cargas_3d", [])
    if not isinstance(cargas, list):
        return [Problema(ERRO, f"{base}.cargas_3d", f"{peca.nome}: cargas inválidas.", chave=f"{chave}:cargas_3d:{peca.id}")]
    for k, c in enumerate(cargas):
        texto = defeito(c)
        if texto:
            saida.append(Problema(ERRO, f"{base}.cargas_3d[{k}]", f"{peca.nome}: {texto}.", chave=f"{chave}:cargas_3d:{peca.id}"))
        elif comprimento is not None and fora_da_peca(c, comprimento):
            saida.append(Problema(AVISO, f"{base}.cargas_3d[{k}]", f"{peca.nome}: parte da carga fica além do fim da peça e não entra na conta.",
                                  chave=f"{chave}:cargas_3d_fora:{peca.id}"))
    return saida


def validar_carga_de_plano(c: CargaDePlano, base: str) -> list:
    from estructo.modelo import ERRO, Problema
    nome = c.nome if isinstance(c.nome, str) and c.nome.strip() else "Carga em plano"
    texto = defeito_do_plano(c)
    return [Problema(ERRO, base, f"{nome}: {texto}.", chave=f"carga_de_plano:{c.id}")] if texto else []


def defeito_do_plano(c: CargaDePlano) -> str:
    if not isinstance(c.nome, str) or not c.nome.strip():
        return "carga sem nome"
    if not isinstance(c.pontos, list) or len(c.pontos) < 3 or not all(isinstance(p, tuple) and len(p) == 3 and all(map(_numero, p)) for p in c.pontos):
        return "o plano da carga precisa de três pontos ou mais"
    if not _numero(c.valor) or not _numero(c.giro) or c.direcao not in DIRECOES_DO_PLANO or c.natureza not in NATUREZAS_CARGA:
        return "carga inválida"
    if not all(isinstance(x, list) and all(isinstance(i, str) for i in x) for x in (c.nao_recebem, c.recebem_tambem)):
        return "lista de peças inválida"
    if area(c.pontos) < 1e-3:
        return "os pontos da carga estão em linha"
    if desvio_do_plano(c.pontos) > PLANO:
        return "os pontos da carga não estão num plano só"
    if not isinstance(c.reparticao, int) or not AUTOMATICA <= c.reparticao < len(c.pontos):
        return "lado da repartição desconhecido"
    from shapely.geometry import Polygon
    u, v = no_plano(c.pontos)
    if not Polygon([(_escalar(p, u), _escalar(p, v)) for p in c.pontos]).is_valid:
        return "o contorno da carga cruza ele mesmo"
    return ""


def no_plano(pontos) -> tuple[Ponto3, Ponto3]:
    """Dois eixos perpendiculares no plano; o primeiro, ao longo do 1º lado."""
    d = [b - a for a, b in zip(pontos[0], pontos[1])]
    m = math.sqrt(_escalar(d, d)) or 1.0
    u = tuple(c / m for c in d)
    return u, _vetorial(normal(pontos), u)


# --- mover, girar, espelhar -----------------------------------------------------------------------------------------
def _levar(direcao: str, giro: float, levar, sinal_axial: float) -> tuple[str, float, float]:
    """(direção, giro, sinal) da carga horizontal depois da transformação da planta; `levar`: vetor horizontal → vetor."""
    d = levar(horizontal(direcao, giro)[:2])
    d = d[0] * sinal_axial, d[1] * sinal_axial
    for nova, eixo in ((X, (1.0, 0.0)), (Y, (0.0, 1.0))):
        if abs(abs(_escalar(d, eixo)) - 1.0) < 1e-9:
            return nova, 0.0, math.copysign(1.0, _escalar(d, eixo))
    return X, math.atan2(d[1], d[0]), 1.0


def transformar(cargas: list, antes, depois, levar, espelho: bool, inverter: float | None = None) -> None:
    """As cargas da peça que girou ou se espelhou em planta. `antes` e `depois`: os eixos locais; `levar`: (x, y) → (x, y) dos vetores;
    `inverter`: o comprimento, quando a peça passou a começar na outra ponta."""
    for c in cargas:
        axial = -1.0 if espelho and c.tipo == MOMENTO else 1.0
        sinal = 1.0
        if c.direcao in (X, Y):
            c.direcao, c.giro, sinal = _levar(c.direcao, c.giro, levar, axial)
        elif c.direcao == VERTICAL:
            sinal = axial
        else:
            v = vetor(c, antes)
            sinal = math.copysign(1.0, axial * _escalar((*levar(v[:2]), v[2]), vetor(c, depois)))
        c.valor, c.valor_fim = sinal * c.valor, sinal * c.valor_fim
        if inverter is not None:
            _inverter(c, inverter)


def transformar_no_espaco(cargas: list, antes, depois, vetor_em, espelho: bool) -> None:
    """Como `transformar`, na barra levada por uma isometria qualquer (`vetor_em`: vetor → vetor). Fora da planta, a carga nos eixos do edifício fica
    como está, como a do nó, e a dos eixos da barra vai com ela."""
    if vetor_em((0.0, 0.0, 1.0))[2] > 1.0 - 1e-9:
        transformar(cargas, antes, depois, lambda v: vetor_em((*v, 0.0))[:2], espelho)
        return
    for c in cargas:
        if c.direcao in LOCAIS:
            axial = -1.0 if espelho and c.tipo == MOMENTO else 1.0
            sinal = math.copysign(1.0, axial * _escalar(vetor_em(vetor(c, antes)), vetor(c, depois)))
            c.valor, c.valor_fim = sinal * c.valor, sinal * c.valor_fim


def _inverter(c: CargaNaBarra, comprimento: float) -> None:
    if c.tipo == UNIFORME:
        return
    if c.tipo in PONTUAIS:
        c.inicio = comprimento - c.inicio
        return
    fim = comprimento if c.fim is None else c.fim
    c.inicio, c.fim = max(0.0, comprimento - fim), None if c.inicio < 1e-9 else comprimento - c.inicio
    c.pico = None if c.pico is None else comprimento - c.pico
    if c.tipo == TRAPEZOIDAL:
        c.valor, c.valor_fim = c.valor_fim, c.valor


def eixos_da_peca(peca):
    """Os eixos locais da viga ou do pilar com carga; None quando não há o que transformar (a barra cuida das dela)."""
    if not getattr(peca, "cargas_3d", None) or hasattr(peca, "funcao"):
        return None
    if hasattr(peca, "lances"):
        return eixos_locais((0.0, 0.0, 0.0), (0.0, 0.0, 1.0), peca.angulo)
    return eixos_locais((*peca.pontos[0], 0.0), (*peca.pontos[1], 0.0)) if len(peca.pontos) > 1 else None


def girar_com_a_peca(peca, antes, levar, espelho: bool = False) -> None:
    """Depois de girar ou espelhar a viga ou o pilar; a viga espelhada passa a começar na outra ponta."""
    if antes is None:
        return
    comprimento = None if hasattr(peca, "lances") or not espelho else sum(math.dist(p, q) for p, q in zip(peca.pontos, peca.pontos[1:]))
    transformar(peca.cargas_3d, antes, eixos_da_peca(peca), levar, espelho, comprimento)


def dividir(cargas: list, posicao: float, comprimento: float) -> tuple[list, list]:
    """As cargas das duas partes da peça cortada em `posicao`."""
    antes, depois = [], []
    for c in cargas:
        if c.tipo in PONTUAIS:
            (antes if c.inicio <= posicao else depois).append(replace(c, inicio=c.inicio if c.inicio <= posicao else c.inicio - posicao))
        elif c.tipo == UNIFORME:
            antes.append(replace(c))
            depois.append(replace(c))
        else:
            for t in trechos(c, comprimento):
                for lista, a, b in ((antes, 0.0, posicao), (depois, posicao, comprimento)):
                    r = _recortado(t, a, b)
                    if r is not None:
                        lista.append(replace(c, tipo=TRAPEZOIDAL, inicio=r[0] - a, valor=r[1], fim=r[2] - a, valor_fim=r[3], pico=None))
    return antes, depois


def recortar(cargas: list, a: float, b: float, comprimento: float) -> list:
    """As cargas do pedaço entre `a` e `b` da peça, medidas do começo dele; `a` negativo ou `b` além do fim: a peça que se estendeu, com cada carga no
    lugar em que estava."""
    saida = []
    for c in cargas:
        if c.tipo == UNIFORME:
            saida.append(replace(c))
        elif c.tipo in PONTUAIS:
            if (a <= 0.0 or c.inicio > a) and (b >= comprimento or c.inicio <= b):
                saida.append(replace(c, inicio=c.inicio - a))
        elif c.inicio >= a - 1e-9 and (b >= comprimento or c.fim is not None and c.fim <= b + 1e-9):
            saida.append(replace(c, inicio=max(0.0, c.inicio - a), fim=None if c.fim is None else c.fim - a, pico=None if c.pico is None else c.pico - a))
        else:
            for t in trechos(c, comprimento):
                if (r := _recortado(t, a, b)) is not None:
                    saida.append(replace(c, tipo=TRAPEZOIDAL, inicio=r[0] - a, valor=r[1], fim=r[2] - a, valor_fim=r[3], pico=None))
    return saida


def da_barra_no_lugar(velha, nova) -> list:
    """As cargas da barra `velha` na `nova`, que a macro refez no lugar dela: com a barra partida, cada pedaço fica com as que estão nele."""
    n = velha.comprimento
    if velha.cargas_3d and n > PLANO and not getattr(velha, "flecha", 0.0):
        u = [(q - p) / n for p, q in zip(velha.inicio, velha.fim)]
        a, b = (_escalar([x - o for x, o in zip(p, velha.inicio)], u) for p in (nova.inicio, nova.fim))
        na_reta = all(math.dist(p, [o + s * e for o, e in zip(velha.inicio, u)]) <= PLANO for p, s in ((nova.inicio, a), (nova.fim, b)))
        if na_reta and -PLANO <= a < b <= n + PLANO and b - a < n - PLANO:
            return recortar(velha.cargas_3d, a, b, n)
    return copy.deepcopy(velha.cargas_3d)


def unir(primeira: list, comprimento: float, segunda: list, da_segunda: float) -> list:
    """As cargas da peça feita de duas; a uniforme só continua uniforme quando está nas duas."""
    iguais = [c for c in primeira if c.tipo == UNIFORME and c in segunda]
    saida = [replace(c) for c in iguais]
    for cargas, passo, n in ((primeira, 0.0, comprimento), (segunda, comprimento, da_segunda)):
        for c in cargas:
            if c in iguais:
                continue
            if c.tipo == UNIFORME:
                c = replace(c, tipo=FAIXA, inicio=0.0, fim=n)
            saida.append(replace(c, inicio=c.inicio + passo, fim=c.fim if c.tipo in PONTUAIS else (n if c.fim is None else c.fim) + passo,
                                 pico=None if c.pico is None else c.pico + passo))
    return saida


def invertidas(cargas: list, comprimento: float) -> list:
    """As mesmas cargas medidas da outra ponta: a direção do eixo troca de sentido e a da largura também."""
    saida = copy.deepcopy(cargas)
    for c in saida:
        if c.direcao in (NO_EIXO, NA_LARGURA):
            c.valor, c.valor_fim = -c.valor, -c.valor_fim
        _inverter(c, comprimento)
    return saida


def nos_eixos_novos(cargas: list, antes, depois, comprimento: float | None) -> list:
    """AS.2q: as mesmas cargas, no mesmo lugar e no mesmo sentido, com os eixos locais da barra de `antes` para `depois`; `comprimento`: o da barra que
    passou a começar na outra ponta, None na que começa na mesma. O U que troca de ponta fica de cabeça para baixo e a cantoneira gira 90°: a carga da largura pode passar a ser a da altura."""
    saida = copy.deepcopy(cargas)
    for c in saida:
        if c.direcao in LOCAIS:
            v = vetor(c, antes)
            no_eixo = {d: _escalar(v, vetor(replace(c, direcao=d), depois)) for d in LOCAIS}
            c.direcao = max(LOCAIS, key=lambda d: round(abs(no_eixo[d]), 6))
            sinal = math.copysign(1.0, no_eixo[c.direcao])
            c.valor, c.valor_fim = sinal * c.valor, sinal * c.valor_fim
        if comprimento is not None:
            _inverter(c, comprimento)
    return saida


def transladar(c: CargaDePlano, dx: float, dy: float, dz: float = 0.0) -> None:
    c.pontos = [(p[0] + dx, p[1] + dy, p[2] + dz) for p in c.pontos]


def transformar_em_planta(c: CargaDePlano, ponto) -> None:
    o = ponto((0.0, 0.0))

    def levar(v):
        q = ponto(v)
        return q[0] - o[0], q[1] - o[1]
    ux, uy = levar((1.0, 0.0)), levar((0.0, 1.0))
    c.pontos = [(*ponto(p[:2]), p[2]) for p in c.pontos]
    if ux[0] * uy[1] - ux[1] * uy[0] < 0:                # o espelho inverte a ordem; a normal tem de ir com o plano
        n = len(c.pontos)
        c.pontos = c.pontos[::-1]
        c.reparticao = c.reparticao if c.reparticao == AUTOMATICA else (n - 2 - c.reparticao) % n
    if c.direcao in (X, Y):
        c.direcao, c.giro, sinal = _levar(c.direcao, c.giro, levar, 1.0)
        c.valor *= sinal


# --- as peças -------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Trecho:
    """Uma reta do caminho da peça, com a distância das pontas até o começo dela."""
    a: Ponto3
    b: Ponto3
    s0: float
    s1: float
    perfil: str = ""                 # o do lance, no pilar; vazio na peça de concreto

    @property
    def eixo(self) -> Ponto3:
        n = self.s1 - self.s0
        return tuple((q - p) / n for p, q in zip(self.a, self.b))

    def em(self, s: float) -> Ponto3:
        t = (s - self.s0) / (self.s1 - self.s0)
        return tuple(p + (q - p) * t for p, q in zip(self.a, self.b))


@dataclass(frozen=True)
class Caminho:
    """O eixo de uma peça numa ocorrência do pavimento, do começo ao fim."""
    id: str
    tipo: str                        # "Pilar", "Viga" ou "Barra"
    nome: str
    trechos: tuple[Trecho, ...]
    ocorrencia: int = 0              # do pavimento-tipo; 0 no pilar e na barra
    angulo: float = 0.0
    funcao: str = ""                 # da barra
    pavimento_id: str = ""

    @property
    def comprimento(self) -> float:
        return self.trechos[-1].s1

    def eixos(self, k: int = 0):
        t = self.trechos[k]
        return eixos_locais(t.a, t.b, self.angulo)

    def em(self, s: float) -> Ponto3:
        return next((t for t in self.trechos if s <= t.s1 + 1e-9), self.trechos[-1]).em(s)


def caminhos(edificio, pecas=None) -> list[Caminho]:
    """`pecas`: as de `aplicacoes.vista_de_trabalho.pecas`, quando já estão à mão."""
    if pecas is None:
        from estructo.aplicacoes.vista_de_trabalho import pecas as ler
        pecas = ler(edificio)
    grupos: dict[tuple, list] = {}
    for x in pecas:
        if x.tipo in ("Pilar", "Viga", "Barra"):
            grupos.setdefault((x.id, x.ocorrencia), []).append(x)
    barras = {b.id: b for b in edificio.barras_metalicas}
    angulos = {p.id: p.angulo for p in edificio.pilares}
    saida = []
    for (ident, ocorrencia), partes in grupos.items():
        um, s, ts = partes[0], 0.0, []
        if um.tipo == "Pilar":
            partes = sorted(partes, key=lambda x: x.a[2])
        for x in partes:
            corda = sum(math.dist(p, q) for p, q in zip(x.linha, x.linha[1:]))
            for p, q in zip(x.linha, x.linha[1:]):
                n = math.dist(p, q) * x.comprimento / corda if corda > 1e-6 else 0.0         # no arco (AS.4c), a distância é a dele
                if n > 1e-6:
                    ts.append(Trecho(p, q, s, s + n, barras[ident].perfil if ident in barras else x.perfil))
                    s += n
        if ts:
            b = barras.get(ident)
            saida.append(Caminho(ident, um.tipo, um.nome, tuple(ts), ocorrencia, b.angulo if b is not None else angulos.get(ident, 0.0),
                                 b.funcao if b is not None else "", um.pavimento_id))
    return saida


def objetos(edificio) -> dict:
    """id → peça que guarda cargas."""
    return {x.id: x for x in (*edificio.barras_metalicas, *edificio.pilares, *(v for p in edificio.pavimentos for v in p.vigas))}


def com_carga(edificio) -> list:
    return [x for x in objetos(edificio).values() if x.cargas_3d]


# --- comandos -------------------------------------------------------------------------------------------------------
def nos_nos(edificio, pontos, carga):
    """A carga a mais em cada nó de `pontos`; o vínculo e as outras cargas ficam."""
    from estructo.modelo import comandos as cm
    from estructo.modelo import nos_metalicos as nm
    if carga.nula:
        raise cm.ComandoRecusado("digite o valor da carga")
    vistos, difs = nm.nos(edificio), []
    for p in pontos:
        v = nm.no_em(edificio, p, vistos)
        guardado = v.guardado if v is not None and v.guardado is not None else nm.NoMetalico()
        if carga not in guardado.cargas:
            difs.append(nm.definir(edificio, [p], guardado.vinculo, guardado.restricoes, [*guardado.cargas, carga]))
    if not difs:
        raise cm.ComandoRecusado("o nó já tem esta carga")
    return cm.Diferenca(f"Lançar carga em {len(difs)} nó(s)", edificio.id, criados=tuple(x for d in difs for x in d.criados),
                        alterados=tuple(x for d in difs for x in d.alterados))


def definir(edificio, ids, cargas):
    """As cargas das peças `ids`, no lugar das que elas tinham."""
    return _nas_pecas(edificio, ids, lambda x: list(cargas), "Cargas de {n} peça(s)")


def acrescentar(edificio, ids, cargas):
    """As cargas a mais em cada peça; a que a peça já tem igual não entra de novo."""
    from estructo.modelo import comandos as cm
    pecas = objetos(edificio)
    if all(c.nula for c in cargas):
        raise cm.ComandoRecusado("digite o valor da carga")
    if ids and all(i in pecas and all(c in pecas[i].cargas_3d for c in cargas) for i in ids):
        raise cm.ComandoRecusado("a peça já tem esta carga")
    return _nas_pecas(edificio, ids, lambda x: [*x.cargas_3d, *(c for c in cargas if c not in x.cargas_3d)], "Lançar carga em {n} peça(s)")


def _nas_pecas(edificio, ids, novas, descricao: str):
    from estructo.modelo import comandos as cm
    from estructo.modelo.perfis_metalicos import flexivel, o_flexivel
    pecas, alterados, ids = objetos(edificio), [], list(dict.fromkeys(ids))
    if not ids:
        raise cm.ComandoRecusado("escolha as peças que recebem a carga")
    for ident in ids:
        if ident not in pecas:
            raise cm.ComandoRecusado("a carga vai só em pilar, viga ou barra")
        cargas = [c for c in novas(pecas[ident]) if not c.nula]
        texto = next(filter(None, map(defeito, cargas)), "")
        if texto:
            raise cm.ComandoRecusado(texto)
        if cargas and flexivel(getattr(pecas[ident], "perfil", "")):          # MET.39
            raise cm.ComandoRecusado(f"{pecas[ident].nome}: {o_flexivel(pecas[ident].perfil)} não recebe carga no vão, porque não resiste à flexão")
        if cargas != pecas[ident].cargas_3d:
            alterados += cm.alterar(edificio, ident, cargas_3d=copy.deepcopy(cargas)).alterados
    if not alterados:
        raise cm.ComandoRecusado("nada muda nas cargas das peças escolhidas")
    return cm.Diferenca(descricao.format(n=len(alterados)), edificio.id, alterados=tuple(alterados))


def lancar_no_plano(edificio, pontos, **campos):
    """A carga num polígono do espaço, com a perpendicular positiva para baixo."""
    from estructo.modelo import comandos as cm
    c = CargaDePlano(proximo_nome(edificio), pontos=orientado(pontos), **campos)
    texto = defeito_do_plano(c) or ("digite o valor da carga" if c.nula else "")
    if texto:
        raise cm.ComandoRecusado(texto)
    return cm.criar(edificio, c)


def alterar_plano(edificio, ident: str, **campos):
    from estructo.modelo import comandos as cm
    atual = next((c for c in edificio.cargas_de_plano if c.id == ident), None)
    if atual is None:
        raise cm.ComandoRecusado("a carga não existe mais")
    texto = defeito_do_plano(replace(atual, **campos))
    if texto:
        raise cm.ComandoRecusado(texto)
    return cm.alterar(edificio, ident, **campos)


def trocar_quem_recebe(edificio, ident: str, ids, **campos):
    """D-4310: tira da carga em plano as peças `ids` que a recebem; se nenhuma delas recebe, passam todas a receber. `campos`: o que mais muda nela."""
    from estructo.analitico.cargas_em_planos import no_painel
    from estructo.modelo import comandos as cm
    atual = next((c for c in edificio.cargas_de_plano if c.id == ident), None)
    if atual is None:
        raise cm.ComandoRecusado("a carga não existe mais")
    nova = replace(atual, **campos)
    if defeito_do_plano(nova):
        raise cm.ComandoRecusado(defeito_do_plano(nova))
    todos = caminhos(edificio)
    recebem, fora = no_painel(nova, todos)
    ids = set(ids) & (recebem | fora)
    if not ids:
        raise cm.ComandoRecusado("a peça não está no plano desta carga")
    tirar = bool(ids & recebem)
    # as listas guardam só o que foge da regra da função
    pela_funcao, _fora = no_painel(replace(nova, nao_recebem=[], recebem_tambem=[]), todos)
    tiradas, postas = set(nova.nao_recebem) - ids, set(nova.recebem_tambem) - ids
    if tirar:
        tiradas |= ids & pela_funcao
    else:
        postas |= ids - pela_funcao
    return cm.alterar(edificio, ident, **campos, nao_recebem=sorted(tiradas), recebem_tambem=sorted(postas))


def com_a_parte_nova(edificio, ident: str, nova: str) -> list:
    """As cargas em plano em que a peça `ident` está marcada, com a parte `nova` do corte marcada igual."""
    from estructo.modelo import comandos as cm
    saida = []
    for c in edificio.cargas_de_plano:
        campos = {k: [*getattr(c, k), nova] for k in ("nao_recebem", "recebem_tambem") if ident in getattr(c, k)}
        if campos:
            saida += cm.alterar(edificio, c.id, **campos).alterados
    return saida


def trocar_ids(carga: CargaDePlano, mapa: dict[str, str]) -> None:
    """Na cópia, as marcas passam para as peças copiadas junto."""
    for k in ("nao_recebem", "recebem_tambem"):
        setattr(carga, k, [mapa[i] for i in getattr(carga, k) if i in mapa])


def proximo_nome(edificio) -> str:
    usados = {c.nome for c in edificio.cargas_de_plano}
    k = 1
    while f"{PREFIXO}{k}" in usados:
        k += 1
    return f"{PREFIXO}{k}"


def planos_das_pecas(edificio, ids) -> list[str]:
    """As cargas de plano que se apoiam só em peças de `ids`: vão com elas."""
    ids = set(ids)
    if not edificio.cargas_de_plano:
        return []
    from estructo.analitico.cargas_em_planos import pecas_que_recebem
    todos = caminhos(edificio)
    saida = []
    for c in edificio.cargas_de_plano:
        recebem = pecas_que_recebem(c, todos) if c.id not in ids else set()
        if recebem and recebem <= ids:
            saida.append(c.id)
    return saida
