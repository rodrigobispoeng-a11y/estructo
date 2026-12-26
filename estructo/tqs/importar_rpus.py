"""VI.10d2b: as RPUs do Editor de Lajes Protendidas do TQS (EAGLPRO) entram no pavimento importado.

Fonte: os binários da planta, lidos por `estructo.tqs.rpu_dat` (índice ``FOR<nnnn>.RPP`` + ``RPU-<nnnn>.DAT``). Só
entram campos conferidos com as listagens de perdas (ver ``docs/inventario/TQS-RPU-DAT.md``) e as hipóteses de D-1261,
marcadas abaixo. As RTE vêm dos polígonos do índice, com a divisão de esforços gravada em cada RPU (pedido do Eng.
Rodrigo de 07/12/2026: elas definem a parcela dos esforços que cada RPU absorve). Os cabos em planta não vêm do TQS:
saem de «Gerar todos» do editor depois do processamento global, com o número da RPU, como no EAGLPRO.

Unidades: o TQS grava cm; o modelo usa m (o perfil da RPU fica em cm, como o editor guarda).
"""
from __future__ import annotations

import math
import re
import statistics
from pathlib import Path

from estructo.geometria.poligonos import ponto_no_poligono
from estructo.modelo.protensao_lajes import RegiaoProtensaoUniforme, RegiaoTransferenciaEsforcos, comprimento
from estructo.tqs.rpu_dat import (V_ALTURA, V_P0, V_YCG, EntradaRPP, ErroRPU, RegistroRPU, leitura_dos_momentos, ler_pavimento,
                                  planta_atual)

CM = 0.01
_DIRECAO = {1: "Principal", 2: "Secundária"}


def _perfil(reg: RegistroRPU) -> list[tuple[float, float, float]]:
    """(x cm, z cm, θ graus) do cabo, como `RegiaoProtensaoUniforme.perfil`.

    HIPÓTESE (D-1261): z = CG da seção no ponto (vetor 40, medido do fundo) + excentricidade; θ pela diferença central
    entre os pontos vizinhos (o TQS não grava a tangente num campo conferido)."""
    xs, es, ycg = reg.x, reg.excentricidade, reg.vetor(V_YCG)
    # VI.10b3e (D-1665): o TQS mede o CG do fundo da seção DO PONTO; o Estructo mede z do fundo mais baixo da RPU.
    # Onde a altura muda por trecho (vetor 36: OBRA-3 Superior RPU 2 com 50 e 30 cm), o fundo do trecho mais baixo
    # sobe a diferença de altura (HIPÓTESE: topos alinhados, como laje e viga no mesmo nível)
    hs = reg.vetor(V_ALTURA) if hasattr(reg, "vetor") else ()
    if len(hs) == len(xs) and hs:
        h_max = max(hs)
        zs = [y + e + (h_max - h) for y, e, h in zip(ycg, es, hs)]
    else:
        zs = [y + e for y, e in zip(ycg, es)]
    n = len(xs)
    saida = []
    for i in range(n):
        a, b = max(i - 1, 0), min(i + 1, n - 1)
        dx = xs[b] - xs[a]
        th = math.degrees(math.atan((zs[b] - zs[a]) / dx)) if dx > 1e-9 else 0.0
        saida.append((round(xs[i], 3), round(zs[i], 4), round(th, 5)))
    return saida


def rpu_do_tqs(entrada: EntradaRPP, reg: RegistroRPU) -> RegiaoProtensaoUniforme:
    """A RPU do Estructo a partir da entrada do índice e do registro vivo.

    Eixo do .RPP no centro da faixa (conferido: o meio do eixo cai no centro dos 4 cantos do registro) → alinhamento
    «Central». Lado −1 da listagem de perdas → «Ativa à direita» (fim do eixo); +1 → «Ativa à esquerda» (D-1268,
    conferido na listagem: com −1 a acomodação e os ângulos de desvio partem do último ponto do perfil; substitui a
    hipótese invertida da D-1261). VI.10b3e: com a força do TQS (`_com_forca_do_tqs`)."""
    rpu = RegiaoProtensaoUniforme(
        nome=f"RPU {entrada.numero}",
        pontos=[(round(x * CM, 4), round(y * CM, 4)) for x, y in entrada.eixo],
        largura=round(entrada.largura * CM, 4),
        alinhamento="Central",
        ancoragem="Ativa à direita" if reg.lado_ativo < 0 else "Ativa à esquerda",
        direcao=_DIRECAO.get(entrada.direcao, "Principal"),
        numero_cabos=int(reg.num_cabos),
        cordoalhas_por_cabo=max(int(reg.cordoalhas_por_cabo), 1),
        perfil=_perfil(reg) if reg.num_pontos >= 2 else [],
        descricao="importada do TQS (EAGLPRO)",
    )
    _com_forca_do_tqs(rpu, reg)
    return rpu


