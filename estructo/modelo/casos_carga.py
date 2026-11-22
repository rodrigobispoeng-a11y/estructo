"""Casos de carga do edifício (fatia 1 da frente de cargas, 22/11/2026, D-460). Sem Qt.

PLANEJAMENTO 7.3 (ação física, padrão de distribuição e caso de cálculo são objetos distintos): cada carga lançada
(por área, linear ou pontual) aponta para um caso do edifício. Os dois casos padrão, «Permanente» e «Variável», existem
sempre e não se gravam (id vazio na carga = o caso padrão da natureza dela), para os arquivos anteriores abrirem
iguais. O usuário cria casos próprios (ex.: «Paredes», «Sobrecarga de uso», «Jardineiras»), cada um com a natureza
(Permanente ou Variável, NBR 8681 4.2.1).

Hipótese D-460 (até a fatia 4, combinações): o caso do usuário soma no caso padrão da sua natureza no somatório e na
análise; ψ0, ψ1 e ψ2 por caso e as combinações com casos separados vêm na fatia 4. Até lá o resultado é o mesmo de
lançar a carga direto no caso padrão.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from estructo.modelo.elementos import NATUREZAS_CARGA, _novo_id

CODIGOS_PADRAO = {"Permanente": "G", "Variável": "Q"}     # rótulo curto na tela e no desenho


@dataclass
class CasoCarga:
    """Caso de carga criado pelo usuário no edifício (D-460)."""
    nome: str = "Caso 1"
    natureza: str = NATUREZAS_CARGA[0]
    descricao: str = ""
    id: str = field(default_factory=_novo_id)


def padrao(natureza: str) -> CasoCarga:
    """O caso padrão da natureza (id vazio): não fica gravado no edifício."""
    return CasoCarga(natureza, natureza, "caso padrão", "")


def casos_do_edificio(edificio) -> list[CasoCarga]:
    """Os dois padrões e os do usuário, nesta ordem."""
    return [padrao(n) for n in NATUREZAS_CARGA] + list(getattr(edificio, "casos_carga", None) or [])


def caso_da_carga(edificio, carga) -> CasoCarga:
    """O caso a que a carga pertence; id desconhecido cai no padrão da natureza (a validação acusa o erro)."""
    ident = getattr(carga, "caso", "") or ""
    if ident:
        for c in getattr(edificio, "casos_carga", None) or []:
            if c.id == ident:
                return c
    return padrao(getattr(carga, "natureza", NATUREZAS_CARGA[0]))


def cargas_do_edificio(edificio) -> list[tuple[str, Any, Any]]:
    """(caminho legível, dono, carga) de toda carga lançada que aponta para caso: por área e lineares de lajes, vigas
    e escadas, e as pontuais das plantas."""
    saida = []
    for pav in edificio.pavimentos:
        for lista in ("lajes", "vigas", "escadas"):
            for x in getattr(pav, lista, ()):
                for c in getattr(x, "cargas", None) or []:
                    saida.append((f"{pav.nome}, {x.nome}", x, c))
                for c in getattr(x, "cargas_lineares", None) or []:
                    saida.append((f"{pav.nome}, {x.nome}", x, c))
        for c in getattr(pav, "cargas_pontuais", ()):     # D-462: uma entrada por parcela
            for natureza in NATUREZAS_CARGA:
                saida.append((f"{pav.nome}, {c.nome}", c, _ParcelaPontual(c, natureza)))
        for c in getattr(pav, "cargas_cobertura", ()):    # D-464: idem, por parcela
            for natureza in NATUREZAS_CARGA:
                saida.append((f"{pav.nome}, {c.nome}", c, _ParcelaPontual(c, natureza)))
    return saida


class _ParcelaPontual:
    """A parcela de uma natureza da carga pontual, vista como carga com `natureza` e `caso`."""

    def __init__(self, carga, natureza: str) -> None:
        self.carga, self.natureza = carga, natureza

    @property
    def caso(self) -> str:
        return self.carga.caso(self.natureza)


def em_uso(edificio, caso_id: str) -> int:
    """Quantas cargas (parcelas) usam o caso."""
    return sum(1 for _c, _d, carga in cargas_do_edificio(edificio) if getattr(carga, "caso", "") == caso_id)


def validar_casos(edificio, base: str) -> list:
    """Nome preenchido e único (contando os padrões), natureza conhecida, id único; cada carga aponta para caso que
    existe e tem a mesma natureza dele (a natureza decide o caso padrão em que soma, D-460)."""
    from estructo.modelo import ERRO, Problema
    p: list = []
    casos = getattr(edificio, "casos_carga", None)
    if not isinstance(casos, list):
        return [Problema(ERRO, f"{base}.casos_carga", f"{edificio.nome}: casos de carga inválidos.")]
    nomes = [n.casefold() for n in NATUREZAS_CARGA]
    ids: set[str] = set()
    por_id = {}
    for k, c in enumerate(casos):
        b = f"{base}.casos_carga[{k}]"
        if not isinstance(c, CasoCarga):
            p.append(Problema(ERRO, b, f"{edificio.nome}: caso de carga inválido."))
            continue
        nome = c.nome.strip() if isinstance(c.nome, str) else ""
        if not nome:
            p.append(Problema(ERRO, f"{b}.nome", f"{edificio.nome}: caso de carga sem nome."))
        elif nome.casefold() in nomes:
            p.append(Problema(ERRO, f"{b}.nome", f"{edificio.nome}: nome de caso de carga repetido ({nome})."))
        nomes.append(nome.casefold())
        if c.natureza not in NATUREZAS_CARGA:
            p.append(Problema(ERRO, f"{b}.natureza", f"{edificio.nome}: {nome or 'caso'} com natureza desconhecida "
                                                     f"({c.natureza})."))
        if not isinstance(c.id, str) or not c.id or c.id in ids:
            p.append(Problema(ERRO, f"{b}.id", f"{edificio.nome}: {nome or 'caso'} com identificador inválido ou "
                                               "repetido."))
        ids.add(c.id)
        por_id[c.id] = c
    for onde, _dono, carga in cargas_do_edificio(edificio):
        ident = getattr(carga, "caso", "")
        if not isinstance(ident, str):
            p.append(Problema(ERRO, f"{base}.casos_carga", f"{onde}: caso de carga inválido numa carga."))
            continue
        if not ident:
            continue
        caso = por_id.get(ident)
        if caso is None:
            p.append(Problema(ERRO, f"{base}.casos_carga", f"{onde}: carga num caso que não existe."))
        elif caso.natureza != carga.natureza:
            p.append(Problema(ERRO, f"{base}.casos_carga", f"{onde}: carga {carga.natureza.lower()} no caso "
                                                           f"{caso.nome} ({caso.natureza.lower()})."))
    return p
