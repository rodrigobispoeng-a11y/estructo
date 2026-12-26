"""MET.29: o caminho da ligação no projeto, dos nós ao dimensionamento: sugerir os grupos, criar a de um nó, reler os esforços e calcular. Sem Qt.

Os esforços vêm de `ligacoes_do_portico`; o detalhe de partida, de `aco.ligacao_tipos.sugerir` (medidas usuais, não dimensionadas); o resultado, da
análise por elementos finitos da calculadora. A ida ao 3D fica em `importar_ligacoes`.
"""
from __future__ import annotations

import copy
import math
from collections import Counter
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco.materiais import aco as buscar_aco
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import bases_vizinhas as bv
from estructo.aplicacoes import concreto_da_base as cb
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import nos_na_base as nb
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import pecas_soldadas as ps

IGUAL = 0.05                     # kN e kN·m: diferença de esforço que não pede cálculo novo
DO_NO = 1.5                      # m, do nó à ligação dele
SEM_CARGA = (0.0,) * 6
AJUSTES = 3                      # vezes que a chapa de nó da base se refaz sobre a placa ajustada
SEM_ESFORCO = 0.5                # kN e kN·m: abaixo disto não há o que dimensionar


@dataclass
class Leitura:
    """Os lugares do edifício e os esforços deles, de um mesmo modelo."""
    projeto: object
    edificio: object
    lugares: list[lp.Lugar]
    esforcos: lp.Esforcos | None = None
    modelo: str = ""
    _demandas: dict = field(default_factory=dict)
    _nas_barras: dict = field(default_factory=dict)

    def por_pecas(self) -> dict[tuple, lp.Lugar]:
        return {x.pecas: x for x in self.lugares}

    def demanda(self, x: lp.Lugar) -> lp.Demanda | None:
        if self.esforcos is None:
            return None
        if x.pecas not in self._demandas:
            self._demandas[x.pecas] = self.esforcos.no_lugar(x)
        return self._demandas[x.pecas]

    def nas_barras(self, x: lp.Lugar, ids: tuple[str, ...]) -> np.ndarray | None:
        """As forças das barras presas na chapa de nó da base `x`."""
        if self.esforcos is None:
            return None
        if (x.pecas, ids) not in self._nas_barras:
            self._nas_barras[x.pecas, ids] = self.esforcos.nas_barras(x, ids)
        return self._nas_barras[x.pecas, ids]

    no_lugar = demanda                               # `lp.agrupar` lê daqui, com a memória das já lidas


def nome_do_lugar(edificio, pecas) -> str:
    todas = ps.pecas(edificio)
    return " com ".join(todas[i][1].nome if i in todas else "peça apagada" for i in pecas)


def nomes_dos_lugares(edificio, listas) -> list[str]:
    """Os nomes, com o pavimento quando outro pavimento tem viga de mesmo nome («V1 com P1, Mezanino»)."""
    nomes = [nome_do_lugar(edificio, q) for q in listas]
    vigas = Counter(v.nome for p in edificio.pavimentos for v in p.vigas)
    onde = {v.id: p.nome for p in edificio.pavimentos for v in p.vigas if vigas[v.nome] > 1}
    return [f"{n}, {onde[q[0]]}" if q[0] in onde else n for n, q in zip(nomes, listas)]


def do_no(lugares: list[lp.Lugar], nos) -> dict[int, list[lp.Lugar]]:
    """Os lugares de cada nó de `nos` (pelo índice): cada lugar é do nó mais perto dele."""
    saida: dict[int, list[lp.Lugar]] = {k: [] for k in range(len(nos))}
    for x in lugares:
        k = min(range(len(nos)), key=lambda k: math.dist(nos[k].ponto, x.ponto), default=None)
        if k is not None and math.dist(nos[k].ponto, x.ponto) <= DO_NO:
            saida[k].append(x)
    return saida


def _lugares_de(leitura: Leitura, x: lgp.LigacaoDeProjeto) -> list[lp.Lugar]:
    todos = leitura.por_pecas()
    return [todos[tuple(q.pecas)] for q in x.lugares if tuple(q.pecas) in todos]


def tem_as_duas(leitura: Leitura, x: lgp.LigacaoDeProjeto) -> bool:
    """Se algum nó da ligação tem as duas vigas opostas, no mesmo nível, para a mesma conta."""
    return bool(lp.opostas(_lugares_de(leitura, x)))


def falta_o_outro_lado(leitura: Leitura, x: lgp.LigacaoDeProjeto) -> bool:
    """Se algum nó da ligação tem viga também do outro lado do apoio e ela não está na conta: porque é de outra ligação, porque o detalhe é um só e ela tem outro
    perfil ou outro nível, ou porque os esforços foram digitados só para um lado (D-3262)."""
    if x.no not in lgp.NO_APOIO:
        return False
    lado = {tuple(q.pecas): q.lado for q in x.lugares}
    dela = lambda pares: {frozenset(((a.pecas, i), (b.pecas, j))) for (a, i), (b, j) in pares if a.pecas in lado or b.pecas in lado}  # noqa: E731
    juntas = lambda a, b: a[0].pecas in lado and b[0].pecas in lado and (lado[a[0].pecas] != lado[b[0].pecas] if x.dois_detalhes else lp.iguais(a, b))  # noqa: E731
    na_conta = dela(par for par in lp.opostas(leitura.lugares, lp.MESMO_PAINEL) if juntas(*par))
    so_uma = "outra" not in x.entrada or x.origem != lgp.DO_PORTICO and not any(map(any, gd.casos_da_outra(x.entrada).values()))
    return bool(na_conta and so_uma or dela(lp.opostas(leitura.lugares, lp.MESMO_PAINEL, todas=True)) - na_conta)


