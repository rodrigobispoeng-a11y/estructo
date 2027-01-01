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
import re
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from typing import Any

from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.geometria.basicas import distancia_ao_trecho as _dist_ao_trecho
from estructo.geometria.basicas import ponto_no_poligono as _dentro
from estructo.geometria.basicas import trecho_mais_longo as _trecho_mais_longo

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
    par = set(partes_da_tarja(doc, [o.id for _k, o in esc]))
    esc += [(k, o) for k, o in enumerate(doc.objetos) if o.id in par and all(o.id != e.id for _j, e in esc)]
    esc.sort(key=lambda t: t[0])
    return DiferencaDocumento(f"Apagar {len(esc)} objeto(s)", doc.id,
                              apagados=tuple(EntradaDocumento(o.id, k, o) for k, o in esc))


# --- as tarjas «IGUALADO» e «IMPOSSÍVEL DIMENSIONAR» (pedido do Eng. Rodrigo, 07/12/2026) ---------------------------
# «no editor de armaduras, permita selecionar e apagar a tarja»: a faixa e o texto dela saem juntos.
def niveis_de_tarja() -> tuple[int, ...]:
    from estructo.desenho.tarja_igualado import (N_TARJA, N_TARJA_IMPOSSIVEL, N_TARJA_NAO_DETALHADA,
                                                 N_TARJA_SECAO, N_TARJA_SEM_CABOS)
    return (N_TARJA, N_TARJA_IMPOSSIVEL, N_TARJA_NAO_DETALHADA, N_TARJA_SEM_CABOS, N_TARJA_SECAO)


def _meio_do_texto(o: dd.ObjetoDesenho, escala: float):
    from estructo.desenho.fonte_romans import largura_do_texto
    an = o.anotacao
    mm = float(escala) / 1000.0
    x0, y0 = map(float, an.pontos[0])
    w = largura_do_texto(an.texto or "", float(an.altura_texto)) * mm
    h = float(an.altura_texto) * mm
    c, sn = math.cos(an.angulo), math.sin(an.angulo)
    return (x0 + c * w / 2 - sn * h / 2, y0 + sn * w / 2 + c * h / 2)


def partes_da_tarja(doc: dd.DocumentoDesenho, ids: Iterable[str]) -> list[str]:
    """Os IDs que saem junto com os escolhidos numa tarja: a faixa leva o texto que está dentro dela e o texto leva a
    faixa que o contém (a planta de lajes pode ter várias tarjas no mesmo nível)."""
    niveis = niveis_de_tarja()
    pedidos = set(ids)
    tarjas = [o for o in doc.objetos if o.nivel in niveis]
    faixas = [o for o in tarjas if o.primitiva is not None and o.primitiva.pontos]
    textos = [o for o in tarjas if o.anotacao is not None and o.anotacao.tipo == "Texto" and o.anotacao.pontos]
    meio = {t.id: _meio_do_texto(t, doc.escala) for t in textos}
    saida = set()
    for f in faixas:
        poligono = [tuple(map(float, p)) for p in f.primitiva.pontos]
        de_dentro = [t for t in textos if t.nivel == f.nivel and _dentro(meio[t.id], poligono)]
        if f.id in pedidos or any(t.id in pedidos for t in de_dentro):
            saida |= {f.id, *(t.id for t in de_dentro)}
    return [o.id for o in doc.objetos if o.id in saida]


# --- o ferro como conjunto (pedido do Eng. Rodrigo, 23/11/2026) ------------------------------------------------------
SEPARADOR_CONJUNTO = "|"


def chaves_do_conjunto(o: dd.ObjetoDesenho) -> frozenset:
    """As posições («N1», ...) a que o objeto pertence; vazio = objeto solto."""
    return frozenset(k for k in (o.conjunto or "").split(SEPARADOR_CONJUNTO) if k)


def chave_conjunto(*chaves) -> str:
    """O texto do campo `conjunto` com as chaves dadas (sem repetir, em ordem)."""
    return SEPARADOR_CONJUNTO.join(dict.fromkeys(str(k) for k in chaves if k))


_MARCA_NO_TEXTO = re.compile(r"(?:(?<![A-Za-z0-9])|(?<=\dX))N(\d+)(?![0-9])")


def _planta_de_laje(doc) -> bool:
    """Planta de armação de laje: a das lajes e a do fundo da piscina, detalhado como laje (PS.5d, 28/11/2026)."""
    a = doc.aplicacao or {}
    return a.get("tipo") == "laje" or a.get("formato") == "laje"


def chaves_efetivas(doc: dd.DocumentoDesenho, o: dd.ObjetoDesenho, gerados=None) -> frozenset:
    """As posições do objeto: as gravadas em `conjunto` ou, no objeto que o gerador desenhou sem gravá-las (sapata,
    bloco, pilar, laje, muro, escada e documentos antigos), as deduzidas: o ferro pela marca e o texto de armação pelas
    marcas «N<k>» escritas nele («2x26 N2 C/15», «4 N2»). O objeto que o usuário criou ou copiou e não tem conjunto
    fica solto (um ferro novo com a mesma marca não leva o gerado junto)."""
    ch = chaves_do_conjunto(o)
    if ch:
        return ch
    if gerados is None:
        gerados = set((doc.aplicacao or {}).get("objetos") or ())
    if o.id not in gerados or _planta_de_laje(doc):
        return frozenset()                   # laje: cada faixa é um ferro com a chamada e a faixa nele (N1 em 6 painéis)
    if o.ferro is not None:
        return frozenset({f"N{int(o.ferro.marca)}"}) if o.ferro.marca else frozenset()
    an = o.anotacao
    if an is not None and an.tipo == "Texto" and an.texto and not e_titulo(doc, o):
        return frozenset(f"N{int(m)}" for m in _MARCA_NO_TEXTO.findall(an.texto))
    return frozenset()


PREFIXO_COTA_PONTA = "cota_ponta:"        # + id do ferro: a cota da ponta do ferro de laje (D-516)


def membros_do_conjunto(doc: dd.DocumentoDesenho, ids: Iterable[str], _com_estribos: bool = True) -> list[str]:
    """Os IDs que saem junto com os escolhidos: o ferro é um conjunto (desenho na elevação, croqui, barras no corte,
    texto e faixa; pedido do Eng. Rodrigo, 23/11/2026). Entram, na ordem do documento:
    - os próprios escolhidos;
    - o ferro vinculado de cada ferro (a vista na elevação e a cópia cotada, `Ferro.vinculo`);
    - todo objeto cujas posições estão TODAS entre as dos escolhidos (a chamada de uma camada do corte com N1 e N4 só
      sai junto quando as duas posições saem; um passo só, sem encadear), contando como saída a posição que já não tem
      objeto só dela no documento.
    Os membros entram mesmo em nível travado ou escondido: são partes do mesmo ferro."""
    pedidos = set(dict.fromkeys(ids))
    por_id = {o.id: o for o in doc.objetos}
    gerados = set((doc.aplicacao or {}).get("objetos") or ())
    cache = {o.id: chaves_efetivas(doc, o, gerados) for o in doc.objetos}

    def chaves_do_conjunto(o):            # noqa: F811 (as gravadas ou as deduzidas, só aqui dentro)
        return cache[o.id]

    def com_vinculo(conj: set) -> set:
        saida = set(conj)
        for k in conj:
            o = por_id.get(k)
            if o is not None and o.ferro is not None:
                par = _parceiro(doc, o)
                if par is not None:
                    saida.add(par.id)
        return saida
    escolhidos = com_vinculo(pedidos)
    chaves = set().union(*(chaves_do_conjunto(por_id[k]) for k in escolhidos if k in por_id)) if escolhidos else set()
    membros = set(escolhidos)
    if chaves:
        membros |= {o.id for o in doc.objetos if (ch := chaves_do_conjunto(o)) and ch <= chaves}
        # a posição que já não tem nada só dela (o N3 apagado antes) não segura a chamada comum: ela sai com o N4
        vivas = {k for o in doc.objetos if o.id not in membros and len(ch := chaves_do_conjunto(o)) == 1 for k in ch}
        membros |= {o.id for o in doc.objetos
                    if (ch := chaves_do_conjunto(o)) & chaves and all(k in chaves or k not in vivas for k in ch)}
    membros = com_vinculo(membros)
    membros = _sem_os_outros_ferros(doc, membros, com_vinculo(escolhidos), lambda o: cache[o.id], com_vinculo)
    membros |= _resto_sem_conjunto(doc, membros, cache)
    membros |= _simbolos_do_lance_sem_conjunto(doc, membros, escolhidos, cache)
    if _com_estribos:
        sem_barras = _estribos_sem_longitudinal(doc, membros)
        if sem_barras:
            return membros_do_conjunto(doc, list(pedidos | membros | sem_barras), _com_estribos=False)
    # a cota da ponta do ferro de laje (D-516, 24/11/2026) é do ferro: sai com ele
    membros |= {o.id for o in doc.objetos if o.anotacao is not None
                and str(getattr(o.anotacao, "nome", "")).startswith(PREFIXO_COTA_PONTA)
                and o.anotacao.nome[len(PREFIXO_COTA_PONTA):] in membros}
    return [o.id for o in doc.objetos if o.id in membros]


LONGITUDINAL_MINIMA = 0.5      # fração da faixa de estribos coberta por barra longitudinal para a faixa ficar


def _estribos_sem_longitudinal(doc, membros: set) -> set:
    """Pilar: as faixas de estribos e de grampos (com o croqui deles) do lance que fica sem armadura longitudinal
    quando as barras dele saem; não há estribo nem grampo sem barra longitudinal (pedido do Eng. Rodrigo,
    26/11/2026). A faixa sai quando alguma barra que sai passa por ela e as barras que ficam cobrem menos que
    `LONGITUDINAL_MINIMA` da altura dela (a espera do arranque, que entra só um pouco no lance, não a segura)."""
    if getattr(doc, "tipo", "") != "armadura_pilar":
        return set()
    from estructo.desenho import pecas_do_ferro as pf

    def longitudinal(o) -> bool:
        f = o.ferro
        return (f is not None and not f.faixa and not f.fechada and f.tipo not in ("estribo", "grampo")
                and f.uso != "estribo" and len(f.pontos) >= 2)
    longs = [o for o in doc.objetos if longitudinal(o)]
    saem = [o.ferro for o in longs if o.id in membros]
    if not saem:
        return set()
    ficam = [o.ferro for o in longs if o.id not in membros]

    def alturas(f) -> tuple[float, float]:
        ys = [float(q[1]) for q in f.pontos]
        return min(ys), max(ys)
    saida = set()
    for o in doc.objetos:
        if o.id in membros or not pf.e_faixa_de_estribos(o.ferro):
            continue
        y0, y1 = sorted((float(o.ferro.faixa[0][1]), float(o.ferro.faixa[1][1])))
        if y1 - y0 < 1e-9 or not any(a < y1 and b > y0 for a, b in map(alturas, saem)):
            continue
        trechos = sorted((max(a, y0), min(b, y1)) for a, b in map(alturas, ficam) if a < y1 and b > y0)
        coberto, fim = 0.0, y0
        for a, b in trechos:
            if b > fim:
                coberto += b - max(a, fim)
                fim = b
        if coberto < LONGITUDINAL_MINIMA * (y1 - y0):
            saida.add(o.id)
    return saida


N_BARRA_CORTE_PILAR = 224       # `pilar_detalhe.N_BARRA_CORTE`: as barras na seção e os símbolos ○ ● ⌀ ◇


def _simbolos_do_lance_sem_conjunto(doc, membros: set, escolhidos: set, cache) -> set:
    """Pilar gravado antes dos conjuntos (23/11/2026): a barra longitudinal apagada leva as barras da seção e os
    símbolos (nível 224, sem conjunto) do lance dela, os que ficam na altura dela e não na de outra barra longitudinal
    (pedido do Eng. Rodrigo, 24/11/2026: «apagar um ferro ainda está mantendo a indicação na seção»)."""
    if getattr(doc, "tipo", "") != "armadura_pilar":
        return set()
    por_id = {o.id: o for o in doc.objetos}
    saem = [por_id[k].ferro for k in escolhidos if k in por_id and por_id[k].ferro is not None
            and not por_id[k].ferro.faixa and not por_id[k].ferro.fechada and not chaves_do_conjunto(por_id[k])]
    if not saem:
        return set()
    outros = [o.ferro for o in doc.objetos if o.ferro is not None and o.id not in membros and not o.ferro.faixa
              and not o.ferro.fechada and o.ferro.tipo != "estribo" and len(o.ferro.pontos) >= 2]
    saida = set()
    for o in doc.objetos:
        if o.id in membros or o.nivel != N_BARRA_CORTE_PILAR or cache[o.id] or o.primitiva is None:
            continue
        d = min(_dist_vertical(o, f) for f in saem)
        if d < min((_dist_vertical(o, f) for f in outros), default=math.inf):
            saida.add(o.id)
    return saida


# A mesma posição em mais de um ferro desenhado (pedido do Eng. Rodrigo, 24/11/2026: «quando apago um ferro, outros
# ferros estão sendo afetados»: o N2 de cada lado da viga, os trechos da faixa de estribos): a posição continua com o
# ferro que fica. Sai o ferro escolhido e, das peças da posição (chamada, valores, cota da ponta), só as que estão perto
# dele (até PECAS_DO_FERRO_MM de papel) e mais perto dele que dos ferros que ficam; o corte e o croqui ficam.
PECAS_DO_FERRO_MM = 25.0


def _dist_ao_ferro(o: dd.ObjetoDesenho, f) -> float:
    """Menor distância (m) dos pontos do objeto ao eixo e à linha da faixa do ferro `f`."""
    pts = list((o.primitiva or o.anotacao).pontos) if (o.primitiva or o.anotacao) is not None else []
    if not pts:
        return math.inf
    eixo = [tuple(map(float, q)) for q in f.pontos]
    trechos = (list(zip(eixo, eixo[1:])) or [(eixo[0], eixo[0])]) if eixo else []
    if f.faixa is not None:
        trechos.append((tuple(map(float, f.faixa[0])), tuple(map(float, f.faixa[1]))))
    return min((_dist_ao_trecho(tuple(map(float, p)), a, b) for p in pts for a, b in trechos), default=math.inf)


