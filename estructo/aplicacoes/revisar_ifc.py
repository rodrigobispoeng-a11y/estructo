"""O IFC de fabricação revisado, lido por cima do edifício que saiu da revisão anterior dele (AS.2d, D-3970 a D-3973). Sem Qt.

O pilar e a viga que continuam no arquivo ficam com o id e o nome; por isso as marcas guardadas, os nomes dos detalhes típicos (DET., BASE), os
desenhos, as cargas e os grupos continuam deles. Uso: `encaixe` diz se o arquivo é outra revisão do edifício; `revisar` monta a revisão, com o
que mudou em cada marca; `Revisao.diferenca` dá o comando do domínio, que se desfaz com um Ctrl+Z.
"""
from __future__ import annotations

import copy
import math
import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import comparar_pecas as cp
from estructo.aco import pecas_exatas as px
from estructo.bim import leitura_aco_ifc as la
from estructo.modelo import marcas_fixas as mf
from estructo.modelo import pecas_detalhadas as pd

NO_LUGAR = 100.0                 # mm: o meio da peça nas duas revisões, para dizer que o arquivo é do mesmo edifício
MINIMO = 0.30                    # das peças no lugar: abaixo, é outra obra
MESMA_PONTA = 50.0               # mm: a peça que só mudou de comprimento tem uma das pontas aqui
ANDOU = 2.0                      # mm: menos que isto é arredondamento do arquivo
NOVA, SAIU, MUDOU, OUTRA_MARCA, LUGAR = "Nova", "Saiu", "Mudou", "Outra marca", "Mudou de lugar"
ORDEM = (MUDOU, OUTRA_MARCA, LUGAR, NOVA, SAIU)


# --- as peças no lugar ----------------------------------------------------------------------------------------------------
@dataclass
class _Lugares:
    """Cada peça de aço do detalhamento, uma por lugar, com as pontas dela no edifício (mm)."""
    pecas: list = field(default_factory=list)
    lugares: list = field(default_factory=list)
    a: np.ndarray = None
    b: np.ndarray = None
    centros: np.ndarray = None   # a média dos cantos da peça inteira, que não depende do perfil que o arquivo dá por principal

    @property
    def meios(self) -> np.ndarray:
        return (self.a + self.b) / 2


def _lugares(d: pd.DetalhamentoMetalico) -> _Lugares:
    saida, a, b, centros = _Lugares(), [], [], []
    for p in d.pecas:
        if not p.partes or p.partes[0].tipo not in (pd.PERFIL, pd.CHAPA) or not p.partes[0].faces:
            continue
        pontos = np.array([q for f in p.partes[0].faces for q in f], float)
        lo, hi = pontos.min(0), pontos.max(0)
        meio, todos = (lo + hi) / 2, _cantos(p).mean(0)
        for x in p.lugares:
            R, T = np.column_stack([x.es, x.eu, x.ev]), np.array(x.origem, float)
            saida.pecas.append(p)
            saida.lugares.append(x)
            a.append(R @ (lo[0], meio[1], meio[2]) + T)
            b.append(R @ (hi[0], meio[1], meio[2]) + T)
            centros.append(R @ todos + T)
    saida.a, saida.b = np.array(a).reshape(-1, 3), np.array(b).reshape(-1, 3)
    saida.centros = np.array(centros).reshape(-1, 3)
    return saida


def _cantos(p: pd.PecaDetalhada) -> np.ndarray:
    return np.array([q for x in p.partes for f in x.faces for q in f], float)


