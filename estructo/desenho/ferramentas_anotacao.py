"""As ferramentas de anotação do modelador no editor de armaduras (pedido do Eng. Rodrigo, 23/11/2026: «todas as
ferramentas de edição de texto, linhas, hachuras, eixos etc. do modelador devem estar também disponíveis no editor de
armaduras»). Sem Qt.

Cada ferramenta junta os cliques como o comando da planta (`estructo_ui.planta.vista.COMANDOS_ANOTACAO`: tipo do
`DesenhoPlanta`, estilo e número de cliques) e cria o objeto do documento com a anotação. O que a planta pergunta numa
janela (texto, ponta da chamada, revisão, inclinação, campos da hachura) chega pronto nas opções da ferramenta, que a
janela do editor pergunta antes do primeiro clique. As cotas usam a geometria do modelador (`cotas.geometria`) para
recusar pontos que não medem nada. O eixo, que no modelador é do edifício, aqui é desenho: a linha traço-ponto, o
círculo na ponta e o nome dentro (`eixo_primitivas`).
"""
from __future__ import annotations

import math

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferramentas_documento import FERRAMENTAS, Ferramenta, _ponto

MUITOS = 10 ** 6
RAIO_EIXO_MM = 5.0               # círculo do nome do eixo, mm de papel
ALTURA_NOME_EIXO_MM = 4.0
LADOS_ELIPSE = 48


def _desenho(tipo: str, pontos, estilo: str = "planta", **campos):
    from estructo.modelo.elementos import DesenhoPlanta
    return DesenhoPlanta(tipo=tipo, pontos=[_ponto(q) for q in pontos], estilo=estilo, **campos)


class _Anotacao(Ferramenta):
    """Base: `tipo`, `estilo` e `cliques` como na planta; `campos` vão para o DesenhoPlanta."""
    tipo = ""
    estilo = "planta"
    cliques = 1
    recusa_repetido = True

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, **campos) -> None:
        super().__init__(nivel)
        self.campos = {k: v for k, v in campos.items() if k not in ("ao_concluir", "ao_registrar", "pedir_texto")}
        # 20/12/2026 (Eng. Rodrigo, como no AutoCAD): a nota sem texto pede o texto depois do clique, digitado na tela
        self.pedir_texto = campos.get("pedir_texto")

    def previa(self, cursor):
        if not self.pontos or self.desenho_da_previa(None, cursor) is not None or self.nuvem_da_previa(cursor):
            return []
        return [Primitiva("Polilinha", [*self.pontos, _ponto(cursor)])]

    def nuvem_da_previa(self, cursor):
        """20/12/2026 (Eng. Rodrigo): com o 1º canto da nuvem de revisão clicado, (canto, cursor) para a vista desenhar
        os arcos como vão ficar (`desenho2d.previa_chamada.nuvem`); senão None."""
        if self.tipo != "Nuvem" or len(self.pontos) != 1:
            return None
        return self.pontos[0], _ponto(cursor)

    def desenho_da_previa(self, doc, cursor):
        """13/12/2026 (Eng. Rodrigo): com a ponta da chamada clicada, o texto com chamada ou a tag como vai ficar, com
        o texto no cursor (a vista desenha a linha elástica e a caixa do texto, `previa_chamada`); senão None."""
        if self.tipo not in ("Chamada", "Tag") or len(self.pontos) != 1:
            return None
        try:
            return _desenho(self.tipo, [self.pontos[0], _ponto(cursor)], self.estilo, **self.campos)
        except (TypeError, ValueError):
            return None

    def _anotacao(self, doc, pontos):
        return _desenho(self.tipo, pontos, self.estilo, **self.campos)

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < self.cliques:
            return None
        if self.pedir_texto is not None and not str(self.campos.get("texto", "")).strip():
            texto = self.pedir_texto(self.pontos[-1])
            if not texto or not texto.strip():
                self.pontos.clear()
                return None
            return self._criar(doc, self._novo(anotacao=_desenho(self.tipo, list(self.pontos), self.estilo,
                                                                 **{**self.campos, "texto": texto})))
        return self._criar(doc, self._novo(anotacao=self._anotacao(doc, list(self.pontos))))


