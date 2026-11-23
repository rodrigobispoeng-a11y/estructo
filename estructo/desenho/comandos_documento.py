"""Comandos genéricos sobre o documento de desenho (P.1d, ADR-0007). Sem Qt.

Mesmo desenho dos comandos do modelo (`estructo.modelo.comandos`, PLANEJAMENTO 10.1): cada comando é um planejador que
não mexe no documento e devolve uma `DiferencaDocumento` (criados, alterados, apagados), que `aplicar` executa e
`reverter` desfaz. O `HistoricoDocumento` guarda as pilhas de desfazer e refazer e recusa o que deixaria o documento
inválido (`documento.validar`), voltando ao estado anterior.

Só objetos editáveis (nível visível e não travado) entram nos comandos; os outros recusam o comando inteiro, para o
usuário não mexer sem ver no que está escondido ou travado.

Transformações das primitivas (pontos em m):
- mover: p' = p + d;
- rodar de φ em volta de c: p' = c + R(φ)(p − c); o arco soma φ ao início;
- espelhar pela reta a→b de ângulo θ: p' = Ref(p); o ângulo α de um ponto do arco vai para 2θ − α, então o arco
  [ini, ini + s] vira [2θ − ini − s, 2θ − ini], que se guarda com o mesmo sentido (varredura s, início 2θ − ini − s);
- escalar de f em volta de c: p' = c + f(p − c) e raio' = f·raio (homotetia);
- estender (stretch, como o da planta): os vértices dentro da caixa andam d; círculo e arco andam inteiros quando o
  centro está na caixa.

As anotações (`DesenhoPlanta`) usam as mesmas transformações do modelo (`_transladar`, `_girar_objeto`,
`_espelhar_objeto`, `_escalar_desenho`), para o texto ficar legível no espelho (D-46) e a cota linear trocar de
orientação como na planta. Cota amarrada a elemento (âncora) não existe num documento solto: é recusada (D-135).
"""
from __future__ import annotations

import copy
import dataclasses
import math
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva

DOIS_PI = 2 * math.pi
FATOR_ESCALA_MINIMO = 1e-3      # o mesmo piso do Escalar da planta (estructo.modelo.comandos)


class ComandoRecusado(ValueError):
    pass


@dataclass(frozen=True)
class EntradaDocumento:
    """Um objeto na diferença. Em criados e apagados, `objeto` é o próprio objeto e `indice` a posição na lista; em
    alterados, `antes` e `depois` são cópias independentes."""
    id: str
    indice: int = -1
    objeto: Any = field(default=None, compare=False, repr=False)
    antes: Any = field(default=None, compare=False, repr=False)
    depois: Any = field(default=None, compare=False, repr=False)


@dataclass(frozen=True)
class DiferencaDocumento:
    descricao: str = ""
    documento_id: str = ""
    criados: tuple[EntradaDocumento, ...] = ()
    alterados: tuple[EntradaDocumento, ...] = ()
    apagados: tuple[EntradaDocumento, ...] = ()
    # P.2b2: campos do próprio documento, (campo, antes, depois), com cópias independentes: "niveis" e "nome"
    propriedades: tuple = field(default=(), compare=False)

    @property
    def vazia(self) -> bool:
        # propriedade com antes igual ao depois (definir o que já estava) não conta como mudança
        return not (self.criados or self.alterados or self.apagados
                    or any(antes != depois for _c, antes, depois in self.propriedades))

    def inversa(self) -> DiferencaDocumento:
        return DiferencaDocumento(f"Desfazer {self.descricao}".strip(), self.documento_id, criados=self.apagados,
                                  alterados=tuple(EntradaDocumento(e.id, antes=e.depois, depois=e.antes)
                                                  for e in self.alterados),
                                  apagados=self.criados,
                                  propriedades=tuple((c, depois, antes) for c, antes, depois in self.propriedades))


# --- aplicar ----------------------------------------------------------------------------------------------------------
def _indice(doc: dd.DocumentoDesenho, ident: str) -> int:
    k = next((k for k, o in enumerate(doc.objetos) if o.id == ident), None)
    if k is None:
        raise ComandoRecusado(f"objeto {ident} não existe no desenho")
    return k


def aplicar(doc: dd.DocumentoDesenho, dif: DiferencaDocumento) -> None:
    """Apaga (do maior índice para o menor), altera e cria (do menor para o maior): os índices guardados valem na ida
    e na volta. O objeto alterado é trocado pela cópia `depois` (a lista nunca guarda a cópia da diferença)."""
    if dif.documento_id and dif.documento_id != doc.id:
        raise ComandoRecusado("a ação é de outro desenho")
    for e in sorted(dif.apagados, key=lambda x: x.indice, reverse=True):
        del doc.objetos[_indice(doc, e.id)]
    for e in dif.alterados:
        doc.objetos[_indice(doc, e.id)] = copy.deepcopy(e.depois)
    for e in sorted(dif.criados, key=lambda x: x.indice):
        k = e.indice if 0 <= e.indice <= len(doc.objetos) else len(doc.objetos)
        doc.objetos.insert(k, copy.deepcopy(e.objeto))      # a lista nunca guarda o objeto da diferença
    for campo, _antes, depois in dif.propriedades:
        if campo not in CAMPOS_DOCUMENTO:
            raise ComandoRecusado(f"campo {campo} do desenho não se muda por comando")
        setattr(doc, campo, copy.deepcopy(depois))


CAMPOS_DOCUMENTO = ("niveis", "nome", "escala", "aplicacao", "multiplicador")     # escala e aplicação: P.6a3a; multiplicador: P.6g3


def reverter(doc: dd.DocumentoDesenho, dif: DiferencaDocumento) -> None:
    aplicar(doc, dif.inversa())


# --- seleção ----------------------------------------------------------------------------------------------------------
def _escolhidos(doc: dd.DocumentoDesenho, ids: Iterable[str]) -> list[tuple[int, dd.ObjetoDesenho]]:
    """(índice, objeto) dos IDs, sem repetir, na ordem do documento. Recusa ID inexistente, seleção vazia e objeto em
    nível escondido ou travado."""
    pedidos = list(dict.fromkeys(ids))
    if not pedidos:
        raise ComandoRecusado("nada selecionado")
    livres = {o.id for o in doc.editaveis()}
    for ident in pedidos:
        _indice(doc, ident)
        if ident not in livres:
            raise ComandoRecusado(f"objeto {ident} está num nível escondido ou travado")
    sel = set(pedidos)
    return [(k, o) for k, o in enumerate(doc.objetos) if o.id in sel]