def _no_mesmo_lugar(a: _Lugares, i: int, b: _Lugares, k: int) -> bool:
    """Os cantos e os furos das duas coincidem no edifício, seja qual for o eixo em que cada uma foi lida."""
    if np.linalg.norm(a.centros[i] - b.centros[k]) > ANDOU or Counter((x.nome, x.aco) for x in a.pecas[i].partes) != Counter((x.nome, x.aco) for x in b.pecas[k].partes):
        return False

    def no_edificio(p, x):
        R, T = np.column_stack([x.es, x.eu, x.ev]), np.array(x.origem, float)
        f = np.array([f[:7] for q in p.partes for f in q.furos], float).reshape(-1, 7)
        return _cantos(p) @ R.T + T, np.hstack([f[:, :3] @ R.T + T, f[:, 3:6] @ R.T, f[:, 6:]])
    (pa, fa), (pb, fb) = no_edificio(a.pecas[i], a.lugares[i]), no_edificio(b.pecas[k], b.lugares[k])
    return px._perto(pa, pb) and px._perto(pb, pa) and px.nos_mesmos_eixos(fa, fb)


def _pares(antes: _Lugares, agora: _Lugares) -> dict[int, int]:
    """{peça de agora: a mesma peça na revisão anterior}, a mais perto primeiro. A de mesma marca pode ter andado mais."""
    def tipo(p) -> str:
        return p.elemento if p.partes[0].tipo == pd.PERFIL else pd.CHAPA
    votos: list[tuple] = []
    for t in {tipo(p) for p in agora.pecas}:
        i = np.array([k for k, p in enumerate(antes.pecas) if tipo(p) == t], int)
        j = np.array([k for k, p in enumerate(agora.pecas) if tipo(p) == t], int)
        if not len(i):
            continue
        marcas = np.array([antes.pecas[k].marca for k in i])
        for k in j:
            pontas = [np.linalg.norm(x[i] - y[k], axis=1) for x, y in ((antes.a, agora.a), (antes.b, agora.b), (antes.a, agora.b), (antes.b, agora.a))]
            direta, trocada = np.maximum(*pontas[:2]), np.maximum(*pontas[2:])
            longe = np.minimum(direta, trocada)
            comprimento = float(np.linalg.norm(agora.b[k] - agora.a[k]))
            mesma = marcas == agora.pecas[k].marca
            limite = np.where(mesma, min(1500.0, max(comprimento, 300.0)), min(600.0, max(comprimento / 2, 100.0)))
            presa = np.minimum.reduce(pontas) < MESMA_PONTA
            if presa.any():                              # mais curta ou mais comprida, na mesma reta
                e, f = agora.b[k] - agora.a[k], antes.b[i] - antes.a[i]
                cosseno = np.abs(f @ e) / np.maximum(np.linalg.norm(f, axis=1) * comprimento, 1e-9)
                limite = np.where(presa & (cosseno > 0.999), np.maximum(limite, comprimento / 2), limite)
            votos += [(round(float(longe[q])), not mesma[q], int(k), int(i[q])) for q in np.where(longe < limite)[0]]
    saida: dict[int, int] = {}
    usadas: set[int] = set()
    for _d, _outra, k, q in sorted(votos):
        if k not in saida and q not in usadas:
            saida[k] = q
            usadas.add(q)
    # a de vários perfis iguais (a viga dobrada, a escada), em que o arquivo novo começa por outro deles
    sobram = [q for q in range(len(antes.pecas)) if q not in usadas]
    for k in (k for k in range(len(agora.pecas)) if k not in saida):
        perto = [(float(np.linalg.norm(antes.centros[q] - agora.centros[k])), q) for q in sobram if tipo(antes.pecas[q]) == tipo(agora.pecas[k])]
        if perto and min(perto)[0] < NO_LUGAR:
            saida[k] = min(perto)[1]
            sobram.remove(saida[k])
    return saida


# --- o arquivo e o edifício -------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Encaixe:
    """Quanto do arquivo está no lugar do que o edifício já tem e o quanto o edifício andou no programa desde a leitura."""
    parte: float = 0.0
    angulo: float = 0.0
    dx: float = 0.0              # mm, depois do giro em volta da origem do arquivo
    dy: float = 0.0

    @property
    def mesmo(self) -> bool:
        return self.parte >= MINIMO


def _direcao(p, x) -> float:
    v = x.eu if p.elemento == pd.PILAR else x.es
    return math.atan2(v[1], v[0])


