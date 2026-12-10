"""Leitura de laudos de sondagem SPT em PDF (boletins gerados em CAD/planilha, com texto).

Porte do leitor do FundaCalc (sondagem_pdf.py), com a mesma lógica de reconhecimento; aqui
acrescentam-se a conversão do furo para o dicionário gravado no projeto (`para_dict`, `de_dict`,
`validar_sondagem`) e a imagem da página com os trechos lidos destacados (`imagem_do_laudo`,
`caixas_da_pagina`), sem dependência do Streamlit.

Cópia ÚNICA (revisão do código, item M2, 10/12/2026): antes havia uma cópia aqui e outra no motor da cortina
(`cortinas/motor/sondagem.py`), iguais a menos do nome do bloco nas mensagens. As duas viraram reexportações
deste módulo; o nome do bloco é o parâmetro `bloco` de `validar_sondagem`.

Cada empresa tem o seu modelo de boletim, então nada depende de posições fixas: o boletim é
lido pela posição das palavras na página e as colunas são reconhecidas pelo conteúdo.
  1. colunas da tabela pelas linhas verticais do desenho (sem elas, pelo alinhamento do texto);
  2. régua de profundidade = coluna de números 1, 2, 3… (ou 1,00 · 2,00…, ou 1,45 · 2,45…) de
     metro em metro, admitindo um rótulo faltando; o ajuste linear y = a + b·z converte a altura
     na página em profundidade e define a faixa de cada metro. Duas réguas lado a lado na mesma
     página são dois furos (cada metade é lida à parte);
  3. NSPT de cada metro (NBR 6484: golpes da 2ª + 3ª parcelas de 15 cm):
     - parcelas escritas como fração (2/15, ou 2 sobre 15): a coluna do NSPT é a que concorda
       com a soma das parcelas, linha a linha; sem ela, vale a soma;
     - três colunas de golpes por 15 cm: soma das duas últimas;
     - colunas "30 cm iniciais" e "30 cm finais": a de finais;
     penetração diferente de 30 cm (ex.: 5/31) é convertida para 30 cm, com aviso; NSPT acima
     do máximo (impenetrável, ex.: 40/7, 30/14 na 1ª parcela, ou N lido > 50) é adotado igual ao
     máximo;
  4. camadas pela coluna de cotas das camadas e pela coluna de descrição (texto com areia,
     silte, argila…); sem cotas escritas, pelas linhas horizontais do desenho ou, se o perfil
     geológico for uma imagem, pelas mudanças de cor da imagem (estimadas);
  5. tipo de solo de Aoki-Velloso a partir da descrição (ex.: "AREIA-SILTO-ARGILOSA" →
     Areia siltoargilosa); rocha sã/alterada pela descrição; aterro, turfa e pedregulho
     ficam sem tipo, para o usuário escolher;
  6. conferência: NSPT × consistência/compacidade da descrição (NBR 6484) e grau de confiança
     de cada furo.

Um PDF pode trazer vários laudos (furos de mesmo nome em relatórios diferentes): a régua que
recomeça do alto separa um furo do outro. PDF digitalizado (imagem, sem texto) não é lido: nesse
caso a entrada é manual. A leitura é uma ajuda à digitação — o usuário confere a prévia antes de
aplicar.
"""

from __future__ import annotations

import io
import math
import re
import statistics
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field


ROCHA_ALTERADA, ROCHA_SA = "Rocha alterada", "Rocha sã"
ROCHAS = [ROCHA_ALTERADA, ROCHA_SA]

DECIMAL = re.compile(r"^\d{1,3}[,.]\d{1,2}$")
RÉGUA = re.compile(r"^\d{1,3}[,.]\d{2}$")             # 1,00 (o sumário "1.0 - …" não conta)
INTEIRO = re.compile(r"^(0|[1-9]\d{0,2})$")          # sem zero à esquerda ("01" é rótulo)
FRACOES = re.compile(r"^(?:\d{1,3}/\d{1,2})+$")       # "2/15" ou coladas: "11/1523/15"
FRACAO = re.compile(r"(\d{1,3})/(\d{1,2})")
# nome do furo: SP-01, SP01, SPT - 01, SM-02, SR-1A, ST-03, SP-A; ou "FURO 01" / "FURO Nº 3"
FURO_NUM = r"(S[PMR]T?|ST)\s*[-–]?\s*(\d{1,3})([A-Z]?)\b"
FURO_LETRA = r"(S[PMR]T?|ST)\s*[-–]\s*([A-Z])\b"
ROTULO_FURO = r"(?:PERCUSS[AÃ]O|FURO|SONDAGEM)\s*(?:N[º°o]\.?)?\s*:?\s*"
PALAVRAS_SOLO = ("areia", "arenos", "silte", "siltos", "argila", "argilos", "aterro",
                 "pedregulho", "cascalho", "turfa", "rocha", "solo", "basalt", "granit",
                 "gnaiss", "arenit", "siltit", "argilit", "folhelh", "matac", "laterit")
N_MAX = 50.0                      # NSPT máximo adotado na leitura (impenetrável)
NAO_CAMADA = re.compile(r"limite|impenetr|paralisad|encerrad|fim da sondagem|conclu[ií]d|"
                        r"classifica[cç][aã]o d|descri[cç][aã]o d", re.I)
NOTA_PERFIL = "cotas estimadas pelo desenho do perfil"


# onde o valor foi lido, para a conferência na imagem do laudo: (x0, y0, x1, y1) em pt
Caixa = tuple[float, float, float, float]


@dataclass
class Leitura:
    z: float                     # profundidade do ensaio (m): o metro da régua
    n: float | None              # NSPT adotado (golpes nos 30 cm finais)
    golpes: str = ""             # o que foi lido, ex.: "2/15 1/15 1/15"
    pagina: int = 0              # página do PDF (1, 2, …)
    caixa: Caixa | None = None
    nota: str = ""               # valor estimado ou a conferir (vazio: lido direto)


@dataclass
class CamadaLida:
    topo: float
    base: float
    descricao: str
    tipo: str | None             # um dos 15 tipos de Aoki-Velloso, ou None se não reconhecido
    pagina: int = 0
    caixa: Caixa | None = None
    nota: str = ""               # cotas estimadas etc. (vazio: lidas direto)


@dataclass
class Sondagem:
    nome: str
    paginas: list[int] = field(default_factory=list)
    leituras: list[Leitura] = field(default_factory=list)
    camadas: list[CamadaLida] = field(default_factory=list)
    nivel_agua: float | None = None
    avisos: list[str] = field(default_factory=list)
    na_seco: bool = False        # o laudo declara o furo seco (N.A. não encontrado)
    inconsistencias: list[str] = field(default_factory=list)   # NSPT × consistência

    def spt_por_metro(self) -> list[list[float | None]]:
        """[[z, N], ...] com z = 1, 2, 3… m (convenção do app: o NSPT a z metros representa o
        intervalo [z, z+1)). Metros sem leitura ficam com N = None para não deslocar os demais;
        a tabela vai até o último metro com ensaio, mesmo sem N (impenetrável não legível)."""
        por_z, ultimo = {}, 0
        for l in self.leituras:
            z = math.floor(l.z + 0.05)
            if z >= 1:
                ultimo = max(ultimo, z)
                if l.n is not None:
                    por_z[z] = l.n
        if not por_z:
            return []
        return [[float(z), por_z.get(z)] for z in range(1, ultimo + 1)]

    def notas_por_metro(self) -> list[str]:
        """Observação de conferência de cada linha de spt_por_metro()."""
        por_z = {math.floor(l.z + 0.05): l for l in self.leituras}
        notas = []
        for z, n in self.spt_por_metro():
            l = por_z.get(int(z))
            notas.append(l.nota if l and l.nota else "" if n is not None else "sem leitura")
        return notas

    def confianca(self) -> tuple[str, list[str]]:
        """Grau de confiança da leitura ("alta", "média" ou "baixa") e os motivos. Conversões
        para 30 cm e o limite do NSPT máximo são regras, não incertezas: não contam."""
        spt = self.spt_por_metro()
        motivos, grave = [], False
        if not spt:
            return "baixa", ["nenhum NSPT lido"]
        if not self.camadas:
            return "baixa", ["camadas não encontradas"]
        faltam = sum(n is None for _, n in spt)
        if faltam:
            motivos.append(f"{faltam} metro(s) sem NSPT")
            grave |= faltam > 0.2 * len(spt)
        divergentes = sum("diverge" in l.nota for l in self.leituras)
        if divergentes:
            motivos.append(f"{divergentes} NSPT diferente(s) da soma das parcelas")
        if self.inconsistencias:
            motivos.append(f"{len(self.inconsistencias)} NSPT incompatível(is) com a "
                           "consistência/compacidade descrita")
            grave |= len(self.inconsistencias) >= 3
        estimadas = sum(bool(c.nota) for c in self.camadas)
        if estimadas:
            motivos.append("cotas das camadas estimadas pelo desenho")
        sem_desc = sum(not c.descricao for c in self.camadas)
        if sem_desc:
            motivos.append(f"{sem_desc} camada(s) sem descrição")
            grave |= sem_desc == len(self.camadas)
        if self.nivel_agua is None and not self.na_seco:
            motivos.append("nível d'água não identificado")
        return ("baixa" if grave else "média" if motivos else "alta"), motivos