def concreto(leitura: Leitura, x: lgp.LigacaoDeProjeto) -> cb.Concreto | None:
    """O das fundações lançadas sob as bases da ligação; None sem nenhuma."""
    return cb.juntos(q.concreto for q in _lugares_de(leitura, x))


# --- a entrada da calculadora -------------------------------------------------------------------------------------------
def _casos_da_base(leitura: Leitura, lugares: list[lp.Lugar], barra: dict, dos_nos: nb.NosDoDetalhe) -> tuple[dict[str, tuple], dict[str, tuple]]:
    """Os casos que governam nas bases com chapa de nó e, em cada um, a força de cada barra presa nela; vazios como em `_casos`."""
    nas = [leitura.nas_barras(x, dos_nos.barras[x.pecas]) for x in lugares]
    if any(f is None for f in nas):
        return {}, {}
    return _casos(leitura, lugares, barra, das_barras=nas)


def _casos(leitura: Leitura, lugares: list[lp.Lugar], barra: dict, lado: dict | None = None, outra: dict | None = None,
           das_barras: list[np.ndarray] | None = None) -> tuple[dict[str, tuple], dict[str, tuple]]:
    """Os casos que governam no grupo, e os da viga oposta em cada um quando há viga dos dois lados do apoio; vazios quando falta o esforço de algum
    lugar ou não há esforço que dimensione. `barra`: a principal da entrada. `lado` e `outra`: de cada lugar e a viga do lado 1, com detalhes diferentes.
    `das_barras`: as forças da chapa de nó em cada base; os segundos são então os delas."""
    demandas = [leitura.demanda(x) for x in lugares]
    if not demandas or any(d is None or not len(d) for d in demandas):
        return {}, {}
    nomes = lp.titulos(nomes_dos_lugares(leitura.edificio, [x.pecas for x in lugares]))        # uma viga e uma barra podem ter o mesmo nome
    if max(float(np.abs(d.valores).max()) for d in demandas) < SEM_ESFORCO:
        return {}, {}
    rd = lp.resistencias(barra["perfil"], buscar_aco(barra["aco"]).fy)
    por_nome, nome = dict(zip(nomes, demandas)), {x.pecas: n for x, n in zip(lugares, nomes)}
    na_alma = lugares[0].no in (lgp.ALMA, lgp.VIGA)
    if das_barras is not None:
        return lp.casos_de_calculo(por_nome, rd, das_barras=dict(zip(nomes, das_barras)))
    if outra is None:
        pares = [((nome[a.pecas], i), (nome[b.pecas], j)) for (a, i), (b, j) in lp.opostas(lugares)]
        return lp.casos_dos_dois_lados(por_nome, pares, rd, na_alma=na_alma) if pares else (lp.casos_de_calculo(por_nome, rd), {})
    pares = [sorted(par, key=lambda q: lado[q[0].pecas]) for par in lp.opostas(lugares, lp.MESMO_PAINEL) if lado[par[0][0].pecas] != lado[par[1][0].pecas]]
    return lp.casos_dos_dois_lados(por_nome, [((nome[a.pecas], i), (nome[b.pecas], j)) for (a, i), (b, j) in pares], rd,
                                   rd_da_outra=lp.resistencias(outra["perfil"], buscar_aco(outra["aco"]).fy),
                                   do_outro_lado={nome[q] for q, k in lado.items() if k and q in nome}, na_alma=na_alma)


def vao_do_grupo(leitura: Leitura, lugares: list[lp.Lugar]) -> float:
    """O menor vão das vigas do grupo, ou a menor altura livre dos pilares na base: é o que mais custa à ligação para ser rígida."""
    achados = []
    for x in lugares:
        for p in x.pontas:
            o, X = np.array(p.o), np.array(p.X)
            for outro in leitura.lugares:
                if p.peca not in outro.pecas or outro is x and len(x.pontas) == 1:
                    continue
                for q in outro.pontas or ():
                    d = np.array(q.o) - o
                    adiante = float(d @ X)
                    if adiante > 0.5 and float(np.linalg.norm(d - adiante * X)) < 1.0:
                        achados.append(adiante)
    return round(min(achados), 2) if achados else gd.VAO


