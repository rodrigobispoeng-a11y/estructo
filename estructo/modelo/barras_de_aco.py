"""Vigas e pilares em perfil de aço (MET.20b): a escolha do perfil e os avisos do edifício. Sem Qt.

O modelo guarda só o nome do perfil (`Viga.perfil`, `LancePilar.perfil`); as medidas vêm de `modelo.perfis_metalicos` e as
propriedades, de `estructo.aco.secoes`.
"""
from __future__ import annotations

import math

from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.elementos import sincronizar_perfil

CONCRETO = ""                          # no lugar da família: a barra sem perfil
# as mais usadas em viga e pilar primeiro
FAMILIAS = (pf.W_HP, *(f for f in pf.FAMILIAS_DE_ACO if f != pf.W_HP))
SO_DE_BARRA = (*pf.DUPLA_CANTONEIRA.values(), *pf.DUPLO_U.values(), pf.PAR_EM_U, pf.VARIAVEL, pf.REDONDA, pf.CABO)    # AS.4a, AS.4b: não vão em viga nem em pilar do pavimento
COM_MEDIDAS = (pf.VARIAVEL,)           # sem tabela: as medidas se digitam
DE_VIGA_E_PILAR = tuple(f for f in FAMILIAS if f not in SO_DE_BARRA)
PADRAO = {"modelagem.viga": "W 310 × 38,7", "modelagem.pilar": "HP 200 × 53,0"}
QUE_CURVAM = tuple(f for f in FAMILIAS if f == pf.W_HP or f in (*pf.SOLDADO.values(), pf.TUBO_RETANGULAR, pf.TUBO_CIRCULAR))      # AS.4o, D-3736
PADRAO_DO_TIRANTE = 'Ø 3/4"'
VARIAVEL_PADRAO = "IV 300/600 × 200 × 6,3 × 9,5"
LISTA_MAXIMA = 12                      # nomes por aviso


def familias(*atuais: str, de_barra: bool = False) -> tuple[str, ...]:
    """As séries que as listas mostram: as de viga e pilar ou, `de_barra`, todas. `atuais`: as das peças."""
    return pf.com_perfis(FAMILIAS if de_barra else DE_VIGA_E_PILAR, *atuais)


def da_familia(familia: str, *atuais: str) -> tuple[str, ...]:
    """Os que as listas mostram. `atuais`: os perfis das peças, que aparecem mesmo fora de uso (BP.1)."""
    return tuple(p.nome for p in pf.oferecidos((familia,), *atuais))


def familia_de(nome: str) -> str:
    p = pf.catalogo().get(nome)
    return p.familia if p is not None else CONCRETO


def parecido(nome: str, familia: str) -> str:
    """O perfil da família com a altura e a massa mais próximas das do perfil dado; sem ele, o primeiro dela."""
    if familia == CONCRETO:
        return ""
    atual = pf.catalogo().get(nome)
    if familia == pf.VARIAVEL:
        return nome if atual is not None and atual.alturas else VARIAVEL_PADRAO
    if atual is None:
        return PADRAO["modelagem.viga"] if familia == pf.W_HP else next(iter(da_familia(familia)), "")
    if atual.familia == familia:
        return nome
    perto = min(pf.oferecidos((familia,)), key=lambda p: (abs(p.h - atual.h), abs(p.massa - atual.massa)), default=None)
    return perto.nome if perto is not None else ""


def opcoes_da_familia(familia: str, perfil: str) -> list[str]:
    """Os nomes para a lista da tela: na série sem tabela, só o perfil atual, que se muda pelas medidas (AS.4b)."""
    return [perfil] if familia in COM_MEDIDAS else da_familia(familia)


def so_de_barra(nome: str) -> str:
    """Por que o perfil não vai em viga nem em pilar do pavimento; vazio nos que vão."""
    familia = familia_de(nome)
    if familia not in SO_DE_BARRA:
        return ""
    quem = "o perfil de altura variável só se lança" if familia == pf.VARIAVEL else pf.SO_DE_BARRA[pf.perfil(nome).forma]
    return f"{quem} como barra, não como viga nem pilar"


def de_aco(elemento) -> bool:
    """A viga com perfil ou o pilar com perfil em algum lance."""
    return bool(getattr(elemento, "perfil", "")) or any(lc.perfil for lc in getattr(elemento, "lances", ()))


