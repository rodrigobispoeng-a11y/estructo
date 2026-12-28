"""PC.4: a planta de cargas «ABNT NBR 6122» do TQS (Pórtico-TQS › Planta de cargas › ABNT NBR 6122; PORLID2.DWG e
PORLID2.XLSX da V26), com a estrutura fixa que não depende do tamanho do edifício:

- Grupo A, combinações sem vento: Fz máximo e mínimo;
- Grupo B, combinações em que o vento não é a ação variável principal: Fz, Fx, Fy, Mx e My máximos e mínimos;
- Grupo C, combinações em que o vento é a ação variável principal: os mesmos dez extremos.

Cada extremo traz os cinco esforços concomitantes da mesma combinação, na ordem Fz, Fx, Fy, Mx, My.

Regras lidas em duas obras de teste processadas no TQS V26 (23/12/2026; D-2265):
- entram as combinações de «Pilares e fundações» (ELU2, com a sobrecarga reduzida) e, sem redução, as do ELU1; as do
  pórtico e as do VTN juntas; FOGO e COMBFLU ficam de fora;
- vento principal = o que entra sem o ψ0 (fator 1,0 na combinação característica); com 0,6·VENT, não é o principal;
- «Valores de cálculo» (o padrão) são os característicos × γf; «Valores característicos», sem ele;
- as plantas ELS (raras, frequentes e quase permanentes) têm os mesmos grupos e a mesma escolha de valores: com
  «Valores de cálculo» o TQS multiplica também as de serviço por γf, e diz isso na nota (D-2266); as do VTN não entram. Na frequente o vento
  só entra como principal (0,3·VENT = ψ1), no Grupo C. O grupo sem combinação não aparece.

Conferência com os números do TQS (`tools/bench/placar_porlid2.py`; as reações do RSX da obra-padrão nestas regras): os
330 extremos com a mesma combinação do PORLID2 e os cinco esforços iguais nas duas casas.
"""
from __future__ import annotations

from dataclasses import replace

from estructo.analitico import combinacoes as cm
from estructo.analitico.carga_concentrada_piso import sem_a_posicao
from estructo.aplicacoes import etapas_no_calculo as ec
from estructo.fundacoes import planta_cargas as pc
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao

GRUPOS = {"A": "Grupo A - COMBINAÇÕES SEM VENTO",
          "B": "Grupo B - COMBINAÇÕES ONDE VENTO NÃO É AÇÃO VARIÁVEL PRINCIPAL",
          "C": "Grupo C - COMBINAÇÕES ONDE VENTO É AÇÃO VARIÁVEL PRINCIPAL"}
COMPONENTES = ("FZ", "FX", "FY", "MX", "MY")          # a ordem das colunas e dos extremos
ESTADOS = {"ELU": "PLANTA DE CARGAS ELU",
           cb.CARACTERISTICA: "PLANTA DE CARGAS ELS - COMBINAÇÕES RARAS",
           cb.FREQUENTE: "PLANTA DE CARGAS ELS - COMBINAÇÕES FREQUENTES",
           cb.QUASE_PERMANENTE: "PLANTA DE CARGAS ELS - COMBINAÇÕES QUASE PERMANENTES"}
ELS = (cb.QUASE_PERMANENTE, cb.FREQUENTE, cb.CARACTERISTICA)      # a ordem do diálogo do TQS, de baixo para cima
TIPO = "nbr6122"
_TOL = 1e-6


def grupo_do_vento(parcelas, tipos: dict[str, str], finalidade: str = cb.ELU) -> str:
    """A, B ou C pelas parcelas características (sem γf). O desaprumo conta como o vento (D-2265)."""
    fatores = [abs(f) for k, f in parcelas if tipos.get(k) in (cb.VENTO, cb.DESAPRUMO) and abs(f) > _TOL]
    if not fatores:
        return "A"
    if finalidade == cb.FREQUENTE:            # ψ1 na principal e ψ2 = 0 no vento secundário: se entra, é o principal
        return "C"
    return "C" if max(fatores) >= 1.0 - _TOL else "B"


def series() -> list[tuple[str, str, str]]:
    """(grupo, componente, extremo) na ordem da planta: A só com Fz; B e C com os cinco."""
    return [(g, c, e) for g in GRUPOS for c in (COMPONENTES[:1] if g == "A" else COMPONENTES) for e in pc.EXTREMOS]


def chave(estado: str, grupo: str, componente: str, extremo: str) -> str:
    return f"6122/{estado}/{grupo}/{componente} {extremo}"


def casos_els(snap, combs, finalidades, primeiro: int) -> list[pc.CasoPlanta]:
    """As combinações de serviço pedidas como casos da planta: só as do pórtico; as do VTN ficam para o ELU, como no
    TQS (D-2266)."""
    tipos, curtos = pc.tipos_dos_casos(snap), pc._curtos(snap.casos)
    saida, vistas = [], set()
    for c in combs:
        parcelas = tuple((k, f) for k, f in c.parcelas if f)
        repetida = (c.finalidade, tuple(sorted((k, round(f, 9)) for k, f in parcelas)))
        if c.finalidade not in finalidades or not parcelas or repetida in vistas:
            continue
        vistas.add(repetida)
        titulo = f"ELS/{c.finalidade}/{pc._classe(parcelas, tipos)}/{pc._texto(parcelas, curtos)}"
        saida.append(pc.CasoPlanta(primeiro + len(saida), titulo, titulo, "combinação", parcelas, grupo=c.finalidade))
    return saida


