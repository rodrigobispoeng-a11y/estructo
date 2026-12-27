"""Objetos paramétricos de volumetria (N.4a, PLANEJAMENTO 15.4).

Um objeto paramétrico é uma definição (`DefinicaoParametrica`) com parâmetros nomeados e partes. Cada parte é um sólido
de volumetria (caixa, cilindro, cone, revolução, seção extrudada na vertical ou varredura ao longo de caminho, N.4d) cujas medidas, posição e ângulo são
expressões dos parâmetros, com replicação linear em até duas direções. Inserir a definição num ponto cria os sólidos
(`ObjetoVolumetria`) de uma vez, num só desfazer, ligados pelo mesmo `grupo` (comando `inserir_parametrico`, nome
estável e parâmetros JSON, PLANEJAMENTO 10.1). Hipóteses em D-104.

Unidades: m e graus nas expressões de ângulo da parte (o que o usuário escreve); rad no ângulo de inserção (como o
`ObjetoVolumetria`, ADR-0001).
"""
from __future__ import annotations

import ast
import copy
import math
import operator
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any

from estructo.geometria import poligonos as pg
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.volumetria import COMPOSTO, ObjetoVolumetria, problemas_volumetria

TRELICA = "Treliça"                      # N.7: uma parte que monta a treliça inteira (modelo.trelicas_cobertura)
FORMAS = ("Caixa", "Cilindro", "Cone", "Revolução", "Seção", "Varredura", TRELICA)
CATALOGO = "Perfil de catálogo"         # N.8: a medida "perfil" é o nome no catálogo (modelo.perfis_metalicos)
SECOES = ("Retangular", "I", "T", "L", CATALOGO)
DIMENSOES_DA_SECAO = {"Retangular": ("b", "h"), "I": ("b", "h", "tf", "tw"), "T": ("b", "h", "tf", "tw"),
                      "L": ("b", "h", "t"), CATALOGO: ("perfil",)}
DIMENSOES_DA_FORMA = {"Caixa": ("largura", "profundidade", "altura"), "Cilindro": ("raio", "altura"),
                      "Cone": ("raio", "raio_topo", "altura"), "Revolução": ("angulo_revolucao_graus",),
                      "Seção": ("altura",), "Varredura": ()}
MAXIMO_DE_PARTES = 500           # sólidos por inserção (replicação sem limite travaria a tela)
MAXIMO_ABSOLUTO = 1e6            # |valor| de qualquer expressão (m ou graus)
MAXIMO_CARACTERES = 300          # expressão mais longa que isso é recusada (árvore funda, memória)

# --- expressões --------------------------------------------------------------------------------
_OPERADORES = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
               ast.Pow: operator.pow, ast.Mod: operator.mod}
_UNARIOS = {ast.USub: operator.neg, ast.UAdd: operator.pos}
FUNCOES = {"min": min, "max": max, "abs": abs, "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
           "radians": math.radians, "degrees": math.degrees}
CONSTANTES = {"pi": math.pi}


def avaliar(expressao: str | float | int, valores: dict[str, float]) -> float:
    """Valor da expressão com os parâmetros: números, nomes, + − × ÷ ** %, parênteses e as funções de `FUNCOES`.
    Vírgula ou ponto decimal ("1,5" ou "1.5"); ponto e vírgula separa os argumentos ("max(a; 2,5)"), como nas planilhas
    em português. Qualquer outra construção (atributo, chamada livre, condicional) é recusada; todo erro sai como
    ValueError com o motivo."""
    if isinstance(expressao, bool):
        raise ValueError("expressão inválida")
    if isinstance(expressao, (int, float)):
        return _finito(float(expressao))
    bruto = str(expressao).strip()
    if not bruto:
        raise ValueError("expressão vazia")
    if len(bruto) > MAXIMO_CARACTERES:
        raise ValueError(f"expressão com mais de {MAXIMO_CARACTERES} caracteres")
    texto = bruto.replace(",", ".").replace(";", ",")
    try:
        arvore = ast.parse(texto, mode="eval")
        return _finito(_valor(arvore.body, valores))
    except SyntaxError as erro:
        raise ValueError(f"expressão mal escrita: {expressao}") from erro
    except (OverflowError, RecursionError, MemoryError, TypeError) as erro:
        raise ValueError(f"expressão impossível de calcular: {expressao}") from erro


