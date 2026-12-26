"""MET.29: o caminho da ligação no projeto, dos nós ao dimensionamento: sugerir os grupos, criar a de um nó, reler os esforços e calcular. Sem Qt.

Os esforços vêm de `ligacoes_do_portico`; o detalhe de partida, de `aco.ligacao_tipos.sugerir` (medidas usuais, não dimensionadas); o resultado, da
análise por elementos finitos da calculadora. A ida ao 3D fica em `importar_ligacoes`.
"""
from __future__ import annotations

import copy
import math
from collections import Counter
from dataclasses import dataclass, field

import numpy as np

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco.materiais import aco as buscar_aco
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.modelo import ligacoes_iguais as lgi
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import pecas_soldadas as ps

IGUAL = 0.05                     # kN e kN·m: diferença de esforço que não pede cálculo novo
DO_NO = 1.5                      # m, do nó à ligação dele
SEM_CARGA = (0.0,) * 6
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

    def por_pecas(self) -> dict[tuple, lp.Lugar]:
        return {x.pecas: x for x in self.lugares}

    def demanda(self, x: lp.Lugar) -> lp.Demanda | None:
        if self.esforcos is None:
            return None
        if x.pecas not in self._demandas:
            self._demandas[x.pecas] = self.esforcos.no_lugar(x)
        return self._demandas[x.pecas]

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


def tem_as_duas(leitura: Leitura, x: lgp.LigacaoDeProjeto) -> bool:
    """Se algum nó da ligação tem as duas vigas opostas, no mesmo nível, para a mesma conta."""
    todos = leitura.por_pecas()
    return x.no == lgp.MESA and bool(lp.opostas([todos[tuple(q.pecas)] for q in x.lugares if tuple(q.pecas) in todos]))


def falta_o_outro_lado(leitura: Leitura, x: lgp.LigacaoDeProjeto) -> bool:
    """Se algum nó da ligação tem viga também do outro lado do pilar e ela não está na conta: porque é de outra ligação, tem outro perfil ou outro nível,
    ou porque os esforços foram digitados só para um lado (D-3262)."""
    if x.no != lgp.MESA:
        return False
    meus = {tuple(q.pecas) for q in x.lugares}
    dela = lambda pares: {frozenset(((a.pecas, i), (b.pecas, j))) for (a, i), (b, j) in pares if a.pecas in meus or b.pecas in meus}  # noqa: E731
    na_conta = {q for q in dela(lp.opostas(leitura.lugares)) if all(pecas in meus for pecas, _k in q)}
    so_uma = "outra" not in x.entrada or x.origem != lgp.DO_PORTICO and not any(map(any, gd.casos_da_outra(x.entrada).values()))
    return bool(na_conta and so_uma or dela(lp.opostas(leitura.lugares, lp.MESMO_PAINEL, todas=True)) - na_conta)


# --- a entrada da calculadora -------------------------------------------------------------------------------------------
def _casos(leitura: Leitura, lugares: list[lp.Lugar], perfil: str, aco: str) -> tuple[dict[str, tuple], dict[str, tuple]]:
    """Os casos que governam no grupo, e os da viga oposta em cada um quando há viga dos dois lados do pilar; vazios quando falta o esforço de algum
    lugar ou não há esforço que dimensione."""
    demandas = [leitura.demanda(x) for x in lugares]
    if not demandas or any(d is None or not len(d) for d in demandas):
        return {}, {}
    nomes = lp.titulos(nomes_dos_lugares(leitura.edificio, [x.pecas for x in lugares]))        # uma viga e uma barra podem ter o mesmo nome
    if max(float(np.abs(d.valores).max()) for d in demandas) < SEM_ESFORCO:
        return {}, {}
    rd, por_nome, nome = lp.resistencias(perfil, buscar_aco(aco).fy), dict(zip(nomes, demandas)), {x.pecas: n for x, n in zip(lugares, nomes)}
    pares = [((nome[a.pecas], i), (nome[b.pecas], j)) for (a, i), (b, j) in lp.opostas(lugares)]
    return lp.casos_dos_dois_lados(por_nome, pares, rd) if pares else (lp.casos_de_calculo(por_nome, rd), {})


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


