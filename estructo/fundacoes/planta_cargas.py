"""Planta de cargas na fundação como a do TQS (Pórtico-TQS › Planta de cargas, docs.tqs.com.br «Planta de Cargas
(Reações) na Fundação» e «Esforços para Dimensionamento»; arquivos ESPACIAL/PORLID2.DAT e PORLID.DXF da V26).

Pedido do Eng. Rodrigo (13/12/2026): os mesmos casos de carga que o TQS lista na seleção da planta de cargas e a
tabela de cargas gerada na documentação e desenhada na prancha de locação.

Casos, numerados como o pórtico do TQS (EST-OP-VA, 86 casos; OBRA-1, 62; OBRA-4, 143):
1. os casos simples: TODAS (todas as permanentes e acidentais dos pavimentos), PP, PERM, ACID, os demais do pórtico
   (EMPU, HIPER, ACID_R…) e os ventos «Vento (n) <ângulo>°»;
2. as cópias «- VTN» dos verticais (TODAS_V, PP_V, PERM_V, ACID_V), quando o pórtico tem o VTN (D-1054);
3. as combinações, com os valores CARACTERÍSTICOS (o TQS lista «ELU1/ACIDCOMB/PP+PERM+ACID+0.6VENT1»: os fatores
   das combinações últimas sem o γf, 0,86HIPER = 1,2/1,4): ELU1 (vigas e lajes), ELU2 (pilares e fundações, só quando
   difere do ELU1: ACID_R), FOGO e COMBFLU; depois as mesmas no VTN;
4. as envoltórias de cada grupo, FX, FY, FZ, MX, MY, MZ máximos e depois mínimos («ELU1-FX MAX»), cada linha com os
   esforços concomitantes da combinação que dá o extremo.

Sinais (observações da planta do TQS e D-215): FZ positiva de compressão (empurra o apoio de cima para baixo); FX, FY,
MX, MY e MZ são a ação do pilar no apoio, a reação com o sinal trocado (`analitico.combinacoes.acoes_na_fundacao`).

HIPÓTESES (dúvidas abertas): D-2260 (FOGO e COMBFLU = permanentes + ψ2 das variáveis, sem vento), D-2261 (valores de
1ª ordem, sem o 0,95·γz), D-2262 (as combinações com as permanentes favoráveis ficam de fora, como o TQS sem
«considerar γf favorável»), D-2263 (uma linha por pilar que nasce na fundação, com o nome do bloco ou da sapata;
o bloco de mais de um pilar numa linha só, os pilares somados no centro dele; ordem natural do nome).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace

from estructo.unidades import KN_POR_TF
from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao

COMPONENTES = ("FX", "FY", "FZ", "MX", "MY", "MZ")
UNIDADES = ("tf", "tf", "tf", "tfm", "tfm", "tfm")
EXTREMOS = ("MAX", "MIN")
# grupos de combinações do pórtico do TQS (CARRPOR.DAT, envoltórias), com os títulos da lista de casos
GRUPOS = {"ELU1": "Verificações de estado limite último - Vigas e lajes",
          "ELU2": "Verificações de estado limite último - Pilares e fundações",
          "FOGO": "Verificações em situação de incêndio",
          "COMBFLU": "Cálculo de fluência (método geral)"}
CASO_TODAS = "TODAS"
SUFIXO_VTN = "_V"
SUFIXO_ELU2 = "@ELU2"             # combinação do ELU1 calculada no pórtico das fundações (D-2022)
TITULO_VTN = " - VTN"
# casos do Estructo → nome curto e título do TQS
CURTOS = {"PP": ("PP", "Peso Próprio"), "Permanente": ("PERM", "Cargas permanentes"),
          "Variável": ("ACID", "Cargas acidentais"), "Variável reduzida": ("ACID_R", "Cargas acidentais - Reduzidas"),
          "Temperatura 1": ("TEMP1", "Temperatura (1)"), "Temperatura 2": ("TEMP2", "Temperatura (2)"),
          "Retração": ("RETR", "Retração"),                                                    # TR.2 (D-2742)
          "Empuxo": ("EMPU", "Empuxo"), "Peso do aterro": ("ATER", "Peso do aterro"),
          "Sobrecarga no aterro": ("SATER", "Sobrecarga no aterro"),
          "Hiperestático de protensão": ("HIPER", "Hiperestático de protensão"),
          "Forças de alívio de protensão": ("ALIV", "Forças de alívio de protensão")}
_FORA_DE_TODAS = {"Empuxo", "Peso do aterro", "Sobrecarga no aterro"}
_FAVORAVEIS = " (permanentes favoráveis)"


@dataclass(frozen=True)
class CasoPlanta:
    """Um caso da lista do TQS. `tipo`: «caso», «combinação» ou «envoltória». `parcelas`: (caso do pórtico, fator
    característico) do caso simples e da combinação; a envoltória tem `grupo`, `componente` e `extremo`."""
    numero: int
    titulo: str
    curto: str
    tipo: str
    parcelas: tuple[tuple[str, float], ...] = ()
    grupo: str = ""
    componente: str = ""
    extremo: str = ""
    vtn: bool = False
    gama_f: float = 1.0      # PC.4: o γf das séries da planta NBR 6122 (nota da tabela)


@dataclass
class OpcoesPlantaCargas:
    """O diálogo «Planta de cargas» do TQS (PORLID2.DAT), com os padrões do TQS e a seleção das entregas do escritório
    (OBRA-1, OBRA-4: envoltória ELU2 de FZ, MX e MY, máximos e mínimos, com Fz, Mx e My = «6 séries»)."""
    # PC.4: «geral» (PORLID, casos à escolha) ou «nbr6122» (PORLID2, estrutura fixa: `planta_cargas_6122`)
    modelo: str = "geral"
    valores: str = "calculo"          # nbr6122: calculo (× γf, padrão do TQS) | caracteristico
    els: list = field(default_factory=list)      # nbr6122: planta ELS junto (rara, frequente, quase permanente)
    # {chave do caso: componentes ligadas}; a chave é o nome curto (estável entre processamentos)
    selecao: dict = field(default_factory=lambda: {f"ELU2-{c} {e}": ["FZ", "MX", "MY"]
                                                   for e in EXTREMOS for c in ("FZ", "MX", "MY")})
    majorador: float = 1.0
    modulo: bool = False              # valores em módulo
    sistema: str = "global"           # global | local (eixos do pilar)
    planta_fundacoes: bool = False    # desenhar a planta de fundações junto (fatia seguinte)
    tabela: str = "global"            # global | por_pilar
    # pedido do Eng. Rodrigo (13/12/2026): os casos da tabela crescem na horizontal (padrão, uma faixa só, como o
    # PORLID) ou empilhados em blocos de 3 casos
    crescimento: str = "horizontal"   # horizontal | empilhado
    escala: float = 50.0
    cotas_arrasamento: bool = True
    altura_fundacao: bool = False
    identificar_pilares: bool = False
    area_por_pilar: bool = False
    coordenadas_cg: bool = False
    somar_reacoes: bool = False
    normal_em_planta: bool = False
    caso_normal: str = CASO_TODAS

    def como_dict(self) -> dict:
        """Só o que difere do padrão (vai para `Edificio.planta_cargas`)."""
        padrao = OpcoesPlantaCargas()
        return {k: v for k, v in self.__dict__.items() if getattr(padrao, k) != v}

    @classmethod
    def de_dict(cls, d: dict | None) -> OpcoesPlantaCargas:
        nomes = set(cls().__dict__)
        return cls(**{k: v for k, v in (d or {}).items() if k in nomes})


def opcoes_do_edificio(edificio) -> OpcoesPlantaCargas:
    return OpcoesPlantaCargas.de_dict(getattr(edificio, "planta_cargas", None))


# --- casos ------------------------------------------------------------------------------------------------------
def _numero_natural(texto: str) -> tuple:
    return tuple((0, int(p)) if p.isdigit() else (1, p) for p in re.split(r"(\d+)", str(texto)) if p)


def _curtos(casos) -> dict[str, tuple[str, str]]:
    """Caso do pórtico → (nome curto, título) do TQS; ventos e desaprumos numerados na ordem do pórtico."""
    saida, nv, nd = {}, 0, 0
    for c in casos:
        cid = c.id if not isinstance(c, str) else c
        if cid in CURTOS:
            saida[cid] = CURTOS[cid]
        elif cid.startswith("Vento "):
            nv += 1
            saida[cid] = (f"VENT{nv}", f"Vento ({nv}) {cid[6:]}")
        elif cid.startswith("Desaprumo "):
            nd += 1
            saida[cid] = (f"DESA{nd}", f"Desaprumo ({nd}) {cid[10:]}")
        else:
            curto = re.sub(r"[^A-Z0-9_]", "", cid.upper().replace(" ", "_"))[:8] or f"CASO{len(saida) + 1}"
            usados = {c for c, _t in saida.values()}
            if curto in usados:              # «Empuxo solo A» e «Empuxo solo B»: um nome para cada, senão se sobrepõem
                curto = next(f"{curto[:7]}{n}" for n in range(2, 100) if f"{curto[:7]}{n}" not in usados)
            saida[cid] = (curto, cid)
    return saida


def _fator(f: float) -> str:
    """0,6 → «0.6», 0,857 → «0.86» (o TQS escreve o fator com até duas casas, sem o 1)."""
    t = f"{f:.2f}".rstrip("0").rstrip(".")
    return "" if t == "1" else t


def _classe(parcelas, tipos) -> str:
    """PERM (só permanentes), PERMACID (com variáveis verticais) ou ACIDCOMB (com vento, desaprumo ou temperatura), como o TQS."""
    if any(tipos.get(k) in ("vento", "desaprumo", "temperatura") for k, _f in parcelas):
        return "ACIDCOMB"
    if any(tipos.get(k) in ("variável", "variável reduzida") for k, _f in parcelas):
        return "PERMACID"
    return "PERM"


def _texto(parcelas, curtos) -> str:
    return "+".join(f"{_fator(f)}{curtos[k][0]}" for k, f in parcelas)


def tipos_dos_casos(snap) -> dict[str, str]:
    """Caso do pórtico → permanente | variável | vento | desaprumo | protensão | variável reduzida | excepcional."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    saida = {}
    for c in snap.casos:
        t = getattr(c, "tipo", "") or cm.TIPO_DO_CASO.get(c.id, "")
        if not t:
            t = cb.DESAPRUMO if c.id.startswith("Desaprumo ") else cb.VENTO if c.id.startswith("Vento ") else ""
        saida[c.id] = t
    return saida