def _finito(v) -> float:
    if isinstance(v, complex):
        raise ValueError("resultado complexo (raiz de número negativo?)")
    if not math.isfinite(v) or abs(v) > MAXIMO_ABSOLUTO:
        raise ValueError(f"valor fora do intervalo ({v})")
    return v


def _valor(no, valores: dict[str, float]) -> float:
    if isinstance(no, ast.Constant) and isinstance(no.value, (int, float)) and not isinstance(no.value, bool):
        return float(no.value)
    if isinstance(no, ast.Name):
        if no.id in valores:
            if isinstance(valores[no.id], str):
                raise ValueError(f"{no.id} é uma escolha da lista, não um número")
            return float(valores[no.id])
        if no.id in CONSTANTES:
            return CONSTANTES[no.id]
        raise ValueError(f"parâmetro desconhecido: {no.id}")
    if isinstance(no, ast.BinOp) and type(no.op) in _OPERADORES:
        a, b = _valor(no.left, valores), _valor(no.right, valores)
        if isinstance(no.op, ast.Pow) and abs(b) > 64:
            raise ValueError("expoente grande demais")
        try:
            return _finito(_OPERADORES[type(no.op)](a, b))
        except (ZeroDivisionError, OverflowError) as erro:
            raise ValueError(f"conta impossível: {erro}") from erro
    if isinstance(no, ast.UnaryOp) and type(no.op) in _UNARIOS:
        return _UNARIOS[type(no.op)](_valor(no.operand, valores))
    if (isinstance(no, ast.Call) and isinstance(no.func, ast.Name) and no.func.id in FUNCOES and not no.keywords
            and no.args):
        try:
            return _finito(float(FUNCOES[no.func.id](*(_valor(a, valores) for a in no.args))))
        except (TypeError, ValueError) as erro:
            raise ValueError(f"{no.func.id}: {erro}") from erro
    raise ValueError("só números, parâmetros, + − × ÷ ** % e as funções " + ", ".join(FUNCOES))


def medida(expressao, valores: dict) -> float | str:
    """O valor da dimensão: o texto, se ela é só o nome de um parâmetro de lista (N.8) ou de um perfil do catálogo; senão a
    conta da expressão."""
    nome = expressao.strip() if isinstance(expressao, str) else ""
    if isinstance(valores.get(nome), str):
        return valores[nome]
    return nome if nome in pf.catalogo() else avaliar(expressao, valores)


# --- seções -----------------------------------------------------------------------------------
def contorno_da_secao(secao: str, d: dict[str, float]) -> list[tuple[float, float]]:
    """Contorno anti-horário da seção (m), com o centro da caixa envolvente na origem. Retangular b × h com chanfro
    opcional (catetos iguais nos quatro cantos); I e T com mesas de largura b e espessura tf e alma tw, altura h (T: a
    mesa em cima); L com abas b (em x) e h (em y) de espessura t. ValueError se a seção não fecha."""
    if secao not in SECOES:
        raise ValueError(f"seção desconhecida: {secao}")
    if secao == CATALOGO:
        return pf.contorno(pf.perfil(d.get("perfil", "")))
    for chave in DIMENSOES_DA_SECAO[secao]:
        if not (isinstance(d.get(chave), (int, float)) and d[chave] > 0):
            raise ValueError(f"{chave} da seção {secao} deve ser positivo")
    b, h = d["b"], d["h"]
    if secao == "Retangular":
        c = float(d.get("chanfro", 0.0) or 0.0)
        if c < 0 or 2 * c >= min(b, h):
            raise ValueError("o chanfro deve ser menor que metade do menor lado")
        x, y = b / 2, h / 2
        if c == 0:
            pts = [(-x, -y), (x, -y), (x, y), (-x, y)]
        else:
            pts = [(-x + c, -y), (x - c, -y), (x, -y + c), (x, y - c), (x - c, y), (-x + c, y), (-x, y - c),
                   (-x, -y + c)]
    elif secao in ("I", "T"):
        tf, tw = d["tf"], d["tw"]
        if tw >= b or (2 * tf if secao == "I" else tf) >= h:
            raise ValueError(f"a alma ou as mesas não cabem na seção {secao}")
        x, y, a = b / 2, h / 2, tw / 2
        if secao == "I":
            pts = [(-x, -y), (x, -y), (x, -y + tf), (a, -y + tf), (a, y - tf), (x, y - tf), (x, y), (-x, y),
                   (-x, y - tf), (-a, y - tf), (-a, -y + tf), (-x, -y + tf)]
        else:
            pts = [(-a, -y), (a, -y), (a, y - tf), (x, y - tf), (x, y), (-x, y), (-x, y - tf), (-a, y - tf)]
    else:
        t = d["t"]
        if t >= min(b, h):
            raise ValueError("a espessura da cantoneira deve ser menor que as abas")
        x, y = b / 2, h / 2
        pts = [(-x, -y), (x, -y), (x, -y + t), (-x + t, -y + t), (-x + t, y), (-x, y)]
    problemas = pg.problemas_poligono(pts)
    if problemas:
        raise ValueError("; ".join(problemas))
    return pts