def extremos(por_combinacao: dict[str, dict], membros: dict[str, list[str]], casos, tipos: dict[str, str],
             estados=("ELU",)) -> dict[str, dict]:
    """{chave da série: {elemento: (vetor dos seis esforços, caso da combinação que dá o extremo)}}, sem γf."""
    por_curto = {c.curto: c for c in casos}
    saida: dict[str, dict] = {}
    for estado in estados:
        por_grupo: dict[str, list[tuple[str, pc.CasoPlanta]]] = {}
        for nome in membros.get("ELU2" if estado == "ELU" else estado, []):
            sem = sem_a_posicao(nome)
            caso = por_curto[sem.removesuffix(pc.SUFIXO_ELU2)]
            if sem != nome:                                   # D-4227
                caso = replace(caso, titulo=caso.titulo + nome.removeprefix(sem))
            por_grupo.setdefault(grupo_do_vento(caso.parcelas, tipos, cb.ELU if estado == "ELU" else estado),
                                 []).append((nome, caso))
        for g, comp, e in series():
            if g not in por_grupo:
                continue
            k = pc.COMPONENTES.index(comp)
            melhor: dict = {}
            for nome, caso in por_grupo[g]:
                for elemento, v in por_combinacao[nome].items():
                    atual = melhor.get(elemento)
                    if atual is None or (v[k] > atual[0][k] if e == "MAX" else v[k] < atual[0][k]):
                        melhor[elemento] = (v, caso)
            saida[chave(estado, g, comp, e)] = melhor
    return saida


def processar(edificio, portico, opcoes: pc.OpcoesPlantaCargas, casos, combs, gama_f: float):
    """(séries como casos, chaves das séries, linhas) para o desenho (`planta_cargas.processar`)."""
    snap, resultados = portico[0], portico[1]
    vtn = getattr(portico, "vtn", None)
    finalidades = [f for f in ELS if f in (opcoes.els or [])]
    combinacoes = [c for c in casos if c.tipo == "combinação" and c.grupo in ("ELU1", "ELU2")]
    combinacoes += casos_els(snap, combs, finalidades, len(casos) + 1)
    pontos = pc.pontos_de_carga(edificio, snap)
    agrupar, primeiros = pc.agrupador(edificio, [p.id for p in pontos], cm.posicoes_das_bases(snap), pontos)
    reacoes, membros = pc.reacoes_e_grupos(snap, resultados, combinacoes, vtn, getattr(portico, "enrijecido", None),
                                           agrupar, edificio)
    tipos, etapas = pc.tipos_dos_casos(snap), ec.na_planta_de_cargas(portico)
    reacoes, membros = pc.com_as_etapas(reacoes, membros, etapas)
    for x in etapas:                                  # PRE.10b: o valor de cálculo leva o γf da planta, maior que o da etapa (D-3616)
        combinacoes, tipos = [*combinacoes, *x.casos], x.tipos | tipos
    achados = extremos(reacoes, membros, combinacoes, tipos, ("ELU", *finalidades))
    return montar(edificio, achados, primeiros, opcoes, gama_f, pontos)


def montar(edificio, achados, primeiros, opcoes: pc.OpcoesPlantaCargas, gama_f: float, pontos=None):
    pilares = {p.id: p for p in pontos or pilares_da_fundacao(edificio)}
    rotulo = {"MAX": "Máximo", "MIN": "Mínimo"}
    saida = []
    for k in achados:
        _raiz, estado, g, serie = k.split("/")
        comp, e = serie.split(" ")
        saida.append(pc.CasoPlanta(len(saida) + 1, f"{comp.capitalize()} {rotulo[e]}", k, TIPO, grupo=f"{estado}/{g}",
                                   componente=comp, extremo=e, gama_f=gama_f))
    linhas = []
    for nome in sorted({n for d in achados.values() for n in d}, key=pc._numero_natural):
        valores, combinacoes = {}, {}
        for k, por in achados.items():
            if nome not in por:
                continue
            v, caso = por[nome]
            fator = opcoes.majorador * (gama_f if opcoes.valores == "calculo" else 1.0)
            valores[k] = tuple(x * fator for x in v)
            combinacoes[k] = caso
        linhas.append(pc.LinhaPlanta(nome, pilares[primeiros[nome]].id, valores, combinacoes))
    return saida, list(achados), linhas


def nota_dos_valores(opcoes: pc.OpcoesPlantaCargas, gama_f: float) -> str:
    # a Romans das pranchas não tem o γ
    g = f"{gama_f:.2f}".replace(".", ",")
    if opcoes.valores == "calculo":
        return f"VALORES DE CÁLCULO (USADO GAMA F = {g})"
    return f"VALORES CARACTERÍSTICOS (PARA VALORES DE CÁLCULO, MULTIPLICAR POR GAMA F = {g})"
