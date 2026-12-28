"""MET.21b (D-3076): o perfil mais leve que atende em cada grupo de peças do edifício. Sem Qt.

A escolha usa os esforços do pórtico com os perfis de agora; os perfis trocados mudam a rigidez, o peso próprio e a 2ª ordem, então o
pórtico é refeito numa cópia do edifício e a escolha se repete até nenhum perfil mudar. O que a proposta mostra é a verificação do
pórtico final. Nada muda no modelo aqui: `barras_de_aco.trocar_perfis` faz a diferença, com desfazer.
"""
from __future__ import annotations

import copy
import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from estructo.aco import verificacao_edificio as ve
from estructo.modelo import barras_de_aco as ba
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import grupos_de_perfis as gp
from estructo.modelo import perfis_metalicos as pf
from estructo.unidades import formatar_numero

POR_PERFIL, POR_PECA = "perfil", "peca"
AGRUPAR = ((POR_PERFIL, "Mesmo perfil para as peças que hoje têm o mesmo"), (POR_PECA, "Um perfil para cada peça"))
VOLTAS_LIVRES = 3                        # depois delas o perfil só sobe, para a escolha não ficar indo e voltando
VOLTAS = 12
GRANDE = "Grande deslocabilidade"        # começo do aviso de `verificacao_edificio`


class Cancelado(Exception):
    pass


@dataclass
class Grupo:
    """As peças que recebem o mesmo perfil. `alvos`: id do elemento → plantas dos lances (vazio na viga e na barra)."""
    tipo: str
    atual: str
    alvos: dict[str, tuple[str, ...]]
    nomes: tuple[str, ...]
    novo: str = ""
    antes: float | None = None           # aproveitamento da pior peça, com o pórtico de cada caso
    depois: float | None = None
    massa_antes: float = 0.0             # kg
    massa_depois: float = 0.0
    motivo: str = ""                     # por que ficou como está

    @property
    def muda(self) -> bool:
        return self.novo != self.atual


@dataclass
class Proposta:
    grupos: list[Grupo] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    impedimento: str = ""                # com ele, a proposta não se aplica
    voltas: int = 0

    @property
    def trocas(self) -> list[dict]:
        """O argumento de `barras_de_aco.trocar_perfis`."""
        return [{"id": i, "perfil": g.novo, **({"pavimentos": list(plantas)} if plantas else {})}
                for g in self.grupos if g.muda for i, plantas in g.alvos.items()]


def _elementos(edificio):
    """(elemento, tipo, nome). A viga leva o pavimento no nome quando há outra com o mesmo nome noutro."""
    for p in edificio.pilares:
        yield p, "Pilar", p.nome
    vezes = Counter(v.nome for pav in edificio.pavimentos for v in pav.vigas)
    for pav in edificio.pavimentos:
        for v in pav.vigas:
            yield v, "Viga", f"{v.nome} ({pav.nome})" if vezes[v.nome] > 1 else v.nome
    for b in edificio.barras_metalicas:
        yield b, b.funcao, b.nome


def montar_grupos(edificio, agrupar: str = POR_PERFIL, ids=None) -> list[Grupo]:
    """`ids`: só os elementos dados (None: todos os de aço). As duas diagonais do X só à tração têm sempre o mesmo perfil (D-3077), e as peças de um
    grupo de perfis (MET.21h) também."""
    pares = bm.pares_em_x(edificio)
    do_grupo = {x.id: f"grupo {nome}" for nome, lista in gp.membros(edificio).items() for x in lista}
    if ids is not None:
        ids = gp.com_o_grupo(edificio, ids)
    achados: dict[tuple, list] = defaultdict(list)
    funcoes = {b.id: b.funcao for b in edificio.barras_metalicas}
    for e, tipo, nome in _elementos(edificio):
        if e.id in pares:                                # Contraventamento com Tirante: um grupo só
            tipo = min(tipo, funcoes[pares[e.id]])
        if ids is not None and e.id not in ids:
            continue
        perfis: dict[str, list[str]] = defaultdict(list)
        if hasattr(e, "lances"):
            for lance in e.lances:
                if lance.perfil:
                    perfis[lance.perfil].append(lance.pavimento_id)
        elif e.perfil:
            perfis[e.perfil] = []
        for perfil, plantas in perfis.items():
            chave = (tipo, perfil) if agrupar == POR_PERFIL else (tipo, perfil, do_grupo.get(e.id) or do_grupo.get(pares.get(e.id)) or min(e.id, pares.get(e.id, e.id)))
            achados[chave].append((e.id, nome, tuple(plantas)))
    return [Grupo(chave[0], chave[1], {i: ps for i, _n, ps in lista}, tuple(dict.fromkeys(n for _i, n, _ps in lista)), novo=chave[1])
            for chave, lista in achados.items()]