def _sem_ancoras(obj: dd.ObjetoDesenho) -> None:
    if obj.anotacao is not None and any(getattr(obj.anotacao, "ancoras", ())):
        raise ComandoRecusado("cota amarrada a elemento não existe num desenho solto (D-135)")


def _alterar(doc, descricao: str, escolhidos, transformar) -> DiferencaDocumento:
    alterados = []
    for _, obj in escolhidos:
        _sem_ancoras(obj)
        depois = copy.deepcopy(obj)
        transformar(depois)
        if depois != obj:
            alterados.append(EntradaDocumento(obj.id, antes=copy.deepcopy(obj), depois=depois))
    return DiferencaDocumento(f"{descricao} {len(alterados)} objeto(s)", doc.id, alterados=tuple(alterados))


# --- transformações das primitivas ---------------------------------------------------------------------------------
def _ang(a: float) -> float:
    a = a % DOIS_PI
    return 0.0 if abs(a) < 1e-12 or abs(a - DOIS_PI) < 1e-12 else a


def _limpo(v: float) -> float:
    return 0.0 if abs(v) < 1e-12 else v + 0.0


def _no_ponto(p: Primitiva, f) -> None:
    p.pontos = [tuple(_limpo(c) for c in f(q)) for q in p.pontos]


def _rotacao(centro, angulo: float):
    cx, cy = float(centro[0]), float(centro[1])
    c, s = math.cos(angulo), math.sin(angulo)
    return lambda q: (cx + c * (q[0] - cx) - s * (q[1] - cy), cy + s * (q[0] - cx) + c * (q[1] - cy))


def _reflexao(a, b):
    ax, ay = float(a[0]), float(a[1])
    th = math.atan2(b[1] - ay, b[0] - ax)
    c2, s2 = math.cos(2 * th), math.sin(2 * th)
    return (lambda q: (ax + c2 * (q[0] - ax) + s2 * (q[1] - ay), ay + s2 * (q[0] - ax) - c2 * (q[1] - ay))), th


def _eixo_m(f) -> float:
    from estructo.desenho import barra as br
    from estructo.desenho import ferro_desenho as fd
    return br.comprimento(fd.barra_real(f), "eixo")            # P.3i: na medida real (ampliação da vista)


def _conferir_declarado(antes, depois) -> None:
    """P.6c5c: o C declarado pela aplicação (`Ferro.comprimento_cm`, P.6c4) só vale para o eixo que ela desenhou. Eixo
    editado à mão com outro comprimento (grip, estender, escalar, editar), outra bitola ou outro pino: o declarado sai
    (None) e vale o C da convenção do desenho. Mover, girar, espelhar e copiar não mudam o comprimento: ele fica."""
    if depois.comprimento_cm is None:
        return
    outra_barra = (antes.bitola, antes.pino) != (depois.bitola, depois.pino)
    if getattr(depois, "esquematico", False):
        # P.3i (D-390): o croqui esquemático não tem a forma real; o C é sempre o da aplicação. Mexer no desenho fica;
        # outra bitola ou outro pino mudariam o C real, que só a aplicação refaz
        if outra_barra:
            raise ComandoRecusado("croqui esquemático: a bitola e o pino mudam nos dados da aplicação")
        return
    if outra_barra or abs(_eixo_m(antes) - _eixo_m(depois)) > 1e-6:
        depois.comprimento_cm = None


def _transformar(obj: dd.ObjetoDesenho, primitiva, anotacao, ponto=None) -> None:
    """Aplica a transformação ao conteúdo do objeto. O ferro (P.3d1) anda ponto a ponto por `ponto(q) → q` (eixo e
    pontas da faixa) e é recusado se deixar de ser uma barra válida. A tabela de ferros (P.3g2) leva só a origem: girar,
    espelhar ou escalar mudam onde ela fica, e ela continua de pé e no tamanho do texto."""
    if obj.tabela is not None:
        if ponto is None:
            raise ComandoRecusado("esta ação não vale para a tabela de ferros")
        obj.tabela.origem = tuple(_limpo(c) for c in ponto(obj.tabela.origem))
        return
    if obj.ferro is not None:
        if ponto is None:
            raise ComandoRecusado("esta ação não vale para ferros")
        from estructo.desenho import ferro_desenho as fd
        antes = copy.deepcopy(obj.ferro)
        fd.transformar(obj.ferro, lambda q: tuple(_limpo(c) for c in ponto(q)))
        _conferir_declarado(antes, obj.ferro)
        erros = fd.validar_ferro(obj.ferro)
        if erros:
            raise ComandoRecusado("; ".join(erros))
    elif obj.primitiva is not None:
        primitiva(obj.primitiva)
    else:
        anotacao(obj.anotacao)


# --- planejadores ---------------------------------------------------------------------------------------------------
def criar(doc: dd.DocumentoDesenho, objetos: Iterable[dd.ObjetoDesenho]) -> DiferencaDocumento:
    """Objetos novos no fim da lista (por cima no desenho), no nível de cada um. O nível tem de existir e estar livre."""
    objetos = list(objetos)
    if not objetos:
        raise ComandoRecusado("nada para criar")
    livres = {n.numero for n in doc.niveis if n.visivel and not n.travado}
    usados = {o.id for o in doc.objetos}
    for o in objetos:
        if o.nivel not in livres:
            raise ComandoRecusado(f"o nível {o.nivel} não existe, está escondido ou travado")
        if o.id in usados:
            raise ComandoRecusado(f"identificador repetido ({o.id})")
        usados.add(o.id)
    n = len(doc.objetos)
    return DiferencaDocumento(f"Criar {len(objetos)} objeto(s)", doc.id,
                              criados=tuple(EntradaDocumento(o.id, n + i, o) for i, o in enumerate(objetos)))


def apagar(doc: dd.DocumentoDesenho, ids: Iterable[str]) -> DiferencaDocumento:
    esc = _escolhidos(doc, ids)
    return DiferencaDocumento(f"Apagar {len(esc)} objeto(s)", doc.id,
                              apagados=tuple(EntradaDocumento(o.id, k, o) for k, o in esc))


def mover(doc: dd.DocumentoDesenho, ids: Iterable[str], dx: float, dy: float) -> DiferencaDocumento:
    from estructo.modelo.comandos import _transladar
    dx, dy = float(dx), float(dy)
    return _alterar(doc, "Mover", _escolhidos(doc, ids), lambda o: _transformar(
        o, lambda p: _no_ponto(p, lambda q: (q[0] + dx, q[1] + dy)), lambda a: _transladar(a, dx, dy),
        lambda q: (q[0] + dx, q[1] + dy)))


