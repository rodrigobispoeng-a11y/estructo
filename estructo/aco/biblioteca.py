"""BP.1: os perfis, os aços, os meios de ligação, as telhas e os painéis próprios, somados aos de fábrica (pedido do Eng. Rodrigo, 26/12/2026). Sem Qt.

- Biblioteca do escritório: um arquivo JSON na pasta de bibliotecas das Preferências, com as categorias, os perfis, os aços, os parafusos,
  os eletrodos, os chumbadores (BP.4), as telhas, os painéis, o steel deck (BP.4b) e a lista dos perfis de fábrica que o escritório tirou
  de uso. É dado do escritório: não entra no repositório nem no instalador.
- Projeto: ao gravar, o arquivo leva as definições dos próprios que ele usa (`Projeto.perfis_proprios`, `acos_proprios`,
  `meios_proprios` e `produtos_proprios`), para abrir igual em outra máquina. Com o mesmo nome e medidas diferentes, no projeto aberto vale a do projeto.
- Os de fábrica não mudam: são as tabelas publicadas, de que dependem os projetos gravados. Para mudar um, copia-se.
- O perfil que o projeto aberto usa também não muda de medida (o resultado calculado ficaria com o nome certo e a seção errada): grava-se outro
  nome e trocam-se as peças. Vale o mesmo para o aço.

O próprio é sempre de uma das famílias de fábrica, porque é a família que diz a norma, o aço e o desenho; a categoria é só do usuário.
"""
from __future__ import annotations

import atexit
import json
import math
import multiprocessing
import os
import tempfile
from dataclasses import asdict, dataclass, field, fields, replace
from pathlib import Path
from typing import NamedTuple

from estructo.aco import materiais as mt
from estructo.aco import meios_proprios as mp
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import produtos_fechamento as pr
from estructo.modelo import produtos_proprios as pp

FORMATO, VERSAO_FORMATO = "estructo-perfis-e-materiais", 1
EXTENSAO = ".estructo-aco.json"
NOME_ARQUIVO = "perfis-e-materiais" + EXTENSAO
CATEGORIA_PADRAO = "Perfis do escritório"
NOME_MAXIMO = 40
_AMBIENTE = "ESTRUCTO_ACO_PROPRIO"                      # o arquivo que os processos de trabalho leem

I_LAMINADO, I_SOLDADO, U_LAMINADO, L_LAMINADO = "I ou H laminado", "I ou H soldado", "U laminado", "Cantoneira laminada"
I_MESAS, T_LAMINADO, T_SOLDADO = "I soldado de mesas diferentes", "T laminado", "T soldado"
U_DOBRADO, UE_DOBRADO = "U dobrado", "U enrijecido dobrado (Ue)"
TUBO_RETANGULAR, TUBO_CIRCULAR = "Tubo quadrado ou retangular", "Tubo circular"
BARRA_REDONDA = "Barra redonda maciça"


@dataclass(frozen=True)
class Tipo:
    forma: str
    familia: str                    # no I soldado, a série sai das proporções
    medidas: tuple[str, ...]        # os campos de `PerfilProprio` que o tipo pede
    opcionais: tuple[str, ...] = ("massa",)


TIPOS = {
    I_LAMINADO: Tipo("I", pf.W_HP, ("h", "b", "tw", "tf", "raio"), ("area", "massa")),
    I_SOLDADO: Tipo("I", "", ("h", "b", "tw", "tf")),
    I_MESAS: Tipo("I", pf.I_MONO, ("h", "b", "tf", "b_inf", "tf_inf", "tw")),
    U_LAMINADO: Tipo("U", pf.U_LAMINADO, ("h", "b", "tw", "tf"), ("raio", "area", "massa")),
    L_LAMINADO: Tipo("L", pf.CANTONEIRA, ("b", "tw"), ("h", "raio", "area", "massa")),
    T_LAMINADO: Tipo("T", pf.T_LAMINADO, ("h", "b", "tw", "tf", "raio"), ("area", "massa")),
    T_SOLDADO: Tipo("T", pf.T_SOLDADO, ("h", "b", "tw", "tf")),
    U_DOBRADO: Tipo("U", pf.U_DOBRADO, ("h", "b", "tw")),
    UE_DOBRADO: Tipo("Ue", pf.UE_DOBRADO, ("h", "b", "enrijecedor", "tw")),
    TUBO_RETANGULAR: Tipo("TR", pf.TUBO_RETANGULAR, ("h", "b", "tw")),
    TUBO_CIRCULAR: Tipo("TC", pf.TUBO_CIRCULAR, ("h", "tw")),
    BARRA_REDONDA: Tipo("R", pf.REDONDA, ("h",)),
}
_ROTULO = {"h": "altura", "b": "largura", "tw": "espessura", "tf": "espessura da mesa", "raio": "raio", "enrijecedor": "enrijecedor",
           "area": "área", "massa": "massa", "b_inf": "largura da mesa de baixo", "tf_inf": "espessura da mesa de baixo"}

