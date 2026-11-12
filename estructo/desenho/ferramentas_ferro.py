"""Ferramentas do ferro no editor (P.3d3). Sem Qt.

Como as de `ferramentas_documento`: recebem os cliques com snap (m) e devolvem a diferença a executar.
- "Ferro reto": início e fim do eixo; os ganchos (`gancho_inicio`, `gancho_fim`: 90, 135, 180 ou None) voltam para a
  esquerda do sentido do clique (`lado`=1) ou para a direita (-1);
- "Estribo": dois cantos opostos das medidas EXTERNAS (o eixo fica ø/2 para dentro; ganchos de `gancho` graus no canto
  de cima à esquerda, `tipos_ferro.estribo_retangular`);
- "Grampo": as duas faces externas (o eixo começa ø/2 depois do primeiro clique), ganchos para a esquerda;
- "Ferro genérico": vértices do eixo, Enter conclui (C fecha, como estribo genérico sem ganchos);
- "Faixa": com um ferro selecionado, início e fim da faixa; o espaçamento é a opção `espacamento`.
Opções comuns: bitola (mm), aco, uso, pino, quantidade e marca (sem marca: a maior do documento mais 1).
"""
from __future__ import annotations

import math

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import tipos_ferro as tf
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferramentas_documento import FERRAMENTAS, Ferramenta, _Edicao, _ponto


def proxima_marca(doc: dd.DocumentoDesenho) -> int:
    marcas = [o.ferro.marca for o in doc.objetos if o.ferro is not None]
    return max(marcas, default=0) + 1


def _colocar(pontos, origem, angulo):
    """Leva os pontos locais (eixo x do gerador) para a origem e o ângulo do clique."""
    c, s = math.cos(angulo), math.sin(angulo)
    ox, oy = origem
    return [(ox + c * x - s * y, oy + s * x + c * y) for x, y in pontos]


class _FerroBase(Ferramenta):
    tipo = "generico"
    uso_padrao = "longitudinal"

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, bitola: float = 10.0, aco: str = "50A", uso: str | None = None,
                 pino: float | None = None, quantidade: int = 1, marca: int | None = None,
                 gancho_inicio: int | None = None, gancho_fim: int | None = None, lado: int = 1,
                 gancho: int = 135, espacamento: float = 0.15) -> None:
        super().__init__(nivel)
        self.bitola, self.aco, self.uso, self.pino = bitola, aco, uso or self.uso_padrao, pino
        self.quantidade, self.marca = quantidade, marca
        self.gancho_inicio, self.gancho_fim, self.lado, self.gancho = gancho_inicio, gancho_fim, lado, gancho
        self.espacamento = espacamento

    def _com_ganchos(self) -> bool:
        return self.gancho_inicio is not None or self.gancho_fim is not None

    def _ferro(self, doc, barra) -> fdz.Ferro:
        return fdz.Ferro(pontos=list(barra.pontos), bitola=barra.bitola, aco=barra.aco, uso=barra.uso,
                         fechada=barra.fechada, pino=barra.pino, quantidade=self.quantidade,
                         marca=self.marca if self.marca is not None else proxima_marca(doc), tipo=self.tipo,
                         ganchos_no_eixo=self._com_ganchos(), pontas_gancho=self._pontas())

    @staticmethod
    def _vertices(gancho) -> int:
        return 0 if gancho is None else (2 if gancho == 180 else 1)

    def _pontas(self) -> list:
        return [self._vertices(self.gancho_inicio), self._vertices(self.gancho_fim)]

    def _gerar(self, doc, gerar) -> cd.DiferencaDocumento:
        try:
            barra = gerar()
            ferro = self._ferro(doc, barra)
        except ValueError as erro:
            raise cd.ComandoRecusado(str(erro)) from None
        erros = fdz.validar_ferro(ferro)
        if erros:
            raise cd.ComandoRecusado("; ".join(erros))
        return self._criar(doc, dd.ObjetoDesenho(self.nivel, ferro=ferro))


class _FerroReto(_FerroBase):
    nome = "Ferro reto"
    tipo = "reto"
    pedidos = ("Início do ferro", "Fim do ferro")
    recusa_repetido = True

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 2:
            return None
        a, b = self.pontos

        def gerar():
            barra = tf.reto(math.dist(a, b), self.bitola, self.aco, self.gancho_inicio, self.gancho_fim, self.lado,
                            self.uso, self.pino)
            ang = math.atan2(b[1] - a[1], b[0] - a[0])
            return tf.generico(_colocar(barra.pontos, a, ang), barra.bitola, barra.aco, barra.uso, pino=barra.pino)
        try:
            return self._gerar(doc, gerar)
        except cd.ComandoRecusado:
            self.pontos.pop()
            raise


