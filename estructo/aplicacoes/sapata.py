"""P.6a1: aplicação de sapata, posições da armadura de flexão com as regras de detalhamento do SapataCalc
(docs/desenho/REFERENCIA-SAPATACALC.md, seção 4; o código do app não foi copiado, as regras foram reescritas). Sem Qt.

Entrada: a forma (B, L, h e, na trapezoidal, h0, em m), o cobrimento, o aço e o arranjo de cada malha
(bitola, quantidade e espaçamento do dimensionamento). O dimensionamento entra depois, com os esforços (G04T/G10A);
até lá o arranjo é dado no formulário.

Regras, em cm (as medidas da peça):
- barra em U, medidas externas: reta = vão − 2c; perna = h_borda − 2c (h0 na trapezoidal), cada trecho arredondado
  para cima em cm inteiros; C = soma dos trechos, sem correção de dobra (convenção "simples" da D-139);
- a 2ª camada (inferior em y sobre a inferior em x; superior em y sob a superior em x) tem a perna menor de um ø da
  1ª, para as pontas chegarem à mesma cota;
- coordenadas no eixo de distribuição, origem no centro: a 1ª barra com o eixo a c + ø/2 + folga da borda; folga =
  ø + D/2 das barras da outra direção na mesma face (as pernas delas ocupam a borda); com folga, o espaçamento é
  redistribuído para as n barras caberem (nunca maior que s);
- espaçamento escrito: o do dimensionamento, para baixo em 0,5 cm;
- avisos: malha superior em trapezoidal (faces inclinadas, detalhar à parte); perna menor que a do gancho a 90°
  (NBR 6118:2023 9.4.2.3: 8ø + D/2 + ø); barra maior que a comercial de 12 m.
P.6a4a: faixas transversais sob os pilares (`SapataDados.faixas`), depois das malhas inferiores. Malha da associada
só fora das faixas, estribos e viga alavanca ficam para os itens seguintes do P.6a.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.desenho import barra as br
from estructo.desenho.ferros import BITOLAS, massa_linear

ORDEM_MALHAS = ("inferior_x", "inferior_y", "superior_x", "superior_y")
NOME_MALHA = {"inferior_x": "Malha inferior, barras paralelas a x",
              "inferior_y": "Malha inferior, barras paralelas a y",
              "superior_x": "Malha superior, barras paralelas a x",
              "superior_y": "Malha superior, barras paralelas a y"}
BARRA_COMERCIAL = 1200.0          # cm
PONTA_GANCHO_90 = 8.0             # ø: ponta reta do gancho a 90° (NBR 6118:2023 9.4.2.3)


def br_num(v: float, casas: int = 2) -> str:
    """Número com vírgula decimal e sem zeros à direita (formato da família): 12,5; 7; 8,33."""
    texto = f"{round(v, casas):.{casas}f}"
    if "." in texto:
        texto = texto.rstrip("0").rstrip(".")
    if texto in ("-0", ""):
        texto = "0"
    return texto.replace(".", ",")


def meio_cm(s: float) -> str:
    """Espaçamento em cm para baixo em 0,5 cm: 9,52 → "9,5"; 9,07 → "9"."""
    return br_num(math.floor(2 * s + 1e-6) / 2, 1)


def arred(x: float) -> int:
    """Medida de peça em cm: para cima, em cm inteiros (tolerância de 1e−6)."""
    if not math.isfinite(x):
        raise ValueError(f"medida de peça não finita: {x}")
    return int(math.ceil(x - 1e-6))


def pino_gancho_cm(phi_mm: float, aco: str) -> float | None:
    d = br.pino_minimo(phi_mm, aco, "longitudinal")
    return None if d is None else d / 10.0


def perna_minima_gancho(phi_mm: float, aco: str) -> float | None:
    """cm: perna externa mínima da barra com gancho a 90°, 8ø + D/2 + ø (NBR 6118:2023 9.4.2.3, Tabela 9.1)."""
    d = pino_gancho_cm(phi_mm, aco)
    return None if d is None else PONTA_GANCHO_90 * phi_mm / 10.0 + d / 2.0 + phi_mm / 10.0


@dataclass(frozen=True)
class Malha:
    phi: float                     # mm
    n: int
    s: float                       # m, espaçamento do dimensionamento


@dataclass(frozen=True)
class FaixaPilar:
    """P.6a4a: faixa transversal sob um pilar (sapata associada, SapataCalc): barras paralelas a `eixo`, centradas no
    pilar na direção de distribuição."""
    eixo: str                      # x | y: eixo a que as barras são paralelas
    phi: float                     # mm
    n: int
    s: float                       # m


def centro_pilar(contorno) -> tuple:
    """Centro da caixa do contorno (m); no retângulo é o centro dele. Hipótese D-154 para o pilar não retangular."""
    xs, ys = zip(*contorno)
    return ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)


@dataclass
class SapataDados:
    nome: str = "S1"
    B: float = 2.0                 # m, lado em x
    L: float = 3.0                 # m, lado em y
    h: float = 0.6                 # m
    h0: float | None = None        # m, altura na borda (trapezoidal); None = retangular
    cobrimento: float = 0.04       # m
    aco: str = "50A"
    fck: float | None = None       # MPa
    malhas: dict = field(default_factory=dict)
    pilares: list = field(default_factory=list)    # [(id, contorno [(x, y)] m, origem no centro da base)]
    # m, trapezoidal: a plataforma é a caixa dos pilares mais a folga, limitada à base (como o SapataCalc, que pede a
    # folga sem valor padrão; o desenho recusa a trapezoidal com pilares e sem folga)
    folga: float | None = None
    faixas: dict = field(default_factory=dict)     # P.6a4a: {id do pilar: FaixaPilar}


def validar(d: SapataDados) -> list[str]:
    erros = []
    if not (isinstance(d.nome, str) and d.nome.strip()):
        erros.append("nome da sapata deve ser texto não vazio")
    if d.fck is not None and not (isinstance(d.fck, (int, float)) and not isinstance(d.fck, bool)
                                  and math.isfinite(d.fck) and d.fck > 0):
        erros.append("fck deve ser número positivo (MPa) ou não informado")
    for nome in ("B", "L", "h", "cobrimento"):
        v = getattr(d, nome)
        if not (isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0):
            erros.append(f"{nome} deve ser positivo")
    if erros:
        return erros
    if d.h0 is not None and not (0 < d.h0 < d.h):
        erros.append("h0 deve estar entre 0 e h")
    hb = d.h0 if d.h0 is not None else d.h
    if d.cobrimento >= hb / 2:
        erros.append("cobrimento deve ser menor que a metade da altura na borda")
    if d.folga is not None and not (isinstance(d.folga, (int, float)) and math.isfinite(d.folga) and d.folga >= 0):
        erros.append("folga da plataforma deve ser zero ou positiva")
    for k, pil in enumerate(d.pilares):
        try:
            nome, contorno = pil
            ok = (isinstance(nome, str) and nome.strip() and len(contorno) >= 3
                  and all(len(p) == 2 and all(isinstance(c, (int, float)) and math.isfinite(c) for c in p)
                          for p in contorno))
        except (TypeError, ValueError):
            ok = False
        if not ok:
            erros.append(f"pilar {k + 1}: nome e contorno de 3 pontos ou mais")
        elif any(abs(x) > d.B / 2 + 1e-9 or abs(y) > d.L / 2 + 1e-9 for x, y in contorno):
            erros.append(f"pilar {nome}: contorno ultrapassa a sapata")
    nomes = [p[0].strip() for p in d.pilares if isinstance(p, (tuple, list)) and p and isinstance(p[0], str)]
    for nome in sorted({n for n in nomes if nomes.count(n) > 1}):
        erros.append(f"pilar {nome}: nome repetido (a faixa e o rótulo são por nome)")
    ids = {p[0] for p in d.pilares if isinstance(p, (tuple, list)) and p}
    for pid, fx in (d.faixas.items() if isinstance(d.faixas, dict) else []):
        if pid not in ids:
            erros.append(f"faixa sob {pid}: pilar não existe")
        elif not (isinstance(fx, FaixaPilar) and fx.eixo in ("x", "y") and isinstance(fx.n, int)
                  and not isinstance(fx.n, bool) and fx.n >= 1
                  and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0
                          for v in (fx.phi, fx.s))):
            erros.append(f"faixa sob {pid}: eixo x ou y, bitola, quantidade e espaçamento positivos")
        elif d.aco in BITOLAS and not any(abs(fx.phi - b) < 1e-9 for b in BITOLAS[d.aco]):
            erros.append(f"faixa sob {pid}: ø{br_num(fx.phi, 1)} não é bitola nominal do {d.aco} (NBR 7480)")
        elif not erros:
            contorno = next(c for n, c in d.pilares if n == pid)
            c = centro_pilar(contorno)[0 if fx.eixo == "y" else 1]
            meia = (d.B if fx.eixo == "y" else d.L) / 2 - d.cobrimento
            if abs(c) + (fx.n - 1) * fx.s / 2 > meia - fx.phi / 2000 + 1e-9:     # face da barra, não o eixo
                erros.append(f"faixa sob {pid}: as barras passam do cobrimento da base")
    if not isinstance(d.faixas, dict):
        erros.append("faixas devem ser um dicionário por pilar")
    if d.aco not in br.PINO_GANCHO:
        erros.append("aço deve ser 50A ou 60A")
    for chave, m in d.malhas.items():
        if chave not in ORDEM_MALHAS:
            erros.append(f"malha desconhecida: {chave}")
        elif not (m.phi > 0 and isinstance(m.n, int) and not isinstance(m.n, bool) and m.n >= 1 and m.s > 0):
            erros.append(f"{chave}: bitola, quantidade e espaçamento devem ser positivos")
        elif d.aco in BITOLAS and not any(abs(m.phi - b) < 1e-9 for b in BITOLAS[d.aco]):
            erros.append(f"{chave}: ø{br_num(m.phi, 1)} não é bitola nominal do {d.aco} (NBR 7480)")
    return erros


@dataclass
class Posicao:
    """Barras iguais de uma posição (N1, N2...), em cm."""
    nome: str
    chave: str
    face: str                      # inferior | superior
    direcao: str                   # x | y: eixo a que as barras são paralelas
    phi: float                     # mm
    quantidade: int
    espacamento: float             # cm, do dimensionamento
    reta: int                      # cm, externo
    perna: int                     # cm, externo
    coordenadas: list              # cm, eixo de cada barra no eixo de distribuição (origem no centro)
    origem: str
    pilar: str | None = None       # P.6a4a: faixa transversal sob este pilar

    @property
    def segmentos(self) -> list:
        return [self.perna, self.reta, self.perna]

    @property
    def comprimento(self) -> int:
        return sum(self.segmentos)

    @property
    def espacamento_rotulo(self) -> str:
        return meio_cm(self.espacamento)

    @property
    def rotulo(self) -> str:
        return (f"{self.quantidade} {self.nome} φ {br_num(self.phi, 1)} C/{self.espacamento_rotulo} "
                f"C={self.comprimento}")

    @property
    def rotulo_curto(self) -> str:
        return f"{self.quantidade} {self.nome} C/{self.espacamento_rotulo}"

    @property
    def massa(self) -> float:
        """kg, nominal (NBR 7480), sem perdas."""
        return self.quantidade * self.comprimento / 100.0 * massa_linear(self.phi)


@dataclass
class ArmacaoSapata:
    dados: SapataDados
    posicoes: list
    avisos: list

    @property
    def massa(self) -> float:
        return sum(p.massa for p in self.posicoes)


def _coords_malha(span: float, cob: float, phi: float, n: int, s: float, folga: float = 0.0) -> list:
    x0 = -span / 2 + cob + phi / 20.0 + folga
    if folga > 0 and n > 1:
        s = min(s, (span - 2 * (cob + phi / 20.0 + folga)) / (n - 1))
    return [x0 + i * s for i in range(n)]


def _folga_dobra(malhas: dict, chave: str, aco: str) -> float:
    face, eixo = chave.split("_")
    outra = malhas.get(f"{face}_{'y' if eixo == 'x' else 'x'}")
    if outra is None:
        return 0.0
    d = pino_gancho_cm(outra.phi, aco)
    return outra.phi / 10.0 + (0.0 if d is None else d / 2.0)


def detalhar(d: SapataDados) -> ArmacaoSapata:
    erros = validar(d)
    if erros:
        raise ValueError("; ".join(erros))
    B, L, cob = d.B * 100, d.L * 100, d.cobrimento * 100
    trap = d.h0 is not None
    hb = (d.h0 if trap else d.h) * 100
    avisos = []
    for phi in sorted({m.phi for m in d.malhas.values()} | {f.phi for f in d.faixas.values()}):
        pmin = perna_minima_gancho(phi, d.aco)
        if pmin is None:
            avisos.append(f"ø{br_num(phi, 1)}: pino fora da Tabela 9.1 para o aço {d.aco}; gancho não conferido.")
        elif hb - 2 * cob < pmin - 1e-6:
            avisos.append(f"ø{br_num(phi, 1)}: perna de {br_num(hb - 2 * cob, 1)} cm menor que a do gancho a 90° "
                          f"(8ø + D/2 + ø = {br_num(pmin, 1)} cm; NBR 6118 9.4.2.3): reduza ø ou aumente "
                          + ("h0." if trap else "h."))
    phi_cm = {ch: m.phi / 10.0 for ch, m in d.malhas.items()}
    desconto = {"inferior_y": phi_cm.get("inferior_x", 0.0), "superior_y": phi_cm.get("superior_x", 0.0)}
    posicoes = []
    for chave in ORDEM_MALHAS:
        if chave == "superior_x":
            _faixas(d, posicoes, avisos, cob, hb, phi_cm.get("inferior_x", 0.0))
        m = d.malhas.get(chave)
        if m is None:
            continue
        face, eixo = chave.split("_")
        if face == "superior" and trap:
            avisos.append(f"{NOME_MALHA[chave]}: armadura superior em sapata trapezoidal não detalhada (faces "
                          "inclinadas); detalhe à parte.")
            continue
        span_d = L if eixo == "x" else B
        vao = B if eixo == "x" else L
        coords = _coords_malha(span_d, cob, m.phi, m.n, m.s * 100, _folga_dobra(d.malhas, chave, d.aco))
        pos = Posicao(nome=f"N{len(posicoes) + 1}", chave=chave, face=face, direcao=eixo, phi=float(m.phi),
                      quantidade=m.n, espacamento=m.s * 100, reta=arred(vao - 2 * cob),
                      perna=arred(hb - 2 * cob - desconto.get(chave, 0.0)), coordenadas=coords,
                      origem=NOME_MALHA[chave])
        posicoes.append(pos)
        if pos.comprimento > BARRA_COMERCIAL + 1e-6:
            avisos.append(f"{pos.nome}: C = {pos.comprimento} cm passa da barra comercial de 12 m; emendas por "
                          "traspasse não detalhadas.")
    return ArmacaoSapata(d, posicoes, avisos)


def _aviso_12m(pos: Posicao, avisos: list) -> None:
    if pos.comprimento > BARRA_COMERCIAL + 1e-6:
        avisos.append(f"{pos.nome}: C = {pos.comprimento} cm passa da barra comercial de 12 m; emendas por "
                      "traspasse não detalhadas.")


def _faixas(d: SapataDados, posicoes: list, avisos: list, cob: float, hb: float, phi_x: float) -> None:
    """Faixas transversais sob os pilares, na ordem dos pilares, depois das malhas inferiores (SapataCalc): barras
    inferiores centradas no pilar, perna menor de um ø da malha inferior em x (2ª camada), reta pelo vão inteiro."""
    for pid, _contorno in d.pilares:
        fx = d.faixas.get(pid)
        if fx is None:
            continue
        centro = centro_pilar(_contorno)[0 if fx.eixo == "y" else 1] * 100
        s = fx.s * 100
        coords = [centro + (i - (fx.n - 1) / 2) * s for i in range(fx.n)]
        vao = (d.B if fx.eixo == "x" else d.L) * 100
        pos = Posicao(nome=f"N{len(posicoes) + 1}", chave=f"faixa_{pid}", face="inferior", direcao=fx.eixo,
                      phi=float(fx.phi), quantidade=fx.n, espacamento=s, reta=arred(vao - 2 * cob),
                      perna=arred(hb - 2 * cob - phi_x), coordenadas=coords,
                      origem=f"Faixa transversal sob {pid}, barras paralelas a {fx.eixo}", pilar=pid)
        posicoes.append(pos)
        _aviso_12m(pos, avisos)


# --- gravação (P.6a3a): os dados no documento, em JSON ------------------------------------------------------------
CAMPOS_DADOS = ("nome", "B", "L", "h", "h0", "cobrimento", "aco", "fck", "folga")


def para_dict(d: SapataDados) -> dict:
    erros = validar(d)
    if erros:
        raise ValueError("; ".join(erros))
    return {**{c: getattr(d, c) for c in CAMPOS_DADOS},
            "malhas": {k: [m.phi, m.n, m.s] for k, m in d.malhas.items()},
            "pilares": [[nome, [list(p) for p in contorno]] for nome, contorno in d.pilares],
            "faixas": {pid: [f.eixo, f.phi, f.n, f.s] for pid, f in d.faixas.items()}}


def de_dict(dados: dict) -> SapataDados:
    if not isinstance(dados, dict):
        raise ValueError("dados da sapata: esperado objeto")
    desconhecidos = set(dados) - set(CAMPOS_DADOS) - {"malhas", "pilares", "faixas"}
    if desconhecidos:
        raise ValueError(f"dados da sapata: campos desconhecidos {sorted(desconhecidos)}")
    for campo, tipo in (("malhas", dict), ("faixas", dict), ("pilares", list)):
        if dados.get(campo) is not None and not isinstance(dados[campo], tipo):
            raise ValueError(f"dados da sapata: {campo} em formato inválido")
    try:
        malhas = {k: Malha(float(v[0]), v[1], float(v[2])) for k, v in (dados.get("malhas") or {}).items()}
        pilares = [(str(nome), [tuple(p) for p in contorno]) for nome, contorno in (dados.get("pilares") or [])]
        faixas = {str(pid): FaixaPilar(str(v[0]), float(v[1]), v[2], float(v[3]))
                  for pid, v in (dados.get("faixas") or {}).items()}
    except (TypeError, ValueError, IndexError) as erro:
        raise ValueError(f"dados da sapata: malhas ou pilares inválidos ({erro})") from erro
    d = SapataDados(**{c: dados[c] for c in CAMPOS_DADOS if c in dados}, malhas=malhas, pilares=pilares,
                    faixas=faixas)
    erros = validar(d)
    if erros:
        raise ValueError("; ".join(erros))
    return d
