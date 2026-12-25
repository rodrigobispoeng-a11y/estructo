"""P.9b: estrutura comum da memória de cálculo que cada motor entrega (memorial único do edifício, P.9). Sem Qt.

Modelo de dados do MuroCalc (`murocalc/memoria.py`, só leitura; `docs/desenho/REFERENCIA-MEMORIAIS.md`, seção 2): a
memória é uma lista de seções com blocos tipados, montada no domínio a partir do resultado do motor, sem recalcular.
A tela e o PDF só desenham. O bloco `Verificacao` é o que o memorial resumido junta; o detalhado junta tudo.

A situação segue o padrão editorial da família (`PADRAO-MEMORIAL-PDF`, seção 1): escrita por extenso, em maiúsculas.
Sem verificação registrada, o elemento fica «NÃO VERIFICADO»; nada é dado como atendido sem cálculo.
As referências internas do desenvolvimento (números de dúvida, caminhos, itens do roteiro) saem do texto (`limpar`),
como no MuroCalc.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

ATENDE = "ATENDE"
NAO_ATENDE = "NÃO ATENDE"
PENDENTE = "PENDENTE"
RESSALVA = "RESSALVA"
NAO_VERIFICADO = "NÃO VERIFICADO"
SITUACOES = (ATENDE, RESSALVA, PENDENTE, NAO_VERIFICADO, NAO_ATENDE)   # da melhor para a pior
NAO_INFORMADO = "Não informado"


class MemoriaInvalida(ValueError):
    pass


@dataclass
class Paragrafo:
    texto: str
    tipo: str = "paragrafo"
    completo: bool = False                       # níveis do memorial (28/11/2026): só no «Completo»


@dataclass
class Aviso:
    texto: str
    tipo: str = "aviso"
    completo: bool = False                       # RE.1: só no «Completo» (o número já está na tabela da seção)


@dataclass
class ChaveValor:
    pares: list                                  # [(rótulo, valor em texto)]
    tipo: str = "chave_valor"


@dataclass
class Formulas:
    linhas: list                                 # [(expressão com os números, item da norma ou livro)]
    tipo: str = "formulas"


@dataclass
class Tabela:
    colunas: list                                # unidades no cabeçalho, entre parênteses
    linhas: list
    total: list | None = None                    # linha de totais, em negrito no PDF
    tipo: str = "tabela"
    completo: bool = False                       # níveis do memorial (28/11/2026): só no «Completo»
    larguras: list | None = None                 # frações da largura útil por coluna (None: iguais, como antes)


@dataclass
class Verificacao:
    """Uma verificação: solicitante e resistente na mesma unidade, o item da norma e a situação."""
    nome: str
    solicitante: float | None
    resistente: float | None
    unidade: str
    referencia: str
    situacao: str
    combinacao: str = ""
    observacao: str = ""
    # M.1 (28/11/2026, passo a passo no estilo das memórias do CYPE 3D, pedido do Eng. Rodrigo): a condição escrita
    # com os símbolos («As ≥ As,mín = máx(0,15·Nd/fyd; 0,4%·Ac)») e a mesma conta com os números do elemento; vazios
    # nas memórias antigas (o bloco segue igual)
    expressao: str = ""
    calculo: str = ""
    construtiva: bool = False        # disposição construtiva (bitola, espaçamento): não governa a síntese se atende
    tipo: str = "verificacao"
    # níveis do memorial (pedido do Eng. Rodrigo, 28/11/2026): passo de pouco peso (ex.: interação com uma torção
    # desprezível) que o «Intermediário» omite quando atende; o «Completo» mostra
    detalhe: bool = False
    # RE.1: o número que ordena as combinações da mesma verificação quando a conta não tem solicitante e resistente
    # (ex.: o momento negativo da armadura superior da sapata); None = o aproveitamento da conta
    indice: float | None = None

    def __post_init__(self) -> None:
        if self.situacao not in SITUACOES:
            raise MemoriaInvalida(f"situação {self.situacao!r} (uma de {', '.join(SITUACOES)})")

    @property
    def razao(self) -> float | None:
        """Solicitante / resistente (≤ 1 atende, quando a verificação é desse tipo)."""
        if self.solicitante is None or not self.resistente:
            return None
        return self.solicitante / self.resistente


@dataclass
class Figura:
    """Desenho do elemento no memorial (U.15r), em metros no sistema do elemento; o PDF desenha em escala, com o lado
    maior em `largura_mm`, monocromático. `poligonos`: contornos fechados [(x, y), ...]; `circulos`: (x, y, raio, cheio)
    (barras); `linhas`: (x1, y1, x2, y2); `textos`: (x, y, texto)."""
    legenda: str
    poligonos: list = field(default_factory=list)
    circulos: list = field(default_factory=list)
    linhas: list = field(default_factory=list)
    textos: list = field(default_factory=list)
    largura_mm: float = 60.0
    tipo: str = "figura"


@dataclass
class Desenho:
    """Um desenho da prancha no memorial (U.15e, pedido do Eng. Rodrigo de 30/11/2026: o corte esquemático idêntico ao
    que vai para a folha). `dxf`: o texto do DXF do desenho como ele entra na folha (mm do modelo); o PDF o desenha
    pelo mesmo caminho do PDF da folha (`saida_folha.desenhar_no_canvas`), na escala `escala` da folha quando cabe na
    página. `texto_minimo`: a menor altura de texto impressa (mm) que a escala escolhida respeita, como na folha."""
    legenda: str
    dxf: str = ""
    escala: int = 0                    # 1:N da folha (0: o desenho ainda não está em folha nenhuma)
    texto_minimo: float = 2.0
    tipo: str = "desenho"


TIPOS_BLOCO = {"paragrafo": Paragrafo, "aviso": Aviso, "chave_valor": ChaveValor, "formulas": Formulas,
               "tabela": Tabela, "verificacao": Verificacao, "figura": Figura, "desenho": Desenho}


@dataclass
class Secao:
    titulo: str
    blocos: list = field(default_factory=list)
    # níveis do memorial (pedido do Eng. Rodrigo, 28/11/2026): `completo` = só no «Completo» (a informação está em
    # outra seção, ex.: as solicitações do pilar repetidas nas linhas da flexão); `resumo` = (colunas, linha) da
    # seção numa tabela: no «Intermediário», as seções seguidas com as mesmas colunas viram uma tabela só
    # (com um terceiro valor, o título da tabela)
    completo: bool = False
    resumo: tuple = ()
    # RE.1: (título, colunas, linha) de uma segunda tabela do grupo (ex.: a torção dos vãos que têm torção)
    resumo_extra: tuple = ()


@dataclass
class Memoria:
    """A memória de um elemento. `elemento_id` é o mesmo da Central de avisos (P.13), para os dois apontarem o mesmo
    item; `pavimento_id` vazio para os elementos do edifício (pilares, fundações, muros)."""
    elemento_id: str
    elemento: str                                # «Sapata S1», «Muro M1-T1»
    categoria: str                               # «Fundações», «Muros»… (o agrupamento por tipo do memorial)
    pavimento_id: str = ""
    secoes: list = field(default_factory=list)
    hipoteses: list = field(default_factory=list)    # hipóteses conservadoras, em frase de obra
    pendencias: list = field(default_factory=list)

    def verificacoes(self) -> list:
        return [b for s in self.secoes for b in s.blocos if isinstance(b, Verificacao)]

    def falhas(self) -> list[tuple[int, str, Verificacao]]:
        """M.1: os passos que não atendem, com o índice (base 1) e o título da seção onde estão, para a síntese
        apontar exatamente o passo («ver 4.2.3»)."""
        return [(k, s.titulo, b) for k, s in enumerate(self.secoes, 1) for b in s.blocos
                if isinstance(b, Verificacao) and b.situacao == NAO_ATENDE]

    @property
    def situacao(self) -> str:
        """A pior situação das verificações; sem verificação, «NÃO VERIFICADO»."""
        return pior(v.situacao for v in self.verificacoes())

    def para_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def de_dict(cls, d: dict) -> Memoria:
        secoes = []
        for s in d.get("secoes", []):
            blocos = []
            for b in s.get("blocos", []):
                b = dict(b)
                tipo = TIPOS_BLOCO.get(b.get("tipo"))
                if tipo is None:
                    raise MemoriaInvalida(f"bloco de tipo {b.get('tipo')!r}")
                blocos.append(tipo(**b))
            secoes.append(Secao(s["titulo"], blocos))
        return cls(d["elemento_id"], d["elemento"], d["categoria"], d.get("pavimento_id", ""), secoes,
                   list(d.get("hipoteses", [])), list(d.get("pendencias", [])))


def pior(situacoes) -> str:
    lista = list(situacoes)
    if not lista:
        return NAO_VERIFICADO
    for s in lista:
        if s not in SITUACOES:
            raise MemoriaInvalida(f"situação {s!r}")
    return max(lista, key=SITUACOES.index)


_INTERNOS = (
    re.compile(r",\s*DUVIDAS\s+D-\d+"),                                # «…, DUVIDAS D-11)» dentro de um parêntese
    re.compile(r"\s*\((?:D-\d+|DUVIDAS[^)]*|docs/[^)]*)\)"),          # «(D-158)», «(docs/...)»
    re.compile(r"\s*\(D-\d+ item \d+\)"),                              # «(D-891 item 9)»
    re.compile(r"\bD-\d+ item \d+,?\s*"),                             # «(D-891 item 2, CONSERVADOR)» vira «(CONSERVADOR)»
    re.compile(r"\s*\b(?:D-\d+)(?:\s*e\s*D-\d+)*\b,?"),               # «D-158» solto no texto
    re.compile(r"\s*\b[A-Z]\.\d+[a-z0-9]*\b(?::)?"),                  # itens do roteiro: «P.6c3», «S.7d:»
)


def limpar(texto: str) -> str:
    """Tira do texto as referências internas do desenvolvimento (dúvidas, caminhos, itens do roteiro)."""
    t = str(texto or "")
    for r in _INTERNOS:
        t = r.sub("", t)
    # a pontuação que sobrou da referência tirada: «(cálculo isolado, D-362)» → «(cálculo isolado)», «()» some
    t = re.sub(r"\s*[,;]\s*\)", ")", t)
    t = re.sub(r"\s*\(\s*\)", "", t)
    return re.sub(r"\s{2,}", " ", t).strip(" ,;")


def resumo(memorias) -> Tabela:
    """O quadro do memorial resumido (P.9c): uma linha por verificação, ou uma linha «NÃO VERIFICADO» para o
    elemento sem verificação, agrupado na ordem em que as memórias chegam."""
    linhas = []
    for m in memorias:
        vs = m.verificacoes()
        if not vs:
            linhas.append([m.elemento, "—", "—", "—", "—", "—", NAO_VERIFICADO])
        for v in vs:
            r = v.razao
            linhas.append([m.elemento, v.nome, v.combinacao or "—", _num(v.solicitante, v.unidade),
                           _num(v.resistente, v.unidade), "—" if r is None else f"{r:.2f}".replace(".", ","),
                           v.situacao])
    return Tabela(["Elemento", "Verificação", "Combinação", "Solicitante", "Resistente", "Razão", "Situação"], linhas)


def sintese(memorias) -> Tabela:
    """M.1: o quadro da síntese, uma linha por elemento (o pilar tem dezenas de verificações por lance): quantas
    verificações, a que governa (a primeira com a pior situação; tudo atendendo, a de maior razão entre as de
    resistência, sem as disposições construtivas, que empatam em 1,00 no limite) e a situação do elemento."""
    linhas = []
    for m in memorias:
        vs = m.verificacoes()
        if not vs:
            linhas.append([m.elemento, "0", "—", "—", NAO_VERIFICADO])
            continue
        pior_ = m.situacao
        resistencia = [v for v in vs if not v.construtiva] or vs
        gov = (next(v for v in vs if v.situacao == pior_) if pior_ != ATENDE
               else max(resistencia, key=lambda v: -1.0 if v.razao is None else v.razao))
        r = gov.razao
        linhas.append([m.elemento, str(len(vs)), gov.nome, "—" if r is None else f"{r:.2f}".replace(".", ","),
                       m.situacao])
    return Tabela(["Elemento", "Verificações", "Governante", "Razão", "Situação"], linhas)


def _num(v, unidade: str) -> str:
    if v is None:
        return NAO_INFORMADO
    return f"{v:.2f}".replace(".", ",") + (f" {unidade}" if unidade else "")


def numero_br(v: float, casas: int = 2) -> str:
    """O número com vírgula decimal e sem «-0,00» (as memórias de cálculo dos elementos)."""
    t = f"{v:.{casas}f}"
    if t.lstrip("-").strip("0.") == "":
        t = t.lstrip("-")
    return t.replace(".", ",")
