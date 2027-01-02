"""Desenhos de fabricação e montagem do edifício metálico (MET.22). Sem Qt.

No padrão dos projetos de estrutura metálica do escritório (pedido do Eng. Rodrigo de 25/12/2026). Montagem: locação dos pilares com as
bases, planta de cada pavimento e elevação de cada eixo, com as marcas e as chamadas dos detalhes. Bases e ligações, em planta e em vista.
Conjuntos: a vista de cima, a elevação e os cortes de cada peça, com as cotas acumuladas. Chapas uma a uma e a lista de material. As peças
vêm de `aco.fabricacao`; documento «estrutura_metalica», pasta «Estrutura metálica» do edifício.

Medidas escritas em mm e níveis em m. As coordenadas do documento são em m de peça; o que sai noutra escala é multiplicado por `k`.
"""
from __future__ import annotations

import copy
import math
from collections import Counter
from dataclasses import dataclass, field, replace
from functools import cached_property
from itertools import pairwise
from types import SimpleNamespace

import numpy as np

from estructo.aco import fabricacao as fb
from estructo.aco import gabarito_tubo as gt
from estructo.aco import numeracao as nu
from estructo.aco import pecas_exatas as px
from estructo.aco.conjuntos_soldados import faces_do_perfil
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_verificadas as lv
from estructo.aplicacoes import listas_aco as li
from estructo.aplicacoes import metalica_bases as mb
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_chumbador as mcb
from estructo.aplicacoes import metalica_conjuntos as mj
from estructo.aplicacoes import metalica_criadas as mk
from estructo.aplicacoes import metalica_elevacoes as me
from estructo.aplicacoes import metalica_escala as ms
from estructo.aplicacoes import metalica_deck_detalhes as dt
from estructo.aplicacoes import metalica_gabarito as mg
from estructo.aplicacoes import metalica_fixacoes_tipicas as ft
from estructo.aplicacoes import metalica_ligacoes as ml
from estructo.aplicacoes import metalica_ligacoes_lidas as ll
from estructo.aplicacoes import metalica_nomes as nm
from estructo.aplicacoes import metalica_nos as mn
from estructo.aplicacoes import metalica_pilar as mpl
from estructo.aplicacoes import metalica_plantas as mp
from estructo.aplicacoes import metalica_parafusos as mpf
from estructo.aplicacoes import metalica_perfis_dos_conjuntos as mpc
from estructo.aplicacoes import metalica_quadrantes as mq
from estructo.aplicacoes import metalica_trelica as mt
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes import metalica_steel_deck as dk
from estructo.aplicacoes import metalica_telhamento as mtl
from estructo.aplicacoes import metalica_viga_mista as vm
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.metalica_folha import (
    CHAPAS,
    CONJUNTOS,
    ESCALA_DA_LISTA,
    ESCALAS_DE_PECA,
    GABARITO,
    ITEM,
    LIGACOES,
    LINHA_MM,
    LISTAS,
    N_CHAPA,
    N_EIXO,
    N_MARCA,
    N_OCULTA,
    N_PERFIL,
    N_QUADRO,
    N_SUBTITULO,
    PECA_MM,
    QUADRO,
    SUBTITULO_MM,
    TIPO,
    TRACO_PONTO,
    _dec,
    _documento,
    _eixos,
    _escala,
    _Folha,
    _largura,
    _mm,
    _Obra,
    _tracejar,
    _unicos,
)
from estructo.aplicacoes.sapata_desenho import N_TITULO
from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import folha as fl
from estructo.desenho import verificacao as vf
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import documentos_sob_demanda as sob_demanda
from estructo.modelo import fechamentos
from estructo.modelo import ligacoes_iguais as lgi
from estructo.modelo import lotes_aco as la
from estructo.modelo import marcas_fixas as mf
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import vigas_mistas
from estructo.unidades import KN_POR_TF


def _criterio(edificio, criterios, chave: str):
    from estructo.criterios import valor_efetivo
    return valor_efetivo(chave, criterios, edificio.norma, edificio=edificio.id).valor


def _obra(edificio, criterios, f: fb.Fabricacao) -> _Obra:
    return _Obra(edificio, f, fb.regras(edificio, criterios), {}, _eixos(edificio, f), criterios)


def _escalas(edificio, criterios) -> dict:
    """As preferidas dos pilares e das vigas."""
    return {k: int(_criterio(edificio, criterios, f"metalicas_detalhe_escala_{k}")) for k in ("pilar", "viga")}


@dataclass
class Obra:
    """A estrutura montada uma vez, para os desenhos, a prévia das vistas e a lista do «Gerar detalhamento»."""
    o: _Obra
    niveis: list
    torres: list
    ligacoes: list
    bases: list
    lugares: list                 # metalica_criadas.Lugar de cada nó
    verificadas: dict             # {detalhe: ligacoes_verificadas.Verificacao} (MET.22c)
    lajes: list                   # AS.9j: as áreas de steel deck, `armadura_laje_mista.DaArea`
    telhas: list                  # AS.9b: as macros de telha e de painel, `metalica_telhamento.DaMacro`
    nomes: nm.Nomes = field(default_factory=nm.Nomes)
    lidas: list = field(default_factory=list)                # AS.2y: as ligações do modelo de fabricação, `metalica_ligacoes_lidas.Tipo`

    @cached_property
    def chumbadores(self) -> list:
        return mcb.formas(self.bases, self.o.f.parafusos)

    @property
    def cena(self) -> mc.Cena:
        return self.o.cena


def montar(edificio, criterios=(), f: fb.Fabricacao | None = None, modelo: str = "", do_zero: bool = False) -> Obra | None:
    """None: o edifício ainda não tem peças de aço. `modelo`: a chave do pórtico, para saber se as ligações dimensionadas estão em dia. `do_zero`:
    sem os nomes guardados dos nós (AS.2b)."""
    f = f or fb.fabricacao(edificio, criterios)
    if not f.marcas:
        return None
    com_as_tipicas = f.edificio or edificio                                  # MET.28d: as que só a fabricação e as pranchas veem
    o = _obra(com_as_tipicas, criterios, f)
    o.cantos = frozenset(il.cantos_aceitos(SimpleNamespace(criterios=criterios), edificio, modelo or il.SEM_CHAVE))
    cena = o.cena = mc.montar(com_as_tipicas, f, o.r)
    niveis = mp.niveis(edificio, cena)
    torres = me.torres(cena, niveis)
    ligacoes = ml.detalhes(mc.nos(cena), len(torres) + 1)
    bases = mb.bases(cena)
    nomes = nm.fixar(edificio, torres, ligacoes, bases, do_zero)                     # AS.2b
    mn.nomear(cena, ligacoes)
    lidas = ll.detalhes(cena, ligacoes, max((d.numero for d in ligacoes), default=len(torres)) + 1)
    o.escalas = ms.escolhidas(edificio, [*ligacoes, *lidas], bases, nomes.numerada)
    o.interrupcoes = ms.interrupcoes(edificio.documentos)
    lugares = mk.lugares(edificio, ligacoes, bases)
    lajes = dk.areas(edificio, float(_criterio(edificio, criterios, "peso_especifico_concreto_armado")))
    return Obra(o, niveis, torres, ligacoes, bases, lugares, lv.verificacoes(edificio, criterios, lugares, modelo), lajes,
                mtl.das_macros(edificio, {x.macro.id for x in lajes}), nomes, lidas)


@dataclass(frozen=True)
class Escolha:
    """O que o «Gerar detalhamento» emite quando não é a estrutura inteira: ids das vistas criadas e nomes dos outros desenhos."""
    vistas: frozenset = frozenset()
    desenhos: frozenset = frozenset()
    inteira: bool = False         # MET.34c: a estrutura inteira e, além dela, os gabaritos de `desenhos`


def documentos(edificio, criterios=(), escolha: Escolha | None = None, limites: dict | None = None,
               modelo: str = "", norte: float = 0.0, localizacao_na_folha: bool = False) -> tuple[list[dd.DocumentoDesenho], list[str]]:
    """(os desenhos da estrutura metálica, na ordem das folhas, avisos). `escolha` None: a estrutura inteira, com as vistas marcadas para
    emitir. `limites`: {conjunto de peças: espaços livres, em mm, da folha escolhida} (`folhas_metalicas.limites`). `modelo`: a chave do pórtico de agora.
    `norte`: o do projeto (rad, a partir de Y, horário), para o esquema de localização dos pilares; `localizacao_na_folha`: ele fica
    fora do desenho de cada pilar, para sair uma vez em cada folha (`gerar_folhas`)."""
    from estructo.geometria import pecas_de_aco as pa
    with pa.lendo(edificio):                         # MT.1: as chapas, os furos e as pegas lidos uma vez para todos os desenhos
        return _documentos(edificio, criterios, escolha, limites, modelo, norte, localizacao_na_folha)


def _documentos(edificio, criterios, escolha, limites, modelo, norte, localizacao_na_folha) -> tuple[list[dd.DocumentoDesenho], list[str]]:
    f = fb.fabricacao(edificio, criterios)
    obra = montar(edificio, criterios, f, modelo)
    if obra is None:
        return [], f.avisos
    if obra.verificadas:
        f.avisos = [x for x in (*(x for x in f.avisos if x != fb.SEM_RESISTENCIA), lv.aviso(obra.verificadas)) if x]
    if sem := lgi.texto_sem_calculo(edificio, obra.o.cantos):
        f.avisos.append(sem)
    o = obra.o
    o.norte, o.localizacao_na_folha = norte, localizacao_na_folha
    itens = inventario(obra)
    gabaritos = _gabaritos_pedidos(edificio, escolha)
    escolha = None if escolha is not None and escolha.inteira else escolha
    pedidos = [x for x in itens if escolha is None or x.nome in escolha.desenhos]
    docs = _montagem_pedida(obra, None if escolha is None else {x.nome for x in pedidos if x.grupo in (GRUPO_MONTAGEM, GRUPO_LIGACOES)})
    escalas = _escalas(edificio, criterios)
    docs += [mg.documento(*x.dados) for x in itens if x.grupo == GRUPO_GABARITOS and x.nome in gabaritos]
    for x in pedidos:
        if x.grupo == GRUPO_CONJUNTOS:
            k, m = x.dados
            livre = (limites or {}).get(CONJUNTOS)
            docs.append(_trelica(o, m, 500 + k, livre) if x.trelica else mj.conjunto(o, m, k, _cabecalho, escalas, livre))
        elif x.grupo == GRUPO_CHAPAS:
            k, c, marca = x.dados
            docs.append(mj.chapa(o, c, marca, k, _cabecalho, (limites or {}).get(CHAPAS)))
        elif x.grupo == GRUPO_CHUMBADORES:
            docs.append(mcb.chumbador(o, x.dados[1], x.dados[0], _cabecalho, (limites or {}).get(CHAPAS)))
    if o.cena.lidas and escolha is None:                     # AS.2y: cada perfil dos conjuntos de mais de um, como sai do corte
        docs += [mj.conjunto(o, m, k, _cabecalho, escalas, (limites or {}).get(CONJUNTOS)) for k, m in enumerate(mpc.marcas(o), mpc.PRIMEIRO)]
    # a peça simples pedida no editor (MET.30) se refaz com a obra ou com o conjunto dela
    simples = [a for (a,) in sob_demanda.campos(edificio.documentos, "aplicacao") if (a or {}).get("peca_simples")]
    docs += _simples(o, escalas, _perfis_com_desenho(f, simples, escolha), (limites or {}).get(CONJUNTOS))
    if escolha is None or any(x.grupo == GRUPO_LISTAS for x in pedidos):
        quais = {x.nome for x in pedidos if x.grupo == GRUPO_LISTAS}
        docs += [*([mj.simbologia(d for c in o.f.chapas for _x, _y, d, *_r in c.furos)] if SIMBOLOGIA in quais else ()), *(_lista(o, obra.verificadas, obra.chumbadores) if LISTA in quais else ())]
        if mtl.LISTA in quais and (das_telhas := mtl.lista(edificio, _em_colunas, 1995)) is not None:
            docs.append(das_telhas)
    # a vista fora da lista de emissão que já foi desenhada segue em dia com o modelo
    ja_desenhadas = {(a or {}).get("vista_id") for tipo, a in sob_demanda.campos(edificio.documentos, "tipo", "aplicacao") if tipo == TIPO}
    vistas = [v for v in edificio.vistas_desenho if (v.emitir or v.id in ja_desenhadas if escolha is None else v.id in escolha.vistas)]
    ms.marcar(docs, o, [*obra.ligacoes, *obra.lidas], obra.bases)
    avisos = [*f.avisos, *obra.nomes.avisos(), *([x] if (x := mpf.aviso(o.cena, [*obra.ligacoes, *obra.lidas])) else [])]
    if not vistas:
        return docs, avisos
    criadas = mk.desenhos(o, o.cena, vistas, obra.lugares, {x.nome for x in itens})
    return docs + criadas.documentos, [*avisos, *criadas.avisos]


