"""P.6h1 e P.17f (pedido do Eng. Rodrigo de 13/11/2026 12h00): cortina de estacas como elemento da planta. Sem Qt e sem
cálculo de esforço (o dimensionamento é o P.6h2, pelo motor `murocalc/cortina` do MuroCalc, só leitura).

A cortina é uma polilinha em planta (`pontos`), lançada como o muro: a linha é o EIXO das estacas, e `lado_contido` diz
para que lado dela, no sentido do primeiro para o último ponto, fica o solo contido (o outro lado é a escavação).
Convenções do MuroCalc (`murocalc/project.py`, `new_cortina` e `_validate_cortina`; `murocalc/cortina/geometria.py`):

- tipologia: espaçada (s > D), justaposta (s ≥ D) ou secante (sobreposição e = (D + Dp)/2 − s > 0 e 2·s ≥ máx(D, Dp));
  na secante, `diametro` é o da secundária (armada) e `diametro_primaria` o da primária (None = D);
- `espacamento` s é o eixo a eixo MÁXIMO informado; em cada trecho da linha o s real é L/nº de vãos ≤ s, com estaca nas
  duas pontas (D-82 do app); na secante o nº de vãos é par, secundária nas duas pontas (D-85 do app); a estaca do canto
  entre dois trechos é uma só;
- `altura_escavacao` H: do topo do terreno contido ao fundo da escavação; o topo da viga de coroamento fica no topo do
  terreno contido, na cota da planta menos `dfs` (positivo para baixo, a convenção da viga);
- viga de coroamento b × h: b = D + 0,20 m (D-78 do app), h = 0,75 m (o padrão do app desde o 8.25a, D-129);
- níveis vinculados (P.6c7d): `nivel_topo` deriva o `dfs`, `nivel_escavacao` deriva a `altura_escavacao`;
- solo e empuxo: os mesmos campos do muro (`estructo.modelo.empuxo.CAMPOS_EMPUXO`) como sobreposição, None = o do
  edifício; `empuxo_efetivo` resolve a herança como no muro. O NA do lado escavado (`nivel_agua_escavado`, cota
  absoluta) é só da cortina; None = sem NA na escavação;
- `integrado`: entra no pórtico (True, como o muro de subsolo) ou é dimensionada isolada.

Hipóteses (D-456): estaca padrão hélice contínua Ø 60 cm espaçada a 1,00 m (os padrões do app), H = 3,00 m e cortina
integrada ao pórtico, como o muro.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from estructo.modelo.niveis import NivelVinculado

TIPOLOGIAS_CORTINA = ("Espaçada", "Justaposta", "Secante")
LADOS_CONTIDO = ("Esquerdo", "Direito")
TIPOS_ESTACA_CORTINA = ("Hélice contínua", "Escavada", "Raiz")
FOLGA_VIGA = 0.20          # m, b = D + 0,20 (D-78 do MuroCalc; a viga nunca é reduzida)
FOLGA_PONTA_VIGA = 0.10    # m, a viga passa da face externa da estaca da ponta (Eng. Rodrigo, 22/11/2026, D-456)
ALTURA_VIGA = 0.75         # m, h da viga de coroamento (`VIGA_H_PADRAO` do MuroCalc, 8.25a, D-129)
TOL = 1e-9
# espaçamento inicial de cada tipologia (D-112 do MuroCalc, `cortina/entradas.s_inicial`; valores de partida)
S_RAZAO_ESPACADA = 1.5     # s = 1,5·D (vão livre 0,5·D), ao cm para cima
FOLGA_JUSTAPOSTA = 0.02    # s = D + 2 cm, ao cm para cima
S_RAZAO_SECANTE = 0.75     # s = 0,75·(D + Dp)/2 (sobreposição de 1/4 do Ø médio), ao cm para baixo


def _novo_id() -> str:
    import uuid
    return uuid.uuid4().hex[:12]


@dataclass
class CortinaEstacas:
    """Cortina de estacas moldadas in loco com viga de coroamento. Medidas em m; ângulos em rad; pressões em kPa."""
    nome: str = "CE1"
    id: str = field(default_factory=_novo_id)
    pontos: list[tuple[float, float]] = field(default_factory=list)   # eixo das estacas (m, planta)
    lado_contido: str = LADOS_CONTIDO[0]
    tipologia: str = TIPOLOGIAS_CORTINA[0]
    tipo_estaca: str = TIPOS_ESTACA_CORTINA[0]
    diametro: float = 0.60              # D (na secante, o da secundária, armada)
    diametro_primaria: float | None = None   # Dp, só na secante; None = D
    espacamento: float = 1.00           # s eixo a eixo máximo
    altura_escavacao: float = 3.0       # H: do topo do terreno contido ao fundo da escavação
    largura_viga: float = 0.80          # b da viga de coroamento
    altura_viga: float = ALTURA_VIGA    # h da viga de coroamento
    dfs: float = 0.0                    # topo da viga abaixo da cota da planta (positivo para baixo)
    integrado: bool = True
    fck: float | None = None            # MPa; None = o do edifício
    cobrimento: float | None = None     # m; None = o do edifício em contato com o solo
    # solo e empuxo (sobreposição do `Edificio.empuxo`, os nomes de `CAMPOS_EMPUXO`)
    metodo: str | None = None
    gama: float | None = None
    gama_sat: float | None = None
    phi: float | None = None
    coesao: float | None = None
    delta: float | None = None
    sobrecarga: float | None = None
    nivel_agua: float | None = None     # m, cota do NA do lado contido
    nivel_agua_escavado: float | None = None   # m, cota do NA do lado escavado; None = sem água na escavação
    sondagem: str | None = None         # P.6h6 (D-683): id da sondagem das camadas; None = a mais próxima da linha
    nivel_topo: NivelVinculado | None = None
    nivel_escavacao: NivelVinculado | None = None
    revisao: int = 0
    excecoes: dict[str, dict[str, Any]] = field(default_factory=dict)   # H.3


# ------------------------------------------------------------------------------------------------- geometria


def _finito(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _positivo(x: Any) -> bool:
    return _finito(x) and x > 0


def _trechos(pontos) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    return [(a, b) for a, b in zip(pontos, pontos[1:]) if math.hypot(b[0] - a[0], b[1] - a[1]) > TOL]


def comprimento(c: CortinaEstacas) -> float:
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in _trechos(c.pontos))


def diametros(c: CortinaEstacas) -> tuple[float, float]:
    """(D, Dp): Dp = D fora da secante ou sem o Ø da primária (`geometria.diametros` do MuroCalc)."""
    dp = c.diametro_primaria
    return c.diametro, (c.diametro if dp is None or c.tipologia != "Secante" else dp)


def s_inicial(tipologia: str, d: float, dp: float | None = None) -> float:
    """Espaçamento eixo a eixo inicial da tipologia (D-112 do MuroCalc, `cortina/entradas.s_inicial`)."""
    dp = d if dp is None else dp
    if tipologia == "Espaçada":
        return math.ceil(round(S_RAZAO_ESPACADA * d * 100, 6)) / 100
    if tipologia == "Justaposta":
        return math.ceil(round((d + FOLGA_JUSTAPOSTA) * 100, 6)) / 100
    return math.floor(round(S_RAZAO_SECANTE * (d + dp) / 2 * 100, 6)) / 100


def largura_viga_inicial(d: float, dp: float | None = None) -> float:
    """b = máx(D, Dp) + 0,20 m (D-78 do MuroCalc)."""
    return round(max(d, d if dp is None else dp) + FOLGA_VIGA, 9)


def distribuir(L: float, s_max: float, tipologia: str) -> dict[str, Any]:
    """Estações das estacas num trecho de comprimento L (MuroCalc `cortina/geometria.distribuir`, D-82 e D-85 do app):
    n_vãos = teto(L/s_max) (secante: 2·teto(L/(2·s_max)), par); s real = L/n_vãos ≤ s_max; estacas em t = k·s."""
    if L <= TOL or s_max <= TOL:
        raise ValueError("comprimento e espaçamento devem ser positivos")
    if tipologia == "Secante":
        n_vaos = 2 * max(1, math.ceil(L / (2 * s_max) - TOL))
    else:
        n_vaos = max(1, math.ceil(L / s_max - TOL))
    s = L / n_vaos
    return {"n_vaos": n_vaos, "s": s, "estacoes": [k * s for k in range(n_vaos)] + [L]}


def estacas_em_planta(c: CortinaEstacas) -> list[dict[str, Any]]:
    """As estacas da cortina em planta, na ordem da linha: {x, y, diametro, armada}. A estaca do canto entre dois
    trechos é uma só (a do fim do trecho anterior, D-82 do MuroCalc); na secante alternam secundária (armada, Ø D)
    e primária (Ø Dp), com secundária nas pontas de cada trecho (D-85 do MuroCalc)."""
    d, dp = diametros(c)
    saida: list[dict[str, Any]] = []
    for i, (a, b) in enumerate(_trechos(c.pontos)):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        dist = distribuir(L, c.espacamento, c.tipologia)
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        for k, t in enumerate(dist["estacoes"]):
            if i > 0 and k == 0:
                continue                                   # o canto já entrou como o fim do trecho anterior
            primaria = c.tipologia == "Secante" and k % 2 == 1
            x, y = (b if k == len(dist["estacoes"]) - 1 else (a[0] + t * ux, a[1] + t * uy))
            saida.append({"x": float(x), "y": float(y), "diametro": dp if primaria else d, "armada": not primaria})
    return saida


def paralela(pontos, s: float) -> list[tuple[float, float]]:
    """A polilinha deslocada de s para a esquerda (s negativo: direita), cantos em esquadria (como o muro)."""
    from estructo.modelo.muros import paralela as _paralela
    return _paralela(pontos, s)


def pontos_da_viga(c: CortinaEstacas) -> list[tuple[float, float]]:
    """Eixo da viga de coroamento: a linha das estacas prolongada em cada ponta até a face externa da estaca da ponta
    mais 0,10 m (decisão do Eng. Rodrigo, 22/11/2026 12h32, D-456): Ø da ponta / 2 + `FOLGA_PONTA_VIGA`."""
    pts = [(float(x), float(y)) for x, y in c.pontos]
    est = estacas_em_planta(c)
    if len(pts) < 2 or not est:
        return pts

    def estendida(p, q, d):                          # p recua d no sentido de q → p
        L = math.hypot(p[0] - q[0], p[1] - q[1])
        return (p[0] + (p[0] - q[0]) / L * d, p[1] + (p[1] - q[1]) / L * d) if L > TOL else p
    pts[0] = estendida(pts[0], pts[1], est[0]["diametro"] / 2 + FOLGA_PONTA_VIGA)
    pts[-1] = estendida(pts[-1], pts[-2], est[-1]["diametro"] / 2 + FOLGA_PONTA_VIGA)
    return pts


def contorno_da_viga(c: CortinaEstacas) -> list[tuple[float, float]]:
    """Contorno em planta da viga de coroamento: a faixa de largura b centrada no eixo, de `pontos_da_viga`."""
    meia = c.largura_viga / 2
    eixo = pontos_da_viga(c)
    esq, dir_ = paralela(eixo, meia), paralela(eixo, -meia)
    return [*esq, *reversed(dir_)]


def cota_do_topo(c: CortinaEstacas, cota_planta: float) -> float:
    return cota_planta - c.dfs


# ------------------------------------------------------------------------------------------------- arquivo


def construir_cortina(dados: dict[str, Any], construir) -> CortinaEstacas:
    """Os pontos viram tuplas e os níveis `NivelVinculado`, pelo construtor estrito do arquivo."""
    from estructo.modelo.elementos import _geometria_do_arquivo
    from estructo.modelo.niveis import nivel_do_dicionario
    bruto = _geometria_do_arquivo(dados)
    if isinstance(bruto, dict):
        for campo in ("nivel_topo", "nivel_escavacao"):
            if isinstance(bruto.get(campo), dict):
                bruto[campo] = nivel_do_dicionario(bruto[campo], construir, campo)
    return construir(CortinaEstacas, bruto, "cortina")


# ------------------------------------------------------------------------------------------------- validação


def validar_cortina(c: CortinaEstacas, base: str) -> list:
    """Linha com dois pontos ou mais; medidas positivas; as regras de espaçamento do `_validate_cortina` do MuroCalc
    (espaçada s > D, justaposta s ≥ D, secante e > 0 e 2·s ≥ máx(D, Dp)); a viga de coroamento pelo menos da largura
    da estaca."""
    from estructo.modelo import ERRO, Problema
    from estructo.modelo.empuxo import erros_faixas
    p: list = []
    nome = c.nome or "Cortina"
    pts = c.pontos if isinstance(c.pontos, list) else []
    if len(pts) < 2 or not all(isinstance(q, (tuple, list)) and len(q) == 2 and all(_finito(v) for v in q)
                               for q in pts) or not _trechos(pts):
        p.append(Problema(ERRO, f"{base}.pontos", f"{nome}: a linha da cortina precisa de dois pontos distintos ou "
                                                   "mais."))
    if c.lado_contido not in LADOS_CONTIDO:
        p.append(Problema(ERRO, f"{base}.lado_contido", f"{nome}: lado do solo contido deve ser Esquerdo ou Direito."))
    if c.tipologia not in TIPOLOGIAS_CORTINA:
        p.append(Problema(ERRO, f"{base}.tipologia", f"{nome}: tipologia deve ser Espaçada, Justaposta ou Secante."))
    if c.tipo_estaca not in TIPOS_ESTACA_CORTINA:
        p.append(Problema(ERRO, f"{base}.tipo_estaca", f"{nome}: tipo de estaca deve ser "
                                                        f"{', '.join(TIPOS_ESTACA_CORTINA)}."))
    medidas = ("diametro", "espacamento", "altura_escavacao", "largura_viga", "altura_viga")
    ruins = [m for m in medidas if not _positivo(getattr(c, m))]
    for m in ruins:
        p.append(Problema(ERRO, f"{base}.{m}", f"{nome}: {m.replace('_', ' ')} deve ser número positivo."))
    if c.diametro_primaria is not None and not _positivo(c.diametro_primaria):
        p.append(Problema(ERRO, f"{base}.diametro_primaria", f"{nome}: o Ø da primária deve ser positivo (ou vazio = "
                                                              "o da secundária)."))
        ruins.append("diametro_primaria")
    if not _finito(c.dfs):
        p.append(Problema(ERRO, f"{base}.dfs", f"{nome}: desnível do topo inválido."))
    if not isinstance(c.integrado, bool):
        p.append(Problema(ERRO, f"{base}.integrado", f"{nome}: integrada ao pórtico deve ser Sim ou Não."))
    if not ruins and c.tipologia in TIPOLOGIAS_CORTINA:
        d, dp = diametros(c)
        s = c.espacamento
        if c.tipologia == "Espaçada" and s <= d + TOL:
            p.append(Problema(ERRO, f"{base}.espacamento", f"{nome}: estacas espaçadas exigem s > D (s = {s:.2f} m, "
                                                            f"D = {d:.2f} m); encostadas, use Justaposta."))
        elif c.tipologia == "Justaposta" and s < d - TOL:
            p.append(Problema(ERRO, f"{base}.espacamento", f"{nome}: estacas justapostas exigem s ≥ D (s = {s:.2f} m, "
                                                            f"D = {d:.2f} m); com sobreposição, use Secante."))
        elif c.tipologia == "Secante":
            if (d + dp) / 2 - s <= TOL:
                p.append(Problema(ERRO, f"{base}.espacamento", f"{nome}: estacas secantes exigem sobreposição: "
                                                                f"s < (D + Dp)/2 = {(d + dp) / 2:.2f} m."))
            elif 2 * s < max(d, dp) - TOL:
                p.append(Problema(ERRO, f"{base}.espacamento", f"{nome}: as secundárias (a 2·s = {2 * s:.2f} m) se "
                                                                f"cortam: 2·s deve ser ≥ máx(D, Dp) = "
                                                                f"{max(d, dp):.2f} m."))
        if c.largura_viga < max(d, dp) - TOL:
            p.append(Problema(ERRO, f"{base}.largura_viga", f"{nome}: a viga de coroamento ({c.largura_viga:.2f} m) "
                                                             f"deve ser pelo menos da largura da estaca "
                                                             f"({max(d, dp):.2f} m)."))
    for campo in ("fck", "cobrimento"):
        v = getattr(c, campo)
        if v is not None and not _positivo(v):
            p.append(Problema(ERRO, f"{base}.{campo}", f"{nome}: {campo} deve ser positivo (ou o do edifício)."))
    if c.nivel_agua_escavado is not None and not _finito(c.nivel_agua_escavado):
        p.append(Problema(ERRO, f"{base}.nivel_agua_escavado", f"{nome}: cota do NA da escavação inválida."))
    if c.sondagem is not None and not (isinstance(c.sondagem, str) and c.sondagem):
        p.append(Problema(ERRO, f"{base}.sondagem", f"{nome}: sondagem inválida (o id do furo, ou vazio = a mais próxima)."))
    p.extend(Problema(ERRO, caminho, f"{nome}: {msg[:-1]} (ou vazio = o do edifício).")
             for caminho, msg in erros_faixas(sobreposicao_empuxo(c), base))
    return p


# ------------------------------------------------------------------------------------------------- empuxo


def sobreposicao_empuxo(c: CortinaEstacas) -> dict[str, Any]:
    from estructo.modelo.empuxo import CAMPOS_EMPUXO
    return {k: getattr(c, k) for k in CAMPOS_EMPUXO if getattr(c, k, None) is not None}


def empuxo_efetivo(edificio, c: CortinaEstacas, projeto=None):
    """O `Empuxo` desta cortina: o do edifício com os campos que ela sobrepõe (a mesma regra do muro, inclusive o γsat
    vazio pelo critério `muros_gama_sat`)."""
    from estructo.modelo.muros import empuxo_efetivo as do_muro
    return do_muro(edificio, c, projeto)
