"""Copiar ligações com mestre e escravas, como o grupo de juntas do Advance Steel (MET.29e, pedido do Eng. Rodrigo de 25/12/2026). Sem Qt.

O grupo de ligações iguais é um conceito só, com duas origens (D-3470):
- os nós de uma ligação do projeto (`ligacoes_projeto`) já têm um detalhe só: as macros deles são um grupo, e a mestre é a do primeiro nó;
- fora dela, a cópia com vínculo guarda em `LigacaoMetalica.mestre` o id da macro que segue.
A escrava repete o tipo e os parâmetros da mestre; o que a macro calcula sozinha sai pelos perfis dela. Só a posição ao longo da peça é de cada uma.
Quem muda a mestre passa por `ligacoes_modelo.lancar`, que refaz as escravas na mesma ação. O resultado do cálculo nunca passa de uma para outra (D-3471).
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

SEM_LUGAR = "estas peças já têm esta ligação, ou não a formam"
DO_LUGAR = frozenset({"posicao", "ponta"})                    # diz onde a ligação fica na peça, não como ela é


@dataclass
class Grupo:
    mestre: lgm.LigacaoMetalica
    escravas: list[lgm.LigacaoMetalica] = field(default_factory=list)

    @property
    def todas(self) -> list[lgm.LigacaoMetalica]:
        return [self.mestre, *self.escravas]


def donas(edificio) -> dict[str, object]:
    """id da macro → a ligação do projeto de que ela é o detalhe no 3D."""
    return {i: x for x in getattr(edificio, "ligacoes_projeto", ()) for q in x.lugares for i in q.macros}


def _lados(edificio) -> dict[str, str]:
    """id da macro → a chave do grupo dela na ligação do projeto: nas vigas opostas de detalhes diferentes (MET.29d), cada lado é um grupo; no canto da
    treliça (AS.4t), as chapas de topo e as de nó são dois."""
    return {i: f"{x.id}/{q.lado}/{'nó' if i == q.macro_no else ''}" for x in getattr(edificio, "ligacoes_projeto", ()) for q in x.lugares for i in q.macros}


def grupos(edificio, ligacoes=None) -> list[Grupo]:
    """Todos os grupos de duas ou mais. Se a mestre foi apagada, a primeira das que a seguiam passa a valer como mestre. `ligacoes`: as macros, quando
    não são as do edifício."""
    ligacoes = edificio.ligacoes_metalicas if ligacoes is None else ligacoes
    por_id, dona = {x.id: x for x in ligacoes}, _lados(edificio)

    def raiz(x) -> str:
        vistos = set()
        while x.id not in dona and x.mestre and x.id not in vistos:
            vistos.add(x.id)
            if x.mestre not in por_id:
                return x.mestre
            x = por_id[x.mestre]
        return dona.get(x.id, x.id)
    juntas: dict[str, list] = {}
    for x in ligacoes:
        juntas.setdefault(raiz(x), []).append(x)
    primeiras: dict[str, str] = {}
    for macro, chave in dona.items():
        if macro in por_id:
            primeiras.setdefault(chave, macro)
    saida = []
    for chave, xs in juntas.items():
        if len(xs) > 1:
            m = por_id.get(primeiras.get(chave, chave), xs[0])
            saida.append(Grupo(m, [x for x in xs if x is not m]))
    return saida


def grupo_de(edificio, ident: str) -> Grupo | None:
    return next((g for g in grupos(edificio) if any(x.id == ident for x in g.todas)), None)


def _fora_do_projeto(edificio) -> dict[tuple, lgm.LigacaoMetalica]:
    """As peças → a macro que está nelas sem ser o detalhe de uma ligação do projeto."""
    dona, saida = donas(edificio), {}
    for x in edificio.ligacoes_metalicas:
        if x.id in dona or x.tipo not in (lgm.BASE, *lgm.DE_PONTA, *lgm.DE_EMENDA, *lgm.DE_PORTICO, lgm.MONTADA):
            continue
        pecas = tuple(x.pecas[:2])
        if x.tipo == lgm.MONTADA and len(x.pecas) > 2:       # cada peça com a que recebe a ligação
            saida.update({q: x for i in x.pecas[1:] for q in ((x.pecas[0], i), (i, x.pecas[0]))})
            continue
        saida.update({q: x for q in ((pecas, pecas[::-1]) if x.tipo in (*lgm.DE_EMENDA, *lgm.DE_PORTICO, lgm.MONTADA) else (pecas,))})
    return saida


def sem_calculo(edificio) -> dict[tuple, str]:
    """As peças → o que dizer da macro que está nelas sem ser o detalhe de uma ligação calculada: a escrava não herda o resultado da mestre (D-3471)."""
    segue = {x.id: g.mestre.nome for g in grupos(edificio) for x in g.escravas}
    return {q: f"{x.nome} no 3D, sem cálculo próprio" + (f" (segue {segue[x.id]})" if x.id in segue else "") for q, x in _fora_do_projeto(edificio).items()}


@dataclass(frozen=True)
class CantoSemCalculo:
    """AS.4r (D-4060): a ponta de um perfil I curvo no apoio, detalhada sem um cálculo aceito."""
    banzo: str
    apoio: str
    macros: tuple[lgm.LigacaoMetalica, ...]


def cantos_sem_calculo(edificio, aceitas=()) -> list[CantoSemCalculo]:
    """`aceitas`: as macros que são o detalhe de um canto calculado, em dia e que atende (`importar_ligacoes.cantos_aceitos`, AS.4t)."""
    curvos = {b.id for b in edificio.barras_metalicas if b.flecha and pf.perfil(b.perfil).forma == "I"}
    juntas: dict[tuple, list] = {}
    for x in edificio.ligacoes_metalicas if curvos else ():
        if x.id in aceitas or x.problema:
            continue
        pares = [(x.pecas[0], x.pecas[1])] if x.tipo in lgm.DE_PONTA else [(i, x.pecas[0]) for i in x.pecas[1:]] if x.tipo == lgm.NO else []
        for banzo, apoio in pares:
            if banzo in curvos:
                juntas.setdefault((banzo, apoio), []).append(x)
    return [CantoSemCalculo(*q, tuple(xs)) for q, xs in juntas.items()]


def texto_sem_calculo(edificio, aceitas=(), cabem: int = 6) -> str:
    """Vazio quando não há nenhum."""
    cantos = cantos_sem_calculo(edificio, aceitas)
    if not cantos:
        return ""
    nomes = {i: o.nome for i, (_t, o) in ps.pecas(edificio).items()}
    lista = [f"{' e '.join(x.nome for x in c.macros)} ({nomes.get(c.banzo, '?')} com {nomes.get(c.apoio, '?')})" for c in cantos]
    return ("ligação sem verificação, perfil I curvo no apoio: " + ", ".join(lista[:cabem]) + (f" e mais {len(lista) - cabem}" if len(lista) > cabem else "") +
            ". Dimensione em «Ligações do projeto» e importe para o 3D, ou confira a resistência antes de fabricar.")


def seguem_o_projeto(edificio) -> dict[tuple, tuple]:
    """As peças → (a ligação do projeto, a macro) onde a macro segue o detalhe calculado sem que o nó esteja na ligação (MET.29f)."""
    dona = donas(edificio)
    segue = {x.id: dona[g.mestre.id] for g in grupos(edificio) if g.mestre.id in dona for x in g.escravas}
    return {q: (segue[x.id], x) for q, x in _fora_do_projeto(edificio).items() if x.id in segue}


def sem_dona(edificio, dif) -> list[lgm.LigacaoMetalica]:
    """As ligações, como ficam, que a diferença mudou e que nenhuma ligação do projeto calcula."""
    dona = donas(edificio)
    return [e.depois for e in dif.alterados if e.tipo == "LigacaoMetalica" and e.id not in dona]


def mestre_de(edificio, ident: str) -> lgm.LigacaoMetalica | None:
    """A que esta segue; None quando ela é a mestre ou não tem grupo."""
    g = grupo_de(edificio, ident)
    return g.mestre if g is not None and g.mestre.id != ident else None


def _como_a_mestre(tipo: str, da_mestre: dict, da_escrava: dict) -> dict:
    return {k: da_escrava.get(k, v) if k in DO_LUGAR else v for k, v in lgm.conferir(tipo, da_mestre).items()}


def igual_a_mestre(x: lgm.LigacaoMetalica, mestre: lgm.LigacaoMetalica) -> bool:
    return x.tipo == mestre.tipo and lgm.conferir(x.tipo, x.parametros) == _como_a_mestre(mestre.tipo, mestre.parametros, x.parametros)


def a_refazer(edificio, novas) -> list[lgm.LigacaoMetalica]:
    """Para `lancar`: as escravas, já com o detalhe novo, das mestres que estão em `novas`. Recusa a escrava mudada sozinha."""
    dadas = {x.id: x for x in novas}
    if not any(x.mestre for x in (*edificio.ligacoes_metalicas, *novas)) and not donas(edificio):
        return []
    atuais = [dadas.get(x.id, x) for x in edificio.ligacoes_metalicas]
    atuais += [x for x in novas if all(x is not y for y in atuais)]
    dona, saida, nomes = donas(edificio), [], [x.nome for x in novas]
    for g in grupos(edificio, atuais):
        for x in g.escravas:
            if x.id in dadas:
                if x.mestre and x.id not in dona and not igual_a_mestre(x, g.mestre):
                    raise lgm.LigacaoInvalida(f"{x.nome} segue {g.mestre.nome}: mude a mestre ou solte esta")
            elif (g.mestre.id in dadas or x.mestre in dadas) and not igual_a_mestre(x, g.mestre):
                y = copy.deepcopy(x)
                y.tipo, y.parametros = g.mestre.tipo, _como_a_mestre(g.mestre.tipo, g.mestre.parametros, x.parametros if x.tipo == g.mestre.tipo else {})
                if x.tipo != y.tipo:
                    y.nome = lgm.proximo_nome(edificio, y.tipo, nomes)
                    nomes.append(y.nome)
                saida.append(y)
    return saida


# --- copiar -------------------------------------------------------------------------------------------------------------
def _altura(o) -> float:
    """Quanto a altura da seção aponta para cima, de −1 a 1; zero na peça de pé."""
    from estructo.modelo import barras_metalicas as bm
    if isinstance(o, bm.BarraMetalica):
        z = float(bm.eixos_locais(o.inicio, o.fim, o.angulo)[2][2])
        return z if abs(z) > 0.01 else 0.0
    return 1.0 if type(o).__name__ == "Viga" else 0.0


def _no_espelho_de(edificio, x: lgm.LigacaoMetalica, modelo: lgm.LigacaoMetalica) -> None:
    """`x` conta as medidas como o `modelo`. O U espelhado fica de cabeça para baixo e o outro não: o «em cima» dele é o que se vê (D-4245)."""
    from estructo.modelo.barras_metalicas import BarraMetalica, giro_do_espelho
    lgm.com_o_espelho_de(x, modelo)
    if set(x.pecas) == set(modelo.pecas):
        return
    todas = {i: o for i, (_t, o) in ps.pecas(edificio).items()}
    for de, para in zip(modelo.pecas, x.pecas):
        a, b = todas.get(de), todas.get(para)
        em_u = any(isinstance(o, BarraMetalica) and giro_do_espelho(o.perfil) > 3.0 for o in (a, b))
        if em_u and (virou := _altura(a) * _altura(b)):
            virada = (de in modelo.viradas) != (virou < 0)
            x.viradas = [i for i in x.pecas if (virada if i == para else i in x.viradas)]


def _onde(edificio, x: lgm.LigacaoMetalica) -> tuple:
    """(ponta, posição em mm) do começo que a peça tem agora."""
    ponta, posicao = (x.parametros.get(k) for k in ("ponta", "posicao"))
    if x.invertidas:
        from estructo.modelo.ajuste_de_pecas import _quadro
        ponta = {lgm.NO_INICIO: lgm.NO_FIM, lgm.NO_FIM: lgm.NO_INICIO}.get(ponta, ponta)
        posicao = None if posicao is None else 1000 * _quadro(edificio, x.pecas[0]).L - posicao
    return ponta, None if posicao is None else round(posicao, 1)


def _mesmo_lugar(edificio, a: lgm.LigacaoMetalica, b: lgm.LigacaoMetalica) -> bool:
    """Se as duas não cabem juntas: a mesma ponta no mesmo apoio, o mesmo pé, a mesma emenda ou o mesmo nó."""
    if a.pontas or b.pontas:
        return bool(a.pontas & b.pontas)
    if set(a.pecas) != set(b.pecas) or a.tipo != b.tipo and not {a.tipo, b.tipo} <= set(lgm.DE_EMENDA):
        return False
    if a.tipo == lgm.TAMPA:
        # a ponta conta do começo de antes do espelho (D-4245)
        trocada = {lgm.NO_INICIO: lgm.NO_FIM, lgm.NO_FIM: lgm.NO_INICIO}
        p, q = (trocada.get(onde, onde) if x.invertidas else onde for x in (a, b) for onde in (lgm.completos(x)["ponta"],))
        return p == q or lgm.NAS_DUAS_PONTAS in (p, q)
    if len(a.pecas) == 1 and a.tipo != lgm.BASE:     # numa peça só cabem várias, em posições diferentes
        return _onde(edificio, a) == _onde(edificio, b)
    return True


def copias(edificio, modelo: lgm.LigacaoMetalica, ids, seguir: bool = False, trocar: bool = False,
           parametros: dict | None = None, espelho: lgm.LigacaoMetalica | None = None) -> tuple[list[lgm.LigacaoMetalica], list[str]]:
    """(as ligações como `modelo` nas peças `ids`, prontas para `lancar`; por que algum lugar ficou de fora). `seguir`: nascem escravas dele, ou da mestre
    dele. `trocar`: a ligação que já está no lugar passa a ser como o modelo; sem isso, fica como está. `parametros`: outros valores; na cópia com vínculo, só os do lugar.
    `espelho`: a ligação de que vêm os eixos em que os valores se contam, quando não é o modelo (D-4245)."""
    from estructo.geometria.ligacoes_metalicas import candidatas
    mestre = mestre_de(edificio, modelo.id) or modelo
    v = {**modelo.parametros, **{k: x for k, x in (parametros or {}).items() if not seguir or k in DO_LUGAR}}
    vazio = copy.copy(edificio)
    vazio.ligacoes_metalicas = []                    # todos os lugares possíveis, também os ocupados
    dona, prontas, fora, nomes = donas(edificio), [], [], []
    for x in candidatas(vazio, modelo.tipo, ids, v):
        _no_espelho_de(edificio, x, espelho or modelo)
        ja = next((y for y in edificio.ligacoes_metalicas if _mesmo_lugar(edificio, x, y)), None)
        if ja is not None and ja.id in (modelo.id, mestre.id):
            continue
        if ja is not None and (not trocar or set(x.pecas) != set(ja.pecas)):      # a de duas vigas não toma o lugar da de uma
            fora.append(f"{ja.nome} já está nestas peças")
            continue
        if ja is not None and ja.id in dona:
            fora.append(f"{ja.nome} é o detalhe calculado de {dona[ja.id].nome}")
            continue
        if ja is not None and ja.tipo == x.tipo:
            x.nome = ja.nome
        else:
            x.nome = lgm.proximo_nome(edificio, x.tipo, nomes)
            nomes.append(x.nome)
        if ja is not None:
            x.id, x.revisao, x.criadas = ja.id, ja.revisao, dict(ja.criadas)
        x.mestre = mestre.id if seguir else ""
        prontas.append(x)
    return prontas, fora


def copiar(edificio, modelo: lgm.LigacaoMetalica, ids, seguir: bool = False, trocar: bool = False, parametros: dict | None = None,
           puladas: list | None = None):
    """A diferença das `copias`. Com `puladas`, o motivo do que não coube entra nela."""
    from estructo.modelo import comandos as cm
    novas, fora = copias(edificio, modelo, ids, seguir, trocar, parametros)
    if not novas:
        raise cm.ComandoRecusado(fora[0] if fora else SEM_LUGAR)
    if puladas is not None:
        puladas += fora
    return lgm.lancar(edificio, novas, descricao(modelo, len(novas)), puladas=puladas)


def descricao(modelo: lgm.LigacaoMetalica, n: int) -> str:
    return f"Copiar {modelo.nome} em {n} {'lugar' if n == 1 else 'lugares'}"


# --- mudar o vínculo ----------------------------------------------------------------------------------------------------
def _trocar_vinculos(edificio, novos: dict[str, str], texto: str):
    from estructo.modelo import comandos as cm
    alterados = []
    for x in edificio.ligacoes_metalicas:
        if novos.get(x.id, x.mestre) != x.mestre:
            y = copy.deepcopy(x)
            y.mestre = novos[x.id]
            alterados.append(cm.Entrada(x.id, "LigacaoMetalica", "", antes=copy.deepcopy(x), depois=y))
    if not alterados:
        raise cm.ComandoRecusado("nada mudou")
    return cm.Diferenca(texto, edificio.id, alterados=tuple(alterados))


def soltar(edificio, ident: str):
    """A escrava fica como está e deixa de seguir a mestre."""
    from estructo.modelo import comandos as cm
    g, dona = grupo_de(edificio, ident), donas(edificio)
    if g is None or g.mestre.id == ident:
        raise cm.ComandoRecusado("esta ligação não segue nenhuma outra")
    x = next(x for x in g.escravas if x.id == ident)
    if ident in dona:
        raise cm.ComandoRecusado(f"{x.nome} é um dos nós de {dona[ident].nome}: use «Separar» em «Ligações do projeto»")
    return _trocar_vinculos(edificio, {ident: ""}, f"Soltar {x.nome} de {g.mestre.nome}")


def por_no_grupo(edificio, ident: str, alvo: str):
    """A ligação `ident`, que já existe, passa a seguir a mestre do grupo de `alvo`, com o detalhe dela (MET.29f). As que a seguiam vão junto."""
    from estructo.modelo import comandos as cm
    por_id, dona = {x.id: x for x in edificio.ligacoes_metalicas}, donas(edificio)
    x, mestre = por_id[ident], mestre_de(edificio, alvo) or por_id[alvo]
    if ident in dona:
        raise cm.ComandoRecusado(f"{x.nome} é o detalhe calculado de {dona[ident].nome}")
    g = grupo_de(edificio, ident)
    if alvo == ident or g is not None and any(y.id == alvo for y in g.todas):
        raise cm.ComandoRecusado(f"{x.nome} já é deste grupo" if alvo != ident else f"escolha outra ligação, não a própria {x.nome}")
    do_lugar = {k: x.parametros[k] for k in DO_LUGAR if k in x.parametros and k in lgm.conferir(mestre.tipo, mestre.parametros)}
    y = next((y for y in copias(edificio, mestre, x.pecas, seguir=True, trocar=True, parametros=do_lugar, espelho=x)[0] if y.id == ident), None)
    if y is None:
        raise cm.ComandoRecusado(f"as peças de {x.nome} não formam a ligação de {mestre.nome}")
    return lgm.lancar(edificio, y, f"Pôr {x.nome} no grupo de {mestre.nome}")


def tornar_mestre(edificio, ident: str):
    """A escrava passa a ser a mestre, e as outras, com a antiga mestre, a segui-la."""
    from estructo.modelo import comandos as cm
    g, dona = grupo_de(edificio, ident), donas(edificio)
    if g is None or g.mestre.id == ident:
        raise cm.ComandoRecusado("esta ligação já é a mestre" if g is not None else "esta ligação não tem escravas nem mestre")
    if com := next((dona[x.id] for x in g.todas if x.id in dona), None):
        raise cm.ComandoRecusado(f"neste grupo quem manda é o detalhe calculado de {com.nome}")
    x = next(x for x in g.escravas if x.id == ident)
    return _trocar_vinculos(edificio, {y.id: "" if y.id == ident else ident for y in g.todas}, f"{x.nome} passa a mestre")
