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
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aco import rigidez_ligacao as rl
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import secao
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import bases_vizinhas as bv
from estructo.aplicacoes import concreto_da_base as cb
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import nos_na_base as nb
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_iguais as lgi
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

IGUAL = 0.05                     # kN e kN·m: diferença de esforço que não pede cálculo novo
DO_NO = 1.5                      # m, do nó à ligação dele
SEM_CARGA = (0.0,) * 6
OUTRA_METADE = "Banzo 2"         # o nome dela no nó em que o banzo acaba
AJUSTES = 3                      # vezes que a chapa de nó da base se refaz sobre a placa ajustada
SEM_GIRO = 1e9                   # kN·m/rad: a ligação que não gira, com um número que o arquivo guarda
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
        if x.girada:                                 # a guardada é a dos eixos do modelo
            d = self.demanda(lp.girado(x))
            return d and d.girada()
        if x.pecas not in self._demandas:
            self._demandas[x.pecas] = self.esforcos.no_lugar(x, self.lugares)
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
    nomes = [todas[i][1].nome if i in todas else "peça apagada" for i in pecas]
    if len(nomes) > 2 or len(nomes) == 2 and pecas[0] in todas and todas[pecas[0]][0] == ps.PILAR:        # o nó de treliça: o apoio vem antes das barras
        return f"{' e '.join([', '.join(nomes[1:-1]), nomes[-1]]) if len(nomes) > 2 else nomes[1]} com {nomes[0]}"
    return " com ".join(nomes)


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
    return [lp.na_ligacao(todos, q) for q in x.lugares if tuple(q.pecas) in todos]


def tem_as_duas(leitura: Leitura, x: lgp.LigacaoDeProjeto) -> bool:
    """Se algum nó da ligação tem as duas vigas opostas, no mesmo nível, para a mesma conta. O assento se calcula de um lado só."""
    return x.entrada["tipo"] in lt.COM_OUTRA and bool(lp.opostas(_lugares_de(leitura, x)))


def costas_do_mesmo_lado(leitura: Leitura, x: lgp.LigacaoDeProjeto) -> bool:
    """`Parametros.outra_espelhada` dos nós da ligação, no modelo de agora."""
    return lp.espelho_do_grupo(_lugares_de(leitura, x))


def falta_o_outro_lado(leitura: Leitura, x: lgp.LigacaoDeProjeto) -> bool:
    """Se algum nó da ligação tem viga também do outro lado do apoio e ela não está na conta: porque é de outra ligação, porque o detalhe é um só e ela tem outro
    perfil ou outro nível, ou porque os esforços foram digitados só para um lado (D-3262)."""
    if x.no not in lgp.COM_OPOSTA:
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
           tipo: str = lt.TOPO, das_barras: list[np.ndarray] | None = None) -> tuple[dict[str, tuple], dict[str, tuple]]:
    """Os casos que governam no grupo, e os da viga oposta em cada um quando há viga dos dois lados do apoio; vazios quando falta o esforço de algum
    lugar ou não há esforço que dimensione. `barra`: a principal da entrada. `lado` e `outra`: de cada lugar e a viga do lado 1, com detalhes diferentes.
    `das_barras`: as forças da chapa de nó em cada base; os segundos são então os delas."""
    demandas = [leitura.demanda(x) for x in lugares]
    if not demandas or any(d is None or not len(d) for d in demandas):
        return {}, {}
    nomes = lp.titulos(nomes_dos_lugares(leitura.edificio, [x.pecas for x in lugares]))        # uma viga e uma barra podem ter o mesmo nome
    if max(float(np.abs(d.valores).max()) for d in demandas) < SEM_ESFORCO:
        return {}, {}
    if lugares[0].no == lgp.TRELICA:
        rd = lp.normais([(b.perfil, lp.aco_do_perfil(leitura.projeto, leitura.edificio, b.perfil)) for b in lugares[0].barras], lugares[0].banzo_acaba)
        return lp.casos_da_trelica(dict(zip(nomes, demandas)), rd, [b.angulo for b in lugares[0].barras], na_parede=secao(lugares[0].perfis[1]).forma in lt.TUBOS), {}
    if lugares[0].no == lgp.CANTO:
        rd = lp.resistencias_do_no(lugares[0], lambda perfil: lp.aco_do_perfil(leitura.projeto, leitura.edificio, perfil))
        return lp.casos_do_canto(dict(zip(nomes, demandas)), rd, lugares[0].angulo, [b.angulo for b in lugares[0].barras]), {}
    rd = lp.resistencias(barra["perfil"], buscar_aco(barra["aco"]).fy, lugares[0].medida(1) if lugares[0].no == lgp.BASE else None)
    por_nome, nome = dict(zip(nomes, demandas)), {x.pecas: n for x, n in zip(lugares, nomes)}
    na_alma = lugares[0].no in (lgp.ALMA, lgp.VIGA)
    if das_barras is not None:
        return lp.casos_de_calculo(por_nome, rd, fora=lp.desvio(barra["perfil"]), das_barras=dict(zip(nomes, das_barras)))
    if outra is None:
        pares = [((nome[a.pecas], i), (nome[b.pecas], j)) for (a, i), (b, j) in (lp.opostas(lugares) if tipo in lt.COM_OUTRA else ())]
        return lp.casos_dos_dois_lados(por_nome, pares, rd, na_alma=na_alma, trocam=not any(a.baixos for a in lugares), fora=(lp.desvio(barra["perfil"]),) * 2) if pares else (lp.casos_de_calculo(por_nome, rd, fora=lp.desvio(barra["perfil"])), {})
    pares = [sorted(par, key=lambda q: lado[q[0].pecas]) for par in lp.opostas(lugares, lp.MESMO_PAINEL) if lado[par[0][0].pecas] != lado[par[1][0].pecas]]
    return lp.casos_dos_dois_lados(por_nome, [((nome[a.pecas], i), (nome[b.pecas], j)) for (a, i), (b, j) in pares], rd,
                                   rd_da_outra=lp.resistencias(outra["perfil"], buscar_aco(outra["aco"]).fy),
                                   do_outro_lado={nome[q] for q, k in lado.items() if k and q in nome}, na_alma=na_alma,
                                   fora=(lp.desvio(barra["perfil"]), lp.desvio(outra["perfil"])))


