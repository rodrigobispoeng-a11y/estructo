"""Cena 3D do modelo físico (I.1, ADR-0005). Sem Qt e sem renderer concreto.

A `Cena3D` é a interface pequena que o ADR-0005 pede entre o modelo e o renderer: carrega o edifício,
aplica cada diferença do domínio (só os elementos afetados são refeitos), guarda seleção, plano de corte e
câmera, e repassa tudo a um `Renderer`. O renderer escolhido no ensaio I.2 (VTK ou three.js) implementa
o mesmo protocolo; nos testes e no CI sem GPU usa-se o `RendererNulo`, que só registra as chamadas.

Os sólidos vêm de `estructo.geometria.solidos` (geometria simplificada, ADR-0006).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable, Protocol

from estructo.estilo3d import EXIBICOES, OPACIDADE_MINIMA, OPACO, EstiloVisualizacao
from estructo.geometria.encontros import CantosGuardados, IndiceVizinhos, recortar_encontros
from estructo.prioridade import resposta_do_comando
from estructo.geometria.solidos import Prisma, solidos_do_elemento, tem_rampa
from estructo.geometria.solidos_pecas import com_as_pecas, das_vigas, ocupado, solidos_do_edificio, vigas_perto     # PRE.4c
from estructo.geometria.volumetria import solidos_volumetria_do_edificio, solidos_volumetria_do_elemento

Vetor = tuple[float, float, float]
Cor = tuple[float, float, float]          # r, g, b de 0 a 1


@dataclass(frozen=True)
class PlanoCorte:
    """Mantém o lado para onde a normal aponta; o outro lado é removido da vista."""
    ponto: Vetor
    normal: Vetor

    def distancia(self, p: Vetor) -> float:
        n = math.sqrt(sum(c * c for c in self.normal))
        if n == 0:
            raise ValueError("normal nula")
        return sum((p[i] - self.ponto[i]) * self.normal[i] for i in range(3)) / n


@dataclass(frozen=True)
class CaixaCorte:
    """Caixa de corte (I.4): fica só o que está dentro; equivale a seis planos com a normal para dentro. Alinhada aos
    eixos globais (`eixos` None) ou livre (pedido do Eng. Rodrigo de 28/11/2026 15h06 Cuiabá, «caixas de corte de
    forma livre»): `eixos` = três vetores unitários ortogonais (u, v, w) e `minimo`/`maximo` as coordenadas nesses
    eixos (a coordenada de um ponto p no eixo e é p·e)."""
    minimo: Vetor
    maximo: Vetor
    eixos: tuple | None = None

    def __post_init__(self) -> None:
        if any(self.minimo[i] >= self.maximo[i] for i in range(3)):
            raise ValueError("caixa de corte vazia: mínimo precisa ser menor que máximo nos três eixos")
        if self.eixos is not None:
            e = self.eixos
            if len(e) != 3 or any(abs(math.sqrt(sum(c * c for c in v)) - 1.0) > 1e-6 for v in e) or any(
                    abs(sum(e[i][k] * e[j][k] for k in range(3))) > 1e-6 for i in range(3) for j in range(i + 1, 3)):
                raise ValueError("caixa de corte livre: os eixos precisam ser unitários e ortogonais")

    @property
    def livre(self) -> bool:
        return self.eixos is not None

    def cantos(self) -> tuple[Vetor, ...]:
        """Os 8 cantos em coordenadas globais, índice = i + 2j + 4k (i, j, k: 0 no mínimo e 1 no máximo de u, v, w)."""
        e = self.eixos or ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
        saida = []
        for k in (self.minimo[2], self.maximo[2]):
            for j in (self.minimo[1], self.maximo[1]):
                for i in (self.minimo[0], self.maximo[0]):
                    saida.append(tuple(i * e[0][c] + j * e[1][c] + k * e[2][c] for c in range(3)))
        return tuple(saida)

    def planos(self) -> tuple[PlanoCorte, ...]:
        if self.eixos is not None:
            saida = []
            for i, e in enumerate(self.eixos):
                saida.append(PlanoCorte(tuple(self.minimo[i] * c for c in e), tuple(e)))
                saida.append(PlanoCorte(tuple(self.maximo[i] * c for c in e), tuple(-c for c in e)))
            return tuple(saida)
        saida = []
        for i in range(3):
            n = [0.0, 0.0, 0.0]
            n[i] = 1.0
            saida.append(PlanoCorte(self.minimo, tuple(n)))
            n = [0.0, 0.0, 0.0]
            n[i] = -1.0
            saida.append(PlanoCorte(self.maximo, tuple(n)))
        return tuple(saida)


def _sub(a, b):
    return tuple(a[i] - b[i] for i in range(3))


def _esc(a, b) -> float:
    return sum(a[i] * b[i] for i in range(3))


def _unit(v):
    n = math.sqrt(_esc(v, v))
    if n < 1e-12:
        raise ValueError("caixa de corte livre degenerada")
    return tuple(c / n for c in v)


def caixa_dos_cantos(cantos) -> CaixaCorte:
    """A caixa livre a partir dos 8 cantos do manipulador do VTK (`vtkBoxRepresentation.GetPolyData`, ordem 0 = mín.,
    1 = +u, 3 = +v, 4 = +w, 6 = máx.). Os eixos saem das arestas por Gram-Schmidt (a ortogonalidade é refeita contra
    o arredondamento das transformações); mínimo e máximo são as projeções dos cantos 0 e 6 nesses eixos."""
    p = [tuple(float(c) for c in q) for q in cantos]
    if len(p) != 8:
        raise ValueError("a caixa precisa dos 8 cantos")
    u = _unit(_sub(p[1], p[0]))
    a = _sub(p[3], p[0])
    v = _unit(tuple(a[i] - _esc(a, u) * u[i] for i in range(3)))
    w = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    if _esc(w, _sub(p[4], p[0])) < 0:                 # o manipulador espelhado: mantém o triedro do VTK
        w = tuple(-c for c in w)
    eixos = (u, v, w)
    minimo = tuple(_esc(p[0], e) for e in eixos)
    maximo = tuple(_esc(p[6], e) for e in eixos)
    lo = tuple(min(minimo[i], maximo[i]) for i in range(3))
    hi = tuple(max(minimo[i], maximo[i]) for i in range(3))
    return CaixaCorte(lo, hi, eixos)


@dataclass(frozen=True)
class RegiaoCorte:
    """Região convexa (interseção dos semiespaços dos planos, cada um mantém o lado da normal). J.1q: o corte da
    planta levado ao 3D (`regiao_do_corte_da_planta`); `titulo` é a letra do corte."""
    planos_: tuple[PlanoCorte, ...]
    titulo: str = ""
    direcao: Vetor = (0.0, 1.0, 0.0)      # para onde se olha o corte (do observador para a profundidade)

    def planos(self) -> tuple[PlanoCorte, ...]:
        return self.planos_


Corte = PlanoCorte | CaixaCorte | RegiaoCorte


# Peça (decisão do Eng. Rodrigo, 28/11/2026, «uma repetição, como o Trimble»): o clique na vista 3D escolhe só a
# ocorrência do elemento naquele pavimento (a laje de um dos 6 Tipos, um lance do pilar), como um objeto do IFC. A
# chave da peça é «<elemento>@<planta>#<ocorrência>»; a do elemento continua valendo para todas as peças dele. Seleção,
# ocultar, isolar, cor e transparência aceitam as duas.
SEPARADOR_PECA = "@"


def peca_de(p) -> str:
    return f"{p.elemento_id}{SEPARADOR_PECA}{p.pavimento_id}#{p.ocorrencia}"


def elemento_da_chave(chave: str) -> str:
    """O elemento de uma chave (peça ou elemento)."""
    return chave.rsplit(SEPARADOR_PECA, 1)[0] if SEPARADOR_PECA in chave else chave


def trecho_de(p) -> str:
    """AS.8c: o vão da viga ou o lance do pilar, que o mapa pinta à parte: o id do sólido dele; na peça exata, o do sólido que ela troca."""
    return getattr(p, "trecho", "") or p.id


def na_chave(p, conjunto) -> bool:
    """O prisma pertence a algum item do conjunto (pelo elemento, pela peça ou pelo trecho)."""
    return bool(conjunto) and (p.elemento_id in conjunto or peca_de(p) in conjunto or trecho_de(p) in conjunto)


def valor_da_chave(p, dicionario, padrao=None):
    """Valor do trecho; sem ele, o da peça; sem os dois, o do elemento (cor, opacidade)."""
    if not dicionario:
        return padrao
    v = dicionario.get(trecho_de(p))
    if v is None:
        v = dicionario.get(peca_de(p))
    return v if v is not None else dicionario.get(p.elemento_id, padrao)


def planos_do_corte(corte: Corte | None) -> tuple[PlanoCorte, ...]:
    if corte is None:
        return ()
    return corte.planos() if isinstance(corte, (CaixaCorte, RegiaoCorte)) else (corte,)


def regiao_do_corte_da_planta(corte) -> RegiaoCorte:
    """J.1q (PLA-10, "mostrar no 3D"): o corte da planta (`modelo.CortePlanta`) como região de corte do 3D, em toda a
    altura. Com d a direção de a → b e n a normal à esquerda de d (lado da profundidade, `CortePlanta.profundidade`):
    - plano do corte por a, mantém o lado de n (o observador fica do outro lado e olha na direção n);
    - fundo da caixa de escopo em a + h·n, mantém o lado de −n (só se h > 0; o corte local olha sem limite);
    - laterais por a (mantém d) e por b (mantém −d): o corte vale só no trecho desenhado.
    Os pavimentos que aparecem continuam pelo modo do 3D."""
    ax, ay = corte.a
    bx, by = corte.b
    c = math.hypot(bx - ax, by - ay)
    if c <= 1e-9:
        raise ValueError("corte sem comprimento")
    d = ((bx - ax) / c, (by - ay) / c, 0.0)
    n = (-d[1], d[0], 0.0)
    a3, b3 = (ax, ay, 0.0), (bx, by, 0.0)
    planos = [PlanoCorte(a3, n), PlanoCorte(a3, d), PlanoCorte(b3, (-d[0], -d[1], 0.0))]
    h = float(corte.profundidade)
    if h > 0:
        planos.append(PlanoCorte((ax + h * n[0], ay + h * n[1], 0.0), (-n[0], -n[1], 0.0)))
    return RegiaoCorte(tuple(planos), corte.titulo, n)


@dataclass
class Camera:
    alvo: Vetor = (0.0, 0.0, 0.0)
    posicao: Vetor = (10.0, -10.0, 10.0)
    cima: Vetor = (0.0, 0.0, 1.0)
    ortogonal: bool = False
    campo_visao: float = math.radians(45.0)   # perspectiva, na vertical da vista
    escala_ortogonal: float = 10.0            # m, altura visível na projeção ortogonal


FOLGA_DO_ENQUADRAR = 1.2             # 8 % livres em cada borda: a barra flutuante de baixo não cobre o pé da peça


def recuo_que_cabe(caixa: tuple[float, ...], direcao, cima, campo_visao: float,
                   proporcao: float | None, folga: float = 1.0) -> tuple[float, float]:
    """(distância da câmera ao centro na perspectiva, altura visível na ortogonal) mínimas para os 8 cantos da caixa
    caberem na vista. `direcao`: unitário do centro para a câmera; `proporcao`: largura / altura da vista, ou None
    para só a altura limitar. O canto a `p` do centro na direção da câmera e a `v` do eixo cabe quando
    v ≤ (distância − p)·tan(campo/2)."""
    def vetorial(a, b):
        return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])

    direita = vetorial(cima, direcao)
    n = math.hypot(*direita)
    if n < 1e-6:                                                    # olhando ao longo do «cima»: outro eixo qualquer
        direita = vetorial((0.0, 1.0, 0.0) if abs(direcao[1]) < 0.9 else (1.0, 0.0, 0.0), direcao)
        n = math.hypot(*direita)
    direita = tuple(k / n for k in direita)
    vertical = vetorial(direcao, direita)
    tangente = math.tan(campo_visao / 2)
    meios = [(caixa[i + 3] - caixa[i]) / 2 for i in range(3)]
    distancia = escala = 0.0
    for sinais in ((a, b, c) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)):
        canto = [s * m for s, m in zip(sinais, meios)]
        p, v, h = (sum(x * y for x, y in zip(canto, eixo)) for eixo in (direcao, vertical, direita))
        v = folga * max(abs(v), abs(h) / proporcao if proporcao else 0.0)
        distancia, escala = max(distancia, p + v / tangente), max(escala, 2 * v)
    return distancia, escala


# Modos do 3D ao lado da planta (PLANEJAMENTO 5.1). "vizinhos": o pavimento de baixo e o de cima esmaecidos e o
# resto oculto (hipótese D-26). Sem pavimento ativo, qualquer modo mostra o edifício inteiro.
MODOS = {"isolado": "Pavimento isolado", "vizinhos": "Vizinhos esmaecidos", "edificio": "Edifício inteiro"}
NORMAL, ESMAECIDO, OCULTO = "normal", "esmaecido", "oculto"
OPACIDADE_TRANSPARENTE = 0.35        # padrão do botão Transparência (I.4)
SOLIDO_NORMAL, SOLIDO_TRANSPARENTE, SOLIDO_DESLIGADO = "normal", "transparente", "desligado"   # K.5
# Modo fantasma e transparência de todos os modelos (fatia 2 do 3D estilo Trimble, 28/11/2026): com o fantasma ligado,
# o que está oculto (ocultar, isolar) aparece quase invisível, sem escolha pelo clique, como no Trimble Connect; a
# transparência dos modelos multiplica a opacidade de tudo (estrutura e IFC das disciplinas), de 0 a 100 %
OPACIDADE_FANTASMA = 0.08
OPACIDADE_MODELOS_MINIMA = 0.05

# Vistas padrão: direção do alvo para a câmera, vetor "cima" e se a projeção é ortogonal
VISTAS_PADRAO: dict[str, tuple[Vetor, Vetor, bool]] = {
    "topo": ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0), True),
    "frente": ((0.0, -1.0, 0.0), (0.0, 0.0, 1.0), True),
    "tras": ((0.0, 1.0, 0.0), (0.0, 0.0, 1.0), True),
    "esquerda": ((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0), True),
    "direita": ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), True),
    "iso": ((1.0, -1.0, 1.0), (0.0, 0.0, 1.0), False),
}


class Renderer(Protocol):
    def adicionar(self, prisma: Prisma) -> None: ...
    def remover(self, prisma_id: str) -> None: ...
    def definir_selecao(self, ids: frozenset[str]) -> None: ...
    def definir_corte(self, plano: Corte | None) -> None: ...
    def definir_camera(self, camera: Camera) -> None: ...
    def definir_estados(self, estados: dict[str, str]) -> None: ...   # pavimento_id → normal/esmaecido/oculto
    def definir_visibilidade(self, escondidos: frozenset[str], transparentes: frozenset[str],
                             opacidades: dict[str, float] | None = None) -> None: ...
    def definir_cores(self, cores: dict[str, Cor]) -> None: ...      # elemento_id → (r, g, b) de 0 a 1
    def definir_estilo(self, estilo: EstiloVisualizacao) -> None: ...   # I.6c/I.6d: estilo do projeto


@dataclass
class RendererNulo:
    """Renderer sem imagem: guarda o estado e conta as chamadas (testes e CI sem GPU)."""
    prismas: dict[str, Prisma] = field(default_factory=dict)
    selecao: frozenset[str] = frozenset()
    corte: PlanoCorte | None = None
    camera: Camera | None = None
    estados: dict[str, str] = field(default_factory=dict)
    escondidos: frozenset[str] = frozenset()
    transparentes: frozenset[str] = frozenset()
    cores: dict[str, Cor] = field(default_factory=dict)
    opacidades: dict[str, float] = field(default_factory=dict)
    estilo: EstiloVisualizacao = field(default_factory=EstiloVisualizacao)
    chamadas: list[tuple[str, str]] = field(default_factory=list)

    def adicionar(self, prisma: Prisma) -> None:
        self.prismas[prisma.id] = prisma
        self.chamadas.append(("adicionar", prisma.id))

    def remover(self, prisma_id: str) -> None:
        self.prismas.pop(prisma_id, None)
        self.chamadas.append(("remover", prisma_id))

    def definir_selecao(self, ids: frozenset[str]) -> None:
        self.selecao = ids
        self.chamadas.append(("selecao", ",".join(sorted(ids))))

    def definir_visibilidade(self, escondidos: frozenset[str], transparentes: frozenset[str],
                             opacidades: dict[str, float] | None = None) -> None:
        self.escondidos, self.transparentes = frozenset(escondidos), frozenset(transparentes)
        self.opacidades = dict(opacidades or {})
        self.chamadas.append(("visibilidade", f"{len(self.escondidos)}/{len(self.transparentes)}"))

    def definir_cores(self, cores: dict[str, Cor]) -> None:
        self.cores = dict(cores)
        self.chamadas.append(("cores", str(len(self.cores))))

    def definir_estilo(self, estilo: EstiloVisualizacao) -> None:
        self.estilo = estilo
        self.chamadas.append(("estilo", ""))

    def definir_corte(self, plano: Corte | None) -> None:
        self.corte = plano
        self.chamadas.append(("corte", "" if plano is None else repr(plano)))

    def definir_camera(self, camera: Camera) -> None:
        self.camera = camera
        self.chamadas.append(("camera", repr(camera)))

    def definir_estados(self, estados: dict[str, str]) -> None:
        self.estados = dict(estados)
        self.chamadas.append(("estados", ",".join(f"{k}={v}" for k, v in sorted(estados.items()))))

    def definir_fantasma(self, ligado: bool) -> None:
        self.fantasma = ligado
        self.chamadas.append(("fantasma", str(ligado)))

    def definir_opacidade_modelos(self, opacidade: float) -> None:
        self.opacidade_modelos = opacidade
        self.chamadas.append(("opacidade_modelos", f"{opacidade:g}"))


def _so_pilares(prismas) -> bool:
    """IU.F160: o elemento só tem prismas de pilar (lances); sem prismas, não (o recorte o tira da cena)."""
    return bool(prismas) and all(p.tipo == "Pilar" for p in prismas)


class Cena3D:
    # IU.F130: as caixas dos prismas em vetor para os vizinhos de cada comando (`encontros.IndiceVizinhos`), feitas na
    # montagem noutra linha ou na 1ª diferença e postas em dia elemento a elemento em `aplicar`; trocar `por_elemento` inteiro as descarta
    _indice_vizinhos: IndiceVizinhos | None = None
    _cantos: CantosGuardados | None = None      # IU.F164: as vigas com o canto fechado; nasce e cai com o índice

    @property
    def por_elemento(self) -> dict[str, list[Prisma]]:
        return self._por_elemento

    @por_elemento.setter
    def por_elemento(self, valor: dict[str, list[Prisma]]) -> None:
        self._por_elemento = valor
        self._indice_vizinhos = self._cantos = None

    def __init__(self, renderer: Renderer | None = None) -> None:
        self.renderer: Renderer = renderer if renderer is not None else RendererNulo()
        self.edificio = None
        self.por_elemento: dict[str, list[Prisma]] = {}
        # VIS-09: o que o renderer desenha, com os encontros recortados (pilar > viga > laje); `por_elemento` segue
        # com os sólidos simplificados do ADR-0006, que valem para caixa, enquadrar e seleção
        self._exibidos: dict[str, Prisma] = {}
        self._recorte = None                                # MS.4: (futuro, elementos) do recorte noutra linha
        self._carga = None                                  # MS.4: [futuro, diferenças que chegaram] da montagem
        self._pendentes: set[str] = set()
        self.selecao: frozenset[str] = frozenset()
        self.ocultos: frozenset[str] = frozenset()          # I.4: ocultar elementos
        self.isolados: frozenset[str] | None = None         # I.4: isolar (None = sem isolamento)
        self.layers_de = None                               # IU.LM1: edifício → `modelo.layers_modelo.LayersDoEdificio` (None: não segue)
        self.transparentes: frozenset[str] = frozenset()    # I.4: elementos transparentes
        self.cores: dict[str, Cor] = {}                     # I.6: cor por elemento (VIS-05)
        self.opacidades: dict[str, float] = {}              # I.6d: opacidade dos transparentes (VIS-07)
        self.estilo = EstiloVisualizacao()                  # I.6c/I.6d: estilo do projeto
        self.corte: Corte | None = None
        self.camera = Camera()
        self.modo = "edificio"
        self.pavimento_ativo: str | None = None
        self.solido = SOLIDO_NORMAL                         # K.5: sólido sob a vista analítica
        self.opacidade_solido = OPACIDADE_TRANSPARENTE
        self.fantasma = False                               # ocultos quase invisíveis em vez de sumir
        self.exibicao = OPACO                               # estilo de exibição da vista (`estilo3d.EXIBICOES`)
        self.opacidade_modelos = 1.0                        # fator de opacidade de todos os modelos (1 = opacos)
        # organizador (28/11/2026): cor e olho dos grupos, à parte do ocultar e da cor da seleção
        self.cores_grupos: dict[str, Cor] = {}
        self.cores_layers: dict[str, Cor] = {}              # do aço, por baixo das outras (25/12/2026)
        self.ocultos_grupos: frozenset[str] = frozenset()
        self.detalhe = None                                 # MET.22f: `aplicacoes.metalica_3d.Detalhe3D`; None: o modelo como é
        self.soltas: tuple = ()                             # AS.2g: `aplicacoes.metalica_soltas`, à parte dos elementos
        self.mostrar_soltas = True
        self._soltos: set[str] = set()                      # dos elementos do detalhe, os mudados depois dele

    # MS.4 (11/12/2026, modelador sem travar): a vista 3D na tela liga; o recorte dos encontros de uma edição (0,3–0,5 s
    # ao mover um pilar da OBRA-7) sai noutra linha e os prismas exibidos antes ficam até ele chegar
    # (`concluir_recorte`, chamado pela vista). Quem lê `exibidos` espera o recorte pendente: lê sempre o estado atual
    recorte_em_segundo_plano = False
    # VE.8b (16/12/2026): com a montagem noutra linha, ela só começa quando este volta a False (ou alguém lê os
    # prismas, que a fazem na hora); o visualizador de esforços abre com o modelo 3D desligado e não paga a cena
    # física antes do 1º quadro
    carga_sob_demanda = False
    # VE.10 (16/12/2026): a montagem noutra linha também faz a malha de cada peça (`malha3d._peca`, guardada pelo valor
    # do prisma); quem monta tudo num lote só na linha da tela (o modelo 3D transparente do visualizador de esforços)
    # só junta as peças (2,4 s de tela parada no pórtico da OBRA-7 na chegada da cena)
    malhas_na_montagem = False
    _executor_recorte = None

    @property
    def exibidos(self) -> dict[str, Prisma]:
        if self._recorte is not None or self._carga is not None:
            self.concluir_recorte(esperar=True)
        return self._exibidos

    @exibidos.setter
    def exibidos(self, valor: dict[str, Prisma]) -> None:
        self._descartar_recorte()
        self._exibidos = valor

    def recorte_pendente(self) -> bool:
        return self._recorte is not None or (self._carga is not None and not self.carga_sob_demanda)

    def carga_pendente(self) -> bool:
        """A cena está sendo montada noutra linha (`carregar` com `recorte_em_segundo_plano`): sem prismas até chegar."""
        return self._carga is not None

    def _descartar_carga(self) -> None:
        if self._carga is not None and self._carga[0] is not None:
            self._carga[0].cancel()
        self._carga = None

    def _descartar_recorte(self) -> None:
        if self._recorte is not None and self._recorte[0] is not None:
            self._recorte[0].cancel()
        self._recorte, self._pendentes = None, set()

    def _recortar_noutra_linha(self, elementos: set[str]) -> None:
        """Guarda os `elementos` para recortar (com os pendentes de edições anteriores que ainda não chegaram); a conta
        começa em `iniciar_recorte`, que a vista chama depois que o comando termina na tela (a outra linha disputa o
        interpretador com a tela: começar no meio do comando atrasava a planta)."""
        if self._recorte is not None and self._recorte[0] is not None:
            self._recorte[0].cancel()            # o que ainda não começou não precisa rodar: o novo cobre os dois
        self._pendentes |= set(elementos)
        self._recorte = (None, frozenset(self._pendentes))

    @staticmethod
    def _executor():
        if Cena3D._executor_recorte is None:
            from concurrent.futures import ThreadPoolExecutor
            from estructo.prioridade import baixa_prioridade     # M11: cede a vez à tela
            Cena3D._executor_recorte = ThreadPoolExecutor(max_workers=1, thread_name_prefix="recorte-3d",
                                                          initializer=baixa_prioridade)
        return Cena3D._executor_recorte

    def iniciar_recorte(self) -> None:
        """Começa noutra linha a montagem ou o recorte pendente; o recorte é função só dos prismas, que são
        imutáveis."""
        if self._carga is not None:
            if self._carga[0] is None and not self.carga_sob_demanda:
                self._carga[0] = Cena3D._executor().submit(_montar_cena, self.edificio, self.malhas_na_montagem)
            return
        if self._recorte is None or self._recorte[0] is not None:
            return
        Cena3D._executor()
        somente = self._recorte[1]
        # IU.F162: o recorte da edição é a resposta do comando: não espera a calma da entrada (`prioridade`)
        self._recorte = (Cena3D._executor_recorte.submit(resposta_do_comando, recortar_encontros, tuple(self.prismas()),
                                                         somente), somente)

    def concluir_recorte(self, esperar: bool = False) -> bool:
        """Aplica o recorte que chegou da outra linha (esperando por ele, com `esperar`; o que não começou é feito
        aqui); devolve se aplicou. O renderer recebe os prismas que mudaram, como na edição feita na hora."""
        if self._carga is not None:
            return self._concluir_carga(esperar)
        if self._recorte is None:
            return False
        futuro, somente = self._recorte
        if futuro is None:
            if not esperar:
                return False
            recortados = None
        elif not esperar and not futuro.done():
            return False
        else:
            try:
                recortados = futuro.result()
            except Exception:                 # noqa: BLE001 (refeito aqui, na hora, e a falha sobe como antes)
                recortados = None
        self._recorte, self._pendentes = None, set()
        if recortados is None:
            recortados = recortar_encontros(self.prismas(), somente)
        self._aplicar_recorte(recortados, somente)
        return True

    def _concluir_carga(self, esperar: bool) -> bool:
        futuro, difs = self._carga
        if not esperar and (futuro is None or not futuro.done()):
            return False
        resultado = None
        if futuro is not None:
            try:
                resultado = futuro.result()
            except Exception:                 # noqa: BLE001 (o edifício mudou no meio da leitura: refeito aqui)
                resultado = None
        self._carga = None
        self.por_elemento, recortados, vizinhanca = resultado or _montar_cena(self.edificio)
        self._por_soltas()
        self._cantos, self._indice_vizinhos = vizinhanca
        self._aplicar_recorte(recortados, None)
        self._limpar_selecao_inexistente()
        self.renderer.definir_estados(self.estados_pavimentos())
        self._avisar_visibilidade()
        for diferenca in difs:               # as edições feitas enquanto a cena era montada, na ordem
            self.aplicar(diferenca)
        if esperar and self._recorte is not None:
            self.concluir_recorte(esperar=True)
        return True

    # --- conteúdo ------------------------------------------------------------------------
    def carregar(self, edificio) -> None:
        """Monta a cena inteira (abrir projeto, trocar de edifício, mudar plantas ou cotas). Com
        `recorte_em_segundo_plano` (a vista na tela, MS.4), os sólidos e o recorte saem noutra linha (`iniciar_recorte`,
        `concluir_recorte`); as diferenças que chegam antes são aplicadas depois, na ordem."""
        self._descartar_recorte()
        self._descartar_carga()
        self.definir_detalhe(None)
        self._trocar_soltas(())
        for pid in self.exibidos:
            self.renderer.remover(pid)
        self.exibidos = {}
        if edificio is not self.edificio:          # outro edifício: ocultar, isolar, transparência e cor não passam
            self.ocultos, self.isolados, self.transparentes = frozenset(), None, frozenset()
            self.opacidades = {}
            if self.cores or self.cores_grupos:
                self.cores, self.cores_grupos = {}, {}
                self.renderer.definir_cores({})
            self.ocultos_grupos = frozenset()
            self.definir_mapa(None)                # R.12: o mapa é do resultado do outro edifício
        self.edificio = edificio
        self._ler_cores_dos_layers()
        if self.recorte_em_segundo_plano:
            self.por_elemento = {}
            self._carga = [None, []]
            self.renderer.definir_estados(self.estados_pavimentos())
            return
        self.por_elemento = solidos_do_edificio(edificio) | solidos_volumetria_do_edificio(edificio)   # N.2
        self._por_soltas()
        self._atualizar_exibidos()
        self._limpar_selecao_inexistente()
        self.renderer.definir_estados(self.estados_pavimentos())
        self._avisar_visibilidade()

    def carregar_como(self, outra: "Cena3D") -> None:
        """Fluidez (11/12/2026): a montagem que outra cena do mesmo edifício já tem (a vista 3D aberta, com as edições
        aplicadas), sem recortar os encontros de novo; a miniatura do Início depois de salvar levava 15 s no OBRA-7."""
        self._descartar_recorte()
        self._descartar_carga()
        for pid in self.exibidos:
            self.renderer.remover(pid)
        self.edificio = outra.edificio
        self._ler_cores_dos_layers()
        self.por_elemento = {k: list(v) for k, v in outra.por_elemento.items()}
        self._por_soltas()
        self.exibidos = dict(outra.exibidos)
        for p in self.exibidos.values():
            self.renderer.adicionar(p)
        self._limpar_selecao_inexistente()
        self.renderer.definir_estados(self.estados_pavimentos())
        self._avisar_visibilidade()

    def carregar_solidos(self, solidos: Iterable[Prisma]) -> None:
        """P.4e2: cena sem edifício, só com os sólidos dados (armaduras e colisões do editor de armaduras). Recarregar
        mantém ocultar, isolar e cor dos IDs que continuam; a seleção perde só os que saíram."""
        self._descartar_recorte()
        self._descartar_carga()
        for pid in self.exibidos:
            self.renderer.remover(pid)
        self.exibidos = {}
        self.edificio = None
        self._trocar_soltas(())
        self.por_elemento = {}
        for p in solidos:
            self.por_elemento.setdefault(p.elemento_id, []).append(p)
        self.exibidos = {p.id: p for p in self.prismas()}
        for p in self.exibidos.values():
            self.renderer.adicionar(p)
        self._limpar_selecao_inexistente()
        self._avisar_visibilidade()

    @property
    def tem_conteudo(self) -> bool:
        return self.edificio is not None or bool(self.por_elemento)

    def aplicar(self, diferenca) -> set[str]:
        """Atualiza só os elementos da diferença (criados, alterados, apagados). Abertura refaz a laje que
        a hospeda, antes e depois. Devolve os IDs de elementos refeitos."""
        if self.edificio is None:
            raise RuntimeError("cena sem edifício: chame carregar antes")
        if diferenca.edificio_id and diferenca.edificio_id != self.edificio.id:
            raise ValueError("diferença de outro edifício: chame carregar com o edifício certo")
        if self._carga is not None:              # MS.4: a cena ainda está sendo montada; entra quando ela chegar
            self._carga[1].append(diferenca)
            return set()
        reler = getattr(self.renderer, "reler_unifilar", None)
        if reler is not None:                                        # IU.EX3
            reler()
        if diferenca.niveis or any(x.tipo == "DetalhamentoMetalico" for x in (*diferenca.criados, *diferenca.alterados, *diferenca.apagados)):
            self._por_soltas()
        afetados: set[str] = set()
        for entrada in (*diferenca.criados, *diferenca.alterados, *diferenca.apagados):
            afetados.add(entrada.id)
            if entrada.tipo == "LigacaoMetalica":                    # MET.28: os perfis que ela corta
                afetados.update(i for x in (entrada.objeto, entrada.antes, entrada.depois) if x is not None for i in x.pecas)
            if entrada.tipo == "Abertura":
                for obj in (entrada.objeto, entrada.antes, entrada.depois):
                    if obj is not None and getattr(obj, "laje_id", ""):
                        afetados.add(obj.laje_id)
        # RS.4: a tampa segue as paredes e o fundo do reservatório
        afetados |= {pis.id for pav in self.edificio.pavimentos for pis in getattr(pav, "piscinas", ())
                     if not afetados.isdisjoint((*pis.paredes, *pis.lajes))}
        # D-2913: a ponta da rampa de escada segue o topo do patamar em que chega; só entra se o sólido dela mudou
        rampas = {x.id for pav in self.edificio.pavimentos for x in pav.lajes if tem_rampa(x)
                  and any(y.id in afetados for y in pav.lajes)}
        from estructo.geometria import solidos_fechamento as sf
        chapas = sf.afetados(self.edificio, diferenca)                              # AS.9a: a telha segue a terça
        afetados |= chapas
        from estructo.modelo.consolos import hospedados
        from estructo.modelo.pre_moldado import e_pre_moldado
        afetados.update(c.id for _p, c in hospedados(self.edificio, afetados))   # P.12e1c: acompanham o pilar ou a viga
        if e_pre_moldado(self.edificio):                   # PRE.14b: o cálice da fundação acompanha o pilar
            afetados |= {f.id for pav in self.edificio.pavimentos for f in (*pav.blocos, *pav.sapatas) if not afetados.isdisjoint(f.pilares)}
        antes = {ident: self.por_elemento.get(ident, []) for ident in afetados}
        cantos, indice = self._cantos, self._indice_vizinhos
        if cantos is None or indice is None:
            cantos, indice = _vizinhanca(self.por_elemento)
        # PRE.4c: a ponta da viga pré-moldada fica na face do apoio; mudou o apoio, a peça vizinha também muda
        simples = {ident: solidos_do_elemento(self.edificio, ident) for ident in afetados}
        if chapas:
            simples.update(sf.de_fechamentos(self.edificio, chapas))
        mexidos = [p for prismas in (*antes.values(), *simples.values()) for p in prismas]
        perto = vigas_perto(self.edificio, mexidos) - afetados
        pecas = das_vigas(self.edificio, afetados | perto)
        for ident in afetados:
            # refeito pelo estado atual do edifício: serve igual para executar, desfazer e refazer (no desfazer de
            # uma criação o elemento já não existe e sai; no de uma remoção, volta)
            novos = (com_as_pecas(simples[ident], pecas.get(ident, []))
                     or solidos_volumetria_do_elemento(self.edificio, ident))     # N.2: objeto de volumetria
            if novos:
                # fluidez (11/12/2026): o elemento alterado fica no lugar dele na ordem dos prismas (antes saía e
                # voltava no fim); a ordem dos cortadores decide a ordem dos furos do recorte, e a edição tem de dar
                # os mesmos prismas que abrir o projeto de novo
                self.por_elemento[ident] = novos
            else:
                self.por_elemento.pop(ident, None)
        for ident in sorted(perto | (rampas - afetados)):
            novos = com_as_pecas(solidos_do_elemento(self.edificio, ident), pecas.get(ident, []))
            if novos != self.por_elemento.get(ident, []):
                antes[ident] = self.por_elemento.get(ident, [])
                self.por_elemento[ident] = novos
                afetados.add(ident)
        self._soltar_do_detalhe(afetados)
        depois = {ident: self.por_elemento.get(ident, []) for ident in afetados}
        antigos = [p for prismas in antes.values() for p in cantos.esticar(prismas)]
        cantos_mudados = cantos.trocar(antes, depois)
        for ident in afetados | {p.elemento_id for p in cantos_mudados}:
            indice.trocar(ident, cantos.esticar(self.por_elemento.get(ident, [])))
        self._indice_vizinhos, self._cantos = indice, cantos
        novos_prismas = [p for prismas in depois.values() for p in cantos.esticar(prismas)] + cantos_mudados
        # os vizinhos recortados pelo elemento mudado (antes ou depois) também são refeitos; o resto fica
        mudados = antigos + novos_prismas
        refazer = indice.vizinhos(mudados + ocupado(mudados))
        # IU.F160 (22/12/2026, recorte do 3D por comando): o pilar vizinho que não mudou fica como está. O pilar não é
        # recortado por ninguém (`ganha`: prioridade 0, e pilar com pilar não se recortam; os cortes em 3D, os cantos e
        # as estacas não o tocam) e as emendas dele só olham os próprios lances: o recorte dele só muda com ele mesmo.
        # Era quase todo o recorte do apagar viga no LAZER da OBRA-7 (463 dos 502 prismas: o pilar inteiro, todos os
        # lances do edifício, a cada viga apagada perto dele)
        refazer = {ident for ident in refazer if ident in afetados or not _so_pilares(self.por_elemento.get(ident))}
        self._ler_cores_dos_layers()             # trocar a função ou o perfil muda o layer
        if self.recorte_em_segundo_plano:
            self._recortar_noutra_linha(refazer)
        else:
            self._atualizar_exibidos(refazer)
        self._limpar_selecao_inexistente()
        isolamento_saiu = self.isolados is not None and not any(self.existe(i) for i in self.isolados)
        if isolamento_saiu:
            self.isolados = None                 # o último isolado foi apagado: a vista não fica vazia
        if (isolamento_saiu or self.ocultos or self.layers_de is not None or self.isolados is not None or self.transparentes or self.mapa_cores is not None
                or self.solido != SOLIDO_NORMAL):     # K.5: elemento novo também sai desligado ou transparente
            self._avisar_visibilidade()     # elemento que voltou pelo desfazer volta oculto ou transparente
        return afetados

    def _atualizar_exibidos(self, elementos: set[str] | None = None) -> None:
        """Recorta os encontros (VIS-09) e manda ao renderer só os prismas que mudaram. Com `elementos`, refaz só
        esses (edição); os exibidos dos outros ficam. Uma viga toda dentro de um pilar fica sem prisma exibido (o
        realce dela no 3D não aparece; caso raro)."""
        self._descartar_recorte()
        self._aplicar_recorte(recortar_encontros(self.prismas(), elementos), elementos)

    def _aplicar_recorte(self, recortados: dict[str, list[Prisma]], elementos) -> None:
        exibidos, trocados = self._exibidos, self._trocados()
        if elementos is None:
            novos = {p.id: p for lista in recortados.values() for p in lista}
            for pid, p in exibidos.items():
                if novos.get(pid) != p:
                    self.renderer.remover(pid)
            for pid, p in novos.items():
                if exibidos.get(pid) != p and p.elemento_id not in trocados:
                    self.renderer.adicionar(p)
            self._exibidos = novos
            return
        # edição (J.7): só os prismas dos elementos refeitos são comparados; os outros ficam como estão
        refeitos = {p.id: p for lista in recortados.values() for p in lista}
        antigos = [pid for pid, p in exibidos.items() if p.elemento_id in elementos]
        mudados = [pid for pid in antigos if refeitos.get(pid) != exibidos[pid]]
        for pid in mudados:                       # como no caso geral: primeiro saem, depois entram
            self.renderer.remover(pid)
            del exibidos[pid]
        for pid, p in refeitos.items():
            if exibidos.get(pid) != p:
                if p.elemento_id not in trocados:
                    self.renderer.adicionar(p)
                exibidos[pid] = p

    # --- as peças do IFC que não são elemento (AS.2g) ---------------------------------------------------------------------
    def _por_soltas(self) -> None:
        from estructo.aplicacoes import metalica_soltas as ms
        self._trocar_soltas(ms.solidos(self.edificio) if self.mostrar_soltas and self.edificio is not None else ())

    def _trocar_soltas(self, novas: tuple) -> None:
        if novas == self.soltas:
            return
        ficam = set(map(id, novas)) & set(map(id, self.soltas))
        for p in self.soltas:
            if id(p) not in ficam:
                self.renderer.remover(p.id)
        for p in novas:
            if id(p) not in ficam:
                self.renderer.adicionar(p)
        self.soltas = novas
        self._avisar_visibilidade()

    def ligar_soltas(self, ligar: bool) -> None:
        self.mostrar_soltas = bool(ligar)
        if self._carga is None:                              # senão entram com a cena
            self._por_soltas()

    def soltas_a_vista(self) -> list[Prisma]:
        """As que o modo, o isolar e o sólido desligado não escondem."""
        if not self.soltas or self.isolados is not None or self.solido == SOLIDO_DESLIGADO:
            return []
        estados = self.estados_pavimentos()
        return [p for p in self.soltas if estados.get(p.pavimento_id, NORMAL) != OCULTO]

    # --- as peças exatas do aço (MET.22f) --------------------------------------------------------------------------------
    def _trocados(self) -> frozenset[str]:
        return self.detalhe.trocados - self._soltos if self.detalhe is not None else frozenset()

    def _do_detalhe(self) -> dict[str, Prisma]:
        return {p.id: p for p in self.detalhe.solidos if p.elemento_id not in self._soltos} if self.detalhe is not None else {}

    @property
    def detalhe_em_falta(self) -> bool:
        return self.detalhe is None or bool(self._soltos)

    def definir_detalhe(self, detalhe) -> None:
        """Os perfis cortados, as chapas e os parafusos no lugar do sólido simples dos elementos de aço; None volta ao modelo. O que a cena
        guarda em `por_elemento` não muda: caixa, seleção, ocultar e isolar são os do elemento."""
        if detalhe is self.detalhe and not self._soltos:
            return
        antes, trocados = self._do_detalhe(), self._trocados()
        self.detalhe, self._soltos = detalhe, set()
        self._trocar_no_renderer(antes, trocados)

    def _soltar_do_detalhe(self, ids: set[str]) -> None:
        """O elemento editado volta ao sólido do modelo até o detalhe novo chegar."""
        if self.detalhe is None or ids <= self._soltos:
            return
        antes, trocados = self._do_detalhe(), self._trocados()
        self._soltos |= ids
        self._trocar_no_renderer(antes, trocados)

    def _trocar_no_renderer(self, antes: dict[str, Prisma], trocados: frozenset[str]) -> None:
        novos, agora = self._do_detalhe(), self._trocados()
        for pid, p in antes.items():
            if novos.get(pid) != p:
                self.renderer.remover(pid)
        for pid, p in novos.items():
            if antes.get(pid) != p:
                self.renderer.adicionar(p)
        if trocados != agora:
            for pid, p in self._exibidos.items():
                if p.elemento_id in agora and p.elemento_id not in trocados:
                    self.renderer.remover(pid)
                elif p.elemento_id in trocados and p.elemento_id not in agora:
                    self.renderer.adicionar(p)

    def desenhados(self) -> list[Prisma]:
        """`mostrados`, com as peças exatas no lugar dos elementos trocados por elas."""
        lista = self.mostrados() + self.soltas_a_vista()
        if self.detalhe is None:
            return lista
        estados, escondidos, trocados = self.estados_pavimentos(), self.escondidos(), self._trocados()
        return [p for p in lista if p.elemento_id not in trocados] + [
            p for p in self._do_detalhe().values() if estados.get(p.pavimento_id, NORMAL) != OCULTO and not na_chave(p, escondidos)]

    def prismas(self) -> list[Prisma]:
        return [p for lista in self.por_elemento.values() for p in lista]

    # --- peças (28/11/2026) ----------------------------------------------------------------
    def prismas_de(self, chave: str) -> list[Prisma]:
        """Prismas do elemento ou só os da peça."""
        if chave in self.por_elemento:
            return self.por_elemento[chave]
        elemento = elemento_da_chave(chave)
        if elemento == chave:
            return []
        return [p for p in self.por_elemento.get(elemento, ()) if peca_de(p) == chave]

    def _prismas_do_escopo(self, elemento_id: str, faixa_z: tuple[float, float] | None = None) -> list[Prisma]:
        """Os prismas do elemento que definem o escopo: os da faixa de cotas (o lance do pilar) ou, fora do pilar, só
        a primeira ocorrência (a viga do pavimento tipo repetido aparece uma vez)."""
        prismas = list(self.por_elemento.get(elemento_id, ()))
        if faixa_z is not None:
            zb, zt = faixa_z
            return [p for p in prismas if p.z1 > zb + 1e-6 and p.z0 < zt - 1e-6]
        if prismas and prismas[0].tipo != "Pilar":
            primeira = min(p.ocorrencia for p in prismas)
            prismas = [p for p in prismas if p.ocorrencia == primeira]
        return prismas

    def vizinhos(self, elemento_id: str, folga: float = 0.02, excluir_tipos: Iterable[str] = (),
                 faixa_z: tuple[float, float] | None = None) -> list[str]:
        """Os elementos que tocam este (caixas envolventes que se encostam, com a `folga` em m): as vigas que chegam no
        pilar, os pilares e as vigas que apoiam a viga, o pilar sobre a sapata. Para o «ver em 3D» dos relatórios
        (pedido do Eng. Rodrigo, 28/11/2026: o pilar em 3D com as vigas chegando nele em transparência)."""
        caixa = self.caixa(self._prismas_do_escopo(elemento_id, faixa_z))
        if caixa is None:
            return []
        x0, y0, z0, x1, y1, z1 = caixa
        excluir = frozenset(excluir_tipos)
        saida = []
        for outro, prismas in self.por_elemento.items():
            if outro == elemento_id or any(p.tipo in excluir for p in prismas):
                continue
            for p in prismas:
                a = p.caixa
                if (a[0] <= x1 + folga and a[3] >= x0 - folga and a[1] <= y1 + folga and a[4] >= y0 - folga
                        and a[2] <= z1 + folga and a[5] >= z0 - folga):
                    saida.append(outro)
                    break
        return saida

    def caixa_de_escopo(self, elemento_id: str, margem: float = 1.0,
                        faixa_z: tuple[float, float] | None = None) -> tuple[Vetor, Vetor] | None:
        """A caixa de escopo do «ver em 3D» (pedido do Eng. Rodrigo, 28/11/2026: «mostre os elementos como uma caixa
        de escopo, mais próximo dos nós»): a caixa do elemento (do lance, com `faixa_z`) com `margem` m em volta; os
        vizinhos aparecem só no trecho junto aos nós."""
        caixa = self.caixa(self._prismas_do_escopo(elemento_id, faixa_z))
        if caixa is None:
            return None
        return (tuple(caixa[i] - margem for i in range(3)), tuple(caixa[i + 3] + margem for i in range(3)))

    def focar(self, elemento_id: str, opacidade: float = 0.35, margem: float | None = 1.0,
              faixa_z: tuple[float, float] | None = None) -> list[str]:
        """Isola o elemento com os vizinhos, os vizinhos transparentes, recorta pela caixa de escopo (`margem` None
        não recorta) e seleciona o elemento; devolve os vizinhos. As lajes ficam de fora (cobrem o pilar e as vigas
        na vista; o pedido fala das vigas que chegam)."""
        viz = self.vizinhos(elemento_id, excluir_tipos=("Laje",), faixa_z=faixa_z)
        self.isolar([elemento_id, *viz])
        self.definir_transparencia(self.transparentes & frozenset(self.por_elemento), False)
        if viz:
            self.definir_transparencia(viz, True, max(OPACIDADE_MINIMA, opacidade))
        escopo = self.caixa_de_escopo(elemento_id, margem, faixa_z) if margem is not None else None
        self.cortar(CaixaCorte(*escopo) if escopo is not None else None)
        self.selecionar([elemento_id])
        return viz

    def existe(self, chave: str) -> bool:
        return bool(self.prismas_de(chave))

    def pecas_de(self, elemento_id: str) -> list[str]:
        """Peças do elemento, na ordem dos prismas."""
        return list(dict.fromkeys(peca_de(p) for p in self.por_elemento.get(elemento_id, ())))

    def chave_escolhida(self, peca: str | None) -> str | None:
        """O que o clique escolhe: a peça, se o elemento tem mais de uma; senão o próprio elemento (a maioria)."""
        if not peca:
            return peca
        if peca in self.soldas_do_mapa:                  # MET.25e: o cordão escolhe a peça que ele solda
            return self.soldas_do_mapa[peca][1][1]
        elemento = elemento_da_chave(peca)
        return peca if len(self.pecas_de(elemento)) > 1 else elemento

    def _escondido(self, chave: str, escondidos: frozenset[str]) -> bool:
        return chave in escondidos or elemento_da_chave(chave) in escondidos or (
            chave in self.por_elemento and all(peca_de(p) in escondidos for p in self.por_elemento[chave]))

    # --- modos (pavimento isolado, vizinhos esmaecidos, edifício) -------------------------------
    def estados_pavimentos(self) -> dict[str, str]:
        if self.edificio is None:
            return {}
        ordem = [p.id for p in sorted(self.edificio.pavimentos, key=lambda p: p.cota)]
        if self.modo == "edificio" or self.pavimento_ativo not in ordem:
            return {i: NORMAL for i in ordem}
        k = ordem.index(self.pavimento_ativo)
        estados = {i: OCULTO for i in ordem}
        estados[self.pavimento_ativo] = NORMAL
        if self.modo == "vizinhos":
            for j in (k - 1, k + 1):
                if 0 <= j < len(ordem):
                    estados[ordem[j]] = ESMAECIDO
        return estados

    def definir_modo(self, modo: str, pavimento_id: str | None = None) -> dict[str, str]:
        """Troca o modo e o pavimento ativo; a câmera não muda (PLANEJAMENTO 5.1)."""
        if modo not in MODOS:
            raise ValueError(f"modo desconhecido: {modo}")
        self.modo, self.pavimento_ativo = modo, pavimento_id
        estados = self.estados_pavimentos()
        self.renderer.definir_estados(estados)
        return estados

    def mostrados(self) -> list[Prisma]:
        """Prismas que o modo, o ocultar e o isolar não escondem (antes do corte)."""
        estados = self.estados_pavimentos()
        escondidos = self.escondidos()
        return [p for p in self.prismas() if estados.get(p.pavimento_id, NORMAL) != OCULTO
                and not na_chave(p, escondidos)]

    # --- ocultar, isolar, transparência (I.4) --------------------------------------------------
    def escondidos(self) -> frozenset[str]:
        """Elementos fora do desenho: os ocultos e, com isolamento, todos os que não estão isolados."""
        fora = set(self.ocultos) | set(self.ocultos_grupos) | self._fora_por_layer()
        if self.isolados is not None:
            pecas_isoladas: dict[str, set[str]] = {}
            for i in self.isolados:
                if i not in self.por_elemento:
                    pecas_isoladas.setdefault(elemento_da_chave(i), set()).add(i)
            for e in self.por_elemento:
                if e in self.isolados:
                    continue
                if e in pecas_isoladas:              # isolada só uma peça: as outras do elemento saem
                    fora |= set(self.pecas_de(e)) - pecas_isoladas[e]
                else:
                    fora.add(e)
        return frozenset(i for i in fora if self.existe(i))

    def _fora_por_layer(self) -> set[str]:
        """Elementos de layer oculto ou congelado na caixa de layers do modelador."""
        layers = self.layers_de(self.edificio) if self.layers_de is not None and self.edificio is not None else None
        if layers is None or not layers.estado.esconde:
            return set()
        return layers.invisiveis((i, prismas[0].tipo if prismas else "") for i, prismas in self.por_elemento.items())

    def _avisar_visibilidade(self) -> None:
        definir_apagados = getattr(self.renderer, "definir_apagados", None)
        if definir_apagados is not None:
            definir_apagados(self.apagados())
        transparentes = frozenset(i for i in self.transparentes if self.existe(i))
        opacidades = {i: self.opacidade(i) for i in transparentes}
        escondidos = escondidos_render = self.escondidos()
        if self.solido == SOLIDO_DESLIGADO:              # K.5: a vista analítica desliga o sólido físico
            escondidos_render = frozenset(self.por_elemento)
        elif self.solido == SOLIDO_TRANSPARENTE:
            transparentes = frozenset(self.por_elemento) - escondidos_render
            opacidades = {i: self.opacidade_solido for i in transparentes}
        if soltas := frozenset(p.elemento_id for p in self.soltas):
            if self.solido == SOLIDO_TRANSPARENTE and self.isolados is None:
                transparentes |= soltas
                opacidades |= dict.fromkeys(soltas, self.opacidade_solido)
            elif self.solido == SOLIDO_DESLIGADO or self.isolados is not None:
                escondidos_render |= soltas                  # isolar mostra só o que se escolheu
        # a solda some com uma das peças dela, também quando a peça foi apagada depois do processamento
        fora = {k for k, (_s, pecas) in self.soldas_do_mapa.items()
                if self.solido == SOLIDO_DESLIGADO or any(not self.existe(i) or self._escondido(i, escondidos_render) for i in pecas)}
        self.renderer.definir_visibilidade(escondidos_render | fora, transparentes, opacidades)
        saem = {i for i in self.selecao if self._escondido(i, escondidos)}
        if saem:                                         # o que sai do desenho sai da seleção
            self.selecionar(self.selecao - saem)

    def ocultar(self, ids: Iterable[str]) -> frozenset[str]:
        self.ocultos = self.ocultos | frozenset(ids)
        self._avisar_visibilidade()
        return self.escondidos()

    def mostrar(self, ids: Iterable[str]) -> frozenset[str]:
        """G.2: tira estes elementos do ocultar (o olho do painel Modelos); o isolamento não muda."""
        self.ocultos = self.ocultos - frozenset(ids)
        self._avisar_visibilidade()
        return self.escondidos()

    def isolar(self, ids: Iterable[str]) -> frozenset[str]:
        """Mostra só estes elementos (os ocultos continuam ocultos); lista vazia não isola nada."""
        ids = frozenset(i for i in ids if self.existe(i))
        self.isolados = ids or None
        self._avisar_visibilidade()
        return self.escondidos()

    def definir_estilo(self, estilo: EstiloVisualizacao) -> None:
        """Estilo de visualização do projeto (cor e opacidade por tipo, seção cortada): vale para a vista inteira."""
        erros = estilo.validar()
        if erros:
            raise ValueError("; ".join(erros))
        self.estilo = estilo
        self.renderer.definir_estilo(estilo)

    def mostrar_tudo(self) -> None:
        """Desfaz o ocultar e o isolar (a transparência fica)."""
        self.ocultos, self.isolados = frozenset(), None
        self._avisar_visibilidade()

    def definir_cor(self, ids: Iterable[str], cor: Cor | None) -> dict[str, Cor]:
        """Cor própria dos elementos (VIS-05); None volta à cor do tipo. Cada componente de 0 a 1."""
        if cor is not None and (len(cor) != 3 or any(not 0.0 <= c <= 1.0 for c in cor)):
            raise ValueError("cor: três componentes de 0 a 1")
        novas = dict(self.cores)
        for i in ids:
            if cor is None:
                novas.pop(i, None)
            else:
                novas[i] = tuple(float(c) for c in cor)
        self.cores = novas
        # todas as cores vão ao renderer, inclusive de elemento apagado: se ele voltar pelo desfazer, volta pintado
        self.renderer.definir_cores(self.cores_efetivas())
        return self.cores

    mapa_cores: dict[str, Cor] | None = None        # R.12: cor por resultado (elemento, peça ou trecho); None = desligado

    soldas_do_mapa: dict = {}                       # MET.25e: chave → (sólido, (principal, secundária)); só com o mapa ligado

    chapas_no_mapa: bool = False                    # AS.8c: no mapa por lote as chapas perdem a cor do layer delas

    def definir_mapa(self, cores: dict[str, Cor] | None, soldas: dict | None = None, chapas: bool = False) -> None:
        """R.12: com o mapa ligado só valem as cores dele, e quem não está nele vira um vulto fora do clique. As cores,
        o ocultar e a transparência do usuário ficam guardados e voltam ao desligar. `soldas`: as que entram no desenho enquanto ele dura. `chapas`: a chapa na cor da peça dela."""
        chapas = chapas and cores is not None
        soldas = {} if cores is None else {k: v for k, v in (soldas or {}).items() if k in cores}
        if cores == self.mapa_cores and soldas == self.soldas_do_mapa and chapas == self.chapas_no_mapa:
            return
        for k, (solido, _pecas) in self.soldas_do_mapa.items():
            if soldas.get(k) != self.soldas_do_mapa[k]:
                self.renderer.remover(solido.id)
        for k, v in soldas.items():
            if self.soldas_do_mapa.get(k) != v:
                self.renderer.adicionar(v[0])
        self.soldas_do_mapa = soldas
        self.mapa_cores, self.chapas_no_mapa = cores, chapas
        if hasattr(self.renderer, "definir_no_mapa"):
            self.renderer.definir_no_mapa(cores is not None, chapas)
        self.renderer.definir_cores(self.cores_efetivas())
        self._avisar_visibilidade()

    def apagados(self) -> frozenset[str]:
        """R.12: os elementos e peças sem cor no mapa ligado."""
        mapa = self.mapa_cores
        if mapa is None:
            return frozenset()
        saida = set()
        for e in self.por_elemento:
            if e in mapa:
                continue
            trechos = list(map(trecho_de, self.por_elemento[e]))
            if not mapa.keys().isdisjoint(trechos):              # AS.8c: a viga com um vão em cada lote
                saida.update(k for k in trechos if k not in mapa)
                continue
            pecas = self.pecas_de(e)
            fora = [k for k in pecas if k not in mapa]
            saida.update([e] if len(fora) == len(pecas) else fora)
        saida.update(p.elemento_id for p in self.soltas)           # AS.2g: não têm resultado
        return frozenset(saida)

    def cores_efetivas(self) -> dict[str, Cor]:
        """As cores dos layers do aço, as dos grupos do organizador e, por cima, as próprias: a cor dada a um elemento vence a do grupo
        das peças dele (a peça vence o elemento na busca, por isso as peças do grupo pintadas pelo usuário saem)."""
        if self.mapa_cores is not None:
            return dict(self.mapa_cores)
        grupos = {c: v for c, v in self.cores_grupos.items()
                  if c not in self.cores and elemento_da_chave(c) not in self.cores}
        proprias = grupos | dict(self.cores)
        return {i: c for i, c in self.cores_layers.items() if i not in proprias} | proprias

    def _ler_cores_dos_layers(self) -> None:
        """Os elementos metálicos na cor do layer deles (pedido do Eng. Rodrigo de 25/12/2026)."""
        from estructo.modelo.layers_modelo import cores_do_aco
        cores = cores_do_aco(self.edificio) if self.edificio is not None else {}
        if cores != self.cores_layers:
            self.cores_layers = cores
            self.renderer.definir_cores(self.cores_efetivas())

    def definir_grupos(self, cores: dict[str, Cor], ocultos: Iterable[str]) -> None:
        """Organizador: cor das chaves dos grupos visíveis com cor e as chaves dos grupos com o olho fechado."""
        cores, ocultos = dict(cores), frozenset(ocultos)
        if cores != self.cores_grupos:
            self.cores_grupos = cores
            self.renderer.definir_cores(self.cores_efetivas())
        if ocultos != self.ocultos_grupos:
            self.ocultos_grupos = ocultos
            self._avisar_visibilidade()

    def definir_solido(self, modo: str, opacidade: float | None = None) -> None:
        """K.5: sólido físico sob a vista analítica: normal, transparente (com a opacidade) ou desligado. Não mexe no
        ocultar, isolar e transparência da vista (voltam como estavam no normal)."""
        if modo not in (SOLIDO_NORMAL, SOLIDO_TRANSPARENTE, SOLIDO_DESLIGADO):
            raise ValueError(f"sólido desconhecido: {modo}")
        if opacidade is not None:
            if not OPACIDADE_MINIMA <= opacidade <= 1.0:
                raise ValueError(f"opacidade de {OPACIDADE_MINIMA:g} a 1")
            self.opacidade_solido = float(opacidade)
        self.solido = modo
        self._avisar_visibilidade()

    def definir_fantasma(self, ligado: bool) -> None:
        """Modo fantasma: os escondidos (ocultar, isolar) ficam desenhados quase transparentes, fora da escolha."""
        self.fantasma = bool(ligado)
        definir = getattr(self.renderer, "definir_fantasma", None)
        if definir is not None:
            definir(self.fantasma)

    def definir_exibicao(self, exibicao: str) -> None:
        """Estilo de exibição da vista: opaco, transparente, raio X, wireframe, só as ligações opacas ou unifilar."""
        if exibicao not in EXIBICOES:
            raise ValueError(f"estilo de exibição '{exibicao}' desconhecido")
        self.exibicao = exibicao
        definir = getattr(self.renderer, "definir_exibicao", None)
        if definir is not None:
            self.renderer.ler_unifilar = self.unifilar
            definir(exibicao)

    def unifilar(self):
        """IU.EX3: as linhas das peças de aço, os nós e os apoios do modelo de agora. O layer «Nós» desligado tira os nós e os apoios."""
        from estructo.aplicacoes import unifilar as un
        if self.edificio is None:
            return un.Unifilar()
        layers = self.layers_de(self.edificio) if self.layers_de is not None else None
        return un.do_edificio(self.edificio, self.por_elemento, layers is None or layers.ligado("nos"))

    def definir_opacidade_modelos(self, opacidade: float) -> float:
        """Opacidade de todos os modelos (o «Ajustar transparência» do Trimble): 1 = opacos; de 0,05 a 1."""
        opacidade = min(1.0, max(OPACIDADE_MODELOS_MINIMA, float(opacidade)))
        self.opacidade_modelos = opacidade
        definir = getattr(self.renderer, "definir_opacidade_modelos", None)
        if definir is not None:
            definir(opacidade)
        return opacidade

    def fantasmas(self) -> frozenset[str]:
        """O que aparece como fantasma: os escondidos que existem, com o modo ligado."""
        return self.escondidos() if self.fantasma else frozenset()

    def opacidade(self, elemento_id: str) -> float:
        """Opacidade do elemento transparente (1 = opaco); sem valor próprio, a padrão da transparência."""
        return self.opacidades.get(elemento_id, OPACIDADE_TRANSPARENTE)

    def definir_transparencia(self, ids: Iterable[str], transparente: bool = True,
                              opacidade: float | None = None) -> frozenset[str]:
        """Liga ou tira a transparência; `opacidade` (de 0,05 a 1) é o grau para estes elementos (VIS-07)."""
        if opacidade is not None and not OPACIDADE_MINIMA <= opacidade <= 1.0:
            raise ValueError(f"opacidade de {OPACIDADE_MINIMA:g} a 1")
        ids = frozenset(ids)
        self.transparentes = (self.transparentes | ids) if transparente else (self.transparentes - ids)
        for i in ids:
            if transparente and opacidade is not None:
                self.opacidades[i] = float(opacidade)
            elif not transparente:
                self.opacidades.pop(i, None)
        self._avisar_visibilidade()
        return self.transparentes

    # --- seleção -------------------------------------------------------------------------
    def selecionar(self, ids: Iterable[str]) -> frozenset[str]:
        """Seleciona elementos (IDs do modelo); IDs sem sólido na cena ou escondidos (ocultos, fora do isolamento)
        são ignorados (D-27)."""
        escondidos = self.escondidos()
        self.selecao = frozenset(i for i in ids if self.existe(i) and not self._escondido(i, escondidos))
        self.renderer.definir_selecao(self.selecao)
        return self.selecao

    def _limpar_selecao_inexistente(self) -> None:
        restante = frozenset(i for i in self.selecao if self.existe(i))
        if restante != self.selecao:
            self.selecionar(restante)

    # --- corte ---------------------------------------------------------------------------
    def cortar(self, corte: Corte | None) -> None:
        """Plano de corte (fica o lado da normal) ou caixa de corte (fica o de dentro); None tira o corte."""
        self.corte = corte
        self.renderer.definir_corte(corte)

    def visiveis(self) -> list[Prisma]:
        """Filtro grosseiro pela caixa envolvente: com plano, fica o prisma com algum canto do lado mantido ou no
        plano; com caixa, o prisma cuja caixa envolvente toca a de corte. O corte de verdade (a parte do prisma além
        do plano) é feito pelo renderer."""
        if self.corte is None:
            return self.prismas()
        saida = []
        for p in self.prismas():
            x0, y0, z0, x1, y1, z1 = p.caixa
            if isinstance(self.corte, CaixaCorte) and not self.corte.livre:
                lo, hi = self.corte.minimo, self.corte.maximo
                if all(a <= hi[i] + 1e-9 and b >= lo[i] - 1e-9 for i, (a, b) in enumerate(((x0, x1), (y0, y1),
                                                                                            (z0, z1)))):
                    saida.append(p)
                continue
            cantos = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
            if all(any(pl.distancia(c) >= -1e-9 for c in cantos) for pl in planos_do_corte(self.corte)):
                saida.append(p)
        return saida

    # --- câmera --------------------------------------------------------------------------
    def caixa(self, prismas: Iterable[Prisma] | None = None) -> tuple[float, ...] | None:
        lista = list(self.prismas() if prismas is None else prismas)
        if not lista:
            return None
        caixas = [p.caixa for p in lista]
        return (min(c[0] for c in caixas), min(c[1] for c in caixas), min(c[2] for c in caixas),
                max(c[3] for c in caixas), max(c[4] for c in caixas), max(c[5] for c in caixas))

    def enquadrar(self, ids: Iterable[str] | None = None, caixa: tuple[float, ...] | None = None) -> Camera:
        """Alvo no centro da caixa (do modelo, dos elementos dados ou a `caixa` (x0, y0, z0, x1, y1, z1) dada, como a
        de escopo); a câmera recua na direção atual até 1,5 diagonal, ou mais quando os cantos da caixa não couberem
        com o campo de visão e a proporção da vista (peça esbelta em pé, vista estreita); na ortogonal, a escala passa
        a 1,1 diagonal, ou mais pelo mesmo motivo."""
        if caixa is None:
            prismas = self.mostrados() + self.soltas_a_vista() if ids is None else [p for i in ids for p in self.prismas_de(i)]
            caixa = self.caixa(prismas)
        if caixa is None:
            return self.camera
        x0, y0, z0, x1, y1, z1 = caixa
        alvo = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
        diagonal = math.dist((x0, y0, z0), (x1, y1, z1)) or 1.0
        d = [self.camera.posicao[i] - self.camera.alvo[i] for i in range(3)]
        n = math.sqrt(sum(c * c for c in d))
        if n <= 1e-12:                                   # câmera sobre o alvo: volta à direção isométrica
            d, n = [1.0, -1.0, 1.0], math.sqrt(3.0)
        c = self.camera
        d = [k / n for k in d]
        proporcao = getattr(self.renderer, "proporcao", None)             # largura / altura; sem imagem, não limita
        vista = (caixa, d, c.cima, c.campo_visao, proporcao() if proporcao else None)
        justo, com_folga = recuo_que_cabe(*vista), recuo_que_cabe(*vista, FOLGA_DO_ENQUADRAR)
        distancia, escala = (minimo if j <= minimo else f                 # o que já cabe fica no recuo de sempre
                             for minimo, j, f in zip((1.5 * diagonal, 1.1 * diagonal), justo, com_folga))
        posicao = tuple(alvo[i] + d[i] * distancia for i in range(3))
        self.camera = Camera(alvo, posicao, c.cima, c.ortogonal, c.campo_visao, escala)
        self.renderer.definir_camera(self.camera)
        return self.camera

    def ver_corte(self, regiao: RegiaoCorte, a, b, profundidade: float = 0.0) -> Camera:
        """J.1q: liga a região do corte da planta e põe a câmera ortogonal de frente para o plano (olhando na direção
        do corte, cima = Z). O enquadramento é o trecho a → b na horizontal e as cotas do que fica dentro da região
        na vertical, com 5 % de folga; o alvo fica no meio da caixa de escopo."""
        self.cortar(regiao)
        mostrados = {id(p) for p in self.mostrados()}             # o modo e o ocultar valem no enquadramento
        caixa = self.caixa([p for p in self.visiveis() if id(p) in mostrados])
        if caixa is None:
            caixa = self.caixa()
        if caixa is None:
            return self.camera
        z0, z1 = caixa[2], caixa[5]
        comprimento = math.dist(a, b)
        v = regiao.direcao
        h = max(float(profundidade), 0.0)
        alvo = ((a[0] + b[0]) / 2 + v[0] * h / 2, (a[1] + b[1]) / 2 + v[1] * h / 2, (z0 + z1) / 2)
        recuo = 1.5 * math.hypot(comprimento, z1 - z0, h) or 1.0
        posicao = tuple(alvo[i] - v[i] * recuo for i in range(3))
        c = self.camera
        self.camera = Camera(alvo, posicao, (0.0, 0.0, 1.0), True, c.campo_visao,
                             1.05 * max(z1 - z0, comprimento, 0.5))
        self.renderer.definir_camera(self.camera)
        return self.camera

    def vista_padrao(self, nome: str) -> Camera:
        """Topo, frente, trás, esquerda, direita (ortogonais) ou isométrica (perspectiva), enquadrando o que o modo
        mostra."""
        direcao, cima, ortogonal = VISTAS_PADRAO[nome]
        c = self.camera
        alvo = c.alvo
        self.camera = Camera(alvo, tuple(alvo[i] + direcao[i] for i in range(3)), cima, ortogonal,
                             c.campo_visao, c.escala_ortogonal)
        return self.enquadrar()


def _montar_cena(edificio, malhas: bool = False) -> tuple[dict, dict, tuple]:
    """Os sólidos do edifício por elemento e o recorte dos encontros (a montagem de `Cena3D.carregar`); com `malhas`,
    também a malha de cada peça recortada (fica guardada em `malha3d._peca`; mesmo resultado, feito antes).
    IU.F164: e a vizinhança das edições, que o 1º comando montava na linha da tela (~50 ms na OBRA-7)."""
    por_elemento = solidos_do_edificio(edificio) | solidos_volumetria_do_edificio(edificio)   # N.2
    if getattr(edificio, "detalhamentos_metalicos", ()):
        from estructo.aplicacoes import metalica_soltas
        metalica_soltas.solidos(edificio)                    # ficam guardadas para a linha da tela (AS.2g)
    recortados = recortar_encontros([p for lista in por_elemento.values() for p in lista])
    if malhas:
        from estructo.geometria.malha3d import _peca_ou_vazia
        from estructo.prioridade import ceder
        for lista in recortados.values():
            ceder()
            for p in lista:
                _peca_ou_vazia(p)
    return por_elemento, recortados, _vizinhanca(por_elemento)


def _vizinhanca(por_elemento) -> tuple[CantosGuardados, IndiceVizinhos]:
    """IU.F164: as vigas esticadas até o canto fechado e o índice dos vizinhos com elas, como no recorte."""
    cantos = CantosGuardados(por_elemento)
    return cantos, IndiceVizinhos({ident: cantos.esticar(ps) for ident, ps in por_elemento.items()})


def preparar(edificio) -> None:
    """IU.F24 (06/12/2026): faz antes, numa linha de cálculo (abrir projeto), o recorte dos encontros e a malha de cada
    prisma que `Cena3D.carregar` vai pedir na linha da interface (1,0 s + 0,9 s no edifício-modelo). As duas contas
    ficam guardadas pelo valor dos prismas (`recortar_encontros` guarda a última, `malha3d._peca` cada prisma); a
    cena depois só as acha prontas, com o mesmo resultado. Sem efeito na tela: se o edifício mudar antes, só não acha."""
    from estructo.geometria.malha3d import _peca_ou_vazia      # 07/12/2026 (OBRA-2): peça ruim não derruba a abertura
    por_elemento = solidos_do_edificio(edificio) | solidos_volumetria_do_edificio(edificio)
    recortados = recortar_encontros([p for lista in por_elemento.values() for p in lista])
    for lista in recortados.values():
        for p in lista:
            _peca_ou_vazia(p)