TF = 9.80665            # kN por tf


def _com_forca_do_tqs(rpu: RegiaoProtensaoUniforme, reg: RegistroRPU) -> None:
    """VI.10b3e (D-1664): a força que o EAGLPRO gravou no registro vivo.
    - perda diferida = 1 − P∞/P(t = 0), a média dos pontos (o vetor P∞ é a fração constante do P0 em todos os pontos:
      0,850000 no EST-LAJE-PROT, D-1271; 0,890 na OBRA-3);
    - «Pinf» do painel por cabo = força total ÷ cabos (o `forca_total` do registro, P∞ por cordoalha × cordoalhas ×
      cabos), a força única da elevação (D-1271);
    - P∞(x) por cabo e a excentricidade nos pontos do perfil, para o hiperestático (o «ENGAST» do TQS usa as do ponto; D-2999).
    Valem enquanto a RPU não muda (`protensao_lajes.forca_do_tqs`)."""
    from estructo.modelo import protensao_lajes as pl
    p0, pinf, xs = reg.p0, reg.p_infinito, reg.x
    razoes = [b / a for a, b in zip(p0, pinf) if a > 1e-9]
    if razoes:
        rpu.perda_estimada = round(1.0 - sum(razoes) / len(razoes), 4)
    n = max(int(reg.num_cabos), 1)
    if reg.forca_total > 0 or (len(xs) >= 2 and len(pinf) == len(xs)):
        rpu.forca_tqs = {"p": round(reg.forca_total * TF / n, 4),
                         "x": [round(x * CM, 4) for x in xs] if len(pinf) == len(xs) else [],
                         "pinf": [round(v * TF / n, 4) for v in pinf] if len(pinf) == len(xs) else []}
        es = reg.excentricidade
        if len(pinf) == len(xs) == len(es):       # D-2999: o CG do TQS (T com a mesa da RPU) não é o da seção do Estructo
            rpu.forca_tqs["e"] = [round(v * CM, 6) for v in es]
        rpu.forca_tqs["assinatura"] = pl.assinatura_da_forca(rpu)


def _ponto_no_eixo(pontos, frac: float):
    total = sum(math.dist(a, b) for a, b in zip(pontos, pontos[1:]))
    alvo = frac * total
    for a, b in zip(pontos, pontos[1:]):
        L = math.dist(a, b)
        if alvo <= L or (a, b) == (pontos[-2], pontos[-1]):
            t = alvo / L if L > 1e-12 else 0.0
            return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        alvo -= L
    return pontos[-1]


def espessura_sob_a_rpu(pavimento, rpu: RegiaoProtensaoUniforme) -> float | None:
    """Espessura (m) da laje do pavimento sob o eixo da RPU: a primeira que contém um dos pontos do eixo a 50, 25, 75,
    10 e 90 % do comprimento (o meio pode cair num furo ou numa viga); None se nenhuma contém."""
    pts = rpu.pontos
    if len(pts) < 2:
        return None
    lajes = [l for l in getattr(pavimento, "lajes", []) or [] if len(getattr(l, "contorno", None) or []) >= 3]
    for frac in (0.5, 0.25, 0.75, 0.1, 0.9):
        p = _ponto_no_eixo(pts, frac)
        for laje in lajes:
            if ponto_no_poligono(p, laje.contorno) != "fora":
                return float(laje.espessura)
    return None