def _com_texto(cls_nome, tipo, n, pedidos, estilo="planta"):
    class _C(_Anotacao):
        def __init__(self, nivel: int = dd.NIVEL_PADRAO, **campos) -> None:
            super().__init__(nivel, **campos)
            if tipo in ("Nota", "Título", "Chamada", "Tag") and not str(self.campos.get("texto", "")).strip() \
                    and not (tipo == "Nota" and self.pedir_texto is not None):
                raise cd.ComandoRecusado("Escreva o texto antes de escolher o ponto")
    _C.nome, _C.tipo, _C.cliques, _C.pedidos, _C.estilo = cls_nome, tipo, n, pedidos, estilo
    _C.__name__ = f"_{tipo.replace(' ', '')}"
    return _C


TextoComChamada = _com_texto("Texto com chamada", "Chamada", 2, ("Ponta da chamada", "Onde vai o texto"))
Tag = _com_texto("Tag", "Tag", 2, ("Ponta da chamada", "Centro da tag"))
Nota = _com_texto("Nota", "Nota", 1, ("Canto de baixo à esquerda da caixa",))
Titulo = _com_texto("Título", "Título", 1, ("Ponto do título",))
Nuvem = _com_texto("Nuvem de revisão", "Nuvem", 2, ("Primeiro canto", "Canto oposto"))
NivelPlanta = _com_texto("Nível em planta", "Nível", 1, ("Ponto do símbolo",))
NivelVista = _com_texto("Nível em vista", "Nível", 1, ("Ponta do triângulo",), estilo="vista")
Inclinacao = _com_texto("Inclinação", "Inclinação", 2, ("Início da seta", "Fim da seta (a ponta indica a descida)"))


class _Cota(_Anotacao):
    """Cotas do modelador: os pontos medidos e a posição da linha de cota; a geometria recusa pontos que não medem."""
    estilo = "planta"

    def _anotacao(self, doc, pontos):
        from estructo.desenho import cotas as ct
        orientacao = ct.orientacao_linear(*pontos[:3]) if self.tipo == "Cota linear" else ""
        par = ct.ParametrosCota()
        mm = float(doc.escala) / 1000.0
        if ct.geometria(self.tipo, pontos, par, lambda v: v * mm, orientacao) is None:
            self.pontos.pop()
            raise cd.ComandoRecusado(f"{self.nome}: os pontos não definem a medida")
        return _desenho(self.tipo, pontos, "planta", orientacao=orientacao, **self.campos)

    def cota_da_previa(self, cursor):
        """13/12/2026 (Eng. Rodrigo): com os pontos medidos clicados, (tipo, pontos, orientação) da cota com o cursor
        no último ponto: a vista desenha a linha da cota presa ao mouse, com o número; senão None."""
        if len(self.pontos) + 1 != self.cliques:
            return None
        from estructo.desenho import cotas as ct
        pontos = [*self.pontos, _ponto(cursor)]
        return self.tipo, pontos, ct.orientacao_linear(*pontos[:3]) if self.tipo == "Cota linear" else ""

    def previa(self, cursor):
        if self.cota_da_previa(cursor) is not None:
            return []
        return super().previa(cursor)


def _cota(nome, tipo, n, pedidos):
    return type(f"_{nome.replace(' ', '')}", (_Cota,), {"nome": nome, "tipo": tipo, "cliques": n, "pedidos": pedidos})


CotaLinear = _cota("Cota linear", "Cota linear", 3, ("Primeiro ponto", "Segundo ponto", "Posição da linha de cota"))
CotaAlinhada = _cota("Cota alinhada", "Cota alinhada", 3, ("Primeiro ponto", "Segundo ponto",
                                                            "Posição da linha de cota"))
CotaAngular = _cota("Cota angular", "Cota angular", 4, ("Vértice", "Ponto de um lado", "Ponto do outro lado",
                                                         "Posição do arco"))
CotaArco = _cota("Comprimento de arco", "Cota de arco", 4, ("Início do arco", "Ponto no meio", "Fim do arco",
                                                             "Posição da cota"))
CotaRaio = _cota("Cota de raio", "Cota de raio", 2, ("Centro", "Ponto da circunferência"))
CotaDiametro = _cota("Cota de diâmetro", "Cota de diâmetro", 2, ("Centro", "Ponto da circunferência"))


