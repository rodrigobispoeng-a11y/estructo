"""O ferro como objeto do desenho (P.3d1): o dado que o documento do editor e o detalhe típico guardam. Sem Qt.

Um `Ferro` é o eixo da barra (poligonal em m do objeto, como as primitivas), a bitola, o aço, o uso, o pino, a marca
(N<marca>), a quantidade e, opcional, a faixa de distribuição ([início, fim, espaçamento] ou, com a quantidade dada
pela aplicação, [início, fim, espaçamento, n], D-153; `distribuicao.Faixa`):
com faixa, a quantidade sai dela. `tipo` diz de que gerador o ferro veio ("reto", "estribo", "grampo") ou "generico";
os ganchos já estão no eixo (`tipos_ferro`). A geometria, o comprimento e a massa vêm da `barra.Barra` (P.3a).
"""
from __future__ import annotations

import dataclasses
import math
import os
from dataclasses import dataclass, field, fields

from estructo.desenho import barra as br
from estructo.desenho import distribuicao as ds

TIPOS = ("generico", "reto", "estribo", "grampo")


@dataclass
class Ferro:
    pontos: list = field(default_factory=list)      # eixo, m
    bitola: float = 10.0                            # mm
    aco: str = "50A"
    uso: str = "longitudinal"
    fechada: bool = False
    pino: float | None = None                       # mm; None = o mínimo da norma
    marca: int = 1
    quantidade: int = 1                             # sem faixa
    faixa: list | None = None                       # [(x0, y0), (x1, y1), espaçamento m(, quantidade)]
    tipo: str = "generico"
    # P.3d3: os ganchos estão no eixo com a ponta mínima e o raio da bitola da criação; com eles, trocar bitola, aço,
    # pino ou uso deixaria o gancho fora da norma (9.4.2.3, 9.4.6.1): `editar_ferro` recusa e pede desenhar de novo
    ganchos_no_eixo: bool = False
    # P.3d4: quantos vértices do eixo são do gancho em cada ponta, sem contar o canto onde ele nasce (90° e 135°: 1;
    # 180°: 2). O grip de um deles, ou do canto, leva o gancho inteiro junto (a ponta mínima não muda)
    pontas_gancho: list = field(default_factory=lambda: [0, 0])
    # P.6c4: comprimento de corte (cm inteiros) declarado pela aplicação, quando ela usa outra convenção que a das medidas
    # externas (D-139). O muro de arrimo (D-158) conta pelo eixo, cada trecho reto para cima em cm (MuroCalc D-41), e
    # esse número não sai das `externas`. None = calculado pelo `barra.comprimento` (todos os outros ferros). A
    # conferência (`relacao_ferros.conferir`) avisa quando o eixo editado se afasta do declarado.
    comprimento_cm: int | None = None
    # 16/11/2026 (detalhe do muro): espaçamento (m) escrito na chamada «C/s» quando o ferro não tem faixa desenhada (as
    # barras repetem ao longo do trecho, perpendicular ao desenho); None = sem «C/» na chamada
    espacamento_chamada: float | None = None
    # Q.9b: grupos de barras da faixa (a pele do bloco tem "2x3": dois U em cada uma das 3 camadas); multiplica a
    # faixa. A `quantidade` continua valendo só sem faixa
    grupos: int = 1
    # a faixa conta as barras e entra na chamada, mas a linha dela não se desenha: ela é a de outro ferro (o grampo do
    # pilar na faixa do estribo, como na prancha 011 do escritório; pedido de 15/11/2026)
    faixa_desenhada: bool = True
    # posição da chamada: None = no meio do trecho reto mais longo; [x, y] = centrada embaixo desse ponto, na
    # horizontal, em duas linhas «q N ø» e «C/s C=» (croqui do estribo do pilar como na prancha P40 do escritório,
    # pedido de 15/11/2026). Anda com o ferro nas transformações
    chamada: list | None = None
    # D-429 (bloco de 2 estacas, prancha 007): a chamada da posição `chamada` numa linha só, «4 N3 ø 6.3 C/20 C=177»
    chamada_uma_linha: bool = False
    # estribo do dente do muro (pedido do Eng. Rodrigo, 23/11/2026): a chamada da posição `chamada` em duas linhas com a
    # quebra depois do espaçamento, «q N ø C/s» e «C=»
    chamada_quebra_no_comprimento: bool = False
    # rotina de escadas do Eng. Rodrigo (esc:barra-fora, D-541): a chamada embaixo do trecho `chamada_trecho` (índice
    # do trecho do eixo; None = o mais longo), com a base a `chamada_abaixo_mm` de papel dele, no ângulo legível
    # (negativo: acima do trecho)
    chamada_abaixo_mm: float | None = None
    chamada_trecho: int | None = None
    # símbolo das pontas da faixa no formato do escritório: "" = tique inclinado (padrão); "seta" = seta aberta
    # (pedido do Eng. Rodrigo, 21/11/2026, detalhe de blocos: «seta aberta ao invés de tick»)
    ponta_faixa: str = ""
    # planta de lajes (21/11/2026): recuo extra (mm de papel) da largura da faixa «(680)» escrita junto da ponta
    # direita, para ela sair de cima da faixa de outra barra que cruza ali
    recuo_texto_faixa_mm: float = 0.0
    # planta de lajes (L.7c5): ±1 impõe o lado da chamada em relação à barra (+1 = o da normal de leitura, acima da barra
    # horizontal e à esquerda da vertical); 0 = o lado oposto às dobras
    lado_chamada_laje: float = 0.0
    lado_texto_faixa: float = 1.0   # planta de lajes: −1 põe a largura «(L)» do outro lado da linha da faixa (L.7c1)
    # planta de lajes (22/11/2026): ponto do trecho reto em que a chamada se centra (None = no meio do trecho), para
    # ela sair do cruzamento com a barra da outra direção
    meio_chamada: list | None = None
    # planta de lajes, L.10n5 (cantos da laje lisa sem viga, pedido de 28/11/2026): a chamada numa linha, horizontal,
    # fora da laje, com a base neste ponto e alinhada por `alinhamento_chamada_externa` (0 = começa no ponto, 0,5 =
    # centrada, 1 = termina nele), e uma linha de chamada até a ponta mais perto do trecho reto da barra
    chamada_externa: list | None = None
    alinhamento_chamada_externa: float = 0.5
    angulo_chamada_externa: float = 0.0                # rad: π/2 = em pé, lendo de baixo para cima
    # L.10n5 (regra dos textos afastados das linhas, 29/11/2026): o comprimento do retorno do U da borda livre fica
    # do lado de fora do retorno (+1) ou de dentro do U (−1), na fração `fracao_texto_retorno` do retorno
    lado_texto_retorno: float = 1.0
    fracao_texto_retorno: float = 0.5
    # planta do radier com furos (SE.4d): por trecho da barra, a fração da dobra em que fica o comprimento dela e o lado (+1 = o de fora, −1 =
    # o do trecho reto); None = no meio da dobra, do lado de fora
    textos_das_dobras: dict | None = None
    # planta de lajes, negativo de continuidade (22/11/2026): a chamada fica numa das metades (fora da viga) e o
    # comprimento do trecho reto na outra; `vao_chamada` (m) é o comprimento livre para decidir uma ou duas linhas
    meio_reta: list | None = None
    vao_chamada: float | None = None
    # dobras desenhadas (modelo de pilares do escritório, 15/11/2026): [[índice do vértice, raio m]]; com a lista, só
    # esses vértices ganham arco (no raio dado) e os outros cantos ficam vivos, como no croqui do estribo do modelo
    # (arco só nas dobras do gancho). None = todos os vértices no raio do pino (`barra.raio_eixo`)
    arcos: list | None = None
    # P.3i (D-390): desenho / real da vista em que o ferro está (a seção e o estribo do pilar saem em 1:25 dentro do
    # documento em 1:50: 2). A conferência e a medida pelo eixo dividem por ela; o desenho não muda
    ampliacao: float = 1.0
    # P.3i (D-390): croqui só de desenho (o estribo rebatido e o grampo do pilar no modelo da prancha 011): a forma
    # não é a do corte; o C é o da aplicação e a conferência não o mede pelo eixo
    esquematico: bool = False
    # Q.9g2 (D-254): só na relação de ferros: o ferro conta na tabela geral da folha e no resumo, mas não se desenha
    # (o desenho é o do app da família, importado como está: a estaca sai exatamente como no FundaCalc)
    so_relacao: bool = False
    # a forma não se desenha, só a faixa (que conta as barras): os outros trechos de estribo da viga com a mesma marca,
    # cuja forma já está embaixo do corte (pedido do Eng. Rodrigo, 18/11/2026: faltava a faixa dos trechos à direita)
    forma_desenhada: bool = True
    # D-481 (blocos de contorno não retangular, modelo B2=B3=B22 do escritório): barras de comprimento variável; a
    # chamada leva «C=VAR» e os comprimentos de cada barra saem na tabela ao lado do croqui. `comprimento_cm` continua
    # o da tabela de ferros (a média, para cima)
    comprimento_variavel: bool = False
    # a chamada mostra só a posição «N4» (pedido do Eng. Rodrigo, 22/11/2026 13h29 Cuiabá: o reforço do shaft na planta
    # da laje fica com o ferro e a posição; as informações completas vão no detalhe ampliado abaixo da planta)
    chamada_so_marca: bool = False
    # L.7c3 (D-496): barras contra colapso sobre o pilar, poucas na largura dele: a chamada sem «C/s» («6 N3 ø 8 C=143»)
    sem_espacamento: bool = False
    # L.10n7b (D-507): o U curto da borda livre da maciça não leva os comprimentos dos trechos na planta (a perna e as
    # abas, de poucos cm, se sobrepunham); ficam cotados no detalhe típico «BORDA LIVRE»
    medidas_na_planta: bool = True
    largura_da_faixa_na_planta: bool = True   # D-2643: False = sem o «(L)» (a chamada já diz as barras contadas)
    # inserir ferro pela face (pedido do Eng. Rodrigo, 22/11/2026): o ferro desenhado na elevação é a VISTA de outro,
    # a cópia cotada acima ou abaixo (`vinculo` = id dela). A vista não conta na tabela; mexer numa leva a outra junto
    vinculo: str = ""
    # o ferro traz as medidas de cada trecho (externas, cm) e a chamada, saídas dele mesmo: acompanham grips e edição
    cotas_trechos: bool = False
    # janela «Dados de armadura de flexão» do ferro de laje (pedido do Eng. Rodrigo, 22/11/2026, como a do TQS): ferro
    # em nervura, dobra de suspensão, cota da ponta, fator de alternância e texto adicional (sai no fim da chamada)
    nervura: bool = False
    dobra_suspensao: bool = False
    cotar_ponta: bool = False
    alternancia: float = 0.0
    texto_adicional: str = ""
    # laje nervurada (fatia 6 de lajes, 22/11/2026, D-500): a faixa conta as nervuras e «C/NERV» substitui o espaçamento
    # na chamada e no texto da faixa (TQS: «2 x 25 P2 6.3 C/NERV C=500», 25 nervuras com 2 barras; `grupos` = barras
    # por nervura)
    por_nervura: bool = False
    # pedido do Eng. Rodrigo (23/11/2026): o grip da faixa a desloca só na direção da distribuição (perpendicular ao
    # trecho reto do ferro; no estribo, a da própria faixa); marcada «inclinada», segue a direção dela, inclinada
    faixa_inclinada: bool = False
    # pedido do Eng. Rodrigo (28/11/2026): na planta, o estribo da nervura fica indicado por um hexágono com o número
    # do detalhe dentro (o `chamada` é o topo do meio dele); a descrição do ferro vai no detalhe abaixo da planta
    simbolo_detalhe: int = 0
    # D-2610: linha de chamada do hexágono até o meio da faixa, quando ele fica afastado dela (estribo da faixa maciça)
    simbolo_com_linha: bool = False
    # T.7 (29/11/2026): de onde veio o ferro; "tqs" = posição importada do TQS, conferida com a tabela de ferros dele e
    # levada ao editor (`tqs.editor.levar_ao_editor`); "" = desenhada no Estructo (pelo cálculo ou à mão)
    origem: str = ""


