"""K.9b1 (D-113, D-115): geometria do lance de escada. Sem Qt e sem cálculo de esforço.

Hipóteses (D-115):
- número de espelhos n = desnível / espelho (inteiro; a validação exige que feche a 5 mm); o lance tem n − 1 pisos em
  planta, porque o último espelho sobe para o piso de chegada (patamar ou planta);
- a laje do lance segue a linha dos degraus: tg α = espelho / piso; espessura `h` medida na perpendicular à rampa;
- peso próprio por m² em projeção horizontal: γ · (h / cos α + e / 2), laje inclinada mais o triângulo médio dos
  degraus (Araújo, Curso de Concreto Armado, v. 4, cap. de escadas); volume = (h / cos α + e / 2) × comprimento da
  linha de subida × largura. As pontas da laje (corte vertical ou perpendicular) ficam fora, diferença de ordem h²;
- cargas lançadas valem na área em projeção horizontal (comprimento × largura).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.modelo import escadas_giro as eg

TOL_DESNIVEL = 0.005        # m: n espelhos têm de fechar o desnível a 5 mm
TOL_PISO = 0.01             # m: linha de subida diferente de (n − 1) pisos a mais de 1 cm dá aviso


def subida(e) -> float:
    """m: do pé ao topo (desnível do pé menos o do topo, os dois positivos para baixo)."""
    return float(e.desnivel_inicio) - float(e.desnivel_fim)


def subida_acabada(e) -> float:
    """m (K.9b4, D-116): do piso acabado de partida ao de chegada, subida + camada de chegada − camada de partida."""
    return subida(e) + float(getattr(e, "camada_topo", 0.0)) - float(getattr(e, "camada_pe", 0.0))


def numero_de_espelhos(e) -> int:
    """n espelhos acabados iguais: desnível acabado / espelho (sem camadas, o desnível estrutural, D-115)."""
    return int(round(subida_acabada(e) / float(e.espelho))) if e.espelho else 0


def deslocamento_do_concreto(e) -> float:
    """m (K.9b4): quanto os degraus de concreto ficam acima de "pé + k·espelho": camada de partida − camada dos
    degraus. O perfil dos degraus é o acabado, descido da camada dos degraus."""
    return float(getattr(e, "camada_pe", 0.0)) - float(getattr(e, "camada_degraus", 0.0))


def espelhos_de_concreto(e) -> list[float]:
    """m (K.9b4, D-116): os n espelhos da estrutura. Primeiro = espelho + c_pé − c_d; do meio = espelho; último =
    espelho + c_d − c_topo (piso acabado de partida em S0 + c_pé, degrau acabado k em S0 + c_pé + k·e, concreto em
    − c_d). A soma é a subida estrutural."""
    n = numero_de_espelhos(e)
    if n < 1:
        return []
    esp, c_d = float(e.espelho), float(getattr(e, "camada_degraus", 0.0))
    if n == 1:
        return [subida(e)]
    return [esp + deslocamento_do_concreto(e)] + [esp] * (n - 2) + [esp + c_d - float(getattr(e, "camada_topo", 0.0))]


def comprimento(e) -> float:
    """m: comprimento da linha de subida em planta."""
    if muda_de_direcao(e):
        return eg.comprimento(e)
    return math.dist(e.pontos[0], e.pontos[1]) if len(e.pontos) == 2 else 0.0


def direcao(e) -> tuple[float, float]:
    (x0, y0), (x1, y1) = e.pontos
    c = math.dist((x0, y0), (x1, y1))
    return (x1 - x0) / c, (y1 - y0) / c


def muda_de_direcao(e) -> bool:
    """K.9d4: em L, em U e helicoidal, com a geometria em `escadas_giro`."""
    return tipo(e) in ("Em L", "Em U", "Helicoidal")


def um_sobre_cos(e) -> float:
    """1 / cos α com tg α = espelho / piso."""
    return math.sqrt(1.0 + (float(e.espelho) / float(e.piso)) ** 2)


def espessura_media(e) -> float:
    """m: espessura equivalente em projeção horizontal, h / cos α + e / 2."""
    return float(e.espessura) * um_sobre_cos(e) + float(e.espelho) / 2


def area_projetada(e) -> float:
    if muda_de_direcao(e):
        return sum(eg.areas(e))
    return comprimento(e) * float(e.largura)


def tipo(e) -> str:
    return getattr(e, "tipo", "Lisa") or "Lisa"


def com_espelho(e) -> bool:
    """K.10g: degraus com espelho (bloco maciço e × p) ou sem (placa h). None = o padrão do tipo: sem espelho na espinha
    de peixe e no balanço (pedido de 13/11/2026: «os degraus podem ficar soltos, sem espelho»); na lisa e na plissada
    os degraus sempre têm espelho."""
    valor = getattr(e, "degraus_com_espelho", None)
    if tipo(e) not in ("Espinha de peixe", "Balanço"):
        return True
    return False if valor is None else bool(valor)


def espessura_do_degrau(e) -> float:
    """m, na vertical (K.10g): o degrau maciço tem a altura do espelho; a placa, a espessura h."""
    return float(e.espelho) if com_espelho(e) else float(e.espessura)


def altura_minima_da_viga(e) -> float:
    """m, na perpendicular à rampa (K.10g, geometria): no balanço o degrau k ocupa s de k·p a (k+1)·p e z de
    t_k − placa a t_k na face da viga, cujo topo é a reta t_0 + d + s·e/p. Cabe se o topo em s = k·p (t_k + d) passa
    o topo do degrau (d ≥ 0) e o fundo em s = (k+1)·p (t_k + d + e − h_v/cos α) fica sob o fundo do degrau:
    h_v/cos α ≥ e + d + placa, logo h_v ≥ (e + d + placa)·cos α. Na espinha de peixe e nos outros tipos, 0."""
    if tipo(e) != "Balanço":
        return 0.0
    vertical = float(e.espelho) + float(getattr(e, "posicao_degraus", 0.0) or 0.0) + espessura_do_degrau(e)
    # D-274 (decisão de 13/11/2026 15h14 Cuiabá): o desnível manual da viga (d, positivo para baixo, linear) entra: o
    # fundo em s = (k+1)·p desce a t_k + d_pos + e − d(s) − h_v/cos α, logo h_v/cos α ≥ e + d_pos + placa − d(s); o pior
    # caso é o menor d (d linear: numa das pontas)
    vertical = max(0.0, vertical - min(desniveis_da_viga(e)))
    # K.10l: com piso de ajuste, vale o trecho de menor inclinação (o maior cos α pede a maior h_v)
    lances = [u for _i0, _i1, u, patamar in trechos_da_linha(e) if not patamar]
    minima = vertical / min(lances) if lances else 0.0
    if indice_do_patamar(e) is not None:
        # K.10n2: sob o patamar o trecho é reto; a laje dele (t_p) pende da face da viga, cujo topo passa d acima do topo
        # do patamar: t_pat + d − d(s) − h_v ≤ t_pat − t_p, logo h_v ≥ d + t_p − d(s) (pior caso: o menor d)
        minima = max(minima, max(0.0, float(getattr(e, "posicao_degraus", 0.0) or 0.0) + espessura_do_patamar(e)
                                 - min(desniveis_da_viga(e))))
    return minima


def altura_da_viga(e) -> float:
    """m (K.10g): a altura informada ou, se não comporta os degraus do balanço, a mínima (a validação avisa)."""
    return max(float(e.viga_h), altura_minima_da_viga(e))


def volume_da_viga(e) -> float:
    """m³ (K.9b5): viga inclinada da espinha de peixe e do balanço, b × h (h na perpendicular à rampa) × L / cos α;
    h = `altura_da_viga` (K.10g)."""
    if tipo(e) not in ("Espinha de peixe", "Balanço"):
        return 0.0
    if ajuste_do_piso(e) is not None or indice_do_patamar(e) is not None:   # K.10l/K.10n: perfil exato
        return float(e.viga_b) * area_do_perfil(perfil_da_viga(e, 0.0))
    return float(e.viga_b) * altura_da_viga(e) * comprimento(e) * um_sobre_cos(e)


def tem_triangulos_de_ligacao(e) -> bool:
    """K.10k (pedido de 13/11/2026 14h30 Cuiabá): na espinha de peixe sem espelho, um triângulo de concreto liga cada
    placa à viga. Com espelho a viga passa dentro do degrau maciço; no balanço a viga é lateral: sem triângulo."""
    return tipo(e) == "Espinha de peixe" and not com_espelho(e)


def volume_dos_triangulos(e) -> float:
    """m³ (K.10k, geometria do K.10g): a placa k tem o fundo em t_k − h de s = k·p a (k+1)·p e o topo da viga é a reta
    t_0 − e − h + s·e/p, que toca o fundo da placa em s = (k+1)·p e fica e abaixo em s = k·p. O vão é o triângulo de
    catetos p e e na largura b da viga: b·e·p/2 por degrau, b·e·L/2 no lance (L = (n − 1)·p)."""
    if not tem_triangulos_de_ligacao(e):
        return 0.0
    # K.10m (revisão): com o desnível manual da viga (d positivo para baixo, linear de d0 a d1), a ligação desce junto:
    # trapézio de alturas e + d(s_k) na frente e d(s_{k+1}) atrás; somado no lance, b·(e·L/2 + L·(d0 + d1)/2)
    d0, d1 = desniveis_da_viga(e)
    # K.10n2: sob o patamar a viga encosta no fundo dele (sem o cateto e); fica só o trapézio do desnível, e a soma do
    # desnível linear no lance todo continua L·(d0 + d1)/2
    return float(e.viga_b) * (float(e.espelho) * (comprimento(e) - _comprimento_do_patamar(e))
                              + comprimento(e) * (d0 + d1)) / 2


def desniveis_da_viga(e) -> tuple[float, float]:
    """m (K.10m): desnível manual do topo da viga inclinada no início e no fim (positivo para baixo)."""
    return (float(getattr(e, "viga_desnivel_inicio", 0.0) or 0.0), float(getattr(e, "viga_desnivel_fim", 0.0) or 0.0))


def desnivel_da_viga(e, s: float) -> float:
    """m (K.10m): o desnível da viga no ponto s da linha (linear entre as pontas)."""
    d0, d1 = desniveis_da_viga(e)
    L = comprimento(e)
    return d0 + (d1 - d0) * s / L if L > 0 else d0


def area_inclinada(e) -> float:
    """D-1676: m² dos lances na inclinação deles, projeção × 1 / cos α. K.9d4: em L e em U o patamar fica em projeção."""
    if muda_de_direcao(e):
        lances, patamar = eg.areas(e)
        return lances * um_sobre_cos(e) + patamar
    return area_projetada(e) * um_sobre_cos(e)


def degraus_na_area_inclinada(e) -> float:
    """D-3872: m³ de degraus do lance liso por m² na inclinação dele: o volume menos a laje h na área inclinada. Sem piso de ajuste, e / 2 × cos α."""
    area = area_inclinada(e)
    return volume(e) / area - float(e.espessura)


def volume(e) -> float:
    """m³ por tipo (K.9b5, D-116; as pontas ficam fora, como na D-115):
    - lisa: (h / cos α + e / 2) × L × b (D-115);
    - plissada: dobra de espessura h seguindo espelho e piso: h × (e + p) por degrau, h × (e + p) / p × L × b em
      projeção (os cantos convexo e côncavo de cada degrau se compensam);
    - espinha de peixe e balanço (K.10g): degraus sem espelho (padrão, placas h × L × b) ou com espelho (maciços,
      decisão de 12/11/2026 14h58 para a espinha: e × L × b), mais a viga inclinada (`volume_da_viga`) e, na espinha
      sem espelho, os triângulos de ligação das placas com a viga (`volume_dos_triangulos`, K.10k).
    K.10l: com piso de ajuste, a lisa e a viga pelo perfil exato (`perfil_da_lisa`, `perfil_da_viga`) e a plissada
    h × (e + p_k) por degrau."""
    t = tipo(e)
    if muda_de_direcao(e):
        return eg.volume(e)
    # K.10l/K.10n: com piso de ajuste ou patamar, pela geometria de cada degrau
    ajuste = ajuste_do_piso(e) is not None or indice_do_patamar(e) is not None
    if t == "Plissada":
        if ajuste:
            h, pat = float(e.espessura), indice_do_patamar(e)
            area = sum((float(getattr(e, "patamar_espessura", h) or h) if k == pat else h) * p + h * float(e.espelho)
                       for k, p in enumerate(pisos(e)))
            return area * float(e.largura)
        return float(e.espessura) * (float(e.espelho) + float(e.piso)) / float(e.piso) * area_projetada(e)
    if t in ("Espinha de peixe", "Balanço"):
        # K.10n2: o patamar é uma laje de espessura t_p no comprimento dele
        c = _comprimento_do_patamar(e)
        placas = (espessura_do_degrau(e) * (comprimento(e) - c) + espessura_do_patamar(e) * c) * float(e.largura)
        return placas + volume_da_viga(e) + volume_dos_triangulos(e)
    if ajuste:
        return area_do_perfil(perfil_da_lisa(e)) * float(e.largura)
    return espessura_media(e) * area_projetada(e)


def faixa_da_viga(e) -> tuple[float, float] | None:
    """K.9b5: posição transversal da viga (m, de −largura/2 a +largura/2 à esquerda da subida): (início, fim). Espinha:
    centrada; balanço: por fora do lado escolhido (os degraus em balanço a partir da face dela)."""
    t, meia = tipo(e), float(e.largura) / 2
    if t == "Espinha de peixe":
        return -float(e.viga_b) / 2, float(e.viga_b) / 2
    if t == "Balanço":
        return (meia, meia + float(e.viga_b)) if e.lado_viga == "Esquerdo" else (-meia - float(e.viga_b), -meia)
    return None


def contorno(e) -> list[tuple[float, float]]:
    """Retângulo do lance em planta: a linha de subida no meio da largura (anti-horário a partir do pé, à direita). Nas
    escadas que mudam de direção, o contorno todo (`escadas_giro`)."""
    if muda_de_direcao(e):
        return eg.contorno(e)
    (x0, y0), (x1, y1) = e.pontos
    ux, uy = direcao(e)
    nx, ny = -uy * e.largura / 2, ux * e.largura / 2
    return [(x0 - nx, y0 - ny), (x1 - nx, y1 - ny), (x1 + nx, y1 + ny), (x0 + nx, y0 + ny)]


AJUSTES_PISO = ("Último", "Primeiro")       # K.10l (o mesmo de `elementos.AJUSTES_PISO`)


def indice_do_patamar(e) -> int | None:
    """K.10n (pedido de 13/11/2026 14h41–14h42): o piso (0 a n − 2) que é o patamar, o do degrau cujo topo fica na
    altura do patamar (m, do piso acabado de partida): k = round(altura / espelho) − 1. None sem patamar ou fora do
    lance (a validação recusa)."""
    alt = getattr(e, "patamar_altura", None)
    if alt is None or not e.espelho or muda_de_direcao(e):
        return None
    try:
        k = int(round(float(alt) / float(e.espelho))) - 1
    except (TypeError, ValueError, OverflowError):
        return None
    return k if 0 <= k <= numero_de_espelhos(e) - 2 else None


def _comprimento_do_patamar(e) -> float:
    return float(getattr(e, "patamar_comprimento", 0.0) or 0.0) if indice_do_patamar(e) is not None else 0.0


def espessura_do_patamar(e) -> float:
    return float(getattr(e, "patamar_espessura", 0.0) or e.espessura)


def topo_da_viga_no_pe(e, pe: float) -> float:
    """m (K.9b8/K.10g): cota do topo da viga inclinada no pé (s = 0), com o pé do concreto em `pe`: espinha com
    degrau maciço, pe (a viga passa pelo fundo do degrau no começo dele); espinha sem espelho, pe − h (a placa assenta
    pela aresta de trás); balanço, pe + e + d (d acima do topo de cada degrau no começo dele)."""
    if tipo(e) == "Espinha de peixe":
        return pe if com_espelho(e) else pe - espessura_do_degrau(e)
    return pe + float(e.espelho) + float(getattr(e, "posicao_degraus", 0.0) or 0.0)


def topo_da_viga_no_patamar(e, pe: float) -> float | None:
    """m (K.10n2): cota do trecho horizontal do topo da viga sob o patamar (topo dele t_pat = pe + (k + 1)·e): na
    espinha o fundo da laje do patamar (t_pat − t_p); no balanço d acima do topo dele (t_pat + d), como nos degraus.
    None sem patamar. D-275, decidida em 14/11/2026."""
    k = indice_do_patamar(e)
    if k is None:
        return None
    t_pat = pe + (k + 1) * float(e.espelho)
    if tipo(e) == "Espinha de peixe":
        return t_pat - espessura_do_patamar(e)
    return t_pat + float(getattr(e, "posicao_degraus", 0.0) or 0.0)


def ajuste_do_piso(e) -> float | None:
    """m (K.10l): a sobra que vai para o piso de ajuste, ou None quando não há ajuste: a linha (menos o patamar, K.10n)
    fecha com os pisos a `TOL_PISO` (todos iguais, como antes) ou não comporta os pisos normais (a ≤ 0; a validação
    avisa e os pisos ficam divididos igualmente). Com m pisos fora o patamar: a = (L − patamar) − (m − 1)·p."""
    n = numero_de_espelhos(e)
    m = n - 1 - (1 if indice_do_patamar(e) is not None else 0)
    if m < 2 or muda_de_direcao(e):
        return None
    resto, p = comprimento(e) - _comprimento_do_patamar(e), float(e.piso)
    if abs(resto - m * p) <= TOL_PISO:
        return None
    a = resto - (m - 1) * p
    return a if a > TOL_PISO else None


def pisos(e) -> list[float]:
    """m (K.10l, K.10n): os n − 1 pisos do pé ao topo. O do patamar tem o comprimento dele; dos outros, com ajuste, os
    normais têm `piso` e o de ajuste (`ajuste_piso`: o último, padrão, ou o primeiro) fica com a sobra; sem ajuste, o
    resto da linha dividido igualmente."""
    n = numero_de_espelhos(e)
    if n < 2:
        return []
    pat = indice_do_patamar(e)
    comp = _comprimento_do_patamar(e)
    resto = comprimento(e) - comp
    if pat is not None and resto <= 1e-9:          # a validação recusa; a geometria fica sem o patamar
        pat, comp, resto = None, 0.0, comprimento(e)
    m = n - 1 - (1 if pat is not None else 0)
    a = ajuste_do_piso(e) if (pat is not None) == (indice_do_patamar(e) is not None) else None
    if m == 0:
        saida = []
    elif a is None:
        saida = [resto / m] * m
    else:
        normais = [float(e.piso)] * (m - 1)
        saida = [a] + normais if getattr(e, "ajuste_piso", "Último") == "Primeiro" else normais + [a]
    if pat is not None:
        saida.insert(pat, comp)
    return saida


def inicios_dos_pisos(e) -> list[float]:
    """m: s_k, o começo de cada piso na linha de subida, e o fim (s_{n−1} = L): n valores."""
    s, saida = 0.0, [0.0]
    for p in pisos(e):
        s += p
        saida.append(s)
    if saida:
        saida[-1] = comprimento(e)
    return saida


def trechos_da_linha(e) -> list[tuple[int, int, float, bool]]:
    """K.10l/K.10n: os pisos agrupados em trechos (i0, i1, 1/cos α, patamar): pisos i0 a i1 − 1 de mesma largura, ou
    o patamar sozinho (1/cos α = 1). A linha dos degraus passa pelos cantos (s_k, k·e). Sem ajuste e sem patamar, um
    trecho só com 1/cos α = `um_sobre_cos` (tg α = espelho / piso, como antes)."""
    lista = pisos(e)
    pat = indice_do_patamar(e)
    if pat is not None and len(lista) != numero_de_espelhos(e) - 1:
        pat = None
    if ajuste_do_piso(e) is None and pat is None:
        return [(0, len(lista), um_sobre_cos(e), False)]
    esp = float(e.espelho)
    saida = []
    i = 0
    while i < len(lista):
        if i == pat:
            saida.append((i, i + 1, 1.0, True))
            i += 1
            continue
        j = i + 1
        while j < len(lista) and j != pat and abs(lista[j] - lista[i]) <= 1e-9:
            j += 1
        saida.append((i, j, math.sqrt(1.0 + (esp / lista[i]) ** 2), False))
        i = j
    return saida


def fundo_da_linha(e, z0: float, vertical, vertical_patamar=None) -> list[tuple[float, float]]:
    """K.10l/K.10n: a poligonal abaixo da linha dos degraus (que passa em (s_k, z0 + k·e)): em cada trecho, a reta
    paralela a ele a `vertical(1/cos α)` na vertical (h/cos α para a espessura h na perpendicular); no patamar, a reta
    horizontal a `vertical_patamar` abaixo do topo dele (z0 + (k + 1)·e; None = como um trecho comum). Retas vizinhas
    se encontram em s*; quando o encontro cai fora do lance (trecho curto e íngreme na ponta, revisão do K.10l), a reta
    de fora não entra. Pontos (s, z) de s = 0 a s = L."""
    esp = float(e.espelho)
    s_k = inicios_dos_pisos(e)
    L = comprimento(e)
    retas = []
    for i0, i1, u, patamar in trechos_da_linha(e):
        if patamar and vertical_patamar is not None:
            retas.append((0.0, z0 + (i0 + 1) * esp - vertical_patamar))
            continue
        m = (i1 - i0) * esp / (s_k[i1] - s_k[i0])
        retas.append((m, z0 + i0 * esp - m * s_k[i0] - vertical(u)))

    def z(reta, s):
        return reta[0] * s + reta[1]

    def encontro(a, b):
        return (b[1] - a[1]) / (a[0] - b[0])
    # revisão do K.10n: pilha de retas; uma reta cujo trecho útil some (o encontro com a seguinte cai antes do encontro
    # com a anterior) sai, e o encontro é refeito entre as vizinhas (o fundo segue paralelo a cada reta que fica)
    pilha = [retas[0]]
    for prox in retas[1:]:
        while pilha:
            atual = pilha[-1]
            if abs(atual[0] - prox[0]) <= 1e-12:
                if prox[1] < atual[1] - 1e-12:         # paralelas: fica a de baixo (a mais grossa)
                    pilha.pop()
                    continue
                prox = None
                break
            s = encontro(atual, prox)
            if s >= L - 1e-9:                          # a seguinte só começaria depois do fim do lance
                prox = None
                break
            inicio = encontro(pilha[-2], atual) if len(pilha) > 1 else 0.0
            if s <= inicio + 1e-9:
                pilha.pop()
                continue
            break
        if prox is not None:
            pilha.append(prox)
    pontos = [(0.0, z(pilha[0], 0.0))]
    for a, b in zip(pilha, pilha[1:]):
        s = encontro(a, b)
        pontos.append((s, z(a, s)))
    pontos.append((L, z(pilha[-1], L)))
    return pontos


def perfil_da_lisa(e, pe: float = 0.0) -> list[tuple[float, float]]:
    """K.9b7/K.10l: perfil (s, z) da lisa, anti-horário: o fundo (`fundo_da_linha` a h na perpendicular) e os degraus
    em cima (piso k de s_k a s_{k+1} na cota pé + (k + 1)·e, espelhos verticais)."""
    h, esp = float(e.espessura), float(e.espelho)
    s_k = inicios_dos_pisos(e)
    n_deg = len(s_k) - 1
    t_pat = float(getattr(e, "patamar_espessura", h) or h)
    perfil = fundo_da_linha(e, pe, lambda u: h * u, t_pat)            # K.10n: sob o patamar, a espessura dele
    perfil.append((s_k[-1], pe + n_deg * esp))
    for k in range(n_deg - 1, -1, -1):             # do topo para o pé: fim do piso k, começo do piso k
        perfil += [(s_k[k + 1], pe + (k + 1) * esp), (s_k[k], pe + (k + 1) * esp)]
    limpo = []
    for q in perfil:
        if not limpo or math.dist(q, limpo[-1]) > 1e-9:
            limpo.append(q)
    return limpo[:-1] if math.dist(limpo[0], limpo[-1]) <= 1e-9 else limpo


def _cantos_do_topo(e, topo0: float) -> tuple[list[tuple[float, float]], float | None]:
    """K.9b8/K.10l/K.10n2: cantos (s, z) do topo da viga inclinada, sem o desnível manual, e a cota do trecho do
    patamar (None sem patamar). Topo na poligonal (s_k, topo0 + k·e); sob o patamar horizontal
    (`topo_da_viga_no_patamar`, com o pé tirado de topo0), subindo ou descendo na vertical até a reta do lance."""
    esp = float(e.espelho)
    s_k = inicios_dos_pisos(e)
    z_pat = topo_da_viga_no_patamar(e, topo0 - (topo_da_viga_no_pe(e, 0.0)))
    cantos = []
    for i0, i1, _u, patamar in trechos_da_linha(e):
        cantos.append((s_k[i0], topo0 + i0 * esp))
        if patamar and z_pat is not None:
            cantos += [(s_k[i0], z_pat), (s_k[i1], z_pat)]
        cantos.append((s_k[i1], topo0 + i1 * esp))
    return [q for i, q in enumerate(cantos) if i == 0 or math.dist(q, cantos[i - 1]) > 1e-9], z_pat


def topo_da_viga(e, topo0: float) -> list[tuple[float, float]]:
    """K.10d1: a linha do topo da viga inclinada, (s, z) do pé ao topo, com o desnível manual (K.10m)."""
    return [(s, z - desnivel_da_viga(e, s)) for s, z in _cantos_do_topo(e, topo0)[0]]


def perfil_da_viga(e, topo0: float) -> list[tuple[float, float]]:
    """K.9b8/K.10l: perfil (s, z) da viga inclinada da espinha e do balanço: topo na poligonal (s_k, topo0 + k·e),
    fundo a h_v na perpendicular (`altura_da_viga`) de cada trecho."""
    hv, esp = altura_da_viga(e), float(e.espelho)
    # K.10n2: sob o patamar o fundo é horizontal, h_v abaixo do topo (trecho reto)
    cantos, z_pat = _cantos_do_topo(e, topo0)
    vp = None if z_pat is None else topo0 + (indice_do_patamar(e) + 1) * esp - z_pat + hv
    perfil = fundo_da_linha(e, topo0, lambda u: hv * u, vp) + cantos[::-1]
    # K.10m (pedido de 13/11/2026 14h40): desnível manual da viga no início e no fim (m, positivo para baixo, como o
    # desnível das vigas), linear ao longo da linha: z − d0 − (d1 − d0)·s/L. É um cisalhamento vertical: a altura
    # vertical e a área do perfil (o volume) não mudam
    return [(s, z - desnivel_da_viga(e, s)) for s, z in perfil]


def area_do_perfil(perfil) -> float:
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(perfil, perfil[1:] + perfil[:1]))) / 2


def degraus(e) -> list[tuple[list[tuple[float, float]], int]]:
    """Os n − 1 degraus em planta, do pé ao topo: (retângulo, k), cada um com o seu piso (`pisos`, K.10l: os normais e
    o de ajuste; sem ajuste, a linha dividida igualmente)."""
    n = numero_de_espelhos(e)
    if n < 2:
        return []
    (x0, y0), _ = e.pontos
    ux, uy = direcao(e)
    s_k = inicios_dos_pisos(e)
    nx, ny = -uy * e.largura / 2, ux * e.largura / 2
    saida = []
    for k in range(n - 1):
        a = (x0 + ux * s_k[k], y0 + uy * s_k[k])
        b = (x0 + ux * s_k[k + 1], y0 + uy * s_k[k + 1])
        saida.append(([(a[0] - nx, a[1] - ny), (b[0] - nx, b[1] - ny), (b[0] + nx, b[1] + ny), (a[0] + nx, a[1] + ny)],
                      k))
    return saida


ESPELHO_ALVO = 0.175        # m: espelho de partida do lançamento por dois cliques (K.9b3), ajustado para fechar


def desnivel_da_planta_abaixo(edificio, pavimento_id: str) -> float:
    """m: o desnível do pé da escada lançada na planta, para chegar ao piso de baixo. Planta que se repete: a altura
    dela (a ocorrência de baixo é ela mesma, da 2.ª em diante). Senão, da cota da planta à da ocorrência logo abaixo (a
    altura do lance de baixo). Sem planta abaixo, a altura da própria planta (a ponta fica sem grelha e a K.9b2
    avisa)."""
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None:
        raise ValueError(f"planta {pavimento_id} não existe")
    if isinstance(pav.repeticoes, int) and pav.repeticoes > 1:
        return float(pav.pe_direito)
    abaixo = [i.cota for i in edificio.instancias() if i.cota < pav.cota - 1e-9]
    return float(pav.cota - max(abaixo)) if abaixo else float(pav.pe_direito)


def parametros_por_dois_pontos(edificio, pavimento_id: str, pe, topo, espelho_alvo: float = ESPELHO_ALVO) -> dict:
    """K.9b3: campos da escada lançada por dois cliques (pé e topo da linha de subida). O topo fica no nível da planta e
    o pé na planta de baixo (`desnivel_da_planta_abaixo`); n = desnível / `espelho_alvo` arredondado (pelo menos 2), o
    espelho é o desnível / n (fecha exato) e o piso é o comprimento / (n − 1) (os n − 1 pisos cabem na linha). O
    usuário corrige no painel."""
    pe, topo = (float(pe[0]), float(pe[1])), (float(topo[0]), float(topo[1]))
    if math.dist(pe, topo) <= 1e-6:
        raise ValueError("o pé e o topo da escada precisam ser pontos distintos")
    h = desnivel_da_planta_abaixo(edificio, pavimento_id)
    n = max(2, int(round(h / espelho_alvo)))
    return {"pontos": [pe, topo], "desnivel_inicio": h, "desnivel_fim": 0.0, "espelho": h / n,
            "piso": math.dist(pe, topo) / (n - 1)}


TOL_CLIQUE_APOIO = 0.05      # m: clique a até 5 cm da borda do elemento conta como sobre ele (hipótese de interface)
PRIORIDADE_APOIO = ("Pilar", "Bloco", "Viga", "Muro", "Laje")


def _distancia_ao_segmento(p, a, b) -> tuple[float, tuple[float, float]]:
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    n2 = dx * dx + dy * dy
    t = 0.0 if n2 <= 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / n2))
    q = (ax + t * dx, ay + t * dy)
    return math.dist(p, q), q


def apoio_no_ponto(edificio, pavimento_id: str, ponto, tol: float = TOL_CLIQUE_APOIO):
    """K.10h: (tipo de apoio, id, ponto travado) do elemento sob o clique na planta `pavimento_id`, ou None. Vale o
    contorno em planta dos sólidos do elemento naquela planta (`geometria.solidos`), com a tolerância `tol`; prioridade
    pilar, bloco, viga, muro, laje (o menor elemento primeiro). Na viga o ponto trava na projeção sobre o eixo, como a
    viga trava no apoio; nos outros fica o ponto clicado."""
    from estructo.geometria import poligonos as pg
    from estructo.geometria.solidos import solidos_do_elemento
    from estructo.modelo.elementos import tipo_de_apoio
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None:
        return None
    p = (float(ponto[0]), float(ponto[1]))
    candidatos = [("Pilar", x) for x in edificio.pilares if x.lance(pavimento_id) is not None]
    candidatos += [(tipo_de_apoio(t), x) for t, lista in (("BlocoEstacas", pav.blocos), ("Viga", pav.vigas),
                                                          ("Muro", pav.muros), ("Laje", pav.lajes)) for x in lista]
    achados = []
    for tipo_ap, obj in candidatos:
        try:
            prismas = [s for s in solidos_do_elemento(edificio, obj.id) if s.pavimento_id == pavimento_id]
        except (TypeError, ValueError, ZeroDivisionError, IndexError, AttributeError):
            continue
        for s in prismas:
            c = [tuple(q) for q in s.contorno]
            if len(c) < 3:
                continue
            dentro = pg.ponto_no_poligono(p, c) != pg.FORA
            perto = min(_distancia_ao_segmento(p, c[i], c[(i + 1) % len(c)])[0] for i in range(len(c))) <= tol
            if dentro or perto:
                achados.append((tipo_ap, obj))
                break
    if not achados:
        return None
    tipo_ap, obj = min(achados, key=lambda a: PRIORIDADE_APOIO.index(a[0]))
    travado = p
    if tipo_ap == "Viga" and len(obj.pontos) >= 2:
        travado = min((_distancia_ao_segmento(p, a, b) for a, b in zip(obj.pontos, obj.pontos[1:])),
                      key=lambda d: d[0])[1]
    return tipo_ap, obj.id, (float(travado[0]), float(travado[1]))


def subidas_do_lancamento(edificio, nivel_inicio, nivel_fim) -> list[float]:
    """K.10h (revisão): a subida (m) em cada ocorrência da planta onde a escada morre. `ValueError` se o nível de
    início não fica abaixo do de chegada em alguma ocorrência, ou se a subida muda de uma ocorrência para outra (por
    exemplo, nascer num pavimento que não se repete e morrer num que se repete: a cota de baixo é uma só, a de cima
    sobe a cada repetição, e uma escada só não serve a todas)."""
    from dataclasses import replace
    from estructo.modelo import niveis as nv
    if nivel_fim is None or nivel_fim.pavimento is None:
        raise ValueError("escolha o pavimento onde a escada morre")
    dono = nivel_fim.pavimento
    fim = replace(nivel_fim, pavimento=None)
    pav = nv._pavimento(edificio, dono)
    subidas = []
    for k in range(1, nv.repeticoes(pav) + 1):
        plano = nv.cota_da_planta(edificio, dono, k)
        c_ini = (plano - desnivel_da_planta_abaixo(edificio, dono) if nivel_inicio is None
                 else nv.cota(nivel_inicio, edificio, dono, k))
        c_fim = nv.cota(fim, edificio, dono, k)
        if c_ini >= c_fim - nv.TOL_COTA:
            raise ValueError("o nível onde a escada nasce tem de ficar abaixo do nível onde ela morre")
        subidas.append(round(c_fim - c_ini, nv.CASAS))
    if max(subidas) - min(subidas) > TOL_DESNIVEL:
        de = nv._pavimento(edificio, nivel_inicio.pavimento).nome if nivel_inicio is not None else "a planta de baixo"
        raise ValueError(f"{pav.nome} se repete {len(subidas)} vezes e o desnível até {de} muda a cada repetição "
                         f"(de {min(subidas):.2f} a {max(subidas):.2f} m)".replace(".", ",")
                         + "; escolha «Planta de baixo» ou um nível do próprio pavimento onde ela morre")
    return subidas


CRITERIOS_CONFORTO = ("escadas_blondel_min", "escadas_blondel_max", "escadas_espelho_min", "escadas_espelho_max",
                      "escadas_piso_min", "escadas_piso_max", "escadas_modulo_piso")


def limites_de_conforto(projeto=None, edificio=None, elemento: str | None = None) -> dict[str, float]:
    """K.10j: as faixas de conforto dos critérios (Central de critérios, categoria Escadas) no ponto; sem projeto, os
    padrões do catálogo. Chaves sem o prefixo: blondel_min, blondel_max, espelho_min, espelho_max, piso_min, piso_max e
    modulo_piso (K.10l)."""
    from estructo import criterios as cr
    saida = {}
    for chave in CRITERIOS_CONFORTO:
        if projeto is None:
            v = cr.POR_CHAVE[chave].padrao
        else:
            norma = getattr(edificio, "norma", None) or getattr(projeto, "norma", "")
            v = cr.valor_efetivo(chave, getattr(projeto, "criterios", []), norma,
                                 edificio=getattr(edificio, "id", None), elemento=elemento).valor
        saida[chave.removeprefix("escadas_")] = float(v)
    return saida


def degraus_por_conforto(subida: float, comprimento_linha: float, limites: dict | None = None) -> tuple[int, float, float, bool]:
    """K.10j e K.10l (pedidos de 13/11/2026 14h22 e 14h32): (n espelhos, espelho, piso, atende) para a subida e a linha
    de subida dadas (os dois pontos clicados ficam). O espelho fecha a subida (e = subida / n, pode ser quebrado); o
    piso é múltiplo do módulo (5 cm, critério `escadas_modulo_piso`); dos n − 1 pisos, n − 2 têm o piso e o de ajuste
    (primeiro ou último, `pisos`) fica com a sobra a = L − (n − 2)·p, que tem de ser positiva. Ordem de escolha:
    1) a soma das distâncias de 2e + p, e e p às faixas (0 = atende); 2) a distância do ajuste à faixa do piso (o
    ajuste mais perto de um piso normal); 3) 2e + p mais perto do meio da faixa. Os pesos iguais em 1) são hipótese
    (as três faixas em metros, somadas). `atende` diz se os degraus normais ficam nas três faixas (o ajuste fora da
    faixa vira aviso na Central)."""
    lim = {**limites_de_conforto(), **(limites or {})}
    if subida <= 0 or comprimento_linha <= 0:
        raise ValueError("subida e linha de subida precisam ser positivas")
    modulo = float(lim.get("modulo_piso") or 0.05)

    def fora(v, a, b):
        return max(a - v, 0.0, v - b)
    meio = (lim["blondel_min"] + lim["blondel_max"]) / 2
    multiplos = range(max(1, math.floor((lim["piso_min"] - modulo) / modulo)),
                      math.ceil((lim["piso_max"] + modulo) / modulo) + 1)
    melhor = None
    n_max = max(3, int(subida / 0.05) + 2)                 # espelho de 5 cm é o menor que faz sentido procurar
    for n in range(2, n_max + 1):
        e = subida / n
        for m in multiplos:
            p = round(m * modulo, 9)
            ajuste = comprimento_linha - (n - 2) * p
            if ajuste <= 1e-6:
                continue
            if n == 2:
                p = ajuste                                 # um piso só: a linha toda
            b = 2 * e + p
            desvio = (fora(b, lim["blondel_min"], lim["blondel_max"]) + fora(e, lim["espelho_min"], lim["espelho_max"])
                      + fora(p, lim["piso_min"], lim["piso_max"]))
            chave = (round(desvio, 12), round(fora(ajuste, lim["piso_min"], lim["piso_max"]), 12), abs(b - meio))
            if melhor is None or chave < melhor[0]:
                melhor = (chave, n, e, p)
    if melhor is None:
        raise ValueError("a linha de subida não comporta os degraus")
    (desvio, _a, _d), n, e, p = melhor
    return n, e, p, desvio <= 1e-12


def campos_do_lancamento(edificio, nivel_inicio, nivel_fim, pe, topo, apoios=(), limites: dict | None = None,
                         tipo: str = "Lisa", direcao=None, largura: float = 1.20) -> dict:
    """K.10h: campos da escada lançada pelo diálogo (pavimento ou nível auxiliar onde nasce e onde morre) e pelos dois
    cliques. A escada pertence à planta onde morre (`pavimento`, como no K.9b3: o topo no nível dela); o nível do fim
    guarda pavimento None (a própria planta). Espelho e piso pelo conforto (`degraus_por_conforto`, K.10j): o espelho
    fecha a subida exato e os pisos são múltiplos de 5 cm, com a sobra na última pisada (K.10l, `ajuste_piso`). Os
    desníveis saem dos níveis (`niveis.cota`, ocorrência 1). K.9d4: com `direcao` (o terceiro clique das escadas em L, em
    U e helicoidal), a geometria sai de `escadas_giro.campos_pelos_cliques`."""
    from dataclasses import replace
    from estructo.modelo import niveis as nv
    pe, topo = (float(pe[0]), float(pe[1])), (float(topo[0]), float(topo[1]))
    if math.dist(pe, topo) <= 1e-6:
        raise ValueError("o pé e o topo da escada precisam ser pontos distintos")
    subidas_do_lancamento(edificio, nivel_inicio, nivel_fim)       # recusa nível invertido e subida que muda
    dono = nivel_fim.pavimento
    fim = replace(nivel_fim, pavimento=None)
    plano = nv.cota_da_planta(edificio, dono, 1)
    c_fim = nv.cota(fim, edificio, dono)
    # nível onde nasce None = «planta de baixo» (o K.9b3: `desnivel_da_planta_abaixo`, que na planta repetida é a
    # ocorrência de baixo dela mesma), sem vínculo
    c_ini = plano - desnivel_da_planta_abaixo(edificio, dono) if nivel_inicio is None else nv.cota(nivel_inicio, edificio,
                                                                                                    dono)
    if c_ini >= c_fim - nv.TOL_COTA:
        raise ValueError("o nível onde a escada nasce tem de ficar abaixo do nível onde ela morre")
    subida = c_fim - c_ini
    comuns = {"pavimento": dono, "nivel_inicio": nivel_inicio, "nivel_fim": fim,
              "desnivel_inicio": round(plano - c_ini, nv.CASAS), "desnivel_fim": round(plano - c_fim, nv.CASAS),
              "apoios": list(apoios)}
    if direcao is not None:                                       # K.9d4: em L, em U e helicoidal
        direcao = (float(direcao[0]), float(direcao[1]))
        return {**comuns, "pontos": [pe, direcao],
                **eg.campos_pelos_cliques(tipo, subida, pe, topo, direcao, largura,
                                          {**limites_de_conforto(), **(limites or {})})}
    n, espelho, piso, _atende = degraus_por_conforto(subida, math.dist(pe, topo), limites)   # K.10j
    return {**comuns, "pontos": [pe, topo], "espelho": espelho, "piso": piso}


def planta_de_baixo(edificio, pavimento_id: str) -> str:
    """K.10h: a planta onde se clica o pé da escada que nasce na «planta de baixo»: a própria, se ela se repete (a
    ocorrência de baixo tem os mesmos elementos); senão a de cota logo abaixo; sem planta abaixo, a própria."""
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None:
        raise ValueError(f"planta {pavimento_id} não existe")
    if isinstance(pav.repeticoes, int) and pav.repeticoes > 1:
        return pav.id
    abaixo = [p for p in edificio.pavimentos if float(p.cota) < float(pav.cota) - 1e-9]
    return max(abaixo, key=lambda p: float(p.cota)).id if abaixo else pav.id


FOLGA_CAIXA_ESCADA = 0.50    # m: folga em planta da caixa de corte do «Abrir em 3D» (hipótese de interface)
TOL_ALTURA_APOIO = 0.50      # m: peça do apoio a até isto da altura da escada entra na caixa (hipótese de interface)


def caixa_da_escada(edificio, escada_id: str, folga: float = FOLGA_CAIXA_ESCADA):
    """K.10e: caixa (mínimo, máximo) do «Abrir em 3D»: em planta, a escada e os pilares e blocos de apoio inteiros,
    mais a folga (vigas, lajes e muros de apoio entram só no trecho junto da escada); em z, da cota mais baixa à mais
    alta da escada (1.ª ocorrência) e das peças dos apoios nessa altura (a viga e a laje aparecem com a altura toda).
    None se a escada não tem sólidos."""
    from estructo.geometria.solidos import solidos_do_elemento
    from estructo.modelo.comandos import ComandoRecusado, localizar
    escada = localizar(edificio, escada_id)[3]
    pecas = [s for s in solidos_do_elemento(edificio, escada_id) if s.ocorrencia == 1]   # planta repetida: a 1.ª
    if not pecas:
        return None
    xs = [q[0] for s in pecas for q in s.contorno]
    ys = [q[1] for s in pecas for q in s.contorno]
    zs = [z for s in pecas for z in (s.z0, s.z1)]
    ez0, ez1 = min(zs), max(zs)
    for a in getattr(escada, "apoios", []) or []:
        try:
            solidos = solidos_do_elemento(edificio, a.elemento_id)
        except (ComandoRecusado, TypeError, ValueError, ZeroDivisionError, IndexError, AttributeError):
            continue
        # só as peças do apoio na altura da escada (com meio metro de tolerância): as outras ocorrências e os
        # outros lances do pilar ficam fora
        solidos = [s for s in solidos if s.z1 >= ez0 - TOL_ALTURA_APOIO and s.z0 <= ez1 + TOL_ALTURA_APOIO]
        zs += [z for s in solidos for z in (s.z0, s.z1)]
        if a.tipo in ("Pilar", "Bloco"):
            xs += [q[0] for s in solidos for q in s.contorno]
            ys += [q[1] for s in solidos for q in s.contorno]
    return ((min(xs) - folga, min(ys) - folga, min(zs) - 0.05), (max(xs) + folga, max(ys) + folga, max(zs) + 0.05))


def linhas_da_planta(e, tamanho_seta: float | None = None) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """K.9b3: o que a planta desenha dentro do contorno do lance: as divisas dos degraus (n − 2 linhas na largura) e a
    seta de subida no meio da largura, do pé ao topo, com a ponta no topo (pernas a ±30°, de um quarto da largura,
    no máximo um quarto do comprimento)."""
    if muda_de_direcao(e):
        return eg.linhas(e)
    n = numero_de_espelhos(e)
    (x0, y0), (x1, y1) = e.pontos
    ux, uy = direcao(e)
    comp = comprimento(e)
    nx, ny = -uy * e.largura / 2, ux * e.largura / 2
    saida = []
    if n >= 3:
        passo = comp / (n - 1)
        for k in range(1, n - 1):
            cx, cy = x0 + ux * passo * k, y0 + uy * passo * k
            saida.append(((cx - nx, cy - ny), (cx + nx, cy + ny)))
    saida.append(((x0, y0), (x1, y1)))
    faixa = faixa_da_viga(e)                         # K.9b5: as faces da viga da espinha de peixe e do balanço
    if faixa is not None:
        for t in faixa:
            ox, oy = -uy * t, ux * t
            saida.append(((x0 + ox, y0 + oy), (x1 + ox, y1 + oy)))
        if tipo(e) == "Balanço":                     # a viga fica por fora do lance: fecha as pontas dela
            for px, py in ((x0, y0), (x1, y1)):
                saida.append(((px - uy * faixa[0], py + ux * faixa[0]), (px - uy * faixa[1], py + ux * faixa[1])))
    perna = tamanho_seta if tamanho_seta is not None else min(e.largura / 4, comp / 4)
    for s in (1, -1):
        c, si = math.cos(math.radians(30)), math.sin(math.radians(30)) * s
        bx, by = -(ux * c - uy * si), -(uy * c + ux * si)           # a direção de volta, girada ±30°
        saida.append(((x1, y1), (x1 + bx * perna, y1 + by * perna)))
    return saida


def validar_apoios_escada(edificio, e, base: str) -> list:
    """K.10b: cada apoio um `ApoioEscada` com tipo, extremo e ligação conhecidos; sem duplicata (o mesmo elemento no
    mesmo extremo); o tipo bate com o elemento. Elemento que não existe mais (apagado depois) é só aviso: a escada não é
    apagada em cascata e o comando que apaga não é recusado; o apoio novo num elemento inexistente o comando já recusa
    (`comandos._preparar_niveis_e_apoios`)."""
    from estructo.modelo import AVISO, ERRO, Problema
    from estructo.modelo import elementos as el
    from estructo.modelo.comandos import ComandoRecusado, localizar
    nome = e.nome or "Escada"
    apoios = getattr(e, "apoios", [])
    if not isinstance(apoios, list):
        return [Problema(ERRO, f"{base}.apoios", f"{nome}: apoios inválidos.")]
    p: list = []
    vistos: set = set()
    for i, a in enumerate(apoios):
        ba = f"{base}.apoios[{i}]"
        if not isinstance(a, el.ApoioEscada) or not isinstance(a.elemento_id, str) or not a.elemento_id:
            p.append(Problema(ERRO, ba, f"{nome}: apoio {i + 1} inválido."))
            continue
        if a.tipo not in el.TIPOS_APOIO_ESCADA:
            p.append(Problema(ERRO, f"{ba}.tipo", f"{nome}: o tipo do apoio {i + 1} deve ser Viga, Pilar, Laje, Muro ou Bloco."))
        if a.extremo not in el.EXTREMOS_APOIO_ESCADA:
            p.append(Problema(ERRO, f"{ba}.extremo", f"{nome}: o extremo do apoio {i + 1} deve ser Início, Fim ou "
                                                       "Patamar."))
        if a.ligacao not in el.LIGACOES_APOIO_ESCADA:
            p.append(Problema(ERRO, f"{ba}.ligacao", f"{nome}: a ligação do apoio {i + 1} deve ser Articulada ou "
                                                       "Engastada."))
        chave = (a.elemento_id, a.extremo)
        if chave in vistos:
            p.append(Problema(ERRO, ba, f"{nome}: apoio repetido (o mesmo elemento no extremo {a.extremo})."))
        vistos.add(chave)
        try:
            tipo, _pav, _k, obj = localizar(edificio, a.elemento_id)
        except ComandoRecusado:
            p.append(Problema(AVISO, ba, f"{nome}: o elemento de apoio {i + 1} ({a.tipo}) não existe mais; escolha "
                                         "outro apoio ou remova este."))
            continue
        tipo = el.tipo_de_apoio(tipo)
        if tipo != a.tipo:
            p.append(Problema(ERRO, f"{ba}.tipo", f"{nome}: o apoio {getattr(obj, 'nome', '')} é {tipo}, não {a.tipo}."))
    return p


# --------------------------------------------------------------------------------------- K.10d1: a viga do balanço


@dataclass(frozen=True)
class VigaInclinada:
    """K.10d1 (pedido do Eng. Rodrigo de 13/11/2026 12h34; contrato com a frente de Análise, 14/11/2026): a viga
    inclinada da escada em balanço como barra do modelo, numa ocorrência da planta.

    - `vertices`: (x, y, z) em m, no eixo da viga em planta e na cota absoluta do TOPO da seção, do pé ao topo (o
      pórtico desce h/2 por offset, como nas outras vigas). Com patamar, o trecho dele é horizontal e as pontas dele
      podem ter um salto vertical (dois vértices de mesmo x, y): elo rígido, sem carga;
    - `b`, `h`: m, a altura efetiva (`altura_da_viga`, na perpendicular à rampa);
    - `pilar_inicio` e `pilar_fim`: ids dos pilares dos apoios Início e Fim; `vertices[0]` e `vertices[-1]` são os
      pontos de chegada a eles;
    - `cargas[caso]`: um vetor global (qx, qy, qz) em kN/m de eixo por trecho entre vértices consecutivos (o peso
      próprio da viga, γ·b·h por metro de eixo, mais os degraus, o patamar e as cargas lançadas);
    - `excentricas[caso]`: a parte de `cargas` aplicada fora do eixo, no meio da largura dos degraus (tudo menos o peso
      da viga); `braco` (m) é a distância do eixo a essa linha, medida em planta na direção `normal` (unitária,
      perpendicular ao eixo, à esquerda da subida). A torção distribuída é m_t = q·braco (frente de Análise).
    Hipótese (a mesma do K.9b2, D-115): degraus, patamar e cargas lançadas uniformes em planta ao longo da linha de
    subida (total ÷ L por metro em projeção); por metro de eixo inclinado, × (comprimento em planta ÷ comprimento real)
    do trecho. O total é exato; com patamar mais grosso que os degraus a distribuição é aproximada (o excesso do
    patamar se espalha pelo lance). O peso da viga, γ·b·h por metro de eixo, passa um pouco o volume exato do perfil
    nos cantos do patamar (+0,17 % no caso do K.10n2): a favor da segurança.
    Sinal: `braco` é medido do eixo para a carga na direção `normal` (−t com a viga à esquerda), o oposto de
    `analitico.escadas.PontaEscada.braco_torcao` (+t com a viga à esquerda)."""
    escada_id: str
    nome: str
    pavimento_id: str
    ocorrencia: int
    vertices: tuple[tuple[float, float, float], ...]
    b: float
    h: float
    pilar_inicio: str
    pilar_fim: str
    braco: float
    normal: tuple[float, float]
    cargas: dict[str, tuple[tuple[float, float, float], ...]]
    excentricas: dict[str, tuple[tuple[float, float, float], ...]]


def viga_inclinada(edificio, escada, pavimento_id: str, ocorrencia: int, gama: float = 25.0) -> VigaInclinada | None:
    """K.10d1: a viga da escada em balanço na ocorrência, para o pórtico e a grelha (`VigaInclinada`). `gama` (kN/m³)
    é o peso específico do concreto armado do projeto (o chamador passa `cargas.somatorios.peso_especifico`). None se a
    escada não é em balanço, se falta pilar no apoio Início ou Fim (a Central já acusa o C-10), se a ocorrência não
    existe ou se a geometria é inválida (a validação acusa)."""
    from estructo.cargas.somatorios import CASO_DA_NATUREZA, _validas
    from estructo.modelo import pavimento_tipo as pt
    r = pt.ler(escada, pavimento_id, ocorrencia)
    if tipo(r) != "Balanço":
        return None
    existentes = {p.id for p in edificio.pilares}
    pilares: dict[str, str] = {}
    for a in getattr(r, "apoios", None) or ():
        if a.tipo == "Pilar" and a.extremo in ("Início", "Fim") and a.elemento_id in existentes:
            pilares.setdefault(a.extremo, a.elemento_id)
    if set(pilares) != {"Início", "Fim"}:
        return None
    cota = next((i.cota for i in edificio.instancias_de(pavimento_id) if i.indice == ocorrencia), None)
    if cota is None:
        return None
    try:
        L = comprimento(r)
        faixa = faixa_da_viga(r)
        ux, uy = direcao(r)
        pe = cota - float(r.desnivel_inicio) + deslocamento_do_concreto(r)
        topo = topo_da_viga(r, topo_da_viga_no_pe(r, pe))
        b, h = float(r.viga_b), altura_da_viga(r)
        placas = gama * (volume(r) - volume_da_viga(r))
        lancadas: dict[str, float] = {}
        for c in _validas(r):
            caso = CASO_DA_NATUREZA[c.natureza]
            lancadas[caso] = lancadas.get(caso, 0.0) + float(c.valor) * area_projetada(r)
    except (TypeError, ValueError, ZeroDivisionError, IndexError, AttributeError):
        return None
    if not (L > 0 and faixa is not None and all(math.isfinite(z) for _s, z in topo)):
        return None
    t = sum(faixa) / 2                                # o eixo da viga, à esquerda da subida
    (x0, y0) = (float(r.pontos[0][0]), float(r.pontos[0][1]))
    vertices = tuple((x0 + ux * s_ - uy * t, y0 + uy * s_ + ux * t, z) for s_, z in topo)
    trechos = []                                      # (comprimento em planta, comprimento real) de cada trecho
    for (s0, z0), (s1, z1) in zip(topo, topo[1:]):
        trechos.append((s1 - s0, math.hypot(s1 - s0, z1 - z0)))

    def por_metro(total_em_planta: float, com_viga: bool) -> tuple[tuple[float, float, float], ...]:
        saida = []
        for lh, l3 in trechos:
            if lh <= 1e-9 or l3 <= 1e-9:              # salto vertical sob a ponta do patamar: elo rígido, sem carga
                saida.append((0.0, 0.0, 0.0))
                continue
            q = total_em_planta / L * lh / l3 + (gama * b * h if com_viga else 0.0)
            saida.append((0.0, 0.0, -q))
        return tuple(saida)
    cargas = {"PP": por_metro(placas, True)}
    excentricas = {"PP": por_metro(placas, False)}
    for caso, total in lancadas.items():
        if caso == "PP":
            continue
        cargas[caso] = excentricas[caso] = por_metro(total, False)
    return VigaInclinada(escada.id, r.nome, pavimento_id, ocorrencia, vertices, b, h, pilares["Início"],
                         pilares["Fim"], -t, (-uy, ux), cargas, excentricas)