# --- definição ----------------------------------------------------------------------------------
@dataclass
class Parametro:
    """`lista` (N.8): o valor é um dos textos de `perfis_metalicos.opcoes(lista)`; vazia, é número."""
    nome: str
    valor: float | str
    minimo: float | None = None
    maximo: float | None = None
    descricao: str = ""
    lista: str = ""


@dataclass
class ParteParametrica:
    """Uma parte: `forma` (FORMAS), as dimensões como expressões (chaves de `DIMENSOES_DA_FORMA`, mais as da seção e
    `chanfro` quando forma = "Seção"; `perfil` da revolução como lista de pares de expressões r; z), a posição local
    (dx, dy, dz) do ponto de inserção da parte, o ângulo em graus e a replicação (n, passo x, passo y, passo z).
    Varredura (N.4d, D-107): `caminho` em pares de expressões x; y (local) e a seção pela `secao` com as medidas dela
    (u na largura, centrada no caminho; v na altura, a partir de 0) ou, se o `perfil` vier preenchido, pelos pares
    u; v do perfil, como escritos.
    Treliça (N.7, D-2711): `secao` é o tipo (`trelicas_cobertura.TIPOS`) e as dimensões são as de `medidas_do_tipo`; a
    posição é a do apoio inicial e cada peça vira um sólido com o papel dela (banzo, montante ou diagonal) no atributo
    "Peça", que segue para o IFC."""
    nome: str
    forma: str = "Caixa"
    secao: str = "Retangular"
    dimensoes: dict[str, str] = field(default_factory=dict)
    perfil: list[tuple[str, str]] = field(default_factory=list)
    caminho: list[tuple[str, str]] = field(default_factory=list)       # N.4d: só na varredura
    posicao: tuple[str, str, str] = ("0", "0", "0")
    angulo_graus: str = "0"
    replicar: tuple[str, str, str, str] = ("1", "0", "0", "0")
    replicar2: tuple[str, str, str, str] = ("1", "0", "0", "0")
    material: str = "Genérico"
    opacidade: float = 1.0


@dataclass
class DefinicaoParametrica:
    nome: str
    parametros: list[Parametro] = field(default_factory=list)
    partes: list[ParteParametrica] = field(default_factory=list)
    descricao: str = ""


def valores_da_definicao(definicao: DefinicaoParametrica, valores: dict | None) -> dict[str, float | str]:
    """Os padrões com os valores dados por cima, conferidos contra os limites. ValueError com o parâmetro."""
    nomes = {p.nome for p in definicao.parametros}
    valores = dict(valores or {})
    desconhecidos = sorted(set(valores) - nomes)
    if desconhecidos:
        raise ValueError(f"parâmetros desconhecidos: {', '.join(desconhecidos)}")
    saida = {}
    for p in definicao.parametros:
        if not isinstance(p.nome, str) or not p.nome.isidentifier() or p.nome in FUNCOES or p.nome in CONSTANTES:
            raise ValueError(f"nome de parâmetro inválido: {p.nome}")
        if p.lista:
            v = valores.get(p.nome, p.valor)
            if v not in pf.opcoes(p.lista):
                raise ValueError(f"{p.nome}: {v} não está na lista ({p.lista})")
            saida[p.nome] = v
            continue
        v = avaliar(valores.get(p.nome, p.valor), {})
        if (p.minimo is not None and v < p.minimo) or (p.maximo is not None and v > p.maximo):
            raise ValueError(f"{p.nome} = {v:g} fora dos limites [{p.minimo}, {p.maximo}]")
        saida[p.nome] = v
    return saida