def _movimento(d: pd.DetalhamentoMetalico, crua: pd.DetalhamentoMetalico) -> tuple[float, float, float]:
    """(giro, dx, dy) que leva o arquivo ao edifício, pelo que a maioria das peças de mesma marca diz."""
    antes = defaultdict(list)
    for p in d.pecas:
        if p.marca and p.elemento in (pd.PILAR, pd.VIGA):
            antes[p.elemento, d.prefixo + p.marca] += [(_direcao(p, x), x.origem) for x in p.lugares]
    votos = defaultdict(list)
    for p in crua.pecas:
        velhas = antes.get((p.elemento, p.marca), ()) if p.marca else ()
        if len(velhas) * len(p.lugares) > 900:           # muitas iguais não dizem qual é qual
            continue
        for x in p.lugares:
            for t, o in velhas:
                g = (t - _direcao(p, x) + math.pi) % (2 * math.pi) - math.pi
                dx = o[0] - math.cos(g) * x.origem[0] + math.sin(g) * x.origem[1]
                dy = o[1] - math.sin(g) * x.origem[0] - math.cos(g) * x.origem[1]
                votos[round(math.degrees(g), 1) % 360, round(dx / 20), round(dy / 20)].append((g, dx, dy))
    if not votos:
        return 0.0, 0.0, 0.0
    melhor = max(votos.values(), key=len)
    parado = sum(len(v) for (g, dx, dy), v in votos.items() if g == 0.0 and abs(dx) <= 1 and abs(dy) <= 1)
    if len(melhor) < 2 or parado >= len(melhor) / 2:
        return 0.0, 0.0, 0.0
    return tuple(float(x) for x in np.median(np.array(melhor), axis=0))


def _mover(crua: la.EstruturaLida, e: Encaixe) -> la.EstruturaLida:
    if not (e.angulo or e.dx or e.dy):
        return crua
    lida = la.copiar(crua)
    pd.girar(lida.detalhamento, (0.0, 0.0), e.angulo)
    pd.transladar(lida.detalhamento, e.dx / 1000, e.dy / 1000)
    c, s = math.cos(e.angulo), math.sin(e.angulo)
    lida.vigas = [(a, b, m, [np.array([c * p[0] - s * p[1] + e.dx, s * p[0] + c * p[1] + e.dy, p[2]]) for p in eixo]) for a, b, m, eixo in lida.vigas]
    return lida


def encaixe(edificio, crua: la.EstruturaLida) -> Encaixe:
    """`crua`: o que `leitura_aco_ifc.ler_sem_marcas` leu."""
    from scipy.spatial import cKDTree
    if not edificio.detalhamentos_metalicos:
        return Encaixe()
    d = edificio.detalhamentos_metalicos[0]
    e = Encaixe(0.0, *_movimento(d, crua.detalhamento))
    antes, agora = _lugares(d).meios, _lugares(_mover(crua, e).detalhamento).meios
    if not len(antes) or not len(agora):
        return Encaixe()
    perto = cKDTree(antes).query(agora)[0] < NO_LUGAR
    return replace(e, parte=float(perto.mean()))


def candidato(edificios: Iterable, crua: la.EstruturaLida, ativo=None) -> tuple[object, Encaixe] | None:
    """(o edifício de que o arquivo é outra revisão, o encaixe): o ativo, se servir, ou o que mais se parece com ele."""
    todos = [(e, encaixe(e, crua)) for e in edificios if e.detalhamentos_metalicos]
    bons = [x for x in todos if x[1].mesmo]
    return max(bons, key=lambda x: (x[0] is ativo, x[1].parte), default=None)


# --- o que mudou ------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Mudanca:
    marca: str
    o_que: str
    peca: str                    # Pilar, Viga, Escada, Avulsa ou Chapa
    quantidade: int
    texto: str = ""


def _iguais_de_imediato(a: pd.PecaDetalhada, b: pd.PecaDetalhada) -> bool:
    """Número por número: o caso comum, em que o arquivo repete a peça."""
    def dados(p):
        return [(x.tipo, x.nome, x.aco, round(x.espessura, 1), [[tuple(q) for q in f] for f in x.faces], [tuple(f) for f in x.furos]) for x in p.partes]
    return len(a.partes) == len(b.partes) and dados(a) == dados(b)