def copiar(doc: dd.DocumentoDesenho, ids: Iterable[str], dx: float, dy: float,
           descricao: str = "Copiar") -> DiferencaDocumento:
    """Cópias deslocadas de (dx, dy), com IDs novos (o do objeto e o da anotação), no fim da lista e no nível do
    original."""
    from estructo.modelo.comandos import _transladar
    esc = _escolhidos(doc, ids)
    criados = []
    for i, (_, obj) in enumerate(esc):
        _sem_ancoras(obj)
        novo = copy.deepcopy(obj)
        novo.id = dd._novo_id()
        if novo.ferro is not None or novo.tabela is not None:
            _transformar(novo, None, None, lambda q: (q[0] + float(dx), q[1] + float(dy)))
        elif novo.anotacao is not None:
            novo.anotacao.id = dd._novo_id()
            _transladar(novo.anotacao, float(dx), float(dy))
        else:
            _no_ponto(novo.primitiva, lambda q: (q[0] + float(dx), q[1] + float(dy)))
        criados.append(EntradaDocumento(novo.id, len(doc.objetos) + i, novo))
    return DiferencaDocumento(f"{descricao} {len(criados)} objeto(s)", doc.id, criados=tuple(criados))


def rodar(doc: dd.DocumentoDesenho, ids: Iterable[str], centro, angulo: float) -> DiferencaDocumento:
    """Rodar de `angulo` (rad, anti-horário) em volta do centro."""
    from estructo.modelo.comandos import _girar_objeto
    angulo = float(angulo)
    giro = _rotacao(centro, angulo)

    def prim(p: Primitiva) -> None:
        _no_ponto(p, giro)
        if p.tipo == "Arco":
            p.inicio = _ang(p.inicio + angulo)
    return _alterar(doc, "Rodar", _escolhidos(doc, ids),
                    lambda o: _transformar(o, prim, lambda a: _girar_objeto(a, centro, angulo), giro))


def _espelhar_prim(p: Primitiva, a, b) -> None:
    ref, th = _reflexao(a, b)
    _no_ponto(p, ref)
    if p.tipo == "Arco":
        p.inicio = _ang(2 * th - p.inicio - p.varredura)


def espelhar(doc: dd.DocumentoDesenho, ids: Iterable[str], a, b,
             apagar_originais: bool = False) -> DiferencaDocumento:
    """Espelhar pela reta a→b. Sem apagar os originais: cópias espelhadas (IDs novos); apagando: os próprios objetos
    vão para o outro lado."""
    from estructo.modelo.comandos import _espelhar_objeto
    if math.dist(a, b) <= 1e-9:
        raise ComandoRecusado("o eixo de simetria precisa de dois pontos diferentes")

    def transformar(o: dd.ObjetoDesenho) -> None:
        _transformar(o, lambda p: _espelhar_prim(p, a, b), lambda an: _espelhar_objeto(an, a, b), _reflexao(a, b)[0])
    if apagar_originais:
        return _alterar(doc, "Espelhar", _escolhidos(doc, ids), transformar)
    dif = copiar(doc, ids, 0.0, 0.0, "Espelhar")
    for e in dif.criados:
        transformar(e.objeto)
    return dif


def escalar(doc: dd.DocumentoDesenho, ids: Iterable[str], centro, fator: float) -> DiferencaDocumento:
    """Homotetia de razão `fator` em volta do centro. Anotações como o Escalar da planta (J.13): textos e símbolos
    mudam de altura junto; a cota mede a geometria nova."""
    from estructo.modelo.comandos import _escalar_desenho
    if not (isinstance(fator, (int, float)) and not isinstance(fator, bool) and math.isfinite(fator)
            and fator >= FATOR_ESCALA_MINIMO):
        raise ComandoRecusado(f"o fator de escala deve ser positivo (pelo menos {FATOR_ESCALA_MINIMO:g})")
    f = float(fator)
    cx, cy = float(centro[0]), float(centro[1])

    def prim(p: Primitiva) -> None:
        _no_ponto(p, lambda q: (cx + f * (q[0] - cx), cy + f * (q[1] - cy)))
        p.raio = p.raio * f
    return _alterar(doc, "Escalar", _escolhidos(doc, ids),
                    lambda o: _transformar(o, prim, lambda a: _escalar_desenho(None, "", a, (cx, cy), f),
                                           lambda q: (cx + f * (q[0] - cx), cy + f * (q[1] - cy))))


def estender(doc: dd.DocumentoDesenho, ids: Iterable[str], caixa, dx: float, dy: float) -> DiferencaDocumento:
    """Estender (stretch): nos objetos da seleção, os vértices dentro da caixa (xmin, ymin, xmax, ymax) andam (dx, dy);
    círculo e arco andam inteiros se o centro está na caixa. Recusa linha que ficaria sem comprimento."""
    x0, x1 = sorted((float(caixa[0]), float(caixa[2])))
    y0, y1 = sorted((float(caixa[1]), float(caixa[3])))
    dx, dy = float(dx), float(dy)

    def anda(q):
        return (q[0] + dx, q[1] + dy) if x0 - 1e-9 <= q[0] <= x1 + 1e-9 and y0 - 1e-9 <= q[1] <= y1 + 1e-9 else q

    def prim(p: Primitiva) -> None:
        _no_ponto(p, anda)
        if p.tipo in ("Linha", "Polilinha") and any(math.dist(a, b) <= 1e-9 for a, b in zip(p.pontos, p.pontos[1:])):
            raise ComandoRecusado(f"{p.tipo}: um trecho ficaria sem comprimento")

    def anot(a) -> None:
        a.pontos = [anda(q) for q in a.pontos]
    return _alterar(doc, "Estender", _escolhidos(doc, ids), lambda o: _transformar(o, prim, anot, anda))