def _entrada(leitura: Leitura, lugares: list[lp.Lugar], tipo: str, lado: dict, dif: lp.DoisLados | None) -> tuple[dict, str]:
    """(entrada, origem dos esforços) para um detalhe novo."""
    x = next(q for q in lugares if not lado[q.pecas])
    aco = lambda perfil: lp.aco_do_perfil(leitura.projeto, leitura.edificio, perfil)  # noqa: E731
    viga = gd.barra("Viga", x.perfis[0], aco(x.perfis[0])) if x.perfis[0] else None
    pilar = gd.barra("Pilar", x.perfis[1], aco(x.perfis[1])) if x.perfis[1] else None
    p = lt.sugerir(tipo, viga, pilar, apoio=x.no if x.no in lgp.NO_APOIO else lt.MESA, desnivel=x.desnivel)
    if (c := cb.juntos(q.concreto for q in lugares)) is not None:
        p = cb.sugerir(p, c)
        p.vizinhas = bv.do_detalhe(leitura.edificio, lugares, leitura.lugares, leitura.edificio.ligacoes_projeto)
    if dif is not None:
        p.casos = {"": SEM_CARGA}
        p = lt.sugerir_outra(p, gd.barra("Viga", dif.perfis[1], aco(dif.perfis[1])), dif.desniveis[1])
    principal, da_outra = (pilar if x.no == lgp.BASE else viga), p.outra and {"perfil": p.outra.viga.secao.nome, "aco": p.outra.viga.aco.nome}
    barra = {"perfil": principal.secao.nome, "aco": principal.aco.nome}
    if x.no == lgp.BASE and (dos_nos := nb.do_detalhe(leitura.projeto, leitura.edificio, lugares, p)).nos:
        p.casos, das_barras = _casos_da_base(leitura, lugares, barra, dos_nos)
        p.nos, outro = nb.com_forcas(dos_nos.nos, das_barras), {}
    else:
        p.casos, outro = _casos(leitura, lugares, barra, lado, da_outra)
    origem = lgp.DO_PORTICO if p.casos else lgp.DE_EXEMPLO
    if not p.casos:
        p.casos = {"ELU 1": (-300.0, 0.0, -30.0, 0.0, 60.0, 0.0) if x.no == lgp.BASE else
                   (0.0, 0.0, -60.0, 0.0, 0.0 if tipo == lt.CHAPA_SIMPLES else 60.0, 0.0)}
    outro = outro or {c: SEM_CARGA for c in p.casos}                           # a de exemplo vai sem carga: o momento dela aliviaria o painel
    if dif is not None:
        p.outra = replace(p.outra, casos=outro, vao=vao_do_grupo(leitura, [q for q in lugares if lado[q.pecas]]))
    entrada = gd.guardar(p, vao=vao_do_grupo(leitura, [q for q in lugares if not lado[q.pecas]]))
    if dif is None and lp.opostas(lugares):
        gd.por_a_outra(entrada, outro)
    return entrada, origem


def nova(leitura: Leitura, lugares: list[lp.Lugar], tipo: str = "", nomes=()) -> lgp.LigacaoDeProjeto:
    """A ligação dos `lugares`, todos com o mesmo tipo de nó e os mesmos perfis, com as medidas usuais e os casos que governam. As vigas opostas de perfis ou níveis
    diferentes entram juntas, cada uma com o seu detalhe (D-3266)."""
    if not lugares[0].calculavel or len({x.no for x in lugares}) != 1:
        raise lm.LigacaoInvalida("só nós do mesmo tipo e com os mesmos perfis recebem o mesmo detalhe")
    lado, dif = lp.lados(lugares)
    no, tipos = lugares[0].no, [lp.tipo_de_partida(x, leitura.demanda(x)) for x in lugares]
    if not tipo:
        tipo = lp.mais_rigido(no, tipos) if dif is None else lp.tipo_do_par(no, tipos, lugares[0].perfis[1], dif)
    if not tipo:
        raise lm.LigacaoInvalida("as duas vigas opostas não cabem na mesma conta com as medidas usuais: crie a ligação de cada uma")
    entrada, origem = _entrada(leitura, lugares, tipo, lado, dif)
    return lgp.LigacaoDeProjeto(lgp.proximo_nome(leitura.edificio, nomes), no, [lgp.LugarDaLigacao(list(x.pecas), lado=lado[x.pecas]) for x in lugares],
                                entrada, origem, leitura.modelo if origem == lgp.DO_PORTICO else "")


# --- os grupos ----------------------------------------------------------------------------------------------------------
def intocada(x: lgp.LigacaoDeProjeto) -> bool:
    """A sugerida que ninguém calculou nem mudou: a próxima sugestão pode trocá-la."""
    return not x.resultado and x.revisao <= 1 and x.origem != lgp.DIGITADOS and not any(q.macro for q in x.lugares)