def _pecas_do_grupo(v: ve.Verificador, g: Grupo) -> list[int]:
    saida = []
    for k, p in enumerate(v.pecas):
        plantas = g.alvos.get(p.elemento.id)
        # os outros lances do mesmo pilar podem ter outro perfil
        if plantas is not None and p.perfil == g.novo and (not plantas or any(planta in plantas for planta, _oc in p.lances)):
            saida.append(k)
    return saida


def _candidatos(perfil: str, altura_maxima: float | None, com_pares: bool = False) -> list[pf.Perfil]:
    """`com_pares`: o banzo que recebe duas cantoneiras em U por dentro das mesas, que só muda para outro com a mesma largura entre elas (MET.37)."""
    atual = pf.perfil(perfil)
    if atual.alturas:
        todos = pf.mesmas_alturas(atual)
    elif atual.familia == pf.PAR_EM_U:                        # as duas cantoneiras em U continuam com a largura de dentro do banzo
        todos = [p for p in pf.pares_da_largura(atual.b) if p.nome == perfil or not pf.fora_de_uso(p)]
    else:
        todos = pf.oferecidos((atual.familia,), perfil)
    if com_pares:
        todos = [p for p in todos if abs(pf.largura_interna(p) - pf.largura_interna(atual)) <= 0.1]
    return sorted((p for p in todos if altura_maxima is None or p.h / 1000 <= altura_maxima + 1e-9), key=lambda p: (p.massa, p.h))


def recebem_pares(edificio) -> set[str]:
    """Os ids dos banzos com duas cantoneiras em U por dentro das mesas (MET.37)."""
    return {b.id for _par, banzos in ba.pares_e_banzos(edificio) for b in banzos}


def _pior(verificados) -> float | None:
    return max((q.aproveitamento for q in verificados if q.aproveitamento is not None), default=None)


def _passa(q, limite: float) -> bool:
    return q.verificado and q.ok and (q.aproveitamento or 0.0) <= limite + 1e-6


def _mais_leve(v, pecas, candidatos, limite: float, massa_minima: float) -> str:
    """O primeiro candidato em que todas as peças passam. A peça que reprovou o anterior é conferida primeiro."""
    ordem = list(pecas)
    for c in candidatos:
        if c.massa < massa_minima - 1e-9:
            continue
        for n, k in enumerate(ordem):
            if v.nao_passa(k, c.nome, limite) or not _passa(v.com_concentrada(k, c.nome, limite), limite):
                ordem.insert(0, ordem.pop(n))
                break
        else:
            return c.nome
    return ""