class ErroLeitura(Exception):
    pass


# ---------------------------------------------------------------- classificação do solo


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower())
                   if unicodedata.category(c) != "Mn")


def _fracao_de_solo(palavra: str) -> tuple[str, bool] | None:
    """('areia'|'silte'|'argila', é substantivo?) para uma palavra da descrição."""
    if palavra in ("areia", "areias"):
        return "areia", True
    if palavra in ("silte", "siltes"):
        return "silte", True
    if palavra in ("argila", "argilas"):
        return "argila", True
    if palavra.endswith("ito"):          # arenito, siltito, argilito: rocha
        return None
    if palavra.startswith("aren"):
        return "areia", False
    if palavra.startswith("silt"):
        return "silte", False
    if palavra.startswith("argil"):
        return "argila", False
    return None


TIPOS_AOKI = {
    ("areia", ()): "Areia",
    ("areia", ("silte",)): "Areia siltosa",
    ("areia", ("silte", "argila")): "Areia siltoargilosa",
    ("areia", ("argila",)): "Areia argilosa",
    ("areia", ("argila", "silte")): "Areia argilossiltosa",
    ("silte", ()): "Silte",
    ("silte", ("areia",)): "Silte arenoso",
    ("silte", ("areia", "argila")): "Silte arenoargiloso",
    ("silte", ("argila",)): "Silte argiloso",
    ("silte", ("argila", "areia")): "Silte argiloarenoso",
    ("argila", ()): "Argila",
    ("argila", ("areia",)): "Argila arenosa",
    ("argila", ("areia", "silte")): "Argila arenossiltosa",
    ("argila", ("silte",)): "Argila siltosa",
    ("argila", ("silte", "areia")): "Argila siltoarenosa",
}


def _fracoes_do_texto(texto: str) -> list[tuple[str, bool]]:
    fracoes = []
    for palavra in re.findall(r"[a-z]+", texto):
        if f := _fracao_de_solo(palavra):
            fracoes.append(f)
            # adjetivo composto numa palavra só: "arenossiltosa", "siltoargiloso"…
            fracoes += [(_fracao_de_solo(m[0])[0], False)
                        for m in re.finditer(r"aren|silt|argil", palavra[4:])]
    return fracoes


def classificar_solo(descricao: str) -> str | None:
    """Tipo de Aoki-Velloso pela descrição táctil-visual do boletim.

    Usa o trecho antes da primeira vírgula (a cor e a consistência vêm depois), ou o texto todo
    se esse trecho não cita solo ("Solo saprolítico, constituído por silte argiloso…"): o
    primeiro substantivo (areia, silte, argila) é a fração principal e os adjetivos (siltosa,
    argilo-arenoso…) as secundárias, na ordem em que aparecem. "SILTE-ARGILO-ARENOSO" →
    Silte argiloarenoso. Rocha, aterro, cascalho e pedregulho como material principal → None.
    """
    texto = _sem_acento(descricao)
    trecho = texto.split(",")[0]
    if re.match(r"\s*(rocha|aterro|cascalho|pedregulho|entulho|turfa)", trecho):
        return None
    fracoes = _fracoes_do_texto(trecho) or _fracoes_do_texto(texto)
    if not fracoes:
        return None
    principal = next((nome for nome, subst in fracoes if subst), fracoes[0][0])
    secundarias = []
    for nome, _ in fracoes:
        if nome != principal and nome not in secundarias:
            secundarias.append(nome)
    return TIPOS_AOKI.get((principal, tuple(secundarias[:2])))


def classificar_rocha(descricao: str) -> str | None:
    """Rocha sã ou alterada pela descrição (só quando não é solo — "solo de alteração de rocha
    siltoso" é solo). Na dúvida, rocha alterada. Matacão, cascalho e aterro: None."""
    texto = _sem_acento(descricao)
    if classificar_solo(descricao) or not re.search(
            r"rocha|basalt|granit|gnaiss|arenit|siltit|argilit|folhelh|diabasi|calcari", texto):
        return None
    if re.match(r"\s*(matac|cascalh|aterro|pedregulh)", texto):
        return None
    sa = re.search(r"\bsa\b|\bsao\b|nao alterad|inalterad|(?<!muito a )pouco alterad", texto)
    return "Rocha sã" if sa and "muito alterad" not in texto else "Rocha alterada"


# estados da NBR 6484:2020 (tabela A.1), com o NSPT de cada um: areias e siltes arenosos
# (compacidade) e argilas e siltes argilosos (consistência). "Dura" vale desde 20, como na
# edição de 2001, para não acusar laudos antigos.
ESTADOS = [
    (r"muito\s+compact[ao]", "muito compacta", 41, math.inf),
    (r"(?:medianamente|mediamente|med\.)\s*compact[ao]", "medianamente compacta", 9, 18),
    (r"pouc[ao]\s+compact[ao]|pouc[ao](?=\s+a\s+\w+\s+compact)", "pouco compacta", 5, 8),
    (r"(?<!muito )(?<!pouco )(?<!pouca )(?<!mente )(?<!med\. )compact[ao]", "compacta", 19, 40),
    (r"fof[ao]", "fofa", 0, 4),
    (r"muito\s+mol[ea]", "muito mole", 0, 2),
    (r"(?<!muito )mol[ea]", "mole", 3, 5),
    # "média" só como consistência (não "areia fina a média", "areia média", "média a grossa")
    (r"(?<!fina a )(?<!areia )(?<!fina e )\bmedi[ao]\b(?!\s+a\s+grossa)", "média", 6, 10),
    (r"muito\s+rij[ao]", "muito rija", 20, 30),
    (r"(?<!muito )rij[ao]", "rija", 11, 19),
    (r"\bdur[ao]\b", "dura", 20, math.inf),
]


def estado_descrito(descricao: str) -> tuple[str, float, float] | None:
    """Consistência ou compacidade citada na descrição e a faixa de NSPT correspondente:
    "MUITO MOLE A MOLE" → ("muito mole a mole", 0, 5)."""
    texto = _sem_acento(descricao)
    achados = []
    for padrao, nome, lo, hi in ESTADOS:
        for m in re.finditer(r"\b(?:" + padrao + ")", texto):
            achados.append((m.start(), nome, lo, hi))
    if not achados:
        return None
    achados.sort()
    nomes = []
    for _, nome, _, _ in achados:
        if nome not in nomes:
            nomes.append(nome)
    return (" a ".join(nomes), min(a[2] for a in achados), max(a[3] for a in achados))


def _fora_da_faixa(n: float, lo: float, hi: float) -> bool:
    """NSPT claramente fora da faixa do estado descrito (tolerância para leituras na divisa
    entre estados e descrições que valem para a camada toda)."""
    tol = max(2.0, 0.25 * (hi if math.isfinite(hi) else lo))
    return n < lo - tol or n > hi + tol


# ---------------------------------------------------------------- geometria da página


def _num(texto: str) -> float:
    return float(texto.replace(",", "."))


def _cy(w: dict) -> float:
    return (w["top"] + w["bottom"]) / 2


def _cx(w: dict) -> float:
    return (w["x0"] + w["x1"]) / 2


def _g(v: float) -> str:
    return f"{v:g}".replace(".", ",")


def _fmt(z: float) -> str:
    return f"{z:.2f}".replace(".", ",")


def _palavras(pagina) -> list[dict]:
    """Palavras da página, com os dígitos colados na mesma altura reunidos num número.

    Frações empilhadas com letra pequena (numerador, NSPT e denominador a ~3 pt uns dos
    outros) caem numa só "linha" do pdfplumber, que então intercala os dígitos das duas linhas
    ("20" sobre "15" vira 2, 1, 0, 5): aqui "2" + "0" voltam a ser "20"."""
    palavras = pagina.extract_words(keep_blank_chars=False)
    palavras.sort(key=lambda w: (round(w["top"], 1), w["x0"]))
    juntas: list[dict] = []
    for w in palavras:
        ant = juntas[-1] if juntas else None
        if (ant and ant["text"].isdigit() and w["text"].isdigit()
                and abs(ant["top"] - w["top"]) < 0.3 and abs(ant["bottom"] - w["bottom"]) < 0.3
                and -0.5 < w["x0"] - ant["x1"] < 0.15 * (w["bottom"] - w["top"])):
            juntas[-1] = {**ant, "text": ant["text"] + w["text"], "x1": w["x1"]}
        else:
            juntas.append(w)
    return juntas


