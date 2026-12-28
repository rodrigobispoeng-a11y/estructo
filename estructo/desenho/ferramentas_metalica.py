"""As ferramentas do editor de desenho das peças metálicas (MET.30, pedido do Eng. Rodrigo de 25/12/2026). Sem Qt.

As mesmas famílias dos editores de desenho de fabricação: cotas por vários pontos (horizontal, vertical, ortogonal, livre, paralela e
perpendicular; angular, curva, raio, diâmetro e acumulada) com adicionar e remover ponto, combinar e mover a linha; símbolo de solda, marca da
peça, marca de furos, nota associativa, texto com moldura, nível, revisão, marca de corte e de detalhe; vista de detalhe ampliada; e as edições
de linha (aparar, prolongar, quebrar, dividir, cópia paralela, arredondar canto).

Entram no registro de `ferramentas_documento` com o prefixo «Metálica: »: o editor de armaduras do concreto não as mostra e não muda. As que
precisam mostrar mais do que uma linha elástica devolvem os objetos já prontos em `objetos_da_previa(doc, cursor)`.
"""
from __future__ import annotations

import copy
import math
import re
import uuid
from collections.abc import Iterable

import numpy as np

from estructo.desenho import comandos_documento as cd
from estructo.desenho import cotas_metalica as cm
from estructo.desenho import documento as dd
from estructo.desenho import projecao_metalica as pj
from estructo.desenho import simbolos_metalica as sm
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferramentas_documento import FERRAMENTAS, Ferramenta, _ponto
from estructo.modelo.elementos import DesenhoPlanta

Ponto = tuple[float, float]

PREFIXO = "Metálica: "
# os níveis dos desenhos de `aplicacoes.metalica_folha`
N_PERFIL, N_CHAPA, N_FURO, N_OCULTA, N_MARCA, N_CORTE, N_QUADRO, N_SUBTITULO, N_SOLDA, N_COTA, N_TITULO = 225, 232, 233, 240, 235, 241, 242, 227, 237, 221, 222
FORA_DO_DETALHE = (N_MARCA, N_CORTE, N_QUADRO, N_SUBTITULO, N_SOLDA, N_COTA, N_TITULO)
TEXTO_MM, SUBTITULO_MM, LETRA_MM = 2.0, 2.8, 3.0
RAIO_PADRAO = 0.05                                          # m, quando a tela não diz a que distância o clique pega


