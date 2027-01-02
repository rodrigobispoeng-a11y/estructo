"""Chapas, parafusos e soldas da estrutura metálica (MET.25, pedido do Eng. Rodrigo de 25/12/2026). Sem Qt.

Duas distinções, com os nomes dos modeladores de fabricação:

* peça simples × peça composta: como a própria peça é feita. Simples sai de um laminado, de um dobrado ou de uma chapa só; composta é o
  perfil soldado de três chapas (CS, CVS, VS) ou as peças unidas por uma solda marcada «Peça composta».
* peça individual (single part) × conjunto (multiple part): o que sai da fábrica. Individual é a chapa, o perfil ou o parafuso; conjunto é a
  peça principal com o que se solda nela na fábrica, com uma marca só.

As soldas são o único dado guardado: os conjuntos saem delas (`conjuntos`), por isso não há lista de conjunto para ficar vencida. A solda de
obra une as peças na montagem e não faz conjunto. Tudo fica no edifício, fora da assinatura do cálculo: o peso das chapas não entra no
pórtico (D-3201) e a resistência das soldas não é verificada aqui (D-3200).
"""
from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field, replace

from estructo.aco.materiais import ELETRODOS as DOS_ELETRODOS
from estructo.aco.materiais import NomesDosMeios
from estructo.modelo.elementos import _novo_id
from estructo.modelo.vistas_trabalho import Ponto3, escalar, vetorial

Ponto2 = tuple[float, float]
DENSIDADE = 7850.0               # kg/m³
CENTRADA, FRENTE, ATRAS = "Centrada", "À frente", "Atrás"
POSICOES = (CENTRADA, FRENTE, ATRAS)
FABRICA, COMPOSTA, OBRA = "Conjunto de fábrica", "Peça composta", "Solda de obra"
UNIOES = (FABRICA, COMPOSTA, OBRA)
FILETE, TOTAL, PARCIAL = "Filete", "Penetração total", "Penetração parcial"
TIPOS_DE_SOLDA = (FILETE, TOTAL, PARCIAL)
CONTORNO, DOIS_LADOS, UM_LADO = "Todo o contorno", "Dois lados", "Um lado"
AO_LONGO, TRES_LADOS = "Dois lados, ao longo do perfil", "Três lados, sem o do vão"           # MET.14l2h: a chapa de um perfil a outro (D-4278)
LADOS = (CONTORNO, DOIS_LADOS, UM_LADO, AO_LONGO, TRES_LADOS)
ELETRODOS = NomesDosMeios(DOS_ELETRODOS, ("E70XX", "E60XX", "E80XX"))
SIMPLES = "Simples"                                  # a classe da peça; a outra é «Composta»
CLASSE_COMPOSTA = "Composta"
PILAR, VIGA, BARRA, CHAPA = "Pilar", "Viga", "Barra", "Chapa"
ESPESSURA_MAXIMA = 300.0         # mm
PEDACO_MAXIMO = 2000.0           # mm, do pedaço de perfil
PARAFUSO, GANCHO, PARABOLT, QUIMICO, COM_PLACA = "Parafuso", "Gancho em J", "Parabolt", "Químico", "Reto com porca embutida"
FURO = "Furo"                                    # AS.7d: o grupo só abre os furos, sem parafuso
CHUMBADORES = (GANCHO, COM_PLACA, PARABOLT, QUIMICO)         # MET.28; os nomes e as contas de cada um, em `aco.ancoragem`
LADO_MINIMO = 0.010              # m
BISEL_MAXIMO = 60.0              # graus, do esquadro
CHANFRO_NA_FRENTE, CHANFRO_ATRAS, CHANFRO_NOS_DOIS = "Frente", "Atrás", "Dois lados"
FACES_DO_CHANFRO = (CHANFRO_NA_FRENTE, CHANFRO_ATRAS, CHANFRO_NOS_DOIS)
# AS.5: a grade de piso eletrofundida: barra portante (altura × espessura) / passo das portantes × passo das de ligação, em mm (D-3632)
GRADES = tuple(f"{h} × {t} / 30 × 100" for h, t in ((20, 3), (25, 3), (25, 5), (30, 3), (30, 5), (40, 5)))
LIGACAO_DA_GRADE = 6.0           # mm: o lado da barra de ligação, faceada em cima
# AS.6: a chapa xadrez pela espessura da base, em mm, com o peso de tabela, que já traz o relevo, em kg/m² (D-3661)
XADREZ = {3.0: 27.0, 4.75: 41.0, 6.3: 54.0, 8.0: 68.0, 9.5: 81.0}


def medidas_da_grade(grade: str) -> tuple[float, float, float, float]:
    """mm: altura e espessura da barra portante, passo delas e passo das barras de ligação."""
    barra, malha = grade.split(" / ")
    return (*map(float, barra.split(" × ")), *map(float, malha.split(" × ")))


def altura_da_grade(grade: str) -> float:
    return medidas_da_grade(grade)[0]


def cheio_da_grade(grade: str) -> float:
    """O volume de aço sobre o da caixa. O trecho da barra de ligação dentro da portante conta uma vez só."""
    h, t, passo, ligacao = medidas_da_grade(grade)
    return t / passo + (1.0 - t / passo) * LIGACAO_DA_GRADE ** 2 / ligacao / h


# AS.11c: a madeira folhosa pela classe, NBR 7190-1:2022: a densidade aparente a 12 % de umidade, kg/m³
MADEIRAS = {"D20": 500.0, "D30": 625.0, "D40": 750.0, "D50": 850.0, "D60": 1000.0}
_MADEIRA = "Madeira "


def nome_da_madeira(classe: str) -> str:
    """O que a prancha tem no lugar do aço."""
    return _MADEIRA + classe


def classe_da_madeira(material: str) -> str:
    classe = material.removeprefix(_MADEIRA)
    return classe if classe != material and classe in MADEIRAS else ""


def nome_da_barra_chata(altura: float, t: float) -> str:
    from estructo.unidades import formatar_numero as fn
    return " × ".join(fn(x, 0 if abs(x - round(x)) < 0.005 else 2) for x in (altura, t))