def _inteiro(expr, valores, nome: str) -> int:
    v = avaliar(expr, valores)
    if abs(v - round(v)) > 1e-9 or round(v) < 1:
        raise ValueError(f"{nome}: o número de cópias deve ser inteiro de 1 em diante ({v:g})")
    return int(round(v))


def _pecas_da_trelica(parte: ParteParametrica, valores: dict[str, float]) -> list[dict[str, Any]]:
    """Campos de cada peça da treliça (N.7): varredura do contorno em elevação na largura da seção. O caminho corre no
    sentido de −y, então o u da seção cresce com o x local. Com perfis do catálogo, a seção real corre em pé e as pontas são aparadas."""
    from estructo.modelo import trelicas_cobertura as tc
    if parte.caminho or parte.perfil:
        raise ValueError("a treliça não usa caminho nem perfil")
    dims = {k: medida(v, valores) for k, v in parte.dimensoes.items()}
    if dims.get("geometria", pf.QUADRADO) == pf.REAIS:
        def em_pe(nome: str, eixo, secao) -> ObjetoVolumetria:                  # MET.33b: a seção real corre em pé, no plano da treliça
            return ObjetoVolumetria(nome=nome, tipo="Varredura", em_pe=True, caminho=eixo, secao=[(t, -y) for t, y in secao],
                                    material=parte.material)

        def perfis(p) -> ObjetoVolumetria:
            corridos = [em_pe(f"Perfil {k}", p.eixo, s) for k, s in enumerate(p.secoes, start=1)]
            return corridos[0] if len(corridos) == 1 else ObjetoVolumetria(nome="Par", tipo=COMPOSTO, operacao="União", operandos=corridos,
                                                                           material=parte.material)

        def corte(p) -> ObjetoVolumetria:                                      # as pontas: a chapa larga com o contorno do limite
            meia = max(abs(y) for s in p.secoes for _, y in s) + 0.01
            return ObjetoVolumetria(nome="Corte das pontas", tipo="Varredura", secao=p.limite, caminho=[(0.0, meia), (0.0, -meia)],
                                    material=parte.material)
        return [{"tipo": COMPOSTO, "operacao": "Interseção", "nome": p.papel,
                 "atributos": {"Peça": p.papel, "Perfil": p.perfil, "Massa (kg)": f"{p.massa:.2f}".replace(".", ",")},
                 "operandos": [perfis(p), corte(p)]}
                for p in tc.pecas_reais(parte.secao, dims)]
    return [{"tipo": "Varredura", "nome": papel, "atributos": {"Peça": papel}, "secao": contorno,
             "caminho": [(0.0, lado / 2), (0.0, -lado / 2)]}
            for papel, lado, contorno in tc.pecas(parte.secao, dims)]


