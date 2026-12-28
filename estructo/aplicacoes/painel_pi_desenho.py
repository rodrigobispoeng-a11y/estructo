"""PRE.23a3: desenho de fábrica do painel π, um por posição (LP1, LP2…). Sem Qt.

À esquerda a fôrma, no formato da do painel alveolar: a planta com as nervuras tracejadas e as quatro alças, a seção com a capa e as
telas, e o quadro com a quantidade, o volume e o peso. À direita a armadura de uma nervura, no formato da viga pré-moldada: elevação,
barras extraídas, seções, estribos e o detalhe das pontas. As quantidades valem as duas nervuras («2x3»). O painel que o cálculo não
cobre sai só com a fôrma e o motivo.
"""
from __future__ import annotations

import math
from dataclasses import replace
from types import SimpleNamespace

from estructo.aplicacoes import painel_alveolar_desenho as pad
from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes import viga_pre_moldada_desenho as vpd
from estructo.aplicacoes.sapata_desenho import N_COTA, N_SECAO, N_TITULO
from estructo.colisao import painel_pi_3d as p3
from estructo.concreto import alca_icamento as ai
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import FORMATO_TQS, Ferro
from estructo.geometria import secao_pi
from estructo.lajes import diafragma_armadura as da
from estructo.lajes import junta_pi as jp
from estructo.lajes import painel_pi as pp
from estructo.lajes import paineis_pi as lpi
from estructo.lajes import ponta_pi
from estructo.modelo import pecas_alveolares as pal
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.normas import pre_moldados_9062 as nb

APLICACAO = "painel_pi"
TIPO_ARMADO = "armadura_laje"
NERVURAS = 2
ALCAS = pp.ALCAS
N_TELA = pdt.N_FERRO
N_CONECTOR = pd.N_PINO
ENTRE_DETALHES = 8.0                 # (t)
ESCALA_CONECTOR, ESCALA_CORTE = 10, 5
FORA_DA_TELA = 0.02                  # m, da ponta da tela à borda do painel
NIVEIS = ((N_SECAO, "Peça"), (pd.N_AUXILIAR, "Nervuras encobertas e capa"), (pd.N_ALCA, "Alças"), (N_CONECTOR, "Conectores das mesas"), (N_COTA, "Cotas e níveis"),
          (N_TELA, "Telas"), (pd.N_DADOS, "Quadro da peça"), (pd.N_SUBTITULO, "Títulos das vistas"), (N_TITULO, "Título"))


def documentos(edificio, criterios=(), esperas=None) -> list[dd.DocumentoDesenho]:
    """`esperas`: {nome da peça: `ponta_pi.Esperas`}, as da laje sem capa."""
    pecas = lpi.pecas(edificio, criterios)
    if not pecas:
        return []
    repeticoes = {p.id: len(edificio.instancias_de(p.id)) for p in edificio.pavimentos}
    pavimentos = {p.id: p.nome + (f" ({repeticoes[p.id]}×)" if repeticoes[p.id] > 1 else "") for p in edificio.pavimentos}

    def criterio(chave):
        return round(pc._criterio("pre_moldados_" + chave, edificio, criterios))
    escalas = criterio("alveolar_escala"), criterio("escala_secao"), criterio("escala_armadura"), criterio("escala_armadura_secao")
    com_estribos = pc._criterio("pre_moldados_estribos_na_elevacao", edificio, criterios) >= 0.5
    return [_documento(p, escalas, com_estribos, pavimentos, k, (esperas or {}).get(p.nome)) for k, p in enumerate(pecas)]


