"""P.12e1c2 (D-2833): os consolos do edifício pré-moldado dimensionados com a reação da viga e desenhados. Sem Qt.

A carga vem dos diagramas da viga processada: a maior reação de cálculo da peça que assenta no consolo, entre as combinações do
ELU, dividida por γf para voltar à característica que o motor da calculadora (`concreto.consolo`) pede. A análise ainda
trata a viga como contínua e engastada nos pilares (a ligação é da PRE.6); a peça montada começa articulada. Por isso vale
a maior das duas reações: a do diagrama e a da mesma peça articulada nas pontas. Unidades: kN, m; fck em MPa.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from estructo.concreto import consolo as cc
from estructo.modelo import apoios_pre_moldados as ap
from estructo.modelo import consolos as cs
from estructo.modelo import pecas_pre_moldadas as pc

TIPO, PASTA = "armadura_consolo", "pre_moldados"
EPS = 1e-6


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


def _profundidade(secao, lugar) -> float | None:
    """m, do pilar atrás da face, na direção do consolo: até a primeira face oposta."""
    u = (-lugar.direcao[0], -lugar.direcao[1])
    origem = (lugar.face[0] + 1e-4 * u[0], lugar.face[1] + 1e-4 * u[1])
    saidas = [t for a, b in zip(secao, (*secao[1:], secao[0])) if (t := cs._sair((a, b), origem, u)) is not None]
    return min(saidas) + 1e-4 if saidas else None


def _dados(projeto, edificio, pav, consolo, familia, fd: float) -> cc.DadosConsolo | str:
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
    if fck is None:
        fck, cob = edificio.fck_do_pavimento(pav, pilares=True), cobrimento_do_pilar(edificio, pilar)
    else:
        cob = float(pilar.cobrimento) if pilar.cobrimento is not None else cobrimento_da_peca(edificio, "pilar") / 1000.0
    folga = pc._criterio("pre_moldados_folga_viga", edificio, criterios)
    base = cc.DadosConsolo(
        consolo.nome, familia.b, familia.comprimento, familia.h_ponta, familia.h_misula, round((folga + familia.comprimento) / 2, 4),
        round(fundo, 4), cob, float(fck), fg=0.0, fq=0.0, hg=0.0, hq=0.0,
        hk_min=pc._criterio("pre_moldados_consolo_hk_min", edificio, criterios),
        gama_n=pc._criterio("pre_moldados_consolo_gama_n", edificio, criterios), almofada=None)
    return replace(base, fg=fd / base.gama_f)


def calcular(projeto, edificio, grelhas=None, pavimentos=None) -> list[ConsoloCalculado]:
    """Cada consolo das plantas com a reação das vigas que assentam nele. `grelhas`: {id do pavimento: ProcessamentoGrelha}
    do global; a planta que falta é processada aqui e guardada nele."""
    from estructo.aplicacoes import vigas_do_modelo as vm
    from estructo.vigas import diagramas as dg
    plantas = [p for p in edificio.pavimentos if p.consolos and (pavimentos is None or p.id in pavimentos)]
    if not plantas:
        return []
    grelhas = {} if grelhas is None else grelhas
    faltam = {p.id for p in plantas if not getattr(grelhas.get(p.id), "vigas", None)}
    falhas_da_grelha = vm._dimensionadas(projeto, edificio, grelhas, faltam)[1] if faltam else []
    sobre: dict[str, dict[tuple[str, str], ap.Assento]] = {}
    for a in ap.assentos(edificio, projeto.criterios):
        if a.consolo_id:
            sobre.setdefault(a.consolo_id, {})[(a.viga_id, a.lado)] = a
    familias = {f.id: f for f in edificio.familias_consolo}
    montados: dict[tuple[str, str], object] = {}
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
                    chave = (pav.id, viga_id)
                    if chave not in montados:
                        montados[chave] = dg.montar(proc, viga_id)
                    d = montados[chave]
                    nome = _nome_na_analise(edificio, pav, a.apoio_id)
                    apoio = min((x for x in d.apoios if x.nome == nome), key=lambda x: abs(x.centro - a.s_centro))
                    item.reacao += reacao_da_peca(d, apoio, lado)
                except (AttributeError, KeyError, ValueError, StopIteration) as erro:
                    item.aviso = f"sem a reação da {a.viga} ({erro})"
            if item.aviso:
                continue
            if item.reacao <= 0.0:
                item.aviso = "a reação da viga é nula ou para cima"
                continue
            dados = _dados(projeto, edificio, pav, c, familia, item.reacao)
            if isinstance(dados, str):
                item.aviso = dados
                continue
            item.dados = dados
            try:
                item.resultado = r = cc.calcular(dados)
            except ValueError as erro:
                item.motivo = str(erro)
                continue
            falhas = [v for v in r.verificacoes if not v.ok]
            if falhas:
                item.motivo = "; ".join(f"{v.nome}: {cc.texto(v.solicitante, 2)} contra {cc.texto(v.limite, 2)} {v.unidade}"
                                        for v in falhas)
    return saida


def _nome_na_analise(edificio, pav, apoio_id: str) -> str:
    return next(x.nome for x in (*edificio.pilares, *pav.vigas) if x.id == apoio_id)


def documentos(projeto, edificio, grelhas=None, pavimentos=None) -> tuple[list, list[str]]:
    """Um desenho por consolo diferente da planta («C1=C2» quando a armadura e a fôrma são as mesmas); o que não dimensiona
    sai só com a fôrma e a tarja «IMPOSSÍVEL DIMENSIONAR»."""
    from estructo.aplicacoes import consolo_desenho as cd
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.aplicacoes.indicacoes import marcar_multiplicador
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
        forma = (x.pavimento_id, d.b, d.comprimento, d.h_ponta, d.h_misula, d.pilar, d.cobrimento, d.fck)
        if x.motivo:
            avisos.append(f"{onde}: impossível dimensionar o consolo ({x.motivo})")
            grupos.setdefault((*forma, x.motivo), []).append(x)
            continue
        r = x.resultado
        avisos += [f"{onde}: {a}" for a in r.avisos if not a.startswith(("Força horizontal", "O tirante é o da"))]
        grupos.setdefault((*forma, tuple(cd.itens(r)), tuple(r.y_costura), tuple(r.x_estribos)), []).append(x)
    docs = []
    for membros in grupos.values():
        maior = max(membros, key=lambda x: x.reacao)
        nome = "=".join(x.consolo.nome for x in membros)
        vezes = len(membros)                   # como nas vigas: as repetições do pavimento entram no consumo
        if maior.motivo:
            doc = imp.de_consolo(maior.dados, nome, maior.motivo, maior.consolo.id, maior.pavimento_id)
        else:
            doc = cd.documento(replace(maior.resultado, dados=replace(maior.dados, nome=nome)), vezes)
            doc.tipo = TIPO
            doc.aplicacao = {**doc.aplicacao, "tipo": "consolo", "elemento_id": maior.consolo.id,
                             "consolos": [x.consolo.nome for x in membros], "vigas": sorted({v for x in membros for v in x.vigas}),
                             "reacao_calculo": round(maior.reacao, 2),
                             "aco": [["50A", i.phi, i.n, i.comprimento] for i in cd.itens(maior.resultado)], "objetos": [o.id for o in doc.objetos]}
        doc.pavimento_id, doc.pasta = maior.pavimento_id, PASTA
        doc.multiplicador = vezes
        marcar_multiplicador(doc)
        docs.append(doc)
    return docs, avisos