MESAS = {pf.MESA_AMERICANA: "Inclinada, padrão americano", pf.MESA_UPN: "Inclinada, UPN", pf.MESA_PARALELA: "Paralela, UPE"}


# as categorias da biblioteca padrão, na ordem da Central
CATEGORIAS_DE_FABRICA = (
    ("Laminados", (("Perfis I e H (W e HP)", (pf.W_HP,)), ("Perfis U", (pf.U_LAMINADO,)), ("Cantoneiras", (pf.CANTONEIRA,)))),
    ("Soldados", (("Colunas CS", (pf.SOLDADO["CS"],)), ("Vigas-coluna CVS", (pf.SOLDADO["CVS"],)), ("Vigas VS", (pf.SOLDADO["VS"],)))),
    ("Dobrados a frio", (("U simples", (pf.U_DOBRADO,)), ("U enrijecido (Ue)", (pf.UE_DOBRADO,)))),
    ("Tubos", (("Quadrados e retangulares", (pf.TUBO_RETANGULAR,)), ("Circulares", (pf.TUBO_CIRCULAR,)))),
    ("Tirantes flexíveis", (("Barras redondas", (pf.REDONDA,)), ("Cabos de aço", (pf.CABO,)))),
    ("Compostos", (("Dupla cantoneira", tuple(pf.DUPLA_CANTONEIRA.values())), ("Duas cantoneiras em U", (pf.PAR_EM_U,)),
                   ("Dois U pelas costas", tuple(pf.DUPLO_U.values())),
                   ("Caixão de dois U", (pf.CAIXAO_U,)),
                   ("Caixão de dois Ue", (pf.CAIXAO_UE,)))),
)


class ArquivoInvalido(ValueError):
    pass


@dataclass
class PerfilProprio:
    """Medidas externas em mm, área em cm² e massa em kg/m; zero nas opcionais = calculada. Na cantoneira, `h`
    zero = abas iguais. `mesa`: só no U laminado. `b_inf` e `tf_inf`: a mesa de baixo do I de mesas
    diferentes, em que `b` e `tf` são os da de cima."""
    nome: str
    tipo: str = I_SOLDADO
    categoria: str = CATEGORIA_PADRAO
    h: float = 0.0
    b: float = 0.0
    tw: float = 0.0
    tf: float = 0.0
    raio: float = 0.0
    enrijecedor: float = 0.0
    area: float = 0.0
    massa: float = 0.0
    mesa: str = pf.MESA_AMERICANA
    b_inf: float = 0.0
    tf_inf: float = 0.0


@dataclass
class Biblioteca:
    categorias: list[str] = field(default_factory=lambda: [CATEGORIA_PADRAO])
    perfis: list[PerfilProprio] = field(default_factory=list)
    acos: list[mt.Aco] = field(default_factory=list)
    fora_de_uso: list[str] = field(default_factory=list)            # nomes dos perfis de fábrica
    meios: list[mp.Meio] = field(default_factory=list)
    produtos: list[pp.ProdutoProprio] = field(default_factory=list)  # BP.4b: telhas, painéis e steel deck


# --- conferência e conversão --------------------------------------------------------------------------------------------
def _serie_soldada(h: float, b: float) -> str:
    """As séries da NBR 5884 pela proporção: CS com d ≈ bf, CVS até 1,5 e VS acima."""
    return pf.SOLDADO["CS" if h <= 1.05 * b else "CVS" if h <= 1.5 * b + 1e-9 else "VS"]


def _conferir_numeros(d: PerfilProprio, t: Tipo) -> None:
    for campo in ("h", "b", "tw", "tf", "raio", "enrijecedor", "area", "massa", "b_inf", "tf_inf"):
        v = getattr(d, campo)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
            raise ValueError(f"{_ROTULO[campo]}: valor inválido")
        if campo in t.medidas and campo != "raio" and not v > 0:
            raise ValueError(f"informe a {_ROTULO[campo]}" if campo != "enrijecedor" else "informe o enrijecedor")
    if d.mesa != "" and (d.tipo != U_LAMINADO or d.mesa not in tuple(MESAS)):
        raise ValueError("mesa do U desconhecida")
    if d.mesa == pf.MESA_PARALELA and not d.raio:
        raise ValueError("informe o raio entre a alma e a mesa")
    h, b, tw = d.h, d.b, d.tw
    if d.tipo == I_MESAS:
        if (d.b, d.tf) == (d.b_inf, d.tf_inf):
            raise ValueError("com as mesas iguais, use o tipo I ou H soldado")
        if d.tf + d.tf_inf >= h or tw >= min(b, d.b_inf):
            raise ValueError("as mesas e a alma não cabem nas medidas externas")
    elif t.forma in ("I", "U", "T") and "tf" in t.medidas and ((1 if t.forma == "T" else 2) * d.tf >= h or tw >= b):
        raise ValueError("as mesas e a alma não cabem nas medidas externas")
    if t.forma == "T" and d.raio > min(h - d.tf, (b - tw) / 2) or t.forma == "I" and d.raio > min((h - 2 * d.tf) / 2, (b - tw) / 2):
        raise ValueError("o raio não cabe entre a alma e a mesa")
    if t.forma == "L" and tw >= min(h or b, b) / 2:
        raise ValueError("a espessura não cabe na aba")
    if t.forma == "TC" and 2 * tw >= h or t.forma == "TR" and 4 * tw >= min(h, b):
        raise ValueError("a espessura não cabe no tubo")
    dobras = 2 if t.forma == "U" else 4
    if d.tipo in (U_DOBRADO, UE_DOBRADO) and (h <= 4 * tw or b <= dobras * tw):
        raise ValueError("as dobras não cabem nas medidas externas")
    if t.forma == "Ue" and not 2 * tw < d.enrijecedor < h / 2:
        raise ValueError("o enrijecedor vai de duas espessuras à metade da altura")