def _na_ao_lado(palavras: list[dict]) -> float | None:
    """N.A. escrito numa caixa à direita do rótulo "N.A:" (o texto extraído não os junta)."""
    for w in palavras:
        if re.fullmatch(r"N\.?A\.?:?", w["text"]):
            h = w["bottom"] - w["top"]
            ao_lado = [v for v in palavras if DECIMAL.match(v["text"])
                       and 0 <= v["x0"] - w["x1"] < 120 and abs(_cy(v) - _cy(w)) < 0.6 * h]
            if ao_lado:
                return _num(min(ao_lado, key=lambda v: v["x0"])["text"])
    return None


def _altura(ws: list[dict], padrao: float = 7.0) -> float:
    """Altura típica do texto (pt): as tolerâncias acompanham o tamanho da letra."""
    return statistics.median(w["bottom"] - w["top"] for w in ws) if ws else padrao


def _colunas(pagina, palavras: list[dict]) -> list[tuple[float, float]]:
    """Faixas [x0, x1] das colunas, pelas linhas verticais longas da tabela."""
    xs = sorted({round(e["x0"]) for e in pagina.edges
                 if e["orientation"] == "v" and e["bottom"] - e["top"] > pagina.height * 0.3})
    limites = []
    for x in xs:                          # linhas duplas (1 pt) contam como uma só
        if not limites or x - limites[-1] > 3:
            limites.append(x)
    if len(limites) >= 4:
        return list(zip(limites[:-1], limites[1:]))
    # sem linhas: agrupa pelo alinhamento à esquerda do texto
    tol = max(8.0, 1.2 * _altura(palavras))
    x0s = sorted(round(w["x0"]) for w in palavras)
    grupos, atual = [], [x0s[0]] if x0s else []
    for x in x0s[1:]:
        if x - atual[-1] > tol:
            grupos.append(atual)
            atual = [x]
        else:
            atual.append(x)
    if atual:
        grupos.append(atual)
    inicios = [g[0] - 2 for g in grupos if len(g) >= 3]
    return list(zip(inicios, inicios[1:] + [pagina.bbox[2]]))


def _coluna_de(w: dict, colunas: list[tuple[float, float]]) -> int | None:
    x = _cx(w)
    return next((i for i, (a, b) in enumerate(colunas) if a <= x < b), None)


def _cadeia(ws: list[dict]) -> list[tuple[float, float]]:
    """Maior sequência de rótulos de metro em metro (1 · 2 · 3…, 1,00 · 2,00…, 1,45 · 2,45…)
    crescendo para baixo, admitindo um rótulo faltando: [(z, y), …]. Números soltos de
    legendas e cabeçalhos ficam de fora."""
    por_fracao: dict[float, list[tuple[float, float]]] = defaultdict(list)
    for w in ws:
        if RÉGUA.match(w["text"]) or INTEIRO.match(w["text"]):
            z = _num(w["text"])
            por_fracao[round(z % 1, 2) % 1].append((z, _cy(w)))
    melhor: list[tuple[float, float]] = []
    for nums in por_fracao.values():
        nums.sort(key=lambda t: t[1])
        cadeia: list[list[tuple[float, float]]] = []
        for i, (z, y) in enumerate(nums):
            antes = [cadeia[j] for j in range(i) if nums[j][1] < y - 1
                     and any(abs(nums[j][0] - (z - d)) < 0.01 for d in (1, 2))]
            cadeia.append(max(antes, key=len, default=[]) + [(z, y)])
        seq = max(cadeia, key=len, default=[])
        if len(seq) > len(melhor):
            melhor = seq
    return melhor


def _reguas(por_coluna: dict[int, list[dict]]) -> list[tuple[int, list]]:
    """Colunas com régua de profundidade (ao menos 5 rótulos), da mais longa à mais curta."""
    achadas = [(c, seq) for c, ws in por_coluna.items() if len(seq := _cadeia(ws)) >= 5]
    return sorted(achadas, key=lambda t: -len(t[1]))


def _escala(por_coluna: dict[int, list[dict]]):
    """Coluna da régua de profundidade, o ajuste y = a + b·z (mínimos quadrados) e os metros
    da régua (de metro em metro, inclusive o rótulo que faltar)."""
    reguas = _reguas(por_coluna)
    if not reguas:
        return None
    col, seq = reguas[0]
    n = len(seq)
    mz = sum(z for z, _ in seq) / n
    my = sum(y for _, y in seq) / n
    b = sum((z - mz) * (y - my) for z, y in seq) / sum((z - mz) ** 2 for z, _ in seq)
    if b <= 0:
        return None
    z0, z1 = seq[0][0], seq[-1][0]
    return col, my - b * mz, b, [round(z0 + k, 2) for k in range(round(z1 - z0) + 1)]


def _cabecalho(ws: list[dict], y_limite: float) -> str:
    """Texto do cabeçalho de uma coluna (acima da régua), na ordem de leitura horizontal e na
    vertical (texto girado), separados por '|'."""
    cab = [w for w in ws if w["bottom"] < y_limite]
    return _sem_acento("|".join(
        "".join(w["text"] for w in sorted(cab, key=chave))
        for chave in (lambda w: (round(w["top"]), w["x0"]), lambda w: (round(w["x0"]), w["top"]))))


# valor numérico lido numa coluna: (x, y, golpes, penetração em cm ou None)
Valor = tuple[float, float, int, "int | None"]


def _valores(ws: list[dict], b: float) -> list[Valor]:
    """Valores numéricos de uma coluna: frações "2/15" (inclusive coladas, "11/1523/15"),
    frações empilhadas (2 sobre 15) e inteiros soltos.

    As frações empilhadas são montadas na coluna toda, antes da divisão por metro: o
    denominador pode cair na faixa do metro de baixo (30 sobre 14 no fim da linha). O valor
    fica na altura do numerador."""
    usados, valores = set(), []
    for w in sorted(ws, key=lambda w: (w["top"], w["x0"])):
        if id(w) in usados:
            continue
        if FRACOES.match(w["text"]):
            passo = (w["x1"] - w["x0"]) / max(1, len(w["text"]))
            for m in FRACAO.finditer(w["text"]):
                if 1 <= int(m[2]) <= 45:
                    valores.append((w["x0"] + m.start() * passo, _cy(w), int(m[1]), int(m[2])))
            continue
        if not INTEIRO.match(w["text"]):
            continue
        h = w["bottom"] - w["top"]
        limite = min(max(14.0, 2.2 * h), 0.7 * b)       # nunca alcança a linha de baixo
        abaixo = [v for v in ws if v is not w and id(v) not in usados
                  and INTEIRO.match(v["text"]) and 1 <= int(v["text"]) <= 45
                  and abs(_cx(v) - _cx(w)) < max(5.0, 0.8 * h)
                  and 0 < v["top"] - w["top"] < limite]
        if abaixo:
            den = min(abaixo, key=lambda v: v["top"])
            usados.update((id(w), id(den)))
            valores.append((w["x0"], _cy(w), int(w["text"]), int(den["text"])))
        else:
            valores.append((w["x0"], _cy(w), int(w["text"]), None))
    return valores


def _ordem(item: tuple) -> tuple:
    """Chave de ordenação de (x, golpes, penetração): penetração None não se compara."""
    return item[0], item[1], item[2] if item[2] is not None else -1


def _n30(golpes: int, pen: int | None) -> float:
    """NSPT equivalente a 30 cm de penetração."""
    return float(golpes) if pen in (None, 30) else round(golpes * 30 / pen)


def _txt(golpes: int, pen: int | None) -> str:
    return str(golpes) if pen is None else f"{golpes}/{pen}"


def _interrompido(itens: list[tuple]) -> float | None:
    """Ensaio interrompido (impenetrável): parcela com penetração menor que 15 cm (ex.: 30/14,
    38/06). Devolve o NSPT extrapolado a 30 cm da parcela interrompida (o maior)."""
    return max((_n30(g, p) for _, g, p in itens if p is not None and p < 15), default=None)


# ---------------------------------------------------------------- leitura de uma página


@dataclass
class _Pagina:
    numero: int
    furo: str | None
    leituras: list[Leitura]
    camadas: list[CamadaLida]
    nivel_agua: float | None
    avisos: list[str]
    na_seco: bool = False

    @property
    def z_min(self) -> float:
        return min((l.z for l in self.leituras), default=0.0)

    @property
    def z_max(self) -> float:
        return max((l.z for l in self.leituras), default=0.0)


