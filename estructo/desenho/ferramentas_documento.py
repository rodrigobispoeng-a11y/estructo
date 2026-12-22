"""Ferramentas de desenho e edição do documento de desenho (P.2a, ADR-0007). Sem Qt.

Cada ferramenta recebe os cliques (já com snap, em m) e devolve a `DiferencaDocumento` a executar quando tem pontos
suficientes, com o mesmo planejamento de `comandos_documento` (desfazer). A vista só liga o mouse e o teclado:
- clique → `clicar(doc, selecionados, ponto)`; Enter ou botão direito → `concluir(doc)`; U → `desfazer_ponto()`;
- `previa(cursor)` dá as primitivas da linha elástica; `pedido` é a dica da barra de comando;
- `terminou` avisa que a vista volta ao Selecionar (regra de 11/11/2026: todo comando concluído volta ao Selecionar).

Linha e Polilinha juntam os pontos e criam tudo no Enter, num passo só de desfazer (a prévia mostra os trechos).
As de edição (Mover, Copiar, Rodar, Espelhar, Escalar) agem sobre a seleção e pedem os pontos como o AutoCAD:
- Mover e Copiar: ponto base e destino;
- Rodar: centro e um ponto na direção nova (o ângulo é o de +x até ele, anti-horário);
- Espelhar: dois pontos do eixo (cópia espelhada; o original fica);
- Escalar: centro, ponto de referência e ponto novo (fator = |novo − centro| / |referência − centro|);
- Estender: dois cantos da janela, ponto base e destino (os vértices da seleção dentro da janela andam).
"""
from __future__ import annotations

import math

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva

TOLERANCIA = 1e-9


def _ponto(p) -> tuple[float, float]:
    return float(p[0]), float(p[1])


class Ferramenta:
    nome = ""
    pedidos: tuple[str, ...] = ("Primeiro ponto", "Próximo ponto")
    de_edicao = False
    recusa_repetido = False

    def __init__(self, nivel: int = dd.NIVEL_PADRAO) -> None:
        self.nivel = nivel
        self.pontos: list[tuple[float, float]] = []
        self.terminou = False

    @property
    def pedido(self) -> str:
        return self.pedidos[min(len(self.pontos), len(self.pedidos) - 1)]

    def desfazer_ponto(self) -> None:
        if self.pontos:
            self.pontos.pop()

    def _novo(self, primitiva=None, anotacao=None) -> dd.ObjetoDesenho:
        return dd.ObjetoDesenho(self.nivel, primitiva, anotacao)

    def _criar(self, doc, *objetos) -> cd.DiferencaDocumento:
        self.terminou = True
        return cd.criar(doc, objetos)

    def clicar(self, doc, selecionados, ponto) -> cd.DiferencaDocumento | None:
        if self.de_edicao and not selecionados:
            raise cd.ComandoRecusado("Selecione os objetos antes do comando")
        ponto = _ponto(ponto)
        if self.recusa_repetido and self.pontos and math.dist(self.pontos[-1], ponto) <= TOLERANCIA:
            raise cd.ComandoRecusado("o ponto repete o anterior")      # duplo clique: sem trecho de comprimento zero
        self.pontos.append(ponto)
        return self._depois_do_clique(doc, list(selecionados))

    def _depois_do_clique(self, doc, selecionados):
        return None

    def concluir(self, doc) -> cd.DiferencaDocumento | None:
        """Enter ou botão direito: termina (as de vários pontos criam o que juntaram)."""
        self.terminou = True
        return None

    def previa(self, cursor) -> list[Primitiva]:
        """Linha elástica do último ponto até o cursor."""
        if not self.pontos:
            return []
        return [Primitiva("Linha", [self.pontos[-1], _ponto(cursor)])]


class _Linha(Ferramenta):
    nome = "Linha"
    recusa_repetido = True

    def previa(self, cursor):
        pts = [*self.pontos, _ponto(cursor)] if self.pontos else []
        return [Primitiva("Linha", [a, b]) for a, b in zip(pts, pts[1:])]

    def concluir(self, doc):
        self.terminou = True
        trechos = [(a, b) for a, b in zip(self.pontos, self.pontos[1:]) if math.dist(a, b) > TOLERANCIA]
        if not trechos:
            return None
        return cd.criar(doc, [self._novo(Primitiva("Linha", [a, b])) for a, b in trechos])