def _gabaritos_pedidos(edificio, escolha: Escolha | None) -> set[str]:
    """O gabarito ocupa folha em tamanho real: sai só quando se pede e, depois de desenhado, acompanha o modelo com a estrutura inteira."""
    ja = {d.nome for d in edificio.documentos if (d.aplicacao or {}).get(GABARITO)} if escolha is None or escolha.inteira else set()
    return ja | (set(escolha.desenhos) if escolha is not None else set())


GRUPO_MONTAGEM, GRUPO_LIGACOES, GRUPO_CONJUNTOS, GRUPO_GABARITOS, GRUPO_CHAPAS, GRUPO_CHUMBADORES, GRUPO_LISTAS = (
    "Plantas e elevações de montagem", "Ligações e bases típicas", "Peças e conjuntos", "Gabaritos de tubo, em 1:1",
    "Chapas", "Chumbadores", "Simbologia e lista de material")
GRUPOS = (GRUPO_MONTAGEM, GRUPO_LIGACOES, GRUPO_CONJUNTOS, GRUPO_GABARITOS, GRUPO_CHAPAS, GRUPO_CHUMBADORES, GRUPO_LISTAS)


@dataclass(frozen=True)
class Item:
    """Um desenho que se pode pedir: o nome do documento, o que ele mostra e os elementos dele."""
    grupo: str
    nome: str
    texto: str = ""
    elementos: frozenset = frozenset()
    dados: tuple = ()
    trelica: bool = False
    tipo: str = ""                # AS.2z5: o que não se tira do grupo nem do nome


# AS.2z5 (Eng. Rodrigo, 01/01/2027: «adicione a opção de quais detalhes quero gerar automático para serem marcados ou desmarcados. Por exemplo, detalhes de
# fechamento, detalhes de steel deck, piso, detalhes de calhas»): os tipos de detalhe, na ordem das folhas
DE_PERSPECTIVAS, DE_BASES, DE_PLANTAS, DE_ELEVACOES, DE_TORRES, DE_TELHAS, DE_PAREDES, DE_CALHAS, DE_STEEL_DECK, DE_PAINEIS = (
    "Perspectivas", "Locação, bases e chumbadores", "Plantas de montagem", "Elevações", "Torres e escadas", "Telhas da cobertura", "Fechamentos das paredes",
    "Calhas", "Lajes de steel deck", "Pisos de painéis")
DE_LIGACOES, DE_CONJUNTOS, DE_GABARITOS, DE_CHAPAS, DE_LISTAS = "Ligações", "Peças e conjuntos", "Gabaritos em 1:1", "Chapas", "Listas de material"
TIPOS = (DE_PERSPECTIVAS, DE_BASES, DE_PLANTAS, DE_ELEVACOES, DE_TORRES, DE_TELHAS, DE_PAREDES, DE_CALHAS, DE_STEEL_DECK, DE_PAINEIS, DE_LIGACOES,
         DE_CONJUNTOS, DE_GABARITOS, DE_CHAPAS, DE_LISTAS)


def tipo_de_detalhe(x: Item) -> str:
    """Um dos `TIPOS`."""
    return x.tipo or {PERSPECTIVA: DE_PERSPECTIVAS, LOCACAO: DE_BASES, PLANTAS: DE_PLANTAS, TORRES: DE_TORRES, ELEVACOES: DE_ELEVACOES}.get(x.nome) or {
        GRUPO_CONJUNTOS: DE_CONJUNTOS, GRUPO_GABARITOS: DE_GABARITOS, GRUPO_CHAPAS: DE_CHAPAS, GRUPO_CHUMBADORES: DE_BASES, GRUPO_LISTAS: DE_LISTAS}.get(x.grupo, DE_LIGACOES)


_DA_MACRO = {cj.COBRIR: DE_TELHAS, cj.REVESTIR: DE_PAREDES, cj.AREA: DE_PAINEIS}


def inventario(obra: Obra) -> list[Item]:
    """Os desenhos da estrutura inteira, sem desenhar os conjuntos nem as chapas."""
    f = obra.o.f
    tem = {LOCACAO: obra.bases, TORRES: obra.torres}
    saida = [Item(GRUPO_MONTAGEM, nome) for nome in (PERSPECTIVA, LOCACAO, PLANTAS, TORRES, ELEVACOES) if tem.get(nome, True)]
    por: dict[str, list] = {}
    for x in obra.lugares:
        por.setdefault(x.detalhe, []).append(x)
    das_bases = [mk.nome_da_base(b) for b in {b.numero: b for b in obra.bases}.values()]
    for d in (*das_bases, *(d.nome for d in obra.ligacoes)):
        onde = por.get(d, [])
        saida.append(Item(GRUPO_LIGACOES, d, (onde[0].onde + (f" e mais {len(onde) - 1}" if len(onde) > 1 else "")) if onde else "",
                          frozenset(i for x in onde for i in x.elementos if i), tipo=DE_BASES if d in das_bases else ""))
    for d in obra.lidas:
        saida.append(Item(GRUPO_LIGACOES, ll.nome_do_desenho(d), f"{d.quantidade}× {d.titulo}", frozenset(p.elemento_id for n in d.nos for p in n.pecas if p.elemento_id)))
    if obra.ligacoes or obra.lidas or obra.bases and obra.verificadas:
        saida.append(Item(GRUPO_LIGACOES, QUADRO, f"{len(obra.ligacoes) + len(obra.lidas)} detalhes"))
    if any(c.parametros.get("viga_mista") for c in obra.o.edificio.conjuntos_metalicos) and \
            (com_pinos := [t for t in vigas_mistas.trechos(obra.o.edificio)[0] if t.linhas]):                      # AS.9g
        saida.append(Item(GRUPO_LIGACOES, vm.NOME, f"{sum(t.quantos for t in com_pinos)} pinos", frozenset(t.apoio.id for t in com_pinos), tipo=DE_STEEL_DECK))
    for x in obra.lajes:                                                                # AS.9j
        saida.append(Item(GRUPO_MONTAGEM, dk.nome_da_planta(x, obra.lajes), f"{_dec(x.area * x.vezes, 1)} m²", frozenset(a.id for a in x.face.donos), tipo=DE_STEEL_DECK))
        if quantos := sum(t.quantos for t in vigas_mistas.trechos(obra.o.edificio)[0] if t.macro_id == x.macro.id and t.face == x.numero):
            saida.append(Item(GRUPO_MONTAGEM, dk.nome_dos_pinos(x, obra.lajes), f"{quantos * x.vezes} pinos", frozenset(a.id for a in [*x.face.donos, *x.face.paralelas]), tipo=DE_STEEL_DECK))
    if obra.lajes:
        saida.append(Item(GRUPO_LIGACOES, dk.CORTES, "Apoios, bordas e transpasse, com as fixações", tipo=DE_STEEL_DECK))
        saida.append(Item(GRUPO_LIGACOES, dk.TIPICOS, "Perspectiva, pino, costura e pilar", tipo=DE_STEEL_DECK))
    for v in mtl.vistas(obra.o.eixos, obra.telhas):                                      # AS.9b
        saida.append(Item(GRUPO_MONTAGEM, v.nome, f"{v.d.p.produto.nome}, {_dec(v.area, 1)} m²", tipo=DE_PAREDES if v.em_pe else _DA_MACRO[v.d.macro.tipo]))
    for d in obra.telhas:
        if d.cortes:
            saida.append(Item(GRUPO_LIGACOES, f"{mtl.CORTES} - {d.nome}", ", ".join(x.titulo.lower() for x in d.cortes if not x.da_calha), tipo=_DA_MACRO[d.macro.tipo]))
        if das_calhas := [x.titulo.lower() for x in d.cortes if x.da_calha]:
            saida.append(Item(GRUPO_LIGACOES, f"{mtl.DAS_CALHAS} - {d.nome}", ", ".join(das_calhas), tipo=DE_CALHAS))
        if mtl.tem_recortadas(d):
            saida.append(Item(GRUPO_LIGACOES, f"{mtl.RECORTADAS} - {d.nome}", d.p.produto.nome, tipo=_DA_MACRO[d.macro.tipo]))
    for xs in (tipicas := ft.grupos(obra.telhas)):                                       # AS.2z6
        saida.append(Item(GRUPO_LIGACOES, ft.nome(xs, tipicas), ", ".join(t.lower() for t in ft.titulos(obra.o, xs)), tipo=_DA_MACRO[xs[0].macro.tipo]))
    das_chapas = {c.id for c in obra.o.edificio.chapas_metalicas if not c.perfil}
    dos_tubos = []
    for k, m in enumerate((*f.pilares, *f.vigas, *f.barras)):
        soldadas = {i for ids in f.conjuntos.get(m.marca, ()) for i in ids} - das_chapas       # a chapa escolhida pede só o desenho dela
        saida.append(Item(GRUPO_CONJUNTOS, m.marca, f"{m.quantidade}× {m.peca.perfil}", todas := frozenset(soldadas | set(m.elementos)), (k, m)))
        dos_tubos += [(todas, m, *x) for x in gt.da_marca(m)]
    for k, m in enumerate(f.trelicas):
        saida.append(Item(GRUPO_CONJUNTOS, m.marca, f"{m.quantidade}× {m.peca.tipo}", frozenset(m.elementos), (k, m), True))
    for k, (todas, m, nome, p, feitos) in enumerate(dos_tubos):
        saida.append(Item(GRUPO_GABARITOS, mg.nome(nome), mg.texto(m, p), todas, (m, nome, p, feitos, k)))
    com = _elementos_das_chapas(obra)
    for k, (c, marca) in enumerate(f.chapas.items()):
        saida.append(Item(GRUPO_CHAPAS, mj.nome_da_chapa(marca), f"{f.quantas[c]}× {c.texto('Ch ')}", com.get(marca, frozenset()), (k, c, marca)))
    for k, c in enumerate(obra.chumbadores):
        saida.append(Item(GRUPO_CHUMBADORES, mcb.nome(c.marca), f"{c.quantidade}× ø{c.nome} × {_mm(c.corte)} mm", frozenset(c.pilares), (k, c)))
    return [*saida, Item(GRUPO_LISTAS, SIMBOLOGIA), Item(GRUPO_LISTAS, LISTA), *([Item(GRUPO_LISTAS, mtl.LISTA)] if obra.telhas or obra.lajes else [])]