ORIGENS = ("", "tqs")
CAMPOS_DOS_GANCHOS = ("bitola", "aco", "pino", "uso")


CAMPOS = tuple(f.name for f in fields(Ferro))


def _inteiro_positivo(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 1


def barra_de(f: Ferro) -> br.Barra:
    return br.Barra(pontos=tuple(tuple(p) for p in f.pontos), bitola=f.bitola, aco=f.aco, uso=f.uso,
                    fechada=f.fechada, pino=f.pino)


def faixa_de(f: Ferro) -> ds.Faixa | None:
    if f.faixa is None:
        return None
    if not (isinstance(f.faixa, (list, tuple)) and len(f.faixa) in (3, 4)):
        raise ValueError("faixa deve ser [início, fim, espaçamento] ou [início, fim, espaçamento, quantidade]")
    p0, p1, s = f.faixa[:3]
    q = f.faixa[3] if len(f.faixa) == 4 else None
    return ds.Faixa(inicio=tuple(p0), fim=tuple(p1), espacamento=s, quantidade_fixa=q)


def validar_ferro(f: Ferro) -> list[str]:
    erros = []
    if not isinstance(f, Ferro):
        return ["ferro inválido"]
    try:
        barra_de(f)
    except (ValueError, TypeError) as e:
        erros.append(f"ferro N{f.marca}: {e}")
    else:
        # o C arredondado ao cm não pode dar zero: a relação de ferros (4.2) não aceita barra de 0 cm (varredura do
        # editor, 27/11/2026: um vértice levado a menos de meio centímetro do outro quebrava a tabela)
        try:
            if f.comprimento_cm is None and comprimento_cm(f) < 1:
                erros.append(f"ferro N{f.marca}: ficaria sem comprimento (menos de 1 cm)")
        except (ValueError, TypeError):
            pass
    if not _inteiro_positivo(f.marca):
        erros.append("marca do ferro deve ser inteiro positivo")
    if not _inteiro_positivo(f.quantidade):
        erros.append("quantidade do ferro deve ser inteiro positivo")
    if not _inteiro_positivo(f.grupos):
        erros.append("grupos do ferro deve ser inteiro positivo")
    if f.tipo not in TIPOS:
        erros.append(f"tipo de ferro desconhecido ({f.tipo})")
    if f.comprimento_cm is not None and not (isinstance(f.comprimento_cm, int) and not isinstance(f.comprimento_cm, bool)
                                              and f.comprimento_cm >= 1):
        erros.append("comprimento declarado do ferro deve ser inteiro positivo, em cm")
    if not isinstance(f.ganchos_no_eixo, bool):
        erros.append("ganchos_no_eixo deve ser sim ou não")
    if not isinstance(f.faixa_desenhada, bool):
        erros.append("faixa_desenhada deve ser sim ou não")
    if not isinstance(f.faixa_inclinada, bool):
        erros.append("faixa_inclinada deve ser sim ou não")
    if (isinstance(f.ampliacao, bool) or not isinstance(f.ampliacao, (int, float))
            or not 0.01 <= f.ampliacao <= 100):
        erros.append("ampliação da vista do ferro deve ser um número de 0,01 a 100")
    if not isinstance(f.esquematico, bool):
        erros.append("esquematico deve ser sim ou não")
    if not isinstance(f.so_relacao, bool):
        erros.append("so_relacao deve ser sim ou não")
    if f.origem not in ORIGENS:
        erros.append(f"origem do ferro desconhecida ({f.origem})")
    if not isinstance(f.forma_desenhada, bool):
        erros.append("forma_desenhada deve ser sim ou não")
    if not isinstance(f.vinculo, str) or not isinstance(f.cotas_trechos, bool):
        erros.append("vínculo do ferro deve ser texto e cotas_trechos sim ou não")
    if f.chamada is not None and not _ponto_ok(f.chamada):
        erros.append("posição da chamada do ferro inválida")
    if f.arcos is not None and not (isinstance(f.arcos, (list, tuple)) and all(
            isinstance(a, (list, tuple)) and len(a) == 2 and isinstance(a[0], int) and not isinstance(a[0], bool)
            and isinstance(a[1], (int, float)) and not isinstance(a[1], bool) and a[1] > 0 for a in f.arcos)):
        erros.append("arcos do ferro deve ser [[vértice, raio], ...] com raio positivo")
    pg = f.pontas_gancho
    if not (isinstance(pg, (list, tuple)) and len(pg) == 2 and all(isinstance(k, int) and not isinstance(k, bool)
                                                                  and 0 <= k <= 2 for k in pg)):
        erros.append("pontas_gancho deve ser [início, fim] com 0, 1 ou 2")
    elif isinstance(f.pontos, (list, tuple)) and sum(pg) and (sum(pg) + 2 > len(f.pontos) or f.fechada):
        erros.append("pontas_gancho maior que o eixo (ou num ferro fechado)")
    try:
        faixa_de(f)
    except (ValueError, TypeError) as e:
        erros.append(f"ferro N{f.marca}: faixa: {e}")
    return erros


def quantidade_total(f: Ferro) -> int:
    """Barras do ferro: as da faixa vezes os grupos (Q.9b); sem faixa, a quantidade."""
    fx = faixa_de(f)
    return fx.quantidade * f.grupos if fx is not None else f.quantidade


def grupo_do_vertice(f: Ferro, indice: int) -> list[int]:
    """Os vértices que andam juntos no grip `indice`: o gancho inteiro com o canto dele (e, quando os dois cantos são o
    mesmo ponto, como no fecho do estribo, os dois ganchos); fora dos ganchos, o próprio vértice."""
    n = len(f.pontos)
    ini, fim = f.pontas_gancho
    g_ini = list(range(0, ini + 1)) if ini else []
    g_fim = list(range(n - 1 - fim, n)) if fim else []
    if indice in g_ini or indice in g_fim:
        grupo = g_ini if indice in g_ini else g_fim
        if g_ini and g_fim and math.dist(f.pontos[g_ini[-1]], f.pontos[g_fim[0]]) < 1e-9:
            grupo = g_ini + g_fim
        return grupo
    return [indice]


def e_estribo(f: Ferro) -> bool:
    """Estribo pelo uso ou pela forma (a faixa de estribos da viga grava o tipo «estribo» com o uso longitudinal)."""
    return f.uso == "estribo" or f.tipo == "estribo"


def desliza_na_faixa(f: Ferro) -> bool:
    """O ferro aberto com faixa tem o grip do meio, que o leva com o texto ao longo da faixa (pedido do Eng. Rodrigo,
    23/11/2026: «adicione grips para deslocar o ferro e o texto como um todo, ao longo da faixa»)."""
    return (f.faixa is not None and not f.fechada and not e_estribo(f) and f.forma_desenhada and len(f.pontos) >= 2
            and math.dist(tuple(f.faixa[0]), tuple(f.faixa[1])) > 1e-12)


def meio_do_corpo(f: Ferro):
    pts = [tuple(map(float, q)) for q in f.pontos]
    k = max(range(len(pts) - 1), key=lambda i: (math.dist(pts[i], pts[i + 1]), -abs(i - (len(pts) - 2) / 2)))
    return ((pts[k][0] + pts[k + 1][0]) / 2, (pts[k][1] + pts[k + 1][1]) / 2)


def deslizar_na_faixa(f: Ferro, ponto) -> None:
    """O ferro (eixo e pontos da chamada) anda na direção da faixa até o meio do corpo ficar na projeção de `ponto`;
    a faixa fica."""
    a, b = tuple(map(float, f.faixa[0])), tuple(map(float, f.faixa[1]))
    lf = math.dist(a, b)
    u = ((b[0] - a[0]) / lf, (b[1] - a[1]) / lf)
    m = meio_do_corpo(f)
    t = (float(ponto[0]) - m[0]) * u[0] + (float(ponto[1]) - m[1]) * u[1]
    dx, dy = u[0] * t, u[1] * t
    f.pontos = [(float(x) + dx, float(y) + dy) for x, y in f.pontos]
    for campo in ("chamada", "meio_chamada", "meio_reta", "chamada_externa"):
        q = getattr(f, campo, None)
        if q is not None:
            setattr(f, campo, [float(q[0]) + dx, float(q[1]) + dy])


def meio_da_faixa(f: Ferro):
    a, b = tuple(map(float, f.faixa[0])), tuple(map(float, f.faixa[1]))
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def deslocar_faixa(f: Ferro, ponto) -> None:
    """A linha da faixa anda inteira, paralela a si mesma, ao longo do trecho reto do ferro até o meio dela ficar na
    projeção de `ponto` (pedido do Eng. Rodrigo, 23/11/2026 19h32: «mover a própria linha da faixa das lajes, para
    tirar de sobreposição de textos»). O comprimento e as pontas de face a face ficam; a faixa não sai de cima do
    trecho reto do ferro. O ferro fica."""
    pts = [tuple(map(float, q)) for q in f.pontos]
    k = max(range(len(pts) - 1), key=lambda i: math.dist(pts[i], pts[i + 1]))
    a, b = pts[k], pts[k + 1]
    lc = math.dist(a, b)
    if lc < 1e-12:
        return
    w = ((b[0] - a[0]) / lc, (b[1] - a[1]) / lc)
    m = meio_da_faixa(f)
    t = (float(ponto[0]) - m[0]) * w[0] + (float(ponto[1]) - m[1]) * w[1]
    s_m = (m[0] - a[0]) * w[0] + (m[1] - a[1]) * w[1]          # onde a faixa cruza o trecho, de a para b
    t = max(-s_m, min(lc - s_m, t))
    dx, dy = w[0] * t, w[1] * t
    f.faixa = [(float(f.faixa[0][0]) + dx, float(f.faixa[0][1]) + dy),
               (float(f.faixa[1][0]) + dx, float(f.faixa[1][1]) + dy), *f.faixa[2:]]


def mover_grip(f: Ferro, indice: int, ponto) -> None:
    """Grip do ferro: índices 0..n−1 são os vértices do eixo (o gancho anda inteiro, `grupo_do_vertice`); n e n+1 são
    as pontas da faixa; n+2, o meio do corpo do ferro com faixa (`desliza_na_faixa`); n+3, o meio da linha da faixa,
    que a leva inteira ao longo do ferro (`deslocar_faixa`)."""
    n = len(f.pontos)
    p = (float(ponto[0]), float(ponto[1]))
    if indice == n and anda_na_normal(f):
        mover_na_normal(f, p)
        return
    if indice == n + 2 and desliza_na_faixa(f):
        deslizar_na_faixa(f, p)
        return
    if indice == n + 3 and desliza_na_faixa(f):
        deslocar_faixa(f, p)
        return
    if f.faixa is not None and indice in (n, n + 1):
        faixa = list(f.faixa)
        faixa[indice - n] = p
        f.faixa = faixa
        return
    if not 0 <= indice < n:
        raise ValueError(f"o ferro não tem o vértice {indice}")
    dx, dy = p[0] - f.pontos[indice][0], p[1] - f.pontos[indice][1]
    antes = list(f.pontos)
    pts = list(f.pontos)
    for k in grupo_do_vertice(f, indice):
        pts[k] = (pts[k][0] + dx, pts[k][1] + dy)
    # o gancho acompanha o trecho em que nasce: se esse trecho girou, o gancho gira em volta do canto pelo mesmo
    # ângulo, e a dobra (90°, 135°, 180°) e a ponta reta mínima ficam como foram desenhadas (revisão da P.3d4)
    ini, fim = f.pontas_gancho
    if fim:
        c = n - 1 - fim
        _girar_gancho(pts, antes, c, c - 1, range(c + 1, n))
    if ini:
        c = ini
        _girar_gancho(pts, antes, c, c + 1, range(0, c))
    f.pontos = pts


def direcao_da_distribuicao(f: Ferro):
    """Direção unitária em que a faixa se distribui (pedidos do Eng. Rodrigo, 23/11/2026): perpendicular ao trecho reto
    mais longo do ferro aberto (a faixa não se inclina); a da própria faixa no estribo, no ferro fechado e na faixa
    marcada inclinada. None sem direção."""
    a, b = tuple(map(float, f.faixa[0])), tuple(map(float, f.faixa[1]))
    lf = math.dist(a, b)
    propria = None if lf < 1e-12 else ((b[0] - a[0]) / lf, (b[1] - a[1]) / lf)
    if f.faixa_inclinada or f.fechada or e_estribo(f) or len(f.pontos) < 2:
        return propria
    pts = [tuple(map(float, q)) for q in f.pontos]
    k = max(range(len(pts) - 1), key=lambda i: math.dist(pts[i], pts[i + 1]))
    lc = math.dist(pts[k], pts[k + 1])
    if lc < 1e-12:
        return propria
    v = (-(pts[k + 1][1] - pts[k][1]) / lc, (pts[k + 1][0] - pts[k][0]) / lc)
    if propria is not None and v[0] * propria[0] + v[1] * propria[1] < 0:
        v = (-v[0], -v[1])
    return v


def ponto_na_distribuicao(f: Ferro, ponta: int, ponto):
    """O ponto arrastado da ponta `ponta` (0 início, 1 fim) levado à reta da distribuição que passa pela outra ponta."""
    u = direcao_da_distribuicao(f)
    p = (float(ponto[0]), float(ponto[1]))
    if u is None:
        return p
    o = tuple(map(float, f.faixa[1 - ponta]))
    t = (p[0] - o[0]) * u[0] + (p[1] - o[1]) * u[1]
    return (o[0] + u[0] * t, o[1] + u[1] * t)


def mover_grip_alinhado(f: Ferro, indice: int, ponto) -> None:
    """Grip do ferro no editor (pedido do Eng. Rodrigo, 22/11/2026): o vértice anda só na direção da própria barra,
    estica ou encurta sem entortar. Corpo = o eixo sem os ganchos (o gancho anda inteiro com o canto dele).
    - barra reta: a ponta anda no alinhamento;
    - ponta de perna: a perna estica na própria direção; no U (primeiro e último trechos paralelos, voltados para o
      mesmo lado), as duas pernas esticam juntas;
    - canto: o canto e a perna do lado dele andam na direção do trecho do outro lado (o U fica mais comprido; a perna
      editada sozinha é pelo duplo clique, na janela do ferro).
    Estribo fechado: como o `mover_grip`. Ponta da faixa (pedido do Eng. Rodrigo, 23/11/2026: «a cota da faixa de
    estribos só se desloca no alinhamento em que ela está distribuída»): o ponto é projetado na linha da faixa."""
    n = len(f.pontos)
    if f.faixa is not None and indice in (n, n + 1):
        mover_grip(f, indice, ponto_na_distribuicao(f, indice - n, ponto))
        return
    if (indice in (n + 2, n + 3) and desliza_na_faixa(f)) or (indice == n and anda_na_normal(f)):
        mover_grip(f, indice, ponto)
        return
    if f.fechada or n < 2:
        mover_grip(f, indice, ponto)
        return
    if not 0 <= indice < n:
        raise ValueError(f"o ferro não tem o vértice {indice}")
    ini, fim = f.pontas_gancho if f.ganchos_no_eixo else (0, 0)
    corpo = list(range(ini, n - fim))
    if len(corpo) < 2:
        mover_grip(f, indice, ponto)
        return
    k = ini if indice < ini else (n - 1 - fim if indice > n - 1 - fim else indice)
    pts = [tuple(p) for p in f.pontos]
    alvo = (float(ponto[0]), float(ponto[1]))
    desloc = (alvo[0] - pts[indice][0], alvo[1] - pts[indice][1])

    def unit(a, b):
        dx, dy = pts[b][0] - pts[a][0], pts[b][1] - pts[a][1]
        m = math.hypot(dx, dy)
        return (dx / m, dy / m) if m > 1e-12 else (0.0, 0.0)

    def andar(indices, u, d):
        for j in indices:
            pts[j] = (pts[j][0] + u[0] * d, pts[j][1] + u[1] * d)
    primeiro, ultimo = corpo[0], corpo[-1]
    lado_ini, lado_fim = list(range(0, primeiro + 1)), list(range(ultimo, n))
    if k in (primeiro, ultimo):
        inicio = k == primeiro
        u = unit(corpo[1], primeiro) if inicio else unit(corpo[-2], ultimo)       # para fora da barra
        d = desloc[0] * u[0] + desloc[1] * u[1]
        andar(lado_ini if inicio else lado_fim, u, d)
        if len(corpo) >= 4:
            u1, u2 = unit(corpo[1], primeiro), unit(corpo[-2], ultimo)
            if u1[0] * u2[0] + u1[1] * u2[1] > 1 - 1e-6:                      # U: as duas pernas juntas
                andar(lado_fim if inicio else lado_ini, u2 if inicio else u1, d)
    else:
        pos = corpo.index(k)
        perto_do_inicio = pos <= (len(corpo) - 1) / 2
        if perto_do_inicio:
            u = unit(corpo[pos + 1], k)                    # do trecho do outro lado, para fora
            lado = list(range(0, k + 1))
        else:
            u = unit(corpo[pos - 1], k)
            lado = list(range(k, n))
        d = desloc[0] * u[0] + desloc[1] * u[1]
        andar(lado, u, d)
    f.pontos = pts


def _girar_gancho(pts, antes, canto: int, vizinho: int, gancho) -> None:
    a0 = math.atan2(antes[canto][1] - antes[vizinho][1], antes[canto][0] - antes[vizinho][0])
    a1 = math.atan2(pts[canto][1] - pts[vizinho][1], pts[canto][0] - pts[vizinho][0])
    d = a1 - a0
    if abs(math.remainder(d, 2 * math.pi)) < 1e-12:
        return
    c, s = math.cos(d), math.sin(d)
    cx, cy = pts[canto]
    for k in gancho:
        x, y = pts[k][0] - cx, pts[k][1] - cy
        pts[k] = (cx + c * x - s * y, cy + s * x + c * y)


def anda_na_normal(f: Ferro) -> bool:
    """O ferro aberto sem faixa (barra longitudinal) tem o grip do meio do corpo, que o leva inteiro só na direção
    perpendicular ao corpo, para fora do gabarito: no pilar (barra em pé) na horizontal, na viga na vertical (pedido
    do Eng. Rodrigo, 26/11/2026)."""
    return (f.faixa is None and not f.fechada and not e_estribo(f) and len(f.pontos) >= 2
            and max(math.dist(tuple(a), tuple(b)) for a, b in zip(f.pontos, f.pontos[1:])) > 1e-9)


def mover_na_normal(f: Ferro, ponto) -> None:
    """O ferro inteiro (eixo e chamada) anda na perpendicular ao corpo até o meio do corpo ficar na projeção de
    `ponto` nessa perpendicular; ao longo do corpo não anda."""
    pts = [tuple(map(float, q)) for q in f.pontos]
    k = max(range(len(pts) - 1), key=lambda i: math.dist(pts[i], pts[i + 1]))
    a, b = pts[k], pts[k + 1]
    lab = math.dist(a, b)
    nrm = (-(b[1] - a[1]) / lab, (b[0] - a[0]) / lab)
    m = meio_do_corpo(f)
    d = (float(ponto[0]) - m[0]) * nrm[0] + (float(ponto[1]) - m[1]) * nrm[1]
    if abs(d) > 1e-12:
        transformar(f, lambda q: (q[0] + nrm[0] * d, q[1] + nrm[1] * d))


def pontos_do_grip(f: Ferro) -> list:
    """Os grips do ferro: os vértices do eixo, as pontas da faixa e, no ferro que desliza na faixa, o meio do corpo e o
    meio da linha da faixa (fora do meio do corpo; em cima dele, o grip é o do corpo). A barra sem faixa ganha o meio do
    corpo (índice n), que a leva na perpendicular (`anda_na_normal`)."""
    if anda_na_normal(f):
        return pontos_de(f) + [meio_do_corpo(f)]
    if not desliza_na_faixa(f):
        return pontos_de(f)
    corpo, faixa = meio_do_corpo(f), meio_da_faixa(f)
    return pontos_de(f) + [corpo] + ([faixa] if math.dist(corpo, faixa) > 1e-6 else [])


def grips_escondidos(f: Ferro) -> set:
    """Os índices dos grips que não se mostram (pedido do Eng. Rodrigo, 24/11/2026: «a faixa de estribos está com grips
    estranhos e não funciona quando arrasto»): a forma que não se desenha (os outros trechos de estribo da viga, cuja
    forma está embaixo do corte) não tem grips; ficam os da faixa. Sem eles, a ponta da faixa não disputa o clique com
    o canto do estribo escondido, que caía no mesmo lugar."""
    if f.faixa is None or f.forma_desenhada:
        return set()
    return set(range(len(f.pontos)))


def pontos_de(f: Ferro) -> list:
    """Todos os pontos que andam numa transformação: o eixo e as pontas da faixa."""
    return list(f.pontos) + ([tuple(f.faixa[0]), tuple(f.faixa[1])] if f.faixa is not None else [])


def transformar(f: Ferro, func) -> None:
    """Aplica `func(ponto) → ponto` ao eixo e às pontas da faixa (mover, rodar, espelhar, escalar, estender). A bitola,
    o pino e o espaçamento ficam."""
    f.pontos = [tuple(func(tuple(p))) for p in f.pontos]
    if f.faixa is not None:
        f.faixa = [tuple(func(tuple(f.faixa[0]))), tuple(func(tuple(f.faixa[1]))), *f.faixa[2:]]
    if f.chamada is not None:
        f.chamada = list(func(tuple(f.chamada)))


def _ponto_ok(p) -> bool:
    return (isinstance(p, (list, tuple)) and len(p) == 2
            and all(isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c) for c in p))