def problemas_do_nome(nome) -> str:
    """O motivo de o nome não servir; vazio se serve."""
    if not isinstance(nome, str) or not nome.strip() or nome != nome.strip():
        return "o perfil precisa de nome, sem espaço no começo nem no fim"
    if len(nome) > NOME_MAXIMO or not nome.isprintable():
        return f"o nome tem até {NOME_MAXIMO} letras"
    return ""


def perfil(d: PerfilProprio) -> pf.Perfil:
    """O perfil do catálogo a partir da definição. ValueError com o motivo se as medidas não fecham uma seção."""
    motivo = problemas_do_nome(d.nome)
    t = TIPOS.get(d.tipo)
    if motivo or t is None:
        raise ValueError(motivo or f"tipo de perfil desconhecido: {d.tipo}")
    if not isinstance(d.categoria, str) or not d.categoria.strip():
        raise ValueError("o perfil precisa de categoria")
    _conferir_numeros(d, t)
    h, b, tw, tf = d.h, d.b, d.tw, d.tf if "tf" in t.medidas else d.tw
    if t.forma == "L":
        h = h or b
    elif t.forma == "TC":
        b = h
    elif t.forma == "R":
        b = tw = tf = h
    mesas = ((d.b, d.tf), (d.b_inf, d.tf_inf)) if d.tipo == I_MESAS else ()
    if mesas:
        b, tf = (max(v) for v in zip(*mesas))
    p = pf.Perfil(d.nome, t.familia or _serie_soldada(h, b), t.forma, h, b, tw, tf, 0.0, d.enrijecedor if t.forma == "Ue" else 0.0,
                  categoria=d.categoria, raio=d.raio if t.forma in ("U", "L") and "raio" in t.opcionais or d.tipo == T_LAMINADO else 0.0,
                  mesa=d.mesa, mesas=mesas)
    area = d.area if "area" in t.opcionais else 0.0
    if d.tipo == I_LAMINADO:                                 # daqui para a frente o raio é o que a área dá (D-3043)
        chapas = (2 * b * tf + (h - 2 * tf) * tw) / 100
        area = area or chapas + (4 - math.pi) * d.raio ** 2 / 100
        com_raio = chapas + (4 - math.pi) * d.raio ** 2 / 100
        if area < chapas - 1e-9 or abs(area / com_raio - 1) > 0.02:
            raise ValueError(f"a área publicada não fecha com as medidas, que dão {pf._mm(round(com_raio, 2))} cm²: confira o raio")
    try:
        contornos = pf.contornos(p)
    except (ValueError, ArithmeticError) as erro:
        raise ValueError("as medidas não fecham uma seção") from erro
    from shapely.geometry import Polygon
    corpo = Polygon(contornos[0].contorno, [contornos[0].vazio] if contornos[0].vazio else [])
    if not corpo.is_valid or corpo.area <= 0:
        raise ValueError("as medidas não fecham uma seção: confira os raios e as espessuras")
    from estructo.aco.secoes import de_perfil
    desenhada = corpo.area * 1e4
    if t.forma in ("U", "L", "T") and "area" in t.opcionais:
        if area and abs(area / desenhada - 1) > 0.05:
            raise ValueError(f"a área publicada não fecha com as medidas, que dão {pf._mm(round(desenhada, 2))} cm²")
        area = area or desenhada
    p = replace(p, area=area)
    calculada = de_perfil(p).area * mt.MASSA_ESPECIFICA
    if d.massa and abs(d.massa / calculada - 1) > 0.10:
        raise ValueError(f"a massa não fecha com as medidas, que dão {pf._mm(round(calculada, 2))} kg/m")
    return replace(p, massa=d.massa or round(calculada, 2))