class _Polilinha(Ferramenta):
    nome = "Polilinha"
    recusa_repetido = True

    def previa(self, cursor):
        if not self.pontos:
            return []
        return [Primitiva("Polilinha", [*self.pontos, _ponto(cursor)])]

    def _polilinha(self, doc, fechada: bool):
        self.terminou = True
        if len(self.pontos) < (3 if fechada else 2):
            if fechada:
                self.terminou = False
                raise cd.ComandoRecusado("a polilinha fechada precisa de pelo menos três pontos")
            return None
        return cd.criar(doc, [self._novo(Primitiva("Polilinha", list(self.pontos), fechada=fechada))])

    def concluir(self, doc):
        return self._polilinha(doc, False)

    def fechar(self, doc):
        """C (fechar): liga o último ponto ao primeiro e termina."""
        return self._polilinha(doc, True)


class _Retangulo(Ferramenta):
    nome = "Retângulo"
    pedidos = ("Primeiro canto", "Canto oposto")

    def previa(self, cursor):
        if not self.pontos:
            return []
        return [Primitiva("Polilinha", self._cantos(self.pontos[0], _ponto(cursor)), fechada=True)]

    @staticmethod
    def _cantos(a, b):
        return [a, (b[0], a[1]), b, (a[0], b[1])]

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 2:
            return None
        a, b = self.pontos
        if abs(b[0] - a[0]) <= TOLERANCIA or abs(b[1] - a[1]) <= TOLERANCIA:
            self.pontos.pop()
            raise cd.ComandoRecusado("o retângulo precisa de largura e altura")
        return self._criar(doc, self._novo(Primitiva("Polilinha", self._cantos(a, b), fechada=True)))


class _Hachura(_Retangulo):
    """Hachura como o retângulo (pedido do Eng. Rodrigo, 22/11/2026): primeiro canto e canto oposto, com os snaps do
    desenho (vértices, faces e linhas); padrão `padrao` (os de `elementos.PADROES_HACHURA`, «Diagonal» por padrão)."""
    nome = "Hachura"

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, padrao: str = "Diagonal", **_outras) -> None:
        from estructo.modelo.elementos import PADROES_HACHURA
        super().__init__(nivel)
        if padrao not in PADROES_HACHURA:
            raise cd.ComandoRecusado(f"padrão de hachura desconhecido ({padrao})")
        self.padrao = padrao

    def _depois_do_clique(self, doc, selecionados):
        from estructo.modelo.elementos import DesenhoPlanta
        if len(self.pontos) < 2:
            return None
        a, b = self.pontos
        if abs(b[0] - a[0]) <= TOLERANCIA or abs(b[1] - a[1]) <= TOLERANCIA:
            self.pontos.pop()
            raise cd.ComandoRecusado("a hachura precisa de largura e altura")
        x0, x1, y0, y1 = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
        cantos = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]               # anti-horário
        return self._criar(doc, self._novo(anotacao=DesenhoPlanta(tipo="Hachura", pontos=cantos,
                                                                  padrao_hachura=self.padrao)))


class _FuroNaViga(_Retangulo):
    """Furo na elevação da viga (pedido do Eng. Rodrigo, 22/11/2026): dois cantos, como o retângulo. Não desenha nada
    no documento: entrega o retângulo a `ao_concluir(a, b)`, e quem abriu o editor cria o furo na viga (comando do
    modelo) e refaz o detalhe pelo cálculo."""
    nome = "Furo na viga"
    pedidos = ("Primeiro canto do furo", "Canto oposto")

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, ao_concluir=None, **_outras) -> None:
        super().__init__(nivel)
        self.ao_concluir = ao_concluir
        self.retangulo = None

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 2:
            return None
        a, b = self.pontos
        if abs(b[0] - a[0]) <= TOLERANCIA or abs(b[1] - a[1]) <= TOLERANCIA:
            self.pontos.pop()
            raise cd.ComandoRecusado("o furo precisa de largura e altura")
        self.retangulo = (a, b)
        self.terminou = True
        if self.ao_concluir is not None:
            self.ao_concluir(a, b)
        return None