def _entrada(leitura: Leitura, lugares: list[lp.Lugar], tipo: str) -> tuple[dict, str]:
    """(entrada, origem dos esforços) para um detalhe novo."""
    x = lugares[0]
    aco = lambda perfil: lp.aco_do_perfil(leitura.projeto, leitura.edificio, perfil)  # noqa: E731
    viga = gd.barra("Viga", x.perfis[0], aco(x.perfis[0])) if x.perfis[0] else None
    pilar = gd.barra("Pilar", x.perfis[1], aco(x.perfis[1])) if x.perfis[1] else None
    p = lt.sugerir(tipo, viga, pilar)
    principal = pilar if x.no == lgp.BASE else viga
    p.casos, outro = _casos(leitura, lugares, principal.secao.nome, principal.aco.nome)
    origem = lgp.DO_PORTICO if p.casos else lgp.DE_EXEMPLO
    if not p.casos:
        p.casos = {"ELU 1": (-300.0, 0.0, -30.0, 0.0, 60.0, 0.0) if x.no == lgp.BASE else
                   (0.0, 0.0, -60.0, 0.0, 0.0 if tipo == lt.CHAPA_SIMPLES else 60.0, 0.0)}
    entrada = gd.guardar(p, vao=vao_do_grupo(leitura, lugares))
    if lp.opostas(lugares):
        gd.por_a_outra(entrada, outro or {c: SEM_CARGA for c in p.casos})      # a de exemplo vai sem carga: o momento dela aliviaria o painel
    return entrada, origem