def combinacoes_caracteristicas(combs, gama_f: float) -> list:
    """As combinações últimas sem o γf (valores característicos, como o ELU1 da lista do TQS): fatores ÷ γf, sem as
    repetidas com as permanentes favoráveis (D-2262) e sem as excepcionais; as repetidas depois da divisão saem."""
    from estructo.fundacoes.blocos import cargas as cb
    saida, vistas = [], set()
    for c in combs:
        if c.finalidade != cb.ELU or c.nome.endswith(_FAVORAVEIS) or c.nome.startswith("EXC"):
            continue
        parcelas = tuple((k, f / gama_f) for k, f in c.parcelas if f)
        chave = tuple(sorted((k, round(f, 9)) for k, f in parcelas))
        if chave in vistas:
            continue
        vistas.add(chave)
        saida.append(replace(c, parcelas=parcelas))
    return saida


def _situacao_quase_permanente(snap, tipos, psi2: dict[str, float], nome: str) -> tuple:
    """FOGO e COMBFLU (D-2260): permanentes (com o hiperestático × 1) + ψ2 das variáveis verticais, sem vento."""
    parc = []
    for c in snap.casos:
        t = tipos.get(c.id)
        if t in ("permanente", "permanente+variável", "protensão"):
            parc.append((c.id, 1.0))
        elif t == "variável" and psi2.get(c.id, 0.0) > 0:
            parc.append((c.id, psi2[c.id]))
    return tuple(parc)