def _documento(peca: lpi.PecaPi, escalas, com_estribos: bool, pavimentos: dict, ordem: int, esperas=None) -> dd.DocumentoDesenho:
    posicao, armado = peca.posicao, peca.armado
    escala, da_secao, E, S = escalas
    f = _forma(peca, escala, da_secao, pavimentos, esperas)
    objetos, niveis = list(f.objetos), list(NIVEIS)
    comum = {"tipo": APLICACAO, "peca": peca.nome, "marca": peca.nome, "titulo": peca.nome, "pecas": [peca.nome],
             "lajes": sorted({laje_id for _pav, _vez, laje_id, _i in posicao.ocorrencias}), "quantidade": posicao.quantidade,
             "ordem_na_folha": ordem, "comprimento": round(posicao.comprimento, 6), "volume": round(posicao.volume, 6),
             "peso": round(posicao.peso, 6)}
    if armado is None:
        doc = dd.DocumentoDesenho(tipo=pd.TIPO, nome=peca.nome, escala=escala, niveis=[dd.NivelDesenho(*x) for x in niveis], objetos=objetos)
    else:
        d = pdt._Det(E, S, pdt.ESTILOS[pdt.MODELO_LANCE])
        modelo_3d = _armadura(d, peca, com_estribos, esperas)
        _a_esquerda(d, objetos, f, E / escala)
        proprios = {n for n, _t in niveis}
        niveis += [x for x in pdt.NIVEIS if x[0] not in proprios]
        doc = dd.DocumentoDesenho(tipo=TIPO_ARMADO, nome=peca.nome, escala=E, niveis=[dd.NivelDesenho(*x) for x in niveis], objetos=d.objetos)
        doc.multiplicador = posicao.quantidade
        comum |= {"peca_pre_moldada": True, "formato": FORMATO_TQS, "escala": E, "escala_secao": S, "forma_ao_lado": True,
                  "telas": {"mesa": armado.mesa.tela, "capa": armado.mesa.tela_capa},
                  "conferencias": [{"nome": c.nome, "solicitante": round(c.solicitante, 3), "resistente": round(c.resistente, 3),
                                    "unidade": c.unidade} for c in armado.conferencias],
                  "modelo_3d": modelo_3d, "elementos": [list(x) for x in posicao.ocorrencias]}
    doc.pasta = pd.PASTA
    doc.aplicacao = {**comum, "objetos": [o.id for o in doc.objetos]}
    return doc


# --- fôrma ---------------------------------------------------------------------------------------------------------------
def _forma(peca: lpi.PecaPi, escala: int, da_secao: int, pavimentos: dict, esperas=None):
    posicao, f = peca.posicao, sd._Folha(escala)
    secao = secao_pi.ler(posicao.secao.contorno).cortada(posicao.largura)
    c, alca = posicao.comprimento, _alca(peca)
    base = pad._planta(f, posicao, (alca, c - alca), secao.nervuras)
    for eixo in secao.nervuras:
        for lado in (-1.0, 1.0):
            y = eixo + lado * secao.b_cima / 2.0
            for p, q in _dentro(posicao.planta, y):
                pd._linha(f, p, q, False, pd.N_AUXILIAR)
        for x in (alca, c - alca):
            f.prim(pd.N_ALCA, "Círculo", [(x, eixo)], raio=pd.ALCA_MM * f.mm)
    _secao(f, peca, secao, base - 5.0 * f.t, escala / da_secao)
    if peca.armado is not None:
        for x, y, para_dentro in peca.conectores.lugares if peca.conectores is not None else ():
            _conector_em_planta(f, x, y, para_dentro, 1.0, peca.armado.conector.ancoragem)
        _esperas_em_planta(f, posicao, esperas)
        _detalhes(f, peca, secao, escala / da_secao)
    pd._quadro(f, pad._grupo(posicao), pavimentos, _notas_da_forma(peca, secao, esperas), x0=0.0)
    nome = posicao.secao.nome.replace("π", "DUPLO T")                       # a letra dos desenhos não tem π
    if peca.armado is None:
        pad._titulo(f, replace(posicao, secao=replace(posicao.secao, nome=nome)), escala, da_secao)
    else:
        x0, y1 = 0.0, f.caixa()[3]
        f.texto(N_COTA, f"(ESCALA 1:{escala}, SEÇÃO 1:{da_secao})", (x0, y1 + 1.8 * f.t), alinhar="esquerda")
        f.texto(N_COTA, f"FÔRMA DO PAINEL {nome} {posicao.secao.fabricante}".strip(), (x0, y1 + 4.1 * f.t), altura_mm=pd.SUBTITULO_MM, alinhar="esquerda")
    return f