def nova(leitura: Leitura, lugares: list[lp.Lugar], tipo: str = "", nomes=()) -> lgp.LigacaoDeProjeto:
    """A ligação dos `lugares`, todos com o mesmo tipo de nó e os mesmos perfis, com as medidas usuais e os casos que governam."""
    if len({(x.no, x.perfis) for x in lugares}) != 1 or not lugares[0].calculavel:
        raise lm.LigacaoInvalida("só nós do mesmo tipo e com os mesmos perfis recebem o mesmo detalhe")
    rotuladas = [d is not None and d.rotulada for d in map(leitura.demanda, lugares)]
    partida = lp.tipo_de_partida(lugares[0], leitura.demanda(lugares[0])) if all(rotuladas) else lp.TIPOS_DO_NO[lugares[0].no][0]
    entrada, origem = _entrada(leitura, lugares, tipo or partida)
    return lgp.LigacaoDeProjeto(lgp.proximo_nome(leitura.edificio, nomes), lugares[0].no, [lgp.LugarDaLigacao(list(x.pecas)) for x in lugares],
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
    return novas, [x.id for x in saem]


def parecidos(leitura: Leitura, x: lgp.LigacaoDeProjeto, tolerancia: float = lp.SEMELHANTES) -> list[lp.Lugar]:
    """Os nós ainda sem ligação que cabem no mesmo detalhe: mesmo tipo e perfis, e esforços perto da envoltória do grupo."""
    todos = leitura.por_pecas()
    dentro = [todos[tuple(q.pecas)] for q in x.lugares if tuple(q.pecas) in todos]
    if not dentro or leitura.esforcos is None:
        return []
    ocupados = {tuple(q.pecas) for y in leitura.edificio.ligacoes_projeto if not intocada(y) or y.id == x.id for q in y.lugares}
    ocupados |= {q.pecas for q in dentro}
    candidatos = [q for q in leitura.lugares if q.calculavel and q.pecas not in ocupados and (q.no, q.perfis) == (dentro[0].no, dentro[0].perfis)]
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
    z = reler(leitura, y)
    antigos = {tuple(q.pecas) for q in x.lugares}
    novos = [tuple(q) for q in listas if tuple(q) not in antigos]
    if not novos or x.origem == lgp.DE_EXEMPLO:
        return z
    todos = leitura.por_pecas()
    principal = z.entrada["pilar" if z.no == lgp.BASE else "viga"]
    quais = [tuple(q.pecas) for q in z.lugares]
    if x.origem == lgp.DIGITADOS:                    # os que entram, com as vigas opostas a eles que já estavam na ligação
        pares = [{a.pecas, b.pecas} for (a, _i), (b, _j) in lp.opostas([todos[q] for q in quais])]
        quais = [q for q in quais if q in novos or any(q in p and p & set(novos) for p in pares)]
    casos, outro = _casos(leitura, [todos[q] for q in quais], principal["perfil"], principal["aco"])
    if not casos:
        raise lm.LigacaoInvalida(f"{x.nome}: não li no pórtico os esforços dos nós que entram")
    if x.origem == lgp.DIGITADOS:
        _somar_casos(z.entrada, casos, outro)
    return z


def por_nos(leitura: Leitura, x: lgp.LigacaoDeProjeto, listas) -> lgp.LigacaoDeProjeto:
    """`x` com mais estes nós, ainda sem ligação, e os esforços deles (MET.29f). A macro que já segue o detalhe de `x` no 3D passa a ser a do nó."""
    todos, seguem = leitura.por_pecas(), lgi.seguem_o_projeto(leitura.edificio)
    listas = [tuple(q) for q in listas]
    entram = [todos.get(q) for q in listas]
    if any(q is None or not q.calculavel or q.no != x.no or tuple(p for p in q.perfis if p) != _perfis(x) for q in entram):
        raise lm.LigacaoInvalida(f"em {x.nome} só entram nós do mesmo tipo e com os mesmos perfis")
    y = com_lugares(leitura, x, [*(q.pecas for q in x.lugares), *listas])
    for q in y.lugares:
        dela, macro = seguem.get(tuple(q.pecas), (None, None))
        if not q.macro and dela is not None and dela.id == x.id:
            q.macro = macro.id
    return y


def _somar_casos(entrada: dict, casos: dict, outro: dict) -> None:
    zero, dela = SEM_CARGA, dict(gd.casos_da_outra(entrada))
    junto = lambda nome, v, o: tuple(round(float(c), 3) for c in (*v, *o.get(nome, zero)))  # noqa: E731
    ja = {junto(nome, v, dela) for nome, v in entrada["casos"].items()}
    for nome, v in casos.items():
        if junto(nome, v, outro) in ja:
            continue
        titulo, k = nome, 2
        while titulo in entrada["casos"]:
            titulo, k = f"{nome} ({k})", k + 1
        entrada["casos"][titulo] = list(v)
        dela[titulo] = list(outro.get(nome, zero))
    gd.por_a_outra(entrada, dela if outro or "outra" in entrada else {})


def com_a_oposta(leitura: Leitura, x: lgp.LigacaoDeProjeto, casos: dict) -> tuple[dict, dict]:
    """(casos, os da viga oposta em cada um), para pôr a outra viga na conta de uma ligação aberta com `casos`: os que `x` já guarda; no caso que ela
    não tem, a oposta vai sem carga e entram também os que governam no pórtico."""
    ja = gd.casos_da_outra(x.entrada)
    entrada = {**copy.deepcopy(x.entrada), "casos": {k: list(v) for k, v in casos.items()}}
    gd.por_a_outra(entrada, {k: ja.get(k, SEM_CARGA) for k in casos})
    todos = leitura.por_pecas()
    if not set(casos) <= set(ja) and leitura.esforcos is not None and all(tuple(q.pecas) in todos for q in x.lugares):
        _somar_casos(entrada, *_casos(leitura, [todos[tuple(q.pecas)] for q in x.lugares], entrada["viga"]["perfil"], entrada["viga"]["aco"]))
    return entrada["casos"], gd.casos_da_outra(entrada)


def juntar(leitura: Leitura, ligacoes: list[lgp.LigacaoDeProjeto]) -> lgp.LigacaoDeProjeto:
    """Todas com o detalhe da primeira e os esforços de todas, também os digitados nas outras."""
    if len({(x.no, _perfis(x)) for x in ligacoes}) != 1:
        raise lm.LigacaoInvalida("só se juntam ligações do mesmo tipo de nó e com os mesmos perfis")
    y = com_lugares(leitura, ligacoes[0], [q.pecas for x in ligacoes for q in x.lugares])
    if y.origem != lgp.DE_EXEMPLO:
        for x in ligacoes[1:]:
            if x.origem == lgp.DIGITADOS:
                _somar_casos(y.entrada, x.entrada["casos"], gd.casos_da_outra(x.entrada))
                y.origem, y.modelo = lgp.DIGITADOS, ""
    return y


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


def reler(leitura: Leitura, x: lgp.LigacaoDeProjeto, do_portico: bool = False) -> lgp.LigacaoDeProjeto:
    """`x` com os esforços e os perfis do modelo de agora. Os esforços digitados ficam, a não ser com `do_portico`. O resultado continua valendo se
    nada mudou na entrada."""
    y, todos = copy.deepcopy(x), leitura.por_pecas()
    lugares = [todos.get(tuple(q.pecas)) for q in y.lugares]
    if any(q is None or not q.calculavel for q in lugares):
        raise lm.LigacaoInvalida(f"{x.nome}: um dos nós não existe mais ou mudou de tipo. Separe-o ou apague a ligação")
    if len({q.perfis for q in lugares}) != 1:
        raise lm.LigacaoInvalida(f"{x.nome}: os nós não têm mais os mesmos perfis. Separe os que mudaram")
    entrada = copy.deepcopy(y.entrada)
    for chave, perfil in zip(("viga", "pilar"), lugares[0].perfis):
        if perfil and entrada.get(chave):
            entrada[chave] = {**entrada[chave], "perfil": perfil, "aco": lp.aco_do_perfil(leitura.projeto, leitura.edificio, perfil)}
    if "outra" in entrada:                           # com os mesmos perfis; e sai com o último par de vigas opostas
        dela = copy.deepcopy(gd.casos_da_outra(entrada))
        gd.por_a_outra(entrada, dela if tem_as_duas(leitura, y) else {})
        if "outra" not in entrada:                   # a viga que fica pode ser qualquer das duas: os esforços da oposta viram casos dela
            _somar_casos(entrada, {k: v for k, v in dela.items() if any(v)}, {})
    if (do_portico or y.origem != lgp.DIGITADOS) and leitura.esforcos is not None:
        principal = entrada["pilar" if y.no == lgp.BASE else "viga"]
        casos, outro = _casos(leitura, lugares, principal["perfil"], principal["aco"])
        if casos:
            if not _mesmos(casos, outro, entrada):
                entrada["casos"] = {k: list(v) for k, v in casos.items()}
                gd.por_a_outra(entrada, outro)
            y.origem, y.modelo = lgp.DO_PORTICO, leitura.modelo
        elif y.origem == lgp.DO_PORTICO:
            y.modelo, y.resultado = "", {}         # sem esforços para ler, o resultado antigo não vale mais
    y.entrada = entrada
    return y


def _mesmos(casos: dict, oposta: dict, entrada: dict) -> bool:
    """Os mesmos esforços da `entrada`, nos dois lados, com qualquer nome de combinação ou de lugar."""
    if bool(oposta) != ("outra" in entrada):
        return False
    um, outro = (sorted(tuple(round(float(c), 3) for c in (*v, *y.get(k, ()))) for k, v in x.items())
                 for x, y in ((casos, oposta), (entrada.get("casos", {}), gd.casos_da_outra(entrada))))
    return len(um) == len(outro) and all(max(abs(p - q) for p, q in zip(v, w)) <= IGUAL for v, w in zip(um, outro))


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


def ajustar(x: lgp.LigacaoDeProjeto, avanco=None) -> tuple[lgp.LigacaoDeProjeto, aj.Ajuste]:
    """`x` com o detalhe engrossado até atender (MET.29c). Sem solução, o detalhe fica, com o resultado dele se a análise chegou a ser feita."""
    y = copy.deepcopy(x)
    limite, vao = y.entrada.get("limite", gd.LIMITE), y.entrada.get("vao", gd.VAO)
    a = aj.ajustar(gd.ler(y.entrada), limite, vao, avanco)
    if a.ok:
        y.entrada = gd.guardar(a.parametros, limite, vao)
        y.resultado = resumo(y.entrada, a.resultado)
    elif a.partida is not None:
        y.resultado = resumo(y.entrada, a.partida)
    return y, a
