"""Avisos da Análise na Central de avisos e erros (P.13, regra do Eng. Rodrigo de 13/11/2026 14h22 em Cuiabá). Sem Qt.

`avisos_de_analise(projeto, edificio, resultados)` converte o que o gerador do modelo analítico, a checagem K.6 e o
solver devolvem no formato da Central (`estructo.avisos.Aviso`), com o prefixo ANA- antes do código de origem
(ANA-K2-NO-SOLTO, ANA-S7-MURO-TOPO…): o código de origem já é estável e é o que os testes e a documentação citam.

`resultados` é uma sequência com qualquer mistura de:
- `contrato.AnalysisSnapshot` (pórtico ou grelha): os `diagnosticos` dele;
- `contrato.Diagnostico` solto;
- `solver.snapshot.Bloqueado`: os diagnósticos que bloquearam o solver;
- `solver.nucleo.Mecanismo` (ou `MecanismoLocalizado`): vira ANA-MECANISMO, erro grave, um por elemento envolvido.

Gravidade (só a consistência do modelo é erro grave, regra de 13/11/2026):
- erro grave: os erros de consistência do lançamento, em `GRAVES` (nó sem barra, grupo sem caminho até um apoio,
  mecanismo achado pela checagem ou pelo solver, pilar que nasce em viga sem viga sob ele, contorno de pilar inválido,
  trecho de viga sem comprimento, apoio declarado que a viga não encontra, linha do muro inválida, muro sem dado do
  solo). Só os erros do gerador e da checagem: os avisos deles (escada sem apoio, desconexo…) ficam aviso;
- erro: os outros erros do gerador e do solver (o pedido que o solver ainda não resolve, S2-*, e as conferências
  internas do contrato): o resultado não serve, mas a causa não é o lançamento;
- aviso: os avisos do gerador e do solver.

Elemento e planta: `elemento_id` do diagnóstico vira o link quando é um elemento do edifício (a planta do marcador é a
dele); quando é uma planta, vira `pavimento_id`, sem link de elemento. Diagnósticos repetidos (mesmo código, elemento
e mensagem, de snapshots diferentes) entram uma vez.
"""
from __future__ import annotations

from dataclasses import replace

from estructo import avisos as av

PREFIXO = "ANA-"

# erros de consistência do modelo (bloqueiam o processamento): o resto dos erros é ERRO
GRAVES = frozenset({
    "K2-NO-SOLTO", "K2-SEM-APOIO", "K2-NASCE-VIGA", "K2-SECAO", "K2-BARRA-CURTA", "K2-APOIO-SEM-ENCONTRO",
    "K3-NO-SOLTO", "K3-SEM-APOIO",
    "K2-CARGA-SEM-PECA", "K2-PLANO-SEM-PECA",     # MET.35
    "K6-NO-SOLTO", "K6-SEM-APOIO", "K6-NO-ROTULADO",
    "S7-MURO-LINHA", "S7-MURO-SOLO",
})
MECANISMO = "MECANISMO"


# avisos da grelha e do pórtico que o processamento global leva à Central: só os que apontam resultado contra a segurança.
# Os outros (hipóteses do modelo, medidas aproximadas) seguem no snapshot
CARGA_FORA = frozenset({          # parte da carga lançada não entra na análise
    "K4-SEM-BARRA", "K4-PONTUAL-SEM-APOIO", "K4-PONTUAL-PILAR-SEM-BARRA", "K4-COBERTURA-SEM-APOIO",
    "K4-RESERVATORIO-SEM-APOIO", "K4-NASCENDO-SEM-VIGA", "K4-NASCENDO-SEM-LAJE", "K4-NASCENDO-CASO",
    "K9-ESCADA-SEM-APOIO", "EMP-SEM-PILAR", "K4-STEEL-DECK-SEM-APOIO", "K4-CARGA-CONCENTRADA-FORA",
    "K4-BARRA-SEM-PORTICO", "K4-BARRA-SEM-VIGA", "K4-BARRA-CASO",
    "K9-ESCADA-SEM-APOIO", "EMP-SEM-PILAR", "K2-CARGA-SEM-PECA", "K2-PLANO-SEM-PECA", "K2-CARGA-FORA",
})
LANCAMENTO_FORA = frozenset({     # apoio, articulação, mola ou junta do lançamento que o modelo não tem
    "K2-VIGA-SEM-APOIO", "K2-ARTICULACAO-SEM-TRECHO", "K3-ARTICULACAO-SEM-TRECHO", "K3-BASE-ELASTICA-SEM-NO", "K3-RAMPA-SEM-APOIO", "K3-RAMPA-SOLTA",
    "K2-CORPOS", "K3-CORPOS",
})
RESULTADO_ABSURDO = frozenset({"K2-DESLOCAMENTO", "K3-DESLOCAMENTO"})       # `deslocamento_absurdo` (D-2911)
DO_GLOBAL = frozenset({"K3-LAJE-NO-PILAR-DA-PECA"}) | CARGA_FORA | LANCAMENTO_FORA | RESULTADO_ABSURDO