def _sem_os_outros_ferros(doc, membros: set, escolhidos: set, chaves, com_vinculo) -> set:
    por_id = {o.id: o for o in doc.objetos}
    ferros = [k for k in membros if por_id[k].ferro is not None]
    alvo = [por_id[k] for k in escolhidos if k in por_id]
    ficam = set()
    for chave in set().union(*(chaves(por_id[k]) for k in ferros)) if ferros else ():
        da_chave = [k for k in ferros if chave in chaves(por_id[k]) and not por_id[k].ferro.so_relacao]
        relacao = [k for k in ferros if chave in chaves(por_id[k]) and por_id[k].ferro.so_relacao]
        saem_k = [k for k in da_chave if k in escolhidos]
        if not saem_k:
            # escolhido um texto ou o corte: com um ferro só na posição, sai tudo; com vários, o mais perto dele
            if len(da_chave) <= 1:
                continue
            saem_k = [min(da_chave, key=lambda k: min((_dist_ao_ferro(o, por_id[k].ferro) for o in alvo),
                                                      default=math.inf))]
        saem_k = com_vinculo(set(saem_k))
        resto = {k for k in da_chave if k not in saem_k}
        ficam |= resto | (set(relacao) if resto else set())     # o ferro só da relação fica com a posição viva
        escolhidos = set(escolhidos) | saem_k
    if not ficam:
        return membros
    ficam = com_vinculo(ficam) - escolhidos
    partilhadas = set().union(*(chaves(por_id[k]) for k in ficam))
    saem = [por_id[k].ferro for k in escolhidos if k in por_id and por_id[k].ferro is not None]
    outros = [por_id[k].ferro for k in ficam]
    limite = PECAS_DO_FERRO_MM * float(doc.escala) / 1000.0
    pilar = getattr(doc, "tipo", "") == "armadura_pilar"
    saida = set()
    for k in membros - ficam:
        o = por_id[k]
        if k in escolhidos or o.ferro is not None or not chaves(o) & partilhadas:
            saida.add(k)
            continue
        if pilar:
            # no pilar a posição se repete nos lances (o N5 do térreo e o do primeiro): a peça (a barra na seção, o
            # símbolo e a legenda dela, o ● do nível) é do lance do ferro apagado quando fica na altura dele e não na
            # de outro (pedido do Eng. Rodrigo, 24/11/2026: «se os ferros de um lance não existem, na seção
            # transversal também não deveria existir»)
            d_sai = min((_dist_vertical(o, f) for f in saem), default=math.inf)
            if d_sai < min((_dist_vertical(o, f) for f in outros), default=math.inf):
                saida.add(k)
            continue
        d_sai = min((_dist_ao_ferro(o, f) for f in saem), default=math.inf)
        # a barra em corte (o círculo) do ferro apagado sai mesmo longe do croqui, se é dele o croqui mais perto
        # (pedido do Eng. Rodrigo, 24/11/2026: «apagar o croqui de um ferro deve apagar a indicação do ferro em corte
        # do elemento», em viga, pilar, sapata, bloco...)
        corte = o.primitiva is not None and o.primitiva.tipo == "Círculo"
        if (d_sai <= limite or corte) and d_sai < min((_dist_ao_ferro(o, f) for f in outros), default=math.inf):
            saida.add(k)
    return saida


def _dist_vertical(o: dd.ObjetoDesenho, f) -> float:
    """Distância (m) na vertical do meio do objeto ao trecho de alturas do ferro (0 dentro dele)."""
    pts = list((o.primitiva or o.anotacao).pontos) if (o.primitiva or o.anotacao) is not None else []
    if not pts or not f.pontos:
        return math.inf
    ys = [float(q[1]) for q in pts]
    y = (min(ys) + max(ys)) / 2
    y0, y1 = min(float(q[1]) for q in f.pontos), max(float(q[1]) for q in f.pontos)
    return max(y0 - y, y - y1, 0.0)


# Documento gravado sem o conjunto (antes de 24/11/2026; pedido do Eng. Rodrigo: «apagar um grampo ou estribo não apaga
# o restante das informações»): a posição só se deduz pela palavra «N3»; o resto da chamada (as palavras da mesma linha
# e as linhas empilhadas, «1x36», «ø 5», «C/8 C=31») sai com ela, e os valores dos trechos do croqui (número puro) até
# VALOR_DO_CROQUI_MM do ferro que sai, quando ele é o ferro mais perto.
VALOR_DO_CROQUI_MM = 5.0


def _resto_sem_conjunto(doc, membros: set, cache) -> set:
    por_id = {o.id: o for o in doc.objetos}
    soltos = {o.id for o in doc.objetos if not o.conjunto}
    extra = set()
    for k in [k for k in membros if k in soltos and por_id[k].anotacao is not None]:
        for j in bloco_do_texto(doc, k):
            if j in soltos and j not in membros and (not cache[j] or cache[j] <= cache[k]):
                extra.add(j)
    saem = [por_id[k] for k in membros if por_id[k].ferro is not None and k in soltos]
    if saem:
        limite = VALOR_DO_CROQUI_MM * float(doc.escala) / 1000.0
        ferros = [o for o in doc.objetos if o.ferro is not None]
        for o in doc.objetos:
            an = o.anotacao
            if (o.id in membros or o.id not in soltos or cache[o.id] or an is None or an.tipo != "Texto"
                    or not an.pontos or not (an.texto or "").strip().isdigit()):
                continue
            d_sai = min(_dist_ao_ferro(o, f.ferro) for f in saem)
            if d_sai <= limite and d_sai <= min(_dist_ao_ferro(o, f.ferro) for f in ferros):
                extra.add(o.id)
    return extra


ESTILOS_TAG = ("ferro", "tag")   # `ferramentas_ferro.ESTILO_TAG_FERRO` e `elementos.ESTILO_CHAMADA_TAG`


def _e_tag(o: dd.ObjetoDesenho) -> bool:
    an = o.anotacao
    return o.ferro is None and an is not None and an.tipo == "Chamada" and getattr(an, "estilo", "") in ESTILOS_TAG


def apagar_conjunto(doc: dd.DocumentoDesenho, ids: Iterable[str]) -> DiferencaDocumento:
    """Delete do editor: os escolhidos (editáveis, como no `apagar`) e o resto do conjunto de cada ferro
    (`membros_do_conjunto`), num passo só de desfazer."""
    esc = _escolhidos(doc, ids)
    # Pedido do Eng. Rodrigo (17/12/2026 8h39 Cuiabá): «ao selecionar a tag e apagar, somente a tag deve ser apagada».
    # A tag («Tag do ferro», «Tag inteligente») entra no conjunto do ferro só para sair junto quando o FERRO sai; a tag
    # escolhida sozinha não puxa o ferro.
    tags = {o.id for _k, o in esc if _e_tag(o)}
    resto = [o.id for _k, o in esc if o.id not in tags]
    todos = (set(membros_do_conjunto(doc, resto)) if resto else set()) | tags
    todos |= set(partes_da_tarja(doc, todos))
    saem = [(k, o) for k, o in enumerate(doc.objetos) if o.id in todos]
    descricao = f"Apagar {len(saem)} objeto(s)"
    if len(saem) > len(esc):
        marcas = sorted(set().union(*(chaves_efetivas(doc, o) for _k, o in saem)))
        if marcas:
            descricao = f"Apagar {', '.join(marcas)} ({len(saem)} objetos)"
    return DiferencaDocumento(descricao, doc.id, apagados=tuple(EntradaDocumento(o.id, k, o) for k, o in saem))


def _mapa_compacto(doc: dd.DocumentoDesenho) -> dict[int, int]:
    """As marcas que mudam para fechar os buracos da numeração (1, 2, 3... na ordem das marcas que restam)."""
    marcas = sorted({int(o.ferro.marca) for o in doc.objetos if o.ferro is not None and o.ferro.marca})
    return {m: k for k, m in enumerate(marcas, start=1) if m != k}


def _trocar_chave(chave: str, mapa: dict[int, int]) -> str:
    base, _, resto = chave.partition("~")
    m = re.fullmatch(r"N(\d+)", base)
    if not m or int(m.group(1)) not in mapa:
        return chave
    return f"N{mapa[int(m.group(1))]}" + (f"~{resto}" if resto else "")


def com_marcas_compactas(doc: dd.DocumentoDesenho, dif: DiferencaDocumento) -> DiferencaDocumento:
    """A diferença `dif` e, no mesmo passo de desfazer, a renumeração que fecha os buracos que ela deixa, como o
    editor do TQS V26 faz ao apagar ou juntar ferros (N3 vira N2 na árvore, no texto e no corte; levantamento de
    28/11/2026, editor-vigas-tqs-v26/NOTAS.md). Mudam a marca do ferro, o «N<k>» dos textos de armação e as chaves
    do conjunto."""
    depois_doc = copy.deepcopy(doc)
    aplicar(depois_doc, dif)
    mapa = _mapa_compacto(depois_doc)
    if not mapa:
        return dif
    gerados = set((doc.aplicacao or {}).get("objetos") or ()) if isinstance(doc.aplicacao, dict) else set()
    trocados: dict[str, dd.ObjetoDesenho] = {}
    for o in depois_doc.objetos:
        chaves = chaves_efetivas(depois_doc, o, gerados)
        olds = {int(k.partition("~")[0][1:]) for k in chaves if re.fullmatch(r"N\d+", k.partition("~")[0])}
        if not (olds & set(mapa)) and not (o.ferro is not None and o.ferro.marca in mapa):
            continue
        novo = copy.deepcopy(o)
        if novo.ferro is not None and novo.ferro.marca in mapa:
            novo.ferro.marca = mapa[novo.ferro.marca]
        if novo.anotacao is not None and novo.anotacao.texto:
            novo.anotacao.texto = _MARCA_NO_TEXTO.sub(
                lambda m: f"N{mapa.get(int(m.group(1)), int(m.group(1)))}", novo.anotacao.texto)
        if novo.conjunto:
            novo.conjunto = chave_conjunto(*(_trocar_chave(k, mapa) for k in novo.conjunto.split(SEPARADOR_CONJUNTO)))
        if novo != o:
            trocados[o.id] = novo
    if not trocados:
        return dif
    criados = tuple(replace(e, objeto=trocados.pop(e.id)) if e.id in trocados else e for e in dif.criados)
    alterados = [replace(e, depois=trocados.pop(e.id)) if e.id in trocados else e for e in dif.alterados]
    originais = {o.id: o for o in doc.objetos}
    alterados += [EntradaDocumento(k, antes=copy.deepcopy(originais[k]), depois=v) for k, v in trocados.items()
                  if k in originais]
    return replace(dif, criados=criados, alterados=tuple(alterados),
                   descricao=dif.descricao + " e renumerar")


def apagar_e_renumerar(doc: dd.DocumentoDesenho, ids: Iterable[str]) -> DiferencaDocumento:
    """Delete do editor de armaduras: `apagar_conjunto` e a numeração fechada (TQS), num passo só de desfazer."""
    return com_marcas_compactas(doc, apagar_conjunto(doc, ids))


def _conjuntos_novos(objetos) -> None:
    """Cópias (Copiar, Espelhar sem apagar, Duplicar): cada chave de conjunto das cópias vira uma chave nova, a mesma
    para todas as cópias que tinham a mesma chave; a cópia não sai junto com o original."""
    novas: dict = {}
    for o in objetos:
        ch = [k for k in (o.conjunto or "").split(SEPARADOR_CONJUNTO) if k]
        if ch:
            o.conjunto = chave_conjunto(*(novas.setdefault(k, f"{k.split('~')[0]}~{dd._novo_id()[:8]}")
                                          for k in ch))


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
    _conjuntos_novos([e.objeto for e in criados])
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


def _mover_vertice_so(doc: dd.DocumentoDesenho, ident: str, indice: int, ponto, alinhado: bool = False,
                      cobrimento: bool = True) -> DiferencaDocumento:
    """Grip de vértice: o ponto `indice` do objeto vai para `ponto`. No círculo e no arco o único ponto é o centro.
    `alinhado` (o editor de armaduras, 22/11/2026): o ferro estica ou encurta na própria direção
    (`ferro_desenho.mover_grip_alinhado`). `cobrimento=False`: a ponta não encaixa no cobrimento da borda perto
    («Mover ponta com traspasse», 24/11/2026: a ponta vai exatamente ao ponto mais o traspasse)."""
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
        if alinhado and cobrimento and 0 <= indice < len(obj.ferro.pontos):   # perto de uma borda: no cobrimento
            ajuste = _encaixe_no_cobrimento(doc, ident, obj.ferro, depois.ferro)
            if ajuste:
                (_a, _b, u) = _corpo(depois.ferro)
                depois = copy.deepcopy(obj)
                fdz.mover_grip_alinhado(depois.ferro, indice, (float(ponto[0]) + u[0] * ajuste,
                                                               float(ponto[1]) + u[1] * ajuste))
        _conferir_declarado(obj.ferro, depois.ferro)
        if (0 <= indice < len(obj.ferro.pontos) and obj.ferro.comprimento_cm is not None
                and depois.ferro.comprimento_cm is not None):
            # o croqui esquemático guarda o C da aplicação; esticado ou encurtado pelo grip, o C anda com a medida real
            # (pedido do Eng. Rodrigo, 24/11/2026: o «C=» da viga e do pilar deve acompanhar a barra esticada)
            delta = _eixo_m(depois.ferro) - _eixo_m(obj.ferro)
            if abs(delta) > 1e-6:
                depois.ferro.comprimento_cm = max(1, int(round(obj.ferro.comprimento_cm + delta * 100.0)))
        erros = fdz.validar_ferro(depois.ferro)
        if erros:
            raise ComandoRecusado("; ".join(erros))
        if depois == obj:
            return DiferencaDocumento("Mover vértice", doc.id)
        n = len(obj.ferro.pontos)
        if obj.ferro.faixa is not None and indice in (n, n + 1):     # ponta da faixa: chamada da cota e textos
            from estructo.desenho import pecas_do_ferro as pf
            if pf.e_faixa_de_estribos(depois.ferro):                 # a quantidade acompanha o comprimento
                nova = pf.quantidade_pela_faixa(obj.ferro, depois.ferro)
                if nova is not None:
                    depois.ferro.faixa = nova
                    if fdz.validar_ferro(depois.ferro):              # revisão de 27/11/2026: menos de 2 estribos
                        raise ComandoRecusado(f"N{obj.ferro.marca}: a faixa ficaria curta demais, com menos de 2 "
                                              f"estribos; deixe a faixa mais longa ou apague o estribo")
            return _com_pecas(doc, "Mover vértice", EntradaDocumento(ident, antes=copy.deepcopy(obj), depois=depois),
                              _acompanham_faixa(doc, obj, depois, indice - n))
        _chamada_propria_no_meio(obj.ferro, depois.ferro)
        if indice == n + 3:                                           # a linha da faixa anda ao longo do ferro
            return DiferencaDocumento("Mover faixa", doc.id,
                                      alterados=(EntradaDocumento(ident, antes=copy.deepcopy(obj), depois=depois),))
        # o ferro anda inteiro: ao longo da faixa (n + 2) ou, sem faixa, na perpendicular ao corpo (n, 26/11/2026)
        desliza = indice == n + 2 or (indice == n and fdz.anda_na_normal(obj.ferro))
        desvio = _fora_do_alinhamento(doc, ident, depois.ferro) if alinhado and not desliza else (0.0, 0.0)
        if desvio != (0.0, 0.0):
            _deslocar_ferro(depois.ferro, desvio)
        textos = (_textos_ao_lado(doc, obj, depois) if indice == n and fdz.anda_na_normal(obj.ferro)
                  else _textos_do_ferro(doc, obj, depois))
        return _com_pecas(doc, "Mover vértice", EntradaDocumento(ident, antes=copy.deepcopy(obj), depois=depois),
                          textos)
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