def de_catalogo(p: pf.Perfil, nome: str, categoria: str = CATEGORIA_PADRAO) -> PerfilProprio:
    """Cópia de um perfil do catálogo para o usuário editar. ValueError nos compostos, que saem sozinhos dos perfis de que são feitos."""
    if p.familia == pf.CABO:                                 # MET.39c: só os diâmetros com terminais de catálogo
        raise ValueError("o cabo de aço não tem cópia: os terminais dele são os dos diâmetros do catálogo")
    tipo = next((n for n, t in TIPOS.items() if (t.familia or None) == p.familia), I_SOLDADO if p.familia in pf.SOLDADO.values() else "")
    if not tipo:
        raise ValueError("a dupla cantoneira e o caixão saem dos perfis de que são feitos: copie um deles")
    t = TIPOS[tipo]
    d = PerfilProprio(nome, tipo, categoria, **{c: float(getattr(p, c)) for c in t.medidas if c not in ("raio", "b_inf", "tf_inf")})
    if tipo == I_MESAS:
        (d.b, d.tf), (d.b_inf, d.tf_inf) = p.mesas
    if tipo == I_LAMINADO:
        d.raio, d.area = round(1000 * pf.raio_de_concordancia(p), 2), p.area
    elif tipo in (U_LAMINADO, L_LAMINADO, T_LAMINADO):
        d.raio, d.area = round(1000 * pf.raios(p)[0], 2), p.area
        d.mesa = p.mesa
        if tipo == L_LAMINADO and p.h != p.b:
            d.h = p.h
    d.massa = p.massa if tipo not in (TUBO_RETANGULAR,) else 0.0          # a do tubo de fábrica é a do redondo de origem
    return d


def propriedades(p: pf.Perfil) -> list[tuple[str, float, str, int]]:
    """(símbolo, valor, unidade, casas) das propriedades que o cálculo usa, em cm."""
    from estructo.aco.secoes import de_perfil
    s = de_perfil(p)
    lista = [("Massa", p.massa, "kg/m", 2), ("A", s.area * 1e4, "cm²", 2), ("Ix", s.ix * 1e8, "cm⁴", 1), ("Wx", s.wx * 1e6, "cm³", 1),
             ("Zx", s.zx * 1e6, "cm³", 1), ("rx", s.rx * 100, "cm", 2), ("Iy", s.iy * 1e8, "cm⁴", 1), ("Wy", s.wy * 1e6, "cm³", 1),
             ("Zy", s.zy * 1e6, "cm³", 1), ("ry", s.ry * 100, "cm", 2), ("J", s.j * 1e8, "cm⁴", 2), ("Cw", s.cw * 1e12, "cm⁶", 0)]
    if s.forma in ("L", "2L"):
        lista.append(("rmín", s.rmin * 100, "cm", 2))
    if s.x0:
        lista += [("xg", s.xg * 100, "cm", 2), ("x0", s.x0 * 100, "cm", 2)]
    return lista


def problemas_do_aco(a) -> str:
    if problemas_do_nome(a.nome):
        return problemas_do_nome(a.nome).replace("o perfil", "o aço")
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in (a.fy, a.fu)) or not 100 <= a.fy <= 1000:
        return "fy vai de 100 a 1000 MPa"
    return "" if a.fy < a.fu <= 1500 else "fu tem de ser maior que fy, até 1500 MPa"


def avisos_do_aco(a) -> str:
    """Os limites de cada norma: NBR 8800:2024, 4.6.2.2.1, e NBR 14762:2010, 4.1.1."""
    avisos = []
    if a.fy > 450 or a.fu < 1.15 * a.fy - 1e-9:
        avisos.append("Fora da NBR 8800, 4.6.2.2.1, que pede fy até 450 MPa e fu/fy de ao menos 1,15.")
    if a.fu < 1.08 * a.fy - 1e-9:
        avisos.append("Fora da NBR 14762, 4.1.1, que pede fu/fy de ao menos 1,08 nos dobrados.")
    return " ".join(avisos)


# --- arquivo ------------------------------------------------------------------------------------------------------------
def _lido(classe, dados, onde: str):
    if not isinstance(dados, dict) or set(dados) - {f.name for f in fields(classe)} or "nome" not in dados:
        raise ArquivoInvalido(f"{onde}: mal formado")
    try:
        return classe(**dados)
    except TypeError as erro:
        raise ArquivoInvalido(f"{onde}: {erro}") from erro


def ler_perfis(dados, onde: str = "perfis") -> list[PerfilProprio]:
    if not isinstance(dados, list):
        raise ArquivoInvalido(f"{onde}: esperada lista")
    saida = []
    for k, bruto in enumerate(dados):
        d = _lido(PerfilProprio, bruto, f"{onde}[{k}]")
        try:
            perfil(d)
        except (ValueError, TypeError) as erro:
            raise ArquivoInvalido(f"{onde}[{k}]: {d.nome}: {erro}") from erro
        if any(x.nome == d.nome for x in saida):
            raise ArquivoInvalido(f"{onde}[{k}]: nome repetido ({d.nome})")
        saida.append(d)
    return saida


