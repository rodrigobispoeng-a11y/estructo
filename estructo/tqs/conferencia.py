"""T.5N2c: conferência lado a lado da armadura importada do TQS com a armação calculada pelo Estructo. Sem Qt.

Os detalhes são gerados duas vezes pelo `aplicacoes.detalhar.gerar`: com a armadura do TQS (o edifício como está) e
com a armação do Estructo (uma cópia do edifício sem as armaduras importadas: `Viga`, `Pilar` e `BlocoEstacas`
`.armadura_tqs` e `Pavimento.armadura_lajes_tqs`). Para cada detalhe com armadura do TQS, o peso de aço por aço e
bitola dos ferros dos dois desenhos (`relacao_ferros.resumo`, sem perdas: a comparação é do que está desenhado).
A grelha das vigas é resolvida em cada edifício (a armação importada entra no processamento da viga), os
processamentos de pilares e fundações valem para os dois (a armadura do TQS só entra no detalhe).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, replace

from estructo.desenho import relacao_ferros as rf
from estructo.tqs.trava import armadura_do_detalhe, elemento_do_detalhe

TIPOS = ("vigas", "pilares", "blocos", "sapatas", "lajes")
ROTULO = {"viga": "viga", "pilar": "pilar", "bloco": "bloco", "sapata": "sapata", "laje": "lajes"}


@dataclass(frozen=True)
class LinhaBitola:
    aco: str
    bitola: str
    kg_tqs: float
    kg_estructo: float


@dataclass(frozen=True)
class Conferencia:
    documento: str
    tipo: str                       # "viga", "pilar", "bloco", "sapata" ou "laje"
    linhas: tuple[LinhaBitola, ...]
    # T.6: divergências do detalhe com a tabela de ferros do TQS; None = sem a tabela do TQS
    tabela: tuple[str, ...] | None = None

    @property
    def kg_tqs(self) -> float:
        return sum(x.kg_tqs for x in self.linhas)

    @property
    def kg_estructo(self) -> float:
        return sum(x.kg_estructo for x in self.linhas)

    @property
    def diferenca(self) -> float | None:
        """(TQS − Estructo) / Estructo; None sem aço no Estructo."""
        return (self.kg_tqs - self.kg_estructo) / self.kg_estructo if self.kg_estructo > 0 else None


def _pesos(docs) -> dict[tuple[str, str], float]:
    saida: dict[tuple[str, str], float] = {}
    for doc in docs:                # um elemento: sem o multiplicador do detalhe igualado
        for ln in rf.resumo(doc, perdas=0.0).linhas:
            saida[(ln.aco, ln.bitola)] = saida.get((ln.aco, ln.bitola), 0.0) + ln.peso_kgf
    return saida


def comparar(doc_tqs, doc_estructo, tipo: str = "", nome: str = "") -> Conferencia:
    """O peso por aço e bitola dos detalhes do mesmo elemento: um documento de cada lado, ou listas (o pilar que o TQS
    desenha em duas folhas e o Estructo numa)."""
    lt = doc_tqs if isinstance(doc_tqs, (list, tuple)) else [doc_tqs]
    le = doc_estructo if isinstance(doc_estructo, (list, tuple)) else [doc_estructo]
    pt, pe = _pesos(lt), _pesos(le)

    def ordem(k):
        return k[0], float(k[1].replace(",", "."))
    linhas = tuple(LinhaBitola(a, b, pt.get((a, b), 0.0), pe.get((a, b), 0.0)) for a, b in sorted(set(pt) | set(pe),
                                                                                              key=ordem))
    return Conferencia(nome or lt[0].nome, tipo, linhas)


def sem_armadura_tqs(edificio):
    """Cópia do edifício com a armação do Estructo em todos os elementos (sem as armaduras importadas)."""
    e = copy.deepcopy(edificio)
    for p in e.pilares:
        p.armadura_tqs = {}
    for pav in e.pavimentos:
        pav.armadura_lajes_tqs = {}
        for x in (*pav.vigas, *getattr(pav, "blocos", []), *getattr(pav, "sapatas", [])):
            x.armadura_tqs = {}
    return e


def tem_armadura_tqs(edificio) -> bool:
    """Algum elemento com armadura importada do TQS (os campos que `sem_armadura_tqs` limpa)."""
    if any(getattr(p, "armadura_tqs", None) for p in edificio.pilares):
        return True
    return any(getattr(pav, "armadura_lajes_tqs", None) or any(getattr(x, "armadura_tqs", None)
                                                               for x in (*pav.vigas, *getattr(pav, "blocos", []),
                                                                         *getattr(pav, "sapatas", [])))
               for pav in edificio.pavimentos)


def conferir(projeto, edificio, tipos=TIPOS, pilares=None, sapatas=None, blocos=None) -> tuple[list[Conferencia],
                                                                                              list[str]]:
    """(conferência de cada elemento com armadura do TQS, na ordem dos detalhes; avisos dos elementos que o Estructo
    não detalha). Os detalhes são juntados por elemento (o pilar em folhas diferentes nos dois lados)."""
    from estructo.aplicacoes import detalhar as dtl
    if not tem_armadura_tqs(edificio):
        # ES.6 (28/11/2026): sem armadura importada não há o que conferir; antes, os detalhes do edifício inteiro eram
        # gerados duas vezes (minutos no edifício-modelo, com a tela parada) para no fim não achar nenhum
        return [], []
    copia = sem_armadura_tqs(edificio)
    docs_t, _ = dtl.gerar(projeto, edificio, tipos, pilares, sapatas, blocos, {}, {})
    docs_e, _ = dtl.gerar(projeto, copia, tipos, pilares, sapatas, blocos, {}, {})

    def chave(tipo, elem, face):
        return tipo, elem.id, face
    do_tqs: dict[tuple, list] = {}
    nomes: dict[tuple, str] = {}
    tabelas: dict[tuple, list] = {}
    for d in docs_t:
        achada = armadura_do_detalhe(edificio, d)
        if achada is not None:
            k = chave(achada.tipo, achada.elemento, achada.face)
            do_tqs.setdefault(k, []).append(d)
            nomes.setdefault(k, d.nome if achada.tipo == "laje" else achada.elemento.nome)
            if achada.dados.get("tabela") is not None:
                tabelas[k] = achada.dados["tabela"]
    do_estructo: dict[tuple, list] = {}
    for d in docs_e:
        achado = elemento_do_detalhe(copia, d)
        if achado is not None:
            do_estructo.setdefault(chave(achado[0], achado[1], achado[3]), []).append(d)
    saida, avisos = [], []
    for k, lt in do_tqs.items():
        le = do_estructo.get(k)
        if not le:
            avisos.append(f"{nomes[k]}: o Estructo não detalha este elemento; sem conferência")
            continue
        c = comparar(lt, le, k[0], nomes[k])
        if k in tabelas:
            c = replace(c, tabela=tuple(x.mensagem for x in conferir_tabela(nomes[k], lt, tabelas[k])))
        saida.append(c)
    return saida, avisos


def conferir_tabela(nome: str, docs, tabela: list) -> list:
    """T.6: as posições dos detalhes do elemento com a armadura do TQS (`relacao_ferros.posicoes`, sem o multiplicador
    do igualado: a tabela do TQS é por elemento) contra a tabela de ferros do TQS (`armadura_tqs["tabela"]`)."""
    from estructo.tqs.tabela_ferros import PosicaoTQS
    from estructo.tqs.tabela_ferros import comparar as comparar_tabela
    posicoes = [p for d in docs for p in rf.posicoes(d)]
    unicas = {p.marca: p for p in posicoes}             # o pilar em duas folhas repete a marca
    return comparar_tabela(nome, list(unicas.values()), [PosicaoTQS(*x) for x in tabela])


def linhas_da_conferencia(conferencias: list[Conferencia]) -> list[tuple[str, str]]:
    """(rótulo, valor) da janela de consulta: uma linha por elemento (totais), uma por bitola e o total geral."""
    def kg(v):
        return f"{v:.1f}".replace(".", ",")

    def pct(c):
        return "—" if c is None else f"{100 * c:+.0f} %"
    saida = []
    for c in conferencias:
        saida.append((f"{c.documento} ({ROTULO.get(c.tipo, c.tipo)})",
                      f"TQS {kg(c.kg_tqs)} kg × Estructo {kg(c.kg_estructo)} kg ({pct(c.diferenca)})"))
        for x in c.linhas:
            saida.append((f"    {x.aco} ø{x.bitola}", f"{kg(x.kg_tqs)} × {kg(x.kg_estructo)} kg"))
        if c.tabela is not None:                       # T.6
            saida.append(("    Tabela de ferros do TQS", "confere" if not c.tabela else
                          f"{len(c.tabela)} divergência(s)"))
            saida += [("        ", m) for m in c.tabela]
    if conferencias:
        t, e = sum(c.kg_tqs for c in conferencias), sum(c.kg_estructo for c in conferencias)
        saida.append(("Total", f"TQS {kg(t)} kg × Estructo {kg(e)} kg ({pct((t - e) / e if e > 0 else None)})"))
    return saida
