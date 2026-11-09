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


class Renderer(Protocol):
    def adicionar(self, prisma: Prisma) -> None: ...
    def remover(self, prisma_id: str) -> None: ...
    def definir_selecao(self, ids: frozenset[str]) -> None: ...
    def definir_corte(self, plano: PlanoCorte | None) -> None: ...
    def definir_camera(self, camera: Camera) -> None: ...


@dataclass
class RendererNulo:
    """Renderer sem imagem: guarda o estado e conta as chamadas (testes e CI sem GPU)."""
    prismas: dict[str, Prisma] = field(default_factory=dict)
    selecao: frozenset[str] = frozenset()
    corte: PlanoCorte | None = None
    camera: Camera | None = None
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


class Cena3D:
    def __init__(self, renderer: Renderer | None = None) -> None:
        self.renderer: Renderer = renderer if renderer is not None else RendererNulo()
        self.edificio = None
        self.por_elemento: dict[str, list[Prisma]] = {}
        self.selecao: frozenset[str] = frozenset()
        self.corte: PlanoCorte | None = None
        self.camera = Camera()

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
        apagados = {e.id for e in diferenca.apagados}
        for ident in afetados:
            for p in self.por_elemento.pop(ident, []):
                self.renderer.remover(p.id)
            novos = [] if ident in apagados else solidos_do_elemento(self.edificio, ident)
            if novos:
                self.por_elemento[ident] = novos
                for p in novos:
                    self.renderer.adicionar(p)
        self._limpar_selecao_inexistente()
        return afetados

    def prismas(self) -> list[Prisma]:
        return [p for lista in self.por_elemento.values() for p in lista]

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
        prismas = None if ids is None else [p for i in ids for p in self.por_elemento.get(i, [])]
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
