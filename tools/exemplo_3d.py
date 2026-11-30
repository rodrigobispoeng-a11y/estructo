"""Edifício de exemplo para testar a vista 3D à mão (pedido do Eng. Rodrigo, 09/11/2026).

Gera `exemplos/Edificio-exemplo-3D.estr`, que abre direto no Estructo (≡ Arquivo › Abrir projeto). É só geometria
para o roteiro do aceite do G02 (seleção, ocultar, isolar, transparência, cor, cortes, pavimento tipo): nenhuma
seção foi dimensionada e nada aqui é resultado de engenharia.

Edifício residencial de 14,0 × 10,5 m em planta:
- Fundação (−1,00), Térreo (0,00) com vigas baldrame, Tipo (3,00) com 6 repetições, Cobertura e Reservatório;
- 12 pilares numa malha de 3 × 4 vãos, com seções diferentes (fachada 20×50 girada, canto 20×40, centro 30×60);
  os 4 pilares do núcleo sobem até o fundo do reservatório, os outros param na cobertura;
- vigas em todas as linhas da malha, uma viga em L na fachada e uma viga invertida na cobertura;
- lajes por painel, com furo (shaft) numa laje do tipo, abertura na laje do térreo, sacada rebaixada em balanço.

Novo modelo de teste (pedido de 11/11/2026 13h33), com o que entrou na planta desde o G02:
- eixos de locação A–D e 1–3 e um corte do edifício;
- no Tipo: cargas nas lajes (revestimento e uso), viga com DFS de 5 cm na sacada, furo de viga, cotas em cadeia nas
  duas direções, título da planta, nota, nível em planta com chamada, tag, texto com chamada, nuvem de revisão e um
  corte local; na Cobertura, inclinação do telhado e título.
As cargas são valores de teste digitados (sem origem na biblioteca), não um carregamento de projeto.

Atualizado em 14/11/2026 (pedido do Eng. Rodrigo, 06h24), em `exemplos/Edificio-exemplo-completo.estr`: na Fundação, sapatas isoladas, de divisa (S1, com a viga
alavanca VA1 até a S2) e associada (S3), blocos de duas estacas e um muro de arrimo; os pilares da Fundação nascem em
"Pilar, sapata, bloco, tubulão ou cortina" (D-276); no Tipo, uma escada entre o Térreo e o Tipo e a laje L3 nervurada
com cubetas.

Uso: python -m tools.exemplo_3d [caminho.estr]  (sem caminho, grava os dois arquivos)
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from estructo.modelo import CortePlanta, Edificio, Obra, Pavimento, Projeto
from estructo.modelo import arquivo
from estructo.modelo.elementos import (
    ALTURA_TITULO_MM, Abertura, CargaAplicada, DesenhoPlanta, Eixo, FuroViga, Laje, Pilar, Viga, sincronizar_lances,
)

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Edificio-exemplo-3D" + arquivo.EXTENSAO)
# Com os recursos recentes (fundações, muro, escada, cubetas). O arquivo acima continua sem eles porque é a entrada
# dos testes de conservação de carga do K.4 (test_cargas_k4a/k4b2), validados só com pilares, vigas e lajes.
DESTINO_COMPLETO = DESTINO.with_name("Edificio-exemplo-completo" + arquivo.EXTENSAO)

XS = (0.0, 4.5, 9.5, 14.0)        # m, eixos dos pilares em x
YS = (0.0, 5.0, 10.5)             # m, eixos dos pilares em y
NUCLEO = {(1, 1), (2, 1), (1, 2), (2, 2)}   # pilares que sobem até o reservatório (índices em XS, YS)


def _retangulo(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def edificio_exemplo() -> Edificio:
    fundacao = Pavimento("Fundação", -1.0, 1.0, "Fundação")
    terreo = Pavimento("Térreo", 0.0, 3.0, "Térreo")
    tipo = Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=6)
    cota_cob = 3.0 + 6 * 2.88
    cobertura = Pavimento("Cobertura", cota_cob, 2.0, "Cobertura")
    reservatorio = Pavimento("Reservatório", cota_cob + 2.0, 1.8, "Reservatório")
    pavs = [fundacao, terreo, tipo, cobertura, reservatorio]
    e = Edificio("Edifício Exemplo 3D", "Residencial", pavimentos=pavs)

    # pilares: P1..P12, linha a linha de y; seção conforme a posição
    n = 0
    for j, y in enumerate(YS):
        for i, x in enumerate(XS):
            n += 1
            canto = i in (0, len(XS) - 1) and j in (0, len(YS) - 1)
            fachada = (j in (0, len(YS) - 1)) and not canto
            centro = (i, j) in NUCLEO
            morre = reservatorio if centro else cobertura    # D-590: planta a que chega o último lance
            p = Pilar(f"P{n}", x=x, y=y, nasce_pavimento_id=fundacao.id, morre_pavimento_id=morre.id,
                      angulo=math.pi / 2 if fachada else 0.0)
            sincronizar_lances(e, p)
            b, h = (0.30, 0.60) if centro else (0.20, 0.40) if canto else (0.20, 0.50)
            for lc in p.lances:
                lc.b, lc.h = b, h
                if centro and lc.pavimento_id == reservatorio.id:
                    lc.b, lc.h = 0.25, 0.50          # seção reduzida no topo (lance que chega ao reservatório)
            e.pilares.append(p)

    def vigas_da_malha(pav, b, h, prefixo=1):
        k = prefixo
        for y in YS:
            pav.vigas.append(Viga(f"V{k}", b=b, h=h, pontos=[(XS[0], y), (XS[-1], y)]))
            k += 1
        for x in XS:
            pav.vigas.append(Viga(f"V{k}", b=b, h=h, pontos=[(x, YS[0]), (x, YS[-1])]))
            k += 1
        return k

    def lajes_da_malha(pav, espessura, pular=()):
        k = 1
        for i, (x0, x1) in enumerate(zip(XS, XS[1:])):
            for j, (y0, y1) in enumerate(zip(YS, YS[1:])):
                if (i, j) in pular:
                    continue
                pav.lajes.append(Laje(f"L{k}", contorno=_retangulo(x0, y0, x1, y1), espessura=espessura))
                k += 1
        return k

    # térreo: baldrame e laje de piso com uma abertura (passagem de tubulação)
    vigas_da_malha(terreo, 0.20, 0.60)
    lajes_da_malha(terreo, 0.10)
    laje_hall = terreo.lajes[3]          # painel x 4,5–9,5, y 5,0–10,5
    terreo.aberturas.append(Abertura("A1", laje_id=laje_hall.id,
                                     contorno=_retangulo(6.0, 6.5, 7.0, 7.5)))

    # tipo: malha, viga em L na sacada, shaft no painel central e sacada rebaixada em balanço
    k = vigas_da_malha(tipo, 0.15, 0.50)
    tipo.vigas.append(Viga(f"V{k}", b=0.15, h=0.40, pontos=[(4.5, 10.5), (4.5, 12.0), (9.5, 12.0), (9.5, 10.5)]))
    k_laje = lajes_da_malha(tipo, 0.12, pular={(1, 0)})
    tipo.lajes.append(Laje(f"L{k_laje}", contorno=_retangulo(4.5, 0.0, 9.5, 5.0), espessura=0.12,
                           furos=[_retangulo(6.5, 2.0, 7.5, 3.2)],
                           deslocamento_titulo=(0.0, -1.25)))   # J.15p: o título fora do shaft (C-08)
    tipo.lajes.append(Laje(f"L{k_laje + 1}", contorno=_retangulo(4.5, 10.5, 9.5, 12.0), espessura=0.10,
                           rebaixo=0.05))

    # cobertura: malha mais leve, com uma viga invertida (topo 50 cm acima do nível)
    vigas_da_malha(cobertura, 0.15, 0.40)
    cobertura.vigas.append(Viga("V20", b=0.15, h=0.60, dfs=-0.50, pontos=[(0.0, 7.5), (14.0, 7.5)]))
    lajes_da_malha(cobertura, 0.10)

    # reservatório sobre o núcleo
    x0, x1, y0, y1 = XS[1], XS[2], YS[1], YS[2]
    reservatorio.vigas += [
        Viga("V1", b=0.20, h=0.80, pontos=[(x0, y0), (x1, y0)]),
        Viga("V2", b=0.20, h=0.80, pontos=[(x0, y1), (x1, y1)]),
        Viga("V3", b=0.20, h=0.80, pontos=[(x0, y0), (x0, y1)]),
        Viga("V4", b=0.20, h=0.80, pontos=[(x1, y0), (x1, y1)]),
    ]
    reservatorio.lajes.append(Laje("L1", contorno=_retangulo(x0, y0, x1, y1), espessura=0.15))
    return e


def _cota_em_cadeia(pav, pontos, deslocamento, horizontal, cadeia):
    """Cotas lineares em cadeia entre pontos consecutivos; o terceiro ponto é a posição da linha de cota."""
    for a, b in zip(pontos, pontos[1:]):
        linha = (a[0], a[1] + deslocamento) if horizontal else (a[0] + deslocamento, a[1])
        pav.desenhos.append(DesenhoPlanta("Cota linear", pontos=[a, b, linha],
                                          orientacao="horizontal" if horizontal else "vertical", cadeia=cadeia))


def completar_modelo_de_teste(e: Edificio) -> Edificio:
    """O que entra só no arquivo de exemplo (pedido de 11/11/2026 13h33); `edificio_exemplo()` continua a base pura
    que os testes usam."""
    tipo = next(p for p in e.pavimentos if p.nome == "Tipo")
    cobertura = next(p for p in e.pavimentos if p.nome == "Cobertura")
    # D-510 (Eng. Rodrigo, 22/11/2026 19h57): a viga invertida V20 divide as lajes da cobertura que ela cruza; no arquivo
    # de exemplo elas saem divididas, como se a viga tivesse sido lançada no modelador (a base dos testes não muda)
    from estructo.modelo.contorno_lajes import dividir_pelas_vigas
    dividir_pelas_vigas(e, cobertura, [v.id for v in cobertura.vigas if v.nome == "V20"])
    folga = 2.0
    for nome, x in zip("ABCD", XS):
        e.eixos.append(Eixo(nome, pontos=[(x, YS[0] - folga), (x, YS[-1] + 1.5 + folga)], orientacao="Vertical",
                            grupo="eixos-letras"))
    for nome, y in zip("123", YS):
        e.eixos.append(Eixo(nome, pontos=[(XS[0] - folga, y), (XS[-1] + folga, y)], orientacao="Horizontal",
                            grupo="eixos-numeros"))
    e.cortes.append(CortePlanta("A", a=(7.0, YS[0] - 1.5), b=(7.0, YS[-1] + 3.0), tipo="edificio", profundidade=3.0))

    # cargas de teste nas lajes do tipo (kN/m²): revestimento e uso residencial
    for laje in tipo.lajes:
        laje.cargas = [CargaAplicada("Permanente", 1.0, "Revestimento (teste)"),
                       CargaAplicada("Variável", 1.5, "Uso (teste)")]
    # viga da sacada 5 cm abaixo do nível (acompanha a laje rebaixada) e furo na viga do eixo 1
    sacada = tipo.vigas[-1]
    sacada.dfs = 0.05
    viga_1 = tipo.vigas[0]
    tipo.furos_viga.append(FuroViga("F1", viga_id=viga_1.id, posicao=2.25, largura=0.15, altura=0.15, distancia=0.10))

    # cotas em cadeia entre os eixos, abaixo e à esquerda da planta
    _cota_em_cadeia(tipo, [(x, YS[0]) for x in XS], -1.2, True, "cotas-x")
    _cota_em_cadeia(tipo, [(XS[0], y) for y in YS], -1.2, False, "cotas-y")
    d = tipo.desenhos
    d.append(DesenhoPlanta("Título", pontos=[(7.0, -3.2)], texto="PLANTA DE FÔRMAS DO TIPO",
                           altura_texto=ALTURA_TITULO_MM))
    d.append(DesenhoPlanta("Nota", pontos=[(15.0, 9.5)], largura=55.0,
                           texto="Modelo de teste do Estructo.\nCargas e seções sem dimensionamento."))
    d.append(DesenhoPlanta("Nível", pontos=[(8.6, 11.5), (10.5, 12.6)]))          # sacada: cota menos o rebaixo
    d.append(DesenhoPlanta("Tag", pontos=[(7.0, 2.6), (8.6, 4.2)], texto="SH1"))   # o shaft do painel central
    d.append(DesenhoPlanta("Chamada", pontos=[(2.25, 0.0), (1.7, 1.3)], texto="Furo na viga"))
    d.append(DesenhoPlanta("Nuvem", pontos=[(9.9, 5.4), (13.6, 10.1)]))
    tipo.cortes.append(CortePlanta("B", a=(2.25, -0.8), b=(2.25, 5.8), tipo="local"))

    cobertura.desenhos.append(DesenhoPlanta("Inclinação", pontos=[(2.0, 2.5), (2.0, 4.5)], texto="Telhado",
                                            inclinacao=10.0))
    cobertura.desenhos.append(DesenhoPlanta("Título", pontos=[(7.0, -3.2)], texto="PLANTA DE FÔRMAS DA COBERTURA",
                                                altura_texto=ALTURA_TITULO_MM))
    return e


def completar_recursos_recentes(e):
    """Fundações, contenção, escada e laje nervurada (pedido de 14/11/2026 06h24): sapatas isoladas, de divisa com viga
    alavanca e associada, bloco sobre estacas, muro de arrimo, escada entre o Térreo e o Tipo e cubetas numa laje do
    Tipo. Só geometria de teste, sem dimensionamento."""
    from estructo.fundacoes.blocos import arranjos as ar
    from estructo.modelo import enchimentos as en
    from estructo.modelo import escadas as esc
    from estructo.modelo import sapatas as sp
    from estructo.modelo.blocos import bloco_sob_pilares
    from estructo.modelo.elementos import ApoioEscada, Escada, NervuraLaje
    from estructo.modelo.formas_nervura import FormaNervura
    from estructo.modelo.muros import Muro
    fund = next(p for p in e.pavimentos if p.nome == "Fundação")
    tipo = next(p for p in e.pavimentos if p.nome == "Tipo")
    pil = {p.nome: p for p in e.pilares}
    s = fund.sapatas
    s.append(sp.sapata_sob_pilares(e, fund.id, [pil["P1"].id], "Divisa", dimensoes=(0.90, 1.80),
                                   lado_divisa="Esquerda", nome="S1"))
    s.append(sp.sapata_sob_pilares(e, fund.id, [pil["P2"].id], "Isolada", aba=0.60, altura=0.70, nome="S2"))
    s.append(sp.sapata_sob_pilares(e, fund.id, [pil["P10"].id, pil["P11"].id], "Associada", aba=0.50, altura=0.80,
                                   altura_borda=0.30, nome="S3"))
    for k, nome in enumerate(("P5", "P9", "P6", "P3", "P7"), 4):     # P.6i3c: VA1 de S1 (P1) a S2 (P2), em linha
        s.append(sp.sapata_sob_pilares(e, fund.id, [pil[nome].id], "Isolada", aba=0.50, nome=f"S{k}"))
    fund.vigas_alavanca.append(sp.viga_alavanca_entre(e, fund, s[0].id, s[1].id, 0.25, 0.70, "VA1"))
    # detalhamento padrão (pedido de 15/11/2026 19h07 UTC): um bloco de cada tipo do escritório, B1 de duas estacas
    # (005), B2 de seis estacas, no arranjo de bloco maior (006/007), e B3 de uma estaca, com armadura em estribos
    for k, (nome, n) in enumerate((("P4", 2), ("P8", 6), ("P12", 1)), 1):
        fund.blocos.append(bloco_sob_pilares(e, fund.id, [pil[nome].id], ar.CATALOGO[n][0], 0.40, nome=f"B{k}"))
    for p in e.pilares:                       # D-276: apoio reconhecido na fundação lançada
        if p.nasce_pavimento_id == fund.id:
            p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
    # σadm do solo sob a base do muro: dado do exemplo (sem ele a base sobre o solo não tem kv, S7-MURO-SOLO, D-195)
    fund.muros.append(Muro("M1", pontos=[(-1.0, 12.5), (15.0, 12.5)], lado_aterro="Esquerdo", altura=2.5,
                           largura_base=1.6, ponta=0.30, tensao_admissivel=200.0,
                           atrito_base=math.radians(30.0)))   # φ' do solo de fundação: dado do exemplo (16/11/2026)
    terreo = next(p for p in e.pavimentos if p.nome == "Térreo")
    pe, topo = (9.5, 8.0), (9.5 + 15 * 0.28, 8.0)      # 16 espelhos de 18 cm e 15 pisos de 28 cm (2e + p = 64 cm)
    v_pe = next(v for v in terreo.vigas if v.pontos[0][0] == 9.5 and v.pontos[-1][0] == 9.5)
    v_topo = next(v for v in tipo.vigas if v.nome == "V7")
    campos = esc.parametros_por_dois_pontos(e, tipo.id, pe, topo)
    escada = Escada("E1", **campos)
    escada.espessura = 0.17             # P.12c-escada5 (Eng. Rodrigo, 29/11/2026): com 12 cm a flecha não atende
    escada.apoios = [ApoioEscada(v_pe.id, "Viga", "Início", "Articulada"),
                     ApoioEscada(v_topo.id, "Viga", "Fim", "Articulada")]
    tipo.escadas.append(escada)
    forma = FormaNervura("CUB 80", "exemplo", "bidirecional", 0.20, 0.80, 0.70, 0.60, 0.80, 0.70, 0.60)
    laje = next(l for l in tipo.lajes if l.nome == "L3")
    laje.tipo, laje.espessura = "Nervurada", 0.25
    laje.nervura = NervuraLaje(forma, 0.05, 0.0, 0.0, en.distribuir(laje.contorno, forma))
    return e


def projeto_exemplo(recursos_recentes: bool = True) -> Projeto:
    from estructo.modelo.biblioteca_materiais import materiais_do_projeto
    e = completar_modelo_de_teste(edificio_exemplo())
    edificios = [completar_recursos_recentes(e) if recursos_recentes else e]
    # IU.10 (29/11/2026): o modelo abre com os materiais cadastrados (a biblioteca padrão e os fck do edifício);
    # antes a janela Materiais abria vazia
    return Projeto(obra=Obra("Edifício Exemplo 3D", cliente="Exemplo (sem cliente)", cidade="São Paulo", uf="SP",
                             autores=["Eng. Rodrigo de Almeida Bispo"]),
                   edificios=edificios, materiais=materiais_do_projeto(edificios))


def projeto_com_pranchas(dimensionar_pilares: bool = False) -> Projeto:
    """O exemplo completo com os detalhamentos das fundações e as folhas «Armação de fundações» montadas e salvas
    (aguardando emissão), no formato do escritório (pedido de 15/11/2026 06h04 UTC: «atualizar o edifício modelo
    contendo essas pranchas e detalhamentos»; P.7m6), e a prancha de blocos (P.7n). Os detalhes têm a armadura de
    partida, sem esforços."""
    from tools.prancha_fundacoes import montar, montar_blocos
    projeto = projeto_exemplo()
    montar(projeto)
    montar_blocos(projeto)            # P.7n: a prancha de blocos no formato da 005
    montar_formas(projeto)            # P.7n3: as plantas de fôrmas dos pavimentos com laje
    montar_escadas(projeto)           # P.6g2: a prancha das escadas lisas, no padrão da prancha de escada do escritório
    montar_pilares(projeto, dimensionar_pilares)   # P.7n2: a prancha de pilares no formato da 011
    montar_muros(projeto)             # o muro M1 pelo motor do MuroCalc e o detalhe da P.6c4
    return projeto


def montar_muros(projeto) -> list:
    """Pedido de 16/11/2026 (edifício-modelo completo com os detalhes): uma folha «Det. armadura dos muros» A1 por
    pavimento com muro, com o detalhe de cada muro pela aplicação (`muro_desenho`, P.6c4) e o arranjo do cálculo do
    MuroCalc (`calcular_muro`, D-270). Muro sem cálculo válido fica de fora, com aviso."""
    from estructo.aplicacoes import do_modelo as dmo
    from estructo.aplicacoes import muro_desenho as md
    from estructo.fundacoes.muros.central import calcular_muro
    from tools.prancha_fundacoes import _puxar_em_folhas
    e = projeto.edificios[0]
    folhas = []
    for pav in e.pavimentos:
        docs, avisos = [], []
        for m in getattr(pav, "muros", None) or []:
            try:
                docs += md.documentos(dmo.dados_do_muro(m, calcular_muro(projeto, e, m), e, pav.id))
            except ValueError as erro:
                avisos.append(f"{m.nome}: {erro}")
        if docs:
            folhas += _puxar_em_folhas(e, pav, docs, "Det. armadura dos muros", avisos, numerar_primeira=False)
        for a in avisos:
            print("Aviso:", a)
    return folhas


def montar_pilares(projeto, dimensionar: bool = False) -> list:
    """P.7n2: a folha do edifício «Det. armadura pilares» A1 com o detalhe de cada pilar (U.13c), iguais num detalhe
    só («P1=P4») com o multiplicador, salva e aguardando emissão. `dimensionar`: armação pelo processamento dos pilares
    do modelo (U.13b; passou de 2 h no edifício-modelo em 15/11/2026, por isso só com `--dimensionar-pilares` na
    gravação); senão a de partida sem esforços (D-353), a dos testes e do arquivo de exemplo por enquanto."""
    from types import SimpleNamespace

    from estructo.aplicacoes import pilares_do_modelo as pm
    from tools.prancha_fundacoes import _puxar_em_folhas
    e = projeto.edificios[0]
    resultados = esforcos = None
    if dimensionar:
        resultados, esforcos, _avisos = pm.dimensionar(projeto, e)
    from estructo import criterios as cr
    traspasse = cr.valor_efetivo("pilares_estribos_traspasse", getattr(projeto, "criterios", ()) or (), e.norma,
                                 edificio=e.id).valor                       # D-356
    docs, avisos = pm.documentos(e, resultados, esforcos, traspasse, pm.opcoes_de_detalhamento(projeto, e))
    if not docs:
        return []
    return _puxar_em_folhas(e, SimpleNamespace(id=""), docs, "Det. armadura pilares", avisos, numerar_primeira=False,
                            conteudo="Armação de pilares")


def montar_escadas(projeto) -> list:
    """P.6g2: uma folha «Det. armadura das escadas» A1 por pavimento com escada lisa, com o detalhe de cada lance
    (armação de partida por arranjo, D-266/D-352) e o multiplicador das repetições do pavimento, salva e aguardando
    emissão."""
    from estructo.aplicacoes import escada_lisa as el
    from tools.prancha_fundacoes import _puxar_em_folhas
    e = projeto.edificios[0]
    folhas = []
    for pav in e.pavimentos:
        docs, avisos = el.documentos(e, pav)
        if docs:
            folhas += _puxar_em_folhas(e, pav, docs, "Det. armadura das escadas", avisos, numerar_primeira=False,
                                       conteudo="Escadas e reservatórios")
    return folhas


def montar_formas(projeto) -> list:
    """P.7n3: uma folha «Planta de fôrmas» A1 por pavimento com laje ou viga, salva e aguardando emissão. A folha de
    fôrmas sem vista sai com a planta do pavimento na escala da vista (P.7l1/P.7l2), no carimbo do escritório."""
    from estructo.modelo import emissao as em
    e = projeto.edificios[0]
    folhas = []
    for pav in e.pavimentos:
        if not (getattr(pav, "lajes", None) or getattr(pav, "vigas", None)):
            continue
        if not any(d.tipo == "Título" for d in getattr(pav, "desenhos", [])):
            # o título embaixo da planta, como nas do tipo e da cobertura
            pav.desenhos.append(DesenhoPlanta("Título", pontos=[(7.0, -3.2)], altura_texto=ALTURA_TITULO_MM,
                                              texto=f"PLANTA DE FÔRMAS DO {pav.nome.upper()}"))
        folha = em.Folha("Planta de fôrmas", "Formas", "A1", pav.id)
        e.folhas.append(folha)
        em.salvar_folha(folha)
        folhas.append(folha)
    return folhas


def _gravar(projeto: Projeto, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        destino.unlink()
    print(f"Gravado: {arquivo.salvar(projeto, destino)}")


DIMENSIONAR = "--dimensionar-pilares"     # P.7n2: armação dos pilares pelo processamento (passa de 2 h no modelo)


def main(argv: list[str]) -> int:
    argv = list(argv)
    dimensionar = DIMENSIONAR in argv
    argv = [a for a in argv if a != DIMENSIONAR]
    if len(argv) > 1:
        _gravar(projeto_com_pranchas(dimensionar), Path(argv[1]))
        return 0
    _gravar(projeto_exemplo(recursos_recentes=False), DESTINO)
    _gravar(projeto_com_pranchas(dimensionar), DESTINO_COMPLETO)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
