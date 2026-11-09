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

from estructo.geometria.solidos import Prisma, solidos_do_edificio, solidos_do_elemento

Vetor = tuple[float, float, float]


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


@dataclass
class Camera:
    alvo: Vetor = (0.0, 0.0, 0.0)
    posicao: Vetor = (10.0, -10.0, 10.0)
    cima: Vetor = (0.0, 0.0, 1.0)
    ortogonal: bool = False
    campo_visao: float = math.radians(45.0)   # perspectiva; o enquadrar supõe ≥ 39° (distância = 3 × raio)
    escala_ortogonal: float = 10.0            # m, altura visível na projeção ortogonal


# Modos do 3D ao lado da planta (PLANEJAMENTO 5.1). "vizinhos": o pavimento de baixo e o de cima esmaecidos e o
# resto oculto (hipótese D-26). Sem pavimento ativo, qualquer modo mostra o edifício inteiro.
MODOS = {"isolado": "Pavimento isolado", "vizinhos": "Vizinhos esmaecidos", "edificio": "Edifício inteiro"}
NORMAL, ESMAECIDO, OCULTO = "normal", "esmaecido", "oculto"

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
    def definir_corte(self, plano: PlanoCorte | None) -> None: ...
    def definir_camera(self, camera: Camera) -> None: ...
    def definir_estados(self, estados: dict[str, str]) -> None: ...   # pavimento_id → normal/esmaecido/oculto


@dataclass
class RendererNulo:
    """Renderer sem imagem: guarda o estado e conta as chamadas (testes e CI sem GPU)."""
    prismas: dict[str, Prisma] = field(default_factory=dict)
    selecao: frozenset[str] = frozenset()
    corte: PlanoCorte | None = None
    camera: Camera | None = None
    estados: dict[str, str] = field(default_factory=dict)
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

    def definir_corte(self, plano: PlanoCorte | None) -> None:
        self.corte = plano
        self.chamadas.append(("corte", "" if plano is None else repr(plano)))

    def definir_camera(self, camera: Camera) -> None:
        self.camera = camera
        self.chamadas.append(("camera", repr(camera)))

    def definir_estados(self, estados: dict[str, str]) -> None:
        self.estados = dict(estados)
        self.chamadas.append(("estados", ",".join(f"{k}={v}" for k, v in sorted(estados.items()))))


class Cena3D:
    def __init__(self, renderer: Renderer | None = None) -> None:
        self.renderer: Renderer = renderer if renderer is not None else RendererNulo()
        self.edificio = None
        self.por_elemento: dict[str, list[Prisma]] = {}
        self.selecao: frozenset[str] = frozenset()
        self.corte: PlanoCorte | None = None
        self.camera = Camera()
        self.modo = "edificio"
        self.pavimento_ativo: str | None = None

    # --- conteúdo ------------------------------------------------------------------------
    def carregar(self, edificio) -> None:
        """Monta a cena inteira (abrir projeto, trocar de edifício, mudar plantas ou cotas)."""
        for prismas in self.por_elemento.values():
            for p in prismas:
                self.renderer.remover(p.id)
        self.edificio = edificio
        self.por_elemento = solidos_do_edificio(edificio)
        for prismas in self.por_elemento.values():
            for p in prismas:
                self.renderer.adicionar(p)
        self._limpar_selecao_inexistente()
        self.renderer.definir_estados(self.estados_pavimentos())

    def aplicar(self, diferenca) -> set[str]:
        """Atualiza só os elementos da diferença (criados, alterados, apagados). Abertura refaz a laje que
        a hospeda, antes e depois. Devolve os IDs de elementos refeitos."""
        if self.edificio is None:
            raise RuntimeError("cena sem edifício: chame carregar antes")
        if diferenca.edificio_id and diferenca.edificio_id != self.edificio.id:
            raise ValueError("diferença de outro edifício: chame carregar com o edifício certo")
        afetados: set[str] = set()
        for entrada in (*diferenca.criados, *diferenca.alterados, *diferenca.apagados):
            afetados.add(entrada.id)
            if entrada.tipo == "Abertura":
                for obj in (entrada.objeto, entrada.antes, entrada.depois):
                    if obj is not None and getattr(obj, "laje_id", ""):
                        afetados.add(obj.laje_id)
        for ident in afetados:
            for p in self.por_elemento.pop(ident, []):
                self.renderer.remover(p.id)
            # refeito pelo estado atual do edifício: serve igual para executar, desfazer e refazer (no desfazer de
            # uma criação o elemento já não existe e sai; no de uma remoção, volta)
            novos = solidos_do_elemento(self.edificio, ident)
            if novos:
                self.por_elemento[ident] = novos
                for p in novos:
                    self.renderer.adicionar(p)
        self._limpar_selecao_inexistente()
        return afetados

    def prismas(self) -> list[Prisma]:
        return [p for lista in self.por_elemento.values() for p in lista]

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
        """Prismas que o modo atual não oculta (antes do corte)."""
        estados = self.estados_pavimentos()
        return [p for p in self.prismas() if estados.get(p.pavimento_id, NORMAL) != OCULTO]

    # --- seleção -------------------------------------------------------------------------
    def selecionar(self, ids: Iterable[str]) -> frozenset[str]:
        """Seleciona elementos (IDs do modelo); IDs sem sólido na cena são ignorados."""
        self.selecao = frozenset(i for i in ids if i in self.por_elemento)
        self.renderer.definir_selecao(self.selecao)
        return self.selecao

    def _limpar_selecao_inexistente(self) -> None:
        restante = frozenset(i for i in self.selecao if i in self.por_elemento)
        if restante != self.selecao:
            self.selecionar(restante)

    # --- corte ---------------------------------------------------------------------------
    def cortar(self, plano: PlanoCorte | None) -> None:
        self.corte = plano
        self.renderer.definir_corte(plano)

    def visiveis(self) -> list[Prisma]:
        """Filtro grosseiro pela caixa envolvente: fica o prisma com algum canto do lado mantido ou no plano.
        O corte de verdade (a parte do prisma além do plano) é feito pelo renderer."""
        if self.corte is None:
            return self.prismas()
        saida = []
        for p in self.prismas():
            x0, y0, z0, x1, y1, z1 = p.caixa
            cantos = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
            if any(self.corte.distancia(c) >= -1e-9 for c in cantos):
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

    def enquadrar(self, ids: Iterable[str] | None = None) -> Camera:
        """Alvo no centro da caixa (do modelo ou dos elementos dados); a câmera recua na direção atual
        até 1,5 diagonal (3 × o raio da esfera envolvente), que cabe na vista com campo de visão ≥ 39°;
        na ortogonal, a escala passa a 1,1 diagonal."""
        prismas = self.mostrados() if ids is None else [p for i in ids for p in self.por_elemento.get(i, [])]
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
        posicao = tuple(alvo[i] + d[i] / n * 1.5 * diagonal for i in range(3))
        c = self.camera
        self.camera = Camera(alvo, posicao, c.cima, c.ortogonal, c.campo_visao, 1.1 * diagonal)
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