def _conectores(peca: lpi.PecaPi) -> list[float]:
    x = peca.armado.conector if peca.armado is not None else None
    return x.posicoes(peca.posicao.comprimento) if x is not None else []


def _conector_em_planta(f, x: float, y: float, para_dentro: float, k: float, perna: float) -> None:
    """A cantoneira na borda da mesa em `y` e as duas pernas a 45°; `k` amplia o conector em volta de (`x`, `y`)."""
    meia, aba = jp.CANTONEIRA[0] / 2, jp.CANTONEIRA[1]
    f.prim(N_CONECTOR, "Polilinha", [(x - meia * k, y), (x + meia * k, y), (x + meia * k, y + para_dentro * aba * k),
                                     (x - meia * k, y + para_dentro * aba * k)], fechada=True)
    for pontas in jp.pernas(0.0, 0.0, para_dentro, perna):
        f.prim(N_CONECTOR, "Linha", [(x + u * k, y + v * k) for u, v in pontas])


def _detalhes(f, peca: lpi.PecaPi, secao: secao_pi.SecaoPi, k: float) -> None:
    """Embaixo da seção, a alça na nervura, de lado, e o conector na junta, visto de cima; `k` leva à escala da seção."""
    a, t = peca.armado, f.t
    topo, x0 = f.caixa()[1] - 5.0 * t, 0.0
    if a.alca is not None:
        x0 = _detalhe_da_alca(f, a.alca, secao, a.dados.capa, x0, topo, k) + ENTRE_DETALHES * t
    if a.conector is not None and a.conector.espacamento > 0.0:
        _detalhe_do_conector(f, a.conector, secao.mesa, x0, topo, f.escala / ESCALA_CONECTOR)


def _titulo(f, texto: str, meio: float, topo: float) -> None:
    f.texto(pd.N_SUBTITULO, texto, (meio, topo), altura_mm=pd.SUBTITULO_MM)


def _detalhe_da_alca(f, a: ai.Alca, secao: secao_pi.SecaoPi, capa: float, x0: float, topo: float, k: float) -> float:
    """Devolve a direita dele."""
    t, h, meia = f.t, secao.altura, a.abertura / 2
    alem = 0.10
    largura = 2 * (meia + a.perna + alem)
    x0 += (pd.COTA_1 + 2.0) * t
    meio, y0 = x0 + largura * k / 2, topo - 4.0 * t - (h + ai.FORA) * k

    def p(x, y):
        return meio + x * k, y0 + y * k
    for y in (0.0, h - secao.mesa, h, *((h + capa,) if capa > 0.0 else ())):
        f.prim(pd.N_AUXILIAR if y in (h - secao.mesa, h + capa) and y != h else N_SECAO, "Linha", [p(-largura / 2, y), p(largura / 2, y)])
    fundo, alto = h - a.desce, h + ai.FORA
    for s in (-1.0, 1.0):
        f.prim(pd.N_ALCA, "Polilinha", [p(x, h + y) for x, y in ai.metade(a, s)])
    f.cota(p(-largura / 2, fundo), p(-largura / 2, h), (-1.0, 0.0), pd.COTA_1 * t, a.desce)
    f.cota(p(-largura / 2, h), p(-largura / 2, alto), (-1.0, 0.0), pd.COTA_1 * t, ai.FORA)
    for s in (-1.0, 1.0):
        f.cota(p(s * meia, 0.0), p(s * (meia + a.perna), 0.0), (0.0, -1.0), pd.COTA_1 * t, a.perna)
    _titulo(f, f"ALÇA {ALCAS}X", meio, topo)
    f.texto(N_COTA, f"ø{lpi._n(a.phi, 1)} A36 C={math.ceil(a.comprimento * 100 - 1e-6)}", p(0.0, 0.0)[:1] + (y0 - (pd.COTA_1 + 2.4) * t,))
    return x0 + largura * k


