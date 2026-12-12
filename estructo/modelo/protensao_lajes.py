"""Lajes protendidas: RPU e RTE do pavimento (LP.1a, frente «Lajes protendidas», 05/12/2026). Sem Qt.

Pedido do Eng. Rodrigo (05/12/2026): o editor de lajes protendidas é igual ao do TQS (EAGLPRO) e fica vinculado ao
pavimento; RPU e RTE são lançadas só nesse editor, nunca no modelador. Este módulo é o domínio desses objetos: os
dados (como a janela «Dados de RPUs a inserir» do TQS: largura, espaçamento de borda, alinhamento e ancoragem), a
geometria em planta, o espaçamento dos cabos e a verificação de consistência. As listas ficam no `Pavimento`
(`rpus`, `rtes`) e toda alteração passa pelos comandos de domínio (`estructo.modelo.comandos`), com desfazer.

Unidades internas: m e graus. Referência de funcionamento: especificação do EAGLPRO levantada no TQS V26
(`lajes-protendidas/ESPECIFICACAO-EAGLPRO.md` na pasta do projeto), parafraseada.

- RPU (região de protensão uniforme): faixa de largura constante ao longo de uma linha de referência (polilinha), em
  que os cabos são iguais em número, traçado e força. A direção dos cabos é a da linha.
- RTE (região de transferência de esforços): polígono de onde se extraem os esforços para uma ou mais RPUs, com o
  ângulo de projeção e a divisão dos esforços em % (soma 100 %).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Sequence

from estructo.geometria import poligonos as pg
from estructo.modelo.elementos import _novo_id

Ponto = tuple[float, float]

# janela «Dados de RPUs a inserir» do TQS (abas Geometria, Inserção, Ancoragem)
ALINHAMENTOS = ("Esquerda", "Central", "Direita")
BORDAS = ("1/2", "Inteiro")
ANCORAGENS = ("Ativa à esquerda", "Ativa à direita", "Duplamente ativa", "Alternada")
DIRECOES = ("Principal", "Secundária")
FATOR_BORDA = {"1/2": 0.5, "Inteiro": 1.0}
TOLERANCIA_SOMA = 0.01     # % na soma da divisão de esforços de uma RTE


@dataclass
class RegiaoProtensaoUniforme:
    """RPU do pavimento. `pontos` é a linha de referência (m), no sentido do início (ponta «esquerda» da ancoragem)
    para o fim (ponta «direita»). `alinhamento` diz de que lado da linha fica a faixa (hipótese D-1150: «Esquerda» =
    faixa à esquerda da linha no sentido do traçado; «Central» = linha no eixo). `borda_esquerda`/`borda_direita` =
    distância do cabo de canto à borda lateral, meio espaçamento ou um espaçamento inteiro, como no TQS.
    `numero_cabos` = 0 deixa o número para o pré-dimensionamento (LP.3); `hiperestatico_calculado` é marcado pelo
    cálculo do hiperestático (LP.4) e volta a falso quando a RPU muda."""
    nome: str = "RPU 1"
    id: str = field(default_factory=_novo_id)
    pontos: list[tuple[float, float]] = field(default_factory=list)
    largura: float = 1.0
    alinhamento: str = "Central"
    borda_esquerda: str = "1/2"
    borda_direita: str = "1/2"
    ancoragem: str = "Ativa à esquerda"
    direcao: str = "Principal"
    numero_cabos: int = 0
    cordoalhas_por_cabo: int = 1
    bitola: float = 12.7                 # mm, diâmetro nominal da cordoalha
    perda_estimada: float = 0.15         # fração, perdas DIFERIDAS estimadas sobre a força depois do atrito e da
                                         # acomodação (padrão do TQS: 15 %; D-1271)
    cobrimento_superior: float = 0.035   # m, Cp,s (centro do cabo à face superior; padrão do TQS: 3,5 cm)
    cobrimento_inferior: float = 0.035   # m, Cp,i
    hiperestatico_calculado: bool = False
    # LP.3c: perfil do cabo editado no modo Elevação, (x cm, z cm do fundo mais baixo, θ graus); vazio = pelos critérios
    perfil: list[tuple[float, float, float]] = field(default_factory=list)
    # LP.3c2: «Altura da laje na RPU» por faixa, (s0 m, s1 m, h m) a partir do início da linha (vazio = a das lajes)
    alturas: list[tuple[float, float, float]] = field(default_factory=list)
    # LP.3c2: «Editar diagramas» (alterar ponto, escalar ponto, redução de momentos negativos), na ordem em que foram
    # feitas: {"tipo", "s", "valor", "combinacao"} (ver `estructo.lajes.diagramas_rpu`)
    edicoes_diagrama: list[dict] = field(default_factory=list)
    # LP.3c2: estado do «Detalhar todas» (`estructo.lajes.detalhar_rpus`): assinatura dos dados, critérios do projeto da
    # RPU, número de cabos e perfil preservados; vazio = RPU ainda não detalhada
    detalhe: dict = field(default_factory=dict)
    # LP.4: «Calcular hiperestático» (`estructo.lajes.hiperestatico`): {"s": [m], "m1": [kN·m/m], "p": kN/m, "n", "data"};
    # vale na grelha só com `hiperestatico_calculado`
    hiperestatico: dict = field(default_factory=dict)
    # RPU já aberta e fechada no modo Elevação: no EAGLPRO a RPU nasce verde e fica azul depois de editada (duplo
    # clique, elevação e volta à planta; Eng. Rodrigo, 06/12/2026 21h05 UTC). Ver `rpu_editada`.
    editada: bool = False
    descricao: str = ""
    revisao: int = 0
    # VI.10b3e (D-1664): a força que o TQS (EAGLPRO) gravou na RPU importada: {"p": P∞ por cabo do painel (kN),
    # "x": [m], "pinf": [P∞(x) por cabo, kN], "assinatura": da geometria e dos cabos}; vale só enquanto a assinatura
    # confere (`forca_do_tqs`); vazio = a força pelos critérios (D-1271)
    forca_tqs: dict = field(default_factory=dict)


@dataclass
class RegiaoTransferenciaEsforcos:
    """RTE do pavimento: `contorno` (polígono, m), `angulo_projecao` (graus: giro da linha de corte em relação à
    perpendicular à RPU; 0 = corte perpendicular à RPU, hipótese D-1152) e `divisao` {id da RPU: % dos esforços},
    que soma 100."""
    nome: str = "RTE 1"
    id: str = field(default_factory=_novo_id)
    contorno: list[tuple[float, float]] = field(default_factory=list)
    angulo_projecao: float = 0.0
    divisao: dict[str, float] = field(default_factory=dict)
    descricao: str = ""
    revisao: int = 0


# --- geometria ---------------------------------------------------------------------------------
def assinatura_da_forca(rpu: RegiaoProtensaoUniforme) -> str:
    """VI.10b3e: resumo do que muda a força ao longo do cabo (eixo, largura, perfil, ancoragem e cordoalhas)."""
    import hashlib
    import json
    dados = [rpu.pontos, rpu.largura, rpu.perfil, rpu.ancoragem, rpu.cordoalhas_por_cabo, rpu.bitola, rpu.numero_cabos]
    return hashlib.sha256(json.dumps(dados, default=str).encode()).hexdigest()[:16]


def forca_do_tqs(rpu: RegiaoProtensaoUniforme) -> dict | None:
    """VI.10b3e (D-1664): a força gravada pelo TQS na importação, se a RPU não mudou desde então (eixo, largura,
    perfil, ancoragem, cordoalhas ou cabos); senão None e a força volta aos critérios."""
    f = getattr(rpu, "forca_tqs", None) or {}
    if not f or f.get("assinatura") != assinatura_da_forca(rpu):
        return None
    return f


def comprimento(rpu: RegiaoProtensaoUniforme) -> float:
    """Comprimento da RPU ao longo da linha de referência (m)."""
    return pg.comprimento(rpu.pontos) if len(rpu.pontos) >= 2 else 0.0


def deslocamentos_laterais(rpu: RegiaoProtensaoUniforme) -> tuple[float, float]:
    """(esquerda, direita) da faixa em relação à linha, em m, positivos para a esquerda do sentido do traçado.
    Central: (+L/2, −L/2); Esquerda: (+L, 0); Direita: (0, −L) (hipótese D-1150)."""
    largura = float(rpu.largura)
    if rpu.alinhamento == "Esquerda":
        return largura, 0.0
    if rpu.alinhamento == "Direita":
        return 0.0, -largura
    return largura / 2.0, -largura / 2.0


def _normal_esquerda(a: Ponto, b: Ponto) -> Ponto:
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy)
    return (-dy / n, dx / n)


def polilinha_deslocada(pontos: Sequence[Ponto], d: float) -> list[Ponto]:
    """Polilinha paralela à dada, a `d` (m) para a esquerda do sentido do traçado (negativo = direita), com os
    cantos em esquadria (interseção das retas deslocadas)."""
    pts = [(float(x), float(y)) for x, y in pontos]
    if len(pts) < 2 or d == 0.0:
        return pts
    normais = [_normal_esquerda(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    saida = [(pts[0][0] + d * normais[0][0], pts[0][1] + d * normais[0][1])]
    for i in range(1, len(pts) - 1):
        n1, n2 = normais[i - 1], normais[i]
        soma = (n1[0] + n2[0], n1[1] + n2[1])
        cos_meio = math.hypot(*soma) / 2.0          # cosseno da metade do ângulo entre as normais
        if cos_meio < 1e-9:                          # volta de 180°: sem esquadria definida
            saida.append((pts[i][0] + d * n1[0], pts[i][1] + d * n1[1]))
            continue
        k = d / (2.0 * cos_meio * cos_meio)
        saida.append((pts[i][0] + k * soma[0], pts[i][1] + k * soma[1]))
    saida.append((pts[-1][0] + d * normais[-1][0], pts[-1][1] + d * normais[-1][1]))
    return saida


def contorno(rpu: RegiaoProtensaoUniforme) -> list[Ponto]:
    """Contorno da faixa da RPU em planta (anti-horário quando a linha vai da esquerda para a direita)."""
    if len(rpu.pontos) < 2 or rpu.largura <= 0:
        return []
    esq, dir_ = deslocamentos_laterais(rpu)
    lado_esq = polilinha_deslocada(rpu.pontos, esq)
    lado_dir = polilinha_deslocada(rpu.pontos, dir_)
    return lado_dir + list(reversed(lado_esq))


def espacamento(rpu: RegiaoProtensaoUniforme, numero_cabos: int | None = None) -> float:
    """Espaçamento entre cabos (m) para N cabos na largura L, com as bordas laterais de meio espaçamento ou de um
    espaçamento inteiro, como no TQS: L = s·(N − 1) + s·(fe + fd), logo s = L / (N − 1 + fe + fd).
    Conferido no TQS (EST-LAJE-PROT, RPU 5): L = 2385 cm, N = 100, bordas 1/2 → s = 23,85 cm (o TQS mostra 23,9)."""
    n = int(rpu.numero_cabos if numero_cabos is None else numero_cabos)
    if n <= 0:
        return 0.0
    divisor = n - 1 + FATOR_BORDA.get(rpu.borda_esquerda, 0.5) + FATOR_BORDA.get(rpu.borda_direita, 0.5)
    return float(rpu.largura) / divisor


def posicoes_dos_cabos(rpu: RegiaoProtensaoUniforme, numero_cabos: int | None = None) -> list[float]:
    """Afastamento lateral de cada cabo (m, positivo para a esquerda da linha), do lado direito para o esquerdo."""
    n = int(rpu.numero_cabos if numero_cabos is None else numero_cabos)
    s = espacamento(rpu, n)
    if s <= 0:
        return []
    _esq, dir_ = deslocamentos_laterais(rpu)
    primeiro = dir_ + s * FATOR_BORDA.get(rpu.borda_direita, 0.5)
    return [primeiro + i * s for i in range(n)]


def tracados_em_planta(rpu: RegiaoProtensaoUniforme, numero_cabos: int | None = None,
                       posicoes: Sequence[float] | None = None) -> list[list[Ponto]]:
    """Linha de cada cabo em planta: paralela à linha de referência, no afastamento de `posicoes_dos_cabos` (ou nos
    `posicoes` dados, como os da PavPlus, `lajes.pavplus.posicoes_dos_cabos`)."""
    pos = posicoes_dos_cabos(rpu, numero_cabos) if posicoes is None else list(posicoes)
    return [polilinha_deslocada(rpu.pontos, d) for d in pos]


def angulo_da_rpu(rpu: RegiaoProtensaoUniforme) -> float:
    """Direção (graus, de 0 a 180) do primeiro trecho da linha: a direção dos cabos."""
    if len(rpu.pontos) < 2:
        return 0.0
    (x1, y1), (x2, y2) = rpu.pontos[0], rpu.pontos[1]
    return math.degrees(math.atan2(y2 - y1, x2 - x1)) % 180.0


# --- consistência ------------------------------------------------------------------------------
def consistencia(pavimento: Any, edificio: Any = None) -> list[tuple[str, str, str]]:
    """Verificação de consistência do editor (botão «Verificar» do TQS): lista de (gravidade, id, mensagem), com
    gravidade "erro" ou "aviso". Erros bloqueiam o detalhamento das RPUs; avisos não.

    - RPU com menos de 2 pontos, trecho nulo ou largura não positiva: erro.
    - RTE com contorno inválido, divisão que não soma 100 % ou que aponta RPU inexistente: erro.
    - RPU sem nenhuma laje do pavimento sob ela: erro.
    - RPU que sai da laje (passa de um fechamento de bordo) ou que se sobrepõe a outra da mesma direção: erro grave
      (`posicao_das_rpus`, regras do Eng. Rodrigo de 07/12/2026; também na validação do projeto).
    - Pavimento sem a marca de protendido: aviso (o fck dos protendidos não se aplica às lajes).
    - LP.10 (PavPlus, `lajes.pavplus.consistencia`): RPU fora da direção das nervuras = erro; cabo sobre cubeta e,
      com o `edificio`, cabos fora da faixa externa de apoio (20.3.2.2) = avisos."""
    from estructo.modelo import AVISO, ERRO
    saida: list[tuple[str, str, str]] = []
    rpus = list(getattr(pavimento, "rpus", []) or [])
    rtes = list(getattr(pavimento, "rtes", []) or [])
    if (rpus or rtes) and not getattr(pavimento, "protendido", False):
        saida.append((AVISO, "", f"{pavimento.nome}: há RPU/RTE, mas o pavimento não está marcado como protendido"))
    contornos_lajes = [list(getattr(l, "contorno", []) or []) for l in getattr(pavimento, "lajes", []) or []]
    ids = {r.id for r in rpus}
    for r in rpus:
        if len(r.pontos) < 2:
            saida.append((ERRO, r.id, f"{r.nome}: a linha precisa de pelo menos 2 pontos"))
            continue
        if any(math.dist(a, b) < 1e-6 for a, b in zip(r.pontos, r.pontos[1:])):
            saida.append((ERRO, r.id, f"{r.nome}: trecho de comprimento nulo na linha"))
            continue
        if not r.largura > 0:
            saida.append((ERRO, r.id, f"{r.nome}: largura tem que ser positiva"))
            continue
        meio = _ponto_medio(r.pontos)
        if contornos_lajes and not any(len(c) >= 3 and pg.ponto_no_poligono(meio, c) != pg.FORA for c in contornos_lajes):
            saida.append((ERRO, r.id, f"{r.nome}: fora das lajes do pavimento"))
    fora_inteira = {i for g, i, m in saida if m.endswith("fora das lajes do pavimento")}
    saida.extend((ERRO, ident, texto) for ident, texto in posicao_das_rpus(pavimento, edificio)
                 if not (ident in fora_inteira and "sai da laje" in texto))
    for t in rtes:
        problemas = pg.problemas_poligono(t.contorno) if len(t.contorno) >= 3 else ["menos de 3 pontos"]
        if problemas:
            saida.append((ERRO, t.id, f"{t.nome}: contorno inválido ({'; '.join(problemas)})"))
        faltando = [k for k in t.divisao if k not in ids]
        if faltando:
            saida.append((ERRO, t.id, f"{t.nome}: a divisão aponta RPU que não existe"))
        if not t.divisao:
            saida.append((ERRO, t.id, f"{t.nome}: sem RPU na divisão de esforços"))
        elif abs(sum(t.divisao.values()) - 100.0) > TOLERANCIA_SOMA:
            saida.append((ERRO, t.id, f"{t.nome}: a divisão de esforços soma {sum(t.divisao.values()):.2f} %, "
                                      "tem que somar 100 %"))
    saida.extend(consistencia_dos_cabos(pavimento))
    from estructo.lajes import pavplus
    saida.extend(pavplus.consistencia(pavimento, edificio))
    return saida


# Regras do Eng. Rodrigo (07/12/2026, LP.10b, D-1275), ERRO GRAVE (impede o processamento e o detalhamento): RPUs da mesma
# direção não se sobrepõem; a RPU não sai da laje. Pode passar por aberturas e shafts (estão dentro do contorno da
# laje), mas não atravessa um fechamento de bordo (seria passar sobre o vazio). A região do pavimento é a união dos
# contornos externos das lajes, das vigas e dos pilares (o contorno da laje vai pelos eixos das vigas; a RPU vai de
# face a face), com folga de `FOLGA_REGIAO`; sobra ou sobreposição até `AREA_TOLERADA` não conta.
FOLGA_REGIAO = 0.02       # m
AREA_TOLERADA = 0.002     # m² (20 cm × 1 cm)


def _poligono_valido(pontos):
    from shapely.geometry import Polygon
    if len(pontos) < 3:
        return None
    g = Polygon([tuple(map(float, p)) for p in pontos])
    if not g.is_valid:
        g = g.buffer(0)
    return None if g.is_empty else g


# MS.5b (12/12/2026, modelador sem travar): o polígono do shapely de cada parte (laje, faixa de viga, pilar) e as faixas de
# cada viga guardados pelo valor dos pontos (o shapely não muda uma geometria depois de criada): a região das RPUs
# refazia as ~150 partes de cada planta a cada comando para mudar só a do pilar movido. Mesmos polígonos, mesma ordem.
_POLIGONOS: dict = {}
_FAIXAS: dict = {}
_MAXIMO_GUARDADOS = 50_000


def _poligono_guardado(pontos):
    try:
        chave = tuple((float(p[0]), float(p[1])) for p in pontos) if all(len(p) == 2 for p in pontos) else None
    except (TypeError, ValueError, IndexError):
        chave = None
    if chave is None:
        return _poligono_valido(pontos)
    achado = _POLIGONOS.get(chave, _POLIGONOS)
    if achado is _POLIGONOS:
        if len(_POLIGONOS) >= _MAXIMO_GUARDADOS:
            _POLIGONOS.clear()
        achado = _POLIGONOS[chave] = _poligono_valido(pontos)
    return achado


def _faixas_guardadas(pontos, b, alinhamento, excentricidade):
    from estructo.geometria.solidos import faixas_da_polilinha
    try:
        chave = (tuple(tuple(p) for p in pontos), b, alinhamento, excentricidade)
        hash(chave)
    except TypeError:
        return faixas_da_polilinha(pontos, b, alinhamento, excentricidade)
    achado = _FAIXAS.get(chave)
    if achado is None:
        if len(_FAIXAS) >= _MAXIMO_GUARDADOS:
            _FAIXAS.clear()
        achado = _FAIXAS[chave] = tuple(tuple(map(tuple, f)) for f in faixas_da_polilinha(pontos, b, alinhamento,
                                                                                       excentricidade))
    return achado


def regiao_do_pavimento(pavimento: Any, edificio: Any = None, perto=None):
    """A região em planta (shapely) onde a RPU pode ficar: lajes (contorno externo, com aberturas e furos), vigas e,
    com o `edificio`, os pilares do pavimento; None sem lajes. `perto` (MS.4, 11/12/2026, modelador sem travar):
    caixas (xmin, ymin, xmax, ymax); só entram as partes cuja caixa chega a menos de 2·FOLGA_REGIAO de uma delas (a
    região dentro dessas caixas é a mesma: a folga não leva uma parte mais longe que isso)."""
    from shapely.ops import unary_union

    caixas = None
    if perto is not None:
        m = 2.0 * FOLGA_REGIAO + 1e-6
        caixas = [(x0 - m, y0 - m, x1 + m, y1 + m) for x0, y0, x1, y1 in perto]

    def candidato(pontos) -> bool:
        """MS.5b (12/12/2026, modelador sem travar): a caixa dos pontos crus contém a do polígono (o `buffer(0)` não
        leva a forma para fora dela); a parte longe das caixas sai antes de virar polígono do shapely. O filtro exato,
        pela caixa do polígono, vem depois, como antes: as mesmas partes, na mesma ordem."""
        if caixas is None:
            return True
        try:
            xs, ys = [float(q[0]) for q in pontos], [float(q[1]) for q in pontos]
        except (TypeError, ValueError, IndexError):
            return True
        if not xs:
            return True
        b = (min(xs), min(ys), max(xs), max(ys))
        return any(b[0] <= c[2] and c[0] <= b[2] and b[1] <= c[3] and c[1] <= b[3] for c in caixas)
    lajes = [list(getattr(la, "contorno", []) or []) for la in getattr(pavimento, "lajes", []) or []]
    partes = [g for c in lajes if candidato(c) and (g := _poligono_guardado(c)) is not None]
    if not partes and not any(_poligono_guardado(c) is not None for c in lajes if not candidato(c)):
        return None                    # nenhuma laje válida (a regra de antes, sem montar as que já se sabe)
    for v in getattr(pavimento, "vigas", []) or []:
        try:
            faixas = _faixas_guardadas(v.pontos, v.b, v.alinhamento, v.excentricidade)
        except (TypeError, ValueError, ZeroDivisionError):
            continue
        partes += [g for f in faixas if candidato(list(f)) and (g := _poligono_guardado(list(f))) is not None]
    if edificio is not None:
        from estructo import planta
        # I4 (11/12/2026, desempenho): só as figuras dos pilares, as mesmas que `figuras_da_planta` devolve no fim (ela
        # as junta sem mudar); a planta inteira custava 0,24 s por pavimento com RPU em cada validação do OBRA-7
        try:
            figuras = planta._figuras_pilares(edificio, pavimento)
        except Exception:          # noqa: BLE001 — sem a planta, só as lajes e as vigas
            figuras = []
        partes += [g for f in figuras if f.camada == "ativo" and f.tipo == "Pilar"
                   for c in f.contornos if candidato(list(c)) and (g := _poligono_guardado(list(c))) is not None]
    if caixas is not None:
        partes = [g for g in partes for b in (g.bounds,)
                  if any(b[0] <= c[2] and c[0] <= b[2] and b[1] <= c[3] and c[1] <= b[3] for c in caixas)]
    return unary_union(partes).buffer(FOLGA_REGIAO, join_style="mitre")


def posicao_das_rpus(pavimento: Any, edificio: Any = None) -> list[tuple[str, str]]:
    """Erros graves de posição das RPUs (regras do Eng. Rodrigo, 07/12/2026): [(id da RPU, mensagem)] para a RPU que
    sai da laje (atravessa um fechamento de bordo e passa sobre o vazio) e para cada par de RPUs da mesma direção que se
    sobrepõem. As RPUs das duas direções se cruzam sempre (são independentes) e não contam."""
    rpus = [(r, g) for r in getattr(pavimento, "rpus", []) or []
            if r.largura > 0 and len(r.pontos) >= 2 and (g := _poligono_valido(contorno(r))) is not None]
    if not rpus:
        return []
    saida: list[tuple[str, str]] = []
    regiao = regiao_do_pavimento(pavimento, edificio, perto=[g.bounds for _r, g in rpus])
    if regiao is not None:
        for r, g in rpus:
            fora = g.difference(regiao).area
            if fora > AREA_TOLERADA:
                saida.append((r.id, (f"{r.nome}: sai da laje ({fora:.2f} m² sobre o vazio, além do fechamento de "
                                     "bordo); a RPU pode passar por aberturas e shafts, mas não sair da laje")))
    for i, (r1, g1) in enumerate(rpus):
        for r2, g2 in rpus[i + 1:]:
            if r1.direcao != r2.direcao or not g1.intersects(g2):
                continue
            comum = g1.intersection(g2).area
            if comum > AREA_TOLERADA:
                saida.append((r2.id, (f"{r1.nome} e {r2.nome} se sobrepõem ({comum:.2f} m²); RPUs da mesma direção "
                                      "não podem se sobrepor")))
    return saida


def consistencia_dos_cabos(pavimento: Any, tol: float = 0.005) -> list[tuple[str, str, str]]:
    """LP.5: avisos dos cabos em planta. Cabo de RPU que não existe mais; RPU mudada depois do «Gerar todos» (a linha
    de algum cabo não é mais a do espaçamento atual, com o mesmo número de cabos, ou a bitola/cordoalhas mudaram)."""
    from estructo.modelo import AVISO
    saida: list[tuple[str, str, str]] = []
    cabos = list(getattr(pavimento, "cabos_laje", []) or [])
    rpus = {r.id: r for r in getattr(pavimento, "rpus", []) or []}
    for c in cabos:
        if c.rpu_id and c.rpu_id not in rpus:
            saida.append((AVISO, c.id, f"{c.nome}: a RPU dele não existe mais"))
    for r in rpus.values():
        dela = sorted((c for c in cabos if c.rpu_id == r.id), key=lambda c: c.indice)
        if not dela or len(r.pontos) < 2:
            continue
        from estructo.lajes import pavplus           # LP.10: na PavPlus os cabos sobre cubetas vão para as nervuras
        mudou = all(any(not c.alinhamento_editado and (len(c.pontos) != len(l)
                                                       or any(math.dist(p, q) > tol for p, q in zip(c.pontos, l)))
                        for c, l in zip(dela, tracados_em_planta(r, len(dela), pos)))
                    for pos in pavplus.posicoes_aceitas(pavimento, r, len(dela)))
        mudou = mudou or any(c.cordoalhas != r.cordoalhas_por_cabo or c.bitola != r.bitola for c in dela)
        if mudou or any(c.numero != numero_da_rpu(r) for c in dela):
            saida.append((AVISO, r.id, f"{r.nome}: a RPU mudou depois de gerar os cabos; use «Gerar todos»"))
    if cabos:                                            # LP.5b: interferências e sobreposições (20.3.2.3)
        from estructo.lajes import edicao_cabos as ec
        for i in ec.interferencias(cabos):
            if i.tipo != ec.CRUZAMENTO:
                saida.append((AVISO, i.ids[0], i.texto))
    return saida


def _ponto_medio(pontos: Sequence[Ponto]) -> Ponto:
    """Ponto na metade do comprimento da polilinha."""
    total = pg.comprimento(pontos)
    falta = total / 2.0
    for a, b in zip(pontos, pontos[1:]):
        trecho = math.dist(a, b)
        if trecho >= falta and trecho > 0:
            t = falta / trecho
            return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        falta -= trecho
    return tuple(pontos[-1])


def rte_do_contorno_da_rpu(rpu: RegiaoProtensaoUniforme, nome: str = "") -> RegiaoTransferenciaEsforcos:
    """RTE com o contorno da RPU e 100 % dos esforços para ela (opção <C> do «Inserir RTE» do TQS)."""
    return RegiaoTransferenciaEsforcos(nome=nome or f"RTE {rpu.nome}", contorno=contorno(rpu),
                                       angulo_projecao=0.0, divisao={rpu.id: 100.0})


# --- cabos em planta (LP.5) -----------------------------------------------------------------------
# Aba «Cabos» do EAGLPRO (levantamento de 05/12/2026, capturas 28–34): «Gerar todos» cria um cabo por feixe ao longo de
# cada RPU, nas posições do espaçamento (borda de meio espaçamento ou inteiro); cada cabo guarda as cordoalhas, a
# bitola, a força, a ancoragem de cada ponta (ativa = cunha, passiva = ponta morta) e os alongamentos. Os cabos recebem
# a MESMA numeração da RPU (Eng. Rodrigo, 05/12/2026 19h42): os cabos da RPU 5 são todos «5», como as posições iguais de
# uma armadura; `indice` só os distingue na dica.
PONTAS = ("Ativa", "Passiva")
DIRECAO_ABREVIADA = {"Principal": "Horiz", "Secundária": "Vert"}     # como a dica do cabo no EAGLPRO


@dataclass
class CaboLaje:
    """Cabo de protensão em planta, guardado no pavimento (`Pavimento.cabos_laje`). `pontos` é a linha do cabo (m), do
    início ao fim no sentido da RPU; `rpu_id` vazio = cabo avulso (o «Ident. RPU −1» do TQS). `forca_p0` = força por
    cabo na saída do macaco (kN); `alongamento_inicio`/`_fim` = alongamento medido em cada ponta ativa (mm; 0 na
    passiva)."""
    nome: str = "Cabo 1"
    id: str = field(default_factory=_novo_id)
    rpu_id: str = ""
    numero: int = 1
    indice: int = 1
    direcao: str = "Principal"
    pontos: list[tuple[float, float]] = field(default_factory=list)
    cordoalhas: int = 1
    bitola: float = 12.7                 # mm
    forca_p0: float = 0.0                # kN por cabo (feixe)
    ancoragem_inicio: str = "Ativa"
    ancoragem_fim: str = "Passiva"
    alongamento_inicio: float = 0.0      # mm
    alongamento_fim: float = 0.0         # mm
    cotar_cruzamentos: bool = False
    # LP.6: «Adicionar elevação e cotas» (editor, aba Cabos): a elevação a cada passo e as cotas entre os pontos na
    # planta de cabos (regra do Eng. Rodrigo, 06/12/2026)
    cotar_elevacao: bool = False
    descricao: str = ""
    revisao: int = 0
    # LP.5b: ancoragens intermediárias (abscissas em m ao longo do cabo, do início); altura do eixo do cabo acima do
    # fundo local da laje ao longo dele, (fração do comprimento 0–1, cm), gravada no «Gerar todos» pela elevação da RPU
    # (serve às interferências nos cruzamentos e às cotas da LP.6); linha mexida à mão ou pelo desvio
    intermediarias: list[float] = field(default_factory=list)
    alturas: list[tuple[float, float]] = field(default_factory=list)
    alinhamento_editado: bool = False
    # LP.10b: desenho das cordoalhas junto das ancoragens (regras do Eng. Rodrigo, 07/12/2026; critérios
    # «lajes_prot_separacao_ancoragens», «_reto_ativa», «_reto_passiva» e «_desvio_cordoalhas», gravados no «Gerar todos»):
    # placas a `separacao_ancoragens` m entre eixos, cordoalhas retas por `reto_ativa`/`reto_passiva` m da ponta para
    # dentro e só então desviam em planta, cada uma num comprimento de `desvio_cordoalhas` × o seu afastamento do eixo
    separacao_ancoragens: float = 0.08   # m
    reto_ativa: float = 0.50             # m
    reto_passiva: float = 0.50           # m
    desvio_cordoalhas: float = 12.0      # comprimento do desvio ÷ afastamento lateral (12D)


def numero_da_rpu(rpu: RegiaoProtensaoUniforme) -> int:
    """O número da RPU (o do nome, «RPU 5» → 5; o Renumerar mantém o nome nesse formato); 0 quando não há número."""
    import re
    achado = re.search(r"(\d+)\s*$", rpu.nome or "")
    return int(achado.group(1)) if achado else 0


def pontas_da_ancoragem(ancoragem: str, i: int) -> tuple[str, str]:
    """(início, fim) do cabo `i` (0, 1, …) de uma RPU com a ancoragem dada: «Alternada» troca o lado ativo de um cabo
    para o seguinte, começando pelo início (hipótese D-1232)."""
    if ancoragem == "Duplamente ativa":
        return "Ativa", "Ativa"
    if ancoragem == "Ativa à direita" or (ancoragem == "Alternada" and i % 2 == 1):
        return "Passiva", "Ativa"
    return "Ativa", "Passiva"


def cabos_da_rpu(rpu: RegiaoProtensaoUniforme, numero_cabos: int | None = None, forca_p0: float = 0.0,
                 alongamentos: dict | None = None, posicoes: Sequence[float] | None = None) -> list[CaboLaje]:
    """Os cabos da RPU em planta («Gerar todos» do EAGLPRO): um por feixe, na linha de `tracados_em_planta`, com o
    número da RPU. `alongamentos` (mm, de `lajes.cabos_planta.alongamentos_da_rpu`): {"inicio": puxado só do início,
    "fim": puxado só do fim, "dupla": (início, fim) puxado dos dois lados}; sem ele, zero. `posicoes`: afastamentos
    dos cabos (os da PavPlus, LP.10); sem eles, o espaçamento uniforme."""
    al = alongamentos or {}
    numero = numero_da_rpu(rpu)
    saida = []
    for i, pts in enumerate(tracados_em_planta(rpu, numero_cabos, posicoes)):
        ini, fim = pontas_da_ancoragem(rpu.ancoragem, i)
        if ini == fim == "Ativa":
            a_ini, a_fim = al.get("dupla", (0.0, 0.0))
        else:
            a_ini = float(al.get("inicio", 0.0)) if ini == "Ativa" else 0.0
            a_fim = float(al.get("fim", 0.0)) if fim == "Ativa" else 0.0
        saida.append(CaboLaje(nome=f"Cabo {numero}.{i + 1}", rpu_id=rpu.id, numero=numero, indice=i + 1,
                              direcao=rpu.direcao, pontos=[(round(x, 4), round(y, 4)) for x, y in pts],
                              cordoalhas=int(rpu.cordoalhas_por_cabo), bitola=float(rpu.bitola),
                              forca_p0=float(forca_p0), ancoragem_inicio=ini, ancoragem_fim=fim,
                              alongamento_inicio=round(float(a_ini), 2), alongamento_fim=round(float(a_fim), 2)))
    return saida


def comprimento_do_cabo(cabo: CaboLaje) -> float:
    """Comprimento do cabo em planta (m), ao longo da linha."""
    return pg.comprimento(cabo.pontos) if len(cabo.pontos) >= 2 else 0.0


def cabos_seguindo_a_ancoragem(rpu: RegiaoProtensaoUniforme, ancoragem_antiga: str, cabos: Sequence[CaboLaje],
                               alongamentos: dict | None = None) -> list[tuple[str, dict[str, Any]]]:
    """Regra do Eng. Rodrigo (06/12/2026): a ponta ativa do cabo fica SEMPRE do lado da seta da RPU, a não ser quando o
    «Inverter ancoragens» foi usado. Quando a ancoragem da RPU muda de `ancoragem_antiga` para `rpu.ancoragem`, os cabos
    dela que ainda seguem o padrão antigo (`pontas_da_ancoragem`) passam ao novo; os invertidos ou editados ficam como
    estão. Devolve [(id do cabo, campos)]. Alongamentos (mm): pelos de `alongamentos` (os de `cabos_da_rpu`, da elevação)
    quando dados; sem eles, o total do cabo vai para a ponta ativa e, puxado dos dois lados, metade em cada (HIPÓTESE
    D-1232, até o próximo «Gerar todos»)."""
    saida: list[tuple[str, dict[str, Any]]] = []
    for c in cabos:
        if c.rpu_id != rpu.id:
            continue
        i = max(int(c.indice) - 1, 0)
        if (c.ancoragem_inicio, c.ancoragem_fim) != pontas_da_ancoragem(ancoragem_antiga, i):
            continue                                     # invertido ou editado à mão: fica
        ini, fim = pontas_da_ancoragem(rpu.ancoragem, i)
        if (ini, fim) == (c.ancoragem_inicio, c.ancoragem_fim):
            continue
        if alongamentos:
            if ini == fim == "Ativa":
                a_ini, a_fim = alongamentos.get("dupla", (0.0, 0.0))
            else:
                a_ini = float(alongamentos.get("inicio", 0.0)) if ini == "Ativa" else 0.0
                a_fim = float(alongamentos.get("fim", 0.0)) if fim == "Ativa" else 0.0
        else:
            total = float(c.alongamento_inicio) + float(c.alongamento_fim)
            if ini == fim == "Ativa":
                a_ini = a_fim = total / 2.0
            else:
                a_ini, a_fim = (total, 0.0) if ini == "Ativa" else (0.0, total)
        saida.append((c.id, {"ancoragem_inicio": ini, "ancoragem_fim": fim,
                             "alongamento_inicio": round(float(a_ini), 2), "alongamento_fim": round(float(a_fim), 2)}))
    return saida


def ancoragens_invertidas(cabo: CaboLaje) -> dict[str, Any]:
    """Campos do cabo com as pontas trocadas («Inverter ancoragens» do EAGLPRO, captura 34): a ponta ativa vira passiva
    e vice-versa, e o alongamento vai junto com a ponta ativa."""
    return {"ancoragem_inicio": cabo.ancoragem_fim, "ancoragem_fim": cabo.ancoragem_inicio,
            "alongamento_inicio": cabo.alongamento_fim, "alongamento_fim": cabo.alongamento_inicio}


def ancoragem_na_ponta(cabo: CaboLaje, ponta: str, tipo: str) -> dict[str, Any]:
    """Campos do cabo com a ponta «inicio» ou «fim» passada a `tipo` («Inserir ativa/passiva» do EAGLPRO). A ponta que
    vira ativa recebe o alongamento da outra quando ela era a única ativa (o cabo passa a ser puxado do outro lado);
    a que vira passiva fica com 0."""
    outra = "fim" if ponta == "inicio" else "inicio"
    campos: dict[str, Any] = {f"ancoragem_{ponta}": tipo}
    if tipo == "Passiva":
        campos[f"alongamento_{ponta}"] = 0.0
        if getattr(cabo, f"ancoragem_{outra}") == "Ativa" and not getattr(cabo, f"alongamento_{outra}"):
            campos[f"alongamento_{outra}"] = getattr(cabo, f"alongamento_{ponta}")
    elif getattr(cabo, f"ancoragem_{ponta}") != "Ativa" and getattr(cabo, f"ancoragem_{outra}") == "Ativa":
        campos[f"alongamento_{ponta}"] = 0.0          # puxado dos dois lados: alongamento a refazer no «Gerar todos»
    return campos


def ponta_mais_proxima(cabo: CaboLaje, ponto: Ponto) -> str:
    """«inicio» ou «fim»: a ponta do cabo mais perto do ponto clicado."""
    return "inicio" if math.dist(cabo.pontos[0], ponto) <= math.dist(cabo.pontos[-1], ponto) else "fim"


def dica_do_cabo(cabo: CaboLaje, p0: float | None = None, unidade: str = "kN") -> str:
    """A dica do cabo, como a do EAGLPRO («Cabo 76 Horiz Compr 2030 Nc 2 Ø 12.7 … Ancor NA Along 0 12.769»): número,
    direção, comprimento (cm), cordoalhas, bitola, P0 (kN), ancoragens (A ativa, P passiva, início e fim) e alongamentos
    (cm). `p0`/`unidade`: a força já convertida para a unidade da tela (padrão: kN, o valor interno)."""
    letras = "".join("A" if a == "Ativa" else "P" for a in (cabo.ancoragem_inicio, cabo.ancoragem_fim))
    return (f"Cabo {cabo.numero} ({cabo.indice}) {DIRECAO_ABREVIADA.get(cabo.direcao, cabo.direcao)} "
            f"Compr {100.0 * comprimento_do_cabo(cabo):.0f} cm Nc {cabo.cordoalhas} Ø {cabo.bitola:g} "
            f"P0 {cabo.forca_p0 if p0 is None else p0:.1f} {unidade} Ancor {letras} "
            f"Along {cabo.alongamento_inicio / 10.0:.2f} {cabo.alongamento_fim / 10.0:.2f} cm"
            + (f" Interm {len(cabo.intermediarias)}" if cabo.intermediarias else "")
            + (" Avulso" if not cabo.rpu_id else ""))


def cabos_da_direcao(pavimento: Any, direcao: str) -> list[CaboLaje]:
    return [c for c in getattr(pavimento, "cabos_laje", []) or [] if c.direcao == direcao]


@dataclass
class LinhaCotagemCabos:
    """LP.6: «Linhas adicionais» da aba Cabos do EAGLPRO («Linha de cotagem, ponto 1»): uma linha de cotagem em planta,
    guardada no pavimento (`Pavimento.linhas_cotagem_cabos`); em cada cabo que ela corta a planta de cabos escreve a
    altura do eixo do cabo acima do fundo da laje (as «Cotas em cruzamentos com linhas de cotagem» dos Parâmetros de
    cabos). `pontos` em m, pelo menos 2."""
    nome: str = "Linha 1"
    id: str = field(default_factory=_novo_id)
    pontos: list[tuple[float, float]] = field(default_factory=list)
    descricao: str = ""
    revisao: int = 0


def construir_linha_cotagem(dados: dict[str, Any], construir) -> LinhaCotagemCabos:
    bruto = dict(dados) if isinstance(dados, dict) else dados
    if isinstance(bruto, dict) and "pontos" in bruto:
        bruto["pontos"] = _tuplas(bruto["pontos"])
    return construir(LinhaCotagemCabos, bruto, "linha de cotagem")


def validar_linha_cotagem(linha: Any, base: str) -> list:
    from estructo.modelo import ERRO, Problema
    if not isinstance(linha, LinhaCotagemCabos):
        return [Problema(ERRO, base, "linha de cotagem de cabos inválida")]
    if len(linha.pontos) < 2:
        return [Problema(ERRO, f"{base}.pontos", "a linha de cotagem precisa de pelo menos 2 pontos")]
    return []


def construir_cabo(dados: dict[str, Any], construir) -> CaboLaje:
    bruto = dict(dados) if isinstance(dados, dict) else dados
    for nome in ("pontos", "alturas"):
        if isinstance(bruto, dict) and nome in bruto:
            bruto[nome] = _tuplas(bruto[nome])
    return construir(CaboLaje, bruto, "cabo")


def validar_cabo(c: Any, base: str) -> list:
    from estructo.modelo import ERRO, Problema
    if not isinstance(c, CaboLaje):
        return [Problema(ERRO, base, "cabo de laje inválido")]
    p = []
    for nome in ("ancoragem_inicio", "ancoragem_fim"):
        if getattr(c, nome) not in PONTAS:
            p.append(Problema(ERRO, f"{base}.{nome}", f"ancoragem desconhecida: {getattr(c, nome)}"))
    if c.direcao not in DIRECOES:
        p.append(Problema(ERRO, f"{base}.direcao", f"direção desconhecida: {c.direcao}"))
    if not (isinstance(c.cordoalhas, int) and c.cordoalhas >= 1):
        p.append(Problema(ERRO, f"{base}.cordoalhas", "cordoalhas por cabo tem que ser inteiro ≥ 1"))
    if len(c.pontos) < 2:
        p.append(Problema(ERRO, f"{base}.pontos", "o cabo precisa de pelo menos 2 pontos"))
    return p


# --- arquivo -----------------------------------------------------------------------------------
def _tuplas(pontos: Any) -> Any:
    if isinstance(pontos, list):
        return [tuple(p) if isinstance(p, list) else p for p in pontos]
    return pontos


def construir_rpu(dados: dict[str, Any], construir) -> RegiaoProtensaoUniforme:
    bruto = dict(dados) if isinstance(dados, dict) else dados
    if isinstance(bruto, dict) and "pontos" in bruto:
        bruto["pontos"] = _tuplas(bruto["pontos"])
    for nome in ("perfil", "alturas"):
        if isinstance(bruto, dict) and nome in bruto:
            bruto[nome] = _tuplas(bruto[nome])
    return construir(RegiaoProtensaoUniforme, bruto, "rpu")


@dataclass
class PerfilCatalogado:
    """Perfil do «Catálogo de perfis» do edifício (LP.3c2; o PERFIS.DAT do TQS, um por edifício): os pontos do cabo
    como excentricidade (x cm, e cm do CG local, + acima; θ graus), o comprimento da RPU de origem (cm) e as alturas
    da laje por faixa dela (s0, s1, h em m) para a opção «Copiar seção»."""
    nome: str = "Perfil 1"
    id: str = field(default_factory=_novo_id)
    pontos: list[tuple[float, float, float]] = field(default_factory=list)
    comprimento: float = 0.0
    alturas: list[tuple[float, float, float]] = field(default_factory=list)
    descricao: str = ""
    revisao: int = 0


def construir_perfil(dados: dict[str, Any], construir) -> PerfilCatalogado:
    bruto = dict(dados) if isinstance(dados, dict) else dados
    for nome in ("pontos", "alturas"):
        if isinstance(bruto, dict) and nome in bruto:
            bruto[nome] = _tuplas(bruto[nome])
    return construir(PerfilCatalogado, bruto, "perfil")


def construir_rte(dados: dict[str, Any], construir) -> RegiaoTransferenciaEsforcos:
    bruto = dict(dados) if isinstance(dados, dict) else dados
    if isinstance(bruto, dict) and "contorno" in bruto:
        bruto["contorno"] = _tuplas(bruto["contorno"])
    return construir(RegiaoTransferenciaEsforcos, bruto, "rte")


def validar_rpu(r: Any, base: str) -> list:
    """Validação do projeto (erros graves só nos dados fora do domínio; a geometria vai na consistência)."""
    from estructo.modelo import ERRO, Problema
    if not isinstance(r, RegiaoProtensaoUniforme):
        return [Problema(ERRO, base, "RPU inválida")]
    p = []
    if r.alinhamento not in ALINHAMENTOS:
        p.append(Problema(ERRO, f"{base}.alinhamento", f"alinhamento desconhecido: {r.alinhamento}"))
    for nome in ("borda_esquerda", "borda_direita"):
        if getattr(r, nome) not in BORDAS:
            p.append(Problema(ERRO, f"{base}.{nome}", f"espaçamento de borda desconhecido: {getattr(r, nome)}"))
    if r.ancoragem not in ANCORAGENS:
        p.append(Problema(ERRO, f"{base}.ancoragem", f"ancoragem desconhecida: {r.ancoragem}"))
    if r.direcao not in DIRECOES:
        p.append(Problema(ERRO, f"{base}.direcao", f"direção desconhecida: {r.direcao}"))
    if not (isinstance(r.largura, (int, float)) and r.largura > 0):
        p.append(Problema(ERRO, f"{base}.largura", "largura tem que ser positiva"))
    if not (isinstance(r.numero_cabos, int) and r.numero_cabos >= 0):
        p.append(Problema(ERRO, f"{base}.numero_cabos", "número de cabos tem que ser inteiro ≥ 0"))
    if not (isinstance(r.cordoalhas_por_cabo, int) and r.cordoalhas_por_cabo >= 1):
        p.append(Problema(ERRO, f"{base}.cordoalhas_por_cabo", "cordoalhas por cabo tem que ser inteiro ≥ 1"))
    if not (0.0 <= float(r.perda_estimada) < 1.0):
        p.append(Problema(ERRO, f"{base}.perda_estimada", "perda estimada tem que ficar entre 0 e 1"))
    return p


def validar_rte(t: Any, base: str) -> list:
    from estructo.modelo import ERRO, Problema
    if not isinstance(t, RegiaoTransferenciaEsforcos):
        return [Problema(ERRO, base, "RTE inválida")]
    p = []
    if any((not isinstance(v, (int, float))) or v < 0 for v in t.divisao.values()):
        p.append(Problema(ERRO, f"{base}.divisao", "a divisão de esforços aceita só % ≥ 0"))
    return p


def rpu_editada(rpu) -> bool:
    """Cor da RPU na planta, como no EAGLPRO: verde ao ser lançada, azul depois de editada, isto é, aberta no modo
    Elevação, com perfil editado ou detalhada pelo «Detalhar todas»."""
    return bool(getattr(rpu, "editada", False) or getattr(rpu, "perfil", None)
                or (getattr(rpu, "detalhe", None) or {}).get("assinatura"))