def sugerir_grupos(leitura: Leitura, tolerancia: float = lp.SEMELHANTES) -> tuple[list[lgp.LigacaoDeProjeto], list[str]]:
    """(ligações novas, ids das que elas substituem). As calculadas ou mudadas ficam como estão, com os nós delas."""
    fixas = [x for x in leitura.edificio.ligacoes_projeto if not intocada(x)]
    ocupados = {tuple(q.pecas) for x in fixas for q in x.lugares}
    livres = [x for x in leitura.lugares if x.calculavel and x.pecas not in ocupados]
    saem = [x for x in leitura.edificio.ligacoes_projeto if intocada(x)]
    usados, novas = {x.nome for x in fixas}, []
    for g in lp.agrupar(leitura.edificio, leitura.projeto, livres, leitura, tolerancia):
        x, k = nova(leitura, g.lugares, g.tipo), 1
        while f"{lgp.PREFIXO}{k}" in usados:
            k += 1
        x.nome = f"{lgp.PREFIXO}{k}"
        usados.add(x.nome)
        novas.append(x)
    todos = leitura.por_pecas()
    for x in (x for x in novas if x.no == lgp.BASE):             # agora com o detalhe de partida de todas
        bv.por_na_entrada(x.entrada, bv.do_detalhe(leitura.edificio, [todos[tuple(q.pecas)] for q in x.lugares], leitura.lugares, [*fixas, *novas]))
    return novas, [x.id for x in saem]


def parecidos(leitura: Leitura, x: lgp.LigacaoDeProjeto, tolerancia: float = lp.SEMELHANTES) -> list[lp.Lugar]:
    """Os nós ainda sem ligação que cabem no mesmo detalhe: mesmo tipo e perfis, e esforços perto da envoltória do grupo."""
    todos = leitura.por_pecas()
    dentro = [todos[tuple(q.pecas)] for q in x.lugares if tuple(q.pecas) in todos]
    if not dentro or leitura.esforcos is None:
        return []
    ocupados = {tuple(q.pecas) for y in leitura.edificio.ligacoes_projeto if not intocada(y) or y.id == x.id for q in y.lugares}
    ocupados |= {q.pecas for q in dentro}
    iguais = {(q.no, q.perfis) for q in dentro}
    candidatos = [q for q in leitura.lugares if q.calculavel and q.pecas not in ocupados and (q.no, q.perfis) in iguais]
    podem = {q.pecas for q in (*dentro, *candidatos)}          # a que tem oposta diferente só entra com ela
    sos = {q[0].pecas for a, b in lp.opostas(leitura.lugares, lp.MESMO_PAINEL) if not lp.iguais(a, b) and not {a[0].pecas, b[0].pecas} <= podem for q in (a, b)}
    candidatos = [q for q in candidatos if q.pecas not in sos]
    if not candidatos:
        return []
    grupos = lp.agrupar(leitura.edificio, leitura.projeto, [*dentro, *candidatos], leitura, tolerancia)
    meu = next((g for g in grupos if dentro[0] in g.lugares), None)
    return [q for q in meu.lugares if q in candidatos] if meu is not None else []


def com_lugares(leitura: Leitura, x: lgp.LigacaoDeProjeto, listas) -> lgp.LigacaoDeProjeto:
    """`x` com estes lugares (listas de ids) e os casos deles. O detalhe não muda; o resultado só vale se os casos forem os mesmos. O nó que entra
    traz sempre os esforços dele: na ligação de esforços digitados, eles se somam aos digitados."""
    y = copy.deepcopy(x)
    macros = {tuple(q.pecas): q.macro for z in (*leitura.edificio.ligacoes_projeto, x) for q in z.lugares}
    y.lugares = [lgp.LugarDaLigacao(list(q), macros.get(tuple(q), "")) for q in listas]
    antigos = {tuple(q.pecas): q.lado for q in x.lugares}
    _dar_os_lados(leitura, y, antigos, x.dois_detalhes)
    novos = [tuple(q) for q in listas if tuple(q) not in antigos]
    z = reler(leitura, y, mudam_os_nos=True)
    if novos and x.origem == lgp.DIGITADOS:
        _sem_perder_as_forcas(x, z)
    if not novos or x.origem == lgp.DE_EXEMPLO:
        return z
    todos = leitura.por_pecas()
    quais = [tuple(q.pecas) for q in z.lugares]
    if x.origem == lgp.DIGITADOS:                    # os que entram, com as vigas opostas a eles que já estavam na ligação
        pares = [{a.pecas, b.pecas} for (a, _i), (b, _j) in lp.opostas([todos[q] for q in quais], lp.MESMO_PAINEL if z.dois_detalhes else lp.MESMO_NIVEL)]
        quais = [q for q in quais if q in novos or any(q in p and p & set(novos) for p in pares)]
    dos_nos = nb.do_detalhe(leitura.projeto, leitura.edificio, [todos[q] for q in quais], gd.ler(z.entrada)) if "nos" in z.entrada else None
    casos, outro = _casos_da(leitura, z, [todos[q] for q in quais], dos_nos)
    if not casos:
        raise lm.LigacaoInvalida(f"{x.nome}: não li no pórtico os esforços dos nós que entram")
    if x.origem == lgp.DIGITADOS:
        das_barras, outro = (outro, {}) if dos_nos is not None and dos_nos.nos else ({}, outro)
        _somar_com_as_barras(z, casos, outro, das_barras)
    return z