def ler_acos(dados, onde: str = "aços") -> list[mt.Aco]:
    if not isinstance(dados, list):
        raise ArquivoInvalido(f"{onde}: esperada lista")
    saida = []
    for k, bruto in enumerate(dados):
        a = _lido(mt.Aco, bruto, f"{onde}[{k}]")
        if motivo := problemas_do_aco(a):
            raise ArquivoInvalido(f"{onde}[{k}]: {motivo}")
        if any(x.nome == a.nome for x in saida):
            raise ArquivoInvalido(f"{onde}[{k}]: nome repetido ({a.nome})")
        saida.append(a)
    return saida


def ler_meios(dados, onde: str = "meios de ligação") -> list[mp.Meio]:
    if not isinstance(dados, list):
        raise ArquivoInvalido(f"{onde}: esperada lista")
    saida = []
    for k, bruto in enumerate(dados):
        m = _lido(mp.Meio, bruto, f"{onde}[{k}]")
        if motivo := problemas_do_meio(m):
            raise ArquivoInvalido(f"{onde}[{k}]: {motivo}")
        if any(x.nome == m.nome for x in saida):
            raise ArquivoInvalido(f"{onde}[{k}]: nome repetido ({m.nome})")
        saida.append(m)
    return saida


def ler_produtos(dados, onde: str = "telhas e painéis") -> list[pp.ProdutoProprio]:
    if not isinstance(dados, list):
        raise ArquivoInvalido(f"{onde}: esperada lista")
    saida = []
    for k, bruto in enumerate(dados):
        p = _lido(pp.ProdutoProprio, bruto, f"{onde}[{k}]")
        if motivo := problemas_do_produto(p):
            raise ArquivoInvalido(f"{onde}[{k}]: {motivo}")
        if any(x.nome == p.nome for x in saida):
            raise ArquivoInvalido(f"{onde}[{k}]: nome repetido ({p.nome})")
        saida.append(pp.completo(p))                         # o concreto da onda sai das medidas, não do arquivo
    return saida


def problemas_do_produto(p: pp.ProdutoProprio) -> str:
    return problemas_do_nome(p.nome).replace("o perfil", "o produto") or pp.problemas(p)


def problemas_do_meio(m: mp.Meio) -> str:
    return problemas_do_nome(m.nome).replace("o perfil", "o item") or mp.problemas(m)


def para_dados(b: Biblioteca) -> dict:
    return {"formato": FORMATO, "versao_formato": VERSAO_FORMATO, "categorias": list(b.categorias), "perfis": [asdict(p) for p in b.perfis],
            "acos": [asdict(a) for a in b.acos], "fora_de_uso": sorted(set(b.fora_de_uso)), "meios": [asdict(m) for m in b.meios],
            "produtos": [asdict(p) for p in b.produtos]}


def de_dados(dados, nome: str = "biblioteca") -> Biblioteca:
    if not isinstance(dados, dict) or dados.get("formato") != FORMATO:
        raise ArquivoInvalido(f"{nome}: não é uma biblioteca de perfis e materiais do Estructo")
    if dados.get("versao_formato") != VERSAO_FORMATO:
        raise ArquivoInvalido(f"{nome}: versão {dados.get('versao_formato')} não suportada")
    textos = {c: dados.get(c, []) for c in ("categorias", "fora_de_uso")}
    if not all(isinstance(v, list) and all(isinstance(x, str) and x.strip() for x in v) for v in textos.values()):
        raise ArquivoInvalido(f"{nome}: categorias ou perfis fora de uso inválidos")
    b = Biblioteca(textos["categorias"], ler_perfis(dados.get("perfis", []), f"{nome}: perfis"), ler_acos(dados.get("acos", []), f"{nome}: aços"),
                   textos["fora_de_uso"], ler_meios(dados.get("meios", []), f"{nome}: meios de ligação"),
                   ler_produtos(dados.get("produtos", []), f"{nome}: telhas e painéis"))
    b.categorias = list(dict.fromkeys((*(b.categorias or [CATEGORIA_PADRAO]), *(p.categoria for p in b.perfis))))
    return b


def copia(b: Biblioteca) -> Biblioteca:
    return de_dados(json.loads(json.dumps(para_dados(b))))


def abrir(caminho: str | Path) -> Biblioteca:
    """A do arquivo; o que ainda não existe é a biblioteca vazia."""
    caminho = Path(caminho)
    if not caminho.exists():
        return Biblioteca()
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as erro:
        raise ArquivoInvalido(f"{caminho.name}: {erro}") from erro
    return de_dados(dados, caminho.name)


def gravar(b: Biblioteca, caminho: str | Path) -> None:
    dados = para_dados(b)
    de_dados(dados)                                          # o que grava também abre
    _escrever(dados, Path(caminho))