class _VerificarFuro(Ferramenta):
    """«Verificar furo» (pedido do Eng. Rodrigo, 23/11/2026): um clique sobre o furo na elevação; `ao_concluir(ponto)`
    mostra se a seção remanescente resiste aos esforços. Não muda o documento."""
    nome = "Verificar furo"
    pedidos = ("Clique no furo",)
    recusa = "Clique dentro de um furo da viga"

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, ao_concluir=None, **_outras) -> None:
        super().__init__(nivel)
        self.ao_concluir = ao_concluir

    def _depois_do_clique(self, doc, selecionados):
        p = self.pontos.pop()
        r = self.ao_concluir(p) if self.ao_concluir is not None else None
        if r is None:
            raise cd.ComandoRecusado(self.recusa)
        self.terminou = bool(r)
        return None


class _EditarFuro(_VerificarFuro):
    """«Editar furo» (pedido do Eng. Rodrigo, 23/11/2026): um clique sobre o furo; geometria, posição, formato e
    distância à face numa janela, e o detalhe se refaz pelo cálculo."""
    nome = "Editar furo"


class _DuplicarNaCamada(_VerificarFuro):
    """«Duplicar» no ritual do TQS V26 (VIFD, 28/11/2026): depois de escolhido o ferro, «Selecione região para ferro»;
    a prévia é o ferro na camada sob o cursor (filas a `passo` acima ou abaixo, nunca a dele), começando no x do
    cursor; o clique entrega o ponto a `ao_concluir`, que grava a cópia na viga. `trecho` = (x0, x1, y) do ferro."""
    nome = "Duplicar na camada"
    pedidos = ("Selecione região para ferro",)
    recusa = "Clique sobre a viga, numa camada acima ou abaixo do ferro"

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, ao_concluir=None, trecho=None, passo: float = 0.0,
                 **_outras) -> None:
        super().__init__(nivel, ao_concluir)
        self.trecho, self.passo = trecho, float(passo)

    def previa(self, cursor):
        if self.trecho is None or self.passo <= 0:
            return []
        x0, x1, y = self.trecho
        cx, cy = _ponto(cursor)
        n = round((cy - y) / self.passo) or (1 if cy >= y else -1)
        yc = y + n * self.passo
        # as camadas como as faixas tracejadas do TQS: duas acima e duas abaixo do ferro, ao longo dele
        faixas = [Primitiva("Linha", [(x0, y + k * self.passo), (x1, y + k * self.passo)]) for k in (-2, -1, 1, 2)]
        return [Primitiva("Linha", [(cx, yc), (cx + (x1 - x0), yc)])] + faixas


class _AdicionarCorte(_VerificarFuro):
    """«Adicionar corte» (pedido do Eng. Rodrigo, 23/11/2026): um clique na posição ao longo da viga; o nome sugerido é a
    letra seguinte (Enter confirma) ou o que o engenheiro escrever. O corte entra ao lado dos existentes."""
    nome = "Adicionar corte"
    pedidos = ("Posição do corte ao longo da viga",)
    recusa = "Clique sobre a viga, entre as pontas dela"


class _ArmaduraLateral(Ferramenta):
    """«Armadura lateral» (pedido do Eng. Rodrigo, 23/11/2026): ponto inicial e final ao longo da viga;
    `ao_concluir((x0, x1))` pede bitola, espaçamentos e dobras e grava na viga; None recusa o ponto."""
    nome = "Armadura lateral"
    pedidos = ("Ponto inicial da armadura lateral", "Ponto final da armadura lateral")
    recusa = "Clique sobre a viga, entre as pontas dela"
    recusa_repetido = True

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, ao_concluir=None, **_outras) -> None:
        super().__init__(nivel)
        self.ao_concluir = ao_concluir

    def previa(self, cursor):
        if not self.pontos:
            return []
        (x0, y0), (x1, _y1) = self.pontos[0], _ponto(cursor)
        return [Primitiva("Linha", [(x0, y0), (x1, y0)])]

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 2:
            return None
        r = self.ao_concluir(tuple(sorted((self.pontos[0][0], self.pontos[1][0])))) if self.ao_concluir else None
        if r is None:
            self.pontos.pop()
            raise cd.ComandoRecusado(self.recusa)
        self.terminou = bool(r)
        return None