def _textos_ao_lado(doc, antes_obj, depois_obj) -> list:
    """A barra levada na perpendicular pelo grip do meio (26/11/2026): os textos dela ao lado do corpo (paralelos a ele,
    até PERTO_TEXTO_MM na perpendicular, dentro do comprimento do corpo, do conjunto dela e mais perto dela que de outro
    ferro) andam o mesmo tanto: [EntradaDocumento]."""
    from estructo.modelo.comandos import _transladar
    pa = [tuple(map(float, q)) for q in antes_obj.ferro.pontos]
    pb = [tuple(map(float, q)) for q in depois_obj.ferro.pontos]
    dx, dy = pb[0][0] - pa[0][0], pb[0][1] - pa[0][1]
    if abs(dx) + abs(dy) < 1e-12:
        return []
    i = _trecho_mais_longo(pa)
    a, b = pa[i], pa[i + 1]
    lab = math.dist(a, b)
    u = ((b[0] - a[0]) / lab, (b[1] - a[1]) / lab)
    mm = float(doc.escala) / 1000.0
    ang = math.atan2(u[1], u[0])
    ch_dono = chaves_do_conjunto(antes_obj)
    outros = [(o.ferro, chaves_do_conjunto(o)) for o in doc.objetos if o.ferro is not None and o.id != antes_obj.id]
    saida = []
    for k, o in enumerate(doc.objetos):
        an = o.anotacao
        simbolo = o.primitiva is not None and o.primitiva.tipo == "Círculo" and bool(o.primitiva.pontos)
        if not simbolo and (an is None or an.tipo != "Texto" or not an.pontos or not an.texto):
            continue                    # o texto da barra e o símbolo ○ ● ⌀ da chamada dela
        ch = chaves_do_conjunto(o)
        if (ch_dono and not (ch and ch <= ch_dono)) or (not ch_dono and ch):
            continue
        if not simbolo and abs(math.sin(float(an.angulo) - ang)) > 1e-6:
            continue
        p = tuple(map(float, (o.primitiva.pontos if simbolo else an.pontos)[0]))
        t = (p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1]
        nrm = abs(-(p[0] - a[0]) * u[1] + (p[1] - a[1]) * u[0])
        if nrm > PERTO_TEXTO_MM * mm or not -5 * mm <= t <= lab + 5 * mm:
            continue
        # mais perto dela que de outro ferro da mesma posição (no pilar o texto do N2 pode ficar mais perto do N3)
        rivais = [f for f, cf in outros if (cf & ch if ch else True)]
        if _dist_ao_ferro(o, antes_obj.ferro) > min((_dist_ao_ferro(o, f) for f in rivais), default=math.inf):
            continue
        depois = copy.deepcopy(o)
        if simbolo:
            _no_ponto(depois.primitiva, lambda q: (q[0] + dx, q[1] + dy))
        else:
            _transladar(depois.anotacao, dx, dy)
        saida.append(EntradaDocumento(o.id, antes=copy.deepcopy(o), depois=depois))
    return saida


def _textos_do_ferro(doc, antes_obj, depois_obj) -> list:
    """As linhas de texto soltas centradas no meio do trecho reto mais longo do ferro (e mais perto dele que de outro
    ferro centrado ali) andam com o meio: [EntradaDocumento]. Uma linha é o texto inteiro ou as palavras seguidas na
    mesma base (o detalhe de viga escreve a chamada palavra por palavra, como o modelo do escritório)."""
    m = _mapa_do_trecho(antes_obj.ferro, depois_obj.ferro)
    if m is None:
        return []
    _levar, meio_a, meio_b, u = m
    return _textos_centrados(doc, meio_a, meio_b, u, antes_obj.id)


# --- peças soltas que acompanham o ferro (pedidos do Eng. Rodrigo, 24/11/2026): `pecas_do_ferro` -------------------
def _pecas_que_acompanham(doc, antes_obj, depois_obj) -> tuple[dict, list]:
    """A cota da ponta solta que anda com a ponta do trecho reto e os textos da faixa de estribos refeitos pelo ferro:
    ({id: objeto depois}, [ids que saem])."""
    from estructo.desenho import pecas_do_ferro as pf
    alterados, fora = {}, []
    k = pf.trecho_do_corpo(antes_obj.ferro)
    if k is not None and len(antes_obj.ferro.pontos) == len(depois_obj.ferro.pontos):
        ca, cb = pf.corpo(antes_obj.ferro, k), pf.corpo(depois_obj.ferro, k)
        if ca is not None and cb is not None:
            for cota in pf.cotas_das_pontas(doc, antes_obj):
                nova = cb[0] if math.dist(cota.ponta, ca[0]) < 1e-9 else cb[1]
                if math.dist(nova, cota.ponta) < 1e-12:
                    continue
                alt, sai = pf.acompanhar_cota(doc, cota, nova)
                alterados.update(alt)
                fora += sai
    alterados.update(pf.textos_da_faixa(doc, antes_obj, depois_obj))
    alterados.update(pf.faixas_irmas(doc, antes_obj, depois_obj))
    return alterados, fora


def _com_pecas(doc, descricao: str, principal: EntradaDocumento, outros=()) -> DiferencaDocumento:
    """A diferença do ferro editado com as peças que o acompanham (as do `_pecas_que_acompanham` valem sobre as dos
    textos centrados `outros`)."""
    por_id = {o.id: o for o in doc.objetos}
    alterados, fora = _pecas_que_acompanham(doc, principal.antes, principal.depois)
    entradas = {e.id: e for e in outros if e.id not in fora}
    for k, depois in alterados.items():
        if k in fora or k == principal.id:
            continue
        antes = entradas[k].antes if k in entradas else copy.deepcopy(por_id[k])
        entradas[k] = EntradaDocumento(k, antes=antes, depois=depois)
    from estructo.desenho import pecas_do_ferro as pf
    for k, d in pf.textos_do_comprimento(doc, principal.antes, principal.depois).items():
        if k in fora:                                    # o «C=» com o comprimento novo (24/11/2026)
            continue
        if k in entradas:                                # o texto que já anda com o ferro: só o C muda
            novo = copy.deepcopy(entradas[k].depois)
            novo.anotacao.texto = d.anotacao.texto
            entradas[k] = EntradaDocumento(k, antes=entradas[k].antes, depois=novo)
        else:
            entradas[k] = EntradaDocumento(k, antes=copy.deepcopy(por_id[k]), depois=d)
    apagados = tuple(EntradaDocumento(o.id, i, o) for i, o in enumerate(doc.objetos) if o.id in set(fora))
    return DiferencaDocumento(descricao, doc.id, alterados=(principal, *entradas.values()), apagados=apagados)


# --- o texto selecionável como um bloco inteiro (pedido do Eng. Rodrigo, 23/11/2026) -------------------------------
# A chamada do detalhe de viga é escrita palavra por palavra («2», «N1», «ø 16») e em duas linhas («C=186» embaixo):
# clicar numa palavra seleciona a chamada inteira. Linha: palavras na mesma base, mesmo ângulo e nível, com vão até
# ESPACO_PALAVRAS_MM; bloco: linhas empilhadas (base a até 1,6 altura da de cima) que se sobrepõem na horizontal.
def bloco_do_texto(doc: dd.DocumentoDesenho, ident: str) -> list[str]:
    from estructo.desenho.fonte_romans import largura_do_texto
    alvo = next((o for o in doc.objetos if o.id == ident), None)
    if alvo is None or alvo.anotacao is None or alvo.anotacao.tipo != "Texto" or not alvo.anotacao.pontos:
        return [ident]
    mm = float(doc.escala) / 1000.0
    ang = float(alvo.anotacao.angulo)
    u = (math.cos(ang), math.sin(ang))

    def caixa(o):
        a = o.anotacao
        x, y = map(float, a.pontos[0])
        t = x * u[0] + y * u[1]
        n = -x * u[1] + y * u[0]
        return t, t + largura_do_texto(a.texto or "", float(a.altura_texto)) * mm, n, float(a.altura_texto) * mm
    textos = {o.id: (o, caixa(o)) for o in doc.objetos
              if o.anotacao is not None and o.anotacao.tipo == "Texto" and o.anotacao.pontos and o.anotacao.texto
              and o.nivel == alvo.nivel and abs(math.sin(float(o.anotacao.angulo) - ang)) < 1e-6
              and math.cos(float(o.anotacao.angulo) - ang) > 0}
    if ident not in textos:
        return [ident]
    vao = ESPACO_PALAVRAS_MM * mm
    bloco, fila = {ident}, [ident]
    while fila:
        k = fila.pop()
        t0, t1, n, h = textos[k][1]
        for j, (_o, (s0, s1, m, hj)) in textos.items():
            if j in bloco:
                continue
            mesma_linha = abs(m - n) < 1e-6 and (s0 - t1 <= vao and t0 - s1 <= vao)
            empilhada = (0 < abs(m - n) <= 1.6 * max(h, hj) and min(t1, s1) - max(t0, s0) > 0)
            if mesma_linha or empilhada:
                bloco.add(j)
                fila.append(j)
    return [o.id for o in doc.objetos if o.id in bloco]


# --- o ferro esticado sobre o alinhamento de outro vai para outra fila (pedido do Eng. Rodrigo, 23/11/2026) ------------
# «Arrastar um ferro sobre o alinhamento de outros deve rearranjar a posição dele na vertical, para que não fique no
# mesmo alinhamento»: se o trecho reto mais longo passa a se sobrepor, na mesma linha, ao de outro ferro da mesma
# categoria, ele (com a chamada e os textos) vai para a fila seguinte, para fora da peça: acima nos negativos, abaixo nos
# positivos, uma fila por vez até achar uma livre. Fila = o passo das filas do detalhe de viga (0,9 cm de papel).
PASSO_FILA_MM = 9.0


def _corpo(f):
    pts = [tuple(map(float, q)) for q in f.pontos]
    if len(pts) < 2:
        return None
    i = _trecho_mais_longo(pts)
    a, b = pts[i], pts[i + 1]
    lf = math.dist(a, b)
    return None if lf < 1e-12 else (a, b, ((b[0] - a[0]) / lf, (b[1] - a[1]) / lf))


# pedido do Eng. Rodrigo (23/11/2026 19h35): «arrastar o ferro para próximo de uma borda (linha) deve reconhecer o
# cobrimento do ferro». A ponta do trecho reto arrastada até perto de uma linha que o cruza (a face da viga, o contorno
# da peça) para a um cobrimento dela, do lado do ferro.
CAPTURA_COBRIMENTO_MM = 3.0     # mm de papel: alcance do encaixe no cobrimento
# cobrimento quando o documento não diz o dele: 3,0 cm, o da viga em CAA II (NBR 6118:2023, Tabela 7.2), a face em que
# a ponta da barra da laje termina (lajes/armacao.py, D-440 item 2: face externa da viga menos o cobrimento da viga)
COBRIMENTO_PADRAO = 0.030


def cobrimento_do_documento(doc: dd.DocumentoDesenho) -> float:
    """O cobrimento (m) do elemento do documento: o gravado pelo gerador (`aplicacao["cobrimento"]` ou
    `aplicacao["dados"]["cobrimento"]`) ou o `COBRIMENTO_PADRAO`."""
    ap = doc.aplicacao or {}
    for v in (ap.get("cobrimento"), (ap.get("dados") or {}).get("cobrimento") if isinstance(ap.get("dados"), dict)
              else None):
        try:
            if v is not None and float(v) > 0:
                return float(v)
        except (TypeError, ValueError):
            pass
    return COBRIMENTO_PADRAO


def _segmentos_de_borda(doc, ident: str):
    """Os segmentos (p, q) das linhas visíveis que podem ser borda: linhas e polilinhas que não são ferro nem faixa."""
    for o in doc.visiveis():
        pr = o.primitiva
        if o.id == ident or pr is None or pr.tipo not in ("Linha", "Polilinha") or len(pr.pontos) < 2:
            continue
        if pontas_da_faixa_vazia(o) is not None:
            continue
        pts = [tuple(map(float, q)) for q in pr.pontos]
        if pr.tipo == "Polilinha" and getattr(pr, "fechada", False):
            pts.append(pts[0])
        yield from zip(pts, pts[1:])


