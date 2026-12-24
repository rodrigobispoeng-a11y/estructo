"""Edifício de teste para as rodadas de validação contra o TQS V26 (pedido do Eng. Rodrigo, 29/11/2026 00h42: «vamos
criar um edifício específico para testes»).

O mesmo modelo é calculado pelos dois programas: ele é montado no Estructo, enviado pela ponte (`estructo.tqs.ida` e
`tools/tqs_ponte/montar_no_tqs.py`), processado no TQS e comparado. Junta num edifício só os casos que dependem do TQS
(roteiro do CT-D4, CT-D6, estabilidade global com P-Δ, vigas pela grelha), em partes:

- Parte 1 (este arquivo): malha 5 × 3 a cada 5 m do CT-D4, Fundação e 7 plantas (Piso 1 a Piso 3, Tipo com 4
  repetições, Cobertura) de 3,00 m, 24 m de altura. Piso 1 em laje lisa de 20 cm sem vigas internas (P7, P8 e P9 no
  meio da laje); demais plantas com vigas 15/50 na malha, laje maciça de 12 cm e uma viga 15/40 em x = 7,5 que cruza
  a de y = 5 fora de pilar (no cruzamento em X a V9 apoia na V5, apoio escolhido no Estructo; com `--d991`, sem
  escolha, para conferir a regra D-991 do TQS). Pilares 30 × 30 até o Piso 3 e 25 × 25 no Tipo e na
  Cobertura (no TQS, γz 1,17/1,19; no Estructo passa de 1,3 e os pilares param sem P-Δ: é um dos achados); P6 pilar-parede 20 × 200 (CT-D4, Mz com
  vento em y). Com `--l-u`, P1 em L e P5 em U (CT-D6, rodada própria: a G7 do Estructo ainda recusa pilar
  assimétrico). Cargas 0,20 tf/m² permanente e 0,30 tf/m² acidental em todas as lajes, valores redondos em tf/m²
  para o LDF do TQS (que escreve duas casas) não esconder diferença. Vento NBR 6123 (V0 30 m/s, categoria IV, classe A, S1 = S3 = 1) nos 4 ângulos, com Ca
  digitado (1,30 em y, 1,00 em x: VALORES DE TESTE, iguais nos dois programas, não tirados dos gráficos) e sem
  excentricidade; ações horizontais ligadas.
- Parte 2 (`--parte2`): Piso 2 em laje lisa nervurada (fôrma de teste 60 × 60 h 25, capa 5) com capitéis nos pilares
  internos, um furo e um shaft.
- Parte 3 (`--parte3`, S.5; `--blocos-trelicada` põe os blocos de EPS de 1,20 m na treliçada, S.5d3): no Piso 3, painéis
  de 5 × 5 m em treliçada unidirecional (vigotas em x no L1 e em y no
  L2; TR12, enchimento de 12 cm no intereixo de 42 cm, capa de 4 cm) e em PavPlus (L5: fôrma Impacto 10+10 com capa
  de 10 cm, a nervurada do catálogo do fabricante, S.5c); os outros painéis continuam maciços.
- Roteiro (`--roteiro`, com `--parte2` e `--parte3`; fechamento do CT-D4, 05/12/2026): as medidas que faltavam do
  roteiro `docs/validacao/casos/ROTEIRO-CT-D4-EDIFICIO-UNICO.md` (seção 2). Capitéis do Piso 2 de 2,20 (P7), 1,60
  (P8) e 2,20 deslocado 0,30 em +x (P9), para a regra das linhas da grelha no capitel (D-99); furo de 0,60 × 1,20 que
  corta nervuras no Piso 2; furo de 0,20 × 0,20 a 0,30 da face direita do P8 no Piso 1, para a punção (roteiro 5.7);
  shaft de 1,20 × 0,80 nos Pisos 1 a 3; furo de 0,60 × 0,60 que corta vigotas na treliçada L1 do Piso 3 (os blocos
  de enchimento que caem no furo são recortados, como no pilar).
- Partes seguintes: treliçada bidirecional (S.5b, se o TQS trouxer), escada (a ida ainda não leva escadas, PB.6),
  blocos (D-247).

Nada aqui é projeto: são dados de entrada de teste.

- Sem perda (`--sem-perda`, PB.1 da T.13, 05/12/2026): CAA III com a laje em 30 mm (cobrimento do usuário); pilares
  C40 do Piso 1 ao Piso 3 e C30 no Tipo e na Cobertura; caso do usuário «Paredes» (permanente, 0,10 tf/m² na L1 do
  Piso 2) e «Jardim» (variável, ψ 0,7/0,6/0,4, 0,20 tf/m² numa região de 2 × 2 m da L1 do Piso 3); carga pontual no
  Piso 2 em (2,5; 2,5) com FZ 1 tf e MX 0,5 tf·m permanentes; carga da cobertura de 0,05 tf/m² num retângulo da L1 da
  Cobertura. Nome «Teste Sem Perda» (no TQS: EST-TESTE-SEM-PERDA). Confere as hipóteses D-1111 a D-1114. Depois da
  rodada PB.1: vigas e lajes em C35 (o TQS recusa CAA III abaixo disso), FX/FY/MY na carga pontual (D-1113) e as
  fundações da PB.2 (sapata isolada, de divisa com viga alavanca, blocos de 4 e de 3 estacas; D-1116 e D-1117).

Uso: python -m tools.edificio_teste_tqs [destino.estr] [--p-delta] [--l-u] [--d991] [--parte2] [--parte3] [--blocos-trelicada]
     [--sem-horizontais]   (rodada só vertical: sem vento e sem desaprumo, nos dois programas)
     [--sem-perda] [--roteiro]
"""
from __future__ import annotations

