"""AS.3: entre o projeto e a biblioteca de ligações do escritório (`modelo.biblioteca_ligacoes`): o que se guarda de uma macro do 3D ou de uma ligação
dimensionada, e o detalhe guardado numa ligação do projeto. Sem Qt.
"""
from __future__ import annotations

import copy
from dataclasses import asdict
from datetime import date

import numpy as np

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aco.ligacao_mef import LigacaoInvalida
from estructo.aplicacoes import importar_ligacoes as il
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import ligacoes_portico as gp
from estructo.modelo import biblioteca_ligacoes as bl
from estructo.modelo import ligacoes_iguais as lgi
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import pecas_soldadas as ps

# da obra, não do detalhe: perfis, esforços, onde a ligação se apoia, a fundação e a análise
DA_OBRA = ("viga", "pilar", "casos", "outra", "vao", "limite", "distancia", "apoio", "desnivel", "bloco_x", "bloco_y", "bloco_h", "fck", "elemento")
FLEXIVEIS = (lt.CHAPA_SIMPLES, lt.CANTONEIRAS)


# --- onde a ligação está ------------------------------------------------------------------------------------------------
def encontro_da_macro(edificio, x: lgm.LigacaoMetalica) -> bl.Encontro | None:
    """O lugar da macro; None quando as peças não formam a ligação."""
    if x.tipo in lgm.DE_PONTA:
        try:
            es = gl._encontros(gl._Obra(edificio, x), *x.pecas[:2])  # noqa: SLF001
        except lgm.LigacaoInvalida:
            return None
        e = es[0]
        if e.em_pe:
            na_mesa = all(gl._extensao(q.w, q, q.X)[1] <= 1.0 for q in es)  # noqa: SLF001
            return bl.Encontro(lt.MESA if na_mesa else lt.ALMA, (e.q.nome, e.w.nome))
        return bl.Encontro(lt.VIGA, (e.q.nome, e.w.nome), round(gl._extensao(e.w, e, e.Z)[1] - _topo_da_viga(e), 1))  # noqa: SLF001
    todas = ps.pecas(edificio)
    if not x.pecas or any(i not in todas for i in x.pecas):
        return None
    perfis = [ps.perfis_da_peca(*todas[i]) for i in x.pecas]
    if not all(perfis):
        return None
    if x.tipo == lgm.MONTADA:                                # AS.3b: o encontro inteiro está no modelo dela
        pecas = (x.parametros.get(lgm.MODELO) or {}).get("pecas")
        return bl.Encontro("", tuple(p["perfil"] for p in pecas) if pecas else tuple(p[0] for p in perfis))
    if x.tipo == lgm.BASE:                                   # o lance que chega ao chão
        try:
            de = gl._Obra(edificio, x).de[x.pecas[0]]  # noqa: SLF001
        except lgm.LigacaoInvalida:                          # peça que não recebe ligação (D-3500)
            return None
        return bl.Encontro(lgp.BASE, (min(de, key=lambda q: min(p[2] for p, _n in gl._pontas(q))).nome,)) if de else None  # noqa: SLF001
    perfis = tuple(p[0] for p in perfis)
    if x.tipo in lgm.DE_PORTICO:                             # a altura variável com o nome que a calculadora usa, seja qual for a ponta lançada antes
        return bl.Encontro(lgp.JOELHO if x.tipo == lgm.JOELHO else lgp.CUMEEIRA, tuple(map(gp.canonico, perfis)))
    if x.tipo in lgm.DE_EMENDA:
        return bl.Encontro(lgp.EMENDA, (perfis * 2)[:2])     # numa peça só, os dois lados são dela
    return bl.Encontro("", perfis)


def _topo_da_viga(e) -> float:
    """mm acima do ponto do encontro, no corte vertical da viga que passa por ele."""
    a = e.q.R[:, 0]
    n = np.array([a[0], a[1], 0.0])
    pontos = [e.q.origem - e.o + u * e.q.R[:, 1] + v * e.q.R[:, 2] for u, v in e.q.secao]
    return 1000 * max(float((p - (p @ n) / (a @ n) * a)[2]) for p in pontos)


def encontro_da_ligacao(x: lgp.LigacaoDeProjeto) -> bl.Encontro:
    e, chaves = x.entrada, {lgp.BASE: ("pilar",), lgp.EMENDA: ("viga", "viga"), lgp.CUMEEIRA: ("viga", "viga")}.get(x.no, ("viga", "pilar"))
    return bl.Encontro(x.no, tuple((e.get(c) or {}).get("perfil", "") for c in chaves), float(e.get("desnivel", 0.0)))