class _Comparador:
    """Se a peça de uma revisão é a mesma da outra, e o que mudou."""

    def __init__(self) -> None:
        self.unicas, self.vistas = px._Unicas(), {}

    def __call__(self, a: pd.PecaDetalhada, b: pd.PecaDetalhada) -> str:
        """O que mudou; vazio se a peça é a mesma."""
        chave = (id(a), id(b))
        if chave not in self.vistas:
            self.vistas[chave] = "" if _iguais_de_imediato(a, b) else self._comparar(a, b)
        return self.vistas[chave]

    def _comparar(self, a, b) -> str:
        if pd.PERFIL not in (a.partes[0].tipo, b.partes[0].tipo):
            ca, cb = px.chapa(a.partes[0]), px.chapa(b.partes[0])
            return "" if px._mesma_chapa(ca, cb) else cp.resumo(cp.comparar(cp.ficha(ca, ""), cp.ficha(cb, "")))
        ga, gb = (self.unicas.geometria(px._sem_marcas(p)) for p in (a, b))
        if px._a_mesma(ga, gb):
            return ""
        fichas = [{"funcao": "", "peso": cp._dec(g.peso), "partes": cp._da_geometria(g)} for g in (ga, gb)]
        return cp.resumo(cp.comparar(*fichas))


def _das_pecas(pecas) -> dict[str, list]:
    """{marca: as formas} das chapas soldadas nas peças."""
    unicas = px._Unicas()
    for p in pecas:
        for x in p.partes[1:]:
            if x.tipo == pd.CHAPA and x.faces and x.marca:
                unicas(px.chapa(x))
    return unicas.vistas


def _mudancas(antes: _Lugares, agora: _Lugares, pares: dict[int, int], d_antes) -> list[Mudanca]:
    comparar, conta, textos = _Comparador(), Counter(), {}
    mudadas: dict[int, pd.PecaDetalhada] = {}

    def soma(marca, o_que, peca, texto="") -> None:
        conta[marca, o_que, peca] += 1
        if texto:
            textos.setdefault((marca, o_que, peca), []).append(texto)

    def nome(p) -> str:
        return p.elemento if p.partes[0].tipo == pd.PERFIL else pd.CHAPA
    for k, p in enumerate(agora.pecas):
        if k not in pares:
            mudadas[id(p)] = p
            soma(p.marca, NOVA, nome(p))
            continue
        q = antes.pecas[pares[k]]
        texto = comparar(q, p)
        if texto and _no_mesmo_lugar(antes, pares[k], agora, k):
            texto = ""
        if texto:
            mudadas[id(p)] = p
        if p.marca != q.marca:
            soma(p.marca, OUTRA_MARCA, nome(p), f"era {q.marca}" + (f"; {texto}" if texto else ""))
        elif texto:
            soma(p.marca, MUDOU, nome(p), texto)
        else:
            longe = np.linalg.norm(antes.centros[pares[k]] - agora.centros[k])
            if longe > ANDOU:
                soma(p.marca, LUGAR, nome(p), f"{longe:.0f} mm")
    ficaram = set(pares.values())
    for k, p in enumerate(antes.pecas):
        if k not in ficaram:
            soma(p.marca, SAIU, nome(p))
    antigas, novas = _das_pecas(d_antes.pecas), _das_pecas(mudadas.values())        # a chapa que muda está numa peça que mudou
    for marca, xs in novas.items():
        ys = antigas.get(marca, [])
        outras = [x for x in xs if ys and not any(px._mesma_chapa(x, y) for y in ys)]
        for x in outras:                                 # a mesma marca com outra forma
            y = min(ys, key=lambda y: (abs(y.t - x.t), abs(y.largura - x.largura) + abs(y.altura - x.altura)))
            soma(marca, MUDOU, pd.CHAPA, cp.resumo(cp.comparar(cp.ficha(y, ""), cp.ficha(x, ""))))
    saida = []
    for (marca, o_que, peca), n in conta.items():
        ts = list(dict.fromkeys(textos.get((marca, o_que, peca), ())))
        saida.append(Mudanca(marca, o_que, peca, n, "; ".join(ts[:2]) + (f" e mais {len(ts) - 2}" if len(ts) > 2 else "")))
    return sorted(saida, key=lambda m: (ORDEM.index(m.o_que), la._natural(m.marca)))