def _campos_da_parte(parte: ParteParametrica, valores: dict[str, float]) -> dict[str, Any]:
    """Campos de forma do `ObjetoVolumetria` da parte (sem posição)."""
    if parte.forma not in FORMAS:
        raise ValueError(f"forma desconhecida: {parte.forma}")
    dims = {k: medida(v, valores) for k, v in parte.dimensoes.items()}
    faltam = [k for k in DIMENSOES_DA_FORMA[parte.forma] if k not in dims and k != "angulo_revolucao_graus"]
    if parte.caminho and parte.forma != "Varredura":
        raise ValueError("o caminho só vale na varredura")
    if parte.forma == "Seção" or (parte.forma == "Varredura" and not parte.perfil):
        faltam += [k for k in DIMENSOES_DA_SECAO.get(parte.secao, ()) if k not in dims]
    if faltam:
        raise ValueError(f"faltam as medidas {', '.join(faltam)}")
    if parte.forma == "Caixa":
        return {"tipo": "Caixa", "largura": dims["largura"], "profundidade": dims["profundidade"],
                "altura": dims["altura"]}
    if parte.forma == "Cilindro":
        return {"tipo": "Cilindro", "raio": dims["raio"], "altura": dims["altura"]}
    if parte.forma == "Cone":
        return {"tipo": "Cone", "raio": dims["raio"], "raio_topo": dims["raio_topo"], "altura": dims["altura"]}
    if parte.forma == "Revolução":
        perfil = [(avaliar(r, valores), avaliar(z, valores)) for r, z in parte.perfil]
        return {"tipo": "Revolução", "perfil": perfil,
                "angulo_revolucao": math.radians(dims.get("angulo_revolucao_graus", 360.0))}
    if parte.forma == "Varredura":
        caminho = [(avaliar(x, valores), avaliar(y, valores)) for x, y in parte.caminho]
        if parte.perfil:
            secao = [(avaliar(u, valores), avaliar(v, valores)) for u, v in parte.perfil]
        else:                                   # a seção padrão (centro da caixa na origem) sobe até a base em v = 0
            pts = contorno_da_secao(parte.secao, dims)
            v0 = min(v for _, v in pts)
            secao = [(u, v - v0) for u, v in pts]
        return {"tipo": "Varredura", "caminho": caminho, "secao": secao,
                **({} if parte.perfil else _do_catalogo(parte, dims, sum(math.dist(p, q) for p, q in zip(caminho, caminho[1:]))))}
    return {"tipo": "Extrusão", "contorno": contorno_da_secao(parte.secao, dims), "altura": dims["altura"],
            **_do_catalogo(parte, dims, dims["altura"])}


def _do_catalogo(parte: ParteParametrica, dims: dict, comprimento: float) -> dict[str, Any]:
    """Os atributos do perfil de catálogo (nada nas outras seções)."""
    if parte.secao != CATALOGO:
        return {}
    p = pf.perfil(dims["perfil"])
    return {"atributos": {"Perfil": p.nome, "Massa (kg)": f"{p.massa * comprimento:.2f}".replace(".", ",")}}


def instanciar(definicao: DefinicaoParametrica, valores: dict[str, float] | None = None, origem=(0.0, 0.0),
               angulo: float = 0.0, cota_base: float = 0.0) -> list[ObjetoVolumetria]:
    """Os sólidos da definição inserida no ponto `origem` (m), girada de `angulo` (rad, anti-horário) e com a base em
    `cota_base` (m acima do piso). Cada cópia k, j da parte fica em posição + k·passo + j·passo2 (local), levada ao
    global pela rotação (x; y) → (x cos θ − y sen θ; x sen θ + y cos θ) e pela translação até a origem; o ângulo da
    parte soma o da inserção. ValueError com a parte e o motivo."""
    vals = valores_da_definicao(definicao, valores)
    ox, oy = float(origem[0]), float(origem[1])
    cos_t, sen_t = math.cos(angulo), math.sin(angulo)
    saida: list[ObjetoVolumetria] = []
    for parte in definicao.partes:
        if not isinstance(parte.nome, str) or not parte.nome.strip():
            raise ValueError("toda parte precisa de nome")
        try:
            pecas = (_pecas_da_trelica(parte, vals) if parte.forma == TRELICA
                     else [{"nome": parte.nome, **_campos_da_parte(parte, vals)}])
            px, py, pz = (avaliar(v, vals) for v in parte.posicao)
            a = math.radians(avaliar(parte.angulo_graus, vals))
            n1, n2 = _inteiro(parte.replicar[0], vals, "replicar"), _inteiro(parte.replicar2[0], vals, "replicar2")
            if len(saida) + n1 * n2 * len(pecas) > MAXIMO_DE_PARTES:
                cabem = (MAXIMO_DE_PARTES - len(saida)) // len(pecas)
                raise ValueError(f"mais de {MAXIMO_DE_PARTES} partes numa inserção (cabem {cabem} cópias)")
            p1 = [avaliar(v, vals) for v in parte.replicar[1:]]
            p2 = [avaliar(v, vals) for v in parte.replicar2[1:]]
            for j in range(n2):
                for k in range(n1):
                    lx, ly, lz = (px + k * p1[0] + j * p2[0], py + k * p1[1] + j * p2[1], pz + k * p1[2] + j * p2[2])
                    for campos in pecas:
                        obj = ObjetoVolumetria(origem=(ox + lx * cos_t - ly * sen_t, oy + lx * sen_t + ly * cos_t),
                                               cota_base=cota_base + lz, angulo=angulo + a, material=parte.material,
                                               opacidade=float(parte.opacidade), **copy.deepcopy(campos))
                        problemas = problemas_volumetria(obj)
                        if problemas:
                            raise ValueError("; ".join(m for _, m in problemas))
                        saida.append(obj)
        except ValueError as erro:
            raise ValueError(f"parte {parte.nome}: {erro}") from erro
    if not saida:
        raise ValueError("a definição não tem partes")
    return saida