def _mover_vertice_so(doc: dd.DocumentoDesenho, ident: str, indice: int, ponto, alinhado: bool = False) -> DiferencaDocumento:
    """Grip de vértice: o ponto `indice` do objeto vai para `ponto`. No círculo e no arco o único ponto é o centro.
    `alinhado` (o editor de armaduras, 22/11/2026): o ferro estica ou encurta na própria direção
    (`ferro_desenho.mover_grip_alinhado`)."""
    (_, obj), = _escolhidos(doc, [ident])
    _sem_ancoras(obj)
    if obj.tabela is not None:                 # P.3g2: um grip só, a origem
        if indice != 0 or isinstance(indice, bool):
            raise ComandoRecusado(f"o objeto não tem o vértice {indice}")
        depois = copy.deepcopy(obj)
        depois.tabela.origem = (float(ponto[0]), float(ponto[1]))
        if depois == obj:
            return DiferencaDocumento("Mover vértice", doc.id)
        return DiferencaDocumento("Mover vértice", doc.id,
                                  alterados=(EntradaDocumento(ident, antes=copy.deepcopy(obj), depois=depois),))
    if obj.ferro is not None:                  # P.3d4: grips do ferro (gancho inteiro, pontas da faixa)
        from estructo.desenho import ferro_desenho as fdz
        if not (isinstance(indice, int) and not isinstance(indice, bool)
                and 0 <= indice < len(fdz.pontos_do_grip(obj.ferro))):
            raise ComandoRecusado(f"o objeto não tem o vértice {indice}")
        depois = copy.deepcopy(obj)
        (fdz.mover_grip_alinhado if alinhado else fdz.mover_grip)(depois.ferro, indice, ponto)
        _conferir_declarado(obj.ferro, depois.ferro)
        erros = fdz.validar_ferro(depois.ferro)
        if erros:
            raise ComandoRecusado("; ".join(erros))
        if depois == obj:
            return DiferencaDocumento("Mover vértice", doc.id)
        _chamada_propria_no_meio(obj.ferro, depois.ferro)
        return DiferencaDocumento("Mover vértice", doc.id,
                                  alterados=(EntradaDocumento(ident, antes=copy.deepcopy(obj), depois=depois),
                                             *_textos_do_ferro(doc, obj, depois)))
    pontos = (obj.primitiva or obj.anotacao).pontos
    if not (isinstance(indice, int) and not isinstance(indice, bool) and 0 <= indice < len(pontos)):
        raise ComandoRecusado(f"o objeto não tem o vértice {indice}")
    depois = copy.deepcopy(obj)
    alvo = depois.primitiva or depois.anotacao
    alvo.pontos = list(alvo.pontos)
    alvo.pontos[indice] = (float(ponto[0]), float(ponto[1]))
    if depois.primitiva is not None and depois.primitiva.tipo in ("Linha", "Polilinha") and any(
            math.dist(a, b) <= 1e-9 for a, b in zip(alvo.pontos, alvo.pontos[1:])):
        raise ComandoRecusado("um trecho ficaria sem comprimento")
    if depois == obj:
        return DiferencaDocumento("Mover vértice", doc.id)
    return DiferencaDocumento("Mover vértice", doc.id,
                              alterados=(EntradaDocumento(ident, antes=copy.deepcopy(obj), depois=depois),))


# --- a chamada acompanha o ferro esticado (pedido do Eng. Rodrigo, 23/11/2026) -------------------------------------
# «Ao aumentar ou diminuir o comprimento de um ferro, o texto com a descrição se mantém sempre centralizado.» Vale para
# a chamada que o ferro desenha (`meio_chamada`, `meio_reta`, `chamada`: a mesma fração do trecho reto mais longo) e
# para os textos soltos do detalhe calculado (viga: chamada e valor do trecho reto escritos à parte), que andam com o
# meio do trecho quando estavam centrados nele.
CENTRO_TEXTO_MM = 1.5          # mm de papel: o texto estava centrado no meio do trecho
PERTO_TEXTO_MM = 25.0          # mm de papel: até onde, na perpendicular, o texto é do ferro
ESPACO_PALAVRAS_MM = 5.0       # mm de papel: palavras seguidas na mesma base são uma linha só


def _trecho_mais_longo(pts) -> int:
    comp = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    return max(range(len(comp)), key=lambda k: (comp[k], -abs(k - (len(comp) - 1) / 2)))


def _mapa_do_trecho(antes, depois):
    """(função que leva um ponto do trecho reto mais longo de antes ao de depois pela mesma fração, meio de antes, meio
    de depois, direção unitária); None se os trechos não são paralelos ou se o ferro não tem trecho."""
    pa = [tuple(map(float, q)) for q in antes.pontos]
    pd_ = [tuple(map(float, q)) for q in depois.pontos]
    if len(pa) < 2 or len(pa) != len(pd_):
        return None
    i = _trecho_mais_longo(pa)
    a0, a1, b0, b1 = pa[i], pa[i + 1], pd_[i], pd_[i + 1]
    la, lb = math.dist(a0, a1), math.dist(b0, b1)
    if la < 1e-9 or lb < 1e-9:
        return None
    u = ((a1[0] - a0[0]) / la, (a1[1] - a0[1]) / la)
    v = ((b1[0] - b0[0]) / lb, (b1[1] - b0[1]) / lb)
    if abs(u[0] * v[1] - u[1] * v[0]) > 1e-6 or u[0] * v[0] + u[1] * v[1] < 0:
        return None

    def levar(p):
        t = ((p[0] - a0[0]) * u[0] + (p[1] - a0[1]) * u[1]) / la
        n = (p[0] - a0[0]) * -u[1] + (p[1] - a0[1]) * u[0]
        return (b0[0] + v[0] * t * lb - v[1] * n, b0[1] + v[1] * t * lb + v[0] * n)
    meio_a = ((a0[0] + a1[0]) / 2, (a0[1] + a1[1]) / 2)
    meio_b = ((b0[0] + b1[0]) / 2, (b0[1] + b1[1]) / 2)
    return levar, meio_a, meio_b, u


def _chamada_propria_no_meio(antes, depois) -> None:
    """Os pontos de chamada do próprio ferro vão para a mesma fração do trecho reto mais longo (centrado continua
    centrado)."""
    m = _mapa_do_trecho(antes, depois)
    if m is None:
        return
    levar = m[0]
    for campo in ("meio_chamada", "meio_reta", "chamada"):
        p = getattr(antes, campo, None)
        if p is not None and getattr(depois, campo, None) == p:
            q = levar((float(p[0]), float(p[1])))
            setattr(depois, campo, [q[0], q[1]])