# --- a revisão --------------------------------------------------------------------------------------------------------------
@dataclass
class Revisao:
    edificio: object                                  # o do projeto, que ainda não mudou
    lida: object                                      # o edifício montado da revisão nova, já com os ids do que continua
    antes: pd.DetalhamentoMetalico
    depois: pd.DetalhamentoMetalico
    continuam: set[str]                               # os pilares e as vigas que estão nas duas revisões
    vencidos: set[str]                                # os que mudaram no programa depois da leitura anterior
    mudancas: list[Mudanca] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    iguais: int = 0                                   # peças que continuam como estavam

    @property
    def niveis_mudam(self) -> bool:
        return [(p.id, p.cota, p.pe_direito) for p in self.lida.pavimentos] != [(p.id, p.cota, p.pe_direito) for p in self.edificio.pavimentos]

    def com_os_niveis(self):
        """Uma cópia do edifício com os pavimentos da revisão; é configuração do edifício, que vem antes do comando."""
        from estructo.modelo import elementos as el
        copia = _copia_leve(self.edificio)
        daqui = {p.id: p for p in copia.pavimentos}
        for p in self.lida.pavimentos:
            if p.id in daqui:
                daqui[p.id].cota, daqui[p.id].pe_direito = p.cota, p.pe_direito
            else:
                daqui[p.id] = replace(p, vigas=[])
        copia.pavimentos = [daqui[p.id] for p in self.lida.pavimentos]
        for p in copia.pilares:
            el.sincronizar_lances(copia, p)
        return copia

    def diferenca(self, criterios=()):
        """O comando que leva o edifício (já com os pavimentos de `com_os_niveis`, se mudam) à revisão nova."""
        return _diferenca(self, criterios)


def _copia_leve(edificio):
    """Cópia para planejar: os documentos e o detalhamento, que são grandes e não se mexem nela, são os mesmos objetos."""
    pesados = [edificio.documentos, edificio.detalhamentos_metalicos, *edificio.detalhamentos_metalicos]
    return copy.deepcopy(edificio, {id(x): x for x in pesados})