def _acos_dos_criterios(fab: fb.Fabricacao, r: fb.Regras) -> bool:
    """As chapas e os parafusos são todos os dos critérios, sem os das ligações lançadas no modelo."""
    return all(c.aco == r.aco_chapas for c in fab.chapas) and all(aco == (fb.CHUMBADOR if "mm" in l else r.classe) for (_d, l, aco), n in fab.parafusos.items() if n > 0)


RESISTENCIA = ("LIGAÇÃO VERIFICADA", 50)
SIMBOLOGIA, LISTA = "Simbologia dos furos", "Lista de material"


def _elementos_das_chapas(obra: Obra) -> dict[str, frozenset]:
    """{marca da chapa: ids do modelo das peças que a levam e das chapas lançadas com essa forma}."""
    from estructo.aco.conjuntos_soldados import chapa_exata
    f, e = obra.o.f, obra.o.edificio
    saida: dict[str, set] = {}
    for m in f.marcas:
        x = m.peca
        if isinstance(x, px.Exata):
            chapas = [c for _p, c in x.geometria.chapas]
        else:
            chapas = [p.chapa for p in x.chapas] if x.elemento == fb.TRELICA else [p.chapa.forma for p in x.partes]
        for c in chapas:
            if c in f.chapas:
                saida.setdefault(f.chapas[c], set()).update(m.elementos)
        if any(c.prefixo == fb.BASE for c in chapas):
            for c, marca in f.chapas.items():
                if c.prefixo == fb.ARRUELA:
                    saida.setdefault(marca, set()).update(m.elementos)
    for c in e.chapas_metalicas:                               # a da ligação típica não está no modelo
        marca = None if c.perfil else f.chapas.get(chapa_exata(e, c))
        if marca and not c.id.startswith("tipica:"):
            saida.setdefault(marca, set()).add(c.id)
    return {k: frozenset(v) for k, v in saida.items()}


PERSPECTIVA, LOCACAO, PLANTAS, TORRES, ELEVACOES = (
    "Perspectiva da estrutura", "Locação dos pilares", "Plantas de montagem", "Detalhes das torres e escadas", "Elevações dos eixos")


def _montagem_pedida(obra: Obra, nomes: set | None) -> list:
    """Perspectiva, locação, plantas, torres, elevações, bases e ligações, na ordem das folhas. `nomes`: os itens pedidos (None: todos)."""
    o, cena = obra.o, obra.cena

    def quer(nome: str) -> bool:
        return nomes is None or nome in nomes
    das_torres = {id(v) for t in obra.torres for v in t.vigas}
    docs = []

    def do_item(item: str, novos) -> None:
        for d in novos:
            if d is not None:
                d.aplicacao[ITEM] = item
                docs.append(d)
    if quer(PERSPECTIVA):
        do_item(PERSPECTIVA, mp.dos_cantos(o, cena))
    if obra.bases and quer(LOCACAO):
        do_item(LOCACAO, [mb.locacao(o, cena, obra.bases)])
    if quer(PLANTAS):
        do_item(PLANTAS, [mp.planta(o, cena, n, obra.ligacoes, obra.torres, 10 + k) for k, n in enumerate(obra.niveis) if any(id(v) not in das_torres for v in n.vigas)])
        do_item(PLANTAS, [mp.cobertura(o, cena, 19)])
    if quer(TORRES):
        centro = me.centro_da_obra(cena)
        for k, t in enumerate(obra.torres):
            do_item(TORRES, me.da_torre(o, cena, t, centro, 20 + 10 * k))
    if quer(ELEVACOES):
        do_item(ELEVACOES, me.dos_eixos(o, cena))
    verificada = {k: v.sob_o_titulo for k, v in obra.verificadas.items()}
    docs += mb.detalhes(o, cena, [b for b in obra.bases if quer(mk.nome_da_base(b))], verificada)
    for d in obra.ligacoes:
        if quer(d.nome):
            do_item(d.nome, mq.desenhos(o, [d], verificada))
    for d in obra.lidas:
        if quer(nome := ll.nome_do_desenho(d)):
            do_item(nome, ll.desenhos(o, [d]))
    if quer(QUADRO):
        docs.append(_quadro_de_nos(obra.bases, obra.ligacoes, obra.verificadas, obra.lidas))
    if obra.lajes:
        lista = fechamentos.lista(o.edificio)[0]
        for k, x in enumerate(obra.lajes):
            if quer(nome := dk.nome_da_planta(x, obra.lajes)):
                docs.append(dk.planta(o, x, nome, lista, _tabela, 150 + 2 * k))
            if quer(nome := dk.nome_dos_pinos(x, obra.lajes)):
                docs.append(dk.pinos(o, x, nome, _tabela, 151 + 2 * k))
        if quer(dk.CORTES):
            docs.append(dt.cortes(o, obra.lajes))
        if quer(dk.TIPICOS):
            docs.append(dt.tipicos(o, obra.lajes))
    docs += _telhamento(obra, quer)
    if quer(vm.NOME):
        docs.append(vm.documento(o.edificio, _tabela))
    return [d for d in docs if d is not None]


def _telhamento(obra: Obra, quer) -> list:
    """AS.9b: as plantas e as vistas das telhas, os cortes e as chapas recortadas de cada macro."""
    o, docs = obra.o, []
    for k, v in enumerate(mtl.vistas(o.eixos, obra.telhas)):
        if quer(v.nome):
            docs.append(mtl.paginacao(o, v, _tabela, 200 + k))
    dos_cortes = [(k, d, calhas) for calhas, nome in ((False, mtl.CORTES), (True, mtl.DAS_CALHAS)) for k, d in enumerate(obra.telhas)
                  if any(x.da_calha or not calhas for x in d.cortes) and quer(f"{nome} - {d.nome}")]
    corpos = mtl.corpos(o.edificio, obra.telhas) if dos_cortes else []
    docs += [mtl.detalhes(o, d, corpos, (1200 if calhas else 1000) + 10 * k, calhas) for k, d, calhas in dos_cortes]
    tipicas = ft.grupos(obra.telhas)
    for k, xs in enumerate(tipicas):
        if quer(nome := ft.nome(xs, tipicas)):
            docs += _do_item(ft.documentos(o, xs, nome, _tabela, 1400 + 5 * k), nome)
    for k, d in enumerate(obra.telhas):
        if quer(nome := f"{mtl.RECORTADAS} - {d.nome}"):
            docs += _do_item(mtl.recortadas(o, d, 1500 + 10 * k), nome)
    return docs


def _do_item(docs: list, nome: str) -> list:
    """Os desenhos que continuam respondem pelo item do primeiro na lista do «Gerar detalhamento»."""
    for x in docs:
        x.aplicacao[ITEM] = nome
    return docs


def _quadro_de_nos(bases, nos, verificadas=None, lidas=()):
    """Cada nome de nó, quantas vezes ele se repete e o que ele liga (MET.28), e a ligação do projeto que o verifica, quando há (MET.22c)."""
    if not nos and not lidas and not (bases and verificadas):
        return None
    f, y = _Folha(ESCALA_DA_LISTA), 0.0
    linhas = mn.linhas_do_quadro(nos)
    colunas = (("DETALHE", 18), ("QUANT.", 16), ("ESPELHADOS", 22), ("LIGAÇÃO", 34), ("APOIO", 34), ("PEÇAS QUE CHEGAM", 50), ("PARAFUSOS POR NÓ", 50))
    if verificadas:
        colunas += (RESISTENCIA,)
        linhas = [[*x, verificadas[x[0]].no_quadro] for x in linhas]
    if nos:
        _x1, y = _em_colunas(f, 0.0, 0.0, "QUADRO DE DETALHES DOS NÓS", colunas, linhas, f"TOTAL {sum(t.quantidade for t in nos)} NÓS")
    if lidas:
        _x1, y = _em_colunas(f, 0.0, y - 8.0 * f.mm if nos else 0.0, "QUADRO DE DETALHES DAS LIGAÇÕES",
                             (("DETALHE", 18), ("QUANT.", 16), ("LIGAÇÃO", 58), ("PERFIS", 92), ("PARAFUSOS POR NÓ", 62)), ll.linhas_do_quadro(lidas),
                             f"TOTAL {sum(d.quantidade for d in lidas)} LIGAÇÕES")
    if bases:
        quantas = sorted(Counter(b.numero for b in bases).items())
        _tabela(f, 0.0, y - 8.0 * f.mm if nos or lidas else 0.0, "QUADRO DE BASES", (("BASE", 14), ("QUANT.", 16), *((RESISTENCIA,) if verificadas else ())),
                [[f"{n:02d}", str(q), *((verificadas[f"Base {n:02d}"].no_quadro,) if verificadas else ())] for n, q in quantas],
                f"TOTAL {len(bases)}")
    return _documento(f, QUADRO, LIGACOES, 999)


def _sozinhas(f: fb.Fabricacao) -> list[fb.Marca]:
    """O que tem desenho só do perfil: os perfis com marca própria (AS.2w) e as peças que não a têm, a solta e a lida de um IFC."""
    return [*f.perfis, *(m for m in (*f.pilares, *f.vigas, *f.barras) if not m.perfil)]


def _pedido(m: fb.Marca, escolha: Escolha | None) -> bool:
    """O desenho só do perfil se pede pelo nome dele ou por um dos conjuntos."""
    return escolha is None or mj.nome_do_perfil(m.marca) in escolha.desenhos or any(c.marca in escolha.desenhos for c in getattr(m, "conjuntos", (m,)))


def _perfil_de_agora(f: fb.Fabricacao, a: dict) -> fb.Marca | None:
    """O perfil que o desenho de `aplicacao` `a` mostra, entre os de `_sozinhas`: o da mesma marca, se ela está guardada; com o número provisório, o que tem os
    trechos mais parecidos com os dele. O desenho de antes da AS.2w não diz os trechos: valem as peças do modelo e, no empate (a viga em trechos de dois perfis), o
    comprimento, a marca e a do conjunto."""
    marca, sozinhas = a["marca"], _sozinhas(f)
    mesma = next((m for m in sozinhas if m.marca == marca), None)
    if mesma is not None and f.numeracao is not None and (marca, mf.PERFIL if mesma.perfil else mf.PECA) in {(x.marca, x.classe) for x in f.numeracao.guardadas}:
        return mesma
    trechos = a.get(mj.TRECHOS)
    meus = set(trechos or a.get("elementos") or ())
    comprimento = max((c[5] - c[2] for c in (a.get("ancoras") or {}).get("corpos") or ()), default=0.0)

    def dele(m) -> set[str]:
        return set(mj.trechos_do_perfil(m) if trechos else m.elementos)

    def nota(m) -> tuple:
        q = dele(m)
        return len(meus & q) / len(meus | q), -round(abs(getattr(m.peca, "comprimento", 0.0) - comprimento), 1), m.marca == marca, \
            any(c.marca == marca for c in getattr(m, "conjuntos", ()))
    achado = max((m for m in sozinhas if meus & dele(m)), key=nota, default=None)
    return achado or (mesma if mesma is not None and (not meus or not mesma.perfil) else None)          # a marca lida do IFC não é provisória


def _perfis_com_desenho(f: fb.Fabricacao, desenhados: list[dict], escolha: Escolha | None) -> set[int]:
    """id() de `_sozinhas` que já têm desenho e, com `escolha`, são dos pedidos."""
    return {id(m) for a in desenhados if (m := _perfil_de_agora(f, a)) is not None and _pedido(m, escolha)}