def casos_da_planta(snap, combs, gama_f: float, psi2_padrao: float, com_vtn: bool = False) -> list[CasoPlanta]:
    """A lista de casos da planta de cargas, na ordem e com os nomes do TQS (ver o cabeçalho)."""
    tipos = tipos_dos_casos(snap)
    curtos = _curtos(snap.casos)
    simples = [c.id for c in snap.casos if tipos.get(c.id) != "excepcional"]
    verticais = [c for c in simples if tipos[c] in ("permanente", "permanente+variável", "variável") and c not in _FORA_DE_TODAS]
    reduzida = any(tipos[c] == "variável reduzida" for c in simples)
    psi2 = {}
    for c in snap.casos:
        p = getattr(c, "psi", None)
        psi2[c.id] = float(p[2]) if p is not None else psi2_padrao
    lista: list[CasoPlanta] = []

    def add(titulo, curto, tipo, parcelas=(), **kw):
        lista.append(CasoPlanta(len(lista) + 1, titulo, curto, tipo, tuple(parcelas), **kw))

    def bloco_simples(vtn):
        sv, tv = (SUFIXO_VTN, TITULO_VTN) if vtn else ("", "")
        add(f"Todas permanentes e acidentais dos pavimentos{tv}", CASO_TODAS + sv, "caso",
            [(c, 1.0) for c in verticais], vtn=vtn)
        for c in simples:
            if vtn and c not in verticais:
                continue
            add(curtos[c][1] + tv, curtos[c][0] + sv, "caso", [(c, 1.0)], vtn=vtn)

    elu1 = combinacoes_caracteristicas(combs, gama_f)
    if reduzida:
        from estructo.analitico import sobrecarga_reduzida as sr
        elu2 = combinacoes_caracteristicas(sr.combinacoes_de_pilares(snap, combs), gama_f)
        # todas, também as sem a sobrecarga (ELU2/PERM do TQS: é ela que dá o FZ mínimo, D-2265)
    else:
        elu2 = []
    # COMBFLU com as indiretas, como o TQS (PORFOR.LST da EST-TEMP-SONDA, D-2742): a retração × 1 e ψ2 da temperatura, uma
    # combinação por caso de temperatura; na de incêndio (excepcional) as duas ficam fora (NBR 6118:2023, tabela 11.1)
    retr = tuple((c, 1.0) for c in simples if tipos[c] == "retração")
    termicas = [((c, psi2[c]),) for c in simples if tipos[c] == "temperatura" and psi2[c] > 0] or [()]
    fogo = _situacao_quase_permanente(snap, tipos, psi2, "FOGO")
    grupos = {"ELU1": [c.parcelas for c in elu1], "ELU2": [c.parcelas for c in elu2],
              "FOGO": [fogo], "COMBFLU": [fogo + retr + t for t in termicas]}
    nomes_situacao = {"FOGO": "PERMVAR", "COMBFLU": "COMBFLU"}

    posicao = {"retração": 1, "variável": 2, "variável reduzida": 2, "temperatura": 3}     # a ordem do texto no TQS
    if termicas != [()] or retr:
        for lst in grupos.values():
            lst[:] = [tuple(sorted(p, key=lambda x: posicao.get(tipos.get(x[0]), 0 if "perm" in tipos.get(x[0], "")
                                                                else 4))) for p in lst]

    def bloco_combinacoes(vtn):
        sv = SUFIXO_VTN if vtn else ""
        for g, lst in grupos.items():
            for parc in lst:
                classe = nomes_situacao.get(g) or _classe(parc, tipos)
                titulo = f"{g}/{classe}/{_texto(parc, curtos)}{sv}"
                add(titulo, titulo, "combinação", parc, grupo=g, vtn=vtn)

    bloco_simples(False)
    if com_vtn:
        bloco_simples(True)
    bloco_combinacoes(False)
    if com_vtn:
        bloco_combinacoes(True)
    for g, titulo_g in GRUPOS.items():
        for e in EXTREMOS:
            for comp in COMPONENTES:
                add(f"{comp} {e}-{g}-{titulo_g}", f"{g}-{comp} {e}", "envoltória", grupo=g, componente=comp,
                    extremo=e)
    return lista


