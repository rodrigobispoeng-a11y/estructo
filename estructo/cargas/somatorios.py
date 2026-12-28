"""K.4a: peso próprio e somatório das cargas por caso e por ocorrência de planta (TOLERANCIAS item 3). Sem Qt.

Equilíbrio puro, sem modelo: é o número que os geradores (K.4b) têm de devolver como soma das cargas aplicadas e que
se compara com o somatório do TQS. Casos, como no TQS: peso próprio ("PP"), permanente adicional ("Permanente") e
variável ("Variável"). Hipóteses em DUVIDAS D-57:
- peso próprio contado uma vez só (decisão do Eng. Rodrigo, 10/11/2026, D-57; K.4b, D-58): γ × volume de cada
  elemento depois do recorte dos encontros (pilar > viga > laje; entre vigas, a mais alta; cantos em L fechados),
  o mesmo de `geometria.encontros` (geometria simplificada do ADR-0006); γ = critério
  `peso_especifico_concreto_armado` (25 kN/m³, NBR 6120:2019, tabela 1); viga com `sem_peso_proprio` não pesa
  e fica fora do recorte (a laje e as vigas vizinhas não perdem volume para ela);
- o lance de pilar pesa na planta de cota mais próxima do topo dele, entre as que ficam acima da base (o lance que
  sustenta a planta); o lance acima da planta mais alta pesa nela;
- laje nervurada (K.3d8a, D-99): volume de maciça menos os vazios da fôrma com centro dentro do contorno (fórmula do
  prismatoide, `formas_nervura.volume_do_vazio`); enchimento dos vazios em parcela própria do peso próprio. Sem a
  geometria dos vazios (ou fôrma unidirecional sem o comprimento da peça): peso de maciça com a espessura total (γ·h), limite
  superior, hipótese conservadora com aviso;
- S.5 (22/11/2026): laje treliçada com os blocos distribuídos: volume de maciça menos o volume dos blocos (prisma de
  seção trapezoidal: área em planta média entre a face de baixo e a de cima × altura do bloco, exato porque só a
  largura varia), com o enchimento (EPS, cerâmica) na parcela própria; sem blocos, a maciça conservadora de antes;
- as cargas lançadas na laje valem na área do contorno desenhado (até o eixo das vigas), menos furos e aberturas;
- K.4d: a carga linear na laje (parede) vale valor × comprimento da polilinha, numa parcela própria por linha
  (`parte` = "linear:<n>"), para o gerador a levar às barras perto da linha e não à laje toda (D-111);
- K.9b1: escada (lance) com peso próprio γ · (h / cos α + e / 2) × área em projeção e cargas na área em projeção
  (D-115), sem recorte de encontros;
- fatia 1 da frente de cargas (22/11/2026): a carga pontual da planta (D-461) entra pelo valor, numa parcela própria
  (`parte` = "pontual", `elemento_id` = o da carga), para o gerador a levar ao ponto e não a um elemento; o caso do
  usuário soma no caso padrão da natureza dele (D-460) e aparece entre colchetes na descrição.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field, replace

from estructo import criterios as cr
from estructo.aco.materiais import PESO_ESPECIFICO as PESO_DO_ACO
from estructo.geometria import poligonos as pg
from estructo.modelo import cargas_da_calha
from estructo.modelo import cargas_steel_deck as csd
from estructo.modelo import elementos as el
from estructo.modelo import pavimento_tipo as pt
from estructo.modelo import peso_pecas
from estructo.cargas import escadas_helicoidais, guarda_corpos, pisos_metalicos
from estructo.modelo.barras_metalicas import pavimento_da_barra, pavimento_da_cota, pecas_da_linha
from estructo.modelo.casos_carga import nome_do_caso
from estructo.modelo.ids import ordem_estavel
from estructo.modelo import cargas_3d as c3
from estructo.modelo.nos_metalicos import NoMetalico

CASOS = ("PP", "Permanente", "Variável")
CASO_DA_NATUREZA = {"Permanente": "Permanente", "Variável": "Variável"}


@dataclass(frozen=True)
class Parcela:
    caso: str
    elemento_id: str
    nome: str
    descricao: str          # "peso próprio" ou a descrição/origem da carga lançada
    intensidade: float      # kN/m² (laje) ou kN/m (viga)
    medida: float           # m² ou m
    total: float            # kN
    parte: str = ""         # K.4d: "linear:<n>" na carga linear n (0, 1, ...) da laje; vazio no resto


@dataclass
class Somatorio:
    pavimento_id: str
    ocorrencia: int
    parcelas: list[Parcela] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    # K.3d5c (D-1072): os vazios descontados do peso próprio de cada nervurada, laje → [(base em planta, volume m³)],
    # para a grelha tirar o peso de cada vazio das barras em volta dele
    vazios: dict[str, list[tuple[list[tuple[float, float]], float]]] = field(default_factory=dict)
    # VI.11z28 (D-2357): por laje, (área das cargas distribuídas, a mesma sem descontar os pilares) em m²; a grelha do
    # TQS espalha a carga de área com a segunda («Área onde foi distribuída carga» do <planta>.LST)
    areas_grelha: dict[str, tuple[float, float]] = field(default_factory=dict)
    # VI.11d3c5 (D-2455): lajes que alguma viga corta (apoiadas em vigas); o PP delas também vai à grelha com a 2ª área
    lajes_com_vigas: set[str] = field(default_factory=set)

    def total(self, caso: str) -> float:
        return sum((p.total for p in self.parcelas if p.caso == caso), 0.0)

    def por_caso(self) -> dict[str, float]:
        return {c: self.total(c) for c in CASOS}


def peso_especifico(projeto, edificio) -> float:
    v = cr.valor_efetivo("peso_especifico_concreto_armado", projeto.criterios, edificio.norma, edificio=edificio.id)
    return float(v.valor)


def area_da_laje(laje, aberturas: list) -> float:
    """m²: contorno menos furos e aberturas da laje (fórmula de Gauss pela `poligonos.area`)."""
    if len(laje.contorno) < 3:
        return 0.0
    vazios = [f for f in laje.furos if len(f) >= 3] + [a for a in aberturas if len(a) >= 3]
    return abs(pg.area(laje.contorno)) - sum(abs(pg.area(v)) for v in vazios)


# D-378 (29/11/2026, rodada R1 da ponte TQS × Estructo): o TQS aplica a carga distribuída da laje só na área dela entre
# as faces das vigas e dos pilares (o AREA de cada laje no LDF); o Estructo usava o contorno nos eixos das vigas (+6 % no
# Tipo do edifício-exemplo). Critério `cargas_area_laje`; padrão como o TQS (D-373, «manter como o TQS»)
AREA_ENTRE_FACES, AREA_CONTORNO = "Entre as faces das vigas e pilares (TQS)", "Contorno da laje (eixos das vigas)"


def area_entre_faces(projeto, edificio) -> bool:
    v = cr.valor_efetivo("cargas_area_laje", projeto.criterios, edificio.norma, edificio=edificio.id)
    return v.valor != AREA_CONTORNO


# VI.10d9f (D-1676, OBRA-4 × TQS): as cargas lançadas no lance de escada valem na área inclinada (projeção / cos α),
# como o GREFOR.LST do TQS (carga lançada do lance = q × área / cos α); critério `cargas_area_escada`
ESCADA_INCLINADA, ESCADA_PROJECAO = "Área inclinada do lance (TQS)", "Projeção horizontal"


def escada_na_area_inclinada(projeto, edificio) -> bool:
    v = cr.valor_efetivo("cargas_area_escada", projeto.criterios, edificio.norma, edificio=edificio.id)
    return v.valor != ESCADA_PROJECAO


def area_de_carga(laje, cortadores, area_contorno: float) -> float:
    """D-378: m² da laje para as cargas distribuídas: o prisma da laje (contorno menos furos e aberturas) menos, em planta,
    a união das vigas e dos lances de pilar cuja faixa de cotas cruza a da laje (pilar > viga > laje, como no recorte
    dos encontros; viga de outro nível, abaixo ou acima, não tira área: medido no LDF de um edifício real do TQS V22,
    em que o AREA bate com esta regra em 27 de 31 lajes, a menos de 1 cm², e as outras 4 ficam a menos de 0,4 %;
    números na pasta privada). Viga sem peso próprio fica fora (D-58), como no peso próprio. Sem prisma, o contorno."""
    if laje is None:
        return area_contorno
    from estructo.geometria import solidos as sol
    cruzam = [c.contorno for c in cortadores if c.z0 < laje.z1 - 1e-6 and c.z1 > laje.z0 + 1e-6]
    if not cruzam:
        return area_contorno
    return sum(abs(pg.area(c)) - sum(abs(pg.area(f)) for f in furos)
               for c, furos in sol._uniao_menos(laje.contorno, laje.furos, cruzam))


def _capiteis_da_macica(edificio, pavimento_id: str, r) -> tuple[float, float]:
    """D-2460: (área dos capitéis da laje maciça dentro dela e fora dos pilares da planta, m²; altura a mais, m)."""
    h = float(getattr(r, "espessura_capitel", 0.0) or 0.0)
    polis = [[tuple(map(float, q)) for q in c] for c in (getattr(r, "capiteis_macica", None) or ()) if len(c) >= 3]
    if getattr(r, "nervura", None) is not None or not polis or not h > float(r.espessura) + 1e-9 \
            or len(r.contorno) < 3:
        return 0.0, 0.0
    from estructo.geometria.solidos import caixa_do_pilar
    contorno = [tuple(map(float, q)) for q in r.contorno]
    pilares = [caixa_do_pilar(p, lc) for p in edificio.pilares for lc in p.lances if lc.pavimento_id == pavimento_id]
    area = sum(pg.area_comum(c, contorno) - sum(pg.area_comum(c, pp) for pp in pilares) for c in polis)
    return max(area, 0.0), h - float(r.espessura)


def comprimento_da_viga(viga) -> float:
    return pg.comprimento([tuple(p) for p in viga.pontos]) if len(viga.pontos) >= 2 else 0.0


def somar(projeto, edificio, pavimento_id: str, ocorrencia: int = 1, memo: dict | None = None) -> Somatorio:
    """`memo` (JA.8): um dicionário vazio passado a todas as chamadas de uma leitura do mesmo edifício guarda os
    sólidos dos pilares e as cotas das ocorrências entre elas (o resultado é o mesmo)."""
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    gama = peso_especifico(projeto, edificio)
    s = Somatorio(pavimento_id, ocorrencia)
    volumes = _volumes_recortados(edificio, pav, ocorrencia, memo)
    nomes = {p.id: p.nome for p in edificio.pilares}
    inst = next(i for i in edificio.instancias_de(pavimento_id) if i.indice == ocorrencia)
    for pilar_id, v in sorted(volumes["Pilar"].items()):
        s.parcelas.append(Parcela("PP", pilar_id, nomes.get(pilar_id, pilar_id),
                                  f"peso próprio do lance que chega à cota {inst.cota:g} m", gama, v, gama * v))
    for pilar_id, v in sorted(volumes["Aco"].items()):                                  # MET.20b2: os lances em perfil
        s.parcelas.append(Parcela("PP", pilar_id, nomes.get(pilar_id, pilar_id),
                                  f"peso próprio do perfil que chega à cota {inst.cota:g} m", PESO_DO_ACO, v, PESO_DO_ACO * v))
    if edificio.conjuntos_metalicos:                                                     # AS.10: a escada marinheiro presa no pilar
        memo = {} if memo is None else memo
        if (do_aco := memo.get("guarda_corpos")) is None:
            do_aco = memo["guarda_corpos"] = guarda_corpos.pesos(edificio)               # uma vez por leitura
        for pilar in edificio.pilares if do_aco else ():
            if q := guarda_corpos.nos_lances(edificio, pilar, do_aco.get(pilar.id, 0.0)).get((pavimento_id, ocorrencia)):
                s.parcelas.append(Parcela("Permanente", pilar.id, pilar.nome, "peso da escada marinheiro", q, 1.0, q))
    if ocorrencia == 1:                                                                  # MET.20c2: a barra é do edifício
        from estructo.modelo.barras_metalicas import FORA_DO_PORTICO
        dos_guarda_corpos = memo["guarda_corpos"] if edificio.conjuntos_metalicos else {}                             # AS.5
        for barra in edificio.barras_metalicas:
            if barra.funcao not in FORA_DO_PORTICO and pavimento_da_barra(edificio, barra) == pavimento_id:
                _barra_metalica(barra, s)
                _guarda_corpo(barra, dos_guarda_corpos, s)
        for viga in pav.vigas:
            _guarda_corpo(viga, dos_guarda_corpos, s)
        _steel_deck((c for c in csd.nas_barras(edificio, gama) if pavimento_da_barra(edificio, _da_barra(edificio, c)) == pavimento_id), s)
        _calhas(edificio, pavimento_id, s)
        for no in edificio.nos_metalicos:                                                # MET.20g
            if pavimento_da_cota(edificio, no.ponto[2]) == pavimento_id:
                for c in no.cargas:
                    if c.fz:
                        s.parcelas.append(Parcela(_caso(edificio, c), no.id, no.nome, "carga no nó", c.fz, 1.0, c.fz))
    _nas_pecas(edificio, pavimento_id, ocorrencia, s)                                    # MET.35
    aberturas: dict[str, list] = {}
    for a in pav.aberturas:
        ra = pt.ler(a, pavimento_id, ocorrencia)
        aberturas.setdefault(ra.laje_id, []).append([tuple(q) for q in ra.contorno])
    entre_faces = area_entre_faces(projeto, edificio)
    from estructo.piscinas.cargas_edificio import lajes_das_piscinas
    das_piscinas = lajes_das_piscinas(pav)           # D-834: chegam pelas reações (`_piscinas`) ou vão ao solo
    for laje in sorted(pav.lajes, key=ordem_estavel):
        if laje.id in das_piscinas:
            continue
        r = pt.ler(laje, pavimento_id, ocorrencia)
        area = area_da_laje(r, aberturas.get(laje.id, []))
        if entre_faces and area > 0.0:
            area_contorno = area
            area = area_de_carga(volumes["Laje_prisma"].get(laje.id), volumes["Cortadores"], area_contorno)
            if area > 0.0:
                area_vigas = area_de_carga(volumes["Laje_prisma"].get(laje.id),
                                           [c for c in volumes["Cortadores"] if getattr(c, "tipo", "") == "Viga"],
                                           area_contorno)
                s.areas_grelha[laje.id] = (area, area_vigas)
                if area_vigas < area_contorno - 1e-9:
                    s.lajes_com_vigas.add(laje.id)
        if area <= 0.0:
            if r.cargas or getattr(r, "cargas_lineares", None):
                s.avisos.append(f"{r.nome}: laje sem contorno; as cargas dela ficam fora do somatório")
            continue
        v = volumes["Laje"].get(laje.id, 0.0)
        descricao = "peso próprio (volume sem os encontros)"
        obstaculos = list(volumes["Obstaculos"].values())
        # JA.2 (15/12/2026): os vazios livres da nervurada uma vez por laje (antes, duas: o volume e a lista)
        livres: list = []
        vazios = _vazios(r, s, obstaculos, livres, memo) if r.tipo == "Nervurada" else \
            _vazios_trelicada(r, s, obstaculos) if r.tipo == "Treliçada" else None
        if vazios is not None:
            v_vazio, n = vazios
            if r.tipo == "Nervurada":
                s.vazios[laje.id] = _lista_dos_vazios(r, obstaculos, livres)
            v -= v_vazio
            descricao = (f"peso próprio (volume sem os encontros, menos {n} blocos de enchimento)" if r.tipo == "Treliçada"
                         else f"peso próprio (volume sem os encontros, menos {n} vazios da fôrma)")
            if r.nervura.peso_enchimento > 0 and v_vazio > 0:
                s.parcelas.append(Parcela("PP", laje.id, r.nome, "peso próprio do enchimento dos vazios",
                                          r.nervura.peso_enchimento, v_vazio, r.nervura.peso_enchimento * v_vazio))
        elif r.tipo in el.LAJES_DE_PAINEIS and r.nervura is not None and r.nervura.paineis:
            v -= _vazios_dos_paineis(r.nervura, obstaculos)
            descricao = f"peso próprio de {len(r.nervura.paineis)} painéis, da capa e das faixas concretadas no local"
        elif r.tipo != "Maciça":
            descricao = "peso próprio como maciça (hipótese conservadora, D-57)"
            s.avisos.append(f"{r.nome}: laje {r.tipo.lower()} com peso próprio de maciça de {r.espessura * 100:g} cm "
                            "(hipótese conservadora: sem a fôrma e os vazios da nervura)")
        if v > 0.0:
            s.parcelas.append(Parcela("PP", laje.id, r.nome, descricao, gama, v, gama * v))
        area_cap, dh = _capiteis_da_macica(edificio, pavimento_id, r)
        if area_cap > 0.0:
            # D-2460: o capitel da maciça pesa a altura a mais sobre a área dele (fora dos pilares); vai às barras do
            # capitel na grelha (`analitico.cargas._pp_dos_capiteis_macica`), como a ARE do caso 2 do LDF do TQS
            s.parcelas.append(Parcela("PP", laje.id, r.nome, f"peso próprio dos capitéis ({dh * 100:g} cm a mais)",
                                      gama * dh, area_cap, gama * dh * area_cap, "capitel"))
        for k, c in enumerate(_validas(r)):
            reg = getattr(c, "regiao", None)
            if not reg:
                s.parcelas.append(Parcela(_caso(edificio, c), laje.id, r.nome, descricao_da_carga(c),
                                          c.valor, area, c.valor * area))
            else:                       # D-468: só a região; vai à grelha pela posição, não pelo total da laje
                ar = abs(pg.area_assinada([tuple(map(float, q)) for q in reg]))
                s.parcelas.append(Parcela(_caso(edificio, c), laje.id, r.nome,
                                          f"{descricao_da_carga(c)} (região de {ar:.2f} m²)".replace(".", ","),
                                          c.valor, ar, c.valor * ar, f"regiao:{k}"))
        for k, c in enumerate(_lineares_validas(r)):
            comp = pg.comprimento([tuple(q) for q in c.pontos])
            s.parcelas.append(Parcela(_caso(edificio, c), laje.id, r.nome,
                                      f"carga linear: {descricao_da_carga(c)}", c.valor, comp, c.valor * comp,
                                      f"linear:{k}"))
    pecas = peso_pecas.areas_do_pavimento(edificio, pavimento_id, ocorrencia, projeto.criterios)      # PRE.6d (D-2921)
    for viga in sorted(pav.vigas, key=ordem_estavel):
        r = pt.ler(viga, pavimento_id, ocorrencia)
        comp = comprimento_da_viga(r)
        v, descricao = volumes["Viga"].get(viga.id, 0.0), "peso próprio (volume sem os encontros)"
        if viga.id in pecas:
            v, descricao = peso_pecas.volume(pecas[viga.id]), "peso próprio (peça pré-moldada, com a capa)"
        if r.perfil and not r.sem_peso_proprio:
            from estructo.aco.secoes import secao
            v = secao(r.perfil).area * comp
            s.parcelas.append(Parcela("PP", viga.id, r.nome, f"peso próprio do perfil {r.perfil}", PESO_DO_ACO, v, PESO_DO_ACO * v))
        elif v > 0.0 and not r.sem_peso_proprio:
            s.parcelas.append(Parcela("PP", viga.id, r.nome, descricao, gama, v, gama * v))
        if comp <= 0.0:
            continue
        for k, c in enumerate(_validas(r)):
            if not entre_faces and (c.origem or {}).get("faixa_da_laje"):
                continue        # D-1017: com a laje até o eixo, ela já carrega a área da faixa
            t = getattr(c, "trecho", None)
            q = el.carga_linear_da_viga(c, r)          # D-1017: a carga por área vezes a largura da viga
            texto = descricao_da_carga(c)
            if getattr(c, "por_area", False):
                b = el.largura_de_carga_da_viga(r)
                texto += f" ({c.valor:.2f} kN/m² × b = {b:.2f} m)".replace(".", ",")
            if t is None:
                s.parcelas.append(Parcela(_caso(edificio, c), viga.id, r.nome, texto, q, comp, q * comp))
            else:                       # D-467: só o trecho; vai às barras pela posição, não pelo total da viga
                ln = max(0.0, min(float(t[1]), comp) - max(float(t[0]), 0.0))
                s.parcelas.append(Parcela(_caso(edificio, c), viga.id, r.nome,
                                          f"{texto} (trecho {t[0]:.2f}–{t[1]:.2f} m)".replace(".", ","),
                                          q, ln, q * ln, f"trecho:{k}"))
    _steel_deck(csd.nas_vigas(edificio, pavimento_id, ocorrencia, gama), s)
    _pisos_metalicos(edificio, pav, ocorrencia, s)
    _escadas(pav, pavimento_id, ocorrencia, gama, s, edificio, escada_na_area_inclinada(projeto, edificio))
    for c in sorted(getattr(pav, "cargas_pontuais", ()), key=ordem_estavel):     # D-461/D-462: só o FZ pesa
        for natureza in el.NATUREZAS_CARGA:
            v = c.parcela(natureza)
            if len(v) != len(el.COMPONENTES_PONTUAL) or not all(isinstance(x, (int, float)) and math.isfinite(x)
                                                                for x in v):
                raise ValueError(f"{c.nome}: carga pontual inválida ({c!r}); corrija antes do somatório")
            if v[2] != 0.0:
                s.parcelas.append(Parcela(nome_do_caso(edificio, c.caso(natureza), natureza), c.id, c.nome,
                                          f"carga pontual: {descricao_da_carga(c)}", float(v[2]), 1.0, float(v[2]),
                                          "pontual"))
    _coberturas(edificio, pav, s)
    _reservatorios(edificio, pav, s)
    _piscinas(projeto, edificio, pav, s)
    _helicoidais(edificio, pavimento_id, ocorrencia, s)
    _marcar_casos(edificio, s)
    return s


def _da_barra(edificio, carga):
    return next(b for b in edificio.barras_metalicas if b.id == carga.apoio.id)


def _steel_deck(cargas, s: Somatorio) -> None:
    """AS.9f (D-3675): a laje de steel deck nos apoios; vai às barras pela posição, que fica em `parte`: a grelha de um
    andar só serve a outro com a carga no mesmo lugar (`grelha_repetida`)."""
    for k, c in enumerate(cargas):
        comp = c.x1 - c.x0
        for caso, texto, q in (("Permanente", "peso da laje e do revestimento", c.permanente), ("Variável", "sobrecarga", c.variavel)):
            if q:
                s.parcelas.append(Parcela(caso, c.apoio.id, c.apoio.nome, f"{c.macro}: {texto} (trecho {c.x0:.2f}–{c.x1:.2f} m)".replace(".", ","), q, comp,
                                          q * comp, f"steel_deck:{k}:{c.x0:.4f}:{c.x1:.4f}"))


def _calhas(edificio, pavimento_id: str, s: Somatorio) -> None:
    """AS.9p (D-3900): o aço e a água da calha cheia, de cada suporte à terça do beiral."""
    for k, c in enumerate(cargas_da_calha.do_edificio(edificio)[0]):
        if pavimento_da_barra(edificio, c.barra) == pavimento_id:
            for caso, texto, f in (("Permanente", "calha e suporte", c.permanente), ("Variável", "água da calha cheia", c.variavel)):
                s.parcelas.append(Parcela(caso, c.barra.id, c.barra.nome, f"{c.macro}: {texto}", f, 1.0, f, f"calha:{k}"))


def _nas_pecas(edificio, pavimento_id: str, ocorrencia: int, s: Somatorio) -> None:
    """MET.35: a parte vertical das cargas lançadas nas peças e em planos. Com `parte`, porque vão ao pórtico pela posição."""
    com = {x.id: x for x in c3.com_carga(edificio)}
    for caminho in c3.caminhos(edificio) if com else ():
        peca = com.get(caminho.id)
        if peca is None:
            continue
        if caminho.tipo == "Viga":
            meu = (caminho.pavimento_id, caminho.ocorrencia) == (pavimento_id, ocorrencia)
        else:
            topo = max(p[2] for t in caminho.trechos for p in (t.a, t.b))
            meu = ocorrencia == 1 and pavimento_da_cota(edificio, topo) == pavimento_id
        for c in peca.cargas_3d if meu else ():
            kn = 0.0
            for k, t in enumerate(caminho.trechos):
                v = c3.vetor(c, caminho.eixos(k))
                if c.tipo == c3.CONCENTRADA:
                    kn += -v[2] * c.valor if t.s0 <= c.inicio and (c.inicio < t.s1 or k == len(caminho.trechos) - 1 and c.inicio <= t.s1 + c3.PLANO) else 0.0
                elif c.tipo != c3.MOMENTO:
                    pedacos = (c3._recortado(q, t.s0, t.s1) for q in c3.trechos(c, caminho.comprimento))  # noqa: SLF001
                    kn += -v[2] * c3.fator_projetado(c, t.eixo) * sum((q[1] + q[3]) / 2 * (q[2] - q[0]) for q in pedacos if q is not None)
            if abs(kn) > 1e-9:
                s.parcelas.append(Parcela(_caso(edificio, c), peca.id, peca.nome, f"carga {c.tipo.lower()} na peça", kn, 1.0, kn, "peca"))
    for c in edificio.cargas_de_plano if ocorrencia == 1 else ():
        area = c3.area(c.pontos)
        q = -c3.vetor_do_plano(c)[2] * c.valor * c3.fator_do_plano(c)
        if abs(q) > 1e-9 and pavimento_da_cota(edificio, max(p[2] for p in c.pontos)) == pavimento_id:
            s.parcelas.append(Parcela(_caso(edificio, c), c.id, c.nome, "carga em plano", q, area, q * area, "plano"))


def _guarda_corpo(apoio, pesos: dict[str, float], s: Somatorio) -> None:
    if q := pesos.get(apoio.id):
        s.parcelas.append(Parcela("Permanente", apoio.id, apoio.nome, "peso do guarda-corpo ou da escada marinheiro", q, 1.0, q))


def _pisos_metalicos(edificio, pav, ocorrencia: int, s: Somatorio) -> None:
    """AS.6 (D-3663): a carga de cada piso de grade ou de chapa nas vigas e nas barras em que ele assenta. Vai aos modelos no trecho que cada
    peça ocupa (`parte`), não no elemento inteiro."""
    cargas = pisos_metalicos.cargas(edificio)
    if not cargas:
        return
    donos = {v.id: v for v in pav.vigas}
    if ocorrencia == 1:
        donos.update((b.id, b) for b in edificio.barras_metalicas if pavimento_da_barra(edificio, b) == pav.id)
    for (macro, ident), grupo in _agrupar(cargas, lambda c: (c.macro, c.id)):
        grupo = [c for c in grupo if c.ocorrencia == ocorrencia]
        if ident not in donos or not grupo:
            continue
        for caso in pisos_metalicos.CASOS:
            total, metros = sum(c.total(caso) for c in grupo), sum(c.comprimento for c in grupo)
            if total:
                s.parcelas.append(Parcela(caso, ident, donos[ident].nome, f"piso {macro}" + (", com o peso dele" if caso == "Permanente" else ""), total / metros, metros,
                                          total, "piso"))


def _agrupar(itens, chave) -> list[tuple]:
    grupos: dict = {}
    for x in itens:
        grupos.setdefault(chave(x), []).append(x)
    return list(grupos.items())


def _barra_metalica(barra, s: Somatorio) -> None:
    from estructo.aco.secoes import secao
    from estructo.modelo.barras_metalicas import desenvolvimento
    comp, metros = desenvolvimento(barra), defaultdict(float)
    for a, b, nome in pecas_da_linha(barra):
        metros[nome] += b - a
    for nome in sorted(metros, key=lambda n: n != barra.perfil) if not barra.sem_peso_proprio else ():                 # MET.9k: na terça, o dos vãos extremos à parte
        v = secao(nome).area * metros[nome]
        s.parcelas.append(Parcela("PP", barra.id, barra.nome, f"peso próprio do perfil {nome}", PESO_DO_ACO, v, PESO_DO_ACO * v))
    for caso, q in (("Permanente", barra.carga_permanente), ("Variável", barra.carga_variavel)):
        if q:
            s.parcelas.append(Parcela(caso, barra.id, barra.nome, "carga por metro da barra", q, comp, q * comp))


def _piscinas(projeto, edificio, pav, s: Somatorio) -> None:
    """D-834: a piscina elevada pesa no pavimento pelas reações das cascas dela (características): o peso próprio do
    fundo e das paredes no caso padrão Permanente e a água no Variável (decisão do Eng. Rodrigo, 29/11/2026)."""
    from estructo.piscinas.cargas_edificio import no_solo_sobre_andar, parcelas, piscinas_elevadas
    if edificio is not None:
        s.avisos.extend(no_solo_sobre_andar(edificio, pav))
    for pis in piscinas_elevadas(pav):
        cargas = [c for c in parcelas(projeto, edificio, pav, s.avisos) if c.id == pis.id]
        for k, natureza, texto in ((0, "permanente", "peso próprio"), (1, "variavel", "água")):
            total = sum(getattr(c, natureza)[2] for c in cargas)
            if cargas and abs(total) > 1e-12:
                s.parcelas.append(Parcela(nome_do_caso(edificio, "", el.NATUREZAS_CARGA[k]), pis.id, pis.nome,
                                          f"piscina elevada: reações das cascas ({texto})", total, 1.0, total,
                                          "piscina"))


def _helicoidais(edificio, pavimento_id: str, ocorrencia: int, s: Somatorio) -> None:
    """AS.10d (D-3719): o que o pé e a chegada da escada helicoidal de aço põem nesta planta."""
    if not escadas_helicoidais.macros(edificio):
        return
    f = escadas_helicoidais.forcas(edificio)
    lista = list(f.por_planta.get((pavimento_id, ocorrencia), ()))
    if ocorrencia == 1:
        lista += [c for b in edificio.barras_metalicas if b.id in f.nas_barras and pavimento_da_barra(edificio, b) == pavimento_id for c in f.nas_barras[b.id]]
    for c, natureza, q in escadas_helicoidais.totais(lista):
        s.parcelas.append(Parcela(nome_do_caso(edificio, "", natureza), c.id, c.nome, f"escada helicoidal: {c.descricao}", q, 1.0, q, "escada helicoidal"))


def _caso(edificio, carga) -> str:
    """D-469: o caso da parcela: o do usuário (pelo nome) ou o padrão da natureza."""
    if edificio is None or not getattr(carga, "caso", ""):
        return CASO_DA_NATUREZA[carga.natureza]
    return nome_do_caso(edificio, carga.caso, CASO_DA_NATUREZA[carga.natureza])


def _marcar_casos(edificio, s: Somatorio) -> None:
    """D-460: a carga de um caso do usuário leva o nome dele na descrição da parcela (desde a fatia 4, D-469, a parcela
    também fica no caso dele)."""
    from estructo.modelo.casos_carga import caso_da_carga, cargas_do_edificio
    nomes = {}
    for _onde, dono, c in cargas_do_edificio(edificio):
        if getattr(c, "caso", "") and not isinstance(dono, NoMetalico) and not isinstance(c, (c3.CargaNaBarra, c3.CargaDePlano)):       # estas não têm descrição lançada
            nomes[id(c)] = caso_da_carga(edificio, c).nome
    if not nomes:
        return
    por_descricao = {}
    for _onde, dono, c in cargas_do_edificio(edificio):
        if id(c) in nomes:
            if dono is not c and isinstance(dono, (el.CargaCobertura, el.CargaReservatorio)):      # D-464: já marcada em _coberturas
                continue
            if dono is not c and isinstance(dono, el.CargaPontual):        # parcela da pontual (D-462)
                chave = (dono.id, nomes[id(c)], descricao_da_carga(dono), float(dono.parcela(c.natureza)[2]))
            else:                                                          # D-469: a parcela está no caso do usuário
                chave = (dono.id, nomes[id(c)], descricao_da_carga(c), float(c.valor))
            por_descricao[chave] = nomes[id(c)]
    for k, p in enumerate(s.parcelas):
        if p.caso == "PP":
            continue
        texto = p.descricao.removeprefix("carga linear: ").removeprefix("carga pontual: ")
        texto = texto.removesuffix(" (em projeção horizontal)")
        if " (trecho " in texto and texto.endswith(" m)"):          # D-467
            texto = texto[:texto.rindex(" (trecho ")]
        if " (região de " in texto and texto.endswith(" m²)"):      # D-468
            texto = texto[:texto.rindex(" (região de ")]
        nome = por_descricao.get((p.elemento_id, p.caso, texto, float(p.intensidade)))
        if nome:
            s.parcelas[k] = replace(p, descricao=f"[{nome}] {p.descricao}")





def _reservatorios(edificio, pav, s: Somatorio) -> None:
    """D-470: peso da água = γw × capacidade (NBR 6120:2019, tabela 1), uniforme na base circular."""
    import math as _m
    for c in sorted(getattr(pav, "cargas_reservatorio", ()), key=ordem_estavel):
        w = c.peso
        if not (_m.isfinite(w) and w > 0.0 and _m.isfinite(c.diametro) and c.diametro > 0.0):
            raise ValueError(f"{c.nome}: reservatório inválido; corrija antes do somatório")
        area = _m.pi * c.diametro ** 2 / 4.0
        texto = f"reservatório: {c.descricao or 'água'} ({c.capacidade:,.0f} L)".replace(",", ".")
        if c.caso_id:
            texto = f"[{nome_do_caso(edificio, c.caso_id, c.natureza)}] {texto}"
        s.parcelas.append(Parcela(nome_do_caso(edificio, c.caso_id, CASO_DA_NATUREZA[c.natureza]), c.id, c.nome, texto,
                                  w / area, area, w, "reservatorio"))


def _coberturas(edificio, pav, s: Somatorio) -> None:
    """D-464: carga de cobertura = valor (kN/m², projeção horizontal, NBR 6120:2019 Tabela 6) × área do retângulo."""
    from estructo.modelo.casos_carga import _ParcelaPontual, caso_da_carga
    for c in sorted(getattr(pav, "cargas_cobertura", ()), key=ordem_estavel):
        area = c.area
        for natureza in el.NATUREZAS_CARGA:
            v = c.parcela(natureza)
            if not math.isfinite(v):
                raise ValueError(f"{c.nome}: carga de cobertura inválida; corrija antes do somatório")
            if v == 0.0 or area <= 0.0:
                continue
            texto = f"cobertura: {c.descricao or 'telhado'}"
            if c.caso(natureza):
                texto = f"[{caso_da_carga(edificio, _ParcelaPontual(c, natureza)).nome}] {texto}"
            s.parcelas.append(Parcela(nome_do_caso(edificio, c.caso(natureza), natureza), c.id, c.nome, texto, v, area,
                                      v * area,
                                      "cobertura"))


def _escadas(pav, pavimento_id: str, ocorrencia: int, gama: float, s: Somatorio, edificio=None,
             inclinada: bool = False) -> None:
    """K.9b1 (D-115): peso próprio do lance, γ · (h / cos α + e / 2) por m² em projeção horizontal
    (`modelo.escadas.volume`), e as cargas lançadas na área em projeção ou, com `inclinada` (D-1676, como o TQS), na
    área inclinada, projeção × 1 / cos α (tg α = espelho / piso). O peso próprio fica o volume real nos dois casos.
    Sem recorte dos encontros: a escada encosta nas vigas de apoio, não as atravessa."""
    from estructo.modelo import escadas as esc
    for escada in sorted(getattr(pav, "escadas", ()), key=ordem_estavel):
        r = pt.ler(escada, pavimento_id, ocorrencia)
        try:
            v, area = esc.volume(r), esc.area_projetada(r)
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            s.avisos.append(f"{r.nome}: escada com geometria inválida, fora do somatório")
            continue
        if not (math.isfinite(v) and v > 0.0 and area > 0.0):
            s.avisos.append(f"{r.nome}: escada com geometria inválida, fora do somatório")
            continue
        s.parcelas.append(Parcela("PP", escada.id, r.nome, "peso próprio do lance (laje inclinada h/cos α e degraus e/2)",
                                  gama, v, gama * v))
        onde = "em projeção horizontal"
        if inclinada:
            area, onde = esc.area_inclinada(r), "na área inclinada, D-1676"
        for c in _validas(r):
            s.parcelas.append(Parcela(_caso(edificio, c), escada.id, r.nome,
                                      f"{descricao_da_carga(c)} ({onde})", c.valor, area,
                                      c.valor * area))


def _vazios(r, s: Somatorio, obstaculos: list, guardar: list | None = None,
            memo: dict | None = None) -> tuple[float, int] | None:
    """K.3d8a: volume dos vazios da nervurada com centro dentro do contorno (fora dos furos) e quantos são; None sem a
    geometria (cai na hipótese de maciça). O vazio cuja base (a maior, embaixo, girada pelo ângulo da fôrma) invade a
    planta de uma viga ou de um pilar não é descontado (o recorte dos encontros já tirou esse volume da laje; descontar
    de novo seria contra a segurança), com aviso."""
    from estructo.modelo.formas_nervura import volume_do_vazio
    n = getattr(r, "nervura", None)
    if n is None or not n.vazios:
        return None
    if volume_do_vazio(n.forma) is None:
        return None
    dentro, bases = _dentro_e_bases(r, memo)
    if len(dentro) < len(n.vazios):
        s.avisos.append(f"{r.nome}: {len(n.vazios) - len(dentro)} vazio(s) com o centro fora do contorno da laje; não "
                        "descontados")
    livres = _livres_com_bases(r, obstaculos, dentro, bases)
    if guardar is not None:                 # JA.2: quem chama reaproveita a lista (`_lista_dos_vazios`)
        guardar[:] = livres
    if len(livres) < len(dentro):
        s.avisos.append(f"{r.nome}: {len(dentro) - len(livres)} vazio(s) sobre viga ou pilar; não descontados")
    volumes = _volumes_dos_vazios(n.forma)
    return sum(volumes(c.medida_x, c.medida_y) for c, _ in livres), len(livres)


def _volumes_dos_vazios(forma):
    """`volume_do_vazio(forma, mx, my)` guardado por medida (JA.8b: quase todos os vazios têm a medida cheia)."""
    from estructo.modelo.formas_nervura import volume_do_vazio
    guardados: dict = {}

    def volume(mx, my):
        v = guardados.get((mx, my), guardados)
        if v is guardados:
            v = guardados[(mx, my)] = volume_do_vazio(forma, mx, my)
        return v
    return volume


def _dentro_e_bases(r, memo: dict | None = None) -> tuple[list, list]:
    """Os vazios com o centro dentro do contorno e fora dos furos e as bases deles (`_bases_dos_vazios`). Não
    dependem da ocorrência: com `memo` (JA.8b), uma vez por laje lida (a mesma nervura, contorno e furos)."""
    n = r.nervura
    chave = ("vazios", id(n), id(r.contorno), id(r.furos))
    guardado = memo.get(chave) if memo is not None else None
    if guardado is not None and guardado[0] is n and guardado[1] is r.contorno and guardado[2] is r.furos:
        return guardado[3], guardado[4]
    contorno = [tuple(q) for q in r.contorno]
    furos = [[tuple(q) for q in f] for f in r.furos if len(f) >= 3]
    dentro = [c for c in n.vazios if pg.ponto_no_poligono(tuple(c.centro), contorno) == pg.DENTRO
              and all(pg.ponto_no_poligono(tuple(c.centro), f) == pg.FORA for f in furos)]
    bases = _bases_dos_vazios(n, dentro)
    if memo is not None:                    # guarda as referências: o id não é reaproveitado enquanto o memo vive
        memo[chave] = (n, r.contorno, r.furos, dentro, bases)
    return dentro, bases


def _livres(r, obstaculos: list, dentro: list | None = None) -> list:
    """Os vazios da nervurada descontados do peso próprio (`_vazios`): centro dentro do contorno, fora dos furos, e
    base sem invadir viga ou pilar. `dentro` (JA.8): os vazios com o centro dentro, se quem chama já os tem."""
    return [c for c, _ in _livres_com_bases(r, obstaculos, dentro)]


def _livres_com_bases(r, obstaculos: list, dentro: list | None = None, bases: list | None = None) -> list:
    """[(vazio, base)] dos vazios da nervurada descontados do peso próprio (`_vazios`): centro dentro do contorno,
    fora dos furos, e base sem invadir viga ou pilar. `dentro` e `bases` (JA.8): os de `_dentro_e_bases`."""
    n = r.nervura
    if dentro is None:
        dentro, bases = _dentro_e_bases(r)
    elif bases is None:
        bases = _bases_dos_vazios(n, dentro)
    if not obstaculos:
        return list(zip(dentro, bases))
    # PG.28 (11/12/2026): a base de cada vazio uma vez só (antes, refeita para cada obstáculo); a mesma pergunta.
    # JA.2 (15/12/2026): cada base só contra os obstáculos cuja caixa não está separada da dela por mais de pg.TOL, o
    # MESMO teste com que `se_sobrepoem` responde «não» de saída (os outros dariam False): mesmo resultado, sem os
    # ~7 milhões de chamadas da OBRA-7. JA.8: as caixas de todas as bases de uma vez (as mesmas comparações).
    perto = _perto_de_todas(bases, _caixas(obstaculos))
    return [(c, base) for c, base, ks in zip(dentro, bases, perto)
            if not any(pg.se_sobrepoem(base, obstaculos[k]) for k in ks)]


def _caixas(obstaculos: list):
    """(xmin, xmax, ymin, ymax) de cada obstáculo, em vetores (numpy), na ordem da lista."""
    import numpy as np
    if not obstaculos:
        return None
    return tuple(np.array(v, dtype=float) for v in zip(*(
        (min(q[0] for q in o), max(q[0] for q in o), min(q[1] for q in o), max(q[1] for q in o)) for o in obstaculos)))


def _perto(poligono, caixas) -> list[int]:
    """Índices dos obstáculos cuja caixa não fica separada da do polígono por mais de pg.TOL (o teste de saída de
    `pg.se_sobrepoem`, com as mesmas comparações em ponto flutuante)."""
    import numpy as np
    xmin, xmax, ymin, ymax = caixas
    xs, ys = [q[0] for q in poligono], [q[1] for q in poligono]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    separadas = (x0 > xmax + pg.TOL) | (xmin > x1 + pg.TOL) | (y0 > ymax + pg.TOL) | (ymin > y1 + pg.TOL)
    return np.flatnonzero(~separadas).tolist()


def _perto_de_todas(poligonos: list, caixas) -> list[list[int]]:
    """`_perto` de cada polígono, com as caixas de todos de uma vez (mesmas comparações em ponto flutuante)."""
    import numpy as np
    if not poligonos:
        return []
    xmin, xmax, ymin, ymax = caixas
    pts = np.array(poligonos, dtype=float)               # n × 4 × 2 (as bases são retângulos)
    x0, x1 = pts[:, :, 0].min(axis=1)[:, None], pts[:, :, 0].max(axis=1)[:, None]
    y0, y1 = pts[:, :, 1].min(axis=1)[:, None], pts[:, :, 1].max(axis=1)[:, None]
    separadas = (x0 > xmax + pg.TOL) | (xmin > x1 + pg.TOL) | (y0 > ymax + pg.TOL) | (ymin > y1 + pg.TOL)
    return [np.flatnonzero(~linha).tolist() for linha in separadas]


def _lista_dos_vazios(r, obstaculos: list, livres: list | None = None) -> list[tuple[list[tuple[float, float]], float]]:
    """K.3d5c (D-1072): [(base inferior em planta, volume m³)] dos vazios descontados (`_livres`); `livres`: os
    que `_vazios` já achou (JA.2)."""
    n = r.nervura
    livres = _livres_com_bases(r, obstaculos) if livres is None else livres
    volumes = _volumes_dos_vazios(n.forma)
    return [(base, volumes(c.medida_x, c.medida_y)) for c, base in livres]


def _vazios_trelicada(r, s: Somatorio, obstaculos: list) -> tuple[float, int] | None:
    """S.5: volume dos blocos de enchimento da treliçada com centro dentro do contorno (fora dos furos) e quantos são;
    None sem blocos (cai na maciça). Cada bloco é um prisma de seção trapezoidal (só a largura varia com a altura):
    V = h · (A_inferior + A_superior) / 2, exato. O bloco que entra na planta de viga ou pilar é descontado só na parte
    fora dela, pela fração da pegada (D-1815; o recorte dos encontros já tirou o volume sob a viga), com aviso."""
    from estructo.modelo import enchimentos as en
    n = getattr(r, "nervura", None)
    if n is None or not n.vazios or n.forma.tipo != "unidirecional" or en.validar_forma(n.forma):
        return None
    contorno = [tuple(q) for q in r.contorno]
    furos = [[tuple(q) for q in f] for f in r.furos if len(f) >= 3]
    dentro = [c for c in n.vazios if pg.ponto_no_poligono(tuple(c.centro), contorno) == pg.DENTRO
              and all(pg.ponto_no_poligono(tuple(c.centro), f) == pg.FORA for f in furos)]
    if len(dentro) < len(n.vazios):
        s.avisos.append(f"{r.nome}: {len(n.vazios) - len(dentro)} bloco(s) com o centro fora do contorno da laje; não "
                        "descontados")
    volume, contados, parciais = 0.0, 0, 0
    caixas = _caixas(obstaculos)            # JA.2: só os obstáculos de caixa próxima (mesmo teste de saída)
    for c in dentro:
        inf = en.contorno_da_cubeta(n.forma, n.angulo, c, "inferior")
        sup = en.contorno_da_cubeta(n.forma, n.angulo, c, "superior")
        pegada = en.contorno_da_cubeta(n.forma, n.angulo, c, "pegada")
        encolhida = [(x - 1e-3 * math.copysign(1, x - c.centro[0]), y - 1e-3 * math.copysign(1, y - c.centro[1]))
                     for x, y in pegada]
        invadidos = [obstaculos[k] for k in (_perto(encolhida, caixas) if caixas is not None else ())
                     if pg.se_sobrepoem(encolhida, obstaculos[k])]
        fora = 1.0
        if invadidos:
            # D-1815 (OBRA-9, superelemento da laje do TQS V22, FOR0005MSE.GRE): o bloco encostado na viga que entra
            # alguns centímetros na planta dela (L302/L303 da Cobertura: 1,7 cm sob a V301 e a V304) é descontado na
            # parte fora da viga ou do pilar, pela fração da pegada que fica fora (o recorte dos encontros já tirou o
            # volume sob a viga). Antes o bloco inteiro ficava sem desconto: a L302 pesava 2,68 kN/m² × 1,82 do TQS
            from shapely.geometry import Polygon
            from shapely.ops import unary_union
            base = Polygon(pegada)
            comum = base.intersection(unary_union([Polygon(o).buffer(0) for o in invadidos])).area
            fora = max(0.0, 1.0 - comum / base.area) if base.area > 0.0 else 0.0
            if fora <= 1e-9:
                continue
            parciais += 1
        volume += fora * n.forma.altura * (abs(pg.area(inf)) + abs(pg.area(sup))) / 2
        contados += 1
    if contados < len(dentro):
        s.avisos.append(f"{r.nome}: {len(dentro) - contados} bloco(s) sobre viga ou pilar; não descontados")
    if parciais:
        s.avisos.append(f"{r.nome}: {parciais} bloco(s) entram na planta de viga ou pilar; descontada só a parte fora "
                        "(D-1815)")
    return volume, contados


def _vazios_dos_paineis(n, obstaculos: list) -> float:
    """PRE.8: o que os alvéolos e as juntas tiram do prisma da laje (m³), só fora das vigas e dos pilares: o recorte dos encontros já
    tirou o resto. A junta entre painéis conta vazia, como no peso da seção do fabricante (D-3082)."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    vigas = unary_union([Polygon(o).buffer(0) for o in obstaculos])
    if not n.painel.alveolos:                                # PRE.23: o corte do π tira só a mesa; as nervuras ficam
        saida = 0.0
        for q in n.paineis:
            largura = q.corte_1 - q.corte_0
            saida += Polygon(q.contorno, q.furos).difference(vigas).area * (n.painel.altura - _area_cortada(n.painel, q) / largura)
        return saida
    paineis = unary_union([Polygon(q.contorno, q.furos) for q in n.paineis])
    fora = paineis.difference(vigas)
    return fora.area * (n.painel.altura - n.painel.area / n.painel.largura)