def vao_do_grupo(leitura: Leitura, lugares: list[lp.Lugar]) -> float:
    """O menor vão das vigas do grupo, ou a menor altura livre dos pilares na base: é o que mais custa à ligação para ser rígida."""
    achados = [vao for x in lugares for p in (x.pontas[:1] if x.no == lgp.CANTO else x.pontas) if (vao := vao_da_ponta(leitura, x, p))]      # no canto, a barra que faz pórtico é o banzo
    return round(min(achados), 2) if achados else gd.VAO


def vao_da_ponta(leitura: Leitura, x: lp.Lugar, p: lp.Ponta) -> float:
    """m, da ponta `p` do lugar `x` até o apoio seguinte da peça; zero sem outro. Na emenda e na cumeeira, o vão da viga inteira, dos dois lados delas (D-4493 e
    D-4494): não depende de qual das duas peças foi lançada antes."""
    if x.no not in lgp.DE_DUAS:
        return _ate_o_seguinte(leitura, x, p)[0]
    return _pelas_emendas(leitura, x, p) + _pelas_emendas(leitura, x, _na_outra(leitura, x, replace(p, X=tuple(-c for c in p.X))))


def _na_outra(leitura: Leitura, x: lp.Lugar, p: lp.Ponta) -> lp.Ponta:
    """`p` na outra peça de `x`. Na emenda ela segue a mesma reta; na cumeeira, desce a outra água."""
    outra = next(i for i in x.pecas if i != p.peca)
    if x.no == lgp.CUMEEIRA:
        ate = max(np.array(_extremos(leitura.edificio, ps.pecas(leitura.edificio)[outra][1])) - np.array(p.o), key=np.linalg.norm)
        p = replace(p, X=tuple(float(c) for c in ate / np.linalg.norm(ate)))
    return replace(p, peca=outra)


def _pelas_emendas(leitura: Leitura, x: lp.Lugar, p: lp.Ponta) -> float:
    """O vão a partir de `p`, passando pelas outras emendas e pela cumeeira até um apoio ou até a ponta livre do balanço. As vigas e barras que a peça só recebe não são apoio dela."""
    total, vistas, pecas = 0.0, {x.pecas}, ps.pecas(leitura.edificio)
    e_pilar = lambda i: pecas[i][0] == ps.PILAR or getattr(pecas[i][1], "funcao", "") == bm.PILAR  # noqa: E731
    while True:
        trecho, x, o = _ate_o_seguinte(leitura, x, p, lambda y, i=p.peca: y.no in lgp.DE_DUAS or y.no != lgp.TRELICA and (y.pecas[0] == i or e_pilar(y.pecas[0])))
        if x is None:
            return total + max(0.0, max(float((np.array(q) - np.array(p.o)) @ np.array(p.X)) for q in _extremos(leitura.edificio, pecas[p.peca][1])))
        total += trecho
        if x.no not in lgp.DE_DUAS or x.pecas in vistas:
            return total
        vistas.add(x.pecas)
        p = _na_outra(leitura, x, replace(p, o=o))


def _extremos(edificio, peca) -> tuple:
    if isinstance(peca, bm.BarraMetalica):
        return peca.inicio, peca.fim
    cota = next(p.cota for p in edificio.pavimentos if any(v is peca for v in p.vigas))
    return tuple((*q[:2], cota) for q in (peca.pontos[0], peca.pontos[-1]))


def _ate_o_seguinte(leitura: Leitura, x: lp.Lugar, p: lp.Ponta, para=lambda _y: True) -> tuple[float, lp.Lugar | None, tuple]:
    """(a distância, o lugar e o ponto dele), do primeiro lugar em que `para` vale."""
    achados, o, X = [], np.array(p.o), np.array(p.X)
    for outro in leitura.lugares:
        if p.peca not in outro.pecas or outro is x and len(x.pontas) == 1 or not para(outro):
            continue
        for q in outro.pontas or ():
            d = np.array(q.o) - o
            adiante = float(d @ X)
            if adiante > 0.5 and float(np.linalg.norm(d - adiante * X)) < 1.0:
                achados.append((adiante, outro, q.o))
    return min(achados, key=lambda a: a[0], default=(0.0, None, p.o))


