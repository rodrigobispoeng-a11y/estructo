"""Barra de aço em qualquer posição (MET.20c, pedido do Eng. Rodrigo de 25/12/2026): contraventamento, terça, banzo,
montante, viga inclinada de cobertura. Sem Qt.

O pilar e a viga continuam sendo do pavimento; esta barra é do edifício e guarda as duas pontas em coordenadas do
edifício (x, y e cota). O eixo passa pelo centro da caixa do perfil.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field

from estructo.modelo.elementos import _novo_id

Ponto3 = tuple[float, float, float]
FUNCOES = ("Barra", "Contraventamento", "Terça", "Viga de cobertura", "Banzo", "Banzo inferior", "Montante", "Diagonal", "Tirante", "Pilar",
           "Corrente", "Longarina", "Montante de fechamento", "Mão-francesa", "Ombreira")
CORRENTE, LONGARINA, MONTANTE, MAO, OMBREIRA = FUNCOES[-5:]
FECHAMENTO = (LONGARINA, MONTANTE, OMBREIRA)
SECUNDARIAS = (CORRENTE, LONGARINA, MONTANTE, MAO, OMBREIRA)            # MET.20e: não partem o pilar em lances nem criam nó de terça na cobertura
PASSAM = ("Contraventamento", "Tirante")      # passam por outra barra sem se ligar a ela; só estas podem trabalhar só à tração
NAO_CRUZAM = (*PASSAM, *SECUNDARIAS)          # as que só se ligam pelas pontas
PILAR = "Pilar"                               # MET.20g: a barra de prumo que recebe o vento como o pilar do pavimento
PREFIXO = "B"
COMPRIMENTO_MINIMO = 0.05        # m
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
    # MET.9g, terça contínua: (abscissa do apoio, quanto o perfil passa dele para trás, para a frente), em m. Ali há dois perfis encaixados
    transpasses: tuple[tuple[float, float, float], ...] = ()
    chapa_extremo: float = 0.0       # MET.9k, mm: a do primeiro e do último perfil da linha com transpasse, se for mais grossa; zero: a do perfil

    @property
    def comprimento(self) -> float:
        return math.dist(self.inicio, self.fim)


def construir_barra(dados: dict, construir) -> BarraMetalica:
    dados = {**dados, **{c: tuple(dados[c]) for c in ("inicio", "fim") if isinstance(dados.get(c), list)}}
    if isinstance(dados.get("transpasses"), list):
        dados["transpasses"] = tuple(tuple(t) if isinstance(t, list) else t for t in dados["transpasses"])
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
    if not all(isinstance(q, (int, float)) and math.isfinite(q) for q in (b.carga_permanente, b.carga_variavel)):
        erro("cargas", "carga inválida.")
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
    """De onde a onde (m, a partir do início) vai cada perfil da terça com transpasse, um por vão; sem transpasse, a barra inteira."""
    L = b.comprimento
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
    """kg, pela massa por metro do catálogo, com os transpasses. `nome`: outro perfil no lugar do da barra."""
    from estructo.modelo.perfis_metalicos import perfil
    return sum(perfil(n).massa * (j - i) for i, j, n in pecas_da_linha(barra, nome))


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
    """`ponto`: (x, y) → (x, y). A cota fica; no espelho o giro da seção troca de sentido."""
    vertical = math.hypot(b.fim[0] - b.inicio[0], b.fim[1] - b.inicio[1]) < 1e-9
    antes = eixos_locais(b.inicio, b.fim, b.angulo)[1]
    p0 = ponto((0.0, 0.0))
    b.inicio, b.fim = ((*ponto(p[:2]), p[2]) for p in (b.inicio, b.fim))
    if espelho:
        b.angulo = -b.angulo
    if vertical:                                        # a referência da vertical é fixa: o giro leva a seção junto
        q = ponto(antes[:2])
        alvo = (q[0] - p0[0], q[1] - p0[1], 0.0)
        _x, largura, altura = eixos_locais(b.inicio, b.fim, 0.0)
        b.angulo = math.atan2(sum(a * c for a, c in zip(alvo, altura)), sum(a * c for a, c in zip(alvo, largura)))