def _escrever(dados: dict, caminho: Path) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=caminho.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=1)
        os.replace(tmp, caminho)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


# --- edição (pura: a tela grava depois) ---------------------------------------------------------------------------------
def nome_livre(b: Biblioteca, nome: str) -> str:
    usados = {*pf.de_fabrica(), *mp.nomes_de_fabrica(), *pr.PRODUTOS, *(x.nome for x in (*b.perfis, *mt.ACOS, *b.acos, *b.meios, *b.produtos))}
    livre, k = nome[:NOME_MAXIMO], 2
    while livre in usados:
        fim = f" {k}"
        livre, k = nome[:NOME_MAXIMO - len(fim)].rstrip() + fim, k + 1
    return livre


def _nome_ocupado(nome: str, outros, fabrica) -> None:
    chave = nome.casefold().replace(" ", "")
    if any(chave == x.casefold().replace(" ", "") for x in (*fabrica, *outros)):
        raise ValueError(f"já existe {nome}")


def guardar_perfil(b: Biblioteca, d: PerfilProprio, no_lugar_de: str = "") -> None:
    """Acrescenta o perfil, ou troca o de nome `no_lugar_de`."""
    perfil(d)
    outros = [perfil(p) for p in b.perfis if p.nome != no_lugar_de]
    _nome_ocupado(d.nome, (p.nome for p in (*outros, *pf.compostos(outros))), pf.de_fabrica())
    for composto in pf.compostos([perfil(d)]):               # «2» + o nome: o caixão e a dupla cantoneira que saem dele
        _nome_ocupado(composto.nome, (p.nome for p in outros), pf.de_fabrica())
    if d.categoria not in b.categorias:
        b.categorias.append(d.categoria)
    k = next((k for k, p in enumerate(b.perfis) if p.nome == no_lugar_de), len(b.perfis))
    b.perfis[k:k + 1] = [d]


def guardar_aco(b: Biblioteca, a: mt.Aco, no_lugar_de: str = "") -> None:
    if motivo := problemas_do_aco(a):
        raise ValueError(motivo)
    _nome_ocupado(a.nome, (x.nome for x in (*b.acos, *b.meios, *b.produtos) if x.nome != no_lugar_de), (x.nome for x in mt.ACOS))
    k = next((k for k, x in enumerate(b.acos) if x.nome == no_lugar_de), len(b.acos))
    b.acos[k:k + 1] = [a]


def guardar_meio(b: Biblioteca, m: mp.Meio, no_lugar_de: str = "") -> None:
    if motivo := problemas_do_meio(m):
        raise ValueError(motivo)
    _nome_ocupado(m.nome, (x.nome for x in (*b.meios, *b.acos, *b.produtos) if x.nome != no_lugar_de), (*mp.nomes_de_fabrica(), *(x.nome for x in mt.ACOS)))
    k = next((k for k, x in enumerate(b.meios) if x.nome == no_lugar_de), len(b.meios))
    b.meios[k:k + 1] = [m]


def guardar_produto(b: Biblioteca, p: pp.ProdutoProprio, no_lugar_de: str = "") -> None:
    p = pp.completo(p)
    if motivo := problemas_do_produto(p):
        raise ValueError(motivo)
    _nome_ocupado(p.nome, (x.nome for x in (*b.produtos, *b.acos, *b.meios) if x.nome != no_lugar_de), (*pr.PRODUTOS, pr.PRODUTO_LIVRE))
    k = next((k for k, x in enumerate(b.produtos) if x.nome == no_lugar_de), len(b.produtos))
    b.produtos[k:k + 1] = [p]


def pode_tirar_de_uso(p: pf.Perfil) -> bool:
    return not p.categoria and p.nome == pf.nome_do_componente(p)


def com_uso(fora: list[str], nomes, em_uso: bool) -> list[str]:
    """Os perfis fora de uso depois de pôr `nomes` em uso ou de os tirar."""
    return sorted(set(fora) - set(nomes) if em_uso else {*fora, *nomes})


def renomear_categoria(b: Biblioteca, antiga: str, nova: str) -> None:
    """Com o nome de outra categoria, junta as duas."""
    if not nova.strip():
        raise ValueError("a categoria precisa de nome")
    b.categorias = list(dict.fromkeys(nova.strip() if c == antiga else c for c in b.categorias))
    for p in b.perfis:
        if p.categoria == antiga:
            p.categoria = nova.strip()


def juntar(b: Biblioteca, outra: Biblioteca) -> tuple[list[str], list[str]]:
    """Importa perfis, aços, meios de ligação, telhas e painéis de outra biblioteca: (os nomes que entraram, os que já existiam e ficaram como estavam)."""
    entraram, ficaram = [], []
    for item, guardar in (*((p, guardar_perfil) for p in outra.perfis), *((a, guardar_aco) for a in outra.acos), *((m, guardar_meio) for m in outra.meios),
                          *((p, guardar_produto) for p in outra.produtos)):
        try:
            guardar(b, item)
            entraram.append(item.nome)
        except ValueError:
            ficaram.append(item.nome)
    return entraram, ficaram