class _FaixaEstribos(Ferramenta):
    """«Adicionar faixa de estribos» (pedido do Eng. Rodrigo, 23/11/2026): dois pontos ao longo da viga, e a faixa
    existente se segmenta, com uma faixa própria entre eles; um ponto e Enter, e a faixa se divide ali (a nova fica à
    direita). `ao_concluir((x0, x1))` ou `ao_concluir((x,))` grava na viga; None recusa o ponto."""
    nome = "Faixa de estribos"
    pedidos = ("Primeiro ponto da faixa", "Segundo ponto da faixa (Enter: dividir no primeiro)")
    recusa = "Clique sobre a viga, entre as pontas dela"
    recusa_repetido = True

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, ao_concluir=None, **_outras) -> None:
        super().__init__(nivel)
        self.ao_concluir = ao_concluir

    def previa(self, cursor):
        if not self.pontos:
            return []
        (x0, y0), (x1, _y1) = self.pontos[0], _ponto(cursor)
        return [Primitiva("Linha", [(x0, y0), (x1, y0)])]

    def _enviar(self, xs):
        r = self.ao_concluir(tuple(sorted(xs))) if self.ao_concluir is not None else None
        if r is None:
            self.pontos.pop()
            raise cd.ComandoRecusado(self.recusa)
        self.terminou = bool(r)

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 2:
            return None
        self._enviar((self.pontos[0][0], self.pontos[1][0]))
        return None

    def concluir(self, doc):
        if len(self.pontos) == 1:
            self._enviar((self.pontos[0][0],))
            if not self.terminou:
                return None
        self.terminou = True
        return None


class _EditarFaixa(_VerificarFuro):
    """«Editar faixa de estribos» (pedido do Eng. Rodrigo, 23/11/2026): um clique na faixa; bitola e espaçamento numa
    janela, e o detalhe se refaz pelo cálculo com a edição gravada na viga."""
    nome = "Editar faixa de estribos"
    pedidos = ("Clique na faixa de estribos",)
    recusa = "Clique sobre a viga, numa faixa de estribos"


class _MoverFronteira(Ferramenta):
    """«Mover fronteira» das faixas de estribos (VIEMF do TQS V26; pedido do Eng. Rodrigo, 28/11/2026): um clique na
    faixa perto da fronteira e o ponto novo dela, ou a distância digitada em cm (+ para a direita, − para a esquerda).
    `ao_escolher(x)` devolve a fronteira (m) da faixa clicada ou None (recusa); `ao_concluir(s, para)` grava na viga,
    True aceita e None recusa o ponto novo (a faixa vizinha ficaria curta)."""
    nome = "Mover fronteira"
    pedidos = ("Clique na faixa de estribos, perto da fronteira", "Novo ponto da fronteira ou distância (cm)")
    recusa = "Clique sobre a viga, numa faixa de estribos com fronteira"
    recusa_destino = "A fronteira passaria da faixa vizinha (cada faixa fica com 5 cm ou mais)"
    recusa_repetido = True
    aceita_valor = True

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, ao_escolher=None, ao_concluir=None, **_outras) -> None:
        super().__init__(nivel)
        self.ao_escolher, self.ao_concluir = ao_escolher, ao_concluir
        self.fronteira: float | None = None

    def previa(self, cursor):
        if self.fronteira is None:
            return []
        y, x = self.pontos[0][1], _ponto(cursor)[0]
        return [Primitiva("Linha", [(self.fronteira, y), (x, y)]), Primitiva("Linha", [(x, y - 0.3), (x, y + 0.3)])]

    def _enviar(self, para: float):
        r = self.ao_concluir(self.fronteira, float(para)) if self.ao_concluir is not None else None
        if r is None:
            raise cd.ComandoRecusado(self.recusa_destino)
        self.terminou = bool(r)

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) == 1:
            s = self.ao_escolher(self.pontos[0][0]) if self.ao_escolher is not None else None
            if s is None:
                self.pontos.pop()
                raise cd.ComandoRecusado(self.recusa)
            self.fronteira = float(s)
            return None
        try:
            self._enviar(self.pontos[1][0])
        finally:
            if not self.terminou:
                self.pontos.pop()
        return None

    def valor(self, doc, selecionados, numero: float):
        """A distância digitada (cm) depois do clique: a fronteira anda tanto para a direita (+) ou a esquerda (−)."""
        if self.fronteira is None:
            raise cd.ComandoRecusado("clique primeiro na faixa, perto da fronteira")
        self._enviar(self.fronteira + float(numero) / 100.0)
        return None

    def desfazer_ponto(self) -> None:
        super().desfazer_ponto()
        if not self.pontos:
            self.fronteira = None