def _textos_do_ferro(doc, antes_obj, depois_obj) -> list:
    """As linhas de texto soltas centradas no meio do trecho reto mais longo do ferro (e mais perto dele que de outro
    ferro centrado ali) andam com o meio: [EntradaDocumento]. Uma linha é o texto inteiro ou as palavras seguidas na
    mesma base (o detalhe de viga escreve a chamada palavra por palavra, como o modelo do escritório)."""
    from estructo.desenho.fonte_romans import largura_do_texto
    m = _mapa_do_trecho(antes_obj.ferro, depois_obj.ferro)
    if m is None:
        return []
    _levar, meio_a, meio_b, u = m
    dx, dy = meio_b[0] - meio_a[0], meio_b[1] - meio_a[1]
    if abs(dx) + abs(dy) < 1e-9:
        return []
    mm = float(doc.escala) / 1000.0
    ang = math.atan2(u[1], u[0])

    def coords(p, meio, uu):
        return ((p[0] - meio[0]) * uu[0] + (p[1] - meio[1]) * uu[1],
                (p[0] - meio[0]) * -uu[1] + (p[1] - meio[1]) * uu[0])
    textos = []                                          # (objeto, início, fim ao longo, base na perpendicular)
    for o in doc.objetos:
        an = o.anotacao
        if an is None or an.tipo != "Texto" or not an.pontos or not an.texto:
            continue
        if abs(math.sin(an.angulo - ang)) > 1e-6:
            continue
        w = largura_do_texto(an.texto, float(an.altura_texto)) * mm * (1 if math.cos(an.angulo - ang) > 0 else -1)
        t0, nb = coords(tuple(map(float, an.pontos[0])), meio_a, u)
        textos.append((o, min(t0, t0 + w), max(t0, t0 + w), nb))
    linhas: list[list] = []
    for item in sorted(textos, key=lambda x: (round(x[3], 6), x[1])):
        ult = linhas[-1][-1] if linhas else None
        if ult is not None and abs(ult[3] - item[3]) < 1e-6 and item[1] - ult[2] <= ESPACO_PALAVRAS_MM * mm:
            linhas[-1].append(item)
        else:
            linhas.append([item])
    outros = []
    for o in doc.objetos:
        if o.ferro is None or o.id == antes_obj.id or len(o.ferro.pontos) < 2:
            continue
        pts = [tuple(map(float, q)) for q in o.ferro.pontos]
        i = _trecho_mais_longo(pts)
        a, b = pts[i], pts[i + 1]
        if math.dist(a, b) > 1e-9:
            outros.append(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
    saida = []
    for linha in linhas:
        centro_t = (min(x[1] for x in linha) + max(x[2] for x in linha)) / 2
        base = linha[0][3]
        if abs(centro_t) > CENTRO_TEXTO_MM * mm or abs(base) > PERTO_TEXTO_MM * mm:
            continue
        c = (meio_a[0] + u[0] * centro_t - u[1] * base, meio_a[1] + u[1] * centro_t + u[0] * base)
        if any(abs(coords(c, mo, u)[0]) <= CENTRO_TEXTO_MM * mm and abs(coords(c, mo, u)[1]) < abs(base)
               for mo in outros):
            continue                                     # a linha é de outro ferro centrado ali, mais perto
        for o, *_ in linha:
            depois = copy.deepcopy(o)
            depois.anotacao.pontos = [(float(x) + dx, float(y) + dy) for x, y in o.anotacao.pontos]
            saida.append(EntradaDocumento(o.id, antes=copy.deepcopy(o), depois=depois))
    return saida


def _editar_ferro_so(doc: dd.DocumentoDesenho, ident: str, **campos) -> DiferencaDocumento:
    """Troca propriedades de um ferro (bitola, aço, marca, quantidade, faixa, pino, uso, pontos...). Recusa campo que
    o ferro não tem e ferro que deixaria de ser válido. Sem mudança, diferença vazia."""
    from estructo.desenho import ferro_desenho as fd
    (_, obj), = _escolhidos(doc, [ident])
    if obj.ferro is None:
        raise ComandoRecusado("o objeto não é um ferro")
    estranhos = set(campos) - set(fd.CAMPOS)
    if estranhos:
        raise ComandoRecusado(f"o ferro não tem {', '.join(sorted(estranhos))}")
    for k in ("ganchos_no_eixo", "pontas_gancho"):
        if k in campos and campos[k] != getattr(obj.ferro, k):
            raise ComandoRecusado(f"{k} é definido pela ferramenta que desenhou o ferro")
    if obj.ferro.ganchos_no_eixo and any(k in campos and campos[k] != getattr(obj.ferro, k)
                                         for k in ("pontos", "fechada")):
        raise ComandoRecusado(f"N{obj.ferro.marca}: o eixo com ganchos muda pelos grips (o gancho anda inteiro)")
    trocados = [k for k in fd.CAMPOS_DOS_GANCHOS if k in campos and campos[k] != getattr(obj.ferro, k)]
    if obj.ferro.ganchos_no_eixo and trocados:
        raise ComandoRecusado(f"N{obj.ferro.marca}: os ganchos foram desenhados para a bitola, o aço e o pino atuais; "
                              f"para trocar {', '.join(trocados)}, apague e desenhe o ferro de novo")
    depois = copy.deepcopy(obj)
    for k, v in campos.items():
        setattr(depois.ferro, k, copy.deepcopy(v))
    try:
        depois.ferro.pontos = [tuple(p) for p in depois.ferro.pontos]
    except TypeError:
        raise ComandoRecusado("pontos do ferro devem ser uma lista de (x, y)") from None
    if "comprimento_cm" not in campos:               # P.6c5c: quem passa o C de propósito decide
        try:
            _conferir_declarado(obj.ferro, depois.ferro)
        except ComandoRecusado:
            raise
        except (TypeError, ValueError, IndexError):
            pass                                     # ferro inválido: a validação abaixo recusa com a mensagem certa
    erros = fd.validar_ferro(depois.ferro)
    if erros:
        raise ComandoRecusado("; ".join(erros))
    if depois == obj:
        return DiferencaDocumento("Editar ferro", doc.id)
    return DiferencaDocumento(f"Editar ferro N{depois.ferro.marca}", doc.id,
                              alterados=(EntradaDocumento(ident, antes=copy.deepcopy(obj), depois=depois),))


def linha_em_ferro(doc: dd.DocumentoDesenho, ids: Iterable[str], bitola: float = 10.0, aco: str = "50A",
                   uso: str | None = None, quantidade: int = 1, pino: float | None = None) -> DiferencaDocumento:
    """P.3e: cada linha ou polilinha selecionada vira um ferro genérico com o mesmo eixo, no mesmo lugar da lista, com
    o mesmo id e nível (a polilinha fechada vira ferro fechado, sem ganchos). Marcas seguintes à maior do documento,
    na ordem do documento. `uso` None: a polilinha fechada é estribo e o resto longitudinal. Recusa círculo, arco,
    anotação, ferro e eixo que não seja barra."""
    from estructo.desenho import ferro_desenho as fdz
    esc = _escolhidos(doc, ids)
    marca = max((o.ferro.marca for o in doc.objetos if o.ferro is not None), default=0)
    alterados = []
    for _, obj in esc:
        p = obj.primitiva
        if p is None or p.tipo not in ("Linha", "Polilinha"):
            raise ComandoRecusado("só linha e polilinha viram ferro")
        marca += 1
        fechada = bool(p.fechada and p.tipo == "Polilinha")
        ferro = fdz.Ferro(pontos=[tuple(q) for q in p.pontos], bitola=bitola, aco=aco,
                          uso=uso or ("estribo" if fechada else "longitudinal"), fechada=fechada, pino=pino, marca=marca,
                          quantidade=quantidade)
        erros = fdz.validar_ferro(ferro)
        if erros:
            raise ComandoRecusado("; ".join(erros))
        depois = dd.ObjetoDesenho(obj.nivel, ferro=ferro, id=obj.id)
        alterados.append(EntradaDocumento(obj.id, antes=copy.deepcopy(obj), depois=depois))
    return DiferencaDocumento(f"Linha em ferro: {len(alterados)} ferro(s)", doc.id, alterados=tuple(alterados))


@dataclass(frozen=True)
class Renumeracao:
    id: str
    atual: int
    nova: int


def _dobras_com_sinal(pts, fechada: bool) -> list[float]:
    """Deflexão em cada vértice dobrado, com sinal (+ anti-horário, − horário), em graus."""
    n = len(pts)
    saida = []
    for k in (range(n) if fechada else range(1, n - 1)):
        a, p, c = pts[k - 1], pts[k], pts[(k + 1) % n]
        u = (p[0] - a[0], p[1] - a[1])
        v = (c[0] - p[0], c[1] - p[1])
        saida.append(math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])))
    return saida


