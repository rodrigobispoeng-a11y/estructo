"""Dados de um projeto do CalcPunc (obra, critérios e lista de pilares) e a montagem da entrada da
rotina de cálculo, sem Streamlit.

Cada pilar é um dicionário no mesmo formato do arquivo de projeto (.json), em unidades de
entrada: comprimentos em cm, bitolas em mm, forças em tf, momentos em tf·m, tensões em MPa e
taxas em %. A interface edita esses dicionários; `entrada_do_pilar` os converte para a rotina de
cálculo (kN e cm), que é a mesma usada no cálculo em lote da fase 5.
"""

from __future__ import annotations

import copy
import json
import math

from . import calculo as calc
from . import geometria as geo
from . import parametros as pm

RETANGULAR, CIRCULAR, EM_L = "retangular", "circular", "L"
SECOES = {RETANGULAR: "Retangular", CIRCULAR: "Circular", EM_L: "Em L"}

INFORMAR, COBRIMENTO = "informar", "cobrimento"
MODOS_D = {INFORMAR: "Informar dx e dy", COBRIMENTO: "Pelo cobrimento e pelas bitolas"}

TAU_PD, FORCA_PD = "tau", "forca"
MODOS_PD = {TAU_PD: "τPd em C′ (MPa)", FORCA_PD: "Σ Pk,inf·sen α (tf)"}

# tratamento das vigas que chegam ao pilar (D54, D55): normal (como sem viga), armadura de
# punção só numa direção ou pilar não armado à punção
NORMAL, SO_X, SO_Y, SEM_PUNCAO = "normal", "so_x", "so_y", "sem_puncao"
TRATAMENTOS_VIGAS = {NORMAL: "Armar normalmente", SO_X: "Armar só em x",
                     SO_Y: "Armar só em y",
                     SEM_PUNCAO: "Sem armadura de punção"}
DIRECAO_DO_TRATAMENTO = {SO_X: "x", SO_Y: "y"}

# D57: força de um cabo depois das perdas (12 tf, valor do Rodrigo, 19/10/2026; CP 190 RB Ø12,7)
# e o piso de σcp com armadura ativa ("pelo menos 1 MPa"). Arquivos com outro P∞ guardam o seu.
P_CABO = 12.0                           # tf
SIGMA_CP_MIN_ATIVA = 1.0                # MPa

COLS_CARGAS = ["Nome", "Fk (tf)", "Mxk (tf·m)", "Myk (tf·m)"]
COLS_FUROS = ["Largura (cm)", "Altura (cm)", "x do centro (cm)", "y do centro (cm)"]

OBRA_EXEMPLO = {"obra": "", "cliente": "", "local": "", "empresa": "", "responsavel": "",
                "registro": ""}