class _Circulo(Ferramenta):
    nome = "Círculo"
    pedidos = ("Centro", "Ponto do círculo")

    def previa(self, cursor):
        if not self.pontos:
            return []
        return [Primitiva("Círculo", [self.pontos[0]], raio=math.dist(self.pontos[0], _ponto(cursor)))]

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 2:
            return None
        c, p = self.pontos
        r = math.dist(c, p)
        if r <= TOLERANCIA:
            self.pontos.pop()
            raise cd.ComandoRecusado("o raio do círculo deve ser positivo")
        return self._criar(doc, self._novo(Primitiva("Círculo", [c], raio=r)))


def arco_por_tres_pontos(a, b, c) -> Primitiva | None:
    """Arco de a até c passando por b: centro = circuncentro do triângulo (mediatrizes); varredura anti-horária
    (positiva) se a → b → c gira no sentido anti-horário (produto vetorial (b − a) × (c − a) > 0), horária se não.
    None com os três pontos alinhados."""
    (ax, ay), (bx, by), (cx, cy) = _ponto(a), _ponto(b), _ponto(c)
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    escala = max(math.dist(a, b), math.dist(b, c), math.dist(a, c)) ** 2
    if abs(d) <= 1e-12 * max(escala, TOLERANCIA):
        return None
    a2, b2, c2 = ax * ax + ay * ay, bx * bx + by * by, cx * cx + cy * cy
    ox = (a2 * (by - cy) + b2 * (cy - ay) + c2 * (ay - by)) / d
    oy = (a2 * (cx - bx) + b2 * (ax - cx) + c2 * (bx - ax)) / d
    r = math.hypot(ax - ox, ay - oy)
    t0 = math.atan2(ay - oy, ax - ox) % (2 * math.pi)
    t2 = math.atan2(cy - oy, cx - ox)
    anti = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) > 0
    varr = (t2 - t0) % (2 * math.pi)
    if not anti:
        varr -= 2 * math.pi
    return Primitiva("Arco", [(ox, oy)], raio=r, inicio=t0, varredura=varr)


class _Arco(Ferramenta):
    nome = "Arco"
    pedidos = ("Início do arco", "Ponto do arco", "Fim do arco")

    def previa(self, cursor):
        if len(self.pontos) == 2:
            arco = arco_por_tres_pontos(*self.pontos, cursor)
            return [arco] if arco is not None else [Primitiva("Linha", [self.pontos[0], _ponto(cursor)])]
        return super().previa(cursor)

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 3:
            return None
        arco = arco_por_tres_pontos(*self.pontos)
        if arco is None:
            self.pontos.pop()
            raise cd.ComandoRecusado("os três pontos do arco estão alinhados")
        return self._criar(doc, self._novo(arco))