@dataclass
class ChapaMetalica:
    """Uma chapa em qualquer posição: o contorno no plano (origem, u, v), a espessura e os furos."""
    nome: str = "C1"
    id: str = field(default_factory=_novo_id)
    origem: Ponto3 = (0.0, 0.0, 0.0)
    u: Ponto3 = (1.0, 0.0, 0.0)                      # unitários e perpendiculares; a normal, u × v, é o lado da frente
    v: Ponto3 = (0.0, 0.0, 1.0)
    contorno: list[Ponto2] = field(default_factory=lambda: [(0.0, 0.0), (0.2, 0.0), (0.2, 0.2), (0.0, 0.2)])      # m
    espessura: float = 9.5                           # mm
    aco: str = "ASTM A36"
    furos: list = field(default_factory=list)        # [(x m, y m, ø mm)], além dos que os parafusos abrem
    posicao: str = CENTRADA                          # da espessura, em relação ao plano
    # AS.7. Com dobras, o contorno, os furos e tudo abaixo ficam na chapa aberta (`geometria.chapa_dobrada`)
    dobras: list = field(default_factory=list)       # [(x1 m, y1 m, x2 m, y2 m, ângulo °, raio interno mm)]: dobra o lado esquerdo, + para a frente
    bordas: list = field(default_factory=list)       # chanfros de solda: [(lado do contorno, ângulo °, nariz mm, face)]
    oblongos: list = field(default_factory=list)     # [(x m, y m, largura mm, comprimento mm, ângulo ° a partir de u)]
    # AS.7b: a boca cônica de um furo, dele ou de um parafuso: [(x m, y m, ø da boca mm, ângulo do cone °, face)]. Sem furo ali, não faz nada
    escareados: list = field(default_factory=list)
    aberturas: list = field(default_factory=list)    # MET.42b: [contorno, ...] em m, dos vazios que não são furos: o recorte que não chega à borda
    revisao: int = 0
    biseis: list = field(default_factory=list)       # MET.25m: [(lado, graus)]; o lado k vai do ponto k ao seguinte; positivo: a borda avança na frente e recua atrás (D-4001)
    grade: str = ""                                  # AS.5: uma de `GRADES`: o painel de grade, com as barras portantes ao longo de `u`
    xadrez: bool = False                             # AS.6: o piso com relevo na face da frente; a espessura, uma de `XADREZ`, é a da base
    # AS.6e: mm, a chapa da tira curvada em arco. O contorno é o arco visto pela borda da tira, e `espessura`, a largura dela
    calandrada: float = 0.0
    barra: str = ""                                  # AS.10: a barra chata que faz as vezes da chapa (`nome_da_barra_chata`), curvada ou reta
    perfil: str = ""                                 # MET.28d: um pedaço de perfil, como a cantoneira de ligação; o contorno é a seção e a espessura, o comprimento
    concreto: float = 0.0                            # AS.11g: mm de enchimento em cima do piso da bandeja, que fica deitada; não é aço nem peça de fábrica
    aba: float = 0.0                                 # m, por fora: a chapa se dobra a 90° em x = 0, para o lado da espessura (AS.9u4); 0, plana
    esticador: str = ""                              # MET.39b: a peça comprada pronta que este contorno representa: o diâmetro do esticador (`esticadores.ESTICADORES`) ou a peça do cabo (`cabos.pecas`)

    @property
    def normal(self) -> Ponto3:
        return vetorial(self.u, self.v)

    @property
    def parede(self) -> float:
        """mm, da chapa de que ela sai."""
        return self.calandrada or self.espessura

    @property
    def arco(self) -> tuple[float, float]:
        """(raio de fora em m, ângulo em rad) da tira curvada. O contorno é o arco de fora seguido do de dentro, de volta, e as duas pontas apontam
        para o centro."""
        m = len(self.contorno) // 2
        (a, b), (c, d) = (self.contorno[0], self.contorno[-1]), (self.contorno[m - 1], self.contorno[m])
        if m >= 5:                                                    # por três cantos do arco; as pontas podem estar no meio de um lado
            p, q, r = (self.contorno[k] for k in (1, m // 2, m - 2))
            x, y, z, w = q[0] - p[0], q[1] - p[1], r[0] - p[0], r[1] - p[1]
            det, g, h = 2 * (x * w - y * z), x * x + y * y, z * z + w * w
            if abs(det) < 1e-12:
                return 0.0, 0.0                                       # não é um arco
            centro = p[0] + (w * g - y * h) / det, p[1] + (x * h - z * g) / det
        else:                                                         # poucos lados: onde as duas pontas se encontram
            u, v = (b[0] - a[0], b[1] - a[1]), (d[0] - c[0], d[1] - c[1])
            det = u[0] * v[1] - u[1] * v[0]
            if abs(det) < 1e-12:
                return 0.0, 0.0
            k = ((c[0] - a[0]) * v[1] - (c[1] - a[1]) * v[0]) / det
            centro = a[0] + k * u[0], a[1] + k * u[1]
        fora = [(x - centro[0], y - centro[1]) for x, y in self.contorno[:m]]
        giro = sum(math.atan2(p[0] * q[1] - p[1] * q[0], p[0] * q[0] + p[1] * q[1]) for p, q in zip(fora, fora[1:]))
        return max(math.hypot(*p) for p in fora), abs(giro)

    @property
    def desenvolvida(self) -> float:
        """m, da tira curvada depois de aberta, na linha do meio dela."""
        raio, giro = self.arco
        return (raio - self.calandrada / 2000.0) * giro

    @property
    def faixa(self) -> tuple[float, float]:
        """(atrás, frente) em m, ao longo da normal, a partir do plano."""
        t = self.espessura / 1000.0
        return {FRENTE: (0.0, t), ATRAS: (-t, 0.0)}.get(self.posicao, (-t / 2, t / 2))

    def ponto(self, x: float, y: float, z: float = 0.0) -> Ponto3:
        if self.dobras:
            from estructo.geometria.chapa_dobrada import aberta
            x, y, z = map(float, aberta(self).ponto(x, y, z))
        return tuple(o + x * a + y * b + z * c for o, a, b, c in zip(self.origem, self.u, self.v, self.normal))

    def normal_em(self, x: float, y: float) -> Ponto3:
        """O lado da frente neste ponto da chapa aberta."""
        if not self.dobras:
            return self.normal
        from estructo.geometria.chapa_dobrada import aberta
        n = aberta(self).quadro_em(x, y)[0][:, 2]
        return tuple(float(n[0] * a + n[1] * b + n[2] * c) for a, b, c in zip(self.u, self.v, self.normal))

    def no_plano(self, p) -> tuple[float, float, float]:
        d = [a - b for a, b in zip(p, self.origem)]
        return escalar(d, self.u), escalar(d, self.v), escalar(d, self.normal)

    @property
    def lado(self) -> int:
        """Para que lado da normal a dobrada se dobra."""
        return -1 if self.posicao == ATRAS else 1

    @property
    def outra_aba(self) -> ChapaMetalica | None:
        """A segunda aba da chapa dobrada, da face de dentro da primeira até a ponta, como chapa plana: x dela é a distância à dobra, por fora."""
        if not self.aba:
            return None
        ys, k = [y for _x, y in self.contorno], self.lado
        t = self.espessura / 1000.0
        return replace(self, u=tuple(k * c + 0.0 for c in self.normal), contorno=_caixa(t, self.aba, min(ys), max(ys)), posicao=ATRAS if k > 0 else FRENTE, furos=[], aba=0.0)

    @property
    def aberta(self) -> list[Ponto2]:
        """O contorno da chapa antes de dobrar, no plano da primeira aba; a segunda fica em x negativo."""
        if not self.aba:
            return list(self.contorno)
        xs, ys = zip(*self.contorno)
        return _caixa(self.espessura / 1000.0 - self.aba, max(xs), min(ys), max(ys))

    @property
    def nas_faces(self) -> tuple[list[Ponto2], list[Ponto2]]:
        """Os contornos nas faces de trás e da frente. O `contorno` é o do meio da espessura; com o lado em bisel, ele anda t/2·tan φ para cada lado."""
        return tuple(deslocado(self.contorno, {k: s * self.espessura / 2000.0 * math.tan(math.radians(g)) for k, g in self.biseis}) for s in (-1.0, 1.0))

    @property
    def area(self) -> float:
        """m², da chapa aberta, sem descontar os furos; as aberturas, sim."""
        return abs(_area(self.aberta)) - sum(abs(_area(a)) for a in self.aberturas)

    @property
    def cheio(self) -> float:
        """Quanto do volume da caixa é aço: 1 na chapa lisa; o relevo da xadrez passa disso. Na madeira, o peso dela sobre o do aço."""
        if self.xadrez:
            return XADREZ[self.espessura] / (self.espessura / 1000.0 * DENSIDADE)
        if self.esticador:
            from estructo.modelo import esticadores
            return esticadores.cheio(self.esticador)
        return cheio_da_grade(self.grade) if self.grade else MADEIRAS[self.madeira] / DENSIDADE if self.madeira else 1.0

    @property
    def enchimento(self) -> list[Ponto2]:
        """AS.11g: o contorno do concreto da bandeja, em m no plano dela, entre as faces de dentro das duas abas. As abas são paralelas a `u`.
        Vazio na chapa que saiu da macro e deixou de ser bandeja: inclinada ou com outras dobras."""
        if not self.concreto or abs(self.normal[2]) < 0.999 or len(self.dobras) not in (0, 2):
            return []
        t, xs = self.espessura / 1000.0, [p[0] for p in self.contorno]
        if self.dobras:                              # do piso reto às faces de dentro: o raio de cada dobra
            (a, ra), (b, rb) = sorted((d[1], (d[5] + self.espessura / 2) * math.radians(abs(d[4])) / 2000.0) for d in self.dobras)
            a, b = a + ra - self.dobras[0][5] / 1000.0, b - rb + self.dobras[-1][5] / 1000.0
            return [(min(xs), a), (max(xs), a), (max(xs), b), (min(xs), b)]
        from shapely.affinity import translate
        from shapely.geometry import Polygon
        area = Polygon(self.contorno)
        dentro = translate(area, 0.0, t).intersection(translate(area, 0.0, -t))
        return [tuple(p) for p in dentro.exterior.coords][:-1] if dentro.geom_type == "Polygon" and not dentro.is_empty else []

    @property
    def volume_de_concreto(self) -> float:
        """m³."""
        dentro = self.enchimento
        return abs(_area(dentro)) * self.concreto / 1000.0 if dentro else 0.0

    @property
    def madeira(self) -> str:
        """AS.11c: a classe da prancha de madeira, que o material diz; vazio no aço."""
        return classe_da_madeira(self.aco)

    @property
    def medidas(self) -> tuple[float, float]:
        """m, da caixa do contorno: o lado maior e o menor."""
        xs, ys = zip(*self.contorno)
        return tuple(sorted((max(xs) - min(xs), max(ys) - min(ys)), reverse=True))

    @property
    def descricao(self) -> str:
        from estructo.unidades import formatar_numero
        if self.perfil:
            return f"{self.perfil}, {formatar_numero(self.espessura, 0)} mm"
        if self.aba:
            xs, ys = zip(*self.contorno)
            t = self.espessura
            casas = next((n for n in (0, 1) if abs(t - round(t, n)) < 0.005), 2)
            return "L " + " × ".join([*(formatar_numero(1000 * x, 1 if abs(1000 * x - round(1000 * x)) > 0.05 else 0) for x in (max(xs), self.aba, max(ys) - min(ys))),
                                      formatar_numero(t, casas)])
        if self.esticador:
            from estructo.modelo.esticadores import texto
            return texto(self.esticador)
        a, b = self.medidas
        if self.calandrada:
            return "Calandrada " + " × ".join(formatar_numero(x, 1 if abs(x - round(x)) > 0.05 else 0) for x in (1000 * self.desenvolvida, self.espessura, self.calandrada))
        if self.grade:
            return f"Grade {self.grade}, {formatar_numero(1000 * a, 0)} × {formatar_numero(1000 * b, 0)}"
        if self.barra:
            return texto_da_barra_chata(self.barra, 1e6 * self.area, self.espessura)
        if self.madeira:
            return f"{self.aco}, " + " × ".join(formatar_numero(x, 0) for x in (1000 * a, 1000 * b, self.espessura))
        return ("Xadrez " if self.xadrez else "") + " × ".join(f"{formatar_numero(x, 1 if abs(x - round(x)) > 0.05 else 0)}" for x in (1000 * a, 1000 * b, self.espessura))


@dataclass
class ParafusosMetalicos:
    """Um grupo de parafusos iguais e paralelos. Cada lugar é um ponto do eixo do parafuso, junto das peças que ele prende."""
    nome: str = "PF1"
    id: str = field(default_factory=_novo_id)
    lugares: list[Ponto3] = field(default_factory=list)                    # m
    direcao: Ponto3 = (0.0, 1.0, 0.0)                # unitária, da cabeça para a porca
    diametro: str = '3/4"'
    comprimento: str = ""                            # vazio: o comercial que serve à pega (D-3161)
    classe: str = "ASTM A325"
    tipo: str = PARAFUSO                             # MET.28: ou um dos chumbadores
    embutimento: float = 0.0                         # mm, do chumbador: da face do concreto ao fundo dele
    graute: float = 0.0                              # mm, entre a chapa e o concreto
    atravessa: bool = False                          # MET.9x: aperta as duas paredes do tubo por onde passa, com o vazio no meio
    # AS.7c: [(id da peça, comprimento mm, atravessado)]: nela os furos do grupo são oblongos, ao longo do eixo do perfil ou do x da chapa
    oblongos: list = field(default_factory=list)
    furo: float = 0.0                                # AS.7d: mm, o diâmetro do furo; 0 = o padrão do parafuso
    pecas: list[str] = field(default_factory=list)   # AS.7d: só estas; vazia = todas as que estão encostadas umas nas outras ali
    # AS.7e: de onde os lugares vieram (`aplicacoes.distribuicao_de_furos`): o arranjo e as medidas dele, com os eixos `u` e `v` no espaço
    distribuicao: dict = field(default_factory=dict)
    revisao: int = 0

    def oblongo_em(self, ident: str) -> tuple[float, bool] | None:
        """(comprimento em mm, atravessado) dos furos deste grupo na peça; None quando são redondos."""
        return next(((comp, atravessado) for i, comp, atravessado in self.oblongos if i == ident), None)

    @property
    def chumbador(self) -> bool:
        return self.tipo not in (PARAFUSO, FURO)          # o lido de um arquivo traz outro nome

    @property
    def so_furo(self) -> bool:
        return self.tipo == FURO

    @property
    def largura_do_furo(self) -> float:
        """mm"""
        from estructo.aco.fabricacao import PARAFUSOS
        return self.furo or PARAFUSOS[self.diametro][1]

    def trocar_ids(self, mapa: dict[str, str]) -> None:
        """Nas cópias: as peças de que o grupo fala passam a ser as copiadas."""
        self.oblongos = [(mapa.get(i, i), *resto) for i, *resto in self.oblongos]
        self.pecas = [mapa.get(i, i) for i in self.pecas]

    def girar_direcoes(self, vetor) -> None:
        """`vetor`: direção → direção, giro ou espelho. Os lugares são de quem chama."""
        self.direcao = vetor(self.direcao)
        if self.distribuicao:
            self.distribuicao = {k: vetor(x) if k in ("u", "v") else x for k, x in self.distribuicao.items()}


@dataclass
class SoldaMetalica:
    """A solda de uma ou mais peças numa principal."""
    nome: str = "S1"
    id: str = field(default_factory=_novo_id)
    principal: str = ""
    secundarias: list[str] = field(default_factory=list)
    uniao: str = FABRICA
    tipo: str = FILETE
    perna: float = 0.0                               # mm; 0 = a mínima da NBR 8800 pela espessura das peças
    lados: str = CONTORNO
    eletrodo: str = ELETRODOS[0]
    manda: str = ""                                  # AS.2: a peça desta solda escolhida como principal do conjunto; vazia: a do programa (D-3492)
    revisao: int = 0
    trecho: float = 0.0                              # AS.6b: mm de cada trecho do filete intermitente; 0 = contínuo
    passo: float = 0.0                               # mm, de meio a meio dos trechos

    @property
    def ids(self) -> list[str]:
        return [self.principal, *self.secundarias]


class FuroAlongado(float):
    """AS.7c: o ø do furo oblongo de um perfil. Vale como número pela largura, e leva junto o `comprimento` (mm) e se ele é `atravessado` ao eixo da
    peça. Como a direção se refere à peça, o furo é o mesmo em qualquer posição dela."""
    comprimento: float
    atravessado: bool

    def __new__(cls, largura: float, comprimento: float, atravessado: bool = False):
        x = super().__new__(cls, largura)
        x.comprimento, x.atravessado = float(comprimento), bool(atravessado)
        return x

    @property
    def medidas(self) -> tuple[float, float, bool]:
        return float(self), self.comprimento, self.atravessado

    def __eq__(self, outro) -> bool:
        return isinstance(outro, FuroAlongado) and self.medidas == outro.medidas

    def __ne__(self, outro) -> bool:                         # o do float compara só a largura
        return not self == outro

    def __hash__(self) -> int:
        return hash(self.medidas)

    def __repr__(self) -> str:
        return f"{float(self):g} × {self.comprimento:g}{' atravessado' if self.atravessado else ''}"

    def __reduce__(self):
        return FuroAlongado, self.medidas


NOVOS = (ChapaMetalica, ParafusosMetalicos, SoldaMetalica)


# --- arquivo e validação ------------------------------------------------------------------------------------------------
def deslocado(contorno, para_fora: dict[int, float]) -> list[Ponto2]:
    """O contorno com alguns lados andados para fora: cada ponta deles corre na reta do lado vizinho."""
    if not any(para_fora.values()):
        return [tuple(p) for p in contorno]
    n, giro = len(contorno), 1.0 if _area(contorno) > 0 else -1.0
    retas = []
    for k, (p, q) in enumerate(zip(contorno, (*contorno[1:], contorno[0]))):
        c = math.dist(p, q)
        d = (q[0] - p[0]) / c, (q[1] - p[1]) / c
        a = para_fora.get(k, 0.0) * giro
        retas.append(((p[0] + a * d[1], p[1] - a * d[0]), d))
    saida = []
    for k, p in enumerate(contorno):
        if not para_fora.get(k) and not para_fora.get(k - 1 if k else n - 1):
            saida.append(tuple(p))
            continue
        (a, u), (b, v) = retas[k - 1], retas[k]
        t = ((b[0] - a[0]) * v[1] - (b[1] - a[1]) * v[0]) / (u[0] * v[1] - u[1] * v[0])
        saida.append((a[0] + t * u[0], a[1] + t * u[1]))
    return saida


def construir_chapa(dados: dict, construir) -> ChapaMetalica:
    dados = {**dados, **{k: tuple(dados[k]) for k in ("origem", "u", "v") if isinstance(dados.get(k), list)},
             **{k: [tuple(p) if isinstance(p, list) else p for p in dados[k]] for k in ("contorno", "furos", "dobras", "bordas", "oblongos", "escareados", "biseis")
                if isinstance(dados.get(k), list)}}
    if isinstance(dados.get("aberturas"), list):
        dados["aberturas"] = [[tuple(p) if isinstance(p, list) else p for p in a] if isinstance(a, list) else a for a in dados["aberturas"]]
    return construir(ChapaMetalica, dados, "chapa")


def construir_parafusos(dados: dict, construir) -> ParafusosMetalicos:
    dados = dict(dados)
    if isinstance(dados.get("direcao"), list):
        dados["direcao"] = tuple(dados["direcao"])
    if isinstance(dados.get("lugares"), list):
        dados["lugares"] = [tuple(p) if isinstance(p, list) else p for p in dados["lugares"]]
    if isinstance(dados.get("oblongos"), list):
        dados["oblongos"] = [tuple(p) if isinstance(p, list) else p for p in dados["oblongos"]]
    if isinstance(dados.get("distribuicao"), dict):
        dados["distribuicao"] = {k: tuple(x) if isinstance(x, list) else x for k, x in dados["distribuicao"].items()}
    return construir(ParafusosMetalicos, dados, "parafusos")


def construir_solda(dados: dict, construir) -> SoldaMetalica:
    return construir(SoldaMetalica, dados, "solda")


def _numeros(p, n: int) -> bool:
    return isinstance(p, (tuple, list)) and len(p) == n and all(isinstance(c, (int, float)) and math.isfinite(c) and abs(c) < 1e6 for c in p)


def _unitario(v) -> bool:
    return _numeros(v, 3) and abs(math.hypot(*v) - 1.0) < 1e-6


def texto_da_barra_chata(barra: str, area: float, espessura: float) -> str:
    """O nome nas listas, com o comprimento desenvolvido. `area` em mm², do contorno: na curvada, vista de cima, a `espessura` dele é a altura da
    barra; na reta, é a espessura dela mesmo."""
    from estructo.unidades import formatar_numero as fn
    altura, t = (float(x.replace(",", ".")) for x in barra.split(" × "))
    curvada = abs(espessura - altura) < abs(espessura - t)
    return f"Barra chata {barra}{', curvada' if curvada else ''}, L = {fn(area / (t if curvada else altura), 0)}"


def _erros_da_chapa(c: ChapaMetalica):
    from shapely.geometry import Polygon
    if not (_numeros(c.origem, 3) and _unitario(c.u) and _unitario(c.v) and abs(escalar(c.u, c.v)) < 1e-6):
        yield "origem", "plano inválido."
    maxima = PEDACO_MAXIMO if c.perfil else ESPESSURA_MAXIMA
    if not isinstance(c.espessura, (int, float)) or not 0.0 < c.espessura <= maxima:
        yield "espessura", f"{'comprimento' if c.perfil else 'espessura'} fora do intervalo de 0 a {maxima:.0f} mm."
    if c.perfil:
        from estructo.modelo.perfis_metalicos import catalogo
        if c.perfil not in catalogo():
            yield "perfil", f"perfil fora do catálogo ({c.perfil})."
    if c.grade and (c.grade not in GRADES or abs(c.espessura - altura_da_grade(c.grade)) > 0.01):
        yield "grade", f"grade desconhecida ou com altura trocada ({c.grade})."
    if c.xadrez and (c.grade or c.espessura not in XADREZ):
        yield "xadrez", f"chapa xadrez fora das espessuras de tabela ({c.espessura:g} mm)."
    if c.calandrada and (c.grade or c.xadrez or c.furos or not 0.0 < c.calandrada <= c.espessura):
        yield "calandrada", "a chapa curvada não leva furo, grade nem relevo, e a largura dela é maior que a espessura."
    if c.posicao not in POSICOES:
        yield "posicao", f"posição desconhecida ({c.posicao})."
    if len(c.contorno) < 3 or not all(_numeros(p, 2) for p in c.contorno):
        yield "contorno", "contorno com menos de três pontos."
    elif not Polygon(c.contorno).is_valid or min((c.desenvolvida, c.espessura / 1000.0) if c.calandrada else c.medidas) < LADO_MINIMO:
        yield "contorno", "contorno que se cruza ou com menos de 10 mm de largura."
    elif not all(_numeros(f, 3) and f[2] > 0 for f in c.furos):
        yield "furos", "furo inválido."
    elif any(not Polygon(c.contorno).contains(_disco(f)) for f in c.furos):
        yield "furos", "furo fora da chapa ou cortando a borda."
    elif not isinstance(c.aba, (int, float)) or c.aba and not _dobra_certa(c):
        yield "aba", "a chapa dobrada é um retângulo que começa na dobra, com a espessura de um lado do plano e as duas abas maiores que ela."
    elif c.aba:
        if c.biseis or trabalhada(c) or c.calandrada or c.grade or c.barra or c.perfil:
            yield "aba", "a cantoneira dobrada não aceita bisel, chanfro, furo oblongo nem outra dobra."
    elif c.biseis:
        if c.dobras or c.bordas:
            yield "biseis", "a chapa com a borda em bisel não aceita dobra nem chanfro de solda."
            return
        yield from _erros_dos_biseis(c)
        yield from _erros_do_trabalho(c)
    else:
        yield from _erros_do_trabalho(c)


def _erros_dos_biseis(c: ChapaMetalica):
    from shapely.geometry import Polygon

    from estructo.geometria.chapa_dobrada import oblongo
    n = len(c.contorno)
    if not all(_numeros(b, 2) and b[0] == int(b[0]) and 0 <= b[0] < n and 0.0 < abs(b[1]) <= BISEL_MAXIMO for b in c.biseis) or len({b[0] for b in c.biseis}) < len(c.biseis):
        yield "biseis", f"bisel num lado que não existe, repetido ou com mais de {BISEL_MAXIMO:.0f}°."
        return
    lados = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(c.contorno, (*c.contorno[1:], c.contorno[0]))]
    for k, _g in c.biseis:
        d = lados[int(k)]
        for v in (lados[int(k) - 1], lados[(int(k) + 1) % n]):
            if abs(d[0] * v[1] - d[1] * v[0]) < 0.1 * math.hypot(*d) * math.hypot(*v):
                yield "biseis", "o lado em bisel tem de fazer canto com os vizinhos."
                return
    for face in c.nas_faces:
        q = Polygon(face)
        if not q.is_valid or q.area < 0.5 * c.area:
            yield "biseis", "o bisel não cabe na chapa."
            return
        if any(not q.contains(f) for f in (*map(_disco, c.furos), *(Polygon(oblongo(*o)) for o in c.oblongos), *(Polygon(a) for a in c.aberturas if len(a) > 2))):
            yield "biseis", "o bisel corta um furo ou uma abertura da chapa."
            return


def _erros_do_trabalho(c: ChapaMetalica):
    """AS.7: dobras, chanfros de solda e furos oblongos e escareados; MET.42b: aberturas."""
    if not trabalhada(c):
        return
    from shapely.geometry import Polygon

    from estructo.geometria import chapa_dobrada as cd
    if not all(_numeros(d, 6) and 1.0 <= abs(d[4]) <= 150.0 and 0.0 <= d[5] <= 1000.0 for d in c.dobras):
        yield "dobras", "dobra com ângulo fora de 1° a 150° ou raio inválido."
        return
    if not all(_numeros(o, 5) and 0.0 < o[2] < o[3] <= 1000.0 for o in c.oblongos):
        yield "oblongos", "furo oblongo com medida inválida."
        return
    if not all(isinstance(e, tuple) and len(e) == 5 and _numeros(e[:4], 4) and 0.0 < e[2] <= 300.0 and 30.0 <= e[3] <= 150.0
               and e[4] in (CHANFRO_NA_FRENTE, CHANFRO_ATRAS) for e in c.escareados):
        yield "escareados", "furo escareado com boca, ângulo ou face inválida."
        return
    lados = [b[0] for b in c.bordas if len(b) == 4]
    if len(lados) != len(c.bordas) or len(set(lados)) != len(lados) or not all(
            isinstance(k, int) and 0 <= k < len(c.contorno) and 5.0 <= g <= 70.0 and 0.0 <= n < c.espessura and f in FACES_DO_CHANFRO for k, g, n, f in c.bordas):
        yield "bordas", "chanfro de solda com lado, ângulo ou nariz inválido."
        return
    try:
        aberta = cd.aberta(c)
        niveis = cd.niveis(c)
    except cd.DobraInvalida as erro:
        yield "dobras", f"{erro}."
        return
    inteiro = Polygon(c.contorno)
    for _z, p in niveis if not c.biseis else ():
        g = Polygon(p)
        if not g.is_valid or g.area < 1e-6 or not inteiro.buffer(1e-7).contains(g):
            yield "bordas", "o chanfro de solda come a chapa inteira num dos lados."
            return
    if c.dobras and c.bordas:
        try:
            cd.corpo(c)
        except cd.DobraInvalida as erro:
            yield "bordas", f"{erro}."
            return
    if not all(isinstance(a, list) and len(a) >= 3 and all(_numeros(p, 2) for p in a) and Polygon(a).is_valid and Polygon(a).area > 1e-6 for a in c.aberturas):
        yield "aberturas", "abertura com menos de três pontos, que se cruza ou sem área."
        return
    vazios = [Polygon(a) for a in c.aberturas]
    if any(not any(g.contains(v) and g.exterior.distance(v) > 1e-6 for g in aberta.planas) for v in vazios) or any(
            v.distance(w) < 1e-6 for k, v in enumerate(vazios) for w in vazios[:k]):
        yield "aberturas", "abertura em cima de uma dobra, fora da chapa, que chega à borda ou a outra abertura."
        return
    if vazios:
        for f in (*map(_disco, c.furos), *(Polygon(cd.oblongo(*o)) for o in c.oblongos)):
            if any(v.distance(f) < 1e-6 for v in vazios):
                yield "aberturas", "a abertura passa por um furo."
                return
    planas = [g.buffer(1e-7) for g in aberta.planas]
    for f in (*map(_disco, c.furos), *map(_disco, c.escareados), *(Polygon(cd.oblongo(*o)) for o in c.oblongos)):
        if not any(g.contains(f) for g in planas):
            yield "oblongos", "furo em cima de uma dobra, fora da chapa ou cortando a borda."
            return


def trabalhada(c: ChapaMetalica) -> bool:
    """Tem dobra, chanfro de solda, abertura ou furo que não é só redondo?"""
    return bool(c.dobras or c.bordas or c.oblongos or c.escareados or c.aberturas)


def fundo_do_escareado(furo: float, boca: float, angulo: float) -> float:
    """mm, da face da chapa ao ponto em que o cone chega ao furo."""
    return (boca - furo) / 2.0 / math.tan(math.radians(angulo / 2.0))


def _dobra_certa(c) -> bool:
    xs, ys = (sorted({round(p[k], 6) for p in c.contorno}) for k in (0, 1))
    t = c.espessura / 1000.0
    return len(c.contorno) == 4 and len(xs) == len(ys) == 2 and xs[0] == 0.0 and xs[1] > t and t < c.aba < 100.0 and c.posicao != CENTRADA


def _caixa(x0: float, x1: float, y0: float, y1: float) -> list[Ponto2]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _disco(f):
    from shapely.geometry import Point
    return Point(f[0], f[1]).buffer(f[2] / 2000.0)


def _erros_dos_parafusos(p: ParafusosMetalicos):
    from estructo.aco.fabricacao import PARAFUSOS
    if not p.lugares or not all(_numeros(q, 3) for q in p.lugares):
        yield "lugares", "grupo sem parafusos ou com posição inválida."
    if not _unitario(p.direcao):
        yield "direcao", "direção inválida."
    if p.diametro not in PARAFUSOS:
        yield "diametro", f"diâmetro fora da série ({p.diametro})."
    if p.tipo not in (PARAFUSO, FURO, *CHUMBADORES):
        yield "tipo", f"tipo de parafuso desconhecido ({p.tipo})."
    elif p.chumbador and not (0.0 < p.embutimento <= 5000.0 and 0.0 <= p.graute <= 1000.0):
        yield "embutimento", "embutimento ou graute do chumbador fora do intervalo."
    haste = PARAFUSOS[p.diametro][0] if p.diametro in PARAFUSOS and not p.so_furo else 0.0
    if not _numeros((p.furo,), 1) or p.furo and not haste < p.furo <= 500.0 or p.so_furo and not p.furo:
        yield "furo", "diâmetro do furo inválido."
    if not all(isinstance(i, str) for i in p.pecas):
        yield "pecas", "peça inválida."
    if not isinstance(p.distribuicao, dict):
        yield "distribuicao", "distribuição inválida."
    largura = p.largura_do_furo if p.diametro in PARAFUSOS else 0.0
    if not all(isinstance(o, tuple) and len(o) == 3 and isinstance(o[0], str) and _numeros(o[1:2], 1) and largura < o[1] <= 1000.0 and isinstance(o[2], bool)
               for o in p.oblongos):
        yield "oblongos", "furo oblongo com medida inválida."


def _erros_da_solda(s: SoldaMetalica):
    if not s.principal or not s.secundarias or len(set(s.ids)) != len(s.ids):
        yield "secundarias", "a solda une uma peça principal a outra ou mais, sem repetir."
    if s.uniao not in UNIOES or s.tipo not in TIPOS_DE_SOLDA or s.lados not in LADOS:
        yield "tipo", "tipo de solda desconhecido."
    if not isinstance(s.perna, (int, float)) or not 0.0 <= s.perna <= 50.0:
        yield "perna", "perna fora do intervalo de 0 a 50 mm."
    if (s.trecho or s.passo) and not (s.tipo == FILETE and s.lados != CONTORNO and 0.0 < s.trecho < s.passo <= 1000.0):
        yield "passo", "no filete intermitente o trecho é menor que o passo, até 1.000 mm, de um lado ou dos dois."


def validar(x, base: str) -> list:
    """Os problemas de uma chapa, de um grupo de parafusos ou de uma solda."""
    from estructo.modelo import ERRO, Problema
    rotulo, erros = {ChapaMetalica: ("Chapa", _erros_da_chapa), ParafusosMetalicos: ("Parafusos", _erros_dos_parafusos),
                     SoldaMetalica: ("Solda", _erros_da_solda)}[type(x)]
    nome = x.nome if isinstance(x.nome, str) and x.nome.strip() else ""
    saida = [] if nome else [("nome", "sem nome.")]
    return [Problema(ERRO, f"{base}.{campo}", f"{nome or rotulo}: {texto}", chave=f"{rotulo.lower()}:{campo}:{x.id}")
            for campo, texto in (*saida, *erros(x))]


def validar_todos(edificio, base: str) -> list:
    from estructo.modelo import ERRO, Problema
    saida = []
    for campo in CAMPOS:
        lista, vistos = getattr(edificio, campo), set()
        for k, x in enumerate(lista):
            saida += validar(x, f"{base}.{campo}[{k}]")
            if x.nome and x.nome in vistos:
                saida.append(Problema(ERRO, f"{base}.{campo}[{k}].nome", f"{edificio.nome}: nome repetido ({x.nome})."))
            vistos.add(x.nome)
    return saida


CAMPOS = ("chapas_metalicas", "parafusos_metalicos", "soldas_metalicas")
PREFIXOS = {"chapas_metalicas": "C", "parafusos_metalicos": "PF", "soldas_metalicas": "S"}


def proximo_nome(edificio, campo: str, prefixo: str = "") -> str:
    usados, prefixo, k = {x.nome for x in getattr(edificio, campo)}, prefixo or PREFIXOS[campo], 1
    while f"{prefixo}{k}" in usados:
        k += 1
    return f"{prefixo}{k}"


# --- as peças -----------------------------------------------------------------------------------------------------------
def pecas(edificio) -> dict[str, tuple[str, object]]:
    """id → (tipo, objeto) de tudo o que se solda: pilares, vigas e barras de aço e as chapas."""
    from estructo.modelo.barras_de_aco import de_aco
    saida = {p.id: (PILAR, p) for p in edificio.pilares if de_aco(p)}
    saida.update((v.id, (VIGA, v)) for pav in edificio.pavimentos for v in pav.vigas if de_aco(v))
    saida.update((b.id, (BARRA, b)) for b in edificio.barras_metalicas)
    saida.update((c.id, (CHAPA, c)) for c in edificio.chapas_metalicas)
    return saida


def perfis_da_peca(tipo: str, obj) -> list[str]:
    if tipo == CHAPA:
        return []
    return list(dict.fromkeys(lc.perfil for lc in obj.lances)) if tipo == PILAR else [obj.perfil]


def descricao(tipo: str, obj) -> str:
    return obj.descricao if tipo == CHAPA else " / ".join(perfis_da_peca(tipo, obj))


def perfil_composto(nome: str) -> bool:
    """O perfil é soldado de chapas (CS, CVS, VS, I de mesas diferentes ou T)?"""
    from estructo.modelo.perfis_metalicos import SOLDADOS, catalogo
    return getattr(catalogo().get(nome), "familia", "") in SOLDADOS


def classe(edificio, ident: str, todas=None) -> str:
    """Peça simples ou composta: composta é o perfil soldado de chapas e a unida a outra por uma solda «Peça composta»."""
    tipo, obj = (todas or pecas(edificio))[ident]
    if any(map(perfil_composto, perfis_da_peca(tipo, obj))):
        return CLASSE_COMPOSTA
    return CLASSE_COMPOSTA if any(s.uniao == COMPOSTA and ident in s.ids for s in edificio.soldas_metalicas) else SIMPLES


def massa(edificio, tipo: str, obj) -> float:
    """kg, pelo eixo da peça: escolhe a principal e serve à tela. O peso de fabricação é o de `aco.fabricacao`."""
    from estructo.modelo.perfis_metalicos import catalogo
    if tipo == CHAPA:
        return (catalogo()[obj.perfil].massa * obj.espessura / 1000.0 if obj.perfil in catalogo()
                else obj.area * obj.espessura / 1000.0 * obj.cheio * DENSIDADE)
    if tipo == PILAR:
        from estructo.geometria.solidos import solidos_do_pilar
        por_pavimento = {lc.pavimento_id: lc.perfil for lc in obj.lances}
        return sum(catalogo()[n].massa * (s.z1 - s.z0) for s in solidos_do_pilar(edificio, obj)
                   if (n := por_pavimento.get(s.pavimento_id, "")) in catalogo())
    comprimento = obj.comprimento if tipo == BARRA else sum(math.dist(a, b) for a, b in zip(obj.pontos, obj.pontos[1:]))
    p = catalogo().get(obj.perfil)
    return p.massa * comprimento if p else 0.0


# --- os conjuntos -------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class ConjuntoSoldado:
    """As peças que as soldas de fábrica juntam. `composta`: só soldas «Peça composta», isto é, uma peça só."""
    principal: str
    ids: tuple[str, ...]                             # a principal na frente
    soldas: tuple[str, ...]
    composta: bool = False


def conjuntos(edificio) -> list[ConjuntoSoldado]:
    if not edificio.soldas_metalicas:
        return []
    todas = pecas(edificio)
    soldas = [(s, [i for i in s.ids if i in todas]) for s in edificio.soldas_metalicas if s.uniao != OBRA]
    soldas = [(s, ids) for s, ids in soldas if len(ids) > 1]
    raiz: dict[str, str] = {}

    def achar(i: str) -> str:
        while raiz.setdefault(i, i) != i:
            i = raiz[i]
        return i
    for _s, ids in soldas:
        for j in ids[1:]:
            raiz[achar(j)] = achar(ids[0])
    grupos: dict[str, list[str]] = {}
    for i in dict.fromkeys(i for _s, ids in soldas for i in ids):
        grupos.setdefault(achar(i), []).append(i)
    das_raizes: dict[str, list] = {}
    for s, ids in soldas:
        das_raizes.setdefault(achar(ids[0]), []).append((s, ids))
    saida = []
    for ids in grupos.values():
        minhas = das_raizes[achar(ids[0])]
        secundarias = {j for s, _js in minhas for j in s.secundarias}
        cabecas = [i for i in ids if any(s.principal == i for s, _js in minhas) and i not in secundarias] or ids
        cabecas = [s.manda for s, js in minhas if s.manda in js][:1] or cabecas               # AS.2
        principal = cabecas[0] if len(cabecas) == 1 else max(cabecas, key=lambda i: (massa(edificio, *todas[i]), -ids.index(i)))
        saida.append(ConjuntoSoldado(principal, (principal, *(i for i in ids if i != principal)), tuple(s.id for s, _js in minhas),
                                     all(s.uniao == COMPOSTA for s, _js in minhas)))
    return saida


def conjunto_da(edificio, ident: str) -> ConjuntoSoldado | None:
    return next((c for c in conjuntos(edificio) if ident in c.ids), None)


def soldas_da(edificio, ident: str) -> list[SoldaMetalica]:
    return [s for s in edificio.soldas_metalicas if ident in s.ids]


def acompanham(edificio, ids: Iterable[str]) -> list[str]:
    """O que vai junto quando uma peça anda, gira ou é copiada: as chapas soldadas nela e os parafusos que só prendem peças que vão. Perfil
    soldado em perfil fica no lugar dele, e o parafuso que também prende uma peça que fica, também. O que uma macro de ligação criou só vai
    com todas as peças que ela liga (MET.28)."""
    ids = set(ids)
    presos = {i for x in edificio.ligacoes_metalicas if not ids.issuperset(x.pecas) for i in x.criadas.values()} - ids
    chapas = {c.id for c in edificio.chapas_metalicas} - ids - presos if edificio.soldas_metalicas else set()
    saida: list[str] = []
    mudou = bool(chapas)
    while mudou:                                     # a chapa soldada na chapa que foi junto
        novas = [i for s in edificio.soldas_metalicas if s.principal in ids for i in s.secundarias if i in chapas and i not in ids]
        ids.update(novas)
        saida += dict.fromkeys(novas)
        mudou = bool(novas)
    grupos = [g for g in edificio.parafusos_metalicos if g.id not in ids and g.id not in presos]
    if grupos and any(i in ids for i in pecas(edificio)):
        from estructo.geometria.pecas_de_aco import pegas
        for g in grupos:
            presas = {i for x in pegas(edificio, g) for i in x.ids}
            if presas and presas <= ids:
                saida.append(g.id)
    return saida


def soldas_entre(edificio, ids: Iterable[str]) -> list[str]:
    """As soldas que a cópia destas peças leva: a principal e pelo menos uma das outras estão nela."""
    ids = set(ids)
    return [s.id for s in edificio.soldas_metalicas if s.principal in ids and ids.intersection(s.secundarias) and s.id not in ids]


# --- comandos -----------------------------------------------------------------------------------------------------------
def soldar(edificio, principal: str, secundarias: Iterable[str], uniao: str = FABRICA, tipo: str = FILETE, perna: float = 0.0,
           lados: str = CONTORNO, eletrodo: str = ELETRODOS[0]):
    """A diferença que solda as peças na principal. As que já estão no conjunto dela pela mesma união não entram de novo."""
    from estructo.modelo import comandos as cm
    todas = pecas(edificio)
    secundarias = [i for i in dict.fromkeys(secundarias) if i != principal]
    if principal not in todas or not secundarias or any(i not in todas for i in secundarias):
        raise cm.ComandoRecusado("escolha duas ou mais peças de aço: perfis ou chapas (parafuso não se solda)")
    ja = {frozenset((s.principal, i)) for s in edificio.soldas_metalicas for i in s.secundarias}
    novas = [i for i in secundarias if frozenset((principal, i)) not in ja]
    if not novas:
        raise cm.ComandoRecusado("estas peças já estão soldadas uma na outra")
    s = SoldaMetalica(proximo_nome(edificio, "soldas_metalicas"), principal=principal, secundarias=novas, uniao=uniao, tipo=tipo, perna=float(perna),
                      lados=lados, eletrodo=eletrodo)
    erros = list(_erros_da_solda(s))
    if erros:
        raise cm.ComandoRecusado(erros[0][1].rstrip("."))
    nomes = ", ".join(todas[i][1].nome for i in novas)
    dif = cm.criar(edificio, s)
    return cm.Diferenca(f"Soldar {nomes} em {todas[principal][1].nome}", dif.edificio_id, criados=dif.criados)


def escolher_principal(edificio, *ids: str):
    """AS.2: cada peça passa a mandar no conjunto dela: dá a função, a marca e os eixos do desenho (D-3492). A escolha fica numa solda da peça:
    copia-se com ela e acaba quando ela sai."""
    from estructo.modelo import comandos as cm
    todas, soldas = pecas(edificio), {s.id: s for s in edificio.soldas_metalicas}
    alterados, nomes = [], []
    for ident in ids:
        conjunto = conjunto_da(edificio, ident)
        if conjunto is None:
            raise cm.ComandoRecusado("a peça não está soldada em nenhum conjunto de fábrica")
        if conjunto.principal == ident:
            continue
        nomes.append(todas[ident][1].nome)
        dela = next(i for i in conjunto.soldas if ident in soldas[i].ids)
        for i in conjunto.soldas:
            if soldas[i].manda != (novo := ident if i == dela else ""):
                alterados += cm.alterar(edificio, i, manda=novo).alterados
    if not nomes:
        raise cm.ComandoRecusado(", ".join(todas[i][1].nome for i in ids) + " já é a peça principal do conjunto")
    return cm.Diferenca(f"Peça principal: {', '.join(nomes[:3])}{f' e mais {len(nomes) - 3}' if len(nomes) > 3 else ''}", edificio.id,
                        alterados=tuple(alterados))


def separar(edificio, ids: Iterable[str]):
    """Desfaz as soldas das peças escolhidas: a secundária sai da solda; com a principal escolhida, a solda inteira sai. Uma solda também pode
    vir na escolha."""
    from estructo.modelo import comandos as cm
    ids, alterados, apagados = set(ids), [], []
    # com a principal e parte das secundárias escolhidas, solta-se só o que há entre elas
    for k, s in enumerate(edificio.soldas_metalicas):
        dentro = ids.intersection(s.secundarias)
        if s.id not in ids and not dentro and s.principal not in ids:
            continue
        ficam = [i for i in s.secundarias if i not in dentro] if dentro and s.id not in ids else []
        if ficam:
            alterados += cm.alterar(edificio, s.id, secundarias=ficam).alterados
        else:
            apagados.append(cm.Entrada(s.id, "SoldaMetalica", "", k, s))
    if not alterados and not apagados:
        raise cm.ComandoRecusado("nenhuma das peças escolhidas está soldada")
    return cm.Diferenca(f"Separar {len(alterados) + len(apagados)} solda(s)", edificio.id, alterados=tuple(alterados), apagados=tuple(apagados))


def sem_as_pecas(edificio, ids: Iterable[str]) -> tuple[list, list]:
    """(soldas alteradas, soldas que ficam sem par) quando as peças saem do edifício: [(índice, solda, secundárias que ficam)], [(índice, solda)]."""
    ids, alteradas, vazias = set(ids), [], []
    for k, s in enumerate(edificio.soldas_metalicas):
        if s.id in ids or not ids.intersection(s.ids):
            continue
        ficam = [i for i in s.secundarias if i not in ids]
        if s.principal in ids or not ficam:
            vazias.append((k, s))
        else:
            alteradas.append((k, s, ficam))
    return alteradas, vazias


# --- mover, girar, espelhar ---------------------------------------------------------------------------------------------
def transladar(x, dx: float, dy: float, dz: float = 0.0) -> None:
    d = (dx, dy, dz)
    if isinstance(x, ChapaMetalica):
        x.origem = tuple(a + b for a, b in zip(x.origem, d))
    elif isinstance(x, ParafusosMetalicos):
        x.lugares = [tuple(a + b for a, b in zip(p, d)) for p in x.lugares]


def transformar_em_planta(x, ponto) -> None:
    """`ponto`: (x, y) → (x, y), giro ou espelho. No espelho o plano da chapa troca de mão, e a frente passa a ser o outro lado."""
    p0 = ponto((0.0, 0.0))

    def vetor(v):
        q = ponto((v[0], v[1]))
        return q[0] - p0[0], q[1] - p0[1], v[2]
    if isinstance(x, ChapaMetalica):
        frente = vetor(x.normal)
        x.origem, x.u, x.v = (*ponto(x.origem[:2]), x.origem[2]), vetor(x.u), vetor(x.v)
        if escalar(frente, x.normal) < 0:
            virar(x)
    elif isinstance(x, ParafusosMetalicos):
        x.lugares = [(*ponto(p[:2]), p[2]) for p in x.lugares]
        x.girar_direcoes(vetor)


def virar(c: ChapaMetalica) -> None:
    """A frente passou a ser o outro lado: a espessura, as dobras, os chanfros e as bocas dos furos ficam onde estavam."""
    c.posicao = {FRENTE: ATRAS, ATRAS: FRENTE}.get(c.posicao, c.posicao)
    c.dobras = [(*d[:4], -d[4], d[5]) for d in c.dobras]
    c.bordas = [(k, g, n, {CHANFRO_NA_FRENTE: CHANFRO_ATRAS, CHANFRO_ATRAS: CHANFRO_NA_FRENTE}.get(f, f)) for k, g, n, f in c.bordas]
    c.escareados = [(*e[:4], CHANFRO_ATRAS if e[4] == CHANFRO_NA_FRENTE else CHANFRO_NA_FRENTE) for e in c.escareados]
    c.biseis = [(k, -g) for k, g in c.biseis]


def topo(x) -> float:
    """m, a cota mais alta da peça."""
    if isinstance(x, ChapaMetalica):
        return max(x.ponto(a, b, z)[2] for z, face in zip(x.faixa, x.nas_faces) for a, b in face)
    return max(p[2] for p in x.lugares)


def pavimento_de(edificio, x) -> str:
    """O pavimento das listas e do 3D, como o da barra em qualquer posição."""
    z = topo(x) - 0.05
    ordem = sorted(edificio.pavimentos, key=lambda p: p.cota)
    return next((p.id for p in ordem if p.cota >= z), ordem[-1].id if ordem else "")


def _area(c) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(c, (*c[1:], c[0]))) / 2