# Exemplo dos memoriais de referência (validado na fase 1): pilar 50 × 20 cm, laje h = 18 cm, d = 15 cm
PILAR_EXEMPLO = {
    "nome": "P1",
    "secao": RETANGULAR,
    "b": 50.0,                          # cm, dimensão em x
    "h": 20.0,                          # cm, dimensão em y
    "diametro": 40.0,                   # cm (seção circular)
    "tx": 20.0,                         # cm, aba vertical do L, medida em x (seção em L, D29)
    "ty": 20.0,                         # cm, aba horizontal do L, medida em y
    "orientacao": "NE",                 # posição da reentrância do L: NE, NO, SO ou SE
    "posicao": "interno",
    "so_extremidades": False,           # D52: «Só as extremidades» (D46) neste pilar
    "tratamento_vigas": "normal",       # D54 e D55: normal, so_x, so_y ou sem_puncao
    "faces_viga": [],                   # D55: faces com viga (esquerda, direita, ...)
    "laje": {
        "h": 18.0,                      # cm
        "fck": 30.0,                    # MPa
        "modo_d": INFORMAR,
        "dx": 15.0,                     # cm, barras paralelas a x
        "dy": 15.0,                     # cm, barras paralelas a y
        "cobrimento": 2.5,              # cm (modo pelo cobrimento)
        "camada_externa": "x",          # direção das barras negativas mais próximas da face
        "neg_x_phi": 10.0, "neg_x_s": 18.0,      # mm, cm: armadura negativa paralela a x
        "neg_y_phi": 10.0, "neg_y_s": 18.0,
        "rho_digitado": True,           # True: usa rho_x e rho_y em vez das barras
        "rho_x": 0.3, "rho_y": 0.3,     # %
        "pos_x_phi": 10.0, "pos_x_s": 18.0,      # armadura positiva (colapso progressivo)
        "pos_y_phi": 10.0, "pos_y_s": 18.0,
        "protendida": False,
        "armadura_ativa": False,        # D53: ≥ 2 cordoalhas por direção sobre o pilar
        "sigma_cp_x": 0.0, "sigma_cp_y": 0.0,    # MPa
        # D57: cabos que atravessam o pilar em cada direção (0 = σcp digitado) e P∞ de cada um
        "cabos_x": 0.0, "cabos_y": 0.0,
        "p_cabo": P_CABO,               # tf, força de um cabo depois das perdas
        "modo_pd": TAU_PD,
        "tau_pd": 0.0,                  # MPa, em C′
        "p_sen": 0.0,                   # tf
    },
    "carregamentos": [["C1", 8.0, 7.0, 5.0]],    # nome, Fk (tf), Mxk (tf·m), Myk (tf·m)
    "furos": [],                        # largura, altura, x e y do centro (cm, a partir do pilar)
    "puncao": {"tipo": pm.ESTRIBO, "phi": 8.0},
}


class ErroEntrada(ValueError):
    """Dado de entrada inválido, com mensagem para o usuário."""


# ---------------------------------------------------------------- pilares


def novo_pilar(nome: str = "P1", base: dict | None = None) -> dict:
    """Cópia do exemplo (ou de `base`, para duplicar um pilar) com o nome dado."""
    p = copy.deepcopy(normalizar_pilar(base) if base else PILAR_EXEMPLO)
    p["nome"] = nome
    return p


def proximo_nome(pilares: list[dict]) -> str:
    """P1, P2, ...: o primeiro nome livre."""
    usados = {p.get("nome") for p in pilares}
    k = len(pilares) + 1
    while f"P{k}" in usados:
        k += 1
    return f"P{k}"


def _numero(v, padrao=None):
    """Número finito, ou `padrao` (em branco, texto, booleano, infinito ou grande demais)."""
    if v is None or v == "" or isinstance(v, bool):
        return padrao
    try:
        x = float(v)
    except (TypeError, ValueError, OverflowError):
        return padrao
    return x if math.isfinite(x) else padrao


# opções do pilar (chave → nomes na tela) e como aparecem nos avisos de arquivo editado à mão
_OPCOES = {"secao": SECOES, "posicao": pm.NOME_POSICAO, "modo_d": MODOS_D, "modo_pd": MODOS_PD,
           "orientacao": {o: o for o in geo.ORIENTACOES},
           "camada_externa": {"x": "x", "y": "y"}, "tipo": pm.NOME_ARMADURA,
           "rho_digitado": {True: "sim", False: "não"}, "protendida": {True: "sim", False: "não"},
           "armadura_ativa": {True: "sim", False: "não"},
           "so_extremidades": {True: "sim", False: "não"},
           "tratamento_vigas": TRATAMENTOS_VIGAS}
_NOMES_OPCAO = {"secao": "da seção", "posicao": "da posição",
                "orientacao": "da orientação do pilar em L", "modo_d": "da altura útil",
                "modo_pd": "dos cabos inclinados", "camada_externa": "da camada externa",
                "tipo": "do tipo de armadura de punção",
                "rho_digitado": "da opção «Informar ρx e ρy»",
                "protendida": "da opção «Laje protendida»",
                "armadura_ativa": "da opção «Armadura ativa»",
                "so_extremidades": "da opção «Só as extremidades»",
                "tratamento_vigas": "do tratamento das vigas"}