def otimizar(projeto, edificio, agrupar: str = POR_PERFIL, ids=None, aproveitamento: float = 1.0, altura_maxima: float | None = None,
             avisar=None, cancelar=None) -> Proposta:
    """O perfil mais leve da mesma família em cada grupo. `altura_maxima` (m) limita a altura do perfil. `avisar(texto)`: andamento;
    `cancelar()`: verdadeiro para parar (levanta `Cancelado`)."""
    from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
    avisar = avisar or (lambda _t: None)

    def checar():
        if cancelar is not None and cancelar():
            raise Cancelado()
    copia_ed = copy.deepcopy(edificio)
    copia = copy.copy(projeto)
    copia.edificios = [copia_ed if e.id == edificio.id else e for e in projeto.edificios]
    grupos = montar_grupos(copia_ed, agrupar, ids)
    proposta = Proposta(grupos)
    if not grupos:
        proposta.impedimento = "Nenhuma peça em perfil de aço na escolha."
        return proposta
    com_pares = recebem_pares(copia_ed)
    recebe = [bool(com_pares & set(g.alvos)) for g in grupos]
    parados: set[int] = set()                        # grupos que ficam como estão
    condicao = " ".join(t for t in (f"até {formatar_numero(altura_maxima * 100, 1)} cm" if altura_maxima else "",
                                    f"com até {formatar_numero(aproveitamento * 100, 0)} %" if aproveitamento < 1.0 else "") if t)
    sem_perfil = " ".join(t for t in ("nenhum perfil da família", condicao, "atende") if t)

    def trocar(mudou) -> None:
        trocas = []
        for g, perfil in mudou:
            g.novo = perfil
            trocas += [{"id": i, "perfil": perfil, "pavimentos": list(ps)} for i, ps in g.alvos.items()]
        cm.aplicar(copia_ed, ba.trocar_perfis(copia_ed, trocas))

    def refazer(texto: str):
        """(verificador, resultado, peças de cada grupo) com os perfis de agora na cópia."""
        proposta.voltas += 1
        avisar(texto)
        checar()
        v = ve.Verificador(copia, copia_ed, portico_resolvido(copia, copia_ed, "perfis de aço", extras=False), checar)
        final, pecas = v.resultado(), [_pecas_do_grupo(v, g) for g in grupos]
        for k in {k for ks in pecas for k in ks}:                # nas peças do patamar da escada, também a força concentrada (D-4449)
            final.perfis[k] = v.com_concentrada(k, feita=final.perfis[k])
        return v, final, pecas

    primeiro = None
    for volta in range(1, VOLTAS + 1):
        v, final, pecas = refazer(f"Pórtico e verificação, volta {volta}")
        if primeiro is None:
            primeiro = final
            for g, ks in zip(grupos, pecas):
                g.antes = _pior(final.perfis[k] for k in ks)
                g.massa_antes = sum(v.pecas[k].massa(g.atual) for k in ks)
        if volta == VOLTAS:
            proposta.impedimento = "Os perfis não se estabilizaram: a cada troca os esforços mudam. Restrinja a escolha ou agrupe as peças."
            break
        mudou = []
        for n, (g, ks) in enumerate(zip(grupos, pecas)):
            if n in parados:
                continue
            if not ks:
                g.motivo = "fora do pórtico"
            elif sem := next((final.perfis[k] for k in ks if not final.perfis[k].verificado), None):
                g.motivo = f"{sem.nome} sem verificação: {sem.motivo}"
            else:
                avisar(f"Volta {volta}: {g.tipo.lower()} {g.novo}")
                minima = pf.perfil(g.novo).massa if volta > VOLTAS_LIVRES else 0.0
                melhor = _mais_leve(v, ks, _candidatos(g.atual, altura_maxima, recebe[n]), aproveitamento, minima)
                if melhor:
                    if melhor != g.novo:
                        mudou.append((g, melhor))
                    continue
                g.motivo = sem_perfil + (", com a mesma largura entre as mesas, por causa das cantoneiras em U" if recebe[n] else "")
            parados.add(n)
            if g.muda:
                mudou.append((g, g.atual))
        if not mudou:
            break
        trocar(mudou)

    def boas(resultado, pecas) -> bool:
        return not any(a.startswith(GRANDE) for a in resultado.avisos) and \
            all(_passa(resultado.perfis[k], aproveitamento) for n, ks in enumerate(pecas) if n not in parados for k in ks)

    def reprovadas(resultado) -> set:
        return {(q.elemento_id, q.nome) for q in resultado.reprovados}
    # a trava da massa pode ter parado um grupo acima do mais leve: tenta descer um de cada vez, com o pórtico refeito
    tentados: set[tuple[int, str]] = set()
    desceu = proposta.voltas > VOLTAS_LIVRES and not proposta.impedimento and boas(final, pecas)
    while desceu:
        desceu = False
        for n, g in enumerate(grupos):
            if n in parados:
                continue
            leves = [c for c in _candidatos(g.atual, altura_maxima, recebe[n]) if c.massa < pf.perfil(g.novo).massa - 1e-9 and (n, c.nome) not in tentados]
            leve = _mais_leve(v, pecas[n], leves, aproveitamento, 0.0)
            if not leve:
                continue
            tentados.add((n, leve))
            antigo = g.novo
            trocar([(g, leve)])
            novo = refazer(f"Tentando {g.tipo.lower()} {leve}")
            if boas(novo[1], novo[2]) and reprovadas(novo[1]) <= reprovadas(final):
                (v, final, pecas), desceu = novo, True
            else:
                trocar([(g, antigo)])
    for g, ks in zip(grupos, pecas):
        g.depois = _pior(final.perfis[k] for k in ks)
        g.massa_depois = sum(v.pecas[k].massa(g.novo) for k in ks)
    grande = next((a for a in final.avisos if a.startswith(GRANDE)), "")
    if grande and not proposta.impedimento:
        proposta.impedimento = grande
    proposta.avisos = [a for a in final.avisos if a != grande and not a.startswith("S6-")]
    proposta.avisos += _deixam_de_atender(primeiro, final, {i for g in grupos if g.muda for i in g.alvos})
    if any(g.muda for g in grupos):
        proposta.avisos[:0] = _ligacoes_que_deixam(primeiro, final)
    return proposta