# --- o que está debaixo do clique ---------------------------------------------------------------------------------------
def _ao_trecho(p: Ponto, a: Ponto, b: Ponto) -> tuple[float, float]:
    """(distância, parâmetro 0–1) do ponto ao trecho."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n)) if n > 0 else 0.0
    return math.dist(p, (a[0] + dx * t, a[1] + dy * t)), t


def _lados(q: Primitiva) -> list[tuple[Ponto, Ponto]]:
    pts = [tuple(map(float, x)) for x in q.pontos]
    return list(zip(pts, [*pts[1:], pts[0]] if q.fechada else pts[1:]))


def peca_no_ponto(doc, p: Ponto, folga: float = 0.0) -> dict | None:
    """A menor peça do desenho (`aplicacao["pecas_no_desenho"]`) em que o ponto cai."""
    achadas = [x for x in (doc.aplicacao or {}).get("pecas_no_desenho") or ()
               if x["caixa"][0] - folga <= p[0] <= x["caixa"][2] + folga and x["caixa"][1] - folga <= p[1] <= x["caixa"][3] + folga]
    return min(achadas, key=lambda x: (x["caixa"][2] - x["caixa"][0]) * (x["caixa"][3] - x["caixa"][1]), default=None)


def _circulo_perto(doc, p: Ponto, raio: float):
    """(centro, raio, objeto) do círculo ou do arco mais perto; o centro também vale."""
    melhor = None
    for o in doc.editaveis():
        q = o.primitiva
        if q is None or q.tipo not in ("Círculo", "Arco"):
            continue
        c = tuple(map(float, q.pontos[0]))
        d = min(abs(math.dist(p, c) - q.raio), math.dist(p, c))
        if d <= max(raio, 0.5 * q.raio) and (melhor is None or d < melhor[0]):
            melhor = (d, c, float(q.raio), o)
    if melhor is None:
        raise cd.ComandoRecusado("clique num furo, num círculo ou num arco")
    return melhor[1:]


def _linha_perto(doc, p: Ponto, raio: float, so_linha: bool = False):
    """(objeto, lado, parâmetro) da linha ou polilinha mais perto."""
    melhor = None
    for o in doc.editaveis():
        q = o.primitiva
        if q is None or q.tipo not in (("Linha",) if so_linha else ("Linha", "Polilinha")):
            continue
        for k, (a, b) in enumerate(_lados(q)):
            d, t = _ao_trecho(p, a, b)
            if d <= raio and (melhor is None or d < melhor[0]):
                melhor = (d, o, k, t)
    if melhor is None:
        raise cd.ComandoRecusado("clique sobre uma linha" + ("" if so_linha else " ou polilinha"))
    return melhor[1:]


def corrente_perto(doc, p: Ponto, raio: float) -> str:
    """O id de uma cota da corrente mais perto do ponto."""
    melhor = ("", math.inf)
    for o in doc.editaveis():
        d = o.anotacao
        if d is not None and d.tipo in ("Cota linear", "Cota alinhada"):
            trechos = [(a, b) for q in (cm.partes_da_cota(doc, d).linhas if d.modo_cota == cm.MODO else [[tuple(x) for x in d.pontos]]) for a, b in zip(q, q[1:])]
        elif o.conjunto.startswith(cm.COTA) and o.primitiva is not None:
            trechos = _lados(o.primitiva)
        else:
            continue
        v = min((_ao_trecho(p, a, b)[0] for a, b in trechos), default=math.inf)
        if v < melhor[1]:
            melhor = (o.id, v)
    if melhor[1] > max(raio, 3.0 * doc.escala / 1000.0):
        raise cd.ComandoRecusado("clique numa cota")
    return melhor[0]


def _mm_da_peca(doc, p: Ponto, metros: float) -> float:
    return metros * 1000.0 / float((cm.vista_no_ponto(doc, p) or {}).get("k") or 1.0)


# --- base -----------------------------------------------------------------------------------------------------------------
class _Metalica(Ferramenta):
    nivel_proprio = N_MARCA
    raio_face = RAIO_PADRAO

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, altura: float = TEXTO_MM, **opcoes) -> None:
        super().__init__(nivel)
        self.altura, self.opcoes = float(altura), opcoes

    def _nivel(self, doc) -> int:
        """O nível próprio da ferramenta, se o desenho o tem livre; senão o corrente."""
        return self.nivel_proprio if any(n.numero == self.nivel_proprio and n.visivel and not n.travado for n in doc.niveis) else self.nivel

    def _anotacao(self, doc, tipo: str, pontos, **campos) -> dd.ObjetoDesenho:
        return dd.ObjetoDesenho(nivel=self._nivel(doc), anotacao=DesenhoPlanta(tipo=tipo, pontos=[_ponto(q) for q in pontos],
                                                                              altura_texto=campos.pop("altura_texto", self.altura), **campos))

    def _marca(self, doc, texto: str, pontos, moldura: str = "", origem: str = "", modelo: str = "") -> dd.ObjetoDesenho:
        return self._anotacao(doc, "Marca", pontos, texto=texto, conteudo={"moldura": moldura or self.opcoes.get("moldura") or sm.MOLDURAS[0],
                                                                         **({"origem": origem} if origem else {}), **({"modelo": modelo} if modelo else {})})

    def objetos_da_previa(self, doc, cursor) -> list[dd.ObjetoDesenho]:
        return []


class _DoisCliques(_Metalica):
    """Ponta e lugar do texto; `_feito(doc, a, b)` dá os objetos. O texto não fica na vertical da ponta."""
    recusa_repetido = True

    def previa(self, cursor):
        return []

    def objetos_da_previa(self, doc, cursor):
        if len(self.pontos) != 1:
            return []
        try:
            return self._feito(doc, self.pontos[0], _ponto(cursor))
        except cd.ComandoRecusado:
            return []

    def _feito(self, doc, a: Ponto, b: Ponto) -> list:
        raise NotImplementedError

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) == 1:
            try:
                self._conferir(doc, self.pontos[0])
            except cd.ComandoRecusado:
                self.pontos.pop()
                raise
        return self._criar(doc, *self._feito(doc, *self.pontos)) if len(self.pontos) == 2 else None

    def _conferir(self, doc, a: Ponto) -> None:
        """Recusa o primeiro clique onde não há o que marcar."""


# --- cotas ----------------------------------------------------------------------------------------------------------------
class _Cotas(_Metalica):
    """Os pontos medidos, Enter e a posição da linha. `cedo`: quantos pontos antes dos medidos dizem a direção."""
    nivel_proprio = N_COTA
    cedo = 0
    direcao_fixa: Ponto | None = None

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, **opcoes) -> None:
        super().__init__(nivel, **opcoes)
        self.posicionar = False

    @property
    def pedido(self) -> str:
        if self.posicionar:
            return "Posição da linha de cota"
        n = len(self.pontos) - self.cedo
        if n < 0:
            return ("Primeiro ponto da direção", "Segundo ponto da direção")[len(self.pontos)]
        return ("Primeiro ponto a cotar", "Próximo ponto a cotar")[min(n, 1)] if n < 2 else "Próximo ponto a cotar (Enter escolhe a posição da linha)"

    def _medidos(self) -> list[Ponto]:
        return self.pontos[self.cedo:]

    def _direcao(self, posicao: Ponto) -> Ponto:
        return self.direcao_fixa or (1.0, 0.0)

    def _entre_dois(self, a: Ponto, b: Ponto) -> Ponto:
        n = math.dist(a, b)
        if n < 1e-9:
            raise cd.ComandoRecusado("os dois pontos da direção precisam ser diferentes")
        u = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
        return (-u[0], -u[1]) if u[0] < -1e-9 or abs(u[0]) <= 1e-9 and u[1] < 0 else u

    def _objetos(self, doc, posicao: Ponto) -> list:
        return cm.trechos(self._medidos(), self._direcao(posicao), posicao, self._nivel(doc), altura=self.altura)

    def previa(self, cursor):
        if self.posicionar or not self.pontos:
            return []
        return [Primitiva("Linha", [self.pontos[-1], _ponto(cursor)])]

    def objetos_da_previa(self, doc, cursor):
        pts = _ponto(cursor)
        try:
            if self.posicionar:
                return self._objetos(doc, pts)
        except cd.ComandoRecusado:
            pass
        return []

    def clicar(self, doc, selecionados, ponto):
        ponto = _ponto(ponto)
        if self.posicionar:
            return self._criar(doc, *self._objetos(doc, ponto))
        if self.pontos and math.dist(self.pontos[-1], ponto) < 1e-9:
            return self.concluir(doc)                        # o duplo clique no último ponto
        self.pontos.append(ponto)
        return None

    def concluir(self, doc):
        if self.posicionar or len(self._medidos()) < 2:
            self.terminou = True
            return None
        self._objetos(doc, self._medidos()[-1])             # recusa já, se os pontos não medem nada nessa direção
        self.posicionar = True
        return None

    def desfazer_ponto(self) -> None:
        if self.posicionar:
            self.posicionar = False
        else:
            super().desfazer_ponto()


class CotaHorizontal(_Cotas):
    nome = PREFIXO + "Cota horizontal"


class CotaVertical(_Cotas):
    nome = PREFIXO + "Cota vertical"
    direcao_fixa = (0.0, 1.0)


class CotaOrtogonal(_Cotas):
    """Horizontal com a linha acima ou abaixo dos pontos; vertical com ela ao lado."""
    nome = PREFIXO + "Cota ortogonal"

    def _direcao(self, posicao):
        xs, ys = zip(*self._medidos())
        fora_x, fora_y = max(min(xs) - posicao[0], posicao[0] - max(xs), 0.0), max(min(ys) - posicao[1], posicao[1] - max(ys), 0.0)
        if fora_x == fora_y:
            return (1.0, 0.0) if max(xs) - min(xs) >= max(ys) - min(ys) else (0.0, 1.0)
        return (1.0, 0.0) if fora_y > fora_x else (0.0, 1.0)

    def concluir(self, doc):
        if self.posicionar or len(self._medidos()) < 2:
            self.terminou = True
            return None
        self.posicionar = True
        return None


class CotaLivre(_Cotas):
    """Na direção do primeiro ao último ponto medido."""
    nome = PREFIXO + "Cota livre"

    def _direcao(self, posicao):
        return self._entre_dois(self._medidos()[0], self._medidos()[-1])


class CotaParalela(_Cotas):
    nome = PREFIXO + "Cota paralela"
    cedo = 2

    def _direcao(self, posicao):
        return self._entre_dois(*self.pontos[:2])


class CotaPerpendicular(CotaParalela):
    nome = PREFIXO + "Cota perpendicular"

    def _direcao(self, posicao):
        u = self._entre_dois(*self.pontos[:2])
        return self._entre_dois((0.0, 0.0), (-u[1], u[0]))


class CotaAcumulada(CotaOrtogonal):
    """As distâncias desde o primeiro ponto, na ponta de cada linha de chamada."""
    nome = PREFIXO + "Cota acumulada"

    def _objetos(self, doc, posicao):
        from estructo.desenho.fonte_romans import largura_do_texto
        u = self._direcao(posicao)
        k, mm = (0 if abs(u[0]) > 0.5 else 1), doc.escala / 1000.0
        medidos = self._medidos()
        zero, linha = medidos[0], posicao[1 - k]
        sentido = 1.0 if linha >= sum(q[1 - k] for q in medidos) / len(medidos) else -1.0
        lado = "horizontal" if k == 0 else "vertical"

        def q_(ao_longo: float, fora: float) -> Ponto:
            return (ao_longo, fora) if k == 0 else (fora, ao_longo)
        nivel = self._nivel(doc)
        pts = cm.ordenar(medidos, u)
        if len(pts) < 2:
            raise cd.ComandoRecusado("a cota precisa de dois pontos separados na direção dela")
        saida = [dd.ObjetoDesenho(nivel, Primitiva("Linha", [q_(pts[0][k], linha), q_(pts[-1][k], linha)]))]
        for p in pts:
            fim = linha + sentido * cm.PASSA_MM * mm
            saida.append(dd.ObjetoDesenho(nivel, Primitiva("Linha", [cm.comeco_da_chamada(p, q_(p[k], fim), mm), q_(p[k], fim)])))
            t = cm.escrever(cm.distancia(doc, zero, p, lado)) if math.dist(p, zero) > 1e-9 else "0"
            w, h = largura_do_texto(t, self.altura) * mm, self.altura * mm
            comeco = fim + sentido * 0.8 * mm if sentido > 0 else fim - 0.8 * mm - w
            ponto = (p[0] + h / 2, comeco) if k == 0 else (comeco, p[1] - h / 2)
            saida.append(dd.ObjetoDesenho(nivel, anotacao=DesenhoPlanta(tipo="Texto", texto=t, pontos=[ponto], altura_texto=self.altura, angulo=math.pi / 2 if k == 0 else 0.0)))
        grupo = f"{cm.ACUMULADAS} {saida[0].id}"
        for o in saida:
            o.conjunto = grupo
        return saida


class _CotaDeCliques(_Metalica):
    """Angular e curva: os pontos do modelador, com o traço da fabricação."""
    nivel_proprio = N_COTA
    tipo, pedidos = "Cota angular", ("Vértice do ângulo", "Ponto de um lado", "Ponto do outro lado", "Posição do arco")

    def _feito(self, doc, pontos):
        from estructo.desenho import cotas as ct
        if ct.geometria(self.tipo, pontos, ct.ParametrosCota(), lambda v: v * doc.escala / 1000.0) is None:
            raise cd.ComandoRecusado("os pontos não definem a medida")
        return self._anotacao(doc, self.tipo, pontos, modo_cota=cm.MODO)

    def previa(self, cursor):
        return [Primitiva("Polilinha", [*self.pontos, _ponto(cursor)])] if 0 < len(self.pontos) < 3 else []

    def objetos_da_previa(self, doc, cursor):
        try:
            return [self._feito(doc, [*self.pontos, _ponto(cursor)])] if len(self.pontos) == 3 else []
        except cd.ComandoRecusado:
            return []

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 4:
            return None
        try:
            return self._criar(doc, self._feito(doc, list(self.pontos)))
        except cd.ComandoRecusado:
            self.pontos.pop()
            raise


class CotaAngular(_CotaDeCliques):
    nome = PREFIXO + "Cota angular"


class CotaCurva(_CotaDeCliques):
    nome = PREFIXO + "Cota curva"
    tipo, pedidos = "Cota de arco", ("Começo do arco", "Ponto no meio do arco", "Fim do arco", "Posição da cota")


class CotaRaio(_DoisCliques):
    """Clique no arco e no lugar do texto."""
    nome = PREFIXO + "Cota de raio"
    nivel_proprio = N_COTA
    pedidos = ("Círculo ou arco", "Onde vai o texto")
    letra, vezes = "R", 1.0

    def _conferir(self, doc, a):
        _circulo_perto(doc, a, self.raio_face)

    def _texto(self, doc, c, r) -> str:
        return self.letra + cm.escrever(self.vezes * _mm_da_peca(doc, c, r))

    def _feito(self, doc, a, b):
        c, r, _o = _circulo_perto(doc, a, self.raio_face)
        n = math.dist(c, b)
        if n < 1e-9:
            raise cd.ComandoRecusado("ponha o texto fora do centro")
        return [self._marca(doc, self._texto(doc, c, r), [(c[0] + (b[0] - c[0]) / n * r, c[1] + (b[1] - c[1]) / n * r), b], "Linha")]


class CotaDiametro(CotaRaio):
    nome = PREFIXO + "Cota de diâmetro"
    letra, vezes = "ø", 2.0


# --- edição das cotas -----------------------------------------------------------------------------------------------------
class _EditarCota(_Metalica):
    """Uma corrente (a selecionada, se houver) e um ponto."""
    pedidos = ("Cota ou corrente de cotas", "Ponto")

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, **opcoes) -> None:
        super().__init__(nivel, **opcoes)
        self.ident = ""

    @property
    def pedido(self) -> str:
        return self.pedidos[1 if self.ident else 0]

    def com_selecao(self, doc, selecionados):
        self.ident = next((i for i in selecionados if cm.corrente_de(doc, i) is not None), "")
        return None

    def previa(self, cursor):
        return []

    def _planejar(self, doc, ponto):
        raise NotImplementedError

    def objetos_da_previa(self, doc, cursor):
        if not self.ident:
            return []
        try:
            return [e.objeto for e in self._planejar(doc, _ponto(cursor)).criados]
        except cd.ComandoRecusado:
            return []

    def clicar(self, doc, selecionados, ponto):
        ponto = _ponto(ponto)
        if not self.ident:
            ident = corrente_perto(doc, ponto, self.raio_face)
            cm._exigir(doc, ident)
            self.ident = ident
            return None
        dif = self._planejar(doc, ponto)
        self.terminou = True
        return dif


class AdicionarPonto(_EditarCota):
    nome = PREFIXO + "Adicionar ponto à cota"
    pedidos = ("Cota ou corrente de cotas", "Ponto a acrescentar")

    def _planejar(self, doc, ponto):
        return cm.com_o_ponto(doc, self.ident, ponto)


class RemoverPonto(_EditarCota):
    nome = PREFIXO + "Remover ponto da cota"
    pedidos = ("Cota ou corrente de cotas", "Ponto a tirar")

    def _planejar(self, doc, ponto):
        return cm.sem_o_ponto(doc, self.ident, ponto)


class MoverLinhaDeCota(_EditarCota):
    nome = PREFIXO + "Mover linha de cota"
    pedidos = ("Cota ou corrente de cotas", "Nova posição da linha")

    def _planejar(self, doc, ponto):
        return cm.mover_linha(doc, self.ident, ponto)


class CombinarCotas(_EditarCota):
    nome = PREFIXO + "Combinar cotas"
    pedidos = ("Corrente que fica", "Corrente que entra na linha dela")

    def objetos_da_previa(self, doc, cursor):
        return []

    def _planejar(self, doc, ponto):
        return cm.combinar(doc, self.ident, corrente_perto(doc, ponto, self.raio_face))


# --- solda ------------------------------------------------------------------------------------------------------------------
class Solda(_DoisCliques):
    """O símbolo com a especificação da janela; sem ela (`do_modelo`), a da peça apontada, como a solda está no modelo."""
    nome = PREFIXO + "Símbolo de solda"
    nivel_proprio = N_SOLDA
    pedidos = ("Junta soldada (a ponta da seta)", "Onde vai o símbolo")

    def _espec(self, doc, a: Ponto) -> dict:
        if self.opcoes.get("espec"):
            return copy.deepcopy(self.opcoes["espec"])
        x = peca_no_ponto(doc, a, max(self.raio_face, 1.0 * doc.escala / 1000.0))
        if x is None or not x.get("solda"):
            raise cd.ComandoRecusado("aponte uma peça soldada no modelo, ou use «Símbolo» para escolher a solda")
        return copy.deepcopy(x["solda"])

    def _conferir(self, doc, a):
        self._espec(doc, a)

    def _feito(self, doc, a, b):
        return [self._anotacao(doc, "Solda", [a, b], conteudo=self._espec(doc, a))]


class SoldaRapida(Solda):
    """O símbolo pronto do botão, com a perna que a peça apontada tem no modelo ou, sem ela, a última usada. Muda depois nas propriedades."""
    nome = PREFIXO + "Solda de filete"
    tipo, dois_lados, contorno = "Filete", False, False

    def _espec(self, doc, a: Ponto) -> dict:
        lado = sm.lado(self.tipo)
        if self.tipo == "Filete":
            x = peca_no_ponto(doc, a, max(self.raio_face, 1.0 * doc.escala / 1000.0)) or {}
            do_modelo = ((x.get("solda") or {}).get("abaixo") or {})
            lado["tamanho"] = do_modelo.get("tamanho") if do_modelo.get("tipo") == "Filete" and do_modelo.get("tamanho") else str(self.opcoes.get("tamanho") or "6")
        return sm.solda(lado, dict(lado) if self.dois_lados else None, contorno=self.contorno)


class FileteDosDoisLados(SoldaRapida):
    nome = PREFIXO + "Filete dos dois lados"
    dois_lados = True


class FileteNoContorno(SoldaRapida):
    nome = PREFIXO + "Filete em todo o contorno"
    contorno = True


class SoldaDeMeioV(SoldaRapida):
    nome = PREFIXO + "Solda de meio V"
    tipo = "Meio V (bisel)"


class SoldaEmV(SoldaRapida):
    nome = PREFIXO + "Solda em V"
    tipo = "Chanfro em V"


ESCAMA_MM = 1.6                                             # o cordão visto de frente: passo e largura das escamas, no papel


class CordaoDeSolda(_Metalica):
    """O cordão visto de frente, em escamas ao longo da junta, do lado do terceiro clique."""
    nome = PREFIXO + "Cordão de solda"
    nivel_proprio = N_SOLDA
    pedidos = ("Começo do cordão", "Fim do cordão", "Lado do cordão")
    recusa_repetido = True

    def _feito(self, doc, a, b, lado) -> list:
        passo, n = ESCAMA_MM * doc.escala / 1000.0, math.dist(a, b)
        u = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
        fora = (lado[0] - a[0]) * -u[1] + (lado[1] - a[1]) * u[0]
        v = (-u[1], u[0]) if fora >= 0 else (u[1], -u[0])
        quantas = max(1, round(n / passo))
        t, pts = n / quantas, []
        for k in range(quantas):                             # cada escama: do traço da junta até fora e de volta
            pts += [(a[0] + u[0] * t * (k + x) + v[0] * passo * y, a[1] + u[1] * t * (k + x) + v[1] * passo * y)
                    for x, y in ((0.0, 0.0), (0.12, 0.55), (0.38, 0.95), (0.62, 0.95), (0.88, 0.55))]
        return [dd.ObjetoDesenho(self._nivel(doc), Primitiva("Polilinha", [*pts, tuple(b)]))]

    def previa(self, cursor):
        return super().previa(cursor) if len(self.pontos) == 1 else []

    def objetos_da_previa(self, doc, cursor):
        return self._feito(doc, *self.pontos, _ponto(cursor)) if len(self.pontos) == 2 else []

    def _depois_do_clique(self, doc, selecionados):
        return self._criar(doc, *self._feito(doc, *self.pontos)) if len(self.pontos) == 3 else None


class FileteEmCorte(_DoisCliques):
    """O triângulo cheio do filete visto em corte, no canto entre as duas chapas; `perna` em mm da peça."""
    nome = PREFIXO + "Filete em corte"
    nivel_proprio = N_SOLDA
    pedidos = ("Canto entre as duas chapas", "Para dentro de qual canto")

    def _feito(self, doc, a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        if abs(dx) < 1e-9 or abs(dy) < 1e-9:
            raise cd.ComandoRecusado("clique na diagonal do canto, entre as duas chapas")
        perna = float(self.opcoes.get("perna") or 6.0) / 1000.0 * float((cm.vista_no_ponto(doc, a) or {}).get("k") or 1.0)
        pts = [a, (a[0] + math.copysign(perna, dx), a[1]), (a[0], a[1] + math.copysign(perna, dy))]
        return [dd.ObjetoDesenho(self._nivel(doc), anotacao=DesenhoPlanta(tipo="Hachura", pontos=pts, padrao_hachura="Sólida"))]


# --- marcas e textos --------------------------------------------------------------------------------------------------------
class MarcaDaPeca(_DoisCliques):
    nome = PREFIXO + "Marca da peça"
    pedidos = ("Peça a marcar", "Onde vai a marca")
    modelo = "<marca>"

    def _texto(self, doc, a) -> tuple[str, str]:
        """(o texto com os dados da peça apontada, o modelo dele)."""
        modelo = self.opcoes.get("texto") or self.modelo
        texto = texto_associado(doc, modelo, peca_apontada(doc, a))
        if not texto.strip():
            raise cd.ComandoRecusado("esta peça não tem esse dado")
        return texto, modelo

    def _conferir(self, doc, a):
        self._texto(doc, a)

    def _feito(self, doc, a, b):
        texto, modelo = self._texto(doc, a)
        return [self._marca(doc, texto, [a, b], origem="peca", modelo=modelo if "<" in modelo else "")]


class EspessuraDaPeca(MarcaDaPeca):
    nome = PREFIXO + "Espessura da peça"
    pedidos = ("Chapa ou perfil", "Onde vai a espessura")
    modelo = "e = <espessura>"


class DimensaoDaPeca(MarcaDaPeca):
    nome = PREFIXO + "Dimensão da peça"
    pedidos = ("Chapa ou perfil", "Onde vai a dimensão")
    modelo = "<dimensao>"


class MarcaEDimensao(MarcaDaPeca):
    nome = PREFIXO + "Marca e dimensão"
    pedidos = ("Chapa ou perfil", "Onde vai a tag")
    modelo = "<marca>\n<dimensao>"


class NotaAssociativa(MarcaDaPeca):
    """O texto com os dados da peça apontada, os de `CAMPOS_DA_PECA`, misturados com o que se escrever."""
    nome = PREFIXO + "Nota associativa"
    pedidos = ("Peça da nota", "Onde vai a nota")


CAMPOS_DA_PECA = ("marca", "tipo", "espessura", "dimensao", "comprimento", "aco", "solda", "conjunto", "quantidade", "peso")
DO_CATALOGO = ("espessura", "dimensao", "comprimento", "aco")


FOLGA_DA_PECA_MM = 1.5            # de papel: até onde, fora do contorno, a ponta ainda é da peça; a mesma ao criar, mover e refazer


def _corpos(doc) -> list[dict]:
    """Uma entrada por perfil, chapa ou barra que o desenho mostra: a marca («» se não tem) e a chave dela em `dados_das_pecas`."""
    a = doc.aplicacao or {}
    saida = [{"marca": x[0], "tipo": x[1], "chave": x[0] or (f"#{k}" if k else "")} for k, x in enumerate((a.get("ancoras") or {}).get("corpos") or ())]
    return saida or [{"marca": "", "tipo": x["tipo"], "chave": f"#{k}"} for k, x in enumerate(a.get("barras_do_desenho") or ())]


def _nas_vistas(doc, p: Ponto, folga: float) -> list[tuple[float, int]]:
    """(área, corpo) dos corpos em que o ponto cai, pela caixa de cada um na vista clicada; a perspectiva não separa um do outro."""
    v = pj.projecao_no_ponto(doc, p, FOLGA_DA_PECA_MM)
    c = next((c for c in pj.criadas(doc) if v is not None and pj.CRIADA + c["id"] == v["nome"]), None)
    if v is None or c is not None and "angulos" in c:
        return []
    q, sobra, eixos, saida = pj.na_vista(v, p), folga * 1000.0 / v["k"], [np.array(v[e], float) for e in ("direita", "cima")], []
    para = np.cross(*eixos)
    for k, x in enumerate(doc.aplicacao["ancoras"]["corpos"]):
        if "corpos" in v and k not in v["corpos"]:
            continue
        cantos = np.array([[x[i], x[j], x[n]] for i in (2, 5) for j in (3, 6) for n in (4, 7)], float)
        if c is not None and c.get("para"):
            z = cantos @ para
            perto = float(np.array(c["ponto"], float) @ para) if c["tipo"] == "corte" else math.inf
            if z.min() > perto - 0.1 or c.get("ve") and z.max() < perto - c["ve"] + 0.1:
                continue
        lados = [(float((cantos @ e).min()), float((cantos @ e).max())) for e in eixos]
        if all(a - sobra <= t <= b + sobra for t, (a, b) in zip(q, lados)):
            saida.append((math.prod(b - a for a, b in lados), k))
    return saida


def _a_barra(p: Ponto, x: dict) -> float:
    """Do ponto ao eixo da barra da treliça, que no banzo curvo é a linha dele."""
    linha = [tuple(q) for q in x.get("linha") or (x["a"], x["b"])]
    return min(_ao_trecho(p, a, b)[0] for a, b in zip(linha, linha[1:]))


def pecas_no_ponto(doc, p: Ponto) -> list[dict]:
    """O que está sob o ponto, da menor à maior: as chapas e os perfis das vistas e dos cortes, ou as barras da treliça."""
    a, folga = doc.aplicacao or {}, FOLGA_DA_PECA_MM * doc.escala / 1000.0
    if barras := a.get("barras_do_desenho"):
        perto = [(d, k) for k, x in enumerate(barras) if (d := _a_barra(p, x)) <= x["meia"] + folga]
    else:
        perto = _nas_vistas(doc, p, folga) if (a.get("ancoras") or {}).get("corpos") else []
    corpos, soldas = _corpos(doc), {x["marca"]: x["solda"] for x in a.get("pecas_no_desenho") or () if x.get("solda")}
    saida = []
    for _area, k in sorted(perto):
        x = corpos[k]
        saida.append({**x, "marca": x["marca"] or a.get("marca", ""), **({"solda": soldas[x["marca"]]} if x["marca"] in soldas else {})})
    return saida


def da_folha(doc) -> dict:
    """O conjunto ou a chapa do desenho inteiro. Com mais de um corpo, as medidas só saem de um deles."""
    marca = str((doc.aplicacao or {}).get("marca") or "")
    if not marca:
        raise cd.ComandoRecusado("não há peça com marca neste ponto")
    return {"marca": marca, "tipo": "", "chave": "" if len(_corpos(doc)) < 2 else None}


def peca_apontada(doc, a: Ponto) -> dict:
    """A menor peça em que o ponto cai ou, fora delas, a do desenho."""
    return next(iter(pecas_no_ponto(doc, a)), None) or da_folha(doc)


def _do_catalogo(doc, modelo: str, peca: dict) -> dict:
    pedidos = [c for c in DO_CATALOGO if f"<{c}>" in modelo]
    if not pedidos:
        return {}
    if peca.get("chave", "") is None:
        raise cd.ComandoRecusado("clique em cima da chapa, do perfil ou da barra que a tag vai ler")
    dados = (doc.aplicacao or {}).get("dados_das_pecas") or {}
    achados = dados.get(peca.get("chave", ""))
    if achados is None and len(_corpos(doc)) < 2:
        achados = dados.get("")
    if achados is None:
        raise cd.ComandoRecusado("este desenho ainda não tem as medidas das peças: use «Refazer do modelo»")
    if any(not achados.get(c) for c in pedidos):
        raise cd.ComandoRecusado("esta peça não tem esse dado")
    return achados


def _le(doc, d, peca: dict) -> bool:
    """O texto da tag é o que o modelo dela lê dessa peça."""
    try:
        return texto_associado(doc, d.conteudo["modelo"], peca) == d.texto
    except cd.ComandoRecusado:
        return False


def _todas(doc) -> list[dict]:
    a = doc.aplicacao or {}
    return [{**x, "marca": x["marca"] or a.get("marca", "")} for x in _corpos(doc)] + ([da_folha(doc)] if a.get("marca") else [])


def lida_no_ponto(doc, d, p: Ponto) -> tuple[int, dict] | None:
    """(posição entre as que estão sob o ponto, a peça) de onde saiu o texto da tag; a do desenho inteiro fica por último, com −1."""
    achada = next(((n, x) for n, x in enumerate(pecas_no_ponto(doc, p)) if _le(doc, d, x)), None)
    if achada is None and (doc.aplicacao or {}).get("marca") and _le(doc, d, da_folha(doc)):
        return -1, da_folha(doc)
    return achada


def reler(doc, d, velho: Ponto) -> None:
    """A ponta mudou de lugar: a tag que ainda diz o que leu de uma peça lê a que está sob a ponta agora. A trocada à mão fica como está."""
    if d.tipo != "Marca" or not d.conteudo.get("modelo") or not any(_le(doc, d, x) for x in _todas(doc)):
        return
    onde, era = tuple(d.pontos[0]), lida_no_ponto(doc, d, velho)
    if era is not None and era[0] > 0 and any(x["chave"] == era[1]["chave"] for x in pecas_no_ponto(doc, onde)):
        return                                               # já era a de trás e continua sob a ponta
    try:
        d.texto = texto_associado(doc, d.conteudo["modelo"], peca_apontada(doc, onde))
    except cd.ComandoRecusado:                               # fora das peças ou sem o dado, o texto fica
        pass


def texto_associado(doc, modelo: str, peca: dict) -> str:
    a = doc.aplicacao or {}
    peso = a.get("peso")
    campos = {"marca": peca.get("marca", ""), "tipo": peca.get("tipo", ""), "solda": sm.descricao(peca["solda"]) if peca.get("solda") else "sem solda",
              "conjunto": a.get("marca", ""), "quantidade": str(a.get("quantidade", "")), "peso": "" if peso is None else f"{peso:.1f}".replace(".", ",") + " kg", **_do_catalogo(doc, modelo, peca)}
    for k, v in campos.items():
        modelo = modelo.replace(f"<{k}>", str(v))
    return modelo


class MarcaDeFuros(CotaRaio):
    """«4ø22»: quantos furos iguais a peça apontada tem nessa vista."""
    nome = PREFIXO + "Marca de furos"
    nivel_proprio = N_FURO
    pedidos = ("Um dos furos", "Onde vai o texto")

    def _texto(self, doc, c, r):
        return f"{len(furos_iguais(doc, c, r))}ø{cm.escrever(2 * _mm_da_peca(doc, c, r))}"


def furos_iguais(doc, c: Ponto, r: float) -> list[Ponto]:
    """Os furos do mesmo diâmetro na peça apontada; sem o registro das peças, os do mesmo grupo (vizinhos até 8 diâmetros)."""
    todos = {(round(x, 5), round(y, 5)) for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Círculo" and o.nivel in (N_FURO, N_OCULTA)
             and abs(o.primitiva.raio - r) < 1e-5 for x, y in [o.primitiva.pontos[0]]} | {(round(c[0], 5), round(c[1], 5))}
    peca = peca_no_ponto(doc, c)
    if peca is not None:
        x0, y0, x1, y1 = peca["caixa"]
        return [q for q in todos if x0 - 1e-4 <= q[0] <= x1 + 1e-4 and y0 - 1e-4 <= q[1] <= y1 + 1e-4]
    grupo, fila = set(), [(round(c[0], 5), round(c[1], 5))]
    while fila:
        q = fila.pop()
        if q not in grupo:
            grupo.add(q)
            fila += [z for z in todos if z not in grupo and math.dist(z, q) <= 16 * r]
    return list(grupo)


class Texto(_Metalica):
    """O texto com a moldura escolhida, solto."""
    nome = PREFIXO + "Texto"
    nivel_proprio = N_QUADRO
    pedidos = ("Centro do texto",)
    moldura = ""

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, texto: str = "", **opcoes) -> None:
        super().__init__(nivel, **opcoes)
        if not str(texto).strip():
            raise cd.ComandoRecusado("Escreva o texto antes de escolher o ponto")
        self.texto = texto

    def objetos_da_previa(self, doc, cursor):
        return [self._marca(doc, self.texto, [*self.pontos, cursor], self.moldura)]

    def _depois_do_clique(self, doc, selecionados):
        return self._criar(doc, self._marca(doc, self.texto, self.pontos, self.moldura))


class TextoComLinha(Texto):
    nome = PREFIXO + "Texto com linha"
    nivel_proprio = N_MARCA
    pedidos = ("Ponta da linha", "Onde vai o texto")
    recusa_repetido = True

    def previa(self, cursor):
        return []

    def objetos_da_previa(self, doc, cursor):
        return super().objetos_da_previa(doc, cursor) if self.pontos else []

    def _depois_do_clique(self, doc, selecionados):
        return super()._depois_do_clique(doc, selecionados) if len(self.pontos) == 2 else None


class Nivel(Texto):
    nome = PREFIXO + "Nível"
    nivel_proprio = N_COTA
    pedidos = ("Ponto do nível",)
    moldura = "Nível"


class Revisao(_Metalica):
    """A nuvem entre dois cantos e o triângulo com o número da revisão."""
    nome = PREFIXO + "Revisão"
    pedidos = ("Primeiro canto da nuvem", "Canto oposto da nuvem")
    recusa_repetido = True

    def previa(self, cursor):
        return []

    def _feito(self, doc, a, b):
        x0, x1, y1 = min(a[0], b[0]), max(a[0], b[0]), max(a[1], b[1])
        if x1 - x0 < 1e-9 or abs(a[1] - b[1]) < 1e-9:
            raise cd.ComandoRecusado("a nuvem precisa de largura e altura")
        numero, mm = str(self.opcoes.get("texto") or "1"), doc.escala / 1000.0
        par = [self._anotacao(doc, "Nuvem", [a, b]), self._marca(doc, numero, [(x1 + 4.0 * mm, y1 + 2.0 * mm)], "Triângulo", "revisao")]
        for o in par:
            o.conjunto = f"{cm.MARCA} {par[0].id}"
        return par

    def objetos_da_previa(self, doc, cursor):
        try:
            return self._feito(doc, self.pontos[0], _ponto(cursor)) if len(self.pontos) == 1 else []
        except cd.ComandoRecusado:
            return []

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 2:
            return None
        try:
            return self._criar(doc, *self._feito(doc, *self.pontos))
        except cd.ComandoRecusado:
            self.pontos.pop()
            raise


# --- marcas de corte e de detalhe -------------------------------------------------------------------------------------------
def letra_livre(doc) -> str:
    """A letra seguinte à última dos cortes e detalhes do desenho."""
    from estructo.aplicacoes.metalica_folha import letra
    usadas = {o.anotacao.texto.strip() for o in doc.objetos if o.nivel == N_CORTE and o.anotacao is not None and o.anotacao.tipo in ("Texto", "Marca")}
    return next(x for x in map(letra, range(10_000)) if x not in usadas)


class MarcaDeCorte(_Metalica):
    """A linha de corte de ponta a ponta e o lado para onde se olha."""
    nome = PREFIXO + "Marca de corte"
    nivel_proprio = N_CORTE
    pedidos = ("Começo da linha de corte", "Fim da linha de corte", "Lado para onde se olha")
    recusa_repetido = True

    def _feito(self, doc, a, b, lado):
        mm, letra = doc.escala / 1000.0, str(self.opcoes.get("texto") or "") or letra_livre(doc)
        n = math.dist(a, b)
        u = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
        z = 1.0 if (lado[0] - a[0]) * -u[1] + (lado[1] - a[1]) * u[0] >= 0 else -1.0
        v = (-u[1] * z, u[0] * z)
        nivel, saida = self._nivel(doc), []
        for q, s in ((a, 1.0), (b, -1.0)):
            def p(ao_longo, fora, q=q, s=s):
                return q[0] + (u[0] * s * ao_longo + v[0] * fora) * mm, q[1] + (u[1] * s * ao_longo + v[1] * fora) * mm
            saida.append(dd.ObjetoDesenho(nivel, Primitiva("Linha", [p(4.0, 0.0), p(0.0, 0.0)])))
            saida.append(dd.ObjetoDesenho(nivel, Primitiva("Linha", [p(0.0, 0.0), p(0.0, 3.0)])))
            saida.append(dd.ObjetoDesenho(nivel, anotacao=DesenhoPlanta(tipo="Hachura", pontos=[p(0.0, 4.8), p(-0.5, 3.0), p(0.5, 3.0)], padrao_hachura="Sólida")))
            saida.append(self._marca(doc, letra, [p(-LETRA_MM, 2.4)]))
            saida[-1].anotacao.altura_texto = LETRA_MM
        for o in saida:
            o.conjunto = f"{cm.MARCA} {saida[0].id}"
        return saida

    def objetos_da_previa(self, doc, cursor):
        return self._feito(doc, *self.pontos, _ponto(cursor)) if len(self.pontos) == 2 else []

    def previa(self, cursor):
        return super().previa(cursor) if len(self.pontos) == 1 else []

    def _depois_do_clique(self, doc, selecionados):
        return self._criar(doc, *self._feito(doc, *self.pontos)) if len(self.pontos) == 3 else None


class MarcaDeDetalhe(_Metalica):
    """O círculo em volta do detalhe e a letra dele."""
    nome = PREFIXO + "Marca de detalhe"
    nivel_proprio = N_CORTE
    pedidos = ("Centro do detalhe", "Borda do detalhe", "Onde vai a letra")
    recusa_repetido = True

    def _feito(self, doc, c, borda, lugar, letra: str = "") -> list:
        r, n = math.dist(c, borda), math.dist(c, lugar)
        u = ((lugar[0] - c[0]) / n, (lugar[1] - c[1]) / n) if n > 1e-9 else (1.0, 0.0)
        marca = self._marca(doc, letra or str(self.opcoes.get("texto") or "") or letra_livre(doc), [(c[0] + u[0] * r, c[1] + u[1] * r), lugar], "Círculo", "detalhe")
        marca.anotacao.terminacao, marca.anotacao.altura_texto = "Sem ponta", LETRA_MM
        saida = [dd.ObjetoDesenho(self._nivel(doc), Primitiva("Círculo", [c], raio=r)), marca]
        for o in saida:
            o.conjunto = f"{cm.MARCA} {saida[0].id}"
        return saida

    def previa(self, cursor):
        return [Primitiva("Círculo", [self.pontos[0]], raio=math.dist(self.pontos[0], cursor))] if len(self.pontos) == 1 else []

    def objetos_da_previa(self, doc, cursor):
        return self._feito(doc, *self.pontos, _ponto(cursor)) if len(self.pontos) == 2 and math.dist(self.pontos[1], cursor) > 1e-9 else []

    def _depois_do_clique(self, doc, selecionados):
        return self._criar(doc, *self._feito(doc, *self.pontos)) if len(self.pontos) == 3 else None


class VistaDeDetalhe(MarcaDeDetalhe):
    """A região do círculo ampliada noutro lugar do desenho, com a marca, o título e a escala. As cotas nela saem na medida da peça."""
    nome = PREFIXO + "Vista de detalhe"
    pedidos = ("Centro do detalhe", "Borda do detalhe", "Centro da vista ampliada")

    def objetos_da_previa(self, doc, cursor):
        if len(self.pontos) != 2:
            return []
        r = math.dist(*self.pontos) * float(self.opcoes.get("fator") or 2.0)
        return [dd.ObjetoDesenho(self._nivel(doc), Primitiva("Círculo", [_ponto(cursor)], raio=r))]

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < 3:
            return None
        k = float(self.opcoes.get("fator") or 2.0)
        c, borda, lugar = self.pontos
        dif = vista_de_detalhe(doc, c, math.dist(c, borda), lugar, k, self)
        self.terminou = True
        return dif


def projecao_do_detalhe(mae: dict | None, ident: str, c: Ponto, r: float, lugar: Ponto, k: float) -> dict:
    """A projeção da região ampliada em volta de `lugar`, pela da vista de onde ela sai."""
    def leva(q) -> list[float]:
        return [lugar[0] + (q[0] - c[0]) * k, lugar[1] + (q[1] - c[1]) * k]
    mae = mae or {"direita": [1.0, 0.0, 0.0], "cima": [0.0, 1.0, 0.0], "o": [0.0, 0.0], "k": 1.0, "eixo": "", "passos": []}
    n = 1 if mae["eixo"] == "y" else 0
    return {"nome": pj.CRIADA + ident, "direita": list(mae["direita"]), "cima": list(mae["cima"]), "o": leva(mae["o"]), "k": k * float(mae["k"]), "eixo": mae["eixo"],
            "caixa": [lugar[0] - r * k, lugar[1] - r * k, lugar[0] + r * k, lugar[1] + r * k], "passos": [[leva((x, x))[n], s] for x, s in mae["passos"]], "faixas": []}


def vista_de_detalhe(doc, c: Ponto, r: float, lugar: Ponto, k: float, ferramenta: _Metalica, refeita: dict | None = None) -> cd.DiferencaDocumento:
    """Os traços da peça dentro do círculo, ampliados em `k`, em volta de `lugar`. `refeita` (MET.30b): a definição de uma já feita, que se
    desenha de novo sem a marca, que continua no desenho."""
    from shapely.geometry import LineString, Point, Polygon
    mm, letra = doc.escala / 1000.0, refeita["letra"] if refeita else letra_livre(doc)
    if r < 1e-6 or not (0.05 if refeita else 1.0) < k <= 20.0:
        raise cd.ComandoRecusado("o detalhe precisa de um círculo com raio e de uma ampliação entre 1 e 20")
    disco = Point(*c).buffer(r, 64)

    def leva(q) -> Ponto:
        return lugar[0] + (q[0] - c[0]) * k, lugar[1] + (q[1] - c[1]) * k

    def pedacos(g) -> Iterable:
        return [x for x in getattr(g, "geoms", [g]) if not x.is_empty and x.geom_type == "LineString"]
    novos = []
    for o in doc.visiveis():
        if o.nivel in FORA_DO_DETALHE or o.ferro is not None or o.tabela is not None:
            continue
        q, d = o.primitiva, o.anotacao
        if q is not None and q.tipo in ("Círculo", "Arco"):
            m = tuple(q.pontos[0])
            if math.dist(m, c) + q.raio <= r:                # inteiro dentro: continua círculo, para marcar o furo
                novos.append(dd.ObjetoDesenho(o.nivel, Primitiva(q.tipo, [leva(m)], raio=q.raio * k, inicio=q.inicio, varredura=q.varredura)))
                continue
            varr = 2 * math.pi if q.tipo == "Círculo" else q.varredura
            pts = [(m[0] + q.raio * math.cos(q.inicio + varr * i / 48), m[1] + q.raio * math.sin(q.inicio + varr * i / 48)) for i in range(49)]
        elif q is not None:
            pts = [tuple(x) for x in q.pontos] + ([tuple(q.pontos[0])] if q.fechada else [])
        elif d is not None and d.tipo == "Hachura":
            for g in getattr(z := Polygon(d.pontos).buffer(0).intersection(disco), "geoms", [z]):
                if g.geom_type == "Polygon" and g.area > 1e-10:
                    novo = copy.deepcopy(d)
                    novo.id, novo.pontos = dd._novo_id(), [leva(x) for x in list(g.exterior.coords)[:-1]]
                    novos.append(dd.ObjetoDesenho(o.nivel, anotacao=novo))
            continue
        else:
            continue
        if len(pts) > 1:
            novos += [dd.ObjetoDesenho(o.nivel, Primitiva("Linha" if len(g.coords) == 2 else "Polilinha", [leva(x) for x in g.coords]))
                      for g in pedacos(LineString(pts).intersection(disco)) if g.length > 1e-7]
    if not novos:
        raise cd.ComandoRecusado("não há peça dentro do círculo")
    alto = lugar[1] - r * k
    mae = pj.projecao_no_ponto(doc, c)
    escala = doc.escala / k / (float(mae["k"]) if mae else 1.0)
    marca = [] if refeita else MarcaDeDetalhe._feito(ferramenta, doc, c, (c[0] + r, c[1]), (c[0] + r * 0.75 + 5 * mm, c[1] + r * 0.75 + 5 * mm), letra)
    titulo = [ferramenta._marca(doc, f"DETALHE {letra}", [(lugar[0], alto - 5.0 * mm)], "Linha"),
              ferramenta._marca(doc, "ESCALA 1:" + cm.escrever(escala), [(lugar[0], alto - 9.0 * mm)])]
    titulo[0].anotacao.altura_texto = SUBTITULO_MM
    if refeita and refeita.get("escala_escrita") is False:   # MET.30d: nas propriedades da vista
        titulo.pop()
    contorno = dd.ObjetoDesenho(ferramenta._nivel(doc), Primitiva("Círculo", [lugar], raio=r * k))
    dif = cd.criar(doc, [*novos, contorno, *titulo, *marca])
    antes = copy.deepcopy(doc.aplicacao or {})
    depois = {**antes}
    pecas = [{**x, "caixa": [*leva(x["caixa"][:2]), *leva(x["caixa"][2:])]} for x in antes.get("pecas_no_desenho") or ()
             if disco.intersects(LineString([x["caixa"][:2], x["caixa"][2:]]).envelope)]
    if antes.get("projecoes"):                               # desenho de peça: a vista fica registrada para o refazer do modelo
        ident = refeita["id"] if refeita else uuid.uuid4().hex
        depois["projecoes"] = [*antes["projecoes"], projecao_do_detalhe(mae, ident, c, r, lugar, k)]
        depois["vistas"] = pj.todas_as_vistas(depois)
        depois["criadas"] = [*(antes.get("criadas") or ()), {**(refeita or {}), "id": ident, "tipo": "detalhe", "letra": letra, "titulo": f"DETALHE {letra}", "k": k,
                             "centro": [list(c)], "raio": r, "mae": mae["nome"] if mae else "", "objetos": [o.id for o in [*novos, contorno, *titulo]],
                             "marcas": refeita["marcas"] if refeita else [o.id for o in marca]}]
    else:
        mae = cm.vista_no_ponto(doc, c) or {}
        eixo = {"x": 0, "y": 1}.get(mae.get("eixo") or "")
        passos = [[leva((x, x))[eixo], s] for x, s in mae.get("passos") or ()] if eixo is not None else []
        depois["vistas"] = [*(antes.get("vistas") or ()), {"caixa": [lugar[0] - r * k, lugar[1] - r * k, lugar[0] + r * k, lugar[1] + r * k],
                                                           "eixo": mae.get("eixo") or "", "k": k * float(mae.get("k") or 1.0), "passos": passos}]
    if pecas:
        depois["pecas_no_desenho"] = [*antes["pecas_no_desenho"], *pecas]
    return cd.DiferencaDocumento("Vista de detalhe", doc.id, criados=dif.criados, propriedades=(("aplicacao", antes, depois),))


SOBRA_DO_CORTE_MM = 4.0                                     # da linha do corte de seção para fora do contorno


# --- vistas tiradas do modelo (MET.30b) -------------------------------------------------------------------------------------
class _DoModelo(_Metalica):
    """`peca`: a do modelo (`metalica_vistas_da_peca.Peca`), que a janela procura ao ligar a ferramenta. O último clique põe a vista."""
    recusa_repetido = True

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, peca=None, escala: int | None = None, cotas: bool = True, ocultas: bool = True, **opcoes) -> None:
        super().__init__(nivel, **opcoes)
        if peca is None:
            raise cd.ComandoRecusado("abra o desenho da peça pelo projeto para criar vistas dela")
        self.peca, self.escala, self.cotas, self.ocultas = peca, escala, bool(cotas), bool(ocultas)
        self.definicao: dict | None = None
        self._feita = None                                  # a vista desenhada, com o meio dela na origem

    def _desenhar(self, doc) -> None:
        from estructo.aplicacoes import metalica_vistas_da_peca as vp
        feita = vp.desenhar(self.peca, self.definicao, doc.escala)
        x0, y0, x1, y1 = feita.caixa
        self._feita = feita.movida(-(x0 + x1) / 2, -(y0 + y1) / 2)

    def previa(self, cursor):
        return []

    def _da_vista(self, cursor) -> list:
        """Os traços da vista no cursor, sem os textos: mais leve para arrastar."""
        x, y = _ponto(cursor)
        return [dd.ObjetoDesenho(o.nivel, Primitiva(o.primitiva.tipo, [(a + x, b + y) for a, b in o.primitiva.pontos], raio=o.primitiva.raio, fechada=o.primitiva.fechada))
                for o in self._feita.objetos if o.primitiva is not None]


class CriarCorte(_DoModelo):
    """A linha de corte numa vista, o lado para onde se olha e o lugar: o corte sai do modelo, com a marca na vista de onde ele foi tirado.
    Sai na escala do desenho, do tamanho dos outros cortes. `profundidade` (mm): até onde o corte vê; 0, a peça toda; negativa, até o terceiro clique."""
    nome = PREFIXO + "Criar corte"
    pedidos = ("Começo da linha de corte", "Fim da linha de corte", "Lado para onde se olha", "Onde fica o corte")

    def __init__(self, *args, profundidade: float = 0.0, **opcoes) -> None:
        super().__init__(*args, **opcoes)
        self.profundidade = float(profundidade)

    def desfazer_ponto(self) -> None:
        super().desfazer_ponto()
        if len(self.pontos) < 3:
            self.definicao = self._feita = None

    def previa(self, cursor):
        return [Primitiva("Linha", [self.pontos[0], _ponto(cursor)])] if len(self.pontos) == 1 else []

    def _marca_na_mae(self, doc, lado, letra: str) -> list:
        from estructo.aplicacoes import metalica_vistas_da_peca as vp
        return vp.marca_do_corte(doc, *self.pontos[:2], lado, letra)

    def objetos_da_previa(self, doc, cursor):
        if len(self.pontos) == 2:
            return [*self._marca_na_mae(doc, _ponto(cursor), letra_livre(doc)), *self._escopo(doc, _ponto(cursor), True)]
        if self._feita is None:
            return []
        return [*self._marca_na_mae(doc, self.pontos[2], self.definicao["letra"]), *self._escopo(doc, self.pontos[2]), *self._da_vista(cursor)]

    def _escopo(self, doc, lado, com_medida: bool = False) -> list:
        """MET.30g: a caixa de escopo, da linha de corte até o ponto que diz a profundidade da vista, com a medida dela."""
        mae = pj.projecao_no_ponto(doc, tuple((p + q) / 2 for p, q in zip(*self.pontos[:2])))
        if self.profundidade >= 0 or mae is None:
            return []
        (a, b), (c, d) = self.pontos[:2]
        n = math.hypot(c - a, d - b)
        if n < 1e-9:
            return []
        nx, ny = (b - d) / n, (c - a) / n
        fundo = (lado[0] - a) * nx + (lado[1] - b) * ny
        cantos = [(a, b), (c, d), (c + nx * fundo, d + ny * fundo), (a + nx * fundo, b + ny * fundo)]
        saida = [dd.ObjetoDesenho(self._nivel(doc), Primitiva("Polilinha", cantos, fechada=True))]
        if com_medida:
            (s0, t0), (s1, t1) = pj.na_vista(mae, cantos[1]), pj.na_vista(mae, cantos[2])
            saida.append(self._anotacao(doc, "Texto", [(max(x for x, _y in cantos) + 2 * doc.escala / 1000, max(y for _x, y in cantos))],
                                        texto=f"PROFUNDIDADE {math.hypot(s1 - s0, t1 - t0):.0f} mm"))
        return saida

    def _depois_do_clique(self, doc, selecionados):
        from estructo.aplicacoes import metalica_vistas_da_peca as vp
        if len(self.pontos) == 3:
            try:
                self.definicao = vp.corte_pela_linha(doc, self.peca, *self.pontos, letra_livre(doc), self.escala or doc.escala, self.profundidade, self.cotas, self.ocultas)
                self._desenhar(doc)
            except cd.ComandoRecusado:
                self.pontos.pop()
                self.definicao = self._feita = None
                raise
            return None
        if len(self.pontos) < 4:
            return None
        dif = vp.inserir(doc, self.definicao, self._feita.movida(*self.pontos[3]), self._marca_na_mae(doc, self.pontos[2], self.definicao["letra"]), "Criar corte")
        self.terminou = True
        return dif


class CorteDeSecao(CriarCorte):
    """MET.30g: o corte atravessado à peça no ponto clicado, sem marcar a linha: ela sai sozinha, de um lado ao outro da vista. O segundo clique
    abre a caixa de escopo, que dá o lado e a profundidade da vista; o terceiro põe o corte."""
    nome = PREFIXO + "Corte de seção"
    pedidos = ("Ponto da peça por onde passa o corte", "", "Caixa de escopo: o lado e até onde a vista mostra", "Onde fica o corte")

    def __init__(self, *args, **opcoes) -> None:
        super().__init__(*args, **{"profundidade": -1.0, **opcoes})

    def _linha(self, doc, p) -> tuple | None:
        from estructo.aplicacoes import metalica_vistas_da_peca as vp
        v = pj.projecao_no_ponto(doc, p, 0.0)
        if v is None or any(c["tipo"] == vp.PERSPECTIVA for c in pj.criadas(doc) if pj.CRIADA + c["id"] == v["nome"]):
            return None
        x0, y0, x1, y1 = v["caixa"]
        f = SOBRA_DO_CORTE_MM * doc.escala / 1000.0
        deitada = v["eixo"] == "x" or not v["eixo"] and x1 - x0 >= y1 - y0
        return ((p[0], y0 - f), (p[0], y1 + f)) if deitada else ((x0 - f, p[1]), (x1 + f, p[1]))

    def desfazer_ponto(self) -> None:
        super().desfazer_ponto()
        if len(self.pontos) == 1:
            self.pontos.clear()

    def previa(self, cursor):
        return []

    def objetos_da_previa(self, doc, cursor):
        if self.pontos:
            return super().objetos_da_previa(doc, cursor)
        linha = self._linha(doc, _ponto(cursor))
        return [dd.ObjetoDesenho(self._nivel(doc), Primitiva("Linha", list(linha)))] if linha else []

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) == 1:
            linha = self._linha(doc, self.pontos.pop())
            if linha is None:
                raise cd.ComandoRecusado("clique num ponto da peça, dentro de uma das vistas (menos a 3D)")
            self.pontos += linha
            return None
        return super()._depois_do_clique(doc, selecionados)


class CriarVista(_DoModelo):
    """A peça vista de outro lado (`olhar`: um de `metalica_vistas_da_peca.olhares` ou de `isometricas`), posta com um clique."""
    nome = PREFIXO + "Criar vista"
    pedidos = ("Onde fica a vista",)

    def __init__(self, *args, olhar: str = "", **opcoes) -> None:
        super().__init__(*args, **opcoes)
        from estructo.aplicacoes import metalica_vistas_da_peca as vp
        self.definicao = vp.vista_inteira(self.peca, olhar, self.escala or 10, self.cotas, self.ocultas)

    def preparar(self, doc) -> None:
        """A tela chama ao ligar a ferramenta: a vista já vem no cursor."""
        self._desenhar(doc)

    def objetos_da_previa(self, doc, cursor):
        if self._feita is None:
            self._desenhar(doc)
        return self._da_vista(cursor)

    def _depois_do_clique(self, doc, selecionados):
        from estructo.aplicacoes import metalica_vistas_da_peca as vp
        if self._feita is None:
            self._desenhar(doc)
        dif = vp.inserir(doc, self.definicao, self._feita.movida(*self.pontos[0]), (), "Criar vista")
        self.terminou = True
        return dif


class MoverVista(_Metalica):
    """A vista inteira, com as cotas e as marcas dela, noutro lugar do desenho."""
    nome = PREFIXO + "Mover vista"
    pedidos = ("Clique na vista", "Para onde ela vai")
    recusa_repetido = True

    def _alvo(self, doc) -> dict | None:
        return pj.projecao_no_ponto(doc, self.pontos[0]) if self.pontos else None

    def previa(self, cursor):
        return super().previa(cursor) if self.pontos else []

    def objetos_da_previa(self, doc, cursor):
        v = self._alvo(doc)
        if v is None:
            return []
        dx, dy = (b - a for a, b in zip(self.pontos[0], _ponto(cursor)))
        juntas, saida = set(pj.vinculadas(doc, v["nome"])), []
        for w in pj.projecoes(doc):
            if w["nome"] in juntas:                          # MET.30f: ao longo da peça, a vista de cima e a de frente andam juntas
                x, y = (dx, dy) if w["nome"] == v["nome"] else (0.0, dy) if v["eixo"] == "y" else (dx, 0.0)
                x0, y0, x1, y1 = w["caixa"]
                saida.append(dd.ObjetoDesenho(self._nivel(doc), Primitiva("Polilinha", [(a + x, b + y) for a, b in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], fechada=True)))
        return saida

    def _depois_do_clique(self, doc, selecionados):
        v = self._alvo(doc)
        if v is None:
            self.pontos.clear()
            raise cd.ComandoRecusado("clique numa vista da peça")
        if len(self.pontos) < 2:
            return None
        (a, b), (c, d) = self.pontos
        dif = pj.mover_com_as_vinculadas(doc, v["nome"], c - a, d - b)
        self.terminou = True
        return dif


# --- linhas -----------------------------------------------------------------------------------------------------------------
def _trocar(doc, descricao: str, saem: Iterable[dd.ObjetoDesenho], novas: Iterable[Primitiva]) -> cd.DiferencaDocumento:
    """As linhas `saem` dão lugar às `novas`, no nível da primeira, num passo de desfazer."""
    saem = list(saem)
    apagar = cd.apagar(doc, [o.id for o in saem])
    n = len(doc.objetos) - len(apagar.apagados)
    criados = [dd.ObjetoDesenho(saem[0].nivel, q) for q in novas]
    return cd.DiferencaDocumento(descricao, doc.id, apagados=apagar.apagados, criados=tuple(cd.EntradaDocumento(o.id, n + i, o) for i, o in enumerate(criados)))


def _cruzamentos(doc, a: Ponto, b: Ponto, fora: str) -> list[float]:
    """Os parâmetros (0 em a, 1 em b, também além deles) em que a reta cruza os outros traços."""
    ts, d = [], (b[0] - a[0], b[1] - a[1])
    n2 = d[0] ** 2 + d[1] ** 2
    for o in doc.visiveis():
        q = o.primitiva
        if o.id == fora or q is None:
            continue
        if q.tipo in ("Linha", "Polilinha"):
            for p, z in _lados(q):
                e = (z[0] - p[0], z[1] - p[1])
                den = d[0] * e[1] - d[1] * e[0]
                if abs(den) < 1e-15:
                    continue
                t = ((p[0] - a[0]) * e[1] - (p[1] - a[1]) * e[0]) / den
                s = ((p[0] - a[0]) * d[1] - (p[1] - a[1]) * d[0]) / den
                if -1e-6 <= s <= 1 + 1e-6:
                    ts.append(t)
        elif q.tipo == "Círculo":
            f = (a[0] - q.pontos[0][0], a[1] - q.pontos[0][1])
            meio, c = f[0] * d[0] + f[1] * d[1], f[0] ** 2 + f[1] ** 2 - q.raio ** 2
            delta = meio * meio - n2 * c
            if delta > 0:
                ts += [(-meio + s * math.sqrt(delta)) / n2 for s in (-1.0, 1.0)]
    return sorted(ts)


def _em(a: Ponto, b: Ponto, t: float) -> Ponto:
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def _limpas(listas) -> list[Primitiva]:
    saida = []
    for pts in listas:
        fica = [p for i, p in enumerate(pts) if i == 0 or math.dist(p, pts[i - 1]) > 1e-9]
        if len(fica) >= 2:
            saida.append(Primitiva("Linha" if len(fica) == 2 else "Polilinha", fica))
    return saida


class _DeLinha(_Metalica):
    """Uma edição num clique sobre a linha; o comando segue até o Enter."""
    pedidos = ("Linha",)

    def previa(self, cursor):
        return []

    def _planejar(self, doc, p: Ponto) -> cd.DiferencaDocumento:
        raise NotImplementedError

    def clicar(self, doc, selecionados, ponto):
        return self._planejar(doc, _ponto(ponto))


class Aparar(_DeLinha):
    nome = PREFIXO + "Aparar"
    pedidos = ("Pedaço da linha a tirar (Enter termina)",)

    def _planejar(self, doc, p):
        o, k, t = _linha_perto(doc, p, self.raio_face)
        a, b = _lados(o.primitiva)[k]
        ts = [x for x in _cruzamentos(doc, a, b, o.id) if 1e-6 < x < 1 - 1e-6]
        if not ts:
            raise cd.ComandoRecusado("nenhuma outra linha cruza esta; para tirá-la inteira, use Apagar")
        t0, t1 = max((x for x in ts if x <= t), default=None), min((x for x in ts if x > t), default=None)
        return _trocar(doc, "Aparar", [o], _sem_o_pedaco(o.primitiva, k, a if t0 is None else _em(a, b, t0), b if t1 is None else _em(a, b, t1)))


def _sem_o_pedaco(q: Primitiva, k: int, p: Ponto, r: Ponto) -> list[Primitiva]:
    """O que sobra do traço sem o pedaço de p a r do lado k; a polilinha fechada abre ali."""
    pts = [tuple(map(float, x)) for x in q.pontos]
    a = _lados(q)[k][0]
    depois = [r, *pts[k + 1:]]
    antes = [*pts[:k], a, p]
    return _limpas([[*depois, *antes]] if q.fechada else [antes, depois])


class Prolongar(_DeLinha):
    nome = PREFIXO + "Prolongar"
    pedidos = ("Linha a prolongar, perto da ponta (Enter termina)",)

    def _planejar(self, doc, p):
        o, _k, t = _linha_perto(doc, p, self.raio_face, True)
        a, b = _lados(o.primitiva)[0]
        if t < 0.5:
            a, b = b, a
        ts = [x for x in _cruzamentos(doc, a, b, o.id) if x > 1 + 1e-6]
        if not ts:
            raise cd.ComandoRecusado("não há linha à frente desta ponta")
        return _trocar(doc, "Prolongar", [o], [Primitiva("Linha", [a, _em(a, b, ts[0])])])


class QuebrarLinha(_DeLinha):
    nome = PREFIXO + "Quebrar linha"
    pedidos = ("Ponto da linha onde ela quebra (Enter termina)",)

    def _planejar(self, doc, p):
        o, k, t = _linha_perto(doc, p, self.raio_face)
        q = _em(*_lados(o.primitiva)[k], t)
        novas = _sem_o_pedaco(o.primitiva, k, q, q)
        if len(novas) < 2 and not o.primitiva.fechada:
            raise cd.ComandoRecusado("clique entre as pontas da linha")
        return _trocar(doc, "Quebrar linha", [o], novas)


class DividirLinha(_DeLinha):
    """Em partes iguais (`partes`)."""
    nome = PREFIXO + "Dividir linha"
    pedidos = ("Linha a dividir (Enter termina)",)

    def _planejar(self, doc, p):
        n = int(self.opcoes.get("partes") or 2)
        if not 2 <= n <= 200:
            raise cd.ComandoRecusado("divida em 2 a 200 partes")
        o, _k, _t = _linha_perto(doc, p, self.raio_face, True)
        a, b = _lados(o.primitiva)[0]
        return _trocar(doc, f"Dividir em {n}", [o], [Primitiva("Linha", [_em(a, b, i / n), _em(a, b, (i + 1) / n)]) for i in range(n)])


class CopiaParalela(_Metalica):
    """A linha e o lado; `distancia` em mm da peça, ou, sem ela, passando pelo segundo clique."""
    nome = PREFIXO + "Cópia paralela"
    pedidos = ("Linha a copiar", "Lado da cópia")

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, **opcoes) -> None:
        super().__init__(nivel, **opcoes)
        self.alvo = None

    def previa(self, cursor):
        return []

    def _copia(self, doc, p: Ponto) -> dd.ObjetoDesenho:
        from shapely.geometry import LineString
        o, k = self.alvo
        a, b = _lados(o.primitiva)[k]
        n = math.dist(a, b)
        fora = ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / n
        d = float(self.opcoes.get("distancia") or 0.0)
        if d > 0:
            fora = math.copysign(d / _mm_da_peca(doc, a, 1.0), fora)
        if abs(fora) < 1e-7:
            raise cd.ComandoRecusado("clique ao lado da linha")
        q = o.primitiva
        pts = [tuple(x) for x in q.pontos]
        novo = LineString([*pts, pts[0]] if q.fechada else pts).offset_curve(fora, join_style=2)
        if novo.is_empty or novo.geom_type != "LineString":
            raise cd.ComandoRecusado("a essa distância a cópia não fecha")
        ps = [(float(x), float(y)) for x, y in novo.coords]
        if q.fechada and math.dist(ps[0], ps[-1]) < 1e-9:
            ps = ps[:-1]
        return dd.ObjetoDesenho(o.nivel, Primitiva(q.tipo, ps, fechada=q.fechada))

    def objetos_da_previa(self, doc, cursor):
        try:
            return [self._copia(doc, _ponto(cursor))] if self.alvo is not None else []
        except cd.ComandoRecusado:
            return []

    def clicar(self, doc, selecionados, ponto):
        if self.alvo is None:
            o, k, _t = _linha_perto(doc, _ponto(ponto), self.raio_face)
            self.alvo = (o, k)
            self.pontos.append(_ponto(ponto))
            return None
        return self._criar(doc, self._copia(doc, _ponto(ponto)))


class ArredondarCanto(_Metalica):
    """O canto entre duas linhas; raio 0 só fecha o canto."""
    nome = PREFIXO + "Arredondar canto"
    pedidos = ("Primeira linha", "Segunda linha")

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, **opcoes) -> None:
        super().__init__(nivel, **opcoes)
        self.primeira = None

    def previa(self, cursor):
        return []

    def clicar(self, doc, selecionados, ponto):
        ponto = _ponto(ponto)
        o, _k, _t = _linha_perto(doc, ponto, self.raio_face, True)
        if self.primeira is None:
            self.primeira = (o, ponto)
            self.pontos.append(ponto)
            return None
        dif = arredondar(doc, *self.primeira, o, ponto, float(self.opcoes.get("raio") or 0.0))
        self.terminou = True
        return dif


def arredondar(doc, o1, p1: Ponto, o2, p2: Ponto, raio_mm: float) -> cd.DiferencaDocumento:
    (a, b), (c, d) = _lados(o1.primitiva)[0], _lados(o2.primitiva)[0]
    e, g = (b[0] - a[0], b[1] - a[1]), (d[0] - c[0], d[1] - c[1])
    den = e[0] * g[1] - e[1] * g[0]
    if o1.id == o2.id or abs(den) < 1e-9 * math.hypot(*e) * math.hypot(*g):
        raise cd.ComandoRecusado("escolha duas linhas que se encontram")
    canto = _em(a, b, ((c[0] - a[0]) * g[1] - (c[1] - a[1]) * g[0]) / den)

    def lado(a, b, p):
        """(a ponta que fica, a direção do canto para ela): o lado do clique."""
        longe = max((a, b), key=lambda q: math.dist(q, canto))
        if min(math.dist(a, canto), math.dist(b, canto)) > 1e-9 and (a[0] - canto[0]) * (b[0] - canto[0]) + (a[1] - canto[1]) * (b[1] - canto[1]) < 0:
            longe = max((a, b), key=lambda q: (q[0] - canto[0]) * (p[0] - canto[0]) + (q[1] - canto[1]) * (p[1] - canto[1]))
        n = math.dist(longe, canto)
        return longe, ((longe[0] - canto[0]) / n, (longe[1] - canto[1]) / n)
    (q1, u1), (q2, u2) = lado(a, b, p1), lado(c, d, p2)
    r = raio_mm / _mm_da_peca(doc, canto, 1.0)
    if r <= 0:
        return _trocar(doc, "Fechar canto", [o1, o2], [Primitiva("Linha", [q1, canto]), Primitiva("Linha", [canto, q2])])
    meio = math.acos(max(-1.0, min(1.0, u1[0] * u2[0] + u1[1] * u2[1]))) / 2
    recuo = r / math.tan(meio)
    if recuo > min(math.dist(q1, canto), math.dist(q2, canto)) + 1e-9:
        raise cd.ComandoRecusado("o raio não cabe no comprimento das linhas")
    t1, t2 = (canto[0] + u1[0] * recuo, canto[1] + u1[1] * recuo), (canto[0] + u2[0] * recuo, canto[1] + u2[1] * recuo)
    n = math.hypot(u1[0] + u2[0], u1[1] + u2[1])
    centro = (canto[0] + (u1[0] + u2[0]) / n * r / math.sin(meio), canto[1] + (u1[1] + u2[1]) / n * r / math.sin(meio))
    a1, a2 = (math.atan2(t[1] - centro[1], t[0] - centro[0]) for t in (t1, t2))
    varr = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
    arco = Primitiva("Arco", [centro], raio=r, inicio=a1 if varr > 0 else a2, varredura=abs(varr))
    novas = [Primitiva("Linha", [q, t]) for q, t in ((q1, t1), (q2, t2)) if math.dist(q, t) > 1e-9]
    return _trocar(doc, "Arredondar canto", [o1, o2], [*novas, arco])


# --- a marca que a folha gerou ------------------------------------------------------------------------------------------------
def marca_editavel(doc, ident: str) -> cd.DiferencaDocumento | None:
    """A chamada da folha (textos, linhas e seta em grupo) como uma «Marca» só, para editar o texto, a moldura e o lugar."""
    ids = cm.grupo_de(doc, ident)
    objetos = [o for o in doc.objetos if o.id in set(ids)]
    if not objetos or not objetos[0].conjunto.startswith(cm.MARCA):
        return None
    textos = [o.anotacao for o in objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    linhas = [o.primitiva.pontos for o in objetos if o.primitiva is not None and o.primitiva.tipo == "Linha"]
    if not textos or len(linhas) != 2 or len(objetos) != len(textos) + 3:
        return None
    cotovelo, alvo = linhas[1]
    nova = dd.ObjetoDesenho(objetos[0].nivel, anotacao=DesenhoPlanta(tipo="Marca", pontos=[tuple(alvo), tuple(cotovelo)], texto="\n".join(t.texto for t in textos),
                                                                    altura_texto=textos[0].altura_texto, conteudo={"moldura": sm.MOLDURAS[0]}))
    for x in pecas_no_ponto(doc, tuple(alvo)):               # «2x CH1» e «CH2 (L.A.)» também acompanham a marca
        modelo, n = re.subn(rf"(?<!\w){re.escape(x['marca'])}(?!\w)", "<marca>", nova.anotacao.texto) if x["marca"] else ("", 0)
        if n:
            nova.anotacao.conteudo |= {"origem": "peca", "modelo": modelo}
            break
    saem = cd.apagar(doc, ids)
    return cd.DiferencaDocumento("Editar marca", doc.id, apagados=saem.apagados,
                                 criados=(cd.EntradaDocumento(nova.id, len(doc.objetos) - len(saem.apagados), nova),))


# --- a linha de chamada (MET.30c) -------------------------------------------------------------------------------------------
def chamada_de(doc, ident: str) -> tuple[dd.ObjetoDesenho, cd.DiferencaDocumento | None] | None:
    """(a marca ou a solda com linha, None) ou, da chamada que a folha gerou, (a marca editável dela, a diferença que a troca); None nos demais."""
    o = next((x for x in doc.objetos if x.id == ident), None)
    if o is None:
        return None
    if o.anotacao is not None and o.anotacao.tipo in ("Marca", "Solda"):
        return o, None
    dif = marca_editavel(doc, ident)
    return None if dif is None else (dif.criados[0].objeto, dif)


def pontos_da_chamada(doc, ident: str) -> list[Ponto]:
    """Onde ficam os grips: as pontas, as dobras e o texto e, depois, o meio de cada trecho da linha, que vira uma dobra ao ser arrastado."""
    achada = chamada_de(doc, ident)
    if achada is None:
        return []
    d = achada[0].anotacao
    pts = [tuple(map(float, q)) for q in d.pontos]
    linha = [pts[0], *sm.dobras(d), pts[-1]] if len(pts) > 1 else []
    return pts + [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(linha, linha[1:])]


def _com_a_chamada(doc, ident: str, descricao: str, mudar) -> cd.DiferencaDocumento:
    """`mudar(anotação)` na marca ou na solda; a chamada da folha vira uma marca editável no mesmo passo."""
    achada = chamada_de(doc, ident)
    if achada is None:
        raise cd.ComandoRecusado("escolha uma tag ou um símbolo de solda com linha de chamada")
    o, troca = achada
    novo = copy.deepcopy(o)
    mudar(novo.anotacao)
    if (problemas := sm.erros(novo.anotacao)):
        raise cd.ComandoRecusado(problemas[0])
    if troca is not None:
        return cd.DiferencaDocumento(descricao, doc.id, apagados=troca.apagados, criados=(cd.EntradaDocumento(novo.id, troca.criados[0].indice, novo),))
    if novo == o:
        raise cd.ComandoRecusado("nada mudou")
    return cd.DiferencaDocumento(descricao, doc.id, alterados=(cd.EntradaDocumento(o.id, antes=copy.deepcopy(o), depois=novo),))


def mover_da_chamada(doc, ident: str, k: int, ponto) -> cd.DiferencaDocumento:
    """O grip `k` de `pontos_da_chamada` em `ponto`. A ponta levada a outra peça faz a tag ler os dados dela."""
    ponto = _ponto(ponto)

    def mudar(d) -> None:
        n, pts = sm.setas(d), [tuple(q) for q in d.pontos]
        if k >= len(pts):                                    # o meio de um trecho: uma dobra nova
            pts.insert(n + k - len(pts), ponto)
        else:
            pts[k] = ponto
        if len(pts) > 1 and any(math.dist(q, pts[-1]) < 1e-9 for q in pts[:-1]):
            raise cd.ComandoRecusado("o texto não pode ficar em cima da ponta da linha")
        mm, solda = doc.escala / 1000.0, d.tipo == "Solda"
        meio = sm.meio_do_trecho(d, mm) if solda else None
        velho, no_joelho, d.pontos = tuple(d.pontos[0]), k == len(d.pontos) - 1, pts
        if solda and no_joelho:                              # pelo joelho, o trecho sai para longe da ponta
            d.conteudo = {c: v for c, v in d.conteudo.items() if c != "sentido"}
        elif solda:                                          # a ponta ou uma dobra: o trecho horizontal fica onde está
            sm.por_o_trecho(d, meio, mm)
        if k == 0:
            reler(doc, d, velho)
    return _com_a_chamada(doc, ident, "Mover tag", mudar)


def mover_o_trecho(doc, ident: str, meio) -> cd.DiferencaDocumento:
    """O trecho horizontal do símbolo de solda com o meio em `meio`; a ponta fica no ponto da solda."""
    meio = _ponto(meio)

    def mudar(d) -> None:
        if d.tipo != "Solda":
            raise cd.ComandoRecusado("escolha um símbolo de solda")
        sm.por_o_trecho(d, meio, doc.escala / 1000.0)
        if any(math.dist(q, d.pontos[-1]) < 1e-9 for q in d.pontos[:-1]):
            raise cd.ComandoRecusado("o símbolo não pode ficar em cima da ponta da linha")
    return _com_a_chamada(doc, ident, "Mover símbolo de solda", mudar)


def com_a_seta(doc, ident: str, ponto) -> cd.DiferencaDocumento:
    def mudar(d) -> None:
        if len(d.pontos) < 2:
            raise cd.ComandoRecusado("esta tag não tem linha de chamada")
        n = sm.setas(d)
        d.pontos = [*d.pontos[:n], _ponto(ponto), *d.pontos[n:]]
        d.conteudo = {**d.conteudo, "setas": n + 1}
    return _com_a_chamada(doc, ident, "Adicionar seta", mudar)


def sem_a_seta(doc, ident: str, ponto) -> cd.DiferencaDocumento:
    """Tira a seta com a ponta mais perto de `ponto`; uma sempre fica."""
    def mudar(d) -> None:
        n = sm.setas(d)
        if n < 2:
            raise cd.ComandoRecusado("esta tag só tem uma seta")
        fora = min(range(n), key=lambda i: math.dist(d.pontos[i], ponto))
        velho, d.pontos = tuple(d.pontos[0]), [q for i, q in enumerate(d.pontos) if i != fora]
        d.conteudo = {**{c: v for c, v in d.conteudo.items() if c != "setas"}, **({"setas": n - 1} if n > 2 else {})}
        if fora == 0:
            reler(doc, d, velho)
    return _com_a_chamada(doc, ident, "Tirar seta", mudar)


def sem_dobras(doc, ident: str) -> cd.DiferencaDocumento:
    def mudar(d) -> None:
        if len(d.pontos) < 2 or not sm.dobras(d):
            raise cd.ComandoRecusado("esta linha de chamada não tem dobras")
        d.pontos = [*d.pontos[:sm.setas(d)], d.pontos[-1]]
    return _com_a_chamada(doc, ident, "Endireitar linha", mudar)


def chamada_perto(doc, p: Ponto, raio: float) -> str:
    """O id da tag ou da solda com linha mais perto do ponto."""
    melhor, mm = ("", math.inf), doc.escala / 1000.0
    for o in doc.editaveis():
        achada = chamada_de(doc, o.id) if o.conjunto.startswith(cm.MARCA) or o.anotacao is not None and o.anotacao.tipo in ("Marca", "Solda") else None
        if achada is None or len(achada[0].anotacao.pontos) < 2:
            continue
        for q in sm.partes(achada[0].anotacao, mm).linhas:
            d = min((_ao_trecho(p, a, b)[0] for a, b in zip(q, q[1:])), default=math.inf)
            if d < melhor[1]:
                melhor = (o.id, d)
    if melhor[1] > max(raio, 3.0 * mm):
        raise cd.ComandoRecusado("clique numa tag ou num símbolo de solda com linha de chamada")
    return melhor[0]


class AdicionarSeta(_EditarCota):
    """Outra seta para a mesma tag ou o mesmo símbolo de solda."""
    nome = PREFIXO + "Adicionar seta"
    pedidos = ("Tag ou símbolo de solda", "Ponta da seta nova")

    def com_selecao(self, doc, selecionados):
        self.ident = next((i for i in selecionados if (c := chamada_de(doc, i)) is not None and len(c[0].anotacao.pontos) > 1), "")
        return None

    def objetos_da_previa(self, doc, cursor):
        if not self.ident:
            return []
        try:
            dif = self._planejar(doc, _ponto(cursor))
        except cd.ComandoRecusado:
            return []
        return [e.depois for e in dif.alterados] + [e.objeto for e in dif.criados]

    def clicar(self, doc, selecionados, ponto):
        if not self.ident:
            self.ident = chamada_perto(doc, _ponto(ponto), self.raio_face)
            return None
        return super().clicar(doc, selecionados, ponto)

    def _planejar(self, doc, ponto):
        return com_a_seta(doc, self.ident, ponto)


FERRAMENTAS.update({c.nome: c for c in (
    CotaHorizontal, CotaVertical, CotaOrtogonal, CotaLivre, CotaParalela, CotaPerpendicular, CotaAcumulada, CotaAngular, CotaCurva, CotaRaio, CotaDiametro,
    AdicionarPonto, RemoverPonto, MoverLinhaDeCota, CombinarCotas, Solda, SoldaRapida, FileteDosDoisLados, FileteNoContorno, SoldaDeMeioV,
    SoldaEmV, CordaoDeSolda, FileteEmCorte, AdicionarSeta, MarcaDaPeca, EspessuraDaPeca, DimensaoDaPeca, MarcaEDimensao, NotaAssociativa, MarcaDeFuros, Texto, TextoComLinha, Nivel, Revisao,
    CriarCorte, CorteDeSecao, CriarVista, MoverVista, MarcaDeCorte, MarcaDeDetalhe, VistaDeDetalhe, Aparar, Prolongar, QuebrarLinha, DividirLinha, CopiaParalela, ArredondarCanto)})