def _entrada(leitura: Leitura, lugares: list[lp.Lugar], tipo: str, lado: dict, dif: lp.DoisLados | None) -> tuple[dict, str]:
    """(entrada, origem dos esforços) para um detalhe novo."""
    x = next(q for q in lugares if not lado[q.pecas])
    aco = lambda perfil: lp.aco_do_perfil(leitura.projeto, leitura.edificio, perfil)  # noqa: E731
    if x.quadro is not None:                         # do joelho e da cumeeira o modelo dá também os ângulos e as alturas (AS.4i)
        p = x.quadro.partida()
        do_aco = lambda b, perfil: b and replace(b, aco=lm.Aco((a := buscar_aco(aco(perfil))).nome, a.fy, a.fu))  # noqa: E731
        viga, pilar = p.viga, p.pilar = do_aco(p.viga, x.perfis[0]), do_aco(p.pilar, x.perfis[1])
    elif x.no == lgp.TRELICA:
        return _entrada_da_trelica(leitura, lugares, gd.barra("Pilar", x.perfis[1], aco(x.perfis[1])), aco)
    elif x.no == lgp.CANTO:
        return _entrada_do_canto(leitura, lugares, aco)
    else:
        viga, pilar = (x.barra(k, aco(x.perfis[k])) if x.perfis[k] else None for k in (0, 1))
        p = lt.sugerir_igual_nas_duas(tipo, viga, pilar, apoio=x.no) if x.baixos else \
            lt.sugerir(tipo, viga, pilar, apoio=x.no if x.no in lgp.NO_APOIO else lt.MESA, desnivel=x.desnivel, mesa_de_baixo=x.mesa_de_baixo, cone_outro=x.cone_outro)
        fim = lp.fim_do_pilar(lugares, lado, dif)
        try:
            p = lt.ate_o_topo(p, fim)
        except lm.LigacaoInvalida:                   # nada cabe abaixo do topo do pilar: entra com as medidas usuais, e o cálculo recusa e diz quanto falta
            p.fim_do_pilar = fim
        if (c := cb.juntos(q.concreto for q in lugares)) is not None:
            p = cb.sugerir(p, c)
            p.vizinhas = bv.do_detalhe(leitura.edificio, lugares, leitura.lugares, leitura.edificio.ligacoes_projeto)
    if dif is not None:
        p.casos = {"": SEM_CARGA}
        p = _com_a_outra(p, dif, aco(dif.perfis[1]))
    principal, da_outra = (pilar if x.no == lgp.BASE else viga), p.outra and {"perfil": p.outra.viga.secao.nome, "aco": p.outra.viga.aco.nome}
    barra = {"perfil": principal.secao.nome, "aco": principal.aco.nome}
    if x.no == lgp.BASE and (dos_nos := nb.do_detalhe(leitura.projeto, leitura.edificio, lugares, p)).nos:
        p.casos, das_barras = _casos_da_base(leitura, lugares, barra, dos_nos)
        p.nos, outro = nb.com_forcas(dos_nos.nos, das_barras), {}
    else:
        p.casos, outro = _casos(leitura, lugares, barra, lado, da_outra, tipo)
    origem = lgp.DO_PORTICO if p.casos else lgp.DE_EXEMPLO
    if not p.casos:
        p.casos = {"ELU 1": (-300.0, 0.0, -30.0, 0.0, 60.0, 0.0) if x.no == lgp.BASE else (-20.0, 0.0, 0.0, 0.0, -60.0, 0.0) if x.no == lgp.CUMEEIRA else
                   (0.0, 0.0, -60.0, 0.0, 0.0 if tipo in (lt.CHAPA_SIMPLES, lt.CANTONEIRAS, lt.ASSENTO) or x.no == lgp.VIGA else 60.0, 0.0)}
    outro = outro or {c: SEM_CARGA for c in p.casos}                           # a de exemplo vai sem carga: o momento dela aliviaria o painel
    if dif is not None:
        p.outra = replace(p.outra, casos=outro, vao=vao_do_grupo(leitura, [q for q in lugares if lado[q.pecas]]))
    entrada = gd.guardar(p, vao=vao_do_grupo(leitura, [q for q in lugares if not lado[q.pecas]]))
    if dif is None and tipo in lt.COM_OUTRA and lp.opostas(lugares):
        gd.por_a_outra(entrada, outro)
    _por_o_espelho(entrada, lugares)
    return entrada, origem


def _por_o_espelho(entrada: dict, lugares: list[lp.Lugar]) -> None:
    """Se as duas vigas U opostas têm as costas do mesmo lado (D-4422). Sem a outra na conta, o campo não entra, e a assinatura não muda."""
    entrada.pop("outra_espelhada", None)
    if "outra" in entrada and lp.espelho_do_grupo(lugares):
        entrada["outra_espelhada"] = True


def _uso_do_apoio(leitura: Leitura, lugares: list[lp.Lugar]) -> float:
    """%, a maior compressão do apoio em tubo nos nós de treliça do grupo, arredondada para cima e até 100; zero nos outros apoios."""
    if secao(lp.na_calculadora(lugares[0].perfis[1])[0]).forma not in lt.TUBOS:
        return 0.0
    usos = [leitura.esforcos.compressao(x) for x in lugares]
    if any(u is None for u in usos):
        raise lm.LigacaoInvalida(f"não li no pórtico a compressão do tubo {lugares[0].perfis[1]}, que recebe a chapa de nó")
    return float(min(100, math.ceil(100 * max(usos) - 1e-6)))


def _por_a_compressao(entrada: dict, uso: float) -> None:
    """A ligação guardada antes de haver apoio em tubo não tem o campo: sem compressão ele não entra, para o resultado dela continuar valendo."""
    if uso or "uso_do_apoio" in entrada:
        entrada["uso_do_apoio"] = uso


def _nomes_das_barras(edificio, x: lp.Lugar) -> list[str]:
    """D1, D2... No apoio, o banzo que chega como barra fica com o nome dele (MET.29x)."""
    banzos = {b.id for b in edificio.barras_metalicas if b.funcao.startswith("Banzo")} if x.fim_do_pilar is not None else set()
    nomes, conta = [OUTRA_METADE] if x.banzo_acaba else [], {"Banzo": 0, "D": 0}
    for i in x.pecas[1 + x.banzo_acaba:]:
        qual = "Banzo" if i in banzos else "D"
        conta[qual] += 1
        nomes.append(f"D{conta['D']}" if qual == "D" else qual if conta[qual] == 1 else f"{qual} {conta[qual]}")
    return nomes


def _entrada_da_trelica(leitura: Leitura, lugares: list[lp.Lugar], apoio: lt.Barra, aco) -> tuple[dict, str]:
    x = lugares[0]
    p = lp.no_da_calculadora(x.perfis[1], x.apoio, x.barras, _nomes_das_barras(leitura.edificio, x), aco, x.banzo_acaba, lp.fim_do_pilar(lugares))
    p.solda_mesa = p.solda_alma                               # o nó só tem uma solda; assim a tela devolve a mesma entrada
    p.casos, _outro = _casos(leitura, lugares, {})
    try:
        p.uso_do_apoio = _uso_do_apoio(leitura, lugares) if p.casos else 0.0
    except lm.LigacaoInvalida:                                # sem a compressão do tubo, os esforços do nó não bastam: fica com os de exemplo, que a lista acusa
        p.casos = {}
    origem = lgp.DO_PORTICO if p.casos else lgp.DE_EXEMPLO
    p.casos = p.casos or {"ELU 1": tuple(60.0 * (-1) ** k for k in range(len(x.barras))) + (0.0, 0.0) * x.banzo_acaba}
    return gd.guardar(p), origem


def _entrada_do_canto(leitura: Leitura, lugares: list[lp.Lugar], aco) -> tuple[dict, str]:
    """AS.4t: o canto da treliça. Os casos têm os seis esforços do banzo e a normal de cada barra."""
    x = lugares[0]
    p = lp.canto_da_calculadora(*x.perfis, x.angulo, x.barras, [f"D{k}" for k in range(1, len(x.barras) + 1)], aco)
    p.casos, _outro = _casos(leitura, lugares, {})
    origem = lgp.DO_PORTICO if p.casos else lgp.DE_EXEMPLO
    p.casos = p.casos or {"ELU 1": (-60.0, 0.0, -5.0, 0.0, 3.0, 0.0, *(40.0 * (-1) ** k for k in range(len(x.barras))))}
    return gd.guardar(p, vao=vao_do_grupo(leitura, lugares)), origem