def _sem_colineares(pts, fechada: bool) -> list:
    """Tira os vértices sem dobra (a mesma barra desenhada com um ponto a mais no meio é o mesmo ferro)."""
    mudou = True
    while mudou and len(pts) > (3 if fechada else 2):
        mudou = False
        n = len(pts)
        for k in (range(n) if fechada else range(1, n - 1)):
            a, p, c = pts[k - 1], pts[k], pts[(k + 1) % n]
            u = (p[0] - a[0], p[1] - a[1])
            v = (c[0] - p[0], c[1] - p[1])
            if abs(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])) < 1e-9:
                del pts[k]
                mudou = True
                break
    return pts


def _medida(v: float) -> float:
    return round(round(v, 6), 1)          # limpa o ruído de ponto flutuante antes de arredondar a 0,1


def _chave_do_ferro(f) -> tuple:
    """O que faz dois ferros serem a mesma posição (P.3f, D-144): aço, bitola, uso, fechado, comprimento em cm (D-139)
    e a forma: trechos em cm e dobras em graus COM o sentido de giro (U e Z têm os mesmos trechos e dobras em módulo e
    são ferros diferentes). O espelhado (todos os sinais trocados), o percorrido ao contrário (ordem invertida e sinais
    trocados) e, no fechado, o que começa em outro vértice são o mesmo ferro: vale a menor das variantes."""
    from estructo.desenho import barra as br
    from estructo.desenho import ferro_desenho as fdz
    b = fdz.barra_real(f)                                       # P.3i: forma na medida real (ampliação da vista)
    pts = _sem_colineares(list(b.pontos), b.fechada)
    trechos = [_medida(math.dist(p, q) * 100) for p, q in br._trechos(pts, b.fechada)]
    dobras = [_medida(d) for d in _dobras_com_sinal(pts, b.fechada)]
    if b.fechada:          # dobras[k] é a do vértice k, entre o trecho k−1 e o k
        n = len(trechos)
        rt = list(reversed(trechos))
        rd = [-d for d in reversed(dobras[1:] + dobras[:1])]
        bases = [(trechos[k:] + trechos[:k], dobras[k:] + dobras[:k]) for k in range(n)]
        bases += [(rt[k:] + rt[:k], rd[k:] + rd[:k]) for k in range(n)]
    else:
        bases = [(trechos, dobras), (list(reversed(trechos)), [-d for d in reversed(dobras)])]
    variantes = []
    for t, d in bases:
        variantes.append((tuple(t), tuple(d)))
        variantes.append((tuple(t), tuple(-x + 0.0 for x in d)))      # espelho
    forma = min(variantes)
    c = fdz.comprimento_cm(f)
    return (f.aco, round(f.bitola, 3), f.uso, bool(f.fechada), c, forma)


def proposta_renumeracao(doc: dd.DocumentoDesenho) -> list[Renumeracao]:
    """A prévia da renumeração: ferros iguais (`_chave_do_ferro`) com a mesma marca, 1, 2, 3... na ordem em que cada
    posição aparece primeiro no documento."""
    marcas: dict = {}
    saida = []
    for o in doc.objetos:
        if o.ferro is None:
            continue
        chave = _chave_do_ferro(o.ferro)
        if chave not in marcas:
            marcas[chave] = len(marcas) + 1
        saida.append(Renumeracao(o.id, o.ferro.marca, marcas[chave]))
    return saida


def renumerar_ferros(doc: dd.DocumentoDesenho, ids: Iterable[str] | None = None) -> DiferencaDocumento:
    """Aplica a proposta (todos, ou só os `ids` escolhidos na prévia), num passo só de desfazer. Sem ferro no
    documento é recusa; tudo já numerado dá diferença vazia."""
    prop = proposta_renumeracao(doc)
    if not prop:
        raise ComandoRecusado("não há ferros para renumerar")
    escolhidos = None if ids is None else set(ids)
    alterados = []
    por_id = {o.id: o for o in doc.objetos}
    if escolhidos is not None:            # só parte: a marca de cada um não pode cair em ferro diferente
        final = {p.id: (p.nova if p.id in escolhidos else p.atual) for p in prop}
        novas = {p.nova for p in prop if p.id in escolhidos and p.nova != p.atual}
        dono: dict = {}
        for p in prop:
            if final[p.id] not in novas:     # conflito que já existia não é desta escolha
                continue
            chave = _chave_do_ferro(por_id[p.id].ferro)
            if dono.setdefault(final[p.id], chave) != chave:
                raise ComandoRecusado(f"com essa escolha a marca N{final[p.id]} ficaria em ferros diferentes; "
                                      "marque também os outros")
    for p in prop:
        if p.atual == p.nova or (escolhidos is not None and p.id not in escolhidos):
            continue
        obj = por_id[p.id]
        depois = copy.deepcopy(obj)
        depois.ferro.marca = p.nova
        alterados.append(EntradaDocumento(p.id, antes=copy.deepcopy(obj), depois=depois))
    return DiferencaDocumento(f"Renumerar {len(alterados)} ferro(s)", doc.id, alterados=tuple(alterados))