def _encaixe_no_cobrimento(doc, ident: str, antes, depois) -> float:
    """Quanto (m, ao longo do trecho reto) a ponta arrastada do ferro anda para ficar a um cobrimento da borda mais
    próxima que cruza o trecho, dentro do alcance; 0 sem borda perto. Só a ponta do trecho reto que andou na direção
    dele (barra esticada ou encurtada pelo grip)."""
    ca, cd_ = _corpo(antes), _corpo(depois)
    if ca is None or cd_ is None or depois.fechada:
        return 0.0
    a0, b0, u = ca
    a1, b1, u1 = cd_
    if abs(u[0] * u1[1] - u[1] * u1[0]) > 1e-9:
        return 0.0
    if math.dist(a0, a1) > 1e-9 and math.dist(b0, b1) <= 1e-9:
        e, fora = a1, (-u1[0], -u1[1])
    elif math.dist(b0, b1) > 1e-9 and math.dist(a0, a1) <= 1e-9:
        e, fora = b1, u1
    else:
        return 0.0
    c = cobrimento_do_documento(doc)
    alcance = CAPTURA_COBRIMENTO_MM * float(doc.escala) / 1000.0
    melhor = None
    for p, q in _segmentos_de_borda(doc, ident):
        lq = math.dist(p, q)
        if lq < 1e-12:
            continue
        w = ((q[0] - p[0]) / lq, (q[1] - p[1]) / lq)
        den = fora[0] * w[1] - fora[1] * w[0]
        if abs(den) < 0.97:                              # só a borda que cruza o trecho (a menos de ~14° do esquadro)
            continue
        # e + t·fora = p + s·w
        dx, dy = p[0] - e[0], p[1] - e[1]
        t = (dx * w[1] - dy * w[0]) / den
        sseg = (dx * fora[1] - dy * fora[0]) / den
        if not -1e-9 <= sseg <= lq + 1e-9:
            continue
        ajuste = t - c / abs(den)                        # a ponta fica a c da borda, do lado do ferro
        if abs(ajuste) <= alcance and (melhor is None or abs(ajuste) < abs(melhor)):
            melhor = ajuste
    if melhor is None or abs(melhor) < 1e-9:
        return 0.0
    return melhor * (1.0 if fora == u1 else -1.0)        # em coordenada ao longo de u (de a para b)


def _fora_do_alinhamento(doc, ident: str, ferro) -> tuple[float, float]:
    """O deslocamento (dx, dy) que tira o ferro da fila ocupada por outro, ou (0, 0)."""
    from estructo.desenho.ferramentas_ferro import categoria_do_ferro
    c = _corpo(ferro)
    if c is None or ferro.fechada:
        return (0.0, 0.0)
    a, b, u = c
    nrm = (-u[1], u[0])
    if nrm[1] < 0 or (abs(nrm[1]) < 1e-12 and nrm[0] < 0):
        nrm = (-nrm[0], -nrm[1])                          # normal para cima (ou para a direita, na vertical)
    cat = categoria_do_ferro(doc, ferro)
    if not cat.endswith(("positivo", "negativo")):
        # só na elevação da viga, que tem filas (pedido do Eng. Rodrigo, 24/11/2026: no pilar, esticar a barra até o
        # alinhamento da do lance de cima a jogava para o lado; as barras dos lances ficam na mesma vertical)
        return (0.0, 0.0)
    sentido = -1.0 if cat.endswith("positivo") else 1.0  # para fora da peça
    passo = PASSO_FILA_MM * float(doc.escala) / 1000.0
    t0, t1 = sorted((a[0] * u[0] + a[1] * u[1], b[0] * u[0] + b[1] * u[1]))
    filas = []                                            # (posição na normal, início, fim) dos outros
    for o in doc.objetos:
        if o.ferro is None or o.id == ident or o.ferro.fechada or categoria_do_ferro(doc, o.ferro) != cat:
            continue
        co = _corpo(o.ferro)
        if co is None or abs(co[2][0] * u[1] - co[2][1] * u[0]) > 1e-6:
            continue
        s0, s1 = sorted((co[0][0] * u[0] + co[0][1] * u[1], co[1][0] * u[0] + co[1][1] * u[1]))
        filas.append((co[0][0] * nrm[0] + co[0][1] * nrm[1], s0, s1))
    n0 = a[0] * nrm[0] + a[1] * nrm[1]
    n = n0
    for _ in range(50):
        choque = [f for f in filas if abs(f[0] - n) < passo / 2 - 1e-9 and min(t1, f[2]) - max(t0, f[1]) > 1e-9]
        if not choque:
            break
        n = (max if sentido > 0 else min)(f[0] for f in choque) + sentido * passo
    d = n - n0
    return (0.0, 0.0) if abs(d) < 1e-12 else (nrm[0] * d, nrm[1] * d)


def _deslocar_ferro(f, desvio) -> None:
    from estructo.desenho import ferro_desenho as fdz
    dx, dy = desvio
    fdz.transformar(f, lambda q: (q[0] + dx, q[1] + dy))
    for campo in ("meio_chamada", "meio_reta"):
        p = getattr(f, campo, None)
        if p is not None:
            setattr(f, campo, [float(p[0]) + dx, float(p[1]) + dy])


def _textos_centrados(doc, meio_a, meio_b, u, proprio: str) -> list:
    """As linhas de texto paralelas a `u`, centradas em `meio_a` e perto dele (e não de outro ferro centrado ali), vão
    para `meio_b`: [EntradaDocumento]."""
    from estructo.desenho.fonte_romans import largura_do_texto
    dx, dy = meio_b[0] - meio_a[0], meio_b[1] - meio_a[1]
    if abs(dx) + abs(dy) < 1e-9:
        return []
    mm = float(doc.escala) / 1000.0
    ang = math.atan2(u[1], u[0])

    def coords(p, meio, uu):
        return ((p[0] - meio[0]) * uu[0] + (p[1] - meio[1]) * uu[1],
                (p[0] - meio[0]) * -uu[1] + (p[1] - meio[1]) * uu[0])
    # só os textos do próprio ferro (pedido do Eng. Rodrigo, 24/11/2026: no pilar, o «288» do pé-direito e o texto
    # dos estribos andavam com a barra): os do conjunto dele; o ferro sem conjunto leva só textos soltos
    dono = next((o for o in doc.objetos if o.id == proprio), None)
    ch_dono = chaves_do_conjunto(dono) if dono is not None else frozenset()
    marca = int(dono.ferro.marca) if dono is not None and dono.ferro is not None and dono.ferro.marca else None
    if not ch_dono and _planta_de_laje(doc):
        return []                       # na laje a chamada é do próprio ferro; o texto solto é o nome da laje (varredura 24/11)
    textos = []                                          # (objeto, início, fim ao longo, base na perpendicular)
    for o in doc.objetos:
        an = o.anotacao
        if an is None or an.tipo != "Texto" or not an.pontos or not an.texto:
            continue
        ch = chaves_do_conjunto(o)
        if (ch_dono and not (ch and ch <= ch_dono)) or (not ch_dono and ch):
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
        if o.ferro is None or o.id == proprio or len(o.ferro.pontos) < 2:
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
        if not ch_dono and marca is not None and not any(
                re.search(rf"\bN{marca}\b", x[0].anotacao.texto) for x in linha):
            # o ferro sem conjunto (pilar) leva só a linha que diz a posição dele («6 N6 ø 10 C=127»): o «300» do
            # pé-direito e a descrição dos estribos ficam (pedido do Eng. Rodrigo, 24/11/2026)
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


# --- a cota da faixa acompanha o grip (pedido do Eng. Rodrigo, 23/11/2026) --------------------------------------------
# «O grip da cota move a leader também»: a linha de chamada da ponta da faixa (o traço perpendicular que passa pela
# ponta, desenhado à parte no detalhe de viga) anda com a ponta, e os textos da faixa continuam centrados nela.
LEADER_TOLERANCIA_MM = 0.5     # mm de papel: o traço passa pela ponta da faixa
# a linha de chamada é um traço curto (no detalhe de viga, uns 10 mm de papel): a face da viga ou da laje que passa
# pela ponta da faixa não é chamada e fica onde está (pedido do Eng. Rodrigo, 23/11/2026 19h29: «ao arrastar a faixa
# da laje, a linha da viga está acompanhando»)
LEADER_COMPRIMENTO_MAX_MM = 20.0


def _acompanham_faixa(doc, antes_obj, depois_obj, ponta: int) -> list:
    fa, fb = antes_obj.ferro.faixa, depois_obj.ferro.faixa
    a0, a1 = tuple(map(float, fa[0])), tuple(map(float, fa[1]))
    b0, b1 = tuple(map(float, fb[0])), tuple(map(float, fb[1]))
    lf = math.dist(a0, a1)
    if lf < 1e-12:
        return []
    u = ((a1[0] - a0[0]) / lf, (a1[1] - a0[1]) / lf)
    velho, novo = (a0, b0) if ponta == 0 else (a1, b1)
    dx, dy = novo[0] - velho[0], novo[1] - velho[1]
    if abs(dx) + abs(dy) < 1e-12:
        return []
    tol = LEADER_TOLERANCIA_MM * float(doc.escala) / 1000.0
    lmax = LEADER_COMPRIMENTO_MAX_MM * float(doc.escala) / 1000.0
    chaves = chaves_do_conjunto(antes_obj)
    saida = []
    for o in doc.objetos:
        pr = o.primitiva
        if pr is None or pr.tipo != "Linha" or len(pr.pontos) != 2:
            continue
        if chaves and chaves_do_conjunto(o) and not chaves & chaves_do_conjunto(o):
            continue                                     # traço de outro ferro
        p, q = tuple(map(float, pr.pontos[0])), tuple(map(float, pr.pontos[1]))
        lp = math.dist(p, q)
        if lp < 1e-12 or lp > lmax or abs(((q[0] - p[0]) * u[0] + (q[1] - p[1]) * u[1]) / lp) > 1e-6:
            continue                                     # só o traço perpendicular à faixa
        t = max(0.0, min(1.0, ((velho[0] - p[0]) * (q[0] - p[0]) + (velho[1] - p[1]) * (q[1] - p[1])) / lp ** 2))
        if math.dist(velho, (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)) > tol:
            continue
        depois = copy.deepcopy(o)
        depois.primitiva.pontos = [(x + dx, y + dy) for x, y in (p, q)]
        saida.append(EntradaDocumento(o.id, antes=copy.deepcopy(o), depois=depois))
    meio_a = ((a0[0] + a1[0]) / 2, (a0[1] + a1[1]) / 2)
    meio_b = ((b0[0] + b1[0]) / 2, (b0[1] + b1[1]) / 2)
    return saida + _textos_centrados(doc, meio_a, meio_b, u, antes_obj.id)


# pedido do Eng. Rodrigo (23/11/2026): «selecionar um objeto mostra suas propriedades na barra lateral, podendo ser
# modificados de forma rápida» (texto, altura, ângulo; hachura: padrão, escala, ângulo, cor, transparência, fundo)
CAMPOS_ANOTACAO_EDITAVEIS = ("texto", "altura_texto", "angulo", "cor", "opacidade", "padrao_hachura",
                             "escala_hachura", "angulo_hachura", "fundo_hachura", "opacidade_fundo", "cor_fundo",
                             "borda_hachura", "cor_borda", "terminacao", "forma_tag", "conteudo")


def definir_escala(doc: dd.DocumentoDesenho, denominador) -> DiferencaDocumento:
    """Escala do detalhe 1:N (pedido do Eng. Rodrigo, 23/11/2026): a geometria fica em metros reais e todos os textos,
    cotas e símbolos, que guardam a altura em mm de papel, saem nessa escala na tela, no DXF e na prancha (a vista da
    folha nasce com a escala do documento). Fica gravada no documento ao terminar a edição."""
    try:
        n = int(round(float(denominador)))
    except (TypeError, ValueError) as erro:
        raise ComandoRecusado("escala: digite 1:N, com N inteiro") from erro
    if not dd.ESCALA_MIN <= n <= dd.ESCALA_MAX or abs(float(denominador) - n) > 1e-9:
        raise ComandoRecusado(f"escala de 1:{dd.ESCALA_MIN} a 1:{dd.ESCALA_MAX}, com N inteiro")
    return DiferencaDocumento(f"Escala 1:{n}", doc.id, propriedades=(("escala", doc.escala, n),),
                              alterados=tuple(_textos_na_escala(doc, n)))


# pedido do Eng. Rodrigo (23/11/2026 19h50): na troca de escala «os textos devem se ajustar para ficarem com espaçamento
# condizente, inclusive com relação às linhas». A distância do texto à linha mais próxima é mm de papel: o ponto de
# inserção se afasta (ou se aproxima) do ponto da linha mais perto do centro do texto na razão N_novo/N_antigo, e o
# texto, que cresce na mesma razão em metros, fica com o mesmo vão no papel. Texto sem linha a até 15 mm de papel
# (título, notas) fica onde está.
ALCANCE_TEXTO_LINHA_MM = 15.0


def _segmentos_do_desenho(doc: dd.DocumentoDesenho):
    """Os segmentos (p, q) e círculos (centro, raio) de tudo que não é texto: primitivas, eixos e faixas dos ferros."""
    segs, circs = [], []
    for o in doc.objetos:
        if o.anotacao is not None or o.tabela is not None:
            continue
        if o.ferro is not None:
            pts = [tuple(map(float, q)) for q in o.ferro.pontos]
            segs += list(zip(pts, pts[1:]))
            if o.ferro.faixa is not None:
                segs.append((tuple(map(float, o.ferro.faixa[0])), tuple(map(float, o.ferro.faixa[1]))))
            continue
        pr = o.primitiva
        if pr is None or not pr.pontos:
            continue
        if pr.tipo in ("Círculo", "Arco"):
            circs.append((tuple(map(float, pr.pontos[0])), float(pr.raio or 0.0)))
            continue
        pts = [tuple(map(float, q)) for q in pr.pontos]
        if getattr(pr, "fechada", False) and len(pts) > 2:
            pts.append(pts[0])
        segs += list(zip(pts, pts[1:]))
    return segs, circs


def _mais_perto(c, segs, circs):
    melhor, dmin = None, math.inf
    for a, b in segs:
        dx, dy = b[0] - a[0], b[1] - a[1]
        m2 = dx * dx + dy * dy
        t = 0.0 if m2 <= 0 else max(0.0, min(1.0, ((c[0] - a[0]) * dx + (c[1] - a[1]) * dy) / m2))
        q = (a[0] + t * dx, a[1] + t * dy)
        d = math.dist(c, q)
        if d < dmin:
            melhor, dmin = q, d
    for centro, r in circs:
        d0 = math.dist(c, centro)
        q = centro if d0 < 1e-12 else (centro[0] + (c[0] - centro[0]) * r / d0, centro[1] + (c[1] - centro[1]) * r / d0)
        d = math.dist(c, q)
        if d < dmin:
            melhor, dmin = q, d
    return melhor, dmin


