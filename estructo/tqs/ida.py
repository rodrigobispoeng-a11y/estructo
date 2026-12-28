"""T.11b: pacote de ida Estructo → TQS. Sem Qt e sem o pacote `TQS`.

O edifício do Estructo vira um dicionário neutro (gravado em JSON) que o script de montagem
(`tools/tqs_ponte/montar_no_tqs.py`, T.11c) lê no Python de 32 bits da ponte do escritório e lança no Modelador
Estrutural pelo pacote `TQS` (`docs/inventario/TQS-PONTE-PYTHON.md`). Esta fatia não grava nada no TQS.

Regras (T.11a; dúvidas D-656 a D-658):
- Unidades do Modelador do TQS na borda: coordenadas, seções, rebaixos e trechos em cm; pé-direito em m (como o
  `TQSBuild.FloorsPlan.CreateAbove`); forças em tf, momentos em tf·m, cargas lineares em tf/m e por área em tf/m²,
  com 1 tf = 9,80665 kN (D-17, `estructo.unidades.KN_POR_TF`); ângulos em graus.
- Plantas de baixo para cima, com o pé-direito até a de baixo (convenção do TQS e do Estructo desde 26/11/2026) e as
  repetições do pavimento tipo. Classe do piso (`ICLxxx` do TQSBuild) pelo tipo do pavimento (tabela `CLASSES`).
- Pilar: seção do lance na planta a que ele chega (D-590, a mesma convenção do TQS); retangular e circular pelo centro,
  b, h e ângulo; as outras formas pelo polígono, com aviso (o lançamento delas fica para depois da sonda, D-657).
- Viga: eixo pelo centroide da seção (`solidos.eixo_no_centroide`), para não depender da convenção de sinal da
  excentricidade do TQS; viga inclinada (rampa) sai com aviso.
- Laje: ponto interno (o `CreateSlab` do TQS acha o contorno pelas vigas e pilares em volta) e o contorno, para os
  contornos auxiliares onde não houver viga; carga por área da laje inteira somada por caso; carga numa região e
  carga linear sobre a laje (parede) saem como cargas da planta.
- Casos: o permanente e o variável padrão viram «G» e «Q»; os do usuário levam o nome e a natureza.
- Demais elementos (impacto em pilar, alinhamentos de alvenaria, RPU/RTE): fora da ida, com aviso contado.
- PB.1 (05/12/2026, pedido do Eng. Rodrigo: «ponte completa nos dois sentidos, sem perda de dados»): vão também a
  CAA de projeto, os cobrimentos nominais por elemento (os do usuário, quando dados; NBR 6118 tabela 7.2), os ψ de cada
  caso do usuário (D-469), a carga da cobertura (retângulo, D-464) e a do reservatório (peso da água no círculo da
  base, D-470) como cargas por área numa região.
- PB.2 (05/12/2026): sapatas e blocos vão como fundações do TQS (`FoundationData`, pacote TQS V26; exemplos TSTMODEL1
  e TSTMODEL2), com o inverso da leitura do LDF (`importar_ldf._sapatas` e `_blocos`, D-790/D-799): sapata = base,
  topo (envoltória dos pilares + folga), excentricidade do topo, altura, rodapé e DFS; bloco = caixa do contorno,
  altura, estacas (número, diâmetro, embutimento, espaçamento, distância à face, comprimento). A viga alavanca vai
  como viga da planta, do pilar da sapata de divisa ao elemento de equilíbrio (hipóteses D-1116 e D-1117).
- PB.7 (06/12/2026, D-1175): muro de arrimo como viga-cortina com a carga de empuxo do TQS e a viga de coroamento
  da cortina de estacas (`estructo.tqs.ida_muros`); «Simula cortina» e contato com o solo das vigas.
- PB.4 (06/12/2026): o edifício, cada planta, pilar, viga e laje levam o «id» do Estructo; o TQS não os guarda, mas o
  `ida.json` fica na pasta da ida e é a base da volta (`estructo.tqs.atualizar_original`): o que o TQS mudou em relação
  a ela atualiza o edifício original.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

from estructo.analitico.pilares_nascendo import ao_lado_do_de_baixo
from estructo.geometria import poligonos as pg
from estructo.geometria import solidos
from estructo.fundacoes.blocos.mbt_tqs import lado_do_pentagono, quadrado_com_centro
from estructo.modelo.casos_carga import caso_da_carga, padrao
from estructo.modelo.elementos import (APOIOS_PILAR, NATUREZAS_CARGA, PROTENSAO_VIGA, TRABALHO_VIGA,
                                        carga_linear_da_viga, tem_desnivel_por_trecho)
from estructo.unidades import KN_POR_TF
from estructo.tqs.ldf import chave_vazio
from estructo.geometria.basicas import caixa as _caixa

FORMATO = "estructo-ida-tqs"
VERSAO = 1
CM = 100.0          # cm por m

# ICLxxx do TQSBuild (1 Fundação, 2 Subsolo, 3 Térreo, 4 Mezanino, 6 Primeiro, 7 Tipo, 8 Cobertura, 9 Ático);
# Garagem como Subsolo, Sobressolo como Primeiro, Penthouse e Outro como Tipo, Barrilete, Casa de Máquinas e
# Reservatório como Ático: hipótese (D-658), o TQS só usa a classe para títulos e critérios por classe
CLASSES = {"Fundação": 1, "Subsolo": 2, "Garagem": 2, "Térreo": 3, "Mezanino": 4, "Sobressolo": 6, "Primeiro": 6,
           "Tipo": 7, "Penthouse": 7, "Outro": 7, "Cobertura": 8, "Ático": 9, "Barrilete": 9, "Casa de Máquinas": 9,
           "Reservatório": 9}
CLASSE_PADRAO = 7

UNIDADES = {"coordenada": "cm", "secao": "cm", "pe_direito": "m", "forca": "tf", "momento": "tf·m",
            "carga_linear": "tf/m", "carga_area": "tf/m²", "angulo": "°", "fck": "MPa"}

FORA_DA_FATIA = ("impactos_pilar", "alinhamentos_alvenaria", "rpus", "rtes", "cabos_laje",
                 "linhas_cotagem_cabos")
FCK_MINIMO_CAA_TQS = 35.0       # MPa: menor fck de vigas e lajes que o TQS V26 aceita com CAA III e IV (rodada PB.1)
FCK_MAXIMO_VIGAS_LAJES_TQS = 50.0   # MPa: maior fck de vigas e lajes com que o TQS V26.8 grava o edifício (D-3685)
LADOS_RESERVATORIO = 24          # polígono inscrito que leva a carga do reservatório (mesma área do círculo, abaixo)
# cobrimentos por elemento (NBR 6118:2023, tabela 7.2 e nota d; `estructo.normas.durabilidade_6118`)
ELEMENTOS_COBRIMENTO = ("laje", "viga/pilar", "em contato com o solo", "pilar junto à fundação")


def _cm(v: float) -> float:
    return round(float(v) * CM, 4)


def _xy(p) -> list[float]:
    return [_cm(p[0]), _cm(p[1])]


def _tf(v: float) -> float:
    return round(float(v) / KN_POR_TF, 6)


def nome_do_caso(edificio, carga) -> str:
    """«G», «Q» ou o nome do caso do usuário (D-460); id desconhecido cai no padrão da natureza."""
    caso = caso_da_carga(edificio, carga)
    if not caso.id:
        return "G" if caso.natureza == NATUREZAS_CARGA[0] else "Q"
    return caso.nome


class _Parcela:
    """Parcela de uma carga pontual (D-462) no formato que `caso_da_carga` lê."""
    def __init__(self, caso: str, natureza: str):
        self.caso, self.natureza = caso, natureza


def ponto_interno(poligono) -> tuple[float, float]:
    """Ponto no interior do polígono simples: o centroide quando ele cai dentro; senão, o meio do maior intervalo
    interno de uma horizontal (meia altura, depois quartos e oitavos)."""
    pts = [tuple(map(float, p)) for p in poligono]
    c = pg.centroide(pts)
    if pg.ponto_no_poligono(c, pts) == pg.DENTRO:
        return c
    ys = [p[1] for p in pts]
    y0, y1 = min(ys), max(ys)
    for frac in (0.5, 0.25, 0.75, 0.125, 0.375, 0.625, 0.875):
        y = y0 + frac * (y1 - y0)
        xs = sorted(x1 + (y - a) * (x2 - x1) / (b - a)
                    for (x1, a), (x2, b) in zip(pts, pts[1:] + pts[:1]) if (a > y) != (b > y))
        pares = [(xs[k], xs[k + 1]) for k in range(0, len(xs) - 1, 2)]
        if pares:
            xa, xb = max(pares, key=lambda par: par[1] - par[0])
            p = ((xa + xb) / 2, y)
            if pg.ponto_no_poligono(p, pts) == pg.DENTRO:
                return p
    raise ValueError("polígono sem interior")


def _transicao_tqs(v, transicao: set[str]) -> int | None:
    """D-1624: «Considerar como viga de transição» do TQS (`BeamBond.transferGirder`: 0 pela geometria, 1 sim, 2 não);
    `transicao` = ids das vigas que o Estructo enrijece inteiras. Medido na OBRA-9 (rodada D-1623): o TQS V26 «pela
    geometria» só enrijece o vão em que o pilar nasce, e com «sim» a viga inteira, como o V22 da obra de origem. Sem
    marca: None (pela geometria)."""
    if getattr(v, "transicao", "") == "Nunca":
        return 2
    return 1 if v.id in transicao else None


def _vigas_inteiras_de_transicao(projeto, edificio) -> set[str]:
    """D-2994: ids das vigas que vão com «sim»: as «Sempre», a que segura um tirante e, com o critério «Viga inteira»
    (obra do V22), também as que recebem um pilar que nasce nelas. Com «Só o vão», essas vão pela geometria, que no V26
    dá o mesmo vão."""
    from estructo import criterios as cr
    from estructo.analitico import pilares_nascendo as pn
    if projeto is None:
        extensao = cr.POR_CHAVE["portico_transicao_extensao"].padrao
    else:
        extensao = cr.valor_efetivo("portico_transicao_extensao", projeto.criterios, edificio.norma, edificio=edificio.id).valor
    inteiras = {vid for (vid, _k), vaos in pn.trechos_de_transicao(edificio).items() if vaos is None or extensao == pn.VIGA_INTEIRA}
    # D-1624: sem a viga em que um tirante nasce (pendurada, não transição: a obra de origem não a enrijecia, rodada R3F) e
    # com a viga que o segura em cima
    sempre = {v.id for p in edificio.pavimentos for v in p.vigas if getattr(v, "transicao", "") == "Sempre"}
    return (inteiras - (_vigas_dos_tirantes(edificio, "base") - sempre)) | _vigas_dos_tirantes(edificio, "topo")


def _vigas_dos_tirantes(edificio, ponta: str) -> set[str]:
    """D-1624: as vigas em que um pilar tirante morre («topo») ou nasce («base»); ver
    `pilares_nascendo.vigas_dos_tirantes` (D-1847: também os de tração e compressão)."""
    from estructo.analitico.pilares_nascendo import vigas_dos_tirantes
    return vigas_dos_tirantes(edificio, ponta)


def _articulacoes_da_viga(v) -> list[dict[str, Any]]:
    """AT.2 (D-2293): as articulações em trecho da viga (`Viga.articulacoes`) e o engaste parcial das pontas (D-2010,
    `fixidez_inicio`/`_fim`, a flexão da ponta) para a ida: abscissa s em cm ao longo do eixo, lado e os 4 fatores. A
    montagem os grava no nó do TQS (`BeamNode.GetRestraint`, rodadas EST-ART-…)."""
    from estructo.analitico import articulacao
    saida = []
    for a in getattr(v, "articulacoes", None) or []:
        if isinstance(a, dict) and articulacao.articulada(a):
            saida.append({"s": _cm(float(a.get("s", 0.0))), "lado": a.get("lado", "inicio"),
                          **dict(zip(articulacao.RESTRICOES, articulacao.fatores(a)))})
    total = sum(math.dist(p, q) for p, q in zip(v.pontos, v.pontos[1:]))
    for f, s, lado in ((getattr(v, "fixidez_inicio", 0.0), 0.0, "inicio"),
                       (getattr(v, "fixidez_fim", 0.0), total, "fim")):
        if f and 0.0 < f < 1.0 and not any(abs(x["s"] - _cm(s)) < 1.0 and x["lado"] == lado for x in saida):
            saida.append({"s": _cm(s), "lado": lado, "flexao": float(f), "flexao_lateral": 1.0, "torcao": 1.0,
                          "translacao": 1.0})
    return sorted(saida, key=lambda x: (x["s"], x["lado"] != "fim"))


def _rpus(pav) -> list[dict]:
    """VI.11b2: dados das RPUs para o editor de lajes protendidas do TQS (cm). A API do TQS não as cria na montagem; quem
    as lança é `tools/tqs_ponte/editor_protendidas.py`, com o pavimento já marcado como protendido."""
    return [{"nome": r.nome, "pontos": [_xy(p) for p in r.pontos], "largura": _cm(r.largura), "direcao": r.direcao,
             "alinhamento": r.alinhamento, "borda_esquerda": r.borda_esquerda, "borda_direita": r.borda_direita,
             "ancoragem": r.ancoragem, "cabos": int(r.numero_cabos), "cordoalhas_por_cabo": int(r.cordoalhas_por_cabo),
             "bitola": float(r.bitola), "perda_estimada": round(100.0 * float(r.perda_estimada), 4),
             "cp_superior": _cm(r.cobrimento_superior), "cp_inferior": _cm(r.cobrimento_inferior)}
            for r in getattr(pav, "rpus", ()) or () if len(r.pontos) >= 2]


def _planta(edificio, pav, nomes: dict[str, str], avisos: list[str], projeto=None,
            transicao: set[str] = frozenset()) -> dict[str, Any]:
    vigas = []
    nome_viga = {v.id: v.nome for v in pav.vigas}
    for v in pav.vigas:
        eixo = solidos.eixo_no_centroide(v.pontos, v.b, v.alinhamento, v.excentricidade)
        # D-798 (T.4f2) e PB.5: seção e DFS de cada trecho vão na chave «trechos» (um por segmento do eixo, cm); a
        # viga inclinada (rampa) leva o DFS do ponto final em «dfs_fim» (cm). A montagem os lança pela API do TQS
        # (`tools/tqs_ponte/montar_no_tqs.py`, hipóteses D-1172)
        trechos = []
        if tem_desnivel_por_trecho(v) or getattr(v, "secoes_trecho", None):
            from estructo.modelo.elementos import dfs_do_trecho, excentricidade_do_trecho
            por = {t["trecho"]: t for t in v.secoes_trecho or [] if isinstance(t, dict) and "trecho" in t}
            centro = solidos.deslocamento_do_centroide(v.b, v.alinhamento, v.excentricidade)
            for i in range(max(len(v.pontos) - 1, 1)):
                t = por.get(i, {})
                # D-2927: do eixo que vai ao TQS (o centroide da viga) ao centro do trecho, positivo à direita como o «EXC»
                exc = _cm(centro - solidos.deslocamento_do_centroide(float(t.get("b", v.b)), v.alinhamento, excentricidade_do_trecho(v, i)))
                trechos.append({"trecho": i, "b": _cm(float(t.get("b", v.b))), "h": _cm(float(t.get("h", v.h))),
                                "dfs": _cm(dfs_do_trecho(v, i)), **({"exc": exc} if exc else {}),
                                # D-1622: inércia própria do trecho (BeamInertia do trecho no TQS), cm como no LDF
                                **({"inercia": dict(t["inercia"])} if t.get("inercia") else {})})
        cargas = []
        for c in v.cargas:
            # D-1017: a carga por área da viga vai ao TQS como linear (valor × b), que é o que o LDF da viga aceita
            cargas.append({"caso": nome_do_caso(edificio, c), "valor": _tf(carga_linear_da_viga(c, v)),
                           "trecho": None if c.trecho is None else [_cm(c.trecho[0]), _cm(c.trecho[1])]})
        vigas.append({"id": v.id, "nome": v.nome, "pontos": [_xy(p) for p in eixo], "b": _cm(v.b), "h": _cm(v.h),
                      "dfs": _cm(v.dfs), "nivel_auxiliar": v.nivel_auxiliar, "trabalho": v.trabalho,
                      "sem_peso_proprio": v.sem_peso_proprio, "cargas": cargas,
                      # PB.7 (D-1175): «Simula cortina» e em contato com o solo, como o TQS (BeamDetailing)
                      **({"cortina": True} if getattr(v, "simula_cortina", False) else {}),
                      **({"solo": True} if getattr(v, "ambiente", "") == "Solo" else {}),
                      # PB.8b (D-1252): divisores da inércia (BeamInertia) e «de compatibilização» (BeamDetailing)
                      **({"divisor_torcao": v.divisor_torcao} if v.divisor_torcao else {}),
                      **({"divisor_flexao": v.divisor_flexao} if v.divisor_flexao else {}),
                      **({"compat": True} if v.detalhar == "Como viga de compatibilização" else {}),
                      # D-1624: viga de transição (`BeamBond.transferGirder`), pela regra do Estructo
                      # VI.11b2: `BeamDetailing.prestressed` e a interface com o V-PRO
                      **({"protendida": True}
                         if getattr(v, "protensao", PROTENSAO_VIGA[0]) != PROTENSAO_VIGA[0] else {}),
                      **({"transicao": t} if (t := _transicao_tqs(v, transicao)) else {}),
                      # J.2c: vigas em que esta se apoia, escolhidas pelo usuário (cruzamentos no TQS, D-990)
                      "apoios": [nome_viga[i] for i in getattr(v, "apoios", ()) if i in nome_viga],
                      **({"trechos": trechos} if trechos else {}),
                      **({"articulacoes": arts} if (arts := _articulacoes_da_viga(v)) else {}),
                      **({"dfs_fim": _cm(v.dfs_fim)} if v.dfs_fim is not None else {})})
    lajes, cargas_planta = [], []
    estacas_enviadas: set[str] = set()
    for laje in pav.lajes:
        if len(laje.contorno) < 3:
            avisos.append(f"{pav.nome}, {laje.nome}: laje sem contorno fica fora")
            continue
        nervura = _nervura(laje) if laje.tipo == "Nervurada" and laje.nervura is not None else None
        espessura = _cm(laje.espessura)
        if nervura is not None:
            _vazios_fora_dos_pilares(edificio, pav, laje, nervura, avisos)
            espessura = _forma_generica(pav, laje, nervura, espessura, avisos)
        if laje.tipo == "Treliçada" and laje.nervura is not None:
            nervura = _trelicada(edificio, pav, laje, avisos)           # blocos já recortados nos pilares
        if laje.tipo != "Maciça" and nervura is None:
            avisos.append(f"{pav.nome}, {laje.nome}: laje {laje.tipo.lower()} sai como maciça de {_cm(laje.espessura):g} cm")
        por_caso: dict[str, float] = {}
        for c in laje.cargas:
            caso = nome_do_caso(edificio, c)
            if c.regiao:
                cargas_planta.append({"tipo": "area", "caso": caso, "valor": _tf(c.valor),
                                      "poligono": [_xy(p) for p in c.regiao]})
            else:
                por_caso[caso] = round(por_caso.get(caso, 0.0) + _tf(c.valor), 6)
        for c in laje.cargas_lineares:
            cargas_planta.append({"tipo": "linear", "caso": nome_do_caso(edificio, c), "valor": _tf(c.valor),
                                  "pontos": [_xy(p) for p in c.pontos]})
        lajes.append({"id": laje.id, "nome": laje.nome, "tipo": laje.tipo, "ponto": _xy(ponto_interno(laje.contorno)),
                      "contorno": [_xy(p) for p in laje.contorno], "espessura": espessura,
                      "rebaixo": _cm(laje.rebaixo), "nivel_auxiliar": laje.nivel_auxiliar, "cargas": por_caso,
                      # rodadas de validação (29/11/2026, parte 2 do edifício de teste): furos e nervura
                      "furos": [[_xy(p) for p in f] for f in laje.furos if len(f) >= 3],
                      **({"nervura": nervura} if nervura is not None else {}),
                      # VI.11e (D-2460): capitéis da maciça lisa com a espessura própria (CreateDropPanel)
                      **({"capiteis_macica": [[_xy(p) for p in c] for c in laje.capiteis_macica if len(c) >= 3],
                          "espessura_capitel": _cm(laje.espessura_capitel)}
                         if nervura is None and laje.espessura_capitel > 0 and laje.capiteis_macica else {}),
                      # BE.1/BE.2 (D-2090, D-2093): laje sobre base elástica, BEL k, kx, ky (tf/m por nó da malha)
                      **({"base_elastica": bel} if (bel := _base_elastica(edificio, projeto, pav, laje, avisos))
                         else {})})
        if laje.estacas and bel:
            if ests := _estacas_do_radier(edificio, projeto, pav, laje, avisos, estacas_enviadas):
                lajes[-1]["estacas"] = ests
        elif laje.estacas:
            avisos.append(f"{pav.nome}, {laje.nome}: as {len(laje.estacas)} estacas não vão ao TQS, porque a laje não está sobre base elástica (D-2853)")
    # PB.8e (D-1256, rodada 1): a API só cria carga concentrada por ponto; o TQS não a liga ao pilar «NAS COMPAT» (sai
    # CON da viga de apoio, só no caso G) e, na OBRA-2, a CON da V802 no nó do P108 derrubou o FXEXTME. Fica no Estructo
    nascem = _pilares_que_nascem_em_viga(edificio, pav)
    for c in pav.cargas_pontuais:
        sobre = next((n for n, pol in nascem if pg.ponto_no_poligono(tuple(c.ponto), pol) != pg.FORA), None)
        if sobre is not None:
            avisos.append(f"{pav.nome}, carga {c.nome}: no pilar {sobre}, que nasce em viga nesta planta; o TQS a "
                          "pendura no nó da viga e o FXEXTME para (rodadas EST-PB8-O6, EST-PB8E): fica no Estructo "
                          "(D-1178, D-1256)")
            continue
        for natureza, valores in ((NATUREZAS_CARGA[0], c.permanente), (NATUREZAS_CARGA[1], c.variavel)):
            if not any(abs(x) > 0 for x in valores):
                continue
            nome = nome_do_caso(edificio, _Parcela(c.caso(natureza), natureza))
            cargas_planta.append({"tipo": "concentrada", "caso": nome, "nome": c.nome, "ponto": _xy(c.ponto),
                                  "fx": _tf(valores[0]), "fy": _tf(valores[1]), "fz": _tf(valores[2]),
                                  "mx": _tf(valores[3]), "my": _tf(valores[4])})
    for c in getattr(pav, "cargas_cobertura", ()) or ():
        # D-464: kN/m² na projeção horizontal sobre o retângulo; cada parcela no seu caso
        if len(c.pontos) < 3:
            continue
        for natureza, valor in ((NATUREZAS_CARGA[0], c.permanente), (NATUREZAS_CARGA[1], c.variavel)):
            if abs(valor) > 0:
                caso = getattr(c, "caso_permanente" if natureza == NATUREZAS_CARGA[0] else "caso_variavel", "")
                cargas_planta.append({"tipo": "area", "caso": nome_do_caso(edificio, _Parcela(caso, natureza)),
                                      "valor": _tf(valor), "nome": c.nome, "poligono": [_xy(p) for p in c.pontos]})
    for c in getattr(pav, "cargas_reservatorio", ()) or ():
        if not c.pontos or c.diametro <= 0:
            continue
        cargas_planta.append({"tipo": "area", "caso": nome_do_caso(edificio, _Parcela(c.caso_id, c.natureza)),
                              "valor": _tf(_pressao_reservatorio(c)), "nome": c.nome,
                              "poligono": _circulo(c.pontos[0], c.diametro)})
    _area_fora_das_lajes(pav, cargas_planta, avisos)
    fundacoes = _fundacoes(edificio, pav, avisos)
    vigas += _vigas_alavanca(edificio, pav, avisos)
    aberturas = _aberturas(pav, avisos)
    furos_viga = _furos_viga(pav, avisos)
    # PB.7 (D-1175): muros como viga-cortina (o empuxo entra em `pacote`, com as cotas de todas as plantas) e a viga de
    # coroamento das cortinas de estacas
    from estructo.tqs import ida_muros
    muros = _muros_com_apoio(edificio, pav, ida_muros.muros_da_planta(pav, avisos), avisos)
    cortinas = ida_muros.cortinas_da_planta(pav, avisos)
    empuxos = ida_muros.cargas_empuxo_da_planta(edificio, pav, avisos)       # EMP.1 (D-2274)
    for lista in FORA_DA_FATIA:
        n = len(getattr(pav, lista, ()) or ())
        if n:
            avisos.append(f"{pav.nome}: {n} {lista.replace('_', ' ')} fora desta fatia da ida")
    # PB.8e (D-1257, rodadas EST-PB8E2/E3 da OBRA-3): qualquer fck de vigas e lajes por planta diferente do fck do
    # edifício (SetFloorPlanConcreteStrength, em qualquer ordem) derrubou o FXEXTME; igual ao do edifício é redundante,
    # e o original não tem fck por planta. Vai só o do edifício; o da planta que difere fica no Estructo, com aviso
    fck_planta = edificio.fck_do_pavimento(pav)
    if abs(fck_planta - edificio.fck) > 1e-6:
        avisos.append(f"{pav.nome}: vigas e lajes em C{fck_planta:g} na planta e C{edificio.fck:g} no edifício; o fck "
                      f"por planta fica no Estructo e no TQS a planta vai com o do edifício (o FXEXTME parou com "
                      f"ele, D-1257)")
    return {"id": pav.id, "nome": pav.nome, "tipo": pav.tipo, "classe": CLASSES.get(pav.tipo, CLASSE_PADRAO),
            "pe_direito": round(float(pav.pe_direito), 4), "repeticoes": int(pav.repeticoes),
            "pe_direito_estructo": round(float(pav.pe_direito), 4),
            "cota": round(float(pav.cota), 4),
            "fck": None, "fck_estructo": fck_planta, "fck_pilares": edificio.fck_do_pavimento(pav, pilares=True),
            "vigas": vigas, "lajes": lajes, "cargas": cargas_planta, "fundacoes": fundacoes,
            **({"aberturas": aberturas} if aberturas else {}), **({"furos_viga": furos_viga} if furos_viga else {}),
            **({"muros": muros} if muros else {}), **({"cortinas": cortinas} if cortinas else {}),
            **({"empuxos": empuxos} if empuxos else {}),
            **({"redutor_sobrecarga": r} if (r := _redutor_sobrecarga(edificio, projeto, pav)) else {}),
            **({"acoes_indiretas": a} if (a := _acoes_indiretas(pav)) else {}),
            **({"niveis_auxiliares": niveis} if (niveis := _niveis_auxiliares(pav)) else {}),
            **({"protendido": True, "rpus": rpus} if (rpus := _rpus(pav)) else {})}


def _acoes_indiretas(pav) -> dict:
    """TR.3 (D-2741): {temperatura, temperatura2: [uniforme, face de cima − de baixo], retracao: módulo} em °C, só os
    casos com valor; no TQS, os dados «Avançado» do pavimento (planta inteira)."""
    from estructo.analitico import temperatura as tp
    v = tp.variacoes(pav)
    saida = {chave: [round(x, 3) for x in v[caso]]
             for chave, caso in (("temperatura", tp.TEMPERATURA_1), ("temperatura2", tp.TEMPERATURA_2)) if caso in v}
    if tp.RETRACAO in v:
        saida["retracao"] = round(-v[tp.RETRACAO][0], 3)
    return saida


def _redutor_sobrecarga(edificio, projeto, pav) -> float:
    """VI.11d3 (D-2450): a fração reduzida da carga variável do pavimento nos pilares e fundações
    (`Pavimento.redutor_sobrecarga`, caso «Variável reduzida», D-2079), só quando o Estructo a usa (critério
    `cargas_reducao_sobrecarga` ligado); 0 = sem redução. No TQS vai a cada piso do pavimento (SetLiveLoadReduction)."""
    r = getattr(pav, "redutor_sobrecarga", None)
    if not r or projeto is None:
        return 0.0
    from estructo.analitico import sobrecarga_reduzida
    return round(float(r), 4) if sobrecarga_reduzida.ligado(projeto, edificio) else 0.0


def _base_elastica(edificio, projeto, pav, laje, avisos: list[str]) -> list[float] | None:
    """BE.2 (D-2093): «BEL k, kx, ky» da laje sobre base elástica no pacote (tf/m por nó da malha), ou None. O TQS só
    guarda a mola por nó (`SlabGrid.elstBaseTzSpring`; a ajuda do TQS manda converter a rigidez por área em valor por
    nó pelo espaçamento das barras da grelha de lajes). Com kv no Estructo (digitado, pela tensão admissível ou pelo
    NSPT, BE.4/D-2092), k = kv × s², s = `grelha_espacamento_macica`: a área de influência de um nó interno da malha,
    como a grelha do Estructo faz em cada nó (`grelha.area_de_influencia`); kx, ky vão como estão."""
    k = float(getattr(laje, "base_elastica", 0.0) or 0.0)
    kx, ky = (float(x) for x in (list(getattr(laje, "base_elastica_horizontal", None) or ()) + [0.0, 0.0])[:2])
    from estructo.fundacoes import kv_nspt
    pede_kv = kv_nspt.pede_crv(laje)
    if pede_kv:
        from estructo import criterios as cr
        from estructo.modelo import desnivel_do_nivel

        def p(chave):
            return cr.valor_efetivo(chave, projeto.criterios if projeto is not None else (), edificio.norma,
                                    edificio=edificio.id, pavimento=pav.id).valor
        inst = next((i for i in edificio.instancias() if i.pavimento_id == pav.id), None)
        z = (inst.cota if inst is not None else 0.0) - desnivel_do_nivel(pav, getattr(laje, "nivel_auxiliar", 0))
        res = kv_nspt.kv_da_laje(edificio, laje, z, p("grelha_base_elastica_correlacao_kv"),
                                 p("grelha_base_elastica_faixa_nspt"), float(p("grelha_base_elastica_prof_nspt")),
                                 p("grelha_base_elastica_tensao_nspt"))
        if isinstance(res, kv_nspt.KvLaje):
            s = float(p("grelha_espacamento_macica"))
            k = res.kv * s * s
            avisos.append(f"{pav.nome}, {laje.nome}: base elástica com kv {res.kv:g} kN/m³ ({res.origem}) vai ao TQS "
                          f"como mola de {_tf(k):g} tf/m por nó (kv × {s:g}² m², malha da grelha; D-2093)")
        elif res == kv_nspt.SEM_SONDAGEM:
            avisos.append(f"{pav.nome}, {laje.nome}: kv pelo NSPT pedido, mas não há sondagem com leitura abaixo da "
                          "laje" + ("; vai a mola por nó digitada (D-2093)" if k > 0.0 else
                                    "; a laje vai ao TQS sem base elástica (D-2093)"))
    if k <= 0.0:
        return None
    return [_tf(k), _tf(kx), _tf(ky)]


def _estacas_do_radier(edificio, projeto, pav, laje, avisos: list[str], enviadas: set[str]) -> list[dict[str, Any]]:
    """SE.5g (D-2853): as estacas do radier para o comando «Inserir estacas» do Modelador (Lajes, Radier), em cm e tf/m: posição, diâmetro,
    comprimento, altura dentro da laje e molas na cabeça [Z, X, Y] (0 = «Não»), as mesmas da análise do Estructo. `enviadas`: ids já
    postos em outra parte da laje (a ida divide a laje nas vigas, D-510). Sem `projeto` (a volta, que só compara a geometria) as molas pela
    sondagem não são calculadas e vão None."""
    from estructo.criterios import valor_efetivo
    from estructo.fundacoes import radier_estacas as res
    from estructo.modelo import desnivel_do_nivel
    minhas = [e for e in laje.estacas if e.id not in enviadas and pg.ponto_no_poligono((e.x, e.y), laje.contorno) != pg.FORA]
    if not minhas:
        return []
    onde = f"{pav.nome}, {laje.nome}"
    molas = {e.id: (e.mola_vertical, e.mola_horizontal) if e.mola_vertical else None for e in minhas}
    comprimentos = {e.id: e.comprimento for e in minhas}
    if projeto is not None and None in molas.values():
        try:
            cargas, aviso = _cargas_das_estacas(edificio, projeto, pav)
            calculadas = res.do_radier(projeto, edificio, pav, laje, float(pav.cota) - desnivel_do_nivel(pav, laje.nivel_auxiliar), cargas)
        except ValueError as erro:
            avisos.append(f"{onde}: as {len(minhas)} estacas do radier não vão ao TQS, por falta das molas ({erro}); insira-as lá (Lajes, "
                          "Radier; D-2853)")
            return []
        if aviso:
            avisos.append(f"{onde}: {aviso}")
        molas |= {e.id: (e.kv, e.kh) for e in calculadas if e.id in molas}
        comprimentos |= {e.id: e.comprimento for e in calculadas if e.id in molas and e.comprimento}
        avisos.append(f"{onde}: as molas das estacas pela sondagem vão ao TQS como valores na cabeça de cada uma; sem o SISEs, o TQS mantém a "
                      "inércia reduzida das lajes no radier, e o Estructo usa a bruta (D-2851, D-2853)")
    if any(e.engastada for e in minhas):
        avisos.append(f"{onde}: a estaca do radier no TQS só tem molas de translação; as de cabeça engastada vão sem a rigidez ao giro (D-2853)")
    padrao = float(valor_efetivo("estacas_comprimento", projeto.criterios if projeto is not None else (), edificio.norma,
                                 edificio=edificio.id, pavimento=pav.id, elemento=laje.id).valor)
    enviadas |= {e.id for e in minhas}
    return [{"id": e.id, "nome": e.nome, "ponto": _xy((e.x, e.y)), "diametro": _cm(e.diametro), "comprimento": _cm(comprimentos[e.id] or padrao),
             "embutimento": _cm(e.embutimento),
             "molas": None if molas[e.id] is None else [_tf(molas[e.id][0]), _tf(molas[e.id][1]), _tf(molas[e.id][1])]} for e in minhas]


def _cargas_das_estacas(edificio, projeto, pav) -> tuple[dict[str, float], str]:
    """({id: kN com que a mola pela sondagem é calculada}, aviso), as da análise (D-2850): no Modelo VI, do pórtico; no IV, da grelha."""
    from estructo.fundacoes import radier_estacas as res
    if edificio.modelo_estrutural != "VI":
        return res.cargas_na_grelha(projeto, edificio, pav.id, 1)
    from estructo.aplicacoes import pilares_do_modelo as pm
    try:
        return res.cargas_usadas(pm.portico_resolvido(projeto, edificio, "estacas do radier", extras=False)[0]), ""
    except (ValueError, KeyError, ZeroDivisionError, IndexError) as erro:
        return {}, f"molas das estacas pela carga admissível, sem a carga de cada uma no radier ({str(erro)[:120]})"


def _pe_direito_pelas_cotas(plantas: list[dict], avisos: list[str]) -> None:
    """PB.8 (rodada EST-PB8-MODELO, 06/12/2026; D-1177). O pé-direito do TQS é a distância até a planta de baixo
    (`FloorsPlan.CreateAbove`); o Estructo usa a mesma convenção desde 26/11/2026, mas o campo pode não conferir com as
    cotas (o edifício-modelo guarda o pé-direito antigo, até a de cima: Fundação −1,00 com 1,00, Térreo 0,00 com 3,00),
    e o TQS monta as cotas só pelos pés-direitos. Vai ao TQS:
    - na planta mais baixa, 0: o TQS V26 não grava o edifício (`SaveAs` ≠ 0, sem mensagem) com outro valor nela
      (sondas EST-PB8-SONDAA…H: Fundação 1,00 falha, 0 grava; nome, classe e as outras plantas não mudam nada);
    - nas outras, a distância pela cota até a última repetição da de baixo; na que se repete, o espaçamento das
      repetições (o TQS tem um pé-direito só por planta), com aviso se a primeira repetição fica a outra distância.
    O valor do Estructo que não confere fica nele e sai no balanço; a volta compara pelo mesmo pacote dos dois lados."""
    ordem = sorted(plantas, key=lambda p: p["cota"])
    for k, p in enumerate(ordem):
        if k == 0:
            pd = 0.0
        else:
            b = ordem[k - 1]
            ultima = b["cota"] + b["pe_direito_estructo"] * (max(b["repeticoes"], 1) - 1)
            vao = round(p["cota"] - ultima, 4)
            pd = p["pe_direito"] if p["repeticoes"] > 1 else vao
            if p["repeticoes"] > 1 and abs(vao - pd) > 1e-6:
                avisos.append(f"{p['nome']}: a 1ª repetição fica {vao:g} m acima de {b['nome']} e as demais a "
                              f"{pd:g} m; o TQS tem um pé-direito só por planta e vai {pd:g} m (as cotas de cima andam "
                              f"{pd - vao:+g} m no TQS; D-1177)")
        if abs(pd - p["pe_direito"]) > 1e-6 and not (p["repeticoes"] > 1 and k > 0):
            avisos.append(f"{p['nome']}: pé-direito {p['pe_direito']:g} m não confere com as cotas; vai ao TQS "
                          f"{pd:g} m{' (planta mais baixa: o TQS só grava com 0)' if k == 0 else ' pela cota'}; "
                          "o valor do Estructo fica nele (D-1177)")
        p["pe_direito"] = pd
    for p in plantas:
        p.pop("pe_direito_estructo", None)


def _niveis_auxiliares(pav) -> list[dict[str, Any]]:
    """PB.6: os níveis auxiliares da planta (K.9a, D-112) como os pisos auxiliares do TQS (PAX), desnível em cm,
    positivo para baixo (o «rebaixo» do TQS, `FloorsPlan.SetAuxiliaryFloorUnderneath`, em m; hipótese D-1174)."""
    return [{"numero": n.numero, "desnivel": _cm(n.desnivel), "nome": n.nome}
            for n in sorted(getattr(pav, "niveis_auxiliares", ()) or (), key=lambda n: n.numero)
            if isinstance(n.numero, int) and n.numero > 0]


TOL_SOBRE_VIGA = 0.01      # m: a ponta da escada sobre a viga, como na grelha do Estructo (`analitico.cargas`)


def _escadas(edificio, projeto, plantas: list[dict], avisos: list[str]) -> None:
    """PB.6 (D-1174): a escada no TQS. A API do TQS V26 só cria laje plana (`CreateSlab` fixa irampa = iescada = 0 e
    não há cota por vértice; leitura do pacote tqs-3.0.23, 06/12/2026): o lance não vai como laje inclinada. Vai o que
    o Estructo usa na análise (K.9b2, D-114, `analitico.escadas`): a metade do peso próprio e das cargas de cada caso
    em cada ponta, como carga linear na largura do lance, na planta (ou piso auxiliar) da cota da ponta. Sobre uma viga
    dessa planta, a carga vai na viga, com o trecho ao longo do eixo e a marca «escada» (a volta a reconhece e não a
    copia para a viga do original); senão, como carga linear da planta. O peso próprio entra no «G» (o TQS não vê o
    lance). A escada inteira vai em «escadas» da planta, para a volta e o balanço."""
    from estructo.analitico import escadas as ae
    from estructo.cargas import somatorios as som
    from estructo.modelo import Obra, Projeto
    from estructo.modelo import escadas as esc
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo.casos_carga import casos_do_edificio
    if not any(getattr(p, "escadas", None) for p in edificio.pavimentos):
        return
    projeto = projeto or Projeto(obra=Obra(edificio.nome), edificios=[edificio])
    gama = som.peso_especifico(projeto, edificio)
    por_id = {p["id"]: p for p in plantas}
    nomes_viga = {v.id: v.nome for pav in edificio.pavimentos for v in pav.vigas}
    for pav in edificio.pavimentos:
        for e in getattr(pav, "escadas", ()) or ():
            por_id[pav.id].setdefault("escadas", []).append(
                {"id": e.id, "nome": e.nome, "tipo": e.tipo, "pontos": [_xy(q) for q in e.pontos],
                 "largura": _cm(e.largura), "espessura": _cm(e.espessura), "espelho": _cm(e.espelho),
                 "piso": _cm(e.piso), "desnivel_inicio": _cm(e.desnivel_inicio), "desnivel_fim": _cm(e.desnivel_fim),
                 "apoios": [{"elemento": nomes_viga.get(a.elemento_id, ""), "tipo": a.tipo, "extremo": a.extremo}
                            for a in e.apoios]})
            avisos.append(f"{pav.nome}, escada {e.nome}: " + (
                f"a API do TQS V26 não cria escada {esc.eg.rotulo(e.tipo)}; vai a reação vertical de cada apoio, como carga "
                "linear, sem o empuxo horizontal nem os momentos (D-2801)" if esc.muda_de_direcao(e) else
                "a API do TQS V26 não cria lance inclinado; vão a metade do peso e das cargas em cada ponta, como carga "
                "linear (D-114, D-1174)"))
    nome_caso = {c.id: c.nome for c in casos_do_edificio(edificio) if c.id}
    totais: dict[str, dict[tuple[str, str], float]] = {}
    for pav in edificio.pavimentos:
        if getattr(pav, "escadas", None):
            s = som.Somatorio(pav.id, 1)
            som._escadas(pav, pav.id, 1, gama, s, edificio, som.escada_na_area_inclinada(projeto, edificio))
            for parc in s.parcelas:
                caso = {"PP": "G", "Permanente": "G", "Variável": "Q"}.get(parc.caso) or nome_caso.get(parc.caso, "G")
                chave = (caso, "PP" if parc.caso == "PP" else "carga")
                t = totais.setdefault(parc.elemento_id, {})
                t[chave] = t.get(chave, 0.0) + parc.total
    pavs = {p.id: p for p in edificio.pavimentos}
    # BOT.4 (D-1428): na ida o patamar solto vai como laje (o TQS o apoia nos lances); as pontas ficam com a metade
    for ponta in ae.pontas(edificio, pelos_patamares=False):
        if ponta.ocorrencia != 1:
            continue                       # o TQS repete a planta: uma ocorrência só
        if ponta.grelha is None:
            avisos.append(f"{ponta.nome}: nenhuma planta nem nível auxiliar na cota do {ponta.ponta}; "
                          f"{'a reação dele' if ponta.especial else 'a metade do lance'} fica fora da ida (D-1174)")
            continue
        alvo_id, _k, nivel = ponta.grelha
        alvo, pav_alvo = por_id[alvo_id], pavs[alvo_id]
        a, b = ponta.pontos
        largura = math.dist(a, b)
        if largura <= 0:
            continue
        meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        viga = None
        for v in pav_alvo.vigas:
            if v.nivel_auxiliar != nivel or abs(v.dfs) > 0.05:       # o topo da viga no nível da grelha da ponta
                continue
            eixo = solidos.eixo_no_centroide(v.pontos, v.b, v.alinhamento, v.excentricidade)
            if min(pg.distancia_ponto_segmento(meio, p, q) for p, q in zip(eixo, eixo[1:])) <= v.b / 2 + TOL_SOBRE_VIGA:
                viga = (v, eixo)
                break
        trecho = None
        if viga is not None:
            s0, s1 = sorted(_abscissa(viga[1], q) for q in (a, b))
            # rodada EST-PB6B: ponta oblíqua à viga (E2 sobre a VP diagonal) projeta um trecho menor que a largura; a
            # carga por metro vai pelo comprimento do trecho, para o total da meia escada ficar o mesmo
            trecho = (s0, s1) if s1 - s0 > 0.01 else None
            if trecho is None:
                viga = None
        fatores = dict.fromkeys(("PP", "carga"), 0.5)
        if ponta.especial:                 # K.9d4: a fração vertical da análise em cascas, uma do peso, outra das cargas
            from estructo.escadas_especiais import no_modelo as nm
            r = pt.ler(next(x for x in pavs[ponta.pavimento_id].escadas if x.id == ponta.escada_id), ponta.pavimento_id, 1)
            fatores = {k: -v[ponta.ponta].forca[2] for k, v in nm.reacoes(r).items()}
        parcelas: dict[str, float] = {}
        for (caso, parte), total in totais.get(ponta.escada_id, {}).items():
            parcelas[caso] = parcelas.get(caso, 0.0) + total * fatores[parte]
        for caso, total in parcelas.items():
            valor = _tf(total / (largura if trecho is None else trecho[1] - trecho[0]))
            if not valor:
                continue
            if viga is not None:
                v, eixo = viga
                s0, s1 = trecho
                destino = next(x for x in alvo["vigas"] if x["id"] == v.id)
                destino["cargas"].append({"caso": caso, "valor": valor, "trecho": [_cm(s0), _cm(s1)],
                                          "escada": ponta.nome})
            else:
                alvo["cargas"].append({"tipo": "linear", "caso": caso, "valor": valor, "pontos": [_xy(a), _xy(b)],
                                       "escada": ponta.nome, **({"nivel_auxiliar": nivel} if nivel else {})})


def _abscissa(eixo, ponto) -> float:
    """m ao longo da polilinha até a projeção do ponto (o trecho mais perto)."""
    melhor, acum, s = math.inf, 0.0, 0.0
    for p, q in zip(eixo, eixo[1:]):
        L = math.dist(p, q)
        t = 0.0 if L == 0 else max(0.0, min(1.0, ((ponto[0] - p[0]) * (q[0] - p[0]) + (ponto[1] - p[1]) * (q[1] - p[1]))
                                            / (L * L)))
        d = math.dist(ponto, (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
        if d < melhor:
            melhor, s = d, acum + t * L
        acum += L
    return s


def _aberturas(pav, avisos: list[str]) -> list[dict[str, Any]]:
    """PB.5: abertura da laje (shaft ou furo em laje, H.1) pelo contorno (cm), com o nome da laje que a hospeda. No
    TQS as duas viram furo de laje (`CreateSlabOpening`); o tipo vai no pacote para a volta saber o que era."""
    nome_laje = {lj.id: lj.nome for lj in pav.lajes}
    saida = []
    for a in getattr(pav, "aberturas", ()) or ():
        if len(a.contorno) < 3:
            avisos.append(f"{pav.nome}, abertura {a.nome}: sem contorno; fica fora da ida")
            continue
        saida.append({"id": a.id, "nome": a.nome, "laje": nome_laje.get(a.laje_id, ""), "tipo": a.tipo,
                      "contorno": [_xy(p) for p in a.contorno]})
    return saida


def furo_na_viga(viga, furo) -> dict[str, float] | None:
    """Furo de viga (J.3b) nas medidas do TQS, cm: centro em planta sobre o eixo do centroide (o TQS põe o furo pelo
    centro em planta no eixo da viga, `CreateBeamOpening(viga, x, y)`), largura ao longo da viga, altura e a distância
    do TOPO da viga ao topo do furo (`FuroViga.profundidade_topo`, D-49), com o h do trecho onde o furo cai (D-411).
    A `posicao` é medida na linha lançada (`ponto_na_viga`) e o ponto vai ao eixo do centroide pela normal do trecho.
    None se a posição passa do eixo."""
    from estructo.modelo.elementos import ponto_na_viga, trecho_em, trechos_ao_longo
    achado = ponto_na_viga(viga, float(furo.posicao))
    if achado is None:
        return None
    (x, y), (ux, uy) = achado
    a, b = solidos.eixo_no_centroide([(x - ux, y - uy), (x + ux, y + uy)], viga.b, viga.alinhamento,
                                     viga.excentricidade)[:2]
    centro = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    _b, h, _d = trecho_em(trechos_ao_longo(viga), float(furo.posicao))
    alt = furo.altura_efetiva()
    return {"centro": _xy(centro), "largura": _cm(furo.largura), "altura": _cm(alt),
            "topo": _cm(furo.profundidade_topo(h)), "h_viga": _cm(h)}


def _furos_viga(pav, avisos: list[str]) -> list[dict[str, Any]]:
    """PB.5: furo horizontal de viga (J.3b) com a viga, a posição ao longo dela e as medidas do TQS (`furo_na_viga`)."""
    vigas = {v.id: v for v in pav.vigas}
    saida = []
    for f in getattr(pav, "furos_viga", ()) or ():
        v = vigas.get(f.viga_id)
        med = furo_na_viga(v, f) if v is not None else None
        if med is None:
            avisos.append(f"{pav.nome}, furo {f.nome}: sem viga ou fora do eixo dela; fica fora da ida")
            continue
        if med["topo"] < -1e-6 or med["topo"] + med["altura"] > med["h_viga"] + 1e-6:
            avisos.append(f"{pav.nome}, furo {f.nome}: furo fora da altura da viga {v.nome} (topo a {med['topo']:g} cm, "
                          f"altura {med['altura']:g}, h {med['h_viga']:g}); fica fora da ida")
            continue
        saida.append({"id": f.id, "nome": f.nome, "viga": v.nome, "posicao": _cm(f.posicao), "formato": f.formato,
                      "referencia": f.referencia, "distancia": _cm(f.distancia), **med})
    return saida


TOL_RETANGULO = 1e-3     # m: contorno que difere da caixa envolvente mais que isso não é retângulo
TOL_CENTRO = 0.01        # m: bloco com o centro a mais que isso do centro dos pilares é excêntrico


def _local(p, origem, angulo: float) -> tuple[float, float]:
    """Ponto da planta no sistema local (origem, x girado de `angulo` rad anti-horário)."""
    c, s = math.cos(angulo), math.sin(angulo)
    dx, dy = p[0] - origem[0], p[1] - origem[1]
    return (c * dx + s * dy, -s * dx + c * dy)


def _planta_de(p, origem, angulo: float) -> tuple[float, float]:
    c, s = math.cos(angulo), math.sin(angulo)
    return (origem[0] + c * p[0] - s * p[1], origem[1] + s * p[0] + c * p[1])


def _retangular(contorno) -> bool:
    x0, y0, x1, y1 = _caixa(contorno)
    return abs(abs(pg.area_assinada(list(contorno))) - (x1 - x0) * (y1 - y0)) <= TOL_RETANGULO * max(x1 - x0, y1 - y0)


def _pilares_no_local(edificio, ids, origem, angulo: float, avisos: list[str] | None = None, rotulo: str = ""):
    """Nomes, caixa (no sistema local do elemento) e seção do «pilar» da fundação no TQS dos pilares que nascem nele, no
    lance mais baixo. O `FoundationData` não tem ângulo: a sapata ou o bloco gira com a seção do «pilar» da fundação,
    então o ângulo da seção é sempre o do elemento. Seção: a caixa dos pilares no sistema local (exata para um pilar
    retangular alinhado com o elemento a menos de 90°); pilar circular só sai circular com o elemento a 0° (o TQS não
    gira seção circular); os demais casos saem pela caixa, com aviso (D-1116)."""
    por_id = {p.id: p for p in edificio.pilares}
    pils, pts = [], []
    for i in ids:
        pil = por_id.get(i)
        if pil is None or not pil.lances:
            continue
        pils.append(pil)
        pts += [_local(q, origem, angulo) for q in solidos.contorno_do_pilar(pil, pil.lances[0])]
    if not pts:
        return [], None, None
    caixa = _caixa(pts)
    graus = round(math.degrees(angulo), 6)
    secao = ("R", _cm(caixa[2] - caixa[0]), _cm(caixa[3] - caixa[1]), graus)
    if len(pils) == 1:
        pil, lc = pils[0], pils[0].lances[0]
        simples = not lc.poligono and not pil.inclinado
        if simples and pil.forma == "Circular":
            if abs(math.sin(angulo)) < 1e-9 and math.cos(angulo) > 0:
                secao = ("C", _cm(lc.b), _cm(lc.b), 0.0)
            else:
                secao = ("R", _cm(lc.b), _cm(lc.b), graus)
                if avisos is not None:
                    avisos.append(f"{rotulo}: pilar {pil.nome} circular vai como quadrado {_cm(lc.b):g} × "
                                  f"{_cm(lc.b):g} no «pilar» da fundação, para a fundação girar {graus:g}° (D-1116)")
        elif not (simples and pil.forma == "Retangular" and abs(math.sin(2 * (pil.angulo - angulo))) < 1e-9):
            if avisos is not None:
                avisos.append(f"{rotulo}: pilar {pil.nome} não alinhado com o elemento vai pela caixa "
                              f"{secao[1]:g} × {secao[2]:g} no «pilar» da fundação (D-1116)")
    return [p.nome for p in pils], caixa, secao


def _angulo_simetrico(b):
    """PB.8b (D-1251): o bloco `b` descrito num ângulo múltiplo de 90° com a mesma geometria em planta, quando o arranjo
    é simétrico (`_no_angulo`). Devolve a cópia ou None."""
    if not b.estacas or abs(math.sin(2 * b.angulo)) < 1e-9:
        return None
    for k in range(4):
        if (alt := _no_angulo(b, k * math.pi / 2)) is not None:
            return alt
    return None


def _no_angulo(b, theta: float):
    """O bloco `b` descrito no ângulo `theta` (rad) com a mesma geometria em planta, quando o arranjo é simétrico:
    girar as estacas e o contorno locais de δ = ângulo − θ em torno do centro das estacas c devolve os mesmos
    conjuntos. Com origem' = origem + R(ângulo)·c − R(θ)·c, cada ponto local l vai ao mesmo ponto da planta
    (R(θ)·R(δ) = R(ângulo)). Devolve a cópia (estacas e contorno locais inalterados) ou None (PB.8b, D-1251; PB.8d,
    ANG do TQS, D-1255)."""
    import dataclasses
    if not b.estacas:
        return None
    n = len(b.estacas)
    c = (sum(e.x for e in b.estacas) / n, sum(e.y for e in b.estacas) / n)

    def girar(q, d):
        x, y = q[0] - c[0], q[1] - c[1]
        return (c[0] + x * math.cos(d) - y * math.sin(d), c[1] + x * math.sin(d) + y * math.cos(d))

    def mesmo(a, g, tol=1e-3):
        return len(a) == len(g) and all(any(math.dist(p, q) <= tol for q in g) for p in a)

    pts = [(e.x, e.y) for e in b.estacas]
    d = b.angulo - theta
    if not (mesmo([girar(p, d) for p in pts], pts) and mesmo([girar(p, d) for p in b.contorno], b.contorno)):
        return None
    ca, sa, ct, st = math.cos(b.angulo), math.sin(b.angulo), math.cos(theta), math.sin(theta)
    origem = (b.origem[0] + ca * c[0] - sa * c[1] - (ct * c[0] - st * c[1]),
              b.origem[1] + sa * c[0] + ca * c[1] - (st * c[0] + ct * c[1]))
    return dataclasses.replace(b, angulo=theta, origem=origem)


def _pela_caixa(edificio, ids, angulo: float) -> bool:
    """PB.8b (rodada EST-PB8B-OBRA-1N, B18): um só pilar, nem circular nem retangular alinhado com o elemento, vai
    pela caixa no «pilar» da fundação (`_pilares_no_local`). O LDF do original guarda esse caso como pilar fictício
    («FUNDACAO 1 1 40.0 30.0», a caixa do L do P18 no sistema do bloco); sem o fictício o FXEXTME parou na fundação."""
    por_id = {p.id: p for p in edificio.pilares}
    pils = [por_id[i] for i in ids if i in por_id and por_id[i].lances]
    if len(pils) != 1:
        return False
    pil, lc = pils[0], pils[0].lances[0]
    simples = not lc.poligono and not pil.inclinado
    if simples and pil.forma == "Circular":
        return False
    return not (simples and pil.forma == "Retangular" and abs(math.sin(2 * (pil.angulo - angulo))) < 1e-9)


def _circular_sem_ficticio(edificio, s) -> bool:
    """D-3686 (rodada EST-OP-CAR-F1): sapata sob um só pilar circular, sem o fictício lido de um LDF. Sem o pilar fictício o
    FXEXTME para na fundação; com ele, no quadrado D × D, o edifício processa inteiro. O pilar segue circular nas plantas."""
    if len(s.pilares) != 1 or (getattr(s, "dados_tqs", None) or {}).get("ficticio"):
        return False
    pil = next((p for p in edificio.pilares if p.id == s.pilares[0]), None)
    return pil is not None and pil.forma == "Circular"


def _face(estacas, contorno) -> float:
    """Menor distância do eixo de uma estaca às faces do contorno do bloco (sistema local). PB.8b (rodada
    EST-PB8B-OBRA-1N, B18 triangular): pela caixa envolvente saía 38,92 cm, e o original tem DisF 35 (a distância às
    faces inclinadas do bloco triangular); o TQS refaz o contorno pela DisF. No contorno retangular as duas coincidem."""
    lados = list(zip(contorno, contorno[1:] + contorno[:1]))

    def dist(px, py, a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = max(0.0, min(1.0, ((px - a[0]) * dx + (py - a[1]) * dy) / (dx * dx + dy * dy or 1.0)))
        return math.hypot(px - a[0] - t * dx, py - a[1] - t * dy)
    return min(dist(e.x, e.y, a, b) for e in estacas for a, b in lados)


def _dim_ficticio(edificio, ids, secao) -> list[float]:
    """PB.8c (LDF do original nas OBRA-1/2/3): a seção do pilar fictício do `FoundationData` vai nos eixos do PILAR
    (B × H da seção, sem girar: S1 da OBRA-3 «0 0 19.0 30.0» com o P1 R 19/30 a 270° na sapata a 270°; B2 da OBRA-1
    «19.0 30.0» com o P2 R 19/30 a 270° no bloco a 360°). Com um pilar retangular alinhado com o elemento vai B × H;
    nos outros casos (vários pilares, pela caixa), a caixa no sistema do elemento (`secao`)."""
    por_id = {p.id: p for p in edificio.pilares}
    pils = [por_id[i] for i in ids if i in por_id and por_id[i].lances]
    if len(pils) == 1:
        pil, lc = pils[0], pils[0].lances[0]
        if not lc.poligono and not pil.inclinado and pil.forma == "Retangular":
            return [_cm(lc.b), _cm(lc.h)]
    return [secao[1], secao[2]]


def _ficticio_tqs(el, ficticio: bool, dim: list[float]) -> dict[str, Any]:
    """PB.8c: o pilar fictício que vai ao TQS ([0|1, dx, dy], cm). O lido do LDF (`dados_tqs`) volta como estava; o
    elemento que passou a precisar de fictício no Estructo (vários pilares, pela caixa) vai com o calculado."""
    lido = (getattr(el, "dados_tqs", None) or {}).get("ficticio")
    if lido and (lido[0] or not ficticio):
        return {"ficticio_tqs": [int(lido[0]), float(lido[1]), float(lido[2])]}
    return {"ficticio_tqs": [1 if ficticio else 0, dim[0], dim[1]]}


def _poligonal_girado(edificio, ids, angulo: float) -> str:
    """PB.8 (rodada EST-PB8-OBRA-1 R7, D-1178): nome do pilar poligonal que nasce num elemento girado fora de múltiplo
    de 90°. O «pilar» da fundação vai pela caixa no sistema do elemento (D-1116) e não coincide com o polígono do
    lance de cima; no TQS o FXEXTME parou no pavimento de fundação até o bloco sair. Vazio se não há."""
    if abs(math.sin(2 * angulo)) < 1e-9:
        return ""
    por_id = {p.id: p for p in edificio.pilares}
    for i in ids:
        pil = por_id.get(i)
        if pil is not None and pil.lances and pil.lances[0].poligono:
            return pil.nome
    return ""


def _so_no_estructo(pav, el, campos: dict[str, Any], avisos: list[str]) -> None:
    """Aviso dos dados próprios do elemento que o TQS não guarda por fundação (ficam só no Estructo)."""
    ficam = [nome for nome, valor in campos.items() if valor not in (None, {}, [], "")]
    if ficam:
        avisos.append(f"{pav.nome}, {el}: {', '.join(ficam)} {'ficam' if len(ficam) > 1 else 'fica'} só no Estructo "
                      "(o TQS usa os critérios gerais das fundações)")


def _recebem_pilar(edificio) -> set[str]:
    """Ids dos pilares em que nasce outro pilar (o de cima nasce em «pilar ou fundação» na planta onde o de baixo morre,
    com o centro dentro da seção dele): o P2 da OBRA-3, onde nasce o P103 (D-1253)."""
    from estructo.modelo.elementos import APOIOS_PILAR
    saida = set()
    for pil in edificio.pilares:
        if pil.nasce_em != APOIOS_PILAR[-1] or not pil.lances:
            continue
        cont = solidos.contorno_do_pilar(pil, pil.lances[0])
        c = (sum(q[0] for q in cont) / len(cont), sum(q[1] for q in cont) / len(cont))
        for sup in edificio.pilares:
            if sup is pil or sup.morre_pavimento_id != pil.nasce_pavimento_id or not sup.lances:
                continue
            if pg.ponto_no_poligono(c, solidos.contorno_do_pilar(sup, sup.lances[-1])) != pg.FORA:
                saida.add(sup.id)
    return saida


def _ident_fundacao(el, nomes: list[str], sem_numero: bool = False) -> dict[str, Any]:
    """PB.8d (D-1255): número do «pilar» da fundação no TQS e a ordem dos pilares que nascem nela. O lido do LDF
    (`dados_tqs`: «P8116» da OBRA-2, que não segue a regra) volta como estava; sem ele, a regra dos originais: 8000 +
    o menor número dos pilares que nascem nela (P8020 sob P20/P21/P25/P26, P8901 sob o P901). A ordem dos RP lida
    volta enquanto os pilares forem os mesmos (o nó da fundação é o do 1º: P25 no bloco de 4 pilares da OBRA-1).
    `sem_numero` (fundação sob um pilar em que nasce outro pilar): o TQS numera. Rodadas EST-PB8D-O3-*: com o número
    fixo nessa fundação (o S2 sob o P2, onde nasce o P103) e treliçadas na obra, o FXEXTME da 03-COBERTURA parava e a
    V304 perdia o nó no P103; sem o número só nela, o lote foi até o fim e o TQS deu o mesmo P8002 do original."""
    lido = getattr(el, "dados_tqs", None) or {}
    numero = None if sem_numero else lido.get("numero")
    if numero is None and not sem_numero:
        nums = [int(m.group(1)) for n in nomes if (m := re.fullmatch(r"P(\d+)", n or ""))]
        numero = 8000 + min(nums) if nums and len(nums) == len(nomes) and min(nums) < 1000 else None
    rp = lido.get("rp")
    return {**({"numero_tqs": int(numero)} if numero else {}),
            **({"ordem_rp": list(rp)} if rp and sorted(rp) == sorted(nomes) else {})}


def _fundacoes(edificio, pav, avisos: list[str]) -> list[dict[str, Any]]:
    """PB.2: sapatas e blocos da planta como fundações do TQS (cm, graus). O elemento do TQS é um «pilar» de fundação
    (`CreateFoundation`) inserido no centro dos pilares que nascem nele, com a seção deles (`_pilares_no_local`); o pilar
    de cima nasce em «pilar ou fundação» (`pacote`). Hipóteses D-1116 e D-1117 a conferir na rodada."""
    saida = []
    fck_fund = edificio.fck_fundacoes
    recebem = _recebem_pilar(edificio)
    for s in getattr(pav, "sapatas", ()) or ():
        if s.tipo == "Corrida" or not s.pilares:
            avisos.append(f"{pav.nome}, sapata {s.nome}: {s.tipo.lower()} sem pilar não tem fundação equivalente na "
                          "API do TQS; fica fora da ida (lance à mão)")
            continue
        if len(s.contorno) < 3 or not _retangular(s.contorno):
            avisos.append(f"{pav.nome}, sapata {s.nome}: base não retangular fica fora da ida (o TQS só lança base "
                          "retangular)")
            continue
        nomes, caixa, secao = _pilares_no_local(edificio, s.pilares, s.origem, s.angulo, avisos,
                                                f"{pav.nome}, sapata {s.nome}")
        if caixa is None:
            avisos.append(f"{pav.nome}, sapata {s.nome}: sem a seção dos pilares; fica fora da ida")
            continue
        bx0, by0, bx1, by1 = _caixa(s.contorno)
        px0, py0, px1, py1 = caixa
        topo_c = ((px0 + px1) / 2, (py0 + py1) / 2)          # centro do topo (o ponto de inserção no TQS), local
        base_c = ((bx0 + bx1) / 2, (by0 + by1) / 2)
        # D-790 corrigida na T.10j (aceite do G11T, sapatas a 180° com ExcX 33 na FOR0002): a excentricidade do TQS é a
        # do pilar (colar) em relação ao centro da sapata, no sistema local, portanto exc = topo − base (a PB.2 mandava
        # base − topo; a rodada EST-PB7E, com a importação da T.10j, devolveu o sinal trocado)
        centro = _planta_de(topo_c, s.origem, s.angulo)
        if len(nomes) > 1:
            avisos.append(f"{pav.nome}, sapata {s.nome}: associada vai com um pilar fictício na envoltória de "
                          f"{', '.join(nomes)}; confira no TQS (D-1116)")
        _so_no_estructo(pav, f"sapata {s.nome}", {
            f"fck C{s.fck:g}" if s.fck else "fck": s.fck if s.fck and s.fck != fck_fund else None,
            "fyk": s.fyk, "cobrimento": s.cobrimento, "tensão admissível": s.tensao_admissivel,
            "profundidade": s.profundidade, "vigas de rigidez": bool(s.vigas_rigidez) or None}, avisos)
        saida.append({"tipo": "sapata", "id": s.id, "nome": s.nome, "centro": _xy(centro),
                      "angulo": round(math.degrees(s.angulo), 6), "pilares": nomes, "secao": list(secao),
                      "pilar": [_cm(px1 - px0), _cm(py1 - py0)], "folga": _cm(s.folga),
                      "base": [_cm(bx1 - bx0), _cm(by1 - by0)],
                      # D-2943: a sapata de altura constante tem o topo igual à base (OBRA-10: «220 × 220 … 220 × 220»);
                      # a parada do FXEXTME nela era o rebaixo de 70 cm, liberado na montagem (D-3030)
                      "topo": ([_cm(bx1 - bx0), _cm(by1 - by0)] if s.altura_borda >= s.altura - 1e-9 else
                               [_cm(px1 - px0 + 2 * s.folga), _cm(py1 - py0 + 2 * s.folga)]),
                      "excentricidade": [_cm(topo_c[0] - base_c[0]), _cm(topo_c[1] - base_c[1])],
                      "altura": _cm(s.altura), "rodape": _cm(min(s.altura_borda, s.altura)),
                      "dfs": _cm(s.desnivel_topo), "fck": s.fck,
                      **_ficticio_tqs(s, len(nomes) > 1 or _pela_caixa(edificio, s.pilares, s.angulo)
                                      or _circular_sem_ficticio(edificio, s),
                                     _dim_ficticio(edificio, s.pilares, secao)),
                      **_ident_fundacao(s, nomes, bool(recebem & set(s.pilares)))})
    apoios = {p.id for p in edificio.pilares if getattr(p, "apoio_na_planta", False)}
    for b in getattr(pav, "blocos", ()) or ():
        if apoios & set(b.pilares):
            # VI.10d9e (D-1780): o apoio na planta (viga direto no bloco, D-1674) não vai como pilar; fica fora, como ele
            from dataclasses import replace as _replace
            b = _replace(b, pilares=[i for i in b.pilares if i not in apoios])
        if not b.pilares or not b.estacas:
            avisos.append(f"{pav.nome}, bloco {b.nome}: sem pilar ou sem estacas; fica fora da ida")
            continue
        ang_tqs = (getattr(b, "dados_tqs", None) or {}).get("ang")
        if ang_tqs is not None and abs(math.degrees(b.angulo) - float(ang_tqs)) > 1e-6 and \
                (alt := _no_angulo(b, math.radians(float(ang_tqs)))) is not None:
            # PB.8d (D-1255): o bloco importado fica no Estructo no ângulo da busca do arranjo (o detalhe e a prancha
            # não giram) e vai ao TQS no ANG do original, quando o arranjo é simétrico e a planta é a mesma
            b = alt
        torto = _poligonal_girado(edificio, b.pilares, b.angulo)
        if torto and (alt := _angulo_simetrico(b)) is not None:
            # PB.8b (OBRA-1 B18, LDF do original: 3 estacas, bloco a 270°, pilar fictício 40 × 30): o mesmo bloco, de
            # arranjo simétrico, descrito num ângulo múltiplo de 90°; a caixa do pilar em L fica alinhada (D-1251)
            avisos.append(f"{pav.nome}, bloco {b.nome}: girado {math.degrees(b.angulo):g}° sob o pilar poligonal "
                          f"{torto}; vai como o mesmo bloco a {math.degrees(alt.angulo):g}° (arranjo simétrico; D-1251)")
            b, torto = alt, ""
        if torto:
            avisos.append(f"{pav.nome}, bloco {b.nome}: pilar poligonal {torto} com o bloco girado "
                          f"{math.degrees(b.angulo):g}°; o pilar fictício pela caixa derruba a extração de fôrmas do "
                          "TQS (rodada PB.8): o bloco fica no Estructo; lance-o no TQS (D-1178)")
            continue
        nomes, caixa, secao = _pilares_no_local(edificio, b.pilares, b.origem, b.angulo, avisos,
                                                f"{pav.nome}, bloco {b.nome}")
        if caixa is None or len(b.contorno) < 3:
            avisos.append(f"{pav.nome}, bloco {b.nome}: sem a seção dos pilares ou sem contorno; fica fora da ida")
            continue
        bx0, by0, bx1, by1 = _caixa(b.contorno)
        px0, py0, px1, py1 = caixa
        pil_c = ((px0 + px1) / 2, (py0 + py1) / 2)
        blo_c = ((bx0 + bx1) / 2, (by0 + by1) / 2)
        if not _retangular(b.contorno):
            avisos.append(f"{pav.nome}, bloco {b.nome}: contorno não retangular vai pela caixa envolvente "
                          f"{_cm(bx1 - bx0):g} × {_cm(by1 - by0):g} cm (D-1117)")
        ests = b.estacas
        xs = {round(e.x, 3) for e in ests}
        ys = {round(e.y, 3) for e in ests}
        malha = len(ests) == len(xs) * len(ys) and {(round(e.x, 3), round(e.y, 3)) for e in ests} == {
            (x, y) for x in xs for y in ys}
        # o TQS põe o estaqueamento do formato dele centrado no ponto de inserção: o que importa é o centro das estacas
        cg = (sum(e.x for e in ests) / len(ests), sum(e.y for e in ests) / len(ests))
        dist = math.hypot(pil_c[0] - cg[0], pil_c[1] - cg[1])
        # PB.8c (OBRA-1 B4, B12, B19, B30 retangulares e B18 triangular: o original guarda o bloco excêntrico com pilar
        # fictício e o BASE fora do centro; a API não desloca a seção do nó, D-1253): o bloco vai inserido no centro das
        # estacas, com fictício, e o pilar nasce nele no próprio ponto. Rodada EST-PB8C-OBRA-1: o TQS amarra o nó da
        # fundação no pilar que nasce nela e o LDF sai igual ao original (BASE 23,126/36,735 no B4; D-1254)
        excentrico = dist > TOL_CENTRO
        if excentrico:
            avisos.append(f"{pav.nome}, bloco {b.nome}: centro das estacas a {_cm(dist):g} cm do centro dos pilares; "
                          "vai inserido no centro das estacas, com pilar fictício (D-1254)")
        if malha and math.hypot(blo_c[0] - cg[0], blo_c[1] - cg[1]) > TOL_CENTRO:
            avisos.append(f"{pav.nome}, bloco {b.nome}: contorno com o centro a "
                          f"{_cm(math.hypot(blo_c[0] - cg[0], blo_c[1] - cg[1])):g} cm do centro das estacas; o TQS "
                          "centra a caixa do bloco no estaqueamento (D-1117)")
        d = max(e.diametro for e in ests)
        tol = 1e-3
        # espaçamento entre eixos ao longo de cada direção local: a menor distância entre estacas da mesma fila
        sx = min((abs(q.x - p.x) for p in ests for q in ests if abs(q.y - p.y) < tol and abs(q.x - p.x) > tol),
                 default=0.0)
        sy = min((abs(q.y - p.y) for p in ests for q in ests if abs(q.x - p.x) < tol and abs(q.y - p.y) > tol),
                 default=0.0)
        formato = 0
        # D-3862: o quadrado com uma no centro é o formato 0 do TQS com 5 estacas (BLOCO.LST: «Retang.», DisX e DisY entre as de canto)
        if not malha and not quadrado_com_centro(ests):
            # PB.2b (rodada PB.2: 3 estacas em triângulo saíram em linha com o formato 0): fora da malha vai o formato
            # 1 do TQS (triangular/poligonal no LDF, T.1c) com o espaçamento = a menor distância entre eixos
            # (hipótese D-1117, a conferir na rodada)
            formato = 1
            sx = sy = min(math.hypot(q.x - p.x, q.y - p.y) for i, p in enumerate(ests) for q in ests[i + 1:])
            avisos.append(f"{pav.nome}, bloco {b.nome}: estacas fora de malha retangular (arranjo "
                          f"«{b.arranjo or 'livre'}»); vão no formato 1 do TQS com {_cm(sx):g} cm entre eixos; "
                          + ("com cinco estacas ele é o pentágono: refaça o arranjo lá (D-3862)" if len(ests) == 5 and lado_do_pentagono(ests) is None
                             else "confira as posições (D-1117)"))
        face = _face(ests, list(b.contorno))
        if any(e.inclinacao for e in ests):
            avisos.append(f"{pav.nome}, bloco {b.nome}: estacas inclinadas vão verticais (o bloco do TQS não tem "
                          "inclinação de estaca)")
        if len({round(e.diametro, 4) for e in ests}) > 1:
            avisos.append(f"{pav.nome}, bloco {b.nome}: estacas de diâmetros diferentes vão com o maior, ø{_cm(d):g}")
        if any(e.secao for e in ests):
            avisos.append(f"{pav.nome}, bloco {b.nome}: estaca de seção poligonal vai circular de mesma área")
        comp = [e.comprimento for e in ests if e.comprimento]
        if not comp:
            avisos.append(f"{pav.nome}, bloco {b.nome}: comprimento das estacas não informado; vai 0 (dê no TQS)")
        elif len({round(c, 3) for c in comp}) > 1 or len(comp) < len(ests):
            avisos.append(f"{pav.nome}, bloco {b.nome}: estacas de comprimentos diferentes vão com o maior, "
                          f"{_cm(max(comp)):g} cm")
        _so_no_estructo(pav, f"bloco {b.nome}", {
            f"fck C{b.fck:g}" if b.fck else "fck": b.fck if b.fck and b.fck != fck_fund else None,
            "fyk": b.fyk, "cobrimento": b.cobrimento, "altura de solo": b.altura_solo,
            "armadura do editor": b.armadura_editor}, avisos)
        ficticio = len(nomes) > 1 or excentrico or _pela_caixa(edificio, b.pilares, b.angulo)
        sy_tqs = {}
        lido = getattr(b, "dados_tqs", None) or {}
        if formato == 1 and lido.get("sy") and abs(lido.get("lado", 0.0) - _cm(sx)) <= 0.01:
            sy_tqs = {"sy_tqs": float(lido["sy"])}
        if len(nomes) > 1:
            avisos.append(f"{pav.nome}, bloco {b.nome}: vários pilares vão com um pilar fictício na envoltória de "
                          f"{', '.join(nomes)}; confira no TQS (D-1116)")
        insercao = cg if excentrico else pil_c
        saida.append({"tipo": "bloco", "id": b.id, "nome": b.nome, "centro": _xy(_planta_de(insercao, b.origem, b.angulo)),
                      "angulo": round(math.degrees(b.angulo), 6), "pilares": nomes, "secao": list(secao),
                      "pilar": [_cm(px1 - px0), _cm(py1 - py0)], "dim": [_cm(bx1 - bx0), _cm(by1 - by0)],
                      "altura": _cm(b.altura), "estacas": len(ests), "diametro": _cm(d),
                      "embutimento": _cm(b.embutimento), "espacamento": [_cm(sx), _cm(sy)], "face": _cm(face),
                      "formato": formato, "comprimento": _cm(max(comp)) if comp else 0.0, "arranjo": b.arranjo,
                      "dfs": _cm(b.desnivel_topo), "fck": b.fck, **({"ficticio": True} if ficticio else {}),
                      **({"excentrico": True} if excentrico else {}), **sy_tqs,
                      **_ficticio_tqs(b, ficticio, _dim_ficticio(edificio, b.pilares, secao)),
                      **_ident_fundacao(b, nomes, bool(recebem & set(b.pilares)))})
    return saida


def _vigas_alavanca(edificio, pav, avisos: list[str]) -> list[dict[str, Any]]:
    """PB.2: a viga alavanca vai como viga da planta, do centro do topo da sapata de divisa ao centro do elemento de
    equilíbrio (sapata ou pilar), com b, h e DFS; o TQS a apoia nas fundações com «Vigas apoiam na fundação»."""
    sap = {s.id: s for s in getattr(pav, "sapatas", ()) or ()}
    pil = {p.id: p for p in edificio.pilares}

    def centro(i):
        if i in sap:
            s = sap[i]
            _, caixa, _ = _pilares_no_local(edificio, s.pilares, s.origem, s.angulo)
            if caixa is None:
                return _planta_de((0.0, 0.0), s.origem, s.angulo)
            return _planta_de(((caixa[0] + caixa[2]) / 2, (caixa[1] + caixa[3]) / 2), s.origem, s.angulo)
        if i in pil and pil[i].lances:
            q = solidos.contorno_do_pilar(pil[i], pil[i].lances[0])
            return (sum(p[0] for p in q) / len(q), sum(p[1] for p in q) / len(q))
        return None
    saida = []
    for va in getattr(pav, "vigas_alavanca", ()) or ():
        a, b = centro(va.sapata_divisa), centro(va.equilibrio)
        if a is None or b is None or math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-6:
            avisos.append(f"{pav.nome}, {va.nome}: viga alavanca sem as duas pontas (sapata de divisa e sapata ou "
                          "pilar de equilíbrio nesta planta); fica fora da ida")
            continue
        saida.append({"id": va.id, "nome": va.nome, "pontos": [_xy(a), _xy(b)], "b": _cm(va.b), "h": _cm(va.h),
                      "dfs": _cm(va.desnivel_topo), "nivel_auxiliar": 0, "trabalho": TRABALHO_VIGA[0], "sem_peso_proprio": False,
                      "cargas": [], "apoios": [], "alavanca": True})
    return saida


# Fôrmas de nervurada do Estructo que têm par conhecido no FABNER.DAT do modelo-padrão do TQS: (fabricante, altura da
# fôrma, intereixo, capa; cm) → (fabricante, nome no catálogo). Sem par, a montagem usa a fôrma genérica (D-992) e o
# TQS fica com a altura e a inércia tabeladas dela. PavPlus Impacto 10+10: rodada S.5d de 30/11/2026 (o nome confere
# com o FABNER.DAT); na R4g de 05/12/2026 a L5 saiu com HN 25 e o INER da fôrma genérica por faltar este par na main.
NERVURADAS_TQS = {("Impacto", 10.0, 61.0, 10.0): ("Impacto", "PavPlus 61x61x10 C 10 H 10"),
                  # obra-padrão (13/12/2026): fôrma do FABNER.DAT de fábrica da V26 (pasta suporte), intereixo 60,95 cm
                  ("Atex", 25.0, round(60.95, 1), 5.0): ("Atex", "Atex 610 N125 Capa 5.0 H 25.0")}


# A fôrma genérica que a montagem carrega sem par no catálogo (tools/tqs_ponte/montar_no_tqs.FORMA_CATALOGO_TQS, D-992):
# capa e altura da nervura (HN) dela, cm
FORMA_GENERICA_TQS = ("Atex", "Atex 800 Capa 5 H 25", 5.0, 25.0)


def _forma_generica(pav, laje, nervura: dict, espessura: float, avisos: list[str]) -> float:
    """PB.8 (rodada EST-PB8-MODELO-PD0, 06/12/2026; D-1178): sem par no catálogo, o `LoadManufacturer` da fôrma
    genérica fixa CAPA e HN dela no TQS (o ribHeight escrito depois não fica; L3 do Tipo, capa 5 + nervura 20, voltou
    CAPA 5 HN 25, 30 cm). O pacote leva o que o TQS vai guardar, para a volta não acusar a troca, e a diferença sai no
    balanço; o Estructo fica com a fôrma dele. Devolve a espessura que vai (cm)."""
    if nervura.get("catalogo_tqs"):
        return espessura
    _, nome, capa, hn = FORMA_GENERICA_TQS
    if abs(nervura["capa"] - capa) > 1e-6 or abs(nervura["altura"] - hn) > 1e-6:
        avisos.append(f"{pav.nome}, {laje.nome}: fôrma sem par no catálogo do TQS vai como a genérica «{nome}»: no TQS "
                      f"capa {capa:g} + nervura {hn:g} = {capa + hn:g} cm (no Estructo {nervura['capa']:g} + "
                      f"{nervura['altura']:g} = {espessura:g} cm, que fica nele; D-992, D-1178)")
    nervura["capa"], nervura["altura"] = capa, hn
    return capa + hn


def _catalogo_nervurada(n) -> list[str] | None:
    f = n.forma
    chave = (f.fabricante, round(_cm(f.altura), 1), round(_cm(f.intereixo_x), 1), round(_cm(n.capa), 1))
    par = NERVURADAS_TQS.get(chave)
    return list(par) if par else None


def _nervura(laje) -> dict[str, Any]:
    """Nervura da laje nas medidas do NERV do TQS (cm), o inverso de `importar_ldf._nervura` (D-99): por direção do
    TQS, nervura embaixo LN, vazio médio DN e nervura em cima LS. As medidas X do TQS (ao longo de x) são das
    nervuras que correm em y, os campos `_y` da fôrma; as Y, dos campos `_x`. Intereixo e = DN + (LN + LS)/2,
    LN = e − vazio embaixo, LS = e − vazio em cima. Capa e altura em cm, enchimento em tf/m³ (hipótese da D-99), ângulo
    da fôrma em graus. Vazios pelo centro com as larguras médias (inteiro: DN de cada direção) e capitéis (polígonos)."""
    n = laje.nervura
    f = n.forma

    def direcao(e, inf, sup):
        if not e > 0:
            return [0.0, 0.0, 0.0]
        ln, ls = e - inf, e - sup
        return [_cm(ln), _cm(e - (ln + ls) / 2), _cm(ls)]
    x = direcao(f.intereixo_y, f.vazio_inferior_y, f.vazio_superior_y)
    y = direcao(f.intereixo_x, f.vazio_inferior_x, f.vazio_superior_x)
    # VI.11e3e: numa direção só (nervuras em x da fôrma) a peça inteira tem o comprimento do bloco; o DN daquela
    # direção é zero e a fôrma sairia com largura nula
    dx = _cm(f.comprimento) if f.tipo == "unidirecional" and f.comprimento > 0 else x[1]
    vazios = [{"centro": _xy(v.centro), "dx": _cm(v.medida_x) if v.medida_x else dx,
               "dy": _cm(v.medida_y) if v.medida_y else y[1]} for v in n.vazios]
    return {"capa": _cm(n.capa), "altura": _cm(f.altura), "angulo": round(float(n.angulo), 6),
            "enchimento": round(n.peso_enchimento / KN_POR_TF, 6), "x": x, "y": y, "forma": f.nome,
            "vazios": vazios, "capiteis": [[_xy(p) for p in c] for c in n.capiteis if len(c) >= 3],
            **({"catalogo_tqs": cat} if (cat := _catalogo_nervurada(n)) else {})}


# S.5d (rodada de 30/11/2026, EST-CT-D4-P3-TREL): enchimentos de laje treliçada do ENCHTRE.DAT do modelo-padrão do
# TQS V26 conferidos na rodada, por (fabricante, bloco, altura, largura, comprimento) em cm. O TQS tira o peso do
# enchimento do catálogo (o do Estructo é ignorado) e a laje só é discretizada em grelha com as fôrmas (VNERV) lançadas.
ENCHIMENTOS_TRELICADA_TQS = (
    ("EPS LEV Unidirecional", "H12/33/120", 12.0, 33.0, 120.0),
)
TOL_ANG_VIGOTA = 0.01         # graus


def _area_fora_das_lajes(pav, cargas: list[dict], avisos: list[str]) -> None:
    """A carga por área do TQS (`CreateAreaDistributedLoad`) é distribuída na laje dentro do polígono (manual
    Programação TQS Python); a parte fora das lajes, que o Estructo leva à viga ou ao pilar mais próximo (D-464),
    não chega à estrutura no TQS. Fica no aviso, com a fração (D-1115), nunca em silêncio."""
    from estructo.geometria.encontros import area_em_comum
    lajes = [lj.contorno for lj in pav.lajes if len(lj.contorno) >= 3]
    for c in cargas:
        if c["tipo"] != "area":
            continue
        pol = [(x / CM, y / CM) for x, y in c["poligono"]]
        total = pg.area(pol)
        if total <= 0:
            continue
        dentro = sum(area_em_comum(pol, lj) for lj in lajes)
        fora = max(total - dentro, 0.0) / total
        if fora > 0.01:
            avisos.append(f"{pav.nome}, {c.get('nome') or 'carga por área'}: {fora:.0%} da carga por área fora de "
                          "laje; no TQS essa parte não chega à estrutura (o Estructo a leva à viga ou ao pilar, "
                          "D-464); lance à mão no TQS (D-1115)")


def _pressao_reservatorio(c) -> float:
    """kN/m² na base do reservatório (D-470: peso da água γw × capacidade no círculo da base), distribuída no polígono
    de `LADOS_RESERVATORIO` lados inscrito no círculo: a pressão é a do peso dividido pela área do POLÍGONO, para a
    resultante ficar igual ao peso (área do polígono = n/2 · r² · sen(2π/n))."""
    from estructo.cargas.reservatorios import peso_agua
    n, r = LADOS_RESERVATORIO, c.diametro / 2.0
    return peso_agua(c.capacidade) / (n / 2.0 * r * r * math.sin(2.0 * math.pi / n))


def _circulo(centro, diametro: float) -> list[list[float]]:
    n, r = LADOS_RESERVATORIO, diametro / 2.0
    return [_xy((centro[0] + r * math.cos(2.0 * math.pi * k / n), centro[1] + r * math.sin(2.0 * math.pi * k / n)))
            for k in range(n)]


def cobrimentos(edificio) -> dict[str, float]:
    """Cobrimento nominal (cm) de cada elemento: o do usuário (`cobrimentos_usuario`, mm) ou o da tabela 7.2 da NBR
    6118 pela CAA de projeto, a norma e o controle do edifício (`durabilidade_6118.cobrimento_nominal`)."""
    from estructo.normas.durabilidade_6118 import cobrimento_nominal
    usuario = getattr(edificio, "cobrimentos_usuario", None) or {}
    saida = {}
    for el in ELEMENTOS_COBRIMENTO:
        mm = usuario.get(el)
        if mm is None:
            mm = cobrimento_nominal(edificio.caa_projeto, el, edificio.norma,
                                    controle_rigoroso=edificio.controle_rigoroso).valor
        saida[el] = round(float(mm) / 10.0, 4)
    return saida


def _trelicada(edificio, pav, laje, avisos: list[str]) -> dict[str, Any] | None:
    """Laje treliçada unidirecional nas medidas do TQS (cm), S.5d. Na referência lançada à mão no TQS (rodada de
    30/11/2026) a vigota é a nervura de largura LNX = intereixo − largura do bloco, DNX = largura do bloco, LSX = 0 e a
    direção transversal zerada; o enchimento vem do ENCHTRE.DAT (escolhido pela altura e pela largura do bloco, que no
    Estructo é o vazio de cima) e cada bloco é uma fôrma (VNERV) com as medidas em eixos da laje: `dx` ao longo da
    vigota (comprimento do bloco, a última peça cortada) e `dy` a largura. Os blocos saem em fileiras ao longo da
    vigota, com a sobra dividida nas duas bordas, no vão entre as faces das vigas do contorno; a peça que invade pilar é
    recortada. Só vigota a 0° ou 90°: fora disso, sai como maciça, com aviso. Contorno não retangular (PB.8d): vão
    os blocos da própria laje; sem eles, maciça com aviso."""
    n = laje.nervura
    f = n.forma
    e, larg = f.intereixo_x, f.vazio_superior_x                               # m
    ang = float(n.angulo) % 180.0                                              # graus (NervuraLaje)
    # PB.8d: a vigota a 89,999° da OBRA-2 (L104, L105) é a de 90°
    ang = 0 if min(ang, 180.0 - ang) < TOL_ANG_VIGOTA else 90 if abs(ang - 90.0) < TOL_ANG_VIGOTA else None
    if ang is None:
        avisos.append(f"{pav.nome}, {laje.nome}: treliçada com vigota a {float(n.angulo):g}° (só 0° ou 90° nesta "
                      f"fatia da ponte)")
        return None
    xs, ys = [p[0] for p in laje.contorno], [p[1] for p in laje.contorno]
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    caixa = (x1 - x0) * (y1 - y0)
    # PB.8d: os retângulos da OBRA-2 com área 1 a 6 cm² abaixo da caixa (coordenadas do LDF) são retângulos
    retangulo = abs(abs(pg.area(laje.contorno)) - caixa) <= max(1e-4, 1e-5 * caixa)
    lido = getattr(n, "dados_tqs", None) or {}
    # PB.8d (D-1255): a treliçada lida do TQS volta com os blocos dela (VNERV) e o enchimento do ENCHTRE.DAT da obra; a
    # do Estructo, retangular e sem blocos lidos, com as fileiras do S.5d. VI.11e5: com vigotas justapostas vão os da
    # laje, que as fileiras do S.5d não têm o vão maciço delas
    proprios = bool(n.vazios) and (bool(lido.get("trelicada")) or not retangulo or bool(n.justapostas))
    if not retangulo and not n.vazios:
        avisos.append(f"{pav.nome}, {laje.nome}: treliçada de contorno não retangular sem os blocos de enchimento "
                      f"lançados (distribua os enchimentos na laje)")
        return None
    cat = None
    if lido.get("trelicada"):
        fab, bloco = lido["trelicada"]
        m = re.fullmatch(r"\s*H?\s*([\d.]+)\s*/\s*([\d.]+)\s*/\s*([\d.]+)\s*", bloco)
        if m:
            cat = (fab, bloco, float(m.group(1)), float(m.group(2)), float(m.group(3)))
    if cat is None and f.calha > 0 and n.vazios:
        # CT.3 (D-2541): bloco com calha, do ENCHTRE.DAT: o nome dele é o do catálogo, e vão os blocos da própria laje
        m = re.fullmatch(r"\s*H?\s*([\d.]+)\s*/\s*([\d.]+)\s*/\s*([\d.]+)\s*", f.nome)
        if m:
            cat, proprios = (f.fabricante, f.nome, float(m.group(1)), _cm(larg), _cm(f.comprimento)), True
    if cat is None and f.calha > 0:
        avisos.append(f"{pav.nome}, {laje.nome}: bloco com calha transversal «{f.nome}» sem blocos lançados ou com nome "
                      f"fora do formato do catálogo do TQS (H12/40/49)")
        return None
    if cat is None:
        cat = next((c for c in ENCHIMENTOS_TRELICADA_TQS
                    if abs(c[2] - _cm(f.altura)) < 0.5 and abs(c[3] - _cm(larg)) < 0.5), None)
    if cat is None or not e > larg:
        avisos.append(f"{pav.nome}, {laje.nome}: treliçada h {_cm(f.altura):g} com bloco de {_cm(larg):g} cm sem "
                      f"enchimento conferido no ENCHTRE.DAT do TQS")
        return None
    fab, bloco, _, larg_cm, comp_cm = cat
    ln = round(_cm(e) - larg_cm, 4)
    base = {"trelicada": True, "capa": _cm(n.capa), "altura": _cm(f.altura), "angulo": float(ang),
            "enchimento": round(n.peso_enchimento / KN_POR_TF, 6), "intereixo": _cm(e),
            "catalogo_tqs": [fab, bloco], "x": [ln, larg_cm, 0.0], "y": [0.0, 0.0, 0.0], "forma": f.nome,
            "capiteis": [], **({"linha_trelicada": list(lido["numeros"])} if lido.get("numeros") else {})}
    if f.calha > 0:
        base["y"] = [_cm(2 * f.calha), _cm(f.comprimento), 0.0]        # LNY e DNY, como a extração do TQS regrava
        base.setdefault("linha_trelicada", [1, _cm(2 * f.calha), 3.0, _cm(e - f.vazio_inferior_x), 3.0, 0])
    if proprios:
        # PB.8d (D-1255): os blocos da própria laje (os VNERV lidos do TQS na importação ou, no contorno não
        # retangular, os distribuídos no Estructo), um VNERV por bloco pelo centro, com a medida ao longo da vigota
        # (`medida_x`; 0 = o comprimento do bloco) e a largura (`medida_y`; 0 = a da fôrma)
        comp_f = _cm(f.comprimento) if f.comprimento > 0 else comp_cm
        # VI.11e5 (D-2632): a largura do bloco é a do enchimento escolhido acima, a de cima (33 no TR12 30/33). Com a média
        # (31,5) o TQS não reconhece o bloco e faz da vigota um retângulo de 10,5 cm sem mesa (rodada EST-OP-LAJES-JUS)
        larg_f = _cm(larg)
        angulos = lido.get("ang_vazios") or {}
        base["vazios"] = [{"centro": _xy(v.centro), "dx": round(_cm(v.medida_x) if v.medida_x else comp_f, 4),
                           "dy": round(_cm(v.medida_y) if v.medida_y else larg_f, 4),
                           # PB.8e (D-1256): o ângulo do VNERV lido do TQS que não é o da laje (OBRA-2: 270° na laje
                           # de ANG 90); sem ele o TQS grava a fôrma no ANG da laje (90°)
                           **({"ang": float(angulos[chave_vazio(v.centro)])}
                              if chave_vazio(v.centro) in angulos else {})} for v in n.vazios]
        return base
    if not retangulo:
        return None
    # vão livre: o retângulo da laje recuado de meia largura da viga que corre em cada lado
    tol = 1e-3
    recuo = [0.0, 0.0, 0.0, 0.0]                                                  # x0, y0, x1, y1
    for v in pav.vigas:
        for a, b in zip(v.pontos, v.pontos[1:]):
            if abs(a[1] - b[1]) < tol and min(a[0], b[0]) < x1 - tol and max(a[0], b[0]) > x0 + tol:
                for k, yy in ((1, y0), (3, y1)):
                    if abs(a[1] - yy) < tol:
                        recuo[k] = max(recuo[k], v.b / 2)
            if abs(a[0] - b[0]) < tol and min(a[1], b[1]) < y1 - tol and max(a[1], b[1]) > y0 + tol:
                for k, xx in ((0, x0), (2, x1)):
                    if abs(a[0] - xx) < tol:
                        recuo[k] = max(recuo[k], v.b / 2)
    vao = (_cm(x0 + recuo[0]), _cm(y0 + recuo[1]), _cm(x1 - recuo[2]), _cm(y1 - recuo[3]))
    pilares = []
    for p in edificio.pilares:
        for lc in p.lances:
            if lc.pavimento_id == pav.id:
                c = solidos.contorno_do_pilar(p, lc)
                pilares.append((_cm(min(q[0] for q in c)), _cm(min(q[1] for q in c)),
                                _cm(max(q[0] for q in c)), _cm(max(q[1] for q in c))))
    # furo da laje (fechamento do CT-D4, 05/12/2026): o bloco que cai nele é recortado pela borda, como no pilar
    for c in laje.furos:
        if len(c) >= 3:
            pilares.append((_cm(min(q[0] for q in c)), _cm(min(q[1] for q in c)),
                            _cm(max(q[0] for q in c)), _cm(max(q[1] for q in c))))
    base["vazios"] = [{"centro": [round(cx, 4), round(cy, 4)], "dx": round(sl, 4), "dy": round(st, 4)}
                      for cx, cy, sl, st in _blocos_trelicada(vao, ang, comp_cm, larg_cm, ln, pilares)]
    return base


def _blocos_trelicada(vao, ang, comp, larg, ln, pilares) -> list[tuple[float, float, float, float]]:
    """Blocos (cx, cy, medida ao longo da vigota, largura), cm, globais. Fileiras de largura `larg` com nervura `ln`
    entre elas e a sobra dividida nas duas bordas; peças de `comp` ao longo da vigota, a última cortada; a peça que
    invade pilar é recortada pela face e descartada se ficar com 5 cm ou menos (rodada S.5d, 30/11/2026)."""
    x0, y0, x1, y1 = vao
    l0, l1, t0, t1 = (x0, x1, y0, y1) if ang == 0 else (y0, y1, x0, x1)

    def cruza(a0, a1, b0, b1):
        return a0 < b1 - 1e-6 and b0 < a1 - 1e-6
    k = int((t1 - t0 - ln) // (larg + ln))
    sobra = (t1 - t0) - k * larg - (k - 1) * ln
    saida = []
    for i in range(k):
        a = t0 + sobra / 2 + i * (larg + ln)
        b = a + larg
        s = l0
        while s < l1 - 0.5:
            fim = min(s + comp, l1)
            ps, pe = s, fim
            for px0, py0, px1, py1 in pilares:
                q0, q1, r0, r1 = (px0, px1, py0, py1) if ang == 0 else (py0, py1, px0, px1)
                if cruza(a, b, r0, r1) and cruza(ps, pe, q0, q1):
                    if q0 <= ps + 1e-6:
                        ps = max(ps, q1)
                    else:
                        pe = min(pe, q0)
            if pe - ps > 5.0:
                c, t = (ps + pe) / 2, (a + b) / 2
                saida.append((c, t, pe - ps, larg) if ang == 0 else (t, c, pe - ps, larg))
            s = fim
    return saida


def _dist_ponto_segmento(p, a, b) -> float:
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    L2 = dx * dx + dy * dy
    u = 0.0 if L2 <= 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    return math.dist(p, (ax + u * dx, ay + u * dy))


def _segmentos_se_tocam(a, b, c, d, tol: float) -> bool:
    def lado(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    d1, d2, d3, d4 = lado(c, d, a), lado(c, d, b), lado(a, b, c), lado(a, b, d)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and 0 not in (d1, d2, d3, d4):
        return True
    return min(_dist_ponto_segmento(a, c, d), _dist_ponto_segmento(b, c, d), _dist_ponto_segmento(c, a, b),
               _dist_ponto_segmento(d, a, b)) <= tol


def _muros_com_apoio(edificio, pav, muros: list[dict], avisos: list[str]) -> list[dict]:
    """PB.8 (rodada EST-PB8-MODELO2, 06/12/2026; D-1178, hipótese): a viga-cortina que não passa por nenhum pilar da
    planta nem toca nenhuma viga dela fica solta no TQS, e o FXEXTME para sem mensagem (variante sem o muro M1 do
    edifício-modelo, em y = 12,60 m, fora da linha dos pilares, processou inteira e conferiu). No Estructo o muro se
    apoia na própria sapata corrida, que o TQS não representa (D-1175). Muro sem apoio na planta fica no Estructo,
    com aviso (o empuxo dele também, por não ter viga onde entrar)."""
    if not muros:
        return muros
    pontos_pil = []
    for p in edificio.pilares:
        if p.nasce_pavimento_id == pav.id or any(lc.pavimento_id == pav.id for lc in p.lances):
            c = solidos.contorno_do_pilar(p, p.lances[0]) if p.lances else [(p.x, p.y)]
            cx, cy = sum(q[0] for q in c) / len(c), sum(q[1] for q in c) / len(c)
            meia = max(math.dist((cx, cy), q) for q in c) if len(c) > 1 else 0.0
            pontos_pil.append(((cx * 100.0, cy * 100.0), meia * 100.0))
    segs_vigas = [((v.pontos[k][0] * 100.0, v.pontos[k][1] * 100.0), (v.pontos[k + 1][0] * 100.0,
                   v.pontos[k + 1][1] * 100.0)) for v in pav.vigas for k in range(len(v.pontos) - 1)]
    ficam = []
    for m in muros:
        segs = list(zip(m["pontos"], m["pontos"][1:]))
        tol = m["b"] / 2
        apoio = any(_dist_ponto_segmento(c, a, b) <= meia + tol for c, meia in pontos_pil for a, b in segs) or \
            any(_segmentos_se_tocam(a, b, c, d, tol) for a, b in segs for c, d in segs_vigas)
        if apoio:
            ficam.append(m)
        else:
            avisos.append(f"{pav.nome}, muro {m['nome']}: não passa por pilar nem toca viga da planta; no TQS ficaria "
                          "uma viga-cortina solta (o FXEXTME para) e o muro fica no Estructo, com o empuxo (D-1178)")
    return ficam


def _viga_sob_o_vazio(pav, cx: float, cy: float, mx: float, my: float) -> str | None:
    """PB.8 (rodada EST-PB8-MODELO2, D-1178, hipótese): o vazio (caixa de centro cx, cy e meias medidas mx, my, m) que
    invade a faixa de uma viga da planta (eixo ± b/2, além de 1 mm). Na L3 do Tipo do edifício-modelo as fileiras de
    vazios em y = 5,35 e 10,15 m entram 5 cm nas vigas V2 e V3 (faces em 5,075 e 10,425 m), e a variante sem os vazios
    passou do FXEXTME do Tipo."""
    tol = 1e-3
    cantos = [(cx - mx, cy - my), (cx + mx, cy - my), (cx + mx, cy + my), (cx - mx, cy + my)]
    lados = list(zip(cantos, cantos[1:] + cantos[:1]))
    for v in pav.vigas:
        meia = v.b / 2 - tol
        for a, b in zip(v.pontos, v.pontos[1:]):
            dentro = any(cx - mx < q[0] < cx + mx and cy - my < q[1] < cy + my for q in (a, b))
            if dentro or any(_segmentos_se_tocam(a, b, c, d, meia) for c, d in lados):
                return v.nome
    return None


def _vazios_fora_dos_pilares(edificio, pav, laje, nervura: dict, avisos: list[str]) -> None:
    """O TQS recusa fôrma que invade pilar («Esta forma está em posição inválida», e o FXEXTME para; rodada da parte 2,
    29/11/2026: dois vazios de 50,5 cm invadiam o P10 em 0,25 cm). O vazio que toca a seção de um pilar do pavimento
    (retângulo envolvente da seção, conservador para seção girada ou circular) sai da ida, com aviso."""
    caixas = []
    for p in edificio.pilares:
        for lc in p.lances:
            if lc.pavimento_id == pav.id:
                c = solidos.contorno_do_pilar(p, lc)
                caixas.append((p.nome, min(q[0] for q in c), min(q[1] for q in c),
                               max(q[0] for q in c), max(q[1] for q in c)))
    tol = 1e-6
    # as medidas do vazio são nos eixos da fôrma: a 90° (ou 270°) a de x fica ao longo de y (VI.11e3e)
    quarto_de_volta = abs(nervura.get("angulo", 0.0) % 180.0 - 90.0) < TOL_ANG_VIGOTA
    ficam = []
    for v in nervura["vazios"]:
        cx, cy = v["centro"][0] / 100.0, v["centro"][1] / 100.0                 # cm → m
        mx, my = v["dx"] / 200.0, v["dy"] / 200.0                                 # meia medida, cm → m
        if quarto_de_volta:
            mx, my = my, mx
        toca = [n for n, x0, y0, x1, y1 in caixas
                if cx - mx < x1 - tol and cx + mx > x0 + tol and cy - my < y1 - tol and cy + my > y0 + tol]
        viga = None if toca else _viga_sob_o_vazio(pav, cx, cy, mx, my)
        if toca:
            avisos.append(f"{pav.nome}, {laje.nome}: vazio em ({cx:g}; {cy:g}) toca o pilar {toca[0]} e fica fora "
                          f"(o TQS recusa fôrma sobre pilar)")
        elif viga is not None:
            avisos.append(f"{pav.nome}, {laje.nome}: vazio em ({cx:g}; {cy:g}) invade a viga {viga} e fica fora "
                          f"(o FXEXTME para com fôrma sobre viga, D-1178)")
        else:
            ficam.append(v)
    nervura["vazios"] = ficam


def _pilares_que_nascem_em_viga(edificio, pav) -> list[tuple[str, list]]:
    """(nome, contorno da seção, m) dos pilares que nascem em viga na planta (o 1º lance, que chega à de cima)."""
    saida = []
    for p in edificio.pilares:
        if p.nasce_pavimento_id == pav.id and p.nasce_em == "Viga" and p.lances:
            saida.append((p.nome, list(solidos.contorno_do_pilar(p, p.lances[0]))))
    return saida


def _retangulo(contorno, tol: float = 1e-4):
    """O contorno de 4 vértices que é um retângulo: (centro, b, h, ângulo do 1º lado em rad, de 0 a π), m; senão None.
    b é o 1º lado (do vértice 0 ao 1), h o 2º."""
    pts = [tuple(map(float, p)) for p in contorno]
    if len(pts) == 5 and math.dist(pts[0], pts[-1]) <= tol:
        pts = pts[:4]
    if len(pts) != 4:
        return None
    lados = [(pts[(k + 1) % 4][0] - pts[k][0], pts[(k + 1) % 4][1] - pts[k][1]) for k in range(4)]
    comp = [math.hypot(*v) for v in lados]
    if min(comp) <= tol or abs(comp[0] - comp[2]) > tol or abs(comp[1] - comp[3]) > tol:
        return None
    if abs(lados[0][0] * lados[1][0] + lados[0][1] * lados[1][1]) > tol * max(comp):
        return None
    ang = math.atan2(lados[0][1], lados[0][0]) % math.pi
    centro = (sum(p[0] for p in pts) / 4, sum(p[1] for p in pts) / 4)
    return centro, comp[0], comp[1], ang


DESLOC_MAX_EIXO_APOIO = 0.05      # m: até aqui o pilar que nasce em pilar vai ao eixo do de baixo (D-1253)


def _no_eixo_do_apoio(edificio, pilar):
    """PB.8b (OBRA-3, P103 sobre o P2, D-1253): pilar que nasce em pilar acima da fundação, com o centro fora do eixo
    maior do pilar de apoio (o retangular que morre na planta do nascimento e contém o centro). No TQS V26 o P103 3 cm
    fora do eixo do P2 fez o lote perder o nó da V304 nele (com a V310 de 40 cm ou menos na mesma planta); no eixo,
    o lote foi até o fim (rodada O3-E4). Devolve ((dx, dy) em cm, nome do apoio) para levar o centro ao eixo, se o
    deslocamento fica entre 1 mm e DESLOC_MAX_EIXO_APOIO; senão None. Só a ida muda: o Estructo fica com a posição."""
    from estructo.geometria import poligonos as pg_
    from estructo.modelo.elementos import APOIOS_PILAR
    if pilar.nasce_em != APOIOS_PILAR[-1] or not pilar.lances or pilar.inclinado:
        return None
    if pilar.forma != "Retangular" or pilar.lances[0].poligono:
        return None
    cantos = solidos.retangulo_pilar(pilar.x, pilar.y, pilar.lances[0].b, pilar.lances[0].h, pilar.angulo,
                                     pilar.insercao)
    c = (sum(q[0] for q in cantos) / 4, sum(q[1] for q in cantos) / 4)
    for sup in edificio.pilares:
        if sup is pilar or sup.morre_pavimento_id != pilar.nasce_pavimento_id or not sup.lances:
            continue
        if sup.forma != "Retangular" or sup.lances[-1].poligono:
            continue
        lc = sup.lances[-1]
        contorno = solidos.contorno_do_pilar(sup, lc)
        if pg_.ponto_no_poligono(c, contorno) == "fora":
            continue
        sc = pg_.centroide(contorno)
        # eixo maior: o lado h corre na direção local v = (−sen a, cos a); o b, na u = (cos a, sen a)
        a = sup.angulo
        d = (-math.sin(a), math.cos(a)) if lc.h >= lc.b else (math.cos(a), math.sin(a))
        t = (c[0] - sc[0]) * d[0] + (c[1] - sc[1]) * d[1]
        alvo = (sc[0] + t * d[0], sc[1] + t * d[1])
        dist = math.dist(c, alvo)
        if 1e-3 < dist <= DESLOC_MAX_EIXO_APOIO + 1e-9:
            return (_cm(alvo[0] - c[0]), _cm(alvo[1] - c[1])), sup.nome
        return None
    return None


def _rebaixo_proprio(edificio, pilar) -> bool:
    """PB.8b (D-1252): o `desnivel_topo` do pilar tem um rebaixo próprio («DFT» do TQS) quando não é só o topo pelas
    vigas e lajes da planta em que ele morre (T.10h, que o TQS já faz sozinho): só então vai como `topRecess`."""
    if abs(pilar.desnivel_topo) <= 1e-9:
        return False
    from estructo.tqs.importar_ldf import topo_pelas_vigas_e_lajes
    auto = topo_pelas_vigas_e_lajes(edificio, pilar)
    return auto is None or abs(auto - pilar.desnivel_topo) > 1e-4


def _pilar(pilar, nomes: dict[str, str], avisos: list[str], edificio=None) -> dict[str, Any]:
    from estructo.modelo.pilar_inclinado import eh_inclinado
    inclinado = eh_inclinado(pilar)
    lances = []
    base = None
    for lc in pilar.lances:
        planta = nomes.get(lc.pavimento_id, "")
        # PB.5: no pilar inclinado a seção de cada planta vai no ponto de inserção do nível da planta (D-590: o lance
        # chega a ela; `LancePilar.dx_topo`/`dy_topo`, D-576); o TQS guarda uma seção por planta com o ponto de inserção
        # dela (`Column.columnSloped`, exemplo TSTMODEL2). Seção transversal do Estructo (hipótese D-1172)
        dx, dy = (lc.dx_topo, lc.dy_topo) if inclinado else (0.0, 0.0)
        if pilar.forma in ("Retangular", "Circular") and not lc.poligono:
            b = lc.b
            h = lc.b if pilar.forma == "Circular" else lc.h
            cantos = solidos.retangulo_pilar(pilar.x, pilar.y, b, h, pilar.angulo, pilar.insercao)
            c0 = (sum(q[0] for q in cantos) / 4, sum(q[1] for q in cantos) / 4)
            centro = (c0[0] + dx, c0[1] + dy)
            if inclinado and base is None:
                base = (c0[0] + lc.dx, c0[1] + lc.dy)
            lances.append({"planta": planta, "secao": "C" if pilar.forma == "Circular" else "R",
                           "b": _cm(b), "h": _cm(h), "angulo": round(math.degrees(pilar.angulo), 6),
                           "centro": _xy(centro)})
        else:
            # no inclinado, a seção transversal sem o esticamento do corte horizontal (hipótese D-1172)
            contorno = solidos._contorno_vertical(pilar, lc)  # noqa: SLF001 (sem o esticamento) if inclinado else solidos.contorno_do_pilar(pilar, lc)
            if inclinado and base is None:
                c0 = pg.centroide(contorno)
                base = (c0[0] + lc.dx, c0[1] + lc.dy)
            contorno = [(x + dx, y + dy) for x, y in contorno]
            ret = _retangulo(contorno)
            if ret is not None:
                # PB.8 (rodada EST-PB8-OBRA-1C, sonda EST-PB8-SONDA-POL-D): o TQS grava a seção poligonal retangular
                # como «R b/h ANG», e a volta acusava troca de forma; vai como retângulo
                (cx, cy), b, h, ang = ret
                lances.append({"planta": planta, "secao": "R", "b": _cm(b), "h": _cm(h),
                               "angulo": round(math.degrees(ang), 6), "centro": _xy((cx, cy))})
                continue
            avisos.append(f"{pilar.nome} ({planta}): seção {pilar.forma.lower()} sai como polígono")
            lances.append({"planta": planta, "secao": "P", "poligono": [_xy(p) for p in contorno],
                           "centro": _xy(pg.centroide(contorno))})
    if pilar.inclinado and not inclinado:
        avisos.append(f"{pilar.nome}: marcado como inclinado sem deslocamento do topo; vai vertical")
    desloc = _no_eixo_do_apoio(edificio, pilar) if edificio is not None and not inclinado else None
    if desloc is not None:
        (ddx, ddy), apoio = desloc
        for lc in lances:
            lc["centro"] = [round(lc["centro"][0] + ddx, 4), round(lc["centro"][1] + ddy, 4)]
            if lc.get("poligono"):
                lc["poligono"] = [[round(x + ddx, 4), round(y + ddy, 4)] for x, y in lc["poligono"]]
        avisos.append(f"{pilar.nome}: nasce no {apoio} fora do eixo dele; vai como pilar com o centro no eixo do "
                      f"{apoio} ({math.hypot(ddx, ddy):.1f} cm; no Estructo fica onde está) (D-1253)")
    # D-3791 (OBRA-13): o pilar ao lado do pilar de baixo, em cima da viga (D-3150), é «NAS» sem «AP» e «RP» na viga no TQS:
    # nasce na viga. Enviado como «nasce em pilar», o TQS o perdia na planta em que morre e o FXEXTME parava
    nasce_em = "Viga" if edificio is not None and ao_lado_do_de_baixo(edificio, pilar) else pilar.nasce_em
    return {"id": pilar.id, "nome": pilar.nome, "nasce": nomes.get(pilar.nasce_pavimento_id, ""),
            "morre": nomes.get(pilar.morre_pavimento_id, ""), "nasce_em": nasce_em,
            "trabalho": pilar.trabalho, "lances": lances,
            **({"titulo": pilar.titulo_tqs} if getattr(pilar, "titulo_tqs", "") else {}),
            # PB.6 (D-1174): pilar fictício e «Detalhar» (`ColumnDetailing.isFictitious` e `isDetailable` do TQS)
            **({"ficticio": True} if getattr(pilar, "ficticio", False) else {}),
            # PB.7b (D-1176): «Simula cortina» e em contato com o solo (`ColumnDetailing.isCurtain`, exposição)
            **({"cortina": True} if getattr(pilar, "simula_cortina", False) else {}),
            **({"solo": True} if getattr(pilar, "ambiente", "") == "Solo" else {}),
            **({"detalhar": False} if not pilar.detalhar else {}),
            # PB.8b (D-1252): rebaixo do topo (`ColumnDetailing.topRecess`, «DFT» no LDF), cm, positivo para baixo
            **({"dft": _cm(pilar.desnivel_topo)} if edificio is not None and _rebaixo_proprio(edificio, pilar) else {}),
            # BR.4 (D-1406): estaca broca (D-1400) com a base rebaixada: «DFS» do pilar na planta em que nasce
            # (`ColumnDetailing.baseRecess`, o mesmo da fundação, PB.8), o inverso da importação (D-1402), cm
            **({"broca": True} if getattr(pilar, "estaca_broca", False) else {}),
            **({"dfs": _cm(pilar.rebaixo_base)} if getattr(pilar, "estaca_broca", False)
               and abs(pilar.rebaixo_base or 0.0) > 1e-9 else {}),
            **({"inclinado": {"topo_dx": _cm(pilar.topo_dx), "topo_dy": _cm(pilar.topo_dy),
                              "base": _xy(base) if base else None}} if inclinado else {})}


def analise(projeto, edificio) -> dict[str, Any]:
    """Tipos de análise que o TQS precisa repetir (rodadas de validação, pedido do Eng. Rodrigo em 29/11/2026): ações
    horizontais (critério `analise_acoes_horizontais`, D-368), vento do edifício (NBR 6123, com o Ca de cada caso) e o
    critério do P-Δ (`p_delta_aplicar`, ADR-0015)."""
    from estructo import criterios as cr
    from estructo.analitico import vento as av
    horizontais = av.ligado(projeto, edificio)
    v = edificio.vento
    vento = None
    if horizontais and v.informado:
        # D-3091: a cota vazia é «Definir cota» desligado, e o TQS começa no Térreo. Com o critério desligado (ou o Térreo no
        # último piso), o vento do Estructo vem da base: a cota vai escrita
        terreo = min((p.cota for p in edificio.pavimentos if p.tipo == "Térreo"), default=None)
        base = min((p.cota for p in edificio.pavimentos), default=None)
        if terreo is None or terreo <= base + 1e-9 or av.cota_inicial_do_caso(projeto, edificio, None) is not None:
            base = None
        vento = {"v0": v.v0, "s1": v.s1, "categoria": v.categoria, "classe": v.classe, "s3": v.s3,
                 "excentricidade": v.excentricidade,
                 "casos": [{"angulo": round(math.degrees(c.angulo), 6), "ca": c.ca,
                            "cota_inicial": c.cota_inicial if c.cota_inicial is not None else base} for c in v.casos]}
    modo = cr.valor_efetivo("p_delta_aplicar", projeto.criterios, edificio.norma, edificio=edificio.id).valor
    return {"acoes_horizontais": horizontais, "vento": vento, "p_delta": modo}


def pacote(edificio, projeto=None, escada_inteira: bool = False) -> dict[str, Any]:
    """O pacote de ida do edifício (dicionário pronto para JSON). `escada_inteira` (D-3871): os lances e os patamares vão no texto da
    planta, não como carga nas pontas (`ida_escadas`).

    O TQS sempre divide a laje nas vigas que a cruzam; o Estructo deixa uma laje lançada sobre uma viga que já a
    cruzava ficar inteira (D-510, hipótese 3: a cobertura do edifício-exemplo). Decisão do Eng. Rodrigo (cartão,
    28/11/2026, 1ª rodada na V26): a ida divide essas lajes pela regra do próprio Estructo (`dividir_pelas_vigas`, D-510
    hipótese 2: a parte do título fica com o nome; as outras levam o próximo título livre e as mesmas propriedades),
    numa CÓPIA do edifício: o modelo do usuário não muda."""
    avisos: list[str] = []
    edificio = _com_lajes_divididas(edificio, avisos)
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    casos = [{"nome": "G", "natureza": padrao(NATUREZAS_CARGA[0]).natureza},
             {"nome": "Q", "natureza": padrao(NATUREZAS_CARGA[1]).natureza}]
    casos += [{"nome": c.nome, "natureza": c.natureza, "psi": list(c.psi) if c.psi else None}
              for c in getattr(edificio, "casos_carga", ()) or ()]
    nomes_casos = [c["nome"] for c in casos]
    for nome in sorted({n for n in nomes_casos if nomes_casos.count(n) > 1}):
        # o TQS e a montagem acham o caso pelo nome: dois casos iguais (ou um caso do usuário «G» ou «Q») se fundem
        avisos.append(f"caso de carga «{nome}» repetido (ou igual a G/Q): no TQS as cargas dele se juntam num caso só; "
                      "renomeie no Estructo antes de enviar")
    transicao = _vigas_inteiras_de_transicao(projeto, edificio)
    plantas = [_planta(edificio, pav, nomes, avisos, projeto, transicao) for pav in edificio.pavimentos]
    _pe_direito_pelas_cotas(plantas, avisos)
    _classes_em_ordem(plantas)
    fck_vl = edificio.fck                     # PB.8e (D-1257): só o fck do edifício vai ao TQS
    if edificio.caa_projeto in ("III", "IV") and fck_vl < FCK_MINIMO_CAA_TQS:
        # rodada PB.1 (TQS V26.8.42, 05/12/2026): com CAA III ou IV o TQS recusa gravar o edifício (SaveAs com erro)
        # com vigas e lajes abaixo de C35, mesmo com a verificação de fck desligada
        avisos.append(f"CAA {edificio.caa_projeto} com vigas/lajes em C{fck_vl:g}: o TQS recusa gravar o edifício "
                      f"abaixo de C{FCK_MINIMO_CAA_TQS:g} nessa classe; suba o fck ou revise a CAA antes de enviar")
    if fck_vl > FCK_MAXIMO_VIGAS_LAJES_TQS:
        avisos.append(f"Vigas/lajes em C{fck_vl:g}: o TQS recusa gravar o edifício acima de "
                      f"C{FCK_MAXIMO_VIGAS_LAJES_TQS:g} nelas (os pilares podem passar); reduza o fck antes de enviar")
    if not escada_inteira:
        _escadas(edificio, projeto, plantas, avisos)
    if any(p.get("muros") for p in plantas):
        from estructo.tqs import ida_muros
        ida_muros.empuxos(edificio, projeto, plantas, avisos)
    # IP.1 (D-1370): o apoio elástico na planta (fundação fictícia do TQS)
    # D-2940: vai como pilar de fundação só na planta, com as molas (`apoios_planta`); o sem molas (viga direto na
    # fundação, D-1674) segue fora
    no_plano = [p for p in edificio.pilares if getattr(p, "apoio_na_planta", False)]
    por_id = {pl["id"]: pl for pl in plantas}
    sem_molas = []
    for p in no_plano:
        apoio, pl = _apoio_planta(p), por_id.get(p.nasce_pavimento_id)
        if apoio is None or pl is None:
            sem_molas.append(p.nome)
        else:
            pl.setdefault("apoios_planta", []).append(apoio)
    if sem_molas:
        avisos.append(f"{', '.join(sem_molas)}: apoio na planta sem as molas do TQS (viga direto na fundação) ainda "
                      "não vai ao TQS; lance-o lá como pilar de fundação (D-1370, D-2940)")
    pilares = [_pilar(p, nomes, avisos, edificio) for p in edificio.pilares if not getattr(p, "apoio_na_planta", False)]
    from estructo.tqs import ida_aco
    ida_aco.completar(edificio, projeto, plantas, pilares, avisos)       # MET.21d (D-3079)
    if any(c.integrado for pav in edificio.pavimentos for c in getattr(pav, "cortinas", ()) or ()):
        from estructo.tqs import ida_muros
        ida_muros.reacoes_das_cortinas(edificio, projeto, plantas, pilares, avisos)     # PB.7b (D-1176)
    if escada_inteira:
        from estructo.cargas import somatorios as som
        from estructo.tqs import ida_escadas
        ida_escadas.completar(edificio, plantas, pilares, avisos, som.peso_especifico(projeto, edificio))
    _bordos_livres(plantas, pilares, avisos)
    # PB.2 (D-1116): o pilar que nasce numa sapata ou bloco enviado nasce em «pilar ou fundação» no TQS (TSTMODEL1/2)
    em_fundacao = {n for p in plantas for f in p["fundacoes"] for n in f["pilares"]}
    for p in pilares:
        if p["nome"] in em_fundacao and p["nasce_em"] != APOIOS_PILAR[3]:
            if p["nasce_em"] != APOIOS_PILAR[0]:
                avisos.append(f"{p['nome']}: nasce em «{p['nasce_em']}» no Estructo, mas está sobre fundação; vai "
                              "nascendo na fundação")
            p["nasce_em"] = APOIOS_PILAR[3]
    return {"formato": FORMATO, "versao": VERSAO, "unidades": dict(UNIDADES),
            "edificio": {"id": edificio.id, "nome": edificio.nome, "modelo_estrutural": edificio.modelo_estrutural,
                         "fck_vigas_lajes": edificio.fck, "fck_pilares": edificio.fck_pilares,
                         "fck_fundacoes": edificio.fck_fundacoes, "caa": edificio.caa,
                         "caa_projeto": edificio.caa_projeto, "cobrimentos": cobrimentos(edificio)},
            "casos": casos, "plantas": plantas, "pilares": pilares, "avisos": avisos,
            **({"analise": analise(projeto, edificio)} if projeto is not None else {})}


def _apoio_planta(p) -> dict | None:
    """D-2940: o apoio elástico na planta (IP.1, D-1370) para a ponte: a seção (cm) e as molas em tf/m e tf·m/rad, na
    ordem das do LDF: «ELA» do pórtico (RX RY RZ TX TY TZ) e «CML» da grelha (RX RY TZ). None sem todas as molas."""
    molas = (p.mola_base_rotacao, p.mola_base_torcao, p.mola_base_horizontal, p.mola_base_vertical, p.mola_rotacao,
             p.mola_translacao)
    if any(m is None for m in molas) or not p.lances or p.forma not in ("Retangular", "Circular"):
        return None
    giro, torcao, horizontal, vertical, giro_g, vertical_g = map(_tf, molas)
    (lance,) = _pilar(p, {}, [])["lances"][:1]
    return {"nome": p.nome, **{k: v for k, v in lance.items() if k != "planta"},
            "ela": [giro, giro, torcao, horizontal, horizontal, vertical], "cml": [giro_g, giro_g, vertical_g],
            "ficticio": bool(p.ficticio), "detalhar": bool(p.detalhar)}


def _classes_em_ordem(plantas: list[dict]) -> None:
    """D-2941: o TQS só grava o edifício com as classes dos pisos em ordem (subsolo, térreo, … ático), de baixo para
    cima. O pavimento sem classe própria («Outro» vai como 7, Tipo) abaixo de um de classe menor recebe a do vizinho de
    baixo (na base, a do de cima). D-3793 (sondas de 26/12/2026): também não grava com a classe Fundação (1) em dois
    pisos, nem com Subsolo (2, onde cai a Garagem) acima do térreo; a segunda fundação vai como Subsolo e a garagem
    elevada como Primeiro (6), a mesma do Sobressolo."""
    for i, p in enumerate(plantas):
        if p["tipo"] in CLASSES and p["tipo"] != "Outro":
            continue
        acima = [q["classe"] for q in plantas[i + 1:] if q["tipo"] in CLASSES and q["tipo"] != "Outro"]
        if acima and p["classe"] > min(acima):
            p["classe"] = plantas[i - 1]["classe"] if i else min(acima)
    for i, p in enumerate(plantas[1:], 1):
        maior = max(q["classe"] for q in plantas[:i])
        if p["classe"] <= 2 < maior:
            p["classe"] = min([6, *(q["classe"] for q in plantas[i + 1:] if q["classe"] >= maior)])
        elif p["classe"] == 1:
            p["classe"] = 2


TOL_BORDO = 3.0          # cm além da meia largura da viga: o bordo da laje no eixo ou na face da viga é apoiado


def _secoes_na_planta(pilares: list[dict], planta: str) -> list[list[tuple[float, float]]]:
    """Contornos (cm) das seções dos lances que chegam à planta, como `montar_no_tqs.pilares_da_planta`."""
    saida = []
    for pil in pilares:
        for lc in pil["lances"]:
            if lc["planta"] != planta:
                continue
            cx, cy = lc["centro"]
            if lc["secao"] == "P":
                saida.append([tuple(q) for q in lc["poligono"]])
                continue
            a = math.radians(lc.get("angulo", 0.0))
            c, sn = math.cos(a), math.sin(a)
            saida.append([(cx + u * c - v * sn, cy + u * sn + v * c)
                          for u, v in ((-lc["b"] / 2, -lc["h"] / 2), (lc["b"] / 2, -lc["h"] / 2),
                                       (lc["b"] / 2, lc["h"] / 2), (-lc["b"] / 2, lc["h"] / 2))])
    return saida


def _dist_borda(q, contorno) -> float:
    return min(_dist_ponto_segmento(q, a, b) for a, b in zip(contorno, contorno[1:] + contorno[:1]))


def _no_pilar(q, contorno) -> bool:
    return pg.ponto_no_poligono(q, contorno) != pg.FORA or _dist_borda(q, contorno) <= TOL_BORDO


def _bordo_na_viga(a, b, vigas) -> bool:
    """O bordo a–b corre sobre a faixa de uma viga (paralelo, com o meio a até b/2 + TOL_BORDO do eixo)."""
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    e = (b[0] - a[0], b[1] - a[1])
    le = math.hypot(*e)
    for pontos, largura in vigas:
        for p, q in zip(pontos, pontos[1:]):
            s = (q[0] - p[0], q[1] - p[1])
            ls = math.hypot(*s)
            if le < 1e-9 or ls < 1e-9 or abs(e[0] * s[1] - e[1] * s[0]) / (le * ls) > 0.02:
                continue
            if _dist_ponto_segmento(m, p, q) <= largura / 2 + TOL_BORDO:
                return True
    return False


def _maior_medida(secao) -> float:
    return max(math.dist(p, q) for p in secao for q in secao)


def _bordos_livres(plantas: list[dict], pilares: list[dict], avisos: list[str]) -> None:
    """PB.8 (rodadas 7 e 8 da OBRA-1, D-1178): bordos de laje sem viga embaixo (balanço, laje encostada em laje) vão
    ao TQS como contorno auxiliar de laje (`CreateSlabContour`), senão o `CreateSlab` não acha o contorno fechado e a
    laje não nasce (as lajes em balanço da OBRA-1; o furo F2 na laje que faltou derrubou o FXEXTME). Apoiado é o bordo
    que corre sobre uma viga (ou muro, cortina) ou fica dentro/na face de um pilar: o TQS fecha a laje pelo pilar (no
    LDF o lado leva o nome do pilar, não LIV), e o contorno solto dentro do pilar derruba o FXEXTME (chanfro da L102
    no P24, rodada 7). Na rodada 8, deixar no Estructo a laje com bordo dentro de pilar pegou lajes que nascem bem."""
    for p in plantas:
        vigas = [([tuple(x) for x in v["pontos"]], float(v["b"]))
                 for v in (*p["vigas"], *p.get("muros", ()), *p.get("cortinas", ()))]
        secoes = _secoes_na_planta(pilares, p["nome"])
        ficam = []
        for lj in p["lajes"]:
            c = [tuple(q) for q in lj["contorno"]]
            erro = pg.problemas_poligono([(x / 100, y / 100) for x, y in c])
            fechadura = erro == ["vértice repetido"] and _fechadura(c)
            if fechadura:
                # PB.8e (D-1256): L203 da OBRA-1, anel em balanço gravado pelo TQS como um polígono só, com o «corte de
                # fechadura» (a diagonal percorrida na ida e na volta): o corte vai como um contorno auxiliar só
                erro = []
            # PB.8e (D-1256, rodada 1): mandada como está, a L102 com a lasca de 3,9° nasceu no TQS com outra área
            # (48 260 × 51 526 cm² do original) e o FXEXTME da planta parou: a lasca continua no Estructo
            erro = erro or ([] if fechadura else _lasca(c))
            if erro:
                # rodada 9 (L102 da OBRA-1): contorno que volta e cruza outro lado (polígono não simples); o contorno
                # auxiliar dele derruba o FXEXTME e o TQS não fecha a laje como no Estructo
                avisos.append(f"{p['nome']}, {lj['nome']}: contorno da laje não é simples ({erro[0]}); a laje fica no "
                              "Estructo, com os furos e as cargas da planta dentro dela; corrija o contorno e reenvie "
                              "(D-1178)")
                ficam.append(c)
                lj["_fica"] = True
                continue
            livres = []
            for a, b in zip(c, c[1:] + c[:1]):
                if _bordo_na_viga(a, b, vigas):
                    continue
                m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                # VI.11e6: o meio na face só vale para o bordo que cabe nela; o lado inteiro da laje com um pilar faceado no meio vai ao TQS
                if any(all(_no_pilar(q, s) for q in (a, b))
                       or (_dist_borda(m, s) <= TOL_BORDO and math.dist(a, b) <= _maior_medida(s) + 2 * TOL_BORDO) for s in secoes):
                    continue
                livres.append([list(a), list(b)])
            livres = _sem_sobrepostos(livres)
            if livres:
                lj["bordos_livres"] = livres
        if ficam:
            nomes = {lj["nome"] for lj in p["lajes"] if lj.get("_fica")}
            p["lajes"] = [lj for lj in p["lajes"] if not lj.get("_fica")]
            p["aberturas"] = [a for a in p.get("aberturas", ()) if a.get("laje") not in nomes]
            p["cargas"] = [k for k in p.get("cargas", ()) if not any(_carga_dentro(k, c) for c in ficam)]


def _no_segmento(q, a, b, tol: float = 0.5) -> bool:          # cm
    return _dist_ponto_segmento(q, a, b) <= tol


def _sem_sobrepostos(livres: list) -> list:
    """PB.8e (D-1256): tira o bordo livre que fica inteiro sobre outro da mesma laje (o corte da fechadura da L203 volta
    pelo mesmo caminho, partido num nó do meio): um contorno auxiliar por trecho de reta."""
    saida = []
    for i, (a, b) in enumerate(livres):
        coberto = any(j != i and _no_segmento(a, *outro) and _no_segmento(b, *outro)
                      and not (j > i and all(_no_segmento(x, a, b) for x in outro))
                      for j, outro in enumerate(livres))
        if not coberto:
            saida.append([a, b])
    return saida


def _fechadura(contorno) -> bool:
    """PB.8e (D-1256): contorno com «corte de fechadura»: os vértices repetidos ficam todos sobre um par de lados
    colineares percorridos em sentidos opostos (a diagonal que liga a borda de fora à de dentro do anel)."""
    c = [tuple(map(float, q)) for q in contorno]
    n = len(c)
    lados = [(c[i], c[(i + 1) % n]) for i in range(n)]
    cortes = []
    for i, (a, b) in enumerate(lados):
        for j, (p, q) in enumerate(lados):
            # lados vizinhos que voltam um sobre o outro são um espinho, não um corte
            if j <= i + 1 or (i == 0 and j == n - 1) or math.dist(a, b) < 1e-6 or math.dist(p, q) < 1e-6:
                continue
            u, v = (b[0] - a[0], b[1] - a[1]), (q[0] - p[0], q[1] - p[1])
            paralelos = abs(u[0] * v[1] - u[1] * v[0]) <= 1e-3 * math.hypot(*u) * math.hypot(*v)
            opostos = u[0] * v[0] + u[1] * v[1] < 0
            if paralelos and opostos and (_no_segmento(p, a, b) or _no_segmento(a, p, q)):
                cortes += [(a, b), (p, q)]
    if not cortes:
        return False
    repetidos = {q for k, q in enumerate(c) if any(math.dist(q, r) <= 1e-3 for r in c[k + 1:])}
    return all(any(_no_segmento(q, a, b) for a, b in cortes) for q in repetidos) and abs(pg.area(c)) > 0


ANGULO_LASCA = 5.0       # graus: abaixo disso o vértice é uma lasca (pico quase degenerado)


def _lasca(contorno) -> list[str]:
    """Rodada 10 (L102 da OBRA-1): o lado que volta 311 cm quase sobre o anterior (3,9°, 21 cm de altura) não cruza
    nada nem repete vértice, mas o contorno auxiliar dele derruba o FXEXTME. Vértice com ângulo abaixo de ANGULO_LASCA
    entre os dois lados = lasca."""
    n = len(contorno)
    for i in range(n):
        a, b, c = contorno[i - 1], contorno[i], contorno[(i + 1) % n]
        u, v = (a[0] - b[0], a[1] - b[1]), (c[0] - b[0], c[1] - b[1])
        lu, lv = math.hypot(*u), math.hypot(*v)
        if lu < 1e-9 or lv < 1e-9:
            continue
        cos = max(-1.0, min(1.0, (u[0] * v[0] + u[1] * v[1]) / (lu * lv)))
        if math.degrees(math.acos(cos)) < ANGULO_LASCA:
            return [f"lasca de {math.degrees(math.acos(cos)):.1f}° no vértice ({b[0]:g}; {b[1]:g})"]
    return []


def _carga_dentro(carga: dict, contorno) -> bool:
    """Carga da planta (concentrada pelo ponto, linear pelo meio, por área pelo centro) dentro do contorno (cm)."""
    if carga.get("ponto") is not None:
        q = carga["ponto"]
    elif carga.get("pontos"):
        pts = carga["pontos"]
        q = ((pts[0][0] + pts[-1][0]) / 2, (pts[0][1] + pts[-1][1]) / 2)
    elif carga.get("poligono"):
        q = pg.centroide([tuple(x) for x in carga["poligono"]])
    else:
        return False
    return pg.ponto_no_poligono(tuple(q), contorno) != pg.FORA


def _vigas_das_contencoes(pav) -> list:
    """Vigas provisórias (só para dividir as lajes na cópia) no eixo da viga-cortina dos muros e da viga de coroamento
    das cortinas, como a ida as manda ao TQS (`ida_muros`)."""
    from estructo.modelo import cortinas as mc
    from estructo.modelo.elementos import Viga
    from estructo.tqs import ida_muros
    saida = []
    for m in getattr(pav, "muros", ()) or ():
        if len(m.pontos) >= 2:
            try:
                saida.append(Viga(m.nome, b=ida_muros.espessura_media(m), pontos=list(ida_muros.eixo_do_fuste(m))))
            except (ValueError, TypeError):
                continue
    for c in getattr(pav, "cortinas", ()) or ():
        pts = mc.pontos_da_viga(c)
        if len(pts) >= 2:
            saida.append(Viga(c.nome, b=float(c.largura_viga), pontos=[tuple(map(float, q)) for q in pts]))
    return saida


def _com_lajes_divididas(edificio, avisos: list[str]):
    """Cópia do edifício com as lajes cruzadas por viga já divididas (D-510); sem laje cruzada, o próprio edifício."""
    import copy

    from estructo.modelo.contorno_lajes import dividir_pelas_vigas
    copia = None
    for k, pav in enumerate(edificio.pavimentos):
        if not pav.vigas or not pav.lajes:
            continue
        teste = copy.deepcopy(pav)
        antes = {lj.id: lj.nome for lj in teste.lajes}
        # PB.6 (D-1174): a viga de um nível auxiliar (PAX) está abaixo da planta e não divide as lajes dela
        do_pax = [v for v in teste.vigas if v.nivel_auxiliar]
        teste.vigas = [v for v in teste.vigas if not v.nivel_auxiliar]
        reais = [v.id for v in teste.vigas]
        # PB.7b (rodada EST-PB7B): a viga-cortina do muro e a de coroamento da cortina vão ao TQS como vigas e fecham os
        # painéis das lajes como elas (a L4 do Piso 2 cruzada pela V9, que termina na CE1, saiu dividida no TQS)
        teste.vigas += _vigas_das_contencoes(pav)
        dividiu = dividir_pelas_vigas(edificio, teste, reais)
        teste.vigas = [v for v in teste.vigas if v.id in reais] + do_pax
        if not dividiu:
            continue
        if copia is None:
            copia = copy.deepcopy(edificio)
        copia.pavimentos[k] = teste
        divididas = sorted(nome for i, nome in antes.items()
                           if next(lj for lj in teste.lajes if lj.id == i).contorno
                           != next(lj for lj in pav.lajes if lj.id == i).contorno)
        novas = sorted(lj.nome for lj in teste.lajes if lj.id not in antes)
        avisos.append(f"{pav.nome}: laje(s) {', '.join(divididas)} cruzada(s) por viga sai(em) dividida(s), como o TQS "
                      f"faz; partes novas {', '.join(novas)} (D-510)")
    return edificio if copia is None else copia


def gravar(edificio, caminho, projeto=None, escada_inteira: bool = False) -> dict[str, Any]:
    """Grava o pacote em JSON (UTF-8) e devolve o dicionário. Nunca grava na pasta do TQS: quem chama escolhe o
    arquivo; a montagem no TQS é outra etapa (T.11c). Com o projeto, leva também os tipos de análise (`analise`)."""
    dados = pacote(edificio, projeto, escada_inteira)
    Path(caminho).write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    return dados