def _nome_furo(texto: str) -> str | None:
    """Nome do furo, de preferência o que vem depois de "PERCUSSÃO:", "FURO:" ou "SONDAGEM:".
    SPT-1 → SP-01; SP-1A → SP-01A; SP-A; FURO 03 → F-03."""
    for padrao, flags in ((ROTULO_FURO + FURO_NUM, re.I), (ROTULO_FURO + FURO_LETRA, re.I),
                          (r"\b" + FURO_NUM, 0), (r"\b" + FURO_LETRA, 0)):
        if m := re.search(padrao, texto, flags):
            prefixo = m[1].upper().replace("SPT", "SP").replace("SMT", "SM").replace("SRT", "SR")
            if m.lastindex == 3:
                return f"{prefixo}-{int(m[2]):02d}{m[3].upper()}"
            return f"{prefixo}-{m[2].upper()}"
    if m := re.search(r"\bFURO\s*(?:N[º°o]\.?)?\s*[:\-–]?\s*(\d{1,3})\b", texto, re.I):
        return f"F-{int(m[1]):02d}"
    return None


NUM_NA = r"(\d{1,3}[,.]\d{1,2})"
NA = r"(?-i:\bN\.?\s?A\b\.?)"         # "N.A.", "NA", "N. A." — maiúsculas ("na" é preposição)


def _nivel_agua(texto: str) -> tuple[float | None, bool]:
    """(N.A. em m, furo declarado seco). Prefere o N.A. final (24 h); com várias leituras
    ("1) N.A.: seco … 2) N.A.: 6,70 m"), a última."""
    for padrao in (NA + r"\s*(?:final|\(?24\s*h\)?)[^\d\n]{0,12}" + NUM_NA + r"\s*m",
                   r"final\s*\(24\s*h\)\s*:?\s*" + NUM_NA + r"\s*m"):
        if m := re.search(padrao, texto, re.I):
            return _num(m[1]), False
    # lista de leituras: "N.A. LEITURAS: (1) 8,45m em …" ou "1) N.A.: seco … 2) N.A.: 6,70m"
    trecho = texto[m.end():m.end() + 200] if (m := re.search(NA + r"\s*LEITURAS?\s*:?", texto,
                                                               re.I)) else ""
    leituras = re.findall(r"\(?\d\)\s*(?:" + NA + r"\s*:?\s*)?(seco|" + NUM_NA + r"\s*m)",
                          trecho, re.I)
    leituras += re.findall(r"\d\)\s*" + NA + r"\s*:?\s*(seco|" + NUM_NA + r"\s*m)", texto, re.I)
    if valores := [v for _, v in leituras if v]:
        return _num(valores[-1]), False
    for padrao in (NA + r"\s*(?:inic\w*\.?)?\s*[:=]?\s*" + NUM_NA + r"\s*m\b",
                   r"n[ií]vel d.[aá]gua[^\d\n]{0,25}" + NUM_NA + r"\s*m\b",
                   NA + r"\s*[:=]\s*" + NUM_NA + r"(?![\d/])"):
        if m := re.search(padrao, texto, re.I):
            return _num(m[1]), False
    seco = re.search(NA + r"[^\n]{0,30}(?:n[aã]o\s+(?:foi\s+)?(?:encontrad|atingid|observad|"
                     r"detectad)|seco|ausente)|furo\s+seco|inicial\s*:?\s*seco", texto, re.I)
    return None, bool(seco or leituras)


def _ler_pagina(pagina, numero: int, n_max: float = N_MAX) -> list[_Pagina]:
    """Perfis de uma página: um, ou um por régua quando há furos lado a lado."""
    palavras = _palavras(pagina)
    if not palavras:
        return []
    colunas = _colunas(pagina, palavras)
    por_coluna: dict[int, list[dict]] = defaultdict(list)
    for w in palavras:
        if (c := _coluna_de(w, colunas)) is not None:
            por_coluna[c].append(w)
    reguas = _reguas(por_coluna)
    if len(reguas) >= 2:
        maior = len(reguas[0][1])
        xs = sorted(colunas[c][0] for c, seq in reguas if len(seq) >= 0.6 * maior)
        if len(xs) >= 2 and min(b - a for a, b in zip(xs, xs[1:])) > 0.25 * pagina.width:
            x0, top, x1, bottom = pagina.bbox
            limites = [x0] + [x - 2 for x in xs[1:]] + [x1]
            partes = [_ler_regiao(pagina.within_bbox((a, top, b, bottom)), numero, n_max)
                      for a, b in zip(limites, limites[1:])]
            if all(p and len(p.leituras) >= 3 and p.camadas for p in partes):
                return partes
    lida = _ler_regiao(pagina, numero, n_max)
    return [lida] if lida else []


def _camadas_pelo_perfil(pagina, descricoes: list, b: float, y_cab: float, y_fim: float,
                         x_desc: float, x_fim: float, numero: int) -> list[CamadaLida]:
    """Camadas pelo perfil geológico desenhado como imagem (sem cotas nem linhas no boletim).
    Entre duas descrições vizinhas, a divisa é a maior mudança de cor (ou a linha escura que
    atravessa a imagem); o alto da imagem é a boca do furo e o pé, o fim do perfil."""
    x0p, top_p, x1p, bottom_p = pagina.bbox
    imagens = [i for i in pagina.images
               if i["x1"] <= x_desc + 2 and i["bottom"] - i["top"] >= 2 * b
               and i["top"] > y_cab - b and i["bottom"] < y_fim + b
               and i["x1"] - i["x0"] < 0.2 * (x1p - x0p)]
    if not imagens:
        return []
    img = max(imagens, key=lambda i: i["bottom"] - i["top"])
    top, bottom = max(img["top"], top_p), min(img["bottom"], bottom_p)
    centros = sorted(((y0 + y1) / 2, y0, y1, t) for y0, y1, t in descricoes
                     if top <= (y0 + y1) / 2 <= bottom)
    if not centros:
        return []
    ESC = 2                                          # px por pt
    margem = 0.15 * (img["x1"] - img["x0"])
    try:
        figura = pagina.crop((img["x0"] + margem, top, img["x1"] - margem, bottom)) \
            .to_image(resolution=72 * ESC).original.convert("RGB")
    except Exception:                                # imagem ilegível: sem camadas
        return []
    largura, altura = figura.size
    px = figura.load()
    # histograma de cores (4 níveis por canal) acumulado linha a linha: cor de fundo, hachuras
    # e manchas de cada trecho do perfil
    acum, lums = [[0] * 64], []
    for r in range(altura):
        contagem = acum[-1][:]
        for c in range(largura):
            cor = px[c, r]
            contagem[(cor[0] >> 6) * 16 + (cor[1] >> 6) * 4 + (cor[2] >> 6)] += 1
        acum.append(contagem)
        lums.append([0.3 * cor[0] + 0.59 * cor[1] + 0.11 * cor[2]
                     for cor in (px[c, r] for c in range(largura))])
    # linha divisória desenhada: traço escuro contínuo de lado a lado (as hachuras do padrão
    # são traços curtos, de até ~40 % da largura)
    medianas = [statistics.median(l) for l in lums]
    k_fundo = max(3, round(0.3 * b * ESC))
    divisoria = []
    for r in range(altura):
        fundo = statistics.median(medianas[max(0, r - k_fundo):r + k_fundo + 1])
        maior = seguidos = 0
        for v in lums[r]:
            seguidos = seguidos + 1 if v < 0.8 * fundo else 0
            maior = max(maior, seguidos)
        divisoria.append(maior >= 0.9 * largura)

    def diferenca(a: int, r: int, z: int) -> float:
        """Distância (0 a 2) entre as cores do trecho [a, r) e as do trecho [r, z)."""
        na, nz = (r - a) * largura, (z - r) * largura
        return sum(abs((acum[r][i] - acum[a][i]) / na - (acum[z][i] - acum[r][i]) / nz)
                   for i in range(64))

    # entre duas descrições vizinhas, a divisa separa o trecho acima (desde a divisa anterior)
    # do trecho abaixo (até o meio do caminho para a descrição seguinte) com a maior diferença
    # de cores — trechos inteiros, e não janelas curtas, para que manchas esparsas contem —,
    # ou está na linha divisória desenhada (camadas da mesma cor, só com hachura diferente)
    px_de = lambda y: min(altura, max(0, round((y - top) * ESC)))
    k = max(2, round(0.12 * b * ESC))                # a divisa não encosta na descrição
    ys = [c for c, *_ in centros]
    z_de = lambda y: (y - top) / b
    divisas, a = [], 0
    for i in range(len(ys) - 1):
        r0, r1 = px_de(ys[i]) + k, px_de(ys[i + 1]) - k
        fim = px_de((ys[i + 1] + ys[i + 2]) / 2) if i + 2 < len(ys) else altura
        if r1 > r0:
            r = max(range(r0, r1), key=lambda r: diferenca(a, r, fim) + divisoria[r])
        else:
            r = px_de((ys[i] + ys[i + 1]) / 2)
        divisas.append(top + r / ESC)
        a = r
    cotas = [0.0] + [round(z_de(y) * 20) / 20 for y in divisas] + [round(z_de(bottom) * 20) / 20]
    camadas = []
    for (_, y0, y1, texto), topo, base in zip(centros, cotas, cotas[1:]):
        if base > topo:
            camadas.append(CamadaLida(topo, base, texto, None, numero,
                                      (img["x0"], top + topo * b, x_fim, top + base * b),
                                      NOTA_PERFIL))
    return camadas


