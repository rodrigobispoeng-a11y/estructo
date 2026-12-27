"""O arquivo NC das máquinas de corte e furação de perfis e chapas de aço (MET.31, pedido do Eng. Rodrigo de 25/12/2026: «exportação do detalhe
das peças para CNC como no tekla e advance steel»). Sem Qt.

Formato: «Standard Description for Steel Structure Pieces for the Numerical Controls», Deutscher Stahlbau-Verband (DSTV), 7ª edição, julho de
1998. A disposição dos campos é a dos arquivos do Tekla Structures 2025, guardados em `tests/dados/cnc_tekla`. Tudo em mm, graus e kg.

Cada face da peça tem x ao longo dela. Em `v` (frente) e `h` (trás) o y sobe pela altura; em `o` (cima) e `u` (baixo) ele vai da face de trás
para a da frente. Vistas de fora, `v` e `u` ficam direitas, e `o` e `h`, espelhadas: o contorno externo é anti-horário para quem olha a face.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

FACES = "vouh"
ESPELHADAS = "oh"
EXTENSAO = ".nc1"
EXTERNO, INTERNO = "AK", "IK"


@dataclass(frozen=True)
class Ponto:
    """Um vértice do contorno. O raio e o chanfro valem para o lado que começa nele; raio positivo é anti-horário para quem olha a face."""
    x: float
    y: float
    raio: float = 0.0
    marca: str = ""                                  # "w": furo no canto reentrante; "t": arco tangente
    # ângulo com a perpendicular da face (°, positivo no lado à vista, negativo no de trás) e altura em que ele começa, contada da superfície
    # de trás (mm); quatro números quando há chanfro dos dois lados
    chanfro: tuple[float, ...] = (0.0, 0.0)


@dataclass(frozen=True)
class Contorno:
    bloco: str
    face: str
    pontos: tuple[Ponto, ...]                        # o último repete o primeiro


@dataclass(frozen=True)
class FuroNC:
    face: str
    x: float                                         # do oblongo, o centro da meia-volta do começo
    y: float
    d: float
    alongado: float = 0.0                            # do oblongo, a distância entre os centros
    angulo: float = 0.0
    escareado: tuple = ()                            # AS.7b: (ø da boca, profundidade do cone, ângulo dele em °)


@dataclass(frozen=True)
class Gravacao:
    face: str
    x: float
    y: float
    altura: float
    texto: str


@dataclass(frozen=True)
class Dobra:
    """Uma linha de dobra da chapa, com as coordenadas dela aberta. O ângulo positivo dobra para o lado de quem olha a face `v`."""
    x1: float
    y1: float
    x2: float
    y2: float
    angulo: float                                    # graus
    raio: float = 0.0                                # o de dentro


@dataclass
class PecaCNC:
    """Uma peça simples, como a máquina a recebe."""
    marca: str
    aco: str
    perfil: str
    codigo: str                                      # I, T, U, C, L, M (tubo retangular), SO (especial), RO (tubo redondo) ou B (chapa)
    comprimento: float
    medidas: tuple[float, float, float, float, float]         # altura, largura da mesa, t da mesa, t da alma e raio
    massa: float                                     # kg/m; da chapa, kg/m²
    pintura: float                                   # m²/m; da chapa, m²/m²
    angulos: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)       # alma no começo e no fim, mesa no começo e no fim
    contornos: list[Contorno] = field(default_factory=list)
    furos: list[FuroNC] = field(default_factory=list)
    gravacoes: list[Gravacao] = field(default_factory=list)
    dobras: list[Dobra] = field(default_factory=list)
    quantidade: int = 1
    ordem: str = ""

    @property
    def chapa(self) -> bool:
        return self.codigo == "B"

    @property
    def geometria(self) -> tuple:
        """Igual em duas peças que a máquina corta igual."""
        return (self.aco, self.perfil, tuple(self.contornos), tuple(self.furos), tuple(self.dobras))


# a borda de que o desenhista cota o y; as coordenadas são as mesmas
_REFERENCIA = {("U", "v"): "u", ("L", "v"): "u", ("B", "v"): "u", ("RO", "v"): "u", ("C", "v"): "o", ("M", "v"): "o", ("T", "v"): "u", ("T", "o"): "o"}


def simples(texto: str) -> str:
    """Só com os caracteres que qualquer comando lê: «W 310 × 38,7» → «W310X38.7»."""
    t = unicodedata.normalize("NFKD", texto.replace("×", "X").replace("ø", "D").replace("Ø", "D")).encode("ascii", "ignore").decode()
    return t.replace("\r", " ").replace("\n", " ")


def nome_do_perfil(texto: str) -> str:
    return re.sub(r"(?<=\d),(?=\d)", ".", simples(texto)).replace(" ", "")


def _n(v: float) -> float:
    return round(v, 2) + 0.0                         # sem «-0.00»


def escrever(p: PecaCNC) -> str:
    """O texto do arquivo, com `\\n` no fim das linhas."""
    linhas = ["ST", f"** {simples(p.marca)}{EXTENSAO}"]
    linhas += [f"  {t}" for t in (simples(p.ordem)[:40] or "1", simples(p.marca), "1", simples(p.marca), simples(p.aco), str(p.quantidade),
                                  nome_do_perfil(p.perfil), p.codigo)]
    linhas.append(f"{_n(p.comprimento):11.2f},{_n(p.comprimento):.2f}")
    linhas += [f"{_n(m):11.2f}" for m in p.medidas]
    linhas += [f"{round(m, 3) + 0.0:11.3f}" for m in (p.massa, p.pintura, *p.angulos)]
    linhas += [""] * 4
    for c in p.contornos:
        linhas.append(c.bloco)
        ref = _REFERENCIA.get((p.codigo, c.face), "s")
        for k, q in enumerate(c.pontos):
            y = f"{_n(q.y):11.2f}{q.marca}{_n(q.raio):{10 if q.marca else 11}.2f}" if k else f"{ref}{_n(q.y):10.2f}{_n(q.raio):11.2f}"
            linhas.append((f"  {c.face}" if not k else "   ") + f"{_n(q.x):11.2f}{y}" + "".join(f"{_n(v):11.2f}" for v in (*q.chanfro, 0.0, 0.0)[:4]))
    for face in sorted({f.face for f in p.furos}):
        linhas.append("BO")
        for f in sorted((f for f in p.furos if f.face == face), key=lambda f: (f.x, f.y)):
            oblongo = f"{0:10.2f}l{_n(f.alongado):10.2f}{0:10.2f}{_n(f.angulo):10.2f}" if f.alongado else ""
            if f.escareado:                                  # a boca, com o «s» de Senkung, a profundidade e o ângulo; depois, o furo que atravessa
                boca, fundo, angulo = f.escareado
                linhas.append(f"  {f.face}{_n(f.x):11.2f}s{_n(f.y):10.2f}s{_n(boca):10.2f}{_n(fundo):10.2f}{0:10.2f}{0:10.2f}{_n(angulo):10.2f}")
            linhas.append(f"  {f.face}{_n(f.x):11.2f}s{_n(f.y):10.2f}{_n(f.d):11.2f}{oblongo}")
    if p.dobras:
        linhas.append("KA")
        linhas += [f"{_n(d.x1):11.2f}{_n(d.y1):10.2f}{_n(d.x2):10.2f}{_n(d.y2):10.2f}{_n(d.angulo):10.2f}{_n(d.raio):10.2f}" for d in p.dobras]
    if p.gravacoes:
        linhas.append("SI")
        linhas += [f"  {g.face}{_n(g.x):11.2f}u{_n(g.y):10.2f}{0:11.2f}{g.altura:7.0f}r {simples(g.texto)}" for g in p.gravacoes]
    return "\n".join((*linhas, "EN", ""))


_NUMERO = re.compile(r"(-?\d+(?:\.\d+)?)([a-z]?)")


def ler(texto: str) -> PecaCNC:
    """O arquivo de volta: serve para conferir o que se escreve com o que outro programa escreveu."""
    linhas = texto.splitlines()
    k = linhas.index("ST") + 1
    while linhas[k].startswith("**"):
        k += 1
    c = [x.strip() for x in linhas[k:k + 23]]
    corpo = linhas[k + 23:]
    p = PecaCNC(c[3], c[4], c[6], c[7], float(c[8].split(",")[0]), tuple(map(float, c[9:14])), float(c[14]), float(c[15]),
                tuple(map(float, c[16:20])), quantidade=int(c[5]), ordem=c[0])
    bloco, face, pontos, boca = "", "", [], ()

    def fechar() -> None:
        if pontos:
            p.contornos.append(Contorno(bloco, face, tuple(pontos)))
            pontos.clear()
    for linha in corpo:
        if re.fullmatch(r"[A-Z]{2}", linha.strip()) and not linha.startswith(" "):
            fechar()
            bloco = linha.strip()
            continue
        if linha[2:3].strip():
            fechar()
            face = linha[2]
        if bloco == "SI":
            m = re.match(r"\s*(\S+?)[a-z]?\s+(\S+)\s+\S+\s+(\d+)\S?\s(.*)", linha[3:])
            p.gravacoes.append(Gravacao(face, float(m[1]), float(m[2]), float(m[3]), m[4]))
            continue
        n = _NUMERO.findall(linha[3:])
        v = [float(a) for a, _letra in n]
        if bloco == "KA":
            p.dobras.append(Dobra(*v[:6]))
        elif bloco == "BO":
            if n[1][1] == "s":
                boca = v[2], v[3], v[6]
                continue
            p.furos.append(FuroNC(face, v[0], v[1], v[2], *((v[4], v[6]) if len(v) > 4 else ()), escareado=boca))
            boca = ()
        elif bloco in (EXTERNO, INTERNO):
            pontos.append(Ponto(v[0], v[1], v[2], n[1][1], tuple(v[3:7]) if any(v[5:7]) else (v[3], v[4])))
    fechar()
    return p