class CotaContinua(_Cota):
    """A primeira cota por três cliques; cada clique seguinte cota do último ponto até ele, na mesma linha; Enter
    conclui. Os elos levam o mesmo identificador de cadeia, como na planta."""
    nome = "Cota contínua"
    tipo = "Cota linear"
    cliques = 3
    pedidos = ("Primeiro ponto", "Segundo ponto", "Posição da linha de cota", "Próximo ponto (Enter conclui)")

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, **campos) -> None:
        import uuid
        super().__init__(nivel, **campos)
        self.campos["cadeia"] = uuid.uuid4().hex
        self.cadeia = None                       # (último ponto, posição)
        self.mae = ""                            # cota solta que o 1º elo põe na cadeia

    def preparar(self, doc) -> None:
        """13/12/2026 (Eng. Rodrigo): «a cota contínua deve dar sequência à última cota feita»: com uma cota linear no
        desenho, o comando segue a mais nova (o 2º ponto dela, na mesma linha e cadeia) e pede só os próximos pontos;
        sem cota, começa do zero (três cliques)."""
        from estructo.desenho import cotas as ct
        anotacoes = [o.anotacao for o in doc.editaveis() if o.anotacao is not None]
        d = ct.ultima_cota_continuavel(anotacoes)
        if d is None:
            return
        anterior, posicao, self._orientacao = ct.sequencia_da_cota(d)
        self.cadeia, self.pontos = (anterior, posicao), [anterior]
        dono = next(o for o in doc.objetos if o.anotacao is d)
        if d.cadeia:
            self.campos["cadeia"] = d.cadeia
        else:
            self.mae = dono.id

    @property
    def pedido(self) -> str:
        return self.pedidos[3] if self.cadeia is not None else self.pedidos[min(len(self.pontos), 2)]

    def cota_da_previa(self, cursor):
        if self.cadeia is None:
            return super().cota_da_previa(cursor)
        return "Cota linear", [self.cadeia[0], _ponto(cursor), self.cadeia[1]], self._orientacao

    def _depois_do_clique(self, doc, selecionados):
        from estructo.desenho import cotas as ct
        if self.cadeia is None:
            if len(self.pontos) < 3:
                return None
            pontos = list(self.pontos)
        else:
            pontos = [self.cadeia[0], self.pontos[-1], self.cadeia[1]]
        orientacao = ct.orientacao_linear(*pontos) if self.cadeia is None else self._orientacao
        mm = float(doc.escala) / 1000.0
        if ct.geometria("Cota linear", pontos, ct.ParametrosCota(), lambda v: v * mm, orientacao) is None:
            self.pontos.pop()
            raise cd.ComandoRecusado("A cota contínua precisa de um ponto que avance na direção da cota")
        self._orientacao = orientacao
        self.cadeia = (pontos[1], pontos[2])
        self.pontos = [pontos[1]]
        dif = cd.criar(doc, [self._novo(anotacao=_desenho("Cota linear", pontos, "planta", orientacao=orientacao,
                                                          **self.campos))])
        if self.mae:                             # a cota seguida entra na cadeia junto com o 1º elo (um Ctrl+Z)
            cadeia = self.campos["cadeia"]
            try:
                ligar = cd._alterar(doc, "Cota contínua", cd._escolhidos(doc, [self.mae]),
                                    lambda o: setattr(o.anotacao, "cadeia", cadeia))
                dif = cd.DiferencaDocumento(dif.descricao, dif.documento_id, dif.criados, ligar.alterados)
            except cd.ComandoRecusado:
                pass
            self.mae = ""
        return dif

    def concluir(self, doc):
        self.terminou = True
        return None