def _ler_regiao(pagina, numero: int, n_max: float = N_MAX) -> _Pagina | None:
    palavras = _palavras(pagina)
    if not palavras:
        return None
    colunas = _colunas(pagina, palavras)
    por_coluna: dict[int, list[dict]] = defaultdict(list)
    for w in palavras:
        if (c := _coluna_de(w, colunas)) is not None:
            por_coluna[c].append(w)
    escala = _escala(por_coluna)
    if escala is None:
        return None
    col_z, a, b, cotas_escala = escala
    y_de = lambda z: a + b * z
    z_de = lambda y: (y - a) / b
    # fim do cabeçalho: um metro acima do primeiro rótulo (a 1ª camada pode ficar acima dele)
    y_cab = y_de(min(cotas_escala)) - 0.95 * b
    y_fim = y_de(max(cotas_escala) + 1)            # fim da tabela (legendas ficam abaixo)
    no_corpo = lambda w: y_cab < w["top"] < y_fim
    avisos: list[str] = []
    x_pag0, y_pag0, x_pag1, y_pag1 = pagina.bbox

    texto = pagina.extract_text() or ""
    furo = _nome_furo(texto)

    # ---- coluna de descrição: a que mais cita solos
    col_desc, melhor = None, 0
    for c, ws in por_coluna.items():
        corpo = " ".join(_sem_acento(w["text"]) for w in ws if no_corpo(w))
        pontos = sum(corpo.count(p) for p in PALAVRAS_SOLO)
        if pontos > melhor:
            col_desc, melhor = c, pontos

    # ---- blocos de descrição (linhas próximas formam um bloco)
    blocos: list[tuple[float, float]] = []                 # (y do topo, y da base)
    if col_desc is not None:
        ws_desc = sorted((w for w in por_coluna[col_desc] if no_corpo(w)), key=lambda w: w["top"])
        junta = max(4.0, 0.7 * _altura(ws_desc))
        for w in ws_desc:
            if blocos and w["top"] - blocos[-1][1] < junta:
                blocos[-1] = (blocos[-1][0], max(blocos[-1][1], w["bottom"]))
            else:
                blocos.append((w["top"], w["bottom"]))
    x0d, x1d = colunas[col_desc] if col_desc is not None else (0, 0)
    x0d, x1d = max(x0d, x_pag0), min(x1d, x_pag1)

    def texto_bloco(y0: float, y1: float) -> str:
        recorte = pagina.crop((x0d, max(y_pag0, y0 - 0.5), x1d, min(y_pag1, y1 + 0.5)))
        return re.sub(r"\s+", " ", recorte.extract_text() or "").strip()

    def descricao(t: str) -> str:
        """Texto da camada sem as observações de fim de furo ("…, IMPENETRÁVEL AO
        AMOSTRADOR"): vazio se o bloco é só observação."""
        if m := NAO_CAMADA.search(t):
            t = t[:m.start()].rstrip(" ,.;:-–")
        return t if any(p in _sem_acento(t) for p in PALAVRAS_SOLO) else ""

    descricoes = [(y0, y1, t) for y0, y1 in blocos if (t := descricao(texto_bloco(y0, y1)))]

    # ---- coluna das cotas das camadas: decimais crescentes, à esquerda da descrição
    col_cam, melhor = None, 0
    for c, ws in por_coluna.items():
        if c in (col_desc, col_z) or (col_desc is not None and colunas[c][0] >= x0d):
            continue
        vals = sorted((_cy(w), _num(w["text"])) for w in ws
                      if no_corpo(w) and DECIMAL.match(w["text"]))
        crescente = all(v2 > v1 for (_, v1), (_, v2) in zip(vals, vals[1:]))
        perto = sum(abs(z_de(y) - v) < 1.2 for y, v in vals)
        if (crescente and len(vals) >= 2 and perto >= 0.7 * len(vals)
                and len(vals) <= 1.5 * len(descricoes) + 2 and len(vals) > melhor):
            col_cam, melhor = c, len(vals)

    # ---- NSPT: células (coluna × metro da régua)
    if all(abs(z - round(z)) < 0.01 for z in cotas_escala):
        faixa = lambda z: (y_de(z) - 0.25 * b, y_de(z) + 0.85 * b)
    else:                                          # régua 1,45 · 2,45…: linha centrada no rótulo
        faixa = lambda z: (y_de(z) - 0.5 * b, y_de(z) + 0.5 * b)
    celulas: dict[int, dict[float, list]] = defaultdict(dict)
    for c, ws in por_coluna.items():
        if c in (col_z, col_cam, col_desc):
            continue
        valores = _valores([w for w in ws if no_corpo(w)], b)
        for z in cotas_escala:
            y0, y1 = faixa(z)
            if itens := sorted(((x, g, p) for x, y, g, p in valores if y0 <= y < y1), key=_ordem):
                celulas[c][z] = itens

    def fracoes(z: float, exceto: int | None) -> list:
        """As frações da linha, da esquerda para a direita."""
        return sorted((i for c, cel in celulas.items() if c != exceto
                       for i in cel.get(z, []) if i[2] is not None), key=_ordem)

    def parcelas(z: float, exceto: int | None) -> list:
        """As três parcelas de 15 cm da linha: as primeiras frações da esquerda para a direita."""
        fr = fracoes(z, exceto)
        return fr[:3] if len(fr) >= 3 else []

    def n_parcelas(p: list) -> tuple[int, int]:
        return p[1][1] + p[2][1], (p[1][2] or 15) + (p[2][2] or 15)

    # candidatas a coluna do NSPT: um valor por célula
    candidatas = {c: {z: cel[0] for z, cel in cels.items() if len(cel) == 1}
                  for c, cels in celulas.items()}
    candidatas = {c: v for c, v in candidatas.items() if v}
    # frações em ao menos 3 metros (um "3/8"" solto no rodapé não conta)
    tem_fracoes = sum(any(i[2] is not None for cels in celulas.values() for i in cels.get(z, []))
                      for z in cotas_escala) >= 3

    col_n, modo = None, ""
    if tem_fracoes:
        melhor = 0
        for c, vals in candidatas.items():
            acertos = 0
            for z, (_, g, p) in vals.items():
                if par := parcelas(z, c):
                    gp, pp = n_parcelas(par)
                    acertos += _n30(g, p) == _n30(gp, pp)
            if acertos >= max(2, 0.5 * len(vals)) and acertos > melhor:
                col_n, melhor = c, acertos
        modo = "fracoes"
    if not tem_fracoes or (col_n is None and not any(parcelas(z, None) for z in cotas_escala)):
        maior = max((len(v) for v in candidatas.values()), default=0)
        cand = sorted((c for c, v in candidatas.items() if len(v) >= 0.6 * maior),
                      key=lambda c: colunas[c][0])
        y_titulos = y_de(min(cotas_escala)) - 0.2 * b     # títulos logo acima do 1º rótulo
        cab = {c: _cabecalho(por_coluna[c], y_titulos).replace(" ", "") for c in cand}
        de15 = [c for c in cand if "15cm" in cab[c]]
        modo = ""
        if len(de15) >= 3:
            modo, col_n = "tres_colunas", de15[:3]
        elif fin := [c for c in cand if re.search(r"fin|nspt", cab[c]) and "15cm" not in cab[c]]:
            col_n = fin[0]
        elif len(cand) >= 2:
            col_n = cand[1]                  # "30 cm iniciais" e "30 cm finais"
        elif cand:
            col_n = cand[0]

    def caixa_linha(z: float) -> Caixa:
        """Faixa da linha do metro z, da régua até a última coluna com valores."""
        cols = [col_z] + [c for c, cel in celulas.items() if z in cel]
        y0, y1 = faixa(z)
        return (min(colunas[c][0] for c in cols), y0, max(colunas[c][1] for c in cols), y1)

    def itens_da_linha(z: float) -> list:
        return sorted((i for c, cel in celulas.items() for i in cel.get(z, [])), key=_ordem)

    leituras = []
    extrapolados, limitados = [], []
    for z in cotas_escala:
        n, lido, nota, interrompido = None, "", "", None
        if modo == "tres_colunas":
            g = [candidatas[c].get(z) for c in col_n]
            if all(g):
                gp, pp = g[1][1] + g[2][1], (g[1][2] or 15) + (g[2][2] or 15)
                n, lido = _n30(gp, pp), " ".join(_txt(i[1], i[2]) for i in g)
                if pp != 30:
                    extrapolados.append(f"{_fmt(z)} m ({gp}/{pp} → {n:g})")
                    nota = f"somado das parcelas e convertido de {gp}/{pp} para 30 cm"
            elif any(g):
                lido = " ".join("-" if i is None else _txt(i[1], i[2]) for i in g)
                # parcelas que faltam: o ensaio parou (ex.: 30/15 na 1ª parcela e nada mais)
                feitas = [i for i in g if i is not None]
                interrompido = _n30(sum(i[1] for i in feitas), sum(i[2] or 15 for i in feitas))
        else:
            par = parcelas(z, col_n if isinstance(col_n, int) else None) if tem_fracoes else []
            lido = " ".join(_txt(g, p) for _, g, p in par)
            if isinstance(col_n, int) and z in candidatas.get(col_n, {}):
                _, g, p = candidatas[col_n][z]
                n = _n30(g, p)
                if p not in (None, 30):
                    extrapolados.append(f"{_fmt(z)} m ({g}/{p} → {n:g})")
                    nota = f"convertido de {g}/{p} para 30 cm"
                if par:
                    gp, pp = n_parcelas(par)
                    # os dois acima do máximo (impenetrável): a diferença não importa
                    if _n30(gp, pp) != n and min(n, _n30(gp, pp)) <= n_max:
                        avisos.append(f"{_fmt(z)} m: NSPT lido {_txt(g, p)}, mas 2ª + 3ª "
                                      f"parcelas ({lido}) = {_txt(gp, pp)}; adotado {n:g}.")
                        nota = f"diverge das parcelas ({_txt(gp, pp)})"
                lido = lido or _txt(g, p)
            elif par:
                gp, pp = n_parcelas(par)
                n = _n30(gp, pp)
                nota = "somado das parcelas"
                if pp != 30:
                    extrapolados.append(f"{_fmt(z)} m ({gp}/{pp} → {n:g})")
                    nota = f"somado das parcelas e convertido de {gp}/{pp} para 30 cm"
        if n is None:
            # impenetrável: parcela com menos de 15 cm (ex.: 30/14, 38/06), ou parcelas que
            # faltam, e N extrapolado acima do máximo → NSPT máximo (tratado abaixo, como o N
            # lido acima do máximo)
            linha = itens_da_linha(z)
            extrapolado = max(filter(None, [interrompido, _interrompido(linha)]), default=None)
            if extrapolado and extrapolado > n_max:
                n = extrapolado
                lido = lido or " ".join(_txt(g, p) for _, g, p in linha)
            elif lido:
                avisos.append(f"{_fmt(z)} m: golpes {lido} sem os 30 cm finais completos "
                              "(impenetrável?) — informe o NSPT manualmente.")
                leituras.append(Leitura(z, None, lido, numero, caixa_linha(z),
                                        "sem os 30 cm finais"))
                continue
            else:
                continue
        if n > n_max:
            # impenetrável ou N muito alto: adota-se o NSPT máximo, sem extrapolar
            golpes = f"golpes {lido}" if lido else f"N = {_g(n)}"
            limitados.append(f"{_fmt(z)} m ({golpes})")
            nota = f"limitado a {_g(n_max)} ({golpes}"
            nota += f"; N calculado = {_g(n)})" if lido else ")"
            n = float(n_max)
        leituras.append(Leitura(z, n, lido, numero, caixa_linha(z), nota))
    # valor colado como imagem na linha de um metro sem leitura (ex.: "38/06" em figura): não
    # há texto para ler, mas o metro não pode sumir da prévia
    lidos = {l.z for l in leituras}
    x_ini = colunas[col_z][1]
    x_fim = x0d if col_desc is not None and x0d > x_ini else x_pag1
    for img in pagina.images:
        if not (x_ini <= img["x0"] and img["x1"] <= x_fim and img["bottom"] - img["top"] < b):
            continue
        y = (img["top"] + img["bottom"]) / 2
        z = next((z for z in cotas_escala if faixa(z)[0] <= y < faixa(z)[1]), None)
        if z is not None and z not in lidos and z >= min(l.z for l in leituras or [Leitura(0, 0)]):
            lidos.add(z)
            avisos.append(f"{_fmt(z)} m: o valor está no PDF como imagem, não como texto — "
                          "informe o NSPT manualmente.")
            leituras.append(Leitura(z, None, "", numero,
                                    (img["x0"], img["top"], img["x1"], img["bottom"]),
                                    "valor em imagem, não legível"))
    leituras.sort(key=lambda l: l.z)
    extrapolados = [e for e in extrapolados
                    if not any(e.startswith(l.split(" (")[0]) for l in limitados)]
    if extrapolados:
        avisos.append("Penetração diferente de 30 cm, NSPT convertido proporcionalmente para "
                      "30 cm: " + "; ".join(extrapolados) + ".")
    if limitados:
        avisos.append(f"NSPT acima de {_g(n_max)} (inclusive impenetrável, com penetração "
                      f"menor que 30 cm) adotado igual a {_g(n_max)}, o NSPT máximo "
                      "adotado, sem extrapolar: "
                      + "; ".join(limitados) + ".")

    # ---- camadas
    camadas: list[CamadaLida] = []
    if col_cam is not None:
        cotas = sorted({round(_num(w["text"]), 2) for w in por_coluna[col_cam]
                        if no_corpo(w) and DECIMAL.match(w["text"])})
        centros = [(z_de((y0 + y1) / 2), y0, y1, t) for y0, y1, t in descricoes]
        x_cam = colunas[col_cam][0]
        topo = 0.0
        for base in cotas:
            if base <= topo:
                continue
            # a descrição mais próxima do meio da camada
            meio = (topo + base) / 2
            dentro = sorted((d for d in centros if topo - 0.3 <= d[0] < base + 0.3),
                            key=lambda d: abs(d[0] - meio))
            if dentro:
                _, y0, y1, texto_d = dentro[0]
                camadas.append(CamadaLida(topo, base, texto_d, None, numero,
                                          (x_cam, y0 - 2, x1d, y1 + 2)))
            else:
                camadas.append(CamadaLida(topo, base, "", None, numero,
                                          (x_cam, y_de(topo), x1d, y_de(base)),
                                          "sem descrição legível"))
            topo = base
    elif descricoes:
        # sem cotas escritas: linhas horizontais que cruzam a coluna de descrição
        # (a linha pode vir em vários segmentos: soma o trecho de cada um dentro da coluna)
        cobertura: dict[float, float] = defaultdict(float)
        for e in pagina.edges:
            if e["orientation"] == "h" and y_cab - b < e["top"] < y_fim:
                cobertura[round(e["top"])] += max(0.0, min(e["x1"], x1d) - max(e["x0"], x0d))
        ys = sorted(y for y, comp in cobertura.items() if comp >= 0.8 * (x1d - x0d))
        linhas: list[float] = []
        for y in ys:
            if not linhas or y - linhas[-1] > 2:
                linhas.append(y)
        # a linha do alto da tabela marca z = 0 (corrige o deslocamento dos rótulos da régua)
        topo_tab = next((y for y in linhas if abs(z_de(y)) < 0.4), None)
        z_linha = lambda y: z_de(y) - (z_de(topo_tab) if topo_tab is not None else 0)
        for y0, y1 in zip(linhas, linhas[1:]):
            textos = [t for d0, d1, t in descricoes if y0 - 1 <= (d0 + d1) / 2 <= y1 + 1]
            if textos:
                topo, base = (round(max(0.0, z_linha(y)) * 20) / 20 for y in (y0, y1))
                if base > topo:
                    camadas.append(CamadaLida(topo, base, " ".join(textos), None, numero,
                                              (x0d, y0, x1d, y1),
                                              "cotas estimadas pelas linhas do desenho"))
        if camadas:
            camadas[0].topo = 0.0
            avisos.append("O boletim não traz as cotas das camadas: as profundidades foram "
                          "estimadas pelas linhas do desenho (precisão de ~0,1 m) — confira.")
        elif camadas := _camadas_pelo_perfil(
                pagina, descricoes, b, y_cab, y_fim,
                min(w["x0"] for w in por_coluna[col_desc] if no_corpo(w)), x1d, numero):
            avisos.append("O boletim não traz as cotas das camadas: as profundidades foram "
                          "estimadas pelas cores do perfil geológico (precisão de ~0,1 m) — "
                          "confira.")
    for c in camadas:
        c.tipo = (classificar_solo(c.descricao) or classificar_rocha(c.descricao)
                  if c.descricao else None)

    if not leituras and not camadas:
        return None
    na, seco = _nivel_agua(texto)
    if na is None and not seco:
        na = _na_ao_lado(palavras)
    if na is None and not seco:
        # coluna "N.A. (m)" / "Nível d'água" com a profundidade marcada no corpo ("1.19m")
        y_tit = y_de(min(cotas_escala)) - 0.2 * b
        for c, ws in por_coluna.items():
            cab = _cabecalho(ws, y_tit).replace("|", " ")
            if c in (col_z, col_cam) or not re.search(          # texto girado sai invertido
                    r"n\.a\.|\bn\.a\b|nivel\s*d.?\s*agua", cab + " " + cab[::-1]):
                continue
            valores = sorted((w["top"], m[1]) for w in ws if no_corpo(w)
                             and (m := re.fullmatch(r"(\d{1,3}[,.]\d{1,2})\s*m?", w["text"])))
            if valores:
                na = _num(valores[0][1])
                break
    return _Pagina(numero, furo, leituras, camadas, na, avisos, seco)