def _mostrar(v) -> str:
    """Valor como aparece no arquivo (JSON), abreviado."""
    try:
        texto = json.dumps(v, ensure_ascii=False)
    except (TypeError, ValueError, RecursionError):
        texto = str(v)
    return texto if len(texto) <= 30 else texto[:27] + "..."


def normalizar_pilar(d: dict | None, avisos: list[str] | None = None) -> dict:
    """Pilar completo a partir de um dicionário parcial (arquivo antigo ou editado à mão): campos
    ausentes voltam ao exemplo; números em branco ou inválidos ficam em branco (None), para que
    o cálculo peça o dado em vez de usar um valor que o usuário não vê. Opções que não existem
    voltam ao exemplo e linhas de tabela que não são listas são ignoradas: com `avisos`, as duas
    coisas viram uma mensagem do pilar."""
    d = d or {}
    p = copy.deepcopy(PILAR_EXEMPLO)
    p["nome"] = str(d.get("nome") or p["nome"])
    problemas: list[str] = []

    def opcao(origem: dict, chave: str, destino: dict) -> None:
        if chave not in origem:
            return
        v, opcoes = origem[chave], _OPCOES[chave]
        if isinstance(destino[chave], bool) and (isinstance(v, bool) or v in (0, 1)):
            destino[chave] = bool(v)                    # true/false, ou 1/0
        elif isinstance(v, str) and v in opcoes:
            destino[chave] = v
        else:
            problemas.append(f"valor {_mostrar(v)} {_NOMES_OPCAO[chave]} não reconhecido, "
                             f"usado o padrão ({opcoes[destino[chave]]})")

    opcao(d, "secao", p)
    opcao(d, "posicao", p)
    opcao(d, "orientacao", p)
    opcao(d, "so_extremidades", p)
    opcao(d, "tratamento_vigas", p)
    if "faces_viga" in d:
        lados = d["faces_viga"] if isinstance(d["faces_viga"], list) else []
        p["faces_viga"] = [f for f in pm.LADOS if f in lados]
        if len(p["faces_viga"]) != len(lados):
            problemas.append("faces com viga não reconhecidas ignoradas")
    for k in ("b", "h", "diametro", "tx", "ty"):
        if k in d:
            p[k] = _numero(d[k])
    laje = _secao(d, "laje", dict, "dados da laje")
    for k, padrao in PILAR_EXEMPLO["laje"].items():
        if k not in laje:
            continue
        if k in _OPCOES:
            opcao(laje, k, p["laje"])
        elif isinstance(padrao, float):
            p["laje"][k] = _numero(laje[k])
    if "carregamentos" in d:
        # Fk em branco fica em branco (o cálculo pede o valor); momento em branco vale zero
        p["carregamentos"] = []
        for i, c in enumerate(_secao(d, "carregamentos", list, "carregamentos"), start=1):
            if not isinstance(c, (list, tuple)):
                problemas.append(f"carregamento {i} ignorado (não é uma linha da tabela)")
                continue
            p["carregamentos"].append(
                [str(c[0]) if c and c[0] not in (None, "") else f"C{i}",
                 *(_numero(v, None if j == 0 else 0.0)
                   for j, v in enumerate((list(c[1:4]) + [None] * 3)[:3]))])
    if "furos" in d:
        p["furos"] = []
        for k, f in enumerate(_secao(d, "furos", list, "aberturas"), start=1):
            if not isinstance(f, (list, tuple)):
                problemas.append(f"abertura {k} ignorada (não é uma linha da tabela)")
                continue
            p["furos"].append([_numero(v) for v in (list(f) + [None] * 4)[:4]])
    pun = _secao(d, "puncao", dict, "armadura de punção")
    opcao(pun, "tipo", p["puncao"])
    if "phi" in pun:
        p["puncao"]["phi"] = _numero(pun["phi"])
    if problemas and avisos is not None:
        avisos.append(f"pilar {p['nome']}: " + "; ".join(problemas))
    return p