def _com_a_outra(p: lt.Parametros, dif: lp.DoisLados, aco: str) -> lt.Parametros:
    if dif.joelhos:
        return lp.com_o_outro_joelho(p, dif, aco)
    outra = dif.medida(1).barra("Viga", aco), dif.desniveis[1]
    try:
        return lt.sugerir_outra(p, *outra)
    except lm.LigacaoInvalida:
        if p.fim_do_pilar is None:
            raise
        return replace(lt.sugerir_outra(replace(p, fim_do_pilar=None), *outra), fim_do_pilar=p.fim_do_pilar)          # como a primeira viga em `_entrada`


def nova(leitura: Leitura, lugares: list[lp.Lugar], tipo: str = "", nomes=()) -> lgp.LigacaoDeProjeto:
    """A ligação dos `lugares`, todos com o mesmo tipo de nó e os mesmos perfis, com as medidas usuais e os casos que governam. As vigas opostas de perfis ou níveis
    diferentes entram juntas, cada uma com o seu detalhe (D-3266)."""
    if not lugares[0].calculavel or len({x.no for x in lugares}) != 1:
        raise lm.LigacaoInvalida("só nós do mesmo tipo e com os mesmos perfis recebem o mesmo detalhe")
    lugares = [lugares[0], *lp.no_mesmo_giro(leitura.edificio, lugares[0], lugares[1:])]
    lado, dif = lp.lados(lugares)
    no, tipos = lugares[0].no, [lp.tipo_de_partida(x, leitura.demanda(x)) for x in lugares]
    if not tipo:
        tipo = lp.mais_rigido(no, tipos) if dif is None else lp.tipo_do_par(no, tipos, lugares[0].medida(1), dif)
    if not tipo:
        raise lm.LigacaoInvalida("as duas vigas opostas não cabem na mesma conta com as medidas usuais: crie a ligação de cada uma")
    entrada, origem = _entrada(leitura, lugares, tipo, lado, dif)
    return lgp.LigacaoDeProjeto(lgp.proximo_nome(leitura.edificio, nomes), no, [lgp.LugarDaLigacao(list(x.pecas), lado=lado[x.pecas], virada=x.virada, girada=x.girada) for x in lugares],
                                entrada, origem, leitura.modelo if origem == lgp.DO_PORTICO else "")


# --- os grupos ----------------------------------------------------------------------------------------------------------
def intocada(x: lgp.LigacaoDeProjeto) -> bool:
    """A sugerida que ninguém calculou nem mudou: a próxima sugestão pode trocá-la."""
    return not x.resultado and x.revisao <= 1 and x.origem != lgp.DIGITADOS and not any(q.macros for q in x.lugares)


def _novas_do_grupo(leitura: Leitura, g: lp.Grupo) -> list[lgp.LigacaoDeProjeto]:
    """A ligação do grupo; nas bases em que a chapa de nó do contraventamento não sai igual em todas, uma para cada chapa."""
    x = nova(leitura, g.lugares, g.tipo)
    if g.no != lgp.BASE or "nos" in x.entrada or len(g.lugares) == 1:
        return [x]
    partes = nb.separados(leitura.projeto, leitura.edificio, _lugares_de(leitura, x), gd.ler(x.entrada))
    if len(partes) == 1:
        return [x]
    return [nova(leitura, [lp.girado(q) for q in xs] if xs[0].girada else xs, g.tipo) for xs in partes]           # o detalhe é o do primeiro, como ele está no modelo


def sugerir_grupos(leitura: Leitura, tolerancia: float = lp.SEMELHANTES) -> tuple[list[lgp.LigacaoDeProjeto], list[str]]:
    """(ligações novas, ids das que elas substituem). As calculadas ou mudadas ficam como estão, com os nós delas."""
    fixas = [x for x in leitura.edificio.ligacoes_projeto if not intocada(x)]
    ocupados = {tuple(q.pecas) for x in fixas for q in x.lugares}
    livres = [x for x in leitura.lugares if x.calculavel and x.pecas not in ocupados]
    saem = [x for x in leitura.edificio.ligacoes_projeto if intocada(x)]
    usados, novas = {x.nome for x in fixas}, []
    for g in lp.agrupar(leitura.edificio, leitura.projeto, livres, leitura, tolerancia):
        for x in _novas_do_grupo(leitura, g):
            k = 1
            while f"{lgp.PREFIXO}{k}" in usados:
                k += 1
            x.nome = f"{lgp.PREFIXO}{k}"
            usados.add(x.nome)
            novas.append(x)
    for x in (x for x in novas if x.no == lgp.BASE):             # agora com o detalhe de partida de todas
        bv.por_na_entrada(x.entrada, bv.do_detalhe(leitura.edificio, _lugares_de(leitura, x), leitura.lugares, [*fixas, *novas]))
    return novas, [x.id for x in saem]