# ---------------------------------------------------------------- montagem por furo


def _conferir_estados(s: Sondagem) -> None:
    """NSPT × consistência/compacidade da descrição (NBR 6484): uma leitura muito fora da
    faixa do estado descrito indica valor lido errado (ou descrição de outra camada)."""
    for c in s.camadas:
        if c.tipo is None or c.tipo.startswith("Rocha") or not (
                estado := estado_descrito(c.descricao)):
            continue
        nome, lo, hi = estado
        faixa = f"{lo:g} a {hi:g}" if math.isfinite(hi) else f"acima de {lo - 1:g}"
        for l in s.leituras:
            # ensaio inteiro dentro da camada (o amostrador desce 45 cm a partir de z)
            if (l.n is None or l.z < c.topo - 0.05 or l.z + 0.45 > c.base + 0.05
                    or "limitado" in l.nota or not _fora_da_faixa(l.n, lo, hi)):
                continue
            texto = f"{_fmt(l.z)} m (N = {l.n:g}, «{nome}»: {faixa})"
            s.inconsistencias.append(texto)
            l.nota = "; ".join(filter(None, [l.nota, f"incompatível com «{nome}» "
                                                     f"(NBR 6484: {faixa})"]))
    if s.inconsistencias:
        s.avisos.append("NSPT incompatível com a consistência/compacidade descrita no boletim "
                        "(NBR 6484) — confira a leitura: " + "; ".join(s.inconsistencias) + ".")