def _detalhe_do_conector(f, c: jp.Conector, mesa: float, x0: float, topo: float, k: float) -> None:
    t = f.t
    alcance = c.ancoragem * math.sqrt(0.5)
    meia = jp.CANTONEIRA[0] / 2 + alcance + 0.05
    meio, y0 = x0 + meia * k, topo - 4.0 * t - (alcance + 0.05) * k
    folga = jp.JUNTA / 2 * k
    for lado in (-1.0, 1.0):
        f.prim(N_SECAO, "Linha", [(meio - meia * k, y0 + lado * folga), (meio + meia * k, y0 + lado * folga)])
        _conector_em_planta(f, meio, y0 + lado * folga, lado, k, c.ancoragem)
    b, e = jp.CHAPINHA[0] / 2 * k, jp.CHAPINHA[1] / 2 * k
    f.prim(N_CONECTOR, "Polilinha", [(meio - b, y0 - e), (meio + b, y0 - e), (meio + b, y0 + e), (meio - b, y0 + e)], fechada=True)
    fundo = y0 - (alcance + 0.05) * k
    f.cota((meio - jp.CANTONEIRA[0] / 2 * k, fundo), (meio + jp.CANTONEIRA[0] / 2 * k, fundo), (0.0, -1.0), pd.COTA_1 * t, jp.CANTONEIRA[0])
    dx = jp.CANTONEIRA[0] / 2 - 0.03
    p0, p1 = (meio + dx * k, y0 + folga), (meio + (dx + alcance) * k, y0 + folga + alcance * k)
    f.cota(p0, p1, (math.sqrt(0.5), -math.sqrt(0.5)), 3.0 * t, math.ceil(c.ancoragem * 100 - 1e-6) / 100)
    _titulo(f, f"LIGAÇÃO DAS MESAS (PLANTA, 1:{ESCALA_CONECTOR})", meio, topo)
    f.texto(N_COTA, f"2 ø{lpi._n(jp.PHI, 1)} CA-50 A 45°", (meio, y0 + (alcance + 0.02) * k))
    _corte_do_conector(f, mesa, meio, f.caixa()[1] - 5.0 * t, f.escala / ESCALA_CORTE)


def _corte_do_conector(f, mesa: float, meio: float, topo: float, k: float) -> None:
    """As duas mesas de topo: as cantoneiras rentes à face de cima, a chapinha sobre as abas e os dois filetes."""
    t, (_c, aba, e), (_cc, largura, grossa), z = f.t, jp.CANTONEIRA, jp.CHAPINHA, jp.SOLDA
    y0 = topo - 4.0 * t - (mesa + grossa) * k                       # a face de baixo da mesa

    def p(x, y):
        return meio + x * k, y0 + y * k
    for s in (-1.0, 1.0):
        j, fim = jp.JUNTA / 2, jp.JUNTA / 2 + aba + 0.06
        f.prim(N_SECAO, "Polilinha", [p(s * fim, 0.0), p(s * j, 0.0), p(s * j, mesa), p(s * fim, mesa)])
        f.prim(N_CONECTOR, "Polilinha", [p(s * x, y) for x, y in ((j, mesa), (j + aba, mesa), (j + aba, mesa - e), (j + e, mesa - e), (j + e, mesa - aba),
                                                                  (j, mesa - aba))], fechada=True)
        meio_da_aba, r = mesa - e - (aba - e) / 2, jp.PHI / 2000.0
        for y in (meio_da_aba - r, meio_da_aba + r):
            f.prim(N_CONECTOR, "Linha", [p(s * (j + e), y), p(s * fim, y)])
        f.prim(N_CONECTOR, "Polilinha", [p(s * largura / 2, mesa), p(s * (largura / 2 + z), mesa), p(s * largura / 2, mesa + z)], fechada=True)
    f.prim(N_CONECTOR, "Polilinha", [p(-largura / 2, mesa), p(largura / 2, mesa), p(largura / 2, mesa + grossa), p(-largura / 2, mesa + grossa)], fechada=True)
    f.cota(p(-largura / 2, 0.0), p(largura / 2, 0.0), (0.0, -1.0), pd.COTA_1 * t, largura)
    _titulo(f, f"CORTE DA LIGAÇÃO (1:{ESCALA_CORTE})", meio, topo)