def parecidos(leitura: Leitura, x: lgp.LigacaoDeProjeto, tolerancia: float = lp.SEMELHANTES) -> list[lp.Lugar]:
    """Os nós ainda sem ligação que cabem no mesmo detalhe: mesmo tipo e perfis, e esforços perto da envoltória do grupo."""
    todos = leitura.por_pecas()
    dentro = _lugares_de(leitura, x)
    if not dentro or leitura.esforcos is None:
        return []
    ocupados = {tuple(q.pecas) for y in leitura.edificio.ligacoes_projeto if not intocada(y) or y.id == x.id for q in y.lugares}
    ocupados |= {q.pecas for q in dentro}
    iguais, fim = {q.iguais for q in dentro}, lp.fim_do_pilar(dentro)
    candidatos = [q for q in leitura.lugares if q.calculavel and q.pecas not in ocupados and q.iguais in iguais and (q.fim_do_pilar == fim or fim is not None and bool(q.barras) and (q.fim_do_pilar is None or q.fim_do_pilar >= fim))]
    podem = {q.pecas for q in (*dentro, *candidatos)}          # a que tem oposta diferente só entra com ela
    sos = {q[0].pecas for a, b in lp.opostas(leitura.lugares, lp.MESMO_PAINEL) if not lp.iguais(a, b) and not {a[0].pecas, b[0].pecas} <= podem for q in (a, b)}
    candidatos = [q for q in candidatos if q.pecas not in sos]
    if not candidatos:
        return []
    grupos = lp.agrupar(leitura.edificio, leitura.projeto, [*dentro, *candidatos], leitura, tolerancia)
    meu = next((g for g in grupos if dentro[0].pecas in {q.pecas for q in g.lugares}), None)
    juntos = {q.pecas for q in meu.lugares} if meu is not None else set()
    achados = [q for q in candidatos if q.pecas in juntos]
    if x.no == lgp.BASE and achados and (p := gd.ler(x.entrada)).nos:
        achados = [q for q, nos_eixos in zip(achados, lp.no_mesmo_giro(leitura.edificio, dentro[0], achados))
                   if nb.iguais(p.nos, nb.do_lugar(leitura.projeto, leitura.edificio, nos_eixos, p)[0])]
    return achados


def com_lugares(leitura: Leitura, x: lgp.LigacaoDeProjeto, listas) -> lgp.LigacaoDeProjeto:
    """`x` com estes lugares (listas de ids) e os casos deles. O detalhe não muda; o resultado só vale se os casos forem os mesmos. O nó que entra
    traz sempre os esforços dele: na ligação de esforços digitados, eles se somam aos digitados."""
    y = copy.deepcopy(x)
    macros = {tuple(q.pecas): (q.macro, q.macro_no) for z in (*leitura.edificio.ligacoes_projeto, x) for q in z.lugares}
    do_modelo, viradas = leitura.por_pecas(), {tuple(q.pecas): q.virada for q in x.lugares}
    y.lugares = [lgp.LugarDaLigacao(list(q), (m := macros.get(tuple(q), ("", "")))[0], macro_no=m[1],
                                    virada=viradas.get(tuple(q), tuple(q) in do_modelo and do_modelo[tuple(q)].virada)) for q in listas]
    _dar_o_giro(leitura, y, x)
    antigos = {tuple(q.pecas): q.lado for q in x.lugares}
    _dar_os_lados(leitura, y, antigos, x.dois_detalhes)
    novos = [tuple(q) for q in listas if tuple(q) not in antigos]
    z = reler(leitura, y, mudam_os_nos=True)
    if novos and x.origem == lgp.DIGITADOS:
        _sem_perder_as_forcas(x, z)
    if not novos or x.origem == lgp.DE_EXEMPLO:
        return z
    todos = {tuple(q.pecas): lp.na_ligacao(do_modelo, q) for q in z.lugares}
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
        _por_o_espelho(z.entrada, [todos[tuple(q.pecas)] for q in z.lugares])
        if z.no == lgp.TRELICA:                      # os nós que entram trazem também a compressão do tubo deles
            z.entrada["uso_do_apoio"] = max(z.entrada.get("uso_do_apoio", 0.0), _uso_do_apoio(leitura, [todos[q] for q in quais]))
    return z


def por_nos(leitura: Leitura, x: lgp.LigacaoDeProjeto, listas) -> lgp.LigacaoDeProjeto:
    """`x` com mais estes nós, ainda sem ligação, e os esforços deles (MET.29f). A macro que já segue o detalhe de `x` no 3D passa a ser a do nó."""
    todos, seguem = leitura.por_pecas(), lgi.seguem_o_projeto(leitura.edificio)
    listas = [tuple(q) for q in listas]
    entram, dela = [todos.get(q) for q in listas], [todos[tuple(q.pecas)] for q in x.lugares if tuple(q.pecas) in todos]
    if any(q is None or not q.calculavel or q.no != x.no or not any(lp.mesmas_barras(q, r) for r in dela) for q in entram):
        raise lm.LigacaoInvalida(f"em {x.nome} só entram nós do mesmo tipo e com os mesmos perfis")
    y = com_lugares(leitura, x, [*(q.pecas for q in x.lugares), *listas])
    do_lado = {q.lado: q.macro for q in reversed(y.lugares) if q.macro}
    for q in y.lugares:
        ligacao, macro = seguem.get(tuple(q.pecas), (None, None))
        if not q.macro and ligacao is not None and ligacao.id == x.id and lgi.mestre_de(leitura.edificio, macro.id).id == do_lado.get(q.lado):
            q.macro = macro.id                       # a que segue o outro lado se refaz na importação
    return y


def _casos_da(leitura: Leitura, x: lgp.LigacaoDeProjeto, lugares: list[lp.Lugar], dos_nos: nb.NosDoDetalhe | None = None) -> tuple[dict, dict]:
    """Os de `lugares`, com as barras e os lados de `x`. Com chapa de nó na base, `dos_nos`, os segundos são as forças das barras dela."""
    if dos_nos is not None and dos_nos.nos:
        return _casos_da_base(leitura, lugares, x.entrada["pilar"], dos_nos)
    lado = {tuple(q.pecas): q.lado for q in x.lugares} if x.dois_detalhes else None
    return _casos(leitura, lugares, x.entrada["pilar" if x.no in (lgp.BASE, lgp.TRELICA) else "viga"], lado, x.entrada["outra"]["viga"] if lado else None, x.entrada["tipo"])


def _dar_o_giro(leitura: Leitura, y: lgp.LigacaoDeProjeto, x: lgp.LigacaoDeProjeto) -> None:
    """Põe em `y` o giro que cada base já tinha em `x` e, nas que entram, o que as deixa com o contraventamento no lugar do das outras (D-3759)."""
    if y.no != lgp.BASE:
        return
    todos, tinham, dela = leitura.por_pecas(), {tuple(q.pecas): q.girada for q in x.lugares}, _lugares_de(leitura, x)
    for q in y.lugares:
        pecas = tuple(q.pecas)
        if pecas in tinham:
            q.girada = tinham[pecas]
        elif dela and pecas in todos:
            q.girada = lp.no_mesmo_giro(leitura.edificio, dela[0], [todos[pecas]])[0].girada