def diagnosticos_do_global(por_pavimento, portico=()) -> list:
    """Os diagnósticos `DO_GLOBAL` de {nome do pavimento: diagnósticos da grelha}: o mesmo aviso em vários pavimentos sai
    uma vez, com os nomes deles no fim. `portico`: os do pórtico, sem os do elemento que a grelha já acusou igual."""
    onde: dict = {}
    for nome, diagnosticos in por_pavimento.items():
        for d in diagnosticos:
            if d.codigo in DO_GLOBAL:
                onde.setdefault(d, []).append(nome)
    return [replace(d, mensagem=f"{d.mensagem}. Pavimento{'s' if len(nomes) > 1 else ''}: {', '.join(nomes)}")
            for d, nomes in onde.items()] + \
        [d for d in dict.fromkeys(portico) if d.codigo in DO_GLOBAL
         and not any(g.codigo[3:] == d.codigo[3:] and g.elemento_id == d.elemento_id for g in onde)]


def _indice(edificio) -> tuple[dict[str, tuple[str, str | None]], set[str]]:
    """{id do elemento: (nome, id da planta ou None)} e os ids das plantas."""
    elementos: dict[str, tuple[str, str | None]] = {}
    for pav in edificio.pavimentos:
        for nome_lista in ("vigas", "lajes", "muros", "escadas", "aberturas", "blocos", "cargas_pontuais",
                           "cargas_cobertura", "cargas_reservatorio", "cargas_empuxo"):
            for el in getattr(pav, nome_lista, ()) or ():
                elementos[el.id] = (getattr(el, "nome", el.id), pav.id)
    for p in getattr(edificio, "pilares", ()) or ():
        elementos.setdefault(p.id, (getattr(p, "nome", p.id), None))
    return elementos, {p.id for p in edificio.pavimentos}


def _diagnosticos(resultados):
    from estructo.analitico import contrato as ct
    from estructo.analitico.solver import nucleo as nu
    from estructo.analitico.solver import snapshot as ss
    for r in resultados or ():
        if isinstance(r, ct.Diagnostico):
            yield r
        elif isinstance(r, ss.Bloqueado):
            for d in r.diagnosticos:
                # o solver troca cada erro do gerador por S2-SNAPSHOT ("…: <código>"): volta ao código de origem, para a
                # gravidade e a deduplicação com o snapshot (a mensagem de origem só vem no snapshot)
                if d.codigo == "S2-SNAPSHOT" and ": " in d.mensagem:
                    origem = d.mensagem.rsplit(": ", 1)[1].strip()
                    yield ct.Diagnostico("erro", origem, f"a análise não rodou ({origem})", d.elemento_id)
                else:
                    yield d
        elif isinstance(r, ss.MecanismoLocalizado):
            elementos = sorted({e for _n, _gl, els in r.locais for e in els})
            for e in elementos or [""]:
                yield ct.Diagnostico("erro", MECANISMO, f"mecanismo no modelo analítico (seção 10): {r}", e)
        elif isinstance(r, nu.Mecanismo):
            yield ct.Diagnostico("erro", MECANISMO, f"mecanismo no modelo analítico (seção 10): {r}", "")
        elif hasattr(r, "diagnosticos"):
            yield from r.diagnosticos
        else:
            raise TypeError(f"resultado da análise de tipo inesperado: {type(r).__name__}")


def gravidade(d) -> str:
    if d.gravidade != "erro":
        return av.AVISO
    return av.ERRO_GRAVE if d.codigo in GRAVES or d.codigo == MECANISMO else av.ERRO


def avisos_de_analise(projeto, edificio, resultados) -> list[av.Aviso]:
    """Os diagnósticos da análise no formato da Central (ver o docstring do módulo). `projeto` fica pela assinatura
    comum das frentes."""
    elementos, plantas = _indice(edificio)
    diags = list(_diagnosticos(resultados))
    # o erro de origem que já veio com a mensagem do gerador dispensa o repasse do Bloqueado
    com_mensagem = {(d.codigo, d.elemento_id or "") for d in diags if not d.mensagem.startswith("a análise não rodou")}
    vistos: set[tuple[str, str, str]] = set()
    saida: list[av.Aviso] = []
    for d in diags:
        chave = (d.codigo, d.elemento_id or "", d.mensagem)
        if chave in vistos or (d.mensagem.startswith("a análise não rodou")
                               and (d.codigo, d.elemento_id or "") in com_mensagem):
            continue
        vistos.add(chave)
        ident = d.elemento_id or None
        if ident in plantas:
            elemento, planta = None, ident
        elif ident in elementos:
            elemento, planta = ident, elementos[ident][1]
        else:
            elemento, planta = None, None            # id interno do modelo (nó, barra) ou vazio: aviso do edifício
        mensagem = d.mensagem
        if elemento is not None and elementos[elemento][0] not in mensagem:
            mensagem = f"{elementos[elemento][0]}: {mensagem}"
        mensagem = mensagem[:1].upper() + mensagem[1:]
        if not mensagem.rstrip().endswith((".", "…")):
            mensagem = mensagem.rstrip() + "."
        saida.append(av.Aviso(PREFIXO + d.codigo, gravidade(d), mensagem, elemento, av.ANALISE, planta))
    return sorted(saida, key=lambda a: (av.GRAVIDADES.index(a.gravidade), a.codigo, a.elemento_id or "", a.mensagem))


__all__ = ["avisos_de_analise", "diagnosticos_do_global", "gravidade", "CARGA_FORA", "DO_GLOBAL", "GRAVES", "PREFIXO", "RESULTADO_ABSURDO"]