def _secao(d: dict, chave: str, tipo: type, nome: str):
    """Parte do pilar no arquivo: ausente ou nula vale vazia; de outro tipo é erro de entrada."""
    v = d.get(chave)
    if v is None:
        return tipo()
    if not isinstance(v, tipo):
        raise ErroEntrada(f"pilar {d.get('nome') or '?'}: {nome} em formato inválido no arquivo")
    return v


def alturas_uteis(p: dict) -> tuple[float, float]:
    """(dx, dy) em cm. Pelo cobrimento: a camada externa fica a c + Ø/2 da face; a interna, a
    c + Ø externo + Ø/2. Com estribos de punção, que envolvem as barras negativas (20.4), o
    cobrimento vai até a face do estribo (7.4.7.5) e soma-se Øt (D19); com studs, nada muda.
    p["puncao"] pode faltar (a legenda da tela passa só a laje): aí Øt não é somado."""
    laje = p["laje"]
    if laje["modo_d"] != COBRIMENTO:
        dx = laje["dx"]
        if dx is None:
            raise ErroEntrada("informe a altura útil dx")
        dy = laje["dy"] if laje["dy"] is not None else dx
        return dx, dy
    h, c, fx, fy = laje["h"], laje["cobrimento"], laje["neg_x_phi"], laje["neg_y_phi"]
    if h is None or c is None or fx is None or fy is None or fx <= 0 or fy <= 0:
        raise ErroEntrada("informe h, o cobrimento e as bitolas da armadura negativa para "
                          "calcular a altura útil")
    if c < 0:
        raise ErroEntrada("o cobrimento não pode ser negativo")
    pun = p.get("puncao")
    if isinstance(pun, dict) and pun.get("tipo") == pm.ESTRIBO:
        phi_t = _numero(pun.get("phi"))
        if phi_t is not None and phi_t > 0.0:
            c += phi_t / 10.0                   # o estribo fica entre a face e as barras
    fx, fy = fx / 10.0, fy / 10.0
    if laje["camada_externa"] == "x":
        return h - c - fx / 2.0, h - c - fx - fy / 2.0
    return h - c - fy - fx / 2.0, h - c - fy / 2.0


def _positivo(v, nome: str) -> float:
    if v is None or v <= 0:
        raise ErroEntrada(f"informe um valor maior que zero para {nome}")
    return float(v)


def _barras(phi, s) -> calc.Barras | None:
    if phi is None or s is None or phi <= 0 or s <= 0:
        return None
    return calc.Barras(float(phi), float(s))


def carregamentos(p: dict) -> list[calc.Carregamento]:
    """Casos de carga; momentos em branco valem zero. Linha sem Fk é erro de entrada (ignorá-la
    esconderia um caso de carga)."""
    saida = []
    for i, linha in enumerate(p["carregamentos"]):
        nome, fk, mx, my = (list(linha) + [None] * 4)[:4]
        nome = str(nome) if nome not in (None, "") else f"C{i + 1}"
        fk = _numero(fk)
        if fk is None:
            raise ErroEntrada(f"informe Fk no carregamento {nome}")
        if fk < 0.0:                            # compressão negativa dispensaria a armadura
            raise ErroEntrada(f"Fk negativo no carregamento {nome}: informe a força de "
                              "compressão que a laje transmite ao pilar, positiva")
        saida.append(calc.Carregamento(nome, fk, _numero(mx, 0.0), _numero(my, 0.0)))
    return saida


def furos(p: dict) -> list[geo.Furo]:
    """Linhas completas da tabela de aberturas (as incompletas são recusadas em
    entrada_do_pilar)."""
    saida = []
    for largura, altura, xc, yc in ((list(f) + [None] * 4)[:4] for f in p["furos"]):
        if None in (largura, altura, xc, yc):
            continue
        saida.append(geo.Furo(float(xc), float(yc), float(largura), float(altura)))
    return saida