def revisar(edificio, crua: la.EstruturaLida, onde: Encaixe | None = None) -> Revisao:
    """A revisão do edifício pelo arquivo novo. Nada muda nele até `diferenca`."""
    antes = edificio.detalhamentos_metalicos[0]
    lida = la.dar_marcas(_mover(crua, onde or encaixe(edificio, crua)), antes)
    niveis = sorted(edificio.pavimentos, key=lambda p: p.cota)
    novo, avisos = la.montar(lida, edificio.nome, niveis=niveis)
    depois = novo.detalhamentos_metalicos[0]
    velhas, novas = _lugares(antes), _lugares(depois)
    pares = _pares(velhas, novas)
    trocas = {novas.lugares[k].elemento_id: velhas.lugares[q].elemento_id for k, q in pares.items() if novas.lugares[k].elemento_id and velhas.lugares[q].elemento_id}
    for x in (*novo.pilares, *(v for p in novo.pavimentos for v in p.vigas)):
        x.id = trocas.get(x.id, x.id)
    dos_pilares = {p.id: p for p in edificio.pilares}
    for x in novo.pilares:
        if x.id in dos_pilares:                          # o mesmo ângulo, sem a volta inteira que o giro no programa soma
            x.angulo += 2 * math.pi * round((dos_pilares[x.id].angulo - x.angulo) / (2 * math.pi))
    das_vigas = {v.id: v for p in edificio.pavimentos for v in p.vigas}
    for x in (v for p in novo.pavimentos for v in p.vigas):
        era = das_vigas.get(x.id)                        # o arquivo novo pode dar a viga a partir da outra ponta
        if era is not None and math.dist(era.pontos[0], x.pontos[-1]) + math.dist(era.pontos[-1], x.pontos[0]) < math.dist(era.pontos[0], x.pontos[0]) + \
                math.dist(era.pontos[-1], x.pontos[-1]):
            x.pontos = x.pontos[::-1]
    for x in novas.lugares:
        x.elemento_id = trocas.get(x.elemento_id, x.elemento_id)
    depois.id, depois.nome, depois.revisao = antes.id, antes.nome, antes.revisao
    mudancas = _mudancas(velhas, novas, pares, antes)
    r = Revisao(edificio, novo, antes, depois, set(trocas.values()), pd.vencidos(edificio, antes), mudancas, avisos)
    r.iguais = len(novas.pecas) - sum(m.quantidade for m in mudancas if m.o_que != SAIU and not (m.peca == pd.CHAPA and m.o_que == MUDOU))
    vazios = {p.id for p in edificio.pavimentos if p.vigas} - {p.id for p in novo.pavimentos if p.vigas}
    aqui = _elementos(edificio)
    do_arquivo = {i for i in antes.assinaturas if i in aqui}
    for p in edificio.pavimentos:
        if p.id in vazios and all(v.id in do_arquivo for v in p.vigas):
            r.avisos.append(f"{p.nome} não tem mais vigas no arquivo; o pavimento fica no edifício.")
    mantidos, trocados, fora = [], [], 0
    novos = _elementos(novo)
    for i in sorted(r.continuam, key=lambda i: la._natural(aqui[i][1].nome) if i in aqui else ()):
        if i not in aqui:
            fora += 1
        elif i in r.vencidos:
            (mantidos if _mesmo_lugar(antes.assinaturas[i], pd.assinatura(novo, novos[i][1])) else trocados).append(aqui[i][1].nome)
    if mantidos:
        r.avisos.append(f"mudados no programa e iguais no arquivo, ficam como estão no programa: {_lista(mantidos)}.")
    if trocados:
        r.avisos.append(f"mudados no programa e também no arquivo, voltam a ser os do arquivo: {_lista(trocados)}.")
    if fora:
        r.avisos.append(f"{fora} peça(s) do arquivo apagada(s) no programa continuam de fora.")
    return r


def _lista(nomes, maximo: int = 8) -> str:
    return ", ".join(nomes[:maximo]) + (f" e mais {len(nomes) - maximo}" if len(nomes) > maximo else "")


def _elementos(edificio) -> dict[str, tuple[str, object]]:
    """{id: (pavimento da viga ou "", elemento)}"""
    return {**{p.id: ("", p) for p in edificio.pilares}, **{v.id: (p.id, v) for p in edificio.pavimentos for v in p.vigas}}


_NUMERO = re.compile(r"-?\d+(?:\.\d+)?")


def _mesmo_lugar(a: str, b: str) -> bool:
    """As duas assinaturas de `pecas_detalhadas` com até 2 mm de diferença: o edifício girado arredonda o último milímetro."""
    na, nb = _NUMERO.findall(a), _NUMERO.findall(b)
    return _NUMERO.sub("", a) == _NUMERO.sub("", b) and len(na) == len(nb) and all(abs(float(x) - float(y)) < 0.0021 for x, y in zip(na, nb))


def _livre(usados: set[str], letra: str) -> str:
    n = 1
    while f"{letra}{n}" in usados:
        n += 1
    usados.add(f"{letra}{n}")
    return f"{letra}{n}"


def _do_pilar(era, novo) -> dict:
    lances = {x.pavimento_id: x for x in era.lances}
    return {"x": novo.x, "y": novo.y, "angulo": novo.angulo, "insercao": novo.insercao, "nasce_pavimento_id": novo.nasce_pavimento_id,
            "morre_pavimento_id": novo.morre_pavimento_id,
            "lances": [replace(copy.deepcopy(lances[x.pavimento_id]), perfil=x.perfil, b=x.b, h=x.h) if x.pavimento_id in lances else x for x in novo.lances]}