# --- guardar ------------------------------------------------------------------------------------------------------------
def da_ligacao(edificio, x: lgp.LigacaoDeProjeto, obra: str = "") -> bl.DetalheGuardado:
    """O detalhe calculado de uma ligação do projeto, com os parâmetros da macro que o repete, se há."""
    if getattr(x, "dois_detalhes", False):
        raise LigacaoInvalida(f"{x.nome} tem um detalhe de cada lado, e a biblioteca guarda um por linha")
    lugar = encontro_da_ligacao(x)
    d = bl.DetalheGuardado(no=lugar.no, perfis=list(lugar.perfis), desnivel=lugar.desnivel, obra=obra, data=date.today().isoformat(),
                           entrada={k: copy.deepcopy(v) for k, v in x.entrada.items() if k not in DA_OBRA})
    try:
        p = gd.ler(x.entrada)
        d.parametros, d.tipo = il.parametros(p), il.MACRO[p.tipo]
        d.vista = _vista(edificio, lgm.LigacaoMetalica(tipo=d.tipo, pecas=list(x.lugares[0].pecas), parametros=dict(d.parametros)))
    except il.NaoVaiAo3D:
        pass
    d.nome = nome_sugerido(d)
    return d


def da_macro(edificio, x: lgm.LigacaoMetalica, obra: str = "") -> bl.DetalheGuardado:
    """O detalhe de uma ligação do 3D. A que ainda é, sem mudança, o detalhe de uma ligação do projeto leva também o da calculadora."""
    lugar = encontro_da_macro(edificio, x)
    if lugar is None or x.problema:
        raise LigacaoInvalida(f"{x.nome} está sem chapas: {x.problema or 'as peças não se encontram mais'}")
    dona = lgi.donas(edificio).get(x.id)
    if dona is not None and not getattr(dona, "dois_detalhes", False) and il.no_3d(edificio, dona, next(q for q in dona.lugares if q.macro == x.id)):
        return da_ligacao(edificio, dona, obra)
    d = bl.DetalheGuardado("", x.tipo, lugar.no, list(lugar.perfis), lugar.desnivel, obra=obra, data=date.today().isoformat(), vista=_vista(edificio, x),
                           parametros={k: v for k, v in lgm.conferir(x.tipo, x.parametros).items() if k not in lgi.DO_LUGAR})
    d.nome = nome_sugerido(d)
    return d


def da_montada(edificio, ids, obra: str = "") -> bl.DetalheGuardado:
    """AS.3b: as chapas, os parafusos e as soldas soltos de um nó, como modelo. `ids`: pelo menos uma das chapas; o que está preso nela vem junto."""
    from estructo.geometria.ligacao_montada import modelo, reunir
    try:
        pecas, m = modelo(edificio, ids)
    except lgm.LigacaoInvalida as erro:
        raise LigacaoInvalida(str(erro)) from erro
    x = lgm.LigacaoMetalica(tipo=lgm.MONTADA, pecas=pecas, parametros={**lgm.padroes(lgm.MONTADA), lgm.MODELO: m},
                            criadas={c.id: c.id for r in [reunir(edificio, ids)] for c in (*r.chapas, *r.parafusos)})
    try:
        gl.gerar(edificio, x)
    except lgm.LigacaoInvalida as erro:                          # o modelo tem de caber no lugar de onde saiu
        raise LigacaoInvalida(f"o modelo não se repete no próprio nó: {erro}") from erro
    d = bl.DetalheGuardado("", lgm.MONTADA, "", [p["perfil"] for p in m["pecas"]], obra=obra, data=date.today().isoformat(), vista=_vista(edificio, x),
                           parametros={lgm.MODELO: m})
    d.nome = nome_sugerido(d)
    return d


def macro_escolhida(edificio, ids) -> lgm.LigacaoMetalica | None:
    """A ligação do 3D quando as chapas escolhidas são todas dela, sem nada solto preso nelas: ela se guarda como macro, que se ajusta a cada lugar."""
    from estructo.geometria.ligacao_montada import reunir
    chapas = {c.id for c in edificio.chapas_metalicas}
    x = next((lgm.da_peca(edificio, i) for i in ids if i in chapas), None)
    if x is None:
        return None
    r = reunir(edificio, ids)
    todas = {o.id for o in (*r.chapas, *r.parafusos, *r.soldas)}
    return x if todas <= set(x.criadas.values()) and x.id not in lgm.mexidas(edificio, {x.id}) else None