def _vigas(edificio):
    return [v for pav in edificio.pavimentos for v in pav.vigas]


def barras_do_edificio(edificio) -> list:
    """Pilares, vigas e barras em perfil de aço."""
    return [x for x in (*edificio.pilares, *_vigas(edificio), *edificio.barras_metalicas) if de_aco(x)]


def pares_e_banzos(edificio) -> list[tuple[object, list]]:
    """MET.37: [(barra em duas cantoneiras em U, os banzos em U em que as pontas dela chegam)]."""
    def longe(q, b) -> float:
        """m, do ponto à barra."""
        d, v = [z - a for a, z in zip(b.inicio, b.fim)], [c - a for a, c in zip(b.inicio, q)]
        t = min(1.0, max(0.0, sum(x * y for x, y in zip(d, v)) / (sum(x * x for x in d) or 1.0)))
        return math.dist(v, [t * x for x in d])
    pares = [b for b in edificio.barras_metalicas if familia_de(b.perfil) == pf.PAR_EM_U]
    banzos = [b for b in edificio.barras_metalicas if b.funcao.startswith("Banzo") and not b.flecha and b.perfil in pf.catalogo() and pf.perfil(b.perfil).forma == "U"] if pares else []
    return [(p, [b for b in banzos if any(longe(q, b) < 0.005 for q in (p.inicio, p.fim))]) for p in pares]


def _levar_os_pares(edificio, novos: dict[str, dict]) -> None:
    """As duas cantoneiras em U vão com a largura de dentro do banzo que se troca; recusa a troca em que elas deixam de encostar nas mesas."""
    from estructo.modelo import comandos as cm

    def largura(b, depois: bool) -> float:
        return pf.largura_interna(pf.perfil(novos[b.id]["perfil"] if depois and b.id in novos else b.perfil))
    for par, banzos in pares_e_banzos(edificio) if any(set(c) == {"perfil"} for c in novos.values()) else ():
        if not any(abs(largura(b, True) - largura(b, False)) > 0.1 for b in banzos if b.id in novos):
            continue
        atual = pf.perfil(novos.get(par.id, {}).get("perfil") or par.perfil)
        if atual.forma != "2LU":                                 # a mesma troca já tira o par
            continue
        medidas = [largura(b, True) for b in banzos]
        if min(medidas) <= 0.0 or max(medidas) - min(medidas) > 0.5:
            raise cm.ComandoRecusado(f"{par.nome} são duas cantoneiras em U, por dentro das mesas dos banzos: troque os dois banzos juntos, por perfis U com a mesma altura "
                                     "entre as mesas")
        nome = pf.em_u(pf.componente(atual).nome, medidas[0])
        if not nome:
            raise cm.ComandoRecusado(f"{par.nome}: as duas cantoneiras em U não cabem entre as mesas do banzo novo")
        novos[par.id] = {"perfil": nome}


def trocar_perfis(edificio, trocas):
    """MET.21b: a diferença que troca o perfil de várias peças de uma vez (um Ctrl+Z). `trocas`: {"id", "perfil", "pavimentos"}; os
    pavimentos são os dos lances do pilar que mudam (sem eles, todos os de aço)."""
    import copy

    from estructo.modelo import comandos as cm
    from estructo.modelo.barras_metalicas import do_tirante
    novos: dict[str, dict] = {}
    for t in trocas:
        perfil = t["perfil"]
        if perfil not in pf.catalogo():
            raise cm.ComandoRecusado(f"perfil fora do catálogo: {perfil or 'vazio'}")
        tipo, _pav, _k, obj = cm.localizar(edificio, t["id"])
        if tipo not in ("Pilar", "Viga", "BarraMetalica") or not de_aco(obj):
            raise cm.ComandoRecusado(f"{obj.nome} não é de perfil de aço")
        if tipo != "BarraMetalica" and familia_de(perfil) in SO_DE_BARRA:
            raise cm.ComandoRecusado(f"{obj.nome}: {so_de_barra(perfil)}")
        if tipo != "Pilar":
            novos[obj.id] = {"perfil": perfil, **(do_tirante(perfil) if tipo == "BarraMetalica" else {})}
            continue
        lances = novos.setdefault(obj.id, {"lances": copy.deepcopy(obj.lances)})["lances"]
        for lance in lances:
            if lance.perfil and (not t.get("pavimentos") or lance.pavimento_id in t["pavimentos"]):
                lance.perfil = perfil
                sincronizar_perfil(lance)
    _levar_os_pares(edificio, novos)
    difs = [d for i, campos in novos.items() if not (d := cm.alterar(edificio, i, **campos)).sem_mudanca]
    if not difs:
        raise cm.ComandoRecusado("nada muda: as peças já têm esses perfis")
    return cm.Diferenca(f"Trocar o perfil de {len(difs)} peça(s)", edificio.id, alterados=tuple(e for d in difs for e in d.alterados))