# --- reações ----------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class LinhaPlanta:
    """Uma linha da tabela: elemento (bloco, sapata ou pilar) e os seis esforços em tf e tfm por caso escolhido."""
    elemento: str
    pilar_id: str
    valores: dict            # chave do caso (curto) → (FX, FY, FZ, MX, MY, MZ) em tf/tfm
    combinacoes: dict = field(default_factory=dict)      # PC.4: chave → `CasoPlanta` da combinação do extremo


def _vetor(e) -> tuple[float, ...]:
    """`Esforcos` (kN, kN·m) → (FX, FY, FZ, MX, MY, MZ) em tf e tf·m (1 tf = 9,80665 kN, `unidades`)."""
    return tuple(float(v) / KN_POR_TF for v in (e.Vx, e.Vy, e.N, e.Mx, e.My, e.T))


def reacoes_e_grupos(snap, resultados, casos: list[CasoPlanta], vtn=None, elu2=None, agrupar=None, edificio=None
                     ) -> tuple[dict[str, dict], dict[str, list[str]]]:
    """As reações dos casos simples e das combinações (`reacoes_por_caso`, sem as envoltórias) e as combinações de cada
    grupo: ({curto: {pilar: vetor}}, {grupo: [curtos]}). O ELU2 sem a sobrecarga reduzida é o ELU1; no pórtico das
    fundações (`elu2`) o curto dele leva o sufixo `SUFIXO_ELU2`. Com o `edificio`, cada grupo ganha as combinações com a
    carga concentrada do steel deck nas piores posições de cada fundação (D-4227): entram nas envoltórias.
    Os tirantes só à tração afrouxam nas combinações (MET.39d); os casos simples são os do pórtico elástico."""
    from estructo.aco import tirantes_na_fundacao as tn
    from estructo.analitico import carga_concentrada_piso as ccp
    from estructo.analitico import combinacoes as cm
    feitas: dict[str, tuple] = {}
    por_pilar: dict[str, dict] = {}
    pedidos = [c for c in casos if c.tipo != "envoltória"]

    def calcular(lista, s, r):
        simples, juntos = ([cm.CombinacaoAnalise(c.curto, "característica", c.parcelas) for c in lista
                            if (c.tipo == "caso") == so and all(k in r for k, _f in c.parcelas)] for so in (True, False))
        achadas = {**(cm.acoes_na_fundacao(s, r, simples) if simples else {}), **(tn.acoes(edificio, s, r, juntos) if juntos else {})}
        for nome, por in achadas.items():
            feitas[nome] = next(c for c in (*simples, *juntos) if c.nome == nome), por
            v = {p: _vetor(e) for p, e in por.items()}
            por_pilar[nome] = agrupar(v) if agrupar is not None else v

    calcular([c for c in pedidos if not c.vtn], snap, resultados)
    if vtn is not None:
        calcular([c for c in pedidos if c.vtn], *vtn)
    membros: dict[str, list[str]] = {}
    for c in pedidos:
        if c.tipo == "combinação" and c.curto in por_pilar:
            membros.setdefault(c.grupo, []).append(c.curto)
    if not membros.get("ELU2"):                 # sem ACID_R o ELU2 do TQS é o ELU1 (no pórtico das fundações)
        membros["ELU2"] = list(membros.get("ELU1", []))
        if elu2 is not None:
            lst = [c for c in pedidos if c.grupo == "ELU1" and not c.vtn]
            antes, elasticas = {c.curto: por_pilar.get(c.curto) for c in lst}, dict(feitas)
            calcular(lst, *elu2)
            for c in lst:
                por_pilar[c.curto + SUFIXO_ELU2] = por_pilar.pop(c.curto)
                comb, acoes = feitas[c.curto]
                feitas[c.curto + SUFIXO_ELU2] = replace(comb, nome=c.curto + SUFIXO_ELU2), acoes
                feitas[c.curto] = elasticas[c.curto]
                if antes[c.curto] is not None:
                    por_pilar[c.curto] = antes[c.curto]
            membros["ELU2"] = [c.curto + SUFIXO_ELU2 for c in lst] + \
                [c.curto for c in pedidos if c.grupo == "ELU1" and c.vtn and c.curto in por_pilar]
    if edificio is not None:
        combs = [feitas[n][0] for n in dict.fromkeys(n for nomes in membros.values() for n in nomes)]
        _novas, mais, _tipos = ccp.na_fundacao(edificio, snap, combs, {c.nome: feitas[c.nome][1] for c in combs}, tipos_dos_casos(snap), 1.0, 1.0,
                                             {q: par[0] for q, par in (("vtn", vtn), ("elu2", elu2)) if par is not None},
                                             {**{c.curto: "vtn" for c in pedidos if c.vtn},          # o caso do usuário também pode acabar em «_V»
                                              **{c.nome: "elu2" for c in combs if c.nome.endswith(SUFIXO_ELU2)}})
        for nome, por in mais.items():
            v = {p: _vetor(e) for p, e in por.items()}
            por_pilar[nome] = agrupar(v) if agrupar is not None else v
        for nomes in membros.values():
            sem = set(nomes)
            nomes += [n for n in mais if ccp.sem_a_posicao(n) in sem]
    return por_pilar, membros