def _deixam_de_atender(antes, depois, trocados) -> list[str]:
    """As peças que ficam com o perfil de agora e deixam de atender com os esforços novos."""
    ruins = {(p.elemento_id, p.nome) for p in antes.reprovados}
    reprovam = [p for p in depois.reprovados if (p.elemento_id, p.nome) not in ruins and (p.barras or p.banzos)]          # as outras: `_ligacoes_que_deixam`
    inteiros = [p.nome for p in reprovam if p.banzos]                # D-3144: cada barra atende, mas o pilar treliçado inteiro não
    novos = [p.nome for p in reprovam if p.elemento_id not in trocados and not p.banzos]
    saida = [f"Pilares treliçados que deixam de atender à flambagem do conjunto: {', '.join(inteiros)}. Mantenha o banzo ou a diagonal de "
             "agora."] if inteiros else []
    if novos:
        saida.append(f"Ficam com o perfil de agora e deixam de atender com os esforços novos: {', '.join(novos[:12])}"
                     + (f" e mais {len(novos) - 12}" if len(novos) > 12 else "") + ".")
    return saida


def _locais(r) -> list:
    """(linha, chaves) das ligações e dos outros detalhes verificados com o edifício. As chaves dizem onde ela vale: no suporte, cada lugar da chapa, porque
    há uma linha por tamanho de chapa, todas com o mesmo nome; nas outras, o nome, porque a peça que responde pela linha pode mudar com os esforços."""
    def lugares(p):
        return {(p.tipo, x) for x in (p.detalhe.lugares if p.detalhe else (p.elemento_id, *p.banzos))}
    saida = [(p, {(p.tipo, p.nome)}) for p in r.perfis if not p.barras and not p.banzos]
    return saida + [(p, {(p.tipo, p.elemento_id, p.nome)}) for p in r.chapas] + [(p, lugares(p)) for p in r.suportes]


def _ligacoes_que_deixam(antes, depois) -> list[str]:
    """AS.11o: as ligações e os outros detalhes que atendem agora e não com os perfis propostos, e os que perdem a verificação."""
    de, para = _locais(antes), _locais(depois)

    def novas(ruim) -> list:
        """Uma linha por nome, a pior."""
        ja = set().union(*(chaves for p, chaves in de if ruim(p)))
        lista = sorted((p for p, chaves in para if ruim(p) and not chaves <= ja), key=lambda p: (-(p.aproveitamento or 0.0), p.nome))
        return list({p.nome: p for p in reversed(lista)}.values())[::-1]

    def texto(p) -> str:
        if not p.verificado:
            return f"{p.nome} ({p.motivo})"
        q, a = p.verificacoes[0].nome, p.aproveitamento
        return f"{p.nome} ({q[:1].lower()}{q[1:]}, {f'{formatar_numero(100 * a, 0 if a > 1.1 else 1)} %' if math.isfinite(a) else 'não resiste'})"
    saida = []
    for comeco, lista, fim in (("Deixam de atender", novas(lambda p: p.verificado and not p.ok), "Reforce essas ligações e peças ou mantenha o perfil de agora."),
                               ("Ficam sem verificação", novas(lambda p: not p.verificado), "Confira-as à parte ou mantenha o perfil de agora.")):
        if lista:
            saida.append(f"{comeco} com os perfis propostos: {', '.join(map(texto, lista[:6]))}{f' e mais {len(lista) - 6}' if len(lista) > 6 else ''}. {fim}")
    return saida