def _alem_da_borda(f: geo.Furo, pilar: calc.Pilar) -> bool:
    """A abertura fica toda além de uma borda livre, fora da laje? As bordas livres passam
    pelas faces do pilar (no L, pelos lados do retângulo envolvente)."""
    livres = pilar.livres
    x0, x1, y0, y1 = pilar.caixa
    return ((pm.SUPERIOR in livres and f.yc - f.altura / 2.0 >= y1 - geo.EPS)
            or (pm.INFERIOR in livres and f.yc + f.altura / 2.0 <= y0 + geo.EPS)
            or (pm.ESQUERDA in livres and f.xc + f.largura / 2.0 <= x0 + geo.EPS)
            or (pm.DIREITA in livres and f.xc - f.largura / 2.0 >= x1 - geo.EPS))


def _conferir_furos(p: dict, pilar: calc.Pilar) -> None:
    """Linha de abertura meio preenchida e abertura fora da laje são erros de entrada: ignorá-las
    esconderia o desconto de u (19.5.2.6) ou um sinal trocado. Linhas em branco não contam."""
    for k, linha in enumerate(p["furos"], start=1):
        valores = (list(linha) + [None] * 4)[:4]
        if all(v is None for v in valores):
            continue
        if None in valores:
            raise ErroEntrada(f"abertura {k}: preencha a largura, a altura e o x e o y do "
                              "centro (cm)")
        largura, altura, xc, yc = valores
        if (largura > 0 and altura > 0 and not pilar.circular
                and _alem_da_borda(geo.Furo(xc, yc, largura, altura), pilar)):
            raise ErroEntrada(f"abertura {k}: fica toda além da borda livre, fora da laje "
                              "(confira o x e o y do centro)")


def pilar_l(p: dict) -> calc.Pilar:
    """Pilar em L do dicionário (D29): bx e hy nos campos b e h, abas tx e ty e a orientação."""
    bx = _positivo(p["b"], "a dimensão total bx do pilar em L")
    hy = _positivo(p["h"], "a dimensão total hy do pilar em L")
    tx = _positivo(p["tx"], "a espessura tx da aba vertical do L")
    ty = _positivo(p["ty"], "a espessura ty da aba horizontal do L")
    if tx > bx or ty > hy:
        raise ErroEntrada("pilar em L: as abas não podem ser mais espessas que o pilar "
                          "(tx ≤ bx e ty ≤ hy)")
    return calc.Pilar(p["nome"], bx, hy, None, p["posicao"], tx, ty, p["orientacao"])


def _dimensao_secao(p: dict, eixo: str) -> float | None:
    """Dimensão do pilar na direção `eixo` (cm): b ou h, o diâmetro do circular."""
    v = p["diametro"] if p["secao"] == CIRCULAR else p["b" if eixo == "x" else "h"]
    return v if isinstance(v, (int, float)) and math.isfinite(v) and v > 0 else None


def sigma_cp_cabos(p: dict, d: float, kn: float = 10.0) -> dict[str, dict]:
    """D57: σcp,x e σcp,y (MPa) da laje protendida do pilar, por direção ("x" e "y").

    Com n cabos informados na direção i: NSd,i = n·P∞ e Ac,i = h·b_i, com b_i a largura da seção
    da laje que os cabos atravessam no contorno C′: a dimensão do pilar perpendicular a i mais 2d
    de cada lado (o C′), sem o lado da borda livre (o pilar é faceado com ela); σcp,i =
    NSd,i/Ac,i. Sem cabos, vale o σcp digitado. Com armadura ativa (D53), no mínimo 1 MPa.
    Cada direção devolve n, p (kN), b (cm), area (cm²), calculado (MPa ou None), digitado e
    valor (o que entra no cálculo)."""
    p = normalizar_pilar(p)
    laje = p["laje"]
    ativa = bool(laje.get("armadura_ativa"))
    protendida = bool(laje.get("protendida")) or ativa
    livres = pm.POSICOES.get(p.get("posicao"), frozenset())
    h = laje.get("h")
    p_cabo = laje.get("p_cabo")
    saida = {}
    for eixo, perp, lados in (("x", "y", (pm.INFERIOR, pm.SUPERIOR)),
                              ("y", "x", (pm.ESQUERDA, pm.DIREITA))):
        n = laje.get(f"cabos_{eixo}") or 0.0
        digitado = laje.get(f"sigma_cp_{eixo}") or 0.0
        c = _dimensao_secao(p, perp)
        b = (c + sum(2.0 * d for lado in lados if lado not in livres)
             if c is not None and d and d > 0 else None)
        forca = n * (p_cabo or 0.0) * kn
        area = h * b if isinstance(h, (int, float)) and h > 0 and b else None
        calculado = 10.0 * forca / area if n > 0 and area and p_cabo else None
        valor = calculado if calculado is not None else digitado
        if ativa:
            valor = max(SIGMA_CP_MIN_ATIVA, valor)
        saida[eixo] = {"n": n, "p": (p_cabo or 0.0) * kn, "b": b, "area": area,
                       "calculado": calculado, "digitado": digitado,
                       "valor": valor if protendida else 0.0}
    return saida