def _area_cortada(secao, q) -> float:
    """m² da seção do painel entre os cortes dele."""
    from shapely.geometry import Polygon, box
    return Polygon(secao.contorno).buffer(0).intersection(box(q.corte_0, -1.0, q.corte_1, secao.altura + 1.0)).area


def _base_do_vazio(n, vazio) -> list[tuple[float, float]]:
    """Base inferior do vazio (a maior; vazio cortado com a largura que fica), girada pelo ângulo da fôrma, 1 mm menor
    de cada lado para o vazio encostado na face da viga não contar como invasão."""
    ca, sa = math.cos(math.radians(n.angulo)), math.sin(math.radians(n.angulo))
    f = n.forma
    from estructo.modelo.formas_nervura import extensoes_do_vazio
    larguras = [e[0] for e in extensoes_do_vazio(f, vazio.medida_x, vazio.medida_y)]
    hx, hy = larguras[0] / 2 - 1e-3, larguras[1] / 2 - 1e-3
    centro = vazio.centro
    return [(centro[0] + u * ca - v * sa, centro[1] + u * sa + v * ca) for u, v in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]


def _bases_dos_vazios(n, vazios: list) -> list[list[tuple[float, float]]]:
    """`_base_do_vazio` de cada vazio, em vetores (JA.8b, 19/12/2026): as mesmas contas, na mesma ordem, em
    ponto flutuante de 64 bits (resultado igual bit a bit); as larguras guardadas por medida do vazio."""
    import numpy as np
    if not vazios:
        return []
    from estructo.modelo.formas_nervura import extensoes_do_vazio
    ca, sa = math.cos(math.radians(n.angulo)), math.sin(math.radians(n.angulo))
    meias: dict = {}
    hx, hy, cx, cy = [], [], [], []
    for c in vazios:
        m = meias.get((c.medida_x, c.medida_y))
        if m is None:
            larguras = [e[0] for e in extensoes_do_vazio(n.forma, c.medida_x, c.medida_y)]
            m = meias[(c.medida_x, c.medida_y)] = (larguras[0] / 2 - 1e-3, larguras[1] / 2 - 1e-3)
        hx.append(m[0]); hy.append(m[1]); cx.append(c.centro[0]); cy.append(c.centro[1])
    hx, hy = np.array(hx, dtype=float), np.array(hy, dtype=float)
    cx, cy = np.array(cx, dtype=float), np.array(cy, dtype=float)
    cantos = [(cx + u * ca - v * sa, cy + u * sa + v * ca) for u, v in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
    xs = np.stack([x for x, _ in cantos], axis=1).tolist()
    ys = np.stack([y for _, y in cantos], axis=1).tolist()
    return [list(zip(x, y)) for x, y in zip(xs, ys)]


def _volumes_recortados(edificio, pav, ocorrencia: int, memo: dict | None = None) -> dict[str, dict[str, float]]:
    """m³ por tipo e elemento na ocorrência, depois do recorte dos encontros (pilar > viga > laje). Entram os lances de
    pilar que chegam à cota da ocorrência (pesam nela) ou partem dela (só recortam)."""
    from estructo.geometria import encontros as enc
    from estructo.geometria import solidos as sol
    inst = next(i for i in edificio.instancias_de(pav.id) if i.indice == ocorrencia)
    # viga sem peso próprio (fictícia) fica fora do recorte: não tira volume da laje nem dos cantos das vizinhas (D-58,
    # a favor da segurança)
    # JA.8b (19/12/2026): os sólidos de vigas e lajes saem para TODAS as ocorrências da planta de uma vez; com `memo`,
    # montados uma vez por planta (eram refeitos em cada ocorrência: 12 × 12 na TIPO-03 da OBRA-7). Mesma chamada.
    if memo is not None:
        guardados = memo.get(("solidos", pav.id))
        if guardados is None:
            guardados = memo[("solidos", pav.id)] = (
                [(viga, sol.solidos_da_viga(edificio, viga, pav.id)) for viga in pav.vigas],
                [p for laje in pav.lajes for p in sol.solidos_da_laje(edificio, laje, pav.id, pav.aberturas)])
        das_vigas, das_lajes = guardados
    else:
        das_vigas = [(viga, sol.solidos_da_viga(edificio, viga, pav.id)) for viga in pav.vigas]
        das_lajes = [p for laje in pav.lajes for p in sol.solidos_da_laje(edificio, laje, pav.id, pav.aberturas)]
    # MET.20b2: a viga de aço não tira concreto nem área de carga da laje, que passa por cima dela
    prismas = [p for viga, solidos in das_vigas if not viga.perfil and not pt.ler(viga, pav.id, ocorrencia).sem_peso_proprio
               for p in solidos if p.ocorrencia == ocorrencia]
    prismas += [p for p in das_lajes if p.ocorrencia == ocorrencia]
    z_baixo = min((p.z0 for p in prismas), default=inst.cota)
    guardado = memo.get("pilares") if memo is not None else None
    if guardado is None:
        guardado = ([i.cota for i in edificio.instancias()],
                    [p for pilar in edificio.pilares for p in sol.solidos_do_pilar(edificio, pilar)])
        if memo is not None:
            memo["pilares"] = guardado
    cotas, lances = guardado
    donos = memo.get("donos") if memo is not None else None
    if donos is None:
        donos = []
        for p in lances:
            acima = [c for c in cotas if c > p.z0 + enc.TOL_Z]
            # o lance pesa na planta de cota mais próxima do topo, entre as acima da base; sem planta acima (lance
            # sobre a planta mais alta), na própria planta da base (D-58)
            donos.append(min(acima, key=lambda c: abs(c - p.z1)) if acima
                         else max(c for c in cotas if c <= p.z0 + enc.TOL_Z))
        if memo is not None:                # JA.8b: não depende da ocorrência
            memo["donos"] = donos
    chegam = []
    for p, dono in zip(lances, donos):
        if abs(dono - inst.cota) <= enc.TOL_Z:
            chegam.append(p)
            prismas.append(p)
        elif p.z0 <= inst.cota + enc.TOL_Z and p.z1 > z_baixo:
            prismas.append(p)          # só recorta (cruza a faixa de cotas dos elementos da planta)
    recortados = enc.recortar_encontros(prismas)
    saida: dict[str, dict] = {"Pilar": {}, "Viga": {}, "Laje": {}, "Aco": {},
                              "Obstaculos": {p.id: p.contorno for p in prismas if p.tipo in ("Viga", "Pilar")},
                              # D-378: os prismas, para a área de carga da laje entre as faces
                              "Cortadores": [p for p in prismas if p.tipo in ("Viga", "Pilar")],
                              "Laje_prisma": {p.elemento_id: p for p in prismas if p.tipo == "Laje"}}
    for p in chegam:
        if getattr(p, "perfil", ""):
            from estructo.aco.secoes import secao
            saida["Aco"][p.elemento_id] = saida["Aco"].get(p.elemento_id, 0.0) + secao(p.perfil).area * (p.z1 - p.z0)
            continue
        saida["Pilar"][p.elemento_id] = saida["Pilar"].get(p.elemento_id, 0.0) + p.volume
    tipos = {p.elemento_id: p.tipo for p in prismas}
    for elemento_id, pedacos in recortados.items():
        if tipos.get(elemento_id) in ("Viga", "Laje"):
            saida[tipos[elemento_id]][elemento_id] = sum(q.volume for q in pedacos)
    return saida


def _validas(elemento) -> list:
    """As cargas do elemento; recusa (ValueError com o nome) modelo com carga inválida, que a validação já acusa."""
    for c in elemento.cargas:
        if not (isinstance(c, el.CargaAplicada) and c.natureza in CASO_DA_NATUREZA and isinstance(c.valor, (int, float))
                and not isinstance(c.valor, bool) and math.isfinite(c.valor)):
            raise ValueError(f"{elemento.nome}: carga inválida ({c!r}); corrija antes do somatório")
    return list(elemento.cargas)


def _lineares_validas(laje) -> list:
    """K.4d: as cargas lineares da laje; recusa (ValueError) carga inválida, como `_validas`."""
    lista = getattr(laje, "cargas_lineares", []) or []
    for c in lista:
        if not (isinstance(c, el.CargaLinearLaje) and c.natureza in CASO_DA_NATUREZA
                and isinstance(c.valor, (int, float)) and not isinstance(c.valor, bool) and math.isfinite(c.valor)
                and len(c.pontos) >= 2):
            raise ValueError(f"{laje.nome}: carga linear inválida ({c!r}); corrija antes do somatório")
    return list(lista)


def descricao_da_carga(c) -> str:
    if c.origem:
        o = c.origem
        if "alvenaria" in o:          # D-463: parede pré-definida (peso × altura); a descrição já diz qual
            from estructo.cargas import alvenarias as alv
            par = alv.da_origem(o)
            return c.descricao or (alv.descricao(*par) if par else "parede")
        return f"{o.get('tabela', '')} › {o.get('categoria', '')} › {o.get('descricao', '')}".strip(" ›")
    return c.descricao or "carga digitada"


def carga_da_biblioteca(item, arquivo: str) -> el.CargaAplicada:
    """CargaAplicada a partir de um item da biblioteca NBR 6120 (`biblioteca.CargaTabela`), com a origem gravada."""
    if item.grandeza not in ("pressao", "forca_por_comprimento"):
        raise ValueError(f"{item.descricao}: só carga por área (laje) ou linear (viga) entra direto ({item.aplicacao})")
    if item.faixa is not None:
        raise ValueError(f"{item.descricao}: carga por faixa precisa do valor da variável, não entra direto")
    return el.CargaAplicada("Variável" if item.variavel else "Permanente", float(item.valor), item.descricao,
                            {"arquivo": arquivo, "tabela": item.tabela, "categoria": item.categoria,
                             "descricao": item.descricao, "valor_arquivo": item.valor_arquivo,
                             "unidade_arquivo": item.unidade_arquivo})