@dataclass(frozen=True)
class DaEtapa:
    """PRE.10b (D-3616): as combinações de uma etapa de montagem do pré-moldado para a planta, com o nome dela no fim, características e
    por elemento da tabela."""
    casos: list
    tipos: dict                      # caso do pórtico da etapa → tipo
    reacoes: dict                    # curto → {elemento: vetor}
    membros: dict                    # grupo → [curtos]


def da_etapa(projeto, edificio, portico, etapa: str) -> DaEtapa:
    """As combinações do edifício `edificio` da etapa: as do ELU ÷ o γf dela e as de serviço. FOGO e COMBFLU são da estrutura acabada."""
    from estructo.analitico import combinacoes as cm
    from estructo.analitico.carga_concentrada_piso import sem_a_posicao
    from estructo.fundacoes import planta_cargas_6122 as p6
    snap, resultados, combs = portico[:3]
    coef, psi = cm.coeficientes_do_projeto(projeto, edificio)
    vtn = getattr(portico, "vtn", None)
    casos = [c for c in casos_da_planta(snap, combs, coef.gama_q, psi[2], com_vtn=vtn is not None) if c.tipo == "combinação" and c.grupo in ("ELU1", "ELU2")]
    casos += p6.casos_els(snap, combs, p6.ELS, len(casos) + 1)
    agrupar, _primeiros = agrupador(edificio, [p.id for p in pilares_da_fundacao(edificio)], cm.posicoes_das_bases(snap))
    reacoes, membros = reacoes_e_grupos(snap, resultados, casos, vtn, getattr(portico, "enrijecido", None), agrupar, edificio)

    def marcada(curto: str) -> str:
        sem = sem_a_posicao(curto)
        base = sem.removesuffix(SUFIXO_ELU2)
        return f"{base} ({etapa}){curto[len(base):]}"
    return DaEtapa([replace(c, titulo=marcada(c.titulo), curto=marcada(c.curto)) for c in casos], tipos_dos_casos(snap),
                   {marcada(c): por for c, por in reacoes.items()}, {g: [marcada(c) for c in curtos] for g, curtos in membros.items()})


