"""Macros da estrutura metálica (MET.20d, pedido do Eng. Rodrigo de 25/12/2026): tesoura de cobertura, terças, contraventamento da
cobertura e vertical, pilar treliçado. Sem Qt.

Como o elemento estrutural do Advance Steel: a macro cria as barras e fica no edifício com os pontos e os parâmetros que as geraram.
Mudar um parâmetro refaz as barras dela no lugar, com os mesmos ids; soltar a macro deixa só as barras. As terças e o contraventamento da
cobertura guardam em que barras se apoiam e se refazem quando a tesoura delas muda. As linhas de corrente, o fechamento e as mãos-francesas
(MET.20e, geometria em `macros_secundarias`) se refazem quando muda de lugar uma barra em que encostam.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import trelicas_cobertura as tr
from estructo.modelo.elementos import _novo_id

Ponto3 = tuple[float, float, float]
TESOURA, TERCAS, COBERTURA, VERTICAL, PILAR = ("Tesoura", "Terças", "Contraventamento da cobertura", "Contraventamento vertical",
                                               "Pilar treliçado")
CORRENTES, FECHAMENTO, MAOS = "Linhas de corrente", "Fechamento", "Mãos-francesas"
TIPOS = (TESOURA, TERCAS, COBERTURA, VERTICAL, PILAR, CORRENTES, FECHAMENTO, MAOS)
PREFIXOS = {TESOURA: "TS", TERCAS: "TR", COBERTURA: "CC", VERTICAL: "CV", PILAR: "PT", CORRENTES: "LC", FECHAMENTO: "FE", MAOS: "MF"}
POR_BARRAS = (TERCAS, COBERTURA, CORRENTES, MAOS)         # apoiam-se em barras escolhidas, não em pontos
POR_CANTOS = (VERTICAL, FECHAMENTO)           # os quatro cantos do painel
ENCOSTAM = (CORRENTES, FECHAMENTO, MAOS)      # refazem-se por último, quando muda de lugar uma barra em que encostam
APOIAM = ("Viga de cobertura", "Banzo", "Barra")          # funções das barras que recebem terça
MAXIMO_DE_BARRAS = 5000
PERTO = 0.02                                  # m: o mesmo ponto
PERTO_DA_BASE = 0.05       # m: o pé do pilar treliçado a até isto do nível mais baixo é base
MINIMA = 0.05                                 # m: altura em que os dois banzos já se encontraram

DUAS_AGUAS, UMA_AGUA, PARALELOS, ARCO = "Duas águas", "Uma água", "Banzos paralelos", "Arco"
CONTORNOS = {DUAS_AGUAS: tr.DUAS_AGUAS, UMA_AGUA: tr.UMA_AGUA, PARALELOS: tr.PARALELOS, ARCO: tr.ARCO}
ALMAS = tuple(dict.fromkeys(alma for alma, _c in tr.TIPOS.values()))
ENGASTADO, SEM_MONTANTE = "Engastado embaixo", "Sem montante"
RETO, PARALELO = "Reto", "Paralelo ao superior"
NOS, ESPACAMENTO = "Nos nós da treliça", "Por espaçamento"
X_TRACAO, X_DUPLO, DIAGONAL, V_INVERTIDO = "X só à tração", "X à tração e à compressão", "Diagonal simples", "V invertido"
TODOS, EXTREMOS, LISTA = "Todos", "Primeiro e último", "Escolher"
ZIGUE, MONTANTES, TRAVESSAS = "Zigue-zague", "Travessas e diagonais", "Só travessas"
NA_CUMEEIRA, NAS_DUAS, SEM_INCLINADA = "Junto à cumeeira", "Na cumeeira e no beiral", "Sem inclinadas"
DOIS_LADOS, UM_LADO = "Dos dois lados", "De um lado só"
CENTRO, BANZO_1, BANZO_2 = "No centro", "No primeiro banzo", "No segundo banzo"


class ConjuntoInvalido(ValueError):
    pass


@dataclass
class ConjuntoMetalico:
    nome: str = ""
    tipo: str = TESOURA
    pontos: list[Ponto3] = field(default_factory=list)
    u: Ponto3 = (1.0, 0.0, 0.0)               # horizontal da vista em que nasceu: a largura do pilar treliçado
    normal: Ponto3 = (0.0, 1.0, 0.0)          # para onde a macro se repete
    base: list[str] = field(default_factory=list)            # ids das barras em que as terças e o contraventamento da cobertura se apoiam
    parametros: dict = field(default_factory=dict)
    barras: dict[str, str] = field(default_factory=dict)     # chave da barra na macro → id
    eixos: tuple = ()                         # os eixos x e y da planta levados pelos giros e espelhos desde o lançamento; vazio: nenhum (D-4242)
    # só na macro copiada junto com os pórticos dela: as barras dos pórticos de cada original e, por último, as da cópia (D-4244)
    copias: list[list[str]] = field(default_factory=list)
    revisao: int = 0
    id: str = field(default_factory=_novo_id)


# --- parâmetros -----------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Parametro:
    chave: str
    rotulo: str
    padrao: object
    grandeza: str = ""                        # dos números; "" nos inteiros e nos textos
    opcoes: tuple[str, ...] = ()
    grupo: str = "Geometria"
    minimo: float | None = None
    maximo: float | None = None
    casas: int = 2
    unidade: str = ""
    perfil: bool = False
    se: tuple[tuple[str, tuple], ...] = ()    # só vale com estes valores nos outros
    ajuda: str = ""
    automatico: bool = False                  # MET.28: vazio (None; zero nos inteiros) deixa a macro escolher

    @property
    def inteiro(self) -> bool:
        return isinstance(self.padrao, int) and not isinstance(self.padrao, bool)


def _medida(chave, rotulo, padrao, minimo=0.0, maximo=200.0, **k) -> Parametro:
    return Parametro(chave, rotulo, padrao, "comprimento", minimo=minimo, maximo=maximo, **k)


def _perfil(chave, rotulo, padrao, **k) -> Parametro:
    return Parametro(chave, rotulo, padrao, perfil=True, grupo="Perfis", **k)


_REPETIR = (Parametro("quantidade", "Quantidade", 1, minimo=1, maximo=200, grupo="Repetir"),
            _medida("afastamento", "Afastamento", 5.0, -200.0, grupo="Repetir", ajuda="Entre uma e a seguinte, perpendicular à vista. Negativo vai para o fundo."))

PARAMETROS: dict[str, tuple[Parametro, ...]] = {
    TESOURA: (
        Parametro("contorno", "Telhado", DUAS_AGUAS, opcoes=tuple(CONTORNOS), ajuda="Uma água sobe do primeiro para o segundo ponto."),
        Parametro("inclinacao", "Inclinação", 0.10, "adimensional", minimo=0.0, maximo=2.0, casas=1, unidade="%",
                  se=(("contorno", (DUAS_AGUAS, UMA_AGUA)),)),
        _medida("flecha", "Flecha do arco", 1.50, 0.05, 50.0, se=(("contorno", (ARCO,)),), ajuda="Subida do banzo superior do apoio ao meio do vão."),
        _medida("altura", "Altura no apoio", 0.50, maximo=20.0, ajuda="Entre os eixos dos dois banzos. Zero junta os banzos no apoio."),
        Parametro("inferior", "Banzo inferior", RETO, opcoes=(RETO, PARALELO), se=(("contorno", (DUAS_AGUAS, ARCO)),)),
        Parametro("trelicado", "Treliçado", "Pratt", opcoes=ALMAS,
                  ajuda="Na Pratt a carga para baixo traciona as diagonais; na Howe, comprime. A escolha muda com o telhado."),
        _medida("painel", "Painel de até", 1.50, 0.2, 20.0, se=(("trelicado", tuple(a for a in ALMAS if a != "Polonceau")),),
                ajuda="Entre os nós do banzo superior."),
        Parametro("apoio", "Pontos marcados", "Banzo inferior", opcoes=("Banzo inferior", "Banzo superior")),
        _medida("beiral", "Beiral", 0.0, maximo=10.0),
        Parametro("montante_apoio", "Montante no apoio", ENGASTADO, opcoes=(ENGASTADO, "Articulado", SEM_MONTANTE),
                  ajuda="Engastado continua o pilar até o banzo superior e segura a tesoura contra o tombamento. Sem montante: quando o pilar já sobe "
                        "até lá."),
        _perfil("banzo_superior", "Banzo superior", "U 150 × 60 × 3,00"),
        _perfil("banzo_inferior", "Banzo inferior", "U 150 × 60 × 3,00"), _perfil("montante", "Montantes", 'L 2" × 3/16"'),
        _perfil("montante_do_apoio", "Montante no apoio", "W 150 × 22,5", se=(("montante_apoio", (ENGASTADO, "Articulado")),)),
        _perfil("diagonal", "Diagonais", 'L 2" × 1/4"'),
        Parametro("alma", "Alma dos banzos", "De pé", opcoes=("De pé", "Deitada"), grupo="Perfis"),
        Parametro("banzo_apoio", "Banzos no apoio", "Articulados", opcoes=("Articulados", "Engastados"), grupo="Perfis"), *_REPETIR),
    TERCAS: (
        Parametro("posicao", "Posição", NOS, opcoes=(NOS, ESPACAMENTO)),
        _medida("espacamento", "Espaçamento de até", 1.50, 0.2, 10.0, se=(("posicao", (ESPACAMENTO,)),), ajuda="Medido na inclinação."),
        Parametro("apoio", "Apoio", "Biapoiadas", opcoes=("Biapoiadas", "Contínuas")),
        _medida("balanco", "Balanço nas pontas", 0.0, maximo=10.0, ajuda="Além do primeiro e do último pórtico."),
        _perfil("perfil", "Terça", "Ue 200 × 75 × 25 × 2,65"),
        Parametro("permanente", "Telha e forro", 0.10, "pressao", grupo="Carga no telhado", minimo=0.0, maximo=50.0, casas=3,
                  ajuda="Por área inclinada, além do peso das terças."),
        Parametro("variavel", "Sobrecarga", 0.25, "pressao", grupo="Carga no telhado", minimo=0.0, maximo=50.0, casas=3,
                  ajuda="Por área em planta.")),
    COBERTURA: (
        Parametro("arranjo", "Arranjo", X_TRACAO, opcoes=(X_TRACAO, X_DUPLO, DIAGONAL)),
        Parametro("vaos", "Vãos", EXTREMOS, opcoes=(EXTREMOS, TODOS, LISTA)),
        Parametro("lista", "Quais vãos", "1", se=(("vaos", (LISTA,)),), ajuda="Os números separados por ponto e vírgula, contados do primeiro pórtico."),
        Parametro("paineis", "Painéis por água", 0, minimo=0, maximo=50, ajuda="Zero escolhe o que deixa o painel mais perto do quadrado."),
        Parametro("escoras", "Escoras entre os painéis", False, ajuda="Sem elas, as terças fazem esse papel."),
        _perfil("perfil", "Diagonais", 'L 2" × 3/16"'), _perfil("perfil_escora", "Escoras", "TQ 80 × 3,00", se=(("escoras", (True,)),))),
    VERTICAL: (
        Parametro("arranjo", "Arranjo", X_TRACAO, opcoes=(X_TRACAO, X_DUPLO, DIAGONAL, V_INVERTIDO)),
        Parametro("modulos", "Módulos na altura", 1, minimo=1, maximo=50),
        Parametro("travessas", "Travessas entre os módulos", True, ajuda="No V invertido entram sempre."),
        Parametro("topo", "Travessa no topo", False, ajuda="Ligue quando não há viga no alto do painel."),
        _perfil("perfil", "Diagonais", 'L 2.1/2" × 1/4"'), _perfil("perfil_travessa", "Travessas", "TQ 100 × 3,00"), *_REPETIR),
    PILAR: (
        _medida("largura", "Largura", 0.60, 0.10, 10.0, ajuda="Entre os eixos dos banzos, no plano da vista."),
        Parametro("banzos", "Banzos", "2", opcoes=("2", "4")),
        _medida("profundidade", "Profundidade", 0.40, 0.10, 10.0, se=(("banzos", ("4",)),)),
        Parametro("linha", "Linha marcada", CENTRO, opcoes=(CENTRO, BANZO_1, BANZO_2)),
        Parametro("trelicado", "Treliçado", ZIGUE, opcoes=(ZIGUE, MONTANTES, TRAVESSAS)),
        _medida("painel", "Painel de até", 0.60, 0.10, 10.0),
        Parametro("pe", "Base", "Engastada", opcoes=("Engastada", "Articulada"),
                  ajuda="De cada banzo. Articulada com 2 banzos, o pilar só fica de pé com apoio no topo fora do plano da vista."),
        _perfil("banzo", "Banzos", "W 150 × 22,5"), _perfil("travessa", "Travessas", 'L 2" × 3/16"', se=(("trelicado", (ZIGUE, MONTANTES)),)),
        _perfil("travessa_rigida", "Travessas", "U 100 × 40 × 3,00", se=(("trelicado", (TRAVESSAS,)),)),
        _perfil("diagonal", "Diagonais", 'L 2" × 3/16"', se=(("trelicado", (ZIGUE, MONTANTES)),)),
        Parametro("alma", "Alma dos banzos", "Perpendicular ao treliçado", opcoes=("Perpendicular ao treliçado", "No plano do treliçado"), grupo="Perfis"),
        *_REPETIR),
    CORRENTES: (
        Parametro("linhas", "Linhas por vão", 0, minimo=0, maximo=2, ajuda="Zero escolhe: uma até 6 m de vão, duas acima."),
        Parametro("inclinadas", "Correntes inclinadas", NA_CUMEEIRA, opcoes=(NA_CUMEEIRA, NAS_DUAS, SEM_INCLINADA),
                  ajuda="Levam a força da linha aos pórticos. Sem elas a linha não conta como travamento das terças, salvo se terminar numa viga."),
        _perfil("perfil", "Correntes retas", 'L 1.3/4" × 1/8"'), _perfil("perfil_inclinada", "Inclinadas", "TQ 50 × 2,00",
                                                                        se=(("inclinadas", (NA_CUMEEIRA, NAS_DUAS)),)),
        _perfil("perfil_escora", "Escoras", "TQ 50 × 2,00", se=(("inclinadas", (NA_CUMEEIRA, NAS_DUAS)),))),
    FECHAMENTO: (
        _medida("primeira", "Primeira longarina a", 1.20, maximo=50.0, ajuda="Do pé do painel. Suba-a quando houver mureta."),
        _medida("espacamento", "Espaçamento de até", 1.80, 0.2, 10.0),
        Parametro("topo", "Longarina no alto do painel", False, ajuda="Ligue quando não há viga nem banzo no alto do painel."),
        _medida("vao_maximo", "Vão da longarina até", 6.0, 1.0, 30.0, ajuda="Vão maior entre pilares ganha montantes de fechamento."),
        Parametro("oitao", "Subir até a cobertura", True, ajuda="No oitão: montantes e longarinas seguem acima do painel até a viga de cobertura ou o "
                                                                "banzo superior."),
        Parametro("vaos", "Vãos", TODOS, opcoes=(TODOS, EXTREMOS, LISTA)),
        Parametro("lista", "Quais vãos", "1", se=(("vaos", (LISTA,)),), ajuda="Entre pilares, separados por ponto e vírgula, da esquerda para a direita."),
        Parametro("pe", "Pé do montante", "Articulado", opcoes=("Articulado", "Engastado")),
        Parametro("linhas", "Linhas de corrente por vão", 1, minimo=0, maximo=2, ajuda="Zero não põe. Seguram o peso da telha entre os apoios da longarina."),
        _perfil("perfil", "Longarinas", "Ue 200 × 75 × 25 × 2,65"), _perfil("perfil_montante", "Montantes", "W 200 × 35,9"),
        _perfil("perfil_corrente", "Correntes", 'L 1.1/2" × 1/8"', ajuda="As retas entre as longarinas."),
        _perfil("perfil_inclinada", "Inclinadas e escoras", "TQ 50 × 2,00", ajuda="No painel mais alto, até os apoios das longarinas."),
        Parametro("permanente", "Telha e isolamento", 0.06, "pressao", grupo="Carga na parede", minimo=0.0, maximo=50.0, casas=3,
                  ajuda="Por área de parede, além do peso das longarinas. O vento vem dos Dados do edifício."), *_REPETIR),
    MAOS: (
        Parametro("cada", "Uma a cada quantas terças", 2, minimo=1, maximo=50, ajuda="Contadas do beiral. A da cumeeira entra sempre."),
        Parametro("lados", "Lados", DOIS_LADOS, opcoes=(DOIS_LADOS, UM_LADO), ajuda="No primeiro e no último pórtico fica só o lado de dentro."),
        _medida("distancia", "Distância na terça", 0.0, maximo=3.0, ajuda="Do pórtico ao ponto em que ela prende na terça. Zero deixa a 45°."),
        _perfil("perfil", "Mãos-francesas", 'L 2" × 3/16"')),
}


def padroes(tipo: str) -> dict:
    return {p.chave: p.padrao for p in PARAMETROS[tipo]}


def opcoes(tipo: str, chave: str, valores: dict) -> tuple[str, ...]:
    """As opções do parâmetro com os outros valores de agora."""
    p = next(p for p in PARAMETROS[tipo] if p.chave == chave)
    if (tipo, chave) == (TESOURA, "trelicado"):
        return tuple(a for a, c in tr.TIPOS.values() if c == CONTORNOS.get(valores.get("contorno")))
    return p.opcoes


def valendo(tipo: str, valores: dict) -> set[str]:
    """As chaves que contam com os valores de agora."""
    return {p.chave for p in PARAMETROS[tipo] if all(valores.get(c) in ok for c, ok in p.se)}


def conferir(tipo: str, parametros: dict) -> dict:
    """Os parâmetros completos com os padrões; `ConjuntoInvalido` com o motivo."""
    from estructo.modelo.perfis_metalicos import FAMILIAS_DE_ACO, catalogo
    if tipo not in PARAMETROS:
        raise ConjuntoInvalido(f"macro desconhecida: {tipo}")
    v = {**padroes(tipo), **{k: x for k, x in parametros.items() if k in padroes(tipo)}}
    for p in PARAMETROS[tipo]:
        if p.chave not in valendo(tipo, v):
            continue
        x = v[p.chave]
        if p.opcoes and x not in opcoes(tipo, p.chave, v):
            raise ConjuntoInvalido(f"{p.rotulo}: {x} não existe aqui")
        if p.perfil and (x not in catalogo() or catalogo()[x].familia not in FAMILIAS_DE_ACO):
            raise ConjuntoInvalido(f"{p.rotulo}: perfil fora do catálogo")
        if p.perfil and catalogo()[x].alturas:
            raise ConjuntoInvalido(f"{p.rotulo}: o perfil de altura variável se lança como barra, fora das macros")
        if p.grandeza or p.inteiro:
            if not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) or p.inteiro and x != int(x):
                raise ConjuntoInvalido(f"{p.rotulo}: valor inválido")
            if p.minimo is not None and x < p.minimo - 1e-9 or p.maximo is not None and x > p.maximo + 1e-9:
                raise ConjuntoInvalido(f"{p.rotulo}: fora dos limites")
    if v.get("quantidade", 1) > 1 and abs(v["afastamento"]) < MINIMA:
        raise ConjuntoInvalido("dê o afastamento da repetição")
    return v


# --- geometria ------------------------------------------------------------------------------------------------------
def _soma(p, *parcelas) -> Ponto3:
    """p + Σ k·v."""
    return tuple(c + sum(k * v[i] for k, v in parcelas) for i, c in enumerate(p))


def _escalar(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _unitario(v) -> Ponto3:
    n = math.sqrt(_escalar(v, v))
    if n < 1e-9:
        raise ConjuntoInvalido("os pontos coincidem")
    return tuple(c / n for c in v)


def _entre(a, b, t: float) -> Ponto3:
    return tuple(x + t * (y - x) for x, y in zip(a, b))


def _partes(comprimento: float, passo: float) -> int:
    return max(1, math.ceil(comprimento / passo - 1e-6))


class _Barras(dict):
    """Chave → `BarraMetalica` sem nome. A repetição entra na chave como «r|…»."""

    def por(self, chave: str, a, b, perfil: str, funcao: str, articulada: tuple[bool, bool] = (True, True), altura=None, **k) -> None:
        a, b = (tuple(round(c, 6) + 0.0 for c in p) for p in (a, b))
        if math.dist(a, b) < bm.COMPRIMENTO_MINIMO:
            return
        giro = bm.giro_para(a, b, altura) if altura is not None else 0.0
        if len(self) >= MAXIMO_DE_BARRAS:
            raise ConjuntoInvalido(f"a macro passa de {MAXIMO_DE_BARRAS} barras; aumente o painel ou o espaçamento")
        self[chave] = bm.BarraMetalica("", inicio=a, fim=b, perfil=perfil, funcao=funcao, angulo=giro, articulada_inicio=articulada[0],
                                       articulada_fim=articulada[1], **k)


def _repeticoes(v: dict, normal):
    n = _unitario(normal)
    for r in range(v["quantidade"]):
        yield (f"{r + 1}|" if v["quantidade"] > 1 else ""), tuple(r * v["afastamento"] * c for c in n)


def _trelica(v: dict, vao: float) -> tr.Trelica:
    """A treliça plana do N.7 com o painel mais perto do pedido."""
    contorno, h0 = CONTORNOS[v["contorno"]], v["altura"]
    simetrica = contorno in (tr.DUAS_AGUAS, tr.ARCO)
    sobe = v["flecha"] if contorno == tr.ARCO else v["inclinacao"] * vao / (2 if simetrica else 1) if contorno != tr.PARALELOS else 0.0
    medidas = {"vao": vao, "altura_inicial": h0, "altura_final": h0 + sobe, "lado_banzo": 0.1, "lado_alma": 0.05}
    if simetrica and v["inferior"] == PARALELO:
        if h0 < 0.10:
            raise ConjuntoInvalido("banzos paralelos pedem altura no apoio de 10 cm ou mais")
        medidas["altura_inferior"] = sobe
    n = max(2, 2 * _partes(vao / 2, v["painel"]))
    alma = v["trelicado"]
    if alma in tr.COM_MONTANTES:
        if not simetrica and alma != "K":
            n = max(2, _partes(vao, v["painel"]))
        medidas["montantes"] = n - 1 + (h0 > tr.TOL) + ((h0 if contorno != tr.UMA_AGUA else h0 + sobe) > tr.TOL)       # com altura, há um em cada ponta
    else:
        medidas["paineis"] = 2 * _partes(vao, v["painel"]) if alma == "Warren" else max(4, n)        # na Warren, cada diagonal conta um
    try:
        return tr.gerar(next(k for k, x in tr.TIPOS.items() if x == (alma, contorno)), medidas)
    except ValueError as erro:
        raise ConjuntoInvalido(str(erro)) from None


def _retos(pontos: list) -> list[tuple]:
    """Os trechos retos do banzo, sem os nós alinhados: cada um é uma barra contínua."""
    quebras = [pontos[0], *(b for a, b, c in zip(pontos, pontos[1:], pontos[2:])
                            if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) > 1e-6 * math.dist(a, b) * math.dist(b, c)), pontos[-1]]
    return list(zip(quebras, quebras[1:]))


def _tesoura(c: ConjuntoMetalico, v: dict) -> _Barras:
    a, b = c.pontos
    vao = math.hypot(b[0] - a[0], b[1] - a[1])
    if vao < 0.5:
        raise ConjuntoInvalido("os apoios da tesoura ficam a pelo menos 50 cm em planta")
    d = ((b[0] - a[0]) / vao, (b[1] - a[1]) / vao, 0.0)
    n = (-d[1], d[0], 0.0) if _escalar((-d[1], d[0], 0.0), c.normal) >= 0 else (d[1], -d[0], 0.0)
    if v["contorno"] in (DUAS_AGUAS, ARCO) and abs(a[2] - b[2]) > 0.01:
        raise ConjuntoInvalido("esta tesoura tem os dois apoios na mesma cota; com cotas diferentes use uma água ou banzos paralelos")
    t = _trelica(v, vao)
    desce, rampa = v["altura"] if v["apoio"] == "Banzo superior" else 0.0, (b[2] - a[2]) / vao
    preso, deitada = v["banzo_apoio"] == "Articulados", v["alma"] == "Deitada"
    saida = _Barras()
    for r, desvio in _repeticoes(v, n):
        def ponto(p):
            return _soma((a[0], a[1], a[2] - desce + p[1] + rampa * p[0]), (p[0], d), (1.0, desvio))
        for nome, nos, funcao, perfil in (("BS", t.superior, "Banzo", v["banzo_superior"]), ("BI", t.inferior, "Banzo inferior", v["banzo_inferior"])):
            pts = [t.nos[k] for k in nos]
            fora = v["beiral"] if nome == "BS" else 0.0
            if fora >= MINIMA:                               # segue a inclinação do primeiro e do último painel
                (x0, z0), (x1, z1), (x2, z2), (x3, z3) = pts[0], pts[1], pts[-2], pts[-1]
                pts = [(x0 - fora, z0 - fora * (z1 - z0) / (x1 - x0)), *pts[1:-1], (x3 + fora, z3 + fora * (z3 - z2) / (x3 - x2))]
            trechos, solta = _retos(pts), preso and fora < MINIMA
            for k, (p, q) in enumerate(trechos, 1):
                saida.por(f"{r}{nome}{k}", ponto(p), ponto(q), perfil, funcao, (solta and k == 1, solta and k == len(trechos)), n if deitada else None)
                if nome == "BI" and not deitada and perfil.startswith("2L"):          # AS.4a: as costas para dentro da tesoura, como no de cima
                    saida[f"{r}{nome}{k}"].angulo = math.pi
        montantes: dict = {}                                 # na K o montante é um só, com as diagonais no meio
        for papel, i, j in t.barras:
            if papel == "Montante":
                p, q = sorted((t.nos[i], t.nos[j]), key=lambda x: x[1])
                if abs(p[0] - q[0]) > tr.TOL:
                    montantes[(p, q)] = (p, q)
                elif v["montante_apoio"] != SEM_MONTANTE or tr.TOL < p[0] < vao - tr.TOL:
                    pe, alto = montantes.get(round(p[0], 6), (p, q))
                    montantes[round(p[0], 6)] = (min(pe, p, key=lambda x: x[1]), max(alto, q, key=lambda x: x[1]))
        for k, (p, q) in enumerate(sorted(montantes.values()), 1):
            no_apoio = p[0] <= tr.TOL or p[0] >= vao - tr.TOL
            saida.por(f"{r}M{k}", ponto(p), ponto(q), v["montante_do_apoio" if no_apoio else "montante"], "Montante",
                      (not (no_apoio and v["montante_apoio"] == ENGASTADO), True))
        for k, (p, q) in enumerate(sorted((t.nos[i], t.nos[j]) for papel, i, j in t.barras if papel == "Diagonal"), 1):
            saida.por(f"{r}D{k}", ponto(p), ponto(q), v["diagonal"], "Diagonal")
    return saida


def _pilar(c: ConjuntoMetalico, v: dict) -> _Barras:
    a, b = c.pontos
    if a[2] > b[2]:
        a, b = b, a
    if b[2] - a[2] < 0.5:
        raise ConjuntoInvalido("o pilar treliçado vai da base ao topo: marque pontos com pelo menos 50 cm de altura entre eles")
    t = _unitario([q - p for p, q in zip(a, b)])
    u = _unitario(_soma(c.u, (-_escalar(c.u, t), t)))
    n = tuple(x + 0.0 for x in bm._vetorial(t, u))  # noqa: SLF001
    n = n if _escalar(n, c.normal) >= 0 else tuple(-x for x in n)
    larg, quatro = v["largura"], v["banzos"] == "4"
    x0 = {CENTRO: -larg / 2, BANZO_1: 0.0, BANZO_2: -larg}[v["linha"]]
    fundo = v["profundidade"] if quatro else 0.0
    H = math.dist(a, b)
    paineis, rigida = _partes(H, v["painel"]), v["trelicado"] == TRAVESSAS
    dentro = v["alma"] != "No plano do treliçado"
    saida = _Barras()
    for r, desvio in _repeticoes(v, c.normal):
        def no(i, j, k):
            """Banzo i (0 ou 1) na largura, j na profundidade, nível k."""
            return _soma(a, (x0 + i * larg, u), (j * fundo - fundo / 2, n), (H * k / paineis, t), (1.0, desvio))
        for q, (i, j) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1)) if quatro else ((0, 0), (1, 0)), 1):
            saida.por(f"{r}BZ{q}", no(i, j, 0), no(i, j, paineis), v["banzo"], "Banzo", (v["pe"] == "Articulada", False), n if dentro else u)
        faces = [((0, 0), (1, 0))] + ([((1, 0), (1, 1)), ((1, 1), (0, 1)), ((0, 1), (0, 0))] if quatro else [])
        for f, (p, q) in enumerate(faces):
            letra = "ABCD"[f] if quatro else ""
            for k in range(1, paineis + 1):
                if v["trelicado"] != ZIGUE or k == paineis:
                    saida.por(f"{r}T{letra}{k}", no(*p, k), no(*q, k), v["travessa_rigida" if rigida else "travessa"], "Montante", (not rigida, not rigida))
                if not rigida:
                    de, ate = (p, q) if k % 2 else (q, p)
                    saida.por(f"{r}D{letra}{k}", no(*de, k - 1), no(*ate, k), v["diagonal"], "Diagonal")
    return saida


@dataclass(frozen=True)
class PilarTrelicado:
    """Um pilar treliçado da macro com as barras que estão no edifício. Eixo 0: a largura (`u`); 1: a profundidade, só com 4 banzos."""
    id: str
    nome: str
    banzos: tuple                             # no canto 1, 2, 3, 4, em volta da seção
    alma: tuple                               # (barra, eixo da face, «Montante» ou «Diagonal»)
    h: tuple[float, ...]                      # m, entre os eixos dos banzos em cada eixo
    eixos: tuple[Ponto3, ...]
    t: Ponto3                                 # da base ao topo
    painel: float                             # m
    comprimento: float
    so_travessas: bool

    @property
    def ids(self) -> set[str]:
        return {b.id for b in self.banzos} | {b.id for b, *_ in self.alma}

    @property
    def pe(self) -> Ponto3:
        """O centro da seção na base."""
        return tuple(sum(b.inicio[k] for b in self.banzos) / len(self.banzos) for k in range(3))


def pilares_trelicados(edificio) -> tuple[list[PilarTrelicado], list[str]]:
    """Os pilares treliçados do edifício e os nomes dos que perderam banzo ou tiveram banzo mudado de lugar à mão."""
    saida, desfeitos = [], []
    macros = [c for c in edificio.conjuntos_metalicos if c.tipo == PILAR]
    por_id = {b.id: b for b in edificio.barras_metalicas} if macros else {}
    for c in macros:
        v = {**padroes(PILAR), **c.parametros}
        for r in range(v["quantidade"]):
            prefixo, nome = (f"{r + 1}|", f"{c.nome}.{r + 1}") if v["quantidade"] > 1 else ("", c.nome)
            minhas = {k[len(prefixo):]: por_id[i] for k, i in c.barras.items() if k.startswith(prefixo) and i in por_id}
            if not minhas:
                continue
            banzos = [minhas.get(f"BZ{k + 1}") for k in range(int(v["banzos"]))]
            if None in banzos or any(math.dist([q - p for p, q in zip(b.inicio, b.fim)], [q - p for p, q in zip(banzos[0].inicio, banzos[0].fim)])
                                     > PERTO for b in banzos):
                desfeitos.append(nome)
                continue
            pes = [b.inicio for b in banzos]
            lados = [tuple(q - p for p, q in zip(pes[0], pes[k])) for k in ((1, 3) if len(pes) == 4 else (1,))]
            alma, niveis = [], 1
            for chave, b in minhas.items():
                if chave[0] in "TD":
                    letra = chave[1] if chave[1] in "ABCD" else "A"
                    alma.append((b, "ABCD".index(letra) % 2, "Montante" if chave[0] == "T" else "Diagonal"))
                    niveis = max(niveis, int(chave.lstrip("TDABC")))
            saida.append(PilarTrelicado(f"{c.id}|{r + 1}", nome, tuple(banzos), tuple(alma), tuple(math.sqrt(_escalar(w, w)) for w in lados),
                                        tuple(_unitario(w) for w in lados), _unitario([q - p for p, q in zip(pes[0], banzos[0].fim)]),
                                        banzos[0].comprimento / niveis, banzos[0].comprimento, v["trelicado"] == TRAVESSAS))
    return saida, desfeitos


def banzos_de_pilar(edificio) -> set[str]:
    """Os ids dos banzos dos pilares treliçados: levam o vento e apoiam as vigas como o pilar de um perfil só."""
    return {i for c in edificio.conjuntos_metalicos if c.tipo == PILAR for k, i in c.barras.items() if k.rpartition("|")[2].startswith("BZ")}


def fazem_de_pilar(edificio) -> set[str]:
    """As barras que levam o vento e apoiam as vigas como o pilar do pavimento: os banzos dos pilares treliçados (D-3145) e as barras com a
    função Pilar (D-3180)."""
    return banzos_de_pilar(edificio) | {b.id for b in edificio.barras_metalicas if b.funcao == bm.PILAR}


def pilares_da_fundacao(edificio) -> list:
    """Os pilares do edifício e, para a fundação, cada pilar treliçado que chega ao nível mais baixo como um pilar só (D-3146): a seção é o
    retângulo em volta dos banzos. Sem pilar treliçado, a própria lista do edifício."""
    feitos = pilares_trelicados(edificio)[0] if getattr(edificio, "conjuntos_metalicos", None) else []
    if not feitos:
        return edificio.pilares
    from estructo.aco.secoes import secao
    from estructo.modelo.elementos import LancePilar, Pilar
    inst, saida = edificio.instancias(), list(edificio.pilares)
    for q in feitos:
        topo = q.pe[2] + q.comprimento * q.t[2]
        if not inst or abs(q.pe[2] - inst[0].cota) > PERTO_DA_BASE or q.t[2] < 0.99:
            continue
        acima = [i for i in inst[1:] if i.cota <= topo + PERTO_DA_BASE] or inst[1:2]
        if not acima:
            continue
        u = q.eixos[0]
        v = (-u[1], u[0], 0.0)
        cantos = []
        for b in q.banzos:
            s, (_x, larg, alt) = secao(b.perfil), bm.eixos_locais(b.inicio, b.fim, b.angulo)
            cantos += [_soma(b.inicio, (i * s.b / 2, larg), (j * s.h / 2, alt)) for i in (-1, 1) for j in (-1, 1)]
        nu, nv = ([_escalar([a - c for a, c in zip(p, q.pe)], w) for p in cantos] for w in (u, v))
        lado_b, lado_h, giro = max(nu) - min(nu), max(nv) - min(nv), math.atan2(u[1], u[0])
        if lado_b > lado_h:                                  # b é o lado menor, como no pilar de concreto: o L da sapata acompanha o maior
            lado_b, lado_h, giro = lado_h, lado_b, giro - math.pi / 2
        giro = math.pi / 2 - (math.pi / 2 - giro) % math.pi  # em (−90°, 90°]
        plantas = list(dict.fromkeys(i.pavimento_id for i in acima))
        saida.append(Pilar(nome=q.nome, id=q.id, x=q.pe[0], y=q.pe[1], angulo=round(giro, 12) + 0.0, insercao="Centro",
                           nasce_pavimento_id=inst[0].pavimento_id, morre_pavimento_id=plantas[-1],
                           lances=[LancePilar(i, b=round(lado_b, 6), h=round(lado_h, 6)) for i in plantas]))
    return saida


def contornos_dos_banzos(q: PilarTrelicado) -> list[list[tuple[float, float]]]:
    """O contorno de cada banzo na planta; os dois, no de dupla cantoneira."""
    from estructo.modelo.perfis_metalicos import contornos, perfil
    saida = []
    for b in q.banzos:
        _x, larg, alt = bm.eixos_locais(b.inicio, b.fim, b.angulo)
        saida += [[_soma(b.inicio, (u, larg), (v, alt))[:2] for u, v in c.contorno] for c in contornos(perfil(b.perfil))]
    return saida


def perfis_do_pilar(edificio, pilar, pavimento_id: str) -> list[list[tuple[float, float]]]:
    """Os contornos (planta, m) dos perfis do pilar metálico: os banzos do treliçado ou o do pilar de um perfil só. Vazio no de concreto."""
    from estructo.geometria.solidos import contorno_do_pilar
    if getattr(edificio, "conjuntos_metalicos", None):
        q = next((q for q in pilares_trelicados(edificio)[0] if q.id == pilar.id), None)
        if q is not None:
            return contornos_dos_banzos(q)
    lances = getattr(pilar, "lances", None) or []
    lance = next((lc for lc in lances if lc.pavimento_id == pavimento_id), lances[0] if lances else None)
    return [list(contorno_do_pilar(pilar, lance))] if lance is not None and getattr(lance, "perfil", "") else []


def com_o_trelicado_inteiro(edificio, ids) -> list[str]:
    """`ids` com as outras barras do pilar treliçado de cada banzo escolhido na planta."""
    mais = [i for q in pilares_trelicados(edificio)[0] if q.banzos[0].id in ids for i in sorted(q.ids)]
    return list(dict.fromkeys([*ids, *mais]))


def trocar_id(ident: str, mapa: dict[str, str], padrao: str = "") -> str:
    """O id na fundação depois de copiar: o do pilar pelo mapa e o do pilar treliçado pelo id da macro dele."""
    macro, barra, repeticao = ident.rpartition("|")
    return mapa.get(ident) or (f"{mapa[macro]}|{repeticao}" if barra and macro in mapa else padrao)


def fundacoes_sem(edificio, ids: set[str]) -> list[tuple]:
    """[(pavimento, tipo, a fundação, a cópia sem os pilares `ids`)] das que os têm: a base fica, sem o pilar treliçado que saiu."""
    saida = []
    for pav in edificio.pavimentos if ids else ():
        for tipo, lista in (("BlocoEstacas", pav.blocos), ("Sapata", pav.sapatas), ("Tubulao", pav.tubuloes)):
            for f in lista:
                if ids.intersection(f.pilares):
                    depois = copy.deepcopy(f)
                    depois.pilares = [i for i in f.pilares if i not in ids]
                    saida.append((pav.id, tipo, f, depois))
    return saida


def banzos_por_pilar(edificio) -> dict[str, set[str]]:
    """{id do pilar treliçado na fundação: ids dos banzos dele}."""
    return {q.id: {b.id for b in q.banzos} for q in pilares_trelicados(edificio)[0]}


def _painel(saida: _Barras, chave: str, cantos, arranjo: str, perfil: str, par: bool = True) -> None:
    """As diagonais do quadro (pé 1, pé 2, topo 2, topo 1)."""
    a, b, c, d = cantos
    k = {"so_tracao": arranjo == X_TRACAO}
    if arranjo == V_INVERTIDO:
        pares = ((a, _entre(d, c, 0.5)), (b, _entre(d, c, 0.5)))
    elif arranjo == DIAGONAL:
        pares = ((a, c),) if par else ((b, d),)
    else:
        pares = ((a, c), (b, d))
    for j, (p, q) in enumerate(pares, 1):
        saida.por(f"{chave}.{j}" if len(pares) > 1 else chave, p, q, perfil, "Contraventamento", **k)


def _vertical(c: ConjuntoMetalico, v: dict) -> _Barras:
    a, b, topo_b, topo_a = c.pontos
    if min(math.dist(a, b), math.dist(a, topo_a), math.dist(b, topo_b)) < 0.3:
        raise ConjuntoInvalido("marque dois cantos opostos do painel")
    saida, m = _Barras(), v["modulos"]
    entre = v["travessas"] or v["arranjo"] == V_INVERTIDO
    for r, desvio in _repeticoes(v, c.normal):
        p, q, w, z = (_soma(x, (1.0, desvio)) for x in (a, b, topo_b, topo_a))
        nivel = [(_entre(p, z, k / m), _entre(q, w, k / m)) for k in range(m + 1)]
        for k in range(m):
            _painel(saida, f"{r}D{k + 1}", (*nivel[k], nivel[k + 1][1], nivel[k + 1][0]), v["arranjo"], v["perfil"], k % 2 == 0)
        for k in range(1, m + 1):
            if entre if k < m else v["topo"]:
                # as diagonais do V chegam ao meio dela: contínua ali, rotulada nas pontas
                saida.por(f"{r}T{k}", *nivel[k], v["perfil_travessa"], "Barra")
    return saida


# --- as que se apoiam em barras -------------------------------------------------------------------------------------
@dataclass
class Porticos:
    """As barras escolhidas de um pórtico e onde ele se repete, paralelo, no edifício."""
    linhas: list[tuple[Ponto3, Ponto3]]       # do ponto baixo ao alto, no pórtico de referência
    n: Ponto3                                 # horizontal, perpendicular aos pórticos
    posicoes: list[float]                     # m ao longo de `n`, em ordem; 0 é o de referência
    nos: list[list[float]]                    # de cada linha, as abscissas em que chegam outras barras, com as pontas
    apoios: list[tuple[float, float]]         # de cada linha, o trecho entre os pilares (sem o beiral)
    ids: list[str]
    barras: list[str] = field(default_factory=list)           # as que formam os pórticos, em todas as posições

    def no(self, linha: int, s: float, posicao: float) -> Ponto3:
        a, b = self.linhas[linha]
        return _soma(_entre(a, b, s / math.dist(a, b)), (posicao, self.n))


def _separados(conjuntos, base) -> tuple[set[str], set[str], set[frozenset]]:
    """As barras dos pórticos do mesmo trecho de `base`, as dos outros trechos que uma cópia separou dele (D-4244) e o lugar das que as tesouras do
    trecho dão. A tesoura leva todas as barras dela, também as que ganhou depois da cópia."""
    tesouras = [set(c.barras.values()) for c in conjuntos if c.tipo == TESOURA]

    def inteiro(ids) -> set[str]:
        ids = set(ids)
        return ids.union(*(t for t in tesouras if t & ids))
    minhas, outras = inteiro(base), set()
    trechos = [inteiro(g) for c in conjuntos for g in c.copias]
    for g in trechos:
        if g & minhas:
            minhas |= g
    for g in trechos:
        outras |= g
    # no pórtico comum aos dois trechos fica uma barra só em cada lugar, e ela pode ser da tesoura do outro
    lugares = set()
    for c in conjuntos:
        if c.tipo == TESOURA and minhas.intersection(c.barras.values()):
            try:
                lugares.update(_lugar(b) for b in gerar(c).values())
            except ConjuntoInvalido:
                pass
    return minhas, outras - minhas, lugares


def _do_trecho(posicoes: dict[float, set[str]], minhas: set[str], outras: set[str]) -> list[float]:
    """As posições do meu trecho. A do pórtico que nenhum dos dois conhece, lançado depois da cópia, é do trecho mais perto."""
    meus = [p for p, ids in posicoes.items() if ids & minhas]
    deles = [p for p, ids in posicoes.items() if ids & outras and p not in meus]
    return [p for p in posicoes if p in meus or p not in deles
            and min(abs(p - q) for q in meus) <= min((abs(p - q) for q in deles), default=math.inf)]


def porticos(barras, base, pilares=(), eixos=(), conjuntos=()) -> Porticos:
    """`barras`: as do edifício; `base`: ids escolhidos; `pilares`: (x, y) em planta; `eixos`: os da macro, que dizem de que lado se conta;
    `conjuntos`: as macros do edifício, que separam a cópia do original."""
    barras = list(barras)
    base = set(base)
    escolhidas = [b for b in barras if b.id in base and math.hypot(b.fim[0] - b.inicio[0], b.fim[1] - b.inicio[1]) > 0.3 * b.comprimento]
    if not escolhidas:
        raise ConjuntoInvalido("escolha as vigas de cobertura ou os banzos superiores de um pórtico")
    p0 = escolhidas[0]
    d = _unitario((p0.fim[0] - p0.inicio[0], p0.fim[1] - p0.inicio[1], 0.0))
    x, y = eixos or EIXOS
    como_era = d[0] * x[0] + d[1] * x[1], d[0] * y[0] + d[1] * y[1]                 # `d` antes dos giros e espelhos da macro
    if tuple(round(c, 4) for c in como_era) < (0.0, 0.0):       # o zero vem com o resto do giro e do arredondamento das barras refeitas
        d, como_era = tuple(-c for c in d), tuple(-c for c in como_era)
    n, o = (*(como_era[0] * q - como_era[1] * p for p, q in zip(x, y)), 0.0), p0.inicio

    def local(p):
        w = [x - y for x, y in zip(p, o)]
        return _escalar(w, d), p[2], _escalar(w, n)

    def lida(b):
        """((s, z) do pé, (s, z) do alto, posição) da barra paralela ao pórtico, ou None."""
        p, q = local(b.inicio), local(b.fim)
        if abs(p[2] - q[2]) > 0.05 or abs(p[0] - q[0]) < 0.05:
            return None
        p, q = (p, q) if (round(p[1], 3), p[0]) <= (round(q[1], 3), q[0]) else (q, p)
        return p[:2], q[:2], (p[2] + q[2]) / 2
    minhas = [(b, m) for b in escolhidas if (m := lida(b)) is not None and abs(m[2]) <= 0.05]
    minhas.sort(key=lambda x: min(x[1][0][0], x[1][1][0]))
    achadas: list[list[tuple[float, str]]] = [[] for _ in minhas]
    for b in barras:
        m = lida(b) if b.funcao in APOIAM or b.id in base else None
        for k, (_b, ref) in enumerate(minhas if m else ()):
            if math.dist(m[0], ref[0]) <= 0.05 and math.dist(m[1], ref[1]) <= 0.05:
                achadas[k].append((m[2], b.id))
    posicoes = sorted(p for p, _i in achadas[0] if all(any(abs(p - q) <= 0.05 for q, _i in outras) for outras in achadas[1:]))
    posicoes = [0.0 if abs(p) <= 0.05 else p for k, p in enumerate(posicoes) if k == 0 or p - posicoes[k - 1] > 0.05]
    em_cada = {p: {i for linha in achadas for q, i in linha if abs(p - q) <= 0.05} for p in posicoes}
    if any(c.copias for c in conjuntos):
        do_trecho, dos_outros, lugares = _separados(conjuntos, {b.id for b, _m in minhas})
        dos_porticos = set().union(*em_cada.values())
        posicoes = _do_trecho(em_cada, do_trecho | {b.id for b in barras if b.id in dos_porticos and _lugar(b) in lugares}, dos_outros)
    linhas = [tuple(_soma((o[0], o[1], z), (s, d)) for s, z in ref[:2]) for _b, ref in minhas]
    nos, apoios = [], []
    pontas = [p for b in barras if b.funcao not in (*bm.NAO_CRUZAM, "Terça") for p in (b.inicio, b.fim) if abs(_escalar([x - y for x, y in zip(p, o)], n)) <= PERTO]
    for a, b in linhas:
        L, eixo = math.dist(a, b), _unitario([y - x for x, y in zip(a, b)])
        dentro = [0.0, L]
        for p in pontas:
            s = _escalar([x - y for x, y in zip(p, a)], eixo)
            if 0.0 < s < L and math.dist(p, _soma(a, (s, eixo))) <= PERTO and min(abs(s - t) for t in dentro) > 0.30:
                dentro.append(s)
        nos.append(sorted(dentro))
        plano, em_planta = _unitario((eixo[0], eixo[1], 0.0)), math.hypot(eixo[0], eixo[1])
        sob = []
        for x, y in pilares:
            w = (x - a[0], y - a[1], 0.0)
            s = _escalar(w, plano)
            if abs(_escalar(w, n)) <= 0.30 and -0.30 <= s <= L * em_planta + 0.30:
                sob.append(min(L, max(0.0, s / em_planta)))
        apoios.append((min(sob) if sob and min(sob) < L / 3 else 0.0, max(sob) if sob and max(sob) > 2 * L / 3 else L))
    return Porticos(linhas, n, posicoes, nos, apoios, [b.id for b, _m in minhas], sorted({i for p in posicoes for i in em_cada[p]}))


def _normal_da_agua(linha, n) -> Ponto3:
    v = bm._vetorial([y - x for x, y in zip(*linha)], n)  # noqa: SLF001
    v = _unitario(v)
    return v if v[2] >= 0 else tuple(-c for c in v)


def _tercas(c: ConjuntoMetalico, v: dict, g: Porticos) -> _Barras:
    if len(g.posicoes) < 2:
        raise ConjuntoInvalido("as terças precisam de dois pórticos paralelos com as mesmas barras")
    tercas: list[dict] = []
    for k, (a, b) in enumerate(g.linhas):
        L = math.dist(a, b)
        s = g.nos[k] if v["posicao"] == NOS else [L * i / _partes(L, v["espacamento"]) for i in range(_partes(L, v["espacamento"]) + 1)]
        rampa = math.hypot(b[0] - a[0], b[1] - a[1]) / L
        for i, x in enumerate(s):
            faixa = ((x - s[i - 1]) / 2 if i else 0.0) + ((s[i + 1] - x) / 2 if i + 1 < len(s) else 0.0)
            p, normal = g.no(k, x, 0.0), _normal_da_agua((a, b), g.n)
            mesma = next((t for t in tercas if math.dist(t["p"], p) <= 0.05), None)          # a da cumeeira serve às duas águas
            if mesma is None:
                tercas.append({"p": p, "normal": normal, "inclinada": faixa, "planta": faixa * rampa})
            else:
                mesma["normal"] = _unitario(_soma(mesma["normal"], (1.0, normal)))
                mesma["inclinada"] += faixa
                mesma["planta"] += faixa * rampa
    saida, x = _Barras(), g.posicoes
    vaos = [(x[0], x[-1])] if v["apoio"] == "Contínuas" else list(zip(x, x[1:]))
    for k, t in enumerate(tercas, 1):
        for j, (p, q) in enumerate(vaos, 1):
            p, q = p - (v["balanco"] if j == 1 else 0.0), q + (v["balanco"] if j == len(vaos) else 0.0)
            solta = v["apoio"] != "Contínuas"
            saida.por(f"{k}.{j}" if len(vaos) > 1 else str(k), _soma(t["p"], (p, g.n)), _soma(t["p"], (q, g.n)), v["perfil"], "Terça",
                      (solta, solta), t["normal"], carga_permanente=round(v["permanente"] * t["inclinada"], 6),
                      carga_variavel=round(v["variavel"] * t["planta"], 6))
    return saida


def _vaos_escolhidos(v: dict, total: int) -> list[int]:
    if v["vaos"] == TODOS:
        return list(range(total))
    if v["vaos"] == EXTREMOS:
        return sorted({0, total - 1})
    try:
        lista = sorted({int(t) - 1 for t in str(v["lista"]).replace(",", ";").split(";") if t.strip()})
    except ValueError:
        raise ConjuntoInvalido("Quais vãos: escreva números, como 1;4") from None
    if not lista or lista[0] < 0 or lista[-1] >= total:
        raise ConjuntoInvalido(f"Quais vãos: de 1 a {total}")
    return lista


def _cobertura(c: ConjuntoMetalico, v: dict, g: Porticos) -> _Barras:
    if len(g.posicoes) < 2:
        raise ConjuntoInvalido("o contraventamento precisa de dois pórticos paralelos com as mesmas barras")
    saida = _Barras()
    for vao in _vaos_escolhidos(v, len(g.posicoes) - 1):
        p, q = g.posicoes[vao], g.posicoes[vao + 1]
        for k in range(len(g.linhas)):
            s0, s1 = g.apoios[k]
            nos = sorted({s0, s1, *(s for s in g.nos[k] if s0 + 0.3 < s < s1 - 0.3)})
            n = v["paineis"] or max(1, round((s1 - s0) / (q - p)))
            cortes = [s0 + (s1 - s0) * i / n for i in range(n + 1)]
            if len(nos) > n:                              # nos nós da treliça, para a força não entrar no meio do banzo
                cortes = sorted({min(nos, key=lambda s, x=x: abs(s - x)) for x in cortes})
            for i, (s, t) in enumerate(zip(cortes, cortes[1:]), 1):
                nome = f"{vao + 1}{chr(65 + k)}{i}"
                _painel(saida, f"D{nome}", (g.no(k, s, p), g.no(k, s, q), g.no(k, t, q), g.no(k, t, p)), v["arranjo"], v["perfil"], i % 2 == 1)
            for i, s in enumerate(cortes if v["escoras"] else (), 1):
                a, b = g.no(k, s, p), g.no(k, s, q)
                if not any(math.dist(a, x.inicio) <= PERTO and math.dist(b, x.fim) <= PERTO for x in saida.values()):
                    saida.por(f"E{vao + 1}{chr(65 + k)}{i}", a, b, v["perfil_escora"], "Barra")
    return saida


def entorno(edificio) -> dict:
    """O que `gerar` lê do edifício além das barras."""
    vigas = [(p, q, i.cota, v.h) for i in edificio.instancias() for pav in edificio.pavimentos if pav.id == i.pavimento_id
             for v in pav.vigas for p, q in zip(v.pontos, v.pontos[1:])]
    prumos = dict.fromkeys((round(b.inicio[0], 3), round(b.inicio[1], 3)) for b in edificio.barras_metalicas      # as barras «Pilar» (D-3180)
                           if b.funcao == bm.PILAR and math.dist(b.inicio[:2], b.fim[:2]) <= PERTO)
    return {"pilares": [*((p.x, p.y) for p in edificio.pilares), *prumos], "vigas": vigas, "base": min((i.cota for i in edificio.instancias()), default=0.0),
            "conjuntos": edificio.conjuntos_metalicos}


def gerar(conjunto: ConjuntoMetalico, barras=(), pilares=(), vigas=(), base: float = 0.0, conjuntos=()) -> dict[str, bm.BarraMetalica]:
    """Chave → barra, sem nome. Do edifício: `barras`; (x, y) dos pilares; (ponta, ponta, cota do topo, altura) das vigas; cota do nível mais
    baixo; e as macros."""
    v = conferir(conjunto.tipo, conjunto.parametros)
    if conjunto.tipo in ENCOSTAM:
        from estructo.modelo import macros_secundarias as ms
        minhas = set(conjunto.barras.values())
        outras = [b for b in barras if b.id not in minhas]
        if conjunto.tipo == FECHAMENTO and len(conjunto.pontos) != 4:
            raise ConjuntoInvalido("faltam pontos")
        saida = (ms.correntes(conjunto, v, outras, [set(c.barras.values()) for c in conjuntos if c.tipo == TERCAS])
                 if conjunto.tipo == CORRENTES else ms.maos(conjunto, v, outras, pilares, conjuntos)
                 if conjunto.tipo == MAOS else ms.fechamento(conjunto, v, outras, pilares, vigas, base))
    elif conjunto.tipo in POR_BARRAS:
        minhas = set(conjunto.barras.values())
        g = porticos([b for b in barras if b.id not in minhas], conjunto.base, pilares, conjunto.eixos, conjuntos)
        saida = {TERCAS: _tercas, COBERTURA: _cobertura}[conjunto.tipo](conjunto, v, g)
    else:
        if len(conjunto.pontos) != (4 if conjunto.tipo == VERTICAL else 2):
            raise ConjuntoInvalido("faltam pontos")
        saida = {TESOURA: _tesoura, PILAR: _pilar, VERTICAL: _vertical}[conjunto.tipo](conjunto, v)
    if not saida:
        raise ConjuntoInvalido("nenhuma barra com estes parâmetros")
    return saida


def painel_da_vista(vista, a, b) -> list[Ponto3]:
    """Os quatro cantos (pé 1, pé 2, topo 2, topo 1) do retângulo da vista com `a` e `b` em cantos opostos."""
    (xa, ya, _), (xb, yb, _) = vista.no_plano(a), vista.no_plano(b)
    x0, x1, y0, y1 = min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb)
    return [vista.no_espaco(x, y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


# --- no edifício ----------------------------------------------------------------------------------------------------
def porticos_paralelos(vista, pilares) -> tuple[int, float] | None:
    """(quantos, afastamento) dos alinhamentos de pilares iguais ao da vista e a passo constante, contando o dela; None quando a vista não está
    numa ponta deles. É só a sugestão do painel."""
    if abs(vista.normal[2]) > 1e-6:
        return None
    grupos: dict[float, set[float]] = {}
    for p in pilares:
        u, _z, d = vista.no_plano((p.x, p.y, vista.origem[2]))
        chave = next((k for k in grupos if abs(k - d) <= PERTO), d)
        grupos.setdefault(chave, set()).add(u)
    aqui = next((g for k, g in grupos.items() if abs(k) <= PERTO), ())
    if len(aqui) < 2:
        return None
    pontas = (min(aqui), max(aqui))
    iguais = sorted((k for k, g in grupos.items() if abs(k) > PERTO and all(any(abs(u - v) <= PERTO for v in g) for u in pontas)), key=abs)
    if not iguais or iguais[0] * iguais[-1] < 0 or any(k * iguais[0] < 0 for k in iguais):
        return None
    passo = iguais[0]
    quantos = 1
    while quantos <= len(iguais) and abs(iguais[quantos - 1] - passo * quantos) <= PERTO:
        quantos += 1
    return quantos, round(passo, 3)


def da_barra(edificio, ident: str) -> ConjuntoMetalico | None:
    return next((c for c in edificio.conjuntos_metalicos if ident in c.barras.values()), None)


def proximo_nome(edificio, tipo: str) -> str:
    usados, k = {c.nome for c in edificio.conjuntos_metalicos}, 1
    while f"{PREFIXOS[tipo]}{k}" in usados:
        k += 1
    return f"{PREFIXOS[tipo]}{k}"


def inteiros(edificio, ids) -> list[str]:
    """Os ids das macros com todas as barras que ainda existem em `ids`: elas acompanham o que se faz com as barras."""
    ids = set(ids)
    existem = {b.id for b in edificio.barras_metalicas} if edificio.conjuntos_metalicos else set()
    return [c.id for c in edificio.conjuntos_metalicos
            if c.id not in ids and (vivas := existem.intersection(c.barras.values())) and vivas <= ids]


def _nome_da_barra(conjunto: str, chave: str) -> str:
    r, _, resto = chave.rpartition("|")
    return f"{conjunto}{'.' + r if r else ''}-{resto}"


def _lugar(b) -> frozenset:
    return frozenset(tuple(round(c, 2) + 0.0 for c in p) for p in (b.inicio, b.fim))


def _encosta(minhas, outras) -> bool:
    """Se a ponta de uma de `minhas` está sobre uma de `outras`, ou a até meia altura do perfil dela (a mão-francesa na mesa)."""
    if not minhas or not outras:
        return False
    import numpy as np

    from estructo.modelo.perfis_metalicos import catalogo
    p = np.array([q for b in minhas for q in (b.inicio, b.fim)])[:, None, :]
    a, u = np.array([b.inicio for b in outras]), np.array([np.subtract(b.fim, b.inicio) for b in outras])
    folga = np.array([PERTO + (catalogo()[b.perfil].h / 2000 if b.perfil in catalogo() else 0.0) for b in outras])
    t = np.clip(((p - a) * u).sum(axis=2) / (u * u).sum(axis=1), 0.0, 1.0)
    return bool((np.linalg.norm(p - a - t[..., None] * u, axis=2) <= folga).any())


def _a_mesma(tipo: str, chave: str) -> str:
    """A chave da mesma barra quando a macro passa de uma para várias repetições, ou a terça de um para vários vãos, e na volta: ela continua a
    mesma, com o que se apoia nela."""
    if tipo == TERCAS:
        return chave[:-2] if chave.endswith(".1") else f"{chave}.1"
    return chave[2:] if chave.startswith("1|") else f"1|{chave}"


def _porticos_de(c: ConjuntoMetalico, barras: dict) -> set:
    """O lugar das barras da macro que recebem terça e das terças: muda com o número e o afastamento das repetições, mesmo que a primeira, em que as
    outras macros se apoiam, fique como estava."""
    return {_lugar(barras[i]) for i in c.barras.values() if i in barras and barras[i].funcao in (*APOIAM, "Terça")}


def _lidos_dos_porticos(c: ConjuntoMetalico, barras: dict, conjuntos, sem=()) -> tuple | None:
    """O que a macro lê dos pórticos em que se apoia: onde eles estão e, quando ela se lança pelos nós, as abscissas em que outras barras chegam a
    eles. Muda com o painel e o treliçado da tesoura mesmo que os banzos, em que ela se apoia, fiquem como estavam."""
    if c.tipo not in (TERCAS, COBERTURA, MAOS):
        return None
    minhas = {*c.barras.values(), *sem}
    try:
        g = porticos([b for i, b in barras.items() if i not in minhas], c.base, (), c.eixos, conjuntos)
    except ConjuntoInvalido:
        return None
    pelos_nos = c.tipo == COBERTURA or c.tipo == TERCAS and c.parametros.get("posicao", NOS) == NOS
    return [round(p, 3) for p in g.posicoes], [[round(s, 3) for s in nos] for nos in g.nos] if pelos_nos else None


def marcar_copia(edificio, original: ConjuntoMetalico, copia: ConjuntoMetalico, mapa: dict[str, str]) -> None:
    """Separa os pórticos da cópia dos do original, para nenhuma das duas macros contar os da outra quando se refizer (D-4244). A macro copiada
    sem os pórticos em que se apoia continua nos do original."""
    if original.tipo not in (TERCAS, COBERTURA, MAOS) or not all(i in mapa for i in original.base):
        return
    minhas = set(original.barras.values())
    try:
        do_original = porticos([b for b in edificio.barras_metalicas if b.id not in minhas], original.base, (), original.eixos,
                               edificio.conjuntos_metalicos).barras
    except ConjuntoInvalido:
        return
    copia.copias = [*original.copias[:-1], do_original, [mapa[i] for i in do_original if i in mapa]]


def _virar_como(feitas: dict, pares: dict, minhas, antes: dict) -> None:
    """Põe a seção das barras refeitas para o lado em que o giro e o espelho da planta puseram as que já estavam no edifício (`minhas`): a macro as
    gera pelo sentido dos pontos dela (D-4242). O quanto cada uma foi virada se mede contra `antes`, as barras da macro como ela estava: o sentido
    que muda com os parâmetros é da macro, e não conta. `pares`: chave → a barra que a refeita continua, ou None."""
    antes = {_lugar(b): b for b in antes.values()}
    viradas = {}                                             # id → se a deitada inverteu, ou quanto a de prumo girou
    for v in minhas:
        if (a := antes.get(_lugar(v))) is not None:
            viradas[v.id] = _giro(v.angulo - a.angulo) if bm.de_prumo(v) else bool(bm.ao_contrario(v, a))
    if not any(viradas.values()):
        return
    grupos, com_lado = {}, set()
    for v in minhas:
        if v.id in viradas and _tem_lado(v):
            grupos.setdefault((bm.de_prumo(v), v.funcao, v.perfil), set()).add(viradas[v.id])
            if not bm.de_prumo(v):
                com_lado.add(viradas[v.id])
    for k, b in feitas.items():
        de, de_pe, lado = pares[k], bm.de_prumo(b), _tem_lado(b)
        achada = de is not None and de.id in viradas and bm.de_prumo(de) == de_pe and (_tem_lado(de) or not lado)
        # a chave do montante do apoio pode passar a um do meio quando o painel muda: de lugar e perfil trocados, valem antes as outras barras
        if achada and (_lugar(de) == _lugar(b) or de.perfil == b.perfil):
            virada = viradas[de.id]
        elif lado and len(valores := grupos.get((de_pe, b.funcao, b.perfil)) or (set() if de_pe else com_lado)) == 1:
            virada = next(iter(valores))
        else:
            virada = viradas[de.id] if achada else 0
        if de_pe:
            b.angulo = _giro(b.angulo + virada)
        elif virada:
            bm.inverter(b)


def _tem_lado(b) -> bool:
    """Se a seção muda quando a barra troca as pontas; a de prumo, que também gira de um quarto de volta, muda com qualquer perfil."""
    from estructo.modelo.perfis_metalicos import catalogo
    return bm.de_prumo(b) or (b.perfil in catalogo() and catalogo()[b.perfil].forma in ("U", "Ue", "L"))


def _giro(angulo: float) -> float:
    return round(math.remainder(angulo, 2 * math.pi), 9) + 0.0


def lancar(edificio, conjunto: ConjuntoMetalico):
    """A diferença que cria a macro com as barras dela ou, se ela já está no edifício, que a refaz com os parâmetros dados. Barra igual a uma
    que já existe no lugar não entra de novo. As macros apoiadas nas barras que mudaram se refazem junto."""
    from estructo.modelo import comandos as cm
    conjunto = copy.deepcopy(conjunto)
    antigas = {b.id: b for b in edificio.barras_metalicas}
    agora = dict(antigas)                                 # id → barra depois do comando
    do_edificio = entorno(edificio)
    trocados: dict[str, ConjuntoMetalico] = {}

    def _de_antes(ident: str) -> dict:
        """As barras que a macro dá sem a mudança deste comando, para saber o quanto as do edifício foram giradas."""
        try:
            return gerar(next(c for c in edificio.conjuntos_metalicos if c.id == ident), antigas.values(), **entorno(edificio))
        except (StopIteration, ConjuntoInvalido):
            return {}

    def refazer(c: ConjuntoMetalico, sem: set[str] = frozenset()) -> None:
        """`sem`: as barras que ainda vão se refazer neste comando, depois desta macro."""
        do_edificio["conjuntos"] = [trocados.get(x.id, x) for x in edificio.conjuntos_metalicos]
        feitas = gerar(c, [b for i, b in agora.items() if i not in sem], **do_edificio)
        meus = set(c.barras.values())
        nomes = {b.nome for i, b in agora.items() if i not in meus}
        ocupados = {_lugar(b) for i, b in agora.items() if i not in meus and i not in sem}
        novas: dict[str, str] = {}
        # MET.32: a posição dada às barras fica, a de cada lugar no lugar dela, mesmo se o espelho trocou a ordem das barras (D-4241); a barra
        # nova segue a das que já estavam, se for uma só
        minhas = {k: antigas[i] for k, i in c.barras.items() if i in antigas}
        no_lugar = {_lugar(v): v for v in minhas.values()}
        velhas = {k: minhas.get(k) or minhas.get(_a_mesma(c.tipo, k)) for k in feitas}
        pares = {k: no_lugar.get(_lugar(b), velhas[k]) for k, b in feitas.items()}
        _virar_como(feitas, pares, minhas.values(), _de_antes(c.id) if minhas else {})
        comuns = {bm.posicao_de(v)[:4] for v in minhas.values()}
        comum = dict(zip(bm.POSICAO, comuns.pop())) if len(comuns) == 1 else {}
        for chave, b in feitas.items():
            if _lugar(b) in ocupados:
                continue
            velha, de = velhas[chave], pares[chave]
            b.id, b.revisao = (velha.id, velha.revisao) if velha is not None else (b.id, 0)
            for campo, valor in ({k: getattr(de, k) for k in bm.POSICAO} if de is not None else comum).items():
                setattr(b, campo, valor)
            b.grupo_perfil = velha.grupo_perfil if velha is not None else ""        # MET.21h: refazer a macro não desfaz o grupo
            b.nome = _nome_da_barra(c.nome, chave)
            while b.nome in nomes:
                b.nome += "'"
            novas[chave] = b.id
        if not novas:
            raise ConjuntoInvalido("todas as barras desta macro já existem no lugar")
        for i in meus - set(novas.values()):
            agora.pop(i, None)
        agora.update((feitas[k].id, feitas[k]) for k in novas)
        c.barras = novas
        trocados[c.id] = c

    def mudou_embaixo(c: ConjuntoMetalico, sem: set[str]) -> bool:
        """Se a macro em que `c` se apoia mudou de pórticos ou de nós, mesmo com as barras da base no lugar."""
        embaixo = [x for x in edificio.conjuntos_metalicos if c.tipo in POR_BARRAS and x.id in trocados and set(c.base).intersection(x.barras.values())]
        return any(_porticos_de(x, antigas) != _porticos_de(trocados[x.id], agora) for x in embaixo) or bool(embaixo) and (
            _lidos_dos_porticos(c, antigas, edificio.conjuntos_metalicos, sem)
            != _lidos_dos_porticos(c, agora, [trocados.get(x.id, x) for x in edificio.conjuntos_metalicos], sem))
    try:
        conjunto.parametros = conferir(conjunto.tipo, conjunto.parametros)
        refazer(conjunto)
        em_ordem = sorted(edificio.conjuntos_metalicos, key=lambda c: c.tipo in ENCOSTAM)
        for k, outro in enumerate(em_ordem):
            if outro.id == conjunto.id:
                continue
            # as terças e o contraventamento que ainda vão se refazer: as barras de antes não contam como nó nem ocupam o lugar
            seguintes = [c for c in em_ordem[k + 1:] if c.tipo in (TERCAS, COBERTURA)] if outro.tipo in (TERCAS, COBERTURA) else []
            delas = {i for c in seguintes for i in c.barras.values()}
            depois = {i for c in seguintes if mudou_embaixo(c, delas) for i in c.barras.values()}
            if outro.tipo in ENCOSTAM:
                minhas = set(outro.barras.values())
                sairam = [b for i, b in antigas.items() if i not in minhas and (i not in agora or _lugar(agora[i]) != _lugar(b))]
                mudou = _encosta([antigas[i] for i in minhas if i in antigas], sairam)
            else:
                mudou = any(antigas.get(i) != agora.get(i) for i in outro.base)
            if mudou or mudou_embaixo(outro, depois):
                try:
                    refazer(copy.deepcopy(outro), depois)
                except ConjuntoInvalido as erro:
                    raise ConjuntoInvalido(f"{outro.nome}: {erro}") from None
    except ConjuntoInvalido as erro:
        raise cm.ComandoRecusado(str(erro)) from None
    existentes = {c.id: c for c in edificio.conjuntos_metalicos}
    novo = conjunto.id not in existentes
    criados = [cm.Entrada(b.id, "BarraMetalica", "", len(antigas) + k, b)
               for k, b in enumerate(b for i, b in agora.items() if i not in antigas)]
    if novo:
        criados.append(cm.Entrada(conjunto.id, "ConjuntoMetalico", "", len(existentes), conjunto))
    alterados = [cm.Entrada(i, "BarraMetalica", "", antes=copy.deepcopy(antigas[i]), depois=b)
                 for i, b in agora.items() if i in antigas and b != antigas[i]]
    alterados += [cm.Entrada(i, "ConjuntoMetalico", "", antes=copy.deepcopy(existentes[i]), depois=c)
                  for i, c in trocados.items() if i in existentes and c != existentes[i]]
    if conjunto.tipo == PILAR and not novo:                  # menos repetições: a fundação das que saíram fica sem pilar
        sairam = {f"{conjunto.id}|{r + 1}" for r in range(conjunto.parametros["quantidade"], existentes[conjunto.id].parametros.get("quantidade", 1))}
        alterados += [cm.Entrada(f.id, t, p, antes=copy.deepcopy(f), depois=d) for p, t, f, d in fundacoes_sem(edificio, sairam)]
    apagados = [cm.Entrada(b.id, "BarraMetalica", "", k, b) for k, b in enumerate(edificio.barras_metalicas) if b.id not in agora]
    return cm.Diferenca(f"{'Criar' if novo else 'Alterar'} {conjunto.nome}", edificio.id, criados=tuple(criados), alterados=tuple(alterados),
                        apagados=tuple(apagados))


def transladar(c: ConjuntoMetalico, dx: float, dy: float) -> None:
    c.pontos = [(p[0] + dx, p[1] + dy, p[2]) for p in c.pontos]


EIXOS = ((1.0, 0.0), (0.0, 1.0))


def transformar_em_planta(c: ConjuntoMetalico, ponto) -> None:
    o = ponto((0.0, 0.0))
    c.pontos = [(*ponto(p[:2]), p[2]) for p in c.pontos]
    if c.tipo in POR_BARRAS:
        c.eixos = tuple(tuple(round(q - w, 12) + 0.0 for q, w in zip(ponto(e), o)) for e in c.eixos or EIXOS)
        c.eixos = () if c.eixos == EIXOS else c.eixos
    for nome in ("u", "normal"):
        w = getattr(c, nome)
        q = ponto(w[:2])
        setattr(c, nome, (q[0] - o[0], q[1] - o[1], w[2]))


def construir_conjunto(dados: dict, construir) -> ConjuntoMetalico:
    dados = {**dados, **{k: tuple(dados[k]) for k in ("u", "normal") if isinstance(dados.get(k), list)}}
    if isinstance(dados.get("pontos"), list):
        dados["pontos"] = [tuple(p) if isinstance(p, list) else p for p in dados["pontos"]]
    dados["eixos"] = tuple(tuple(p) for p in dados.get("eixos") or ())
    return construir(ConjuntoMetalico, dados, "macro")


def validar_conjuntos(conjuntos) -> list[str]:
    erros, vistos = [], set()
    for c in conjuntos:
        nome = c.nome if isinstance(c.nome, str) and c.nome.strip() else "Macro sem nome"
        if nome in vistos:
            erros.append(f"duas macros com o nome {nome}.")
        vistos.add(nome)
        if c.tipo not in TIPOS:
            erros.append(f"{nome}: tipo de macro desconhecido.")
        elif not all(isinstance(p, tuple) and len(p) == 3 and all(isinstance(x, (int, float)) and math.isfinite(x) for x in p)
                     for p in (*c.pontos, c.u, c.normal)):
            erros.append(f"{nome}: pontos inválidos.")
    return erros