def _da_viga(_era, novo) -> dict:
    return {"perfil": novo.perfil, "pontos": novo.pontos, "dfs": novo.dfs, "dfs_fim": novo.dfs_fim, "alinhamento": novo.alinhamento}


def _diferenca(r: Revisao, criterios):
    from estructo.aplicacoes import numerar_pecas as np_
    from estructo.modelo import comandos as cm
    e = r.edificio
    antes_de_tudo = _numerar_antes(e, criterios)
    copia, aqui, novos = _copia_leve(e), _elementos(e), _elementos(r.lida)
    saem = [i for i in r.antes.assinaturas if i in aqui and i not in r.continuam]
    if saem:
        cm.aplicar(copia, cm.apagar(copia, saem, propagar=True))
    usados = {"": {p.nome for p in copia.pilares}, **{p.id: {v.nome for v in p.vigas} for p in copia.pavimentos}}
    refeitos = []
    for i, (pav, novo) in novos.items():
        if i not in r.continuam:
            novo = copy.deepcopy(novo)
            novo.nome = _livre(usados[pav], "V" if pav else "P")
            cm.aplicar(copia, cm.criar(copia, novo, pav))
            refeitos.append(i)
            continue
        if i not in aqui:                                # apagado no programa
            continue
        era_pav, era = aqui[i]
        if i in r.vencidos and _mesmo_lugar(r.antes.assinaturas[i], pd.assinatura(r.lida, novo)):
            continue
        if i not in r.vencidos and _mesmo_lugar(pd.assinatura(e, era), pd.assinatura(r.lida, novo)):
            continue
        campos = _da_viga(era, novo) if pav else _do_pilar(era, novo)
        perfis = {x.perfil for x in novo.lances} - {x.perfil for x in era.lances} if not pav else novo.perfil != era.perfil
        if era.grupo_perfil and perfis:                  # a troca é só desta peça: ela sai do grupo e as outras não mudam
            campos["grupo_perfil"] = ""
        cm.aplicar(copia, cm.alterar(copia, i, **campos))
        if era_pav != pav:
            de, para = (next(p for p in copia.pavimentos if p.id == x) for x in (era_pav, pav))
            viga = next(v for v in de.vigas if v.id == i)
            de.vigas.remove(viga)
            if viga.nome in usados[pav]:
                viga.nome = _livre(usados[pav], "V")
            para.vigas.append(viga)
        refeitos.append(i)
    dif = cm.diferenca_entre(e, copia, f"Atualizar {e.nome} pelo IFC")
    agora = _elementos(copia)
    refeitos = set(refeitos)
    assinaturas = {i: r.antes.assinaturas[i] if i not in refeitos and (i in r.vencidos or i not in agora) else pd.assinatura(copia, agora[i][1]) for i in novos}
    d = replace(r.depois, assinaturas=assinaturas)
    velhos = [x for m in r.mudancas if m.o_que == MUDOU for x in np_._marcar(e, mf.CHAPA if m.peca == pd.CHAPA else mf.PECA, m.marca)]
    velhos = list({x.id: x for x in velhos}.values())
    return replace(dif, criados=(*dif.criados, *antes_de_tudo),
                   alterados=(*dif.alterados, cm.Entrada(d.id, "DetalhamentoMetalico", "", antes=copy.copy(r.antes), depois=d), *velhos))


def _numerar_antes(edificio, criterios) -> tuple:
    """A obra que já tem desenhos e não foi numerada: os nomes que estão neles (DET. 03, BASE 01) se guardam antes de a geometria mudar."""
    from estructo.aplicacoes import numerar_pecas as np_
    from estructo.aplicacoes.metalica_folha import TIPO
    from estructo.modelo import comandos as cm
    if mf.da(edificio) is not None or not any(d.tipo == TIPO for d in edificio.documentos):
        return ()
    try:
        return np_.numerar(edificio, criterios).criados
    except cm.ComandoRecusado:
        return ()