def trocar_nivel(doc: dd.DocumentoDesenho, ids: Iterable[str], nivel: int) -> DiferencaDocumento:
    destino = doc.nivel(nivel)
    if destino is None or not destino.visivel or destino.travado:
        raise ComandoRecusado(f"o nível {nivel} não existe, está escondido ou travado")

    def trocar(o: dd.ObjetoDesenho) -> None:
        o.nivel = nivel
    return _alterar(doc, f"Levar ao nível {nivel}:", _escolhidos(doc, ids), trocar)


# --- níveis e nome (P.2b2) ------------------------------------------------------------------------------------------
def _niveis(doc: dd.DocumentoDesenho, descricao: str, mudar) -> DiferencaDocumento:
    antes = copy.deepcopy(doc.niveis)
    depois = copy.deepcopy(doc.niveis)
    mudar(depois)
    return DiferencaDocumento(descricao, doc.id, propriedades=(("niveis", antes, depois),))


def _existente(doc: dd.DocumentoDesenho, numero: int) -> dd.NivelDesenho:
    n = doc.nivel(numero)
    if n is None:
        raise ComandoRecusado(f"o nível {numero} não existe")
    return n


def _nome_ok(nome) -> str:
    if not isinstance(nome, str) or not nome.strip():
        raise ComandoRecusado("o nome não pode ficar vazio")
    return nome.strip()


def criar_nivel(doc: dd.DocumentoDesenho, nome: str, numero: int | None = None) -> DiferencaDocumento:
    """Nível novo no fim da lista; sem número, o maior que existe mais 1."""
    nome = _nome_ok(nome)
    if numero is None:
        numero = max((n.numero for n in doc.niveis), default=0) + 1
    if not (isinstance(numero, int) and not isinstance(numero, bool) and dd.NIVEL_MIN <= numero <= dd.NIVEL_MAX):
        raise ComandoRecusado(f"o número do nível vai de {dd.NIVEL_MIN} a {dd.NIVEL_MAX} ({numero})")
    if doc.nivel(numero) is not None:
        raise ComandoRecusado(f"o nível {numero} já existe")
    return _niveis(doc, f"Criar o nível {numero}", lambda ns: ns.append(dd.NivelDesenho(numero, nome)))


def renomear_nivel(doc: dd.DocumentoDesenho, numero: int, nome: str) -> DiferencaDocumento:
    nome = _nome_ok(nome)
    _existente(doc, numero)

    def mudar(ns):
        next(n for n in ns if n.numero == numero).nome = nome
    return _niveis(doc, f"Renomear o nível {numero}", mudar)


def definir_nivel(doc: dd.DocumentoDesenho, numero: int, visivel: bool | None = None,
                  travado: bool | None = None) -> DiferencaDocumento:
    """Liga ou esconde, trava ou destrava (None = não muda)."""
    _existente(doc, numero)

    def mudar(ns):
        n = next(n for n in ns if n.numero == numero)
        if visivel is not None:
            n.visivel = bool(visivel)
        if travado is not None:
            n.travado = bool(travado)
    return _niveis(doc, f"Nível {numero}", mudar)


def apagar_nivel(doc: dd.DocumentoDesenho, numero: int) -> DiferencaDocumento:
    """Só o nível vazio, e nunca o último (hipótese conservadora: não apaga nem move objetos junto)."""
    _existente(doc, numero)
    if len(doc.niveis) == 1:
        raise ComandoRecusado("o desenho precisa de ao menos um nível: o último não se apaga")
    usados = sum(1 for o in doc.objetos if o.nivel == numero)
    if usados:
        raise ComandoRecusado(f"o nível {numero} tem {usados} objeto(s): leve-os a outro nível antes")
    return _niveis(doc, f"Apagar o nível {numero}", lambda ns: ns.remove(next(n for n in ns if n.numero == numero)))


def renomear_documento(doc: dd.DocumentoDesenho, nome: str) -> DiferencaDocumento:
    nome = _nome_ok(nome)
    return DiferencaDocumento("Renomear o desenho", doc.id, propriedades=(("nome", doc.nome, nome),))


# --- histórico ------------------------------------------------------------------------------------------------------
class HistoricoDocumento:
    """Executa diferenças no documento com validação e volta, e guarda as pilhas de desfazer e refazer (Ctrl+Z e
    Ctrl+Y do editor). Um histórico por documento."""

    def __init__(self, doc: dd.DocumentoDesenho) -> None:
        self.doc = doc
        self.desfazer_pilha: list[DiferencaDocumento] = []
        self.refazer_pilha: list[DiferencaDocumento] = []

    def _aplicar_validando(self, dif: DiferencaDocumento) -> None:
        """Aplica; se a aplicação falha no meio ou o documento fica inválido, volta à lista de antes."""
        objetos = list(self.doc.objetos)
        campos = {c: getattr(self.doc, c) for c, _a, _d in dif.propriedades if hasattr(self.doc, c)}
        try:
            aplicar(self.doc, dif)
            # só os objetos que a ação criou ou alterou (os outros não mudaram); o documento inteiro se confere ao
            # gravar (`para_dict`). P.1e3: com 16 mil traços a validação completa levava ~40 ms por edição. Mudou o
            # documento (níveis, P.2b2): confere todos os objetos
            ids = None if dif.propriedades else [e.id for e in (*dif.criados, *dif.alterados)]
            erros = dd.validar(self.doc, objetos=ids)
            if erros:
                raise ComandoRecusado("; ".join(erros))
        except BaseException:
            self.doc.objetos[:] = objetos
            for c, v in campos.items():
                setattr(self.doc, c, v)
            raise

    def executar(self, dif: DiferencaDocumento) -> bool:
        """Aplica e empilha; diferença vazia não entra na pilha (devolve False). Limpa o refazer."""
        if dif.vazia:
            return False
        self._aplicar_validando(dif)
        self.desfazer_pilha.append(dif)
        self.refazer_pilha.clear()
        return True

    @property
    def pode_desfazer(self) -> bool:
        return bool(self.desfazer_pilha)

    @property
    def pode_refazer(self) -> bool:
        return bool(self.refazer_pilha)

    def desfazer(self) -> DiferencaDocumento | None:
        if not self.desfazer_pilha:
            return None
        dif = self.desfazer_pilha[-1]
        self._aplicar_validando(dif.inversa())          # recusado: a ação fica na pilha
        self.refazer_pilha.append(self.desfazer_pilha.pop())
        return dif

    def refazer(self) -> DiferencaDocumento | None:
        if not self.refazer_pilha:
            return None
        dif = self.refazer_pilha[-1]
        self._aplicar_validando(dif)
        self.desfazer_pilha.append(self.refazer_pilha.pop())
        return dif