def _casos_da(leitura: Leitura, x: lgp.LigacaoDeProjeto, lugares: list[lp.Lugar], dos_nos: nb.NosDoDetalhe | None = None) -> tuple[dict, dict]:
    """Os de `lugares`, com as barras e os lados de `x`. Com chapa de nó na base, `dos_nos`, os segundos são as forças das barras dela."""
    if dos_nos is not None and dos_nos.nos:
        return _casos_da_base(leitura, lugares, x.entrada["pilar"], dos_nos)
    lado = {tuple(q.pecas): q.lado for q in x.lugares} if x.dois_detalhes else None
    return _casos(leitura, lugares, x.entrada["pilar" if x.no == lgp.BASE else "viga"], lado, x.entrada["outra"]["viga"] if lado else None)


def _dar_os_lados(leitura: Leitura, y: lgp.LigacaoDeProjeto, antigos: dict[tuple, int], tinha: bool) -> None:
    """Põe em `y`, com os lugares novos, o lado de cada um, e acerta o detalhe: a viga oposta de outro perfil ou nível entra com as medidas usuais dela; quando ela sai,
    fica o detalhe do lado que ficou."""
    todos = leitura.por_pecas()
    lugares = [todos.get(tuple(q.pecas)) for q in y.lugares]
    if any(q is None or not q.calculavel for q in lugares):
        return                                       # quem relê diz o que falta
    lado, dif = lp.lados(lugares, antigos)
    for q in y.lugares:
        q.lado = lado[tuple(q.pecas)]
    if tinha and dif is None:
        ficou = {antigos[tuple(q.pecas)] for q in y.lugares if tuple(q.pecas) in antigos}
        y.entrada = _um_lado(y.entrada, 1 if ficou == {1} else 0)
    elif dif is not None and not tinha:
        limite, vao, aco = y.entrada.get("limite", gd.LIMITE), y.entrada.get("vao", gd.VAO), lp.aco_do_perfil(leitura.projeto, leitura.edificio, dif.perfis[1])
        p = replace(gd.ler(y.entrada), outra=None)
        p = lt.sugerir_outra(p, gd.barra("Viga", dif.perfis[1], aco), dif.desniveis[1])
        p.outra.vao = vao_do_grupo(leitura, [q for q in lugares if lado[q.pecas]])
        y.entrada = gd.guardar(p, limite, vao)


def _um_lado(entrada: dict, lado: int) -> dict:
    """Só a viga de um dos lados, com o detalhe e os esforços dela."""
    e = copy.deepcopy(entrada)
    outra = e.pop("outra")
    if lado:
        e = {**e, **outra, "desnivel": outra.get("desnivel", 0.0) if e.get("apoio") == lt.VIGA else 0.0}
    com_carga = {k: v for k, v in e["casos"].items() if any(v)}                # os que só carregavam a outra não dizem nada desta
    e["casos"] = com_carga or e["casos"]
    return e


def _somar_casos(entrada: dict, casos: dict, outro: dict, detalhe_proprio: bool = False, das_barras: tuple[dict, dict] = ({}, {})) -> dict[str, str]:
    """Devolve o título que cada caso novo recebeu. `das_barras`: as forças nas barras da chapa de nó da base, nos casos que ela já tem e nos novos."""
    zero, dela = SEM_CARGA, dict(gd.casos_da_outra(entrada))
    nada = (0.0,) * max((len(v) for f in das_barras for v in f.values()), default=0)
    junto = lambda nome, v, o, f: tuple(round(float(c), 3) for c in (*v, *o.get(nome, zero), *f.get(nome, nada)))  # noqa: E731
    ja, titulos = {junto(nome, v, dela, das_barras[0]) for nome, v in entrada["casos"].items()}, {}
    for nome, v in casos.items():
        if junto(nome, v, outro, das_barras[1]) in ja:
            continue
        titulo, k = nome, 2
        while titulo in entrada["casos"]:
            titulo, k = f"{nome} ({k})", k + 1
        entrada["casos"][titulo] = list(v)
        dela[titulo] = list(outro.get(nome, zero))
        titulos[nome] = titulo
    gd.por_a_outra(entrada, dela if outro or "outra" in entrada else {}, detalhe_proprio)
    return titulos


def _sem_perder_as_forcas(x: lgp.LigacaoDeProjeto, y: lgp.LigacaoDeProjeto) -> None:
    """A força digitada na diagonal só passa para um detalhe que tem a mesma diagonal."""
    if nb.com_forca(x.entrada) and not nb.forcas_de(x.entrada, y.entrada):
        raise lm.LigacaoInvalida(f"{x.nome}: a força digitada no contraventamento se perderia, porque os do outro nó chegam em outra direção ou são outros. Deixe os nós em "
                                 "ligações separadas ou volte aos esforços do pórtico")


def _somar_com_as_barras(y: lgp.LigacaoDeProjeto, casos: dict, outro: dict, das_barras: dict) -> None:
    """`casos` a mais em `y`, cada um com a força das barras da chapa de nó da base nele."""
    nos = gd.ler(y.entrada).nos if das_barras else ()
    titulos = _somar_casos(y.entrada, casos, outro, y.dois_detalhes, (nb.forcas(nos), das_barras))
    if nos:
        nb.guardar(y.entrada, nb.com_forcas(nos, {**nb.forcas(nos), **{titulos[k]: v for k, v in das_barras.items() if k in titulos}}))