def com_as_etapas(reacoes: dict, membros: dict, etapas) -> tuple[dict, dict]:
    """As reações e os grupos da estrutura acabada com os das `etapas` (`DaEtapa`)."""
    for x in etapas:
        reacoes = {**reacoes, **x.reacoes}
        membros = {g: [*membros.get(g, []), *x.membros.get(g, [])] for g in {**membros, **x.membros}}
    return reacoes, membros


def reacoes_por_caso(snap, resultados, casos: list[CasoPlanta], vtn=None, elu2=None, agrupar=None, edificio=None, etapas=()
                     ) -> dict[str, dict]:
    """{curto do caso: {pilar: vetor}} dos casos simples e combinações (`acoes_na_fundacao`, 1ª ordem, D-2261) e das
    envoltórias (extremo do grupo, com os concomitantes). `vtn` e `elu2`: (snapshot, resultados) do pórtico VTN e do
    pórtico das fundações (transição enrijecida, D-2022), quando existem. `agrupar`: {pilar: vetor} → {elemento:
    vetor} (`agrupador`), aplicado antes das envoltórias: o extremo é o do bloco, não o de cada pilar dele. `etapas`:
    as `DaEtapa` do pré-moldado, que entram nas envoltórias."""
    por_pilar, membros = com_as_etapas(*reacoes_e_grupos(snap, resultados, casos, vtn, elu2, agrupar, edificio), etapas)
    for c in casos:
        if c.tipo != "envoltória":
            continue
        k = COMPONENTES.index(c.componente)
        nomes = membros.get(c.grupo, [])
        saida = {}
        pilares = {p for n in nomes for p in por_pilar[n]}
        for p in pilares:
            vals = [por_pilar[n][p] for n in nomes if p in por_pilar[n]]
            escolha = max(vals, key=lambda v: v[k]) if c.extremo == "MAX" else min(vals, key=lambda v: v[k])
            saida[p] = escolha
        por_pilar[c.curto] = saida
    return por_pilar


def _local(v, angulo: float) -> tuple[float, ...]:
    """Global → eixos do pilar (girado de `angulo` rad em planta): FX, FY e MX, MY giram; FZ e MZ ficam."""
    ca, sa = math.cos(angulo), math.sin(angulo)
    fx, fy, fz, mx, my, mz = v
    return (fx * ca + fy * sa, -fx * sa + fy * ca, fz, mx * ca + my * sa, -mx * sa + my * ca, mz)


def _centro_da_fundacao(f) -> tuple[float, float] | None:
    """Centro (m, planta) do contorno do bloco ou da sapata: o centroide da área, como o nó do apoio no pórtico
    (`pg.centroide`); no tubulão, o eixo do fuste."""
    from estructo.geometria import poligonos as pg
    from estructo.modelo.elementos import Tubulao
    if isinstance(f, Tubulao):
        return float(f.origem[0]), float(f.origem[1])
    cont = getattr(f, "contorno", None)
    if not cont:
        return None
    (ox, oy), a = getattr(f, "origem", (0.0, 0.0)), float(getattr(f, "angulo", 0.0) or 0.0)
    ca, sa = math.cos(a), math.sin(a)
    pts = [(ox + u * ca - v * sa, oy + u * sa + v * ca) for u, v in cont]
    return tuple(pg.centroide(pts))