def massa_de_aco(objetos) -> float:
    """Soma, em kg, das massas dos perfis de catálogo dos sólidos."""
    return sum(float(o.atributos["Massa (kg)"].replace(",", ".")) for o in objetos if "Massa (kg)" in o.atributos)


# --- JSON (biblioteca, arquivo e o caminho da IA) -------------------------------------------------
def para_json(definicao: DefinicaoParametrica) -> dict[str, Any]:
    dados = asdict(definicao)
    for parte in dados["partes"]:
        for chave in ("posicao", "replicar", "replicar2"):
            parte[chave] = list(parte[chave])
        parte["perfil"] = [list(par) for par in parte["perfil"]]
        parte["caminho"] = [list(par) for par in parte["caminho"]]
    return dados


def de_json(dados: dict[str, Any]) -> DefinicaoParametrica:
    """Inverso de `para_json`. ValueError se faltar campo ou vier campo desconhecido."""
    try:
        partes = []
        for p in dados.get("partes", []):
            bruto = dict(p)
            for chave in ("posicao", "replicar", "replicar2"):
                if chave in bruto:
                    bruto[chave] = tuple(str(v) for v in bruto[chave])
            for chave in ("perfil", "caminho"):
                if chave in bruto:
                    pares = bruto[chave]
                    if not (isinstance(pares, list) and all(isinstance(q, (list, tuple)) and len(q) == 2
                                                            for q in pares)):
                        raise ValueError(f"{chave}: cada ponto precisa de dois valores (x; y)")
                    bruto[chave] = [tuple(str(v) for v in par) for par in pares]
            if "dimensoes" in bruto:
                bruto["dimensoes"] = {str(k): str(v) for k, v in bruto["dimensoes"].items()}
            partes.append(ParteParametrica(**bruto))
        if not isinstance(dados["nome"], str):
            raise ValueError("o nome do objeto deve ser texto")
        return DefinicaoParametrica(nome=dados["nome"], descricao=str(dados.get("descricao", "")),
                                    parametros=[Parametro(**p) for p in dados.get("parametros", [])], partes=partes)
    except (KeyError, TypeError, AttributeError) as erro:
        raise ValueError(f"definição paramétrica mal formada: {erro}") from erro


# --- comando de domínio ---------------------------------------------------------------------------
def inserir_parametrico(edificio, pavimento_id: str, definicao: dict[str, Any], ponto, angulo: float = 0.0,
                        cota_base: float = 0.0, valores: dict[str, float] | None = None):
    """Comando `inserir_parametrico`: cria os sólidos da definição (JSON de `para_json`) no ponto, num só desfazer.
    Os sólidos recebem nomes VOLn livres da planta, o mesmo `grupo` e o nome da definição em `objeto_parametrico`."""
    from estructo.modelo.comandos import ComandoRecusado, Diferenca, Entrada
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None:
        raise ComandoRecusado(f"planta {pavimento_id or 'vazia'} não existe")
    try:
        d = de_json(definicao) if isinstance(definicao, dict) else definicao
        objetos = instanciar(d, valores, (float(ponto[0]), float(ponto[1])), float(angulo), float(cota_base))
    except (ValueError, TypeError, IndexError, AttributeError) as erro:
        raise ComandoRecusado(str(erro)) from erro
    grupo = uuid.uuid4().hex
    usados = {o.nome for o in pav.volumetria}
    k, criados = 1, []
    for obj in objetos:
        while f"VOL{k}" in usados:
            k += 1
        obj.nome, obj.grupo, obj.objeto_parametrico = f"VOL{k}", grupo, d.nome
        usados.add(obj.nome)
        criados.append(Entrada(obj.id, "ObjetoVolumetria", pavimento_id, len(pav.volumetria) + len(criados), obj))
    return Diferenca(f"Inserir {d.nome} ({len(criados)} sólidos)", edificio.id, criados=tuple(criados))