class _Texto(Ferramenta):
    nome = "Texto"
    pedidos = ("Ponto do texto",)

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, texto: str = "", pedir_texto=None) -> None:
        super().__init__(nivel)
        if not texto.strip() and pedir_texto is None:
            raise cd.ComandoRecusado("Escreva o texto antes de escolher o ponto")
        self.texto = texto
        # 20/12/2026 (Eng. Rodrigo, como no AutoCAD): sem texto, o clique primeiro e `pedir_texto(ponto)` traz o que
        # foi digitado na tela ali (None: cancelado, o comando espera outro clique)
        self.pedir_texto = pedir_texto

    def previa(self, cursor):
        return []

    def _depois_do_clique(self, doc, selecionados):
        from estructo.modelo.elementos import DesenhoPlanta
        texto = self.texto or (self.pedir_texto(self.pontos[0]) if self.pedir_texto is not None else None)
        if not texto or not texto.strip():
            self.pontos.clear()
            return None
        return self._criar(doc, self._novo(anotacao=DesenhoPlanta(tipo="Texto", pontos=[self.pontos[0]],
                                                                  texto=texto)))


class _Edicao(Ferramenta):
    de_edicao = True
    n_pontos = 2

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < self.n_pontos:
            return None
        try:
            dif = self._planejar(doc, selecionados, *self.pontos)
        except (cd.ComandoRecusado, ValueError):     # o ponto recusado sai: o próximo clique tenta de novo
            self.pontos.pop()
            raise
        self.terminou = True
        return dif


class _Mover(_Edicao):
    nome = "Mover"
    pedidos = ("Ponto base", "Ponto de destino")

    def _planejar(self, doc, ids, base, destino):
        return cd.mover(doc, ids, destino[0] - base[0], destino[1] - base[1])


class _Copiar(_Mover):
    nome = "Copiar"

    def _planejar(self, doc, ids, base, destino):
        return cd.copiar(doc, ids, destino[0] - base[0], destino[1] - base[1])


class _Rodar(_Edicao):
    nome = "Rodar"
    pedidos = ("Centro da rotação", "Direção nova")

    def _planejar(self, doc, ids, centro, alvo):
        if math.dist(centro, alvo) <= TOLERANCIA:
            raise cd.ComandoRecusado("a direção precisa de um ponto fora do centro")
        return cd.rodar(doc, ids, centro, math.atan2(alvo[1] - centro[1], alvo[0] - centro[0]))


class _Espelhar(_Edicao):
    nome = "Espelhar"
    pedidos = ("Primeiro ponto do eixo", "Segundo ponto do eixo")

    def _planejar(self, doc, ids, a, b):
        return cd.espelhar(doc, ids, a, b)


class _Escalar(_Edicao):
    nome = "Escalar"
    pedidos = ("Centro", "Ponto de referência", "Ponto novo")
    n_pontos = 3

    def previa(self, cursor):
        if not self.pontos:
            return []
        return [Primitiva("Linha", [self.pontos[0], _ponto(cursor)])]

    def _planejar(self, doc, ids, centro, ref, novo):
        r = math.dist(centro, ref)
        if r <= TOLERANCIA:
            raise cd.ComandoRecusado("o ponto de referência precisa ficar fora do centro")
        return cd.escalar(doc, ids, centro, math.dist(centro, novo) / r)


class _Estender(_Edicao):
    """Estender (stretch, como o modelador; editor de armaduras, 24/11/2026): na seleção, os vértices dentro da janela
    de dois cantos andam do ponto base ao destino (`comandos_documento.estender`)."""
    nome = "Estender"
    pedidos = ("Primeiro canto da janela", "Segundo canto da janela", "Ponto base", "Ponto de destino")
    n_pontos = 4

    def previa(self, cursor):
        c = _ponto(cursor)
        if len(self.pontos) == 1:
            (x0, y0), (x1, y1) = self.pontos[0], c
            return [Primitiva("Polilinha", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fechada=True)]
        if len(self.pontos) == 3:
            return [Primitiva("Linha", [self.pontos[2], c])]
        return []

    def _planejar(self, doc, ids, a, b, base, destino):
        if abs(a[0] - b[0]) <= TOLERANCIA or abs(a[1] - b[1]) <= TOLERANCIA:
            raise cd.ComandoRecusado("a janela precisa de largura e altura")
        return cd.estender(doc, ids, (*a, *b), destino[0] - base[0], destino[1] - base[1])