def _alca(peca: lpi.PecaPi) -> float:
    return peca.armado.dados.distancia_da_alca if peca.armado is not None else peca.posicao.comprimento / 5.0


def _dentro(planta, y: float) -> list:
    """Os trechos da reta y = constante dentro do painel recortado."""
    from shapely.geometry import LineString
    corte = planta.intersection(LineString([(planta.bounds[0], y), (planta.bounds[2], y)]))
    return [(g.coords[0], g.coords[-1]) for g in getattr(corte, "geoms", [corte]) if g.length > 1e-6]


def _secao(f, peca: lpi.PecaPi, secao: secao_pi.SecaoPi, topo: float, k: float) -> None:
    """A do painel alveolar, com a largura das nervuras embaixo e as telas."""
    posicao = peca.posicao
    pad._secao(f, posicao, topo, k)
    h, capa, b = secao.altura, min(posicao.capas), posicao.largura
    y0 = topo - (pd.COTA_1 + 3.4) * f.t - (h + capa) * k
    for eixo in secao.nervuras:
        f.cota(((eixo - secao.b_baixo / 2) * k, y0), ((eixo + secao.b_baixo / 2) * k, y0), (0.0, -1.0), pd.COTA_1 * f.t, secao.b_baixo)
    pad._cota_da_cadeia(f, (0.0, y0 + (h - secao.mesa) * k), (0.0, y0 + h * k), (-1.0, 0.0), secao.mesa)
    if peca.armado is None:
        return
    da_capa = peca.armado.dados.cobrimento_capa
    for y in (h - secao.mesa / 2, *((h + capa - da_capa,) if peca.armado.mesa.tela_capa else ())):
        f.prim(N_TELA, "Linha", [(FORA_DA_TELA * k, y0 + y * k), ((b - FORA_DA_TELA) * k, y0 + y * k)])


def _notas_da_forma(peca: lpi.PecaPi, secao: secao_pi.SecaoPi, esperas=None) -> list[str]:
    posicao = peca.posicao
    notas = [f"Nervuras de {pd._cm(secao.b_baixo)} cm embaixo e {pd._cm(secao.b_cima)} cm junto da mesa.",
             pad.nota_da_capa([peca.capa])]
    corte = posicao.secao.largura - posicao.largura
    if corte > 1e-3:
        notas.append(f"Fôrma de {pd._cm(posicao.secao.largura)} cm com a mesa fechada em {pd._cm(posicao.largura)} cm, igual dos dois lados.")
    if peca.armado is None:
        return [*notas, f"PAINEL NÃO ATENDE: {peca.falha}." if peca.falha else f"PAINEL NÃO VERIFICADO: {peca.motivo}."]
    a, m = peca.armado, peca.armado.mesa
    comprimento, largura = posicao.comprimento - 2 * FORA_DA_TELA, posicao.largura - 2 * FORA_DA_TELA
    notas += [f"Quatro alças, a {pd._cm(_alca(peca))} cm das pontas, sobre as nervuras; {pal.kgf(a.alca_kn)} kgf em cada uma.",
              *_notas_do_icamento(a), *_notas_do_conector(peca), *_notas_das_esperas(esperas),
              f"Tela da mesa: {m.tela}, {pd._cm(largura)} × {pd._cm(comprimento)} cm, no meio dos {pd._cm(secao.mesa)} cm da mesa."]
    if m.tela_capa:
        notas.append(f"Tela da capa, no local: {m.tela_capa}, em cima, com cobrimento de {pd._cm(a.dados.cobrimento_capa)} cm.")
    if peca.contraflecha > 0.0:
        notas.append(f"Contraflecha de {pd._cm(peca.contraflecha)} cm na fôrma.")
    if not peca.ok:
        notas.append(f"PAINEL NÃO ATENDE: {peca.texto_da_falta}.")
    fora = dict.fromkeys(f"{laje} ({p.motivo})" for laje, p in peca.paineis if p.motivo)
    if fora:
        notas.append(f"ATENÇÃO: NÃO VERIFICADO na {'; na '.join(fora)}.")
    return notas