def _dar_os_lados(leitura: Leitura, y: lgp.LigacaoDeProjeto, antigos: dict[tuple, int], tinha: bool) -> None:
    """Põe em `y`, com os lugares novos, o lado de cada um, e acerta o detalhe: a viga oposta de outro perfil ou nível entra com as medidas usuais dela; quando ela sai,
    fica o detalhe do lado que ficou."""
    todos = leitura.por_pecas()
    lugares = [todos.get(tuple(q.pecas)) for q in y.lugares]
    if any(q is None or not q.calculavel for q in lugares):
        return                                       # quem relê diz o que falta
    lado, dif = lp.lados(lugares, antigos)
    if dif is not None and y.entrada.get("contra"):
        raise lm.LigacaoInvalida(f"{y.nome}: o contraventamento ainda não se faz com viga dos dois lados do pilar")
    for q in y.lugares:
        q.lado = lado[tuple(q.pecas)]
    if tinha and dif is None:
        ficou = {antigos[tuple(q.pecas)] for q in y.lugares if tuple(q.pecas) in antigos}
        y.entrada = _um_lado(y.entrada, 1 if ficou == {1} else 0)
    elif dif is not None and not tinha:
        limite, vao, aco = y.entrada.get("limite", gd.LIMITE), y.entrada.get("vao", gd.VAO), lp.aco_do_perfil(leitura.projeto, leitura.edificio, dif.perfis[1])
        p = replace(gd.ler(y.entrada), outra=None)
        p = _com_a_outra(p, dif, aco)
        p.outra.vao = vao_do_grupo(leitura, [q for q in lugares if lado[q.pecas]])
        y.entrada = gd.guardar(p, limite, vao)


def _um_lado(entrada: dict, lado: int) -> dict:
    """Só a viga de um dos lados, com o detalhe e os esforços dela."""
    e = copy.deepcopy(entrada)
    outra = e.pop("outra")
    if lado and e["tipo"] == lt.JOELHO:              # a conta de um lado só tem a mesa de trás do pilar, que é a da frente da outra, a prumo
        e = gd.guardar(replace(po.do_outro_lado(gd.ler(entrada)).p, desnivel=0.0), e.get("limite", gd.LIMITE), outra.get("vao", gd.VAO))
    elif lado:
        e = {**e, **outra, "desnivel": outra.get("desnivel", 0.0) if e.get("apoio") == lt.VIGA else 0.0}
        e.pop("mesa_de_baixo", None)
        if lt.na_outra_mesa(gd.ler(entrada)):
            e["mesa_de_baixo"] = True
    com_carga = {k: v for k, v in e["casos"].items() if any(v)}                # os que só carregavam a outra não dizem nada desta
    e["casos"] = com_carga or e["casos"]
    return e


COM_OUTRA_LIGACAO = "crie outra ligação para eles, com os esforços digitados"


def _somar_casos(entrada: dict, casos: dict, outro: dict, detalhe_proprio: bool = False, das_barras: tuple[dict, dict] = ({}, {})) -> dict[str, str]:
    """Devolve o título que cada caso novo recebeu. `das_barras`: as forças nas barras da chapa de nó da base, nos casos que ela já tem e nos novos."""
    if entrada.get("contra") and any(len(v) != len(w) for v in casos.values() for w in entrada["casos"].values()):
        raise lm.LigacaoInvalida(f"a ligação tem contraventamento, e a força das diagonais nos nós que entram não vem do pórtico: {COM_OUTRA_LIGACAO}")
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
    if len({x.no for x in ligacoes}) != 1 or len({_perfis(x) for x in ligacoes}) != 1 and ligacoes[0].no not in lgp.COM_OPOSTA:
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
                x = _nos_eixos_de(y, x)
                meus, dela = x.entrada["casos"], gd.casos_da_outra(x.entrada)
                if y.dois_detalhes and lado[tuple(x.lugares[0].pecas)] != x.lugares[0].lado:           # a primeira viga de lá é a segunda daqui
                    meus, dela = {k: dela.get(k, y.entrada["casos"].get(k, SEM_CARGA)) for k in meus}, meus
                _sem_perder_as_forcas(x, y)
                _somar_com_as_barras(y, meus, dela, nb.forcas_de(x.entrada, y.entrada))
                _por_o_espelho(y.entrada, _lugares_de(leitura, y))
                if y.no == lgp.TRELICA:
                    y.entrada["uso_do_apoio"] = max(q.entrada.get("uso_do_apoio", 0.0) for q in (y, x))
                y.origem, y.modelo = lgp.DIGITADOS, ""
    return y


def _nos_eixos_de(y: lgp.LigacaoDeProjeto, x: lgp.LigacaoDeProjeto) -> lgp.LigacaoDeProjeto:
    """`x` com os esforços digitados nos eixos do detalhe de `y`, em que as bases dela entraram giradas (D-3759)."""
    giro = {tuple(q.pecas): q.girada for q in y.lugares}
    if all(giro.get(tuple(q.pecas), q.girada) == q.girada for q in x.lugares):
        return x
    x = copy.deepcopy(x)
    nb.girar(x.entrada)
    return x