def entrada_do_pilar(p: dict, crit: pm.Criterios) -> calc.Entrada:
    """Entrada da rotina de cálculo. Levanta ErroEntrada com a mensagem para o usuário."""
    p = normalizar_pilar(p)
    laje = p["laje"]
    if p["secao"] == CIRCULAR:
        diametro = _positivo(p["diametro"], "o diâmetro do pilar")
        pilar = calc.Pilar(p["nome"], diametro, diametro, diametro, p["posicao"])
    elif p["secao"] == EM_L:
        pilar = pilar_l(p)
    else:
        pilar = calc.Pilar(p["nome"], _positivo(p["b"], "a dimensão b do pilar"),
                           _positivo(p["h"], "a dimensão h do pilar"), None, p["posicao"])
    h = _positivo(laje["h"], "a espessura da laje")
    dx, dy = alturas_uteis(p)
    _positivo(dx, "a altura útil dx")
    _positivo(dy, "a altura útil dy")
    if max(dx, dy) >= h:
        raise ErroEntrada("a altura útil deve ser menor que a espessura da laje")
    neg_x, neg_y = _barras(laje["neg_x_phi"], laje["neg_x_s"]), _barras(laje["neg_y_phi"],
                                                                         laje["neg_y_s"])
    if laje["rho_digitado"]:
        rho_x, rho_y, neg = laje["rho_x"], laje["rho_y"], ([], [])
        _positivo(rho_x, "ρx")
        _positivo(rho_y, "ρy")
    else:
        if neg_x is None or neg_y is None:
            raise ErroEntrada("informe a bitola e o espaçamento da armadura negativa nas duas "
                              "direções, ou digite ρx e ρy")
        rho_x = rho_y = None
        neg = ([neg_x], [neg_y])
    kn = crit.kn_por_tf
    protendida = laje["protendida"]
    # D57: armadura ativa (D53) faz a laje protendida para o σcp; cabos dão σcp calculado
    scp = sigma_cp_cabos(p, (dx + dy) / 2.0, kn)
    tau_pd = p_sen = 0.0
    if protendida:
        if laje["modo_pd"] == TAU_PD:
            tau_pd = laje["tau_pd"] or 0.0
        else:
            p_sen = (laje["p_sen"] or 0.0) * kn
    fck = _positivo(laje["fck"], "o fck da laje")
    if fck > 90.0:                              # acima disso αv = 1 − fck/250 perde o sentido
        raise ErroEntrada("o fck acima de 90 MPa está fora do campo de aplicação da NBR 6118 "
                          "(concretos até C90)")
    # cobrimento nos dois modos de d: o detalhamento das peças usa (em branco, ele o pede)
    cobrimento = laje["cobrimento"]
    if cobrimento is not None and cobrimento < 0.0:
        cobrimento = None
    slab = calc.Laje(
        h=h, dx=dx, dy=dy, fck=fck, rho_x=rho_x, rho_y=rho_y, neg_x=neg[0], neg_y=neg[1],
        pos_x=_barras(laje["pos_x_phi"], laje["pos_x_s"]),
        pos_y=_barras(laje["pos_y_phi"], laje["pos_y_s"]),
        sigma_cp_x=scp["x"]["valor"], sigma_cp_y=scp["y"]["valor"],
        tau_pd=tau_pd, p_sen=p_sen, cobrimento=cobrimento,
        armadura_ativa=laje["armadura_ativa"],
        cabos={k: v for k, v in scp.items() if v["calculado"] is not None})
    cargas = carregamentos(p)
    if not cargas:
        raise ErroEntrada("informe ao menos um carregamento com Fk")
    pun = p["puncao"]
    phi = _positivo(pun["phi"], "a bitola da armadura de punção")
    _conferir_furos(p, pilar)
    return calc.Entrada(pilar, slab, cargas, calc.ArmaduraPuncao(pun["tipo"], phi), furos(p),
                        crit, so_extremidades=p["so_extremidades"],
                        sem_puncao=p["tratamento_vigas"] == SEM_PUNCAO,
                        direcao_armadura=DIRECAO_DO_TRATAMENTO.get(p["tratamento_vigas"], "xy"),
                        faces_viga=frozenset(p["faces_viga"]))