def dar_contraflechas(edificio, contraflechas: dict[str, float]):
    """AS.9l: a diferença que põe a contraflecha (m) em várias vigas e barras de aço de uma vez. Zero a tira."""
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import comandos as cm
    difs = []
    for ident, valor in contraflechas.items():
        tipo, _pav, _k, obj = cm.localizar(edificio, ident)
        if tipo not in ("Viga", "BarraMetalica") or not de_aco(obj) or getattr(obj, "funcao", tipo) not in bm.COM_CONTRAFLECHA:
            raise cm.ComandoRecusado(f"{obj.nome} não é viga de aço")
        difs.append(cm.alterar(edificio, ident, contraflecha=float(valor)))
    if not (difs := [d for d in difs if not d.sem_mudanca]):
        raise cm.ComandoRecusado("nada muda: as peças já têm essa contraflecha")
    return cm.Diferenca(f"Contraflecha em {len(difs)} peça(s)", edificio.id, alterados=tuple(e for d in difs for e in d.alterados))


def trocas_de(edificio, antigo: str, novo: str) -> list[dict]:
    """O argumento de `trocar_perfis` que põe `novo` onde está `antigo`."""
    saida = []
    for x in barras_do_edificio(edificio):
        if not hasattr(x, "lances"):
            if x.perfil == antigo:
                saida.append({"id": x.id, "perfil": novo})
        elif pavimentos := [lc.pavimento_id for lc in x.lances if lc.perfil == antigo]:
            saida.append({"id": x.id, "perfil": novo, "pavimentos": pavimentos})
    return saida


def _nomes(elementos) -> str:
    nomes = list(dict.fromkeys(x.nome for x in elementos))
    resto = len(nomes) - LISTA_MAXIMA
    return ", ".join(nomes[:LISTA_MAXIMA]) + (f" e mais {resto}" if resto > 0 else "")


def avisos_da_central(projeto, edificio) -> list:
    from estructo.avisos import AVISO, ERRO, ESTRUTURA_METALICA, Aviso
    from estructo.modelo.pre_moldado import e_metalico, e_misto
    barras = [*edificio.pilares, *_vigas(edificio), *edificio.barras_metalicas]
    aco = barras_do_edificio(edificio)
    saida = []
    if aco and not e_metalico(edificio):
        saida.append(("ACO-02", AVISO, "perfil de aço num edifício que não é do tipo Metálica nem Mista: " + _nomes(aco) + "."))
    if e_misto(edificio) and (pecas := [x for x in aco if not getattr(x, "moldada_no_local", True)]):      # D-4611
        saida.append(("ACO-02", AVISO, "perfil de aço marcado como peça pré-moldada; em «Moldada no local», escolha Sim: " + _nomes(pecas) + "."))
    if e_metalico(edificio) and not e_misto(edificio) and (sem := [x for x in barras if not de_aco(x)]):
        saida.append(("ACO-03", AVISO, "sem perfil de aço, tratados como concreto armado: " + _nomes(sem) + "."))
    from estructo.aco.laje_mista import avisos as das_lajes
    from estructo.modelo.vigas_mistas import trechos as com_pinos
    return [*(Aviso(c, g, m, None, ESTRUTURA_METALICA) for c, g, m in saida),
            *(Aviso("VMX-01", AVISO, f"{texto}.", ident, ESTRUTURA_METALICA) for ident, texto in dict.fromkeys(com_pinos(edificio)[1])),       # AS.9g
            *(Aviso(*(("LMX-01", ERRO) if erro else ("LMX-02", AVISO)), m, ident, ESTRUTURA_METALICA) for ident, erro, m in das_lajes(projeto, edificio))]