def montadas(edificio, b: bl.Biblioteca, ids) -> list[bl.DetalheGuardado]:
    """Os modelos da biblioteca para as peças escolhidas: os que cabem nelas; sem nenhum, os que ainda pedem outras peças."""
    from estructo.geometria.ligacao_montada import que_formam
    todos, pecas = [d for d in b.detalhes if d.tipo == lgm.MONTADA and d.parametros], ps.pecas(edificio)
    tem = [set(ps.perfis_da_peca(*pecas[i])) for i in ids if i in pecas]
    if not tem:
        return todos
    ha, cabem = set().union(*tem), []
    for d in todos:
        try:
            if ha.issuperset(map(str, d.perfis)) and que_formam(edificio, list(ids), na_macro(d, {}), basta_um=True):
                cabem.append(d)
        except lgm.LigacaoInvalida:                          # modelo estragado
            pass
    return cabem or [d for d in todos if len(tem) < len(d.perfis) and all(t.intersection(map(str, d.perfis)) for t in tem)]


def _vista(edificio, x: lgm.LigacaoMetalica) -> dict:
    try:
        v = gl.gerar(edificio, copy.deepcopy(x)).vista
    except lgm.LigacaoInvalida:
        return {}
    return _em_listas(asdict(v)) if v is not None else {}


def _em_listas(v):
    """Só listas e números, como volta do arquivo."""
    if isinstance(v, dict):
        return {k: _em_listas(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_em_listas(x) for x in v]
    return round(float(v), 2) if not isinstance(v, str) else v


def nome_sugerido(d: bl.DetalheGuardado) -> str:
    return f"{bl.titulo_do_tipo(d)}, {bl.texto_dos_perfis(d)}"


# --- usar no 3D ---------------------------------------------------------------------------------------------------------
def na_macro(d: bl.DetalheGuardado, atuais: dict) -> dict:
    """Os parâmetros da macro com o detalhe; o que é do lugar fica como está em `atuais`."""
    return {**lgm.conferir(d.tipo, d.parametros), **{k: atuais[k] for k in lgi.DO_LUGAR if k in atuais and k in lgm.padroes(d.tipo)}}


# --- usar numa ligação do projeto ---------------------------------------------------------------------------------------
def com_detalhe(x: lgp.LigacaoDeProjeto, d: bl.DetalheGuardado) -> lgp.LigacaoDeProjeto:
    """`x` com o detalhe guardado e os esforços, os perfis e a fundação dela. O resultado que havia deixa de valer: a ligação volta a «A dimensionar»."""
    if getattr(x, "dois_detalhes", False):
        raise LigacaoInvalida(f"{x.nome} tem um detalhe de cada lado: use a biblioteca em ligações separadas")
    if not d.entrada or not bl.serve(d, encontro_da_ligacao(x)):
        raise LigacaoInvalida(f"«{d.nome}» não é para os perfis de {x.nome}")
    y = copy.deepcopy(x)
    oposta = gd.casos_da_outra(x.entrada)
    y.entrada = {**copy.deepcopy(d.entrada), **{k: v for k, v in y.entrada.items() if k in DA_OBRA and k != "outra"}}
    if q := x.entrada.get("portico"):                        # a inclinação da cobertura e o pilar que segue acima da viga são da obra
        novo = y.entrada["portico"] = {**y.entrada.get("portico", {}), **{k: q[k] for k in ("angulo", "angulo_outro") if k in q}}
        if po.CONTINUA in (q.get("fim"), novo.get("fim")):
            novo["fim"] = q.get("fim", po.RETO)
    gd.por_a_outra(y.entrada, oposta)
    y.entrada = gd.guardar(gd.ler(y.entrada), y.entrada.get("limite", gd.LIMITE), y.entrada.get("vao", gd.VAO))      # campo que falta entra com o padrão
    gd.montar(y.entrada)
    return y


def ja_tem(x, d) -> bool:
    """A ligação do projeto já está com este detalhe."""
    try:
        return com_detalhe(x, d).entrada == x.entrada
    except LigacaoInvalida:
        return False


def que_entram_sozinhos(b: bl.Biblioteca, x: lgp.LigacaoDeProjeto) -> list[bl.DetalheGuardado]:
    """Os da biblioteca para `x`, na ordem. A rotulada no pórtico não recebe ligação rígida, nem o contrário (D-3541)."""
    return [d for d in b.calculados(encontro_da_ligacao(x)) if (d.entrada["tipo"] in FLEXIVEIS) == (x.entrada["tipo"] in FLEXIVEIS)]


def pela_biblioteca(b: bl.Biblioteca, x: lgp.LigacaoDeProjeto) -> tuple[lgp.LigacaoDeProjeto, str]:
    """(a ligação nova com o primeiro detalhe da biblioteca que se monta nela, o nome dele); a mesma `x` e vazio quando não há."""
    if not getattr(x, "dois_detalhes", False):
        for d in que_entram_sozinhos(b, x):
            try:
                return com_detalhe(x, d), d.nome
            except LigacaoInvalida:
                continue
    return x, ""