def altura_da_rpu(rpu: RegiaoProtensaoUniforme, reg: RegistroRPU, pavimento) -> None:
    """«Altura da laje na RPU» (LP.3c2) a partir da altura gravada no registro do TQS, quando difere da espessura da
    laje sob a RPU. Na OBRA-4 o TQS grava 22 cm (mesa 12) em RPUs de laje PavPlus de 20/10 (VI.10d5d, D-1515: altura
    dada no editor; o LDF só tem 20).

    VI.10d5i (D-1611): a altura vale só nos TRECHOS em que o TQS a usou, pela altura da seção gravada ponto a ponto
    (vetor 36): na OBRA-4 a RPU 24 do TIPO_01 tem 50 cm nos primeiros 11 m e 20 cm no resto (antes, 50 cm na RPU
    inteira levava o cabo a 41 cm numa laje de 20). RPU sem laje embaixo (RPU lançada sobre uma viga, COBERTURA RPU 1:
    100 e 115 cm) toma a altura de cada trecho do TQS, porque o corte não acha seção. Sem o perfil gravado, a altura
    vale na RPU inteira, como antes."""
    h = reg.altura * CM
    e = espessura_sob_a_rpu(pavimento, rpu)
    if h <= 0:
        return
    trechos = _trechos_da_altura(reg, comprimento(rpu))
    if not trechos:
        if e is not None and abs(h - e) > 0.005:
            rpu.alturas = [(0.0, round(comprimento(rpu), 4), round(h, 4))]
        return
    if e is None:
        rpu.alturas = [(round(a, 4), round(b, 4), round(hh, 4)) for a, b, hh in trechos if hh > 0]
        return
    if abs(h - e) <= 0.005:
        return
    # VI.10b3e (D-1665): todo trecho cuja altura difere da laje sob a RPU (antes, só os da altura do registro: o
    # trecho de 30 cm da OBRA-3 Superior RPU 2, sobre a viga V902 30×30, ficava com a laje de 16 cm do corte)
    rpu.alturas = [(round(a, 4), round(b, 4), round(hh, 4)) for a, b, hh in trechos if abs(hh - e) > 0.005]


def _trechos_da_altura(reg: RegistroRPU, comprimento_m: float) -> list[tuple[float, float, float]]:
    """(s0, s1, h) em m dos trechos de mesma altura da seção gravada ponto a ponto no registro (vetor 36); o limite de
    dois trechos fica no meio entre os pontos vizinhos, as pontas em 0 e no comprimento da RPU. Vazio sem perfil."""
    from estructo.tqs.rpu_dat import V_ALTURA
    if not hasattr(reg, "vetor"):
        return []
    xs, hs = reg.x, reg.vetor(V_ALTURA)
    if not xs or len(hs) != len(xs):
        return []
    trechos: list[list[float]] = []
    for i, (x, hh) in enumerate(zip(xs, hs)):
        hh = round(hh * CM, 4)
        if trechos and abs(trechos[-1][2] - hh) <= 0.005:
            continue
        corte = 0.0 if i == 0 else 0.5 * (xs[i - 1] + x) * CM
        if trechos:
            trechos[-1][1] = corte
        trechos.append([corte, comprimento_m, hh])
    return [tuple(t) for t in trechos]


def rtes_do_tqs(indice, rpus_por_numero: dict[int, RegiaoProtensaoUniforme]
                ) -> tuple[list[RegiaoTransferenciaEsforcos], list[str]]:
    """As RTE do índice: contorno do polígono (m) e divisão {id da RPU: %} pelo valor que cada RPU viva grava para o
    polígono (fração; 1,0 = 100 %).

    Conferido na OBRA-4 (TIPO_01, 4 RTE): cada polígono contém por inteiro o eixo da RPU que grava 1,0 para ele e
    nenhuma outra. HIPÓTESES (D-1261): marca 1 do polígono = RTE apagada (na OBRA-4 só aparece em plantas cujas RPUs
    da RTE estão todas apagadas); ângulo de projeção 0 (não achado nos campos do polígono). RTE sem RPU viva na
    divisão não entra, com aviso; divisão que não soma 100 % entra como está (a consistência do editor acusa)."""
    rtes, avisos = [], []
    for k, pol in enumerate(indice.poligonos):
        nome = f"RTE {k + 1}"
        if pol.marca:
            continue
        divisao = {}
        for e in indice.rpus:
            frac = e.nas_regioes[k] if k < len(e.nas_regioes) else 0.0
            rpu = rpus_por_numero.get(e.numero)
            if frac and rpu is not None:
                divisao[rpu.id] = round(100.0 * frac, 6)
        if not divisao:
            avisos.append(f"{nome} do TQS sem RPU viva na divisão de esforços: não importada")
            continue
        contorno = []
        for x, y in pol.pontos:          # o TQS pode fechar o polígono repetindo o 1.º ponto (RTE 2 do TIPO_01)
            q = (round(x * CM, 4), round(y * CM, 4))
            if not contorno or q != contorno[-1]:
                contorno.append(q)
        if len(contorno) > 1 and contorno[-1] == contorno[0]:
            contorno.pop()
        rtes.append(RegiaoTransferenciaEsforcos(
            nome=nome, contorno=contorno,
            angulo_projecao=0.0, divisao=divisao, descricao="importada do TQS (EAGLPRO)"))
    return rtes, avisos


