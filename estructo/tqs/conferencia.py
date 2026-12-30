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
    # T.6c: o resumo de aço da prancha do TQS do elemento (`tabela_ferros.resumos_da_pasta`); None = sem a listagem
    resumo: dict | None = None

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
    resumos: dict[tuple, dict] = {}
    for d in docs_t:
        achada = armadura_do_detalhe(edificio, d)
        if achada is not None:
            k = chave(achada.tipo, achada.elemento, achada.face)
            do_tqs.setdefault(k, []).append(d)
            nomes.setdefault(k, d.nome if achada.tipo == "laje" else achada.elemento.nome)
            if achada.dados.get("tabela") is not None:
                tabelas[k] = achada.dados["tabela"]
            if achada.dados.get("resumo") is not None:
                resumos[k] = achada.dados["resumo"]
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
        if k in resumos:
            c = replace(c, resumo=resumos[k])
        saida.append(c)
    return saida, avisos


def conferir_tabela(nome: str, docs, tabela: list) -> list:
    """T.6: as posições dos detalhes do elemento com a armadura do TQS (`relacao_ferros.posicoes`, sem o multiplicador
    do igualado: a tabela do TQS é por elemento) contra a tabela de ferros do TQS (`armadura_tqs["tabela"]`)."""
    from estructo.tqs.tabela_ferros import PosicaoTQS
    from estructo.tqs.tabela_ferros import comparar as comparar_tabela
    unicas: dict = {}                                    # o pilar em duas folhas repete a marca
    vistos: dict = {}
    for d in docs:
        # T.7c: a prumada partida em trechos («Lances 1 - 9», «Lances 10 - 17»): a posição que passa por mais de um soma
        trecho = tuple(la.get("nivel") for la in (getattr(d, "aplicacao", None) or {}).get("lances") or () if isinstance(la, dict))
        for p in rf.posicoes(d):
            if p.marca in unicas and trecho and trecho not in vistos[p.marca]:
                a = unicas[p.marca]
                unicas[p.marca] = replace(p, quantidade=a.quantidade * a.grupos + p.quantidade * p.grupos, grupos=1)
            else:
                unicas[p.marca] = p
            vistos.setdefault(p.marca, set()).add(trecho)
    # D-1010: as marcas de estribo (C do Estructo, pontas a 135°, D-524)
    estribos = {o.ferro.marca for d in docs for o in d.objetos if o.ferro is not None
                and (o.ferro.tipo == "estribo" or o.ferro.uso == "estribo")}
    return comparar_tabela(nome, list(unicas.values()), [PosicaoTQS(*x) for x in tabela], estribos)


def _peso_confere(peso_tqs: float, desenhado: float, tolerancia: float | None = None) -> str:
    """T.6c: o peso da listagem do TQS (kgf inteiro, sem perdas) × o do desenho importado (`relacao_ferros.resumo`
    sem perdas, massa nominal da NBR 7480:2022, Tabela B.1); confere até a tolerância da D-797 (decidida em 05/12/2026) (a resolução
    da listagem; 1 kgf no elemento)."""
    from estructo.tqs.tabela_ferros import TOLERANCIA_KGF
    tol = TOLERANCIA_KGF if tolerancia is None else tolerancia
    texto = f"{peso_tqs:g} kgf × {desenhado:.1f} kg desenhados".replace(".", ",")
    return texto + (": confere" if abs(peso_tqs - desenhado) <= tol else ": diverge") + " (tolerância D-797)"