def calcular_pilar(p: dict, crit: pm.Criterios) -> tuple[calc.Resultado | None, str | None]:
    """(resultado, None) ou (None, mensagem de erro de entrada)."""
    try:
        return calc.calcular(entrada_do_pilar(p, crit)), None
    except ValueError as erro:                  # ErroEntrada e validações da rotina
        texto = str(erro)
        return None, texto[:1].upper() + texto[1:]
    except ArithmeticError:                     # rede de segurança: valor absurdo que passou
        return None, ("Valores fora da faixa de cálculo: confira os dados do pilar e os "
                      "critérios")


# ---------------------------------------------------------------- arquivo de projeto


# identificador gravado no .json: continua "CalcPunc" para os projetos salvos e as versões
# anteriores do app; a leitura aceita também o nome do produto
APP_JSON = "CalcPunc"
APPS_ACEITOS = (APP_JSON, pm.NOME_APP)
UNIDADES = {"forca": "tf", "momento": "tf·m", "comprimento": "cm", "bitola": "mm"}


def projeto_para_dict(obra: dict, crit: pm.Criterios, pilares: list[dict],
                      ativo: int = 0, importacao: dict | None = None) -> dict:
    """`importacao`: o bloco opcional da importação do TQS (D51), guardado no nível do projeto
    (normalizar_pilar descarta chaves desconhecidas do pilar)."""
    d = {"app": APP_JSON, "versao": pm.VERSAO,
         "unidades": dict(UNIDADES),
         "obra": {k: obra.get(k, "") for k in OBRA_EXEMPLO},
         "criterios": crit.para_dict(),
         "pilares": [normalizar_pilar(p) for p in pilares],
         "ativo": ativo}
    if importacao:
        d["importacao_tqs"] = copy.deepcopy(importacao)
    return d


def importacao_de_dict(d) -> dict | None:
    """O bloco `importacao_tqs` do arquivo (D51), ou None: ausente (arquivos antigos) ou fora
    do formato, que é ignorado sem impedir a abertura do projeto."""
    bloco = d.get("importacao_tqs") if isinstance(d, dict) else None
    if not isinstance(bloco, dict) or not isinstance(bloco.get("pilares"), list):
        return None
    try:
        json.dumps(bloco)
    except (TypeError, ValueError, RecursionError):
        return None
    return copy.deepcopy(bloco)


def _versao(texto) -> tuple[int, ...] | None:
    """"1.0.1" → (1, 0, 1); None se não for uma versão."""
    if not isinstance(texto, str):
        return None
    try:
        return tuple(int(parte) for parte in texto.split("."))
    except ValueError:
        return None