def _notas_do_icamento(a: pp.PainelArmado) -> list[str]:
    if a.alca is None:
        return [f"ALÇA {lpi.texto_da_alca(a)}."]
    return [f"Alça: {lpi.texto_da_alca(a)}. Não usar CA-25, CA-50 ou CA-60 na alça.",
            f"Içar com os quatro cabos a {lpi._n(a.alca.angulo, 0)}° ou mais do painel e com a mesma força (balancim ou polia).",
            "Calços de estoque e transporte embaixo das alças. Cortar as alças depois da montagem" + (", antes da capa." if a.dados.capa > 0.0 else ".")]


def _notas_do_conector(peca: lpi.PecaPi) -> list[str]:
    c = peca.armado.conector
    if c is None:
        return []
    if c.espacamento <= 0.0:
        return [f"CONECTOR DAS MESAS {lpi.texto_do_conector(peca.armado)}."]
    xs = _conectores(peca)

    def chapa(medidas):
        return " × ".join(lpi._n(m * 1000, 0) for m in medidas)
    return [f"Conectores das mesas: {lpi.texto_do_conector(peca.armado)}, soldados na cantoneira A36 L{lpi._n(jp.CANTONEIRA[1] * 1000, 0)} × {lpi._n(jp.CANTONEIRA[2] * 1000, 0)} de {pd._cm(jp.CANTONEIRA[0])} cm;",
            f"o primeiro a {pd._cm(jp.DA_PONTA)} cm da ponta e os outros a cada {lpi._n((xs[1] - xs[0]) * 100, 1)} cm. Solda de cada barra para {pal.kgf(jp.FORCA_DA_PERNA)} kgf.",
            f"Na obra, chapa A36 de {chapa(jp.CHAPINHA)} mm com filete E70 de {lpi._n(jp.SOLDA * 1000, 0)} mm nas duas bordas compridas, sobre as cantoneiras.", *_no_recorte(peca, xs)]


def _esperas_em_planta(f, posicao, esperas) -> None:
    """PRE.23u: as barras que saem da mesa nas duas pontas, com o gancho deitado."""
    if esperas is None or esperas.motivo:
        return
    for lado, x in ((-1.0, 0.0), (1.0, posicao.comprimento)):
        for lugar in esperas.lugares:
            y = lugar - lado * ponta_pi.DESVIO
            fim = x + lado * esperas.na_cinta
            f.prim(N_TELA, "Polilinha", [(x - lado * esperas.na_mesa, y), (fim, y), *([(fim, y - lado * esperas.dobra)] if esperas.dobra else [])])


def _notas_das_esperas(esperas) -> list[str]:
    if esperas is None:
        return []
    if esperas.motivo:
        return [f"BARRAS DAS PONTAS DA MESA NÃO DETALHADAS: {esperas.motivo}."]
    ys = [round(y, 3) for y in esperas.lugares]

    def nos(sinal):
        return " e ".join(", ".join(pd._cm(y + sinal * ponta_pi.DESVIO) for y in ys).rsplit(", ", 1))
    return [f"Esperas em cada ponta: {esperas.n} ø {lpi._n(ponta_pi.PHI, 0)} CA-50, no meio da mesa, {pd._cm(esperas.na_mesa)} cm nela e {pd._cm(esperas.na_cinta)} cm para fora"
            + (", com gancho deitado;" if esperas.dobra else ";"),
            f"da borda de baixo da planta, a {nos(1.0)} cm na ponta esquerda e a {nos(-1.0)} cm na direita."]