def linhas_das_pranchas(conferencias: list[Conferencia]) -> list[tuple[str, str]]:
    """T.6c: por prancha do TQS, o resumo de aço por aço e bitola da listagem × a soma dos desenhos importados dos
    elementos dela; só quando a conferência tem todos os elementos da prancha (senão, a prancha sai incompleta)."""
    pranchas: dict[str, list] = {}
    for c in conferencias:
        if c.resumo is not None:
            pranchas.setdefault(c.resumo["prancha"], []).append(c)
    saida = []
    for prancha, cs in sorted(pranchas.items()):
        nomes = {c.resumo.get("nome", c.documento) for c in cs}      # o nome da listagem (a laje pelo título)
        faltam = [n for n in cs[0].resumo["elementos"] if n not in nomes]
        if faltam:
            saida.append((f"Prancha {prancha} (TQS)", f"resumo de aço sem conferência: faltam {', '.join(faltam)}"))
            continue
        desenhado: dict[tuple[str, float], float] = {}
        for c in cs:
            for x in c.linhas:
                if x.kg_tqs <= 0.0:
                    continue                          # bitola só do lado do Estructo
                k = (x.aco, float(x.bitola.replace(",", ".")))
                desenhado[k] = desenhado.get(k, 0.0) + x.kg_tqs
        saida.append((f"Prancha {prancha} (TQS)", "resumo de aço"))
        from estructo.tqs.tabela_ferros import ACO_DO_TQS, tolerancia_bitola_kgf
        listados = set()
        for aco, bit, _m, peso in cs[0].resumo["bitolas"]:
            k = (ACO_DO_TQS.get(aco, aco), float(bit))
            listados.add(k)
            saida.append((f"    {k[0]} ø{bit:g}".replace(".", ","),
                          _peso_confere(peso, desenhado.get(k, 0.0), tolerancia_bitola_kgf(float(bit)))))
        for k in sorted(set(desenhado) - listados):
            saida.append((f"    {k[0]} ø{k[1]:g}".replace(".", ","),
                          _peso_confere(0, desenhado[k], tolerancia_bitola_kgf(k[1]))))
    return saida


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
        if c.resumo is not None:                      # T.6c: o peso do elemento no resumo do TQS
            saida.append(("    Resumo de aço do TQS", _peso_confere(c.resumo["peso"], c.kg_tqs)))
    saida += linhas_das_pranchas(conferencias)
    if conferencias:
        t, e = sum(c.kg_tqs for c in conferencias), sum(c.kg_estructo for c in conferencias)
        saida.append(("Total", f"TQS {kg(t)} kg × Estructo {kg(e)} kg ({pct((t - e) / e if e > 0 else None)})"))
    return saida


CODIGO_TABELA = "TQS-TAB"


def _divergencias_por_elemento(edificio) -> list[tuple]:
    """T.6b: [(armadura do detalhe, nome, divergências)] por elemento com a tabela de ferros do TQS, pelos detalhes
    gravados no edifício (`Edificio.documentos`, D-262). Sem gerar detalhe novo: a Central refaz isto a cada abertura."""
    grupos: dict[tuple, list] = {}
    achados: dict[tuple, object] = {}
    for doc in getattr(edificio, "documentos", []) or []:
        try:
            achada = armadura_do_detalhe(edificio, doc)
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        if achada is None or achada.dados.get("tabela") is None:
            continue
        k = (achada.tipo, achada.elemento.id if achada.elemento is not None else "", achada.face)
        grupos.setdefault(k, []).append(doc)
        achados.setdefault(k, (achada, doc.nome if achada.tipo == "laje" else achada.elemento.nome))
    saida = []
    for k, docs in grupos.items():
        achada, nome = achados[k]
        try:
            divs = conferir_tabela(nome, docs, achada.dados["tabela"])
        except (ValueError, KeyError, TypeError, AttributeError):
            continue                # tabela gravada malformada: fica sem conferência, sem derrubar a Central
        saida.append((achada, nome, divs))
    return saida


def avisos_da_tabela(projeto, edificio) -> list:
    """T.6b (Central de avisos, P.13): um erro TQS-TAB por posição do detalhe importado do TQS que não confere com a
    tabela de ferros do próprio TQS (aço, ø, quantidade, C ± 1 cm; `tabela_ferros.comparar`). Erro: a armadura lida não
    é a que o TQS listou, o detalhe não serve como está; a posição não vira ferro do editor (`posicoes_divergentes`)."""
    from estructo import avisos as av
    saida = []
    for achada, nome, divs in _divergencias_por_elemento(edificio):
        el = achada.elemento.id if achada.tipo != "laje" and achada.elemento is not None else None
        pav = achada.pavimento.id if getattr(achada, "pavimento", None) is not None else None
        for d in divs:
            saida.append(av.Aviso(CODIGO_TABELA, av.ERRO, f"{nome}: {d.mensagem}; posição divergente, conferir antes de "
                                  "levar ao editor", el, av.TQS, pav))
    return saida


def divergencias(edificio) -> list[tuple]:
    """[(nome do elemento, `Divergencia`)] dos detalhes gravados com a tabela de ferros do TQS."""
    return [(nome, d) for _a, nome, divs in _divergencias_por_elemento(edificio) for d in divs]


def posicoes_divergentes(edificio, elemento, face: str | None = None) -> set[int]:
    """T.6b: as posições (N) do detalhe importado do elemento que não conferem com a tabela de ferros do TQS; o passo
    que leva as posições ao editor de armaduras (T.7) não as converte. Vazio também para o elemento sem tabela do TQS:
    o T.7 deve excluir esse elemento à parte (sem conferência não há posição conferida)."""
    saida: set[int] = set()
    for achada, _nome, divs in _divergencias_por_elemento(edificio):
        if achada.elemento is elemento and (face is None or achada.face == face):
            saida |= {d.pos for d in divs if d.pos is not None}
    return saida