class HachuraContorno(_Anotacao):
    """Hachura por contorno, como a da planta: vértices até o Enter (dois cantos e Enter: retângulo), com os campos
    da janela da hachura do modelador (padrão, escala, ângulo, cores, transparências, fundo)."""
    nome = "Hachura por contorno"
    tipo = "Hachura"
    cliques = MUITOS
    pedidos = ("Primeiro vértice", "Próximo vértice (Enter fecha)")

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, **campos) -> None:
        super().__init__(nivel, **campos)
        self.campos = {"opacidade": 1.0, **self.campos}

    def previa(self, cursor):
        if not self.pontos:
            return []
        return [Primitiva("Polilinha", [*self.pontos, _ponto(cursor)], fechada=len(self.pontos) >= 2)]

    def concluir(self, doc):
        self.terminou = True
        pts = list(self.pontos)
        if len(pts) == 2:
            (x0, y0), (x1, y1) = pts
            if abs(x1 - x0) <= 1e-9 or abs(y1 - y0) <= 1e-9:
                raise cd.ComandoRecusado("a hachura precisa de largura e altura")
            pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        if len(pts) < 3:
            return None
        return cd.criar(doc, [self._novo(anotacao=_desenho("Hachura", pts, "planta", **self.campos))])

    fechar = concluir


class HachuraRetangular(HachuraContorno):
    nome = "Hachura retangular"
    cliques = 2
    pedidos = ("Primeiro canto", "Canto oposto")

    def previa(self, cursor):
        """O retângulo inteiro do primeiro canto até o cursor (pedido do Eng. Rodrigo, 23/11/2026 19h45), não só a
        diagonal."""
        if not self.pontos:
            return []
        (x0, y0), (x1, y1) = _ponto(self.pontos[0]), _ponto(cursor)
        return [Primitiva("Polilinha", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fechada=True)]

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 2:
            return None
        return self.concluir(doc)


def eixo_primitivas(a, b, nome: str, escala: float) -> tuple[list, object]:
    """O eixo desenhado: a linha de a até b e o círculo de 5 mm de papel além de b; e o texto do nome centrado no
    círculo. Devolve (primitivas, anotação do nome)."""
    from estructo.desenho.fonte_romans import largura_do_texto
    mm = float(escala) / 1000.0
    a, b = _ponto(a), _ponto(b)
    comp = math.dist(a, b)
    u = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
    r = RAIO_EIXO_MM * mm
    c = (b[0] + u[0] * r, b[1] + u[1] * r)
    w = largura_do_texto(nome, ALTURA_NOME_EIXO_MM) * mm
    h = ALTURA_NOME_EIXO_MM * mm
    texto = _desenho("Texto", [(c[0] - w / 2, c[1] - h / 2)], "planta", texto=nome, altura_texto=ALTURA_NOME_EIXO_MM)
    return [Primitiva("Linha", [a, b]), Primitiva("Círculo", [c], raio=r)], texto


class _Eixo(Ferramenta):
    """Eixo horizontal, vertical ou inclinado: início e fim (o fim acompanha a orientação); o nome é o seguinte ao do
    último eixo desenhado no documento (`malha_eixos.proximo_nome`)."""
    orientacao = "Inclinado"
    pedidos = ("Início do eixo", "Fim do eixo")
    recusa_repetido = True

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, nome_eixo: str = "", **_outras) -> None:
        super().__init__(nivel)
        self.nome_eixo = nome_eixo

    def _fim(self, p):
        a = self.pontos[0]
        if self.orientacao == "Horizontal":
            return (p[0], a[1])
        if self.orientacao == "Vertical":
            return (a[0], p[1])
        return p

    def previa(self, cursor):
        if not self.pontos:
            return []
        return [Primitiva("Linha", [self.pontos[0], self._fim(_ponto(cursor))])]

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 2:
            return None
        a, b = self.pontos[0], self._fim(self.pontos[1])
        if math.dist(a, b) <= 1e-9:
            self.pontos.pop()
            raise cd.ComandoRecusado("o eixo precisa de comprimento")
        nome = self.nome_eixo or proximo_nome_eixo(doc)
        prims, texto = eixo_primitivas(a, b, nome, doc.escala)
        return self._criar(doc, *(self._novo(p) for p in prims), self._novo(anotacao=texto))


