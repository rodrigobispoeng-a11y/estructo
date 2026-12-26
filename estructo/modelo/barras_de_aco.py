"""Vigas e pilares em perfil de aço (MET.20b): a escolha do perfil e os avisos do edifício. Sem Qt.

O modelo guarda só o nome do perfil (`Viga.perfil`, `LancePilar.perfil`); as medidas vêm de `modelo.perfis_metalicos` e as
propriedades, de `estructo.aco.secoes`.
"""
from __future__ import annotations

from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.elementos import sincronizar_perfil

CONCRETO = ""                          # no lugar da família: a barra sem perfil
# as mais usadas em viga e pilar primeiro
FAMILIAS = (pf.W_HP, *(f for f in pf.FAMILIAS_DE_ACO if f != pf.W_HP))
PADRAO = {"modelagem.viga": "W 310 × 38,7", "modelagem.pilar": "HP 200 × 53,0"}
LISTA_MAXIMA = 12                      # nomes por aviso


def da_familia(familia: str) -> tuple[str, ...]:
    return tuple(p.nome for p in pf.catalogo().values() if p.familia == familia)


def familia_de(nome: str) -> str:
    p = pf.catalogo().get(nome)
    return p.familia if p is not None else CONCRETO


def parecido(nome: str, familia: str) -> str:
    """O perfil da família com a altura e a massa mais próximas das do perfil dado; sem ele, o primeiro dela."""
    if familia == CONCRETO:
        return ""
    atual = pf.catalogo().get(nome)
    if atual is None:
        return PADRAO["modelagem.viga"] if familia == pf.W_HP else da_familia(familia)[0]
    if atual.familia == familia:
        return nome
    return min((p for p in pf.catalogo().values() if p.familia == familia),
               key=lambda p: (abs(p.h - atual.h), abs(p.massa - atual.massa))).nome


def de_aco(elemento) -> bool:
    """A viga com perfil ou o pilar com perfil em algum lance."""
    return bool(getattr(elemento, "perfil", "")) or any(lc.perfil for lc in getattr(elemento, "lances", ()))


def _vigas(edificio):
    return [v for pav in edificio.pavimentos for v in pav.vigas]


def barras_do_edificio(edificio) -> list:
    """Pilares, vigas e barras em perfil de aço."""
    return [x for x in (*edificio.pilares, *_vigas(edificio), *edificio.barras_metalicas) if de_aco(x)]


def trocar_perfis(edificio, trocas):
    """MET.21b: a diferença que troca o perfil de várias peças de uma vez (um Ctrl+Z). `trocas`: {"id", "perfil", "pavimentos"}; os
    pavimentos são os dos lances do pilar que mudam (sem eles, todos os de aço)."""
    import copy

    from estructo.modelo import comandos as cm
    novos: dict[str, dict] = {}
    for t in trocas:
        perfil = t["perfil"]
        if perfil not in pf.catalogo():
            raise cm.ComandoRecusado(f"perfil fora do catálogo: {perfil or 'vazio'}")
        tipo, _pav, _k, obj = cm.localizar(edificio, t["id"])
        if tipo not in ("Pilar", "Viga", "BarraMetalica") or not de_aco(obj):
            raise cm.ComandoRecusado(f"{obj.nome} não é de perfil de aço")
        if tipo != "Pilar":
            novos[obj.id] = {"perfil": perfil}
            continue
        lances = novos.setdefault(obj.id, {"lances": copy.deepcopy(obj.lances)})["lances"]
        for lance in lances:
            if lance.perfil and (not t.get("pavimentos") or lance.pavimento_id in t["pavimentos"]):
                lance.perfil = perfil
                sincronizar_perfil(lance)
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


def _nomes(elementos) -> str:
    nomes = list(dict.fromkeys(x.nome for x in elementos))
    resto = len(nomes) - LISTA_MAXIMA
    return ", ".join(nomes[:LISTA_MAXIMA]) + (f" e mais {resto}" if resto > 0 else "")


def avisos_da_central(projeto, edificio) -> list:
    from estructo.avisos import AVISO, ERRO, ESTRUTURA_METALICA, Aviso
    from estructo.modelo.pre_moldado import e_metalico
    barras = [*edificio.pilares, *_vigas(edificio), *edificio.barras_metalicas]
    aco = barras_do_edificio(edificio)
    saida = []
    if aco and not e_metalico(edificio):
        saida.append(("ACO-02", AVISO, "perfil de aço num edifício que não é do tipo Metálica: " + _nomes(aco) + "."))
    if e_metalico(edificio) and (sem := [x for x in barras if not de_aco(x)]):
        saida.append(("ACO-03", AVISO, "sem perfil de aço, tratados como concreto armado: " + _nomes(sem) + "."))
    from estructo.aco.laje_mista import avisos as das_lajes
    from estructo.modelo.vigas_mistas import trechos as com_pinos
    return [*(Aviso(c, g, m, None, ESTRUTURA_METALICA) for c, g, m in saida),
            *(Aviso("VMX-01", AVISO, f"{texto}.", ident, ESTRUTURA_METALICA) for ident, texto in dict.fromkeys(com_pinos(edificio)[1])),       # AS.9g
            *(Aviso(*(("LMX-01", ERRO) if erro else ("LMX-02", AVISO)), m, ident, ESTRUTURA_METALICA) for ident, erro, m in das_lajes(projeto, edificio))]