def caixa(f: Ferro) -> tuple[float, float, float, float] | None:
    """Caixa do eixo e das pontas da faixa; pontos inválidos ficam de fora (o índice pode chamar antes da validação)."""
    try:
        pts = [p for p in pontos_de(f) if _ponto_ok(p)]
    except TypeError:
        return None
    if not pts:
        return None
    return (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))


def de_dict(dados, caminho: str = "ferro") -> Ferro:
    """Leitura estrita (campo desconhecido é erro); pontos de lista viram tupla."""
    if not isinstance(dados, dict):
        raise ValueError(f"{caminho}: esperado objeto")
    desconhecidos = set(dados) - set(CAMPOS)
    if desconhecidos:
        raise ValueError(f"{caminho}: campos desconhecidos {sorted(desconhecidos)}")
    f = Ferro(**dados)
    if isinstance(f.pontos, list):
        f.pontos = [tuple(p) if isinstance(p, list) else p for p in f.pontos]
    if isinstance(f.faixa, list) and len(f.faixa) in (3, 4):
        f.faixa = [tuple(f.faixa[0]) if isinstance(f.faixa[0], list) else f.faixa[0],
                   tuple(f.faixa[1]) if isinstance(f.faixa[1], list) else f.faixa[1], *f.faixa[2:]]
    return f


