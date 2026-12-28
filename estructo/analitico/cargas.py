"""K.4b2: cargas nos geradores do Modelo IV (docs/analise/MODELO-ANALITICO.md, seção 7). Sem Qt e sem solver.

Leva as parcelas do somatório (K.4a/K.4b, `cargas.somatorios`) às barras do snapshot, caso a caso ("PP",
"Permanente", "Variável"), como carga distribuída uniforme no trecho deformável de cada barra (`CargaBarra`). O balanço
(soma das cargas nas barras = somatório) é o teste do gerador. Hipóteses em DUVIDAS D-59:
- laje (grelha): carga por área nas barras de laje pela área tributária, metade em cada direção da malha (as duas
  direções cobrem a mesma área): peso de cada barra = largura tributária × comprimento / 2. A soma desses pesos não é
  a área da laje nos bordos irregulares, nos furos, nos pilares e nas faixas das vigas; um fator linear em planta,
  f(x, y) = a + b·x + c·y no meio de cada barra, corrige os pesos para que a resultante e os momentos em torno dos
  dois eixos sejam os da carga uniforme na área da laje (contorno menos furos e aberturas), exatamente;
- o peso próprio da laje (γ × volume recortado, K.4b) entra como carga uniforme equivalente na mesma área;
- viga (grelha e pórtico): o total da viga (carga lançada × comprimento do eixo; peso próprio recortado) se reparte
  pelas barras dela na proporção do trecho do eixo que cada uma cobre (o trecho dentro do pilar não tem barra no
  pórtico, e a carga dele vai às barras vizinhas: resultante exata, momento aproximado);
- pilar (pórtico): γ × volume de cada lance (o sólido inteiro, como no somatório) nas barras do lance, na proporção da
  altura;
- lajes no pórtico: chegam pela transferência da grelha (ANA-02, `transferencia`, S.3b); sem ela o pórtico só leva
  vigas e pilares, com aviso;
- K.4d, carga linear na laje (parede; hipóteses em D-111): a linha é cortada em pedaços de até `PASSO_LINHA`; o peso de
  cada pedaço vai às barras da própria laje e às barras de viga da planta (parede na borda fica sobre a viga) cujo
  trecho fica a menos de R do meio do pedaço, com peso
  (1 − d/R), R = comprimento mediano das barras da laje (o passo da malha); sem barra nesse raio, vai à mais próxima.
  Como na carga por área, um fator linear f(x, y) = a + b·x + c·y corrige os pesos para que a resultante e os momentos
  em torno dos dois eixos sejam os da carga uniforme na linha, exatamente; com malha degenerada ou fator negativo,
  fica só a resultante, com aviso;
- K.9b2, escada (D-114): metade do total de cada caso em cada ponta do lance, como carga linear na largura dele, na
  grelha da cota da ponta (`analitico.escadas`), repartida como a carga linear na laje;
- carga pontual da planta (fatia 1 da frente de cargas, D-461 e D-462): quem recebe é achado pela posição, nesta
  ordem: pilar (o ponto dentro da seção do pilar na planta), viga (a menos de meia largura do eixo de uma barra de
  viga da grelha), laje (o resto). Na grelha entram FZ, MX e MY (os graus de liberdade dela):
  * pilar: força e momentos na ponta de barra mais próxima dentro da seção (o nó de apoio), mais o momento do
    transporte r × F do ponto até ela;
  * viga: força concentrada na barra, na posição projetada no eixo, mais o momento r × F da excentricidade (exato);
  * laje: a força repartida nos três pontos de barra (pontas do trecho deformável) do menor triângulo que contém o
    ponto, com os pesos das coordenadas baricêntricas: resultante e momentos estáticos exatos (a soma dos pesos é 1 e
    o centroide ponderado é o próprio ponto); os momentos MX e MY no vértice de maior peso. Fora de qualquer
    triângulo: na ponta mais próxima com o momento do transporte, com aviso.
  FX e FY (horizontais) não têm grau de liberdade na grelha: entram só no pórtico (viga e pilar, como a força
  vertical) e, na laje, ficam fora do modelo, com aviso (D-461, até o diafragma rígido).
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import replace

from estructo.aco.materiais import PESO_ESPECIFICO
from estructo.analitico import aco
from estructo.analitico import apoio_da_peca as adp
from estructo.analitico import barras_soltas, carga_concentrada_piso
from estructo.analitico import cargas_na_fundacao as cnf
from estructo.analitico import contrato as ct, rampas, temperatura
from estructo.cargas import escadas_helicoidais, guarda_corpos, pisos_metalicos
from estructo.cargas import somatorios as som
from estructo.geometria import nucleo
from estructo.geometria import poligonos as pg
from estructo.geometria import solidos as sol
from estructo.modelo import cargas_da_calha
from estructo.modelo import cargas_steel_deck as csd
from estructo.modelo import formas_nervura
from estructo.modelo import pavimento_tipo as pt
from estructo.modelo.barras_metalicas import FORA_DO_PORTICO
from estructo.modelo.elementos import LAJES_DE_PAINEIS
from estructo.modelo.ids import ordem_estavel
from estructo.modelo.perfis_metalicos import perfil

MOTIVO = {"PP": "peso_proprio", "Permanente": "cargas_lancadas", "Variável": "cargas_lancadas"}
MOTIVO_MOMENTO_ESCADA = "momento_escada"      # K.9d4: o momento concentrado que a escada leva à barra; a transferência o sobe
CORRECAO_GRANDE = 0.5        # |f − 1| acima disso, aviso (a malha cobre mal a laje)
PASSO_LINHA = 0.05           # m, pedaço máximo da carga linear na laje (K.4d)
TRECHO_MINIMO = 1.0e-6        # m, pedaço de carga parcial mais curto que isto fica no resto (o trecho arredonda a 9 casas)


_VIGAS_RS = getattr(nucleo.modulo(), "trechos_das_vigas", None)      # PG.79: cada carga contra todas as barras de viga
_FAIXAS_RS = getattr(nucleo.modulo(), "faixas_das_barras", None)      # PG.82: cada vazio da nervurada nas faixas das barras


def carregar_grelha(projeto, edificio, snap: ct.AnalysisSnapshot, pavimento_id: str,
                    ocorrencia: int = 1) -> ct.AnalysisSnapshot:
    """A grelha da ocorrência com as cargas das lajes e das vigas dela. K.9a2: a grelha de um nível auxiliar (parâmetro
    `nivel_auxiliar` do snapshot) recebe só as cargas dos elementos daquele nível; a do nível 0, só as dos outros."""
    s = som.somar(projeto, edificio, pavimento_id, ocorrencia)
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    nivel = next((p.valor for p in snap.parametros if p.chave == "nivel_auxiliar"), 0)

    das_rampas = rampas.grupo(edificio, pavimento_id, ocorrencia)          # D-2910

    def do_nivel(x) -> bool:
        return rampas.nivel_na_grelha(pt.ler(x, pavimento_id, ocorrencia), das_rampas) == nivel
    totais = _totais(s)
    cargas, diag = [], []
    geo = _Geometria(snap)
    aberturas = defaultdict(list)
    for a in pav.aberturas:
        ra = pt.ler(a, pavimento_id, ocorrencia)
        if len(ra.contorno) >= 3:
            aberturas[ra.laje_id].append([tuple(map(float, q)) for q in ra.contorno])
    # K.4d: parede sobre a viga (na borda da laje): barras de viga da grelha e a meia largura de cada uma
    largura = {v.id: float(pt.ler(v, pavimento_id, ocorrencia).b) for v in pav.vigas}
    vigas_da_grelha = {b.id: largura.get(b.origem[0].elemento_id, 0.0) / 2 for b in snap.barras
                       if b.tipo == "grelha_viga"}
    soltos = {}
    if nivel:                         # BOT.4 (D-1428): o patamar solto vai com os lances (`_cargas_das_escadas`)
        from estructo.analitico import escadas as ae
        soltos = ae.patamares_soltos(edificio, pavimento_id, ocorrencia)
    for laje in sorted((x for x in pav.lajes if do_nivel(x) and x.id not in soltos), key=ordem_estavel):
        r = pt.ler(laje, pavimento_id, ocorrencia)
        if not any(e == laje.id for e, _c in totais) and not getattr(r, "cargas_lineares", None):
            continue
        barras = [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == laje.id]
        partes, avisos = _partes_da_laje(geo, barras, [tuple(map(float, q)) for q in r.contorno],
                                         [[tuple(map(float, q)) for q in f] for f in r.furos if len(f) >= 3]
                                         + aberturas[laje.id], r.nome, laje.id,
                                         _larguras_da_malha(projeto, edificio, snap, r, barras),
                                         direcoes=1 if r.tipo in LAJES_DE_PAINEIS else 2)
        diag += avisos
        uni_tqs = nervurada_uni_tqs(snap, r, barras)
        if uni_tqs:                                            # D-2550: PP e demais casos pela largura da seção
            partes = pp = _partes_com_macicos_uni(projeto, edificio, snap, geo, laje, r, barras) or \
                _faixas_da_nervurada_uni_tqs(projeto, edificio, snap, laje, partes)
        else:
            pp = _sem_o_peso_dos_vazios(projeto, edificio, geo, laje, r, barras, partes, s, totais, diag)
        if _como_o_tqs(projeto, edificio, laje, r):           # D-1076: só nas rodadas de validação
            fatores = _fatores_do_capitel_tqs(geo, r, barras, s.vazios.get(laje.id) or [])
            for i, f in _fatores_das_nervuras_partidas_tqs(geo, r, barras, s.vazios.get(laje.id) or []).items():
                fatores[i] = fatores.get(i, 1.0) * f                                         # D-1077 (K.3d5j)
            if pp is partes:                       # sem vazios: o PP fica como estava, separado dos outros casos
                pp = list(partes)
            partes = [(i, f * fatores.get(i, 1.0)) for i, f in partes]
        tot_laje = _com_area_sem_pilares(projeto, edificio, s, laje.id, totais)          # D-2357
        if uni_tqs and tot_laje is not totais and (laje.id, "PP") in totais \
                and laje.id in getattr(s, "lajes_com_vigas", ()):
            # D-2550: os cantos dos pilares voltam maciços ao PP (γ·h·ΔA, como na D-2358), não na média com os vazios
            a_carga, a_vigas = s.areas_grelha[laje.id]
            tot_laje[(laje.id, "PP")] = totais[(laje.id, "PP")] + som.peso_especifico(projeto, edificio) \
                * float(r.espessura) * (a_vigas - a_carga)
        pp_trelicada = _pp_da_trelicada_pela_secao(projeto, edificio, snap, laje, r, barras, ocorrencia, totais)
        if pp_trelicada is not None:                   # D-2331: o PP da treliçada pela seção de cada barra
            cargas += _pp_da_trelicada_com_o_total(projeto, edificio, geo, laje, r, pp_trelicada, totais, s)   # D-2554
            tot_laje = {k: v for k, v in tot_laje.items() if k != (laje.id, "PP")}
            partes = _bordas_da_trelicada_tqs(projeto, edificio, snap, geo, laje, r, partes, s)    # D-2412
        pp_nervurada = _pp_da_nervurada_tqs(projeto, edificio, snap, geo, laje, r, barras, ocorrencia, totais,
                                            s.vazios.get(laje.id) or [], s)
        if pp_nervurada is not None:                   # D-2355: o PP da nervurada fixo por seção, como o TQS
            cargas += pp_nervurada
            if r.nervura.forma.volume_vazio > 0.0 and not formas_nervura.volume_da_tabela(r.nervura.forma):
                diag.append(ct.Diagnostico("aviso", "K4-VOLUME-FORMA", f"{laje.nome}: o volume do vazio da tabela não é o da fôrma "
                                           "desenhada; peso próprio pelo volume calculado (D-3858)", laje.id))
            tot_laje = {k: v for k, v in tot_laje.items() if k != (laje.id, "PP")}
        por_area_nervurada = _cargas_da_nervurada_tqs(projeto, edificio, snap, geo, laje, r, barras, ocorrencia,
                                                      tot_laje, s)
        if por_area_nervurada is not None:             # D-2358: as cargas por área da nervurada fixas por seção
            cargas += por_area_nervurada
            tot_laje = {k: v for k, v in tot_laje.items() if k[0] != laje.id or k[1] == "PP"}
        if pp is partes or pp_trelicada is not None or pp_nervurada is not None:
            cargas += _distribuir(geo, laje, ocorrencia, partes, tot_laje, r.nome, diag)
        else:                                     # D-1072: o PP pelo volume de cada barra, os demais casos uniformes
            cargas += _distribuir(geo, laje, ocorrencia, partes, {k: v for k, v in tot_laje.items() if k[1] != "PP"},
                                  r.nome, diag)
            cargas += _distribuir(geo, laje, ocorrencia, pp, {(laje.id, "PP"): tot_laje[(laje.id, "PP")]}, r.nome,
                                  diag)                                                     # D-2455: área da grelha
        cargas += _distribuir_lineares(geo, laje, ocorrencia, barras, vigas_da_grelha, r, s, diag,
                                       mais_proxima=_parede_na_mais_proxima(projeto, edificio, laje, r))
        cargas += _pp_dos_capiteis_macica(projeto, edificio, pavimento_id, geo, laje, r, barras, ocorrencia)
    pp_secao = _pp_da_viga_pela_secao(projeto, edificio, snap, pavimento_id)
    for viga in sorted((x for x in pav.vigas if do_nivel(x)), key=ordem_estavel):
        barras = [b for b in snap.barras if b.tipo == "grelha_viga" and b.origem[0].elemento_id == viga.id]
        tot = totais
        if pp_secao is not None and (viga.id, "PP") in totais and barras:
            tot = {k: v for k, v in totais.items() if k != (viga.id, "PP")}
            cargas += pp_secao(viga, barras, ocorrencia)
        cargas += _distribuir(geo, viga, ocorrencia, _partes_por_intervalo(barras), tot, viga.nome, diag,
                              _eixo_sem_carga_no_rigido(projeto, edificio, barras,
                                                        som.comprimento_da_viga(pt.ler(viga, pavimento_id, ocorrencia))))
    for viga in sorted((x for x in pav.vigas if do_nivel(x)), key=ordem_estavel) if (dos_pisos := pisos_metalicos.cargas(edificio)) else ():      # AS.6 (D-3663)
        cargas += pisos_metalicos.nas_barras(geo, viga, ocorrencia, [b for b in snap.barras if b.tipo == "grelha_viga" and b.origem[0].elemento_id == viga.id],
                                             dos_pisos, diag)
    concentradas: list[ct.CargaConcentrada] = []
    cargas += _cargas_das_escadas(projeto, edificio, snap, geo, (pavimento_id, ocorrencia, nivel), vigas_da_grelha,
                                  diag, concentradas)
    if not nivel:                                   # D-461: a carga pontual é do nível da planta
        concentradas += _pontuais_na_grelha(edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, diag)
        concentradas += _coberturas_na_grelha(edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, diag)   # D-464
        concentradas += _trechos_na_grelha(edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, diag,
                                            som.area_entre_faces(projeto, edificio),
                                            _trecho_no_pilar_na_viga(projeto, edificio))            # D-467, D-2426
        concentradas += _regioes_na_grelha(edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, diag)      # D-468
        concentradas += _reservatorios_na_grelha(edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, diag)  # D-470
        concentradas += _piscinas_na_grelha(projeto, edificio, pav, ocorrencia, snap, geo, vigas_da_grelha,
                                            diag)                                                          # D-834
        concentradas += _helicoidais_na_grelha(edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, diag)           # AS.10d
    concentradas += steel_deck_na_grelha(projeto, edificio, pavimento_id, ocorrencia, snap, diag, geo)
    pecas = [(v, ocorrencia, [b for b in snap.barras if b.tipo == "grelha_viga" and b.origem[0].elemento_id == v.id])
             for v in sorted(pav.vigas, key=ordem_estavel) if v.id in adp.barras_rigidas(snap)]
    concentradas += adp.cargas_ate_o_eixo(snap, pecas, cargas)                                # PRE.6b (D-2838)
    cargas, no_apoio = adp.peso_no_ponto_de_apoio(snap, pecas, cargas)                        # PRE.6j (D-2975)
    concentradas += no_apoio
    if _tres_casas_tqs(projeto, edificio):              # VI.11z21 (D-2353): as cargas do FOR*M.GRE do TQS
        cargas = cargas_em_tres_casas_tf(cargas)
    carregada = _com_cargas(snap, cargas, diag, "grelha", concentradas, usuario=_casos_do_usuario(projeto, edificio))
    return temperatura.na_grelha(projeto, edificio, carregada, pav)                          # TR.2 (D-2741)


def _com_area_sem_pilares(projeto, edificio, s, laje_id: str, totais: dict) -> dict:
    """VI.11z28 (D-2357): com o critério `grelha_carga_laje_area_sem_pilares` (padrão sim, como o TQS), as cargas
    distribuídas por área da laje (com o peso próprio desde a D-2455) vão à grelha com a área entre as faces das vigas,
    sem descontar os pilares: o TQS V26 espalha a carga na «Área onde foi distribuída carga» do <planta>.LST
    (obra-padrão, Transição, L1: 23,04 m² = 4,80², contra o AREA 23,026 do LDF, que desconta os cantos dos pilares,
    D-378) e grava no FOR*M.GRE 0,2 tf/m² (permanente) · 0,35/2 · 23,04/22,715 = 0,03550 tf/m → «−.036» (com 23,026,
    0,03548 → «−.035»). O somatório da planta segue com a área do LDF (a carga lançada); só a grelha leva a mais.
    Regiões, cargas lineares e pontuais ficam como estão."""
    areas = getattr(s, "areas_grelha", {}).get(laje_id)
    if areas is None or areas[0] <= 0.0 or abs(areas[1] - areas[0]) <= 1e-12:
        return totais
    from estructo import criterios as cr
    if not cr.valor_efetivo("grelha_carga_laje_area_sem_pilares", projeto.criterios, edificio.norma,
                            edificio=edificio.id).valor:
        return totais
    f = areas[1] / areas[0]
    # VI.11d3c5 (D-2455): o PP da laje apoiada em vigas também (EST-OP-CARGAS-16B, TQS V25, Tipo 1: o FOR0005M.GRE leva
    # 806,54 kN de PP nas barras das 8 lajes de 12 cm = γ·h·273,78 m² com as 3 casas; com a área de carga, 272,75 m²,
    # 802,43). A laje lisa (nenhuma viga a corta) segue com o PP sem os pilares: não medido no TQS. A nervurada e a
    # treliçada tiram o PP daqui e o refazem pela seção (D-2355, D-2331), com a mesma área (D-2358)
    com_pp = laje_id in getattr(s, "lajes_com_vigas", ())
    return {k: (v * f if k[0] == laje_id and (com_pp or k[1] != "PP") else v) for k, v in totais.items()}


def _tres_casas_tqs(projeto, edificio) -> bool:
    from estructo import criterios as cr
    return bool(cr.valor_efetivo("grelha_cargas_tres_casas_tqs", projeto.criterios, edificio.norma,
                                 edificio=edificio.id).valor)


def _tres_casas(valor_tf: float) -> float:
    """O número como o TQS o grava no .GRE: 3 casas em tf/m, a meia unidade para longe do zero."""
    return math.copysign(math.floor(abs(valor_tf) * 1000.0 + 0.5) / 1000.0, valor_tf)


def cargas_em_tres_casas_tf(cargas: list) -> list:
    """VI.11z21 (D-2353): o TQS V26 grava cada carga distribuída da grelha no FOR*M.GRE com 3 casas em tf/m, por
    barra e por caso (PP, Permanente, Variável em separado; obra-padrão, Tipo: L1 0,0506 → 0,051, 0,01687 → 0,017,
    0,01629 → 0,016), e resolve a grelha com esses números (o solver independente do .GRE reproduz o deslocamento do
    RSX do TQS caso a caso). Aqui a soma das cargas de cada barra em cada caso vai ao número de 3 casas (kN/m pelo
    fator tf → kN) e cada parcela leva a mesma proporção. Só com o critério `grelha_cargas_tres_casas_tqs` (desligado:
    só para isolar o efeito numa rodada de comparação, `validar_obra --criterio grelha_cargas_tres_casas_tqs=1`)."""
    from estructo.unidades import KN_POR_TF
    total: dict[tuple[str, str], list[float]] = defaultdict(list)
    for c in cargas:
        if getattr(c, "trecho", None) is None:          # a carga parcial (S.3e) fica exata
            total[(c.barra_id, c.caso)].append(c.q[2])
    fator = {}
    for k, qs in total.items():
        q = math.fsum(qs)
        fator[k] = _tres_casas(q / KN_POR_TF) * KN_POR_TF / q if q else 1.0
    return [c if getattr(c, "trecho", None) is not None else
            replace(c, q=(c.q[0], c.q[1], c.q[2] * fator[(c.barra_id, c.caso)])) for c in cargas]


def _parede_na_mais_proxima(projeto, edificio, laje, r) -> bool:
    """D-2100: na treliçada, a carga linear (parede) vai à barra mais próxima de cada pedaço, como o TQS (critério
    `grelha_parede_trelicada_mais_proxima`); nas outras lajes, espalhada (D-111)."""
    if getattr(r, "tipo", None) != "Treliçada" or not getattr(r, "cargas_lineares", None):
        return False
    from estructo import criterios as cr
    return cr.valor_efetivo("grelha_parede_trelicada_mais_proxima", projeto.criterios, edificio.norma,
                            edificio=edificio.id, elemento=laje.id).valor >= 0.5


def _como_o_tqs(projeto, edificio, laje, r) -> bool:
    if r.tipo != "Nervurada" or getattr(r, "nervura", None) is None:
        return False
    from estructo import criterios as cr
    return cr.valor_efetivo("grelha_carga_capitel_tqs", projeto.criterios, edificio.norma, edificio=edificio.id,
                            elemento=laje.id).valor >= 0.5


def _fatores_do_capitel_tqs(geo, r, barras, vazios) -> dict[str, float]:
    """D-1076 (critério `grelha_carga_capitel_tqs`, só para validar contra o TQS): fator de cada barra da nervurada
    para repartir as cargas de área como o .GRE do TQS V26. O TQS carrega cada barra pela largura da seção dela, e em
    volta do capitel as larguras passam a área: no Piso 2 do EST-CT-D4-P2 (capitel 2,40 m, intereixo 0,60, uma divisão
    adicional, linhas a cada s = 0,30), as barras do capitel têm b = 2,40/7 = W/(W − s) · s (0,343) e as da faixa
    maciça entre o capitel e o primeiro vazio têm b = intereixo − nervura embaixo (0,505). Medido: 35 a 45 % a mais de G
    na região maciça em volta de cada capitel (TQS 31 a 34 kN, área real 23 a 26). Aqui, a faixa de cada barra (a
    largura tributária, centrada) recebe o fator W/(W − s) na parte dentro do capitel e (intereixo − bw)/s na parte
    maciça fora dele (da nervura antes do primeiro vazio à depois do último), com s = intereixo/2; fora, 1. A soma
    cresce (no .GRE o total de G passa só 1,3 %, porque as faixas junto das vigas, mais estreitas, levam menos; isso
    não se copia: normalizar tira carga também de perto dos pilares internos). Só nas cargas de área que não são o PP:
    o PP do TQS em volta do capitel passa só 8 % (D-1076), e com estes fatores ele passaria 25 %."""
    from estructo.modelo import formas_nervura as fn
    n = r.nervura
    forma = n.forma
    ca, sa = math.cos(math.radians(n.angulo)), math.sin(math.radians(n.angulo))
    caixas = []
    for cap in n.capiteis:
        if len(cap) < 3:
            continue
        xs, ys = [float(q[0]) for q in cap], [float(q[1]) for q in cap]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        bloco = [x0, x1, y0, y1]
        for k, (lo, hi), (a, b) in ((0, (x0, x1), (y0, y1)), (1, (y0, y1), (x0, x1))):
            na_faixa = [(v[0], v[1], v[2], v[3]) for v in
                        ((min(q[0] for q in base), max(q[0] for q in base), min(q[1] for q in base),
                          max(q[1] for q in base)) for base, _vol in vazios)
                        if (v[2] < b and v[3] > a if k == 0 else v[0] < b and v[1] > a)]
            e = forma.intereixo_x if k == 0 else forma.intereixo_y
            antes = [(v[1] if k == 0 else v[3], (v[1] - v[0]) if k == 0 else (v[3] - v[2])) for v in na_faixa
                     if (v[1] if k == 0 else v[3]) <= lo + 1e-6]
            depois = [(v[0] if k == 0 else v[2], (v[1] - v[0]) if k == 0 else (v[3] - v[2])) for v in na_faixa
                      if (v[0] if k == 0 else v[2]) >= hi - 1e-6]
            if antes:
                borda, larg = max(antes)
                bloco[2 * k] = min(lo, borda + (e - larg) / 2)
            if depois:
                borda, larg = min(depois)
                bloco[2 * k + 1] = max(hi, borda - (e - larg) / 2)
        caixas.append(((x0, x1, y0, y1), tuple(bloco)))
    if not caixas:
        return {}
    fatores = {}
    for b in barras:
        (pa, pb, comp) = geo.trecho(b.id)
        if comp <= 0.0 or not (b.largura_tributaria or 0) > 0:
            continue
        along_x = abs((pb[0] - pa[0]) * ca + (pb[1] - pa[1]) * sa) >= 0.5 * comp
        e = forma.intereixo_y if along_x else forma.intereixo_x      # espaçamento das linhas paralelas à barra
        sec = fn.secao_da_nervura(forma, "x" if along_x else "y", n.capa)
        if not e > 0.0 or sec is None:
            continue
        s_lin = e / 2
        w = b.largura_tributaria / 2
        tx, ty = (pb[0] - pa[0]) / comp, (pb[1] - pa[1]) / comp
        faixa = [(pa[0] - ty * w, pa[1] + tx * w), (pb[0] - ty * w, pb[1] + tx * w),
                 (pb[0] + ty * w, pb[1] - tx * w), (pa[0] + ty * w, pa[1] - tx * w)]
        total = abs(pg.area_assinada(faixa))
        extra = 0.0
        for (x0, x1, y0, y1), (bx0, bx1, by0, by1) in caixas:
            W = (y1 - y0) if along_x else (x1 - x0)
            f_cap = W / (W - s_lin) if W > s_lin else 1.0
            f_faixa = (e - sec.bw_inferior) / s_lin
            no_cap = _recortar(faixa, x0, y0, x1, y1)
            no_bloco = _recortar(faixa, bx0, by0, bx1, by1)
            a_cap = abs(pg.area_assinada(no_cap)) if len(no_cap) >= 3 else 0.0
            a_bloco = abs(pg.area_assinada(no_bloco)) if len(no_bloco) >= 3 else 0.0
            extra += (f_cap - 1.0) * a_cap + (f_faixa - 1.0) * max(0.0, a_bloco - a_cap)
        if extra > 1e-12 and total > 1e-12:
            fatores[b.id] = 1.0 + extra / total
    return fatores


# D-1077 (K.3d5j): carga de G e Q que o TQS V26 deixa numa nervura partida em duas, sobre a de uma nervura inteira.
# Medido no FOR0004M.GRE do Piso 2 do EST-CT-D4-P2: duas meias nervuras (seção 7, b = 0,0475) com 0,059 kN/m de G cada,
# 0,118 no par, contra 0,588 kN/m de uma nervura (0,20 tf/m² × intereixo/2). Valor medido, não deduzido de regra.
FATOR_NERVURA_PARTIDA_TQS = 0.118 / 0.588


def _fatores_das_nervuras_partidas_tqs(geo, r, barras, vazios) -> dict[str, float]:
    """D-1077 (K.3d5j; critério `grelha_carga_capitel_tqs`, só para validar contra o TQS; decisão pela recomendação,
    30/11/2026, Eng. Rodrigo fora): quando a borda de um furo da nervurada cai sobre o eixo de uma nervura, o TQS leva
    essa linha de ponta a ponta da laje e troca a nervura por duas meias nervuras a ±bw/4 do eixo, que recebem só 20 %
    da carga de área (FATOR_NERVURA_PARTIDA_TQS). No Piso 2 do EST-CT-D4-P2: furo de 2,0 a 2,6 (y = 2,0 e 2,6) e shaft
    com x = 17,5, 22 kN de G a menos no piso. Aqui, cada barra de laje sobre essa linha (na direção dela) recebe o
    fator. O eixo de nervura é achado pelos vazios: a meia nervura (intereixo − vão do vazio)/2 depois da face dele.
    Só nas cargas de área que não são o PP (D-1076)."""
    n = r.nervura
    forma = n.forma
    if abs(math.sin(math.radians(n.angulo))) > 1e-9:
        return {}
    eixos = {0: set(), 1: set()}            # 0: linhas x = c (barras em y); 1: linhas y = c (barras em x)
    for base, _vol in vazios:
        xs, ys = [q[0] for q in base], [q[1] for q in base]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        mx, my = (forma.intereixo_x - (x1 - x0)) / 2, (forma.intereixo_y - (y1 - y0)) / 2
        eixos[0].update((round(x0 - mx, 3), round(x1 + mx, 3)))
        eixos[1].update((round(y0 - my, 3), round(y1 + my, 3)))
    linhas = {0: set(), 1: set()}
    for furo in r.furos:
        if len(furo) < 3:
            continue
        xs, ys = [float(q[0]) for q in furo], [float(q[1]) for q in furo]
        for k, valores in ((0, (min(xs), max(xs))), (1, (min(ys), max(ys)))):
            for c in valores:
                if any(abs(c - e) <= 1e-3 for e in eixos[k]):
                    linhas[k].add(c)
    if not linhas[0] and not linhas[1]:
        return {}
    fatores = {}
    for b in barras:
        pa, pb, comp = geo.trecho(b.id)
        if comp <= 0.0:
            continue
        if abs(pa[0] - pb[0]) <= 1e-6 and any(abs(pa[0] - c) <= 1e-3 for c in linhas[0]):
            fatores[b.id] = FATOR_NERVURA_PARTIDA_TQS
        elif abs(pa[1] - pb[1]) <= 1e-6 and any(abs(pa[1] - c) <= 1e-3 for c in linhas[1]):
            fatores[b.id] = FATOR_NERVURA_PARTIDA_TQS
    return fatores


def _grade_de_caixas(caixas: list[tuple[float, float, float, float]]):
    """PG.42: (lado, {célula: [índices das caixas]}) de uma grade de células do tamanho da maior caixa; cada caixa
    entra nas células que ela toca e nas vizinhas (folga)."""
    lado = max(max((c[2] - c[0] for c in caixas), default=1.0), max((c[3] - c[1] for c in caixas), default=1.0), 1e-3)
    grade: dict[tuple[int, int], list[int]] = defaultdict(list)
    for k, c in enumerate(caixas):
        for gx in range(math.floor(c[0] / lado) - 1, math.floor(c[2] / lado) + 2):
            for gy in range(math.floor(c[1] / lado) - 1, math.floor(c[3] / lado) + 2):
                grade[(gx, gy)].append(k)
    return lado, grade


def _caixas_que_podem_tocar(grade, x0: float, y0: float, x1: float, y1: float) -> list[int]:
    """PG.42: índices, em ordem, de todas as caixas da grade que podem se sobrepor ao retângulo (x0, y0)–(x1, y1) (um
    superconjunto das que se sobrepõem: o teste exato fica com quem chama)."""
    lado, celulas = grade
    achadas = set()
    for gx in range(math.floor(x0 / lado), math.floor(x1 / lado) + 1):
        for gy in range(math.floor(y0 / lado), math.floor(y1 / lado) + 1):
            achadas.update(celulas.get((gx, gy), ()))
    return sorted(achadas)


def _sem_o_peso_dos_vazios(projeto, edificio, geo, laje, r, barras, partes, s, totais, diag):
    """K.3d5c (D-1072): na nervurada, o peso próprio vai às barras como no .GRE do TQS, cada barra com o volume da
    região dela: a laje inteira como maciça (γ·h pela área tributária corrigida, D-59) menos o peso de cada vazio
    descontado no somatório, (γ − γ do enchimento)·V, repartido entre as barras cuja faixa (a barra com a largura
    tributária dela, centrada, até um intereixo) cobre a base do vazio, na proporção da área coberta. Assim as faixas maciças (capitel,
    contorno dos pilares e das vigas) levam o peso de maciça e as nervuras o delas; a carga uniforme equivalente na laje
    inteira tirava peso de perto dos pilares. Medido no .GRE do Piso 2 do EST-CT-D4-P2 (TQS V26): capitel 0,129 tf/m por
    barra (0,343 · 0,30 · 2,5 / 2) e nervura 0,092 tf/m. A resultante é o peso próprio do somatório; os casos que não
    são o PP seguem uniformes. Devolve as frações (barra, fração do PP) para `_distribuir`; sem vazios, as próprias
    `partes`."""
    total = totais.get((laje.id, "PP"), 0.0)
    vazios = s.vazios.get(laje.id) if r.tipo == "Nervurada" else None
    if not vazios or total <= 0.0 or not partes:
        return partes
    gama = som.peso_especifico(projeto, edificio) - float(getattr(r.nervura, "peso_enchimento", 0.0) or 0.0)
    forma = r.nervura.forma
    ca, sa = math.cos(math.radians(r.nervura.angulo)), math.sin(math.radians(r.nervura.angulo))

    def faixa(b):
        # meia largura da faixa da barra: a tributária, até meio intereixo das nervuras da direção dela (a nervura de
        # borda tem tributária maior de um lado só; a faixa simétrica com ela inteira pegaria vazio do vizinho)
        (pa, pb, comp) = geo.trecho(b.id)
        along_x = comp > 0.0 and abs((pb[0] - pa[0]) * ca + (pb[1] - pa[1]) * sa) >= 0.5 * comp
        e = forma.intereixo_x if along_x else forma.intereixo_y
        return min(b.largura_tributaria, e) / 2 if e > 0.0 else b.largura_tributaria / 2
    trechos = {b.id: (geo.trecho(b.id), faixa(b)) for b in barras}
    caixas = {}
    for i, ((pa, pb, comp), w) in trechos.items():
        caixas[i] = (min(pa[0], pb[0]) - w, min(pa[1], pb[1]) - w, max(pa[0], pb[0]) + w, max(pa[1], pb[1]) + w)
    tirar: dict[str, float] = defaultdict(float)
    # PG.42 (11/12/2026): grade das caixas das barras, para cada vazio testar só as barras das células que a caixa dele
    # toca (antes, todas as barras da laje por vazio: OBRA-7, milhares de cubetas × milhares de barras). A grade só
    # escolhe candidatas, com folga; o teste exato e a ordem (a de `trechos`) seguem os de antes.
    itens = list(trechos.items())
    grade = _grade_de_caixas([caixas[i] for i, _t in itens])
    no_nucleo = _FAIXAS_RS([t for _i, t in itens]) if _FAIXAS_RS is not None else None
    for base, volume in vazios:
        xs, ys = [q[0] for q in base], [q[1] for q in base]
        cobre = {}
        candidatas = _caixas_que_podem_tocar(grade, min(xs), min(ys), max(xs), max(ys))
        areas = no_nucleo.cobertas(base, candidatas) if no_nucleo is not None else None
        if areas is not None:
            cobre = {itens[k][0]: area for k, area in areas}
            candidatas = ()
        for k in candidatas:
            i, ((pa, pb, comp), w) = itens[k]
            c = caixas[i]
            if comp <= 0.0 or max(xs) <= c[0] or min(xs) >= c[2] or max(ys) <= c[1] or min(ys) >= c[3]:
                continue
            tx, ty = (pb[0] - pa[0]) / comp, (pb[1] - pa[1]) / comp
            local = [((q[0] - pa[0]) * tx + (q[1] - pa[1]) * ty, -(q[0] - pa[0]) * ty + (q[1] - pa[1]) * tx)
                     for q in base]
            recorte = _recortar(local, 0.0, -w, comp, w)
            area = abs(pg.area_assinada(recorte)) if len(recorte) >= 3 else 0.0
            if area > 1e-9:
                cobre[i] = area
        soma = sum(cobre.values())
        if soma <= 0.0:
            continue                       # vazio sem barra em volta: o peso dele fica na carga uniforme (hipótese)
        for i, area in cobre.items():
            tirar[i] += gama * volume * area / soma
    macica = total + sum(tirar.values())
    novas = [(i, (macica * f - tirar.get(i, 0.0)) / total) for i, f in partes]
    if any(f < 0.0 for _i, f in novas):
        diag.append(ct.Diagnostico("aviso", "K4-VAZIOS", f"{r.nome}: o peso dos vazios passa o de maciça em alguma "
                                   "barra; o peso próprio fica uniforme na laje (D-1072)", laje.id))
        return partes
    return novas


def _sobre_laje(edificio, grelha, ponto) -> bool:
    """O ponto fica numa laje da grelha (planta, ocorrência, nível)."""
    pav_id, k, nivel = grelha
    pav = next(p for p in edificio.pavimentos if p.id == pav_id)
    das_rampas = rampas.grupo(edificio, pav_id, k)
    for laje in pav.lajes:
        r = pt.ler(laje, pav_id, k)
        if rampas.nivel_na_grelha(r, das_rampas) == nivel and len(r.contorno) >= 3 and \
                pg.ponto_no_poligono(ponto, [tuple(map(float, q)) for q in r.contorno]) != pg.FORA:
            return True
    return False


def _cargas_das_escadas(projeto, edificio, snap, geo, grelha, vigas, diag,
                        concentradas: list | None = None) -> list[ct.CargaBarra]:
    """K.9b2 (D-114): a metade de cada caso da escada em cada ponta, como carga linear na largura do lance, na grelha da
    cota da ponta (de qualquer planta). A ponta de uma escada desta planta sem grelha na cota fica fora, com aviso."""
    from estructo.analitico import escadas as ae
    saida: list[ct.CargaBarra] = []
    pontas = [*ae.pontas(edificio), *rampas.pes(projeto, edificio)]
    if not pontas:
        return saida
    barras = [b for b in snap.barras if b.tipo == "grelha_laje"]
    somas: dict[tuple[str, int], dict] = {}
    das_rampas = {p.escada_id for p in pontas if p.rampa}
    for p in pontas:
        da_planta = (p.pavimento_id, p.ocorrencia, 0) == grelha
        if p.grelha is None:
            if da_planta and p.especial:
                diag.append(ct.Diagnostico("aviso", "K9-ESCADA-SEM-APOIO", f"{p.nome}: nenhuma planta nem nível auxiliar "
                                           f"na cota {p.z:.3f} m do {p.ponta}; a reação da escada nele fica fora do "
                                           "modelo", p.escada_id))
            elif da_planta and p.rampa:
                diag.append(ct.Diagnostico("aviso", "K9-ESCADA-SEM-APOIO", f"{p.nome}: nenhuma planta nem nível auxiliar "
                                           f"na cota {p.z:.3f} m do {p.ponta} da rampa; a carga dele fica fora do modelo "
                                           "(D-2912)", p.escada_id))
            elif da_planta:
                diag.append(ct.Diagnostico("aviso", "K9-ESCADA-SEM-APOIO", f"{p.nome}: nenhuma planta nem nível "
                                           f"auxiliar na cota {p.z:.3f} m do {p.ponta}; a metade do lance que iria a "
                                           "ele fica fora do modelo", p.escada_id))
            continue
        if rampas.grelha_da_ponta(edificio, p) != grelha or (p.fator == 0.0 and not p.patamares):
            continue                   # BOT.4 (D-1428): a ponta sobre o patamar solto não leva nada
        chave = (p.pavimento_id, p.ocorrencia)
        if chave not in somas:
            somas[chave] = _totais_da_planta(projeto, edificio, chave, das_rampas)
        if p.especial:
            saida += _reacao_da_escada_especial(projeto, edificio, geo, grelha, barras, vigas, p, somas, diag, concentradas,
                                                 das_rampas)
            continue
        if p.patamares or p.fator != 0.5:
            nomes = {x.id: x.nome for x in next(v for v in edificio.pavimentos if v.id == p.pavimento_id).lajes}
            diag.append(ct.Diagnostico("aviso", "K9-ESCADA-PATAMAR", f"{p.nome}: o lance chega num patamar sem apoio "
                                       f"({', '.join(nomes.get(l, l) for l, _f in p.patamares)}); o lance inteiro e "
                                       f"{' e '.join(f'{f:.0%}' for _l, f in p.patamares)} do patamar no {p.ponta} "
                                       "(viga quebrada, hipótese D-1428)", p.escada_id))
        if not barras and not vigas:
            diag.append(ct.Diagnostico("aviso", "K4-SEM-BARRA", f"{p.nome}: sem barra no modelo no {p.ponta}; a metade "
                                       "do lance fica fora do balanço", p.escada_id))
            continue
        partes, avisos = _partes_da_linha(geo, barras, vigas, list(p.pontos), f"{p.nome}, {p.ponta}", p.escada_id)
        diag += avisos
        meio = ((p.pontos[0][0] + p.pontos[1][0]) / 2, (p.pontos[0][1] + p.pontos[1][1]) / 2)
        sobre_viga = any(pg.distancia_ponto_segmento(meio, a[:2], c[:2]) <= vigas[bid] + 0.01
                         for bid in vigas for a, c, _l in (geo.trecho(bid),))
        if not sobre_viga and not _sobre_laje(edificio, grelha, meio):
            diag.append(ct.Diagnostico("aviso", "K9-ESCADA-LONGE", f"{p.nome}: o {p.ponta} não fica sobre viga nem laje "
                                       "desta grelha; a metade vai às barras mais próximas (resultante e momentos "
                                       "preservados, D-111)", p.escada_id))
        diag.append(ct.Diagnostico("aviso", "K9-ESCADA-APOIO", f"{p.nome}: metade do peso e das cargas "
                                   + (f"da rampa no {p.ponta}, que na planta dela é apoio rígido (D-2912)" if p.rampa else
                                      f"do lance no {p.ponta}, sem a escada no modelo de barras (D-114, até o K.3d)"),
                                   p.escada_id))
        if p.braco_torcao and partes and concentradas is not None:
            # K.9b5 (D-116, resposta de 12/11/2026 09h41): a viga do balanço leva a carga excêntrica; na ponta, a metade
            # da carga Q/2 a um braço t da viga dá o momento (Q/2)·t em torno da linha de subida (r × F, com r da viga
            # ao meio da largura e F para baixo: t·(Q/2)·u, u do pé para o topo, t > 0 com a viga à esquerda)
            (ux, uy), t = p.direcao, p.braco_torcao
            barra_id = max(partes, key=lambda x: x[1])[0]
            a, c, comp = geo.trecho(barra_id)
            meio = ((p.pontos[0][0] + p.pontos[1][0]) / 2, (p.pontos[0][1] + p.pontos[1][1]) / 2)
            dx, dy = c[0] - a[0], c[1] - a[1]
            posicao = min(max(((meio[0] - a[0]) * dx + (meio[1] - a[1]) * dy) / comp, 0.0), comp) if comp else 0.0
            textos = []
            for caso in _casos_da_ponta(somas[chave], p):
                metade = _total_da_ponta(somas[chave], p, caso)
                if metade == 0.0:
                    continue
                m = metade * t
                textos.append(f"{caso} {abs(m):.3f} kN·m")
                origem = (ct.OrigemAnalitica(p.escada_id, p.revisao, "carga", None, p.ocorrencia, 1, MOTIVO_MOMENTO_ESCADA),)
                concentradas.append(ct.CargaConcentrada(
                    ct.id_curto("M", caso, barra_id, p.escada_id, p.ponta, p.ocorrencia), caso, barra_id, posicao,
                    (0.0, 0.0, 0.0), (m * ux, m * uy, 0.0), origem))
            diag.append(ct.Diagnostico("aviso", "K9-ESCADA-TORCAO", f"{p.nome}: viga do balanço com torção; momento "
                                       f"no {p.ponta} (metade da carga × braço de {abs(t):.3f} m): "
                                       f"{'; '.join(textos)}, aplicado na barra mais carregada", p.escada_id))
        for caso in _casos_da_ponta(somas[chave], p):
            total = _total_da_ponta(somas[chave], p, caso)
            if total == 0.0:
                continue
            origem = (ct.OrigemAnalitica(p.escada_id, p.revisao, "carga", None, p.ocorrencia, 1, MOTIVO.get(caso, "cargas_lancadas")),)
            for barra_id, fracao, trecho in partes:
                _a, _b, comp = geo.trecho(barra_id)
                largura = comp if trecho is None else trecho[1] - trecho[0]
                saida.append(ct.CargaBarra(ct.id_curto("C", caso, barra_id, p.escada_id, p.ponta, p.ocorrencia,
                                                       *_sufixo(trecho)), caso, barra_id,
                                           (0.0, 0.0, -total * fracao / largura), origem, trecho))
    return saida


def _escada_na_ocorrencia(edificio, p):
    from estructo.modelo import pavimento_tipo as pt
    pav = next(x for x in edificio.pavimentos if x.id == p.pavimento_id)
    return pt.ler(next(x for x in pav.escadas if x.id == p.escada_id), pav.id, p.ocorrencia)


def _totais_da_planta(projeto, edificio, chave: tuple[str, int], das_rampas=frozenset()) -> dict:
    """{(elemento, caso): kN} da ocorrência `chave` da planta."""
    somatorio = som.somar(projeto, edificio, *chave)
    saida = _totais(somatorio)
    for q in somatorio.parcelas:                      # D-2912: a carga linear e a de região da rampa também vão ao pé
        if getattr(q, "parte", "") and q.elemento_id in das_rampas:
            saida[(q.elemento_id, q.caso)] = saida.get((q.elemento_id, q.caso), 0.0) + q.total
    return saida


def _acoes_da_escada_na_ponta(projeto, edificio, p, somas: dict, das_rampas=frozenset()) -> dict[str, tuple[tuple, tuple]]:
    """{caso: (força, momento no meio da linha da ponta)}, em kN e kN·m nos eixos da planta, do que a escada em L, em U ou helicoidal
    (D-2801), ou o conjunto de dois lances e um patamar solto (D-3006), aplica no apoio da ponta `p`. `somas`: os totais já lidos, que os
    pés das rampas também usam (`das_rampas`, `_totais_da_planta`)."""
    from estructo.escadas_especiais import no_modelo as nm

    def totais(chave):
        if chave not in somas:
            somas[chave] = _totais_da_planta(projeto, edificio, chave, das_rampas)
        return somas[chave]
    parcelas = []                                     # (caso, kN, reação por kN)
    if p.conjunto is not None:
        por_trecho = nm.reacoes_do_conjunto(p.conjunto)
        for trecho, elemento_id, *chave in p.conjunto.pecas:
            tot = totais(tuple(chave))
            parcelas += [(c, tot[(elemento_id, c)], por_trecho[trecho]) for c in _casos_com_total(tot, elemento_id)
                         if tot.get((elemento_id, c))]
    else:
        tot = totais((p.pavimento_id, p.ocorrencia))
        casos = [c for c in _casos_com_total(tot, p.escada_id) if tot.get((p.escada_id, c))]
        unitarias = nm.reacoes(_escada_na_ocorrencia(edificio, p)) if casos else {}
        parcelas = [(c, tot[(p.escada_id, c)], nm.reacao_do_caso(unitarias, c, p.ponta)) for c in casos]
    saida: dict[str, tuple[tuple, tuple]] = {}
    for caso, total, u in parcelas:
        f, m = saida.get(caso, ((0.0,) * 3, (0.0,) * 3))
        saida[caso] = (tuple(a + total * x for a, x in zip(f, u.forca)), tuple(a + total * x for a, x in zip(m, u.momento)))
    if p.conjunto is not None:             # o lance torto ou com sobra acaba fora do fim do eixo calculado: o momento vai com a força
        dx, dy = (q - (a + b) / 2 for q, a, b in zip(p.conjunto.ponto, *p.pontos))
        saida = {c: (f, (m[0] + dy * f[2], m[1] - dx * f[2], m[2] + dx * f[1] - dy * f[0])) for c, (f, m) in saida.items()}
    return saida


FATIAS_DA_PONTA = 6              # pedaços da linha da ponta em que a reação que varia na largura vira carga uniforme


def _reacao_da_escada_especial(projeto, edificio, geo, grelha, barras, vigas, p, somas, diag,
                               concentradas: list | None, das_rampas=frozenset()) -> list[ct.CargaBarra]:
    """K.9d4 (D-2801, D-3006): a reação da escada em L, em U ou helicoidal na ponta `p`. A vertical vai na linha da ponta variando
    linearmente na largura, com a resultante e o momento em torno do eixo do lance que a análise dá; o momento do engaste, em torno da
    linha, na barra mais carregada, como a torção do balanço. O empuxo e o momento de eixo vertical não têm
    grau de liberdade na grelha: vão ao pórtico (`_empuxo_das_escadas`)."""
    acoes = _acoes_da_escada_na_ponta(projeto, edificio, p, somas, das_rampas)
    if not acoes:
        return []
    if not barras and not vigas:
        diag.append(ct.Diagnostico("aviso", "K4-SEM-BARRA", f"{p.nome}: sem barra no modelo no {p.ponta}; a reação da "
                                   "escada nele fica fora do balanço", p.escada_id))
        return []
    (xa, ya), (xb, yb) = p.pontos
    n, largura = FATIAS_DA_PONTA, math.hypot(xb - xa, yb - ya)
    tx, ty = (xb - xa) / largura, (yb - ya) / largura
    fatias, avisos = [], []                           # (abscissa a partir do meio da linha, partes)
    for i in range(n):
        pontos = [(xa + (xb - xa) * k / n, ya + (yb - ya) * k / n) for k in (i, i + 1)]
        partes, novos = _partes_da_linha(geo, barras, vigas, pontos, f"{p.nome}, {p.ponta}", p.escada_id)
        fatias.append((largura * ((i + 0.5) / n - 0.5), partes))
        avisos += [a for a in novos if a not in avisos]
    diag += avisos
    if not all(partes for _s, partes in fatias):
        return []
    meio = ((xa + xb) / 2, (ya + yb) / 2)
    sobre_viga = any(pg.distancia_ponto_segmento(meio, a[:2], c[:2]) <= vigas[bid] + 0.01
                     for bid in vigas for a, c, _l in (geo.trecho(bid),))
    if not sobre_viga and not _sobre_laje(edificio, grelha, meio):
        diag.append(ct.Diagnostico("aviso", "K9-ESCADA-LONGE", f"{p.nome}: o {p.ponta} não fica sobre viga nem laje "
                                   "desta grelha; a reação vai às barras mais próximas, sem o momento "
                                   "da distância até elas", p.escada_id))
    peso: dict[str, float] = defaultdict(float)
    for _s, partes in fatias:
        for barra_id, fracao, _t in partes:
            peso[barra_id] += fracao
    maior = max(peso, key=peso.get)
    a, c, comp = geo.trecho(maior)
    dx, dy = c[0] - a[0], c[1] - a[1]
    posicao = min(max(((meio[0] - a[0]) * dx + (meio[1] - a[1]) * dy) / comp, 0.0), comp) if comp else 0.0
    saida, textos = [], []
    braco2 = sum(s * s for s, _p in fatias)
    for caso, (f, m) in acoes.items():
        origem = (ct.OrigemAnalitica(p.escada_id, p.revisao, "carga", None, p.ocorrencia, 1, MOTIVO.get(caso, "cargas_lancadas")),)
        no_eixo, na_linha = m[0] * ty - m[1] * tx, m[0] * tx + m[1] * ty       # r × F com r = s·t e F vertical
        kn: dict[tuple, float] = defaultdict(float)
        for s, partes in fatias:
            for barra_id, fracao, trecho in partes:
                kn[(barra_id, trecho)] += (f[2] / n + no_eixo * s / braco2) * fracao
        for (barra_id, trecho), total in kn.items():
            L = geo.trecho(barra_id)[2] if trecho is None else trecho[1] - trecho[0]
            saida.append(ct.CargaBarra(ct.id_curto("C", caso, barra_id, p.escada_id, p.ponta, p.ocorrencia, *_sufixo(trecho)),
                                       caso, barra_id, (0.0, 0.0, total / L), origem, trecho))
        if concentradas is not None and abs(na_linha) > 1e-6 * abs(f[2]):
            concentradas.append(ct.CargaConcentrada(
                ct.id_curto("M", caso, maior, p.escada_id, p.ponta, p.ocorrencia), caso, maior, posicao, (0.0, 0.0, 0.0),
                (na_linha * tx, na_linha * ty, 0.0),
                (ct.OrigemAnalitica(p.escada_id, p.revisao, "carga", None, p.ocorrencia, 1, MOTIVO_MOMENTO_ESCADA),)))
        textos.append(f"{caso} {-f[2]:.2f} kN e empuxo de {math.hypot(*f[:2]):.2f} kN".replace(".", ","))
    quem = "da escada" if p.conjunto is None else f"de {p.conjunto.nome} juntos,"
    diag.append(ct.Diagnostico("aviso", "K9-ESCADA-ESPECIAL", f"{p.nome}: reação no {p.ponta}, pela análise {quem} em "
                               f"elementos finitos com os apoios indeslocáveis: {'; '.join(textos)}", p.escada_id))
    return saida


def _empuxo_das_escadas(projeto, edificio, snap: ct.AnalysisSnapshot, diag) -> list[ct.CargaNodal]:
    """K.9d4 (D-2801): o empuxo horizontal e o momento de eixo vertical das pontas das escadas em L, em U e helicoidais e, D-3006, dos
    dois lances com um patamar solto, como cargas nodais no pórtico: no mestre do diafragma da planta ou, sem ele, repartidos nos nós da
    cota ligados a ela por viga ou laje, como num corpo rígido. As forças das pontas de uma escada somam zero. A ponta na planta da fundação vai direto à fundação."""
    from estructo.analitico import escadas as ae
    if not _empuxo_no_portico(projeto, edificio):
        return []
    pontas = [p for p in ae.pontas(edificio) if p.especial]
    if not pontas:
        return []
    from estructo.analitico.cortina_portico import nos_ligados, repartir
    pavs = {p.id: p for p in edificio.pavimentos}
    mestres = {(d.planta_id, d.ocorrencia): d.mestre for d in snap.diafragmas}
    xyz = {n.id: (n.x, n.y, n.z) for n in snap.nos}
    somas: dict[tuple[str, int], dict] = {}
    saida = []
    for p in pontas:
        if p.grelha is None:
            continue                                          # sem grelha na cota, a grelha da planta já avisa
        acoes = _acoes_da_escada_na_ponta(projeto, edificio, p, somas)
        if not acoes:
            continue
        alvo, k, nivel = p.grelha
        if getattr(pavs[alvo], "tipo", "") == "Fundação":
            textos = [f"{c} {math.hypot(*f[:2]):.2f} kN".replace(".", ",") for c, (f, _m) in acoes.items()]
            diag.append(ct.Diagnostico("aviso", "K9-ESCADA-EMPUXO", f"{p.nome}: o {p.ponta} fica na planta da fundação; o empuxo "
                                       f"horizontal dele não entra no pórtico, leve-o à fundação: {'; '.join(textos)}", p.escada_id))
            continue
        x, y = (p.pontos[0][0] + p.pontos[1][0]) / 2, (p.pontos[0][1] + p.pontos[1][1]) / 2
        mestre = mestres.get((alvo, k)) if nivel == 0 else None
        nos = [mestre] if mestre is not None else nos_ligados(snap, pavs[alvo], k, nivel, p.z, (x, y))
        if not nos:
            diag.append(ct.Diagnostico("aviso", "K9-ESCADA-EMPUXO", f"{p.nome}: nenhum nó do pórtico ligado ao {p.ponta} na "
                                       f"cota {p.z:.3f} m; o empuxo horizontal da escada nele fica fora do pórtico", p.escada_id))
            continue
        for caso, ((fx, fy, _fz), (_mx, _my, mz)) in acoes.items():
            if mestre is not None or len(nos) == 1:
                xm, ym, _z = xyz[nos[0]]
                partes = {nos[0]: (fx, fy, mz + (x - xm) * fy - (y - ym) * fx)}
            else:
                partes = {n: (gx, gy, 0.0) for n, (gx, gy) in
                          repartir({n: xyz[n][:2] for n in nos}, x, y, fx, fy, mz).items()}
            origem = (ct.OrigemAnalitica(p.escada_id, p.revisao, "carga", None, p.ocorrencia, 1, "empuxo_escada"),)
            saida += [ct.CargaNodal(ct.id_curto("N", caso, no, p.escada_id, p.ponta, p.ocorrencia), caso, no,
                                    (ct.arred(gx), ct.arred(gy), 0.0), (0.0, 0.0, ct.arred(m)), origem)
                      for no, (gx, gy, m) in partes.items()]
    return saida


def _empuxo_no_portico(projeto, edificio) -> bool:
    from estructo import criterios as cr
    return cr.valor_efetivo("escadas_empuxo_no_portico", projeto.criterios, edificio.norma,
                            edificio=edificio.id).valor == "Sim"


def _casos_da_ponta(totais, p) -> list[str]:
    """Os casos do lance e, BOT.4 (D-1428), os dos patamares soltos que vão com ele a esta ponta."""
    casos = _casos_com_total(totais, p.escada_id)
    for laje_id, _f in p.patamares:
        casos += [c for c in _casos_com_total(totais, laje_id) if c not in casos]
    return casos


def _total_da_ponta(totais, p, caso) -> float:
    """kN do caso nesta ponta: a fração do lance (metade; BOT.4, D-1428: 1 na ponta de fora do lance que chega num
    patamar solto) e a parte de cada patamar solto que vai com ele."""
    return p.fator * totais.get((p.escada_id, caso), 0.0) + sum(f * totais.get((laje_id, caso), 0.0)
                                                                 for laje_id, f in p.patamares)


def carregar_portico(projeto, edificio, snap: ct.AnalysisSnapshot) -> ct.AnalysisSnapshot:
    """O pórtico do edifício com o peso dos pilares e as cargas das vigas de todas as ocorrências."""
    gama = som.peso_especifico(projeto, edificio)
    geo = _Geometria(snap)
    cargas, diag = [], []
    z = {n.id: n.z for n in snap.nos}
    vigas, lances = defaultdict(list), defaultdict(list)
    for b in snap.barras:
        if b.tipo == "portico" and b.origem and b.origem[0].papel == "barra":
            o = b.origem[0]
            if o.motivo == "trecho_viga":            # a viga é de uma planta só: ID e ocorrência bastam
                vigas[(o.elemento_id, o.ocorrencia)].append(b)
            elif o.motivo == "lance_pilar":          # o lance se acha pela cota do meio da barra (os nós entre lances
                lances[o.elemento_id].append((b, (z[b.no_i] + z[b.no_j]) / 2))   # são comuns às duas plantas)
    pp_secao = _pp_do_portico_pela_secao(projeto, edificio, snap)
    dos_pisos = pisos_metalicos.cargas(edificio)
    for c, peso, sobrecarga in pisos_metalicos.sem_apoio(edificio):
        diag.append(ct.Diagnostico("aviso", "K4-SEM-BARRA", f"{c.nome}: peças do piso sem viga embaixo; {peso:.2f} kN de permanente e {sobrecarga:.2f} kN de sobrecarga ficam fora do pórtico", c.id))
    na_fundacao, nas_fundacoes = _carga_sobre_a_fundacao_ligada(projeto, edificio), []              # D-4280
    memo = {} if edificio.conjuntos_metalicos else None
    for inst in edificio.instancias():
        pav = next(p for p in edificio.pavimentos if p.id == inst.pavimento_id)
        totais = _totais(som.somar(projeto, edificio, pav.id, inst.indice, memo))
        fundacoes = cnf.fundacoes_da_planta(edificio, pav, inst.cota) if na_fundacao else []
        for viga in sorted(pav.vigas, key=ordem_estavel):
            barras = vigas.get((viga.id, inst.indice), [])
            tot = totais
            if pp_secao is not None and (viga.id, "PP") in totais and barras:           # D-2330
                tot = {k: v for k, v in totais.items() if k != (viga.id, "PP")}
                cargas += pp_secao.viga(pav.id, viga, barras, inst.indice)
            eixo = _eixo_sem_carga_no_rigido(projeto, edificio, barras)
            cargas += _distribuir(geo, viga, inst.indice, _partes_por_intervalo(barras), tot, viga.nome, diag, eixo)
            cargas += pisos_metalicos.nas_barras(geo, viga, inst.indice, barras, dos_pisos, diag)          # AS.6 (D-3663)
            if fundacoes and barras:
                nas_fundacoes += _viga_sobre_a_fundacao(projeto, edificio, snap, geo, pav, inst, viga, barras, fundacoes, totais, eixo, pp_secao)
    dos_guarda_corpos = guarda_corpos.pesos(edificio)
    for pilar in sorted(edificio.pilares, key=ordem_estavel):
        da_escada = guarda_corpos.nos_lances(edificio, pilar, dos_guarda_corpos.get(pilar.id, 0.0))                    # AS.10
        prismas = sol.solidos_do_pilar(edificio, pilar)
        for prisma in prismas:
            # D-3898: a barra do último lance vai ao nível da planta, também quando o topo do pilar fica abaixo dele (`desnivel_topo`); com
            # o meio dela acima do topo, o lance ficava sem peso (OBRA-6, 04-ATICO: dez lances de 2,20 m rebaixados de 1,70 m, 40 kN)
            topo = prisma.z1 if prisma is not prismas[-1] else math.inf
            barras = [b for b, zm in lances[pilar.id] if prisma.z0 < zm < topo]
            if q := da_escada.get((prisma.pavimento_id, prisma.ocorrencia)):
                cargas += _distribuir(geo, pilar, prisma.ocorrencia, _partes_do_pilar(snap, barras), {(pilar.id, "Permanente"): q}, pilar.nome, diag)
            if pp_secao is not None and barras:                                         # D-2330
                cargas += pp_secao.pilar(pilar, barras, prisma.ocorrencia)
                continue
            totais = {(pilar.id, "PP"): math.prod(aco.peso_do_lance(prisma, gama))}
            cargas += _distribuir(geo, pilar, prisma.ocorrencia, _partes_do_pilar(snap, barras), totais, pilar.nome,
                                  diag)
    soltas = defaultdict(list)                                                                   # MET.20c2
    for b in snap.barras:
        if b.origem and b.origem[0].motivo == barras_soltas.MOTIVO:
            soltas[b.origem[0].elemento_id].append(b)
    if fora := guarda_corpos.soltos(edificio):
        diag.append(ct.Diagnostico("aviso", "K4-SEM-BARRA", f"{fora[0].nome}: {fora[0].funcao.lower()} sem apoio conhecido ({len(fora)} barras); o peso fica fora do pórtico. "
                                   "Some-o na carga permanente do apoio", fora[0].id))
    for macro, q in guarda_corpos.em_parede(edificio):                                           # AS.10 (D-3712)
        diag.append(ct.Diagnostico("aviso", "K4-SEM-BARRA", f"{macro.nome}: {macro.tipo.lower()} presa na parede; os {q:.2f} kN dela ficam fora do pórtico. "
                                   "Some-os na carga da parede", macro.id))
    for barra in sorted(edificio.barras_metalicas, key=ordem_estavel):
        if barra.funcao in FORA_DO_PORTICO:                                                         # AS.5 (D-3633): pesa no apoio
            continue
        totais = {(barra.id, caso): v for caso, v in barras_soltas.cargas(barra).items()}
        totais[(barra.id, "Permanente")] += dos_guarda_corpos.get(barra.id, 0.0)
        partes = _partes_por_intervalo(soltas[barra.id])
        if barra.transpasses:                                                                    # D-3320
            peso = {(barra.id, "PP"): totais.pop((barra.id, "PP"))}
            cargas += _distribuir(geo, barra, 1, barras_soltas.partes_do_peso(barra, soltas[barra.id]), peso, barra.nome, diag)
        elif perfil(barra.perfil).alturas:                                                       # AS.4b: o peso acompanha a altura
            area = {s.id: s.area for s in snap.secoes}
            pesos = {b.id: area[b.secao_id] for b in soltas[barra.id]}
            soma = sum(f * pesos[b] for b, f in partes)
            peso = {(barra.id, "PP"): totais.pop((barra.id, "PP"))}
            cargas += _distribuir(geo, barra, 1, [(b, f * pesos[b] / soma) for b, f in partes], peso, barra.nome, diag)
        cargas += _distribuir(geo, barra, 1, partes, totais, barra.nome, diag)
        cargas += pisos_metalicos.nas_barras(geo, barra, 1, soltas[barra.id], dos_pisos, diag)              # AS.6
    da_helicoidal = _helicoidais_no_portico(edificio, snap, geo, vigas, lances, soltas, diag)                                     # AS.10d (D-3719)
    superficie = _peso_dos_muros(edificio, snap, gama, diag) + _cargas_do_aterro(projeto, edificio, snap, diag)
    escada, momentos = _cargas_das_vigas_de_escada(edificio, snap, gama, diag)
    pontuais, nos_pes = _pontuais_no_pe_do_pilar(projeto, edificio, snap, geo, lances,
                                                 _pontuais_no_portico(edificio, snap, geo, vigas, lances, diag))    # D-461, D-3914
    momentos = list(momentos) + pontuais
    momentos += _coberturas_no_portico(edificio, snap, geo, vigas, lances, diag)                 # D-464
    momentos += _trechos_no_portico(edificio, snap, geo, vigas, lances, diag,
                                    som.area_entre_faces(projeto, edificio),
                                    _trecho_no_pilar_na_viga(projeto, edificio))                 # D-467, D-2426
    do_deck, falhas = csd.do_edificio(edificio, gama)                                            # AS.9f (D-3675)
    diag += [ct.Diagnostico("aviso", "K4-STEEL-DECK-SEM-APOIO", texto, macro) for macro, texto in falhas]
    diag += [ct.Diagnostico("aviso", "K4-CARGA-CONCENTRADA-FORA", texto, macro) for macro, texto in carga_concentrada_piso.quem_nao_recebe(projeto, edificio)]      # D-4123
    momentos += _steel_deck(edificio, geo, do_deck, {**vigas, **{(i, 1): bs for i, bs in soltas.items()}}, diag)
    da_calha, empuxos, falhas = cargas_da_calha.nas_barras(edificio)                                     # AS.9p (D-3900)
    diag += [ct.Diagnostico("aviso", "K4-CALHA-SEM-TERCA", texto, macro) for macro, texto in falhas]
    momentos += _calhas(edificio, geo, [*da_calha, *empuxos], soltas, diag)
    momentos += _reservatorios_no_portico(edificio, snap, geo, vigas, lances, diag)              # D-470
    momentos += _regioes_no_portico(edificio, snap, geo, vigas, lances, diag)                   # D-468, D-1453
    momentos += _piscinas_no_portico(projeto, edificio, snap, geo, vigas, lances, diag)          # D-834
    from estructo.analitico import cargas_nas_barras                                             # MET.35
    nas_pecas, pontuais = cargas_nas_barras.no_portico(edificio, snap, geo, diag)
    momentos += pontuais
    momentos += da_helicoidal
    impactos = cargas_de_impacto(edificio, snap)                                                 # D-465/D-471
    momentos += impactos
    from estructo.analitico.empuxo_carga import cargas_de_empuxo
    empuxos = cargas_de_empuxo(edificio, snap, diag)                                              # EMP.2 (D-2274)
    momentos += empuxos
    if adp.barras_rigidas(snap) or any(o.motivo == adp.MOTIVO_APOIO_DA_PECA for o in snap.offsets):      # PRE.6b (D-2838)
        por_id = {v.id: v for p in edificio.pavimentos for v in p.vigas}
        pecas = [(por_id[i], k, bs) for (i, k), bs in vigas.items() if i in por_id]
        momentos += adp.cargas_ate_o_eixo(snap, pecas, cargas)
        cargas, no_apoio = adp.peso_no_ponto_de_apoio(snap, pecas, cargas)                       # PRE.6j (D-2975)
        momentos += no_apoio
    cargas += escada
    if any(p.lajes or getattr(p, "escadas", None) for p in edificio.pavimentos):
        diag.append(ct.Diagnostico("aviso", "K4-LAJES-PORTICO", "as cargas das lajes e das escadas chegam ao pórtico "
                                   "pela transferência da grelha (ANA-02, S.3b); ainda não aplicadas neste pórtico (a "
                                   "escada em balanço entre pilares já entra como barra, S.8a)"))
    from estructo.analitico.cortina_portico import cargas_das_cortinas
    nodais = cargas_das_cortinas(projeto, edificio, snap, diag)                                  # P.6h7b, D-685
    nodais += _empuxo_das_escadas(projeto, edificio, snap, diag)                                 # K.9d4, D-2801
    nodais += barras_soltas.cargas_dos_nos(edificio, snap)                                       # MET.20g
    nodais += nos_pes                                                                            # D-3914
    nodais += nas_fundacoes                                                                      # D-4280
    carregado = _com_cargas(snap, [*cargas, *nas_pecas], diag, "ELU_vertical", concentradas=momentos, superficie=superficie,
                            usuario=_casos_do_usuario(projeto, edificio),
                            excepcionais=sorted({c.caso for c in impactos}), nodais=nodais,
                            empuxos=sorted({c.caso for c in empuxos}))
    return temperatura.no_portico(projeto, edificio, carregado)                              # TR.2 (D-2741)


# --- carga pontual da planta (D-461, D-462) ---------------------------------------------------------------------------
def _vetores(c, natureza):
    """(força global, momento global) da parcela: FZ positiva para baixo vira −z (D-462)."""
    fx, fy, fz, mx, my = (float(v) for v in c.parcela(natureza))
    return (fx, fy, -fz), (mx, my, 0.0)


def _caso_de(natureza):
    return som.CASO_DA_NATUREZA[natureza]


def _transporte(r, forca):
    """Momento r × F (r e F globais)."""
    return (r[1] * forca[2] - r[2] * forca[1], r[2] * forca[0] - r[0] * forca[2], r[0] * forca[1] - r[1] * forca[0])


def _soma3(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _contornos_dos_pilares(edificio, pav_id):
    """Seção (em planta) de cada pilar que passa pela planta ou chega a ela de baixo."""
    from estructo.geometria.solidos import caixa_do_pilar
    from estructo.modelo.elementos import lance_no_nivel
    saida = {}
    for pilar in edificio.pilares:
        lance = lance_no_nivel(edificio, pilar, pav_id)          # o que sobe ou, se morre aqui, o que chega
        if lance is None:
            continue
        try:
            saida[pilar.id] = [tuple(map(float, q)) for q in caixa_do_pilar(pilar, lance)]
        except (TypeError, ValueError, IndexError):
            continue
    return saida


def _secoes_dos_pilares(edificio, pav_id) -> dict:
    """{pilar: [seção do lance que sobe, seção do lance que chega]} (sem repetir), em planta, no nível da planta.
    VI.10b10 (D-1750): a carga do LDF do TQS no pilar («Cargas em pilares», `P947 20.00`) vem no nó do pilar NA
    planta, isto é, na seção do lance que CHEGA a ela (o TQS desenha na planta o lance de baixo). Com só a seção que sobe
    (`_contornos_dos_pilares`), o pilar que muda de seção com inserção pelo canto (OBRA-8, 04-TIPO_02: P947 25×50 chega,
    25×19 sobe) deixava o ponto fora dele; a carga de 20 tf ia à ponta de barra mais próxima com o transporte r × F
    (K4-PONTUAL-FORA) e punha 670 kN·m no canto de balanços V303/V330 a 3,4 m. O ponto é do pilar se cai em qualquer
    das duas seções."""
    from estructo.geometria.solidos import caixa_do_pilar
    from estructo.modelo.elementos import lance_no_nivel
    saida = {}
    for pilar in edificio.pilares:
        polis = []
        for preferir in ("sobe", "chega"):
            lance = lance_no_nivel(edificio, pilar, pav_id, preferir)
            if lance is None:
                continue
            try:
                poli = [tuple(map(float, q)) for q in caixa_do_pilar(pilar, lance)]
            except (TypeError, ValueError, IndexError):
                continue
            if len(poli) >= 3 and poli not in polis:
                polis.append(poli)
        if polis:
            saida[pilar.id] = polis
    return saida


def _geometria_da_planta(edificio, pav, ocorrencia) -> dict:
    """Pilares (seção), vigas (eixo, largura) e lajes (contorno) da planta na ocorrência, lidos uma vez."""
    vigas = []
    for viga in pav.vigas:
        r = pt.ler(viga, pav.id, ocorrencia)
        vigas.append((viga.id, [tuple(map(float, q)) for q in r.pontos], float(r.b)))
    lajes = []
    for laje in pav.lajes:
        r = pt.ler(laje, pav.id, ocorrencia)
        if len(r.contorno) >= 3:
            lajes.append((laje.id, [tuple(map(float, q)) for q in r.contorno]))
    # VI.10b10 (D-1750): as duas seções do pilar no nível (a que sobe primeiro, como antes)
    pilares = [(k, v) for k, polis in sorted(_secoes_dos_pilares(edificio, pav.id).items()) for v in polis]
    return {"pilares": pilares, "vigas": vigas, "lajes": lajes, "nascem": _nascem_em_viga(edificio, pav, ocorrencia, pilares, vigas),
            "sobre": _nascem_em_pilar(edificio, pav, ocorrencia, pilares)}


def _nascem_em_viga(edificio, pav, ocorrencia, secoes, vigas) -> dict[str, str | None]:
    """D-3851: {pilar: viga} dos pilares nascidos em viga, sem lance chegando a esta ocorrência da planta e com um lance
    saindo dela, com a viga que cruza a seção (a de eixo mais perto do centro); None sem viga na seção. D-3992: também o que
    nasce ao lado do pilar de baixo, em cima da viga de transição que o recebe (D-3150)."""
    from estructo.analitico.pilares_nascendo import ao_lado_do_de_baixo
    from estructo.modelo.elementos import lances_no_nivel
    saida = {}
    contorno = dict(reversed(secoes))
    for p in edificio.pilares:
        if p.id in contorno and p.nasce_pavimento_id == pav.id and not getattr(p, "apoio_na_planta", False) and (
                p.nasce_em == "Viga" or ao_lado_do_de_baixo(edificio, p)):
            chega, sobe = lances_no_nivel(edificio, p, pav.id, ocorrencia)
            if chega is None and sobe is not None:
                poli = list(contorno[p.id])
                c = pg.centroide(poli)
                sob = [(pg.distancia_ponto_segmento(c, a, q), vid) for vid, pts, b in vigas for a, q in zip(pts, pts[1:])
                       if _distancia_da_secao(poli, a, q) <= b / 2 + pg.TOL]
                saida[p.id] = min(sob)[1] if sob else None
    return saida


def _nascem_em_pilar(edificio, pav, ocorrencia, pilares) -> dict:
    """D-3992: {pilar que nasce nesta planta sobre outro: o pilar de baixo que o recebe}, só quando nenhum lance dele chega. O de
    baixo é o de maior área comum com a seção dele, como no elo do pórtico (D-1420), também com os centros fora."""
    from estructo.modelo.elementos import APOIOS_PILAR, lances_no_nivel
    contorno, saida = dict(reversed(pilares)), {}
    nascem = [p for p in edificio.pilares if p.id in contorno and p.nasce_em == APOIOS_PILAR[3] and p.nasce_pavimento_id == pav.id
              and lances_no_nivel(edificio, p, pav.id, ocorrencia)[0] is None]
    chegam = [q for q in edificio.pilares if q.id in contorno and lances_no_nivel(edificio, q, pav.id, ocorrencia)[0] is not None
              ] if nascem else []
    for p in nascem:
        baixo = [(pg.area_comum(contorno[p.id], contorno[q.id]), q.nome, q.id) for q in chegam]
        baixo = [q for q in baixo if q[0] > pg.TOL ** 2]
        if baixo:
            saida[p.id] = max(baixo)[2]
    return saida


def _distancia_da_secao(poli, a, q) -> float:
    """Da seção (polígono) ao segmento a-q, em planta; 0 quando se tocam."""
    lados = list(zip(poli, (*poli[1:], poli[0])))
    if any(pg.segmentos_se_tocam(a, q, u, v) for u, v in lados) or pg.ponto_no_poligono(a, poli) != pg.FORA:
        return 0.0
    return min(*(pg.distancia_ponto_segmento(u, a, q) for u in poli),
               *(pg.distancia_ponto_segmento(e, u, v) for e in (a, q) for u, v in lados))


def _quem_recebe(edificio, pav, ponto, ocorrencia, geometria=None):
    """D-461: ("Pilar", id) se o ponto cai na seção de um pilar; ("Viga", id) se a menos de meia largura do eixo de uma
    viga; ("Laje", id) se dentro de uma laje; (None, "") fora de tudo.

    D-3851 (OBRA-9, tirante que nasce em viga com 37,9 kN em cima; FOR0001.POR do TQS V25): no pé do pilar que nasce em
    viga nenhum lance chega para levar a carga, e quem a recebe é a viga: a que passa sob o ponto ou, com o ponto fora dela,
    a que cruza a seção do pilar. Sem viga na seção, segue a D-1454. D-3992: no pé do pilar que nasce sobre outro, quem recebe
    é o de baixo; antes valia o primeiro da lista, e com o de cima a carga sumia do pórtico."""
    g = geometria or _geometria_da_planta(edificio, pav, ocorrencia)
    no_pe = None
    for pid, poli in g["pilares"]:
        if pg.ponto_no_poligono(ponto, poli) != pg.FORA:
            if pid not in g["nascem"]:
                return "Pilar", g["sobre"].get(pid, pid)
            no_pe = no_pe or pid
    melhor = None
    for vid, pts, b in g["vigas"]:
        for a, c in zip(pts, pts[1:]):
            d = pg.distancia_ponto_segmento(ponto, a, c)
            if d <= b / 2 + pg.TOL and (melhor is None or d < melhor[0]):
                melhor = (d, vid)
    if melhor is not None:
        return "Viga", melhor[1]
    if no_pe is not None:
        viga = g["nascem"][no_pe]
        return ("Viga", viga) if viga else ("Pilar", no_pe)
    for lid, contorno in g["lajes"]:
        if pg.ponto_no_poligono(ponto, contorno) != pg.FORA:
            return "Laje", lid
    return None, ""


def _projecao(geo, barra_id, ponto):
    """(posição ao longo do trecho deformável, ponto projetado 3D, distância em planta) do ponto na barra."""
    a, c, comp = geo.trecho(barra_id)
    if comp <= 0.0:
        return 0.0, a, math.dist(a[:2], ponto)
    u = ((c[0] - a[0]) / comp, (c[1] - a[1]) / comp, (c[2] - a[2]) / comp)
    t = min(max((ponto[0] - a[0]) * u[0] + (ponto[1] - a[1]) * u[1], 0.0), comp)
    q = (a[0] + t * u[0], a[1] + t * u[1], a[2] + t * u[2])
    return t, q, math.dist(q[:2], ponto)


def _vigas_sob_o_ponto(geo, vigas: dict, q, no_nucleo=None) -> list:
    """[(distância, barra, posição, ponto projetado)] das `vigas` {barra: meia largura} a até a meia largura do ponto.
    `no_nucleo`: `geo.vigas_no_nucleo(vigas)`, pedido uma vez para todos os pontos."""
    if no_nucleo is not None and (r := no_nucleo.projecoes(q)) is not None:
        ids = list(vigas) if r else ()
        return [(d, ids[i], t, p3) for i, t, p3, d in r]
    return [(d, bid, t, p3) for bid in vigas
            for t, p3, d in (_projecao(geo, bid, q),) if d <= vigas[bid] + pg.TOL]


def _pontas(geo, barras):
    """{(x, y) arredondado: (barra, posição, ponto 3D)} das pontas dos trechos deformáveis (a primeira barra que chega)."""
    saida = {}
    for b in sorted(barras, key=lambda x: geo.ordem(x.id)):          # VI.10b5: a primeira pela geometria
        a, c, comp = geo.trecho(b.id)
        for pos, p in ((0.0, a), (comp, c)):
            saida.setdefault((round(p[0], 6), round(p[1], 6)), (b.id, pos, p))
    return saida


def _nos_com_destino(snap, vigas: bool = True) -> set:
    """D-1675: nós da grelha que a transferência leva a um pilar ou viga (`transferencia._transferir_grelha`,
    `destino`): o nó de apoio e os ligados a ele por elo rígido, e os nós de barra de viga (`vigas`)."""
    from estructo.analitico.transferencia import _Corpos
    corpos = _Corpos(snap)
    saida = {m for v in snap.vinculos for m in corpos.do_no(v.no)}
    if vigas:
        saida |= {n for b in snap.barras if b.tipo == "grelha_viga" for n in (b.no_i, b.no_j)}
    return saida


def _no_da_ponta(geo, ponta):
    """Nó da grelha da ponta (barra, posição, ponto) de `_pontas`."""
    b = geo.barras[ponta[0]]
    return b.no_i if ponta[1] <= geo.trecho(ponta[0])[2] / 2 else b.no_j


def _triangulo(pontas, ponto, vizinhos=10):
    """Menor triângulo de pontas que contém o ponto, entre as `vizinhos` mais próximas: [(chave, peso)] com os pesos
    baricêntricos (≥ 0, soma 1); None se nenhum contém."""
    perto = sorted(pontas, key=lambda k: (math.dist(k, ponto), k))[:vizinhos]
    melhor = None
    for i in range(len(perto)):
        for j in range(i + 1, len(perto)):
            for k in range(j + 1, len(perto)):
                (x1, y1), (x2, y2), (x3, y3) = perto[i], perto[j], perto[k]
                det = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
                area = abs(det) / 2
                if area <= 1e-9:
                    continue
                l1 = ((y2 - y3) * (ponto[0] - x3) + (x3 - x2) * (ponto[1] - y3)) / det
                l2 = ((y3 - y1) * (ponto[0] - x3) + (x1 - x3) * (ponto[1] - y3)) / det
                l3 = 1.0 - l1 - l2
                if min(l1, l2, l3) < -1e-9:
                    continue
                if melhor is None or area < melhor[0] - 1e-12:
                    melhor = (area, [(perto[i], l1), (perto[j], l2), (perto[k], l3)])
    return None if melhor is None else [(c, max(w, 0.0)) for c, w in melhor[1]]


# D-1675: papel da carga pontual da grelha que o pórtico já recebe direto no pilar (a transferência não a leva de novo)
PAPEL_NO_PILAR = "carga_no_pilar"
# Papel da parcela de carga pontual da LAJE que a grelha pôs na ponta de uma barra de viga (o triângulo de pontas pega as
# vigas em volta): ela não passa por barra de laje, e a transferência a leva direto à viga do pórtico
PAPEL_DA_LAJE = "carga_da_laje"


def _concentrada(c, natureza, barra_id, posicao, forca, momento, ocorrencia, sufixo="", arredondar=True,
                edificio=None, papel="carga"):
    """`arredondar=False` (D-468): forças e momentos sem o arredondamento do contrato, para quem ainda vai somar
    muitas parcelas no mesmo ponto (`_juntar_cobertura` arredonda depois da soma, uma vez só). Com o `edificio`, a
    parcela vai ao caso do usuário dela (D-469)."""
    from estructo.modelo.casos_carga import nome_do_caso
    origem = (ct.OrigemAnalitica(c.id, c.revisao, papel, None, ocorrencia, 1, "carga_pontual"),)
    caso = _caso_de(natureza)
    if edificio is not None and getattr(c, "caso", None) is not None:
        caso = nome_do_caso(edificio, c.caso(natureza), caso)
    ar = ct.arred if arredondar else float
    return ct.CargaConcentrada(ct.id_curto("CP", caso, barra_id, c.id, ocorrencia, sufixo), caso, barra_id,
                               ct.arred(posicao), tuple(ar(v) for v in forca), tuple(ar(v) for v in momento), origem)


def _pontuais_na_grelha(edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, diag, lista=None,
                        arredondar=True, da_viga: bool = False) -> list:
    """D-461: FZ, MX e MY das cargas pontuais da planta nas barras da grelha (ver o cabeçalho). `lista` troca as cargas
    da planta por outras (as parcelas da cobertura, D-464); `arredondar=False` deixa o arredondamento para a soma."""
    from estructo.modelo.elementos import NATUREZAS_CARGA
    saida = []
    barras = [b for b in snap.barras if b.tipo in ("grelha_laje", "grelha_viga")]
    lista = getattr(pav, "cargas_pontuais", None) if lista is None else lista
    if not lista:
        return saida
    pontas = _pontas(geo, barras)
    apoios = _nos_com_destino(snap)                                                                   # D-1675
    dos_pilares = _nos_com_destino(snap, vigas=False)
    eixos_das_pecas = [(n.x, n.y) for bs in adp.barras_rigidas(snap).values() for b in bs
                       for n in (snap.no(b.no_i), snap.no(b.no_j)) if n.id in dos_pilares]            # PRE.6b
    pilares = _secoes_dos_pilares(edificio, pav.id)                 # VI.10b10 (D-1750): as duas seções
    geometria = _geometria_da_planta(edificio, pav, ocorrencia)
    no_nucleo = geo.vigas_no_nucleo(vigas_da_grelha)
    for c in sorted(lista, key=ordem_estavel):
        q = tuple(map(float, c.ponto))
        tipo, dono = _quem_recebe(edificio, pav, q, ocorrencia, geometria)
        if any(c.parcela(n)[0] or c.parcela(n)[1] for n in NATUREZAS_CARGA):
            diag.append(ct.Diagnostico("aviso", "K4-PONTUAL-HORIZONTAL", f"{c.nome}: FX e FY não entram na grelha "
                                       "(só no pórtico, quando a carga cai em viga ou pilar; D-461)", c.id))
        if not barras:
            diag.append(ct.Diagnostico("aviso", "K4-SEM-BARRA", f"{c.nome}: sem barra no modelo; a carga pontual fica "
                                       "fora do balanço", c.id))
            continue
        alvos = None                     # [(barra, posição, ponto 3D, peso)]
        papel = "carga"
        if tipo == "Pilar" and da_viga:                                                             # D-2426
            na_viga = _na_propria_viga(geo, [b.id for b in barras if b.tipo == "grelha_viga"
                                             and b.origem and b.origem[0].elemento_id == c.id], q)
            if na_viga is not None:
                tipo, dono = "Viga", c.id
                alvos = [(*na_viga, 1.0)]
        if alvos is not None:
            pass
        elif tipo == "Pilar":
            dentro = [v for k, v in pontas.items()
                      if any(pg.ponto_no_poligono(k, poli) != pg.FORA for poli in pilares[dono])]
            so_a_peca = False
            if any(pg.ponto_no_poligono(k, poli) != pg.FORA for k in eixos_das_pecas for poli in pilares[dono]):
                # PRE.6b: a ponta da peça que assenta no consolo está dentro da seção, mas não é do pilar: a carga dele não vai a ela
                so_a_peca, dentro = bool(dentro), [v for v in dentro if _no_da_ponta(geo, v) in dos_pilares]
            if dentro:
                # D-1675 (OBRA-4, 06-TIPO): o pórtico já põe esta carga no lance que chega à planta (D-461); na ponta
                # de uma barra de LAJE ela subia também pela transferência (as forças nas pontas das barras de laje) e
                # entrava duas vezes. Fica na grelha (balanço, apoio) na ponta que é o nó de apoio do pilar, marcada
                # para a transferência descontar; sem ponta no apoio, segue como antes (vai pela laje até o apoio)
                from estructo.modelo.elementos import lances_no_nivel
                pilar = next((p for p in edificio.pilares if p.id == dono), None)
                if pilar is not None and lances_no_nivel(edificio, pilar, pav.id, ocorrencia)[0] is not None:
                    no_apoio = [v for v in dentro if _no_da_ponta(geo, v) in apoios]
                    if no_apoio:
                        dentro, papel = no_apoio, PAPEL_NO_PILAR
                b, pos, p3 = min(dentro, key=lambda v: (math.dist(v[2][:2], q), geo.ordem(v[0])))
                alvos = [(b, pos, p3, 1.0)]
            else:
                # TR.4b (D-1437): nenhuma ponta de barra da grelha dentro da seção do pilar (nenhuma viga nem laje chega
                # a ele nesta planta; é o K3-PILAR-SEM-BARRA quando o pilar também não tem vínculo): a carga vai direto
                # ao pilar, sem passar pela grelha. O .GRE do TQS (OBRA-2, Cobertura) põe nó isolado com o apoio do
                # pilar (P20, P21, P43, P44): a reação é a própria carga e nada mais da grelha se mexe. Levá-la à
                # ponta de barra mais próxima com o transporte r × F punha 85 kN·m na ponta do beiral (P20, 2,9 m)
                # D-1454 (lista do revisor da TR.4b): o pórtico põe a carga no lance que CHEGA à planta (D-461); o
                # pilar que nasce nela não tem esse lance e a carga não entra em modelo nenhum: o aviso diz isso
                from estructo.modelo.elementos import lances_no_nivel
                pilar = next((p for p in edificio.pilares if p.id == dono), None)
                chega = pilar is not None and lances_no_nivel(edificio, pilar, pav.id, ocorrencia)[0] is not None
                destino = ("vai direto ao pilar (pórtico), fora da grelha (D-1437)" if chega else
                           "o pilar nasce nesta planta (nenhum lance chega de baixo): a carga fica fora da grelha e "
                           "do pórtico (D-1454)")
                diag.append(ct.Diagnostico("aviso", "K4-PONTUAL-PILAR-SEM-BARRA", f"{c.nome}: cai no pilar, que "
                                           + ("só recebe viga pré-moldada" if so_a_peca else "não tem viga nem laje nesta planta") + f"; {destino}", c.id))
                continue
        elif tipo == "Viga":
            perto = _vigas_sob_o_ponto(geo, vigas_da_grelha, q, no_nucleo)
            if not perto and dono and dono in geometria["nascem"].values():        # D-3851: na seção do pilar, ao lado da viga dele
                perto = [(d, b.id, t, p3) for b in barras if b.tipo == "grelha_viga" and b.origem
                         and b.origem[0].elemento_id == dono for t, p3, d in (_projecao(geo, b.id, q),)]
            if perto:
                _d, bid, t, p3 = min(perto, key=lambda x: (x[0], geo.ordem(x[1])))
                alvos = [(bid, t, p3, 1.0)]
        if alvos is None:
            tri = _triangulo(list(pontas), q)
            if tri is not None:
                alvos = [(*pontas[k], w) for k, w in tri if w > 0.0]
            else:
                b, pos, p3 = min(pontas.values(), key=lambda v: (math.dist(v[2][:2], q), geo.ordem(v[0])))
                alvos = [(b, pos, p3, 1.0)]
                diag.append(ct.Diagnostico("aviso", "K4-PONTUAL-FORA", f"{c.nome}: o ponto fica fora da malha da "
                                           "grelha; a carga vai à ponta de barra mais próxima com o momento do "
                                           "transporte (D-461)", c.id))
        if tipo is None:
            diag.append(ct.Diagnostico("aviso", "K4-PONTUAL-SEM-APOIO", f"{c.nome}: o ponto não cai sobre pilar, viga "
                                       "nem laje desta planta (D-461)", c.id))
        principal = max(range(len(alvos)), key=lambda i: alvos[i][3])
        # a que cai em viga ou pilar o pórtico já recebe direto (D-461); a da laje (ou de fora) só chega pela transferência
        da_laje = tipo not in ("Pilar", "Viga")
        for natureza in NATUREZAS_CARGA:
            forca, momento = _vetores(c, natureza)
            forca = (0.0, 0.0, forca[2])                     # na grelha só a vertical
            if forca[2] == 0.0 and momento == (0.0, 0.0, 0.0):
                continue
            for i, (bid, pos, p3, w) in enumerate(alvos):
                f = (0.0, 0.0, forca[2] * w)
                r = (q[0] - p3[0], q[1] - p3[1], 0.0)
                m = _transporte(r, f) if len(alvos) == 1 else (0.0, 0.0, 0.0)
                if i == principal:
                    m = _soma3(m, momento)
                saida.append(_concentrada(c, natureza, bid, pos, f, (m[0], m[1], 0.0), ocorrencia, i, arredondar,
                                          edificio, PAPEL_DA_LAJE if da_laje and bid in vigas_da_grelha else papel))
    return saida


def _pontuais_no_portico(edificio, snap, geo, vigas, lances, diag, lista_de=None, da_viga: bool = False) -> list:
    """D-461: no pórtico, a carga pontual que cai em viga vai à barra da viga (posição projetada, com o momento da
    excentricidade) e a que cai em pilar vai à ponta de cima do lance que chega à planta (com o momento do transporte
    do ponto ao eixo); as cinco componentes. A que cai em laje chega pela transferência da grelha (só a vertical)."""
    from estructo.modelo.elementos import NATUREZAS_CARGA
    saida = []
    for inst in edificio.instancias():
        pav = next(p for p in edificio.pavimentos if p.id == inst.pavimento_id)
        lista = getattr(pav, "cargas_pontuais", ()) if lista_de is None else lista_de(pav, inst.indice)
        if not lista:
            continue
        geometria = _geometria_da_planta(edificio, pav, inst.indice)
        for c in sorted(lista, key=ordem_estavel):
            q = tuple(map(float, c.ponto))
            tipo, dono = _quem_recebe(edificio, pav, q, inst.indice, geometria)
            alvo = None
            if tipo == "Pilar" and da_viga:                                                         # D-2426
                alvo = _na_propria_viga(geo, [b.id for b in vigas.get((c.id, inst.indice), [])], q)
            if alvo is not None:
                pass
            elif tipo == "Viga":
                barras = vigas.get((dono, inst.indice), [])
                if barras:
                    t, p3, _d, bid = min((_projecao(geo, b.id, q) + (b.id,) for b in barras),
                                         key=lambda x: (x[2], geo.ordem(x[3])))
                    alvo = (bid, t, p3)
            elif tipo == "Pilar":
                candidatas = [(b, zm) for b, zm in lances.get(dono, []) if zm < inst.cota]
                if candidatas:
                    b, _zm = min(candidatas, key=lambda x: (-x[1], geo.ordem(x[0].id)))
                    a, cc, comp = geo.trecho(b.id)
                    pos, p3 = (comp, cc) if cc[2] >= a[2] else (0.0, a)
                    alvo = (b.id, pos, p3)
            elif tipo == "Laje" and any(c.parcela(n)[0] or c.parcela(n)[1] or c.parcela(n)[3] or c.parcela(n)[4]
                                        for n in NATUREZAS_CARGA):
                diag.append(ct.Diagnostico("aviso", "K4-PONTUAL-LAJE-PORTICO", f"{c.nome}: na laje, só a vertical chega "
                                           "ao pórtico (pela transferência da grelha); FX, FY, MX e MY ficam fora do "
                                           "pórtico (D-461)", c.id))
            if alvo is None:
                continue
            bid, pos, p3 = alvo
            for natureza in NATUREZAS_CARGA:
                forca, momento = _vetores(c, natureza)
                if forca == (0.0, 0.0, 0.0) and momento == (0.0, 0.0, 0.0):
                    continue
                r = (q[0] - p3[0], q[1] - p3[1], 0.0)
                m = _soma3(_transporte(r, forca), momento)
                saida.append(_concentrada(c, natureza, bid, pos, forca, m, inst.indice, edificio=edificio))
    return saida


def _pontuais_no_pe_do_pilar(projeto, edificio, snap, geo, lances, pontuais) -> tuple[list, list]:
    """D-3914 (OBRA-9, FOR0001.POR/.RSX do TQS V25, tirante que nasce numa viga contínua com 37,9 kN no pé): (cargas nas barras,
    cargas nos nós). A pontual que cai na ponta da barra da viga, no nó do pé de um pilar que nasce nela, é força NO NÓ: na barra
    ela virava degrau do cortante dentro do vão, na ponta (44 × 6 kN), e a reação do pilar no diagrama da viga saía com ela."""
    from estructo import criterios as cr
    if not pontuais or cr.valor_efetivo("cargas_pontual_no_no_do_pe", projeto.criterios, edificio.norma, edificio=edificio.id).valor < 0.5:
        return pontuais, []
    pes = set()
    for p in edificio.pilares:
        barras = lances.get(p.id, ())
        if getattr(p, "nasce_em", "") == "Viga" and barras:
            b = min(barras, key=lambda x: x[1])[0]
            pes.add(min((b.no_i, b.no_j), key=lambda n: snap.no(n).z))
    barra = {b.id: b for b in snap.barras if b.no_i in pes or b.no_j in pes}
    ficam, nodais = [], []
    for c in pontuais:
        b = barra.get(c.barra_id)
        no = None
        if b is not None and b.origem[0].motivo == "trecho_viga":
            ponta = b.no_i if c.posicao <= pg.TOL else b.no_j if c.posicao >= geo.trecho(b.id)[2] - pg.TOL else None
            mola, off = (b.mola_i, b.offset_i) if ponta == b.no_i else (b.mola_j, b.offset_j)
            no = ponta if ponta in pes and mola is None and off is None else None
        if no is None:
            ficam.append(c)
        else:
            nodais.append(ct.CargaNodal(ct.id_curto("CP", c.caso, no, c.id), c.caso, no, c.forca, c.momento, c.origem))
    return ficam, nodais


# --- carga de cobertura (D-464) -----------------------------------------------------------------------------------------
# O retângulo da cobertura se divide em células iguais (passo ≥ PASSO_COBERTURA, no máximo CELULAS_COBERTURA células);
# cada célula vira uma força vertical = peso (kN/m², projeção horizontal) × área da célula, no centro dela:
# - centro sobre pilar, viga ou laje: a força segue a regra da carga pontual (D-461). Sobre laje, a cobertura se apoia
#   em pontaletes (decisão do Eng. Rodrigo, 22/11/2026): a carga fica distribuída na laje, com resultante e momentos
#   preservados;
# - centro fora deles: a força vai ao apoio mais próximo (viga, no ponto projetado no eixo, ou pilar, no centro da
#   seção), pela distância à face: é a divisão em áreas de influência por bissetrizes entre os apoios, que num painel
#   retangular apoiado nas quatro bordas iguais dá as charneiras a 45° (NBR 6118:2023, 14.7.6.1, quinhões de carga;
#   decisão do Eng. Rodrigo, 22/11/2026: «mesmo que não tenha laje, a carga vai para pilares ou vigas por área de
#   influência»). Célula equidistante de dois apoios se divide igualmente entre eles. Aqui a resultante se preserva e
#   o momento NÃO (a carga anda até o apoio pela estrutura do telhado, que não leva momento ao concreto).
PASSO_COBERTURA = 0.10          # m
CELULAS_COBERTURA = 1600


def _celulas_da_cobertura(pontos):
    """[(centro, área)] das nu × nv células do retângulo (a → b → c → d)."""
    a, b, _c, d = [tuple(map(float, p)) for p in pontos]
    u, v = (b[0] - a[0], b[1] - a[1]), (d[0] - a[0], d[1] - a[1])
    area = abs(u[0] * v[1] - u[1] * v[0])
    if area <= 1e-12:
        return []
    passo = max(PASSO_COBERTURA, math.sqrt(area / CELULAS_COBERTURA))
    nu = max(1, math.ceil(math.hypot(*u) / passo - 1e-9))
    nv = max(1, math.ceil(math.hypot(*v) / passo - 1e-9))
    da = area / (nu * nv)
    return [((a[0] + (i + 0.5) / nu * u[0] + (j + 0.5) / nv * v[0], a[1] + (i + 0.5) / nu * u[1] + (j + 0.5) / nv * v[1]),
             da) for i in range(nu) for j in range(nv)]


def _apoios_mais_proximos(ponto, geometria):
    """Os pontos de aplicação nos apoios mais próximos (empatados), pela distância à face: viga → ponto projetado no
    eixo; pilar → centro da seção."""
    cands = []
    for vid, pts, b in geometria["vigas"]:
        for a, c in zip(pts, pts[1:]):
            dx, dy = c[0] - a[0], c[1] - a[1]
            l2 = dx * dx + dy * dy
            t = 0.0 if l2 == 0.0 else min(max(((ponto[0] - a[0]) * dx + (ponto[1] - a[1]) * dy) / l2, 0.0), 1.0)
            q = (a[0] + t * dx, a[1] + t * dy)
            cands.append((max(math.dist(q, ponto) - b / 2, 0.0), vid, q))
    for pid, poli in geometria["pilares"]:
        dentro = pg.ponto_no_poligono(ponto, poli) != pg.FORA
        d = 0.0 if dentro else min(pg.distancia_ponto_segmento(ponto, poli[i], poli[(i + 1) % len(poli)])
                                    for i in range(len(poli)))
        centro = (sum(x for x, _ in poli) / len(poli), sum(y for _, y in poli) / len(poli))
        cands.append((d, pid, centro))
    if not cands:
        return []
    menor = min(c[0] for c in cands)
    vistos, saida = set(), []
    for d, eid, q in sorted(cands, key=lambda c: (c[0], c[1])):
        if d <= menor + 1e-9 and eid not in vistos:
            vistos.add(eid)
            saida.append(q)
    return saida


def _parcelas_da_cobertura(edificio, pav, ocorrencia, diag) -> list:
    """As células das coberturas da planta como cargas pontuais (FZ = peso × área), já nos apoios (ver acima)."""
    from estructo.modelo.elementos import CargaPontual
    saida = []
    coberturas = sorted(getattr(pav, "cargas_cobertura", ()) or (), key=ordem_estavel)
    if not coberturas:
        return saida
    geometria = _geometria_da_planta(edificio, pav, ocorrencia)
    for cob in coberturas:
        g, q = float(cob.permanente), float(cob.variavel)
        if (g == 0.0 and q == 0.0) or len(cob.pontos) != 4:
            continue
        juntas: dict = {}
        sem_apoio = False
        for centro, da in _celulas_da_cobertura(cob.pontos):
            tipo, _dono = _quem_recebe(edificio, pav, centro, ocorrencia, geometria)
            alvos = [centro] if tipo is not None else _apoios_mais_proximos(centro, geometria)
            if not alvos:
                sem_apoio = True
                continue
            for p in alvos:
                k = (round(p[0], 9), round(p[1], 9))
                juntas[k] = juntas.get(k, 0.0) + da / len(alvos)
        if sem_apoio:
            diag.append(ct.Diagnostico("aviso", "K4-COBERTURA-SEM-APOIO", f"{cob.nome}: não há laje, viga nem pilar "
                                       "nesta planta para receber a cobertura; a carga fica fora (D-464)", cob.id))
        for (x, y), area in juntas.items():
            saida.append(CargaPontual(cob.nome, cob.id, [(x, y)], [0.0, 0.0, g * area, 0.0, 0.0],
                                      [0.0, 0.0, q * area, 0.0, 0.0], cob.caso_permanente, cob.caso_variavel,
                                      revisao=cob.revisao))
    return saida


def _juntar_cobertura(cargas, motivo: str = "carga_cobertura", prefixo: str = "CB") -> list:
    """Soma as forças da cobertura que caem no mesmo ponto da mesma barra e no mesmo caso (menos cargas no modelo)."""
    soma: dict = {}
    for c in cargas:
        # D-1675: a parcela que cai em pilar (papel PAPEL_NO_PILAR) não se soma com a que vem da laje no mesmo ponto; nem
        # a da laje na ponta da barra de viga (PAPEL_DA_LAJE) com a que cai na própria viga
        k = (c.origem[0].elemento_id, c.origem[0].ocorrencia, c.caso, c.barra_id, c.posicao, c.origem[0].papel)
        f, m, o = soma.get(k, ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0), c.origem[0]))
        soma[k] = (_soma3(f, c.forca), _soma3(m, c.momento), o)
    saida = []
    for (eid, oc, caso, bid, pos, papel), (f, m, o) in sorted(soma.items()):
        origem = (replace(o, motivo=motivo),)
        extra = () if papel == "carga" else (papel,)        # os ids de antes ficam iguais
        saida.append(ct.CargaConcentrada(ct.id_curto(prefixo, caso, bid, eid, oc, str(pos), *extra), caso, bid, pos,
                                         tuple(ct.arred(v) for v in f), tuple(ct.arred(v) for v in m), origem))
    return saida


def _coberturas_na_grelha(edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, diag) -> list:
    parcelas = _parcelas_da_cobertura(edificio, pav, ocorrencia, diag)
    if not parcelas:
        return []
    avisos: list = []                  # os avisos por célula da regra da pontual não interessam aqui
    cargas = _pontuais_na_grelha(edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, avisos, parcelas)
    diag += [d for d in avisos if d.codigo == "K4-SEM-BARRA"][:1]
    return _juntar_cobertura(cargas)


def _coberturas_no_portico(edificio, snap, geo, vigas, lances, diag) -> list:
    """No pórtico, as células que caem em viga ou pilar (as de fora de laje, levadas ao apoio); as da laje chegam pela
    transferência da grelha, como a carga pontual (D-461)."""
    avisos: list = []
    cargas = _pontuais_no_portico(edificio, snap, geo, vigas, lances, avisos,
                                  lambda pav, k: _parcelas_da_cobertura(edificio, pav, k, avisos))
    return _juntar_cobertura(cargas) if cargas else []


def _carga_sobre_a_fundacao_ligada(projeto, edificio) -> bool:
    from estructo import criterios as cr
    return bool(cr.valor_efetivo("cargas_viga_sobre_a_fundacao", projeto.criterios, edificio.norma, edificio=edificio.id).valor)


def _viga_sobre_a_fundacao(projeto, edificio, snap, geo, pav, inst, viga, barras, fundacoes, totais, eixo, pp_secao) -> list:
    """D-4280: as cargas nos nós do trecho da viga sobre a sapata ou o bloco (`cargas_na_fundacao`), com a densidade do trecho deformável.
    `eixo` None: o total da viga já está todo nas barras (D-2238 desligada), e só falta o peso próprio pela seção."""
    from estructo.modelo import desnivel_do_nivel
    r = pt.ler(viga, pav.id, inst.indice)
    if len(r.pontos) < 2 or r.h <= 0:
        return []
    densidades = {c: totais[(viga.id, c)] / eixo for c in _casos_com_total(totais, viga.id) if c != "PP" and totais.get((viga.id, c))} if eixo else {}
    peso = None
    if pp_secao is not None and (viga.id, "PP") in totais:
        partes = [(largura * altura, geo.trecho(b.id)[2]) for b, largura, altura in pp_secao.area_que_pesa(pav.id, viga, barras, inst.indice)]
        soma = sum(c for _a, c in partes)
        peso = pp_secao.gama * sum(a * c for a, c in partes) / soma if soma > 0 else None
    recuo = next((float(p.valor) for p in snap.parametros if p.chave == "portico_trecho_rigido_fracao_h"), 0.3) * r.h
    pilares = [poli for polis in _secoes_dos_pilares(edificio, pav.id).values() for poli in polis]
    topo = inst.cota - desnivel_do_nivel(pav, r.nivel_auxiliar) - float(r.dfs)
    return cnf.da_viga(geo, r, inst.indice, barras, fundacoes, pilares, recuo, topo, densidades, peso)


def _trecho_no_pilar_na_viga(projeto, edificio) -> bool:
    """D-2426: critério `cargas_trecho_viga_no_pilar_na_viga` (padrão sim, como o TQS)."""
    from estructo import criterios as cr
    return bool(cr.valor_efetivo("cargas_trecho_viga_no_pilar_na_viga", projeto.criterios, edificio.norma,
                                 edificio=edificio.id).valor)


def _na_propria_viga(geo, barras_da_viga, ponto):
    """D-2426 (VI.11c2r, geometria especial, Tipo, parede DIP 0,50 tf/m da V1 do nó 1 ao 2): a parcela da carga em
    trecho da viga que cai na seção de um pilar fica na própria viga quando se projeta DENTRO do trecho deformável de
    uma barra dela (estritamente, sem o grampo das pontas), como o TQS, que põe a FUZLL da DIP na barra da viga desde a
    ponta dela (FOR0001.POR: V1 de x = 0,03 a 6,00, 4,905 kN/m; no .GRE a barra 1 de 0,03); o resto (sobre o trecho
    rígido, além da barra) segue ao pilar (D-461). Antes a parede de 0,03 a 0,15 ia toda ao P1 e a reação da V1 no
    pórtico saía 1 kN abaixo (P2 2 kN, P4 0,9 kN). (barra, posição, ponto 3D) ou None."""
    melhor = None
    for bid in barras_da_viga:
        a, c, comp = geo.trecho(bid)
        if comp <= 1e-9:
            continue
        u = ((c[0] - a[0]) / comp, (c[1] - a[1]) / comp, (c[2] - a[2]) / comp)
        t = (ponto[0] - a[0]) * u[0] + (ponto[1] - a[1]) * u[1]
        if not 1e-6 < t < comp - 1e-6:
            continue
        p3 = (a[0] + t * u[0], a[1] + t * u[1], a[2] + t * u[2])
        d = math.dist(p3[:2], ponto[:2])
        if melhor is None or (d, geo.ordem(bid)) < (melhor[0], geo.ordem(melhor[1])):
            melhor = (d, bid, t, p3)
    return None if melhor is None else melhor[1:]


# --- carga na viga em trecho parcial (D-467) ------------------------------------------------------------------------
# O trecho [s0, s1] do eixo (m a partir do primeiro ponto) se divide em partes de até PASSO_TRECHO; cada parte vira uma
# força q·Δs no meio dela, sobre o eixo, entregue pela regra da carga pontual (D-461: na viga, na posição projetada;
# sobre pilar, ao pilar). Carga uniforme por partes com a força no meio: resultante e momento estático exatos.
PASSO_TRECHO = 0.10          # m


def _pontos_do_trecho(pontos, s0: float, s1: float):
    """[(ponto no meio da parte, comprimento da parte)] ao longo da polilinha entre as abscissas s0 e s1."""
    pts = [tuple(map(float, q)) for q in pontos]
    saida, inicio = [], 0.0
    for a, b in zip(pts, pts[1:]):
        lg = math.dist(a, b)
        fim = inicio + lg
        u0, u1 = max(s0, inicio), min(s1, fim)
        if u1 - u0 > 1e-12 and lg > 0.0:
            n = max(1, math.ceil((u1 - u0) / PASSO_TRECHO - 1e-9))
            ds = (u1 - u0) / n
            for i in range(n):
                t = (u0 + (i + 0.5) * ds - inicio) / lg
                saida.append(((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])), ds))
        inicio = fim
    return saida


def _parcelas_dos_trechos(pav, ocorrencia, entre_faces: bool = True) -> list:
    from estructo.modelo.elementos import NATUREZAS_CARGA, CargaPontual, carga_linear_da_viga
    saida = []
    for viga in sorted(pav.vigas, key=ordem_estavel):
        r = pt.ler(viga, pav.id, ocorrencia)
        for c in r.cargas:
            t = getattr(c, "trecho", None)
            if t is None or c.natureza not in NATUREZAS_CARGA or not c.valor:
                continue
            if not entre_faces and (c.origem or {}).get("faixa_da_laje"):
                continue                  # D-1017: com a laje até o eixo, ela já carrega a área da faixa
            linear = carga_linear_da_viga(c, r)        # D-1017: carga por área vezes a largura da viga
            g = linear if c.natureza == NATUREZAS_CARGA[0] else 0.0
            q = linear if c.natureza == NATUREZAS_CARGA[1] else 0.0
            for p, ds in _pontos_do_trecho(r.pontos, float(t[0]), float(t[1])):
                saida.append(CargaPontual(r.nome, viga.id, [p], [0.0, 0.0, g * ds, 0.0, 0.0],
                                          [0.0, 0.0, q * ds, 0.0, 0.0], c.caso if g else "", c.caso if q else "",
                                          revisao=viga.revisao))
    return saida


def steel_deck_na_grelha(projeto, edificio, pavimento_id: str, ocorrencia: int, snap, diag, geo=None) -> list:
    """AS.9f (D-3675): o steel deck da `ocorrencia` nas vigas da grelha `snap`, que pode ser a de outra ocorrência da mesma planta (D-4228)."""
    do_deck = csd.nas_vigas(edificio, pavimento_id, ocorrencia, som.peso_especifico(projeto, edificio))
    if not do_deck:
        return []
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    nivel = next((p.valor for p in snap.parametros if p.chave == "nivel_auxiliar"), 0)
    das_rampas = rampas.grupo(edificio, pavimento_id, ocorrencia)
    do_nivel = {v.id for v in pav.vigas if rampas.nivel_na_grelha(pt.ler(v, pavimento_id, ocorrencia), das_rampas) == nivel}
    do_deck = [c for c in do_deck if c.apoio.id in do_nivel]
    da_viga = defaultdict(list)
    for b in snap.barras:
        if b.tipo == "grelha_viga":
            da_viga[(b.origem[0].elemento_id, ocorrencia)].append(b)
    return _steel_deck(edificio, geo or _Geometria(snap), do_deck, da_viga, diag)


def _steel_deck(edificio, geo, cargas, barras_de: dict, diag) -> list:
    """AS.9f (D-3675): a laje de steel deck na viga ou barra em que se apoia, em forças a cada `PASSO_TRECHO`. Cada uma vai à barra da própria peça
    mais perto, com o momento do transporte quando cai no trecho rígido: a resultante e o ponto de aplicação ficam exatos."""
    from estructo.modelo.elementos import NATUREZAS_CARGA, CargaPontual
    saida = []
    for c in cargas:
        peca, eixo = c.apoio.peca(edificio)
        barras = barras_de.get((peca.id, c.apoio.ocorrencia))
        if not barras:
            diag.append(ct.Diagnostico("aviso", "K4-STEEL-DECK-SEM-APOIO", f"{c.macro}: {peca.nome} não está no modelo; a carga da laje nela não entra "
                                       "na análise", peca.id))
            continue
        for p, ds in _pontos_do_trecho(eixo, c.x0, c.x1):
            ponto = CargaPontual(peca.nome, peca.id, [p], [0.0, 0.0, c.permanente * ds, 0.0, 0.0], [0.0, 0.0, c.variavel * ds, 0.0, 0.0],
                                 "", "", revisao=peca.revisao)
            pos, p3, _d, bid = min((_projecao(geo, b.id, p) + (b.id,) for b in barras), key=lambda x: (x[2], geo.ordem(x[3])))
            for natureza in NATUREZAS_CARGA:
                forca, _m = _vetores(ponto, natureza)
                if any(forca):
                    saida.append(_concentrada(ponto, natureza, bid, pos, forca, _transporte((p[0] - p3[0], p[1] - p3[1], 0.0), forca), c.apoio.ocorrencia,
                                              arredondar=False, edificio=edificio))
    return _juntar_cobertura(saida, "carga_steel_deck", "SD")


def _calhas(edificio, geo, cargas, soltas: dict, diag) -> list:
    """AS.9p (D-3900): a calha cheia na terça do beiral, uma força por suporte, com o momento do transporte do meio da calha ao eixo da terça.
    AS.9q (D-3901): com o suporte escorado na parede, o par de empuxos também, na terça e na longarina."""
    from estructo.modelo.elementos import NATUREZAS_CARGA, CargaPontual
    saida = []
    for c in cargas:
        barras = soltas.get(c.barra.id)
        if not barras:
            diag.append(ct.Diagnostico("aviso", "K4-CALHA-SEM-TERCA", f"{c.macro}: {c.barra.nome} não está no modelo; a carga da calha nela não entra na análise", c.barra.id))
            continue
        parcelas = ([*(f * k for k in c.por_kn), 0.0, 0.0] for f in (c.permanente, c.variavel))
        ponto = CargaPontual(c.barra.nome, c.barra.id, [c.ponto[:2]], *parcelas, "", "", revisao=c.barra.revisao)
        pos, p3, _d, bid = min((_projecao(geo, b.id, c.ponto[:2]) + (b.id,) for b in barras), key=lambda x: (x[2], geo.ordem(x[3])))
        for natureza in NATUREZAS_CARGA:
            forca, _m = _vetores(ponto, natureza)
            if any(forca):
                saida.append(_concentrada(ponto, natureza, bid, pos, forca, _transporte([p - q for p, q in zip(c.ponto, p3)], forca), 1, arredondar=False,
                                          edificio=edificio))
    return _juntar_cobertura(saida, "carga_da_calha", "CH")


def _trechos_na_grelha(edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, diag, entre_faces: bool = True,
                       no_pilar_na_viga: bool = False) -> list:
    parcelas = _parcelas_dos_trechos(pav, ocorrencia, entre_faces)
    if not parcelas:
        return []
    avisos: list = []
    cargas = _pontuais_na_grelha(edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, avisos, parcelas,
                                 da_viga=no_pilar_na_viga)
    diag += [d for d in avisos if d.codigo == "K4-SEM-BARRA"][:1]
    return _juntar_cobertura(cargas, "carga_trecho", "CT")


def _trechos_no_portico(edificio, snap, geo, vigas, lances, diag, entre_faces: bool = True,
                        no_pilar_na_viga: bool = False) -> list:
    avisos: list = []
    cargas = _pontuais_no_portico(edificio, snap, geo, vigas, lances, avisos,
                                  lambda pav, k: _parcelas_dos_trechos(pav, k, entre_faces), da_viga=no_pilar_na_viga)
    return _juntar_cobertura(cargas, "carga_trecho", "CT") if cargas else []


# --- carga por área numa região da laje (D-468) ---------------------------------------------------------------------
# A região (polígono dentro da laje) se divide pela malha de quadrados de lado PASSO_REGIAO (maior se passar de
# CELULAS_REGIAO células); cada quadrado é recortado pelo polígono (Sutherland e Hodgman, «Reentrant polygon clipping»,
# Comm. ACM 17(1), 1974: recorte por janela convexa, vale para polígono côncavo) e vira uma força q·A no centroide do
# recorte, entregue pela regra da carga pontual na laje (D-461). Soma das áreas = área da região e soma dos momentos
# estáticos = os da região: resultante e ponto de aplicação exatos.
PASSO_REGIAO = 0.10          # m
CELULAS_REGIAO = 1600


def _recortar(poligono, x0: float, y0: float, x1: float, y1: float):
    """O polígono recortado pelo retângulo [x0, x1] × [y0, y1] (Sutherland e Hodgman, 1974)."""
    pts = list(poligono)
    for dentro, corte in ((lambda p: p[0] >= x0, lambda a, b: (x0, a[1] + (x0 - a[0]) * (b[1] - a[1]) / (b[0] - a[0]))),
                          (lambda p: p[0] <= x1, lambda a, b: (x1, a[1] + (x1 - a[0]) * (b[1] - a[1]) / (b[0] - a[0]))),
                          (lambda p: p[1] >= y0, lambda a, b: (a[0] + (y0 - a[1]) * (b[0] - a[0]) / (b[1] - a[1]), y0)),
                          (lambda p: p[1] <= y1, lambda a, b: (a[0] + (y1 - a[1]) * (b[0] - a[0]) / (b[1] - a[1]), y1))):
        if not pts:
            break
        saida = []
        for i, b in enumerate(pts):
            a = pts[i - 1]
            if dentro(b):
                if not dentro(a):
                    saida.append(corte(a, b))
                saida.append(b)
            elif dentro(a):
                saida.append(corte(a, b))
        pts = saida
    return pts


def _celulas_da_regiao(poligono):
    """[(centroide, área)] dos recortes da malha pela região (os vazios ficam de fora)."""
    pol = [tuple(map(float, q)) for q in poligono]
    area = abs(pg.area_assinada(pol))
    if area <= 1e-12:
        return []
    xs, ys = [x for x, _ in pol], [y for _, y in pol]
    passo = max(PASSO_REGIAO, math.sqrt((max(xs) - min(xs)) * (max(ys) - min(ys)) / CELULAS_REGIAO))
    nx = max(1, math.ceil((max(xs) - min(xs)) / passo - 1e-9))
    ny = max(1, math.ceil((max(ys) - min(ys)) / passo - 1e-9))
    saida = []
    for i in range(nx):
        for j in range(ny):
            x0, y0 = min(xs) + i * passo, min(ys) + j * passo
            parte = _recortar(pol, x0, y0, min(x0 + passo, max(xs)), min(y0 + passo, max(ys)))
            if len(parte) >= 3:
                a = abs(pg.area_assinada(parte))
                if a > pg.TOL_AREA:
                    saida.append((pg.centroide(parte), a))
                elif a > 0.0:               # lasca sem centroide definido: no meio dos vértices (momento desprezível)
                    saida.append(((sum(x for x, _ in parte) / len(parte), sum(y for _, y in parte) / len(parte)), a))
    return saida


def _parcelas_das_regioes(pav, ocorrencia, diag=None) -> list:
    from estructo.modelo.elementos import NATUREZAS_CARGA, CargaPontual
    saida = []
    for laje in sorted(pav.lajes, key=ordem_estavel):
        r = pt.ler(laje, pav.id, ocorrencia)
        for c in r.cargas:
            reg = getattr(c, "regiao", None)
            if not reg or c.natureza not in NATUREZAS_CARGA or not c.valor:
                continue
            if getattr(r, "nivel_auxiliar", 0) and diag is not None:
                diag.append(ct.Diagnostico("aviso", "K4-REGIAO-NIVEL", f"{r.nome}: carga em região de laje de nível "
                                           "auxiliar ainda não entra na grelha (D-468)", laje.id))
                continue
            g = float(c.valor) if c.natureza == NATUREZAS_CARGA[0] else 0.0
            q = float(c.valor) if c.natureza == NATUREZAS_CARGA[1] else 0.0
            for p, a in _celulas_da_regiao(reg):
                saida.append(CargaPontual(r.nome, laje.id, [p], [0.0, 0.0, g * a, 0.0, 0.0],
                                          [0.0, 0.0, q * a, 0.0, 0.0], c.caso if g else "", c.caso if q else "",
                                          revisao=laje.revisao))
    return saida


def _regioes_na_grelha(edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, diag) -> list:
    parcelas = _parcelas_das_regioes(pav, ocorrencia, diag)
    if not parcelas:
        return []
    avisos: list = []
    cargas = _pontuais_na_grelha(edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, avisos, parcelas, False)
    diag += [d for d in avisos if d.codigo == "K4-SEM-BARRA"][:1]
    return _juntar_cobertura(cargas, "carga_regiao", "CR")


def _regioes_no_portico(edificio, snap, geo, vigas, lances, diag) -> list:
    """D-1453 (lista do revisor da TR.4b): no pórtico, as partes da região que caem em viga ou pilar, como a cobertura
    e o reservatório (D-461); as da laje chegam pela transferência da grelha. Sem isto a parte sobre a viga (região que
    encosta no contorno da laje, no eixo da viga) e a sobre pilar sem barra (D-1437) não chegavam ao pórtico."""
    avisos: list = []
    cargas = _pontuais_no_portico(edificio, snap, geo, vigas, lances, avisos,
                                  lambda pav, k: _parcelas_das_regioes(pav, k))
    return _juntar_cobertura(cargas, "carga_regiao", "CR") if cargas else []


# --- reservatório circular (D-470) ------------------------------------------------------------------------------------
# A base circular (diâmetro D) vira um polígono regular de LADOS_RESERVATORIO lados, recortado pela malha como a região da
# laje (D-468); as áreas dos recortes são escaladas para somar π·D²/4 (o polígono regular tem o centroide no centro, a
# escala uniforme não o tira de lá): resultante = peso da água, no centro. Quem recebe: como a cobertura (D-464).
LADOS_RESERVATORIO = 96


def _celulas_do_reservatorio(c):
    r = float(c.diametro) / 2.0
    cx, cy = c.ponto
    poli = [(cx + r * math.cos(2 * math.pi * k / LADOS_RESERVATORIO), cy + r * math.sin(2 * math.pi * k / LADOS_RESERVATORIO))
            for k in range(LADOS_RESERVATORIO)]
    celulas = _celulas_da_regiao(poli)
    soma = sum(a for _p, a in celulas)
    return [(p, a / soma) for p, a in celulas] if soma > 0.0 else []      # fração do peso


def _parcelas_dos_reservatorios(edificio, pav, ocorrencia, diag) -> list:
    from estructo.modelo.elementos import NATUREZAS_CARGA, CargaPontual
    saida = []
    lista = sorted(getattr(pav, "cargas_reservatorio", ()) or (), key=ordem_estavel)
    if not lista:
        return saida
    geometria = _geometria_da_planta(edificio, pav, ocorrencia)
    for c in lista:
        w = c.peso
        if w <= 0.0 or c.diametro <= 0.0 or not c.pontos:
            continue
        juntas: dict = {}
        for centro, fr in _celulas_do_reservatorio(c):
            tipo, _dono = _quem_recebe(edificio, pav, centro, ocorrencia, geometria)
            alvos = [centro] if tipo is not None else _apoios_mais_proximos(centro, geometria)
            if not alvos:
                diag.append(ct.Diagnostico("aviso", "K4-RESERVATORIO-SEM-APOIO", f"{c.nome}: parte do reservatório "
                                           "sem laje, viga nem pilar para receber; fica fora (D-470)", c.id))
                break
            for q in alvos:
                k = (round(q[0], 9), round(q[1], 9))
                juntas[k] = juntas.get(k, 0.0) + fr / len(alvos)
        g = w if c.natureza == NATUREZAS_CARGA[0] else 0.0
        v = w if c.natureza == NATUREZAS_CARGA[1] else 0.0
        caso = c.caso_id
        for (x, y), fr in juntas.items():
            saida.append(CargaPontual(c.nome, c.id, [(x, y)], [0.0, 0.0, g * fr, 0.0, 0.0], [0.0, 0.0, v * fr, 0.0, 0.0],
                                      caso if g else "", caso if v else "", revisao=c.revisao))
    return saida


def _reservatorios_na_grelha(edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, diag) -> list:
    parcelas = _parcelas_dos_reservatorios(edificio, pav, ocorrencia, diag)
    if not parcelas:
        return []
    avisos: list = []
    cargas = _pontuais_na_grelha(edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, avisos, parcelas, False)
    diag += [d for d in avisos if d.codigo == "K4-SEM-BARRA"][:1]
    return _juntar_cobertura(cargas, "carga_reservatorio", "RS")


def _reservatorios_no_portico(edificio, snap, geo, vigas, lances, diag) -> list:
    """No pórtico, as partes que caem em viga ou pilar; as da laje chegam pela transferência da grelha (D-461)."""
    avisos: list = []
    cargas = _pontuais_no_portico(edificio, snap, geo, vigas, lances, avisos,
                                  lambda pav, k: _parcelas_dos_reservatorios(edificio, pav, k, avisos))
    return _juntar_cobertura(cargas, "carga_reservatorio", "RS") if cargas else []


# --- piscina elevada (D-834) -------------------------------------------------------------------------------------------
# As reações das cascas da piscina (`piscinas.cargas_edificio`) viram cargas concentradas nos nós de apoio, no eixo da
# viga ou no centro do pilar: quem recebe, como a carga pontual (D-461).
def _parcelas_das_piscinas(projeto, edificio, pav, diag) -> list:
    from estructo.piscinas.cargas_edificio import parcelas
    avisos: list = []
    saida = parcelas(projeto, edificio, pav, avisos)
    diag += [ct.Diagnostico("aviso", "K4-PISCINA-ELEVADA", a, "") for a in avisos]
    return saida


def _piscinas_na_grelha(projeto, edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, diag) -> list:
    if not any(getattr(p, "elevada", False) for p in getattr(pav, "piscinas", ()) or ()):
        return []
    lista = _parcelas_das_piscinas(projeto, edificio, pav, diag)
    if not lista:
        return []
    avisos: list = []
    cargas = _pontuais_na_grelha(edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, avisos, lista, False)
    diag += [d for d in avisos if d.codigo == "K4-SEM-BARRA"][:1]
    return _juntar_cobertura(cargas, "carga_piscina", "PI")


def _piscinas_no_portico(projeto, edificio, snap, geo, vigas, lances, diag) -> list:
    if not any(getattr(p, "elevada", False) for pav in edificio.pavimentos for p in getattr(pav, "piscinas", ()) or ()):
        return []
    avisos: list = []
    cache: dict = {}

    def lista_de(pav, _k):
        if pav.id not in cache:
            cache[pav.id] = _parcelas_das_piscinas(projeto, edificio, pav, avisos)
        return cache[pav.id]
    cargas = _pontuais_no_portico(edificio, snap, geo, vigas, lances, avisos, lista_de)
    return _juntar_cobertura(cargas, "carga_piscina", "PI") if cargas else []


# --- escada helicoidal de aço (AS.10d, D-3719) ---------------------------------------------------------------------------
def _helicoidais_na_grelha(edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, diag) -> list:
    lista = escadas_helicoidais.forcas(edificio).por_planta.get((pav.id, ocorrencia))
    if not lista:
        return []
    avisos: list = []                  # FX e FY, quase nulos com tudo carregado, só entram no pórtico
    cargas = _pontuais_na_grelha(edificio, pav, ocorrencia, snap, geo, vigas_da_grelha, avisos, lista, False)
    diag += [d for d in avisos if d.codigo in ("K4-SEM-BARRA", "K4-PONTUAL-FORA", "K4-PONTUAL-PILAR-SEM-BARRA")]
    return _juntar_cobertura(cargas, "carga_escada_helicoidal", "EH")


def _helicoidais_no_portico(edificio, snap, geo, vigas, lances, soltas, diag) -> list:
    """Como as pontuais (D-461); na barra de aço em qualquer posição, no ponto dela mais perto da ligação."""
    from estructo.modelo.elementos import NATUREZAS_CARGA
    if not escadas_helicoidais.macros(edificio):
        return []
    f = escadas_helicoidais.forcas(edificio)
    diag += [ct.Diagnostico("aviso", "K4-SEM-BARRA", f"{c.nome}: escada helicoidal: ficaram fora do edifício {texto}", c.id) for c, texto in f.fora]
    cargas = _pontuais_no_portico(edificio, snap, geo, vigas, lances, [], lambda pav, k: f.por_planta.get((pav.id, k), []))
    for barra_id, lista in sorted(f.nas_barras.items()):
        for c in lista:
            q = c.ponto
            perto = [(*_projecao(geo, b.id, q), b.id) for b in soltas[barra_id]]
            if not perto:
                diag.append(ct.Diagnostico("aviso", "K4-SEM-BARRA", f"{c.nome}: a viga em que a chegada se liga não está no pórtico; as forças dela ficam fora", c.id))
                continue
            t, p3, _d, bid = min(perto, key=lambda x: (x[2], geo.ordem(x[3])))
            for natureza in NATUREZAS_CARGA:
                forca, momento = _vetores(c, natureza)
                m = _soma3(_transporte((q[0] - p3[0], q[1] - p3[1], 0.0), forca), momento)
                cargas.append(_concentrada(c, natureza, bid, t, forca, m, 1, edificio=edificio))
    return _juntar_cobertura(cargas, "carga_escada_helicoidal", "EH")


# --- impacto de veículo em pilar de estacionamento (D-465) -------------------------------------------------------------
def cargas_de_impacto(edificio, snap: ct.AnalysisSnapshot) -> list:
    """Forças da NBR 6120:2019, Tabela 14 (`estructo.cargas.impacto`) no pórtico: na barra do lance do pilar que passa
    pela cota do piso + 1,0 m, à distância medida ao longo da barra; casos «Impacto X» e «Impacto Y» (não simultâneos).
    Ação excepcional (NBR 8681): entra em `carregar_portico` como caso de tipo «excepcional», só nas combinações EXC
    (D-471)."""
    from estructo.cargas import impacto as imp
    geo = _Geometria(snap)
    saida = []
    barras = defaultdict(list)
    for b in snap.barras:
        if b.tipo == "portico" and b.origem and b.origem[0].papel == "barra" and b.origem[0].motivo == "lance_pilar":
            barras[b.origem[0].elemento_id].append(b)
    for inst in edificio.instancias():
        pav = next(p for p in edificio.pavimentos if p.id == inst.pavimento_id)
        for c in sorted(getattr(pav, "impactos_pilar", ()) or (), key=ordem_estavel):
            z = inst.cota + imp.ALTURA_APLICACAO
            alvo = None
            for b in sorted(barras.get(c.pilar_id, []), key=lambda x: geo.ordem(x.id)):
                a, d, comp = geo.trecho(b.id)
                z0, z1 = sorted((a[2], d[2]))
                if z0 - pg.TOL < z < z1 + pg.TOL and comp > 0.0:
                    alvo = (b.id, abs(z - a[2]) / abs(d[2] - a[2]) * comp if d[2] != a[2] else 0.0)
                    break
            if alvo is None:
                continue
            for caso, f in imp.vetores(c).items():
                if f == (0.0, 0.0, 0.0):
                    continue
                origem = (ct.OrigemAnalitica(c.id, c.revisao, "carga", None, inst.indice, 1, "impacto_pilar"),)
                saida.append(ct.CargaConcentrada(ct.id_curto("IM", caso, alvo[0], c.id, inst.indice), caso, alvo[0],
                                                 ct.arred(alvo[1]), tuple(ct.arred(v) for v in f), (0.0, 0.0, 0.0),
                                                 origem))
    return saida


PASSO_TORCAO = 0.25          # m: espaçamento dos momentos concentrados que representam a torção da escada (S.8a)


def _cargas_das_vigas_de_escada(edificio, snap: ct.AnalysisSnapshot, gama: float, diag):
    """S.8a (K.10d2): cargas da viga inclinada da escada em balanço (`escadas.viga_inclinada`) nas barras dela.
    - força: `cargas[caso]` do trecho, vetor global por metro de eixo, uniforme no trecho deformável (os offsets são
      verticais e iguais nas duas pontas, então o trecho deformável tem o comprimento do eixo);
    - torção: a parte excêntrica `excentricas[caso]` age a `braco` do eixo, na direção `normal` em planta: momento
      distribuído m = r × q por metro, r = braco·n (momento de uma força, Beer e Johnston, *Vector Mechanics for
      Engineers*, seção 3.6), vetor global: no eixo da barra inclinada a torção é q·braco·cos α e a componente
      transversal, q·braco·sen α (nula no patamar), também entra. O contrato não tem momento distribuído; m vira
      momentos concentrados m·L/n nos meios de n partes iguais de até `PASSO_TORCAO`. Na torção (forma linear) a carga
      nodal equivalente é exata e entre as partes o diagrama é em degraus (erro ≤ m·L/(2n) ≤ m·0,125 m); na flexão
      lateral o erro do ponto médio é desprezível (da ordem de m·(L/n)²/(4L)).
    - limitação: o offset usa a inclinação do topo real; com desnível manual diferente nas pontas (K.10m) o centroide
      fica alguns milímetros fora do perfil do editor.
    - `_com_cargas` soma só a componente vertical das cargas de uma barra: hoje a viga só tem carga vertical."""
    from estructo.modelo import escadas as esc
    barras = [b for b in snap.barras if b.tipo == "portico" and b.origem and b.origem[0].motivo == "trecho_escada"]
    if not barras:
        return [], []
    escadas = {e.id: (p, e) for p in edificio.pavimentos for e in (getattr(p, "escadas", ()) or ())}
    vigas: dict[tuple[str, int], object] = {}
    cargas_, momentos = [], []
    for b in sorted(barras, key=lambda x: x.id):
        o = b.origem[0]
        chave = (o.elemento_id, o.ocorrencia)
        if chave not in vigas:
            pav, e = escadas[o.elemento_id]
            vigas[chave] = esc.viga_inclinada(edificio, e, pav.id, o.ocorrencia, gama)
        v = vigas[chave]
        if v is None:
            continue
        s, k = 0.0, None
        for i, (a, c) in enumerate(zip(v.vertices, v.vertices[1:])):
            if abs(s - o.intervalo[0]) <= 1e-6 and math.hypot(c[0] - a[0], c[1] - a[1]) > pg.TOL:
                k = i
                break
            s += math.dist(a, c)
        if k is None:
            diag.append(ct.Diagnostico("erro", "S8-ESCADA-TRECHO", f"{v.nome}: trecho da viga inclinada sem par na "
                                       "geometria da escada; as cargas dele não entraram", o.elemento_id))
            continue
        comp = o.intervalo[1] - o.intervalo[0]
        nx, ny = v.normal
        n = max(1, math.ceil(comp / PASSO_TORCAO - 1e-9))
        for caso, por_trecho in sorted(v.cargas.items()):
            q = por_trecho[k]
            if any(abs(c) > 0.0 for c in q):
                cargas_.append(ct.CargaBarra(ct.id_curto("CE", b.id, caso), caso, b.id, tuple(ct.arred(c) for c in q),
                                             (ct.OrigemAnalitica(o.elemento_id, o.elemento_revisao, "carga", None,
                                                                 o.ocorrencia, 1, "viga_escada"),)))
            qe = v.excentricas.get(caso, ((0.0, 0.0, 0.0),) * len(por_trecho))[k]
            rx, ry = v.braco * nx, v.braco * ny               # do eixo à linha da carga excêntrica
            m = (ry * qe[2], -rx * qe[2], rx * qe[1] - ry * qe[0])
            if not any(abs(c) > 1e-12 for c in m):
                continue
            for i in range(n):
                momentos.append(ct.CargaConcentrada(
                    ct.id_curto("ME", b.id, caso, i), caso, b.id, ct.arred((i + 0.5) * comp / n), (0.0, 0.0, 0.0),
                    tuple(ct.arred(c * comp / n) for c in m),
                    (ct.OrigemAnalitica(o.elemento_id, o.elemento_revisao, "carga", None, o.ocorrencia, 1,
                                        "torcao_escada"),)))
    return cargas_, momentos


def _peso_dos_muros(edificio, snap: ct.AnalysisSnapshot, gama: float, diag) -> list[ct.CargaSuperficie]:
    """S.7b3: peso próprio das cascas do muro integrado, γ·t por área, vertical (caso PP). O fuste desce até a
    superfície média da base (muro_casca): a parte dele dentro da base (h/2) não pesa de novo; o dente não está na
    malha e o peso dele fica fora do pórtico (aviso; a estabilidade do S.7f o considera)."""
    if not snap.cascas:
        return []
    muros = {m.id: m for p in edificio.pavimentos for m in (getattr(p, "muros", ()) or ())}
    cotas = {(i.pavimento_id, i.indice): i.cota for i in edificio.instancias()}
    z = {n.id: n.z for n in snap.nos}
    saida, com_dente = [], set()
    for c in snap.cascas:
        o = c.origem[0] if c.origem else None
        m = muros.get(o.elemento_id) if o else None
        if m is None or c.trabalho not in ("muro_fuste", "muro_base"):
            continue
        fracao = 1.0
        if c.trabalho == "muro_fuste":
            pav = next(p.id for p in edificio.pavimentos if m in (getattr(p, "muros", ()) or ()))
            z_topo_base = cotas[(pav, o.ocorrencia)] - float(m.dfs) - float(m.altura) + float(m.altura_base)
            zs = [z[n] for n in c.nos]
            z0, z1 = min(zs), max(zs)
            if z1 - z0 > 1e-12:
                fracao = max(0.0, z1 - max(z0, z_topo_base)) / (z1 - z0)
        if m.dente:
            com_dente.add(m.nome)
        if fracao > 0.0:
            saida.append(ct.CargaSuperficie(ct.id_curto("GS", c.id, "PP"), "PP", c.id, (0.0,) * 4,
                                            (0.0, 0.0, -gama * c.espessura * fracao), (o,)))
    for nome in sorted(com_dente):
        diag.append(ct.Diagnostico("aviso", "S7-MURO-DENTE", f"muro {nome}: o peso do dente não entra no pórtico "
                                   "(o dente fica fora da malha; a estabilidade do S.7f o considera)"))
    return saida


def _cargas_do_aterro(projeto, edificio, snap: ct.AnalysisSnapshot, diag) -> list[ct.CargaSuperficie]:
    """S.7c (`empuxo_muro`): empuxo e água na face do aterro do fuste (pressão nos nós, +e3 do aterro para o lado
    livre), peso do aterro e sobrecarga sobre o talão (q global para baixo), por muro e ocorrência. A faixa de cada
    casca na seção vem de `OrigemAnalitica.intervalo` (`muro_casca`); a malha corta em h, y_s, y_w e na face do talão,
    então a pressão é linear em cada casca e a interpolação bilinear é exata."""
    if not snap.cascas:
        return []
    from estructo import criterios as cr
    from estructo.analitico import empuxo_muro as em
    from estructo.modelo import muros as mu
    muros, pav_do_muro = {}, {}
    for p in edificio.pavimentos:
        for m in getattr(p, "muros", ()) or ():
            muros[m.id], pav_do_muro[m.id] = m, p.id
    cotas = {(i.pavimento_id, i.indice): i.cota for i in edificio.instancias()}
    z = {n.id: n.z for n in snap.nos}
    # a laje no topo: o diafragma do pórtico global ou o topo preso no modelo de uma etapa (S.7g, `etapas_muro`)
    escravos = {n for d in snap.diafragmas for n in d.escravos}
    escravos |= {v.no for v in snap.vinculos if any(o.motivo == "topo_travado_etapa" for o in v.origem)}
    por_muro: dict[tuple[str, int], list] = defaultdict(list)
    for c in snap.cascas:
        o = c.origem[0] if c.origem else None
        if o and o.elemento_id in muros and c.trabalho in ("muro_fuste", "muro_base") and o.intervalo is not None:
            por_muro[(o.elemento_id, o.ocorrencia)].append(c)
    saida, coesao, subpressao, etapas, saturados = [], set(), set(), set(), set()
    for (mid, ocorrencia), cascas in sorted(por_muro.items()):
        m = muros[mid]
        ef = mu.empuxo_efetivo(edificio, m, projeto)
        etapa = mu.etapas_efetivas(edificio, m)[-1]
        z_fundo = cotas[(pav_do_muro[mid], ocorrencia)] - float(m.dfs) - float(m.altura)
        fuste = [c for c in cascas if c.trabalho == "muro_fuste"]
        z_topo = max(z[n] for c in fuste for n in c.nos)
        topo = {n for c in fuste for n in c.nos if abs(z[n] - z_topo) < 1e-6}
        travado = bool(topo & escravos) and etapa.travado_pela_laje
        repouso = cr.valor_efetivo("muros_empuxo_repouso_travado", projeto.criterios, edificio.norma,
                                   edificio=edificio.id, elemento=mid).valor >= 0.5
        try:
            at = em.perfil(projeto, edificio, m, etapa, z_fundo, travado, repouso)
        except ValueError as exc:
            diag.append(ct.Diagnostico("erro", "S7-MURO-EMPUXO", f"muro {m.nome}: empuxo sem cálculo ({exc})", mid))
            continue
        if float(ef.coesao or 0.0) > 0.0 or any(float(c.coesao) > 0.0 for c in m.camadas):
            coesao.add(m.nome)
        if at.y_w is not None:
            subpressao.add(m.nome)
        if not getattr(m, "drenagem_eficaz", True):
            saturados.add(m.nome)
        if len(m.etapas) > 1:
            etapas.add(m.nome)
        face = float(m.ponta) + float(m.espessura_base)
        for c in cascas:
            o = c.origem[0]
            a0, a1 = o.intervalo
            if c.trabalho == "muro_fuste":
                if not at.no_aterro(a0, a1):
                    continue
                ys = [z[n] - z_fundo for n in c.nos]
                lados = [1 if abs(y - a0) <= abs(y - a1) else -1 for y in ys]
                pe = tuple(ct.arred(at.pressao(y, lado)) for y, lado in zip(ys, lados))
                if any(pe):
                    saida.append(ct.CargaSuperficie(ct.id_curto("GS", c.id, em.EMPUXO), em.EMPUXO, c.id, pe,
                                                    (0.0, 0.0, 0.0), (o,)))
                pq = tuple(ct.arred(at.pressao_q(y, lado)) for y, lado in zip(ys, lados))
                if at.q > 0.0 and any(pq):
                    saida.append(ct.CargaSuperficie(ct.id_curto("GS", c.id, em.SOBRECARGA), em.SOBRECARGA, c.id,
                                                    pq, (0.0, 0.0, 0.0), (o,)))
            elif a0 >= face - 1e-6 and at.y_s > at.h + 1e-9:   # talão (a malha corta na face), com aterro
                w = at.peso_sobre_talao((a0 + a1) / 2.0)   # β: linear em x, o centro dá a resultante exata
                if w > 0.0:
                    saida.append(ct.CargaSuperficie(ct.id_curto("GS", c.id, em.PESO_ATERRO), em.PESO_ATERRO, c.id,
                                                    (0.0,) * 4, (0.0, 0.0, -ct.arred(w)), (o,)))
                if at.q > 0.0:
                    saida.append(ct.CargaSuperficie(ct.id_curto("GS", c.id, em.SOBRECARGA), em.SOBRECARGA, c.id,
                                                    (0.0,) * 4, (0.0, 0.0, -ct.arred(at.q)), (o,)))
    for nome in sorted(coesao):
        diag.append(ct.Diagnostico("aviso", "S7-MURO-COESAO", f"muro {nome}: a coesão c' do aterro é desprezada no "
                                   "empuxo do pórtico (hipótese conservadora, S.7c)"))
    for nome in sorted(saturados):
        diag.append(ct.Diagnostico("aviso", "S7-MURO-SATURADO", f"muro {nome}: sem drenagem eficaz, o aterro satura "
                                   "até a superfície no pórtico, com empuxo d'água (D-279: a drenagem eficaz é o padrão do "
                                   "escritório; marque \"Drenagem eficaz\" no muro para valer o NA informado)"))
    for nome in sorted(subpressao):
        diag.append(ct.Diagnostico("aviso", "S7-MURO-SUBPRESSAO", f"muro {nome}: com nível d'água, a subpressão sob "
                                   "a base não entra no pórtico (fica para a estabilidade do S.7f); o aterro sobre o "
                                   "talão pesa com γsat abaixo do NA"))
    for nome in sorted(etapas):
        diag.append(ct.Diagnostico("aviso", "S7-MURO-ETAPAS", f"muro {nome}: o pórtico calcula a obra pronta "
                                   "(última etapa); cada etapa anterior vai para um modelo próprio do muro, em balanço "
                                   "ou com o topo preso pela laje (S.7g, `etapas_muro`, hipótese D-361), e o "
                                   "dimensionamento usa a envoltória das etapas"))
    return saida


def balanco(snap: ct.AnalysisSnapshot) -> dict[str, tuple[float, float, float]]:
    """Por caso: (força vertical para baixo, kN; momento dela em torno do eixo x, Σ F·y; em torno do eixo y, Σ F·x),
    com cada carga no meio do trecho deformável da barra."""
    geo = _Geometria(snap)
    saida = {c: [0.0, 0.0, 0.0] for c in (*som.CASOS, *(x.id for x in snap.casos))}   # D-469: e os do usuário
    for c in snap.cargas:
        (xa, ya, _za), (xb, yb, _zb), comp = geo.trecho(c.barra_id)
        t0, t1 = (0.0, 1.0) if c.trecho is None or comp <= 0.0 else (c.trecho[0] / comp, c.trecho[1] / comp)
        f = -c.q[2] * comp * (t1 - t0)
        tm = (t0 + t1) / 2                            # S.3e: carga parcial no meio do trecho (a, b)
        saida[c.caso][0] += f
        saida[c.caso][1] += f * (ya + (yb - ya) * tm)
        saida[c.caso][2] += f * (xa + (xb - xa) * tm)
    # S.7b3: cargas de superfície no centroide dos nós da casca: a força da q global é exata; a da pressão, pela média
    # dos nós, é exata no paralelogramo; os braços dos momentos são aproximados com pressão bilinear
    cascas = {c.id: c for c in snap.cascas}
    for g in snap.cargas_de_superficie:
        c = cascas[g.casca_id]
        x = [geo.nos[n] for n in c.nos]
        d1, d2 = [x[2][k] - x[0][k] for k in range(3)], [x[3][k] - x[1][k] for k in range(3)]
        cr = (d1[1] * d2[2] - d1[2] * d2[1], d1[2] * d2[0] - d1[0] * d2[2], d1[0] * d2[1] - d1[1] * d2[0])
        dobro = math.sqrt(sum(v * v for v in cr))
        if dobro <= 0.0:
            continue
        area, e3z = dobro / 2.0, cr[2] / dobro
        f = (-g.q[2] - sum(g.pressao) / 4.0 * e3z) * area
        cx, cy = sum(p[0] for p in x) / 4.0, sum(p[1] for p in x) / 4.0
        saida.setdefault(g.caso, [0.0, 0.0, 0.0])
        saida[g.caso][0] += f
        saida[g.caso][1] += f * cy
        saida[g.caso][2] += f * cx
    for c in snap.cargas_nodais:                      # S.7d: força nodal no nó, mais o momento dela (transporte)
        n = geo.nos[c.no]
        f = -c.forca[2]
        saida.setdefault(c.caso, [0.0, 0.0, 0.0])
        saida[c.caso][0] += f
        saida[c.caso][1] += f * n[1] - c.momento[0]       # Mx = y·Fz = −f·y
        saida[c.caso][2] += f * n[0] + c.momento[1]       # My = −x·Fz = f·x
    for c in snap.cargas_concentradas:                # D-461: força e momento concentrados na barra
        a, b, comp = geo.trecho(c.barra_id)
        t = c.posicao / comp if comp > 0.0 else 0.0
        x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        f = -c.forca[2]
        saida.setdefault(c.caso, [0.0, 0.0, 0.0])
        saida[c.caso][0] += f
        saida[c.caso][1] += f * y - c.momento[0]
        saida[c.caso][2] += f * x + c.momento[1]
    return {c: tuple(v) for c, v in saida.items()}


# --- auxiliares --------------------------------------------------------------------------------------------------
class _Geometria:
    """PG.79 (24/12/2026): o snapshot não muda enquanto a geometria vale, e cada barra é pedida por milhares de cargas: o
    trecho, a ordem e as listas por conjunto de barras são feitos uma vez."""

    def __init__(self, snap: ct.AnalysisSnapshot) -> None:
        self.nos = {n.id: (n.x, n.y, n.z) for n in snap.nos}
        self.offsets = {o.id: o.vetor for o in snap.offsets}
        self.barras = {b.id: b for b in snap.barras}
        self._trechos: dict = {}
        self._ordens: dict = {}
        self._vigas_no_nucleo: dict = {}
        self._lajes: dict = {}

    def ordem(self, barra_id: str) -> tuple:
        """VI.10b5 (achado C9, D-1226): chave de desempate entre barras pela geometria (pontas do trecho, em ordem), não
        pelo id, que leva o UUID do elemento e muda a cada importação; o id só separa barras sobrepostas."""
        r = self._ordens.get(barra_id)
        if r is None:
            a, c, _comp = self.trecho(barra_id)
            pontas = tuple(sorted((tuple(round(v, 6) for v in a), tuple(round(v, 6) for v in c))))
            r = self._ordens[barra_id] = (pontas, self.barras[barra_id].tipo, barra_id)
        return r

    def trecho(self, barra_id: str):
        """Pontas do trecho deformável (nó + offset) e o comprimento dele."""
        r = self._trechos.get(barra_id)
        if r is None:
            b = self.barras[barra_id]
            a = _soma(self.nos[b.no_i], self.offsets.get(b.offset_i, (0.0, 0.0, 0.0)))
            c = _soma(self.nos[b.no_j], self.offsets.get(b.offset_j, (0.0, 0.0, 0.0)))
            r = self._trechos[barra_id] = (a, c, math.dist(a, c))
        return r

    def da_laje(self, barras) -> tuple:
        """`_da_laje` das barras, uma vez por conjunto (cada carga linear da laje pede as mesmas)."""
        chave = tuple(b.id for b in barras)
        r = self._lajes.get(chave)
        if r is None:
            r = self._lajes[chave] = _da_laje(self, barras)
        return r

    def vigas_no_nucleo(self, vigas: dict):
        """Os trechos das `vigas` {barra: meia largura} no núcleo em Rust, ou None (sem núcleo ou número que não é float do
        Python): a conta segue na referência."""
        if _VIGAS_RS is None:
            return None
        chave = tuple(vigas.items())
        if chave not in self._vigas_no_nucleo:
            self._vigas_no_nucleo[chave] = _VIGAS_RS([self.trecho(bid) for bid in vigas], [w + pg.TOL for w in vigas.values()])
        return self._vigas_no_nucleo[chave]


def _soma(p, v):
    return (p[0] + v[0], p[1] + v[1], p[2] + v[2])


def _pp_dos_capiteis_macica(projeto, edificio, pavimento_id, geo, laje, r, barras, ocorrencia) -> list:
    """D-2460: o peso da altura a mais do capitel da laje maciça (γ·Δh), como a carga de área que o TQS põe no caso
    do peso próprio sobre o capitel (ARE do LDF), às barras da laje: cada barra leva a metade (as duas direções da malha)
    da parte da faixa dela (largura tributária centrada no eixo) que cai no capitel."""
    h = float(getattr(r, "espessura_capitel", 0.0) or 0.0)
    polis = [[tuple(map(float, q)) for q in c] for c in (getattr(r, "capiteis_macica", None) or ()) if len(c) >= 3]
    if getattr(r, "nervura", None) is not None or not polis or not h > float(r.espessura) + 1e-9:
        return []
    area_cap, dh = som._capiteis_da_macica(edificio, pavimento_id, r)
    if area_cap <= 0.0:
        return []
    origem = (ct.OrigemAnalitica(laje.id, laje.revisao, "carga", None, ocorrencia, 1, MOTIVO["PP"]),)
    pesos = []
    for b in _pelo_intervalo(barras):
        pa, pb, comp = geo.trecho(b.id)
        w = float(b.largura_tributaria or 0.0) / 2
        if comp <= 1e-9 or w <= 0.0:
            continue
        tx, ty = (pb[0] - pa[0]) / comp, (pb[1] - pa[1]) / comp
        faixa = [(pa[0] + ty * w, pa[1] - tx * w), (pb[0] + ty * w, pb[1] - tx * w),
                 (pb[0] - ty * w, pb[1] + tx * w), (pa[0] - ty * w, pa[1] + tx * w)]
        area = sum(pg.area_comum(faixa, c) for c in polis)
        if area > 1e-9:
            pesos.append((b, area, comp))
    # a resultante é a do somatório (área do capitel fora dos pilares × γ·Δh); as faixas só repartem
    total = som.peso_especifico(projeto, edificio) * dh * area_cap
    soma = sum(a for _b, a, _c in pesos)
    return [ct.CargaBarra(ct.id_curto("C", "PP", b.id, laje.id, "capitel", ocorrencia), "PP", b.id,
                          (0.0, 0.0, -total * a / soma / comp), origem) for b, a, comp in pesos] if soma > 0.0 else []


def _totais(s: som.Somatorio) -> dict[tuple[str, str], float]:
    """kN por (elemento, caso), das parcelas do somatório."""
    saida: dict[tuple[str, str], float] = defaultdict(float)
    for p in s.parcelas:
        if getattr(p, "parte", ""):          # K.4d: a carga linear na laje vai às barras perto da linha, não à laje
            continue
        saida[(p.elemento_id, p.caso)] += p.total
    return dict(saida)


def _pelo_intervalo(barras) -> list:
    """A2 (revisão do código, 10/12/2026): as barras pelo trecho que cobrem (intervalo, motivo), não pelo id, para a
    soma do total não depender do UUID do elemento."""
    return sorted(barras, key=lambda b: (b.origem[0].intervalo is None, tuple(b.origem[0].intervalo or ()),
                                         b.origem[0].motivo, b.id))


def _pp_da_trelicada_pela_secao(projeto, edificio, snap, laje, r, barras, ocorrencia, totais):
    """VI.11z8 (D-2331): com o critério `grelha_pp_trelicada_pela_secao` (padrão sim, como o TQS), o peso próprio da laje
    treliçada vai a cada barra dela pela própria seção, como o FOR*M.GRE do TQS V26 (obra-padrão, Piso 2, L1 e L2):
    - vigota (seção T da nervura, `T_nervura`): γ·A (alma trapezoidal e a capa do intereixo, já na fração
      largura/intereixo da barra, a mesma escala da rigidez) mais o enchimento γe·(intereixo − bw)·(h − capa) na fração;
    - faixa maciça e nervura de borda (retangular b × h): γ·b·h.
    γ = peso específico do concreto armado (NBR 6120:2019, tabela 1; o do CRESCRIT na obra importada, D-2328) e γe o
    peso do enchimento da laje. A resultante é a soma das seções (no TQS, 2,5 × o «Volume de concreto» do GREFOR.LST
    mais o enchimento), não o somatório da laje. None sem o critério, fora da treliçada ou sem o PP no somatório."""
    from estructo import criterios as cr
    if getattr(r, "tipo", "") != "Treliçada" or (laje.id, "PP") not in totais or not barras:
        return None
    if not cr.valor_efetivo("grelha_pp_trelicada_pela_secao", projeto.criterios, edificio.norma,
                            edificio=edificio.id).valor:
        return None
    gama = som.peso_especifico(projeto, edificio)
    gama_ench = float(getattr(getattr(r, "nervura", None), "peso_enchimento", 0.0) or 0.0)
    secoes = {x.id: x for x in snap.secoes}
    origem = (ct.OrigemAnalitica(laje.id, laje.revisao, "carga", None, ocorrencia, 1, MOTIVO["PP"]),)
    saida = []
    q_celula = None
    if getattr(r.nervura.forma, "calha", 0.0) > 0.0:
        # CT.3 (D-2541): o concreto e o enchimento de um bloco pelas nervuras das duas direções; sem as transversais na
        # grelha (`grelha_trelicada_travamentos` desligado), todo ele na vigota, para o vão entre blocos não sumir
        f = r.nervura.forma
        px, py, comp, larg = f.comprimento + 2 * f.calha, f.intereixo_x, f.comprimento, f.vazio_superior_x
        capa, hn = float(r.nervura.capa), f.altura
        q_celula = (gama * ((capa + hn) * px * py - hn * comp * larg) + gama_ench * hn * comp * larg) / (
            px + py if _celula_com_calha(r, snap, barras) is not None else px)
    for b in barras:
        sec = secoes.get(b.secao_id)
        d = dict(sec.dimensoes) if sec is not None else {}
        if q_celula is not None and sec is not None and sec.forma == "T_nervura":
            q = q_celula * d["largura"] / d["intereixo"]
        elif sec is not None and sec.forma == "T_nervura" and d.get("intereixo", 0.0) > 0.0:
            bw = (d["bw_inferior"] + d["bw_superior"]) / 2
            alma = d["h"] - d["capa"]
            q = gama * sec.area + gama_ench * (d["intereixo"] - bw) * alma * d["largura"] / d["intereixo"]
        elif d.get("b", 0.0) > 0.0 and d.get("h", 0.0) > 0.0:
            q = gama * d["b"] * d["h"]
        elif sec is not None and sec.forma == "T_justaposta":
            # D-2632: a T leva a carga por metro quadrado da vigota corrente (bloco incluído) na mesa dela; o retângulo, γ·b·h
            q = _q_da_vigota_corrente(r, gama, gama_ench) * d["mesa"] if d["mesa"] > d["bw"] + 1e-6 \
                else gama * d["bw"] * d["h"]
        else:
            return None                      # seção sem as medidas: o somatório espalhado, como antes
        saida.append(ct.CargaBarra(ct.id_curto("C", "PP", b.id, laje.id, ocorrencia), "PP", b.id, (0.0, 0.0, -q),
                                   origem))
    return saida


def _q_da_vigota_corrente(r, gama: float, gama_ench: float) -> float:
    """D-2632: PP (kN/m²) da vigota corrente da treliçada pela seção da D-2331, com o enchimento, no intereixo dela."""
    f, capa = r.nervura.forma, float(r.nervura.capa)
    bloco = f.vazio_superior_x
    return gama * capa + f.altura * (gama * (f.intereixo_x - bloco) + gama_ench * bloco) / f.intereixo_x


def _pp_da_trelicada_com_o_total(projeto, edificio, geo, laje, r, pp, totais, s):
    """D-2554 (VI.11e3f): com o critério `grelha_pp_trelicada_total_tqs` (padrão sim), o PP por seção da D-2331 leva um
    fator único por laje que fecha o total do TQS: f · (PP do volume da laje entre as faces das vigas, blocos e furos
    descontados), f = o fator da D-2355 (1,01). É a «Carga lançada» do caso 2 do GREFOR.LST (modelo de lajes especiais,
    Piso 2: 4,27 4,27 4,26 4,26 4,29 4,26 tf; a conta dá 4,267 4,272 4,262 4,262 4,295 4,262). Só com os blocos
    distribuídos e sem calha (não medida: D-2541)."""
    from estructo import criterios as cr
    if not getattr(r.nervura, "vazios", None) or getattr(r.nervura.forma, "calha", 0.0) > 0.0:
        return pp
    if not cr.valor_efetivo("grelha_pp_trelicada_total_tqs", projeto.criterios, edificio.norma,
                            edificio=edificio.id, elemento=laje.id).valor:
        return pp
    areas = getattr(s, "areas_grelha", {}).get(laje.id)
    soma = sum(-c.q[2] * geo.trecho(c.barra_id)[2] for c in pp)
    if areas is None or soma <= 0.0:
        return pp
    # os cantos dos pilares dentro da laje voltam maciços (γ·h·ΔA), como na D-2358
    cantos = areas[1] - areas[0] if _area_sem_pilares_ligada(projeto, edificio) else 0.0
    total = _fator_total_nervurada(projeto, edificio, laje) * (
        totais[(laje.id, "PP")] + som.peso_especifico(projeto, edificio) * float(r.espessura) * cantos)
    return [replace(c, q=(c.q[0], c.q[1], c.q[2] * total / soma)) for c in pp]


def _celula_com_calha(r, snap, barras) -> tuple[float, float] | None:
    """CT.3 (D-2541): (passo dos blocos ao longo da vigota, intereixo das vigotas) da treliçada com blocos de calha que tem as nervuras transversais deles na grelha; senão None. Com elas o TQS V26 dá a
    toda nervura, nas duas direções, a MESMA carga por metro: a do retângulo passo × intereixo dividida por
    (passo + intereixo) de nervura (sonda EST-OP-TRE-BIDIR4, H12/40/49, 58 × 49 cm: PP 0,051 a 0,052 tf/m nas duas; G de
    0,1 tf/m², 0,027)."""
    forma = getattr(getattr(r, "nervura", None), "forma", None)
    if getattr(r, "tipo", "") != "Treliçada" or forma is None or not getattr(forma, "calha", 0.0) > 0.0:
        return None
    px, py = forma.comprimento + 2 * forma.calha, forma.intereixo_x
    usadas = {b.secao_id for b in barras}
    h = float(r.nervura.capa) + forma.altura
    for s in snap.secoes:
        if s.id in usadas and s.forma == "T_nervura":
            d = dict(s.dimensoes)
            if abs(d["intereixo"] - px) < 1e-4 and d["h"] < h - 1e-6:      # a transversal é mais baixa que a vigota
                return px, py
    return None


def _nervuras_e_outras(snap, geo, barras) -> tuple[dict, dict]:
    """As barras da nervurada partidas em nervuras {id: (largura de carga, comprimento)} e as outras (faixas maciças de
    borda) {id: comprimento}. VI.11z30 (D-2358): a largura de carga da nervura é o INTEREIXO da seção, também na
    nervura junto da faixa de borda, cuja seção leva a mesa mais larga (obra-padrão, Piso 2, L9: 36 nervuras de
    largura 0,662 com 0,126 tf/m no FOR0004M.GRE, como as de 0,6095); sem o intereixo, a largura da seção."""
    secoes = {x.id: x for x in snap.secoes}
    nervuras, outras = {}, {}
    for b in barras:
        sec = secoes.get(b.secao_id)
        comp = geo.trecho(b.id)[2]
        if sec is not None and sec.forma == "T_nervura":
            d = dict(sec.dimensoes)
            nervuras[b.id] = (d.get("intereixo") or d["largura"], comp)
        else:
            outras[b.id] = comp
    return nervuras, outras


def _capitel_tqs_ligado(projeto, edificio, laje) -> bool:
    from estructo import criterios as cr
    return bool(cr.valor_efetivo("grelha_cargas_nervurada_capitel_tqs", projeto.criterios, edificio.norma,
                                 edificio=edificio.id, elemento=laje.id).valor)


def _barras_do_capitel(snap, geo, r, outras: dict) -> dict:
    """D-2417: {barra: largura de carga} das barras do maciço do capitel da nervurada (as que não são nervura, com o
    meio na caixa de um capitel e seção diferente da célula sem fôrma, b = intereixo − bw médio). Como o
    FOR0003M.GRE do TQS V26 (geometria especial, Piso 1, capitéis de 1,80 m do P6 e do P7): toda barra do capitel de uma
    direção leva a carga da metade da largura das barras internas dela (b = W/(n − 1), seções 9 e 13: 0,417 e 0,3657;
    carga 0,021 e 0,018 tf/m com p = 0,10 tf/m², também nas de borda, seções 8 e 12, de b = 0,2085 e 0,1828), como a
    nervura leva a de meio intereixo (D-2358)."""
    from estructo.modelo import formas_nervura as fn
    n = r.nervura
    secoes = {x.id: x for x in snap.secoes}
    celula = {}
    for d in ("x", "y"):
        sec = fn.secao_da_nervura(n.forma, d, n.capa)
        e = n.forma.intereixo_x if d == "x" else n.forma.intereixo_y
        celula[d] = e - sec.bw_medio if sec is not None else None
    # a caixa do capitel vai da face dele à linha de nós da fôrma seguinte (D-2416: no .GRE, até 6,947 no capitel de
    # 5,10 a 6,90); a folga de um quarto do intereixo pega essas barras sem chegar à nervura seguinte
    caixas = [(min(float(q[0]) for q in cap), max(float(q[0]) for q in cap), min(float(q[1]) for q in cap),
               max(float(q[1]) for q in cap)) for cap in n.capiteis if len(cap) >= 3]
    folga = min(n.forma.intereixo_x, n.forma.intereixo_y) / 4
    grupos: dict = defaultdict(list)
    por_id = {b.id: b for b in snap.barras if b.id in outras}
    for bid, b in por_id.items():
        pa, pb, comp = geo.trecho(bid)
        if comp <= 0.0:
            continue
        mx, my = (pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2
        d = "x" if abs(pb[0] - pa[0]) >= abs(pb[1] - pa[1]) else "y"
        larg = float(dict(secoes[b.secao_id].dimensoes).get("b", 0.0)) if b.secao_id in secoes else 0.0
        if not larg > 0.0 or (celula.get(d) and abs(larg - celula[d]) < 1e-4):
            continue
        for k, (x0, x1, y0, y1) in enumerate(caixas):
            if x0 - folga <= mx <= x1 + folga and y0 - folga <= my <= y1 + folga:
                grupos[(k, d)].append((bid, larg))
                break
    saida = {}
    for itens in grupos.values():
        b_int = max(x for _i, x in itens)
        for bid, _x in itens:
            saida[bid] = b_int / 2
    return saida


def _larguras_do_resto(projeto, edificio, laje, snap, geo, r, outras: dict) -> dict | None:
    """D-2421: {barra: largura de carga} das faixas e células da nervurada que levam o resto do total (D-2355, D-2358),
    com o critério `grelha_resto_nervurada_pela_largura_tqs` (padrão sim, como o TQS). O resto vai a elas proporcional
    à largura de carga, não uniforme. Medido no FOR0003M.GRE do TQS V26 (modelo de geometria, Piso 1, nervurada Atex
    610 com capitéis), as cargas em tf/m com 3 casas, cada caso com o seu fator c = resto / Σ (largura · comprimento):
    - faixa maciça de borda: o b da seção (0,215 e 0,1675: 0,106 e 0,083 tf/m de PP, razão 1,28 = a das larguras);
    - célula sem fôrma (b = intereixo − bw médio = 0,449) cortada por uma só barra de célula (a outra direção é barra
      do capitel): o b (0,225 tf/m de PP);
    - célula cortada pelas duas barras de célula: cada uma tira a metade do quadrado b × b do cruzamento,
      b − b²/(2·L), com L o comprimento dela na célula, de nervura a nervura ou à face do capitel (0,6095: 0,142; 0,529:
      0,130 tf/m de PP; razões 0,631 e 0,578 da célula de uma barra, as da fórmula 0,632 e 0,576);
    - D-2498: o mesmo desconto em todo cruzamento de barras maciças (`_dividir_nos_cruzamentos`), também nas faixas.
    Sem o critério ou com uma barra sem o b da seção, None (o resto uniforme, como antes)."""
    from estructo import criterios as cr
    from estructo.modelo import formas_nervura as fn
    if not cr.valor_efetivo("grelha_resto_nervurada_pela_largura_tqs", projeto.criterios, edificio.norma,
                            edificio=edificio.id, elemento=laje.id).valor:
        return None
    n = r.nervura
    secoes = {x.id: x for x in snap.secoes}
    celula = {}
    for d in ("x", "y"):
        sec = fn.secao_da_nervura(n.forma, d, n.capa)
        e = n.forma.intereixo_x if d == "x" else n.forma.intereixo_y
        celula[d] = e - sec.bw_medio if sec is not None else None
    nos = {x.id: (x.x, x.y) for x in snap.nos}
    por_id = {b.id: b for b in snap.barras}
    largura, direcao = {}, {}
    for bid in outras:
        b = por_id.get(bid)
        sec = secoes.get(b.secao_id) if b is not None else None
        w = float(dict(sec.dimensoes).get("b", 0.0)) if sec is not None else 0.0
        if not w > 0.0:
            return None
        (xa, ya), (xb, yb) = nos[b.no_i], nos[b.no_j]
        largura[bid] = w
        direcao[bid] = "x" if abs(xb - xa) >= abs(yb - ya) else "y"
    celulas = {i for i in outras if celula.get(direcao[i]) and abs(largura[i] - celula[direcao[i]]) < 1e-4}
    _dividir_nos_cruzamentos(snap, secoes, nos, por_id, largura, direcao, celulas)      # D-2421, D-2616, D-2498
    return largura


def _linhas_comuns(valores, tol: float = 5e-4) -> dict:
    """{valor: representante}: valores a menos de `tol` do anterior são a mesma linha (arredondar separaria um empate de
    3 casas pelo ruído da conta)."""
    saida, ult, rep = {}, None, None
    for v in sorted(set(valores)):
        if ult is None or v - ult > tol:
            rep = v
        saida[v], ult = rep, v
    return saida


def _dividir_nos_cruzamentos(snap, secoes, nos, por_id, largura: dict, direcao: dict, celulas: set) -> None:
    """Na área em que duas barras maciças (faixa de borda, célula sem fôrma, tira da moldura do furo) se cruzam, cada uma
    leva a metade da carga: a = b·(1 − Σb_cruz/(2L)), nunca abaixo da metade. A mesma regra da unidirecional (D-2558), da
    moldura do furo (D-2616) e da célula cortada pelas duas barras de célula (D-2421, b − b²/(2L)). As barras do capitel não
    contam (D-2417: já estão fora de `largura`). L é o do trecho: a faixa e a tira, de ponta a ponta; a célula, de nervura a
    nervura. D-2498 (24/12/2026, FOR0003M.GRE do modelo de geometria, Piso 1): a faixa que passa num pilar é uma só, e a
    célula que vai da faixa de borda a um pilar conta até o eixo da viga (0,819 m no P2 e no P11). Muda `largura` no
    lugar."""
    elos: dict = defaultdict(set)                      # nó → nós ligados a ele por elo rígido
    for b in snap.barras:
        if b.tipo == "elo_rigido":
            elos[b.no_i].add(b.no_j)
            elos[b.no_j].add(b.no_i)
    no_pilar = set(elos) | {v.no for v in snap.vinculos}   # ponta presa ao pilar: pelo elo ou pela mola dele
    na_nervura, eixos_nerv = set(), defaultdict(list)
    for b in snap.barras:
        sec = secoes.get(b.secao_id)
        if sec is not None and sec.forma == "T_nervura":
            na_nervura.update((b.no_i, b.no_j))
            pi, pj = nos[b.no_i], nos[b.no_j]
            k = 0 if abs(pj[0] - pi[0]) >= abs(pj[1] - pi[1]) else 1
            eixos_nerv[k].append((pi[1 - k], min(pi[k], pj[k]), max(pi[k], pj[k])))
    linhas: dict = defaultdict(list)
    eixo = [_linhas_comuns(nos[por_id[i].no_i][1 - k] for i in largura if (direcao[i] == "x") == (k == 0))
            for k in (0, 1)]
    for i in largura:
        k = 0 if direcao[i] == "x" else 1
        ni, nj = sorted((por_id[i].no_i, por_id[i].no_j), key=lambda n: nos[n][k])
        chave = (i in celulas, k, eixo[k][nos[por_id[i].no_i][1 - k]], round(largura[i], 6))
        linhas[chave].append((nos[ni][k], nos[nj][k], ni, nj, i))
    trechos = []                                       # [célula?, direção, coordenada, u0, u1, b, barras, nó 0, nó 1]
    for (cel, k, c, w), q in sorted(linhas.items()):
        novo = True
        for u0, u1, ni, nj, i in sorted(q):
            ult = trechos[-1] if not novo else None
            if ult is not None and (u0 - ult[4] < 1e-3 and not (cel and ni in na_nervura)
                                    or not cel and elos.get(ni, set()) & elos.get(ult[8], set())):
                ult[4], ult[8] = max(ult[4], u1), nj
                ult[6].append(i)
            else:
                trechos.append([cel, k, c, u0, u1, w, [i], ni, nj])
            novo = False
    for t in trechos:
        if not t[0] or not (t[7] in no_pilar or t[8] in no_pilar) or not eixos_nerv[t[1]]:
            continue
        faixas = [q[2] for q in trechos if not q[0] and q[1] != t[1] and q[3] - 1e-3 <= t[2] <= q[4] + 1e-3]
        perto = min(abs(e[0] - t[2]) for e in eixos_nerv[t[1]])
        lados = [e for e in eixos_nerv[t[1]] if abs(e[0] - t[2]) < perto + 1e-3]
        if t[7] in no_pilar and any(abs(f - t[3]) < t[5] for f in faixas):
            t[3] = min([t[3]] + [e[1] for e in lados if t[3] - e[1] < t[5]])
        if t[8] in no_pilar and any(abs(f - t[4]) < t[5] for f in faixas):
            t[4] = max([t[4]] + [e[2] for e in lados if e[2] - t[4] < t[5]])
    for cel, k, c, u0, u1, w, ids, _n0, _n1 in trechos:
        # a célula partida no próprio cruzamento conta a metade dele em cada trecho
        cruza = sum(q[5] * (0.5 if cel and min(abs(q[2] - u0), abs(q[2] - u1)) < 1e-3 else 1.0) for q in trechos
                    if q[1] != k and u0 - 1e-3 <= q[2] <= u1 + 1e-3 and q[3] - 1e-3 <= c <= q[4] + 1e-3)
        for i in ids:
            largura[i] = w * max(1.0 - cruza / (2.0 * (u1 - u0)), 0.5)


def _capitel_dentro_do_pilar(snap, geo, capitel: dict) -> dict:
    """D-2498: {barra: comprimento a mais (m)}. A linha do capitel que atravessa um pilar sem passar pelo nó dele é, no
    .GRE, uma barra de laje com carga também dentro do pilar (P6 e P7 do modelo de geometria: 0,60, 0,42, 0,12 e 2 × 0,03 m); no
    Estructo aquele trecho são dois elos rígidos. A carga dele (p·w do capitel) sai do resto e vai, metade para cada lado, ao
    trecho da linha encostado no pilar (a ponta de 1 cm e a barra seguinte), de onde entra no pilar como no TQS."""
    nos = geo.nos
    chega: dict = defaultdict(list)                    # nó → [(barra, direção)]
    for b in snap.barras:
        if b.id in capitel:
            pi, pj = nos[b.no_i], nos[b.no_j]
            k = 0 if abs(pj[0] - pi[0]) >= abs(pj[1] - pi[1]) else 1
            chega[b.no_i].append((b.id, k))
            chega[b.no_j].append((b.id, k))
    linha = _linhas_comuns(v for n in chega for v in nos[n][:2])
    pontas: dict = defaultdict(list)                   # (nó do pilar, direção, linha) → [(posição, barra)]
    for b in snap.barras:
        if b.tipo != "elo_rigido":
            continue
        for n, pilar in ((b.no_i, b.no_j), (b.no_j, b.no_i)):
            for bid, k in chega.get(n, ()):
                if abs(nos[n][1 - k] - nos[pilar][1 - k]) > 1e-3:
                    pontas[(pilar, k, linha[nos[n][1 - k]])].append((nos[n][k], bid))
    extra: dict = defaultdict(float)
    for (pilar, k, _c), q in sorted(pontas.items()):
        if len(q) != 2:
            continue
        (u0, b0), (u1, b1) = sorted(q)
        for u, bid in ((u0, b0), (u1, b1)):
            b = geo.barras[bid]
            longe = b.no_i if abs(nos[b.no_i][k] - u) > abs(nos[b.no_j][k] - u) else b.no_j
            trecho = [bid] + [i for i, kk in chega[longe] if i != bid and kk == k]
            comp = sum(geo.trecho(i)[2] for i in trecho)
            for i in trecho:
                extra[i] += (u1 - u0) / 2 * geo.trecho(i)[2] / comp
    return dict(extra)


def _capitel_com_o_pilar(snap, geo, capitel: dict) -> dict:
    """As larguras de carga do capitel com o trecho dentro do pilar somado à barra da ponta (`_capitel_dentro_do_pilar`)."""
    extra = _capitel_dentro_do_pilar(snap, geo, capitel) if capitel else {}
    return {i: w * (1.0 + extra[i] / geo.trecho(i)[2]) if i in extra else w for i, w in capitel.items()}


def _nervurada_tqs_aplica(projeto, edificio, laje, r, barras, chave: str) -> bool:
    """A nervurada bidirecional com o critério `chave` ligado (D-2355, D-2358); com capitéis, só com o critério
    `grelha_cargas_nervurada_capitel_tqs` (D-2417)."""
    from estructo import criterios as cr
    n = getattr(r, "nervura", None)
    if getattr(r, "tipo", "") != "Nervurada" or n is None or n.forma.tipo != "bidirecional" or not barras:
        return False
    if n.capiteis and not _capitel_tqs_ligado(projeto, edificio, laje):
        return False
    return bool(cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id,
                                 elemento=laje.id).valor)


def _fator_total_nervurada(projeto, edificio, laje) -> float:
    from estructo import criterios as cr
    return float(cr.valor_efetivo("grelha_pp_nervurada_fator_total_tqs", projeto.criterios, edificio.norma,
                                  edificio=edificio.id, elemento=laje.id).valor)


def _area_sem_pilares_ligada(projeto, edificio) -> bool:
    from estructo import criterios as cr
    return bool(cr.valor_efetivo("grelha_carga_laje_area_sem_pilares", projeto.criterios, edificio.norma,
                                 edificio=edificio.id).valor)


def _resto_com_minimo(projeto, edificio, laje, resto: float, p: float, soma_larguras: float) -> float:
    """D-2995: o resto que vai às faixas e células, nunca abaixo de p · Σ(largura de carga · comprimento)/2: cada barra maciça
    leva ao menos a metade da carga da largura dela (a outra metade é da direção perpendicular). Medido barra a barra no
    FOR0003M.GRE do TQS V25/V26 (sonda de doze nervuradas, `tools/sonda_nervurada_recortada_tqs.py`): com contorno recortado as
    nervuras, que contam até o eixo da viga, levam quase todo o total, e o total lançado passa de 1,01 · p · A.
    No peso próprio, os totais do GREFOR.LST da OBRA-8 (L110 99,06 tf, L501 126,20, L603 84,31) também passam de 1,01 · γ·V.
    `p`: carga por m² da laje maciça no caso (γ·h no peso próprio); com o critério desligado, o resto como veio."""
    from estructo import criterios as cr
    if not cr.valor_efetivo("grelha_resto_nervurada_minimo_tqs", projeto.criterios, edificio.norma,
                            edificio=edificio.id, elemento=laje.id).valor:
        return resto
    minimo = p * soma_larguras / 2.0
    return minimo if resto * p < minimo * p else resto


def _cargas_da_nervurada_tqs(projeto, edificio, snap, geo, laje, r, barras, ocorrencia, tot_laje, s):
    """VI.11z30 (D-2358): com o critério `grelha_cargas_nervurada_tqs` (padrão sim, como o TQS), as cargas por área da
    nervurada bidirecional (os casos que não são o peso próprio) vão à grelha fixas por seção, como o PP (D-2355):
    - nervura: q = p · e/2, com p a carga por m² do caso (o total da laje na área de carga) e e o intereixo;
    - as demais barras (faixas maciças de borda): o resto, uniforme, de T = f · p · A, com A a área da grelha (entre
      as faces das vigas, sem descontar os pilares, D-2357) e f = `grelha_pp_nervurada_fator_total_tqs` (1,01).
    Medido no FOR0004M.GRE do TQS V26 (obra-padrão, Piso 2, L9, Atex 610, p = 0,10 e 0,15 tf/m²): nervuras 0,030 e
    0,046 tf/m (= p · 0,6095/2), faixas 0,028 e 0,042 (= o resto de 1,01 · p · 23,52); o GREFOR.LST lança 2,38 e
    3,56 tf (1,01 · p · 23,52), contra 2,35 e 3,53 da maciça vizinha de mesma área. None sem o critério, fora da
    nervurada bidirecional, com capitéis sem o critério da D-2417 ou sem as áreas do somatório. D-2417: com capitéis, a
    barra do maciço do capitel leva p·w (`_barras_do_capitel`) e sai do resto. D-2995: o resto tem mínimo, p·b/2 em cada
    barra (`_resto_com_minimo`), e então o total lançado passa de T."""
    if not _nervurada_tqs_aplica(projeto, edificio, laje, r, barras, "grelha_cargas_nervurada_tqs"):
        return None
    casos = sorted(k[1] for k in tot_laje if k[0] == laje.id and k[1] != "PP")
    areas = getattr(s, "areas_grelha", {}).get(laje.id)
    if not casos or areas is None or not areas[0] > 0.0 or not areas[1] > 0.0:
        return None
    # tot_laje já vem na área da grelha quando a D-2357 está ligada; p é a carga por m² da laje (a área de carga)
    area = areas[1] if _area_sem_pilares_ligada(projeto, edificio) else areas[0]
    nervuras, outras = _nervuras_e_outras(snap, geo, barras)
    capitel = _barras_do_capitel(snap, geo, r, outras) if r.nervura.capiteis else {}      # D-2417
    outras = {i: c for i, c in outras.items() if i not in capitel}
    capitel = _capitel_com_o_pilar(snap, geo, capitel)                                    # D-2498
    if not outras or sum(outras.values()) <= 0.0:
        return None
    fator = _fator_total_nervurada(projeto, edificio, laje)
    larguras_resto = _larguras_do_resto(projeto, edificio, laje, snap, geo, r, outras)       # D-2421
    soma_resto = sum(larguras_resto[i] * c for i, c in outras.items()) if larguras_resto else 0.0
    if not soma_resto > 0.0:
        larguras_resto = None
    saida = []
    for caso in casos:
        origem = (ct.OrigemAnalitica(laje.id, laje.revisao, "carga", None, ocorrencia, 1,
                                     MOTIVO.get(caso, "cargas_lancadas")),)
        total = tot_laje[(laje.id, caso)]
        p = total / area
        resto = fator * total - sum(p * e / 2 * c for e, c in nervuras.values()) - \
            sum(p * w * geo.trecho(i)[2] for i, w in capitel.items())
        if larguras_resto:
            resto = _resto_com_minimo(projeto, edificio, laje, resto, p, soma_resto)
        q_resto = resto / sum(outras.values())
        if p * q_resto < 0.0:              # a faixa levaria carga ao contrário: fica a regra geral (D-59)
            return None
        fator_resto = {i: q_resto for i in outras}
        if larguras_resto:                 # D-2421: o resto pela largura de carga de cada faixa e célula
            fator_resto = {i: resto * larguras_resto[i] / soma_resto for i in outras}
        for b in barras:
            q = p * nervuras[b.id][0] / 2 if b.id in nervuras else p * capitel[b.id] if b.id in capitel else \
                fator_resto[b.id]
            saida.append(ct.CargaBarra(ct.id_curto("C", caso, b.id, laje.id, ocorrencia), caso, b.id,
                                       (0.0, 0.0, -q), origem))
    return saida


def _pp_da_nervurada_tqs(projeto, edificio, snap, geo, laje, r, barras, ocorrencia, totais, vazios, s=None):
    """VI.11z26 (D-2355): com o critério `grelha_pp_nervurada_tqs` (ligado no padrão desde 19/12/2026), o peso
    próprio da nervurada bidirecional vai às barras com carga fixa por seção, como o FOR*M.GRE do TQS V26 (obra-padrão,
    Piso 2, L9, e 10 sondas da ponte):
    - nervura (seção `T_nervura`): q = [γ·eₓ·e_y·h − (γ − γe)·V] / (eₓ·e_y) · e/2, a laje média da célula na metade do
      intereixo da seção (cada direção leva a metade; D-2358: o intereixo também na nervura de mesa mais larga junto
      da faixa de borda), com V o volume de um vazio da tabela do fabricante
      (`FormaNervura.volume_vazio`; sem ele, ou com o de outra fôrma (D-3858), o calculado, `volume_do_vazio`);
    - as demais barras (faixas maciças de borda): o resto, uniforme, de T = f · (somatório da laje com os vazios pelo
      volume da tabela), f = `grelha_pp_nervurada_fator_total_tqs` (1,01: a «carga lançada» do GREFOR.LST do TQS é
      1,010 × γ · o volume da listagem em 4 sondas de 4 a 13 módulos; origem não achada); com a D-2357 ligada, o
      volume sem descontar os cantos dos pilares (D-2358).
    - D-2417: com capitéis (critério `grelha_cargas_nervurada_capitel_tqs`), a barra do maciço do capitel leva γ·h·w,
      com w a largura de carga de `_barras_do_capitel` (0,156 tf/m = 2,5 · 0,30 · 0,2085 no FOR0003M.GRE da geometria
      especial), e sai do resto;
    - D-2995: o resto tem mínimo, γ·h·b/2 em cada barra (`_resto_com_minimo`), e então o total lançado passa de T.
    γ = peso específico do concreto armado (NBR 6120:2019, tabela 1) e γe o do enchimento. None sem o critério, fora da
    nervurada bidirecional, com capitéis sem o critério da D-2417 ou com o resto ≤ 0."""
    from estructo import criterios as cr
    from estructo.modelo import formas_nervura as fn
    n = getattr(r, "nervura", None)
    if getattr(r, "tipo", "") != "Nervurada" or n is None or n.forma.tipo != "bidirecional" \
            or (laje.id, "PP") not in totais or not barras:
        return None
    if n.capiteis and not _capitel_tqs_ligado(projeto, edificio, laje):
        return None
    if not cr.valor_efetivo("grelha_pp_nervurada_tqs", projeto.criterios, edificio.norma, edificio=edificio.id,
                            elemento=laje.id).valor:
        return None
    fator = float(cr.valor_efetivo("grelha_pp_nervurada_fator_total_tqs", projeto.criterios, edificio.norma,
                                   edificio=edificio.id, elemento=laje.id).valor)
    forma = n.forma
    v_calc = fn.volume_do_vazio(forma)
    if not v_calc or not forma.intereixo_x > 0.0 or not forma.intereixo_y > 0.0:
        return None
    v_tab = fn.volume_da_tabela(forma) or v_calc
    gama = som.peso_especifico(projeto, edificio)
    gama_vazio = gama - float(getattr(n, "peso_enchimento", 0.0) or 0.0)
    celula = forma.intereixo_x * forma.intereixo_y
    q_area = (gama * celula * float(r.espessura) - gama_vazio * v_tab) / celula
    # o somatório tira (γ − γe)·Vᵢ de cada vazio (o cortado com o volume dele); com a tabela, Vᵢ · V_tab / V_calc
    base = totais[(laje.id, "PP")] - gama_vazio * sum(v for _b, v in vazios) * (v_tab / v_calc - 1.0)
    areas = getattr(s, "areas_grelha", {}).get(laje.id) if s is not None else None
    if areas is not None and areas[1] > areas[0] > 0.0 and _area_sem_pilares_ligada(projeto, edificio):
        # D-2358: o total sem descontar os cantos dos pilares, como as outras cargas (D-2357): GREFOR.LST da
        # obra-padrão, Piso 2, L9: 11,63 tf = 1,01 · 2,5 · (23,52 · 0,30 − 49 · 0,05); com o AREA do LDF, 11,61
        base += gama * float(r.espessura) * (areas[1] - areas[0])
    total = fator * base
    larguras, outras = _nervuras_e_outras(snap, geo, barras)
    nervuras = {i: (q_area * e / 2, c) for i, (e, c) in larguras.items()}
    if n.capiteis:                     # D-2417: a barra do capitel, maciço, com γ·h na largura de carga dela
        for i, w in _capitel_com_o_pilar(snap, geo, _barras_do_capitel(snap, geo, r, outras)).items():
            nervuras[i] = (gama * float(r.espessura) * w, outras.pop(i))
    resto = total - sum(q * c for q, c in nervuras.values())
    if not outras or sum(outras.values()) <= 0.0:
        return None
    larguras_resto = _larguras_do_resto(projeto, edificio, laje, snap, geo, r, outras)       # D-2421
    soma_resto = sum(larguras_resto[i] * c for i, c in outras.items()) if larguras_resto else 0.0
    if soma_resto > 0.0:
        resto = _resto_com_minimo(projeto, edificio, laje, resto, gama * float(r.espessura), soma_resto)
    if resto <= 0.0:
        return None
    q_resto = {i: resto / sum(outras.values()) for i in outras}
    if soma_resto > 0.0:
        q_resto = {i: resto * larguras_resto[i] / soma_resto for i in outras}
    origem = (ct.OrigemAnalitica(laje.id, laje.revisao, "carga", None, ocorrencia, 1, MOTIVO["PP"]),)
    return [ct.CargaBarra(ct.id_curto("C", "PP", b.id, laje.id, ocorrencia), "PP", b.id,
                          (0.0, 0.0, -(nervuras[b.id][0] if b.id in nervuras else q_resto[b.id])), origem)
            for b in barras]


def _pp_da_viga_pela_secao(projeto, edificio, snap, pavimento_id):
    """VI.11z6 (D-2329): com o critério `cargas_viga_pp_pela_secao` (padrão sim, como o TQS), o peso próprio da viga na
    grelha é γ·bw·h por metro em cada barra deformável dela (a alma da seção da barra), como o FOR*M.GRE do TQS V26
    (obra-padrão: 0,188 tf/m = 0,15·0,50·2,5 em todas as barras de viga, também nos cruzamentos com outras vigas); com
    «não», o volume sem os encontros (somatório) espalhado pelas barras. Devolve a função (viga, barras, ocorrência) →
    cargas, ou None com o critério desligado."""
    from estructo import criterios as cr
    if not cr.valor_efetivo("cargas_viga_pp_pela_secao", projeto.criterios, edificio.norma, edificio=edificio.id).valor:
        return None
    gama = som.peso_especifico(projeto, edificio)
    area_que_pesa = _AreaQuePesa(projeto, edificio, snap)

    def cargas(viga, barras, ocorrencia):
        origem = (ct.OrigemAnalitica(viga.id, viga.revisao, "carga", None, ocorrencia, 1, MOTIVO.get("PP", "cargas_lancadas")),)
        return [ct.CargaBarra(ct.id_curto("C", "PP", b.id, viga.id, ocorrencia), "PP", b.id, (0.0, 0.0, -gama * largura * altura), origem)
                for b, largura, altura in area_que_pesa(pavimento_id, viga, barras, ocorrencia)]
    return cargas


class _AreaQuePesa:
    """(barra, bw, h) de cada barra da viga no peso próprio pela seção; na peça pré-moldada com seção de catálogo, dente ou
    capa, (barra, m², 1), com a
    área real dela e do concreto fresco que ela carrega (PRE.6d, D-2921)."""

    def __init__(self, projeto, edificio, snap):
        self.projeto, self.edificio, self.secoes = projeto, edificio, {x.id: x for x in snap.secoes}
        self._pecas: dict[tuple, dict] = {}

    def __call__(self, pavimento_id: str, viga, barras, ocorrencia: int) -> list[tuple]:
        from estructo.modelo import peso_pecas
        chave = (pavimento_id, ocorrencia)
        if chave not in self._pecas:
            self._pecas[chave] = peso_pecas.areas_do_pavimento(self.edificio, *chave, self.projeto.criterios)
        if any(b.material_id == aco.MATERIAL for b in barras):                          # MET.20b2: γ do aço sobre o do chamador
            fator = PESO_ESPECIFICO / som.peso_especifico(self.projeto, self.edificio)
            return [(b, self.secoes[b.secao_id].area * fator, 1.0) for b in barras if b.secao_id in self.secoes]
        trechos = self._pecas[chave].get(viga.id)
        saida = []
        for b in barras:
            d = dict(self.secoes[b.secao_id].dimensoes) if b.secao_id in self.secoes else {}
            bw, h = d.get("bw", d.get("b", 0.0)), d.get("h", 0.0)
            if trechos and b.origem[0].intervalo is not None:
                bw, h = peso_pecas.area_media(trechos, *b.origem[0].intervalo), 1.0
            if bw > 0 and h > 0:
                saida.append((b, bw, h))
        return saida


class _PPDoPorticoPelaSecao:
    """VI.11z7 (D-2330): o peso próprio das vigas e dos pilares no pórtico por metro pela seção de cada barra, como o
    FOR*.POR do TQS V26 (obra-padrão, caso «Peso Próprio»: FUZLL = γ·bw·h nas barras de viga, só no trecho deformável;
    FUXLL = γ·A em cada barra de pilar, de nó a nó do pórtico, com a interseção com vigas e lajes; o trecho do pilar
    abaixo da base do pórtico, dentro da fundação, não entra). Antes, o volume sem os encontros: as vigas ficavam 6 %
    abaixo do TQS (sem os cruzamentos e o trecho sobre a laje) e o 1.º lance 20 % acima (o pilar desde o topo do bloco)."""

    def __init__(self, gama: float, secoes: dict, geo, area_que_pesa):
        self.gama, self.secoes, self.geo, self.area_que_pesa = gama, secoes, geo, area_que_pesa

    def viga(self, pavimento_id, viga, barras, ocorrencia) -> list:
        origem = (ct.OrigemAnalitica(viga.id, viga.revisao, "carga", None, ocorrencia, 1,
                                     MOTIVO.get("PP", "cargas_lancadas")),)
        return [ct.CargaBarra(ct.id_curto("C", "PP", b.id, viga.id, ocorrencia), "PP", b.id,
                              (0.0, 0.0, -self.gama * largura * altura), origem)
                for b, largura, altura in self.area_que_pesa(pavimento_id, viga, barras, ocorrencia)]

    def pilar(self, pilar, barras, ocorrencia) -> list:
        origem = (ct.OrigemAnalitica(pilar.id, pilar.revisao, "carga", None, ocorrencia, 1,
                                     MOTIVO.get("PP", "cargas_lancadas")),)
        saida = []
        for b in barras:
            sec = self.secoes.get(b.secao_id)
            _a, _b, comp = self.geo.trecho(b.id)
            if sec is None or sec.area <= 0 or comp <= 0:
                continue
            gama = PESO_ESPECIFICO if b.material_id == aco.MATERIAL else self.gama
            nos = math.dist(self.geo.nos[b.no_i], self.geo.nos[b.no_j])   # de nó a nó, também com trecho rígido
            saida.append(ct.CargaBarra(ct.id_curto("C", "PP", b.id, pilar.id, ocorrencia), "PP", b.id,
                                       (0.0, 0.0, -gama * sec.area * nos / comp), origem))
        return saida


def _pp_do_portico_pela_secao(projeto, edificio, snap):
    """D-2330: com o critério `portico_pp_pela_secao` (padrão sim, como o TQS), o peso próprio das vigas e dos pilares
    no pórtico por metro pela seção (`_PPDoPorticoPelaSecao`); None com «não» (o volume sem os encontros)."""
    from estructo import criterios as cr
    if not cr.valor_efetivo("portico_pp_pela_secao", projeto.criterios, edificio.norma, edificio=edificio.id).valor:
        return None
    return _PPDoPorticoPelaSecao(som.peso_especifico(projeto, edificio), {x.id: x for x in snap.secoes},
                                 _Geometria(snap), _AreaQuePesa(projeto, edificio, snap))


def _eixo_sem_carga_no_rigido(projeto, edificio, barras, eixo_fisico: float | None = None) -> float | None:
    """VI.11e (D-2238): com o critério `cargas_viga_sem_carga_no_rigido` (padrão sim, como o TQS), o comprimento do
    eixo coberto pelas barras da viga (a soma dos intervalos), para `_distribuir` dar a densidade do eixo; None
    desliga (o total da viga inteiro no trecho deformável). VI.11z4 (D-2325): na grelha o trecho rígido dentro do
    pilar é um elo à parte, fora das barras da viga, e a soma dos intervalos dava só o trecho deformável (a densidade
    subia e a carga do rígido voltava ao vão); lá vale o eixo físico da viga inteira (`eixo_fisico`)."""
    from estructo import criterios as cr
    if not cr.valor_efetivo("cargas_viga_sem_carga_no_rigido", projeto.criterios, edificio.norma,
                            edificio=edificio.id).valor:
        return None
    eixo = sum(b.origem[0].intervalo[1] - b.origem[0].intervalo[0] for b in barras
               if b.origem[0].intervalo is not None)
    if eixo_fisico is not None and eixo > 0:
        eixo = max(eixo, eixo_fisico)
    return eixo if eixo > 0 else None


def _partes_por_intervalo(barras) -> list[tuple[str, float]]:
    """(barra, fração do total): pelo trecho do eixo físico (viga) ou da altura (pilar) que a barra cobre."""
    medidas = [(b.id, b.origem[0].intervalo[1] - b.origem[0].intervalo[0]) for b in _pelo_intervalo(barras)
               if b.origem[0].intervalo is not None]
    total = sum(m for _b, m in medidas)
    return [(b, m / total) for b, m in sorted(medidas)] if total > 0 else []


def _partes_do_pilar(snap, barras) -> list[tuple[str, float]]:
    """Como `_partes_por_intervalo`; no pilar discretizado (U.11d), as barras das lâminas de um mesmo trecho dividem o
    peso pela área de cada uma (o peso fica no centro de cada lâmina e a resultante no centroide da seção)."""
    if not any(o.motivo.startswith("lamina:") for b in barras for o in b.origem):
        return _partes_por_intervalo(barras)
    area = {s.id: s.area for s in snap.secoes}
    medidas = [(b.id, (b.origem[0].intervalo[1] - b.origem[0].intervalo[0]) * area[b.secao_id])
               for b in _pelo_intervalo(barras) if b.origem[0].intervalo is not None]
    total = sum(m for _b, m in medidas)
    return [(b, m / total) for b, m in sorted(medidas)] if total > 0 else []


def _larguras_da_malha(projeto, edificio, snap, r, barras) -> dict[str, float] | None:
    """VI.11z3 (D-2324): com o critério `cargas_laje_pela_malha` (padrão sim, como o TQS), a largura de carga de cada
    barra da laje maciça é o b da seção retangular dela (o espaçamento da malha, também na linha junto da face da viga,
    D-1085), não a largura tributária cortada na face. None desliga (a laje que não é maciça, ou o critério «não»)."""
    from estructo import criterios as cr
    if r.tipo == "Treliçada":
        return _larguras_da_malha_trelicada(projeto, edificio, snap, barras, r)
    if nervurada_uni_tqs(snap, r, barras):
        return _larguras_da_nervurada_uni(snap, barras)
    if r.tipo != "Maciça" or not cr.valor_efetivo("cargas_laje_pela_malha", projeto.criterios, edificio.norma,
                                                     edificio=edificio.id).valor:
        return None
    secoes = {s.id: dict(s.dimensoes) for s in snap.secoes}
    larguras = {}
    for b in barras:
        dims = secoes.get(b.secao_id, {})
        if "b" not in dims or "bw" in dims or not dims["b"] > 0.0:
            return None                       # seção que não é o retângulo da maciça: fica a regra da D-59
        larguras[b.id] = dims["b"]
    return larguras


def _larguras_da_malha_trelicada(projeto, edificio, snap, barras, r=None) -> dict[str, float] | None:
    """VI.11z9 (D-2332): com o critério `cargas_trelicada_pela_malha` (padrão sim, como o TQS), a largura de carga de
    cada barra da laje treliçada é a da própria seção: a vigota (`T_nervura`) leva a largura da mesa que a barra
    representa (o intereixo, ou a fração dele na vigota de borda) e a faixa maciça ou a nervura de borda (retângulo
    b × h) só o b dela, não a largura tributária até a vigota vizinha. O fator único da laje fecha a área, como na
    maciça (D-2324): FOR0004M.GRE do TQS V26, obra-padrão Piso 2, L1 e L2: vigota 0,066 tf/m e faixa de borda
    0,16 × 0,16 com 0,025 tf/m na sobrecarga (0,066 · 0,16 / 0,42). Com blocos de calha (D-2541), a mesma largura nas
    nervuras das duas direções (`_celula_com_calha`). None desliga (a regra da D-59)."""
    from estructo import criterios as cr
    if not cr.valor_efetivo("cargas_trelicada_pela_malha", projeto.criterios, edificio.norma,
                            edificio=edificio.id).valor:
        return None
    secoes = {s.id: (s.forma, dict(s.dimensoes)) for s in snap.secoes}
    larguras = {}
    celula = _celula_com_calha(r, snap, barras) if r is not None else None
    for b in barras:
        forma, dims = secoes.get(b.secao_id, ("", {}))
        if celula is not None and forma == "T_nervura":
            larguras[b.id] = celula[0] * celula[1] / (celula[0] + celula[1]) * dims["largura"] / dims["intereixo"]
        elif forma == "T_nervura" and dims.get("largura", 0.0) > 0.0:
            larguras[b.id] = dims["largura"]
        elif dims.get("b", 0.0) > 0.0 and "bw" not in dims:
            larguras[b.id] = dims["b"]
        elif forma == "T_justaposta":
            larguras[b.id] = dims["mesa"]     # D-2632: a mesa da T, ou a largura do retângulo (mesa = bw)
        else:
            return None                       # seção sem a largura: fica a regra da D-59
    return larguras


def nervurada_uni_tqs(snap, r, barras) -> bool:
    """D-2550: a malha montada é a da nervurada unidirecional do TQS (`pontas_da_unidirecional`). Lido no id da seção
    da própria grelha, para malha e cargas nunca divergirem. Não pela área: a T de borda, reduzida pela largura
    tributária, pode ter por acaso a do retângulo bw × h (0,060 · 0,36/0,60 = 0,12 · 0,30; D-2552)."""
    if getattr(r, "tipo", "") != "Nervurada":
        return False
    secoes = {x.id: x for x in snap.secoes}
    for b in barras:
        sec = secoes.get(b.secao_id)
        if sec is not None and sec.forma == "T_nervura":
            d = dict(sec.dimensoes)
            return sec.id == ct.id_da_nervura(d["largura"], d["bw_inferior"], d["bw_superior"], d["h"], d["capa"],
                                              d["intereixo"], retangulo=True)
    return False


def _larguras_da_nervurada_uni(snap, barras) -> dict[str, float] | None:
    """D-2550: a largura de carga é a da seção: bw médio na nervura, b na faixa maciça. None numa seção sem medidas."""
    secoes = {s.id: (s.forma, dict(s.dimensoes)) for s in snap.secoes}
    larguras = {}
    for b in barras:
        forma, d = secoes.get(b.secao_id, ("", {}))
        w = (d["bw_inferior"] + d["bw_superior"]) / 2 if forma == "T_nervura" else d.get("b", 0.0)
        if not w > 0.0:
            return None
        larguras[b.id] = w
    return larguras


def _faixas_da_nervurada_uni_tqs(projeto, edificio, snap, laje, partes):
    """VI.11e3e4 (D-2550): cargas da nervurada unidirecional como o FOR0003M.GRE do TQS V26 (EST-OP-LAJES-UNI2, Piso 1,
    seis lajes no PP; L1 e L2 também na permanente e na acidental, na mesma proporção). `partes` traz a fração de cada barra pela largura da
    seção, f = b·L/Σ(b·L). A faixa maciça leva f/1,01 e as nervuras, o resto do total de 1,01 (o fator da D-2355): L1,
    0,305 e 0,117 tf/m de PP; L4, 0,304 e 0,116. O 1/1,01 da faixa é leitura dos números, sem regra conhecida."""
    formas = {x.id: x.forma for x in snap.secoes}
    secao = {b.id: b.secao_id for b in snap.barras}
    fator = _fator_total_nervurada(projeto, edificio, laje)
    nervuras = sum(f for i, f in partes if formas[secao[i]] == "T_nervura")
    if nervuras > 1.0 - 1e-9:                              # peças de face a face: sem faixa, o total todo nas nervuras
        return [(i, f * fator) for i, f in partes]
    if nervuras <= 0.0:
        return partes
    k = (fator - (1.0 - nervuras) / fator) / nervuras
    return [(i, f * k if formas[secao[i]] == "T_nervura" else f / fator) for i, f in partes]


def _partes_com_macicos_uni(projeto, edificio, snap, geo, laje, r, barras):
    """VI.11e3h (D-2558): cargas da nervurada unidirecional com regiões maciças de furo ou capitel, como o FOR0003M.GRE do TQS V26.
    Cada trecho seguido de uma linha (a mesma seção) leva q ∝ b·(1 − Σb_cruz/(2L)): na área em que ele cruza as barras da
    outra direção, a carga se divide ao meio entre as duas, e nunca fica abaixo da metade. As longitudinais do capitel levam
    metade da largura das internas (também as de fora, D-2417) e não contam como cruzamento. Total: `fator` · p · A.
    Devolve [(barra, fração do total do caso)], ou None na laje sem barra curta de região maciça."""
    secoes = {s.id: (s.forma, dict(s.dimensoes)) for s in snap.secoes}
    linhas = defaultdict(list)
    for b in barras:
        forma, d = secoes[b.secao_id]
        nervura = forma == "T_nervura"
        w = (d["bw_inferior"] + d["bw_superior"]) / 2 if nervura else d["b"]
        (xa, ya, _), (xb, yb, _), comp = geo.trecho(b.id)
        if abs(ya - yb) > 1e-6 and abs(xa - xb) > 1e-6:
            return None
        k = 0 if abs(ya - yb) <= 1e-6 else 1
        u0, u1 = sorted(((xa, xb), (ya, yb))[k])
        linhas[(k, round((ya, xa)[k], 3))].append((u0, u1, w, nervura, b.id, comp))
    ks = {k for (k, _c), q in linhas.items() if any(x[3] for x in q)}
    if len(ks) != 1:
        return None
    ao_longo = ks.pop()
    trechos = []                                       # [direção, coordenada, u0, u1, b, nervura, [(barra, comprimento)]]
    for (k, c), q in sorted(linhas.items()):
        novo = True
        for u0, u1, w, nervura, i, comp in sorted(q):
            t = trechos[-1] if trechos and not novo else None
            if t and t[5] == nervura and abs(t[4] - w) < 1e-6 and u0 - t[3] < 1e-3:
                t[3] = max(t[3], u1)
                t[6].append((i, comp))
            else:
                trechos.append([k, c, u0, u1, w, nervura, [(i, comp)]])
            novo = False
    macicas = [t for t in trechos if t[0] == ao_longo and not t[5]]
    if not macicas and not any(sum(t[0] == q[0] and t[1] == q[1] for t in trechos) > 1 for q in trechos):
        return None                                    # sem furo nem capitel: a D-2550
    caixas = [(min(x for x, _y in c), min(y for _x, y in c), max(x for x, _y in c), max(y for _x, y in c))
              for c in (getattr(r.nervura, "capiteis", None) or ()) if len(c) >= 3]

    def do_capitel(t):
        """O índice do capitel em que a longitudinal maciça está (o meio dela dentro da caixa)."""
        if t[0] != ao_longo or t[5]:
            return None
        u, c = (t[2] + t[3]) / 2, t[1]
        x, y = (u, c) if ao_longo == 0 else (c, u)
        return next((j for j, (x0, y0, x1, y1) in enumerate(caixas)
                     if x0 - 1e-3 <= x <= x1 + 1e-3 and y0 - 1e-3 <= y <= y1 + 1e-3), None)
    no_capitel = [do_capitel(t) for t in trechos]
    pesos = {}
    for t, j in zip(trechos, no_capitel):
        k, c, u0, u1, w = t[:5]
        if j is not None:
            largura = max(q[4] for q, jq in zip(trechos, no_capitel) if jq == j) / 2
        else:
            cruza = sum(q[4] for q, jq in zip(trechos, no_capitel) if q[0] != k and jq is None
                        and u0 - 1e-3 <= q[1] <= u1 + 1e-3 and q[2] - 1e-3 <= c <= q[3] + 1e-3)
            largura = w * max(1.0 - cruza / (2.0 * (u1 - u0)), 0.5)
        for i, comp in t[6]:
            pesos[i] = largura * comp
    soma = sum(pesos.values())
    fator = _fator_total_nervurada(projeto, edificio, laje)
    return [(b.id, fator * pesos[b.id] / soma) for b in barras]


def _bordas_da_trelicada_tqs(projeto, edificio, snap, geo, laje, r, partes, s):
    """VI.11c2f (D-2412): com o critério `cargas_trelicada_bordas_tqs` (padrão sim) e a carga pela malha da D-2332, as
    barras retangulares da treliçada (faixa maciça e nervura de borda, travamentos) levam 1,01·p·b e as vigotas
    (`T_nervura`) o resto de 1,01·p·A, na proporção da largura × comprimento de cada uma. Sonda do TQS V25 (D-2361,
    obra-padrão, Piso 2, G = 10 e Q = 100 tf/m² só na L1 e L2): total 1,01·p·A (A entre as faces das vigas, sem
    descontar pilares), vigotas 1,0411·p·b (L1) e 1,0422 (L2), bordas 1,0078 a 1,0371; com o fator único da D-2332 o
    Estructo dava 1,0289 e 1,0312 a todas (vigotas 1,2 % abaixo), com esta regra vigotas 1,0419 e 1,0443 e bordas 1,01.
    Hipótese (não há regra que feche todos os grupos da sonda): a das vigotas, que levam ~92 % da laje.
    `partes` é a lista (barra, fração do total do caso) da D-2332; devolve a nova (soma 1,01), ou a mesma sem o critério,
    fora da treliçada ou sem a área."""
    from estructo import criterios as cr
    if getattr(r, "tipo", "") != "Treliçada" or not partes:
        return partes
    if not cr.valor_efetivo("cargas_trelicada_bordas_tqs", projeto.criterios, edificio.norma,
                            edificio=edificio.id, elemento=laje.id).valor:
        return partes
    daqui = dict(partes)
    larguras = _larguras_da_malha_trelicada(projeto, edificio, snap, [b for b in snap.barras if b.id in daqui])
    if larguras is None:
        return partes                          # sem a carga pela malha (D-2332), a regra da D-59 fica
    areas = getattr(s, "areas_grelha", {}).get(laje.id)
    if areas is None or areas[0] <= 0.0:
        return partes
    # a área a que o total do caso corresponde (p = total / área): sem os pilares com a D-2357, a de carga sem ela
    area = areas[1] if _area_sem_pilares_ligada(projeto, edificio) else areas[0]
    fator = _fator_total_nervurada(projeto, edificio, laje)
    secoes = {x.id: (x.forma, dict(x.dimensoes)) for x in snap.secoes}
    barras = {b.id: b for b in snap.barras if b.id in daqui}
    if cr.valor_efetivo("cargas_trelicada_vigotas_sem_reduzir_tqs", projeto.criterios, edificio.norma,
                        edificio=edificio.id, elemento=laje.id).valor \
            and _celula_com_calha(r, snap, list(barras.values())) is None:
        novas = _cargas_da_malha_que_sobra_tqs(geo, partes, larguras, secoes, barras, area, fator)
        if novas is not None:
            return novas
    if any(secoes.get(barras[i].secao_id, ("",))[0] == "T_justaposta" for i, _f in partes):
        # D-2632: com vigotas justapostas todas as barras levam a mesma carga por largura (EST-OP-LAJES-JUS2, seis lajes)
        soma = sum(f for _i, f in partes)
        return [(i, f * fator / soma) for i, f in partes]
    bordas, vigotas = {}, {}
    for i, f in partes:
        forma, d = secoes.get(barras[i].secao_id, ("", {}))
        if forma == "T_nervura":
            vigotas[i] = f
        else:
            bordas[i] = fator * d["b"] * geo.trecho(i)[2] / area      # 1,01·p·b·L ÷ (p·A)
    resto = fator - sum(bordas.values())
    soma_v = sum(vigotas.values())
    if soma_v <= 0.0 or resto <= 0.0:
        return partes
    novas = {**bordas, **{i: f * resto / soma_v for i, f in vigotas.items()}}
    return [(i, novas[i]) for i, _f in partes]


def _cargas_da_malha_que_sobra_tqs(geo, partes, larguras, secoes, barras, area, fator):
    """D-2947 (VI.11f4b; FOR*M.GRE de cinco obras, TQS V26): a malha da treliçada cobre mais que a laje (Σ b·L > 1,01·A).
    Com barras retangulares (travamentos, bordas, maciços, vigotas justapostas de 12 cm ou mais), o TQS não reduz as
    vigotas: elas levam p·b, e as retangulares, p·b·r, com r = (1,01·A − Σ vigotas)/Σ retangulares, no mínimo 0,5; no
    mínimo, a laje soma mais que 1,01·p·A (OBRA-10 limpa, Superior, L202, 127,18 m²: vigotas 0,147 = 0,30·0,49 tf/m,
    travamentos 0,015 = 0,30·0,10/2, total 1,069·p·A). Sem retangulares, o fator único que fecha 1,01·p·A (L204: 0,89).
    A vigota de borda leva no máximo o intereixo. Devolve as partes novas, ou None quando a malha não sobra (D-2412)."""
    vig, ret = {}, {}
    for i, _f in partes:
        forma, d = secoes.get(barras[i].secao_id, ("", {}))
        em_t = forma == "T_nervura" or (forma == "T_justaposta" and d.get("mesa", 0.0) > d.get("bw", 0.0) + 1e-9)
        b = min(larguras[i], d["intereixo"]) if forma == "T_nervura" and d.get("intereixo") else larguras[i]
        (vig if em_t else ret)[i] = b * geo.trecho(i)[2] / area
    v, q = math.fsum(vig.values()), math.fsum(ret.values())
    if not vig or v + q <= fator:
        return None
    f, r = (1.0, max(0.5, (fator - v) / q)) if q > 1e-9 else (fator / v, 0.0)
    return [(i, vig[i] * f if i in vig else ret[i] * r) for i, _f in partes]


def _partes_da_laje(geo, barras, contorno, vazios, nome, laje_id, larguras: dict[str, float] | None = None, direcoes: int = 2):
    """(barra, fração) da laje: área tributária (largura × comprimento / 2, ou inteira na malha de uma direção só) corrigida pelo fator linear que preserva a
    área e os momentos estáticos da laje (D-59). Com `larguras` (D-2324, a do TQS): o peso de cada barra é a largura da
    malha × comprimento / 2 e um fator único por laje fecha a área (FOR*.GRE do TQS V26: q = p·b/2·A/Σ(b·L/2), o mesmo
    em toda a laje)."""
    avisos = []
    area = abs(pg.area_assinada(contorno)) - sum(abs(pg.area_assinada(v)) for v in vazios)
    cx, cy = pg.centroide(contorno)
    sx, sy = abs(pg.area_assinada(contorno)) * cx, abs(pg.area_assinada(contorno)) * cy
    for v in vazios:
        a, (vx, vy) = abs(pg.area_assinada(v)), pg.centroide(v)
        sx, sy = sx - a * vx, sy - a * vy
    if area <= 0.0 or not barras:
        return [], avisos
    gx, gy = sx / area, sy / area                        # centroide da laje (referência, para condicionar)
    pesos = []
    for b in sorted(barras, key=lambda b: geo.ordem(b.id)):         # A2: a soma pela geometria, não pelo id
        (xa, ya, _), (xb, yb, _), comp = geo.trecho(b.id)
        largura = larguras[b.id] if larguras is not None else b.largura_tributaria
        pesos.append((b.id, largura * comp / direcoes, (xa + xb) / 2 - gx, (ya + yb) / 2 - gy))
    if larguras is not None:                             # D-2324: fator único da laje, como o TQS
        soma = sum(w for _i, w, _x, _y in pesos)
        return [(i, w / soma) for i, w, _x, _y in sorted(pesos)], avisos
    m = [[0.0] * 3 for _ in range(3)]
    for _i, w, x, y in pesos:
        v = (1.0, x, y)
        for r in range(3):
            for c in range(3):
                m[r][c] += w * v[r] * v[c]
    alvo = [area, 0.0, 0.0]                              # momentos em torno do centroide da laje: zero
    coef = _resolver(m, alvo)
    if coef is None:
        soma = sum(w for _i, w, _x, _y in pesos)
        coef = (area / soma, 0.0, 0.0)
        avisos.append(ct.Diagnostico("aviso", "K4-MOMENTO", f"{nome}: barras da malha alinhadas; a carga da laje "
                                     "preserva a resultante mas não o momento", laje_id))
    a, b_, c = coef
    fatores = [(i, w, a + b_ * x + c * y) for i, w, x, y in pesos]
    if any(f <= 0.0 for _i, _w, f in fatores):
        # barra carregada para cima não é conservadora: fica só a resultante (fator único), com aviso (D-59)
        soma = sum(w for _i, w, _x, _y in pesos)
        fatores = [(i, w, area / soma) for i, w, _x, _y in pesos]
        avisos.append(ct.Diagnostico("aviso", "K4-FATOR-NEGATIVO", f"{nome}: preservar o momento carregaria barras para "
                                     "cima (a malha cobre mal a laje); a carga preserva só a resultante (D-59)", laje_id))
    if any(abs(f - 1.0) > CORRECAO_GRANDE for _i, _w, f in fatores):
        avisos.append(ct.Diagnostico("aviso", "K4-CORRECAO", f"{nome}: a área tributária das barras se afasta da área "
                                     "da laje; correção linear grande para preservar resultante e momento (D-59)",
                                     laje_id))
    return [(i, w * f / area) for i, w, f in sorted(fatores)], avisos


def _distribuir_lineares(geo, laje, ocorrencia, barras, vigas, r, s: som.Somatorio,
                         diag, mais_proxima: bool = False) -> list[ct.CargaBarra]:
    """K.4d: as parcelas "linear:<n>" da laje, cada uma nas barras perto da linha dela: as da laje ou, no pedaço que
    fica sobre uma viga (dentro da largura dela), as da viga (D-111). `vigas`: barra de viga → meia largura.
    `mais_proxima` (D-2100, treliçada): cada pedaço fora das vigas vai inteiro à barra mais próxima, como o TQS."""
    saida = []
    lineares = getattr(r, "cargas_lineares", []) or []
    por_linha: dict = {}               # PG.79: a repartição só depende da linha; os casos dela (PERM, ACID) usam a mesma
    for p in s.parcelas:
        if p.elemento_id != laje.id or not p.parte.startswith("linear:") or p.total == 0.0:
            continue
        k = int(p.parte.split(":")[1])
        pontos = [tuple(map(float, q)) for q in lineares[k].pontos]
        if not barras and not vigas:
            diag.append(ct.Diagnostico("aviso", "K4-SEM-BARRA", f"{r.nome}: sem barra no modelo; {p.total:g} kN da "
                                       f"carga linear {k + 1} ({p.caso}) ficam fora do balanço", laje.id))
            continue
        if not barras:
            diag.append(ct.Diagnostico("aviso", "K4-LINHA-NA-VIGA", f"{r.nome}: sem barra de laje; a carga linear "
                                       f"{k + 1} ({p.caso}) vai inteira às barras de viga mais próximas (D-111)", laje.id))
        if k not in por_linha:
            por_linha[k] = _partes_da_linha(geo, barras, vigas, pontos, f"{r.nome}, carga linear {k + 1}", laje.id,
                                            mais_proxima=mais_proxima)
        partes, avisos = por_linha[k]
        diag += avisos
        origem = (ct.OrigemAnalitica(laje.id, laje.revisao, "carga", None, ocorrencia, 1, MOTIVO.get(p.caso, "cargas_lancadas")),)
        for barra_id, fracao, trecho in partes:
            _a, _b, comp = geo.trecho(barra_id)
            largura = comp if trecho is None else trecho[1] - trecho[0]
            saida.append(ct.CargaBarra(ct.id_curto("C", p.caso, barra_id, laje.id, p.parte, ocorrencia, *_sufixo(trecho)),
                                       p.caso, barra_id, (0.0, 0.0, -p.total * fracao / largura), origem, trecho))
    return saida


def _sufixo(trecho):
    """O trecho entra no ID só quando há (a carga de barra inteira mantém o ID de antes)."""
    return () if trecho is None else (trecho,)


def _partes_da_linha(geo, barras, vigas, pontos, nome, laje_id, mais_proxima: bool = False):
    """(barra, fração, trecho) da carga uniforme na polilinha. O pedaço sobre uma viga (dentro da largura dela) vai à
    barra de viga da grelha como carga parcial no trecho exato, projetado no eixo dela (S.3e, D-184: como o TQS, que
    lança a parede sobre a viga como carga na viga com as distâncias exatas; CT-D1, V26). O resto: pesos pela
    distância de cada pedaço às barras da laje, corrigidos pelo fator linear que preserva a resultante e os momentos
    estáticos dessa parte (D-111), trecho None. O raio é o passo da malha da laje (comprimento mediano das barras).
    `mais_proxima` (D-2100): o resto vai pedaço a pedaço à barra mais próxima, no trecho projetado (`_partes_na_mais_
    proxima`), sem espalhar."""
    total = pg.comprimento(pontos)
    das_vigas = {bid: geo.trecho(bid) for bid in vigas}
    ids = list(das_vigas)
    no_nucleo = geo.vigas_no_nucleo(vigas) if vigas and isinstance(geo, _Geometria) else None
    exatos: dict[str, list] = defaultdict(list)
    resto = []
    for (xa, ya), (xb, yb) in zip(pontos, pontos[1:]):
        lt = math.hypot(xb - xa, yb - ya)
        n = max(1, math.ceil(lt / PASSO_LINHA))
        for i in range(n):
            p0 = (xa + i / n * (xb - xa), ya + i / n * (yb - ya))
            p1 = (xa + (i + 1) / n * (xb - xa), ya + (i + 1) / n * (yb - ya))
            q = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
            sobre = no_nucleo.perto(q) if no_nucleo is not None else None
            if sobre is not None:
                sobre = [ids[i] for i in sobre]
            else:
                sobre = [bid for bid, (a, c, _l) in das_vigas.items()
                         if pg.distancia_ponto_segmento(q, a[:2], c[:2]) <= vigas[bid] + pg.TOL]
            cobertos = []                                    # partes do pedaço (0 a 1) que caem numa barra de viga
            for bid in sorted(sobre):
                a, c, comp = das_vigas[bid]
                if comp <= 0.0:
                    continue
                u = ((c[0] - a[0]) / comp, (c[1] - a[1]) / comp)
                t0 = (p0[0] - a[0]) * u[0] + (p0[1] - a[1]) * u[1]
                t1 = (p1[0] - a[0]) * u[0] + (p1[1] - a[1]) * u[1]
                if abs(t1 - t0) <= TRECHO_MINIMO:             # pedaço atravessado na viga: fica no resto
                    continue
                lo, hi = max(min(t0, t1), 0.0), min(max(t0, t1), comp)
                if hi - lo <= TRECHO_MINIMO:
                    continue
                s0, s1 = sorted(((lo - t0) / (t1 - t0), (hi - t0) / (t1 - t0)))
                for r0, r1 in _menos(s0, s1, cobertos):      # o que outra barra já levou não conta duas vezes
                    a_, b_ = sorted((t0 + r0 * (t1 - t0), t0 + r1 * (t1 - t0)))
                    if b_ - a_ <= TRECHO_MINIMO:
                        continue
                    cobertos.append((r0, r1))
                    exatos[bid].append((a_, b_, lt / n * (r1 - r0) / total))
            t = 0.0                                          # o que nenhuma barra de viga cobre vai ao resto
            for c0, c1 in sorted(cobertos):
                if c0 > t + 1e-12:
                    resto.append(_entre(p0, p1, t, c0))
                t = max(t, c1)
            if t < 1.0 - 1e-12:
                resto.append(_entre(p0, p1, t, 1.0))
    saida = []
    for bid in sorted(exatos):                               # junta os pedaços contíguos de cada barra
        partes = sorted(exatos[bid])
        lo, hi, w = partes[0]
        for a_, b_, w_ in partes[1:]:
            if a_ <= hi + 1e-9:
                hi, w = max(hi, b_), w + w_
            else:
                saida.append((bid, w, (ct.arred(lo), ct.arred(hi))))
                lo, hi, w = a_, b_, w_
        saida.append((bid, w, (ct.arred(lo), ct.arred(hi))))
    fracao_resto = 1.0 - sum(w for _b, w, _t in saida)
    if fracao_resto < -1e-9:                                 # Σ frações = 1 (S.3e): nunca criar carga
        raise RuntimeError(f"{nome}: carga linear sobre viga contada duas vezes")
    if not resto or fracao_resto <= 1e-12:
        return saida, []
    if mais_proxima:
        return saida + [(bid, f * fracao_resto, t) for bid, f, t in _partes_na_mais_proxima(geo, barras, vigas, resto)], []
    partes, avisos = _partes_espalhadas(geo, barras, vigas, resto, nome, laje_id)
    return saida + [(bid, f * fracao_resto, None) for bid, f in partes], avisos


def _partes_na_mais_proxima(geo, barras, vigas, pedacos):
    """D-2100: (barra, fração, trecho) dos pedaços da linha fora das vigas, cada um inteiro na barra mais próxima do
    meio dele (as da laje e as de viga da planta), como o TQS faz com a parede sobre a treliçada (OBRA-9 Superior,
    FOR0004MSE.GRE do V22: a parede L206 paralela às vigotas vira FCZLL só na vigota a 4,5 cm dela; a perpendicular, na
    barra que passa sob ela). O pedaço vai ao trecho da barra em que ele se projeta (paralelo: o trecho exato; de
    través: `PASSO_LINHA` em volta do ponto projetado, dentro da barra); os trechos que se tocam se juntam. A
    resultante fica exata; o momento muda só pela distância do pedaço à barra (no máximo meio intereixo)."""
    trechos = {b.id: geo.trecho(b.id) for b in barras}
    trechos.update({bid: geo.trecho(bid) for bid in vigas})
    candidatas = sorted(trechos, key=geo.ordem)
    posto = {b: k for k, b in enumerate(candidatas)}
    caixas = _caixas_dos_trechos({b: trechos[b] for b in candidatas}) if len(candidatas) > 32 else None
    total = sum(math.dist(p0, p1) for p0, p1 in pedacos)
    por_barra: dict[str, list] = defaultdict(list)
    for p0, p1 in pedacos:
        q = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
        perto = candidatas
        if caixas is not None:
            raio = 0.5
            while True:                                  # só as caixas perto; cresce até achar alguma
                perto = [b for b, _t in _perto_da_caixa(caixas, q, raio)]
                if perto or raio > 1e3:
                    break
                raio *= 4.0
            if not perto:
                perto = candidatas
        bid = min(perto, key=lambda b: (round(pg.distancia_ponto_segmento(q, trechos[b][0][:2], trechos[b][1][:2]), 9),
                                        posto[b]))
        a, c, comp = trechos[bid]
        if comp <= 0.0:
            por_barra[bid].append((None, None, math.dist(p0, p1) / total))
            continue
        u = ((c[0] - a[0]) / comp, (c[1] - a[1]) / comp)
        t0 = (p0[0] - a[0]) * u[0] + (p0[1] - a[1]) * u[1]
        t1 = (p1[0] - a[0]) * u[0] + (p1[1] - a[1]) * u[1]
        lo, hi = sorted((min(max(t0, 0.0), comp), min(max(t1, 0.0), comp)))
        if hi - lo < PASSO_LINHA:                        # de través: a largura mínima em volta do ponto projetado
            meio = min(max((lo + hi) / 2, PASSO_LINHA / 2), comp - PASSO_LINHA / 2) if comp > PASSO_LINHA else comp / 2
            lo, hi = max(meio - PASSO_LINHA / 2, 0.0), min(meio + PASSO_LINHA / 2, comp)
        por_barra[bid].append((lo, hi, math.dist(p0, p1) / total))
    saida = []
    for bid in sorted(por_barra, key=posto.get):
        partes = por_barra[bid]
        if any(lo is None for lo, _h, _w in partes):     # barra de comprimento nulo: a barra inteira
            saida.append((bid, sum(w for _l, _h, w in partes), None))
            continue
        juntos = []                                      # intervalos que se sobrepõem ou se tocam viram um (q médio)
        for lo, hi, w in sorted(partes):
            if juntos and lo <= juntos[-1][1] + 1e-9:
                juntos[-1] = [juntos[-1][0], max(juntos[-1][1], hi), juntos[-1][2] + w]
            else:
                juntos.append([lo, hi, w])
        _a, _c, comp = trechos[bid]
        for lo, hi, w in juntos:
            if lo <= 1e-9 and hi >= comp - 1e-9:
                saida.append((bid, w, None))
            else:
                saida.append((bid, w, (ct.arred(lo), ct.arred(hi))))
    return saida


def _menos(s0, s1, cobertos):
    """Partes de (s0, s1) fora da união dos intervalos `cobertos` (diferença de intervalos)."""
    partes, t = [], s0
    for c0, c1 in sorted(cobertos):
        if c1 <= t or c0 >= s1:
            continue
        if c0 > t:
            partes.append((t, c0))
        t = max(t, c1)
    if t < s1:
        partes.append((t, s1))
    return [(a, b) for a, b in partes if b - a > 1e-12]


def _entre(p0, p1, t0, t1):
    return ((p0[0] + t0 * (p1[0] - p0[0]), p0[1] + t0 * (p1[1] - p0[1])),
            (p0[0] + t1 * (p1[0] - p0[0]), p0[1] + t1 * (p1[1] - p0[1])))


def _caixas_dos_trechos(trechos: dict):
    """(itens de `trechos` na ordem, array n×4 das caixas xmin, ymin, xmax, ymax) para `_perto_da_caixa`."""
    import numpy as np
    itens = list(trechos.items())
    arr = np.array([(min(a[0], c[0]), min(a[1], c[1]), max(a[0], c[0]), max(a[1], c[1]))
                    for _b, (a, c, _l) in itens], dtype=float).reshape(-1, 4)
    return itens, arr


def _perto_da_caixa(caixas, q, raio: float) -> list:
    """Os itens cuja caixa fica a menos de `raio` (com folga relativa de 1e-9, a favor de entrar) do ponto `q`, na
    ordem. A distância à caixa nunca passa da distância ao segmento: quem fica de fora tem d ≥ raio."""
    import numpy as np
    itens, arr = caixas
    dx = np.maximum(np.maximum(arr[:, 0] - q[0], q[0] - arr[:, 2]), 0.0)
    dy = np.maximum(np.maximum(arr[:, 1] - q[1], q[1] - arr[:, 3]), 0.0)
    lim = raio * (1.0 + 1e-9) + 1e-12
    return [itens[i] for i in np.flatnonzero(dx * dx + dy * dy <= lim * lim)]


def _da_laje(geo, barras):
    """({barra: trecho}, comprimento mediano, caixas para `_perto_da_caixa` ou None) das barras de uma laje."""
    da_laje = {b.id: geo.trecho(b.id) for b in barras}
    comps = sorted(geo.trecho(b.id)[2] for b in barras)
    raio = comps[len(comps) // 2] if comps else 0.0
    return da_laje, raio, _caixas_dos_trechos(da_laje) if len(da_laje) > 32 and raio > 0.0 else None


def _partes_espalhadas(geo, barras, vigas, pedacos, nome, laje_id):
    """(barra, fração) dos pedaços da linha fora das vigas: pesos pela distância de cada pedaço às barras da laje,
    corrigidos pelo fator linear que preserva a resultante e os momentos estáticos (D-111)."""
    avisos = []
    da_laje, raio, caixas = geo.da_laje(barras) if isinstance(geo, _Geometria) else _da_laje(geo, barras)
    das_vigas = {bid: geo.trecho(bid) for bid in vigas}
    trechos = {**da_laje, **das_vigas}
    total = sum(math.dist(p0, p1) for p0, p1 in pedacos)
    pesos: dict[str, float] = defaultdict(float)
    sx = sy = 0.0
    for p0, p1 in pedacos:
        q = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
        w = math.dist(p0, p1) / total
        sx, sy = sx + w * q[0], sy + w * q[1]
        if caixas is not None:
            # PG.28 (11/12/2026): só as barras cuja caixa fica a menos do raio entram na conta da distância (as
            # outras ficariam de fora do `perto` de qualquer jeito), na ordem de antes; sem nenhuma perto, todas,
            # como antes (a mais próxima). Mesmos valores, mesma ordem das somas
            dist = {bid: pg.distancia_ponto_segmento(q, a[:2], c[:2])
                    for bid, (a, c, _l) in _perto_da_caixa(caixas, q, raio)}
            if not any(d < raio for d in dist.values()):
                dist = {bid: pg.distancia_ponto_segmento(q, a[:2], c[:2]) for bid, (a, c, _l) in da_laje.items()}
        else:
            dist = {bid: pg.distancia_ponto_segmento(q, a[:2], c[:2]) for bid, (a, c, _l) in da_laje.items()}
        if not dist:
            dist = {bid: pg.distancia_ponto_segmento(q, a[:2], c[:2]) for bid, (a, c, _l) in trechos.items()}
        perto = {bid: 1.0 - d / raio for bid, d in dist.items() if raio > 0.0 and d < raio}
        if not perto:
            perto = {min(dist, key=lambda b: (dist[b], b)): 1.0}
        soma = sum(perto.values())
        for bid, v in perto.items():
            pesos[bid] += w * v / soma
    meio = {bid: ((a[0] + c[0]) / 2 - sx, (a[1] + c[1]) / 2 - sy) for bid in pesos for a, c, _l in (trechos[bid],)}
    m = [[0.0] * 3 for _ in range(3)]
    for bid, w in pesos.items():
        v = (1.0, *meio[bid])
        for i in range(3):
            for j in range(3):
                m[i][j] += w * v[i] * v[j]
    fatores = None
    for coef in (_resolver(m, [1.0, 0.0, 0.0]), *_resolver_reduzido(m)):
        if coef is None:
            continue
        a, b_, c = coef
        tentativa = {bid: a + b_ * meio[bid][0] + c * meio[bid][1] for bid in pesos}
        if all(f > 0.0 for f in tentativa.values()) and _preserva(pesos, tentativa, meio):
            fatores = tentativa
            break
    if fatores is None:
        fatores = {bid: 1.0 for bid in pesos}
        avisos.append(ct.Diagnostico("aviso", "K4-LINHA-MOMENTO", f"{nome}: a malha perto da linha não permite "
                                     "preservar os momentos; a carga preserva só a resultante (D-111)", laje_id))
    soma = sum(w * fatores[bid] for bid, w in pesos.items())
    return [(bid, pesos[bid] * fatores[bid] / soma) for bid in sorted(pesos)], avisos


def _resolver_reduzido(m):
    """Malha degenerada (barras alinhadas numa direção, como as de uma viga): corrige só o momento possível, em x ou em
    y; o outro já sai certo quando as barras estão na própria linha. 2 × 2 sobre (1, x) e (1, y)."""
    saida = []
    for k in (1, 2):
        det = m[0][0] * m[k][k] - m[0][k] * m[k][0]
        if abs(det) <= 1e-12 * max(abs(m[0][0] * m[k][k]), 1e-300):
            continue
        a = m[k][k] / det
        b = -m[k][0] / det
        saida.append((a, b, 0.0) if k == 1 else (a, 0.0, b))
    return saida


def _preserva(pesos, fatores, meio, tol: float = 1e-9) -> bool:
    """Σ w·f = 1 e os momentos estáticos (em torno do centroide da linha) nulos, a menos de `tol`."""
    f0 = sum(w * fatores[b] for b, w in pesos.items())
    fx = sum(w * fatores[b] * meio[b][0] for b, w in pesos.items())
    fy = sum(w * fatores[b] * meio[b][1] for b, w in pesos.items())
    return abs(f0 - 1.0) <= tol and abs(fx) <= tol and abs(fy) <= tol


def _resolver(m, alvo):
    """Eliminação de Gauss com pivô parcial (3 × 3); None se singular."""
    a = [row[:] + [alvo[k]] for k, row in enumerate(m)]
    escala = max(abs(a[r][c]) for r in range(3) for c in range(3)) or 1.0
    for k in range(3):
        p = max(range(k, 3), key=lambda r: abs(a[r][k]))
        if abs(a[p][k]) <= 1e-12 * escala:
            return None
        a[k], a[p] = a[p], a[k]
        for r in range(k + 1, 3):
            f = a[r][k] / a[k][k]
            for c in range(k, 4):
                a[r][c] -= f * a[k][c]
    x = [0.0] * 3
    for k in (2, 1, 0):
        x[k] = (a[k][3] - sum(a[k][c] * x[c] for c in range(k + 1, 3))) / a[k][k]
    return tuple(x)


def _casos_com_total(totais, elemento_id) -> list[str]:
    """Os casos fixos (na ordem de sempre) e, depois, os do usuário (D-469) que têm total no elemento."""
    return [*som.CASOS, *sorted({c for e, c in totais if e == elemento_id and c not in som.CASOS})]


def _distribuir(geo, elemento, ocorrencia, partes, totais, nome, diag, eixo: float | None = None) -> list[ct.CargaBarra]:
    """`eixo` (VI.11e, D-2238): o comprimento do eixo que as barras cobrem; com ele, as cargas da viga que não são o
    peso próprio ficam com a densidade do eixo (total ÷ eixo) só no trecho deformável de cada barra, como o TQS (o
    trecho rígido da viga dentro do pilar não leva carga: FOR*.GRE, FUZLL só nas barras de material concreto). Sem
    `eixo`, o total inteiro se espalha pelo trecho deformável (anterior)."""
    saida = []
    for caso in _casos_com_total(totais, elemento.id):
        total = totais.get((elemento.id, caso), 0.0)
        if total == 0.0:
            continue
        if not partes:
            diag.append(ct.Diagnostico("aviso", "K4-SEM-BARRA", f"{nome}: sem barra no modelo; {total:g} kN de "
                                       f"{caso} ficam fora do balanço", elemento.id))
            continue
        origem = (ct.OrigemAnalitica(elemento.id, elemento.revisao, "carga", None, ocorrencia, 1, MOTIVO.get(caso, "cargas_lancadas")),)
        for barra_id, fracao in partes:
            _a, _b, comp = geo.trecho(barra_id)
            q = total / eixo if eixo and caso != "PP" else total * fracao / comp
            saida.append(ct.CargaBarra(ct.id_curto("C", caso, barra_id, elemento.id, ocorrencia), caso, barra_id,
                                       (0.0, 0.0, -q), origem))
    return saida


def _casos_do_usuario(projeto, edificio) -> dict:
    """D-469: {nome: (tipo da ação, ψ)} dos casos do usuário, com o ψ padrão dos critérios do projeto."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.modelo.casos_carga import casos_na_analise, cargas_do_edificio, caso_da_carga
    if not getattr(edificio, "casos_carga", None):
        return {}
    # os casos em uso em qualquer planta: a grelha e o pórtico têm de ter os mesmos (a transferência leva cada caso
    # da grelha ao caso de mesmo id no pórtico, S3-CASO)
    em_uso = {caso_da_carga(edificio, c).nome for _o, _d, c in cargas_do_edificio(edificio) if getattr(c, "caso", "")}
    _coef, psi = cm.coeficientes_do_projeto(projeto, edificio)
    return {nome: (cb.PERMANENTE if natureza == "Permanente" else cb.VARIAVEL, p)
            for nome, (natureza, p) in casos_na_analise(edificio, psi).items() if nome in em_uso}


