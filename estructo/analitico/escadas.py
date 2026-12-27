"""K.9b2 (D-114, D-115): a escada como carga nos apoios, até o K.3d. Sem Qt e sem solver.

O lance não entra no modelo de barras. Ele é lido como viga biapoiada em projeção horizontal, com carga uniforme (peso
próprio e cargas lançadas, do somatório, K.9b1): metade do total de cada caso vai a cada ponta. Cada ponta é uma linha
na largura do lance (perpendicular à linha de subida), na cota da ponta (pé: cota − desnível do pé; topo: cota −
desnível do topo). A linha vai à grelha cuja cota é a da ponta (planta ou nível auxiliar de qualquer planta e
ocorrência do edifício), onde a carga se reparte pelas barras perto dela como a carga linear na laje (K.4d, D-111):
sobre uma viga, às barras da viga; senão, às da laje. Ponta sem grelha na cota: aviso, a metade fica fora.
K.9b5 (D-116): na espinha de peixe e no balanço a linha da ponta é a largura da viga inclinada (a viga apoia nas pontas);
no balanço a carga fica excêntrica da viga e a torção dela chega à ponta como momento (metade × braço), com aviso.
S.8a (K.10d2): o balanço com pilar no Início e no Fim (`escadas.viga_inclinada`) sai daqui: a viga inclinada é barra do
pórtico entre os pilares (`portico.escadas_em_balanco`), com as cargas e a torção dela (`cargas`).
BOT.4 (D-1428, OBRA-7): o patamar do nível auxiliar sem viga, pilar nem outra laje desse nível (no TQS, «PATAMAR» com
todos os bordos LIV, sustentado só pelos lances que chegam nele) não tem apoio na grelha do nível; sozinho ele parava a
grelha em K3-SEM-APOIO. Lido como no cálculo manual da escada em U/L com patamar intermediário sem apoio (escada
armada longitudinalmente, viga quebrada lance–patamar–lance apoiada nas pontas de fora; Guerrin, «Tratado de concreto
armado», escadas): o patamar sai da grelha do nível (`patamares_soltos`) e o lance que chega nele leva às pontas de
fora o lance inteiro e uma parte igual do patamar por lance que chega (`PontaEscada.fator`, `PontaEscada.patamares`).
K.9d4 (D-2801): as escadas em L, em U e helicoidal não são vigas biapoiadas. As pontas delas (pé, topo e, com apoio nele,
o patamar) levam as reações da análise em cascas (`PontaEscada.especial`, `escadas_especiais.no_modelo`): a vertical e os
momentos de eixo horizontal na grelha da cota; o empuxo e o momento de eixo vertical direto no pórtico (`cargas`).
Com dois lances iguais é a reação da viga quebrada (metade do total em cada ponta de fora); hipótese, D-1428.
VI.10e11 (D-3006): o patamar solto com dois lances que formam um L ou um U (`escadas_especiais.com_patamar`), também de plantas diferentes, sai
da divisão da D-1428: as pontas de fora levam as reações da análise em cascas dos três juntos, com o empuxo, como na K.9d4.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.geometria import poligonos as pg
from estructo.modelo import desnivel_do_nivel
from estructo.modelo import escadas as esc
from estructo.modelo import pavimento_tipo as pt

TOL_COTA = 1e-3           # m: a ponta está na cota da grelha
TOL_PATAMAR = 0.02        # m: a ponta do lance, a viga, o pilar ou a outra laje encostam no contorno do patamar
TOL_PATAMAR_Z = 0.05      # m: a ponta do lance chega na cota do patamar (como TOL_APOIO_ESCADA_Z da importação;
                          # OBRA-7: PAX 1,37 × DFS 137,6 no 03-TOPO-FUND2, PAX 1,71 × DFS 173,5 no 05-GARAGEM)


@dataclass(frozen=True)
class PontaEscada:
    escada_id: str
    nome: str
    revisao: int
    pavimento_id: str     # planta da escada
    ocorrencia: int       # ocorrência da planta da escada
    ponta: str            # "pé" ou "topo"
    pontos: tuple[tuple[float, float], tuple[float, float]]   # linha na largura do lance, m
    z: float              # cota da ponta, m
    grelha: tuple[str, int, int] | None    # (planta, ocorrência, nível) da grelha na cota da ponta
    braco_torcao: float = 0.0             # m (K.9b5, balanço): da viga ao meio da largura, + com a viga à esquerda
    direcao: tuple[float, float] = (1.0, 0.0)    # linha de subida, do pé ao topo
    # BOT.4 (D-1428): fração do total do lance nesta ponta (metade; 0 na ponta sobre o patamar solto e 1 na de fora)
    fator: float = 0.5
    patamares: tuple[tuple[str, float], ...] = ()   # (laje do patamar solto, fração do total dela) nesta ponta
    especial: bool = False                # K.9d4: a carga da ponta é a reação da análise em cascas, não uma fração
    rampa: bool = False                   # D-2912: a ponta de uma laje em rampa (`rampas.pes`); `escada_id` é o da laje
    conjunto: NoConjunto | None = None    # D-3006: a ponta de fora de dois lances e um patamar solto; `especial` também


@dataclass(frozen=True)
class NoConjunto:
    """D-3006: a escada que os dois lances e o patamar solto formam no motor em cascas e a ponta dela que este lance é."""
    escada: object                        # `escadas_especiais.analise.EscadaEspecial`, sem as cargas
    direita: bool
    sentido: tuple[float, float]          # da subida do primeiro lance, na planta
    ponta: str                            # "pe" ou "topo"
    ponto: tuple[float, float]            # m: o fim do eixo calculado nesta ponta, na planta
    pecas: tuple[tuple[str, str, str, int], ...]    # (trecho do motor, id do elemento, planta, ocorrência)
    nome: str


def _grelhas(edificio) -> list[tuple[float, str, int, int]]:
    """(cota, planta, ocorrência, nível) de todas as grelhas do edifício: a de cada ocorrência e a de cada nível
    auxiliar da planta."""
    pavs = {p.id: p for p in edificio.pavimentos}
    saida = []
    for inst in edificio.instancias():
        pav = pavs[inst.pavimento_id]
        niveis = [0] + [n.numero for n in pav.niveis_auxiliares if isinstance(n.numero, int) and n.numero > 0]
        saida += [(inst.cota - desnivel_do_nivel(pav, n), pav.id, inst.indice, n) for n in niveis]
    return saida


def _grelha_na_cota(grelhas, z: float) -> tuple[str, int, int] | None:
    return min(((abs(zg - z), (p, k, n)) for zg, p, k, n in grelhas if abs(zg - z) <= TOL_COTA), default=(None, None))[1]


def _pontas_da_que_gira(escada, r, pavimento_id: str, inst, grelhas) -> list[PontaEscada]:
    """K.9d4: o pé, o topo e, com apoio nele, o patamar; escada inválida não tem ponta (a validação acusa)."""
    from estructo.modelo import escadas_giro as eg
    try:
        if eg.problemas(r):
            return []
        linhas = eg.pontas(r)
        pe, direcao = inst.cota - float(r.desnivel_inicio), tuple(esc.direcao(r))
    except (TypeError, ValueError, ZeroDivisionError, IndexError):
        return []
    return [PontaEscada(escada.id, r.nome, escada.revisao, pavimento_id, inst.indice, nome, linha, pe + dz,
                        _grelha_na_cota(grelhas, pe + dz), 0.0, direcao, especial=True)
            for nome, (linha, dz) in linhas.items() if nome != "patamar" or eg.apoio_no_patamar(r)]


def pontas(edificio, pelos_patamares: bool = True) -> list[PontaEscada]:
    """As duas pontas de cada escada de cada ocorrência, com a grelha da cota de cada uma (ou None). BOT.4 (D-1428): a
    ponta sobre um patamar solto (`patamares_soltos`) fica com fator 0 e a de fora do mesmo lance com 1 e a parte do
    patamar."""
    grelhas = _grelhas(edificio)
    saida = []
    for pav in edificio.pavimentos:
        for escada in getattr(pav, "escadas", ()):
            for inst in edificio.instancias_de(pav.id):
                r = pt.ler(escada, pav.id, inst.indice)
                if esc.viga_inclinada(edificio, escada, pav.id, inst.indice) is not None:
                    continue                 # S.8a: o balanço com pilares nas pontas é barra do pórtico, não ponta
                if esc.muda_de_direcao(r):
                    saida += _pontas_da_que_gira(escada, r, pav.id, inst, grelhas)
                    continue
                try:
                    q = esc.contorno(r)
                except (TypeError, ValueError, ZeroDivisionError, IndexError):
                    continue
                faixa = esc.faixa_da_viga(r)         # K.9b5: espinha e balanço apoiam pela viga inclinada
                if faixa is not None:
                    (x0, y0), (x1, y1) = r.pontos
                    ux, uy = esc.direcao(r)
                    def na_faixa(px, py):
                        return tuple((px - uy * t, py + ux * t) for t in faixa)
                    linhas = (na_faixa(x0, y0), na_faixa(x1, y1))
                else:
                    linhas = ((q[0], q[3]), (q[1], q[2]))
                for nome, linha, desnivel in (("pé", linhas[0], r.desnivel_inicio),
                                              ("topo", linhas[1], r.desnivel_fim)):
                    z = inst.cota - float(desnivel)
                    alvo = _grelha_na_cota(grelhas, z)
                    braco = sum(faixa) / 2 if faixa is not None and esc.tipo(r) == "Balanço" else 0.0
                    saida.append(PontaEscada(escada.id, r.nome, escada.revisao, pav.id, inst.indice, nome,
                                             (tuple(linha[0]), tuple(linha[1])), z, alvo, braco,
                                             tuple(esc.direcao(r))))
    if not pelos_patamares or not saida:
        return saida
    return _pelos_patamares(edificio, saida)


def patamares_por_planta(edificio, todas: bool = True, pontas_: list | None = None) -> tuple[list[PontaEscada], dict]:
    """(pontas dos lances, {(planta, ocorrência): {laje do patamar solto: (contorno, cota)}}), das plantas com escada; sem `todas`, só a
    primeira ocorrência de cada uma."""
    pontas_ = pontas(edificio, pelos_patamares=False) if pontas_ is None else pontas_
    pavs, saida = {p.id: p for p in edificio.pavimentos}, {}
    for chave in dict.fromkeys((p.pavimento_id, p.ocorrencia) for p in pontas_ if not p.especial):
        if not todas and chave[1] != 1:
            continue
        soltos, pav = patamares_soltos(edificio, *chave), pavs[chave[0]]
        inst = next(x for x in edificio.instancias_de(pav.id) if x.indice == chave[1])
        saida[chave] = {lj.id: ([tuple(map(float, q)) for q in pt.ler(lj, *chave).contorno], inst.cota - desnivel_do_nivel(pav, soltos[lj.id]))
                        for lj in pav.lajes if lj.id in soltos}
    return pontas_, saida


def _pelos_patamares(edificio, saida: list[PontaEscada]) -> list[PontaEscada]:
    """D-3006: os dois lances e o patamar solto que formam uma escada em L ou em U levam às pontas de fora as reações da análise dela. Nos
    outros vale a BOT.4 (D-1428): o lance que chega num patamar solto leva tudo à ponta de fora, com uma parte igual do patamar
    por lance que chega nele. Lance com as duas pontas em patamar solto fica como está (metade em cada)."""
    from dataclasses import replace
    _p, contornos = patamares_por_planta(edificio, pontas_=saida)
    saida = _dos_conjuntos(edificio, saida, contornos)
    sobre: dict[int, str] = {}                  # índice da ponta -> laje do patamar solto em que ela chega
    for i, p in enumerate(saida):
        if p.especial or p.fator == 0.0:
            continue
        for laje_id, (poli, z) in sorted(contornos[(p.pavimento_id, p.ocorrencia)].items()):
            if abs(p.z - z) <= TOL_PATAMAR_Z and _dist_poligono(poli, list(p.pontos)) <= TOL_PATAMAR:
                sobre[i] = laje_id
                break
    if not sobre:
        return saida
    outra = {}
    for i, p in enumerate(saida):
        for j, q in enumerate(saida):
            if j != i and q.escada_id == p.escada_id and q.ocorrencia == p.ocorrencia and q.pavimento_id == p.pavimento_id:
                outra[i] = j
    validos = {i: laje for i, laje in sobre.items() if outra.get(i) is not None and outra[i] not in sobre}
    chegam: dict[tuple[str, int], int] = {}
    for i, laje in validos.items():
        chegam[(laje, saida[i].ocorrencia)] = chegam.get((laje, saida[i].ocorrencia), 0) + 1
    novo = list(saida)
    for i, laje in validos.items():
        j = outra[i]
        novo[i] = replace(novo[i], fator=0.0)
        frac = 1.0 / chegam[(laje, saida[i].ocorrencia)]
        novo[j] = replace(novo[j], fator=1.0, patamares=novo[j].patamares + ((laje, frac),))
    return novo


def _dos_conjuntos(edificio, saida: list[PontaEscada], contornos: dict) -> list[PontaEscada]:
    """D-3006: as pontas dos conjuntos de `escadas_especiais.com_patamar`: a do patamar sem carga e a de fora com a análise do conjunto."""
    if not any(contornos.values()):
        return saida
    from dataclasses import replace

    from estructo.escadas_especiais import analise as an
    from estructo.escadas_especiais import com_patamar as cp
    onde = {(p.escada_id, p.ocorrencia, p.ponta): i for i, p in enumerate(saida)}
    novo = list(saida)
    for c in cp.conjuntos(edificio, todas=True, lidos=(saida, contornos))[0]:
        e = replace(c.com_os_apoios(), revestimento=0.0, acidental=1.0)
        try:
            an.validar(e)
        except an.ErroEscada:
            continue                             # fica na divisão da D-1428
        (a, b), (pa, pb), (ka, kb) = c.ids, c.pavimentos, c.ocorrencias
        pecas = (("Lance 1", a, pa.id, ka), ("Patamar", c.laje.id, c.pavimento.id, c.ocorrencia), ("Lance 2", b, pb.id, kb))
        for i, k, de_fora, ponta, ponto in ((a, ka, "pé", "pe", c.pe), (b, kb, "topo", "topo", c.chegada)):
            fora, dentro = onde[(i, k, de_fora)], onde[(i, k, "topo" if de_fora == "pé" else "pé")]
            novo[dentro] = replace(novo[dentro], fator=0.0)
            novo[fora] = replace(novo[fora], especial=True, conjunto=NoConjunto(e, c.direita, c.sentido, ponta, ponto, pecas, c.nome))
    return novo


def _dist_segmentos(a, b, c, d) -> float:
    """Distância entre os segmentos ab e cd (zero quando se cruzam)."""
    def lado(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    d1, d2, d3, d4 = lado(a, b, c), lado(a, b, d), lado(c, d, a), lado(c, d, b)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and 0.0 not in (d1, d2, d3, d4):
        return 0.0
    return min(pg.distancia_ponto_segmento(a, c, d), pg.distancia_ponto_segmento(b, c, d),
               pg.distancia_ponto_segmento(c, a, b), pg.distancia_ponto_segmento(d, a, b))


def _lados(poli):
    return list(zip(poli, poli[1:] + poli[:1]))


def _dist_poligono(poli, pontos) -> float:
    """Distância da polilinha `pontos` (ou ponto) ao polígono `poli`; zero se algum ponto está dentro ou na borda."""
    if any(pg.ponto_no_poligono(p, poli) != pg.FORA for p in pontos):
        return 0.0
    trechos = list(zip(pontos, pontos[1:])) or [(pontos[0], pontos[0])]
    return min(_dist_segmentos(a, b, c, d) for a, b in trechos for c, d in _lados(poli))


def _encostam(p1, p2) -> bool:
    """Dois contornos de laje com um lado em comum (dois vértices de um na borda do outro, ou mais)."""
    n = sum(1 for q in p1 if min(pg.distancia_ponto_segmento(q, a, b) for a, b in _lados(p2)) <= TOL_PATAMAR)
    n += sum(1 for q in p2 if min(pg.distancia_ponto_segmento(q, a, b) for a, b in _lados(p1)) <= TOL_PATAMAR)
    return n >= 2


def patamares_soltos(edificio, pavimento_id: str, ocorrencia: int = 1, lances: int = 1) -> dict[str, int]:
    """BOT.4 (D-1428): {laje: nível} das lajes de nível auxiliar da ocorrência que nenhuma viga desse nível, nenhum
    pilar na cota dele e nenhuma outra laje desse nível (com apoio) toca, e onde chega a ponta de uma escada da planta
    na cota do nível. Grupo de lajes encostadas do mesmo nível conta junto: basta um apoio no grupo.
    `lances`: quantas escadas diferentes têm de chegar ao grupo (duas para ele ficar em pé, C-03)."""
    from estructo.geometria import solidos
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    if not getattr(pav, "escadas", None) or not getattr(pav, "niveis_auxiliares", None):
        return {}
    inst = next((i for i in edificio.instancias_de(pav.id) if i.indice == ocorrencia), None)
    if inst is None:
        return {}
    lajes: dict[int, list] = {}
    for laje in pav.lajes:
        r = pt.ler(laje, pav.id, ocorrencia)
        n = getattr(r, "nivel_auxiliar", 0)
        if isinstance(n, int) and n > 0 and len(r.contorno) >= 3:
            lajes.setdefault(n, []).append((laje.id, [tuple(map(float, q)) for q in r.contorno]))
    if not lajes:
        return {}
    pontas_da_planta = [p for p in pontas(edificio, pelos_patamares=False)
                        if p.pavimento_id == pav.id and p.ocorrencia == ocorrencia and not p.especial]
    saida: dict[str, int] = {}
    pilares = None
    for n, do_nivel in sorted(lajes.items()):
        z = inst.cota - desnivel_do_nivel(pav, n)
        # pela cota, não pela grelha da ponta: níveis com o mesmo desnível (PAX 1 a 3 do 03-TOPO-FUND2) e a ponta
        # a até 5 cm do nível ficariam de fora
        chegam = [p for p in pontas_da_planta if abs(p.z - z) <= TOL_PATAMAR_Z]
        if not chegam:
            continue
        vigas = []
        for v in pav.vigas:
            rv = pt.ler(v, pav.id, ocorrencia)
            if getattr(rv, "nivel_auxiliar", 0) == n and len(rv.pontos) >= 2:
                vigas.append(([tuple(map(float, q)) for q in rv.pontos], float(rv.b) / 2))
        # grupos de lajes encostadas
        pai = list(range(len(do_nivel)))

        def raiz(i, pai=pai):
            while pai[i] != i:
                pai[i] = pai[pai[i]]
                i = pai[i]
            return i
        for i in range(len(do_nivel)):
            for j in range(i + 1, len(do_nivel)):
                if _encostam(do_nivel[i][1], do_nivel[j][1]):
                    pai[raiz(i)] = raiz(j)
        grupos: dict[int, list] = {}
        for i, item in enumerate(do_nivel):
            grupos.setdefault(raiz(i), []).append(item)
        for grupo in grupos.values():
            if any(_dist_poligono(poli, eixo) <= meia + TOL_PATAMAR for _l, poli in grupo for eixo, meia in vigas):
                continue
            if len({p.escada_id for _l, poli in grupo for p in chegam if _dist_poligono(poli, list(p.pontos)) <= TOL_PATAMAR}) < lances:
                continue
            if pilares is None:
                pilares = []
                for pilar in edificio.pilares:
                    try:
                        prismas = solidos.solidos_do_pilar(edificio, pilar)
                    except (TypeError, ValueError, ZeroDivisionError, IndexError, AttributeError, StopIteration):
                        continue
                    pilares += [(pr.z0, pr.z1, [tuple(map(float, q)) for q in pr.contorno]) for pr in prismas]
            if any(z0 - TOL_PATAMAR <= z <= z1 + TOL_PATAMAR and _dist_poligono(poli, cont) <= TOL_PATAMAR
                   for _l, poli in grupo for z0, z1, cont in pilares if len(cont) >= 3):
                continue
            # só a laje onde chega um lance sai (a do grupo sem lance fica na grelha e o K3-SEM-APOIO aparece)
            for laje_id, poli in grupo:
                if any(_dist_poligono(poli, list(p.pontos)) <= TOL_PATAMAR for p in chegam):
                    saida[laje_id] = n
    return saida