# --- representação (P.3d2) -------------------------------------------------------------------------------------------
RAIO_MARCADOR_MM = 0.75          # marcador da ponta da faixa, mm de papel (PADRAO-DESENHO-ARMACAO 5: marcador pequeno)
TIQUE_MM = 2.0                   # tique inclinado (45°) nas pontas da faixa no formato do escritório, mm de papel


def tique(p, u, mm: float) -> tuple:
    """Tique de 45° em `p` sobre a faixa de direção unitária `u` (como o tique das cotas), com TIQUE_MM de papel."""
    c = math.sqrt(0.5) * TIQUE_MM / 2.0 * mm
    dx, dy = c * (u[0] - u[1]), c * (u[1] + u[0])
    return ((p[0] - dx, p[1] - dy), (p[0] + dx, p[1] + dy))
SETA_FAIXA_MM, SETA_FAIXA_GRAUS = 1.5, 20.0   # seta aberta da faixa (21/11/2026): ramos de 1,5 mm a ±20°


def seta_aberta(p, u, mm: float) -> list:
    """Os dois ramos da seta aberta com a ponta em `p`, apontando no sentido unitário `u` (para fora da faixa)."""
    saida = []
    for g in (SETA_FAIXA_GRAUS, -SETA_FAIXA_GRAUS):
        a = math.radians(180.0 + g)
        vx, vy = u[0] * math.cos(a) - u[1] * math.sin(a), u[0] * math.sin(a) + u[1] * math.cos(a)
        saida.append((p, (p[0] + SETA_FAIXA_MM * mm * vx, p[1] + SETA_FAIXA_MM * mm * vy)))
    return saida


AFASTAMENTO_TEXTO_MM = 1.0       # do traço até a base do texto, mm de papel
# plantas de lajes: textos de ferro e da faixa mais afastados das linhas (regra geral do Eng. Rodrigo, 22/11/2026
# 20h57 Cuiabá: «verifique os espaçamentos dos textos em relação às linhas de ferro e linhas de cota da faixa»)
LINHA_DE_CHAMADA_REFORCO_MIN_MM = 2.0   # P.12d6f: chamada do reforço do furo mais longe que isso leva linha de chamada
AFASTAMENTO_TEXTO_LAJE_MM = 1.5
SETA_FAMILIA_MM = 1.2            # seta aberta da faixa no formato da família (0,6 t, SapataCalc cad.seta)
FONTE_FERRO = "Romans"           # textos de ferro em Romans (pedido de 12/11/2026, ROADMAP P.3)


@dataclass
class Representacao:
    eixo: list                   # dt.Primitiva: retas e arcos do eixo, com as dobras no raio do pino
    faixa: list                  # dt.Primitiva: linha da faixa e os marcadores das pontas
    textos: list                 # elementos.DesenhoPlanta "Texto": texto da faixa e chamada; o ponto é o meio da base
    #                              do texto (âncora centro-baixo), não o canto como no Texto solto


def eixo_desenhado(f: Ferro) -> list:
    """O eixo com as dobras: cada vértice de deflexão θ vira o arco de raio r (`barra.raio_eixo`) tangente aos dois
    trechos, a r·tan(θ/2) do vértice. Arco sempre anti-horário (inicio, varredura > 0), como a `Primitiva`."""
    from estructo.desenho.detalhes_tipicos import Primitiva
    b = barra_de(f)
    pts = list(b.pontos)
    n = len(pts)
    r0 = br.raio_eixo(b)
    raios = None if f.arcos is None else {int(i): float(r) for i, r in f.arcos}
    # recuo de cada vértice e arco
    recuo = [0.0] * n
    arcos = {}
    vertices = range(n) if b.fechada else range(1, n - 1)
    for k in vertices:
        a, p, c = pts[k - 1], pts[k], pts[(k + 1) % n]
        u = _unit(a, p)
        v = _unit(p, c)
        cruz = u[0] * v[1] - u[1] * v[0]
        th = abs(math.atan2(cruz, u[0] * v[0] + u[1] * v[1]))
        if th < 1e-9:
            continue
        if raios is not None and k not in raios:
            continue                                          # canto vivo
        r = r0 if raios is None else raios[k]
        t = r * math.tan(th / 2.0)
        recuo[k] = t
        t1 = (p[0] - u[0] * t, p[1] - u[1] * t)
        t2 = (p[0] + v[0] * t, p[1] + v[1] * t)
        lado = 1.0 if cruz > 0 else -1.0                      # esquerda (anti-horário) ou direita
        centro = (t1[0] - u[1] * r * lado, t1[1] + u[0] * r * lado)
        ini = t1 if cruz > 0 else t2
        inicio = math.atan2(ini[1] - centro[1], ini[0] - centro[0]) % (2 * math.pi)
        arcos[k] = Primitiva("Arco", [centro], raio=r, inicio=inicio, varredura=th)
    saida = []
    trechos = range(n) if b.fechada else range(n - 1)
    for k in trechos:
        j = (k + 1) % n
        p, q = pts[k], pts[j]
        u = _unit(p, q)
        a = (p[0] + u[0] * recuo[k], p[1] + u[1] * recuo[k])
        z = (q[0] - u[0] * recuo[j], q[1] - u[1] * recuo[j])
        if (z[0] - a[0]) * u[0] + (z[1] - a[1]) * u[1] > 1e-12:   # trecho curto para as dobras: sem reta
            saida.append(Primitiva("Linha", [a, z]))
        if j in arcos and (b.fechada or j < n - 1):
            saida.append(arcos[j])
    return saida


def _unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    m = math.hypot(dx, dy)
    return (dx / m, dy / m)


# IU.F21 (06/12/2026): a altura de cada estilo de texto guardada pela data e pelo tamanho do arquivo do catálogo (a
# rodada da vigia achou o catálogo lido e validado de novo a cada texto de ferro: 1,9 s ao abrir a calculadora de
# laje protendida); o arquivo mudado é lido de novo
_ALTURAS: dict = {}