def _montar(nome: str, paginas: list[_Pagina]) -> Sondagem:
    s = Sondagem(nome, list(dict.fromkeys(p.numero for p in paginas)))
    vistos = {}
    for p in paginas:
        s.avisos += p.avisos
        for l in p.leituras:
            vistos.setdefault(round(l.z, 2), l)
        if s.nivel_agua is None and p.nivel_agua is not None:
            s.nivel_agua = p.nivel_agua
        s.na_seco |= p.na_seco
    s.leituras = sorted(vistos.values(), key=lambda l: l.z)
    if s.nivel_agua is not None:
        s.na_seco = False

    # camadas de todas as páginas, na ordem; a que continua na página seguinte é emendada
    for c in (c for p in paginas for c in p.camadas):
        if s.camadas and c.base <= s.camadas[-1].base + 1e-6:
            if not s.camadas[-1].descricao:
                ult = s.camadas[-1]
                ult.descricao, ult.tipo, ult.pagina, ult.caixa, ult.nota = (
                    c.descricao, c.tipo, c.pagina, c.caixa, c.nota)
            continue
        if s.camadas:
            c.topo = s.camadas[-1].base
        if s.camadas and c.descricao and c.descricao == s.camadas[-1].descricao:
            s.camadas[-1].base = c.base
        else:
            s.camadas.append(c)

    if not s.camadas:
        s.avisos.append("Não foram encontradas as camadas: informe-as manualmente.")
    for c in s.camadas:
        if not c.descricao:
            s.avisos.append(f"Camada {_fmt(c.topo)}–{_fmt(c.base)} m sem descrição legível.")
        elif c.tipo is None:
            s.avisos.append(f"Camada {_fmt(c.topo)}–{_fmt(c.base)} m ({c.descricao}): sem "
                            "tipo de Aoki-Velloso correspondente — escolha o tipo na prévia.")
        elif c.tipo.startswith("Rocha"):
            s.avisos.append(f"Camada {_fmt(c.topo)}–{_fmt(c.base)} m classificada como "
                            f"{c.tipo.lower()} ({c.descricao[:60]}): confira; as propriedades da "
                            "rocha não são estimadas pelo SPT — informe-as pelo laudo.")

    if not s.leituras:
        s.avisos.append("Nenhuma leitura de NSPT encontrada.")
    else:
        zs = [math.floor(l.z + 0.05) for l in s.leituras if l.n is not None]
        faltam = [int(z) for z, n in s.spt_por_metro() if n is None]
        if faltam:
            s.avisos.append("Sem NSPT em " + ", ".join(f"{z} m" for z in faltam) +
                            " — complete na prévia.")
        if s.camadas and zs and s.camadas[-1].base > max(zs) + 1:
            s.avisos.append(f"As camadas vão até {_fmt(s.camadas[-1].base)} m, mas o último "
                            f"NSPT é a {max(zs)} m (trecho sem SPT, ex.: sondagem rotativa).")
    if s.nivel_agua is None and not s.na_seco:
        s.avisos.append("Nível d'água não identificado no laudo — informe-o, se houver.")
    _conferir_estados(s)
    return s


def contar_paginas(dados: bytes) -> int:
    """Número de páginas do PDF (0 se não abre)."""
    try:
        with __import__('pdfplumber').open(io.BytesIO(dados)) as pdf:
            return len(pdf.pages)
    except Exception:
        return 0


def ler_laudo(dados: bytes, n_max: float = N_MAX,
              paginas: list[int] | None = None) -> list[Sondagem]:
    """Lê todas as sondagens (furos) de um laudo em PDF. NSPT acima de n_max (impenetrável:
    ex. 40/7) é adotado igual a n_max, sem extrapolar.

    paginas: só essas páginas (1, 2, …); nelas, um perfil curto (menos de 3 NSPT, ou sem
    camadas) também é lido, pois foi o usuário quem as escolheu.

    Um PDF com vários laudos pode repetir nomes (SP-01 de dois relatórios): a página é a
    continuação do furo de mesmo nome só se a régua continua (começa abaixo do fim dele); se
    recomeça, é outro furo. Nomes repetidos ganham a página: "SP-01 (pág. 7)"."""
    try:
        pdf = __import__('pdfplumber').open(io.BytesIO(dados))
    except Exception as erro:              # PDF corrompido, protegido etc.
        raise ErroLeitura(f"Não foi possível abrir o PDF: {erro}") from erro
    with pdf:
        escolhidas = set(paginas or [])
        tem_texto = False
        grupos: list[tuple[str, list[_Pagina]]] = []
        for i, pagina in enumerate(pdf.pages, start=1):
            if escolhidas and i not in escolhidas:
                continue
            tem_texto |= bool(pagina.chars)
            # texto desenhado duas vezes (negrito simulado): "1.18m" viraria "11..1188mm"
            for lida in _ler_pagina(pagina.dedupe_chars(), i, n_max):
                # perfil de sondagem: NSPT de vários metros e ao menos uma camada descrita
                if escolhidas:
                    if not lida.leituras and not lida.camadas:
                        continue
                elif len(lida.leituras) < 3 or not lida.camadas:
                    continue
                mesmo = [g for g in grupos if lida.furo is None or g[0] == lida.furo]
                if (lida.furo is None and grupos) or mesmo:
                    alvo = (mesmo or grupos)[-1]
                    if not lida.leituras or not alvo[1][-1].leituras \
                            or lida.z_min > alvo[1][-1].z_max:
                        alvo[1].append(lida)
                        continue
                grupos.append((lida.furo or f"SP-{len(grupos) + 1:02d}", [lida]))
    if not grupos:
        if not tem_texto:
            raise ErroLeitura("O PDF não tem texto (é uma imagem digitalizada). Informe a "
                              "sondagem manualmente.")
        if escolhidas:
            raise ErroLeitura("Não foi encontrado perfil de sondagem SPT nas páginas "
                              "escolhidas.")
        raise ErroLeitura("Não foi encontrado nenhum perfil de sondagem SPT no PDF.")
    contagem = defaultdict(int)
    for nome, _ in grupos:
        contagem[nome] += 1
    return [_montar(nome if contagem[nome] == 1 else f"{nome} (pág. {ps[0].numero})", ps)
            for nome, ps in grupos]


