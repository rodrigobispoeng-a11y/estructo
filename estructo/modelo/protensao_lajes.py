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
    perda_estimada: float = 0.15         # fração, perda total estimada antes do cálculo (padrão do TQS: 15 %)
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
    descricao: str = ""
    revisao: int = 0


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


def tracados_em_planta(rpu: RegiaoProtensaoUniforme, numero_cabos: int | None = None) -> list[list[Ponto]]:
    """Linha de cada cabo em planta: paralela à linha de referência, no afastamento de `posicoes_dos_cabos`."""
    return [polilinha_deslocada(rpu.pontos, d) for d in posicoes_dos_cabos(rpu, numero_cabos)]


def angulo_da_rpu(rpu: RegiaoProtensaoUniforme) -> float:
    """Direção (graus, de 0 a 180) do primeiro trecho da linha: a direção dos cabos."""
    if len(rpu.pontos) < 2:
        return 0.0
    (x1, y1), (x2, y2) = rpu.pontos[0], rpu.pontos[1]
    return math.degrees(math.atan2(y2 - y1, x2 - x1)) % 180.0


# --- consistência ------------------------------------------------------------------------------
def consistencia(pavimento: Any) -> list[tuple[str, str, str]]:
    """Verificação de consistência do editor (botão «Verificar» do TQS): lista de (gravidade, id, mensagem), com
    gravidade "erro" ou "aviso". Erros bloqueiam o detalhamento das RPUs; avisos não.

    - RPU com menos de 2 pontos, trecho nulo ou largura não positiva: erro.
    - RTE com contorno inválido, divisão que não soma 100 % ou que aponta RPU inexistente: erro.
    - RPU sem nenhuma laje do pavimento sob ela: erro.
    - Pavimento sem a marca de protendido: aviso (o fck dos protendidos não se aplica às lajes)."""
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
