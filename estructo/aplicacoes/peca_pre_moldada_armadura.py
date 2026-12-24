"""Armadura do pilar pré-moldado por peça inteira (PRE.16b, D-2820): cálculo do modelo e prancha. Sem Qt.

No formato do módulo de pré-moldados do TQS, na arrumação de uma obra detalhada com ele: num quadro da altura da peça, a
seção com as barras, o estribo ao lado dela, as barras de ponta a ponta (a barra comercial emendada por traspasse) e as
faixas de estribos; à direita do quadro, na mesma escala, a fôrma da mesma peça. Embaixo, as notas de fabricação. A tabela de
ferros sai na folha, pela relação da prancha.
O cálculo da armadura única é o de `pilares.peca_unica`.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, replace

from estructo.aplicacoes import impossivel_dimensionar as imp
from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import FORMATO_TQS, Ferro
from estructo.desenho.ferros import texto_bitola
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo import pre_moldado as pm
from estructo.normas import pre_moldados_9062 as nb
from estructo.pilares import armacao as ar
from estructo.pilares import peca_unica as pu

APLICACAO = "pilar_lance"           # sem os dados do pilar moldado no local: o editor não refaz por lances
COMPRIMENTO, NIVEL = 1.2, 2.4       # do quadro à cota do comprimento e ao começo da linha do nível (cm de papel)
MARGEM_SECAO = 1.3                  # do lado do quadro à seção
BARRA_1, BARRA_2 = 1.6, 0.9         # x das barras depois do estribo e entre elas
FAIXA, DIREITA = 1.2, 1.0           # da última barra à linha das faixas e dela ao lado do quadro
N_CALICE = 234                      # o 231 da fôrma é aqui a seção do lance de cima, tracejada
ENTRE_QUADROS = 3.0                 # do quadro da armadura à fôrma
CHAMADA_EM = 0.9                    # a chamada da barra acima do pé dela


class LanceDaPeca(ar.LanceArmacao):
    """A peça inteira como um lance, com a seção na posição da planta, a mesma do corte da fôrma."""
    como_na_planta = True


@dataclass
class PilarArmado:
    """A peça armada com o que o desenho pede: as posições de estribo e grampo e o lance da seção."""
    peca: object
    armada: pu.PecaArmada
    lance: ar.LanceArmacao          # a peça inteira como um lance, para a seção
    estribo: object
    grampos: list                   # [(posição, quantos por camada)]
    fck_fases: tuple[float, float]


# --- cálculo do modelo ------------------------------------------------------------------------------------
def dados_da_peca(edificio, peca, criterios=()) -> pu.DadosPeca:
    """Seção, comprimento e fases da peça; seção que muda ou que não é retangular não tem armadura única aqui."""
    t = peca.trechos[0]
    retangulo = {(round(u, 4), round(v, 4)) for u, v in t.poligono} == {
        (round(u, 4), round(v, 4)) for u in (t.u0, t.u1) for v in (t.v0, t.v1)}
    if not retangulo or any(not pc._mesma_secao(t, x) for x in peca.trechos[1:]):
        raise pu.PecaNaoCoberta("armadura única só na seção retangular constante em toda a peça")
    a, c = pc.pontos_do_pilar(edificio, peca.comprimento, criterios)
    q = peca.peso / peca.comprimento
    fases = pu.fases_da_peca(q, peca.comprimento, a, c,
                             *(pm.fck_da_fase(edificio, "pilar", f, criterios) for f in pm.FASES))
    return pu.DadosPeca(t.b, t.h, peca.comprimento, pm.cobrimento_da_peca(edificio, "pilar") / 1000.0, fases,
                        pc._criterio("pre_moldados_dinamico", edificio, criterios),
                        pc._criterio("pre_moldados_gama_f", edificio, criterios))


def armar_dimensionado(edificio, pilar, peca, esforcos, criterios=(), arranque=None) -> PilarArmado:
    """A armadura única da peça pelos esforços de ELU de todos os lances, com o concreto e o cobrimento da peça."""
    from estructo.pilares.armacao_modelo import (
        _ao_longo_do_eixo,
        _cotas,
        aco_do_estribo,
    )
    from estructo.pilares.dimensionamento import dimensionar_lance_do_modelo
    from estructo.pilares.opcoes import opcoes_dos_criterios
    dados = dados_da_peca(edificio, peca, criterios)
    fck = edificio.pre_moldado.pilar.fck
    por: dict[str, list] = {}
    for e in esforcos or ():
        if e.pilar == pilar.id and e.estado_limite == "ELU":
            por.setdefault(e.lance, []).append(e)
    if not por:
        raise pu.PecaNaoCoberta("sem esforços: processe o edifício")
    da_peca = replace(pilar, fck=fck, cobrimento=dados.cobrimento)
    cotas = _cotas(esforcos, pilar.id)
    lances = sorted(por, key=lambda k: cotas[k][0])
    eixo = _ao_longo_do_eixo(edificio, pilar)               # no pilar inclinado, a cota vertical vira posição na peça
    cotas = {k: (eixo(z0), eixo(z1)) for k, (z0, z1) in cotas.items()}
    if any(abs(cotas[a][1] - cotas[b][0]) > pc.TOL for a, b in itertools.pairwise(lances)):
        raise pu.PecaNaoCoberta("falta o esforço de algum lance")

    def dimensionar(lance_id, restricao):
        opcoes = opcoes_dos_criterios(criterios, edificio.norma, edificio=edificio.id,
                                      pavimento=lance_id.partition("#")[0], elemento=pilar.id)
        return dimensionar_lance_do_modelo(edificio, da_peca, lance_id, por[lance_id], opcoes=opcoes,
                                           cobrimento=dados.cobrimento, restricao=restricao)
    phi_t = 5.0
    while True:                                             # o estribo mais grosso recua as barras: confere de novo com ele
        res = pu.arranjo_unico(lances, dimensionar, pu.FiltroPeca(dados, phi_t))
        recusados = [k for k in lances if not res[k].ok]        # biela, estribo ou torção: nunca sai armado
        if recusados:
            raise pu.PecaNaoCoberta(f"o dimensionamento não atende em {len(recusados)} de {len(lances)} lances")
        arranjo = res[lances[0]].escolha.arranjo
        if arranjo.bitola_canto_mm is not None:
            raise pu.PecaNaoCoberta("bitola de canto diferente das outras")
        transversais = [res[k].transversal for k in lances]
        if any(t is None or t.phi_t is None for t in transversais):
            raise pu.PecaNaoCoberta("sem estribo adotado em algum lance")
        adotado = max(t.phi_t for t in transversais)
        if adotado <= phi_t or all(v.atende for v in pu.verificar_fases(arranjo, dados, adotado)):
            phi_t = adotado
            break
        phi_t = adotado
    base = (peca.cota_base if peca.cota_base is not None and not getattr(pilar, "inclinado", False)
            else cotas[lances[0]][0] - peca.embutimento)
    trechos = [(max(cotas[k][0] - base, 0.0), cotas[k][1] - base, t.s / 10.0) for k, t in zip(lances, transversais)]
    trechos[0] = (0.0, *trechos[0][1:])                     # o trecho no cálice segue o primeiro lance (D-2820)
    trechos[-1] = (trechos[-1][0], dados.comprimento, trechos[-1][2])
    return _montar(edificio, peca, dados, fck, arranjo, phi_t, trechos, aco_do_estribo(phi_t), arranque)


def _montar(edificio, peca, dados, fck, arranjo, phi_t, trechos, aco_t, arranque=None) -> PilarArmado:
    from estructo.aplicacoes.pilares_do_modelo import grampos as opcao_de_grampos
    c = dados.cobrimento
    fases = tuple(f.fck for f in dados.fases)
    traspasse = ar.traspasse_tracao_cm(min(fck, fases[1]), arranjo.bitola_mm)      # emenda solicitada no levantamento
    barras = pu.cortar_barra(dados.comprimento, c, traspasse)
    faixas = pu.faixas_de_estribos(trechos, dados.comprimento, c)
    lance = LanceDaPeca(peca.nome, 0.0, dados.comprimento, dados.b, dados.h, arranjo.n_barras, arranjo.bitola_mm, phi_t,
                            min(f.espacamento_cm for f in faixas) / 100.0, aco_estribo=aco_t,
                            arranjo=(arranjo.nx, arranjo.ny))
    camadas = sum(f.quantidade for f in faixas)
    arm = ar.armar_pilar([lance], fck=fck, cobrimento=c, prolongamento_topo=0.0, fim_no_topo=True,
                         estribos_traspasse=ar.TRASPASSE_CONSTANTE, grampos=opcao_de_grampos(arranque))
    estribo = next(p for p in arm.posicoes if p.tipo == "estribo")
    n = len(barras)
    grampos = [(replace(p, numero=n + 2 + k), p.quantidade // estribo.quantidade)
               for k, p in enumerate(p for p in arm.posicoes if p.tipo == "grampo")]
    grampos = [(replace(p, quantidade=g * camadas, quantidades=[g * camadas]), g) for p, g in grampos]
    unico = faixas[0].espacamento_cm if len({f.espacamento_cm for f in faixas}) == 1 else None
    estribo = replace(estribo, numero=n + 1, quantidade=camadas, quantidades=[camadas], espacamento_cm=unico)
    verificacoes = pu.verificar_fases(arranjo, dados, phi_t)
    avisos = [f"{v.fase.nome}: não atende com o estribo ø {texto_bitola(phi_t)}" for v in verificacoes if not v.atende]
    avisos += [f"{fase.nome}: VSd = {v:.0f} kN maior que a parcela do concreto, {vc:.0f} kN; conferir os estribos"
               for fase, v, vc in pu.cortante_do_icamento(dados) if v > vc]
    armada = pu.PecaArmada(peca.nome, dados, fck, arranjo, phi_t, barras, faixas, traspasse, verificacoes,
                           list(dict.fromkeys(avisos)))
    return PilarArmado(peca, armada, lance, estribo, grampos, fases)


def assinatura(p: PilarArmado) -> tuple:
    """O que precisa coincidir para duas peças saírem no mesmo desenho."""
    a = p.armada
    return (p.peca.forma, a.fck, p.fck_fases, a.dados.cobrimento, a.arranjo, a.estribo_mm,
            tuple((b.inicio, b.comprimento_cm) for b in a.barras),
            tuple((round(f.s0, 4), round(f.s1, 4), f.espacamento_cm, f.quantidade) for f in a.faixas))


# --- documentos -------------------------------------------------------------------------------------------
def documentos(edificio, esforcos, criterios=(), arranque=None, so_do_detalhe=None, resultados=None,
               estribos_traspasse=ar.TRASPASSE_CONSTANTE) -> tuple[list, list[str], set[str]]:
    """(um documento por grupo de peças de fôrma e armadura iguais, avisos, ids dos pilares desenhados aqui). A peça que
    este cálculo não cobre fica fora dos ids, com o aviso, e sai pelo detalhe por lance; a do
    pilar que a Central recusa (`resultados`) também fica fora, para sair como impossível de dimensionar."""
    lista = [p for p in pc.pecas(edificio, criterios) if p.elemento == pc.PILAR]
    if not lista or not esforcos:
        return [], [], set()
    pilares = {p.id: p for p in edificio.pilares}
    grupos: dict[tuple, list[PilarArmado]] = {}
    avisos, feitos = [], set()
    for peca in lista:
        pilar = pilares[peca.elemento_id]
        if getattr(pilar, "armadura_tqs", None) or imp.recusa_pilar(None, edificio, resultados, pilar.id) is not None:
            continue
        try:
            armado = armar_dimensionado(edificio, pilar, peca, esforcos, criterios, arranque)
        except (ValueError, KeyError) as erro:
            avisos.append(f"{peca.nome}: sem a armadura única da peça ({erro}); sai o detalhe por lance")
            continue
        feitos.add(pilar.id)
        if len(armado.armada.barras) > 1 and estribos_traspasse != ar.TRASPASSE_CONSTANTE:
            avisos.append(f"{peca.nome}: a peça sai com o estribo constante no traspasse, sem o critério «{estribos_traspasse}»")
        avisos += [f"{peca.nome}: {x}" for x in armado.armada.avisos]
        grupos.setdefault(assinatura(armado), []).append(armado)
    docs = []
    for k, membros in enumerate(grupos.values(), 1):
        nome = "=".join(m.peca.nome for m in membros)
        if so_do_detalhe in (None, nome):
            docs.append(documento(edificio, membros, criterios, f"PP{k}"))
    return docs, avisos, feitos


def documento(edificio, membros: list[PilarArmado], criterios=(), marca: str = "PP1") -> dd.DocumentoDesenho:
    """A prancha do grupo: o quadro da armadura e, pelo critério, a fôrma ao lado. `marca`: o nome do grupo no título."""
    E = round(pc._criterio("pre_moldados_escala_armadura", edificio, criterios))
    S = round(pc._criterio("pre_moldados_escala_armadura_secao", edificio, criterios))
    primeiro = membros[0]
    d = _quadro_da_armadura(primeiro, E, S, marca, [m.peca.nome for m in membros])
    com_forma = bool(pc._criterio("pre_moldados_forma_com_armadura", edificio, criterios))
    if com_forma:
        _forma_ao_lado(d, edificio, [m.peca for m in membros], criterios)
    _notas(d, edificio, primeiro)
    nome = "=".join(m.peca.nome for m in membros)
    proprios = {n for n, _t in pdt.NIVEIS}
    proprios.add(N_CALICE)
    niveis = [*pdt.NIVEIS, (N_CALICE, "Trecho no cálice"), *(x for x in pd.NIVEIS if x[0] not in proprios)]
    doc = dd.DocumentoDesenho(tipo="armadura_pilar", nome=nome, escala=E,
                              niveis=[dd.NivelDesenho(n, t) for n, t in niveis], objetos=d.objetos)
    a = primeiro.armada
    doc.pasta = pd.PASTA
    doc.multiplicador = len(membros)
    doc.aplicacao = {"tipo": APLICACAO, "pilar": primeiro.peca.nome, "peca_pre_moldada": True, "formato": FORMATO_TQS,
                     "escala": E, "escala_secao": S, "titulo": marca, "marca": marca, "forma_ao_lado": com_forma,
                     "pecas": [m.peca.nome for m in membros], "comprimento": round(primeiro.peca.comprimento, 6),
                     "icamento": [{"fase": v.fase.nome, "face": v.face, "msd": round(v.msd, 3), "mrd": round(v.mrd, 3),
                                   "sigma": round(v.sigma, 1), "limite": v.limite} for v in a.verificacoes],
                     "objetos": [o.id for o in d.objetos]}
    return doc


# --- quadro da armadura -----------------------------------------------------------------------------------
def _quadro_da_armadura(p: PilarArmado, E: int, S: int, marca: str, nomes: list[str]) -> pdt._Det:
    """Base da peça em y = 0 e o lado esquerdo do quadro em x = 0; tudo em cm de papel."""
    a, estilo = p.armada, pdt.ESTILOS[pdt.MODELO_LANCE]
    d = pdt._Det(E, S, estilo)
    alto = a.dados.comprimento * 100.0 / E
    posicoes = [ar.PosicaoPilar(k + 1, "longitudinal", a.arranjo.bitola_mm, b.comprimento_cm, a.arranjo.n_barras)
                for k, b in enumerate(a.barras)]
    barras = [pdt._Barra(x, a.arranjo.n_barras, "cheia", b.inicio * 100.0 / E) for x, b in zip(posicoes, a.barras)]
    g, info = pdt._grupo_secao(E, S, estilo, p.lance, p.lance.arranjo, barras, [], p.estribo, p.estribo.quantidade, p.grampos,
                               a.dados.cobrimento, p.lance.aco_estribo, pdt.MODELO_LANCE, pdt.ESTRIBO_AO_LADO, None)
    if p.estribo.espacamento_cm is None:
        _sem_espacamento_na_chamada(g)
    _quantidades(info, p)
    x0, y0, x1, y1 = (v / d.m for v in pdt.caixa_de(g.objetos, g.m))
    livre = 0.7                                             # embaixo, a linha das escalas dentro do quadro
    pdt._anexar(d, g, MARGEM_SECAO - min(x0 + 0.5, 0.0), max(alto / 2.0 - (y0 + y1) / 2.0, livre - y0))
    primeira = MARGEM_SECAO - min(x0 + 0.5, 0.0) + x1 + BARRA_1
    xs = [primeira + BARRA_2 * (len(barras) - 1 - k) for k in range(len(barras))]      # a de baixo à direita
    faixa = primeira + BARRA_2 * (len(barras) - 1) + FAIXA
    direita = faixa + DIREITA + (0.9 if len(a.faixas) > 1 else 0.0)        # o comprimento das faixas, uma linha a mais
    d.poli(pdt.N_INDICACAO, [(0.0, 0.0), (direita, 0.0), (direita, alto), (0.0, alto), (0.0, 0.0)])
    d.cota((0.0, 0.0), (0.0, alto), (-1.0, 0.0), f"{round(a.dados.comprimento * 100):d}", afastamento=COMPRIMENTO)
    for y, valor in ((0.0, "0"), (alto, f"{round(a.dados.comprimento * 100):d}")):
        _nivel(d, y, valor)
    for k, (b, x) in enumerate(zip(barras, xs)):
        _barra(d, b, x, alto)
        if k:                                               # do topo da peça ao pé da barra emendada
            d.cota((x, b.pe), (x, alto), (-1.0, 0.0), f"{round(a.dados.comprimento * 100 - a.barras[k].inicio * 100):d}",
                   afastamento=0.45)
    _faixas(d, p, faixa, alto)
    fundo = 0.12
    for texto, pos, giro in ((f"1:{S}", (direita * 0.3, fundo), 0.0), (f"1:{E}", (direita - 0.08, fundo), 90.0)):
        d.texto(pdt.N_INDICACAO, texto, pos, estilo.escala_texto, giro)
    y = alto + 0.5
    for linha in reversed(pd.lista_de_nomes(nomes)):
        d.texto(pdt.N_TEXTOS, linha, (0.0, y), pd.SUBTITULO_MM / 10.0)
        y += 0.46
    pdt._titulo(d, marca, len(nomes), 0.0, y + 0.06)
    return d


def _quantidades(info: dict, p: PilarArmado) -> None:
    """As quantidades da peça inteira nos croquis: as faixas são só desenho, porque o espaçamento muda entre elas."""
    info["estribo"].quantidade = p.estribo.quantidade
    for ferro, por_camada in info["grampos"]:
        ferro.grupos = 1
        ferro.quantidade = por_camada * p.estribo.quantidade


def _sem_espacamento_na_chamada(g) -> None:
    """Com mais de um espaçamento na peça, a chamada do estribo e a do grampo saem sem o «C/s», que está nas faixas."""
    for k, o in enumerate(g.objetos):
        a = o.anotacao
        if a is None or a.tipo != "Texto" or not str(a.texto).startswith("C/"):
            continue
        seguinte = g.objetos[k + 1].anotacao
        dx, dy = a.pontos[0][0] - seguinte.pontos[0][0], a.pontos[0][1] - seguinte.pontos[0][1]
        seguinte.pontos = [(x + dx, y + dy) for x, y in seguinte.pontos]
        a.texto = ""
    g.objetos = [o for o in g.objetos if o.anotacao is None or o.anotacao.tipo != "Texto" or o.anotacao.texto]


def _nivel(d, y: float, valor: str) -> None:
    """O nível contado da base da peça, na linha que sai do quadro para a esquerda."""
    d.poli(pdt.N_INDICACAO, [(-NIVEL, y), (0.0, y)])
    x = -NIVEL + 0.35
    d.poli(pdt.N_INDICACAO, [(x, y), (x - 0.12, y + 0.22), (x + 0.12, y + 0.22), (x, y)])
    d.texto(pdt.N_TEXTOS, valor, (-NIVEL, y + 0.3), pdt.T)


@pdt._do_conjunto(lambda b, *_a: pdt._n(b))
def _barra(d, b, x: float, alto: float) -> None:
    """A barra em pé com a chamada ao longo dela, à direita."""
    topo = b.pe + b.pos.comprimento_cm / d.E
    d.ferro(Ferro(pontos=[(x, b.pe), (x, topo)], bitola=b.pos.bitola_mm, aco=pdt.ACO_FERRO["CA-50"], marca=b.pos.numero,
                  quantidade=b.q, tipo="reto", comprimento_cm=b.pos.comprimento_cm, arcos=[]))
    palavras = [str(b.q), f"N{b.pos.numero}", pdt.palavras_bitola(b.pos.bitola_mm), f"C={b.pos.comprimento_cm}"]
    comprimento = pdt.comprimento_linha(palavras)
    inicio = min(b.pe + CHAMADA_EM, max(topo - 0.2 - comprimento, b.pe + 0.4))
    d.palavras(pdt.N_TEXTOS, palavras, (x + pdt.CHAMADA_BARRA, inicio), pdt.T, 90.0)
    d.simbolo((x + pdt.SIMBOLO, inicio - pdt.SIMBOLO), b.simbolo)


def _faixas(d, p: PilarArmado, x: float, alto: float) -> None:
    """A linha dos estribos com um ponto em cada fim de faixa e, por faixa, «N3 N4» de um lado e «37 ø 8 C/12» do outro; com
    mais de uma faixa, o comprimento delas embaixo, em cm."""
    marcas = [(g.numero, n) for g, n in p.grampos]
    with d.no_conjunto(*(f"N{n}" for n in (p.estribo.numero, *(m for m, _n in marcas)))):
        d.linha(pdt.N_TEXTOS, (x, -0.3), (x, alto + 0.3))
        for k, f in enumerate(p.armada.faixas):
            y0 = 0.0 if k == 0 else f.s0 * 100.0 / d.E
            y1 = alto if k == len(p.armada.faixas) - 1 else f.s1 * 100.0 / d.E
            for y in (y0, y1):
                d.circulo(pdt.N_TEXTOS, (x, y), pdt.R_BARRA)
            dados = (f.quantidade, p.estribo.numero, p.armada.estribo_mm, texto_bitola(f.espacamento_cm), marcas)
            pdt._texto_faixa(d, x, y0, y1, *dados)
            if len(p.armada.faixas) > 1:
                depois = len(pdt._linhas_da_faixa(y0, y1, *dados)) - 1          # na faixa curta, o «C/» já ocupa outra linha
                texto = f"({round((f.s1 - f.s0) * 100):d})"
                y = (y0 + y1) / 2.0 + pdt.FAIXA_CENTRO - pdt.largura(texto) / 2.0
                d.texto(pdt.N_TEXTOS, texto, (x + pdt.FAIXA_B + pdt.FAIXA_LINHA * depois, y), pdt.T, 90.0)


# --- fôrma ao lado e notas ----------------------------------------------------------------------------------
def _forma_ao_lado(d, edificio, pecas, criterios) -> None:
    """O desenho de fôrma da peça, na escala dele, à direita do quadro e com a base alinhada."""
    da_forma = pd.documento_do_grupo(edificio, pc.GrupoPecas(pecas[0], list(pecas)), criterios, com_titulo=False)
    k = d.E / da_forma.escala
    xs = pd.caixa(da_forma)
    dx = pdt.caixa_de(d.objetos, d.m)[2] + ENTRE_QUADROS * d.m - xs[0] * k
    for o in da_forma.objetos:
        if o.nivel == pd.N_CALICE:
            o.nivel = N_CALICE
        alvo = o.primitiva if o.primitiva is not None else o.anotacao
        alvo.pontos = [(x * k + dx, y * k) for x, y in alvo.pontos]
        if o.primitiva is not None and o.primitiva.raio:
            o.primitiva.raio *= k
    d.objetos += da_forma.objetos


def _notas(d, edificio, p: PilarArmado) -> None:
    """O que a fábrica precisa e o desenho não mostra (NBR 9062:2017, 5.6 e 11.2)."""
    a, dados = p.armada, p.armada.dados
    saque, levantamento = dados.fases

    def n(v, casas=1):
        return pc._numero(v, casas).removesuffix(",0")
    comprimento = nb.tolerancia_comprimento(dados.comprimento)
    menos, mais = nb.TOLERANCIA_SECAO
    linhas = [(f"Concreto: fck {n(a.fck)} MPa; no saque e transporte {n(saque.fck)} MPa; no levantamento "
               f"{n(levantamento.fck)} MPa"),
              f"Aço: CA-50; estribos {p.lance.aco_estribo}; cobrimento {n(dados.cobrimento * 100)} cm",
              (f"Içamento: alças a {n(saque.apoio * 100, 0)} cm das pontas; furo de levantamento a "
               f"{n(levantamento.apoio * 100, 0)} cm do topo"),
              f"Tolerâncias: comprimento ± {n(comprimento)} mm; seção {n(menos)} e + {n(mais)} mm"]
    if len(a.barras) > 1:
        linhas.append(f"Emenda das barras longitudinais: traspasse de {a.traspasse_cm} cm")
    x0, y0, _x1, _y1 = pdt.caixa_de(d.objetos, d.m)
    for k, linha in enumerate(linhas):
        d.texto(pdt.N_TEXTOS, linha, (x0 / d.m, y0 / d.m - 0.6 - 0.36 * k), pdt.T)