def _textos_na_escala(doc: dd.DocumentoDesenho, n_novo: int) -> list:
    from estructo.desenho.fonte_romans import largura_do_texto
    n_velho = float(doc.escala)
    if abs(n_novo - n_velho) < 1e-9:
        return []
    k = n_novo / n_velho
    mm = n_velho / 1000.0
    segs, circs = _segmentos_do_desenho(doc)
    saida = []
    for o in doc.objetos:
        an = o.anotacao
        if an is None or an.tipo != "Texto" or not an.pontos or not an.texto or e_titulo(doc, o):
            continue
        x, y = map(float, an.pontos[0])
        linhas = an.texto.split("\n")
        w = max(largura_do_texto(l, float(an.altura_texto)) for l in linhas) * mm
        h = float(an.altura_texto) * len(linhas) * mm
        c, sn = math.cos(an.angulo or 0.0), math.sin(an.angulo or 0.0)
        centro = (x + c * w / 2 - sn * h / 2, y + sn * w / 2 + c * h / 2)
        ancora, d = _mais_perto(centro, segs, circs)
        if ancora is None or d > ALCANCE_TEXTO_LINHA_MM * mm:
            continue
        depois = copy.deepcopy(o)
        depois.anotacao.pontos = [(ancora[0] + k * (float(px) - ancora[0]), ancora[1] + k * (float(py) - ancora[1]))
                                  for px, py in an.pontos]
        saida.append(EntradaDocumento(o.id, antes=copy.deepcopy(o), depois=depois))
    return saida


def e_titulo(doc: dd.DocumentoDesenho, o: dd.ObjetoDesenho) -> bool:
    """O texto do título do detalhe («V1», «P5», o nome do bloco): texto num nível chamado «Título»."""
    nomes = {n.numero: n.nome for n in doc.niveis}
    nome = (nomes.get(o.nivel) or "").strip().lower()
    return (o.anotacao is not None and o.anotacao.tipo == "Texto"
            and (nome.startswith("título") or nome.startswith("titulo")))


def titulo_no_ponto(doc: dd.DocumentoDesenho, ponto) -> str:
    """O ID do título cujo retângulo do texto contém o ponto (m), ou ""."""
    from estructo.desenho.fonte_romans import largura_do_texto
    mm = float(doc.escala) / 1000.0
    for o in doc.visiveis():
        if not e_titulo(doc, o) or not o.anotacao.pontos:
            continue
        an = o.anotacao
        x0, y0 = map(float, an.pontos[0])
        w = largura_do_texto(an.texto or "", float(an.altura_texto)) * mm
        h = float(an.altura_texto) * mm
        c, sn = math.cos(an.angulo), math.sin(an.angulo)
        dx, dy = float(ponto[0]) - x0, float(ponto[1]) - y0
        t, v = dx * c + dy * sn, -dx * sn + dy * c
        if -0.2 * h <= t <= w + 0.2 * h and -0.3 * h <= v <= 1.3 * h:
            return o.id
    return ""


def editar_titulo(doc: dd.DocumentoDesenho, ident: str, texto: str) -> DiferencaDocumento:
    """Dois cliques no título do detalhe (pedido do Eng. Rodrigo, 23/11/2026): troca o texto, mesmo com o nível do
    título travado no editor (o título não se seleciona nem se move, só se reescreve)."""
    k, o = next(((k, o) for k, o in enumerate(doc.objetos) if o.id == ident), (None, None))
    if o is None or not e_titulo(doc, o):
        raise ComandoRecusado("o objeto não é o título do detalhe")
    if not str(texto).strip():
        raise ComandoRecusado("o título não pode ficar vazio")
    depois = copy.deepcopy(o)
    depois.anotacao.texto = str(texto).strip()
    if depois == o:
        return DiferencaDocumento("Título", doc.id)
    return DiferencaDocumento("Título", doc.id, alterados=(EntradaDocumento(ident, antes=copy.deepcopy(o),
                                                                            depois=depois),))


def editar_anotacao(doc: dd.DocumentoDesenho, ident: str, **campos) -> DiferencaDocumento:
    """Troca campos da anotação (texto, hachura...) de um objeto; um comando só, com desfazer."""
    from estructo.modelo.elementos import PADROES_HACHURA
    estranhos = set(campos) - set(CAMPOS_ANOTACAO_EDITAVEIS)
    if estranhos:
        raise ComandoRecusado(f"a anotação não troca {', '.join(sorted(estranhos))}")
    escolhidos = _escolhidos(doc, [ident])
    if escolhidos[0][1].anotacao is None:
        raise ComandoRecusado("o objeto não é texto nem anotação")
    if "padrao_hachura" in campos and campos["padrao_hachura"] not in PADROES_HACHURA:
        raise ComandoRecusado(f"padrão de hachura desconhecido ({campos['padrao_hachura']})")
    for k in ("altura_texto", "escala_hachura"):
        if k in campos and not (isinstance(campos[k], (int, float)) and campos[k] > 0):
            raise ComandoRecusado(f"{k} deve ser positivo")
    for k in ("opacidade", "opacidade_fundo"):
        if k in campos and not (isinstance(campos[k], (int, float)) and 0 <= campos[k] <= 1):
            raise ComandoRecusado(f"{k} vai de 0 a 1")

    vezes = None
    if e_multiplicador(escolhidos[0][1], doc) and "texto" in campos:     # o «(x2)» editado muda a tabela (23/11/2026)
        vezes = valor_do_multiplicador(str(campos["texto"]))
        if vezes is None:
            raise ComandoRecusado("o multiplicador se escreve (xN), com N inteiro de 1 a 999")
        campos["texto"] = texto_do_multiplicador(vezes)

    def trocar(o: dd.ObjetoDesenho) -> None:
        if "texto" in campos and getattr(o.anotacao, "vinculo", ""):     # CD.4: palavras novas soltam a tag viva
            from estructo.desenho.tag_inteligente import vinculo_depois_de_editar
            o.anotacao.vinculo = vinculo_depois_de_editar(o.anotacao, str(campos["texto"]))
        for k, v in campos.items():
            setattr(o.anotacao, k, copy.deepcopy(v))
        if o.anotacao.tipo in ("Solda", "Marca"):                        # MET.30: o conteúdo tem de poder ser desenhado
            from estructo.desenho.simbolos_metalica import erros
            if (problemas := erros(o.anotacao)):
                raise ComandoRecusado(problemas[0])
    dif = _alterar(doc, "Propriedades", escolhidos, trocar)
    if vezes is not None and vezes != doc.multiplicador:
        dif = replace(dif, descricao="Multiplicador", propriedades=(("multiplicador", doc.multiplicador, vezes),))
    return dif


# --- multiplicador do detalhe (pedido do Eng. Rodrigo, 23/11/2026) ----------------------------------------------------
# «O multiplicador insere um texto ao lado do título do detalhe no estilo (x2) e a tabela de quantitativo sai
# multiplicada»; «pode ser editado como um texto convencional, e a tabela é atualizada de acordo com o valor». O texto
# vai para o nível «Indicações» (240, o de `aplicacoes.indicacoes.marcar_multiplicador`), à direita do título, a duas
# alturas de letra, na largura real da Romans; `doc.multiplicador` acompanha o texto (a relação da prancha já o usa).
N_MULTIPLICADOR = 240
NOME_NIVEL_MULTIPLICADOR = "Indicações"
FOLGA_MULTIPLICADOR = 2.0          # alturas de letra do multiplicador entre a linha do título e ele
ALTURA_MULTIPLICADOR_MM = 3.0      # Eng. Rodrigo, 23/11/2026 12h14: «3 mm impresso»
_RE_MULT = (re.compile(r"^\(\s*[xX]\s*(\d{1,3})\s*\)$"), re.compile(r"^(\d{1,3})\s*[xX]$"))


def valor_do_multiplicador(texto: str) -> int | None:
    """«(x2)», «(X 2)» ou «2X» (o das pranchas antigas) → 2; outro texto → None."""
    for r in _RE_MULT:
        m = r.match((texto or "").strip())
        if m and int(m.group(1)) >= 1:
            return int(m.group(1))
    return None


def texto_do_multiplicador(vezes: int) -> str:
    return f"(x{int(vezes)})"


def nivel_do_multiplicador(doc: dd.DocumentoDesenho) -> int | None:
    """O nível «Indicações» do documento (pelo nome: na viga o 240 é o aviso de arranque de pilar), ou None."""
    return next((n.numero for n in doc.niveis if n.nome.strip().lower() == NOME_NIVEL_MULTIPLICADOR.lower()), None)


def _numero_para_multiplicador(doc: dd.DocumentoDesenho) -> int:
    ocupado = doc.nivel(N_MULTIPLICADOR) is not None or any(o.nivel == N_MULTIPLICADOR for o in doc.objetos)
    return _numero_livre(doc) if ocupado else N_MULTIPLICADOR


def e_multiplicador(o, doc: dd.DocumentoDesenho) -> bool:
    a = getattr(o, "anotacao", None)
    return (a is not None and a.tipo == "Texto" and valor_do_multiplicador(a.texto) is not None
            and o.nivel == nivel_do_multiplicador(doc))


def titulo_do_detalhe(doc: dd.DocumentoDesenho):
    """O texto do título do detalhe: no nível «Título», o igual ao nome do documento (ou que começa por ele); senão o
    de letra maior do nível."""
    titulo = {n.numero for n in doc.niveis if n.nome.strip().lower() in ("título", "titulo")}
    textos = [o for o in doc.objetos if o.nivel in titulo and o.anotacao is not None and o.anotacao.tipo == "Texto"
              and o.anotacao.pontos and (o.anotacao.texto or "").strip()]
    nome = (doc.nome or "").strip()
    for o in textos:
        if nome and (o.anotacao.texto == nome or o.anotacao.texto.startswith(nome + " ")):
            return o
    return max(textos, key=lambda o: float(o.anotacao.altura_texto), default=None)


def definir_multiplicador(doc: dd.DocumentoDesenho, vezes: int) -> DiferencaDocumento:
    """Põe «(xN)» à direita do título (troca o que houver) e `doc.multiplicador` = N; N = 1 tira o texto."""
    from estructo.desenho.fonte_romans import largura_do_texto
    from estructo.modelo.elementos import DesenhoPlanta
    if not isinstance(vezes, int) or isinstance(vezes, bool) or not 1 <= vezes <= 999:
        raise ComandoRecusado("o multiplicador é um inteiro de 1 a 999")
    apagados = tuple(EntradaDocumento(o.id, k, copy.deepcopy(o)) for k, o in enumerate(doc.objetos)
                     if e_multiplicador(o, doc))
    criados, props = (), []
    if vezes > 1:
        tit = titulo_do_detalhe(doc)
        if tit is None:
            raise ComandoRecusado("o detalhe não tem título para pôr o multiplicador ao lado")
        a = tit.anotacao
        mm = float(doc.escala) / 1000.0
        ang = float(a.angulo)
        x0, y0 = map(float, a.pontos[0])
        u = (math.cos(ang), math.sin(ang))
        h = float(a.altura_texto) * mm
        # o fim da linha do título: o texto dele e os que seguem na mesma linha («V1  20/50»), para não sobrepor
        fim = largura_do_texto(a.texto, float(a.altura_texto)) * mm
        for o in doc.objetos:
            b = o.anotacao
            if (o is tit or b is None or b.tipo != "Texto" or not b.pontos or not (b.texto or "").strip()
                    or e_multiplicador(o, doc) or abs(math.sin(float(b.angulo) - ang)) > 1e-6):
                continue
            px, py = float(b.pontos[0][0]) - x0, float(b.pontos[0][1]) - y0
            t, n = px * u[0] + py * u[1], -px * u[1] + py * u[0]
            if t >= 0 and abs(n) <= 0.5 * h and t <= fim + 3 * FOLGA_MULTIPLICADOR * h:
                fim = max(fim, t + largura_do_texto(b.texto, float(b.altura_texto)) * mm)
        dx = fim + FOLGA_MULTIPLICADOR * ALTURA_MULTIPLICADOR_MM * mm      # folga: 2 alturas do próprio (x2)
        numero = nivel_do_multiplicador(doc)
        if numero is None:
            numero = _numero_para_multiplicador(doc)
            niveis = copy.deepcopy(doc.niveis)
            niveis.append(dd.NivelDesenho(numero, NOME_NIVEL_MULTIPLICADOR))
            props.append(("niveis", copy.deepcopy(doc.niveis), niveis))
        novo = dd.ObjetoDesenho(nivel=numero, anotacao=DesenhoPlanta(
            tipo="Texto", pontos=[(x0 + dx * math.cos(ang), y0 + dx * math.sin(ang))],
            texto=texto_do_multiplicador(vezes), altura_texto=ALTURA_MULTIPLICADOR_MM, angulo=a.angulo,
            fonte=getattr(a, "fonte", "")))
        criados = (EntradaDocumento(novo.id, len(doc.objetos) - len(apagados), novo),)
    if vezes != doc.multiplicador:
        props.append(("multiplicador", doc.multiplicador, vezes))
    return DiferencaDocumento("Multiplicador", doc.id, criados=criados, apagados=apagados, propriedades=tuple(props))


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
    _faixa_de_estribos_pela_regra(obj.ferro, depois.ferro)
    erros = fd.validar_ferro(depois.ferro)
    if erros:
        raise ComandoRecusado("; ".join(erros))
    if depois == obj:
        return DiferencaDocumento("Editar ferro", doc.id)
    return _com_pecas(doc, f"Editar ferro N{depois.ferro.marca}",
                      EntradaDocumento(ident, antes=copy.deepcopy(obj), depois=depois))


def _faixa_de_estribos_pela_regra(antes, depois) -> None:
    """Faixa de estribos com outro comprimento ou espaçamento: a quantidade pela regra da armação (24/11/2026)."""
    from estructo.desenho import pecas_do_ferro as pf
    if pf.e_faixa_de_estribos(antes) and pf.e_faixa_de_estribos(depois):
        nova = pf.quantidade_pela_faixa(antes, depois)
        if nova is not None:
            depois.faixa = nova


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
        depois = dd.ObjetoDesenho(obj.nivel, ferro=ferro, id=obj.id, conjunto=obj.conjunto)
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
    dif = DiferencaDocumento(f"Renumerar {len(alterados)} ferro(s)", doc.id, alterados=tuple(alterados))
    if doc.tipo != "armadura_pilar":
        return dif
    from estructo.pilares.redesenhar_corte import acompanhar_renumeracao      # T.7i: textos e corte na numeração nova
    return acompanhar_renumeracao(doc, dif)


