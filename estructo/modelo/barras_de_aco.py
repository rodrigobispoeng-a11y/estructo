"""Vigas e pilares em perfil de aço (MET.20b): a escolha do perfil e os avisos do edifício. Sem Qt.

O modelo guarda só o nome do perfil (`Viga.perfil`, `LancePilar.perfil`); as medidas vêm de `modelo.perfis_metalicos` e as
propriedades, de `estructo.aco.secoes`.
"""
from __future__ import annotations

from estructo.modelo import perfis_metalicos as pf

CONCRETO = ""                          # no lugar da família: a barra sem perfil
SO_ESFORCOS = "ACO-01"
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


def _nomes(elementos) -> str:
    nomes = list(dict.fromkeys(x.nome for x in elementos))
    resto = len(nomes) - LISTA_MAXIMA
    return ", ".join(nomes[:LISTA_MAXIMA]) + (f" e mais {resto}" if resto > 0 else "")


def avisos_da_central(projeto, edificio) -> list:
    from estructo.avisos import AVISO, ESTRUTURA_METALICA, Aviso
    from estructo.modelo.pre_moldado import e_metalico
    barras = [*edificio.pilares, *_vigas(edificio)]
    aco = [x for x in barras if de_aco(x)]
    saida = []
    if aco:
        saida.append((SO_ESFORCOS, AVISO, "o processamento calcula só os esforços das barras em perfil de aço; a resistência do "
                      "perfil ainda não é verificada: " + _nomes(aco) + "."))
    if edificio.barras_metalicas:                          # MET.20c1 (D-3073); sai com a MET.20c2
        saida.append(("ACO-04", AVISO, "barras fora do pórtico e do peso próprio, ainda sem esforços: "
                      + _nomes(edificio.barras_metalicas) + "."))
    if aco and not e_metalico(edificio):
        saida.append(("ACO-02", AVISO, "perfil de aço num edifício que não é do tipo Metálica: " + _nomes(aco) + "."))
    if e_metalico(edificio) and (sem := [x for x in barras if not de_aco(x)]):
        saida.append(("ACO-03", AVISO, "sem perfil de aço, tratados como concreto armado: " + _nomes(sem) + "."))
    return [Aviso(c, g, m, None, ESTRUTURA_METALICA) for c, g, m in saida]