def _com_o_detalhe(y: lgp.LigacaoDeProjeto, x: lgp.LigacaoDeProjeto) -> bool:
    """Põe em `y` o detalhe de `x` na viga do outro lado, se ele se monta com o desta."""
    outra = {**copy.deepcopy(x.entrada), **{k: y.entrada["outra"][k] for k in ("casos", "desnivel", "vao", "viga")}}
    for k in ("outra", "mesa_de_baixo", "outra_espelhada"):
        outra.pop(k, None)
    if y.entrada.get("apoio") == lt.ALMA:
        outra["enrijecedores"] = 0.0
    if y.no == lgp.JOELHO:                           # o ângulo se conta com o pilar como na primeira viga
        outra["portico"]["angulo"] = y.entrada["outra"]["portico"]["angulo"]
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
    if x.no in lgp.COM_BARRAS:
        do_banzo = (x.entrada["viga"]["perfil"], round(x.entrada["portico"]["angulo"])) if x.no == lgp.CANTO else ()
        return (*do_banzo, x.entrada["pilar"]["perfil"], x.entrada["apoio"], x.entrada.get("banzo_acaba", False),
                *((b["perfil"], b["pecas"], round(b["angulo"]), b["vira"], b["atras"]) for b in x.entrada["diagonais"]))
    return x.entrada.get("mesa_de_baixo", False), *((x.entrada.get(c) or {}).get("perfil") for c in (("pilar",) if x.no == lgp.BASE else ("viga",) if x.no in (lgp.EMENDA, lgp.CUMEEIRA) else ("viga", "pilar")))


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
    lugares = [lp.na_ligacao(todos, q) for q in y.lugares]
    if y.no == lgp.BASE and None not in lugares and (do_portico or y.origem != lgp.DIGITADOS):             # o contraventamento pode ter mudado de lado
        lugares = [lugares[0], *lp.no_mesmo_giro(leitura.edificio, lugares[0], lugares[1:])]
        for q, agora in zip(y.lugares, lugares):
            q.girada = agora.girada
    if any(q is None or not q.calculavel for q in lugares):
        raise lm.LigacaoInvalida(f"{x.nome}: um dos nós não existe mais ou mudou de tipo. Separe-o ou apague a ligação")
    entrada, dois = copy.deepcopy(y.entrada), y.dois_detalhes
    def com_o_aco(b, m):
        return _com_a_medida(b, replace(m, perfil=lp.na_calculadora(m.perfil)[0]), lp.aco_do_perfil(leitura.projeto, leitura.edificio, m.perfil))
    if dois:
        dif = lados_do_modelo(y, lugares)
        if dif is None:
            raise lm.LigacaoInvalida(f"{x.nome}: as vigas opostas mudaram, e os nós não são mais iguais. Separe os que mudaram")
        entrada["desnivel"], entrada["outra"]["desnivel"] = dif.desniveis
        entrada["outra"]["viga"] = com_o_aco(entrada["outra"]["viga"], dif.medida(1))
        entrada["outra"]["pilar"] = com_o_aco(entrada["outra"]["pilar"], lugares[0].medida(1))
        medidas = dif.medida(0), lugares[0].medida(1)
    elif not all(lp.mesmas_barras(lugares[0], q) for q in lugares):
        raise lm.LigacaoInvalida(f"{x.nome}: os nós não têm mais os mesmos perfis. Separe os que mudaram")
    elif len({q.forma for q in lugares}) != 1:
        raise lm.LigacaoInvalida(f"{x.nome}: os nós não têm mais {'a mesma mesa ligada' if len({q.mesa_de_baixo for q in lugares}) > 1 else 'os mesmos ângulos e alturas'}. Separe os que mudaram")
    else:
        medidas, niveis = (lugares[0].medida(0), lugares[0].medida(1)), [q.desnivel for q in lugares]
        if y.no == lgp.VIGA and max(niveis) - min(niveis) > 1000 * lp.MESMO_NIVEL:
            raise lm.LigacaoInvalida(f"{x.nome}: as vigas não estão mais todas no mesmo nível em relação à de apoio. Separe as que mudaram")
        if y.no == lgp.VIGA and abs(entrada.get("desnivel", 0.0) - lugares[0].desnivel) > 1000 * lp.MESMO_NIVEL:
            entrada["desnivel"] = lugares[0].desnivel
    if y.no in lgp.COM_BARRAS:
        _por_as_barras(entrada, lugares[0], com_o_aco)
    for chave, medida in zip(("viga", "pilar"), medidas):
        if medida.perfil and entrada.get(chave):
            entrada[chave] = com_o_aco(entrada[chave], medida)
    if (c := cb.juntos(q.concreto for q in lugares)) is not None:
        cb.por_na_entrada(entrada, c)
    if y.no == lgp.EMENDA:
        _acertar_o_outro_lado(entrada, lugares[0])
    entrada.pop("fim_do_pilar", None)
    if y.no == lgp.TRELICA:
        fim = lp.sobra_dos(lugares, gd.ler(entrada))         # a chapa pode não ser mais a sugerida
    else:
        fim = lp.fim_do_pilar(lugares, {tuple(q.pecas): q.lado for q in y.lugares}, dif if dois else None)
    if fim is not None:
        entrada["fim_do_pilar"] = fim
    entrada.pop("mesa_de_baixo", None)
    if dif.mesa_de_baixo if dois else lugares[0].mesa_de_baixo:
        entrada["mesa_de_baixo"] = True
    if lugares[0].quadro is not None:
        entrada = _acertar_os_quadros(entrada, dif if dois else None, lugares[0])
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
    vai_ler = not entrada.get("contra") and (do_portico or y.origem != lgp.DIGITADOS) and leitura.esforcos is not None
    _virar(y, entrada, lugares, vai_ler)
    if entrada.get("contra"):                                # a força das diagonais é digitada, e os esforços da viga são os do mesmo caso dela
        if do_portico:
            raise lm.LigacaoInvalida(f"{x.nome}: a ligação tem contraventamento, e a força das diagonais não vem do pórtico: atualize os esforços à mão, na calculadora")
    elif vai_ler:
        casos, outro = _casos_da(leitura, replace(y, entrada=entrada), lugares, dos_nos)
        if casos:
            das_barras, outro = (outro, {}) if dos_nos.nos else ({}, outro)
            if not _mesmos(casos, outro, entrada, das_barras):
                entrada["casos"] = {k: list(v) for k, v in casos.items()}
                nb.guardar(entrada, nb.com_forcas(gd.ler(entrada).nos, das_barras))
                gd.por_a_outra(entrada, outro, dois)
            if y.no == lgp.TRELICA:
                _por_a_compressao(entrada, _uso_do_apoio(leitura, lugares))
            y.origem, y.modelo = lgp.DO_PORTICO, leitura.modelo
        elif y.origem == lgp.DO_PORTICO:
            y.modelo, y.resultado = "", {}         # sem esforços para ler, o resultado antigo não vale mais
    elif y.no == lgp.TRELICA and leitura.esforcos is not None and entrada["pilar"] != y.entrada["pilar"]:
        # a compressão digitada era a do tubo antigo: no que entrou vale a maior das duas, a favor da segurança
        _por_a_compressao(entrada, max(entrada.get("uso_do_apoio", 0.0), _uso_do_apoio(leitura, lugares)))
    _por_o_espelho(entrada, lugares)
    y.entrada = entrada
    return y