def com_a_oposta(leitura: Leitura, x: lgp.LigacaoDeProjeto, casos: dict) -> tuple[dict, dict]:
    """(casos, os da viga oposta em cada um), para pôr a outra viga na conta de uma ligação aberta com `casos`: os que `x` já guarda; no caso que ela
    não tem, a oposta vai sem carga e entram também os que governam no pórtico."""
    ja = gd.casos_da_outra(x.entrada)
    entrada = {**copy.deepcopy(x.entrada), "casos": {k: list(v) for k, v in casos.items()}}
    gd.por_a_outra(entrada, {k: ja.get(k, SEM_CARGA) for k in casos})
    todos = leitura.por_pecas()
    if not set(casos) <= set(ja) and leitura.esforcos is not None and all(tuple(q.pecas) in todos for q in x.lugares):
        _somar_casos(entrada, *_casos(leitura, [todos[tuple(q.pecas)] for q in x.lugares], entrada["viga"]))
    return entrada["casos"], gd.casos_da_outra(entrada)


def juntar(leitura: Leitura, ligacoes: list[lgp.LigacaoDeProjeto]) -> lgp.LigacaoDeProjeto:
    """Todas com o detalhe da primeira e os esforços de todas, também os digitados nas outras. A da viga oposta de outro perfil ou nível entra com o detalhe
    que já tinha, se as duas couberem juntas com ele."""
    if len({x.no for x in ligacoes}) != 1 or len({_perfis(x) for x in ligacoes}) != 1 and ligacoes[0].no not in lgp.NO_APOIO:
        raise lm.LigacaoInvalida("só se juntam ligações do mesmo tipo de nó e com os mesmos perfis")
    y = com_lugares(leitura, ligacoes[0], [q.pecas for x in ligacoes for q in x.lugares])
    lado = {tuple(q.pecas): q.lado for q in y.lugares}
    if y.dois_detalhes and not ligacoes[0].dois_detalhes:
        for x in ligacoes[1:]:
            if not x.dois_detalhes and x.entrada["tipo"] == y.entrada["tipo"] and all(lado[tuple(q.pecas)] for q in x.lugares) and _com_o_detalhe(y, x):
                break
    if y.origem != lgp.DE_EXEMPLO:
        for x in ligacoes[1:]:
            if x.origem == lgp.DIGITADOS:
                meus, dela = x.entrada["casos"], gd.casos_da_outra(x.entrada)
                if y.dois_detalhes and lado[tuple(x.lugares[0].pecas)] != x.lugares[0].lado:           # a primeira viga de lá é a segunda daqui
                    meus, dela = {k: dela.get(k, y.entrada["casos"].get(k, SEM_CARGA)) for k in meus}, meus
                _sem_perder_as_forcas(x, y)
                _somar_com_as_barras(y, meus, dela, nb.forcas_de(x.entrada, y.entrada))
                y.origem, y.modelo = lgp.DIGITADOS, ""
    return y


def _com_o_detalhe(y: lgp.LigacaoDeProjeto, x: lgp.LigacaoDeProjeto) -> bool:
    """Põe em `y` o detalhe de `x` na viga do outro lado, se ele se monta com o desta."""
    outra = {**copy.deepcopy(x.entrada), **{k: y.entrada["outra"][k] for k in ("casos", "desnivel", "vao", "viga")}}
    outra.pop("outra", None)
    if y.entrada.get("apoio") == lt.ALMA:
        outra["enrijecedores"] = 0.0
    entrada = {**y.entrada, "outra": outra}
    try:
        g = gd.montar(entrada)
        for b in g.parafusos:
            lm.pontas_do_parafuso(g, b)
    except lm.LigacaoInvalida:
        return False
    y.entrada = entrada
    return True


def separar(leitura: Leitura, x: lgp.LigacaoDeProjeto, listas) -> list[lgp.LigacaoDeProjeto]:
    """Os lugares de `listas` saem de `x` para uma ligação nova, com o mesmo detalhe."""
    saem = {tuple(q) for q in listas}
    ficam = [q.pecas for q in x.lugares if tuple(q.pecas) not in saem]
    if not saem or not ficam:
        raise lm.LigacaoInvalida("escolha alguns dos nós da ligação, não todos")
    outra = com_lugares(leitura, x, [q for q in (q.pecas for q in x.lugares) if tuple(q) in saem])
    outra.id, outra.nome, outra.revisao = lgp.LigacaoDeProjeto().id, lgp.proximo_nome(leitura.edificio), 0
    return [com_lugares(leitura, x, ficam), outra]


def _perfis(x: lgp.LigacaoDeProjeto) -> tuple:
    return tuple((x.entrada.get(c) or {}).get("perfil") for c in (("pilar",) if x.no == lgp.BASE else ("viga",) if x.no == lgp.EMENDA else ("viga", "pilar")))


def perdeu_a_forca(antes: lgp.LigacaoDeProjeto, depois: lgp.LigacaoDeProjeto) -> bool:
    """A força digitada em alguma diagonal que não ficou em `depois`."""
    return antes.origem == depois.origem == lgp.DIGITADOS and len(nb.com_forca(depois.entrada)) < len(nb.com_forca(antes.entrada))