def _no_centro(vals, posicoes, centro) -> tuple[float, ...]:
    """Soma dos esforços dos pilares do bloco no centro dele: M = Σ(Mi + ri × Fi), F = (FX, FY, −FZ) a força no
    apoio (FZ positiva de compressão, para baixo), ri do centro à base do pilar (estática; mesmo nível)."""
    fx = fy = fz = mx = my = mz = 0.0
    for v, (x, y) in zip(vals, posicoes):
        dx, dy = x - centro[0], y - centro[1]
        fx += v[0]
        fy += v[1]
        fz += v[2]
        mx += v[3] - dy * v[2]
        my += v[4] + dx * v[2]
        mz += v[5] + dx * v[1] - dy * v[0]
    return fx, fy, fz, mx, my, mz


def pontos_de_carga(edificio, snap) -> list:
    """Os pilares da fundação e, com o nome do nó, cada apoio que não é de pilar nenhum, como o dado num nó da estrutura metálica (D-3431)."""
    from estructo.analitico.combinacoes import apoios_fora_de_pilar
    pilares = pilares_da_fundacao(edificio)
    apoios = apoios_fora_de_pilar(snap) if getattr(edificio, "barras_metalicas", None) or getattr(edificio, "nos_metalicos", None) else None
    if not apoios:
        return pilares
    from estructo.modelo import nos_metalicos as nm
    from estructo.modelo.elementos import Pilar
    vistos, usados, saida = nm.nos(edificio), {nome_do_elemento(edificio, p) for p in pilares}, list(pilares)
    dono = {x.id: x.nome for x in (*edificio.nos_metalicos, *edificio.barras_metalicas)}
    for no, ident in apoios.items():
        n = snap.no(no)
        visto = nm.no_em(edificio, (n.x, n.y, n.z), vistos)
        nome = visto.nome if visto is not None else dono.get(ident, ident)
        while nome in usados:
            nome += "'"
        usados.add(nome)
        saida.append(Pilar(nome=nome, id=no, x=float(n.x), y=float(n.y), insercao="Centro"))
    return saida


def elementos(edificio, ids, pontos=None) -> list[tuple[str, list]]:
    """D-2263: (nome, pilares) de cada linha: um bloco ou sapata por linha com o nome dele (o bloco de quatro pilares
    da OBRA-1 sai numa linha só, «B20/B21/B25/B26», como no TQS); o pilar sem fundação com o nome dele. Ordem natural.
    `pontos`: os de `pontos_de_carga`; sem eles, os pilares."""
    from estructo.aplicacoes.pilares_do_modelo import fundacao_do_pilar
    pilares = {p.id: p for p in pontos or pilares_da_fundacao(edificio)}
    grupos: dict = {}
    for pid in ids:
        p = pilares[pid]
        f = fundacao_do_pilar(edificio, p)
        chave = ("f", id(f)) if f is not None else ("p", pid)
        nome = (getattr(f, "nome", "") or p.nome) if f is not None else p.nome
        grupos.setdefault(chave, [nome, f, []])[2].append(p)
    return sorted(((n, f, ps) for n, f, ps in grupos.values()), key=lambda g: _numero_natural(g[0]))


def nome_do_elemento(edificio, pilar) -> str:
    """O nome da linha do pilar: o do bloco ou da sapata sob ele; sem fundação, o do pilar (D-2263)."""
    from estructo.aplicacoes.pilares_do_modelo import fundacao_do_pilar
    f = fundacao_do_pilar(edificio, pilar)
    return (getattr(f, "nome", "") or pilar.nome) if f is not None else pilar.nome


