"""P.12e1c2 (D-2833): os consolos do edifício pré-moldado dimensionados com a reação da viga e desenhados. Sem Qt.

A carga é a da peça no ponto de apoio, na barra rígida da grelha e nos diagramas de cálculo (PRE.6b, D-2838): a maior reação de cálculo entre as combinações do
ELU, dividida por γf para voltar à característica que o motor da calculadora (`concreto.consolo`) pede. A ligação pode
engastar parte das cargas, e a peça montada começa articulada. Por isso vale a maior das duas reações: a da análise e a da
mesma peça articulada nas pontas. Sem barra rígida, a reação sai dos diagramas da viga. Unidades: kN, m; fck em MPa.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.concreto import consolo as cc
from estructo.concreto import pino_consolo as pn
from estructo.desenho.barra import pino_minimo
from estructo.geometria import poligonos as pg
from estructo.modelo import apoios_pre_moldados as ap
from estructo.modelo import consolos as cs
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo.pre_moldado import fck_do_pilar
from estructo.vigas.esforcos import ELU

TIPO, PASTA = "armadura_consolo", "pre_moldados"
EPS = 1e-6
DESCE_MAX = 6                               # cm, o quanto o tirante desce para passar sob o do consolo da face vizinha (D-3627)
LIVRE = 0.001                               # m, entre as nervuras dos dois tirantes que se cruzam
NERVURAS = 1.15                             # do diâmetro nominal ao de fora das nervuras
NO_APOIO = 0.05                             # m, do centro do apoio ao nó dele na grelha


@dataclass
class ConsoloCalculado:
    pavimento_id: str
    consolo: object                             # `modelo.consolos.Consolo`
    dados: cc.DadosConsolo | None = None
    resultado: cc.ResultadoConsolo | None = None
    reacao: float = 0.0                         # kN, de cálculo (ELU), das vigas que assentam nele
    vigas: tuple[str, ...] = ()
    motivo: str = ""                            # por que não dimensiona, com a carga conhecida
    aviso: str = ""                             # por que não foi calculado
    par: ConsoloCalculado | None = field(default=None, repr=False)       # o igual na face oposta, com o tirante e a costura passantes (D-3702)


def _fora_da_face(curva, face: float, sentido: float) -> list[tuple[float, float]]:
    """(s, valor) das estações do lado `sentido` da face, da mais perto do pilar para a mais longe. A estação repetida (carga
    concentrada) fica com os dois valores, primeiro o do lado do pilar."""
    pares = [(s, x) for s, x in zip(curva.s, curva.valores) if sentido * (s - face) > 1e-4]
    return pares if sentido > 0 else pares[::-1]


def _no_eixo(v, m, apoio, sentido: float, c: float) -> tuple[float, float]:
    """(V, M) da combinação no eixo `c` do apoio, vindos do vão do lado `sentido` (−1 antes, +1 depois). No eixo o diagrama
    salta, e o salto se espalha por estações dentro do pilar: a leitura é a da estação mais perto fora da face, do lado do
    pilar, prolongada até o eixo com a carga por metro do trecho (V reto, M pela área do cortante)."""
    face = apoio.s1 if sentido > 0 else apoio.s0
    fora = _fora_da_face(v, face, sentido)
    if not fora:
        x = c + sentido * EPS * 10
        return v.valor(x), m.valor(x) if m is not None else 0.0
    inclinacoes = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(fora, fora[1:]) if abs(b[0] - a[0]) > 1e-6][:3]
    q = sorted(inclinacoes)[len(inclinacoes) // 2] if inclinacoes else 0.0   # a do meio: um salto espalhado não conta
    x, vx = fora[0]
    vc = vx - q * (x - c)
    momentos = _fora_da_face(m, face, sentido) if m is not None else []
    return vc, (momentos[0][1] if momentos else 0.0) - (vx + vc) / 2.0 * (x - c)


def reacao_da_peca(diagramas, apoio, lado: str) -> float:
    """kN, a maior reação de cálculo (para cima) da peça que chega («antes») ou sai («depois») do apoio: a do diagrama e a
    da peça articulada nas duas pontas. Entre dois apoios, V = V_articulada + ΔM/L (equilíbrio do vão)."""
    apoios = sorted(diagramas.apoios, key=lambda a: a.centro)
    k = next(i for i, a in enumerate(apoios) if a.nome == apoio.nome and abs(a.centro - apoio.centro) <= 1e-3)
    outro = k - 1 if lado == "antes" else k + 1
    sinal = -1.0 if lado == "antes" else 1.0
    c = min(max(apoio.centro, 0.0), diagramas.comprimento)
    momentos = {m.combinacao: m for m in diagramas.grandezas["M"].curvas}
    maior = 0.0
    for v in diagramas.grandezas["V"].curvas:
        if v.tipo != "ELU":
            continue
        m = momentos.get(v.combinacao)
        vc, mc = _no_eixo(v, m, apoio, sinal, c)
        r = sinal * vc
        maior = max(maior, r)
        if m is not None and 0 <= outro < len(apoios):
            o = min(max(apoios[outro].centro, 0.0), diagramas.comprimento)
            vao = abs(o - c)
            if vao > 1e-3:
                maior = max(maior, r - (_no_eixo(v, m, apoios[outro], -sinal, o)[1] - mc) / vao)
    return maior


def reacao_na_barra_rigida(proc, viga_id: str, diagramas, s_apoio: float, lado: str, da_laje: dict | None = None) -> float | None:
    """kN, a maior reação de cálculo (para cima) que a peça leva ao consolo do apoio em `s_apoio`, no `lado` («antes» ou «depois»)
    dele. Vale a maior entre a da barra rígida da grelha e a dos diagramas de cálculo da viga no ponto de apoio, que vêm do pórtico
    e trazem o vento e as outras ações horizontais; e, nas duas, a da peça articulada, com V = V_articulada + ΔM/L entre os dois
    pontos de apoio. `da_laje`: {combinação: kN} a somar, da laje junto do pilar que esta peça não leva (`laje_direto_no_pilar`).
    None sem barra rígida nesse apoio."""
    da_laje = da_laje or {}
    from estructo.analitico import combinacoes as can
    from estructo.vigas import leitura as lt
    from estructo.vigas.diagramas import Curva
    snap = proc.snapshot
    bracos = lt.bracos_da_peca(snap, lt.barras_da_viga(snap, viga_id), viga_id, proc.vigas[viga_id].entrada.eixo)
    s_apoio = min(max(s_apoio, 0.0), diagramas.comprimento)            # a viga lançada a partir da face do pilar
    ponta = "fim" if lado == "antes" else "inicio"
    k = min((i for i, x in enumerate(bracos) if x[2] == ponta and abs(x[0] - s_apoio) <= NO_APOIO),
            key=lambda i: abs(bracos[i][0] - s_apoio), default=None)
    if k is None:
        return None
    aqui, sentido = bracos[k], -1.0 if lado == "antes" else 1.0
    # a outra ponta da peça: no apoio seguinte da viga, pela barra rígida ou, sem ela, no eixo dele
    vizinhos = [a for a in diagramas.apoios if sentido * (a.centro - s_apoio) > 1e-3 and not a.s0 <= s_apoio <= a.s1]
    vizinho = min(vizinhos, key=lambda a: abs(a.centro - s_apoio), default=None)
    s_vizinho = min(max(vizinho.centro, 0.0), diagramas.comprimento) if vizinho is not None else 0.0
    la = next((x for x in bracos if vizinho is not None and x[2] != ponta and abs(x[0] - s_vizinho) <= NO_APOIO), None)
    # a viga que vai até o pilar depois da solidarização (PRE.6j) tem o vão de eixo a eixo
    vao = 0.0 if vizinho is None else abs((la[0 if la[4].trecho else 1] if la is not None else vizinho.centro) - aqui[0 if aqui[4].trecho else 1])
    eixos = next(iter(proc.resultados.values())).eixos

    def no_ponto_de_apoio(braco, combinacao) -> tuple[float, float]:
        """(V, M) da viga no ponto de apoio: positivo o M que traciona embaixo (`vigas.leitura`). Na que vai até o pilar (PRE.6j), o do
        peso próprio no consolo mais o dos outros casos no eixo do pilar, todo ele levado ao consolo."""
        rigida, sai = braco[3], braco[2] == "inicio"
        v, m = _na_ponta(rigida, "dir" if sai else "esq", sai, combinacao)
        if braco[4].trecho:
            no_pilar = rigida.no_i if sai else rigida.no_j
            for x in snap.barras:
                if x.id in braco[4].trecho and no_pilar in (x.no_i, x.no_j):         # sem a carga lançada no próprio pilar
                    v, m = (a + b for a, b in zip((v, m), _na_ponta(x, "dir" if sai else "esq", not sai, combinacao)))
        return v, m

    def _na_ponta(b, lado_da_carga: str, no_fim: bool, combinacao) -> tuple[float, float]:
        i, j = snap.no(b.no_i), snap.no(b.no_j)
        comprimento = math.dist((i.x, i.y, i.z), (j.x, j.y, j.z))
        est = can.Estacao(b.id, comprimento if no_fim else 0.0, lado_da_carga)
        n, vy, vz, t, my, mz = can.esforcos_combinados(snap, proc.resultados, combinacao, est)
        e1 = eixos[b.id][0]
        return -lt._global((n, vy, vz), eixos[b.id])[2], _escalar(lt._global((t, my, mz), eixos[b.id]), (e1[1], -e1[0]))

    def maior_das_duas(v: float, m: float, m_la: float) -> float:
        r = sentido * v
        return max(r, r - (m_la - m) / vao) if vao > 1e-3 else r

    def momento_la(v, m) -> float:
        """O momento na outra ponta, no diagrama."""
        if vizinho is None:
            return 0.0
        return _no_eixo_da_ponta(v, m, *la[:3])[1] if la is not None else _no_eixo(v, m, vizinho, -sentido, vizinho.centro)[1]

    combinacoes = [c for c in proc.combinacoes if lt.TIPO_DA_FINALIDADE.get(c.finalidade) == ELU]
    na_grelha = {}
    if vizinho is not None and la is None and combinacoes:
        eixo = proc.vigas[viga_id].entrada.eixo
        for x in lt.esforco_do_solver(snap, proc.resultados, combinacoes, viga_id, eixo=eixo).diagramas:
            na_grelha[x.nome] = momento_la(Curva(x.nome, x.tipo, x.x, x.v), Curva(x.nome, x.tipo, x.x, x.m))
    reacoes = [maior_das_duas(*no_ponto_de_apoio(aqui, c), no_ponto_de_apoio(la, c)[1] if la is not None else na_grelha.get(c.nome, 0.0))
               + da_laje.get(c.nome, 0.0) for c in combinacoes]
    # D-4225: as combinações do pórtico não são as da grelha (com vento, o mesmo número é outra combinação): vale a maior parcela da laje
    maior_da_laje = max(da_laje.values(), default=0.0)
    momentos = {m.combinacao: m for m in diagramas.grandezas["M"].curvas}
    for v in diagramas.grandezas["V"].curvas:
        if v.tipo == ELU and (m := momentos.get(v.combinacao)) is not None:
            reacoes.append(maior_das_duas(*_no_eixo_da_ponta(v, m, *aqui[:3]), momento_la(v, m)) + maior_da_laje)
    return max(reacoes, default=0.0)


def laje_direto_no_pilar(proc, pilar_id: str, eixo, apoio, lado: str, dos_dois_lados: bool) -> dict[str, float]:
    """{combinação do ELU: kN} da laje junto do pilar que a peça do `lado` não leva na grelha e que, a favor da segurança, vai também ao
    consolo dela (D-2837): a que chega ao nó do pilar e a que chega à ponta da peça do outro lado dele, na largura do pilar. A linha
    da malha ali é uma só, e a faixa dela pode ser dos dois vãos. Com a mesma viga dos dois lados, a barra que chega ao nó do pilar
    vindo de fora da largura dele fica só com o consolo do lado dela. A carga lançada no próprio pilar não é da laje. Só soma: a laje
    que levanta não alivia o consolo."""
    from estructo.analitico.cargas import PAPEL_NO_PILAR
    from estructo.analitico.portico import _ponto_em
    from estructo.analitico.transferencia import _Corpos
    from estructo.puncao.do_modelo import nos_do_pilar
    from estructo.vigas import leitura as lt
    from estructo.vigas.entrada import posicao_no_eixo
    snap, corpos = proc.snapshot, _Corpos(proc.snapshot)
    nos = {m for n in nos_do_pilar(snap, pilar_id) for m in corpos.do_no(n)}
    sentido, face_oposta = (-1.0, apoio.s1) if lado == "antes" else (1.0, apoio.s0)
    centro = _ponto_em(eixo, apoio.centro)
    angulo = posicao_no_eixo(eixo, centro)[1]
    cos, sen = math.cos(angulo), math.sin(angulo)

    def local(no_id: str) -> tuple[float, float]:
        """(ao longo da viga, para o lado da peça; de través) a partir do centro do apoio."""
        n = snap.no(no_id)
        x, y = n.x - centro[0], n.y - centro[1]
        return sentido * (x * cos + y * sen), y * cos - x * sen

    meia = max(apoio.s1 - apoio.centro, apoio.centro - apoio.s0)
    da_outra = set()
    for b in snap.barras:
        if b.tipo != "grelha_viga":
            continue
        (si, ti), (sj, tj) = local(b.no_i), local(b.no_j)
        if abs(ti - tj) <= abs(si - sj):                     # a peça no alinhamento desta, ou desalinhada dentro do pilar
            da_outra |= {no for no, s, t in ((b.no_i, si, ti), (b.no_j, sj, tj))
                         if no not in nos and -meia - 1e-3 <= s < -1e-3 and abs(t) <= meia}

    def do_lado(no_longe: str) -> bool:
        return not dos_dois_lados or local(no_longe)[0] >= sentido * (face_oposta - apoio.centro) - 1e-3

    pontas = [(b.id, k) for b in snap.barras if b.tipo == "grelha_laje"
              for k, no, longe in ((0, b.no_i, b.no_j), (6, b.no_j, b.no_i)) if no in da_outra or no in nos and do_lado(longe)]
    ids = {b for b, _k in pontas}
    no_pilar: dict[str, float] = {}
    for c in snap.cargas_concentradas:
        if c.barra_id in ids and c.origem and c.origem[0].papel == PAPEL_NO_PILAR:
            no_pilar[c.caso] = no_pilar.get(c.caso, 0.0) - c.forca[2]
    saida = {}
    for c in proc.combinacoes:
        if lt.TIPO_DA_FINALIDADE.get(c.finalidade) != ELU:
            continue
        total = 0.0
        for caso, f in c.parcelas:
            r = proc.resultados[caso]
            total += f * (sum(r.esforcos[b][k + i] * r.eixos[b][i][2] for b, k in pontas for i in range(3)) - no_pilar.get(caso, 0.0))
        saida[c.nome] = max(0.0, float(total))
    return saida


def _no_eixo_da_ponta(v, m, s_apoio: float, _s: float, ponta: str) -> tuple[float, float]:
    """(V, M) do diagrama no eixo do apoio, do lado da peça: `vigas.leitura` guarda ali o valor do ponto em que ela assenta. No
    apoio do meio há duas estações no eixo: a primeira é da peça que chega, a última da que sai."""
    perto = min(abs(s - s_apoio) for s in v.s)
    achadas = [i for i, s in enumerate(v.s) if abs(s - s_apoio) <= perto + EPS]
    i = achadas[0] if ponta == "fim" else achadas[-1]
    return v.valores[i], m.valores[i]


def _escalar(a, b) -> float:
    return a[0] * b[0] + a[1] * b[1]


def _profundidade(secao, lugar) -> float | None:
    """m, do pilar atrás da face, na direção do consolo: até a primeira face oposta."""
    u = (-lugar.direcao[0], -lugar.direcao[1])
    origem = (lugar.face[0] + 1e-4 * u[0], lugar.face[1] + 1e-4 * u[1])
    saidas = [t for a, b in zip(secao, (*secao[1:], secao[0])) if (t := cs._sair((a, b), origem, u)) is not None]
    return min(saidas) + 1e-4 if saidas else None


BORDA_DA_ALMOFADA = 0.025              # m, da almofada à borda do consolo, como na obra de referência (D-2976)


def _pino(edificio, pav, consolo, familia, folga: float, criterios, vigas) -> pn.DadosPino | None:
    """O pino da família, com a almofada como a obra de referência a corta e o menor fck das vigas que ele segura."""
    from estructo.modelo.pre_moldado import fck_final_da_peca
    achado = familia.do_pino(folga, float(consolo.rebaixo))
    if achado is None:
        return None
    phi, x, altura = achado
    lados = [max(v - 2 * BORDA_DA_ALMOFADA, 0.0) for v in (familia.comprimento, familia.b)]
    fcks = [f for v in pav.vigas if v.nome in vigas and (f := fck_final_da_peca(edificio, v, "Viga"))]
    return pn.DadosPino(round(phi * 1000.0, 3), x, altura, pc._criterio("pre_moldados_altura_aparelho", edificio, criterios),
                        (lados[0], lados[1]), min(fcks, default=0.0))


def _dados(projeto, edificio, pav, consolo, familia, fd: float, vigas=()) -> cc.DadosConsolo | str:
    """Os dados do motor, ou por que o consolo não é calculado."""
    from estructo.modelo.pre_moldado import cobrimento_da_peca, fck_final_da_peca
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    pilar = next((q for q in edificio.pilares if q.id == consolo.hospedeiro_id), None)
    if pilar is None:
        return "na viga, falta a armadura de suspensão; dimensione à parte"
    onde = cs.lugar(edificio, pav, consolo)
    secao = cs.secao_do_pilar(edificio, pilar, pav.id)
    fundo = _profundidade(secao, onde) if onde is not None and secao else None
    if fundo is None:
        return "ele não encosta no pilar"
    criterios = projeto.criterios
    fck = fck_final_da_peca(edificio, pilar, "Pilar")
    moldado_no_local = fck is None
    if moldado_no_local:
        fck, cob = fck_do_pilar(edificio, pilar, pav), cobrimento_do_pilar(edificio, pilar)
    else:
        cob = float(pilar.cobrimento) if pilar.cobrimento is not None else cobrimento_da_peca(edificio, "pilar") / 1000.0
    folga = pc._criterio("pre_moldados_folga_viga", edificio, criterios)
    base = cc.DadosConsolo(
        consolo.nome, familia.b, familia.comprimento, familia.h_ponta, familia.h_misula, round((folga + familia.comprimento) / 2, 4),
        round(fundo, 4), cob, float(fck), fg=0.0, fq=0.0, hg=0.0, hq=0.0,
        hk_min=pc._criterio("pre_moldados_consolo_hk_min", edificio, criterios),
        gama_n=pc._criterio("pre_moldados_consolo_gama_n", edificio, criterios), almofada=None,
        pino=_pino(edificio, pav, consolo, familia, folga, criterios, vigas),
        cobrimento_no_estribo=not moldado_no_local and bool(pc._criterio("pre_moldados_consolo_cobrimento_no_estribo", edificio, criterios)))
    return replace(base, fg=fd / base.gama_f)


SEM_REACAO = (AttributeError, KeyError, ValueError, StopIteration)        # o que `leitor_de_reacoes` levanta quando a viga não chega ao apoio


def completar_grelhas(projeto, edificio, grelhas: dict, plantas) -> list[str]:
    """Processa e guarda em `grelhas` as das `plantas` que faltam; devolve os avisos."""
    from estructo.aplicacoes import vigas_do_modelo as vm
    faltam = {p.id for p in plantas if not getattr(grelhas.get(p.id), "vigas", None)}
    return vm._dimensionadas(projeto, edificio, grelhas, faltam)[1] if faltam else []


def leitor_de_reacoes(projeto, edificio, assentos):
    """A função (planta, grelha, id da viga, id do apoio, centro dele no eixo, lado) → kN, a reação de cálculo da peça que chega («antes») ou
    sai («depois») do apoio. Os diagramas de cada viga são montados uma vez."""
    from estructo.analitico.steel_deck_por_ocorrencia import com_as_outras
    from estructo.vigas import diagramas as dg
    pilares, montados = {q.id for q in edificio.pilares}, {}
    pontas_no_apoio = {(a.apoio_id, a.viga_id, a.lado) for a in assentos}
    com_a_laje = pc._criterio("pre_moldados_consolo_laje_no_pilar", edificio, projeto.criterios) >= 0.5

    def reacao(pav, proc, viga_id: str, apoio_id: str, s_centro: float, lado: str) -> float:
        chave, proc = (pav.id, viga_id), com_as_outras(projeto, edificio, proc)
        if chave not in montados:
            montados[chave] = dg.montar(proc, viga_id)
        d = montados[chave]
        nome = _nome_na_analise(edificio, pav, apoio_id)
        apoio = min((x for x in d.apoios if x.nome == nome), key=lambda x: abs(x.centro - s_centro))
        da_laje = None
        if com_a_laje and apoio_id in pilares:
            outro = "depois" if lado == "antes" else "antes"
            da_laje = laje_direto_no_pilar(proc, apoio_id, proc.vigas[viga_id].entrada.eixo, apoio, lado, (apoio_id, viga_id, outro) in pontas_no_apoio)
        na_barra = reacao_na_barra_rigida(proc, viga_id, d, s_centro, lado, da_laje)
        return reacao_da_peca(d, apoio, lado) if na_barra is None else na_barra
    return reacao


def calcular(projeto, edificio, grelhas=None, pavimentos=None) -> list[ConsoloCalculado]:
    """Cada consolo das plantas com a reação das vigas que assentam nele. `grelhas`: {id do pavimento: ProcessamentoGrelha}
    do global; a planta que falta é processada aqui e guardada nele."""
    plantas = [p for p in edificio.pavimentos if p.consolos and (pavimentos is None or p.id in pavimentos)]
    if not plantas:
        return []
    grelhas = {} if grelhas is None else grelhas
    falhas_da_grelha = completar_grelhas(projeto, edificio, grelhas, plantas)
    assentos = ap.assentos(edificio, projeto.criterios)
    reacao = leitor_de_reacoes(projeto, edificio, assentos)
    sobre: dict[str, dict[tuple[str, str], ap.Assento]] = {}
    for a in assentos:
        if a.consolo_id:
            sobre.setdefault(a.consolo_id, {})[(a.viga_id, a.lado)] = a
    familias = {f.id: f for f in edificio.familias_consolo}
    saida = []
    for pav in plantas:
        proc = grelhas.get(pav.id)
        for c in pav.consolos:
            item = ConsoloCalculado(pav.id, c)
            saida.append(item)
            dele = sobre.get(c.id, {})
            item.vigas = tuple(dict.fromkeys(a.viga for a in dele.values()))
            familia = familias.get(c.familia_id)
            if familia is None or not dele:
                item.aviso = "nenhuma viga pré-moldada assenta nele"
                continue
            if not getattr(proc, "vigas", None):
                item.aviso = "sem a reação da viga; " + (next((x for x in falhas_da_grelha if x.startswith(pav.nome)), "")
                                                        or "o pavimento não tem vigas processadas")
                continue
            for (viga_id, lado), a in dele.items():
                try:
                    item.reacao += reacao(pav, proc, viga_id, a.apoio_id, a.s_centro, lado)
                except SEM_REACAO as erro:
                    item.aviso = f"sem a reação da {a.viga} ({erro})"
            if item.aviso:
                continue
            if item.reacao <= 0.0:
                item.aviso = "a reação da viga é nula ou para cima"
                continue
            dados = _dados(projeto, edificio, pav, c, familia, item.reacao, item.vigas)
            if isinstance(dados, str):
                item.aviso = dados
                continue
            _dimensionar(item, dados)
    _juntar_opostos(edificio, saida)
    _cruzar(edificio, saida)
    _conferir_opostos(edificio, saida)
    return saida


def _dimensionar(item: ConsoloCalculado, dados: cc.DadosConsolo) -> None:
    item.dados, item.resultado, item.motivo = dados, None, ""
    try:
        item.resultado = cc.calcular(dados)
    except ValueError as erro:
        item.motivo = str(erro)
        return
    if dados.oposto:                                    # a armadura é a do mais carregado, mas cada pino segura a viga dele
        dele = cc.calcular(replace(dados, fg=item.reacao / dados.gama_f))
        item.resultado = replace(item.resultado, pino=dele.pino, avisos=(*(a for a in item.resultado.avisos if not a.startswith("Pino")),
                                                                         *(a for a in dele.avisos if a.startswith("Pino"))))
    item.motivo = "; ".join(f"{v.nome}: {cc.texto(v.solicitante, 2)} contra {cc.texto(v.limite, 2)} {v.unidade}"
                            for v in item.resultado.verificacoes if not v.ok)


@dataclass(frozen=True)
class TiranteNoPilar:
    """O tirante de um consolo dentro do pilar."""
    direcao: tuple[float, float]
    faixa: tuple[tuple[float, float], ...]      # em planta, da face do consolo à de trás do pilar
    eixo: float                                 # m, a altura
    phi: float                                  # mm

    def cruza(self, outro: "TiranteNoPilar") -> bool:
        """Os de faces opostas dividem a camada; os outros que se encontram em planta precisam de uma altura cada."""
        (ax, ay), (bx, by) = self.direcao, outro.direcao
        if abs(ax * by - ay * bx) < 0.02 or pg.area_comum(self.faixa, outro.faixa) <= 1e-6:
            return False
        return abs(self.eixo - outro.eixo) < NERVURAS * (self.phi + outro.phi) / 2000.0 + LIVRE - 1e-9


def _no_pilar(lugar, topo: float, r: cc.ResultadoConsolo) -> TiranteNoPilar:
    d = r.dados
    m = d.b / 2 - d.cobrimento
    return TiranteNoPilar(lugar.direcao, tuple(lugar.ponto(s, t) for s, t in ((0.0, -m), (0.0, m), (-d.pilar, m), (-d.pilar, -m))),
                          topo - d.h + r.d, r.phi)


NO_EIXO = 0.005                             # m, entre os eixos de dois consolos opostos que dividem o tirante


def _do_pino(d: cc.DadosConsolo) -> tuple | None:
    return (d.pino.phi, round(d.pino.x, 4), round(d.pino.altura, 4)) if d.pino else None


def _juntar_opostos(edificio, itens: list[ConsoloCalculado]) -> None:
    """D-3702: dois consolos de mesmas medidas, frente a frente no pilar e na mesma altura, têm o tirante e a costura de ponta a ponta, como na
    referência. Os dois ficam com a armadura do mais carregado; o que não dimensiona segue sozinho, com o motivo dele. O pilar moldado no local
    não entra."""
    from estructo.modelo.pre_moldado import fck_final_da_peca
    plantas = {p.id: p for p in edificio.pavimentos}
    pre_moldados = {q.id for q in edificio.pilares if fck_final_da_peca(edificio, q, "Pilar") is not None}
    for k, x in enumerate(itens):
        if x.par is not None or x.resultado is None or x.motivo or x.consolo.hospedeiro_id not in pre_moldados:
            continue
        ox = cs.lugar(edificio, plantas[x.pavimento_id], x.consolo)
        for y in itens[k + 1:]:
            if (y.pavimento_id, y.consolo.hospedeiro_id) != (x.pavimento_id, x.consolo.hospedeiro_id) or y.par is not None or y.resultado is None or y.motivo:
                continue
            a, b = x.dados, y.dados
            if any(abs(getattr(a, m) - getattr(b, m)) > 1e-4 for m in ("b", "comprimento", "h_ponta", "h_misula", "pilar")) or \
                    abs(float(x.consolo.rebaixo) - float(y.consolo.rebaixo)) > 1e-3 or _do_pino(a) != _do_pino(b):
                continue
            oy = cs.lugar(edificio, plantas[y.pavimento_id], y.consolo)
            (ux, uy), (vx, vy) = ox.direcao, oy.direcao
            (xx, xy), (yx, yy) = ox.ponto(0.0), oy.ponto(0.0)
            fora, entre = abs((yx - xx) * -uy + (yy - xy) * ux), (xx - yx) * ux + (xy - yy) * uy
            if ux * vx + uy * vy > -0.9998 or fora > NO_EIXO or abs(entre - a.pilar) > NO_EIXO:       # `entre`: as faces, que na seção vazada têm vão
                continue
            fg = max(a.fg, b.fg)
            for q in (x, y):
                _dimensionar(q, replace(q.dados, fg=fg, oposto=True))
            x.par, y.par = y, x
            break


def _cruzar(edificio, itens: list[ConsoloCalculado]) -> None:
    """D-3627: os tirantes de consolos em faces vizinhas se cruzam dentro do pilar. O do consolo mais alto e, na mesma altura, o do mais
    carregado fica no lugar; o outro desce de centímetro em centímetro até passar por baixo, e é dimensionado com a altura útil que sobra. Os
    dois opostos, de tirante passante, descem juntos."""
    plantas = {p.id: p for p in edificio.pavimentos}
    nos: dict[tuple[str, str], list[ConsoloCalculado]] = {}
    for x in itens:
        if x.resultado is not None:
            nos.setdefault((x.pavimento_id, x.consolo.hospedeiro_id), []).append(x)
    for (pav_id, _pilar), dele in nos.items():
        postos: list[TiranteNoPilar] = []
        vistos: set[int] = set()
        for x in sorted(dele, key=lambda x: (round(float(x.consolo.rebaixo), 2), -round(max(x.reacao, x.par.reacao if x.par else 0.0), 3))) if len(dele) > 1 else ():
            if id(x) in vistos:
                continue
            juntos = [(q, q.dados, cs.lugar(edificio, plantas[pav_id], q.consolo)) for q in ((x, x.par) if x.par else (x,))]
            vistos |= {id(q) for q, *_r in juntos}
            for cm in range(DESCE_MAX + 1):
                if cm:
                    for q, original, _onde in juntos:
                        _dimensionar(q, replace(original, desce=cm / 100.0))
                    if any(q.resultado is None for q, *_r in juntos):      # não dimensiona com a altura que sobra: o motivo já diz
                        break
                estes = [_no_pilar(onde, -float(q.consolo.rebaixo), q.resultado) for q, _o, onde in juntos]
                if not any(este.cruza(y) for este in estes for y in postos):
                    postos += estes
                    break
            else:
                for q, *_r in juntos:
                    q.motivo = f"o tirante não passa sob os dos consolos vizinhos, nem {DESCE_MAX} cm mais baixo"


def _cabem(largura: float, a, b, pino: float) -> bool:
    """As barras dos dois tirantes, (quantidade, φ em mm), cabem lado a lado na `largura` (m), com o pino (mm) no meio? Entre elas, só a folga da
    montagem: são as duas ancoragens, que podem ficar encostadas."""
    pa, pb, q = (NERVURAS * phi / 1000.0 + LIVRE if phi else 0.0 for phi in (a[1], b[1], pino))
    if not pino:
        return a[0] * pa + b[0] * pb <= largura + LIVRE
    lado = (largura - q + LIVRE) / 2                        # de cada lado do pino, com a folga entre ele e a primeira barra já em `q`
    return any(i * pa + j * pb <= lado and (a[0] - i) * pa + (b[0] - j) * pb <= lado for i in range(a[0] + 1) for j in range(b[0] + 1))


def _entre_os_estribos(r: cc.ResultadoConsolo) -> float:
    """m, a largura livre para as barras do tirante, por dentro dos estribos do consolo e da curva do canto deles."""
    canto = max(0.0, (pino_minimo(r.phi_transv, "50A", "estribo") - r.phi) / 2000.0)
    return r.dados.b - 2 * (r.dados.cobrimento + (r.phi_cost + r.phi_transv) / 1000.0 + canto)


def _conferir_opostos(edificio, itens: list[ConsoloCalculado]) -> None:
    """D-3704: os consolos opostos que não dividem o tirante têm cada um o seu, dobrado na face de trás, como na referência. As barras de um
    passam ao lado das do outro; quando não há largura para as duas, sai um aviso."""
    from estructo.modelo.pre_moldado import fck_final_da_peca
    plantas = {p.id: p for p in edificio.pavimentos}
    pre_moldados = {q.id for q in edificio.pilares if fck_final_da_peca(edificio, q, "Pilar") is not None}
    postos = [(x, _no_pilar(cs.lugar(edificio, plantas[x.pavimento_id], x.consolo), -float(x.consolo.rebaixo), x.resultado))
              for x in itens if x.resultado is not None and not x.motivo and x.par is None and x.consolo.hospedeiro_id in pre_moldados]
    for k, (x, tx) in enumerate(postos):
        for y, ty in postos[k + 1:]:
            if (y.pavimento_id, y.consolo.hospedeiro_id) != (x.pavimento_id, x.consolo.hospedeiro_id) or \
                    sum(p * q for p, q in zip(tx.direcao, ty.direcao)) > -0.9998 or pg.area_comum(tx.faixa, ty.faixa) <= 1e-6:
                continue
            rx, ry = x.resultado, y.resultado
            if abs(tx.eixo - ty.eixo) > (rx if tx.eixo > ty.eixo else ry).lb_tir:       # a dobra do de cima não chega ao de baixo
                continue
            pino = max((r.dados.pino.phi for r in (rx, ry) if r.dados.pino is not None), default=0.0)
            if not _cabem(max(_entre_os_estribos(rx), _entre_os_estribos(ry)), (rx.n, rx.phi), (ry.n, ry.phi), pino):
                aviso = (f"os tirantes de {x.consolo.nome} e {y.consolo.nome}, em faces opostas do pilar, não cabem lado a lado: iguale as medidas dos "
                         "dois, para o tirante passar reto, ou alargue-os")
                x.resultado = replace(rx, avisos=(*rx.avisos, aviso))
                break


def _nome_na_analise(edificio, pav, apoio_id: str) -> str:
    return next(x.nome for x in (*edificio.pilares, *pav.vigas) if x.id == apoio_id)


def documentos(projeto, edificio, grelhas=None, pavimentos=None) -> tuple[list, list[str]]:
    """Um desenho por consolo diferente da planta («C1=C2» quando a armadura e a fôrma são as mesmas); o que não dimensiona
    sai só com a fôrma e a tarja «IMPOSSÍVEL DIMENSIONAR»."""
    from estructo.aplicacoes import consolo_desenho as cd
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.aplicacoes.indicacoes import marcar_multiplicador
    from estructo.colisao import consolo_3d
    from estructo.desenho.montagem import chave_natural
    nomes = {p.id: p for p in edificio.pavimentos}
    grupos: dict[tuple, list[ConsoloCalculado]] = {}
    avisos = []
    for x in sorted(calcular(projeto, edificio, grelhas, pavimentos), key=lambda x: chave_natural(x.consolo.nome)):
        onde = f"{nomes[x.pavimento_id].nome} {x.consolo.nome}"
        if x.aviso:
            avisos.append(f"{onde}: consolo não detalhado: {x.aviso}")
            continue
        d = x.dados
        forma = (x.pavimento_id, d.b, d.comprimento, d.h_ponta, d.h_misula, d.pilar, d.cobrimento, d.desce, d.cobrimento_no_estribo, d.oposto, d.fck,
                 _do_pino(d))
        if x.motivo:
            avisos.append(f"{onde}: impossível dimensionar o consolo ({x.motivo})")
            grupos.setdefault((*forma, x.motivo), []).append(x)
            continue
        r = x.resultado
        avisos += [f"{onde}: {a}" for a in r.avisos if not a.startswith(("Força horizontal", "O tirante é o da", "O tirante tem uma barra"))]
        grupos.setdefault((*forma, tuple(cd.itens(r)), tuple(r.y_costura), tuple(r.x_estribos)), []).append(x)
    docs = []
    for membros in grupos.values():
        maior = max(membros, key=lambda x: x.reacao)
        nome = "=".join(x.consolo.nome for x in membros)
        # como nas vigas: as repetições do pavimento entram no consumo. Os dois opostos estão no mesmo desenho
        vezes = len(membros) // 2 if maior.dados.oposto and not maior.motivo else len(membros)
        if maior.motivo:
            doc = imp.de_consolo(maior.dados, nome, maior.motivo, maior.consolo.id, maior.pavimento_id)
        else:
            desenhado = replace(maior.resultado, dados=replace(maior.dados, nome=nome))
            doc = cd.documento(desenhado, vezes)
            doc.tipo = TIPO
            doc.aplicacao = {**doc.aplicacao, "tipo": "consolo", "elemento_id": maior.consolo.id,
                             "consolos": [x.consolo.nome for x in membros], "vigas": sorted({v for x in membros for v in x.vigas}),
                             "reacao_calculo": round(maior.reacao, 2),
                             "aco": [["50A", i.phi, i.n, i.comprimento] for i in cd.itens(maior.resultado)],
                             "modelo_3d": consolo_3d.dados(desenhado), "objetos": [o.id for o in doc.objetos]}
        doc.pavimento_id, doc.pasta = maior.pavimento_id, PASTA
        doc.multiplicador = vezes
        marcar_multiplicador(doc)
        docs.append(doc)
    return docs, avisos