def mudou_de_direcao(antes: lgp.LigacaoDeProjeto, depois: lgp.LigacaoDeProjeto) -> bool:
    """Alguma diagonal com força digitada chega à base por outro caminho em `depois`."""
    return antes.origem == depois.origem == lgp.DIGITADOS and nb.mudaram_de_direcao(antes.entrada, depois.entrada)


OUTRA_DIRECAO = "{}: o contraventamento chega em outra direção, e a força e a reação digitadas continuam as de antes. Confira os esforços."


def reler(leitura: Leitura, x: lgp.LigacaoDeProjeto, do_portico: bool = False, mudam_os_nos: bool = False) -> lgp.LigacaoDeProjeto:
    """`x` com os esforços e os perfis do modelo de agora. Os esforços digitados ficam, a não ser com `do_portico`; a força digitada na diagonal que não teria mais
    onde ficar recusa a leitura, a não ser que os nós da ligação estejam mudando (`mudam_os_nos`). O resultado continua valendo se nada mudou na entrada."""
    y, todos = copy.deepcopy(x), leitura.por_pecas()
    lugares = [todos.get(tuple(q.pecas)) for q in y.lugares]
    if any(q is None or not q.calculavel for q in lugares):
        raise lm.LigacaoInvalida(f"{x.nome}: um dos nós não existe mais ou mudou de tipo. Separe-o ou apague a ligação")
    entrada, dois = copy.deepcopy(y.entrada), y.dois_detalhes
    com_o_aco = lambda b, perfil: {**b, "perfil": perfil, "aco": lp.aco_do_perfil(leitura.projeto, leitura.edificio, perfil)}  # noqa: E731
    if dois:
        dif = lados_do_modelo(y, lugares)
        if dif is None:
            raise lm.LigacaoInvalida(f"{x.nome}: as vigas opostas mudaram, e os nós não são mais iguais. Separe os que mudaram")
        entrada["desnivel"], entrada["outra"]["desnivel"] = dif.desniveis
        entrada["outra"]["viga"] = com_o_aco(entrada["outra"]["viga"], dif.perfis[1])
        entrada["outra"]["pilar"] = com_o_aco(entrada["outra"]["pilar"], lugares[0].perfis[1])
        perfis = dif.perfis[0], lugares[0].perfis[1]
    elif len({q.perfis for q in lugares}) != 1:
        raise lm.LigacaoInvalida(f"{x.nome}: os nós não têm mais os mesmos perfis. Separe os que mudaram")
    else:
        perfis, niveis = lugares[0].perfis, [q.desnivel for q in lugares]
        if y.no == lgp.VIGA and max(niveis) - min(niveis) > 1000 * lp.MESMO_NIVEL:
            raise lm.LigacaoInvalida(f"{x.nome}: as vigas não estão mais todas no mesmo nível em relação à de apoio. Separe as que mudaram")
        if y.no == lgp.VIGA and abs(entrada.get("desnivel", 0.0) - lugares[0].desnivel) > 1000 * lp.MESMO_NIVEL:
            entrada["desnivel"] = lugares[0].desnivel
    for chave, perfil in zip(("viga", "pilar"), perfis):
        if perfil and entrada.get(chave):
            entrada[chave] = com_o_aco(entrada[chave], perfil)
    if (c := cb.juntos(q.concreto for q in lugares)) is not None:
        cb.por_na_entrada(entrada, c)
    dos_nos = nb.NosDoDetalhe()
    if y.no == lgp.BASE:
        dos_nos = nb.do_detalhe(leitura.projeto, leitura.edificio, lugares, gd.ler(entrada))
        nb.por_na_entrada(entrada, dos_nos.nos, a_que_sobra=mudam_os_nos)
        if not (do_portico or mudam_os_nos) and perdeu_a_forca(x, replace(y, entrada=entrada)):
            raise lm.LigacaoInvalida(f"{x.nome}: o contraventamento {'de um dos nós' if len(x.lugares) > 1 else 'do pé'} mudou ou saiu, e a força digitada nele se perderia. "
                                     + ("Separe os nós diferentes ou escolha" if len(x.lugares) > 1 else "Escolha") + " a ligação e volte aos esforços do pórtico")
        bv.por_na_entrada(entrada, bv.do_detalhe(leitura.edificio, lugares, leitura.lugares, leitura.edificio.ligacoes_projeto))
    if "outra" in entrada and not dois:                           # com os mesmos perfis; e sai com o último par de vigas opostas
        dela = copy.deepcopy(gd.casos_da_outra(entrada))
        gd.por_a_outra(entrada, dela if tem_as_duas(leitura, y) else {})
        if "outra" not in entrada:                   # a viga que fica pode ser qualquer das duas: os esforços da oposta viram casos dela
            _somar_casos(entrada, {k: v for k, v in dela.items() if any(v)}, {})
    if (do_portico or y.origem != lgp.DIGITADOS) and leitura.esforcos is not None:
        casos, outro = _casos_da(leitura, replace(y, entrada=entrada), lugares, dos_nos)
        if casos:
            das_barras, outro = (outro, {}) if dos_nos.nos else ({}, outro)
            if not _mesmos(casos, outro, entrada, das_barras):
                entrada["casos"] = {k: list(v) for k, v in casos.items()}
                nb.guardar(entrada, nb.com_forcas(gd.ler(entrada).nos, das_barras))
                gd.por_a_outra(entrada, outro, dois)
            y.origem, y.modelo = lgp.DO_PORTICO, leitura.modelo
        elif y.origem == lgp.DO_PORTICO:
            y.modelo, y.resultado = "", {}         # sem esforços para ler, o resultado antigo não vale mais
    y.entrada = entrada
    return y