def proximo_nome_eixo(doc) -> str:
    """O nome seguinte ao do último texto dentro de um círculo de eixo do documento; sem eixo, «1»."""
    from estructo.geometria.malha_eixos import proximo_nome
    circulos = [o.primitiva for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Círculo"]
    ultimo = None
    for o in doc.objetos:
        an = o.anotacao
        if an is None or an.tipo != "Texto" or not an.pontos or not an.texto:
            continue
        p = an.pontos[0]
        if any(abs(math.dist(p, c.pontos[0]) - 0.0) < c.raio * 1.6 for c in circulos):
            ultimo = an.texto
    return proximo_nome(ultimo) if ultimo else "1"


EixoHorizontal = type("_EixoHorizontal", (_Eixo,), {"nome": "Eixo horizontal", "orientacao": "Horizontal"})
EixoVertical = type("_EixoVertical", (_Eixo,), {"nome": "Eixo vertical", "orientacao": "Vertical"})
EixoInclinado = type("_EixoInclinado", (_Eixo,), {"nome": "Eixo inclinado", "orientacao": "Inclinado"})


class Elipse(Ferramenta):
    """Centro, ponta do primeiro semieixo e um ponto que dá o segundo semieixo (a distância à reta do primeiro), como
    a elipse da planta; sai como polilinha fechada."""
    nome = "Elipse"
    pedidos = ("Centro", "Ponta do primeiro semieixo", "Ponto do segundo semieixo")
    recusa_repetido = True

    @staticmethod
    def _pontos(c, p1, p2):
        a = math.dist(c, p1)
        if a <= 1e-9:
            return None
        u = ((p1[0] - c[0]) / a, (p1[1] - c[1]) / a)
        b = abs((p2[0] - c[0]) * -u[1] + (p2[1] - c[1]) * u[0])
        if b <= 1e-9:
            return None
        return [(c[0] + a * math.cos(t) * u[0] - b * math.sin(t) * u[1],
                 c[1] + a * math.cos(t) * u[1] + b * math.sin(t) * u[0])
                for t in (2 * math.pi * k / LADOS_ELIPSE for k in range(LADOS_ELIPSE))]

    def previa(self, cursor):
        if len(self.pontos) == 1:
            return [Primitiva("Linha", [self.pontos[0], _ponto(cursor)])]
        if len(self.pontos) == 2:
            pts = self._pontos(*self.pontos, _ponto(cursor))
            return [Primitiva("Polilinha", pts, fechada=True)] if pts else []
        return []

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 3:
            return None
        pts = self._pontos(*self.pontos[:3])
        if pts is None:
            self.pontos.pop()
            raise cd.ComandoRecusado("a elipse precisa dos dois semieixos")
        return self._criar(doc, self._novo(Primitiva("Polilinha", pts, fechada=True)))


class Poligono(Ferramenta):
    """Polígono regular: centro e um vértice; `lados` (6 por padrão), como o da planta."""
    nome = "Polígono"
    pedidos = ("Centro", "Um vértice")
    recusa_repetido = True

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, lados: int = 6, **_outras) -> None:
        super().__init__(nivel)
        if not isinstance(lados, int) or lados < 3:
            raise cd.ComandoRecusado("o polígono precisa de 3 lados ou mais")
        self.lados = lados

    def _vertices(self, c, v):
        r = math.dist(c, v)
        t0 = math.atan2(v[1] - c[1], v[0] - c[0])
        return [(c[0] + r * math.cos(t0 + 2 * math.pi * k / self.lados),
                 c[1] + r * math.sin(t0 + 2 * math.pi * k / self.lados)) for k in range(self.lados)]

    def previa(self, cursor):
        if not self.pontos:
            return []
        return [Primitiva("Polilinha", self._vertices(self.pontos[0], _ponto(cursor)), fechada=True)]

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 2:
            return None
        return self._criar(doc, self._novo(Primitiva("Polilinha", self._vertices(*self.pontos[:2]), fechada=True)))


FERRAMENTAS_ANOTACAO = (TextoComChamada, Tag, Nota, Titulo, Nuvem, NivelPlanta, NivelVista, Inclinacao, CotaLinear,
                        CotaAlinhada, CotaContinua, CotaAngular, CotaArco, CotaRaio, CotaDiametro, HachuraContorno,
                        HachuraRetangular, EixoHorizontal, EixoVertical, EixoInclinado, Elipse, Poligono)
FERRAMENTAS.update({c.nome: c for c in FERRAMENTAS_ANOTACAO})