import dataclasses
import math
import sys
from pathlib import Path

from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto, arquivo
from estructo.modelo.elementos import (
    CargaAplicada, Laje, Pilar, Viga, definir_abas, definir_forma, sincronizar_lances,
)
from estructo.geometria.solidos import contorno_do_pilar, faixa_viga
from estructo.modelo.elementos import NervuraLaje
from estructo.modelo.enchimentos import CriteriosDistribuicao, distribuir
from estructo.modelo.formas_nervura import FormaNervura
from estructo.modelo.vento import CasoVento

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Edificio-teste-TQS" + arquivo.EXTENSAO)
NOME = "Teste Validacao"                      # no TQS: EST-TESTE-VALIDACAO
XS = (0.0, 5.0, 10.0, 15.0, 20.0)            # m
YS = (0.0, 5.0, 10.0)
TF = 9.80665                                  # kN por tf
G_LAJE, Q_LAJE = 0.20, 0.30                   # tf/m²
CA_Y, CA_X = 1.30, 1.00                       # valores de teste (ver o cabeçalho)


def _retangulo(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _cargas(laje: Laje) -> Laje:
    laje.cargas.append(CargaAplicada("Permanente", G_LAJE * TF))
    laje.cargas.append(CargaAplicada("Variável", Q_LAJE * TF))
    return laje


FORMA_TESTE = FormaNervura("Teste 60 × 60 h 25", "teste", "bidirecional", 0.25, 0.60, 0.48, 0.53, 0.60, 0.48, 0.53)
CAPA, CAPITEL = 0.05, 1.20                    # m; capitel quadrado de 2,40 m em volta dos pilares internos
FURO = _retangulo(2.0, 2.0, 2.6, 2.6)         # furo de 60 × 60 no painel do canto
SHAFT = _retangulo(16.0, 6.5, 17.5, 8.5)      # shaft de 1,50 × 2,00
# `--roteiro` (fechamento do CT-D4): medidas da seção 2 do roteiro
CAPITEIS_ROTEIRO = {"P7": (5.0, 5.0, 1.10), "P8": (10.0, 5.0, 0.80), "P9": (15.30, 5.0, 1.10)}   # centro e meia largura
FURO_P8 = _retangulo(10.45, 4.90, 10.65, 5.10)                      # Piso 1: borda a 0,30 da face direita do P8
FURO_PISO2 = _retangulo(6.50, 1.80, 7.10, 3.00)                     # Piso 2: corta nervuras
FURO_PISO3 = _retangulo(3.00, 2.80, 3.60, 3.40)                     # Piso 3: corta vigotas da L1 (treliçada)
SHAFT_ROTEIRO = _retangulo(12.00, 7.50, 13.20, 8.30)                # Pisos 1 a 3


def _nervurada(e, pav, roteiro: bool = False) -> Laje:
    """Laje lisa nervurada do Piso 2 (parte 2): 20 × 10 m, fôrma de teste 60 × 60 h 25 com capa de 5 cm (30 cm no
    total), capitéis maciços de 2,40 × 2,40 nos pilares internos (P7, P8, P9), um furo e um shaft; vazios
    distribuídos pelo Estructo (`enchimentos.distribuir`) fora das vigas de borda, dos capitéis e das aberturas.
    `roteiro`: capitéis, furo e shaft nas medidas do roteiro do CT-D4."""
    contorno = _retangulo(XS[0], YS[0], XS[-1], YS[-1])
    if roteiro:
        capiteis = [_retangulo(x - m, y - m, x + m, y + m) for x, y, m in CAPITEIS_ROTEIRO.values()]
        furos = [FURO_PISO2, SHAFT_ROTEIRO]
    else:
        internos = [(x, YS[1]) for x in XS[1:-1]]
        capiteis = [_retangulo(x - CAPITEL, y - CAPITEL, x + CAPITEL, y + CAPITEL) for x, y in internos]
        furos = [FURO, SHAFT]
    vigas = [faixa_viga(v.pontos[0], v.pontos[-1], v.b) for v in pav.vigas]
    # pilares do pavimento como obstáculos (rodada da parte 2, 29/11/2026: sem eles, dois vazios invadiam o P10 em
    # 0,25 cm e o TQS recusou as fôrmas)
    pilares = [contorno_do_pilar(p, lc) for p in e.pilares for lc in p.lances if lc.pavimento_id == pav.id]
    vazios = distribuir(contorno, FORMA_TESTE, 0.0, CriteriosDistribuicao(afastamento_borda=0.05),
                        furos=[*furos, *capiteis], vigas=vigas, pilares=pilares)
    laje = Laje("L1", tipo="Nervurada", contorno=contorno, espessura=CAPA + FORMA_TESTE.altura, furos=furos)
    laje.nervura = NervuraLaje(FORMA_TESTE, CAPA, 0.0, 0.0, vazios, capiteis)
    return _cargas(laje)


# parte 3 (S.5): fôrmas de teste. Treliçada: vigota com enchimento de 12 cm no intereixo de 42 cm (sapata da vigota de
# 12 cm, nervura de 9 cm acima dela), capa de 4 cm (h = 16 cm). PavPlus: fôrma Impacto 10+10 (cubeta 61 × 61, h 10;
# manual do sistema PavPlus da Impacto, item 4.4, na pasta privada REF-LAJES) com capa de 10 cm (h = 20 cm).
FORMA_TRELICADA = FormaNervura("TR12 h 12 i 42", "teste", "unidirecional", 0.12, 0.42, 0.30, 0.33)
CAPA_TRELICADA = 0.04
FORMA_PAVPLUS = FormaNervura("Impacto 10", "Impacto", "bidirecional", 0.10, 0.61, 0.485, 0.455, 0.61, 0.485, 0.455)
CAPA_PAVPLUS = 0.10
TRELICADAS = {"L1": 0.0, "L2": 90.0}          # painel (x 0–5, y 0–5) com vigotas em x; (x 0–5, y 5–10) em y
PAVPLUS = "L5"                                 # painel x 10–15, y 0–5


def _blocos_como_ponte(contorno, forma, angulo, vigas, pilares, vaos=None) -> list:
    """S.5d4: os blocos da treliçada na mesma arrumação do modelo do TQS da rodada S.5d (gerador puro da PONTE,
    `formas_trelicada.formas`): entre as faces das vigas, ⌊(largura − nervura) / (bloco + nervura)⌋ fileiras com a sobra
    dividida nas duas bordas (faixa maciça de borda igual dos dois lados); ao longo da vigota, peças do comprimento do
    bloco a partir da face, a última cortada e descartada se ficar com até 5 cm; a peça que invade pilar é recortada
    (ou sai). Assim a comparação com o TQS parte da mesma fôrma (o `distribuir` do Estructo encosta a primeira fileira
    na viga). `vaos` {fileira: m} (VI.11e5): o vão maciço das vigotas justapostas depois dela, no lugar da nervura."""
    from estructo.modelo.elementos import VazioLaje
    xs, ys = [q[0] for q in contorno], [q[1] for q in contorno]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2

    def caixa(poli):
        return min(q[0] for q in poli), min(q[1] for q in poli), max(q[0] for q in poli), max(q[1] for q in poli)
    caixas_v = [caixa(f) for f in vigas]
    # faces das vigas no contorno: a borda de dentro da faixa da viga que passa sobre cada lado
    fx0 = max([b[2] for b in caixas_v if b[0] <= x0 <= b[2] and b[1] <= ym <= b[3]], default=x0)
    fx1 = min([b[0] for b in caixas_v if b[0] <= x1 <= b[2] and b[1] <= ym <= b[3]], default=x1)
    fy0 = max([b[3] for b in caixas_v if b[1] <= y0 <= b[3] and b[0] <= xm <= b[2]], default=y0)
    fy1 = min([b[1] for b in caixas_v if b[1] <= y1 <= b[3] and b[0] <= xm <= b[2]], default=y1)
    ao_longo_x = round(angulo / 90.0) % 2 == 0
    l0, l1, t0, t1 = (fx0, fx1, fy0, fy1) if ao_longo_x else (fy0, fy1, fx0, fx1)
    larg = max(forma.vazio_inferior_x, forma.vazio_superior_x)
    ln = forma.intereixo_x - larg
    vaos = vaos or {}
    a_mais = sum(g - ln for g in vaos.values())
    k = int((t1 - t0 - ln - a_mais + 1e-9) // (larg + ln))
    if vaos and max(vaos) > k - 2:
        raise ValueError(f"vão maciço depois da fileira {max(vaos)}: só cabem {k} fileiras")
    sobra = (t1 - t0) - k * larg - (k - 1) * ln - a_mais
    caixas_p = [caixa(p) for p in pilares]
    saida = []
    for i in range(k):
        a = t0 + sobra / 2 + i * (larg + ln) + sum(g - ln for j, g in vaos.items() if j < i)
        b = a + larg
        s = l0
        while s < l1 - 0.005:
            ps, pe = s, min(s + forma.comprimento, l1)
            for px0, py0, px1, py1 in caixas_p:
                q0, q1, r0, r1 = (px0, px1, py0, py1) if ao_longo_x else (py0, py1, px0, px1)
                if a < r1 - 1e-6 and r0 < b - 1e-6 and ps < q1 - 1e-6 and q0 < pe - 1e-6:
                    if q0 <= ps + 1e-6:
                        ps = max(ps, q1)
                    else:
                        pe = min(pe, q0)
            if pe - ps > 0.05 + 1e-6:
                c, t = (ps + pe) / 2, (a + b) / 2
                medida = 0.0 if abs(pe - ps - forma.comprimento) < 1e-6 else round(pe - ps, 6)
                saida.append(VazioLaje((round(c, 6), round(t, 6)) if ao_longo_x else (round(t, 6), round(c, 6)), medida))
            s = min(s + forma.comprimento, l1)
    return saida


def _parte3(e, pav, blocos: bool = False) -> None:
    """Piso 3 da parte 3: troca as maciças dos painéis escolhidos por treliçada e PavPlus, com as mesmas cargas. Os
    vazios da PavPlus são distribuídos pelo Estructo fora das vigas e dos pilares, como na parte 2. `blocos` (S.5d3):
    a treliçada com os blocos de EPS de 1,20 m distribuídos, como no modelo do TQS da rodada S.5d (sem eles a treliçada
    tem peso de maciça, D-190)."""
    vigas = [faixa_viga(v.pontos[0], v.pontos[-1], v.b) for v in pav.vigas]
    pilares = [contorno_do_pilar(p, lc) for p in e.pilares for lc in p.lances if lc.pavimento_id == pav.id]
    for laje in pav.lajes:
        if laje.nome in TRELICADAS and not blocos:
            laje.tipo, laje.espessura = "Treliçada", CAPA_TRELICADA + FORMA_TRELICADA.altura
            laje.nervura = NervuraLaje(FORMA_TRELICADA, CAPA_TRELICADA, TRELICADAS[laje.nome], 0.0)
        elif laje.nome in TRELICADAS:
            # S.5d3: os blocos de enchimento distribuídos (sem eles o peso próprio é o de maciça, D-190); no TQS a
            # treliçada também vai com os blocos (fôrmas, rodada S.5d da PONTE)
            forma = dataclasses.replace(FORMA_TRELICADA, comprimento=1.20)    # EPS 120 cm, como o bloco do TQS
            # furo na treliçada (`--roteiro`): os blocos que caem nele são recortados como no pilar (a ida faz o mesmo)
            vazios = _blocos_como_ponte(laje.contorno, forma, TRELICADAS[laje.nome], vigas, pilares + list(laje.furos))
            laje.tipo, laje.espessura = "Treliçada", CAPA_TRELICADA + FORMA_TRELICADA.altura
            laje.nervura = NervuraLaje(forma, CAPA_TRELICADA, TRELICADAS[laje.nome], 0.0, vazios)
        elif laje.nome == PAVPLUS:
            vazios = distribuir(laje.contorno, FORMA_PAVPLUS, 0.0, CriteriosDistribuicao(afastamento_borda=0.05),
                                vigas=vigas, pilares=pilares)
            laje.tipo, laje.espessura = "Nervurada", CAPA_PAVPLUS + FORMA_PAVPLUS.altura
            laje.nervura = NervuraLaje(FORMA_PAVPLUS, CAPA_PAVPLUS, 0.0, 0.0, vazios)


def edificio_teste(l_u: bool = False, d991: bool = False, parte2: bool = False, parte3: bool = False,
                   blocos_trelicada: bool = False, roteiro: bool = False) -> Edificio:
    """`l_u`: P1 em L e P5 em U (rodada do CT-D6); sem ele, P1 e P5 são retangulares como os outros. `d991`: o X
    da V9 com a V5 sem apoio escolhido (a ponte aplica a D-991 no TQS; o Estructo ainda não)."""
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    p1 = Pavimento("Piso 1", 3.0, 3.0, "Tipo")
    p2 = Pavimento("Piso 2", 6.0, 3.0, "Tipo")
    p3 = Pavimento("Piso 3", 9.0, 3.0, "Tipo")
    tipo = Pavimento("Tipo", 12.0, 3.0, "Tipo", repeticoes=4)
    cob = Pavimento("Cobertura", 24.0, 3.0, "Cobertura")
    e = Edificio(NOME, "Residencial", pavimentos=[fund, p1, p2, p3, tipo, cob])
    altos = {tipo.id, cob.id}

    n = 0
    for y in YS:
        for x in XS:
            n += 1
            p = Pilar(f"P{n}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
            sincronizar_lances(e, p)
            for lc in p.lances:
                lc.b, lc.h = (0.25, 0.25) if lc.pavimento_id in altos else (0.30, 0.30)
            if p.nome == "P6":                                    # pilar-parede 20 (x) × 200 (y), CT-D4
                for lc in p.lances:
                    lc.b, lc.h = 0.20, 2.00
            elif l_u and p.nome == "P1":                                  # L 40 × 40, abas de 15 (CT-D6)
                # canto das abas sobre o encontro de V1 e V3 em (0; 0): caixa deslocada de 12,5 cm (meio da aba) para
                # dentro, abas ao longo das vigas (rodada base de 29/11: com a caixa centrada o nó caía fora do concreto)
                p.x, p.y = 0.125, 0.125
                for lc in p.lances:
                    lc.b, lc.h = 0.40, 0.40
                definir_forma(p, "Em L")
                for lc in p.lances:
                    definir_abas(p, lc, [(0.40, 0.15), (0.40, 0.15)])
            elif l_u and p.nome == "P5":                                  # U 60 × 40, abas de 15 (CT-D6)
                # alma sobre o encontro de V1 e V4 em (20; 0), abas para fora do edifício: girado 180° e caixa
                # deslocada de 12,5 cm (rodada base de 29/11: centrado, o nó caía no vazio do U e o TQS não o ligava)
                p.angulo, p.y = math.pi, -0.125
                for lc in p.lances:
                    lc.b, lc.h = 0.60, 0.40
                definir_forma(p, "Em U")
                for lc in p.lances:
                    definir_abas(p, lc, [(0.60, 0.15), (0.40, 0.15), (0.40, 0.15)])
            e.pilares.append(p)

    def borda(pav):
        pav.vigas += [Viga("V1", b=0.15, h=0.50, pontos=[(XS[0], YS[0]), (XS[-1], YS[0])]),
                      Viga("V2", b=0.15, h=0.50, pontos=[(XS[0], YS[-1]), (XS[-1], YS[-1])]),
                      Viga("V3", b=0.15, h=0.50, pontos=[(XS[0], YS[0]), (XS[0], YS[-1])]),
                      Viga("V4", b=0.15, h=0.50, pontos=[(XS[-1], YS[0]), (XS[-1], YS[-1])])]

    # Piso 1: laje lisa de 20 cm, P7, P8 e P9 sem viga (D-94, D-97, D-186)
    borda(p1)
    p1.lajes.append(_cargas(Laje("L1", contorno=_retangulo(XS[0], YS[0], XS[-1], YS[-1]), espessura=0.20,
                                 furos=[FURO_P8, SHAFT_ROTEIRO] if roteiro else [])))

    # parte 2 (`parte2`): Piso 2 em laje lisa nervurada com capitéis, um furo e um shaft (D-99, D-114, D-115)
    if parte2:
        borda(p2)
        p2.lajes.append(_nervurada(e, p2, roteiro))

    # demais plantas: malha de vigas, viga secundária em X sem escolha (D-991) e maciça de 12 cm por painel
    for pav in ((p3, tipo, cob) if parte2 else (p2, p3, tipo, cob)):
        borda(pav)
        pav.vigas.append(Viga("V5", b=0.15, h=0.50, pontos=[(XS[0], YS[1]), (XS[-1], YS[1])]))
        for k, x in enumerate(XS[1:-1], start=6):
            pav.vigas.append(Viga(f"V{k}", b=0.15, h=0.50, pontos=[(x, YS[0]), (x, YS[-1])]))
        pav.vigas.append(Viga("V9", b=0.15, h=0.40, pontos=[(7.5, YS[0]), (7.5, YS[-1])]))
        if not d991:
            # apoio escolhido no Estructo, o mesmo que a D-991 dá no TQS: sem ele o Estructo deixa o X sem apoio (a V9
            # contínua de V1 a V2, Mk− 0 sobre a V5) e o TQS apoia a V9 na V5 (rodada base 4, 29/11/2026)
            pav.vigas[-1].apoios = [next(v.id for v in pav.vigas if v.nome == "V5")]
        k = 1
        for x0, x1 in zip(XS, XS[1:]):
            for y0, y1 in zip(YS, YS[1:]):
                pav.lajes.append(_cargas(Laje(f"L{k}", contorno=_retangulo(x0, y0, x1, y1), espessura=0.12)))
                k += 1

    if roteiro:
        # Piso 3: furo na treliçada L1 e shaft no painel que o contém (antes da parte 3, que distribui os blocos)
        for furo in (FURO_PISO3, SHAFT_ROTEIRO):
            cx, cy = sum(q[0] for q in furo) / len(furo), sum(q[1] for q in furo) / len(furo)
            laje = next(lj for lj in p3.lajes if min(q[0] for q in lj.contorno) < cx < max(q[0] for q in lj.contorno)
                        and min(q[1] for q in lj.contorno) < cy < max(q[1] for q in lj.contorno))
            laje.furos = [*laje.furos, furo]
            if furo is SHAFT_ROTEIRO:
                laje.deslocamento_titulo = (1.25, -1.25)   # o centro do painel (12,5; 7,5) cai na borda do shaft (C-08)
    if parte3:
        _parte3(e, p3, blocos_trelicada)

    e.vento.v0, e.vento.origem_v0 = 30.0, "valor de teste (CT-D4)"
    e.vento.s1, e.vento.s3, e.vento.categoria, e.vento.classe = 1.0, 1.0, "IV", "A"
    e.vento.excentricidade = 0.0
    e.vento.casos = [CasoVento(math.radians(a), ca=CA_Y if a in (90.0, 270.0) else CA_X)
                     for a in (90.0, 270.0, 0.0, 180.0)]
    return e


def _sem_perda(e: Edificio) -> None:
    """PB.1: critérios e cargas que antes se perdiam na ida (ver o cabeçalho). Valores de teste, não de projeto."""
    from estructo.modelo.casos_carga import CasoCarga
    from estructo.modelo.elementos import CargaCobertura, CargaPontual
    e.nome = "Teste Sem Perda"
    e.caa, e.cobrimentos_usuario = "III", {"laje": 30.0}
    # rodada PB.1 (05/12/2026): com CAA III o TQS V26 recusa gravar o edifício com vigas e lajes abaixo de C35
    e.fck = 35.0
    e.fck_pilares = e.fck_fundacoes = 30.0
    pav = {p.nome: p for p in e.pavimentos}
    for nome in ("Fundação", "Piso 1", "Piso 2", "Piso 3"):
        pav[nome].fck_pilares = 40.0
    paredes = CasoCarga("Paredes", "Permanente")
    jardim = CasoCarga("Jardim", "Variável", psi=(0.7, 0.6, 0.4))
    e.casos_carga += [paredes, jardim]
    l1 = next(lj for lj in pav["Piso 2"].lajes if lj.nome == "L1")
    l1.cargas.append(CargaAplicada("Permanente", 0.10 * TF, caso=paredes.id))
    l1 = next(lj for lj in pav["Piso 3"].lajes if lj.nome == "L1")
    l1.cargas.append(CargaAplicada("Variável", 0.20 * TF, caso=jardim.id, regiao=_retangulo(1.5, 1.5, 3.5, 3.5)))
    pav["Piso 2"].cargas_pontuais.append(CargaPontual("C1", pontos=[(2.5, 2.5)],
                                                      permanente=[0.2 * TF, 0.3 * TF, 1.0 * TF, 0.5 * TF,
                                                                  0.4 * TF]))
    pav["Cobertura"].cargas_cobertura.append(CargaCobertura("CB1", pontos=_retangulo(1.0, 1.0, 4.0, 4.0),
                                                            permanente=0.05 * TF))
    _fundacoes_sem_perda(e)


def _fundacoes_sem_perda(e: Edificio) -> None:
    """PB.2: sapata isolada S1 sob o P2, sapata de divisa S2 sob o P1 com a viga alavanca VA1 até a S1, bloco de 4
    estacas B1 sob o P8 e bloco de 3 estacas em triângulo B2 sob o P13 (valores de teste, não de projeto)."""
    from estructo.fundacoes.blocos.contrato import Estaca
    from estructo.modelo.elementos import BlocoEstacas, Sapata, VigaAlavanca
    fund = e.pavimentos[0]
    pil = {p.nome: p for p in e.pilares}
    q = [(-0.60, -0.60), (0.60, -0.60), (0.60, 0.60), (-0.60, 0.60)]
    s1 = Sapata("S1", origem=(5.0, 0.0), contorno=list(q), altura=0.50, altura_borda=0.25, pilares=[pil["P2"].id])
    # divisa em x = −0,15 (face do P1 30 × 30): base de −0,15 a 1,05, centro em 0,45
    s2 = Sapata("S2", tipo="Divisa", origem=(0.45, 0.0), contorno=list(q), altura=0.50, altura_borda=0.25,
                pilares=[pil["P1"].id])
    fund.sapatas += [s1, s2]
    fund.vigas_alavanca.append(VigaAlavanca("VA1", sapata_divisa=s2.id, equilibrio=s1.id, b=0.20, h=0.60))
    fund.blocos.append(BlocoEstacas(
        "B1", origem=(10.0, 5.0), contorno=[(-0.75, -0.75), (0.75, -0.75), (0.75, 0.75), (-0.75, 0.75)], altura=0.60,
        embutimento=0.05, pilares=[pil["P8"].id], arranjo="4",
        estacas=[Estaca(f"E{i}", x, y, 0.30, comprimento=10.0)
                 for i, (x, y) in enumerate([(-0.45, -0.45), (0.45, -0.45), (0.45, 0.45), (-0.45, 0.45)], 1)]))
    h = 0.90 * math.sqrt(3) / 2
    fund.blocos.append(BlocoEstacas(
        "B2", origem=(10.0, 10.0), contorno=[(-0.75, -h / 3 - 0.30), (0.75, -h / 3 - 0.30), (0.75, 2 * h / 3 + 0.30),
                                            (-0.75, 2 * h / 3 + 0.30)],
        altura=0.60, embutimento=0.05, pilares=[pil["P13"].id], arranjo="3",
        estacas=[Estaca("E1", -0.45, -h / 3, 0.30, comprimento=10.0), Estaca("E2", 0.45, -h / 3, 0.30, comprimento=10.0),
                 Estaca("E3", 0.0, 2 * h / 3, 0.30, comprimento=10.0)]))


def projeto_teste(p_delta: str = "nunca", l_u: bool = False, d991: bool = False, parte2: bool = False,
                  horizontais: bool = True, parte3: bool = False, blocos_trelicada: bool = False,
                  sem_perda: bool = False, roteiro: bool = False) -> Projeto:
    """`p_delta`: critério `p_delta_aplicar` («nunca» na rodada base, «sempre» na do P-Δ); `l_u`: pilares em L e U;
    `roteiro`: as medidas do roteiro do CT-D4 (capitéis, furos e shaft; ver o cabeçalho). `horizontais` False: critério `analise_acoes_horizontais` = 0 (sem vento e sem desaprumo, D-368; rodada só vertical
    pedida pela frente da grelha em 29/11/2026). `blocos_trelicada`: os blocos de EPS na treliçada da parte 3 (S.5d3)."""
    e = edificio_teste(l_u, d991, parte2, parte3, blocos_trelicada, roteiro)
    if sem_perda:
        _sem_perda(e)
    proj = Projeto(obra=Obra("Rodadas de validação TQS"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0 if horizontais else 0.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    proj.criterios.append(Criterio("p_delta_aplicar", p_delta, "edifício", e.id))
    return proj


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    destino = Path(args[0]) if args else DESTINO
    proj = projeto_teste("sempre" if "--p-delta" in argv else "nunca", "--l-u" in argv, "--d991" in argv,
                         "--parte2" in argv, "--sem-horizontais" not in argv, "--parte3" in argv,
                         "--blocos-trelicada" in argv, "--sem-perda" in argv, "--roteiro" in argv)
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        destino.unlink()
    print(f"Gravado: {arquivo.salvar(proj, destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