def _por_as_barras(entrada: dict, agora: lp.Lugar, com_o_aco) -> None:
    """As barras do nó de treliça como estão no modelo, com os parafusos que já tinham."""
    antes = entrada["diagonais"]
    if len(antes) != len(agora.barras) or entrada.get("apoio") != agora.apoio or entrada.get("banzo_acaba", False) != agora.banzo_acaba:
        raise lm.LigacaoInvalida("o nó de treliça ganhou ou perdeu barras, ou passou a outra face do apoio: apague a ligação e crie de novo")
    novas = []
    for d, b in zip(antes, agora.barras):
        mesma = (d["perfil"], d["pecas"]) == (b.peca, b.pecas)
        perto = mesma and abs(d["angulo"] - b.angulo) <= lp.MESMO_ANGULO
        novas.append({**d, **com_o_aco(d, lp.Medida(b.perfil)), "angulo": d["angulo"] if perto else b.angulo, "pecas": b.pecas, "vira": b.vira, "atras": b.atras,
                      "gabarito": d["gabarito"] if mesma else None})
    if agora.banzo_acaba and antes[0]["perfil"] != agora.barras[0].peca:                    # as duas metades com a mesma linha de furos, a do perfil novo
        p = lp.no_da_calculadora(agora.perfis[1], agora.apoio, agora.barras, [d["nome"] for d in novas], lambda _p: lp.SO_FORMA, True)
        entrada["gabarito_banzo"], entrada["no_x"], novas[0]["gabarito"] = p.gabarito_banzo, p.no_x, p.diagonais[0].gabarito
    entrada["diagonais"] = novas
    no_canto = agora.no == lgp.CANTO
    if no_canto and abs(entrada["portico"]["angulo"] - agora.angulo) > lp.MESMO_ANGULO:
        entrada["portico"] = {**entrada["portico"], "angulo": agora.angulo}
    if agora.entre_as_duas:
        entrada["t_tala" if no_canto else "t_chapa"] = agora.entre_as_duas


def _virar(y: lgp.LigacaoDeProjeto, entrada: dict, lugares: list[lp.Lugar], vai_ler: bool) -> None:
    """Na viga que passa pelo pilar de mesas diferentes, os esforços guardados são os da ponta na mesa de cima: com o pilar girado, eles trocam de lado. `vai_ler`: os do
    pórtico entram logo depois."""
    giraram = [q.virada != agora.virada for q, agora in zip(y.lugares, lugares)]
    if not any(giraram):
        return
    if "outra" in entrada and not y.dois_detalhes and (not vai_ler or all(giraram)):
        if not all(giraram):
            raise lm.LigacaoInvalida(f"{y.nome}: alguns dos pilares giraram, e a viga chega a eles pela outra mesa. Separe os que mudaram")
        entrada["casos"], entrada["outra"]["casos"] = entrada["outra"]["casos"], entrada["casos"]
    for q, agora in zip(y.lugares, lugares):
        q.virada = agora.virada


def _acertar_os_quadros(entrada: dict, dif: lp.DoisLados | None, x: lp.Lugar) -> dict:
    """Com os ângulos, as alturas e o lugar dos esforços do modelo, nos dois lados quando cada viga tem o seu detalhe."""
    p = gd.ler(entrada)
    if dif is None:                                  # um detalhe só: o da oposta é o mesmo
        um = replace(p, outra=None)
        q = x.quadro.acertar(um)
        if q is um:
            return entrada
        q = replace(q, outra=p.outra and replace(q, casos=p.outra.casos, vao=p.outra.vao))
    else:
        partes = replace(p, outra=None), po.do_outro_lado(p).p
        novas = [no.acertar(q) for no, q in zip(dif.joelhos, partes)]
        if all(a is b for a, b in zip(novas, partes)):
            return entrada
        q = po.juntar(novas[0], replace(novas[1], vao=p.outra.vao), p.outra.desnivel)
    return gd.guardar(q, entrada.get("limite", gd.LIMITE), entrada.get("vao", gd.VAO))


def _com_a_medida(b: dict, m: lp.Medida, aco: str) -> dict:
    """A barra guardada com o perfil do modelo de agora e, na altura variável, com as medidas dele quando já não são as mesmas. No joelho e na cumeeira quem as
    dá é `gp.No.acertar`."""
    if not m.altura and pf.medidas_do_variavel(m.perfil):
        return {**b, "perfil": m.perfil, "aco": aco}
    if not m.difere(lp.Medida.guardada(b), ""):
        return {**b, "aco": aco}
    return gd.da_barra(m.barra(b["nome"], aco))


def _acertar_o_outro_lado(entrada: dict, x: lp.Lugar) -> None:
    antes, agora = entrada.pop("cone_outro", None), x.cone_outro
    if antes is not None and agora is not None and abs(antes - agora) <= lp.MESMAS["cone"]:
        agora = antes
    if agora is not None:
        entrada["cone_outro"] = agora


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
            "assinatura": lgp.assinatura(entrada), "rigidez": rigidezes({c.caso: c.rigidez for c in r.casos})}


def rigidezes(casos: dict[str, list[rl.Rigidez]]) -> dict[str, dict]:
    """MET.43 (D-4490): do lado da viga e do da outra, a menor rigidez à rotação no plano da alma entre os casos que a mediram. `ei`: E·I da barra, kN·m²."""
    saida = {}
    for lado, do_outro in (("viga", False), ("outra", True)):
        lidas = [(caso, r) for caso, rs in casos.items() for r in rs if r.plano == rl.XZ and r.barra.endswith(lt.OUTRO) == do_outro]
        medidas = [x for x in lidas if x[1].medida] or lidas
        if medidas:
            caso, r = min(medidas, key=lambda x: x[1].sj)
            sj, ini = (float(f"{min(SEM_GIRO, max(k, 0.0)):.6g}") for k in (r.sj, min(q.sj_ini for _c, q in medidas)))
            saida[lado] = {"sj": sj, "sj_ini": ini, "ei": round(2 * r.rotulada * r.vao, 3), "momento": round(float(r.momento), 3), "caso": caso, "medida": r.medida}
    return saida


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