class _Estribo(_FerroBase):
    nome = "Estribo"

    def _com_ganchos(self) -> bool:
        return True

    def _pontas(self) -> list:
        return [self._vertices(self.gancho)] * 2
    tipo = "estribo"
    uso_padrao = "estribo"
    pedidos = ("Primeiro canto (face externa)", "Canto oposto")

    def previa(self, cursor):
        if not self.pontos:
            return []
        a, b = self.pontos[0], _ponto(cursor)
        return [Primitiva("Polilinha", [a, (b[0], a[1]), b, (a[0], b[1])], fechada=True)]

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 2:
            return None
        (x0, y0), (x1, y1) = self.pontos
        xa, ya = min(x0, x1), min(y0, y1)

        def gerar():
            e = tf.estribo_retangular(abs(x1 - x0), abs(y1 - y0), self.bitola, self.aco, self.gancho, self.pino)
            return tf.generico([(x + xa, y + ya) for x, y in e.pontos], e.bitola, e.aco, "estribo", pino=e.pino)
        try:
            return self._gerar(doc, gerar)
        except cd.ComandoRecusado:
            self.pontos.pop()
            raise


class _Grampo(_FerroBase):
    nome = "Grampo"

    def _com_ganchos(self) -> bool:
        return True

    def _pontas(self) -> list:
        return [self._vertices(self.gancho)] * 2
    tipo = "grampo"
    uso_padrao = "estribo"
    pedidos = ("Primeira face externa", "Segunda face externa")
    recusa_repetido = True

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 2:
            return None
        a, b = self.pontos
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        meio = self.bitola / 2000.0
        inicio = (a[0] + math.cos(ang) * meio, a[1] + math.sin(ang) * meio)

        def gerar():
            g = tf.grampo(math.dist(a, b), self.bitola, self.aco, self.gancho, self.pino)
            return tf.generico(_colocar(g.pontos, inicio, ang), g.bitola, g.aco, "estribo", pino=g.pino)
        try:
            return self._gerar(doc, gerar)
        except cd.ComandoRecusado:
            self.pontos.pop()
            raise


class _FerroGenerico(_FerroBase):
    nome = "Ferro genérico"
    pedidos = ("Primeiro ponto do eixo", "Próximo ponto (Enter conclui, C fecha)")
    recusa_repetido = True

    def previa(self, cursor):
        if not self.pontos:
            return []
        return [Primitiva("Polilinha", [*self.pontos, _ponto(cursor)])]

    def _com_ganchos(self) -> bool:
        return not self._fechado and super()._com_ganchos()

    def _pontas(self) -> list:
        return [0, 0] if self._fechado else super()._pontas()

    _fechado = False

    def _ferro_generico(self, doc, fechada: bool):
        self._fechado = fechada
        if len(self.pontos) < (3 if fechada else 2):
            raise cd.ComandoRecusado(f"o ferro {'fechado ' if fechada else ''}precisa de "
                                     f"{3 if fechada else 2} pontos ou mais")
        gi, gf = (None, None) if fechada else (self.gancho_inicio, self.gancho_fim)
        return self._gerar(doc, lambda: tf.generico(self.pontos, self.bitola, self.aco, self.uso, fechada, self.pino,
                                                    gi, gf, self.lado))

    def concluir(self, doc):
        if not self.pontos:
            self.terminou = True
            return None
        return self._ferro_generico(doc, False)

    def fechar(self, doc):
        return self._ferro_generico(doc, True)


class _Faixa(_Edicao):
    nome = "Faixa"
    pedidos = ("Início da faixa", "Fim da faixa")

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, espacamento: float = 0.15, **_outras) -> None:
        super().__init__(nivel)
        self.espacamento = espacamento

    def _planejar(self, doc, ids, a, b):
        ferros = [o for o in doc.objetos if o.id in set(ids) and o.ferro is not None]
        if len(ids) != 1 or len(ferros) != 1:
            raise cd.ComandoRecusado("Selecione um ferro só para a faixa")
        return cd.editar_ferro(doc, ferros[0].id, faixa=[a, b, self.espacamento])


class _TabelaFerros(Ferramenta):
    """P.3g2: um clique põe a tabela com o canto de cima à esquerda no ponto; o conteúdo sai dos ferros."""
    nome = "Tabela de ferros"
    tipo_tabela = "ferros"
    pedidos = ("Canto de cima à esquerda da tabela",)

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, elemento: str = "", **_outras) -> None:
        super().__init__(nivel)
        self.elemento = elemento

    def _depois_do_clique(self, doc, selecionados):
        from estructo.desenho.relacao_ferros import TabelaFerros
        t = TabelaFerros(tipo=self.tipo_tabela, origem=self.pontos[-1], elemento=self.elemento)
        return self._criar(doc, dd.ObjetoDesenho(self.nivel, tabela=t))


class _ResumoAco(_TabelaFerros):
    nome = "Resumo de aço"
    tipo_tabela = "resumo"
    pedidos = ("Canto de cima à esquerda do resumo",)


FERRAMENTAS_FERRO = {c.nome: c for c in (_FerroReto, _Estribo, _Grampo, _FerroGenerico, _Faixa, _TabelaFerros,
                                         _ResumoAco)}
FERRAMENTAS.update(FERRAMENTAS_FERRO)