COMANDOS = {"inserir_parametrico": inserir_parametrico}


# --- inserção por clique (N.4c2) ------------------------------------------------------------------
@dataclass
class Insercao:
    """O objeto escolhido na biblioteca para o próximo clique: a definição (JSON de `para_json`), os valores dos
    parâmetros, o ângulo (rad) e a altura da base (m) acima do piso da planta ou, no 3D,
    acima do ponto clicado. Fica guardado enquanto o comando corre (a tela escolhe, o clique insere)."""
    definicao: dict[str, Any]
    valores: dict[str, float] = field(default_factory=dict)
    angulo: float = 0.0
    cota_base: float = 0.0


_insercao: Insercao | None = None


def definir_insercao(insercao: Insercao | None) -> None:
    global _insercao
    _insercao = insercao


def insercao_ativa() -> Insercao | None:
    return _insercao


def objetos_da_insercao(ponto, cota_base: float = 0.0) -> list[ObjetoVolumetria]:
    """Os sólidos da inserção ativa no ponto (prévia); vazio sem inserção ou se a definição não monta."""
    if _insercao is None:
        return []
    try:
        d = de_json(_insercao.definicao)
        return instanciar(d, _insercao.valores, (float(ponto[0]), float(ponto[1])), _insercao.angulo,
                          cota_base + _insercao.cota_base)
    except (ValueError, TypeError, IndexError, AttributeError):
        return []


def inserir_no_ponto(edificio, pavimento_id: str, ponto, cota_base: float = 0.0):
    """A diferença do `inserir_parametrico` com a inserção ativa no ponto; None sem inserção."""
    if _insercao is None:
        return None
    return inserir_parametrico(edificio, pavimento_id, _insercao.definicao, ponto, _insercao.angulo,
                               cota_base + _insercao.cota_base,
                               _insercao.valores)


# --- treliça por dois pontos (N.7b) ---------------------------------------------------------------
_ultima_trelica: Insercao | None = None


def parametro_do_vao(definicao: DefinicaoParametrica) -> str:
    """O parâmetro que é o vão da treliça (a definição cabe entre dois pontos), ou "" se não há."""
    nomes = {p.nome for p in definicao.parametros}
    vaos = {str(p.dimensoes.get("vao", "")).strip() for p in definicao.partes if p.forma == TRELICA}
    return next(iter(vaos)) if len(vaos) == 1 and vaos <= nomes else ""


def lembrar_trelica(insercao: Insercao | None) -> None:
    """A última treliça inserida por dois pontos: é a da prévia e a que a janela abre escolhida na próxima vez."""
    global _ultima_trelica
    _ultima_trelica = insercao


def ultima_trelica() -> Insercao:
    if _ultima_trelica is not None:
        return _ultima_trelica
    from estructo.modelo import trelicas_cobertura as tc
    return Insercao(para_json(tc.definicoes()[0]))


def vao_e_angulo(p0, p1) -> tuple[float, float]:
    """Distância (m) e direção (rad) do primeiro ao segundo apoio."""
    dx, dy = float(p1[0]) - float(p0[0]), float(p1[1]) - float(p0[1])
    return math.hypot(dx, dy), math.atan2(dy, dx)


def trelica_entre_pontos(p0, p1, cota_base: float = 0.0) -> list[ObjetoVolumetria]:
    """Prévia: a última treliça com o vão e a direção dos dois pontos; vazio se ela não monta com esse vão."""
    ins = ultima_trelica()
    vao, angulo = vao_e_angulo(p0, p1)
    try:
        d = de_json(ins.definicao)
        return instanciar(d, {**ins.valores, parametro_do_vao(d): vao}, (float(p0[0]), float(p0[1])), angulo,
                          cota_base + ins.cota_base)
    except (ValueError, TypeError, IndexError, AttributeError):
        return []