def trocar_nivel(doc: dd.DocumentoDesenho, ids: Iterable[str], nivel: int) -> DiferencaDocumento:
    destino = doc.nivel(nivel)
    if destino is None or not destino.visivel or destino.travado:
        raise ComandoRecusado(f"o nível {nivel} não existe, está escondido ou travado")

    # pedido do Eng. Rodrigo (23/11/2026): «as layers padrão (ferro, gabarito, títulos, cotas) recebem a layer padrão
    # e não são modificáveis»: o objeto gerado pela aplicação fica no nível dele; o desenhado à mão troca
    escolhidos = _escolhidos(doc, ids)
    gerados = set((doc.aplicacao or {}).get("objetos") or ()) if isinstance(doc.aplicacao, dict) else set()
    fixos = [o for _k, o in escolhidos if o.id in gerados and o.nivel != nivel]
    if fixos:
        raise ComandoRecusado(f"{len(fixos)} objeto(s) do detalhe gerado ficam no nível padrão; só o desenhado à mão "
                              "troca de nível")

    def trocar(o: dd.ObjetoDesenho) -> None:
        o.nivel = nivel
    return _alterar(doc, f"Levar ao nível {nivel}:", escolhidos, trocar)


# --- níveis e nome (P.2b2) ------------------------------------------------------------------------------------------
def _niveis(doc: dd.DocumentoDesenho, descricao: str, mudar) -> DiferencaDocumento:
    antes = copy.deepcopy(doc.niveis)
    depois = copy.deepcopy(doc.niveis)
    mudar(depois)
    return DiferencaDocumento(descricao, doc.id, propriedades=(("niveis", antes, depois),))


# pedido do Eng. Rodrigo (23/11/2026): «mantenha por padrão todos os níveis travados, exceto os ferros, no editor de
# armaduras» e «deixe as faixas de estribos também destravadas». Livres: os níveis que têm ferro e o de distribuição e
# cotas dos ferros (221, PADRAO-DESENHO-ARMACAO 3.2: linha de chamada e textos da faixa).
# «Somente o ferro e os textos de ferros e faixas são selecionáveis» (mesmo dia): ficam livres também os textos de
# armação (229) e a cota da ponta (236); dentro dos livres, `selecionavel_no_editor` filtra o objeto.
NIVEL_DISTRIBUICAO = 221
NIVEIS_TEXTO_FERRO = (229, 236)
PERTO_DO_FERRO_MM = 3.0        # mm de papel: o texto do nível de cotas encostado no ferro ou na faixa é dele


def niveis_livres_no_editor(doc: dd.DocumentoDesenho) -> set[int]:
    # 07/12/2026: as tarjas IGUALADO e IMPOSSÍVEL DIMENSIONAR também (o engenheiro pode apagá-las)
    return ({o.nivel for o in doc.objetos if o.ferro is not None}
            | {NIVEL_DISTRIBUICAO, *NIVEIS_TEXTO_FERRO, *niveis_de_tarja()} | ({nivel_do_multiplicador(doc)} - {None}))


def selecionavel_no_editor(doc: dd.DocumentoDesenho, o: dd.ObjetoDesenho) -> bool:
    """No editor de armaduras, a seleção pega: ferro, tabela, objeto desenhado à mão (fora dos que a aplicação gerou),
    texto dos níveis de texto de armação e o texto encostado num ferro ou numa faixa. A forma, o contorno e os textos
    dela não se selecionam."""
    if o.ferro is not None or o.tabela is not None or e_multiplicador(o, doc) or o.nivel in niveis_de_tarja():
        return True
    gerados = set((doc.aplicacao or {}).get("objetos") or ()) if isinstance(doc.aplicacao, dict) else set()
    if gerados and o.id not in gerados:
        return True
    an = o.anotacao
    if an is None or an.tipo != "Texto" or not an.pontos:
        return False
    if o.nivel in NIVEIS_TEXTO_FERRO:
        return True
    from estructo.desenho.fonte_romans import largura_do_texto
    mm = float(doc.escala) / 1000.0
    x0, y0 = map(float, an.pontos[0])
    w = largura_do_texto(an.texto or "", float(an.altura_texto)) * mm
    h = float(an.altura_texto) * mm
    c, sn = math.cos(an.angulo), math.sin(an.angulo)
    amostra = [(x0 + c * w * t - sn * h * v, y0 + sn * w * t + c * h * v) for t in (0.0, 0.5, 1.0) for v in (0.0, 1.0)]
    tol = PERTO_DO_FERRO_MM * mm
    for f in (x.ferro for x in doc.objetos if x.ferro is not None):
        trechos = list(zip(f.pontos, f.pontos[1:]))
        if f.faixa is not None:
            trechos.append((f.faixa[0], f.faixa[1]))
        for a, b in trechos:
            a, b = tuple(map(float, a)), tuple(map(float, b))
            for p in amostra:
                if _dist_ao_trecho(p, a, b) <= tol:
                    return True
    return False


NOME_NIVEL_USUARIO = "Desenho do usuário"      # o que se desenha à mão no editor (resposta de 23/11/2026: «ok»)


def nivel_do_usuario(doc: dd.DocumentoDesenho) -> int | None:
    return next((n.numero for n in doc.niveis if n.nome == NOME_NIVEL_USUARIO), None)


def _numero_livre(doc: dd.DocumentoDesenho) -> int:
    usados = {n.numero for n in doc.niveis} | {o.nivel for o in doc.objetos}
    return next(k for k in range(dd.NIVEL_MAX, dd.NIVEL_MIN - 1, -1) if k not in usados)


def travar_niveis_do_editor(doc: dd.DocumentoDesenho) -> DiferencaDocumento:
    """Trava os níveis sem ferro (e destrava os de ferro e o da distribuição) e cria, destravado, o nível «Desenho do
    usuário» (o maior número livre) para o que se desenha à mão; documento sem ferro fica como está."""
    if not any(o.ferro is not None for o in doc.objetos):
        return DiferencaDocumento("Níveis do editor", doc.id)
    livres = niveis_livres_no_editor(doc)
    usuario = nivel_do_usuario(doc)
    if usuario is None:
        usuario = _numero_livre(doc)
    livres.add(usuario)

    def mudar(ns):
        if not any(n.numero == usuario for n in ns):
            ns.append(dd.NivelDesenho(usuario, NOME_NIVEL_USUARIO))
        for n in ns:
            n.travado = n.numero not in livres
    dif = _niveis(doc, "Níveis do editor", mudar)
    return dif if dif.propriedades[0][1] != dif.propriedades[0][2] else DiferencaDocumento("Níveis do editor", doc.id)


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
        if numero > dd.NIVEL_MAX:            # o «Desenho do usuário» ocupa o último (23/11/2026): o maior livre
            numero = _numero_livre(doc)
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
def _tags_vivas_do_documento(doc: dd.DocumentoDesenho, dif: DiferencaDocumento) -> DiferencaDocumento:
    """CD.4 (05/12/2026): no editor, o ferro do próprio desenho criado ou editado refaz as tags vivas que apontam para
    ele (`tag_inteligente.texto_vivo`), na mesma diferença (um Ctrl+Z desfaz os dois). O documento já está com a
    diferença aplicada."""
    from estructo.desenho import tag_inteligente as ti
    if not any(e.depois is not None and e.depois.ferro is not None for e in dif.alterados) and \
            not any(e.objeto is not None and e.objeto.ferro is not None for e in dif.criados):
        return dif
    alterados = list(dif.alterados)
    posicao = {e.id: k for k, e in enumerate(alterados)}
    criados = {e.id for e in dif.criados}
    mudou = False
    for k, o in enumerate(doc.objetos):
        an = o.anotacao
        if an is None or not getattr(an, "vinculo", "") or o.id in criados or \
                not ti.ids_do_vinculo(an.vinculo) & {doc.id}:
            continue
        novo = ti.texto_vivo(None, an, doc)
        if novo is None:
            continue
        antes = alterados[posicao[o.id]].antes if o.id in posicao else copy.deepcopy(o)
        depois = copy.deepcopy(o)
        depois.anotacao.texto = novo
        doc.objetos[k] = depois
        entrada = EntradaDocumento(o.id, antes=antes, depois=copy.deepcopy(depois))
        if o.id in posicao:
            alterados[posicao[o.id]] = entrada
        else:
            posicao[o.id] = len(alterados)
            alterados.append(entrada)
        mudou = True
    return replace(dif, alterados=tuple(alterados)) if mudou else dif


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
        dif = _tags_vivas_do_documento(self.doc, dif)   # CD.4: a tag do ferro editado acompanha, na mesma ação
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
               "alternancia", "texto_adicional", "faixa_inclinada")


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
    _faixa_de_estribos_pela_regra(obj.ferro, novo)
    erros = fd.validar_ferro(novo)
    if erros:
        raise ComandoRecusado("; ".join(erros))
    depois = copy.deepcopy(obj)
    depois.ferro = novo
    if depois == obj:
        return DiferencaDocumento("Editar ferro", doc.id)
    dif = _com_pecas(doc, f"Editar ferro N{novo.marca}", EntradaDocumento(ident, antes=copy.deepcopy(obj),
                                                                         depois=depois))
    novos = _medidas_das_dobras_novas(doc, obj, novo, dobras) if dobras else []
    if novos:
        dif = replace(dif, criados=tuple(EntradaDocumento(o.id, len(doc.objetos) + k, objeto=o)
                                         for k, o in enumerate(novos)))
    return dif