class _DetalheTipico(Ferramenta):
    """O detalhe típico escolhido na biblioteca, inserido no ponto clicado (editor de armaduras, 24/11/2026)."""
    nome = "Detalhe típico"
    pedidos = ("Ponto de inserção (canto de baixo à esquerda do detalhe)",)

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, detalhe=None) -> None:
        super().__init__(nivel)
        if detalhe is None:
            raise cd.ComandoRecusado("Escolha o detalhe típico na biblioteca")
        self.detalhe = detalhe

    def previa(self, cursor):
        return []

    def _depois_do_clique(self, doc, selecionados):
        from estructo.desenho import editor_modificar as em
        try:
            dif = em.inserir_detalhe(doc, self.detalhe, self.pontos[-1], self.nivel)
        except cd.ComandoRecusado:
            self.pontos.pop()
            raise
        self.terminou = True
        return dif


class _CotarPonta(Ferramenta):
    """«Cotar ponta do ferro» do ferro de laje (D-516, como o TQS: escolher o ferro perto da ponta e o ponto de
    referência); a cota é ligada ao ferro (`comandos_documento.cotar_ponta`)."""
    nome = "Cotar ponta do ferro"
    pedidos = ("Clique o ferro perto da ponta", "Ponto de referência (face do apoio)")

    def __init__(self, nivel: int = dd.NIVEL_PADRAO) -> None:
        super().__init__(nivel)
        self.ferro_id = ""

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) == 1:
            o = _ferro_mais_proximo(doc, self.pontos[0])
            if o is None:
                self.pontos.pop()
                raise cd.ComandoRecusado("Clique um ferro perto da ponta")
            self.ferro_id = o.id
            return None
        try:
            dif = cd.cotar_ponta(doc, self.ferro_id, self.pontos[0], self.pontos[1])
        except cd.ComandoRecusado:
            self.pontos.pop()
            raise
        self.terminou = True
        return dif


def _ferro_mais_proximo(doc, ponto, tolerancia: float | None = None):
    """O ferro editável cujo eixo passa mais perto do ponto (até 1 cm de papel por padrão)."""
    livres = {n.numero for n in doc.niveis if n.visivel and not n.travado}
    tol = tolerancia if tolerancia is not None else 0.01 * float(doc.escala)
    melhor, d_min = None, tol
    for o in doc.objetos:
        if o.ferro is None or o.nivel not in livres:
            continue
        for a, b in zip(o.ferro.pontos, o.ferro.pontos[1:]):
            d = _dist_seg(ponto, a, b)
            if d <= d_min:
                melhor, d_min = o, d
    return melhor


def _dist_seg(p, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 <= 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


FERRAMENTAS = {c.nome: c for c in (_Estender, _DetalheTipico, _CotarPonta, _Linha, _Polilinha, _Retangulo, _Hachura, _FuroNaViga, _VerificarFuro, _EditarFuro, _AdicionarCorte, _DuplicarNaCamada, _FaixaEstribos, _EditarFaixa, _MoverFronteira, _ArmaduraLateral, _Circulo, _Arco, _Texto, _Mover, _Copiar, _Rodar,
                                     _Espelhar, _Escalar)}


def nova(nome: str, **opcoes) -> Ferramenta:
    """A ferramenta pelo nome estável (o mesmo dos comandos da planta). Opções: `nivel`; Texto: `texto`."""
    return FERRAMENTAS[nome](**opcoes)


# P.3d3: as ferramentas do ferro entram no mesmo registro (nomes estáveis); o módulo se registra ao carregar
import estructo.desenho.ferramentas_ferro  # noqa: E402,F401
import estructo.desenho.ferramentas_protensao  # noqa: E402,F401  (aba «Protensão», W.7)
# anotações do modelador no editor de armaduras (pedido do Eng. Rodrigo, 23/11/2026)
import estructo.desenho.ferramentas_anotacao  # noqa: E402,F401
# CD.2 (04/12/2026): a tag que reconhece o pilar, a viga, a laje ou o ferro clicado
import estructo.desenho.tag_inteligente  # noqa: E402,F401