def hiperestatico_na_grelha(pasta: str | Path) -> bool | None:
    """D-2599: a grelha da planta no TQS (FOR<nnnn>[M].GRE) tem o caso «Hiperestático de protensão» (o bloco «ENGAST»)?
    None sem a grelha na pasta."""
    grelhas = [f for f in Path(pasta).iterdir() if f.is_file() and f.name.upper().startswith("FOR")
               and f.suffix.upper() == ".GRE"]
    if not grelhas:
        return None
    return any(re.search(rb"^ENGAST", f.read_bytes(), re.M) is not None for f in grelhas)


def criterios_sem_hiperestatico(ed, edificio) -> list:
    """D-2599: os critérios que tiram o hiperestático das RPUs do cálculo, só para COMPARAR com um TQS que não o calculou
    em nenhuma planta com RPU (OBRA-10, V22: nem as grelhas nem o pórtico têm o caso). Vazio nos outros casos. A importação do
    programa não usa isto: lá o hiperestático fica, e `importar_rpus` avisa."""
    from estructo.lajes.hiperestatico import CRITERIO_GRELHA, CRITERIO_PORTICO
    from estructo.modelo import Criterio
    com_rpu = {p.nome for p in edificio.pavimentos if getattr(p, "rpus", None)}
    tem = [hiperestatico_na_grelha(p.ldf.parent) for p in ed.plantas if p.nome in com_rpu and p.ldf is not None]
    if not tem or any(t is not False for t in tem):
        return []
    return [Criterio(c, "Não", "edifício", edificio.id, "TQS: grelhas sem o caso do hiperestático (D-2599)")
            for c in (CRITERIO_PORTICO, CRITERIO_GRELHA)]


ACOMODACOES_MM = tuple(range(0, 16))      # D-2669: valores experimentados (o critério do TQS é em mm inteiros)
ERRO_ACEITO_P0 = 0.015                    # fração: a força do TQS reproduzida


def acomodacao_do_tqs(pares) -> float | None:
    """D-2669: a acomodação da ancoragem (mm) que reproduz a força em t = 0 gravada pelo TQS ao longo do cabo (vetor 33), com
    o atrito e a força do macaco do programa. `pares`: (RegiaoProtensaoUniforme, RegistroRPU). Só entram as RPUs de altura e CG
    constantes, em que o perfil do cabo sai direto da excentricidade. None quando nenhum valor reproduz a força."""
    from estructo.lajes import elevacao_rpu as el
    cabos = []
    for rpu, reg in pares:
        cg, altura = reg.vetor(V_YCG), reg.vetor(V_ALTURA)
        if len(reg.x) < 8 or max(cg) - min(cg) > 0.05 or max(altura) - min(altura) > 0.05 or not reg.num_cabos:
            continue
        cabos.append(([q / 100.0 for q in reg.x], [c + e for c, e in zip(cg, reg.vetor(1))], rpu.ancoragem,
                      el.area_por_cabo(rpu), el.forca_por_cabo(rpu)[0], [q * TF / reg.num_cabos for q in reg.vetor(V_P0)]))
    if not cabos:
        return None

    def erro(mm: float) -> float:
        por_rpu = []
        for x, z, ancoragem, area, p0, tqs in cabos:
            _pa, pe, *_ = el.forca_imediata(x, z, p0, ancoragem, area, acomodacao_mm=float(mm))
            por_rpu.append(statistics.median(abs(e - t) / t for e, t in zip(pe, tqs) if t > 0.0))
        return statistics.fmean(por_rpu)

    menor, mm = min((erro(q), q) for q in ACOMODACOES_MM)
    return float(mm) if menor <= ERRO_ACEITO_P0 else None