def _com_cargas(snap, cargas, diag, conjunto, concentradas=(), superficie=(), usuario=None,
                excepcionais=(), nodais=(), empuxos=()) -> ct.AnalysisSnapshot:
    from estructo.analitico import empuxo_muro as em
    # PRE.6a (ADR-0022): o peso próprio (peça, laje e capa) entra antes da solidarização das vigas pré-moldadas
    articula = any(b.rotula_caso_i or b.rotula_caso_j or b.liberacoes_caso_i or b.liberacoes_caso_j for b in snap.barras)
    casos = tuple(ct.CasoAnalise(c, conjunto, "do somatório por pavimento (K.4a/K.4b)", articulado=articula and c == "PP")
                  for c in som.CASOS)
    casos += tuple(ct.CasoAnalise(nome, conjunto, "caso do usuário (D-469)", tipo, p)        # D-469, em uso
                   for nome, (tipo, p) in sorted((usuario or {}).items()))
    casos += tuple(ct.CasoAnalise(c, conjunto, "impacto em pilar, ação excepcional (D-465, D-471)", "excepcional")
                   for c in excepcionais)
    do_aterro = {g.caso for g in superficie} & set(em.CASOS)
    casos += tuple(ct.CasoAnalise(c, conjunto, "aterro do muro integrado (S.7c)") for c in em.CASOS if c in do_aterro)
    da_cortina = {n.caso for n in nodais} - do_aterro           # P.6h7b: reação das lajes da cortina travada
    casos += tuple(ct.CasoAnalise(c, conjunto, "reações das lajes da cortina travada (P.6h7b, D-685)")
                   for c in em.CASOS if c in da_cortina)
    ja = {k.id for k in casos}                          # EMP.2 (D-2274): carga de empuxo solta, permanente
    casos += tuple(ct.CasoAnalise(c, conjunto, "carga de empuxo nos pilares (EMP.2, D-2274)", "permanente")
                   for c in empuxos if c not in ja)
    juntas: dict[str, list] = defaultdict(list)
    for c in cargas:                                    # mesma barra, caso e elemento: uma carga só
        juntas[c.id].append(c)
    unicas = [replace(v[0], q=tuple(math.fsum(x.q[k] for x in v) for k in range(3))) for v in juntas.values()]   # A2: soma exata, sem depender da ordem
    diagnosticos = tuple(sorted(set(snap.diagnosticos) | set(diag),
                                key=lambda d: (d.gravidade, d.codigo, d.elemento_id, d.mensagem)))
    ordem = ct.ordem_de_cargas(snap)                    # A2: pela geometria de quem recebe, não pelo id
    extra = {"cargas_concentradas": tuple(sorted((*snap.cargas_concentradas, *concentradas), key=ordem))} \
        if concentradas else {}
    if nodais:
        extra["cargas_nodais"] = tuple(sorted((*snap.cargas_nodais, *nodais), key=ordem))
    if superficie:
        extra["cargas_de_superficie"] = tuple(sorted((*snap.cargas_de_superficie, *superficie), key=ordem))
    return ct.com_hash(replace(snap, casos=casos, cargas=tuple(sorted(unicas, key=ordem)),
                               diagnosticos=diagnosticos, **extra))