def _no_recorte(peca: lpi.PecaPi, xs) -> list[str]:
    postos, c = peca.conectores, peca.posicao.comprimento
    if not postos.mudou:
        return []
    fora = sorted({round(min(x, c - x), 3) for x, _y, _d in postos.lugares if min(abs(x - v) for v in xs) > 1e-6})
    onde = f" Os que mudam de lugar ficam a {' e '.join(pd._cm(v) for v in fora)} cm da ponta mais perto." if fora else ""
    falta = "" if postos.ok else " CONECTOR SOBRECARREGADO JUNTO DELE: NÃO ATENDE."
    return [f"Junto do recorte ou do furo, seguir a planta: {len(postos.lugares)} conectores no painel.{onde}{falta}"]


def _a_esquerda(d, objetos, f, k: float) -> None:
    """A fôrma ao lado da armadura, com o topo logo abaixo da linha do título da peça."""
    caixa = f.caixa()
    titulo = next(o.anotacao for o in d.objetos if o.nivel == pdt.N_TITULO)
    dx = pdt.caixa_de(d.objetos, d.m)[0] - vpd.COLUNA * d.m - caixa[2] * k
    dy = titulo.pontos[0][1] - 0.45 * d.m - caixa[3] * k
    for o in objetos:
        alvo = o.primitiva if o.primitiva is not None else o.anotacao
        alvo.pontos = [(x * k + dx, y * k + dy) for x, y in alvo.pontos]
        if o.primitiva is not None and o.primitiva.raio:
            o.primitiva.raio *= k
    x0, y0 = titulo.pontos[0]
    for o in d.objetos:                                      # o título e, na mesma linha, o «2X» das peças iguais
        a = o.anotacao
        if a is not None and a.pontos[0][1] == y0 and a.altura_texto == titulo.altura_texto:
            a.pontos = [(a.pontos[0][0] - x0 + dx, y0)]
    d.objetos += objetos


# --- armadura de uma nervura ---------------------------------------------------------------------------------------------
class _Nervura(vpd._Prancha):
    """A nervura com a mesa que colabora, como viga; as quantidades valem as duas."""

    def __init__(self, d, armado: pp.PainelArmado, com_estribos: bool):
        v, s = armado.viga, armado.viga.secao
        comprimento = armado.dados.comprimento
        # as barras de cima ficam dentro do estribo, que tem a largura de baixo da nervura
        viga = replace(v, secao=replace(s, cima=s.alma))
        trecho = SimpleNamespace(s0=0.0, s1=comprimento, v0=0.0, v1=s.h, area=0.0, poligono=s.contorno)
        super().__init__(d, SimpleNamespace(
            peca=SimpleNamespace(nome="", comprimento=comprimento, dentes=(None, None), trechos=(trecho,)),
            armada=SimpleNamespace(dados=viga, baixo=armado.baixo, cima=armado.cima, pele=None, construtivas=(), mesas=(), faixas=armado.faixas,
                                   pontas=armado.pontas, estribo_mm=armado.estribo_mm)), com_estribos)
        self.vezes = NERVURAS
        self.estribo_ate = v.altura if armado.estribo_na_capa else s.h

    def _detalhe(self, *args):
        """As pontas na escala da seção: a nervura é baixa."""
        da_elevacao, self.k = self.k, 100.0 / self.d.S
        try:
            return super()._detalhe(*args)
        finally:
            self.k = da_elevacao


def _armadura(d, peca: lpi.PecaPi, com_estribos: bool, esperas=None) -> dict:
    """Devolve os dados de «Ferros em 3D»."""
    a = peca.armado
    nervura = _Nervura(d, a, com_estribos)
    nervura.desenhar(peca.nome, peca.posicao.quantidade)
    modelo_3d = p3.dados(nervura, NERVURAS, peca, secao_pi.ler(peca.posicao.secao.contorno).cortada(peca.posicao.largura), FORA_DA_TELA)
    titulo = next(o.anotacao for o in d.objetos if o.nivel == pdt.N_TITULO)
    d.texto(pdt.N_INDICACAO, f"ARMADURA DE CADA NERVURA (ESCALA 1:{d.E}, SEÇÕES E PONTAS 1:{d.S})", (0.0, titulo.pontos[0][1] / d.m), vpd.SUB)
    _espera_extraida(d, nervura, esperas)
    _notas(d, a)
    return modelo_3d