# ---------------------------------------------------------------- tipos de camada

SOLOS = list(TIPOS_AOKI.values())       # os 15 tipos de Aoki-Velloso
TIPOS_CAMADA = SOLOS + ROCHAS            # tipos aceitos na camada do furo (ou None)
MAX_LEITURAS, MAX_CAMADAS = 200, 50


# ---------------------------------------------------------------- furo no projeto (JSON)


def para_dict(s: Sondagem, fonte: str = "") -> dict:
    """Furo como dicionário JSON do projeto: {'name', 'nspt': [[z, N|None], ...] (N a z metros =
    intervalo [z, z+1)), 'layers': [{'top', 'bottom', 'description', 'type'}], 'water_depth',
    'dry', 'source'}. Sem fonte, registra a leitura automática e as páginas do PDF."""
    if not fonte:
        pags = ", ".join(map(str, s.paginas))
        fonte = (f"Laudo SPT em PDF, furo {s.nome}" + (f", pág. {pags}" if pags else "")
                 + "; leitura automática a conferir com o boletim.")
    return {"name": s.nome,
            "nspt": [[float(z), None if n is None else float(n)] for z, n in s.spt_por_metro()],
            "layers": [{"top": float(c.topo), "bottom": float(c.base), "description": c.descricao,
                        "type": c.tipo} for c in s.camadas],
            "water_depth": None if s.nivel_agua is None else float(s.nivel_agua),
            "dry": bool(s.na_seco and s.nivel_agua is None),
            "source": fonte}


def de_dict(d: dict) -> Sondagem:
    """Sondagem a partir do dicionário do projeto (validado por validar_sondagem)."""
    validar_sondagem(d)
    return Sondagem(d["name"],
                    leituras=[Leitura(float(z), None if n is None else float(n))
                              for z, n in d["nspt"]],
                    camadas=[CamadaLida(float(c["top"]), float(c["bottom"]), c["description"],
                                        c["type"]) for c in d["layers"]],
                    nivel_agua=d["water_depth"], na_seco=d["dry"])


def _finito(v, nome: str, minimo: float = 0.0) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) \
            or v < minimo or abs(v) > 1e6:
        raise ValueError(f"{nome}: informe um número finito ≥ {_g(minimo)}.")
    return float(v)


def _texto(d: dict, chave: str, obrigatorio: bool, bloco: str = "boring") -> None:
    v = d.get(chave)
    if not isinstance(v, str) or len(v) > 1000 or (obrigatorio and not v.strip()):
        raise ValueError(f"{bloco}.{chave}: texto de até 1000 caracteres"
                         + (", obrigatório." if obrigatorio else "."))


def validar_sondagem(d, bloco: str = "boring") -> dict:
    """Falha fechada para o furo gravado no projeto (bloco `bloco`: 'boring' na sapata, 'furo' na cortina):
    chaves, números finitos,
    profundidades crescentes (m), camadas contíguas com base abaixo do topo, N.A. ≥ 0 ou None,
    'dry' booleano, até 200 leituras e 50 camadas."""
    if not isinstance(d, dict):
        raise ValueError(f"{bloco}: objeto ou null.")
    faltam = {"name", "nspt", "layers", "water_depth", "dry", "source"} - set(d)
    if faltam:
        raise ValueError(f"{bloco}: faltam as chaves " + ", ".join(sorted(faltam)) + ".")
    _texto(d, "name", True, bloco)
    _texto(d, "source", False, bloco)
    nspt, camadas = d["nspt"], d["layers"]
    if not isinstance(nspt, list) or len(nspt) > MAX_LEITURAS:
        raise ValueError(f"{bloco}.nspt: lista de até {MAX_LEITURAS} leituras [z, N].")
    if not isinstance(camadas, list) or len(camadas) > MAX_CAMADAS:
        raise ValueError(f"{bloco}.layers: lista de até {MAX_CAMADAS} camadas.")
    anterior = 0.0
    for linha in nspt:
        if not isinstance(linha, (list, tuple)) or len(linha) != 2:
            raise ValueError(f"{bloco}.nspt: cada leitura é [z, N] (N pode ser null).")
        z = _finito(linha[0], f"{bloco}.nspt: profundidade z")
        if z <= anterior:
            raise ValueError(f"{bloco}.nspt: profundidades crescentes e maiores que zero.")
        anterior = z
        if linha[1] is not None:
            _finito(linha[1], f"{bloco}.nspt: NSPT")
    base = None
    for c in camadas:
        if not isinstance(c, dict) or {"top", "bottom", "description", "type"} - set(c):
            raise ValueError(f"{bloco}.layers: cada camada tem top, bottom, description e type.")
        topo = _finito(c["top"], f"{bloco}.layers: topo")
        fundo = _finito(c["bottom"], f"{bloco}.layers: base")
        if fundo <= topo:
            raise ValueError(f"{bloco}.layers: a base da camada deve ficar abaixo do topo.")
        if base is not None and abs(topo - base) > 1e-6:
            raise ValueError(f"{bloco}.layers: camadas contíguas e em ordem de profundidade.")
        base = fundo
        if not isinstance(c["description"], str) or len(c["description"]) > 1000:
            raise ValueError(f"{bloco}.layers: descrição em texto de até 1000 caracteres.")
        if c["type"] is not None and c["type"] not in TIPOS_CAMADA:
            raise ValueError(f"{bloco}.layers: tipo de camada desconhecido «{c['type']}».")
    if d["water_depth"] is not None:
        _finito(d["water_depth"], f"{bloco}.water_depth")
    if type(d["dry"]) is not bool:
        raise ValueError(f"{bloco}.dry: declare se o furo é seco (true/false).")
    if d["dry"] and d["water_depth"] is not None:
        raise ValueError(f"{bloco}: furo declarado seco não pode ter nível d'água.")
    return d


# ---------------------------------------------------------------- imagem para conferência

# cores dos destaques (RGB): lido direto, estimado/a conferir, sem leitura
COR_LIDO, COR_ESTIMADO, COR_FALTA = (22, 163, 74), (245, 158, 11), (220, 38, 38)


def caixas_da_pagina(s: Sondagem, pagina: int) -> tuple:
    """Destaques de uma página, ((x0, y0, x1, y1), (R, G, B)) em pt: verde = lido direto;
    laranja = estimado ou a conferir; vermelho = sem leitura."""
    caixas = []
    for l in s.leituras:
        if l.pagina == pagina and l.caixa:
            cor = COR_FALTA if l.n is None else COR_ESTIMADO if l.nota else COR_LIDO
            caixas.append((tuple(l.caixa), cor))
    for c in s.camadas:
        if c.pagina == pagina and c.caixa:
            cor = COR_ESTIMADO if c.nota or c.tipo is None else COR_LIDO
            caixas.append((tuple(c.caixa), cor))
    return tuple(caixas)


def imagem_do_laudo(dados: bytes, pagina: int, caixas: tuple = (), dpi: int = 110,
                    formato: str = "PNG") -> bytes:
    """Página (1, 2, …) do laudo renderizada com os trechos lidos destacados (caixas de
    caixas_da_pagina). Com zoom, mais dpi e JPEG, bem mais leve que PNG nessa resolução."""
    try:
        pdf = __import__('pdfplumber').open(io.BytesIO(dados))
    except Exception as erro:
        raise ErroLeitura(f"Não foi possível abrir o PDF: {erro}") from erro
    with pdf:
        if not 1 <= pagina <= len(pdf.pages):
            raise ErroLeitura(f"Página {pagina} inexistente no PDF.")
        img = pdf.pages[pagina - 1].to_image(resolution=dpi)
        for caixa, cor in caixas:
            img.draw_rect(caixa, fill=(*cor, 40), stroke=(*cor, 230),
                          stroke_width=max(2, round(2 * dpi / 110)))
        saida = io.BytesIO()
        img.annotated.convert("RGB").save(saida, format=formato, quality=88)
    return saida.getvalue()


def profundidade(s: Sondagem) -> float:
    """Fundo do furo: o último NSPT ou a base da última camada."""
    spt = s.spt_por_metro()
    fundos = [spt[-1][0]] if spt else []
    fundos += [c.base for c in s.camadas[-1:]]
    return max(fundos, default=0.0)