def _medidas_das_dobras_novas(doc, obj, novo, dobras) -> list:
    """A medida do trecho criado pela dobra nova (pedido do Eng. Rodrigo, 24/11/2026: «ao criar uma dobra, o
    comprimento da dobra não aparece»): no formato do TQS as medidas dos trechos são textos soltos do conjunto do
    ferro; o trecho novo ganha o dele, do lado de fora da forma, no nível e na altura das outras palavras do ferro."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    if fd.formato_dos_ferros(doc) != fd.FORMATO_TQS or novo.cotas_trechos:
        return []
    n_ini = sum(1 for d in dobras if d[0] == "inicio")
    n_fim = sum(1 for d in dobras if d[0] == "fim")
    ult = len(novo.pontos) - 1
    novos_trechos = set(range(n_ini)) | set(range(ult - n_fim, ult))
    from estructo.desenho import forma_ferro as ff
    medidas = {t.indice: t for t in ff.trechos(novo) if not t.gancho}
    textos = fd.textos_das_cotas(novo, float(doc.escala))
    ch = chaves_do_conjunto(obj)
    irmaos = [o for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto" and o.anotacao.texto
              and (chaves_do_conjunto(o) == ch if ch else False)]
    nivel = irmaos[0].nivel if irmaos else obj.nivel
    mm = float(doc.escala) / 1000.0
    saida = []
    for indice, t in zip(sorted(medidas), textos):
        if indice not in novos_trechos:
            continue
        altura = float(irmaos[0].anotacao.altura_texto) if irmaos else float(t.altura_texto)
        w = largura_do_texto(t.texto, altura) * mm
        ux, uy = math.cos(t.angulo), math.sin(t.angulo)
        cx, cy = t.pontos[0]
        an = copy.deepcopy(t)
        an.altura_texto = altura
        an.pontos = [(cx - ux * w / 2, cy - uy * w / 2)]      # a âncora do texto solto é o começo da base
        if irmaos:
            an.fonte = irmaos[0].anotacao.fonte
        saida.append(dd.ObjetoDesenho(nivel, anotacao=an, conjunto=obj.conjunto))
    return saida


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
        if depois.ferro.faixa and not novo.ferro.faixa:          # o croqui de uma faixa diz as barras dela (TK.4e)
            from estructo.desenho import ferro_desenho as fdz
            novo.ferro.quantidade = fdz.quantidade_total(depois.ferro)
        novo.ferro.pontos = [(x + dx, y + dy) for x, y in depois.ferro.pontos]
        if novo != par:
            extras.append(EntradaDocumento(par.id, antes=copy.deepcopy(par), depois=novo))
            mexidos.add(par.id)
    if not extras:
        return dif
    return dataclasses.replace(dif, alterados=tuple(dif.alterados) + tuple(extras))


def _com_chamada(doc: dd.DocumentoDesenho, dif: DiferencaDocumento) -> DiferencaDocumento:
    """A chamada escrita em textos soltos (pilar: «6 N1 ø 10») com a posição, a quantidade e a bitola novas do ferro."""
    from estructo.desenho import pecas_do_ferro as pf
    entradas = {e.id: e for e in dif.alterados}
    fora = {e.id for e in dif.apagados}
    for e in dif.alterados:
        if e.antes is None or e.depois is None or e.antes.ferro is None or e.depois.ferro is None:
            continue
        atuais = {k: x.depois for k, x in entradas.items() if x.depois is not None}
        for k, d in pf.textos_da_chamada(doc, e.antes, e.depois, atuais).items():
            if k not in fora:
                antes = entradas[k].antes if k in entradas else next(o for o in doc.objetos if o.id == k)
                entradas[k] = EntradaDocumento(k, antes=copy.deepcopy(antes), depois=d)
    return dataclasses.replace(dif, alterados=tuple(entradas.values()))


def _posicao_nova_se_repetida(doc: dd.DocumentoDesenho, dif: DiferencaDocumento) -> DiferencaDocumento:
    """Revisão do editor (decisão do Eng. Rodrigo, 27/11/2026: «vira posição nova»): a barra editada de uma posição
    repetida (o N1 das duas pontas da viga, o N4 de cada lance) que muda de forma, bitola, aço ou comprimento fica com
    a próxima N livre; as outras barras da posição ficam como estavam. Antes a edição mantinha a marca e a tabela
    juntava as duas com o C da maior (V2: C=102 desenhado, 162 na tabela). Vale para barra longitudinal; o estribo, o
    croqui e as faixas dele são uma peça só. A chamada (palavras centradas no trecho mais longo) e o conjunto da
    barra vão para a posição nova; o ferro vinculado (vista e cópia cotada) vai junto, com a mesma N."""
    from estructo.desenho import ferro_desenho as fdz
    entradas = {e.id: e for e in dif.alterados}
    candidatos = [e for e in dif.alterados
                  if e.antes is not None and e.depois is not None and e.antes.ferro is not None
                  and e.depois.ferro is not None and e.antes.ferro.marca
                  and e.depois.ferro.marca == e.antes.ferro.marca
                  and not fdz.e_estribo(e.antes.ferro) and not fdz.e_estribo(e.depois.ferro)]
    if not candidatos:
        return dif
    chaves: dict = {}

    def chave(o):
        if o.id not in chaves:
            try:
                chaves[o.id] = _chave_do_ferro(o.ferro)
            except ValueError:
                chaves[o.id] = None
        return chaves[o.id]
    proxima = max((int(o.ferro.marca or 0) for o in doc.objetos if o.ferro is not None), default=0) + 1
    novas: dict = {}
    trocados = []
    for e in candidatos:
        m = int(e.antes.ferro.marca)
        ka = chave(e.antes)
        if ka is None or _chave_do_ferro(e.depois.ferro) == ka:
            continue
        iguais = [o for o in doc.objetos if o.ferro is not None and o.id not in entradas and o.ferro.marca == m
                  and not fdz.e_estribo(o.ferro) and chave(o) == ka]
        if not iguais:
            continue
        n = novas.setdefault(m, proxima + len(novas))
        trocados.append((e, m, n))
    if not trocados:
        return dif
    por_id = {o.id: o for o in doc.objetos}
    extras = {}

    def renumerar(obj, m, n):
        if obj.ferro is not None:
            obj.ferro.marca = n
        ch = chaves_do_conjunto(obj)
        if f"N{m}" in ch:
            obj.conjunto = chave_conjunto(*[f"N{n}" if k == f"N{m}" else k
                                            for k in (obj.conjunto or "").split(SEPARADOR_CONJUNTO)])
        if obj.anotacao is not None and obj.anotacao.texto:
            obj.anotacao.texto = re.sub(rf"\bN{m}\b", f"N{n}", obj.anotacao.texto)
    for e, m, n in trocados:
        renumerar(e.depois, m, n)
        pts = [tuple(map(float, q)) for q in e.antes.ferro.pontos]
        if len(pts) < 2:
            continue
        i = _trecho_mais_longo(pts)
        a, b = pts[i], pts[i + 1]
        la = math.dist(a, b)
        if la < 1e-9:
            continue
        u = ((b[0] - a[0]) / la, (b[1] - a[1]) / la)
        meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        # só para achar as palavras da chamada da barra (o deslocamento de teste não vale)
        from estructo.desenho import pecas_do_ferro as pf
        da_chamada = [o for linha in pf.linhas_da_chamada(doc, e.antes) for o in linha]      # a da seção também (T.7b)
        centrados = _textos_centrados(doc, meio, (meio[0] + 1.0, meio[1]), u, e.id)
        for t in {t.id: t for t in (*centrados, *da_chamada)}.values():
            if t.id in entradas:
                renumerar(entradas[t.id].depois, m, n)
            elif t.id not in extras:
                depois = copy.deepcopy(por_id[t.id])
                renumerar(depois, m, n)
                extras[t.id] = EntradaDocumento(t.id, antes=copy.deepcopy(por_id[t.id]), depois=depois)
    texto = ", ".join(f"N{m} → N{n}" for m, n in novas.items())
    return dataclasses.replace(dif, descricao=f"{dif.descricao} (posição nova: {texto})",
                               alterados=tuple(dif.alterados) + tuple(extras.values()))


def mover_vertice(doc, *args, **kwargs) -> DiferencaDocumento:
    """`_mover_vertice_so` e o ferro vinculado junto (`_com_vinculo`)."""
    try:
        from estructo.pilares.redesenhar_corte import recusar_no_grupo
        dif = _posicao_nova_se_repetida(doc, _com_vinculo(doc, _mover_vertice_so(doc, *args, **kwargs)))
        recusar_no_grupo(doc, dif)            # T.7l
        return dif
    except ValueError as erro:                       # ComandoRecusado é um ValueError
        # revisão de 27/11/2026: a ponta levada ao próprio vértice vizinho (snap no fim da dobra) deixava o trecho sem
        # comprimento e o erro do Python escapava da ferramenta; é uma recusa como as outras, em palavras simples
        if "repetidos" in str(erro):
            raise ComandoRecusado("a ponta caiu sobre o vértice vizinho: um trecho do ferro ficaria sem comprimento") \
                from erro
        if isinstance(erro, ComandoRecusado):
            raise
        raise ComandoRecusado(str(erro)) from erro


mover_vertice.__doc__ = (_mover_vertice_so.__doc__ or "") + "\n\n    O ferro vinculado (vista na elevação ou cópia cotada) acompanha."


def _com_corte(doc, dif: DiferencaDocumento) -> DiferencaDocumento:
    """T.7i: no detalhe do pilar, o corte da seção acompanha a quantidade e a bitola da barra."""
    if doc.tipo != "armadura_pilar":
        return dif
    from estructo.pilares.redesenhar_corte import acompanhar_ferro
    return acompanhar_ferro(doc, dif)


def editar_ferro(doc, *args, **kwargs) -> DiferencaDocumento:
    """`_editar_ferro_so`, o ferro vinculado (`_com_vinculo`), a chamada (`_com_chamada`) e o corte do pilar juntos."""
    return _com_corte(doc, _posicao_nova_se_repetida(doc, _com_chamada(doc, _com_vinculo(doc, _editar_ferro_so(doc, *args, **kwargs)))))


editar_ferro.__doc__ = (_editar_ferro_so.__doc__ or "") + "\n\n    O ferro vinculado (vista na elevação ou cópia cotada) acompanha."


def editar_forma_ferro(doc, *args, **kwargs) -> DiferencaDocumento:
    """`_editar_forma_ferro_so`, o ferro vinculado (`_com_vinculo`), a chamada (`_com_chamada`) e o corte do pilar juntos."""
    return _com_corte(doc, _editar_forma_com_chamada(doc, *args, **kwargs))


def _editar_forma_com_chamada(doc, *args, **kwargs) -> DiferencaDocumento:
    return _posicao_nova_se_repetida(doc, _com_chamada(doc, _com_vinculo(doc,
                                                                        _editar_forma_ferro_so(doc, *args, **kwargs))))


editar_forma_ferro.__doc__ = (_editar_forma_ferro_so.__doc__ or "") + "\n\n    O ferro vinculado (vista na elevação ou cópia cotada) acompanha."


def dobras_do_ferro(f) -> list[int]:
    """Os trechos das pontas que são dobras (pernas): o primeiro e o último, quando não são o trecho mais longo (o
    corpo) nem do gancho da norma. Ferro reto ou fechado: nenhum."""
    from estructo.desenho import forma_ferro as ff
    if f.fechada:
        return []
    ts = ff.trechos(f)
    if len(ts) < 2:
        return []
    corpo = max(ts, key=lambda t: t.medida_cm).indice
    return [t.indice for t in (ts[0], ts[-1]) if t.indice != corpo and not t.gancho]


# pedidos do Eng. Rodrigo (23/11/2026 19h38): «mudar o espaçamento deve fazer a quantidade ser automaticamente
# recalculada» e «mudar a quantidade de ferros define automaticamente o espaçamento». A largura que as barras cobrem
# fica a mesma: n·s constante (a regra com que a faixa foi contada, a do gerador ou teto(L/s) + 1, fica embutida no
# produto); a quantidade arredonda para cima e o espaçamento para baixo, de 0,5 cm em 0,5 cm (nunca menos aço).
PASSO_ESPACAMENTO = 0.005


def _faixa_n_s(f) -> tuple[int, float]:
    from estructo.desenho.ferro_desenho import faixa_de
    fx = faixa_de(f)
    return int(fx.quantidade), float(fx.espacamento)


def espacamento_da_faixa(doc: dd.DocumentoDesenho, ident: str, espacamento: float) -> DiferencaDocumento:
    """Novo espaçamento (m) da faixa do ferro; a quantidade é recalculada: teto(n·s / s_novo)."""
    o = next((x for x in doc.objetos if x.id == ident), None)
    if o is None or o.ferro is None or o.ferro.faixa is None:
        raise ComandoRecusado("escolha um ferro com faixa")
    s_novo = float(espacamento)
    if not math.isfinite(s_novo) or s_novo <= 0:
        raise ComandoRecusado("espaçamento deve ser positivo")
    n, s = _faixa_n_s(o.ferro)
    q = max(1, math.ceil(n * s / s_novo - 1e-9))
    fx = o.ferro.faixa
    return replace(editar_ferro(doc, ident, faixa=[fx[0], fx[1], s_novo, q]), descricao="Espaçamento da faixa")


def quantidade_da_faixa(doc: dd.DocumentoDesenho, ident: str, quantidade: int) -> DiferencaDocumento:
    """Nova quantidade de barras da faixa do ferro; o espaçamento é recalculado: n·s / n_novo, para baixo em 0,5 cm."""
    o = next((x for x in doc.objetos if x.id == ident), None)
    if o is None or o.ferro is None or o.ferro.faixa is None:
        raise ComandoRecusado("escolha um ferro com faixa")
    if isinstance(quantidade, bool) or int(quantidade) != quantidade or int(quantidade) < 1:
        raise ComandoRecusado("quantidade deve ser inteiro positivo")
    q = int(quantidade)
    n, s = _faixa_n_s(o.ferro)
    s_novo = math.floor(n * s / q / PASSO_ESPACAMENTO + 1e-9) * PASSO_ESPACAMENTO
    if s_novo <= 0:
        raise ComandoRecusado(f"{q} barras não cabem na faixa com espaçamento de pelo menos 0,5 cm")
    fx = o.ferro.faixa
    return replace(editar_ferro(doc, ident, faixa=[fx[0], fx[1], round(s_novo, 6), q]),
                   descricao="Quantidade da faixa")


def editar_ferros(doc: dd.DocumentoDesenho, ids: Iterable[str], bitola: float | None = None,
                  dobra_cm: float | None = None) -> DiferencaDocumento:
    """Vários ferros escolhidos, uma propriedade para todos (pedido do Eng. Rodrigo, 23/11/2026: «bitola e comprimento
    das dobras podem ser aplicados aos ferros selecionados»): a bitola nova (o gancho da norma se refaz) e/ou a medida
    externa das dobras das pontas (`dobras_do_ferro`), ferro a ferro pelo `editar_forma_ferro` (o vinculado vai junto),
    num passo só de desfazer. O ferro em que a mudança não cabe fica como está; nenhum mudou: recusa com o motivo."""
    ferros = [o for o in doc.objetos if o.id in set(ids) and o.ferro is not None]
    if not ferros:
        raise ComandoRecusado("Selecione os ferros")
    alterados: dict = {}
    motivos = []
    for o in ferros:
        kw = {}
        if bitola is not None:
            kw["bitola"] = float(bitola)
        if dobra_cm is not None:
            medidas = {i: float(dobra_cm) for i in dobras_do_ferro(o.ferro)}
            if medidas:
                kw["medidas"] = medidas
        if not kw:
            continue
        try:
            dif = _editar_forma_com_chamada(doc, o.id, **kw)
        except ComandoRecusado as erro:
            motivos.append(f"N{o.ferro.marca}: {erro}")
            continue
        for e in dif.alterados:
            alterados.setdefault(e.id, e)
    if not alterados:
        if motivos:
            raise ComandoRecusado(motivos[0])
        return DiferencaDocumento("Editar ferros", doc.id)
    return _com_corte(doc, _posicao_nova_se_repetida(doc, DiferencaDocumento(f"Editar {len(ferros)} ferros", doc.id,
                                                                             alterados=tuple(alterados.values()))))


# --- faixa vazia e «Adicionar à faixa» (pedido do Eng. Rodrigo, 23/11/2026 12h35–12h36) --------------------------------
# «O botão adicionar faixa pode adicionar uma faixa vazia (igual uma cota). Ao clicar com o direito em um ferro ou
# estribo, pode-se escolher a opção: adicionar à faixa. Ao clicar nessa opção, selecionar a faixa vazia (ou existente)
# faz com que o ferro seja atribuído àquela faixa»; «para isso o ferro deve possuir espaçamento definido».
# A faixa vazia é uma polilinha no desenho da faixa de cota: tique a 45° numa ponta, a linha, tique na outra
# (tique-ida-volta: [a−d, a+d, a, b, b+d, b−d], d = metade do tique). Atribuída a um ferro, ela vira a faixa dele e sai do
# desenho; atribuída a faixa de outro ferro, o ferro conta as barras nela sem desenhá-la de novo (`faixa_desenhada`
# falso, como o grampo na faixa do estribo).
TIQUE_FAIXA_MM = 1.5               # meio tique da faixa vazia, em mm de papel


TIQUE_FAIXA_ESTRIBO_MM = 2.0       # meio traço da faixa vazia como a dos estribos (perpendicular, mm de papel)


def primitiva_faixa_vazia(a, b, escala: float, seta: bool = False, como_estribos: bool = False) -> Primitiva:
    """A faixa vazia: linha com tique a 45° nas pontas (como a faixa dos estribos) ou, com `seta` (planta de lajes,
    pedido do Eng. Rodrigo, 23/11/2026 19h33: «mesmo formato da faixa dos ferros, linha verde com seta aberta»), com a
    seta aberta da faixa dos ferros (`ferro_desenho.seta_aberta`), numa polilinha só: ramo, ponta, ramo, ponta, outra
    ponta, ramo, ponta, ramo."""
    a, b = tuple(map(float, a)), tuple(map(float, b))
    if math.dist(a, b) <= 1e-9:
        raise ComandoRecusado("a faixa precisa de duas pontas diferentes")
    if seta:
        from estructo.desenho.ferro_desenho import seta_aberta
        mm = float(escala) / 1000.0
        u = ((b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b))
        (_, wa1), (_, wa2) = seta_aberta(a, (-u[0], -u[1]), mm)
        (_, wb1), (_, wb2) = seta_aberta(b, u, mm)
        return Primitiva("Polilinha", [wa1, a, wa2, a, b, wb1, b, wb2])
    ux, uy = (b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b)
    if como_estribos:
        # pedido do Eng. Rodrigo (24/11/2026 22h42): «o botão de adicionar faixa deve criar uma faixa igual à de
        # estribos, mas vazia»: no detalhe de viga e pilar (formato TQS), o traço das pontas cruza a linha em
        # perpendicular, como as pontas da faixa dos estribos da viga (`viga_desenho._faixa_estribo`)
        h = TIQUE_FAIXA_ESTRIBO_MM * float(escala) / 1000.0
        d = (-uy * h, ux * h)
    else:
        h = TIQUE_FAIXA_MM * float(escala) / 1000.0
        d = (h * (ux - uy) / math.sqrt(2), h * (uy + ux) / math.sqrt(2))       # 45° da linha
    return Primitiva("Polilinha", [(a[0] - d[0], a[1] - d[1]), (a[0] + d[0], a[1] + d[1]), a, b,
                                   (b[0] + d[0], b[1] + d[1]), (b[0] - d[0], b[1] - d[1])])


PREFIXO_FAIXA_VAZIA = "faixa:"          # + id da polilinha: os círculos da faixa vazia andam com ela (24/11 23h12)


def objetos_da_faixa_vazia(a, b, escala: float, nivel: int, seta: bool = False,
                           como_estribos: bool = False) -> list:
    """Os objetos da faixa vazia: a polilinha (`primitiva_faixa_vazia`) e, como a faixa dos estribos no formato TQS
    (pedido do Eng. Rodrigo, 24/11/2026 23h12: «falta os dois círculos concêntricos na extremidade»), os dois círculos
    concêntricos de cada ponta (`ferro_desenho.FAIXA_TQS_RAIOS_MM`), no mesmo conjunto da polilinha."""
    from estructo.desenho.ferro_desenho import FAIXA_TQS_ALEM_MM, FAIXA_TQS_RAIOS_MM
    linha = dd.ObjetoDesenho(nivel, primitiva=primitiva_faixa_vazia(a, b, escala, seta, como_estribos))
    if not como_estribos:
        return [linha]
    linha.conjunto = PREFIXO_FAIXA_VAZIA + linha.id
    mm = float(escala) / 1000.0
    a, b = tuple(map(float, a)), tuple(map(float, b))
    u = ((b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b))
    e = FAIXA_TQS_ALEM_MM * mm                       # a linha passa 1,8 mm das pontas, como a dos estribos
    alem = [dd.ObjetoDesenho(nivel, primitiva=Primitiva("Linha", [p, (p[0] + sg * u[0] * e, p[1] + sg * u[1] * e)]),
                             conjunto=linha.conjunto) for p, sg in ((a, -1.0), (b, 1.0))]
    circulos = [dd.ObjetoDesenho(nivel, primitiva=Primitiva("Círculo", [p], raio=r * mm), conjunto=linha.conjunto)
                for p in (a, b) for r in FAIXA_TQS_RAIOS_MM]
    return [linha, *circulos, *alem]


def da_mesma_faixa_vazia(doc: dd.DocumentoDesenho, ids) -> list[str]:
    """Os ids e os objetos da faixa vazia de algum deles (polilinha e círculos), na ordem do documento."""
    chaves = {o.conjunto for o in doc.objetos if o.id in set(ids) and (o.conjunto or "").startswith(PREFIXO_FAIXA_VAZIA)}
    if not chaves:
        return list(ids)
    return list(dict.fromkeys([*ids, *(o.id for o in doc.objetos if o.conjunto in chaves)]))


def pontas_da_faixa_vazia(o) -> tuple | None:
    """(a, b) da faixa vazia desenhada por `primitiva_faixa_vazia`; outro objeto, None."""
    p = getattr(o, "primitiva", None)
    if p is None or p.tipo != "Polilinha" or p.fechada or len(p.pontos) not in (6, 8):
        return None
    q = [tuple(map(float, x)) for x in p.pontos]
    if len(q) == 8:                                   # com seta aberta: ramo, a, ramo, a, b, ramo, b, ramo
        a, b = q[1], q[4]
        if (math.dist(a, b) <= 1e-9 or math.dist(q[3], a) > 1e-9 or math.dist(q[6], b) > 1e-9
                or min(math.dist(q[0], a), math.dist(q[2], a), math.dist(q[5], b), math.dist(q[7], b)) <= 1e-9):
            return None
        return a, b
    a, b = q[2], q[3]
    if math.dist(a, b) <= 1e-9:
        return None
    meio = lambda m, n: ((m[0] + n[0]) / 2, (m[1] + n[1]) / 2)
    if math.dist(meio(q[0], q[1]), a) > 1e-9 or math.dist(meio(q[4], q[5]), b) > 1e-9:
        return None
    if math.dist(q[0], q[1]) <= 1e-9 or abs(math.dist(q[0], q[1]) - math.dist(q[4], q[5])) > 1e-9:
        return None
    return a, b


def espacamento_do_ferro(f) -> float | None:
    """O espaçamento (m) que o ferro já tem: o da faixa dele ou o «C/» da chamada; None se nenhum."""
    if f.faixa is not None:
        return float(f.faixa[2])
    s = getattr(f, "espacamento_chamada", None)
    return float(s) if s else None


def atribuir_faixa(doc: dd.DocumentoDesenho, ferro_id: str, alvo_id: str) -> DiferencaDocumento:
    """O ferro passa à faixa do alvo: a faixa vazia (que sai do desenho) ou a faixa de outro ferro (o ferro conta as
    barras nela sem redesenhar a linha). O espaçamento é o do ferro; sem espaçamento, recusa."""
    objetos = {o.id: o for o in doc.objetos}
    o, alvo = objetos.get(ferro_id), objetos.get(alvo_id)
    if o is None or o.ferro is None:
        raise ComandoRecusado("escolha um ferro para pôr na faixa")
    if alvo is None or alvo.id == ferro_id:
        raise ComandoRecusado("clique numa faixa vazia ou na faixa de outro ferro")
    _recusar_longitudinal_na_faixa(doc, o)
    s = espacamento_do_ferro(o.ferro)
    if s is None or s <= 0:
        raise ComandoRecusado(f"N{o.ferro.marca}: defina o espaçamento do ferro antes de pô-lo numa faixa")
    pontas = pontas_da_faixa_vazia(alvo)
    if pontas is not None:
        dif = editar_ferro(doc, ferro_id, faixa=[tuple(pontas[0]), tuple(pontas[1]), s], faixa_desenhada=True)
        saem = set(da_mesma_faixa_vazia(doc, [alvo_id]))          # a polilinha e os círculos dela
        return replace(dif, descricao="Adicionar à faixa",
                       apagados=(*dif.apagados, *(EntradaDocumento(x.id, k, copy.deepcopy(x))
                                                  for k, x in enumerate(doc.objetos) if x.id in saem)))
    if alvo.ferro is None or alvo.ferro.faixa is None:
        raise ComandoRecusado("clique numa faixa vazia ou na faixa de outro ferro")
    fx = alvo.ferro.faixa
    return replace(editar_ferro(doc, ferro_id, faixa=[tuple(map(float, fx[0])), tuple(map(float, fx[1])), s],
                                faixa_desenhada=False), descricao="Adicionar à faixa")


DOCUMENTOS_SO_ESTRIBO_NA_FAIXA = ("armadura_viga", "armadura_pilar")


def aceita_faixa(doc: dd.DocumentoDesenho, o) -> bool:
    """Pedidos do Eng. Rodrigo (24/11/2026 23h21 e 23h22): no detalhe de viga e de pilar, a barra longitudinal GERADA
    pelo dimensionamento (objeto do gerador, `aplicacao["objetos"]`) não vai para uma faixa (não faz sentido
    distribuí-la); estribos e grampos sim, e o ferro criado no editor também. Nos outros detalhes, qualquer ferro."""
    if doc.tipo not in DOCUMENTOS_SO_ESTRIBO_NA_FAIXA or o.ferro is None:
        return True
    from estructo.desenho.ferramentas_ferro import categoria_do_ferro
    if categoria_do_ferro(doc, o.ferro) in ("estribo", "grampo"):
        return True
    return o.id not in set((doc.aplicacao or {}).get("objetos") or ())


def _recusar_longitudinal_na_faixa(doc, o) -> None:
    if not aceita_faixa(doc, o):
        raise ComandoRecusado(f"N{o.ferro.marca}: a barra longitudinal do dimensionamento não vai para uma faixa (na "
                              f"viga e no pilar, só estribos, grampos e ferros criados no editor)")


def faixa_perto(doc: dd.DocumentoDesenho, ponto, raio: float, fora=()) -> str | None:
    """O id da faixa (vazia ou de ferro) a até `raio` do ponto, a mais perto."""
    melhor = None
    for o in doc.objetos:
        if o.id in fora:
            continue
        pontas = pontas_da_faixa_vazia(o)
        if pontas is None and o.ferro is not None and o.ferro.faixa is not None and o.ferro.faixa_desenhada:
            pontas = (tuple(map(float, o.ferro.faixa[0])), tuple(map(float, o.ferro.faixa[1])))
        if pontas is None:
            continue
        d = _dist_ao_trecho(tuple(map(float, ponto)), *pontas)
        if d <= raio and (melhor is None or d < melhor[0]):
            melhor = (d, o.id)
    return None if melhor is None else melhor[1]


def duplicar_ferros(doc: dd.DocumentoDesenho, ids: Iterable[str], dx: float, dy: float) -> DiferencaDocumento:
    """«Duplicar ferro» (pedido do Eng. Rodrigo, 23/11/2026 12h58): cópia deslocada dos ferros escolhidos, cada uma
    com uma posição nova (a maior N do documento mais 1, em ordem) e sem vínculo com a vista do original; a chamada e a
    faixa vêm junto, porque saem do próprio ferro."""
    ferros = [k for k in dict.fromkeys(ids) if any(o.id == k and o.ferro is not None for o in doc.objetos)]
    if not ferros:
        raise ComandoRecusado("Selecione o ferro para duplicar")
    dif = copiar(doc, ferros, dx, dy, descricao="Duplicar ferro")
    proxima = max((int(o.ferro.marca or 0) for o in doc.objetos if o.ferro is not None), default=0) + 1
    from estructo.modelo.comandos import _transladar
    objetos = {o.id: o for o in doc.objetos}
    criados, textos = [], []
    for k, (ident, e) in enumerate(zip(ferros, dif.criados)):
        novo = copy.deepcopy(e.objeto)
        antiga, nova = int(novo.ferro.marca or 0), proxima + k
        novo.ferro.marca = nova
        novo.ferro.vinculo = ""
        criados.append(novo)
        # a chamada solta do detalhe (as palavras «2», «N1», «ø 16» e «C=154» centradas no trecho reto) vem junto,
        # com a posição nova
        pts = [tuple(map(float, q)) for q in objetos[ident].ferro.pontos]
        if len(pts) >= 2:
            i = _trecho_mais_longo(pts)
            a0, a1 = pts[i], pts[i + 1]
            la = math.dist(a0, a1)
            if la > 1e-9:
                u = ((a1[0] - a0[0]) / la, (a1[1] - a0[1]) / la)
                meio = ((a0[0] + a1[0]) / 2, (a0[1] + a1[1]) / 2)
                for t in _textos_centrados(doc, meio, (meio[0] + dx, meio[1] + dy), u, ident):
                    c = copy.deepcopy(objetos[t.id])
                    c.id = dd._novo_id()
                    c.anotacao.id = dd._novo_id()
                    c.conjunto = novo.conjunto              # a chamada copiada é do ferro novo
                    _transladar(c.anotacao, float(dx), float(dy))
                    if antiga and c.anotacao.texto:
                        c.anotacao.texto = re.sub(rf"\bN{antiga}\b", f"N{nova}", c.anotacao.texto)
                    textos.append(c)
    n0 = len(doc.objetos)
    return replace(dif, criados=tuple(EntradaDocumento(o.id, n0 + k, o) for k, o in enumerate(criados + textos)))


# --- cota da ponta do ferro de laje (D-516, pedido do Eng. Rodrigo, 24/11/2026: «faça», como o TQS) ------------------
def cotas_da_ponta(doc: dd.DocumentoDesenho, ferro_id: str) -> list:
    return [o for o in doc.objetos if o.anotacao is not None
            and getattr(o.anotacao, "nome", "") == PREFIXO_COTA_PONTA + ferro_id]


def cotar_ponta(doc: dd.DocumentoDesenho, ferro_id: str, ponto, referencia) -> DiferencaDocumento:
    """«Cotar ponta do ferro»: a cota da ponta do trecho reto (a mais perto de `ponto`) até a `referencia`, no nível do
    ferro e do conjunto dele, ligada a ele (sai com o Delete do ferro); o ferro fica com `cotar_ponta`. Num passo só."""
    from estructo.lajes import ferro_laje as fl
    (_k, obj), = _escolhidos(doc, [ferro_id])
    if obj.ferro is None:
        raise ComandoRecusado("Cotar ponta: escolha um ferro")
    try:
        cota = fl.cota_da_ponta(obj.ferro, ponto, referencia, int(doc.escala))
    except ValueError as erro:
        raise ComandoRecusado(f"Cotar ponta: {erro}") from erro
    cota.nome = PREFIXO_COTA_PONTA + ferro_id
    novo = dd.ObjetoDesenho(obj.nivel, anotacao=cota, conjunto=obj.conjunto)
    criados = (EntradaDocumento(novo.id, len(doc.objetos), novo),)
    alterados = ()
    if not obj.ferro.cotar_ponta:
        depois = copy.deepcopy(obj)
        depois.ferro.cotar_ponta = True
        alterados = (EntradaDocumento(obj.id, antes=copy.deepcopy(obj), depois=depois),)
    return DiferencaDocumento("Cotar ponta do ferro", doc.id, criados=criados, alterados=alterados)


def descotar_ponta(doc: dd.DocumentoDesenho, ferro_id: str) -> DiferencaDocumento:
    """«Cotar ponta do ferro» desmarcado na janela do ferro (o TQS só desliga por ali): as cotas da ponta saem."""
    saem = [(k, o) for k, o in enumerate(doc.objetos) if o in cotas_da_ponta(doc, ferro_id)]
    return DiferencaDocumento("Tirar a cota da ponta", doc.id,
                              apagados=tuple(EntradaDocumento(o.id, k, o) for k, o in saem))