def _detalhe_de_arquivo_antigo(criterios: dict, crit: pm.Criterios,
                               avisos: list[str]) -> pm.Criterios:
    """Arquivo gravado antes do detalhamento dos estribos (D26), sem o campo detalhe_estribo:
    com o conjunto alternativo (marca: ponta k·Ø = 0, só a ponta mínima de 7 cm), os estribos
    ficam em pente, como naquele conjunto, e não fechados (o padrão NBR)."""
    if not criterios or "detalhe_estribo" in criterios:
        return crit
    alternativo = (crit.com(detalhe_estribo=pm.PENTE) == pm.CRITERIOS_ALTERNATIVO
                   or crit.ponta_fator_phi == 0)
    if not alternativo:
        return crit
    avisos.append("arquivo de uma versão anterior, com o conjunto de critérios alternativo: o "
                  "detalhamento dos estribos ficou em pente, como nesse conjunto")
    return crit.com(detalhe_estribo=pm.PENTE)


def projeto_de_dict(d: dict, avisos: list[str] | None = None
                    ) -> tuple[dict, pm.Criterios, list[dict], int]:
    """(obra, critérios, pilares, índice do pilar ativo). Levanta ErroEntrada se não for um
    projeto do CalcPunc ou se as unidades forem outras. Ficam em `avisos`: versão mais nova do
    app, critérios inválidos (voltam ao padrão), opções inválidas de um pilar (voltam ao
    exemplo) e itens ignorados por não estarem no formato do arquivo."""
    if not isinstance(d, dict) or d.get("app") not in (None, *APPS_ACEITOS):
        raise ErroEntrada(f"o arquivo não contém um projeto do {pm.NOME_APP}")
    avisos = [] if avisos is None else avisos
    unidades = d.get("unidades")
    if unidades is not None and (not isinstance(unidades, dict) or any(
            k in UNIDADES and v != UNIDADES[k] for k, v in unidades.items())):
        raise ErroEntrada(f"unidades do arquivo diferentes de tf, tf·m, cm e mm: o {pm.NOME_APP} só "
                          "lê projetos nessas unidades")
    versao = _versao(d.get("versao"))
    if versao is not None and versao > _versao(pm.VERSAO):
        avisos.append(f"arquivo gravado por uma versão mais nova do {pm.NOME_APP} "
                      f"({d['versao'][:20]}): campos desconhecidos foram ignorados")
    obra, criterios = d.get("obra") or {}, d.get("criterios") or {}
    if not isinstance(obra, dict):
        raise ErroEntrada("os dados da obra estão em formato inválido no arquivo")
    if not isinstance(criterios, dict):
        raise ErroEntrada("os critérios estão em formato inválido no arquivo")
    obra = {**OBRA_EXEMPLO, **{k: str(v) for k, v in obra.items()
                               if k in OBRA_EXEMPLO and v is not None}}
    try:
        bruto = pm.Criterios.de_dict(criterios)
    except TypeError as erro:
        raise ErroEntrada(f"critérios inválidos no arquivo: {erro}") from erro
    crit = bruto.saneado()
    if crit != bruto:
        avisos.append("critérios inválidos no arquivo voltaram ao padrão NBR: "
                      + ", ".join(pm.diferencas(crit, bruto)))
    crit = _detalhe_de_arquivo_antigo(criterios, crit, avisos)
    lista = d.get("pilares") or []
    if not isinstance(lista, list):
        raise ErroEntrada("a lista de pilares está em formato inválido no arquivo")
    pilares, posicoes = [], {}                  # índice no arquivo → índice em `pilares`
    for i, item in enumerate(lista):
        if isinstance(item, dict):
            posicoes[i] = len(pilares)
            pilares.append(normalizar_pilar(item, avisos))
        else:
            avisos.append(f"item {i + 1} da lista de pilares ignorado (não é um pilar)")
    if not pilares:
        pilares = [novo_pilar("P1")]
        if lista:
            avisos.append("nenhum pilar válido no arquivo: aberto o pilar de exemplo P1")
    ativo = d.get("ativo", 0)
    if isinstance(ativo, bool) or not isinstance(ativo, int):
        ativo = 0
    return obra, crit, pilares, posicoes.get(ativo, 0)