def agrupador(edificio, ids, bases: dict | None = None, pontos=None):
    """(função {pilar: vetor} → {elemento: vetor}, {elemento: primeiro pilar}) das linhas da tabela (`elementos`).
    `bases`: {pilar: (x, y)} do ponto em que os momentos vêm (`combinacoes.posicoes_das_bases`). D-2263: também com um
    pilar só os momentos saem no centro do bloco ou da sapata, onde o TQS põe o apoio (na obra-padrão, o pilar em L tem o
    nó dos pisos no centroide da seção e o da base no centro da sapata, a 6,8 cm)."""
    bases = bases or {}
    grupos = []
    for nome, f, ps in elementos(edificio, ids, pontos):
        centro = _centro_da_fundacao(f) if len(ps) > 1 or ps[0].id in bases else None
        grupos.append((nome, [(p.id, bases.get(p.id) or (float(p.x), float(p.y))) for p in ps], centro))

    def agrupar(por_pilar: dict) -> dict:
        saida = {}
        for nome, ps, centro in grupos:
            dos = [(por_pilar[pid], pos) for pid, pos in ps if pid in por_pilar]
            if not dos:
                continue
            if len(dos) == 1 and centro is None:
                saida[nome] = dos[0][0]
                continue
            c = centro or (sum(x for _v, (x, _y) in dos) / len(dos), sum(y for _v, (_x, y) in dos) / len(dos))
            saida[nome] = _no_centro([d[0] for d in dos], [d[1] for d in dos], c)
        return saida
    return agrupar, {nome: ps[0][0] for nome, ps, _c in grupos}


def linhas_da_tabela(edificio, reacoes: dict[str, dict], opcoes: OpcoesPlantaCargas,
                     casos: list[CasoPlanta], primeiros: dict | None = None, pontos=None) -> tuple[list[str], list[LinhaPlanta]]:
    """(casos escolhidos, linhas): os valores com o majorador, em módulo e no sistema escolhido (no local, os eixos do
    primeiro pilar do elemento). `reacoes` por elemento (`agrupador`); `primeiros`: {elemento: pilar}; sem ele, as
    chaves são os pilares (nome da linha = `nome_do_elemento`)."""
    escolhidos = [c.curto for c in casos if c.curto in opcoes.selecao and c.curto in reacoes]
    pilares = {p.id: p for p in pontos or pilares_da_fundacao(edificio)}
    chaves = {k for c in escolhidos for k in reacoes[c]}
    if primeiros is None:
        primeiros = {k: k for k in chaves if k in pilares}
        nomes = {k: nome_do_elemento(edificio, pilares[k]) for k in primeiros}
    else:
        nomes = {k: k for k in primeiros}
    linhas = []
    for k in sorted((k for k in chaves if k in primeiros), key=lambda k: _numero_natural(nomes[k])):
        p = pilares.get(primeiros[k])
        vals = {}
        for c in escolhidos:
            v = reacoes[c].get(k)
            if v is None:
                continue
            if opcoes.sistema == "local":
                v = _local(v, float(getattr(p, "angulo", 0.0) or 0.0))
            v = tuple(x * opcoes.majorador for x in v)
            if opcoes.modulo:
                v = tuple(abs(x) for x in v)
            vals[c] = v
        linhas.append(LinhaPlanta(nomes[k], primeiros[k], vals))
    return escolhidos, linhas


def processar(projeto, edificio, portico=None, opcoes: OpcoesPlantaCargas | None = None):
    """(casos, escolhidos, linhas, avisos) da planta de cargas do edifício. `portico`: o `PorticoResolvido`, se já
    houver (senão monta)."""
    from estructo.analitico import combinacoes as cm
    from estructo.aplicacoes import etapas_no_calculo as ec
    from estructo.aplicacoes import pilares_do_modelo as pm
    opcoes = opcoes or opcoes_do_edificio(edificio)
    portico = portico or pm.portico_resolvido(projeto, edificio, "planta de cargas")
    snap, resultados, combs, avisos = portico
    coef, psi = cm.coeficientes_do_projeto(projeto, edificio)
    vtn = getattr(portico, "vtn", None)
    casos = casos_da_planta(snap, combs, coef.gama_q, psi[2], com_vtn=vtn is not None)
    if opcoes.modelo == "nbr6122":
        from estructo.fundacoes import planta_cargas_6122 as p6
        return (*p6.processar(edificio, portico, opcoes, casos, combs, coef.gama_q), list(avisos))
    pontos = pontos_de_carga(edificio, snap)
    agrupar, primeiros = agrupador(edificio, [p.id for p in pontos], cm.posicoes_das_bases(snap), pontos)
    reacoes = reacoes_por_caso(snap, resultados, casos, vtn=vtn, elu2=getattr(portico, "enrijecido", None),
                               agrupar=agrupar, edificio=edificio, etapas=ec.na_planta_de_cargas(portico))
    escolhidos, linhas = linhas_da_tabela(edificio, reacoes, opcoes, casos, primeiros, pontos)
    return casos, escolhidos, linhas, list(avisos)