def _altura(chave: str) -> float:
    from estructo.desenho import estilos_armacao as ea
    try:
        st = os.stat(ea.ARQUIVO_PADRAO)
        versao = (st.st_mtime_ns, st.st_size)
    except OSError:
        versao = None
    if versao is not None and _ALTURAS.get("versao") != versao:
        _ALTURAS.clear()
        _ALTURAS["versao"] = versao
    altura = _ALTURAS.get(chave) if versao is not None else None
    if altura is None:
        altura = ea.padrao().estilo(chave).altura_mm
        if versao is not None:
            _ALTURAS[chave] = altura
    return altura


def _angulo_legivel(u) -> float:
    """Ângulo do texto ao longo de u, virado para ser lido de baixo ou da direita (−90° < a ≤ 90°)."""
    a = math.atan2(u[1], u[0])
    if a <= -math.pi / 2 + 1e-9 or a > math.pi / 2 + 1e-9:
        a += math.pi
    return (a + math.pi) % (2 * math.pi) - math.pi


def raio_hexagono_mm() -> float:
    """Raio (centro ao vértice, mm no papel) do hexágono do número do detalhe: a altura (√3·R) cabe o número com
    folga de meia altura de texto em cima e embaixo."""
    return 2.0 * _altura("texto.corrente") / math.sqrt(3.0)


SIMBOLO_LINHA_MIN_MM = 1.5       # mais perto que isto da faixa, o hexágono dispensa a linha de chamada


def simbolo_hexagono(cx: float, topo: float, mm: float):
    """Hexágono de lados em cima e embaixo, com o topo no ponto (cx, topo) (m, escala `mm` m por mm de papel)."""
    from estructo.desenho.detalhes_tipicos import Primitiva
    r = raio_hexagono_mm() * mm
    cy = topo - math.sqrt(3.0) / 2.0 * r
    pts = [(cx + r * math.cos(math.radians(60 * k)), cy + r * math.sin(math.radians(60 * k))) for k in range(6)]
    return Primitiva("Polilinha", pts, fechada=True)


def _texto(texto, ponto, angulo, altura):
    from estructo.modelo.elementos import DesenhoPlanta
    return DesenhoPlanta(tipo="Texto", pontos=[ponto], texto=texto, altura_texto=altura, angulo=angulo,
                         fonte=FONTE_FERRO)


# Formato da família (SapataCalc e os apps da família, pedido do Eng. Rodrigo em 12/11/2026 16h45, D-149): vírgula
# decimal, faixa curta "31 N1 C/9,5" do lado de fora com setas e traços nas pontas, chamada completa
# "31 N1 ø 12,5 C/9,5 C=276". O documento escolhe pelo `aplicacao["formato"]` ("familia"); vazio é o do Estructo.
FORMATO_FAMILIA = "familia"


def numero_familia(v: float) -> str:
    """Até uma casa, vírgula decimal, sem zeros à direita: 12,5; 9,5; 10."""
    return f"{round(float(v), 1):g}".replace(".", ",")


def texto_faixa_familia(f: Ferro) -> str:
    fx = faixa_de(f)
    return f"{fx.quantidade} N{f.marca} C/{numero_familia(fx.espacamento * 100)}"


# Formato do escritório (modelo de armação de blocos do Eng. Rodrigo, 14/11/2026, Q.9b): ponto decimal como o TQS, a
# chamada completa "7 N2 ø 6.3 C/20 C=223" e a faixa sem a bitola "7 N2 C/20"; grupos escritos "2x3".
FORMATO_ESCRITORIO = "escritorio"

# Formato do modelo de pilares do escritório (DXF «DET-PILARES», 15/11/2026): o ferro desenha só o eixo (com os arcos
# de `Ferro.arcos`) e a faixa (a linha passando 1,8 mm das pontas e dois círculos concêntricos de 0,25 e 0,12 mm em cada
# ponta); as chamadas e o texto da faixa, palavra por palavra, são da aplicação (`aplicacoes.pilar_detalhe`).
FORMATO_TQS = "tqs"
# Fatia 1 de lajes (21/11/2026): planta de armação de laje no arranjo do exemplo L_3_14/L_3_15 do TQS (uma barra por
# faixa, chamada completa "19 N1 ø 6.3 C/20 C=220" ao lado da barra, a largura da faixa entre parênteses) com a SETA
# ABERTA nas pontas da faixa, como blocos, sapatas e muros (escolha do Eng. Rodrigo, 21/11/2026)
FORMATO_LAJE = "laje"
RECUO_TEXTO_FAIXA_LAJE_MM = 3.5  # a largura da faixa fica fora do título da viga escrito junto da face
FAIXA_TQS_ALEM_MM, FAIXA_TQS_RAIOS_MM = 1.8, (0.25, 0.12)
# círculos do cruzamento faixa × barra na planta de lajes: 1,5× os da ponta de cota (pedido de 22/11/2026)
CRUZAMENTO_LAJE_RAIOS_MM = tuple(1.5 * r for r in FAIXA_TQS_RAIOS_MM)


def _quantidade_escritorio(f: Ferro) -> str:
    fx = faixa_de(f)
    if fx is not None and f.grupos > 1:
        return f"{f.grupos}x{fx.quantidade}"
    if fx is None and f.grupos > 1 and f.quantidade % f.grupos == 0:   # k faixas iguais sem a faixa desenhada:
        return f"{f.grupos}x{f.quantidade // f.grupos}"                 # «2x9 N2» do B10 da 006 (21/11/2026)
    return str(quantidade_total(f))


def texto_faixa_escritorio(f: Ferro) -> str:
    from estructo.desenho.ferros import texto_bitola
    fx = faixa_de(f)
    s = "NERV" if por_nervura(f) else texto_bitola(fx.espacamento * 100)
    return f"{_quantidade_escritorio(f)} N{f.marca} C/{s}"


def barra_real(f: Ferro):
    """A barra do ferro na medida real: o eixo desenhado dividido pela ampliação da vista (P.3i, D-390)."""
    b = barra_de(f)
    k = getattr(f, "ampliacao", 1.0) or 1.0
    if k != 1.0:
        b = dataclasses.replace(b, pontos=tuple((x / k, y / k) for x, y in b.pontos))
    return b


def comprimento_cm(f: Ferro, convencao: str = "externas") -> int:
    """C do ferro em cm inteiros: o declarado pela aplicação (`Ferro.comprimento_cm`) ou o da convenção, com o meio
    centímetro subindo (D-139)."""
    if f.comprimento_cm is not None:
        c = int(f.comprimento_cm)
    else:
        c = math.floor(br.comprimento(barra_real(f), convencao) * 100 + 0.5)
    return com_alternancia(c, getattr(f, "alternancia", 0.0))


def com_alternancia(c_cm: int, fator: float) -> int:
    """Fator de alternância do ferro de laje (D-516, como o TQS: o fator é a fração tirada do comprimento, 0,15 →
    barra de 0,85·C, para acompanhar o diagrama de momentos que não é retangular); 0 = sem alternância. Arredonda
    para cima, a favor da segurança."""
    fator = float(fator or 0.0)
    if fator <= 0.0:
        return int(c_cm)
    if fator >= 1.0:
        raise ValueError("o fator de alternância deve ser menor que 1")
    return int(math.ceil(c_cm * (1.0 - fator) - 1e-9))


def por_nervura(f) -> bool:
    """«Ferro em nervura» da janela da laje (D-516, como o C/NERV do TQS) ou o ferro da nervurada (D-500)."""
    return bool(getattr(f, "por_nervura", False) or getattr(f, "nervura", False))


def texto_chamada(f: Ferro, convencao: str = "externas", formato: str = "") -> str:
    """Chamada do padrão 4.2: "[qtd] N<marca> ø <bitola> C=<cm>"; a quantidade só aparece sem faixa e maior que 1 (com
    faixa ela está no texto da faixa). Comprimento na convenção da D-139, em cm inteiros. No formato da família, a
    chamada completa "qtd N<marca> ø <bitola> [C/<s>] C=<cm>", com vírgula."""
    from estructo.desenho.ferros import texto_bitola
    if f.chamada_so_marca:
        return f"N{f.marca}"
    c = comprimento_cm(f, convencao)
    if formato in (FORMATO_ESCRITORIO, FORMATO_LAJE):
        fx = faixa_de(f)
        s = f" C/{texto_bitola(fx.espacamento * 100)}" if fx is not None else ""
        if fx is None and f.espacamento_chamada:        # sem faixa (distribuição da escada, rotina D-541)
            s = f" C/{texto_bitola(f.espacamento_chamada * 100)}"
        if fx is not None and por_nervura(f):
            s = " C/NERV"
        if f.sem_espacamento:
            s = ""
        cc = "VAR" if getattr(f, "comprimento_variavel", False) else f"{c:d}"
        extra = f" {f.texto_adicional.strip()}" if getattr(f, "texto_adicional", "").strip() else ""
        return f"{_quantidade_escritorio(f)} N{f.marca} ø {texto_bitola(f.bitola)}{s} C={cc}{extra}"
    if formato == FORMATO_FAMILIA:
        fx = faixa_de(f)
        s = f" C/{numero_familia(fx.espacamento * 100)}" if fx is not None else ""
        return f"{quantidade_total(f)} N{f.marca} ø {numero_familia(f.bitola)}{s} C={c:d}"
    qtd = f"{f.quantidade} " if f.faixa is None and f.quantidade > 1 else ""
    s = (f" C/{texto_bitola(f.espacamento_chamada * 100)}" if f.faixa is None and f.espacamento_chamada else "")
    return f"{qtd}N{f.marca} ø {texto_bitola(f.bitola)}{s} C={c:d}"