# --- o que vale agora ---------------------------------------------------------------------------------------------------
class Definicoes(NamedTuple):
    """Por nome. `a | b`: as de `b` por cima das de `a`."""
    perfis: dict[str, PerfilProprio] = {}
    acos: dict[str, mt.Aco] = {}
    meios: dict[str, mp.Meio] = {}
    produtos: dict[str, pp.ProdutoProprio] = {}

    def __or__(self, outra: Definicoes) -> Definicoes:
        return Definicoes(*(a | b for a, b in zip(self, outra, strict=True)))

    def nomes(self) -> set[str]:
        return {n for d in self for n in d}


_CAMPOS_DO_PROJETO = ("perfis_proprios", "acos_proprios", "meios_proprios", "produtos_proprios")             # na ordem de `Definicoes`
_ESCRITORIO = Biblioteca()
_DO_PROJETO = Definicoes()
_ABERTO = None                                             # o projeto da tela
_arquivo_da_sessao = ""


def do_escritorio() -> Biblioteca:
    return _ESCRITORIO


def usar(b: Biblioteca) -> None:
    """A biblioteca do escritório passa a ser esta."""
    global _ESCRITORIO
    _ESCRITORIO = b
    _publicar()


def mudar(caminho: str | Path, fazer) -> None:
    """`fazer(biblioteca)` sobre a versão atual do arquivo, que é gravada e passa a valer. ValueError ou OSError: nada muda."""
    b = abrir(caminho)
    fazer(b)
    gravar(b, caminho)
    fixar()
    usar(b)


def _da_biblioteca(b: Biblioteca) -> Definicoes:
    return Definicoes(*({x.nome: x for x in lista} for lista in (b.perfis, b.acos, b.meios, b.produtos)))


def definicoes() -> Definicoes:
    """As definições que valem: as do escritório e, por cima, as do projeto aberto."""
    return _da_biblioteca(_ESCRITORIO) | _DO_PROJETO


def so_do_projeto() -> Definicoes:
    """As definições do projeto aberto que não estão no escritório ou estão lá com outros valores."""
    do_escritorio = _da_biblioteca(_ESCRITORIO)
    return Definicoes(*({n: x for n, x in dele.items() if not (mesma_secao(seu.get(n), x) if isinstance(x, PerfilProprio) else seu.get(n) == x)}
                        for seu, dele in zip(do_escritorio, _DO_PROJETO, strict=True)))


def mesma_secao(a: PerfilProprio | None, b: PerfilProprio) -> bool:
    return isinstance(a, PerfilProprio) and asdict(a) | {"categoria": ""} == asdict(b) | {"categoria": ""}


def _publicar() -> None:
    perfis, acos, meios, produtos = definicoes()
    b = Biblioteca(list(_ESCRITORIO.categorias), list(perfis.values()), list(acos.values()), list(_ESCRITORIO.fora_de_uso), list(meios.values()),
                   list(produtos.values()))
    _valer(b)
    _para_os_processos(b)


def _valer(b: Biblioteca) -> None:
    pf.definir_proprios([perfil(d) for d in b.perfis], b.fora_de_uso)
    mt.definir_proprios(b.acos)
    mp.publicar(b.meios)
    pr.definir_proprios(b.produtos)


def _para_os_processos(b: Biblioteca) -> None:
    """No Windows o processo de trabalho começa do zero e só recebe o ambiente: ele lê as definições deste arquivo (`herdar`)."""
    global _arquivo_da_sessao
    if multiprocessing.parent_process() is not None:
        return                                               # processo de trabalho: o arquivo é do programa que o abriu
    if not (b.perfis or b.acos or b.fora_de_uso or b.meios or b.produtos):
        os.environ.pop(_AMBIENTE, None)
        return
    if not _arquivo_da_sessao:
        _arquivo_da_sessao = str(Path(tempfile.gettempdir()) / f"estructo-aco-{os.getpid()}.json")
        atexit.register(_apagar_da_sessao, os.getpid())
    _escrever(para_dados(b), Path(_arquivo_da_sessao))
    os.environ[_AMBIENTE] = _arquivo_da_sessao


def _apagar_da_sessao(pid: int) -> None:
    if os.getpid() == pid:                                   # o processo filho do Linux herda o registro do pai
        Path(_arquivo_da_sessao).unlink(missing_ok=True)


def herdar() -> None:
    """No processo de trabalho, as definições do programa que o abriu."""
    global _ESCRITORIO
    caminho = os.environ.get(_AMBIENTE)
    if caminho and caminho != _arquivo_da_sessao:
        _ESCRITORIO = abrir(caminho)
        _valer(_ESCRITORIO)


