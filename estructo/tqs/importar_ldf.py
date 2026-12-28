"""K.7b: edifício do Estructo a partir dos LDF das plantas do TQS (lidos por `estructo.tqs.ldf`). Sem Qt.

Serve para montar o edifício de validação com a geometria exata do TQS (Mod-Padrão, pedido do Eng. Rodrigo em
12/11/2026). As cotas e os pés-direitos não estão no LDF: vêm de quem chama (no Mod-Padrão, da tela de dados do
edifício do TQS). Regras (D-98):
- Pilar: no TQS a seção dada numa planta é a do lance que CHEGA a ela (a da Fundação é o trecho sobre o bloco, com
  HFUN); desde 27/11/2026 (D-590) o Estructo guarda o lance do mesmo jeito, na planta a que ele chega, com a seção
  dela (ou, se o pilar falta nela, a da mais próxima abaixo); posição e ângulo do pilar vêm da seção do primeiro
  lance. Planta repetida: todos os lances que chegam às repetições dela usam a seção dela. Nasce na planta do
  `NAS`; morre na planta do `MOR`.
  O pilar sobre bloco de fundação (`FUNDACAO`) nasce "Vinculado no solo" (D-276) com a HFUN como altura da fundação;
  o bloco vira `BlocoEstacas` da planta (T.1c, D-527): contorno do LDF, altura, DFS e estacas do catálogo.
- Viga: o eixo pelos nós do LDF; seção variável numa viga só, a predominante e as outras por trecho (D-411, T.1b
  D-523); trecho com menos de 1 cm sai do eixo. `AV<n>` (apoia na viga V<n>) vira apoio declarado (`Viga.apoios`).
- Laje: contorno pelos nós (eixos das vigas), espessura, DFS como rebaixo; nervurada como "Nervurada" com a
  espessura total (a fôrma do catálogo entra no K.3d8). Escada (`LANCE`) vira `Escada` pelos DFS dos quatro cantos
  (K.9b2); sem eles, fica fora com aviso. PAX n (n > 0): viga e laje no nível auxiliar n (K.9a3, D-112).
- Cargas: caso 3 do LDF = permanentes, caso 4 = variáveis (como os comentários do próprio LDF); o caso 1 (total) só
  é conferido contra a soma dos casos 2 (cargas explícitas do peso próprio), 3 e 4. Carga linear em laje (`DIP` na laje, parede sobre laje) vira `Laje.cargas_lineares` (K.4d), reta entre os dois nós.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field, replace

from estructo.analitico import rampas
from estructo.modelo import CasoCarga, Edificio, Pavimento, pes_direitos_de_alturas
from estructo.geometria import poligonos as pg
from estructo.modelo import elementos as el
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.elementos import (DETALHAR_VIGA, PROTENSAO_VIGA, TRABALHO_PILAR, TRANSICAO_VIGA, CargaAplicada, CargaLinearLaje,
                                       CargaPontual, LancePilar, Laje, NervuraLaje, Pilar, VazioLaje, Viga)
from estructo.modelo.formas_nervura import FormaNervura
from estructo.unidades import KN_POR_TF
from estructo.tqs.ldf import CM, NUMERO, PilarLDF, PlantaLDF, _palavra, chave_vazio

CASO_PERMANENTE, CASO_VARIAVEL, CASO_TOTAL, CASO_PESO_PROPRIO = 3, 4, 1, 2
CM_LDF = 0.01   # m por cm (dados numéricos do LDF)
TOL = 1e-3      # m
TRECHO_MINIMO = 0.01    # m: trecho de eixo menor que isto (dentro do pilar, no fim de viga curva) é descartado
# BR.1 (D-1402): maior diâmetro de pilar circular reconhecido como estaca broca (critério `brocas_diametro_maximo`)
_DIAMETRO_BROCA = 0.30
# AT.2 (D-2293, rodadas EST-ART-… no TQS V26): código de vinculação do nó da viga no LDF → restrição de `Viga.articulacoes`
_RESTRICAO_LDF = {"AR": "flexao", "AZ": "flexao_lateral", "AX": "torcao", "FX": "translacao"}

# D-1625: palavra do LDF depois da situação do pilar → `Pilar.trabalho` (ColumnData.columnModel do TQS: 1 tração e
# compressão, 2 compatibilização, 3 escora, 4 tirante; «COMPAT» é o 2, D-1252). «TIRANTE» medida na OBRA-9; «TRACAO» e
# «ESCORA» são hipótese conferida pela rodada EST-D1620 (ver docs/duvidas/D-1625.md)
TRABALHO_PILAR_LDF = {"COMPAT": TRABALHO_PILAR[2], "TIRANTE": TRABALHO_PILAR[3], "TRACAO": TRABALHO_PILAR[1],
                      "ESCORA": TRABALHO_PILAR[4]}


def _pax(extras: str) -> int:
    """PAX n: elemento num nível auxiliar da planta (patamar de escada, D-98); 0 = no nível da planta."""
    m = re.search(r"(?<!\S)PAX\s+(-?\d+)", extras or "")
    return int(m.group(1)) if m else 0


@dataclass
class PlantaTQS:
    nome: str
    tipo: str                # um de TIPOS_PAVIMENTO
    cota: float              # m
    altura: float            # m, até a planta de cima
    planta: PlantaLDF
    repeticoes: int = 1
    # K.9a3 (D-112): desnível (m, positivo para baixo) de cada nível auxiliar (PAX n). O LDF não traz: o TQS o guarda
    # nos dados do edifício. Sem o valor, hipótese: meia altura da planta de baixo (patamar no meio da escada), com aviso
    niveis_auxiliares: dict[int, float] = field(default_factory=dict)
    # PB.6: vigas fictícias (FIC) lidas e não importadas: (nome, pontos do eixo em m, DFS dos nós em m)
    ficticias: list = field(default_factory=list)
    # D-3782: casos de carga próprios do edifício no TQS: número do «CARGAS CASO n» do LDF → `CasoCarga` do Estructo
    casos_proprios: dict[int, CasoCarga] = field(default_factory=dict)


def _naturezas(pt: "PlantaTQS") -> list[tuple[int, str, str]]:
    """(número do caso no LDF, natureza, id do caso no Estructo) dos casos de carga vertical: os padrões e os próprios."""
    return [(CASO_PERMANENTE, "Permanente", ""), (CASO_VARIAVEL, "Variável", ""),
            *((n, c.natureza, c.id) for n, c in sorted(pt.casos_proprios.items()))]


def _centro(pts):
    return (sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts))


def _insercao_comum(pil: Pilar, contornos) -> tuple[str, float, float] | None:
    """VI.10d3c (OBRA-4 P12, D-1266): a seção retangular que muda de tamanho entre os lances com um canto fixo (o TQS
    guarda uma seção por planta com o ponto dela; 180 × 30 embaixo e 150 × 25 em cima, as duas com o canto de x e y
    mínimos no mesmo ponto) é a variação de seção com inserção no canto do Estructo (`Pilar.insercao`, D-25), e não um
    pilar fora do eixo. Procura o ponto de inserção (Canto 1 a 4) que reproduz o contorno do TQS em TODOS os lances,
    na precisão da importação (`TOL`); nenhum → None (fica no eixo do primeiro, com o aviso). Geometria exata."""
    from estructo.geometria.solidos import _CANTOS, retangulo_pilar
    c, s = math.cos(pil.angulo), math.sin(pil.angulo)
    l1 = pil.lances[0]
    for ins in el.INSERCOES_PILAR[1:]:
        fx, fy = _CANTOS[ins]
        u, v = fx * l1.b, fy * l1.h                       # ponto de inserção em relação ao centro, eixos locais
        x, y = pil.x + u * c - v * s, pil.y + u * s + v * c
        if all(_mesmo_contorno(retangulo_pilar(x, y, lc.b, lc.h, pil.angulo, ins), ct)
               for lc, ct in zip(pil.lances, contornos)):
            return ins, x, y
    return None


def _mesmo_contorno(a, b) -> bool:
    return len(a) == len(b) and all(min(math.dist(p, q) for q in b) <= TOL for p in a)


def _faixas(p: PilarLDF):
    """D-1553: as faixas da torção laminar do TQS («LAMINAS»), relativas ao primeiro vértice (só a forma entra no J)."""
    if not p.laminas:
        return None
    x0, y0 = p.laminas[0][0]
    return [[(x - x0, y - y0) for x, y in r] for r in p.laminas]


def _secao(p: PilarLDF, ponto) -> LancePilar:
    """Seção do lance; no poligonal, os vértices relativos ao ponto de inserção do pilar (posição exata)."""
    if p.forma in ("R", "C"):
        return LancePilar("", p.b, p.h, faixas_torcao=_faixas(p), perfil=p.perfil)
    xs = [x for x, _ in p.poligono]
    ys = [y for _, y in p.poligono]
    return LancePilar("", max(xs) - min(xs), max(ys) - min(ys),
                      poligono=[(x - ponto[0], y - ponto[1]) for x, y in p.poligono], faixas_torcao=_faixas(p))


def _secao_em_poligono(planta: PlantaLDF, p: PilarLDF, ponto) -> LancePilar:
    """Seção do lance como polígono (contorno da planta, com o ângulo e o centro do próprio lance), relativa ao ponto de
    inserção: para o pilar com formas diferentes entre os lances (T.10, OBRA-1 P18: L embaixo, 14 × 30 na cobertura)."""
    pts = [tuple(map(float, q)) for q in planta.contorno_pilar(p)]
    xs, ys = [x for x, _ in pts], [y for _, y in pts]
    return LancePilar("", max(xs) - min(xs), max(ys) - min(ys), poligono=[(x - ponto[0], y - ponto[1]) for x, y in pts],
                      faixas_torcao=_faixas(p))


def _em_u(p: PilarLDF) -> bool:
    return bool(p.perfil) and pf.perfil(p.perfil).forma == "U"


def _giro(a: float, b: float, volta: float) -> float:
    """Menor giro (graus) entre dois ângulos de uma seção que se repete a cada `volta`."""
    g = (a - b) % volta
    return min(g, volta - g)


def _diferem(a: LancePilar, b: LancePilar) -> bool:
    return abs(a.b - b.b) > TOL or abs(a.h - b.h) > TOL


def _pilares(e: Edificio, plantas: list[PlantaTQS], avisos: list[str]) -> None:
    nomes = []
    for pt in plantas:
        for p in pt.planta.pilares:
            if not p.fundacao and p.nome not in nomes:
                nomes.append(p.nome)
    for nome in nomes:
        ocorr = [(i, pt, next(p for p in pt.planta.pilares if p.nome == nome))
                 for i, pt in enumerate(plantas) if any(p.nome == nome for p in pt.planta.pilares)]
        i0, pt0, p0 = ocorr[0]
        iu, ptu, pu = ocorr[-1]
        if [i for i, _, _ in ocorr] != list(range(i0, iu + 1)):
            avisos.append(f"{nome}: falta em planta intermediária; a seção da planta mais próxima abaixo vale nela")
        if p0.situacao != "NAS":
            avisos.append(f"{nome}: na primeira planta ({pt0.nome}) a situação é {p0.situacao}, não NAS")
        if iu == i0:
            avisos.append(f"{nome}: só aparece em {pt0.nome}; não importado")
            continue
        if pu.situacao != "MOR":
            avisos.append(f"{nome}: termina em {ptu.nome} com {pu.situacao}, não MOR")
        por_planta = {i: (pt, p) for i, pt, p in ocorr}

        def fonte(k):
            """Planta que dá a seção do lance que chega à planta k: ela mesma ou, se o pilar falta nela, a mais
            próxima abaixo em que ele aparece."""
            return por_planta[max(j for j in por_planta if j <= k)]

        # posição e ângulo: os da seção do primeiro lance (a da planta acima da que nasce, D-98)
        pt1, p1 = fonte(i0 + 1)
        cx, cy = _centro(pt1.planta.contorno_pilar(p1))
        retangular = p1.forma == "R"
        forma = {"R": "Retangular", "C": "Circular"}.get(p1.forma, "Poligonal")
        # T.10 (OBRA-1 P18, achado da VI.10): forma diferente entre os lances → pilar poligonal, todos os lances em
        # polígono (cada um com o seu contorno da planta); antes o lance retangular saía sem polígono (K2-SECAO)
        faixa = range(i0 if plantas[i0].repeticoes > 1 else i0 + 1, iu + 1)
        formas = {fonte(i)[1].forma for i in faixa}
        misto = len(formas) > 1
        # VI.11d2b (D-2401, EST-OP-TRANS-5: P3 «R» a 0° até o Piso 2 e a 30° do Tipo para cima; P8 a 45° na Cobertura):
        # retângulo girado em relação ao primeiro lance de um ângulo que não é 0° nem 90° (a troca de b e h, D-1265) não
        # cabe no ângulo único do pilar do Estructo. Antes ficava o ângulo do primeiro lance, com aviso: o P3 dos Tipos
        # ia a 0° e o momento do eixo de menor inércia do TQS (~15 kN·m) saía ~0 no Estructo. Agora vai como o pilar de
        # formas diferentes: «Poligonal», cada lance com o contorno da planta dele (no pórtico, a seção poligonal com
        # os eixos principais; no dimensionamento, o retângulo reconhecido com o ângulo do lance, D-2061)
        girados = sorted({fonte(i)[0].nome for i in faixa
                          if retangular and fonte(i)[1].forma == "R" and not p1.perfil
                          and min((g := (fonte(i)[1].angulo - p1.angulo) % 90.0), 90.0 - g) > 1e-6})
        if misto:
            retangular, forma = False, "Poligonal"
            avisos.append(f"{nome}: formas diferentes entre os lances ({', '.join(sorted(formas))}); importado como "
                          "pilar poligonal, cada lance com o contorno do TQS")
        if (misto or girados) and (em_perfil := [f"{pt.nome} ({p.perfil})" for pt, p in map(fonte, faixa) if p.perfil]):
            avisos.append(f"{nome}: perfil de aço que virou polígono de concreto, porque a forma ou o ângulo muda entre os lances: "
                          f"{', '.join(em_perfil)}. Escolha o perfil certo antes de processar")
        if girados and not misto:
            misto, retangular, forma = True, False, "Poligonal"
            avisos.append(f"{nome}: seção girada em {', '.join(girados)} em relação ao primeiro lance; importado como "
                          "pilar poligonal, cada lance com o contorno do TQS (D-2401)")
        # D-3361: o U não se repete a 180° como o retângulo e o I; o lado da alma dele manda no ângulo do pilar
        em_u = [p.angulo for _, p in map(fonte, faixa) if _em_u(p)]
        angulo = next((a for a in em_u if _giro(a, p1.angulo, 180.0) <= 1e-3), p1.angulo)
        pil = Pilar(nome, x=cx, y=cy, angulo=math.radians(angulo) if retangular else 0.0,
                    forma=forma, insercao="Centro",
                    # D-276: o bloco do TQS não vem na importação; o pilar fica "Vinculado no solo" (sem C-05) e a
                    # HFUN fica na altura_fundacao, para quando a fundação for lançada
                    nasce_em=el.APOIOS_PILAR[0],
                    nasce_pavimento_id=_id_do_pavimento(e, pt0),
                    morre_pavimento_id=_id_do_pavimento(e, plantas[iu]),     # D-590: onde o último lance chega
                    altura_fundacao=p0.altura_fundacao,
                    # PB.8c (OBRA-3 P901 'PB1', OBRA-2 P905 'PB5'): o título próprio do TQS, o da primeira planta que o tem
                    titulo_tqs=next((p.titulo for _, _, p in ocorr if p.titulo and p.titulo != nome), ""))
        # PB.5b (rodada PB.5b, 06/12/2026, EST-PB5-INC): o pilar inclinado do TQS tem «INCLINADO» na linha de
        # dimensões e uma seção por planta no ponto dela (1000 → 1010 cm de Fundação a Cobertura). No Estructo (D-576):
        # x; y = a base, no nível em que nasce, e topo_dx/dy até o da última planta; os lances se derivam
        # (`pilar_inclinado.atualizar`). Só retangular e circular; o poligonal fica no eixo do primeiro lance, com aviso
        inclinado = any("INCLINADO" in p.extras.split() for _, _, p in ocorr)
        if inclinado and p1.forma not in ("R", "C"):
            avisos.append(f"{nome}: pilar inclinado poligonal no TQS; importado no eixo do primeiro lance")
            inclinado = False
        # PB.6 (D-1174): «FICTICIO» depois da situação (EST-ENC-FICTICIA: «P14 7 MOR FICTICIO») é o pilar fictício do
        # TQS (`ColumnDetailing.isFictitious`, ao lado do `isDetailable`): fica em `Pilar.ficticio` para voltar na
        # ida; hipótese: o fictício não se detalha, então vem com «Detalhar» desligado
        if any("FICTICIO" in p.extras.split() for _, _, p in ocorr):
            pil.ficticio, pil.detalhar = True, False
            avisos.append(f"{nome}: pilar fictício do TQS; importado com «Detalhar» desligado (D-1174)")
        # D-1553 (rodadas EST-NUCLEO-1/2/3, 10/12/2026): «DSC 1» nas dimensões é a «inércia à torção laminar» do TQS
        # (`shearWallDiscretization`, com as faixas em «LAMINAS»); no Estructo, «Inércia à torção aproximada», que dá ao
        # pórtico o J do modelo isolado de faixas (`pilares.torcao_laminar`)
        if any(re.search(r"(?<!\S)DSC\s+1(?!\S)", p.extras) for _, _, p in ocorr):
            pil.pilar_parede = "Inércia à torção aproximada"
        # PB.7b (hipótese D-1176, a conferir na rodada EST-PB7B): o pilar «Simula cortina» (`ColumnDetailing.isCurtain`)
        # e em contato com o solo, com as mesmas palavras da viga («CORTINA», «EMCONTSOL», rodada EST-PB7)
        extras = {t for _, _, p in ocorr for t in p.extras.split()}
        pil.simula_cortina = "CORTINA" in extras
        # PB.8b (D-1252): «COMPAT» depois da situação = pilar de compatibilização (`columnModel` COLUMNUSE_COMPAT 2);
        # «DFT d» nas dimensões do lance que morre = rebaixo do topo (`ColumnDetailing.topRecess`, cm), que fica no
        # `Pilar.desnivel_topo` (positivo para baixo) e vale sobre o topo pelas vigas e lajes (T.10h)
        if "COMPAT" in extras:
            pil.trabalho = TRABALHO_PILAR[2]
        # D-1625 (OBRA-9, «P201 4 NAS TIRANTE NDETALHAR» / «P201 3 MOR TIRANTE NDETALHAR»): o pilar que trabalha só à
        # tração (`columnModel` COLUMNUSE_TIRANTE 4) pendura a viga em que nasce na viga em que morre. Lido como
        # compressão, a ponte o mandava de volta ao TQS como pilar que nasce na viga, e a carga da V201 subia ao
        # contrário: o P206 perdia a tração (−132,8 → −5,8 kN) e o P208, o P12 e o P4 parte da normal. As palavras dos
        # modos 1 e 3 (tração e compressão, escora) são hipótese até a rodada que as grava (D-1625)
        for palavra, trabalho in TRABALHO_PILAR_LDF.items():
            if palavra in extras:
                pil.trabalho = trabalho
        # «NDETALHAR» (`ColumnDetailing.isDetailable` 0) vem no LDF (OBRA-9, D-1625): o pilar não se detalha. Na
        # escora e no tirante o TQS grava a palavra sozinho, mesmo com o detalhar ligado (rodada EST-D1620-MODOS,
        # 10/12/2026): ali ela não é escolha do projetista, e o Estructo detalha o tirante (fatia 7 de pilares)
        if "NDETALHAR" in extras and not p1.perfil and pil.trabalho not in (TRABALHO_PILAR[3], TRABALHO_PILAR[4]):
            pil.detalhar = False
        dft = _palavra(0, pu.extras or "", "DFT")
        if dft:
            pil.desnivel_topo = dft * CM
            pil._dft_tqs = True              # só nesta importação: o `_topo_dos_pilares` não o refaz
        if "EMCONTSOL" in extras:
            pil.ambiente = "Solo"
        # BR.1 (D-1402, hipótese): o TQS não tem estaca broca; o escritório a lança como pilar circular que nasce no
        # solo sem fundação (NAS sem AP, sem HFUN/FUNDACAO) e morre na planta seguinte, com «DFS d» na planta em que
        # nasce = a base rebaixada d cm (OBRA-3 R02, P904/P905: «C 25 … DFS 100», pé-direito 1,00 m, C=200 na entrega)
        if (forma == "Circular" and not inclinado and not misto and iu == i0 + 1 and not p0.apoio
                and not p0.altura_fundacao and p1.b <= _DIAMETRO_BROCA + 1e-9):
            pil.estaca_broca = True
            pil.rebaixo_base = max(0.0, float(p0.dfs or 0.0))
            avisos.append(f"{pil.titulo_tqs or nome}: pilar circular ø{p1.b * 100:g} que nasce no solo sem fundação; "
                          "importado como estaca broca (D-1402)")
        if inclinado:
            bx, by = _centro(pt0.planta.contorno_pilar(p0))
            tx, ty = _centro(ptu.planta.contorno_pilar(pu))
            pil.x, pil.y = bx, by
            pil.inclinado, pil.topo_dx, pil.topo_dy = True, tx - bx, ty - by
        if p0.altura_fundacao and (_diferem(_secao(p0, (cx, cy)), _secao(p1, (cx, cy)))
                                   or abs(p0.angulo - p1.angulo) > 1e-6):
            avisos.append(f"{nome}: seção sobre o bloco ({pt0.nome}) diferente da do primeiro lance; o trecho da "
                          "fundação fica com a do primeiro lance")
        # D-590 (como o TQS): o lance da planta i é o que chega a ela, com a seção dela; na planta repetida, os
        # lances entre as repetições também (uma seção por planta)
        contornos, fora_do_eixo = [], []
        for i in range(i0 if plantas[i0].repeticoes > 1 else i0 + 1, iu + 1):   # nasce em repetida: os de dentro
            pt_lance, p_lance = fonte(i)
            # VI.10d3c (OBRA-4 P20, D-1265): retângulo girado de 90° (ou 270°) em relação ao primeiro lance é o mesmo
            # retângulo com b e h trocados («R 25/100 ANG 90» embaixo e «R 100/19» em cima: parede ao longo de x nos
            # dois); antes ficava o ângulo do primeiro com b e h do lance, e a parede de cima girava 90° no Estructo
            giro = (p_lance.angulo - p1.angulo) % 180.0 if retangular and p_lance.forma == "R" else 0.0
            troca = abs(giro - 90.0) <= 1e-6 and not p_lance.perfil      # MET.21d: o perfil não troca b por h
            if not misto and not troca and (p_lance.forma != p1.forma or (retangular and min(giro, 180.0 - giro) > 1e-6) or
                                                 retangular and _em_u(p_lance) and _giro(p_lance.angulo, angulo, 360.0) > 1e-3):
                avisos.append(f"{nome}: forma ou ângulo em {pt_lance.nome} diferente do primeiro lance; "
                              "o Estructo tem um ângulo por pilar e fica o do primeiro")
            if p1.forma in ("R", "C") and not inclinado and not misto:
                contornos.append(pt_lance.planta.contorno_pilar(p_lance))
                c = _centro(contornos[-1])
                if math.dist(c, (cx, cy)) > TOL:
                    fora_do_eixo.append(f"{nome}: seção em {pt_lance.nome} fora do eixo do primeiro lance "
                                        f"({math.dist(c, (cx, cy)) * 100:.1f} cm); importada no eixo do primeiro")
            lance = (_secao_em_poligono(pt_lance.planta, p_lance, (cx, cy)) if misto
                     else _secao(p_lance, (cx, cy)))
            if troca and not misto:
                lance.b, lance.h = lance.h, lance.b
            lance.pavimento_id = _id_do_pavimento(e, plantas[i])
            pil.lances.append(lance)
        if fora_do_eixo and retangular and len(contornos) == len(pil.lances):
            comum = _insercao_comum(pil, contornos)
            if comum is not None:
                pil.insercao, pil.x, pil.y = comum
                fora_do_eixo = []
        avisos.extend(fora_do_eixo)
        e.pilares.append(pil)
        if inclinado:
            from estructo.modelo import pilar_inclinado
            pilar_inclinado.atualizar(e, pil)
            # D-1843 (OBRA-3 R02, P801 «NAS AP16 … INCLINADO»): o TQS guarda uma seção por planta, cada uma no seu ponto,
            # e o pórtico dele liga os pontos planta a planta (FOR0001.POR: barra 434 inclinada do Superior ao Hall,
            # 480 vertical do Hall à Cobertura, com o nó do Hall comum ao P108). Seção fora da reta da base ao topo:
            # o eixo fica quebrado por lance, com o topo de cada lance no ponto da planta dele
            pontos = {}
            for i in range(i0 + 1, iu + 1):
                if i not in por_planta:
                    continue
                pt_l, p_l = por_planta[i]
                c = _centro(pt_l.planta.contorno_pilar(p_l))
                lc = next((x for x in pil.lances if x.pavimento_id == _id_do_pavimento(e, plantas[i])), None)
                if lc is not None:
                    pontos[id(lc)] = (lc, c)
            fora = [(lc, c) for lc, c in pontos.values() if math.dist(c, (bx + lc.dx_topo, by + lc.dy_topo)) > 0.01]
            if fora:
                for lc, c in pontos.values():
                    lc.dx_topo, lc.dy_topo = c[0] - bx, c[1] - by
                pil.eixo_por_lance = True
                pilar_inclinado.atualizar(e, pil)
                avisos.append(f"{nome}: inclinado com a seção de {len(fora)} planta(s) fora da reta entre a base e o "
                              "topo; eixo quebrado em cada planta, como o TQS (D-1843)")


def _ao_longo(planta: PlantaLDF, nos: list[int], i: int, j: int) -> float:
    """Comprimento (m) do eixo da viga entre as posições i e j da lista de nós."""
    return sum(math.dist(planta.nos[nos[k]], planta.nos[nos[k + 1]]) for k in range(i, j))


def _projetar(eixo: list[tuple[float, float]], ponto) -> tuple[float, float]:
    """(posição ao longo da polilinha, distância até ela) do ponto, em m."""
    melhor, acumulado = (0.0, math.inf), 0.0
    for p, q in zip(eixo, eixo[1:]):
        dx, dy = q[0] - p[0], q[1] - p[1]
        comp = math.hypot(dx, dy)
        u = 0.0 if comp == 0 else max(0.0, min(1.0, ((ponto[0] - p[0]) * dx + (ponto[1] - p[1]) * dy) / comp ** 2))
        d = math.dist(ponto, (p[0] + u * dx, p[1] + u * dy))
        if d < melhor[1] - 1e-9:
            melhor = (acumulado + u * comp, d)
        acumulado += comp
    return melhor


def _ponto_interno(planta: PlantaLDF, pilar: PilarLDF) -> tuple[float, float]:
    """PB.8 (rodada EST-PB8-OBRA-1 R7): ponto da carga do pilar DENTRO da seção. A média dos vértices cai fora de um L
    côncavo (P18) e o TQS, na volta, pendura a carga onde não há pilar (o FXEXTME para). Ordem: média dos vértices
    (seção convexa: nada muda), centroide de área, nó de inserção do pilar; senão o ponto da malha mais longe da borda."""
    contorno = planta.contorno_pilar(pilar)
    candidatos = [_centro(contorno), _area_centroide(contorno)]
    if pilar.no in planta.nos:
        candidatos.append(tuple(planta.nos[pilar.no]))
    for q in candidatos:
        if _dentro(contorno, *q) > 1e-6:
            return q
    xs, ys = [x for x, _ in contorno], [y for _, y in contorno]
    malha = [(min(xs) + (max(xs) - min(xs)) * i / 20, min(ys) + (max(ys) - min(ys)) * j / 20)
             for i in range(1, 20) for j in range(1, 20)]
    return max(malha, key=lambda q: _dentro(contorno, *q))


def _pontuais(pav: Pavimento, pt: PlantaTQS, avisos: list[str]) -> None:
    """T.1 (D-521): cargas concentradas do LDF como `CargaPontual` da planta (D-461, quem recebe se acha pela
    posição): `CON` no nó da viga e as do pilar (`P12 0.98`) no centro da seção. FZ para baixo; permanente do caso 3
    e variável do caso 4 na mesma carga por ponto; o caso próprio do edifício (D-3782) tem a sua carga no ponto."""
    planta = pt.planta
    casos = {n: (natureza, ident) for n, natureza, ident in _naturezas(pt)}
    pilares = {p.nome: p for p in planta.pilares}
    por_ponto: dict[tuple, CargaPontual] = {}
    for c in planta.cargas:
        if c.tipo not in ("CON", "PIL") or c.caso not in casos or (
                c.valor == 0 and not any(c.horizontais)):
            continue
        if c.tipo == "CON":
            ponto = planta.nos[c.nos[0]]
        elif c.elemento in pilares:
            ponto = _ponto_interno(planta, pilares[c.elemento])
        else:
            avisos.append(f"{pt.nome} {c.elemento}: carga no pilar sem o pilar na planta; não importada")
            continue
        natureza, ident = casos[c.caso]
        chave = (c.elemento, round(ponto[0], 6), round(ponto[1], 6), ident)
        carga = por_ponto.get(chave)
        if carga is None:
            carga = CargaPontual(f"{c.elemento}-C{len(por_ponto) + 1}", pontos=[ponto],
                                 descricao=f"LDF {c.tipo} em {c.elemento}", origem={"programa": "TQS (LDF)"},
                                 caso_permanente=ident if natureza == "Permanente" else "",
                                 caso_variavel=ident if natureza == "Variável" else "")
            por_ponto[chave] = carga
            pav.cargas_pontuais.append(carga)
        parcela = carga.permanente if natureza == "Permanente" else carga.variavel
        parcela[2] += c.valor
        # PB.7b (rodada EST-PB7B): FX, FY, MX, MY do LDF (`FOR` na CON, `FX … MY` no pilar), na ordem do Estructo
        for k, h in zip((0, 1, 3, 4), c.horizontais):
            parcela[k] += h


def _id_do_pavimento(e: Edificio, pt: PlantaTQS) -> str:
    return next(p.id for p in e.pavimentos if p.nome == pt.nome)


def _cargas(planta: PlantaLDF, elemento: str, caso: int, tipo: str):
    # T.1: parcela nula (ex.: alvenaria da tabela no caso das acidentais) não vira carga
    return [c for c in planta.cargas if c.elemento == elemento and c.caso == caso and c.tipo == tipo and c.valor != 0]


def _vigas(pav: Pavimento, pt: PlantaTQS, avisos: list[str]) -> None:
    planta = pt.planta
    pedacos, faixas = {}, {}
    for v in list(planta.vigas):
        if v.ficticia:
            # PB.6 (D-1174; docs.tqs.com.br id 3800, «Modelo Estrutural - Escadas e Inclinados»): a viga fictícia
            # («FIC») e os pilares fictícios dos nós («PF») são GERADOS pelo TQS quando um lance de escada ou laje
            # inclinada apoia numa viga do pavimento de baixo (V904 da OBRA-5, a 3,40 m abaixo do Térreo). Não
            # são elementos do projeto: a viga não entra; o apoio da escada vai à viga real (`_apoios_das_escadas`)
            pt.ficticias.append((v.nome, [planta.nos[a.no] for a in v.nos],
                                 max((a.dfs or 0.0) for a in v.nos)))
            avisos.append(f"{pt.nome} {v.nome}: viga fictícia (FIC) gerada pelo TQS para o apoio de escada ou "
                          "inclinado no pavimento de baixo; não importada, o apoio vai à viga real (D-1174)")
            continue
        nivel = _pax(v.extras)
        if nivel < 0:
            avisos.append(f"{pt.nome} {v.nome}: viga com PAX {nivel} não importada (sentido desconhecido, D-98)")
            continue
        # T.1b: seção de cada trecho do LDF. O nó repetido (dois apoios no mesmo nó, como em V312 «3RP301 3RV303»)
        # forma um trecho nulo que não tem seção no LDF; o trecho curto (< 1 cm) às vezes tem
        todos_nos = list(v.nos)
        comps = [math.dist(planta.nos[a.no], planta.nos[b.no]) for a, b in zip(todos_nos, todos_nos[1:])]
        uteis = [k for k, c in enumerate(comps) if c >= TRECHO_MINIMO]
        if len(v.secoes) == len(comps):
            indice_do = {k: k for k in range(len(comps))}
        elif len(v.secoes) == len(uteis):
            indice_do = dict(zip(uteis, range(len(uteis))))
        else:
            avisos.append(f"{pt.nome} {v.nome}: {len(v.secoes)} seções para {len(comps)} trechos; "
                          "a última seção vale para o resto")
            indice_do = {k: min(k, len(v.secoes) - 1) for k in range(len(comps))}
        secao_do = {k: v.secoes[i] for k, i in indice_do.items()}
        # trechos com menos de 1 cm saem do eixo (o nó de cada um se funde ao vizinho)
        if comps and len(uteis) < len(comps):
            nulos = len(comps) - len(uteis)
            avisos.append(f"{pt.nome} {v.nome}: {nulos} trecho(s) com menos de 1 cm descartado(s)")
        if not uteis:
            avisos.append(f"{pt.nome} {v.nome}: eixo sem trecho com 1 cm ou mais; não importada")
            continue
        manter = [uteis[0]] + uteis           # índices em v.nos: início do 1º trecho útil e fim de cada um
        nos_v = [todos_nos[uteis[0]]] + [todos_nos[k + 1] for k in uteis]
        secoes = [secao_do.get(k, v.secoes[-1]) for k in uteis]
        # T.1b (D-523): uma viga só, como o «Alterar trecho» do TQS (D-411): a seção predominante (a de maior
        # comprimento somado) é a da viga; as outras ficam em `secoes_trecho`, topo alinhado
        por_secao: dict[tuple[float, float], float] = {}
        for k, sec in zip(uteis, secoes):
            por_secao[sec] = por_secao.get(sec, 0.0) + comps[k]
        b, h = max(por_secao, key=lambda sec: (por_secao[sec], -secoes.index(sec)))
        # T.4a e D-798: «DFS d» por trecho no DIMENSOES (achado na FOR0004.DXF da OBRA-5). Igual em todos os
        # trechos vale para a viga; diferente (V209: DFS 20 só no S1), o do maior comprimento somado (empate: o primeiro)
        # é o da viga e os outros ficam no "dfs" do trecho em `secoes_trecho`, a viga continua uma só, como no TQS
        # (recomendação da D-798). O «DFS» do nó, abaixo, vale sobre o do trecho
        dfs_por_secao = list(getattr(v, "dfs_secoes", []) or [])
        dfs_trechos = [0.0] * len(uteis)
        dfs_viga = 0.0
        if any(d is not None for d in dfs_por_secao):
            dfs_do = {k: (dfs_por_secao[i] if i < len(dfs_por_secao) else None) or 0.0 for k, i in indice_do.items()}
            dfs_trechos = [round(dfs_do.get(k, 0.0), 6) for k in uteis]
            por_dfs: dict[float, float] = {}
            for k, d in zip(uteis, dfs_trechos):
                por_dfs[d] = por_dfs.get(d, 0.0) + comps[k]
            dfs_viga = max(por_dfs, key=lambda d: (round(por_dfs[d], 6), -dfs_trechos.index(d)))
        nova = Viga(v.nome, b=b, h=h, pontos=[planta.nos[a.no] for a in nos_v], nivel_auxiliar=nivel, dfs=dfs_viga,
                    perfil=v.perfil,                                                  # MET.21d (D-3079)
                    titulo_tqs=v.titulo if v.titulo and v.titulo != v.nome else "")   # 'VP101' da V901 (09/12/2026)
        if v.perfil_tqs:
            nova._perfil_tqs = v.perfil_tqs      # só nesta importação: a atualização não troca pelo perfil provisório
        # PB.7 (D-1175): «CORTINA» nas dimensões (`V901 S1 19.0/340.0 … COBR 4.00 CORTINA`) é o «Simula cortina» do TQS
        # (`BeamDetailing.simulatesCurtain`)
        nova.simula_cortina = "CORTINA" in (v.extras or "").split()
        if "EMCONTSOL" in (v.extras or "").split():     # «Em contato com o solo» (exposure 1), rodada EST-PB7
            nova.ambiente = "Solo"
        # D-2987 e D-2994: «TRANSIC» é o «Considerar como viga de transição: sim» do TQS (`transferGirder` 1): o MULETR vale na viga inteira,
        # também no V26 (V1, V5, V6 e V8 da TRANS-5 no FOR0001SE.POR), e na que só apoia onde o pilar nasce
        if "TRANSIC" in (v.extras or "").split():
            nova.transicao = TRANSICAO_VIGA[1]
        # T.10 (D-1017): «FAI» no DIMENSOES é a viga faixa do TQS (V901 100/30 da OBRA-3)
        nova.viga_faixa = bool(re.search(r"(?<!\S)FAI(?!\S)", v.extras or ""))
        # OBRA-3 R02 (09/12/2026): «PROTENDIDA» no fim do DIMENSOES (V901 'VP101' «… VOL … PROTENDIDA») é a viga
        # protendida do TQS (a entrega a detalha na folha «VIGAS PROTENDIDAS», com os cabos); com «FAI», a faixa
        # protendida (D-1338, hipótese)
        if "PROTENDIDA" in (v.extras or "").split():
            nova.protensao = PROTENSAO_VIGA[2] if nova.viga_faixa else PROTENSAO_VIGA[1]
        # PB.8b (D-1252): «TOR t» e «FLE f» = divisores da inércia à torção e à flexão da viga no TQS
        # (`BeamInertia`), os mesmos campos do Estructo (`Viga.divisor_torcao`, `divisor_flexao`); «COMPAT» nas
        # dimensões = «Detalhamento: de compatibilização» (`BeamDetailing.detailable` 2)
        if v.torcao:
            nova.divisor_torcao = v.torcao
        if getattr(v, "flexao", None):
            nova.divisor_flexao = v.flexao
        if "COMPAT" in (v.extras or "").split():
            nova.detalhar = DETALHAR_VIGA[2]
        # T.10f: «EXC e» do trecho (TQS: + à direita do sentido) → "exc" do trecho no Estructo (+ à esquerda, como
        # `Viga.excentricidade` e `faixa_viga`), em relação ao eixo da viga
        exc_por_secao = list(getattr(v, "exc_secoes", []) or [])
        exc_trechos = [round(-(exc_por_secao[indice_do[k]] if indice_do.get(k, len(exc_por_secao)) < len(exc_por_secao)
                               else 0.0), 6) for k in uteis]
        # D-1622: inércia própria do trecho («INE …», `Beam.GetSegmentBeamInertia`) → "inercia" do trecho, como no TQS
        ine_por_secao = list(getattr(v, "inercia_secoes", []) or [])
        ine_trechos = [ine_por_secao[indice_do[k]] if indice_do.get(k, len(ine_por_secao)) < len(ine_por_secao)
                       else None for k in uteis]
        for t, ((sb, sh), d, e, ine) in enumerate(zip(secoes, dfs_trechos, exc_trechos, ine_trechos)):
            if (sb, sh) != (b, h) or abs(d - dfs_viga) > TOL or abs(e) > TOL or ine:
                nova.secoes_trecho.append({"trecho": t, "b": sb, "h": sh} | ({"dfs": d} if abs(d - dfs_viga) > TOL
                                                                             else {}) | ({"exc": e} if abs(e) > TOL
                                                                                         else {})
                                          | ({"inercia": dict(ine)} if ine else {}))
        # T.1b: «DFS x» por nó (viga do patamar, V904): desnível do topo; pontas diferentes viram rampa (dfs_fim)
        dfs_nos = [a.dfs for a in nos_v if a.dfs is not None]
        if dfs_nos:
            if any("dfs" in t for t in nova.secoes_trecho):       # D-798: o desnível do nó vale sobre o do trecho
                avisos.append(f"{pt.nome} {v.nome}: desnível nos nós e por trecho; ficam os dos nós")
                nova.secoes_trecho = [{c: x for c, x in t.items() if c != "dfs"} for t in nova.secoes_trecho
                                      if (t["b"], t["h"]) != (b, h) or "exc" in t or "inercia" in t]
            nova.dfs = nos_v[0].dfs if nos_v[0].dfs is not None else dfs_nos[0]
            fim = nos_v[-1].dfs if nos_v[-1].dfs is not None else dfs_nos[-1]
            if abs(fim - nova.dfs) > TOL:
                nova.dfs_fim = fim
            if any(abs(x - nova.dfs) > TOL and abs(x - fim) > TOL for x in dfs_nos):
                avisos.append(f"{pt.nome} {v.nome}: desnível diferente nos nós do meio; ficam o do início e o do fim")
        # D-2010 (VI.10d8h, OBRA-4, FOR0001.POR do TQS V26): «ARE ENG f» na ponta INICIAL da viga e «ARD ENG f» na FINAL
        # (V312 «18P9 ARE ENG 0.50»: mola na ponta do P9; V13 «50RV39 ARD ENG 0.50 51P8»: na ponta do P8) = engaste
        # parcial da viga (`fixidez_inicio`/`_fim`), só com as pontas do LDF mantidas.
        # AT.2 (rodadas EST-ART-FLE, -LAT, -TOR, -TRA e -F05 no TQS V26, «Articulação em trecho», `BeamRestraint`): os
        # grupos escritos depois do nó k valem para o trecho k → k+1; sufixo E = início desse trecho (no nó k), D = fim
        # (no nó k+1); AR flexão, AZ flexão lateral, AX torção, FX translação; «ENG f» = fator f, o código sozinho = 0.
        # O resto (nós do meio, outras restrições) vai a `Viga.articulacoes` (D-2293)
        pts_v = [tuple(map(float, q)) for q in nova.pontos]
        abs_v = [0.0]
        for q0, q1 in zip(pts_v, pts_v[1:]):
            abs_v.append(abs_v[-1] + math.dist(q0, q1))
        inteira = uteis[0] == 0 and uteis[-1] + 1 == len(todos_nos) - 1
        pontas: dict[tuple[float, str], dict] = {}
        resto = []
        for k, a in enumerate(nos_v):
            for g in (a.vinculos or ((a.vinculo,) if a.vinculo else ())):
                codigo, palavra, fator = g[0], (g[1] if len(g) > 1 else ""), (g[2] if len(g) > 2 else None)
                restricao = _RESTRICAO_LDF.get(codigo[:2])
                # D depois do último nó (sem trecho k → k+1): a ponta final, como a D-2010 lia
                j = k if codigo.endswith("E") else min(k + 1, len(nos_v) - 1)
                if restricao is None or palavra not in ("", "ENG") or (palavra == "ENG" and fator is None) \
                        or j >= len(nos_v) or (codigo.endswith("E") and k == len(nos_v) - 1):
                    resto.append((a.no, g))
                    continue
                f = 0.0 if palavra == "" else min(max(float(fator), 0.0), 1.0)
                lado = "inicio" if codigo.endswith("E") else "fim"
                if inteira and restricao == "flexao" and 0.0 < f < 1.0 and (j == 0 or j == len(nos_v) - 1):
                    if lado == "inicio":
                        nova.fixidez_inicio = f
                    else:
                        nova.fixidez_fim = f
                    continue
                pontas.setdefault((round(abs_v[j], 6), lado), {})[restricao] = f
        # AT.2c (D-2295): só as restrições escritas no LDF, mesmo com fator 1 (na grelha do TQS o «ENG 1.00» da flexão
        # vence o engastamento parcial do CRITGRE, rodada EST-ART-E10); a que falta vale 1 (`articulacao.fatores`)
        for (s_art, lado), fs in sorted(pontas.items()):
            nova.articulacoes.append({"s": s_art, "lado": lado,
                                      **{r: fs[r] for r in ("flexao", "flexao_lateral", "torcao", "translacao")
                                         if r in fs}})
        if resto:
            avisos.append(f"{pt.nome} {v.nome}: vinculação do TQS nos nós "
                          f"{[(no, ' '.join(str(x) for x in g if x not in (None, ''))) for no, g in resto]}"
                          " não lida: a viga fica contínua no apoio (hipótese D-1264, D-1430)")
        if nova.fixidez_inicio or nova.fixidez_fim:
            avisos.append(f"{pt.nome} {v.nome}: engaste parcial do TQS na ponta "
                          f"{'inicial ' + str(nova.fixidez_inicio) if nova.fixidez_inicio else ''}"
                          f"{' ' if nova.fixidez_inicio and nova.fixidez_fim else ''}"
                          f"{'final ' + str(nova.fixidez_fim) if nova.fixidez_fim else ''}: mola de giro no pórtico "
                          "(D-2010); a grelha fica contínua")
        if nova.articulacoes:
            avisos.append(f"{pt.nome} {v.nome}: {len(nova.articulacoes)} articulação(ões) em trecho do TQS (AT.2)")
        if any(a.tipo == "PF" for a in nos_v):
            avisos.append(f"{pt.nome} {v.nome}: apoio em pilar fictício do TQS (PF) nos nós "
                          f"{[a.no for a in nos_v if a.tipo == 'PF']}; o Estructo não tem esse apoio e a viga fica "
                          "sem apoio nesses pontos (D-523)")
        pedacos[v.nome] = [(nova, [a.no for a in nos_v])]
        faixas[v.nome] = [(nova, (manter[0], manter[-1] + 1))]
        pav.vigas.append(nova)
        for caso, natureza, ident in _naturezas(pt):
            for c in _cargas(planta, v.nome, caso, "DIS"):
                for nova, _ in pedacos[v.nome]:
                    nova.cargas.append(CargaAplicada(natureza, c.valor, f"LDF caso {caso}", caso=ident))
            for c in _cargas(planta, v.nome, caso, "DIP"):
                todos = [a.no for a in v.nos]
                eixo = [planta.nos[x] for x in todos]
                # T.1 (D-521): os nós da DIP podem ser do eixo ou nós soltos sobre a viga; vale a projeção no eixo
                projecoes = [_projetar(eixo, planta.nos[x]) for x in c.nos]
                if any(d > max(b for b, _h in v.secoes) / 2 + 0.05 for _s, d in projecoes):
                    avisos.append(f"{pt.nome} {v.nome}: carga DIP {c.nos} fora do eixo; não importada")
                    continue
                s_i, s_j = sorted(s for s, _d in projecoes)
                for nova, (a, b) in faixas[v.nome]:
                    s_a, s_b = _ao_longo(planta, todos, 0, a), _ao_longo(planta, todos, 0, b)
                    ini, fim = max(s_i, s_a), min(s_j, s_b)
                    if fim - ini <= TOL:
                        continue                  # só encosta na ponta do pedaço
                    if ini - s_a <= TOL and s_b - fim <= TOL:
                        nova.cargas.append(CargaAplicada(natureza, c.valor, f"LDF caso {caso}, nós {c.nos}",
                                                         caso=ident))
                    else:
                        # parte da viga: carga com trecho (D-467), medido no eixo do pedaço a partir do 1º ponto
                        comp = sum(math.dist(p, q) for p, q in zip(nova.pontos, nova.pontos[1:]))
                        trecho = (max(0.0, round(ini - s_a, 6)), min(comp, round(fim - s_a, 6)))
                        if trecho[1] - trecho[0] > TOL:
                            nova.cargas.append(CargaAplicada(natureza, c.valor, f"LDF caso {caso}, nós {c.nos}",
                                                             trecho=trecho, caso=ident))
    for v in planta.vigas:
        if v.nome not in pedacos:
            continue                 # AV<n>: o pedaço que contém o nó apoia na viga V<n>
        for a in v.nos:
            if a.tipo == "AV" and a.ref not in pedacos:
                avisos.append(f"{pt.nome} {v.nome}: apoio na {a.ref}, que não foi importada; fica pela geometria")
            elif a.tipo == "AV" and _pax(v.extras) != _pax(next(x for x in planta.vigas if x.nome == a.ref).extras):
                avisos.append(f"{pt.nome} {v.nome}: apoio na {a.ref}, que está em outro nível (PAX); fica pela "
                              "geometria")
            elif a.tipo == "AV":
                for nova, nos in pedacos[v.nome]:
                    if a.no in nos:
                        alvo = next((o for o, nos_o in pedacos[a.ref] if a.no in nos_o), pedacos[a.ref][0][0])
                        if alvo.id not in nova.apoios:
                            nova.apoios.append(alvo.id)


def _escada(laje, planta: PlantaLDF):
    """K.9b2 (D-115): o lance pelo contorno de quatro vértices com DFS (desnível de cada canto, cm no LDF): o pé é o lado
    dos dois cantos mais baixos (maior DFS) e o topo o dos dois mais altos; a linha de subida vai do meio de um ao meio
    do outro (`_retificado`), a largura é a média dos dois lados: a área que o TQS pesa é a do contorno (D-3872). Espelho e piso pelos números do `LANCE` (`LajeLDF.degraus`); espessura da laje.
    O `INC` não é lido. Devolve a `Escada` ou o motivo de não importar."""
    from estructo.modelo.elementos import Escada
    vs = laje.vertices
    if laje.degraus is None:
        return "sem espelho e piso no LANCE"
    if len(vs) < 4 or any(v.dfs is None or v.no not in planta.nos for v in vs):
        return "contorno sem quatro vértices com DFS"
    dfs = sorted({round(v.dfs, 6) for v in vs})
    if len(dfs) > 2:
        # D-1672 (OBRA-4, L8004 do 03-TIPO_01: DFS 342, 342, 342, 248,47, 171, 171): vértice de nível intermediário
        # é um ponto no lado do lance (o TQS marca onde o lado cruza a borda de outra laje); o pé e o topo são os
        # vértices dos níveis extremos, e os intermediários saem do contorno do lance
        vs = [v for v in vs if round(v.dfs, 6) in (dfs[0], dfs[-1])]
        dfs = [dfs[0], dfs[-1]]
        if len(vs) < 4:
            return "o pé e o topo não têm dois vértices cada"
    if len(dfs) != 2:
        return "os cantos não estão em dois níveis"
    if len(vs) > 4:
        # BOT.4 (D-1428, OBRA-7 E2 no 03-TOPO-FUND2): contorno com mais de quatro vértices, os de cada nível seguidos
        # (um dente de 6,5 × 10 cm no pé): ficam as duas pontas de cada sequência, o lado do pé e o do topo
        vs = _pontas_das_sequencias(vs)
        if vs is None:
            return "os vértices de cada nível não estão seguidos no contorno"
    baixo = [k for k, v in enumerate(vs) if round(v.dfs, 6) == dfs[1]]
    if len(baixo) != 2 or (baixo[1] - baixo[0]) % 4 not in (1, 3):
        return "o pé não é um lado do contorno"
    pe = [planta.nos[vs[k].no] for k in baixo]
    topo = [planta.nos[v.no] for k, v in enumerate(vs) if k not in baixo]
    piso, espelho, n = laje.degraus
    desnivel = abs(dfs[1] - dfs[0])
    if n and desnivel > 0:
        # T.1b (D-523): o espelho do LANCE é o nominal; o TQS recalcula o real pelo desnível entre o pé e o topo
        # (docs.tqs.com.br id 3801: a calculadora deduz o outro valor a partir do fixo); 19 espelhos em 3,40 m = 17,9 cm
        espelho = desnivel / n
    a, b = _retificado(pe, topo)
    # T.1: o nome da escada na fôrma do TQS é o título da laje do lance (`L8001 'E1' GRE LANCE ...`)
    return Escada(laje.titulo or laje.nome, pontos=[a, b], largura=(math.dist(*pe) + math.dist(*topo)) / 2, espessura=laje.espessura,
                  espelho=espelho, piso=piso, desnivel_inicio=dfs[1], desnivel_fim=dfs[0])


def _retificado(pe, topo):
    """Os dois pontos da linha de subida. D-3872: o TQS leva o canto do lance ao nó do pilar, e o contorno fecha em trapézio; com o pé e o topo
    paralelos e o eixo a menos de 5 % da largura fora da perpendicular a eles, a linha vai na perpendicular, pelo meio do trapézio."""
    a, b = (((p[0] + q[0]) / 2, (p[1] + q[1]) / 2) for p, q in (pe, topo))
    n = [((q[0] - p[0]) / math.dist(p, q), (q[1] - p[1]) / math.dist(p, q)) for p, q in (pe, topo)]
    fora = (b[0] - a[0]) * n[0][0] + (b[1] - a[1]) * n[0][1]
    if abs(n[0][0] * n[1][1] - n[0][1] * n[1][0]) > 1e-3 or not 1e-6 < abs(fora) <= 0.05 * math.dist(*pe):
        return a, b
    return tuple((q[0] + sinal * fora / 2 * n[0][0], q[1] + sinal * fora / 2 * n[0][1]) for q, sinal in ((a, 1.0), (b, -1.0)))


def _parcela_dos_degraus(escada, parcelas):
    """D-3872: o TQS só pesa a laje do lance, e o usuário lança os degraus numa parcela à parte (γ · e / 2 na projeção, ou com o cos α, na
    inclinação, com γ de 24 a 25 kN/m³ e arredondada a 0,01 tf/m²). Com uma parcela só não se sabe se é revestimento: ela fica."""
    if len(parcelas) < 2:
        return None
    from estructo.modelo import escadas as esc
    inclinada, projecao = esc.degraus_na_area_inclinada(escada), escada.espelho / 2
    folga = 0.05                                       # kN/m²: metade de 0,01 tf/m²
    return next((c for c in reversed(parcelas) if 24.0 * inclinada - folga <= c.valor <= 25.0 * projecao + folga), None)


def _pontas_das_sequencias(vs):
    """Os quatro vértices (primeiro e último de cada nível) do contorno cujos vértices de cada um dos dois níveis vêm
    seguidos (na volta do contorno), na ordem do contorno; None se um nível aparece em dois trechos."""
    nivel = [round(v.dfs, 6) for v in vs]
    n = len(vs)
    inicio = next((k for k in range(n) if nivel[k] != nivel[k - 1]), None)
    if inicio is None:
        return None
    ordem = [vs[(inicio + k) % n] for k in range(n)]
    niv = [nivel[(inicio + k) % n] for k in range(n)]
    trocas = [k for k in range(1, n) if niv[k] != niv[k - 1]]
    if len(trocas) != 1:
        return None
    t = trocas[0]
    return [ordem[0], ordem[t - 1], ordem[t], ordem[-1]]


TOL_APOIO_ESCADA_Z = 0.05      # m: o topo da viga de apoio a até 5 cm do nível da ponta do lance
FOLGA_APOIO_ESCADA = 0.10      # m: além da meia largura da viga, entre o meio da ponta do lance e o eixo dela


def _dist_ponto_eixo(p, pontos) -> float:
    melhor = math.inf
    for a, b in zip(pontos, pontos[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
        melhor = min(melhor, math.dist(p, (a[0] + t * dx, a[1] + t * dy)))
    return melhor


def _apoios_das_escadas(e: Edificio, plantas: list[PlantaTQS], avisos: list[str]) -> None:
    """PB.6 (D-1174): apoios de cada escada importada pela geometria. A ponta do lance (o pé, no `desnivel_inicio`, e o
    topo, no `desnivel_fim`) apoia na viga cujo eixo passa a até meia largura + 10 cm do meio da ponta e cujo topo está
    a até 5 cm do nível dela, em qualquer planta (o pé da escada do Térreo pode cair na viga da planta de baixo, que o
    TQS representa no Térreo com a viga fictícia FIC). Ligação articulada (o padrão do `ApoioEscada`). Ponta sem viga:
    a escada fica sem apoio nela, com aviso (como antes da PB.6)."""
    from estructo.modelo.elementos import ApoioEscada
    vigas = []                       # (viga, cota do topo, planta)
    for pav in e.pavimentos:
        desnivel = {n.numero: n.desnivel for n in getattr(pav, "niveis_auxiliares", ())}
        for v in pav.vigas:
            vigas.append((v, pav.cota - desnivel.get(v.nivel_auxiliar, 0.0) - v.dfs, pav))
    fic = {pt.nome: pt.ficticias for pt in plantas}
    for pav in e.pavimentos:
        for esc in pav.escadas:
            if len(esc.pontos) < 2:
                continue
            for extremo, ponto, desnivel in (("Início", esc.pontos[0], esc.desnivel_inicio),
                                             ("Fim", esc.pontos[-1], esc.desnivel_fim)):
                z = pav.cota - desnivel
                achadas = [(v, p) for v, zt, p in vigas if v.dfs_fim is None and abs(zt - z) <= TOL_APOIO_ESCADA_Z
                           and _dist_ponto_eixo(ponto, v.pontos) <= v.b / 2 + FOLGA_APOIO_ESCADA]
                if achadas:
                    v, p = min(achadas, key=lambda vp: _dist_ponto_eixo(ponto, vp[0].pontos))
                    esc.apoios.append(ApoioEscada(v.id, "Viga", extremo))
                    if p is not pav:
                        avisos.append(f"{pav.nome} {esc.nome}: {'pé' if extremo == 'Início' else 'topo'} apoiado na "
                                      f"{v.nome} de {p.nome} (D-1174)")
                    continue
                f = next((nome for nome, pts, _d in fic.get(pav.nome, ())
                          if _dist_ponto_eixo(ponto, pts) <= FOLGA_APOIO_ESCADA), None)
                avisos.append(f"{pav.nome} {esc.nome}: {'pé' if extremo == 'Início' else 'topo'} sem viga de apoio no "
                              f"nível dele" + (f" (o TQS o apoia na viga fictícia {f})" if f else "")
                              + "; escolha o apoio na escada (D-1174)")


def _rampa(laje, pt: PlantaTQS) -> tuple[list[float], list[bool]] | None:
    """D-2910 (OBRA-7, L8001 'R1' e L8003 'R3'): (DFS dos vértices, [pé, topo] sobre viga fictícia) da
    rampa com os lados livres; None quando um lado que desce tem apoio (as vigas inclinadas da OBRA-4, D-1673) ou quando
    os DFS dos vértices não formam uma ponta de cada lado."""
    planta, vs = pt.planta, laje.vertices
    if any(v.dfs is None for v in vs):
        return None
    if any(abs(a.dfs - b.dfs) > TOL and not a.livre for a, b in zip(vs, vs[1:] + vs[:1])):
        return None
    desniveis = [float(v.dfs) for v in vs]
    pontas = rampas.pontas(planta.contorno_laje(laje), desniveis)
    if not pontas:
        return None
    return desniveis, [any(abs(d - dfs) <= FOLGA_APOIO_ESCADA and _dist_ponto_eixo(meio, eixo) <= FOLGA_APOIO_ESCADA
                           for _nome, eixo, d in pt.ficticias) for meio, dfs in pontas]


def _lajes(pav: Pavimento, pt: PlantaTQS, avisos: list[str]) -> None:
    planta = pt.planta
    usados: set[int] = set()
    for laje in planta.lajes:
        rampa = laje.escada and "LANCE" not in laje.opcoes
        if rampa:
            # VI.10d9b (D-1673, OBRA-4 L8005 'R5' e L8002 'R2'): «INC» sem «LANCE» é rampa. O TQS a põe na grelha como
            # laje plana em projeção (GREFOR.LST: área entre faces e PP = área × h × γ, sem 1/cos α), apoiada nas
            # vigas do contorno (as inclinadas, D-1671); o PAX -1 dela não é um nível auxiliar
            inclinada = _rampa(laje, pt)
            if inclinada is None:
                avisos.append(f"{pt.nome} {laje.nome}: rampa (INC sem LANCE) importada como laje plana na grelha, no nível "
                              "da planta, como o TQS (D-1673)")
            else:
                onde = " e ".join(nome for nome, apoiada in zip(("pé", "topo"), inclinada[1]) if apoiada)
                avisos.append(f"{pt.nome} {laje.nome}: rampa (INC sem LANCE) sem vigas inclinadas, ligada aos patamares nas "
                              "pontas dela, como o TQS" + (f"; {onde} sobre viga fictícia: apoio rígido, e metade da carga "
                              "da rampa vai ao pavimento na cota dele (D-2912)" if onde else "") + " (D-2910)")
        elif laje.escada:
            escada = _escada(laje, planta)
            if isinstance(escada, str):
                avisos.append(f"{pt.nome} {laje.nome}: escada (LANCE/INC) não importada: {escada}")
                continue
            if abs(escada.espelho - laje.degraus[1]) > 5e-4:
                avisos.append(f"{pt.nome} {escada.nome}: espelho {escada.espelho * 100:.2f} cm pelo desnível "
                              f"(nominal do lance {laje.degraus[1] * 100:.2f} cm), como o TQS")
            for caso, natureza, ident in _naturezas(pt):
                parcelas = _cargas(planta, laje.nome, caso, "ADI")
                degraus = _parcela_dos_degraus(escada, parcelas) if natureza == "Permanente" else None
                if degraus is not None:
                    avisos.append(f"{pt.nome} {escada.nome}: a carga permanente de {format(degraus.valor, '.2f').replace('.', ',')} kN/m² é o peso dos degraus, que o TQS não "
                                  "soma; não importada, porque o Estructo já o conta pela geometria (D-3872)")
                for c in parcelas:
                    if c is degraus:
                        continue
                    escada.cargas.append(CargaAplicada(natureza, c.valor, f"LDF caso {caso}", caso=ident))
            pav.escadas.append(escada)
            continue
        nivel = 0 if rampa else _pax(laje.extras)
        if nivel < 0:
            avisos.append(f"{pt.nome} {laje.nome}: laje com PAX {nivel} não importada (sentido desconhecido, D-98)")
            continue
        if any(getattr(v, "engaste", False) for v in laje.vertices):
            # T.10f (OBRA-2, 03-ÁTICO): a borda engastada imposta no TQS («ENG» no vértice) não tem campo na laje do
            # Estructo; a laje entra e a continuidade fica a da grelha do pavimento
            avisos.append(f"{pt.nome} {laje.nome}: borda engastada do TQS (ENG) não importada; a continuidade é a da "
                          "grelha do Estructo")
        trelicada = laje.nervura is not None and laje.nervura.trelicada is not None
        nova = Laje(laje.nome, tipo="Treliçada" if trelicada else ("Nervurada" if laje.nervura else "Maciça"),
                    contorno=planta.contorno_laje(laje), espessura=laje.espessura, rebaixo=laje.dfs,
                    nivel_auxiliar=nivel, patamar=laje.patamar)
        lados = list(zip(laje.vertices, nova.contorno, nova.contorno[1:] + nova.contorno[:1]))
        nova.bordas_articuladas = [[a, b] for v, a, b in lados if v.articulado and a != b]      # D-3170
        nova.bordas_livres = [[a, b] for v, a, b in lados if v.livre and a != b]                # D-4284
        if rampa and inclinada is not None:
            nova.rampa, nova.rampa_apoiada = inclinada
        if laje.nervura:
            nova.nervura = _nervura(laje, nova.contorno, planta, usados)
        else:
            _capiteis_macica(nova, planta)
        if laje.base_elastica:            # BE.1 (D-2090): laje sobre base elástica (BEL), molas por nó da malha
            nova.base_elastica = laje.base_elastica[0]
            nova.base_elastica_horizontal = list(laje.base_elastica[1:])
        for caso, natureza, ident in _naturezas(pt):
            for c in _cargas(planta, laje.nome, caso, "ADI"):
                nova.cargas.append(CargaAplicada(natureza, c.valor, f"LDF caso {caso}", caso=ident))
            for c in _cargas(planta, laje.nome, caso, "ARE"):      # T.1: carga numa região da laje (D-468)
                nova.cargas.append(CargaAplicada(natureza, c.valor, f"LDF caso {caso}, região",
                                                 regiao=[tuple(x) for x in c.regiao], caso=ident))
            for c in _cargas(planta, laje.nome, caso, "DIP"):      # parede sobre a laje (K.4d): reta entre os dois nós
                if any(n not in planta.nos for n in c.nos):
                    avisos.append(f"{pt.nome} {laje.nome}: carga linear na laje (DIP {c.nos}, caso {caso}) com nó "
                                  "não definido; não importada")
                    continue
                nova.cargas_lineares.append(CargaLinearLaje([planta.nos[n] for n in c.nos], natureza, c.valor,
                                                            f"LDF caso {caso}, nós {c.nos}", caso=ident))
        pav.lajes.append(nova)
    for k, v in enumerate(planta.vazios_nervura):
        if k not in usados:
            avisos.append(f"{pt.nome}: vazio de nervura em ({v.centro[0]:g}, {v.centro[1]:g}) fora de laje nervurada; "
                          "não importado")


def _poligono_capitel(poli) -> list[tuple[float, float]]:
    pts = [tuple(q) for q in poli]
    if len(pts) > 3 and math.dist(pts[0], pts[-1]) < 1e-6:
        pts = pts[:-1]                               # o LDF fecha o polígono repetindo o primeiro ponto
    return pts


def _capiteis_macica(nova: Laje, planta: PlantaLDF) -> None:
    """VI.11e (D-2460): capitel do TQS numa laje MACIÇA («CAPITEL HC h; polígono»), a região mais grossa em volta do
    pilar; vai a `Laje.capiteis_macica` com a altura HC (total, como o dropPanelThickness da ida). Sem HC maior que a
    laje não é capitel de maciça (fica de fora, como antes)."""
    for poli, hc in zip(planta.capiteis, planta.capiteis_h or [None] * len(planta.capiteis)):
        pts = _poligono_capitel(poli)
        if hc is None or not hc > nova.espessura + 1e-9 or len(pts) < 3:
            continue
        if pg.ponto_no_poligono(pg.centroide(pts), nova.contorno) == pg.FORA:
            continue
        nova.capiteis_macica.append(pts)
        nova.espessura_capitel = max(nova.espessura_capitel, hc)


def _bloco_corrente(laje, contorno, planta: PlantaLDF, usados: set[int]) -> dict[str, float]:
    """D-2933 (VI.11f3, OBRA-7): {"x" | "y": vazio médio} da fôrma bidirecional pelos blocos lançados (VNERV), nas
    direções em que eles diferem do NERV. O NERV da OBRA-7 diz DNX = 46 (intereixo 61), mas os blocos são de 47 a cada 62
    cm, e a malha do .GRE do TQS segue os blocos (nervura de 0,15 e linhas a cada 0,62). Só troca quando a medida mais
    comum e o passo mais comum concordam entre si: passo = bloco + (LN + LS)/2, a 1 mm."""
    n = laje.nervura
    if not all(getattr(n, d)[1] > 0 for d in ("x", "y")):
        return {}                                        # fôrma numa direção só: o VNERV não dá o intereixo
    ang = math.radians(laje.angulo)
    c, s = math.cos(ang), math.sin(ang)
    blocos = []
    for k, v in enumerate(planta.vazios_nervura):
        if k in usados or pg.ponto_no_poligono(tuple(v.centro), contorno) != pg.DENTRO:
            continue
        (x, y), (dx, dy) = v.centro, (v.dx, v.dy)
        if round((v.angulo - laje.angulo) / 90.0) % 2:
            dx, dy = dy, dx
        blocos.append((x * c + y * s, y * c - x * s, dx, dy))
    saida = {}
    for i, d in enumerate(("x", "y")):
        inf, vazio, sup = getattr(n, d)
        nervura = (inf + (sup if sup > 0 else inf)) / 2
        if not blocos:
            break
        bloco = Counter(round(b[2 + i], 3) for b in blocos).most_common(1)[0][0]
        if abs(bloco - vazio) <= 1e-3:
            continue
        fila = sorted((round(b[1 - i], 2), b[i]) for b in blocos)
        passos = Counter(round(q[1] - p[1], 3) for p, q in zip(fila, fila[1:]) if p[0] == q[0])
        if passos and abs(passos.most_common(1)[0][0] - bloco - nervura) <= 1e-3:
            saida[d] = bloco
    return saida


def _nervura(laje, contorno, planta: PlantaLDF, usados: set[int]) -> NervuraLaje:
    """K.3d8a (D-99): fôrma pelas medidas do NERV (nervura embaixo LN, vazio médio DN, nervura em cima LS por direção;
    intereixo = DN + (LN + LS)/2, vazio embaixo = intereixo − LN, em cima = intereixo − LS), capa, ângulo da laje,
    enchimento (ENCH lido como tf/m³, hipótese da D-99) e os vazios (VNERV) com o centro dentro do contorno.
    D-2933: DN é o dos blocos lançados, quando a medida e o passo deles são outros (`_bloco_corrente`).
    As medidas X do NERV (DNX = ESX do VNERV) são ao longo de x: nervuras que correm em y, os campos `_y` da fôrma
    (convenção de `formas_nervura.extensoes_do_vazio`, D-99). Eixos da fôrma: os da laje (ANG); o VNERV girado de 90°
    em relação a ela troca ESX e ESY."""
    n = laje.nervura
    corrente = {} if n.trelicada is not None else _bloco_corrente(laje, contorno, planta, usados)
    medidas = {}
    for d in ("x", "y"):
        inf, vazio, sup = getattr(n, d)
        vazio = corrente.get(d, vazio)
        if inf > 0 and sup <= 0 < vazio:
            sup = inf          # T.1 (D-521, hipótese): LS = 0 com LN > 0 = nervura de faces verticais
        e = vazio + (inf + sup) / 2 if vazio > 0 else n.intereixo(d)
        medidas[d] = (e, e - inf, e - sup)
    angulo = laje.angulo
    calha = comprimento = 0.0
    if n.trelicada is not None and medidas["x"][0] > 0 and medidas["y"][0] > 0:
        # CT.3 (D-2541): bloco com calha transversal («EPS Bidirecional»): a direção Y do NERV é a nervura entre blocos
        # (LNY = 2 · calha, DNY = comprimento do bloco); as vigotas seguem numa direção só
        calha, comprimento = n.y[0] / 2, n.y[1]
        medidas["y"] = (0.0, 0.0, 0.0)
    if medidas["y"][0] <= 0 < medidas["x"][0] or medidas["x"][0] <= 0 < medidas["y"][0]:
        # T.1 (D-521): nervura numa direção só (o NERV com as medidas da outra zeradas) = fôrma unidirecional, que no
        # Estructo tem as nervuras correndo em x da fôrma: medidas X do NERV (nervuras correndo em y) giram a fôrma 90°
        if medidas["x"][0] > 0:
            if n.trelicada is None:
                angulo += 90.0
            medidas["y"] = medidas["x"]
        elif n.trelicada is not None:
            angulo += 90.0
        # T.1b (D-792): na treliçada do TQS o contrário: as medidas X do NERV são o vão entre vigotas que correm em x
        # da laje (OBRA-5: o VNERV com ESY = DNX = 40 empilhado a cada 49 cm na direção y da laje; as contagens
        # de vigotas da TREFER.LST conferem)
        forma = FormaNervura(f"LDF {laje.nome}", "TQS (LDF)", "unidirecional", n.altura, *medidas["y"], 0.0, 0.0, 0.0)
        if n.trelicada is not None:
            # T.1b (D-792, hipótese): treliçada do TQS; o bloco «H<altura>/<largura>/<comprimento>» (cm) dá o comprimento
            # da peça de enchimento ao longo da vigota; o catálogo e o bloco ficam no nome da fôrma
            m = re.fullmatch(r"\s*H?\s*[\d.]+\s*/\s*[\d.]+\s*/\s*([\d.]+)\s*", n.trelicada[1])
            forma = replace(forma, nome=f"LDF {laje.nome} {n.trelicada[1]}", fabricante=n.trelicada[0],
                            comprimento=comprimento or (float(m.group(1)) / 100.0 if m else 0.0), calha=calha)
    else:
        forma = FormaNervura(f"LDF {laje.nome}", "TQS (LDF)", "bidirecional", n.altura, *medidas["y"], *medidas["x"],
                             volume_vazio=n.volume_vazio, inercia_x=n.inercias[1], inercia_y=n.inercias[0],
                             capa_inercia=n.capa if any(n.inercias) else 0.0)      # medidas X = nervuras que correm em y (D-99)
    proprios = [(k, v) for k, v in enumerate(planta.vazios_nervura)
                if k not in usados and pg.ponto_no_poligono(tuple(v.centro), contorno) == pg.DENTRO]
    def girado(v):          # vazio girado de 90° em relação à fôrma (só a nervurada)
        return n.trelicada is None and round((v.angulo - angulo) / 90.0) % 2 == 1
    if forma.tipo == "unidirecional" and n.trelicada is None and proprios:
        # VI.11e3e2: o comprimento da peça é a maior medida dos VNERV ao longo da nervura; sem ele o vazio ficava sem
        # volume e a laje pesava como maciça (EST-OP-LAJES-UNI2: 1900 kN contra 1311 do TQS)
        forma = replace(forma, comprimento=max(v.dy if girado(v) else v.dx for _, v in proprios))
    medias = ((forma.vazio_inferior_y + forma.vazio_superior_y) / 2, (forma.vazio_inferior_x + forma.vazio_superior_x) / 2)
    vazios = []
    for k, v in proprios:
        usados.add(k)
        dx, dy = v.dx, v.dy
        if girado(v):
            dx, dy = dy, dx                     # (treliçada, D-792: ESX é sempre o comprimento do bloco, ESY a largura)
        mx, my = (0.0 if abs(d - m) <= 1e-3 else d for d, m in zip((dx, dy), medias))   # inteiro: 0
        if forma.tipo == "unidirecional" and forma.comprimento > 0:
            # T.1b (D-792): treliçada: o bloco inteiro (ESX = comprimento, ESY = vão entre vigotas) ou cortado em
            # qualquer das duas medidas (OBRA-5: 56 × 40, 100 × 12,9 junto da borda)
            mx = 0.0 if abs(dx - forma.comprimento) <= 1e-3 else dx
            my = 0.0 if abs(dy - forma.vazio_inferior_x) <= 1e-3 else dy
        elif forma.tipo == "unidirecional":
            mx = my = 0.0      # T.1 (D-521): faixa contínua entre nervuras, vazio inteiro (sem bloco recortado)
        vazios.append(VazioLaje(tuple(v.centro), mx, my))
    capiteis = []
    for poli in planta.capiteis:
        pts = [tuple(q) for q in poli]
        if len(pts) > 3 and math.dist(pts[0], pts[-1]) < 1e-6:
            pts = pts[:-1]                               # o LDF fecha o polígono repetindo o primeiro ponto
        if len(pts) >= 3 and pg.ponto_no_poligono(pg.centroide(pts), contorno) != pg.FORA:
            capiteis.append(pts)
    dados = {} if n.trelicada is None else {"trelicada": list(n.trelicada),
                                            "numeros": list(getattr(n, "trelicada_numeros", ()) or ())}
    # PB.8e (D-1256): o ângulo de cada VNERV é dado da fôrma, não sai do ANG da laje (OBRA-2: 283 fôrmas a 270° em
    # lajes de ANG 90; OBRA-1 e OBRA-3 a 90° nas de ANG 90). Guarda os que diferem do ANG da laje, para a ida
    ang_laje = float(laje.angulo) % 360.0
    diferentes = {chave_vazio(v.centro): round(float(v.angulo) % 360.0, 6) for _, v in proprios
                  if abs((float(v.angulo) - ang_laje + 180.0) % 360.0 - 180.0) > 1e-2}
    if n.trelicada is not None and diferentes:
        dados["ang_vazios"] = diferentes
    return NervuraLaje(forma, n.capa, angulo, n.enchimento * KN_POR_TF, vazios, capiteis, dados_tqs=dados)


ORIGEM_FAIXA = "faixa_da_laje"        # D-1017: chave da origem da carga da laje vizinha sobre a viga faixa


def _buracos(pav: Pavimento, pt: PlantaTQS, avisos: list[str]) -> None:
    """T.10f (OBRA-2 02-COBERTURA, FOR0004: furo de 40 × 40 com o X na camada BURACO e as cotas dele): o «BURACO» do LDF
    vira abertura «Furo em laje» na laje que contém o centro dele (o LDF fecha o polígono repetindo o 1º ponto). Fora
    de laje: aviso. O tipo «Furo em laje» não mexe na distribuição das nervuras (o TQS não traz o tipo)."""
    from estructo.modelo.elementos import Abertura
    k = len(pav.aberturas)
    for poli, pelos_nos in zip(pt.planta.buracos, pt.planta.buracos_pelos_nos):
        pts = [tuple(q) for q in poli]
        if len(pts) > 3 and math.dist(pts[0], pts[-1]) < 1e-6:
            pts = pts[:-1]
        if len(pts) < 3:
            continue
        centro = pg.centroide(pts)
        # D-2051: o «buraco fictício» (laje dentro de laje) recorta a laje de fora, nunca a laje de dentro, que fica
        # toda dentro do buraco
        laje = next((lj for lj in pav.lajes if pg.ponto_no_poligono(centro, lj.contorno) != pg.FORA
                     and not all(pg.ponto_no_poligono(tuple(map(float, q)), pts) != pg.FORA for q in lj.contorno)),
                    None)
        if laje is None:
            avisos.append(f"{pt.nome}: furo do TQS em ({centro[0]:.2f}; {centro[1]:.2f}) m fora das lajes; não "
                          "importado")
            continue
        k += 1
        pav.aberturas.append(Abertura(f"F{k}", laje_id=laje.id, contorno=pts, tipo="Furo em laje",
                                      pelos_nos=pelos_nos))


def _lajes_sobre_as_faixas(pav: Pavimento, pt: PlantaTQS, avisos: list[str]) -> None:
    """T.10k (D-1017, escolha do Eng. Rodrigo em 05/12/2026: «Aplicar, com aviso»): a viga faixa («FAI») recebe por área
    as cargas adicionais (ADI, a laje inteira) das lajes vizinhas, meia largura de cada lado: carga por área de valor/2
    sobre b (= valor × b/2). O TQS não as põe (o AREA da laje é o de entre as faces e a grelha só leva à faixa o peso
    próprio e as paredes; FOR0004M.GRE da OBRA-3). A laje de cada lado se acha pelo ponto a b/4 do eixo, no meio de
    cada trecho (o contorno da laje do TQS vai até o eixo da faixa). Com o critério «Contorno da laje (eixos das vigas)»
    a laje já carrega essa área e o somatório deixa estas de fora (`origem["faixa_da_laje"]`)."""
    for v in pav.vigas:
        if not getattr(v, "viga_faixa", False):
            continue
        pts = [tuple(map(float, q)) for q in v.pontos]
        s, acumulado = [], 0.0
        for a, b in zip(pts, pts[1:]):
            s.append((acumulado, acumulado + math.dist(a, b)))
            acumulado += math.dist(a, b)
        recebidas, trechos = set(), {}
        for (a, b), (s0, s1) in zip(zip(pts, pts[1:]), s):
            comp = math.dist(a, b)
            if comp <= TOL:
                continue
            nx, ny = -(b[1] - a[1]) / comp, (b[0] - a[0]) / comp
            meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            for lado in (1.0, -1.0):
                d = lado * float(v.b) / 4
                ponto = (meio[0] + nx * d, meio[1] + ny * d)
                laje = next((lj for lj in pav.lajes if lj.nivel_auxiliar == v.nivel_auxiliar and len(lj.contorno) >= 3
                             and pg.ponto_no_poligono(ponto, lj.contorno) == pg.DENTRO), None)
                if laje is None:
                    continue
                for c in laje.cargas:
                    if c.regiao is not None or c.por_area:
                        continue
                    chave = (laje.nome, lado, c.natureza, c.valor, c.caso, c.descricao)
                    trechos.setdefault(chave, []).append([s0, s1])
                    recebidas.add(laje.nome)
        for (nome, _lado, natureza, valor, caso, descricao), lista in trechos.items():
            juntos = []                                # trechos seguidos com a mesma laje viram um só
            for t in lista:
                if juntos and abs(juntos[-1][1] - t[0]) <= TOL:
                    juntos[-1][1] = t[1]
                else:
                    juntos.append(list(t))
            for t0, t1 in juntos:
                inteira = t0 <= TOL and t1 >= acumulado - TOL
                v.cargas.append(CargaAplicada(
                    natureza, valor / 2, f"{descricao}, da {nome} sobre a faixa (meia largura)",
                    {"programa": "TQS (LDF)", ORIGEM_FAIXA: nome}, caso, None if inteira else (t0, t1), por_area=True))
        if recebidas:
            avisos.append(f"{pt.nome} {v.nome}: viga faixa com a carga das lajes {', '.join(sorted(recebidas))} sobre "
                          "a largura dela (meia largura de cada lado); o TQS não aplica essa carga na faixa (D-1017)")


def _conferir_total(pt: PlantaTQS, avisos: list[str]) -> None:
    empuxos = {em.caso for em in pt.planta.empuxos}
    conhecidos = {CASO_PESO_PROPRIO, CASO_PERMANENTE, CASO_VARIAVEL, CASO_TOTAL, *pt.casos_proprios, *empuxos}
    for caso in sorted({c.caso for c in pt.planta.cargas if c.valor or any(c.horizontais)} - conhecidos):
        avisos.append(f"{pt.nome}: cargas do caso {caso} do LDF fora da lista de casos do TQS; não importadas (D-3782)")
    soma = {}
    for c in pt.planta.cargas:
        if c.caso in (CASO_PESO_PROPRIO, CASO_PERMANENTE, CASO_VARIAVEL, CASO_TOTAL):
            chave = (c.elemento, c.tipo, c.nos)
            soma.setdefault(chave + (c.regiao,), [0.0, 0.0])[c.caso == CASO_TOTAL] += c.valor
    for (elemento, tipo, nos, _regiao), (parcelas, total) in soma.items():
        if abs(parcelas - total) > 1e-6:
            unidade = {"ADI": "kN/m²", "ARE": "kN/m²", "CON": "kN", "PIL": "kN"}.get(tipo, "kN/m")
            avisos.append(f"{pt.nome} {elemento}: caso 1 ({tipo}) ≠ casos 2 + 3 + 4 "
                          f"({total:.3f} ≠ {parcelas:.3f} {unidade})")


def _altura_pelos_dfs(laje) -> float | None:
    """Desnível entre o canto mais baixo e o mais alto do lance (m), pelos DFS dos vértices; None se falta algum."""
    dfs = [v.dfs for v in laje.vertices]
    if len(dfs) < 3 or any(d is None for d in dfs) or max(dfs) - min(dfs) <= 0:
        return None
    return round(max(dfs) - min(dfs), 4)


def _patamar_comum(lances) -> float | None:
    """m: o DFS (> 0) de uma ponta comum a todos os lances (pé de um e topo do outro), pelos DFS dos cantos; None se
    falta DFS, se há menos de dois lances ou se não há um único valor comum."""
    if len(lances) < 2:
        return None
    pontas = []
    for lj in lances:
        dfs = [v.dfs for v in lj.vertices]
        if len(dfs) < 3 or any(d is None for d in dfs):
            return None
        pontas.append({round(min(dfs), 4), round(max(dfs), 4)})
    comuns = {d for d in set.intersection(*pontas) if d > 0}
    return comuns.pop() if len(comuns) == 1 else None


def _patamares_pela_metade(pav: Pavimento, nome: str, avisos: list[str]) -> None:
    """VI.10e8 (D-1428, D-3004; OBRA-7): o patamar de escada em nível auxiliar com só três vértices no LDF, um triângulo retângulo, é a
    metade do retângulo que o TQS calcula (a área da GREFOR.LST é a do retângulo). Com a ponta de dois lances na cota dele e na borda do
    retângulo, entra o quarto canto."""
    from estructo.modelo import desnivel_do_nivel
    for laje in pav.lajes:
        if not laje.nivel_auxiliar or len(laje.contorno) != 3:
            continue
        a, b, c = laje.contorno
        cantos = [(p, q, r) for p, q, r in ((a, b, c), (b, c, a), (c, a, b))
                  if abs((p[0] - q[0]) * (r[0] - q[0]) + (p[1] - q[1]) * (r[1] - q[1])) <= 0.01 * math.dist(p, q) * math.dist(r, q)]
        if not cantos:
            continue
        p, q, r = cantos[0]                                  # o ângulo reto em q
        quarto = (p[0] + r[0] - q[0], p[1] + r[1] - q[1])
        ret = [p, q, r, quarto]
        desnivel = desnivel_do_nivel(pav, laje.nivel_auxiliar)
        pontas = [pt for e in pav.escadas for pt, d in zip(e.pontos, (e.desnivel_inicio, e.desnivel_fim)) if abs(d - desnivel) <= 0.05]
        if sum(min(pg.distancia_ponto_segmento(x, u, v) for u, v in zip(ret, ret[1:] + ret[:1])) <= 0.02 for x in pontas) < 2:
            continue
        laje.contorno = ret
        avisos.append(f"{nome} {laje.nome}: patamar de escada com três vértices no LDF, a metade do retângulo que o TQS calcula; importado "
                      "com o retângulo inteiro (D-3004)")


def _niveis_auxiliares(pav: Pavimento, pt: PlantaTQS, baixo: PlantaTQS | None, avisos: list[str]) -> None:
    """K.9a3 (D-112): um `NivelAuxiliar` por PAX usado nas vigas e lajes importadas da planta, com o desnível dado;
    sem ele, a altura dos lances de escada da planta (um só nível e lances iguais) ou a meia altura da planta de baixo
    (hipóteses, com aviso)."""
    from estructo.modelo import NivelAuxiliar
    usados = sorted({x.nivel_auxiliar for x in (*pav.vigas, *pav.lajes) if x.nivel_auxiliar > 0})
    lances = [lj for lj in pt.planta.lajes if lj.degraus]
    # VI.10b11 (D-1770, OBRA-8 04-TIPO_02, L8007/L8008 `LANCE 28 17 10` com DFS 0/153/306): a altura do lance é a
    # diferença entre os DFS dos cantos (o desnível real, como o espelho real do T.1b, D-523); o nominal espelho × n
    # (10 × 17 = 1,70 m) deixava o patamar 17 cm abaixo das pontas dos lances (o pórtico do TQS tem os nós do patamar
    # a 1,53 m abaixo de cada piso). Sem DFS em todos os cantos, o nominal (D-112)
    alturas_dfs = {lj.nome: _altura_pelos_dfs(lj) for lj in lances}
    alturas = {alturas_dfs[lj.nome] if alturas_dfs[lj.nome] is not None else round(lj.degraus[1] * lj.degraus[2], 4)
               for lj in lances}
    for n in usados:
        desnivel = pt.niveis_auxiliares.get(n)
        if desnivel is None and len(usados) == 1 and len(alturas) == 1:
            # hipótese (D-112): o patamar fica a um lance de escada abaixo da planta (lances iguais na planta)
            desnivel = alturas.pop()
            _piso, espelho, k = lances[0].degraus
            nomes = ", ".join(lj.nome for lj in lances)
            if all(alturas_dfs[lj.nome] is not None for lj in lances):
                avisos.append(f"{pt.nome}: desnível do nível auxiliar {n} (PAX {n}) pelo desnível dos lances {nomes} "
                              f"(DFS dos cantos): {desnivel:.3f} m (hipótese, confira nos dados do edifício do TQS)")
            else:
                avisos.append(f"{pt.nome}: desnível do nível auxiliar {n} (PAX {n}) pelos degraus dos lances {nomes}: "
                              f"{k} × {round(espelho * 100, 2):g} cm = {desnivel:.3f} m (hipótese, confira nos dados do "
                              "edifício do TQS)")
        if desnivel is None and len(usados) == 1 and (comum := _patamar_comum(lances)) is not None:
            # VI.10d9f (D-1677, OBRA-4 07-ROOFTOP: L8013 DFS 306 → 163 e L8014 163 → 0, lances de alturas diferentes):
            # o patamar fica no DFS da ponta comum a todos os lances, onde o TQS liga o lance ao patamar (PAX); a meia
            # altura da planta de baixo (1,53 m) deixava a ponta de cada lance sem grelha e a metade fora do modelo
            desnivel = comum
            avisos.append(f"{pt.nome}: desnível do nível auxiliar {n} (PAX {n}) pela ponta comum dos lances "
                          f"{', '.join(lj.nome for lj in lances)} (DFS dos cantos): {desnivel:.3f} m (hipótese, "
                          "confira nos dados do edifício do TQS)")
        if desnivel is None and baixo is not None:
            desnivel = baixo.altura / 2
            avisos.append(f"{pt.nome}: desnível do nível auxiliar {n} (PAX {n}) não informado; adotada a meia altura "
                          f"da planta de baixo, {desnivel:.3f} m (hipótese, confira nos dados do edifício do TQS)")
        if desnivel is None:
            avisos.append(f"{pt.nome}: PAX {n} sem desnível e sem planta abaixo; elementos voltam ao nível da planta")
            for x in (*pav.vigas, *pav.lajes):
                if x.nivel_auxiliar == n:
                    x.nivel_auxiliar = 0
            continue
        pav.niveis_auxiliares.append(NivelAuxiliar(n, float(desnivel), f"PAX {n}"))


def _aco(e: Edificio, plantas: list[PlantaTQS], avisos: list[str]) -> None:
    """MET.21d (D-3079): com todas as vigas e pilares em perfil, o edifício é metálico; o aço do TQS vai no aviso, porque no Estructo
    ele é critério por família de perfil."""
    from estructo.modelo import barras_de_aco as ba
    from estructo.modelo.pre_moldado import METALICA
    barras = [*e.pilares, *(v for pav in e.pavimentos for v in pav.vigas)]
    if barras and all(ba.de_aco(x) for x in barras):
        e.tipo_estrutura = METALICA
    if materiais := sorted({x.material for pt in plantas for x in (*pt.planta.vigas, *pt.planta.pilares) if x.perfil and x.material}):
        avisos.append(f"aço dos perfis no TQS: {', '.join(materiais)}; confira o aço de cada família nos critérios de metálicas")


def edificio_de_ldf(nome: str, plantas: list[PlantaTQS], fck: float) -> tuple[Edificio, list[str]]:
    """Edifício com as plantas dadas (de baixo para cima) e os avisos da importação."""
    plantas = sorted(plantas, key=lambda p: p.cota)
    # a altura da planta (até a de cima) vira o pé-direito do Estructo, até a de baixo, como no TQS (26/11/2026)
    pes = pes_direitos_de_alturas([p.cota for p in plantas], [p.altura for p in plantas],
                                  [p.repeticoes for p in plantas])
    e = Edificio(nome, pavimentos=[Pavimento(p.nome, p.cota, pd, p.tipo, repeticoes=p.repeticoes)
                                   for p, pd in zip(plantas, pes)], fck=fck, fck_pilares=fck, fck_fundacoes=fck)
    e.casos_carga = list({c.id: c for p in plantas for _n, c in sorted(p.casos_proprios.items())}.values())
    avisos: list[str] = []
    for baixo, cima in zip(plantas, plantas[1:]):
        if abs(baixo.cota + baixo.altura * max(baixo.repeticoes, 1) - cima.cota) > TOL:
            avisos.append(f"{baixo.nome}: cota + altura × repetições não chega à cota de {cima.nome}")
    for k, pt in enumerate(plantas):
        avisos += [f"{pt.nome}: {a}" for a in pt.planta.avisos]
        pav = next(p for p in e.pavimentos if p.nome == pt.nome)
        _vigas(pav, pt, avisos)
        _lajes(pav, pt, avisos)
        _buracos(pav, pt, avisos)
        _lajes_sobre_as_faixas(pav, pt, avisos)
        _pontuais(pav, pt, avisos)
        _niveis_auxiliares(pav, pt, plantas[k - 1] if k > 0 else None, avisos)
        _patamares_pela_metade(pav, pt.nome, avisos)
        _conferir_total(pt, avisos)
    _pilares(e, plantas, avisos)
    _aco(e, plantas, avisos)
    _apoios_das_escadas(e, plantas, avisos)
    _topo_dos_pilares(e, avisos)
    _apoio_de_nascimento(e, plantas, avisos)
    _molas_das_fundacoes(e, plantas, avisos)
    _apoios_em_pilar_fora_do_eixo(e, plantas, avisos)
    _apoios_na_planta(e, plantas, avisos)
    _fundacoes_sob_viga(e, plantas, avisos)
    _blocos(e, plantas, avisos)
    _sapatas(e, plantas, avisos)
    _empuxos(e, plantas, avisos)
    return e, avisos


def _empuxos(e, plantas, avisos: list[str]) -> None:
    """PB.7 (D-1175): as cargas de empuxo do LDF (a API do TQS não as devolve) conferidas com as vigas-cortina; EMP.1
    (D-2274): a solta vira `CargaEmpuxo` (como o TQS). O caso: a ordem do caso de grelha do LDF entre os de empuxo
    (o 1º EMPU é o caso 1 do Estructo)."""
    from estructo.tqs import volta
    casos = sorted({em.caso for pt in plantas for em in pt.planta.empuxos})
    lista = [{"planta": pt.nome, "inicio": [x * 100.0 for x in em.pontos[0]], "fim": [x * 100.0 for x in em.pontos[1]],
              "topo": em.topo, "base": em.base, "valores": [em.valor_base, em.valor_topo],
              "caso": 1 + casos.index(em.caso)}
             for pt in plantas for em in pt.planta.empuxos]
    volta._empuxos(e, lista, avisos, criar=True)


# T.1c: dados do bloco do TQS depois da palavra FUNDACAO no LDF (Mod-Padrão, conferidos nos 12 blocos com a listagem
# BLOCO.LST e o desenho FUNDAC\0001B0NN.DWG): 5 números de controle, dimensões L e B do retângulo envolvente (cm),
# altura H, número de estacas, forma (0 retangular, 1 triangular/poligonal), diâmetro da estaca «fi» (cm), embutimento
# «Altb» (cm), espaçamento entre eixos em x e em y (cm), distância do eixo da estaca à face «DisF» (cm), comprimento da
# estaca (cm) e ângulo do arranjo (graus). T.10 (VI.10, 06/12/2026): o diâmetro é o 11º número (índice 10), não o 15º
# (que é a DisF); conferido na BLOCO.LST de EST-TESTE-BLOCOS, EST-TESTE-BLOCOS-3 e das obras do aceite (fi = 40,
# DisF = 35). Rodada PB.4b (06/12/2026, EST-PB4B, D-1171): o 12º número (índice 11) é o embutimento da estaca no bloco
# (cm) e o 16º (índice 15) é o COMPRIMENTO da estaca em cm, não a carga; no formato 1 (triangular) o TQS refaz o SX
# (80,72 com 90 enviados) e guarda o espaçamento enviado no SY (no Mod-Padrão, B4 de formato 1 com SY 0, no SX).
_F_ALTURA, _F_N, _F_FORMA, _F_D, _F_EMB, _F_SX, _F_SY, _F_DISF, _F_COMP, _F_ANG = 7, 8, 9, 10, 11, 12, 13, 14, 15, 16
TOL_DISF = 0.01       # m: as estacas do formato 1 «fecham» com a DisF do LDF (PB.8b)
# T.1d: sapata do TQS (1º número 0; o bloco é 1), conferida com a DIMSAP.LST do edifício OBRA-5: tipo, ?, Xpil,
# Ypil, em contato com o solo, Xsap, Ysap, colar em x e em y (pilar + 2·colar), ExcX, ExcY, altura, H0x, H0y, ângulo,
# área de fôrmas, volume
_F_TIPO_SAPATA = 0
_S_PX, _S_PY, _S_B, _S_L, _S_CX, _S_CY, _S_EX, _S_EY, _S_H, _S_H0X, _S_H0Y = 2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13


def _numeros_fundacao(extras: str) -> list[float] | None:
    m = re.search(r"(?<!\S)FUNDACAO\s+(.*)$", extras)
    if not m:
        return None
    nums = []
    for t in m.group(1).split():
        try:
            nums.append(float(t))
        except ValueError:
            break
    return nums


# PB.8c (LDF da ida × original nas OBRA-1/2/3): os números 1 a 3 depois de FUNDACAO são o pilar fictício do
# `FoundationData` (ficticiousColumn, ficticiousColumnXDim, ficticiousColumnYDim, cm), nos eixos do pilar (B × H da
# seção, sem girar: S1 da OBRA-3 «0 0 19.0 30.0» com o P1 R 19/30 a 270°). O TQS guarda o valor mesmo sem fictício e
# não o refaz quando o pilar muda (B8 da OBRA-1: 14 × 39 com o pilar 14/30): volta como estava
_F_FICT, _F_FICT_X, _F_FICT_Y = 1, 2, 3


def _dados_tqs(nums: list[float]) -> dict:
    if len(nums) <= _F_FICT_Y:
        return {}
    return {"ficticio": [int(nums[_F_FICT]), nums[_F_FICT_X], nums[_F_FICT_Y]]}


def _ident_tqs(p) -> dict:
    """PB.8d (D-1255): o número do «pilar» da fundação no TQS (P8020, P8116 da OBRA-2: não segue 8000 + pilar) e a
    ordem dos pilares que nascem nela na GEOMETRIA («FUNDACAO RP25 RP26 RP21 RP20»; o nó da fundação é o do 1º),
    devolvidos na ida."""
    saida = {}
    m = re.fullmatch(r"P(\d+)", p.nome or "")
    if m:
        saida["numero"] = int(m.group(1))
    rp = [f"P{x}" for x in re.findall(r"(?:^|\s)RP(\S+)", p.extras or "")]
    if len(rp) > 1:
        saida["rp"] = rp
    return saida


def _area_centroide(poli):
    return pg.centroide(poli) if abs(pg.area_assinada(poli)) > 1e-12 else _centro(poli)


def _dentro(poli, x, y) -> float:
    """Distância com sinal de (x, y) ao contorno (positiva dentro)."""
    menor = math.inf
    for (x0, y0), (x1, y1) in zip(poli, poli[1:] + poli[:1]):
        dx, dy = x1 - x0, y1 - y0
        t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy or 1.0)))
        menor = min(menor, math.hypot(x - x0 - t * dx, y - y0 - t * dy))
    return menor if pg.ponto_no_poligono((x, y), poli) != pg.FORA else -menor


def _blocos(e: Edificio, plantas: list[PlantaTQS], avisos: list[str]) -> None:
    """T.1c: os blocos de fundação do TQS (elementos `FUNDACAO` do LDF) viram `BlocoEstacas` da planta, com o contorno
    do LDF, a altura, o desnível do topo (DFS) e as estacas do arranjo do catálogo com o número, o diâmetro e o
    espaçamento do TQS, giradas para ficarem dentro do contorno (o arranjo e o giro de maior folga até a borda)."""
    from estructo.fundacoes.blocos import arranjos as ar
    from estructo.fundacoes.blocos.contrato import Estaca
    por_nome = {p.nome: p for p in e.pilares}
    for pt in plantas:
        pav = next(p for p in e.pavimentos if p.nome == pt.nome)
        for p in pt.planta.pilares:
            if not p.fundacao:
                continue
            nome = p.titulo or p.nome
            nums = _numeros_fundacao(p.extras)
            if nums and nums[0] == _F_TIPO_SAPATA:
                continue                                 # sapata do TQS (`_sapatas`)
            if not nums and _apoio_elastico(p.extras) is not None:
                continue                                 # IP.1: apoio elástico na planta (`_apoios_na_planta`)
            if not nums or len(nums) <= _F_DISF:
                avisos.append(f"{pt.nome}: fundação {nome} sem os dados do bloco no LDF; não importada")
                continue
            n, d = int(nums[_F_N]), nums[_F_D] * CM_LDF
            sx = nums[_F_SX] * CM_LDF or 3.0 * d
            lados = [sx]
            if int(nums[_F_FORMA]) == 1 and len(nums) > _F_SY and nums[_F_SY] > 0:
                # D-1171 e PB.8b: no formato 1 o espaçamento entre eixos ora está no SX, ora no SY. EST-PB4B: SX 80,72,
                # SY 90, estacas a 90 (o contorno do TQS fecha com 90 e DisF 30); OBRA-1 B11/B18: SX 100,17, SY 86,60,
                # estacas a 100,17 (fecha com DisF 35). Vale o SY; o SX só quando o SY não deixa as estacas a DisF
                # do contorno do TQS (1 cm) e o SX deixa
                lados = [nums[_F_SY] * CM_LDF, sx]
            disf = nums[_F_DISF] * CM_LDF
            # D-2365 (obra-padrão, B4: 6 estacas no formato 0, SX 90, SY 170, DisF 30 no 240 × 230): no formato 0 o SY é o
            # espaçamento na outra direção das filas; o arranjo em filas com o y × SY/SX entra como candidato (vale o
            # que fecha com a DisF; no empate, ele), antes ficava com SX nas duas
            ky = (nums[_F_SY] / nums[_F_SX] if int(nums[_F_FORMA]) == 0 and len(nums) > _F_SY and nums[_F_SY] > 0
                  and nums[_F_SX] > 0 and abs(nums[_F_SY] - nums[_F_SX]) > 1e-6 else 1.0)
            emb = nums[_F_EMB] * CM_LDF if len(nums) > _F_EMB else 0.05
            comp = nums[_F_COMP] * CM_LDF if len(nums) > _F_COMP and nums[_F_COMP] > 0 else None
            if n < 1 or d <= 0 or n not in ar.CATALOGO:
                avisos.append(f"{pt.nome}: bloco {nome} com {n} estacas de ø{d * 100:g} fora do catálogo; não importado")
                continue
            cont = pt.planta.contorno_pilar(p)
            ox, oy = _area_centroide(cont)
            local = [(x - ox, y - oy) for x, y in cont]

            # PB.8c: o ângulo do elemento no LDF («ANG» da seção do bloco; o bloco poligonal, G, não tem ANG: vale o
            # ângulo do arranjo, 17º número, 270 no B18 da OBRA-1). PB.8d (D-1255): ele fica em `dados_tqs` e a ida o
            # devolve ao TQS quando o arranjo é simétrico; no Estructo o bloco fica no ângulo da busca (0° no
            # simétrico), para a planta do detalhe não girar (o bloco de 1 estaca a 270° girava 90° na prancha)
            angulo_tqs = p.angulo if p.forma != "G" or len(nums) <= _F_ANG else nums[_F_ANG]
            candidatos = [math.radians(15.0 * k) for k in range(24)]
            lado_a, lado_b = max(zip(local, local[1:] + local[:1]), key=lambda ab: math.dist(*ab))
            alinhado = math.atan2(lado_b[1] - lado_a[1], lado_b[0] - lado_a[0]) % (math.pi / 2)
            ang = math.radians(float(angulo_tqs)) % (2 * math.pi)
            if abs((ang - alinhado + math.pi / 4) % (math.pi / 2) - math.pi / 4) < 1e-6:
                alinhado = ang            # o ANG do TQS, quando alinha: o x local é o do bloco no TQS (Xpil em x)
            if min(abs(alinhado - c) for c in candidatos + [2 * math.pi]) > 1e-6:
                # VI.10d9e (D-1781, OBRA-4 BE2 a 118,4° e BE4 a 95,8°, uma estaca): o contorno fora dos múltiplos de 15°
                # ficava girado no sistema local (no empate de folga vence o 1º giro, 0°) e o detalhe recusava o bloco
                # (D-249). O giro que alinha o contorno com o x local (o ANG do TQS, se alinha; senão o do maior lado)
                # vem primeiro e vence o empate
                candidatos.insert(0, alinhado)

            def posicao(lado):
                """O arranjo, o espaçamento (fator do catálogo) e o giro de maior folga; com a DisF do LDF, o de
                maior folga entre os que fecham com ela (D-1604)."""
                melhor = fecha = None
                for arr in ar.CATALOGO[n]:
                    fatores = [lado / d]
                    if arr.tipo == ar.QUINCONCIO:
                        # D-1604 (OBRA-7 B1, 10/12/2026): no quadrado com estaca central o TQS dá o espaçamento entre
                        # as estacas de canto (SX 212, SY 106 = metade, DisF 49 no 310 × 310: cantos a ±106); o
                        # catálogo usa o do centro ao canto (cantos a ±lado/√2). Vale o que fecha com a DisF
                        fatores.append(lado / (math.sqrt(2.0) * d))
                    variantes = [(fator, arr.coordenadas(d, fator)) for fator in fatores]
                    if arr.tipo == ar.FILAS and ky != 1.0:     # 1º: no empate de folga vence o que usa o SY
                        variantes.insert(0, (fatores[0], [(x, y * ky) for x, y in arr.coordenadas(d, fatores[0])]))
                    for fator, pts in variantes:
                        for a in candidatos:
                            c, s = math.cos(a), math.sin(a)
                            rod = [(c * x - s * y, s * x + c * y) for x, y in pts]
                            folga = min(_dentro(local, x, y) for x, y in rod)
                            atual = (folga, arr, pts, a, fator)
                            if melhor is None or folga > melhor[0] + 1e-6:
                                melhor = atual
                            if disf > 0 and abs(folga - disf) <= TOL_DISF and (
                                    fecha is None or folga > fecha[0] + 1e-6):
                                fecha = atual
                return fecha or melhor
            sx, melhor = lados[0], posicao(lados[0])
            if len(lados) > 1 and disf > 0 and abs(melhor[0] - disf) > TOL_DISF:
                outro = posicao(lados[1])
                if abs(outro[0] - disf) <= TOL_DISF:     # o SY não fecha com a DisF e o SX fecha: vale o SX
                    sx, melhor = lados[1], outro
            folga, arr, pts, a, fator = melhor
            # sistema local do bloco no do arranjo (as 2 estacas ao longo do x local, como o lançamento do Estructo):
            # o contorno do TQS girado de −a; as estacas nas coordenadas do catálogo
            c, s = math.cos(a), math.sin(a)
            local = [(round(c * x + s * y, 9) + 0.0, round(-s * x + c * y, 9) + 0.0) for x, y in local]
            if folga < d / 2 - 1e-3:
                avisos.append(f"{pt.nome}: bloco {nome}: as estacas do arranjo não cabem no contorno do TQS; confira")
            pilares = [por_nome[q.nome].id for q in pt.planta.pilares
                       if q.apoio == p.nome and q.nome in por_nome]
            sob_viga = por_nome.get(p.nome)
            if not pilares and sob_viga is not None and getattr(sob_viga, "apoio_na_planta", False):
                # VI.10d9e (D-1780, OBRA-4 BE2–BE4): a viga apoiada direto no bloco (`_fundacoes_sob_viga`, D-1674)
                # descarrega no nó do apoio na planta; a reação dele é a ação no bloco, como o pilar que nasce nele
                pilares = [sob_viga.id]
            # VI.10b3h3 (D-1858): «ELA TZ k» no bloco de dois ou mais pilares = um nó só do bloco com a mola, como o
            # pórtico do TQS (`_molas_das_fundacoes`)
            ela_tz = {g: float(v) for g, v in _ELA.findall(p.extras or "")}.get("TZ")
            mola_bloco = (ela_tz * KN_POR_TF if ela_tz and ela_tz > 0 and len(pilares) > 1
                          and not _APO.search(p.extras or "") else None)
            dados_tqs = {**_dados_tqs(nums), "ang": float(angulo_tqs), **_ident_tqs(p)}
            if int(nums[_F_FORMA]) == 1 and len(nums) > _F_SY:
                # PB.8c (OBRA-1 B11/B18: SX 100,17, SY 86,60): o SY do formato 1 volta ao TQS como estava, enquanto o
                # espaçamento for o lido (`lado`, cm)
                dados_tqs.update(sy=nums[_F_SY], lado=round(sx * 100.0, 4))
            pav.blocos.append(el.BlocoEstacas(
                nome=nome, origem=(ox, oy), angulo=a, contorno=local, altura=nums[_F_ALTURA] * CM_LDF,
                desnivel_topo=p.dfs or 0.0, embutimento=round(emb, 4),
                estacas=[Estaca(f"E{i}", x, y, d, comprimento=comp) for i, (x, y) in enumerate(pts, 1)],
                pilares=pilares,
                arranjo=arr.nome, espacamento_d=round(fator, 4), folga_borda=round(folga - d / 2, 4),
                dados_tqs=dados_tqs, mola_vertical=mola_bloco))


def _sapatas(e: Edificio, plantas: list[PlantaTQS], avisos: list[str]) -> None:
    """T.1d: as sapatas do TQS (elementos `FUNDACAO` do LDF com o 1º número 0) viram `Sapata` da planta. Sistema local
    da sapata = o do colar no LDF (o ângulo do elemento; Xsap ao longo do x local, conferido na FOR0002.DXF da OBRA-5: S12, 120 × 170 a 270°, desenhada com 170 em x e 120 em y na planta); origem no centro do colar
    menos a excentricidade (ExcX, ExcY) no sistema local: a do pilar em relação à sapata (D-790, T.10j). Altura = a do TQS; altura na borda = a menor
    de H0x e H0y (D-790); folga da plataforma = a largura do colar; DFS = desnível do topo. Isolada com um pilar,
    associada com mais."""
    por_nome = {p.nome: p for p in e.pilares}
    for pt in plantas:
        pav = next(p for p in e.pavimentos if p.nome == pt.nome)
        for p in pt.planta.pilares:
            nums = _numeros_fundacao(p.extras) if p.fundacao else None
            if not nums or nums[0] != _F_TIPO_SAPATA:
                continue
            nome = p.titulo or p.nome
            if len(nums) <= _S_H0Y or min(nums[_S_B], nums[_S_L], nums[_S_H]) <= 0:
                avisos.append(f"{pt.nome}: sapata {nome} sem as dimensões no LDF; não importada")
                continue
            B, L, h = (nums[k] * CM_LDF for k in (_S_B, _S_L, _S_H))
            h0x, h0y = nums[_S_H0X] * CM_LDF, nums[_S_H0Y] * CM_LDF
            h0 = min(h0x, h0y) if min(h0x, h0y) > 0 else h
            if abs(h0x - h0y) > 1e-6:
                avisos.append(f"{pt.nome}: sapata {nome} com H0x {h0x * 100:g} e H0y {h0y * 100:g} cm no TQS; "
                              f"importada com h0 = {h0 * 100:g} (D-790)")
            h0 = min(h0, h)
            cont = pt.planta.contorno_pilar(p)
            cx, cy = _area_centroide(cont)
            a = math.radians(p.angulo)
            c, s = math.cos(a), math.sin(a)
            ex, ey = nums[_S_EX] * CM_LDF, nums[_S_EY] * CM_LDF
            # T.10j (aceite do G11T, OBRA-3 S17 e S26, a 180° com ExcX 33 e a sapata do lado +x global do colar na
            # FOR0002): a excentricidade do TQS é a do pilar (colar) em relação ao centro da sapata, no sistema local;
            # o centro da sapata fica no colar menos ela (D-790, sinal conferido)
            if ex or ey:
                avisos.append(f"{pt.nome}: sapata {nome} com excentricidade ({ex * 100:g}; {ey * 100:g}) cm do TQS "
                              "(pilar em relação ao centro da sapata, no sistema local, D-790)")
            folga = max(0.0, (nums[_S_CX] - nums[_S_PX]) / 2 * CM_LDF) if nums[_S_PX] > 0 else 0.05
            # T.4b (29/11/2026): a fôrma do TQS desenha o colar (o contorno do elemento FUNDACAO) como topo da sapata;
            # o «PX» do LDF pode ser de uma seção antiga do pilar (S7 da OBRA-5: PX 12, pilar 19/30, colar
            # 29/40 → topo 36/47 no Estructo). A folga sai então da seção real dos pilares dentro do colar
            nascem = [q for q in pt.planta.pilares if q.apoio == p.nome]
            folga_real = _folga_do_colar(cont, [pt.planta.contorno_pilar(q) for q in nascem], a)
            if folga_real is not None:
                g, uniforme = folga_real
                if not uniforme:
                    avisos.append(f"{pt.nome}: sapata {nome} com o colar do TQS a distâncias diferentes das faces do "
                                  f"pilar; importada com a menor, {g * 100:.1f} cm (D-799)")
                folga = g
            pilares = [por_nome[q.nome].id for q in nascem if q.nome in por_nome]
            pav.sapatas.append(el.Sapata(
                nome=nome, tipo=el.TIPOS_SAPATA[0] if len(pilares) <= 1 else el.TIPOS_SAPATA[1],
                origem=(cx - (c * ex - s * ey), cy - (s * ex + c * ey)), angulo=a,
                contorno=[(-B / 2, -L / 2), (B / 2, -L / 2), (B / 2, L / 2), (-B / 2, L / 2)],
                altura=h, altura_borda=h0, desnivel_topo=p.dfs or 0.0, folga=round(folga, 4), pilares=pilares,
                dados_tqs={**_dados_tqs(nums), **_ident_tqs(p)}))


def _folga_do_colar(colar, pilares, angulo: float) -> tuple[float, bool] | None:
    """T.4b: a distância do colar do TQS às faces dos pilares que nascem nele, no sistema local da sapata: (a menor das
    quatro, se as quatro são iguais até 1 mm). None sem pilar ou com pilar fora do colar."""
    pts = [q for c in pilares for q in c]
    if not pts or not colar:
        return None
    c, s = math.cos(angulo), math.sin(angulo)

    def local(q):
        return (c * q[0] + s * q[1], -s * q[0] + c * q[1])

    def caixa(qs):
        xs, ys = zip(*(local(q) for q in qs))
        return min(xs), max(xs), min(ys), max(ys)
    a0, a1, b0, b1 = caixa(colar)
    p0, p1, q0, q1 = caixa(pts)
    folgas = (p0 - a0, a1 - p1, q0 - b0, b1 - q1)
    if min(folgas) < -1e-6:
        return None
    return round(max(0.0, min(folgas)), 4), max(folgas) - min(folgas) <= 1e-3


def _transicao_ao_lado_do_pilar(e: Edificio, pt: PlantaTQS, p, pilar: Pilar, avisos: list[str]) -> None:
    """D-3130 (OBRA-13, FOR0001.POR do TQS V22): o pilar «NAS» com o centro ao lado do pilar que morre embaixo dele. O pórtico
    liga a base dele à viga (D-3150), e as vigas que o listam com «RP» (V110; V5 e V13) são
    enrijecidas inteiras como transição. A geometria do modelo não as acha, porque o pilar nasce em pilar: marca «Sempre».
    HIPÓTESE no V26 e nas repetições da planta-tipo: também inteira, em todas as ocorrências."""
    if p.apoio or pilar.trabalho != TRABALHO_PILAR[0]:
        return
    recebem = {v.nome for v in pt.planta.vigas if any(a.tipo == "RP" and a.ref == p.nome for a in v.nos)}
    pav = next((q for q in e.pavimentos if q.nome == pt.nome), None)
    for v in (pav.vigas if pav is not None else ()):
        if v.nome in recebem:
            v.transicao = TRANSICAO_VIGA[1]
            avisos.append(f"{v.nome} ({pt.nome}): recebe o {p.nome}, que nasce sobre outro pilar; importada como viga de "
                          "transição inteira (D-3130)")


def _apoio_de_nascimento(e: Edificio, plantas: list[PlantaTQS], avisos: list[str]) -> None:
    """T.1b (D-523): o pilar que nasce acima da planta mais baixa se apoia no que estiver embaixo dele, como o TQS acha
    sozinho: outro pilar (`AP<pilar>` ou seção da planta de baixo), uma viga (de transição) ou uma laje da planta em que
    nasce, nessa ordem, pela consistência C-05 (`apoio_do_pilar`). Nasce em fundação do TQS (`AP` num elemento
    `FUNDACAO`): «Vinculado no solo» (D-276). Sem nada embaixo: «Vinculado no solo», com aviso."""
    from estructo.modelo.consistencia_planta import apoio_do_pilar
    solo, viga, laje, abaixo = el.APOIOS_PILAR
    for pil in e.pilares:
        i0, pt0, p0 = next((i, pt, p) for i, pt in enumerate(plantas) for p in pt.planta.pilares if p.nome == pil.nome)
        if i0 == 0:
            # D-1963 (OBRA-4, ESPACIAL/FOR0001.POR do TQS V26): na planta mais baixa vale também o DFS da D-1860. Os
            # núcleos P8 e P9 «NAS AP8008» no bloco 0014 rebaixado («DFS 130» no 00-TOPO-FUND) têm a barra do pilar de
            # −0,60 a −1,90 (barras 102 e 104); com a base em −0,60 a torre ficava rígida demais em Y no pé
            ref0 = next((p for p in pt0.planta.pilares if p.nome == p0.apoio), None) if p0.apoio else None
            if (ref0 is not None and ref0.fundacao and (p0.dfs or 0.0) > 1e-9
                    and not getattr(pil, "estaca_broca", False)):
                pil.rebaixo_base = float(p0.dfs)
            # BOT.3 (D-1426, OBRA-7 01-TOPO-FUND1: P507, P508 e P510 «NAS LAJE» na planta mais baixa): no TQS o pilar
            # nasce na laje da própria planta (no .GRE, nó com as 6 molas de 0,01, sem apoio); antes ficava «Vinculado no
            # solo» e virava apoio da laje na grelha, sem fórmula de mola (G11 sem lance abaixo)
            if "LAJE" in p0.extras.split():
                pil.nasce_em = laje
                if not apoio_do_pilar(e, pil):
                    pil.nasce_em = solo
                    avisos.append(f"{pil.nome}: «NAS LAJE» em {pt0.nome} sem laje embaixo; importado como vinculado no "
                                  "solo")
            elif not p0.apoio and any(a.tipo == "RP" and a.ref == p0.nome for v in pt0.planta.vigas for a in v.nos):
                # VI.10b3g (D-1852, OBRA-8 00-TOPO-FUND: P955–P959 da torre da escada, «NAS» sem AP, e o baldrame lista
                # «35RP957»): no TQS o pilar nasce na viga da própria planta mais baixa (no .POR a base do pilar é nó
                # solto, ligado ao baldrame por trecho rígido, sem restrição); antes ficava «Vinculado no solo», o
                # baldrame não recalcava e o VTN não pendurava a torre
                pil.nasce_em = viga
                if not apoio_do_pilar(e, pil):
                    pil.nasce_em = solo
                    avisos.append(f"{pil.nome}: nasce na viga em {pt0.nome} (RP no eixo), mas nenhuma viga passa sob o "
                                  "centro; importado como vinculado no solo")
            elif not p0.apoio and (p0.dfs or 0.0) > 1e-9 and not getattr(pil, "estaca_broca", False):
                # D-2946 (OBRA-10 limpa, ESPACIAL/FOR0001.POR): «NAS» sem elemento de fundação também desce o DFS. P21,
                # P22, P24 e P25 «DFS 70» têm o apoio na cota −0,70 (P21: nó 18), com a planta mais baixa em 0,00
                pil.rebaixo_base = float(p0.dfs)
            continue
        ref = next((p for p in pt0.planta.pilares if p.nome == p0.apoio), None) if p0.apoio else None
        if ref is not None and ref.fundacao:
            # nasce no bloco ou sapata do TQS: «Vinculado no solo» (D-276); numa planta intermediária vale pela altura
            # da fundação (HFUN), decisão do Eng. Rodrigo de 23/11/2026 (D-523)
            if pil.altura_fundacao is None:
                avisos.append(f"{pil.nome}: nasce na fundação {ref.titulo or ref.nome} do TQS em {pt0.nome} sem HFUN; "
                              "preencha a altura da fundação")
            # D-1860 (OBRA-4, ESPACIAL/FOR0001.POR do TQS V26, os 16 pilares que nascem nos blocos da LAZER): no pórtico
            # o TQS desce a base do pilar pelo «DFS» dele na planta em que nasce (DFS 50/90/150 → apoio 0,50/0,90/1,50
            # abaixo da planta, P913 «NAS AP8913 … DFS 150»: barra 1060 de 3,01 a 1,51), não pela HFUN. Esse lance de
            # baixo deixa o pilar girar no nó da planta; sem ele (base presa na própria planta) a viga de equilíbrio
            # V803 não devolvia momento ao pilar e o apoio do BE4 ficava com 43 tf·m contra 36 do TQS. Fica no
            # `rebaixo_base`, que o pórtico usa como o ajuste da base (a HFUN, com o critério da D-1552, vale sobre ele)
            if (p0.dfs or 0.0) > 1e-9 and not getattr(pil, "estaca_broca", False):
                pil.rebaixo_base = float(p0.dfs)
            continue
        if ref is not None:
            # D-1420: «NAS AP<pilar>» no TQS = nasce sobre esse pilar, mesmo com o centro fora da seção dele (OBRA-7,
            # P702 sobre o P20); antes caía na viga que passa ali e o pórtico ficava sem caminho até o apoio
            pil.nasce_em = abaixo
            if apoio_do_pilar(e, pil):
                continue
        for candidato in (abaixo, viga, laje):
            pil.nasce_em = candidato
            if apoio_do_pilar(e, pil):
                if candidato == abaixo:
                    _transicao_ao_lado_do_pilar(e, pt0, p0, pil, avisos)
                break
        else:
            pil.nasce_em = solo
            avisos.append(f"{pil.nome}: nasce em {pt0.nome} sem apoio embaixo (pilar, viga ou laje); importado como "
                          "vinculado no solo")


# VI.10b3g (D-1854, OBRA-8 00-TOPO-FUND, FOR0001.POR do TQS): o bloco com «ELA TZ k» nas dimensões («P8003 R 390/240 …
# EMCONTSOL ELA TZ 331626.000 FUNDACAO …», tf/m) é, no pórtico do TQS, um nó com a mola vertical k e os giros travados
# (RESTRICOES «3EEERRE … 331600.0»), no centro do pilar quando o bloco tem um pilar só; os outros graus ficam com os
# critérios. Antes o Estructo travava o Z e o baldrame que apoia no bloco (V23, D-1853) não recalcava com ele.
# VI.10b3h3 (D-1858): o bloco com dois ou mais pilares é, no FOR0001.POR, um nó só no centro do bloco (nó 5 do 0013 com
# o P5 e o P6, «EEERRR … 331600.0»), de onde saem as barras dos pilares com o offset rígido até o eixo de cada um
# (barras 99 e 100); a mola TZ vai ao bloco (`BlocoEstacas.mola_vertical`, `_blocos`) e daí ao apoio único (D-1964)
_GRAUS_ELA = {"TZ": "mola_base_vertical", "TX": "mola_base_horizontal", "TY": "mola_base_horizontal",
              "RX": "mola_base_rotacao", "RY": "mola_base_rotacao", "RZ": "mola_base_torcao"}


def _molas_das_fundacoes(e: Edificio, plantas: list[PlantaTQS], avisos: list[str]) -> None:
    """D-1854: a mola elástica do bloco ou sapata do TQS («ELA g k», sem «APO») vai à base do pilar que nasce nele,
    quando é o único. Com dois ou mais pilares o TQS faz um nó só do bloco ligado aos pilares por trechos rígidos: no
    bloco, a mola TZ vai ao `BlocoEstacas.mola_vertical` (D-1858, em `_blocos`) e ao apoio único do bloco no pórtico
    (D-1964); os outros graus
    e a sapata de vários pilares ficam com os critérios e o aviso (hipótese D-1854)."""
    por_nome = {p.nome: p for p in e.pilares}
    for pt in plantas:
        fundacoes = {p.nome: p for p in pt.planta.pilares if p.fundacao}
        filhos: dict[str, list[str]] = {}
        for p in pt.planta.pilares:
            if not p.fundacao and p.apoio in fundacoes and p.nome in por_nome:
                filhos.setdefault(p.apoio, []).append(p.nome)
        for nome_f, nomes in filhos.items():
            f = fundacoes[nome_f]
            if _APO.search(f.extras or ""):
                continue                                  # IP.1 (D-1370): apoio elástico próprio
            ela = {g: float(v) * KN_POR_TF for g, v in _ELA.findall(f.extras or "")}
            if not ela:
                continue
            if len(nomes) > 1:
                nums = _numeros_fundacao(f.extras)
                bloco = bool(nums) and nums[0] != _F_TIPO_SAPATA
                if bloco and "TZ" in ela:
                    outros = {g: k for g, k in ela.items() if g != "TZ"}
                    avisos.append(f"{pt.nome}: fundação {f.titulo or nome_f} com mola vertical do TQS (TZ {ela['TZ']:g} "
                                  f"kN/m) e {len(nomes)} pilares ({', '.join(nomes)}): a mola vai ao apoio único do bloco "
                                  "no pórtico (como o TQS, D-1858 e D-1964)"
                                  + (f"; {', '.join(outros)} ficam com os critérios (D-1854)" if outros else ""))
                    continue
                avisos.append(f"{pt.nome}: fundação {f.titulo or nome_f} com mola elástica e {len(nomes)} pilares "
                              f"({', '.join(nomes)}); as bases ficam com os critérios (nó rígido do bloco do TQS não "
                              "montado, D-1854)")
                continue
            pil = por_nome[nomes[0]]
            for g, k in ela.items():
                campo = _GRAUS_ELA[g]
                atual = getattr(pil, campo)
                setattr(pil, campo, k if atual is None else min(atual, k))
            avisos.append(f"{pt.nome}: {pil.nome}: base com a mola da fundação {f.titulo or nome_f} do TQS ("
                          + ", ".join(f"{g} {k:g}" for g, k in ela.items()) + " kN/m ou kN·m/rad; D-1854)")



def _apoios_em_pilar_fora_do_eixo(e: Edificio, plantas: list[PlantaTQS], avisos: list[str]) -> None:
    """D-1857 (VI.10b3h, OBRA-8 02-01_PAV-LAZER, «V110 EIXO 22AV151 206P948 204RV159»): o TQS apoia a viga no pilar
    declarado no eixo («P<n>») mesmo com o eixo fora da seção dele (V110 14/40 em y 61,67; P948 19/50 de 61,77 a 62,27:
    3 cm entre as faces). No FOR0001.POR a barra 603 da V110 chega ao nó 450 do P948. Aqui a ponta ficava solta e a V159,
    apoiada nela, descia 10 mm (TQS 1,6). O pilar declarado no LDF cujo nó fica fora da seção vai aos `apoios` do pedaço
    da viga que passa pelo nó; o pórtico liga por trecho rígido quando a geometria não liga (`estacoes_nos_pilares`).
    D-3852 (OBRA-3 remontada): o de compatibilização ou de tração que morre na planta também vai, mesmo com o eixo dentro da seção: só
    com a declaração a planta se apoia nele (`elementos.so_compatibiliza`)."""
    por_nome = {p.nome: p for p in e.pilares}
    for pt in plantas:
        pav = next((x for x in e.pavimentos if x.nome == pt.nome), None)
        if pav is None:
            continue
        ldf_pil = {p.nome: p for p in pt.planta.pilares}
        for v in pt.planta.vigas:
            for a in v.nos:
                pil, p_ldf, q = por_nome.get(a.ref), ldf_pil.get(a.ref), pt.planta.nos.get(a.no)
                if (a.tipo != "P" or pil is None or p_ldf is None or q is None or pil.apoio_na_planta
                        or pil.inclinado):          # inclinado: a seção na planta não é a do LDF da base
                    continue
                morre = pil.morre_pavimento_id == pav.id and (pil.trabalho == TRABALHO_PILAR[2] or el.pendura_a_viga(pil))
                if pg.ponto_no_poligono(q, pt.planta.contorno_pilar(p_ldf)) != pg.FORA and not morre:
                    continue                              # o eixo passa pela seção: a geometria já liga
                if not el.pilar_alcanca(e, pil, pav):
                    continue
                for nova in pav.vigas:
                    if (nova.nome == v.nome and pil.id not in nova.apoios
                            and any(pg.distancia_ponto_segmento(q, p0, p1) <= 5e-3
                                    for p0, p1 in zip(nova.pontos, nova.pontos[1:]))):
                        nova.apoios.append(pil.id)
                        if morre:
                            avisos.append(f"{pt.nome} {v.nome}: apoio no {pil.nome}, pilar «{pil.trabalho}» que morre na "
                                          "planta, declarado no LDF, como o TQS (D-3852)")
                            break
                        avisos.append(f"{pt.nome} {v.nome}: apoio no {pil.nome} declarado no LDF com o eixo fora da "
                                      "seção; ligados por trecho rígido no pórtico, como o TQS (D-1857)")
                        break

# IP.1 (D-1370, LDF das obras da comparação de emissão, 07/12/2026): o «pilar» de fundação sem os dados do bloco, com
# o apoio elástico na linha de dimensões: «APO 'EC' CML rx ry tz ELA RX v ELA RY v ELA RZ v ELA TX v ELA TY v ELA TZ v»
# (tf/m e tf·m/rad). Conferido no TQS das duas obras: o CML vai à grelha da planta (GREFOR.LST «Apoios elásticos
# contínuos», colunas Rx, Ry, Tz; no .GRE as molas RX, RY e UZ do nó) e o ELA à base do pórtico (.POR, «EEEEEE» com as 6
# molas na ordem UX UY UZ RX RY RZ), num nó da planta, sem barra de pilar («Pilar 309 de fundação nasce no piso 5»)
_APO = re.compile(r"(?<!\S)APO\s+'([^']*)'")
_CML = re.compile(rf"(?<!\S)CML\s+({NUMERO})\s+({NUMERO})\s+({NUMERO})")
_ELA = re.compile(rf"(?<!\S)ELA\s+(RX|RY|RZ|TX|TY|TZ)\s+({NUMERO})")


def _apoio_elastico(extras: str) -> dict | None:
    """{"tipo": 'EC', "grelha": (rx, ry, tz), "portico": {"RX": .., "TZ": ..}} em kN/m e kN·m/rad, ou None sem «APO»."""
    m = _APO.search(extras or "")
    if not m:
        return None
    cml = _CML.search(extras)
    grelha = tuple(float(x) * KN_POR_TF for x in cml.groups()) if cml else None
    portico = {g: float(v) * KN_POR_TF for g, v in _ELA.findall(extras)}
    return {"tipo": m.group(1), "grelha": grelha, "portico": portico}


def _apoios_na_planta(e: Edificio, plantas: list[PlantaTQS], avisos: list[str]) -> None:
    """IP.1 (D-1370): o «pilar» FUNDACAO do TQS sem bloco nem sapata e com apoio elástico (APO) que só existe numa planta
    (FICTICIO 5 × 5 na cobertura ou no ático) vira `Pilar` com `apoio_na_planta`: nasce e morre na planta, a seção do
    TQS num lance só dela, sem barra; grelha com o vínculo «Elástico contínuo» e as molas do CML (hipótese D-1370:
    rotação em X = a de Y; se diferem, a menor); pórtico com as 6 molas do ELA na base. Sem os dados, não importado."""
    nomes_fora = {p.nome for pt in plantas for p in pt.planta.pilares if not p.fundacao}
    for pt in plantas:
        pav = next(x for x in e.pavimentos if x.nome == pt.nome)
        for p in pt.planta.pilares:
            if not p.fundacao or _numeros_fundacao(p.extras):
                continue
            apo = _apoio_elastico(p.extras)
            if apo is None:
                continue
            nome = p.titulo or p.nome
            if p.nome in nomes_fora:
                avisos.append(f"{pt.nome}: {nome} nasce em apoio elástico do TQS e continua acima; a base fica com os "
                              "critérios do pórtico (apoio elástico só no pilar sem lance, D-1370)")
                continue
            ela, cml = apo["portico"], apo["grelha"]
            if apo["tipo"] != "EC" or cml is None or set(ela) != {"RX", "RY", "RZ", "TX", "TY", "TZ"}:
                avisos.append(f"{pt.nome}: fundação {nome} com apoio «{apo['tipo']}» sem as molas completas (CML e ELA); "
                              "não importada (só o elástico contínuo com as 6 molas, D-1370)")
                continue
            if p.forma not in ("R", "C"):
                avisos.append(f"{pt.nome}: fundação {nome} poligonal; não importada (D-1370)")
                continue
            for a, b, texto in ((cml[0], cml[1], "giros da grelha"), (ela["RX"], ela["RY"], "giros da base"),
                                (ela["TX"], ela["TY"], "translações horizontais da base")):
                if abs(a - b) > 1e-9:
                    avisos.append(f"{pt.nome}: {nome}: molas dos {texto} diferentes em X e Y ({a:g} e {b:g} kN); fica "
                                  "a menor (hipótese conservadora, D-1370)")
            cx, cy = _centro(pt.planta.contorno_pilar(p))
            lance = _secao(p, (cx, cy))
            lance.pavimento_id = pav.id
            pil = Pilar(nome, x=cx, y=cy, angulo=math.radians(p.angulo) if p.forma == "R" else 0.0,
                        forma="Retangular" if p.forma == "R" else "Circular", insercao="Centro",
                        nasce_em=el.APOIOS_PILAR[0], nasce_pavimento_id=pav.id, morre_pavimento_id=pav.id,
                        lances=[lance], vinculo=el.VINCULOS_PILAR[3],
                        mola_translacao=cml[2], mola_rotacao=min(cml[0], cml[1]),
                        mola_base_horizontal=min(ela["TX"], ela["TY"]), mola_base_torcao=ela["RZ"],
                        mola_base_rotacao=min(ela["RX"], ela["RY"]), mola_base_vertical=ela["TZ"],
                        detalhar=False, ficticio="FICTICIO" in p.extras.split(), apoio_na_planta=True,
                        titulo_tqs=p.titulo if p.titulo and p.titulo != p.nome else "")
            e.pilares.append(pil)
            avisos.append(f"{pt.nome}: {nome}: fundação fictícia do TQS com apoio elástico (Z {cml[2]:g} kN/m na grelha, "
                          f"{ela['TZ']:g} kN/m no pórtico); importada como apoio na planta, sem lance, sem detalhe "
                          "(D-1370)")


def _fundacoes_sob_viga(e: Edificio, plantas: list[PlantaTQS], avisos: list[str]) -> None:
    """VI.10d9c (D-1674, OBRA-4 LAZER: vigas de equilíbrio V801–V803 com «221P8902» no eixo, P8902 'BE2' FUNDACAO sem
    pilar nenhum nascendo nela): no TQS a viga apoia direto na fundação. Na grelha o «pilar» da fundação é apoio como os
    outros (GREFOR.LST: «Viga 801 apoio pilar 8902», Leqv/Lapo/Capo 0,70 = a seção 70 × 70 dele); no pórtico, um nó na
    cota da planta com restrição (.POR: «403EERRRE», Z e giros X e Y travados) e nenhuma barra de pilar. Vira `Pilar`
    com `apoio_na_planta` e o vínculo dos critérios (não elástico): a seção do LDF, sem lance, sem detalhe."""
    nomes_fora = {p.nome for pt in plantas for p in pt.planta.pilares if not p.fundacao}
    ja = {p.nome for p in e.pilares}
    for pt in plantas:
        pav = next(x for x in e.pavimentos if x.nome == pt.nome)
        nascem = {p.apoio for p in pt.planta.pilares if p.apoio}
        apoiam = {a.ref for v in pt.planta.vigas for a in v.nos if a.tipo == "P"}
        for p in pt.planta.pilares:
            if (not p.fundacao or not _numeros_fundacao(p.extras) or p.nome in ja or p.nome in nomes_fora or p.nome in nascem or p.nome not in apoiam
                    or re.search(r"(?<!\S)RP\S", p.extras or "") or _apoio_elastico(p.extras) is not None
                    or p.forma not in ("R", "C")):
                continue
            nome = p.titulo or p.nome
            cx, cy = _centro(pt.planta.contorno_pilar(p))
            lance = _secao(p, (cx, cy))
            lance.pavimento_id = pav.id
            pil = Pilar(p.nome, x=cx, y=cy, angulo=math.radians(p.angulo) if p.forma == "R" else 0.0,
                        forma="Retangular" if p.forma == "R" else "Circular", insercao="Centro",
                        nasce_em=el.APOIOS_PILAR[0], nasce_pavimento_id=pav.id, morre_pavimento_id=pav.id,
                        lances=[lance], detalhar=False, ficticio=True, apoio_na_planta=True,
                        titulo_tqs=p.titulo if p.titulo and p.titulo != p.nome else "")
            e.pilares.append(pil)
            ja.add(p.nome)
            avisos.append(f"{pt.nome}: {nome}: viga apoiada direto na fundação, sem pilar; importada como apoio na "
                          "planta com o vínculo dos critérios, sem lance, sem detalhe, como o TQS (D-1674)")


def _desnivel_da_viga_no_ponto(pav, v, q) -> float | None:
    """Desnível do topo (m, positivo para baixo) da viga `v` onde o eixo passa a menos de meia largura do ponto `q`,
    com o nível auxiliar, o DFS do trecho (D-798) e a rampa (DFS do nó do início e do fim); None se não passa."""
    from estructo.geometria import poligonos as pg
    from estructo.modelo import desnivel_do_nivel
    trechos = {int(t["trecho"]): t for t in v.secoes_trecho}
    melhor = None
    total = pg.comprimento(v.pontos)
    s = 0.0
    for k, (a, b) in enumerate(zip(v.pontos, v.pontos[1:])):
        t = trechos.get(k, {})
        largura = float(t.get("b", v.b))
        d = pg.distancia_ponto_segmento(q, a, b)
        comp = math.dist(a, b)
        if d <= largura / 2 + TOL and (melhor is None or d < melhor[0]):
            # posição ao longo do eixo (rampa de dfs a dfs_fim)
            u = 0.0 if comp <= TOL else max(0.0, min(1.0, ((q[0] - a[0]) * (b[0] - a[0]) + (q[1] - a[1]) * (b[1] - a[1]))
                                                     / comp ** 2))
            dfs = float(t.get("dfs", v.dfs))
            fim = getattr(v, "dfs_fim", None)
            if fim is not None and total > TOL and "dfs" not in t:
                dfs = v.dfs + (float(fim) - v.dfs) * (s + u * comp) / total
            melhor = (d, desnivel_do_nivel(pav, v.nivel_auxiliar) + dfs)
        s += comp
    return None if melhor is None else melhor[1]


def topo_pelas_vigas_e_lajes(e: Edificio, p) -> float | None:
    """T.10h: o desnível do topo do pilar `p` (m, positivo para baixo) pelo topo mais alto das vigas que chegam nele e
    da laje que o cobre, na planta em que ele morre; None sem viga nem laje lá. A ida ao TQS usa a mesma conta para
    saber se o `desnivel_topo` do pilar é só isso ou se tem um rebaixo próprio («DFT», PB.8b)."""
    from estructo.geometria import poligonos as pg
    from estructo.geometria.solidos import contorno_do_pilar
    from estructo.modelo import desnivel_do_nivel
    pav = next((x for x in e.pavimentos if x.id == p.morre_pavimento_id), None)
    if pav is None or not p.lances:
        return None
    contorno = contorno_do_pilar(p, p.lances[-1])
    centro = pg.centroide(contorno)
    desniveis = []
    for v in pav.vigas:
        ds = [_desnivel_da_viga_no_ponto(pav, v, q) for q in [centro, *contorno]]
        ds = [d for d in ds if d is not None]
        if ds:
            desniveis.append(min(ds))
    for lj in pav.lajes:
        if len(lj.contorno) >= 3 and pg.ponto_no_poligono(centro, lj.contorno) != "fora":
            desniveis.append(desnivel_do_nivel(pav, lj.nivel_auxiliar) + float(lj.rebaixo))
    return round(min(desniveis), 4) if desniveis else None


def _topo_dos_pilares(e: Edificio, avisos: list[str]) -> None:
    """T.10h (Eng. Rodrigo, 05/12/2026, OBRA-3: «o topo dos pilares deve acompanhar os desníveis positivos e negativos
    de vigas e lajes»): o pilar que morre numa planta termina no topo mais alto das vigas que chegam nele e da laje que
    o cobre, com o nível auxiliar, o DFS da viga e o rebaixo da laje (`Pilar.desnivel_topo`, positivo para baixo). Sem
    viga nem laje no topo, fica no nível da planta."""
    for p in e.pilares:
        if p.__dict__.pop("_dft_tqs", False):           # PB.8b (D-1252): o «DFT» do TQS vale como está
            continue
        pav = next((x for x in e.pavimentos if x.id == p.morre_pavimento_id), None)
        topo = topo_pelas_vigas_e_lajes(e, p)
        if topo is None:
            continue
        if abs(topo - p.desnivel_topo) > TOL:
            p.desnivel_topo = topo
            avisos.append(f"{pav.nome} {p.nome}: topo do pilar no topo da viga ou da laje mais alta que chega nele, "
                          f"{-topo * 100:+.0f} cm do nível da planta (T.10h)")