def contorno_externo(f: Ferro) -> list:
    """Os cantos vivos da face externa do ferro (formato da família, D-157 c, aprovada em 13/11/2026): o eixo deslocado
    de ø/2 para fora, como o croqui do SapataCalc, cotado pelos trechos externos (U 41/292/41 do S1). "Fora" é o lado
    oposto ao da volta do ferro (à direita quando o ferro gira no sentido anti-horário). Ferro reto ou fechado: o eixo."""
    pts = [tuple(p) for p in f.pontos]
    if len(pts) < 3 or f.fechada:
        return pts + ([pts[0]] if f.fechada and len(pts) > 2 else [])
    giro = 0.0
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        giro += (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
    lado = -1.0 if giro > 0 else 1.0               # -1: à direita do sentido do ferro
    d = f.bitola / 2000.0

    def normal(a, b):
        L = math.dist(a, b) or 1.0
        return (-(b[1] - a[1]) / L * lado, (b[0] - a[0]) / L * lado)

    segs = []
    for a, b in zip(pts, pts[1:]):
        n = normal(a, b)
        segs.append(((a[0] + n[0] * d, a[1] + n[1] * d), (b[0] + n[0] * d, b[1] + n[1] * d)))
    saida = [segs[0][0]]
    for (p1, p2), (q1, q2) in zip(segs, segs[1:]):     # canto: interseção das duas retas deslocadas
        r = (p2[0] - p1[0], p2[1] - p1[1])
        s_ = (q2[0] - q1[0], q2[1] - q1[1])
        den = r[0] * s_[1] - r[1] * s_[0]
        if abs(den) < 1e-12:
            saida.append(p2)
            continue
        t = ((q1[0] - p1[0]) * s_[1] - (q1[1] - p1[1]) * s_[0]) / den
        saida.append((p1[0] + t * r[0], p1[1] + t * r[1]))
    saida.append(segs[-1][1])
    return saida


def _cruzamento_faixa_barra(f: Ferro, fx):
    """Ponto em que a linha da faixa cruza um trecho do eixo do ferro (o primeiro que cruza), ou None."""
    a, b = fx.inicio, fx.fim
    for p, q in zip(f.pontos, f.pontos[1:]):
        r = (b[0] - a[0], b[1] - a[1])
        s_ = (q[0] - p[0], q[1] - p[1])
        den = r[0] * s_[1] - r[1] * s_[0]
        if abs(den) < 1e-12:
            continue
        t = ((p[0] - a[0]) * s_[1] - (p[1] - a[1]) * s_[0]) / den
        v = ((p[0] - a[0]) * r[1] - (p[1] - a[1]) * r[0]) / den
        if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= v <= 1 + 1e-9:
            return (a[0] + t * r[0], a[1] + t * r[1])
    return None


def recuo_texto_faixa_laje_mm(f: Ferro) -> float:
    """Da ponta direita (no sentido de leitura) da faixa de laje até o fim do texto «(L)», mm de papel."""
    return SETA_FAIXA_MM + AFASTAMENTO_TEXTO_LAJE_MM + RECUO_TEXTO_FAIXA_LAJE_MM + float(f.recuo_texto_faixa_mm or 0.0)


def _textos_laje(f: Ferro, mm: float) -> list:
    """Planta de lajes (L_3_14/L_3_15 do TQS; pedido do Eng. Rodrigo, 21/11/2026: «sobre a laje, o texto fica alinhado
    com o ferro»): chamada paralela ao trecho reto e centrada nele, do lado oposto às dobras, em uma linha quando cabe
    no trecho reto e em duas («15 N1 ø 5» / «C/19 C=72») quando o ferro é curto; o comprimento do trecho reto do outro lado e o de cada dobra junto da ponta."""
    from estructo.desenho.fonte_romans import largura_do_texto
    pts = [tuple(p) for p in f.pontos]
    comp = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    i = max(range(len(comp)), key=lambda k: (comp[k], -abs(k - (len(comp) - 1) / 2)))
    a, b = pts[i], pts[i + 1]
    ang = _angulo_legivel(_unit(a, b))
    u = (math.cos(ang), math.sin(ang))
    nrm = (-u[1], u[0])
    meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    if f.meio_chamada is not None:
        meio = tuple(f.meio_chamada)
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    fora = 1.0 if (meio[0] - cx) * nrm[0] + (meio[1] - cy) * nrm[1] >= -1e-9 else -1.0
    if getattr(f, "lado_chamada_laje", 0.0):
        fora = math.copysign(1.0, f.lado_chamada_laje)
    alt = _altura("texto.corrente")
    af, ent = AFASTAMENTO_TEXTO_LAJE_MM, 1.6 * alt     # entrelinha

    def em(base_mm, ponto=meio, ao_longo=0.0):
        return (ponto[0] + nrm[0] * base_mm * mm + u[0] * ao_longo,
                ponto[1] + nrm[1] * base_mm * mm + u[1] * ao_longo)

    cham = texto_chamada(f, formato=FORMATO_LAJE)
    k = cham.find(" C/") if " C/" in cham else cham.find(" C=")
    externa = getattr(f, "chamada_externa", None)
    if externa is not None:
        w = largura_do_texto(cham, alt) * mm
        # o ponto de inserção do texto da planta de lajes é o meio da base
        ang_e = getattr(f, "angulo_chamada_externa", 0.0)
        d_ = (0.5 - getattr(f, "alinhamento_chamada_externa", 0.5)) * w
        saida = [_texto(cham, (float(externa[0]) + math.cos(ang_e) * d_, float(externa[1]) + math.sin(ang_e) * d_),
                        ang_e, alt)]
        cham = ""
    # uma linha se a chamada cabe no trecho reto; quebrada em duas se o ferro é curto (pedido de 21/11/2026)
    livre = comp[i] if f.vao_chamada is None else f.vao_chamada
    if f.chamada_uma_linha or largura_do_texto(cham, alt) * mm <= livre or k <= 0:
        l1, l2 = cham, ""
    else:
        l1, l2 = cham[:k], cham[k + 1:]
    saida = saida if externa is not None else []
    meio_reta = meio
    larg_cham = largura_do_texto(l1, alt) * mm
    dobras = [j for j in (0, len(comp) - 1) if j != i and comp[j] > 1e-9]
    if f.chamada_uma_linha and not l2 and larg_cham > comp[i] and len(dobras) == 1:
        # ferro curto com dobra só na viga (negativo de borda): a chamada começa na ponta da viga e corre para dentro
        # da laje, como na prancha 016 do escritório («22 N2 φ 6.3 C/15 C=120» sobre a barra de 108; D-960)
        pv, po = (a, b) if dobras[0] < i else (b, a)
        d = math.dist(pv, po)
        meio = (pv[0] + (po[0] - pv[0]) / d * larg_cham / 2, pv[1] + (po[1] - pv[1]) / d * larg_cham / 2)
    if fora > 0:            # acima do ferro (no sentido de leitura): a última linha junto da barra
        bases = ((l1, af + ent), (l2, af)) if l2 else ((l1, af),)
        base_reta = -(af + alt)
    else:
        bases = ((l1, -(af + alt)), (l2, -(af + alt + ent)))
        base_reta = af
    saida += [_texto(t, em(y, meio), ang, alt) for t, y in bases if t]
    if f.chamada_so_marca:                  # só a posição, paralela à barra (reforço do shaft, 22/11/2026 13h39)
        return saida
    if not getattr(f, "medidas_na_planta", True):
        return saida
    if len(comp) == 1:                      # barra reta: o C= já é o comprimento (prancha 016 do escritório, D-960)
        return saida
    if f.comprimento_cm is None and not f.fechada:      # sem C declarado, as medidas são pelas faces externas, como o C (D-139)
        from estructo.desenho.forma_ferro import trechos
        cotas = [math.floor(t.medida_cm + 0.5 + 1e-6) for t in trechos(f)]
    else:
        cotas = [round(c * 100) for c in comp]
    saida.append(_texto(f"{cotas[i]:d}",
                        em(base_reta, tuple(f.meio_reta) if f.meio_reta is not None else meio_reta), ang, alt))
    # dobras: o comprimento além da ponta, no meio da dobra; L.10n5 (borda livre, D-504): a dobra e o retorno para
    # dentro, cada um com o seu comprimento; o retorno (paralelo ao trecho reto) leva o texto do lado de fora dele
    for j in range(len(comp)):
        if j == i or comp[j] < 1e-9:
            continue
        p0, p1 = pts[j], pts[j + 1]
        md = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
        t = f"{cotas[j]:d}"
        uj = _unit(p0, p1)
        if abs(uj[0] * u[1] - uj[1] * u[0]) < 1e-6:          # paralelo ao trecho reto: o retorno
            lado_n = 1.0 if (md[0] - meio_reta[0]) * nrm[0] + (md[1] - meio_reta[1]) * nrm[1] > 0 else -1.0
            lado_n *= -1.0 if getattr(f, "lado_texto_retorno", 1.0) < 0 else 1.0
            fr = float(getattr(f, "fracao_texto_retorno", 0.5))
            pr = (p0[0] + fr * (p1[0] - p0[0]), p0[1] + fr * (p1[1] - p0[1]))
            saida.append(_texto(t, em(af if lado_n > 0 else -(af + alt), pr), ang, alt))
            continue
        lado = 1.0 if (md[0] - meio_reta[0]) * u[0] + (md[1] - meio_reta[1]) * u[1] > 0 else -1.0
        if f.textos_das_dobras and str(j) in f.textos_das_dobras:
            fr, sentido = f.textos_das_dobras[str(j)]
            md, lado = (p0[0] + fr * (p1[0] - p0[0]), p0[1] + fr * (p1[1] - p0[1])), lado * sentido
        dx = lado * (af + largura_do_texto(t, alt) / 2) * mm
        saida.append(_texto(t, em(-alt / 2, md, dx), ang, alt))
    return saida


def formato_dos_ferros(doc) -> str:
    """O formato de desenho dos ferros do documento: `aplicacao["formato_ferros"]` quando o documento tem um formato
    próprio que não é o dos ferros (a planta de montagem da treliçada desenha as barras das nervuras como a planta de
    lajes, S.5), senão `aplicacao["formato"]`."""
    ap = doc.aplicacao or {}
    return ap.get("formato_ferros", ap.get("formato", ""))


ESTRIBO_MAX_TRECHOS_COTADOS = 8        # mais trechos que isso é o círculo do estribo circular: nenhum se cota


def _medidas_do_estribo(pts, trechos) -> list:
    """No croqui do estribo só as duas medidas externas, como no detalhe do pilar (`pilar_detalhe`: o lado comprido
    em cima e o curto ao longo da perna): o trecho mais longo e o mais longo que não lhe é paralelo (mais de 30°);
    no estribo circular, nenhuma (pedido do Eng. Rodrigo, 27/11/2026: o estribo novo nasce com a descrição)."""
    if not trechos or len(trechos) > ESTRIBO_MAX_TRECHOS_COTADOS:
        return []

    def direcao(t):
        a, b = pts[t.indice], pts[(t.indice + 1) % len(pts)]
        return math.atan2(b[1] - a[1], b[0] - a[0])
    maior = max(trechos, key=lambda t: t.medida_cm)
    a0 = direcao(maior)
    outros = [t for t in trechos if abs(math.sin(direcao(t) - a0)) > math.sin(math.radians(30.0))]
    return [maior] + ([max(outros, key=lambda t: t.medida_cm)] if outros else [])


def textos_das_cotas(f: Ferro, escala: float) -> list:
    """A medida externa de cada trecho (cm inteiros, meio cm para cima, D-139) do lado de fora da forma, paralela ao
    trecho, como os croquis da prancha; os trechos do gancho no eixo não se cotam."""
    from estructo.desenho import forma_ferro as ff
    mm = escala / 1000.0
    altura = _altura("texto.corrente")
    pts = f.pontos
    if len(pts) < 3:
        return []
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    trechos = [t for t in ff.trechos(f) if not t.gancho]
    if f.tipo == "estribo":
        trechos = _medidas_do_estribo(pts, trechos)
    saida = []
    for t in trechos:
        a, b = pts[t.indice], pts[(t.indice + 1) % len(pts)]
        ang = _angulo_legivel(_unit(a, b))
        nrm = (-math.sin(ang), math.cos(ang))
        meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        if (meio[0] - cx) * nrm[0] + (meio[1] - cy) * nrm[1] >= -1e-9:
            d = AFASTAMENTO_TEXTO_MM * mm
        else:
            d = -(AFASTAMENTO_TEXTO_MM + altura) * mm
        saida.append(_texto(f"{math.floor(t.medida_cm + 0.5 + 1e-6):d}", (meio[0] + nrm[0] * d, meio[1] + nrm[1] * d), ang,
                            altura))
    return saida


def _nao_cabe(texto: str, altura: float, a, b, mm: float) -> bool:
    from estructo.desenho.fonte_romans import largura_do_texto
    return largura_do_texto(texto, altura) * mm > math.dist(a, b)


def representacao(f: Ferro, escala: float, formato: str = "") -> Representacao:
    """O que se desenha do ferro na escala 1:`escala`: eixo com as dobras, a faixa (linha, marcadores e o texto
    "n N ø C/s" ao longo dela) e a chamada no meio do trecho reto mais longo, acima dele. Textos em mm de papel."""
    from estructo.desenho.detalhes_tipicos import Primitiva
    if f.so_relacao:                            # Q.9g2: só na relação, o desenho é o do app da família
        return Representacao([], [], [])
    if f.cotas_trechos:
        # as medidas por fora da forma e a chamada numa linha do lado de dentro do trecho mais longo (não se cruzam)
        mm = escala / 1000.0
        altura = _altura("texto.corrente")
        chamada = None
        if len(f.pontos) >= 2:
            a, b = max(zip(f.pontos, f.pontos[1:]), key=lambda ab: math.dist(*ab))
            cy = sum(p[1] for p in f.pontos) / len(f.pontos)
            meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if cy <= meio[1] + 1e-12 or len(f.pontos) < 3:          # dentro é para baixo (ou barra reta: embaixo)
                chamada = (meio[0], meio[1] - (AFASTAMENTO_TEXTO_MM + altura) * mm)
            else:
                chamada = (meio[0], meio[1] + (AFASTAMENTO_TEXTO_MM + altura) * mm)
        extra = {}
        cotas = textos_das_cotas(f, escala)
        em_pe = len(f.pontos) >= 2 and abs(b[1] - a[1]) > abs(b[0] - a[0])
        if len(f.pontos) >= 2 and (f.tipo in ("estribo", "grampo")
                                   or len(f.pontos) > 2 and not em_pe and _nao_cabe(texto_chamada(f, formato=FORMATO_ESCRITORIO), altura, a, b, mm)):
            # a barra dobrada mais curta que a chamada (TK.4d: ela cruzava a dobra e a medida), o
            # estribo e o grampo: a chamada embaixo do croqui e da medida de baixo, centrada, sem cruzar as pernas
            # nem os ganchos (como no detalhe do pilar)
            xs, ys = [p[0] for p in f.pontos], [p[1] for p in f.pontos]
            base = min([min(ys)] + [float(t.pontos[0][1]) for t in cotas])
            chamada = ((min(xs) + max(xs)) / 2, base - (AFASTAMENTO_TEXTO_MM + altura) * mm)
        elif em_pe:
            # trecho mais longo em pé (barra do pilar): a chamada ao longo dele, lendo de baixo para cima, do lado
            # esquerdo, como a do detalhe (pedido do Eng. Rodrigo, 24/11/2026: «o quebrar ferro está mudando a
            # orientação do texto»)
            segs = list(zip(f.pontos, f.pontos[1:]))
            extra = {"chamada": None, "chamada_abaixo_mm": -AFASTAMENTO_TEXTO_MM,
                     "chamada_trecho": max(range(len(segs)), key=lambda i: math.dist(*segs[i]))}
        kw = {"cotas_trechos": False, "chamada": chamada, "chamada_uma_linha": True}
        kw.update(extra)
        rep = representacao(dataclasses.replace(f, **kw), escala, FORMATO_ESCRITORIO)
        return Representacao(rep.eixo, rep.faixa, cotas + [t for t in rep.textos])
    mm = escala / 1000.0
    familia = formato == FORMATO_FAMILIA
    # formato da família: cantos vivos, como o croqui do app (D-157 c, aprovada em 13/11/2026); o comprimento não muda
    if familia:
        cantos = contorno_externo(f)
        eixo = [Primitiva("Linha", [a, b]) for a, b in zip(cantos, cantos[1:])]
    else:
        eixo = eixo_desenhado(f)
    if not f.forma_desenhada:
        eixo = []
    faixa, textos = [], []
    fx = faixa_de(f)
    if formato == FORMATO_TQS:
        if fx is not None and f.faixa_desenhada:
            u = _unit(fx.inicio, fx.fim) if fx.comprimento > 1e-9 else (0.0, 1.0)
            a = FAIXA_TQS_ALEM_MM * mm
            faixa.append(Primitiva("Linha", [(fx.inicio[0] - u[0] * a, fx.inicio[1] - u[1] * a),
                                             (fx.fim[0] + u[0] * a, fx.fim[1] + u[1] * a)]))
            for p in (fx.inicio, fx.fim):
                for r in FAIXA_TQS_RAIOS_MM:
                    faixa.append(Primitiva("Círculo", [p], raio=r * mm))
        return Representacao(eixo, faixa, textos)
    if formato == FORMATO_LAJE and fx is not None and f.faixa_desenhada:
        faixa.append(Primitiva("Linha", [fx.inicio, fx.fim]))
        u = _unit(fx.inicio, fx.fim) if fx.comprimento > 1e-9 else (1.0, 0.0)
        for p, sg in ((fx.fim, 1.0), (fx.inicio, -1.0)):       # a seta aberta alongada de blocos/sapatas/muros
            faixa += [Primitiva("Linha", list(r)) for r in seta_aberta(p, (u[0] * sg, u[1] * sg), mm)]
        # no cruzamento da faixa com o trecho reto da barra, os dois círculos concêntricos das pontas de cota do TQS
        # (pedido de 22/11/2026)
        cruz = _cruzamento_faixa_barra(f, fx)
        if cruz is not None:
            faixa += [Primitiva("Círculo", [cruz], raio=r * mm) for r in CRUZAMENTO_LAJE_RAIOS_MM]
        ang = _angulo_legivel(u)
        nrm = (-math.sin(ang), math.cos(ang))
        # a largura junto da ponta direita da faixa no sentido de leitura, acima da linha (pedido de 21/11/2026); a
        # faixa de estribos das nervuras (D-501) não leva a largura: a chamada já dá quantidade e espaçamento
        from estructo.desenho.fonte_romans import largura_do_texto
        texto = f"({round(fx.comprimento * 100):d})"
        alt = _altura("texto.faixa")
        lx = (math.cos(ang), math.sin(ang))
        ponta = max((fx.inicio, fx.fim), key=lambda p: p[0] * lx[0] + p[1] * lx[1])
        # recuo além da seta: a faixa do título da viga ao lado da face (2 mm de texto + folga)
        recuo = (recuo_texto_faixa_laje_mm(f) + largura_do_texto(texto, alt) / 2) * mm
        afs = AFASTAMENTO_TEXTO_LAJE_MM if getattr(f, "lado_texto_faixa", 1.0) >= 0 else -(AFASTAMENTO_TEXTO_LAJE_MM + alt)
        meio = (ponta[0] - lx[0] * recuo + nrm[0] * afs * mm,
                ponta[1] - lx[1] * recuo + nrm[1] * afs * mm)
        if not e_estribo(f) and fx.comprimento >= 0.005 and f.largura_da_faixa_na_planta:       # uma barra só: sem o «(0)», que não diz nada (D-2558)
            textos.append(_texto(texto, meio, ang, alt))
    elif fx is not None and f.faixa_desenhada:
        faixa.append(Primitiva("Linha", [fx.inicio, fx.fim]))
        u = _unit(fx.inicio, fx.fim) if fx.comprimento > 1e-9 else (1.0, 0.0)
        ang = _angulo_legivel(u)
        nrm = (-math.sin(ang), math.cos(ang))
        if familia:
            # SapataCalc `armacao._distribuicao` e `cad.seta`: seta aberta (0,6 t, ±155°) e traço de 1,2 t para o lado
            # do desenho e 0,4 t para o do texto em cada ponta; o texto do lado de fora, com o topo a 0,5 t (t = 2 mm)
            for p, sg in ((fx.fim, 1.0), (fx.inicio, -1.0)):
                ux, uy = u[0] * sg, u[1] * sg
                for a in (math.radians(155.0), math.radians(-155.0)):
                    vx, vy = ux * math.cos(a) - uy * math.sin(a), ux * math.sin(a) + uy * math.cos(a)
                    faixa.append(Primitiva("Linha", [p, (p[0] + SETA_FAMILIA_MM * mm * vx,
                                                         p[1] + SETA_FAMILIA_MM * mm * vy)]))
                faixa.append(Primitiva("Linha", [(p[0] + nrm[0] * 2.4 * mm, p[1] + nrm[1] * 2.4 * mm),
                                                 (p[0] - nrm[0] * 0.8 * mm, p[1] - nrm[1] * 0.8 * mm)]))
            altura = _altura("texto.faixa")
            d = -(AFASTAMENTO_TEXTO_MM + altura) * mm
            meio = ((fx.inicio[0] + fx.fim[0]) / 2 + nrm[0] * d, (fx.inicio[1] + fx.fim[1]) / 2 + nrm[1] * d)
            textos.append(_texto(texto_faixa_familia(f), meio, ang, altura))
        else:
            for p, sg in ((fx.inicio, -1.0), (fx.fim, 1.0)):
                if formato == FORMATO_ESCRITORIO and f.ponta_faixa == "seta":
                    faixa += [Primitiva("Linha", list(r)) for r in seta_aberta(p, (u[0] * sg, u[1] * sg), mm)]
                elif formato == FORMATO_ESCRITORIO:   # tique inclinado, como as cotas (pedido de 15/11/2026 13h10)
                    faixa.append(Primitiva("Linha", list(tique(p, u, mm))))
                else:
                    faixa.append(Primitiva("Círculo", [p], raio=RAIO_MARCADOR_MM * mm))
            meio = ((fx.inicio[0] + fx.fim[0]) / 2 + nrm[0] * AFASTAMENTO_TEXTO_MM * mm,
                    (fx.inicio[1] + fx.fim[1]) / 2 + nrm[1] * AFASTAMENTO_TEXTO_MM * mm)
            texto = texto_faixa_escritorio(f) if formato == FORMATO_ESCRITORIO else ds.texto_faixa(fx, f.marca, f.bitola)
            textos.append(_texto(texto, meio, ang, _altura("texto.faixa")))
    retas = [p for p in eixo if p.tipo == "Linha"]
    # planta de lajes: a chamada com lado imposto (`chamada_abaixo_mm`, barras da borda livre, L.10n5) vai pelo ramo
    # geral, numa linha e sem o comprimento repetido
    if formato == FORMATO_LAJE and f.chamada is None and f.chamada_abaixo_mm is None and len(f.pontos) >= 2:
        textos += _textos_laje(f, mm)
        if getattr(f, "chamada_externa", None) is not None:
            # a linha de chamada: da chamada de fora da laje até a ponta mais perto do trecho reto (L.10n5)
            pts = [tuple(map(float, p)) for p in f.pontos]
            i = max(range(len(pts) - 1), key=lambda k: math.dist(pts[k], pts[k + 1]))
            ex, ey = map(float, f.chamada_externa)
            alvo = min((pts[i], pts[i + 1]), key=lambda q: math.dist(q, (ex, ey)))
            alt = _altura("texto.corrente")
            ax = getattr(f, "alinhamento_chamada_externa", 0.5)
            ang_e = getattr(f, "angulo_chamada_externa", 0.0)
            ut, nt = (math.cos(ang_e), math.sin(ang_e)), (-math.sin(ang_e), math.cos(ang_e))
            if ax == 0.5:
                ini = (ex, ey - 0.5 * mm) if ey > alvo[1] else (ex, ey + (alt + 0.5) * mm)
            else:
                sg = 0.5 if ax == 1 else -0.5
                ini = (ex + (ut[0] * sg + nt[0] * alt / 2) * mm, ey + (ut[1] * sg + nt[1] * alt / 2) * mm)
            faixa.append(Primitiva("Linha", [ini, alvo]))
        return Representacao(eixo, faixa, textos)
    if f.chamada is not None and f.simbolo_detalhe:
        textos.append(_texto(str(f.simbolo_detalhe), (0.0, 0.0), 0.0, _altura("texto.corrente")))
        cx, cy = f.chamada
        faixa.append(simbolo_hexagono(cx, cy, mm))
        r = raio_hexagono_mm() * mm
        textos[-1].pontos = [(cx, cy - math.sqrt(3.0) / 2.0 * r - _altura("texto.corrente") * mm / 2.0)]
        if f.simbolo_com_linha and f.faixa is not None:
            alvo, centro = meio_da_faixa(f), (cx, cy - math.sqrt(3.0) / 2.0 * r)
            dist = math.dist(alvo, centro)
            if dist > r + SIMBOLO_LINHA_MIN_MM * mm:
                # a linha sai da borda do hexágono (apótema sobre o cosseno do desvio até o meio do lado)
                desvio = math.atan2(alvo[1] - centro[1], alvo[0] - centro[0]) % (math.pi / 3) - math.pi / 6
                borda = math.sqrt(3.0) / 2.0 * r / math.cos(desvio)
                faixa.append(Primitiva("Linha", [tuple(c + (a - c) * borda / dist for a, c in zip(alvo, centro)), alvo]))
    elif f.chamada is not None:
        altura = _altura("texto.corrente")
        cham = texto_chamada(f, formato=formato)
        k = cham.find(" C/") if " C/" in cham and not f.chamada_quebra_no_comprimento else cham.find(" C=")
        linhas = [cham[:k], cham[k + 1:]] if k > 0 and not f.chamada_uma_linha else [cham]
        x, y = f.chamada
        for i, t in enumerate(linhas):
            textos.append(_texto(t, (x, y - (i + 1) * altura * mm - i * 0.6 * altura * mm), 0.0, altura))
    elif f.chamada_abaixo_mm is not None and len(f.pontos) >= 2:
        segs = list(zip(f.pontos, f.pontos[1:]))
        k = f.chamada_trecho if f.chamada_trecho is not None and 0 <= f.chamada_trecho < len(segs) else \
            max(range(len(segs)), key=lambda i: math.dist(*segs[i]))
        a, b = segs[k]
        ang = _angulo_legivel(_unit(a, b))
        d = f.chamada_abaixo_mm * mm
        cham = texto_chamada(f, formato=formato)
        k = cham.find(" C=")
        alt = _altura("texto.corrente")
        if getattr(f, "chamada_lado_duas_linhas", False) and k > 0:
            # L.7c4 (reforço do furo): duas linhas («3 N7 ø 10» / «C=160») do lado imposto, a de cima junto da barra
            # quando abaixo dela e a de baixo junto quando acima
            linhas = [cham[:k], cham[k + 1:]]
            passo = 1.6 * alt * mm
            bases = [d, d + passo] if d > 0 else [d - passo, d]
        else:
            linhas, bases = [cham], [d]
        # onde a chamada fica ao longo do trecho (fração a partir da ponta de coordenada menor; 0,5 = no meio)
        fr = getattr(f, "chamada_fracao", 0.5)
        lo_, hi_ = (a, b) if (a[0], a[1]) <= (b[0], b[1]) else (b, a)
        cx_, cy_ = lo_[0] + fr * (hi_[0] - lo_[0]), lo_[1] + fr * (hi_[1] - lo_[1])
        for t, dd_ in zip(linhas, bases):
            ponto = (cx_ + math.sin(ang) * dd_, cy_ - math.cos(ang) * dd_)
            textos.append(_texto(t, ponto, ang, alt))
        # P.12d6f (07/12/2026): o reforço do furo cuja chamada não cabe junto da barra (entre os tocos e o reforço da
        # outra direção) vai mais longe, com linha de chamada da barra até o texto
        perto = (d / mm - alt) if d > 0 else -d / mm            # papel entre a barra e o texto mais perto
        if getattr(f, "chamada_lado_duas_linhas", False) and perto > LINHA_DE_CHAMADA_REFORCO_MIN_MM:
            sinal = -1.0 if d > 0 else 1.0                       # para o lado do texto, na normal de leitura
            nx_, ny_ = -math.sin(ang) * sinal, math.cos(ang) * sinal
            fim = (perto - 0.5) * mm
            faixa.append(Primitiva("Linha", [(cx_, cy_), (cx_ + nx_ * fim, cy_ + ny_ * fim)]))
    elif retas:
        # a chamada fica no meio do trecho reto mais longo, do lado de fora do ferro: o lado oposto ao centro dos
        # vértices (ganchos, dobras, interior do estribo); na barra reta, acima
        # trechos que diferem menos de um ø empatam (medidos entre os vértices do ferro, sem o desconto das dobras; no
        # U de reta igual à perna a chamada ficava na perna, P.6a4c): entre os empatados, o mais perto do meio do ferro
        if len(retas) == len(f.pontos) - 1:
            comp = [math.dist(a, b) for a, b in zip(f.pontos, f.pontos[1:])]
        else:
            comp = [math.dist(*p.pontos) for p in retas]
        empate = [k for k, c in enumerate(comp) if c >= max(comp) - f.bitola / 1000 - 1e-12]
        maior = retas[min(empate, key=lambda k: abs(k - (len(retas) - 1) / 2))]
        a, b = maior.pontos
        ang = _angulo_legivel(_unit(a, b))
        nrm = (-math.sin(ang), math.cos(ang))
        meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        if f.meio_chamada is not None:
            # o ponto do trecho em que a chamada se centra, posto pela aplicação (barra em pé do pilar que passa do
            # topo: a chamada sai da linha do nível, 07/12/2026); projetado no trecho para não sair dele
            ux, uy = _unit(a, b)
            t = (float(f.meio_chamada[0]) - a[0]) * ux + (float(f.meio_chamada[1]) - a[1]) * uy
            t = min(max(t, 0.0), math.dist(a, b))
            meio = (a[0] + ux * t, a[1] + uy * t)
        cx = sum(p[0] for p in f.pontos) / len(f.pontos)
        cy = sum(p[1] for p in f.pontos) / len(f.pontos)
        altura = _altura("texto.corrente")
        if (meio[0] - cx) * nrm[0] + (meio[1] - cy) * nrm[1] >= -1e-9:
            d = AFASTAMENTO_TEXTO_MM * mm
        else:                                   # do outro lado: a base do texto desce a altura dele
            d = -(AFASTAMENTO_TEXTO_MM + altura) * mm
        ponto = (meio[0] + nrm[0] * d, meio[1] + nrm[1] * d)
        textos.append(_texto(texto_chamada(f, formato=formato), ponto, ang, altura))
    return Representacao(eixo, faixa, textos)