def so_do_perfil(edificio, criterios=(), f: fb.Fabricacao | None = None) -> list[tuple[dd.DocumentoDesenho, fb.Marca | None]]:
    """AS.2w: [(o desenho só do perfil, o perfil de agora ou None)]. A cópia de «Salvar como», com outro nome, não entra."""
    if not any((a or {}).get("peca_simples") for (a,) in sob_demanda.campos(edificio.documentos, "aplicacao")):
        return []
    docs = [d for d in edificio.documentos if mj.com_o_nome_do_perfil(d)]
    f = (f or fb.fabricacao(edificio, criterios)) if docs else None
    return [(d, _perfil_de_agora(f, d.aplicacao)) for d in docs]


@dataclass
class DesenhosDosPerfis:
    """AS.2w: os desenhos só do perfil com o nome da marca de agora, antes de refazê-los: o mesmo documento, no lugar em que está na folha e na escala dele."""
    original: object
    edificio: object                                 # a cópia com os nomes de agora; o próprio, se nada muda
    mudados: dict = field(default_factory=dict)      # {id: documento como estava}
    repetidos: list = field(default_factory=list)    # os gerados que mostravam o mesmo perfil de outro
    avisos: list[str] = field(default_factory=list)

    def juntar(self, r):
        """O resultado da etapa, feita na cópia, como diferença do edifício do projeto: um desfazer só."""
        from estructo.aplicacoes import detalhar as dt
        from estructo.modelo import comandos as cmd
        if self.edificio is self.original:
            return replace(r, avisos=list(dict.fromkeys([*self.avisos, *r.avisos])))
        dif, tipo = r.diferenca, "DocumentoDesenho"
        agora = {d.id: d for d in self.edificio.documentos}
        sai = {x.id for x in dif.apagados if x.tipo == tipo} | {d.id for d in self.repetidos}
        refeitos = {x.id for x in dif.alterados if x.tipo == tipo}
        alterados = [replace(x, antes=copy.deepcopy(self.mudados[x.id])) if x.id in self.mudados and x.tipo == tipo else x for x in dif.alterados if x.id not in sai]
        alterados += [cmd.Entrada(i, tipo, "", antes=copy.deepcopy(d), depois=copy.deepcopy(agora[i])) for i, d in self.mudados.items() if i not in refeitos | sai]
        outros = tuple(x for x in dif.apagados if x.tipo not in (tipo, "VistaFolha"))
        apagados = tuple(x for d in self.original.documentos if d.id in sai for x in dt._entradas_apagar(self.original, d))
        dif = replace(dif, alterados=tuple(alterados), apagados=outros + tuple(sorted(apagados, key=lambda x: x.tipo == tipo)))
        return replace(r, diferenca=dif, avisos=list(dict.fromkeys([*self.avisos, *r.avisos])))


def com_os_codigos_novos(edificio, criterios=(), escolha: Escolha | None = None) -> DesenhosDosPerfis:
    """AS.2z (D-4586): a obra detalhada inteira antes dos códigos com ponto, sem numeração e sem edição à mão: cada desenho troca de nome, VG1 para VM.1, e
    fica no lugar em que está na folha."""
    saida = DesenhosDosPerfis(edificio, edificio)
    if escolha is not None and not escolha.inteira or nu.com_os_codigos_de_antes(edificio):
        return saida
    with nu.passar_aos_codigos_novos(False):
        if not nu.com_os_codigos_de_antes(edificio):
            return saida
        antes = fb.fabricacao(edificio, criterios)
    novos = com_as_marcas_trocadas(edificio, antes, fb.fabricacao(edificio, criterios))
    if novos:
        saida.mudados = {d.id: d for d in edificio.documentos if d.id in novos}
        saida.edificio = copy.copy(edificio)
        saida.edificio.documentos = [novos.get(d.id, d) for d in edificio.documentos]
    return saida


def com_as_marcas_trocadas(edificio, f_antes: fb.Fabricacao, f_agora: fb.Fabricacao) -> dict[str, dd.DocumentoDesenho]:
    """{id: o desenho com o nome de agora}: a mesma peça nas duas fabricações, com a marca que era e a que é."""
    antes, agora = _marcas_por_peca(f_antes), _marcas_por_peca(f_agora)
    trocas = {(k[0], marca): agora[k] for k, marca in antes.items() if k in agora}
    novos: dict[str, dd.DocumentoDesenho] = {}
    for d in edificio.documentos:
        if d.tipo == TIPO and mpl.NA_FOLHA in d.aplicacao:
            novos[d.id] = replace(d, aplicacao=d.aplicacao | {mpl.NA_FOLHA: [trocas.get(("", m), m) for m in d.aplicacao[mpl.NA_FOLHA]]})
        if d.tipo != TIPO or not (marca := d.aplicacao.get("marca")):
            continue
        tipo, _, resto = d.nome.rpartition(" ")
        nova = trocas.get(("Chapa" if tipo == "Chapa" else "Perfil" if tipo == "Perfil" else "", marca)) or trocas.get(("", marca))
        if nova and nova != marca and resto == marca:
            novos[d.id] = replace(d, nome=f"{tipo} {nova}".strip(), desatualizado=True, aplicacao=d.aplicacao | {"marca": nova})
    return novos


def _marcas_por_peca(f: fb.Fabricacao) -> dict[tuple, str]:
    """{("" da montagem, «Perfil» ou «Chapa», a peça, a repetição): marca}: a mesma peça nas duas formas de numerar."""
    saida = {("Chapa", forma): marca for forma, marca in f.chapas.items()}
    for tipo, marcas in (("", f.marcas), ("Perfil", f.perfis)):
        vezes: dict[tuple, int] = {}
        for m in marcas:
            quais = tuple(mj.trechos_do_perfil(m) if tipo else m.elementos)
            k = vezes[quais] = vezes.get(quais, 0) + 1
            saida[(tipo, quais, k)] = m.marca
    return saida


def com_as_marcas_dos_perfis(edificio, criterios=(), escolha: Escolha | None = None) -> DesenhosDosPerfis:
    """O desenho só do perfil que trocou de marca troca de nome. Dos que mostram agora o mesmo perfil («Perfil VG1» e «Perfil VG2», de antes da AS.2w) fica um: o
    editado ou verificado, depois o que está em folha. Com `escolha`, só os pedidos e os que têm o nome que um deles vai ter."""
    escolha = None if escolha is not None and escolha.inteira else escolha
    grupos: dict[str, list] = {}
    sem_peca = []
    for d, m in so_do_perfil(edificio, criterios):
        if m is None:
            sem_peca.append(d)
        else:
            grupos.setdefault(mj.nome_do_perfil(m.marca), []).append((d, m))
    fazer, fila = set(), [n for n, ds in grupos.items() if _pedido(ds[0][1], escolha)]
    while fila:
        nome = fila.pop()
        if nome not in fazer:
            fazer.add(nome)
            fila += [n for n, ds in grupos.items() if any(d.nome == nome for d, _m in ds)]
    saida, na_folha = DesenhosDosPerfis(edificio, edificio), {v.documento_id for v in edificio.vistas_folha}
    novos: dict[str, dd.DocumentoDesenho] = {}
    for nome in (n for n in grupos if n in fazer):
        m, ds = grupos[nome][0][1], [d for d, _m in grupos[nome]]
        fica = max(ds, key=lambda d: (d.verificacao != vf.GERADA, d.id in na_folha, d.nome == nome))
        if fica.nome != nome:
            novos[fica.id] = replace(fica, nome=nome, desatualizado=True, aplicacao=fica.aplicacao | {"marca": m.marca})
        for d in [*(d for d in ds if d is not fica), *(d for d in sem_peca if d.nome == nome)]:
            if d.verificacao == vf.GERADA:
                saida.repetidos.append(d)
                if d.id in na_folha:
                    saida.avisos.append(f"{d.nome}: saiu da folha; o perfil dele está no desenho {nome}" if d in ds else f"{d.nome}: saiu da folha; a peça dele não existe mais")
                continue
            saida.avisos.append(f"{d.nome}: editado ou verificado; o perfil dele agora está no desenho {nome}, apague-o para não contar o aço duas vezes")
            usados = {x.nome for x in edificio.documentos}
            outro = d.nome if d.nome != nome else next(x for k in range(2, len(usados) + 3) if (x := f"{nome} ({k})") not in usados)
            if outro != d.nome or not d.desatualizado:
                novos[d.id] = replace(d, nome=outro, desatualizado=True)
    if novos or saida.repetidos:
        saida.mudados = {d.id: d for d in edificio.documentos if d.id in novos}
        fora = {d.id for d in saida.repetidos}
        saida.edificio = copy.copy(edificio)
        saida.edificio.documentos = [novos.get(d.id, d) for d in edificio.documentos if d.id not in fora]
        saida.edificio.vistas_folha = [v for v in edificio.vistas_folha if v.documento_id not in fora]
    return saida


def _simples(o: _Obra, escalas: dict, quais: set[int], livre=None) -> list:
    return [mj.conjunto(o, m, k, _cabecalho, escalas, livre, simples=True) for k, m in enumerate(_sozinhas(o.f)) if id(m) in quais]


def peca_simples(edificio, criterios, marca: str) -> dd.DocumentoDesenho | None:
    """MET.30: o desenho só do perfil do conjunto `marca`, pedido no editor; o mesmo para todos os conjuntos com esse perfil (AS.2w). Depois de criado, o
    Detalhar elementos o refaz com os outros."""
    f = fb.fabricacao(edificio, criterios)
    o = _obra(f.edificio, criterios, f)
    o.cena = mc.montar(f.edificio, f, o.r)                   # as medidas dos rasgos dos tubos
    return next(iter(_simples(o, _escalas(edificio, criterios), {id(m) for m in _sozinhas(f) if any(c.marca == marca for c in getattr(m, "conjuntos", (m,)))})), None)


def marca_da_chapa(o, doc) -> str:
    """A marca de agora da chapa do desenho: a das chapas do modelo que ele mostra ou, na dos critérios, que não é de nenhuma, a mesma."""
    a, formas = doc.aplicacao, o.f.formas_do_modelo
    achadas = Counter(m for i in a.get("elementos") or () if i in formas and (m := o.f.chapas.get(formas[i])))
    if achadas:
        return a["marca"] if a["marca"] in achadas else achadas.most_common(1)[0][0]
    if a.get("elementos") or a["marca"] not in o.f.chapas.values():
        raise cd.ComandoRecusado(f"a chapa {a['marca']} não existe mais no modelo")
    return a["marca"]


def marca_do_conjunto(o, doc) -> fb.Marca:
    """O conjunto de agora do desenho ou, na peça simples, o perfil: o que trocou de marca é o que tem mais elementos do modelo em comum com ele."""
    a = doc.aplicacao
    if a.get("peca_simples"):
        if (m := _perfil_de_agora(o.f, a)) is None:
            raise cd.ComandoRecusado(f"a peça {a['marca']} não existe mais no modelo")
        return m
    marcas = [*o.f.pilares, *o.f.vigas, *o.f.barras]
    m, meus = next((m for m in marcas if m.marca == a["marca"]), None), set(a.get("elementos") or ())
    if m is None or meus and not meus & set(mj.ids_do_modelo(o, m)):
        m = max(marcas, key=lambda m: len(meus & set(mj.ids_do_modelo(o, m))), default=None)
        if m is None or not meus & set(mj.ids_do_modelo(o, m)):
            raise cd.ComandoRecusado(f"a peça {a['marca']} não existe mais no modelo")
    return m


