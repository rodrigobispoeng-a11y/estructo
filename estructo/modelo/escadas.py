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
    return math.dist(e.pontos[0], e.pontos[1]) if len(e.pontos) == 2 else 0.0


def direcao(e) -> tuple[float, float]:
    (x0, y0), (x1, y1) = e.pontos
    c = comprimento(e)
    return (x1 - x0) / c, (y1 - y0) / c


def um_sobre_cos(e) -> float:
    """1 / cos α com tg α = espelho / piso."""
    return math.sqrt(1.0 + (float(e.espelho) / float(e.piso)) ** 2)


def espessura_media(e) -> float:
    """m: espessura equivalente em projeção horizontal, h / cos α + e / 2."""
    return float(e.espessura) * um_sobre_cos(e) + float(e.espelho) / 2


def area_projetada(e) -> float:
    return comprimento(e) * float(e.largura)


def tipo(e) -> str:
    return getattr(e, "tipo", "Lisa") or "Lisa"


def volume_da_viga(e) -> float:
    """m³ (K.9b5): viga inclinada da espinha de peixe e do balanço, b × h (h na perpendicular à rampa) × L / cos α."""
    if tipo(e) not in ("Espinha de peixe", "Balanço"):
        return 0.0
    return float(e.viga_b) * float(e.viga_h) * comprimento(e) * um_sobre_cos(e)


def volume(e) -> float:
    """m³ por tipo (K.9b5, D-116; as pontas ficam fora, como na D-115):
    - lisa: (h / cos α + e / 2) × L × b (D-115);
    - plissada: dobra de espessura h seguindo espelho e piso: h × (e + p) por degrau, h × (e + p) / p × L × b em
      projeção (os cantos convexo e côncavo de cada degrau se compensam);
    - espinha de peixe: degraus maciços (decisão do Eng. Rodrigo em 12/11/2026 14h58), cada um um bloco cheio de
      espelho × piso × largura sobre a viga: e × L × b, mais a viga inclinada (`volume_da_viga`); a espessura h não entra;
    - balanço: placas dos degraus h × L × b mais a viga inclinada."""
    t = tipo(e)
    if t == "Plissada":
        return float(e.espessura) * (float(e.espelho) + float(e.piso)) / float(e.piso) * area_projetada(e)
    if t == "Espinha de peixe":
        return float(e.espelho) * area_projetada(e) + volume_da_viga(e)
    if t == "Balanço":
        return float(e.espessura) * area_projetada(e) + volume_da_viga(e)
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
    """Retângulo do lance em planta: a linha de subida no meio da largura (anti-horário a partir do pé, à direita)."""
    (x0, y0), (x1, y1) = e.pontos
    ux, uy = direcao(e)
    nx, ny = -uy * e.largura / 2, ux * e.largura / 2
    return [(x0 - nx, y0 - ny), (x1 - nx, y1 - ny), (x1 + nx, y1 + ny), (x0 + nx, y0 + ny)]


def degraus(e) -> list[tuple[list[tuple[float, float]], int]]:
    """Os n − 1 degraus em planta, do pé ao topo: (retângulo, k), cada um com o piso dividido igualmente pelo
    comprimento da linha de subida (que a validação confere com os pisos)."""
    n = numero_de_espelhos(e)
    if n < 2:
        return []
    (x0, y0), _ = e.pontos
    ux, uy = direcao(e)
    passo = comprimento(e) / (n - 1)
    nx, ny = -uy * e.largura / 2, ux * e.largura / 2
    saida = []
    for k in range(n - 1):
        a = (x0 + ux * passo * k, y0 + uy * passo * k)
        b = (x0 + ux * passo * (k + 1), y0 + uy * passo * (k + 1))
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
        return float(pav.altura)
    abaixo = [i.cota for i in edificio.instancias() if i.cota < pav.cota - 1e-9]
    return float(pav.cota - max(abaixo)) if abaixo else float(pav.altura)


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


def linhas_da_planta(e, tamanho_seta: float | None = None) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """K.9b3: o que a planta desenha dentro do contorno do lance: as divisas dos degraus (n − 2 linhas na largura) e a
    seta de subida no meio da largura, do pé ao topo, com a ponta no topo (pernas a ±30°, de um quarto da largura,
    no máximo um quarto do comprimento)."""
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
            p.append(Problema(ERRO, f"{ba}.tipo", f"{nome}: o tipo do apoio {i + 1} deve ser Viga, Pilar, Laje ou Muro."))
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
        if tipo != a.tipo:
            p.append(Problema(ERRO, f"{ba}.tipo", f"{nome}: o apoio {getattr(obj, 'nome', '')} é {tipo}, não {a.tipo}."))
    return p