def criterios_das_rpus(ed, edificio) -> list:
    """Os critérios do EAGLPRO que o TQS usou nas RPUs da obra, tirados dos resultados gravados (o arquivo de critérios é
    cifrado e não é lido): «momento positivo» e «momento negativo» pelas tensões (D-2668) e a acomodação da ancoragem pela
    força em t = 0 (D-2669). Só os que têm leitura clara."""
    from estructo.modelo import Criterio
    vivas, pares = [], []
    rpus = {p.nome: {r.nome: r for r in p.rpus} for p in edificio.pavimentos if getattr(p, "rpus", None)}
    for planta in ed.plantas:
        if planta.nome not in rpus or planta.ldf is None:
            continue
        try:
            regs = ler_pavimento(planta.ldf.parent, planta_atual(planta.ldf.parent))[1]
        except (OSError, ValueError, ErroRPU):          # `importar_rpus` já avisou
            continue
        vivas += regs
        pares += [(rpus[planta.nome][nome], r) for r in regs if (nome := f"RPU {r.numero}") in rpus[planta.nome]]
    saida = [Criterio(f"lajes_prot_momento_{sinal}", valor, "edifício", edificio.id, "TQS: tensões das RPUs (D-2668)")
             for sinal, valor in leitura_dos_momentos(vivas).items()]
    acomodacao = acomodacao_do_tqs(pares)
    if acomodacao is not None:
        saida.append(Criterio("lajes_prot_acomodacao", acomodacao, "edifício", edificio.id,
                              "TQS: força em t = 0 das RPUs (D-2669)"))
    return saida


def importar_rpus(edificio, pastas: dict[str, Path]) -> list[str]:
    """Na importação pela pasta do TQS: as RPUs vivas de cada planta (`pastas`: id do pavimento → pasta da planta)
    entram em `pavimento.rpus` e as RTE em `pavimento.rtes` (o pavimento não é marcado protendido: ver abaixo). Os cabos em planta NÃO vêm: como no TQS,
    saem de «Gerar todos» do editor depois do processamento global (as alturas deles dependem da elevação). Planta sem
    RPU: nada.
    Arquivos ilegíveis: a planta fica sem RPUs, com aviso; as outras seguem."""
    avisos: list[str] = []
    for pav in edificio.pavimentos:
        pasta = pastas.get(pav.id)
        if pasta is None or not Path(pasta).is_dir():
            continue
        planta = planta_atual(pasta)
        if planta is None:
            continue
        dat = f"RPU-{planta:04d}.DAT"
        try:
            indice, vivas = ler_pavimento(pasta, planta)
        except (OSError, ValueError, ErroRPU) as erro:
            avisos.append(f"{pav.nome}: RPUs do TQS não lidas ({dat}: {erro})")
            continue
        entradas = {e.numero: e for e in indice.rpus}
        novas = []
        por_numero = {}
        for reg in vivas:
            rpu = rpu_do_tqs(entradas[reg.numero], reg)
            altura_da_rpu(rpu, reg, pav)
            pav.rpus.append(rpu)
            novas.append(rpu)
            por_numero[reg.numero] = rpu
        rtes, avisos_rte = rtes_do_tqs(indice, por_numero)
        pav.rtes.extend(rtes)
        avisos += [f"{pav.nome}: {a}" for a in avisos_rte]
        if novas:
            # o pavimento NÃO é marcado protendido aqui: a marca troca o fck das vigas e lajes da planta
            # (`Edificio.fck_protendidos`); quem decide é o engenheiro (a consistência do editor avisa)
            avisos.append(f"{pav.nome}: {len(novas)} RPU(s) e {len(rtes)} RTE(s) do TQS trazidas para o editor de lajes "
                          f"protendidas ({dat}; cabos pelo «Gerar todos» do editor)")
            if hiperestatico_na_grelha(pasta) is False:
                avisos.append(f"{pav.nome}: o TQS processou a grelha sem o hiperestático de protensão das RPUs; o Estructo o "
                              "calcula, e os esforços mudam em relação aos do TQS (D-2599)")
    return avisos