def lados_do_modelo(x: lgp.LigacaoDeProjeto, lugares: list[lp.Lugar]) -> lp.DoisLados | None:
    """O que os lados têm de diferente no modelo de agora; None quando os lugares não se dividem mais como na ligação."""
    lado = {tuple(q.pecas): q.lado for q in x.lugares}
    try:
        agora, dif = lp.lados(lugares, lado)
    except lm.LigacaoInvalida:
        return None
    return dif if agora == lado else None


def _mesmos(casos: dict, oposta: dict, entrada: dict, das_barras: dict | None = None) -> bool:
    """Os mesmos esforços da `entrada`, nos dois lados e nas barras da chapa de nó, com qualquer nome de combinação ou de lugar."""
    if bool(oposta) != ("outra" in entrada):
        return False
    guardadas = nb.forcas(gd.ler(entrada).nos) if "nos" in entrada else {}
    um, outro = (sorted(tuple(round(float(c), 3) for c in (*v, *y.get(k, ()), *f.get(k, ()))) for k, v in x.items())
                 for x, y, f in ((casos, oposta, das_barras or {}), (entrada.get("casos", {}), gd.casos_da_outra(entrada), guardadas)))
    return len(um) == len(outro) and all(len(v) == len(w) and max(abs(p - q) for p, q in zip(v, w)) <= IGUAL for v, w in zip(um, outro))


# --- o cálculo ----------------------------------------------------------------------------------------------------------
def resumo(entrada: dict, r: lm.Resultado) -> dict:
    """O que o projeto guarda do resultado: o suficiente para a lista e para saber se ainda vale."""
    governa, v = max(r.maximos().items(), key=lambda kv: kv[1].conferencia.aproveitamento)
    return {"ok": bool(r.ok), "aproveitamento": round(float(v.conferencia.aproveitamento), 4), "governa": governa, "caso": v.caso,
            "assinatura": lgp.assinatura(entrada)}


def calcular(x: lgp.LigacaoDeProjeto, avanco=None) -> lgp.LigacaoDeProjeto:
    """`x` com o resultado da análise por elementos finitos."""
    y = copy.deepcopy(x)
    y.resultado = resumo(y.entrada, lm.calcular(gd.montar(y.entrada), avanco=avanco))
    return y


def ajustar(x: lgp.LigacaoDeProjeto, avanco=None, concreto: cb.Concreto | None = None, leitura: Leitura | None = None) -> tuple[lgp.LigacaoDeProjeto, aj.Ajuste]:
    """`x` com o detalhe engrossado até atender (MET.29c). Sem solução, o detalhe fica, com o resultado dele se a análise chegou a ser feita.
    `concreto`: o da fundação lançada, que o ajuste não aumenta. `leitura`: para a chapa de nó da base
    acompanhar a placa que cresceu."""
    y = copy.deepcopy(x)
    limite, vao = y.entrada.get("limite", gd.LIMITE), y.entrada.get("vao", gd.VAO)
    p, mudancas, analises, partida = gd.ler(y.entrada), [], 0, None
    if leitura is not None and x.no == lgp.BASE and nb.com_forca(y.entrada):
        agora = nb.do_detalhe(leitura.projeto, leitura.edificio, _lugares_de(leitura, x), p).nos
        if nb.quantas_com_forca(nb.com_as_forcas_de(p.nos, agora)) < nb.quantas_com_forca(p.nos):
            raise lm.LigacaoInvalida("o contraventamento do pé mudou ou saiu, e a força dele na conta se perderia. Atualize os esforços antes de ajustar")
    for vez in range(AJUSTES):
        a = aj.ajustar(p, limite, vao, avanco, do_modelo=concreto and concreto.nomes)
        mudancas, analises, partida = [*mudancas, *a.mudancas], analises + a.analises, partida if vez else a.partida
        if not a.ok or leitura is None or x.no != lgp.BASE:
            break
        novos = nb.do_detalhe(leitura.projeto, leitura.edificio, _lugares_de(leitura, x), a.parametros).nos
        if nb.iguais(a.parametros.nos, novos) or sum(len(n.barras) for n in novos) != sum(len(n.barras) for n in a.parametros.nos):
            break
        p = replace(a.parametros, nos=nb.com_as_forcas_de(a.parametros.nos, novos))
    a = replace(a, mudancas=mudancas, analises=analises, partida=partida)
    if a.ok:
        y.entrada = gd.guardar(a.parametros, limite, vao)
        y.resultado = resumo(y.entrada, a.resultado)
    elif a.partida is not None:
        y.resultado = resumo(y.entrada, a.partida)
    return y, a