def desenho_da_peca(edificio, criterios, doc):
    """MET.30b: (o desenho do conjunto, da peça simples ou da chapa de `doc` como sai agora, a peça dele)."""
    from estructo.aplicacoes import metalica_vistas_da_peca as vp
    from estructo.desenho import folhas_metalicas as fm
    o, a = _obra(edificio, criterios, fb.fabricacao(edificio, criterios)), doc.aplicacao
    o.localizacao_na_folha = mpl.LOCALIZACAO in a
    limites = fm.limites(criterios)
    if vp._folha_do(doc) == CHAPAS:
        peca = vp.na_fabricacao(o, marca_da_chapa(o, doc), chapa=True)
        k, c = next((k, c) for k, (c, m) in enumerate(o.f.chapas.items()) if m == peca.marca)
        ms.escolher(o, doc, mj.nome_da_chapa(peca.marca))
        novo = mj.chapa(o, c, peca.marca, k, _cabecalho, limites.get(CHAPAS))
        ms.marcar([novo], o, (), ())
        return novo, peca
    m, simples = marca_do_conjunto(o, doc), bool(a.get("peca_simples"))
    marcas = _sozinhas(o.f) if simples else [*o.f.pilares, *o.f.vigas, *o.f.barras]
    ms.escolher(o, doc, mj.nome_do_perfil(m.marca) if simples else m.marca)
    novo = mj.conjunto(o, m, marcas.index(m), _cabecalho, _escalas(edificio, criterios), limites.get(CONJUNTOS), simples=simples)
    ms.marcar([novo], o, (), ())
    return novo, vp.com_a_interrupcao(vp.na_fabricacao(o, m.marca, simples), doc)