def _espera_extraida(d, nervura, x) -> None:
    """PRE.23u: a barra da ponta da mesa, com a quantidade das duas pontas."""
    if x is None or x.motivo:
        return
    reta, dobra = x.na_mesa + x.na_cinta, math.ceil((x.dobra + ponta_pi.PHI / 2000.0) * 100 - 1e-6) if x.dobra else 0
    pos = nervura.pos(ponta_pi.PHI, math.ceil(x.comprimento * 100 - 1e-6), "espera", x.na_mesa, x.na_cinta, dobra)
    y = pdt.caixa_de(d.objetos, d.m)[1] / d.m - 1.0
    d.texto(pdt.N_INDICACAO, "ESPERAS DAS PONTAS DA MESA (PLANTA)", (0.0, y), vpd.SUB)
    k = 100.0 / d.S
    x1, yy = reta * k, y - 0.7 - x.dobra * k
    with d.no_conjunto(f"N{pos.numero}"):
        pontos = [(0.0, yy), (x1, yy), *([(x1, yy + x.dobra * k)] if dobra else [])]
        arcos = [[1, da.RAIO_DA_DOBRA * ponta_pi.PHI / 1000.0 * k]] if dobra else []
        d.ferro(Ferro(pontos=pontos, bitola=pos.phi, aco=pos.aco, marca=pos.numero, quantidade=2 * x.n, tipo="reto", comprimento_cm=pos.comprimento, arcos=arcos))
        d.texto(pdt.N_TEXTOS, f"{math.ceil((reta + (ponta_pi.PHI / 2000.0 if dobra else 0.0)) * 100 - 1e-6)}", (x1 / 2, yy + 0.08), vpd.T)
        if dobra:
            d.texto(pdt.N_TEXTOS, str(dobra), (x1 + 0.1, yy + x.dobra * k / 2 - vpd.T / 2), vpd.T)
        d.palavras(pdt.N_TEXTOS, [str(2 * x.n), f"N{pos.numero}", pdt.palavras_bitola(pos.phi), f"C={pos.comprimento}"], (0.0, yy - 0.09 - vpd.T), vpd.T)


def _notas(d, a: pp.PainelArmado) -> None:
    c = a.dados

    def n(v, casas=1):
        return lpi._n(v, casas)
    menos, mais = nb.TOLERANCIA_SECAO
    linhas = [f"Armadura de uma nervura; as quantidades com {NERVURAS}x valem as duas do painel.",
              f"Concreto: fck {n(c.fck)} MPa; no saque e transporte {n(c.fck_saque)} MPa; no içamento e na montagem {n(c.fck_levantamento)} MPa.",
              f"Aço: CA-50 e CA-60 (ø 5 e telas); cobrimento {n(c.cobrimento * 100)} cm.",
              f"Tolerâncias: comprimento ± {n(nb.tolerancia_comprimento(c.comprimento))} mm; seção {n(menos)} e + {n(mais)} mm."]
    if c.capa > 0.0:
        linhas.append(f"Capa no local com {n(c.capa * 100)} cm e fck {n(c.fck_capa)} MPa"
                      + (", com os estribos do painel dentro dela." if a.estribo_na_capa else "."))
        linhas.append("Face de cima do painel rugosa, com 0,5 cm a cada 3 cm, limpa e molhada antes da concretagem.")
    y0 = pdt.caixa_de(d.objetos, d.m)[1]
    for k, linha in enumerate(linhas):
        d.texto(pdt.N_TEXTOS, linha, (0.0, y0 / d.m - 0.6 - 0.36 * k), vpd.T)