# --- projeto ------------------------------------------------------------------------------------------------------------
def _ler_do_projeto(projeto) -> Definicoes:
    return Definicoes({p.nome: p for p in ler_perfis(projeto.perfis_proprios, "perfis próprios do projeto")},
                      {a.nome: a for a in ler_acos(projeto.acos_proprios, "aços próprios do projeto")},
                      {m.nome: m for m in ler_meios(projeto.meios_proprios, "meios de ligação próprios do projeto")},
                      {p.nome: p for p in ler_produtos(projeto.produtos_proprios, "telhas e painéis próprios do projeto")})


def completar(projeto) -> None:
    """Ao ler um arquivo, copiar um projeto ou recebê-lo num processo de trabalho: os próprios dele passam a existir. Com um projeto na tela,
    vale a medida desse; sem nenhum, a do último que chegou."""
    if any(getattr(projeto, c) for c in _CAMPOS_DO_PROJETO):
        dele = _ler_do_projeto(projeto)
        _mudar_projeto(dele | _DO_PROJETO if _ABERTO is not None else _DO_PROJETO | dele)


def acrescentar(perfis: list[PerfilProprio]) -> None:
    """AS.2i: os perfis que um arquivo lido traz e o catálogo não tem. O nome que já existe fica com as medidas dele; o projeto só leva os que usa."""
    novos = {d.nome: d for d in perfis if d.nome not in pf.catalogo()}
    if novos:
        _mudar_projeto(_DO_PROJETO | Definicoes(novos))


def assumir(projeto) -> None:
    """O projeto passa a ser o aberto na tela: valem os próprios dele e saem os do anterior. None: nenhum aberto."""
    global _ABERTO
    _ABERTO = projeto
    _mudar_projeto(_ler_do_projeto(projeto) if projeto is not None else Definicoes())


def fixar() -> None:
    """Antes de mudar a biblioteca: o que o projeto aberto usa ou já usou fica com a medida de agora até ele ser fechado, porque o desfazer
    pode trazer de volta."""
    if _ABERTO is not None:
        sincronizar(_ABERTO)
        _mudar_projeto(_DO_PROJETO | _ler_do_projeto(_ABERTO))


def fixados() -> set[str]:
    """Os nomes cuja medida não pode mudar com o projeto aberto."""
    return usados(_ABERTO) | _DO_PROJETO.nomes()


def _mudar_projeto(dele: Definicoes) -> None:
    global _DO_PROJETO
    pf.catalogo()                                            # no processo de trabalho, primeiro o que ele herda
    if dele != _DO_PROJETO:
        _DO_PROJETO = dele
        _publicar()


def _textos(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from _textos(v)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from _textos(v)
    elif hasattr(x, "__dataclass_fields__"):
        yield from _textos(vars(x))


_LISTAS_DO_ACO = ("barras_metalicas", "conjuntos_metalicos", "chapas_metalicas", "ligacoes_metalicas", "ligacoes_projeto",
                  "parafusos_metalicos", "soldas_metalicas")


def usados(projeto) -> set[str]:
    """Os nomes dos próprios em uso no projeto."""
    nomes = definicoes().nomes()
    return _citados(projeto) & nomes if projeto is not None and nomes else set()


def _citados(projeto) -> set[str]:
    """Os textos das peças, das macros, das ligações e dos critérios, com os perfis de que são feitos os compostos."""
    achados: set[str] = set()
    for e in projeto.edificios:
        for pav in e.pavimentos:
            achados.update(v.perfil for v in pav.vigas if v.perfil)
        achados.update(lc.perfil for p in e.pilares for lc in p.lances if lc.perfil)
        for lista in _LISTAS_DO_ACO:
            achados.update(_textos(getattr(e, lista)))
    achados.update(_textos([[c.valor for c in projeto.criterios], projeto.objetos_parametricos]))
    catalogo = pf.catalogo()
    achados |= {pf.nome_do_componente(catalogo[n]) for n in achados if n in catalogo}
    return achados


def sincronizar(projeto) -> None:
    """O projeto leva as definições dos próprios que usa. Antes de gravar, de mandar aos processos e de montar a chave do resultado guardado.
    A definição que o projeto já traz não se perde: fica a dele se ninguém mais conhece o nome ou se o projeto aberto é outro."""
    valem = definicoes()
    seus = [{d["nome"]: d for d in getattr(projeto, c)} for c in _CAMPOS_DO_PROJETO]
    if not (any(valem) or any(seus)):
        return
    nomes = _citados(projeto)
    outro = _ABERTO is not None and projeto is not _ABERTO

    def juntas(valem: dict, dele: dict) -> list[dict]:
        valem = {n: asdict(x) for n, x in valem.items()}
        todas = valem | dele if outro else dele | valem
        return [todas[n] for n in sorted(nomes & todas.keys())]
    for campo, daqui, dele in zip(_CAMPOS_DO_PROJETO, valem, seus, strict=True):
        setattr(projeto, campo, juntas(daqui, dele))