# --- conjuntos --------------------------------------------------------------------------------------------------------
def _cabecalho(f: _Folha, marca: fb.Marca, descricao: str, segunda: str, x0: float, y: float) -> None:
    """«4X (VG1) W 310 × 38,7», com a marca na moldura, e embaixo o aço, a escala e o peso."""
    alto, texto = TITULO_DETALHE_MM, f"{marca.quantidade}X"
    f.texto(N_TITULO, texto, (x0, y), altura_mm=alto, alinhar="esquerda")
    x = x0 + (_largura(texto, alto) + 4.0) * f.mm
    w = _largura(marca.marca, alto) * f.mm
    f.texto(N_TITULO, marca.marca, (x, y), altura_mm=alto, alinhar="esquerda")
    a, b, c = 1.6 * f.mm, (alto / 2 + 1.4) * f.mm, 1.0 * f.mm
    f.prim(N_TITULO, "Polilinha", [(x - a + c, y - b), (x + w + a - c, y - b), (x + w + a, y - b + c), (x + w + a, y + b - c), (x + w + a - c, y + b),
                                   (x - a + c, y + b), (x - a, y + b - c), (x - a, y - b + c)], fechada=True)
    f.texto(N_SUBTITULO, descricao, (x + w + a + 2.0 * f.mm, y), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    f.texto(N_QUADRO, segunda, (x0, y - 3.6 * f.t), alinhar="esquerda")


# --- treliças ---------------------------------------------------------------------------------------------------------
def _trelica(o: _Obra, marca: fb.Marca, ordem: int, livre=None):
    """Na primeira escala em que ela cabe num dos espaços `livre` (mm)."""
    escolhida = o.escala(marca.marca, 0)
    doc = _trelica_na_escala(o, marca, ordem, escolhida)
    if escolhida:
        return doc
    for esc in ESCALAS_DE_PECA:
        x0, y0, x1, y1 = fl.caixa_ocupada(doc)
        if not livre or any((x1 - x0) * 1000 / doc.escala <= a and (y1 - y0) * 1000 / doc.escala <= b for a, b in livre):
            break
        if esc > doc.escala:
            doc = _trelica_na_escala(o, marca, ordem, esc)
    return doc


def _nota_sem_calculo(o: _Obra, x: fb.Trelica, numero: dict) -> list[str]:
    """AS.4r: o apoio do banzo curvo em perfil I que se desenha sem um cálculo aceito, pelas posições do quadro."""
    pos = {b.id: numero[id(b)] for _k, b in x.barras}
    onde = dict.fromkeys(f"posição {pos[c.banzo]} " + (f"com a {pos[c.apoio]}" if c.apoio in pos else "no pilar") for c in lgi.cantos_sem_calculo(o.edificio, o.cantos) if c.banzo in pos)
    textos = [f"LIGAÇÃO SEM VERIFICAÇÃO: {'; '.join(onde)}. Confira a resistência antes de fabricar."] if onde else []
    # MET.37g: a tesoura com cantoneiras de costas e banzos de pé, como a em X e a em K
    sem_conta = {i for q in o.f.trelicas_sem_conta for i in q[1:]}
    if any(b.id in sem_conta and pf.perfil(b.perfil).forma == "2L" for _k, b in x.barras):
        textos.append("CHAPAS DE NÓ SEM VERIFICAÇÃO DA RESISTÊNCIA: os banzos não são U deitados. Confira-as antes de fabricar.")
    return textos


def _chegam_no_meio(m, para, diagonais) -> bool:
    """Alguma diagonal parte do ponto `m` para o lado de `para`."""
    return any(math.dist(m, a) < 0.02 and (b[0] - a[0]) * para[0] + (b[1] - a[1]) * para[1] > 0 for q in diagonais for a, b in (q, q[::-1]))


def _trelica_na_escala(o: _Obra, marca: fb.Marca, ordem: int, escala: int):
    """A tesoura ou o pilar treliçado no plano dele: as barras com o número da posição e o quadro ao lado."""
    x: fb.Trelica = marca.peca
    pontos = [p for _k, b in x.barras for p in (b.inicio, b.fim)]
    a, b = max(((p, q) for p in pontos for q in pontos), key=lambda c: math.dist(c[0][:2], c[1][:2]))
    n = math.dist(a[:2], b[:2])
    d = ((b[0] - a[0]) / n, (b[1] - a[1]) / n) if n > 0.05 else (1.0, 0.0)
    if d[0] < -1e-9 or abs(d[0]) < 1e-9 and d[1] < 0:
        d = (-d[0], -d[1])
    ref = min(p[0] * d[0] + p[1] * d[1] for p in pontos)
    z0 = min(p[2] for p in pontos)

    def plano(p):
        return p[0] * d[0] + p[1] * d[1] - ref, p[2] - z0
    qs = [plano(p) for p in pontos]
    curvas = {b.id: [plano(p) for p in bm.linha(b)] for _k, b in x.barras if b.flecha}        # AS.4o
    L, H = max(q[0] for q in qs), max(q[1] for q in (*qs, *(q for c in curvas.values() for q in c)))
    f = _Folha(escala or _escala(ESCALAS_DE_PECA, (1000 * L, PECA_MM), (1000 * H, 300.0)))
    t = f.t
    grupos: dict[tuple, list] = {}
    for chave, barra in sorted(x.barras, key=lambda i: _ordem_da_barra(i[0])):
        grupos.setdefault((barra.funcao, barra.perfil, _corte_da_barra(x, barra)), []).append((chave, barra))
    numero = {id(q[1]): i for i, (_c, lista) in enumerate(grupos.items(), 1) for q in lista}
    ja, oc, das_tags, barras, contornos = set(), mv.Ocupado(), [], [], []
    diagonais = [(plano(b.inicio), plano(b.fim)) for _k, b in x.barras if b.funcao == "Diagonal"]
    por_fora, com_chapa = _mesas_dos_banzos(x, plano), _com_chapa_no_u(x)          # MET.37e
    if com_chapa:
        por_fora = _mesas_dos_banzos(x, plano, com_chapa)
    nas_abas = _chapas_nas_abas(x, plano, d)                                       # MET.37f: a da frente cobre a ponta das cantoneiras, que ali sai tracejada
    atras_das_chapas = None
    if nas_abas is not None:
        atras_das_chapas, por_fora = nas_abas.difference(por_fora), por_fora.union(nas_abas)
    for _chave, barra in x.barras:
        p = pf.perfil(barra.perfil)
        largura, altura = (p.b, p.h)
        (x0, y0), (x1, y1) = plano(barra.inicio), plano(barra.fim)
        c = math.dist((x0, y0), (x1, y1))
        chapa = tuple(sorted(tuple(round(v, 2) for v in q) for q in ((x0, y0), (x1, y1)))) + (_corte_da_barra(x, barra),)
        if c < 0.05 or chapa in ja:                          # a do banzo de trás do pilar de quatro banzos
            continue
        ja.add(chapa)
        _s, eu, ev = bm.eixos_locais(barra.inicio, barra.fim, barra.angulo)
        nx, ny = -(y1 - y0) / c, (x1 - x0) / c
        meia = (abs((eu[0] * d[0] + eu[1] * d[1]) * nx + eu[2] * ny) * largura + abs((ev[0] * d[0] + ev[1] * d[1]) * nx + ev[2] * ny) * altura) / 2000
        linha = curvas.get(barra.id)
        das_tags.append(({"tipo": barra.funcao, "a": [round(x0, 5), round(y0, 5)], "b": [round(x1, 5), round(y1, 5)], "meia": round(meia, 5),
                          **({"linha": [[round(v, 5) for v in q] for q in linha]} if linha else {})},
                         mj._do_perfil(barra.perfil, fb._aco_do_perfil(o.edificio, o.criterios, barra.perfil), 1000 * x.comprimento_da(barra))))
        if linha:
            contornos += _banzo_curvo(f, x.cortadas.get(barra.id, ()), plano, meia, linha, oc)
        for cj in x.cortadas.get(barra.id, ()) if not linha else ():
            atras = atras_das_chapas if p.forma == "2LU" else None
            q = _silhueta(f, N_PERFIL, [cj.ponto(*q) for fa in faces_do_perfil(cj) for q in fa], plano, por_fora if p.forma == "2LU" or barra.id in com_chapa else None,
                          N_OCULTA if atras is not None else None, atras)
            contornos.append(q)
            for p1, p2 in zip(q, (*q[1:], q[0])):
                oc.reta(p1, p2)
        if not linha:
            _tracejar(f, N_EIXO, (x0, y0), (x1, y1), TRACO_PONTO)
            oc.reta((x0, y0), (x1, y1))
        k = 0.30 if x.cruzadas and barra.funcao == "Diagonal" else 0.5             # longe do cruzamento do X
        m = linha[len(linha) // 2] if linha else (x0 + k * (x1 - x0), y0 + k * (y1 - y0))
        fora = (meia + 1.9 * t) * (1 if ny >= 0 else -1) * (-1 if barra.funcao == "Banzo inferior" else 1)
        if barra.funcao == "Montante" and _chegam_no_meio(m, (nx * fora, ny * fora), diagonais):        # no K, do lado sem diagonais
            fora = -fora
        barras.append(((x0, y0), (x1, y1), meia, barra, -1.0 if (fora > 0) != barra.funcao.startswith("Banzo") else 1.0))
        centro = (m[0] + nx * fora, m[1] + ny * fora)
        f.prim(N_MARCA, "Círculo", [centro], raio=1.3 * t)
        f.texto(N_MARCA, str(numero[id(barra)]), centro)
        oc.caixa(centro[0] - 1.3 * t, centro[1] - 1.3 * t, centro[0] + 1.3 * t, centro[1] + 1.3 * t)
    baixo, alto = min(q[1] for q in qs), H
    deitada = L > 1.0 and any(b.funcao == "Banzo" for _k, b in x.barras)
    solida = mt.Solida(x, d, ref, z0) if deitada else None
    planos = mt.planos_dos_cortes(solida) if deitada else []
    if deitada:
        mt.marcas_dos_cortes(f, oc, planos, contornos)
    chapas: dict[tuple, str] = {}                            # a de trás do banzo fica no lugar da da frente
    das_barras = _na_frente_das_chapas(x, plano, com_chapa)
    no_meio, presilhas = False, mt.presilhas(x, plano)            # MET.37g: uma chamada por posição, com a distância entre elas
    for c in x.chapas:
        pontos = [p for fa in c.faces for p in fa]
        dentro = com_chapa and _entre_as_mesas(x, d, pontos)
        no_meio = no_meio or bool(dentro)
        q = _silhueta(f, N_CHAPA, pontos, plano, das_barras if dentro else None, N_OCULTA if dentro else None)
        if id(c) not in presilhas:
            chapas[tuple(round(sum(v) / len(q), 2) for v in zip(*q))] = o.f.chapas[c.chapa]
    for (cx, cy), nome in sorted(chapas.items()):
        mv.chamada_livre(f, oc, [nome], (cx, cy), preferir=(0.4, 1.4 if cy > 0.15 * H else -1.4), distancias=(5.0, 7.0, 9.5, 12.0, 15.0, 19.0))
    das_presilhas: dict[tuple, tuple] = {}
    for c, (barra, lugar, vao) in ((c, presilhas[id(c)]) for c in x.chapas if id(c) in presilhas):
        das_presilhas.setdefault((numero[id(barra)], o.f.chapas[c.chapa], vao), lugar)
    for (_n, nome, vao), lugar in das_presilhas.items():
        mv.chamada_livre(f, oc, [f"{nome} c/ {vao:.0f}" if vao else nome], lugar, preferir=(1.0, 1.0), distancias=(5.0, 7.0, 9.5, 12.0, 15.0, 19.0))
    ditas = set()
    for q in (baixo, alto):                                  # as linhas de chamada da altura
        oc.reta((-6.0 * t, q), (-3.0 * t, q))
    oc.reta((-6.0 * t, baixo), (-6.0 * t, alto))
    for a_, b_, meia, barra, lado in barras:                 # MET.37: o perfil em cada barra e, uma vez por posição, a inclinação
        if barra.id in curvas:                               # AS.4o: ao longo do arco, longe do número, que fica no meio dele
            a_, b_, sobe = mt.trecho_do_arco(curvas[barra.id])
            meia += sobe
        mt.perfil_na_barra(f, oc, a_, b_, meia, f"2 {barra.perfil[1:].rpartition(' (')[0]}" if barra.id in com_chapa and pf.perfil(barra.perfil).forma == "2L" else pf.escrito(barra.perfil), lado)
    for a_, b_, meia, barra, _lado in barras:
        if barra.funcao != "Montante" and barra.id not in curvas and numero[id(barra)] not in ditas and mt.inclinacao(f, oc, a_, b_, meia, barra.funcao.startswith("Banzo")):
            ditas.add(numero[id(barra)])
    nos = _unicos((plano(p)[0] for _k, b in x.barras if b.funcao in ("Montante", "Diagonal") for p in (b.inicio, b.fim)), 0.02) or [0.0, L]
    y = min(p[1] for q in contornos for p in q) - 4.3 * t if deitada else baixo - 5.0 * t        # abaixo das letras dos cortes
    if L > 1.0:
        mv.corrente(f, nos, y - 2.0 * t, pes=dict.fromkeys(nos, y))
        mv.corrente(f, [0.0, L], y - 5.2 * t, pes=dict.fromkeys((0.0, L), y))
        f.acumuladas([1000 * v for v in nos], 1000 * y, 7.4)
    else:
        f.cota((0.0, y), (L, y), (0.0, -1.0), 2.0 * t, 0.0, texto=_mm(1000 * L))
        alturas = _unicos((plano(p)[1] for _k, b in x.barras if b.funcao == "Montante" for p in (b.inicio, b.fim)), 0.02)
        for p, q in zip([0.0, *alturas], alturas):
            if q - p > 0.02:
                f.cota((L + 4 * t, p), (L + 4 * t, q), (1.0, 0.0), 2.0 * t, 0.0, texto=_mm(1000 * (q - p)))
    f.cota((-3.0 * t, baixo), (-3.0 * t, alto), (-1.0, 0.0), 3.0 * t, 0.0, texto=_mm(1000 * (alto - baixo)))
    if deitada:
        eixos = mt.tercas(o.edificio, marca.pecas, x, d, L)
        mt.de_cima(f, solida, f.caixa()[1] - 4.0 * t, eixos or [], 1000 * L)
        mt.cortes(f, o, solida, planos, f.caixa()[2] + 5.0 * t, alto + 4.0 * t)
    _x, yc, *_ = f.caixa()
    linhas = []
    no_eixo = False
    for i, ((funcao, perfil, (comprimento, angulos, solta)), lista) in enumerate(grupos.items(), 1):
        perfil, soltos = pf.separado(perfil)                 # as duas cantoneiras em U são duas peças
        peso = pf.perfil(perfil).massa * comprimento / 1000
        no_eixo = no_eixo or solta
        linhas.append([str(i), str(soltos * len(lista)), funcao, perfil, " / ".join(dict.fromkeys(f"{1000 * b.comprimento:.0f}" for _k, b in lista)), _mm(comprimento) + ("*" if solta else ""), angulos, _dec(peso), _dec(peso * soltos * len(lista))])
    x0 = f.caixa()[0]
    direita, y0 = _tabela(f, x0, yc - 5.0 * t, f"POSIÇÕES DE UMA {marca.marca}", (("POS.", 12), ("QUANT.", 16), ("BARRA", 34), ("PERFIL", 52), ("PT A PT (mm)", 24), ("CORTE (mm)", 24),
                                                              ("PONTAS", 24), ("kg/un.", 20), ("kg", 20)), linhas)
    if x.chapas:
        prendem = {c.chapa: presilhas[id(c)][0].perfil for c in x.chapas if id(c) in presilhas}
        n = Counter(c.chapa for c in x.chapas)
        lista = sorted(n.items(), key=lambda i: (len(o.f.chapas[i[0]]), o.f.chapas[i[0]]))
        y0 = min(y0, _tabela(f, direita + 12.0 * t, yc - 5.0 * t, f"CHAPAS DE UMA {marca.marca}", (("MARCA", 16), ("QUANT.", 16), ("CHAPA", 40),
                                                                                                    ("SOLDA (mm)", 22), ("kg", 20)),
                             [[o.f.chapas[c], str(q), f"{_mm(c.largura)} × {_mm(c.altura)} × {f'{c.t:.4g}'.replace('.', ',')}", _mm(fb.perna_no_banzo(c, prendem[c]) if c in prendem else _perna_da_chapa(x, c)), _dec(c.peso * q)]
                              for c, q in lista])[1])
    notas = ["Comprimento de corte pela ponta mais comprida; pontas: ângulo entre o corte e o eixo da barra. Solda de filete em todo o contorno dos encontros"
             + (", salvo a das chapas de nó com os banzos." if nas_abas is not None else "."),
             "PT: ponto de trabalho, o encontro dos eixos das barras no nó. Os triângulos dão a inclinação das barras, com a distância de PT a PT em mm.",
             *(["Os eixos das terças mudam de uma tesoura para outra desta marca: ver a planta da cobertura."] if deitada and eixos is None else []),
             *(["Montantes e diagonais em duas cantoneiras, formando um U, soldadas por dentro das mesas dos banzos: uma aba encostada na mesa e a outra para dentro."]
               if por_fora is not None and not com_chapa and nas_abas is None and not any(b.nome in o.f.fora_das_mesas for _k, b in x.barras) else []),
             *(["Montante do apoio em U, aberto para dentro da treliça, e banzos cortados em chanfro, na bissetriz do canto, e soldados de topo um no outro em todo o contorno, com penetração total."]
               if any(b.funcao == "Montante" and cs_ and min(map(len, cs_[0].pontas)) and pf.perfil(b.perfil).forma in ("U", "Ue") for _k, b in x.barras for cs_ in [x.cortadas.get(b.id, ())]) else []),
             *(["* de eixo a eixo, com a ponta a definir."] if no_eixo else []),
             *(["Diagonais em X: uma de cada lado do plano da treliça, soldadas no cruzamento."] if x.cruzadas else []),
             *([("Montantes e diagonais" if not any(pf.perfil(b.perfil).forma == "2LU" for _k, b in x.barras) else "Barras 2L da tabela")
                + " em duas cantoneiras de costas, com a chapa de nó entre elas, soldada na alma do banzo, no meio das mesas."] if no_meio else []),
             *(["Chapas de nó no alinhamento das abas dos banzos, uma de cada lado, soldadas de topo na ponta da aba, com penetração total.",
                "Duas cantoneiras afastadas, em U, cada uma soldada em filete por dentro da chapa do seu lado."] if nas_abas is not None else
               ["Chapas de nó: solda de filete nos dois lados, no banzo e no contorno de cada barra."] if x.chapas else []),
             *([f"Presilhas {' e '.join(sorted({o.f.chapas[c] for c in prendem}))}: entre as duas cantoneiras, em vãos iguais de uma chapa de nó à outra, com a distância de eixo a eixo na "
                "chamada, uma vez por posição; solda de filete nas duas cantoneiras, dos dois lados."] if presilhas else []),
             *dict.fromkeys(mj.nota_da_curva(c) for _k, b in x.barras if b.flecha for c in x.cortadas.get(b.id, ())),
             *_nota_sem_calculo(o, x, numero)]
    for k, nota in enumerate(notas):
        f.texto(N_QUADRO, nota, (x0, y0 - (2.0 + 2.0 * k) * t), alinhar="esquerda")
    topo = f.caixa()[3]
    _cabecalho(f, marca, x.tipo, f"ESCALA 1:{f.escala}   {_dec(x.peso)} kg/conj   TOTAL {_dec(marca.quantidade * x.peso)} kg", x0, topo + 7.0 * t)
    return _documento(f, marca.marca, CONJUNTOS, 1000 + ordem, marca=marca.marca, elementos=marca.elementos, pecas=[y.nome for y in marca.pecas], quantidade=marca.quantidade,
                      peso=round(x.peso, 3), barras_do_desenho=[q for q, _d in das_tags], dados_das_pecas={f"#{k}": q for k, (_b, q) in enumerate(das_tags)})


def _banzo_curvo(f: _Folha, pedacos, plano, meia: float, linha, oc) -> list:
    """AS.4o: as duas bordas do banzo no arco, fechadas nas pontas, e o eixo dele. Devolve os contornos."""
    contornos = []
    for q in pedacos:
        n = np.array(q.curva.n)
        a, b = ([plano([c / 1000 for c in q.ponto(*map(float, v))]) for v in q.curva.linha(tuple(w * n))] for w in (-1000 * meia, 1000 * meia))
        f.prim(N_PERFIL, "Polilinha", [*a, *b[::-1], a[0]])
        contornos.append([*a, *b[::-1]])
        for p1, p2 in (*pairwise(a), *pairwise(b)):
            oc.reta(p1, p2)
    f.prim(N_EIXO, "Polilinha", linha)
    return contornos


def _corte_da_barra(x: fb.Trelica, barra) -> tuple:
    """(mm, «90° / 34°», se a alma ainda está no eixo do nó)."""
    cs_ = x.cortadas.get(barra.id, ())
    if not cs_:
        return round(1000 * barra.comprimento), "", True
    angulos = sorted((round(math.degrees(math.asin(min(1.0, abs(n[0]))))) if n else 90 for n in cs_[0].pontas), reverse=True)
    alma = not barra.funcao.startswith("Banzo")
    return round(sum(c.comprimento for c in cs_)), " / ".join(f"{a}°" for a in angulos), alma and any(c.eixo_a_eixo for c in cs_)


def _com_chapa_no_u(x: fb.Trelica) -> set[str]:
    """MET.37e: as barras de duas cantoneiras de costas da tesoura de banzos em U deitados: a chapa de nó fica entre as mesas deles."""
    minhas = {b.id for _k, b in x.barras if pf.perfil(b.perfil).forma == "2L"}
    deitados = all(pf.perfil(b.perfil).forma in ("U", "Ue") and abs(bm.eixos_locais(b.inicio, b.fim, b.angulo)[1][2]) > 0.5 for _k, b in x.barras if b.funcao.startswith("Banzo"))
    return minhas if deitados else set()


def _entre_as_mesas(x: fb.Trelica, d, pontos) -> bool:
    """A chapa, em mm no edifício, fica no meio do U dos banzos, e não na face de fora, como a do contraventamento."""
    banzo = next(b for _k, b in x.barras if b.funcao.startswith("Banzo"))
    longe = [abs((p[1] / 1000 - banzo.inicio[1]) * d[0] - (p[0] / 1000 - banzo.inicio[0]) * d[1]) for p in pontos]
    return max(longe) < pf.perfil(banzo.perfil).h / 2000


def _chapas_nas_abas(x: fb.Trelica, plano, d):
    """MET.37f: a área das chapas de nó no alinhamento das abas dos banzos em U deitados, no plano da treliça; nada, se não há."""
    from shapely.geometry import MultiPoint
    from shapely.ops import unary_union
    if not any(pf.perfil(b.perfil).forma == "2LU" for _k, b in x.barras):
        return None
    banzo = next(b for _k, b in x.barras if b.funcao.startswith("Banzo"))
    dentro, areas = pf.largura_interna(pf.perfil(banzo.perfil)) / 2000, []
    for c in x.chapas:
        pontos = [[float(v) / 1000 for v in p] for fa in c.faces for p in fa]
        longe = [abs((p[1] - banzo.inicio[1]) * d[0] - (p[0] - banzo.inicio[0]) * d[1]) for p in pontos]
        if dentro and abs(min(longe) - dentro) < 0.001 and max(longe) < dentro + 0.03:
            areas.append(MultiPoint([plano(p) for p in pontos]).convex_hull)
    return unary_union(areas) if areas else None


def _na_frente_das_chapas(x: fb.Trelica, plano, com_chapa: set[str]):
    """O que cobre as chapas de nó na vista: as mesas da frente e as cantoneiras da frente."""
    if not com_chapa:
        return None
    from shapely.geometry import MultiPoint
    from shapely.ops import unary_union
    return unary_union([_mesas_dos_banzos(x, plano, com_chapa),
                        *(MultiPoint([plano([float(v) / 1000 for v in peca.ponto(*q)]) for fa in faces_do_perfil(peca) for q in fa]).convex_hull
                          for _k, b in x.barras if pf.perfil(b.perfil).forma == "2L" for peca in x.cortadas.get(b.id, ()))])


def _mesas_dos_banzos(x: fb.Trelica, plano, com_chapa=()):
    """A área que as mesas dos banzos, e as do montante do apoio em U, cobrem, no plano da treliça, quando a alma são duas cantoneiras por dentro delas; senão, nada."""
    from shapely.geometry import MultiPoint
    from shapely.ops import unary_union
    if not com_chapa and not any(pf.perfil(b.perfil).forma == "2LU" for _k, b in x.barras):
        return None
    return unary_union([MultiPoint([plano([float(v) / 1000 for v in cj.ponto(*q)]) for fa in faces_do_perfil(cj) for q in fa]).convex_hull
                        for _k, b in x.barras if b.funcao.startswith("Banzo") or b.funcao == "Montante" and pf.perfil(b.perfil).forma in ("U", "Ue") for cj in x.cortadas.get(b.id, ())])


def _silhueta(f: _Folha, nivel: int, pontos, plano, encobre=None, tracejada=None, so_ali=None) -> list:
    """O contorno da peça no plano da treliça. `pontos`: em mm, no edifício. Devolve os cantos. `encobre`: a área das peças da frente, em que a
    linha não se vê e, como no projeto de exemplo, não se desenha, a não ser no nível `tracejada`; com `so_ali`, só na parte
    escondida que fica nessa área."""
    from shapely.geometry import MultiPoint
    casco = MultiPoint([plano([float(v) / 1000 for v in p]) for p in pontos]).convex_hull
    q = list(casco.exterior.coords)[:-1] if casco.geom_type == "Polygon" else list(casco.coords)
    if encobre is not None and casco.geom_type == "Polygon":
        from shapely.ops import linemerge
        vista = casco.exterior.difference(encobre.buffer(1e-5))
        vista = linemerge(vista) if vista.geom_type == "MultiLineString" else vista
        for linha in getattr(vista, "geoms", [vista]):
            if linha.length > 1e-4:
                f.prim(nivel, "Polilinha", list(linha.coords))
        if tracejada is not None:
            atras = casco.exterior.intersection((encobre if so_ali is None else so_ali).buffer(1e-5))
            atras = linemerge(atras) if atras.geom_type == "MultiLineString" else atras
            for linha in getattr(atras, "geoms", [atras]):
                for a, b in zip(linha.coords, linha.coords[1:]) if linha.length > 1e-4 else ():
                    _tracejar(f, tracejada, a, b, mv.TRACO_CURTO)
        return q
    f.prim(nivel, "Polilinha", q, fechada=True)
    return q


def _perna_da_chapa(x: fb.Trelica, chapa) -> float:
    return min(fb.perna_no_banzo(chapa, b.perfil) for _k, b in x.barras if b.funcao.startswith("Banzo"))


def _ordem_da_barra(chave: str) -> tuple:
    letras = chave.rstrip("0123456789.")
    ordem = ("BS", "BI", "BZ", "M", "T", "D")
    resto = chave[len(letras):].split(".")[0]
    return next((k for k, o in enumerate(ordem) if letras.startswith(o)), 9), letras, int(resto or 0)


# --- chapas e lista ---------------------------------------------------------------------------------------------------
def _tabela(f: _Folha, x0: float, y0: float, titulo: str, colunas, linhas, total: str = "") -> tuple[float, float]:
    """Quadro com título; a primeira coluna e as de texto à esquerda, os números no meio. Devolve (direita, fundo)."""
    mm = f.mm
    larguras = [max(w, 4.0 + max(_largura(str(x), sd.TEXTO_MM) for x in (nome, *(linha[i] for linha in linhas)))) * mm for i, (nome, w) in enumerate(colunas)]
    f.texto(N_SUBTITULO, titulo, (x0, y0), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    topo = y0 - 3.5 * mm
    xs = [x0]
    for w in larguras:
        xs.append(xs[-1] + w)
    ys = [topo - LINHA_MM * mm * k for k in range(len(linhas) + 2)]
    for y in ys:
        f.prim(N_QUADRO, "Linha", [(x0, y), (xs[-1], y)])
    for x in xs:
        f.prim(N_QUADRO, "Linha", [(x, topo), (x, ys[-1])])
    for k, linha in enumerate([[nome for nome, _w in colunas], *linhas]):
        meio = (ys[k] + ys[k + 1]) / 2
        for i, texto in enumerate(linha):
            if texto:
                f.texto(N_QUADRO, str(texto), ((xs[i] + xs[i + 1]) / 2, meio))
    fundo = ys[-1]
    if total:
        f.texto(N_QUADRO, total, (xs[-1], fundo - 3.0 * mm), alinhar="direita")
        fundo -= 5.0 * mm
    return xs[-1], fundo


LINHAS_POR_COLUNA = 70           # da lista de material: mais do que isto, o quadro continua ao lado
LINHAS_DO_ARQUIVO = 100          # AS.2y: na obra lida do IFC, a lista tem a folha só dela, na altura toda da A1


def _em_colunas(f: _Folha, x0: float, y0: float, titulo: str, colunas, linhas, total: str, altura: int = LINHAS_POR_COLUNA) -> tuple[float, float]:
    """O quadro comprido em pedaços lado a lado, cada um com o cabeçalho, para caber na altura da folha."""
    pedacos = [linhas[k:k + altura] for k in range(0, len(linhas), altura)] or [[]]
    fundo = y0
    for k, p in enumerate(pedacos):
        d, y = _tabela(f, x0, y0, titulo + (" (CONT.)" if k else ""), colunas, p, total if p is pedacos[-1] else "")
        x0, fundo = d + 8.0 * f.mm, min(fundo, y)
    return x0 - 8.0 * f.mm, fundo


class _Lotes:
    """AS.8b: a lista de material dividida por lote e fase. Sem lote nem fase no modelo, nenhuma coluna e uma linha por marca."""

    def __init__(self, o: _Obra) -> None:
        self.fab, organizacao = o.f, la.da(o.edificio)
        self.quais = tuple(k for k, campo in enumerate(("lotes", "fases")) if organizacao is not None and getattr(organizacao, campo))
        self.colunas = tuple((("LOTE", 26), ("FASE", 26))[k] for k in self.quais)
        self.pecas = li.pecas(o.edificio, o.criterios, self.fab) if self.quais else []

    def _de(self, p) -> tuple[str, ...]:
        return tuple((p.lote, p.fase)[k] for k in self.quais) if p is not None else ("",) * len(self.quais)

    @staticmethod
    def _ordem(onde) -> list:
        return [(not v, li.ordem(v)) for v in onde]          # o que está sem lote, por último

    def das_marcas(self) -> list[tuple]:
        """[(marca, quantas, (lote, fase))]."""
        if not self.quais:
            return [(m, m.quantidade, ()) for m in self.fab.marcas]
        por: dict[str, Counter] = {}
        for p in self.pecas:
            por.setdefault(p.marca, Counter())[self._de(p)] += 1
        return [(m, n, onde) for m in self.fab.marcas for onde, n in sorted(por[m.marca].items(), key=lambda i: self._ordem(i[0]))]

    def do_peso(self) -> list[list[str]]:
        por: dict[tuple, list] = {}
        for p in self.pecas:
            por.setdefault(self._de(p), []).append(p.peso)
        linhas = [[*(v or "Sem " + nome.lower() for v, (nome, _w) in zip(onde, self.colunas)), str(len(pesos)), _dec(sum(pesos))]
                  for onde, pesos in sorted(por.items(), key=lambda i: self._ordem(i[0]))]
        arruelas = [(c, n) for c, n in self.fab.quantas.items() if c.prefixo == fb.ARRUELA and n]
        if arruelas:
            linhas.append(["Arruelas dos chumbadores", *[""] * len(self.quais), _dec(sum(n * c.peso for c, n in arruelas))])
        return linhas

    def dos_parafusos(self) -> list[tuple]:
        """[((ø, comprimento, aço), (lote, fase), quantos)], os chumbadores no fim."""
        soma: Counter = Counter()
        for x in li.parafusos(self.fab, self.pecas) if self.quais else ():
            soma[x.item, self._de(x.peca)] += x.quantidade
        if not self.quais:
            soma.update({(item, ()): n for item, n in self.fab.parafusos.items()})
        return [(item, onde, n) for (item, onde), n in sorted(soma.items(), key=lambda i: (li.e_chumbador(i[0][0]), i[0][0], self._ordem(i[0][1]))) if n > 0]


def _lista(o: _Obra, verificadas=None, chumbadores=()) -> list:
    """A lista de material: uma folha só na obra pequena; na grande, a das peças e a do resto (cada uma cabe na A1)."""
    f = _Folha(ESCALA_DA_LISTA)
    fab, mm = o.f, f.mm
    entre = 12.0 * mm
    altura, folha = (LINHAS_DO_ARQUIVO, LISTAS) if o.cena.lidas else (LINHAS_POR_COLUNA, CHAPAS)
    lotes = _Lotes(o)
    separa = len(lotes.das_marcas()) + (len(lotes.do_peso()) + 4 if lotes.colunas else 0) > LINHAS_POR_COLUNA or len(fab.chapas) > LINHAS_POR_COLUNA - 15
    folhas = []

    def titulo(f, nome: str, k: int):
        f.sublinhado(nome, (0.0, 12.0 * mm), "", TITULO_DETALHE_MM, N_TITULO)
        f.texto(N_SUBTITULO, f"PESO TOTAL {_dec(fab.peso)} kg ({_dec(fab.peso * 9.80665 / 1000 / KN_POR_TF, 2)} tf)", (_largura(nome, TITULO_DETALHE_MM) * mm + 14.0 * mm, 12.0 * mm),
                altura_mm=SUBTITULO_MM, alinhar="esquerda")
        folhas.append(_documento(f, nome.capitalize(), folha, 1990 + k))
    # peças
    linhas, total = [], 0.0
    for m, quantas, onde in lotes.das_marcas():
        x = m.peca
        total += x.peso * quantas
        if x.elemento == fb.TRELICA:
            linhas.append([m.marca, str(quantas), x.tipo, "ver o conjunto", "", _dec(x.peso), _dec(x.peso * quantas), *onde])
            continue
        a, b = x.acabado
        funcao = fb.nome_na_lista(x)
        dobrada = x.perfil.startswith("Ø") and x.comprimento > b - a + 1.0                              # AS.2y
        nota = "**" if x.curva is not None else "***" if dobrada else "*" if x.eixo_a_eixo else ""     # AS.4c
        linhas.append([m.marca, str(quantas), funcao, x.perfil, _mm(b - a if x.curva is None and not dobrada else x.comprimento) + nota, _dec(x.peso),
                       _dec(x.peso * quantas), *onde])
    d1, y1 = _em_colunas(f, 0.0, 0.0, "LISTA DE PEÇAS", (("MARCA", 16), ("QUANT.", 16), ("PEÇA", 32), ("PERFIL", 48), ("COMPRIMENTO (mm)", 34), ("kg/un.", 20), ("kg", 22),
                                                            *lotes.colunas), linhas, f"PESO DAS PEÇAS {_dec(total)} kg", altura)
    notas = ["* comprimento de eixo a eixo"] if any(x[4].endswith("*") and not x[4].endswith("**") for x in linhas) else []
    notas += ["** perfil curvo: comprimento desenvolvido no eixo"] if any(x[4].endswith("**") and not x[4].endswith("***") for x in linhas) else []
    notas += ["*** barra dobrada: comprimento de corte, no eixo"] if any(x[4].endswith("***") for x in linhas) else []
    if notas:
        f.texto(N_QUADRO, "; ".join(notas), (0.0, y1 + (2.0 if len(linhas) <= altura else -3.0) * mm), alinhar="esquerda")
    if lotes.colunas:                                        # AS.8b: embaixo das peças ou, na folha só delas, ao lado
        _em_colunas(f, *((d1 + entre, 0.0) if separa else (0.0, y1 - 9.0 * mm)), "PESO POR " + " E ".join(nome for nome, _w in lotes.colunas),
                (*lotes.colunas, ("PEÇAS", 16), ("kg", 22)), lotes.do_peso(), f"PESO TOTAL {_dec(fab.peso)} kg")
    if separa:
        titulo(f, "LISTA DE MATERIAL - PEÇAS", 0)
        f, d1 = _Folha(ESCALA_DA_LISTA), -entre
    # perfis
    por: dict[tuple, list[float]] = {}

    def somar(perfil: str, aco: str, metros: float, massa: float | None = None, pele: float | None = None) -> None:
        v = por.setdefault((aco, perfil), [0.0, 0.0, 0.0])
        v[0] += metros
        v[1] = pf.perfil(perfil).massa if massa is None else massa
        v[2] = fb.perimetro(perfil) if pele is None else pele
    for m in fab.marcas:
        for x in m.pecas:
            if isinstance(x, px.Exata):
                for _parte, q in x.geometria.perfis:
                    somar(q.nome, q.aco, q.comprimento / 1000, q.massa, q.perimetro)
            elif x.elemento == fb.TRELICA:
                for _k, c in x.perfis:
                    nome, soltos = pf.separado(c.perfil)
                    somar(nome, c.aco, soltos * c.comprimento / 1000)
            else:
                nome, soltos = pf.separado(x.perfil)
                somar(nome, x.aco, soltos * x.comprimento / 1000)
    linhas, soma, area = [], 0.0, 0.0
    for (aco, perfil), (metros, massa, pele) in sorted(por.items(), key=lambda i: (i[0][0], i[0][1])):
        soma, area = soma + massa * metros, area + pele * metros
        linhas.append([aco, perfil, _dec(metros), _dec(massa, 1), _dec(massa * metros), _dec(pele * metros)])
    x2 = d1 + entre
    d2, y2 = _tabela(f, x2, 0.0, "RESUMO DOS PERFIS", (("AÇO", 40), ("PERFIL", 48), ("TOTAL (m)", 22), ("kg/m", 16), ("kg", 22), ("PINTURA (m²)", 26)), linhas,
                    f"PERFIS {_dec(soma)} kg; PINTURA {_dec(area)} m²")
    fundo_dos_perfis = y2
    # chapas
    linhas, das_chapas, das_faces, das_pranchas = [], 0.0, 0.0, 0.0
    for c, marca in fab.chapas.items():
        n = fab.quantas[c]
        if c.madeira:                                        # AS.11c
            das_pranchas += n * c.peso
        else:
            das_chapas, das_faces = das_chapas + n * c.peso, das_faces + n * c.pintura
        linhas.append([marca, str(n), c.texto("Ch "), c.aco, _dec(c.peso), _dec(n * c.peso)])
    if linhas:
        _d, y2 = _em_colunas(f, *((d2 + entre, 0.0) if separa else (x2, y2 - 9.0 * mm)), "LISTA DE CHAPAS", (("MARCA", 16), ("QUANT.", 16), ("CHAPA", 52), ("AÇO", 34), ("kg/un.", 20), ("kg", 22)), linhas,
                         f"CHAPAS {_dec(das_chapas)} kg; PINTURA {_dec(das_faces)} m²" + (f"; MADEIRA {_dec(das_pranchas)} kg" if das_pranchas else ""), altura)
    if o.cena.lidas and (dos_conjuntos := mpc.marcas(o)):    # AS.2y: os que se cortam para os conjuntos soldados; o peso deles já está na lista de peças
        linhas = [[m.marca, str(m.quantidade), m.peca.perfil, _mm(q.comprimento), _dec(q.peso), _dec(m.quantidade * q.peso), ", ".join(mpc.conjuntos_de(m))]
                  for m in dos_conjuntos for _p, q in m.peca.geometria.perfis]
        _em_colunas(f, *((_d + entre, 0.0) if separa else (x2, y2 - 9.0 * mm)), "PERFIS DOS CONJUNTOS SOLDADOS (JÁ CONTADOS NA LISTA DE PEÇAS)",
                    (("MARCA", 16), ("QUANT.", 16), ("PERFIL", 48), ("COMPRIMENTO (mm)", 34), ("kg/un.", 20), ("kg", 22), ("CONJUNTOS", 52)), linhas, "", altura)
    # parafusos e furos
    x3 = max(d2, f.caixa()[2]) + entre
    topo = 0.0
    if separa:                                               # embaixo do resumo dos perfis, na coluna dele
        x3, topo = x2, fundo_dos_perfis - 9.0 * mm
    linhas = [[f"Chumbador {mcb.marcas_da_lista(chumbadores, d, l, aco)}".strip() if "mm" in l else "Parafuso com porca e arruela", f"ø{d}", l, aco, str(n), *onde]
              for (d, l, aco), onde, n in lotes.dos_parafusos()]
    y3 = topo + 9.0 * mm if separa else 0.0
    if linhas:
        _d, y3 = _tabela(f, x3, topo, "PARAFUSOS E CHUMBADORES", (("ITEM", 48), ("DIÂMETRO", 20), ("COMPRIMENTO", 26), ("AÇO", 30), ("QUANT.", 16), *lotes.colunas),
                         linhas)
        usados = [k for k in fb.PARAFUSOS if any(k == d for d, _l, _a in fab.parafusos)]
        _d, y3 = _tabela(f, x3, y3 - 9.0 * mm, "FUROS", (("PARAFUSO", 24), ("FURO (mm)", 22)), [[f"ø{k}", f"ø{_mm(fb.PARAFUSOS[k][1])}"] for k in usados])
        if fab.bases:
            y3 -= 3.0 * mm
            f.texto(N_QUADRO, f"Chumbador: comprimento de corte, com o gancho; embutimento de {_mm(o.r.embutimento)} mm.", (x3, y3), alinhar="esquerda")
    y3 -= 9.0 * mm
    f.texto(N_SUBTITULO, "NOTAS", (x3, y3), altura_mm=SUBTITULO_MM, alinhar="esquerda")
    r = o.r
    notas = ("Medidas em mm e níveis em m; conferir medidas, níveis e locação na obra antes de fabricar.",
             f"Perfis no aço de cada quadro; chapas {r.aco_chapas}; parafusos {r.classe}; chumbadores {fb.CHUMBADOR}." if _acos_dos_criterios(fab, r) else
             "Perfis, chapas, parafusos e chumbadores no aço de cada quadro.",
             "Filete com a perna, os lados e o comprimento do modelo de fabricação, indicados em cada peça; eletrodo E70XX, a confirmar." if o.cena.lidas else
             "Solda com eletrodo E70XX; filete com a perna" + (", os lados e o comprimento indicados em cada peça." if any(p.soldas for p in o.cena.pecas) else
                                                               " indicada em cada peça, em todo o contorno do encontro."),
             "Furos, espaçamentos e distâncias às bordas do modelo de fabricação; a resistência das ligações não foi verificada aqui." if o.cena.lidas else
             "Espaçamentos e distâncias dos furos às bordas pela NBR 8800:2024, 6.3.9 e 6.3.11.",
             *([lv.nota(verificadas or {})] if fab.ligacoes or fab.bases or verificadas else []),
             "O peso é o do material líquido, sem perdas, parafusos e solda.",
             *([x] if (x := mpf.nota(g for d in o.edificio.detalhamentos_metalicos for g in d.parafusos)) else []),
             *(["O parafuso vai no lote da última peça montada entre as que ele prende; o chumbador, no do pilar."] if lotes.colunas else []))
    n = 0
    for k, nota in enumerate(notas, 1):
        for j, linha in enumerate(sd.quebrar(nota, 74)):
            f.texto(N_QUADRO, (f"{k}. " if j == 0 else "    ") + linha, (x3, y3 - (5.0 + 3.8 * n) * mm), alinhar="esquerda")
            n += 1
    titulo(f, "LISTA DE MATERIAL - PERFIS, CHAPAS E PARAFUSOS" if separa else "LISTA DE MATERIAL", 1)
    return folhas