# os campos a mais do ferro de laje na mesma janela do ferro (pedido do Eng. Rodrigo, 22/11/2026)
CAMPOS_LAJE = ("grupos", "nervura", "dobra_suspensao", "faixa_desenhada", "cotar_ponta", "comprimento_variavel",
               "alternancia", "texto_adicional")


def _editar_forma_ferro_so(doc: dd.DocumentoDesenho, ident: str, bitola: float | None = None, aco: str | None = None,
                       medidas: dict | None = None, dobras: list | None = None, deslocar=None,
                       **campos) -> DiferencaDocumento:
    """Janela «Editar ferro» do duplo clique (pedido do Eng. Rodrigo, 22/11/2026): outra bitola ou aço (o gancho no eixo
    se refaz pela norma e as medidas externas ficam, `forma_ferro.com_barra`), a medida dos trechos ({índice: cm},
    `forma_ferro.com_medidas`), dobras novas pelas pontas ([(ponta, ângulo, cm)], `forma_ferro.com_dobras`, aplicadas
    antes da bitola e das medidas, que contam os trechos já com elas), `deslocar` = (dx, dy) em m do documento depois
    das medidas (a cota da passagem pelo piso do pilar, 22/11/2026, prende a outra ponta) e os outros campos do
    `editar_ferro` (marca, quantidade, faixa, pino). Um comando só, com desfazer."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho import forma_ferro as ff
    (_, obj), = _escolhidos(doc, [ident])
    if obj.ferro is None:
        raise ComandoRecusado("o objeto não é um ferro")
    estranhos = set(campos) - {"marca", "quantidade", "faixa", "pino", *CAMPOS_LAJE}
    if estranhos:
        raise ComandoRecusado(f"a janela do ferro não troca {', '.join(sorted(estranhos))}")
    try:
        base = ff.com_dobras(obj.ferro, dobras) if dobras else obj.ferro
        novo = ff.com_barra(base, bitola, aco, campos.pop("pino") if "pino" in campos else ...)
        if medidas:
            novo = ff.com_medidas(novo, {int(k): float(v) for k, v in medidas.items()})
        if deslocar is not None and (deslocar[0] or deslocar[1]):
            dx, dy = float(deslocar[0]), float(deslocar[1])
            novo.pontos = [(x + dx, y + dy) for x, y in novo.pontos]
    except ValueError as erro:
        raise ComandoRecusado(str(erro)) from erro
    for k, v in campos.items():
        setattr(novo, k, copy.deepcopy(v))
    erros = fd.validar_ferro(novo)
    if erros:
        raise ComandoRecusado("; ".join(erros))
    depois = copy.deepcopy(obj)
    depois.ferro = novo
    if depois == obj:
        return DiferencaDocumento("Editar ferro", doc.id)
    return DiferencaDocumento(f"Editar ferro N{novo.marca}", doc.id,
                              alterados=(EntradaDocumento(ident, antes=copy.deepcopy(obj), depois=depois),))


# --- ferro e a vista dele na elevação, vinculados (pedido do Eng. Rodrigo, 22/11/2026) -------------------------------
CAMPOS_DO_VINCULO = ("bitola", "aco", "pino", "uso", "fechada", "marca", "quantidade", "tipo", "ganchos_no_eixo",
                     "pontas_gancho", "comprimento_cm", "ampliacao")


def _parceiro(doc: dd.DocumentoDesenho, obj: dd.ObjetoDesenho):
    """O ferro vinculado a `obj` (a cópia cotada da vista, ou a vista da cópia); None se não há."""
    f = obj.ferro
    if f is None:
        return None
    if f.vinculo:
        return next((o for o in doc.objetos if o.id == f.vinculo and o.ferro is not None), None)
    return next((o for o in doc.objetos if o.ferro is not None and o.ferro.vinculo == obj.id), None)


def _com_vinculo(doc: dd.DocumentoDesenho, dif: DiferencaDocumento) -> DiferencaDocumento:
    """Acrescenta à diferença o ferro vinculado de cada ferro alterado: a mesma forma, deslocada como estava, e os
    mesmos dados da barra (um passo só de desfazer)."""
    extras = []
    mexidos = {e.id for e in dif.alterados}
    for e in dif.alterados:
        antes, depois = e.antes, e.depois
        if antes is None or depois is None or antes.ferro is None or depois.ferro is None:
            continue
        par = _parceiro(doc, antes)
        if par is None or par.id in mexidos:
            continue
        dx = par.ferro.pontos[0][0] - antes.ferro.pontos[0][0]
        dy = par.ferro.pontos[0][1] - antes.ferro.pontos[0][1]
        novo = copy.deepcopy(par)
        for campo in CAMPOS_DO_VINCULO:
            setattr(novo.ferro, campo, copy.deepcopy(getattr(depois.ferro, campo)))
        novo.ferro.pontos = [(x + dx, y + dy) for x, y in depois.ferro.pontos]
        if novo != par:
            extras.append(EntradaDocumento(par.id, antes=copy.deepcopy(par), depois=novo))
            mexidos.add(par.id)
    if not extras:
        return dif
    return dataclasses.replace(dif, alterados=tuple(dif.alterados) + tuple(extras))


def mover_vertice(doc, *args, **kwargs) -> DiferencaDocumento:
    """`_mover_vertice_so` e o ferro vinculado junto (`_com_vinculo`)."""
    return _com_vinculo(doc, _mover_vertice_so(doc, *args, **kwargs))


mover_vertice.__doc__ = (_mover_vertice_so.__doc__ or "") + "\n\n    O ferro vinculado (vista na elevação ou cópia cotada) acompanha."


def editar_ferro(doc, *args, **kwargs) -> DiferencaDocumento:
    """`_editar_ferro_so` e o ferro vinculado junto (`_com_vinculo`)."""
    return _com_vinculo(doc, _editar_ferro_so(doc, *args, **kwargs))


editar_ferro.__doc__ = (_editar_ferro_so.__doc__ or "") + "\n\n    O ferro vinculado (vista na elevação ou cópia cotada) acompanha."


def editar_forma_ferro(doc, *args, **kwargs) -> DiferencaDocumento:
    """`_editar_forma_ferro_so` e o ferro vinculado junto (`_com_vinculo`)."""
    return _com_vinculo(doc, _editar_forma_ferro_so(doc, *args, **kwargs))


editar_forma_ferro.__doc__ = (_editar_forma_ferro_so.__doc__ or "") + "\n\n    O ferro vinculado (vista na elevação ou cópia cotada) acompanha."
