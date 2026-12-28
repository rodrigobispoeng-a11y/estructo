"""MET.10: resistências dos meios de ligação pela NBR 8800:2024 (6.2 e 6.3) e o rasgamento em bloco. Sem Qt.
Entradas em mm e MPa, forças em kN. As fórmulas e os números foram conferidos com um relatório do programa de referência (D-3051)."""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.aco.barras import Passo
from estructo.aco.materiais import GAMA_A2

GAMA_W2 = 1.35                                             # metal da solda, combinações normais


@dataclass(frozen=True)
class ClasseParafuso:
    nome: str
    fyb: float
    fub: float
    d_max: float = 100.0                                   # mm
    protensao: str = ""                                    # BP.4: a classe ASTM cuja protensão o parafuso próprio recebe
    nervurada: bool = False                                # a barra do chumbador com gancho


# ISO 898-1 (classe a.b: fub = 100·a, fyb = b/10·fub) e ASTM; os dois diâmetros do A325 têm resistências diferentes
CLASSES = tuple(ClasseParafuso(*c) for c in (
    ("ASTM A325", 635, 825, 25.4), ("ASTM A325 (d > 25)", 560, 725, 38.1), ("ASTM A490", 895, 1035, 38.1), ("ASTM A307", 250, 415),
    ("4.6", 240, 400), ("4.8", 320, 400), ("5.6", 300, 500), ("5.8", 400, 500), ("6.8", 480, 600), ("8.8", 640, 800), ("10.9", 900, 1000)))
DIAMETROS = (12.0, 12.7, 15.9, 16.0, 19.05, 20.0, 22.0, 22.2, 24.0, 25.4, 27.0, 28.6, 30.0, 31.8, 36.0, 38.1)     # mm
ELETRODOS = {"E60": 415.0, "E70": 485.0, "E80": 550.0}     # fw, MPa


_PROPRIAS: dict[str, ClasseParafuso] = {}                   # BP.4: os do escritório e os do projeto; só `aco.meios_proprios` muda
_ELETRODOS_PROPRIOS: dict[str, float] = {}


def definir_proprios(parafusos, eletrodos: dict[str, float]) -> None:
    _PROPRIAS.clear()
    _PROPRIAS.update({c.nome: c for c in parafusos})
    _ELETRODOS_PROPRIOS.clear()
    _ELETRODOS_PROPRIOS.update({n: fw for n, fw in eletrodos.items() if n not in ELETRODOS})


def proprias() -> tuple[ClasseParafuso, ...]:
    return tuple(_PROPRIAS.values())


def classes() -> tuple[ClasseParafuso, ...]:
    """As das normas e as próprias."""
    return (*CLASSES, *_PROPRIAS.values())


def eletrodos() -> dict[str, float]:
    return ELETRODOS | _ELETRODOS_PROPRIOS


def trazer_proprios() -> None:
    """No processo de trabalho, é o catálogo dos perfis que traz os próprios."""
    from estructo.modelo import perfis_metalicos
    perfis_metalicos.catalogo()


def classe_de_fabrica(nome: str) -> ClasseParafuso | None:
    return next((c for c in CLASSES if c.nome == nome), None)


def classe(nome: str) -> ClasseParafuso:
    c = classe_de_fabrica(nome) or _PROPRIAS.get(nome)
    if c is None:
        trazer_proprios()
        c = _PROPRIAS.get(nome)
    if c is None:
        raise ValueError(f"classe de parafuso fora da lista: {nome or 'vazia'}")
    return c


def fw_do_eletrodo(nome: str) -> float:
    """fw, MPa. O da solda do modelo se escreve com o final «XX» (E70XX)."""
    if nome.removesuffix("XX") in ELETRODOS:
        return ELETRODOS[nome.removesuffix("XX")]
    if nome not in eletrodos():
        trazer_proprios()
    if nome not in eletrodos():
        raise ValueError(f"eletrodo fora da lista: {nome or 'vazio'}")
    return eletrodos()[nome]


@dataclass(frozen=True)
class Conferencia:
    """Uma verificação com a conta aberta. `maximo` falso: a solicitação tem de ser maior ou igual ao limite (espaçamentos mínimos)."""
    titulo: str
    item: str
    sd: float
    rd: float
    unidade: str = "kN"
    maximo: bool = True
    passos: tuple[Passo, ...] = ()

    @property
    def aproveitamento(self) -> float:
        if self.maximo:
            return self.sd / self.rd if self.rd else math.inf
        return self.rd / self.sd if self.sd else math.inf

    @property
    def disposicao(self) -> bool:
        """Medida construtiva, não esforço: o quociente dela não é aproveitamento."""
        return self.unidade == "mm" or not self.maximo

    @property
    def ok(self) -> bool:
        return self.aproveitamento <= 1.0 + 1e-9


# ------------------------------------------------------------------------------------------------ parafusos
def area_bruta(d: float) -> float:
    return math.pi * d * d / 4


def tracao(ft: float, d: float, c: ClasseParafuso) -> Conferencia:
    """6.3.3.1: Ft,Rd = Abe·fub/γa2, com Abe = 0,75·Ab."""
    abe = 0.75 * area_bruta(d)
    return Conferencia("Tração no parafuso", "6.3.3.1", ft, abe * c.fub / GAMA_A2 / 1e3, passos=(
        Passo("db", d, "mm"), Passo("Abe", abe, "mm²"), Passo("fub", c.fub, "MPa"), Passo("γa2", GAMA_A2)))


CALCO_SEM_PERDA, CALCO_MAXIMO = 6.3, 19.0                  # mm, 6.5.7.2


def reducao_do_calco(ts: float) -> float:
    """6.5.7.2 a): o que sobra da resistência ao corte e ao esmagamento do parafuso que atravessa calços soltos com a soma de espessuras `ts`, em mm."""
    if ts > CALCO_MAXIMO + 1e-6:
        raise ValueError(f"calços de {ts:.1f} mm no mesmo parafuso: acima de 19 mm a redução da NBR 8800 (6.5.7.2) não vale".replace(".", ",", 1))
    return 1.0 if ts <= CALCO_SEM_PERDA + 1e-6 else 1.0 - 0.0154 * (ts - CALCO_SEM_PERDA)


def _do_calco(ts: float) -> tuple[Passo, ...]:
    f = reducao_do_calco(ts)
    return (Passo("calços, ts", ts, "mm"), Passo("1 − 0,0154·(ts − 6,3)", f, "", "6.5.7.2")) if f < 1 else ()


def contato_usinado(f: float, a: float, fy: float) -> Conferencia:
    """6.6.2: Fc,Rd = 1,8·A·fy/γa2 entre pontas usinadas, com `a` em mm², a área centrada na força, e o menor `fy` das duas."""
    return Conferencia("Contato entre as pontas", "6.6.2", f, 1.8 * a * fy / GAMA_A2 / 1e3, passos=(Passo("A", a, "mm²"), Passo("fy", fy, "MPa"), Passo("γa2", GAMA_A2)))


def fator_da_pega(pega: float, d: float) -> float:
    """6.3.7: o corte resistente perde 1 % a cada 1,5 mm de pega além de 5·db, salvo no parafuso protendido. Em proporção, sem esperar o 1,5 mm inteiro."""
    return max(0.0, 1.0 - 0.01 * max(0.0, pega - 5 * d) / 1.5)


def corte(fv: float, d: float, c: ClasseParafuso, planos: int = 1, rosca_no_plano: bool = True, pega: float = 0.0, calco: float = 0.0) -> Conferencia:
    """6.3.3.2: Fv,Rd = α·Ab·fub/γa2 por plano de corte; α = 0,4 com a rosca no plano e no parafuso comum, e 0,5 fora dela (D-4142). `fv` é a força de um
    plano quando `planos` é 1. `pega`: mm, a do parafuso sem protensão. `calco`: mm, os calços soltos que ele atravessa."""
    alfa, ab, k = 0.4 if rosca_no_plano or c.fub < 700 else 0.5, area_bruta(d), fator_da_pega(pega, d)
    return Conferencia("Cisalhamento no parafuso", "6.3.3.2", fv, k * planos * alfa * ab * c.fub / GAMA_A2 / 1e3 * reducao_do_calco(calco), passos=(
        Passo("db", d, "mm"), Passo("Ab", ab, "mm²"), Passo("α", alfa), Passo("fub", c.fub, "MPa"), Passo("γa2", GAMA_A2),
        *((Passo("pega", pega, "mm"), Passo("redução pela pega", k, "", "6.3.7")) if k < 1 else ()), *_do_calco(calco)))


def combinados(ft: float, fv: float, d: float, c: ClasseParafuso, rosca_no_plano: bool = True, pega: float = 0.0, calco: float = 0.0) -> Conferencia:
    """6.3.3.4: (Ft/Ft,Rd)² + (Fv/Fv,Rd)² ≤ 1."""
    t, v = tracao(ft, d, c), corte(fv, d, c, 1, rosca_no_plano, pega, calco)
    return Conferencia("Tração e cisalhamento combinados", "6.3.3.4", t.aproveitamento ** 2 + v.aproveitamento ** 2, 1.0, "", passos=(
        Passo("Ft,Sd", ft, "kN"), Passo("Ft,Rd", t.rd, "kN"), Passo("Fv,Sd", fv, "kN"), Passo("Fv,Rd", v.rd, "kN")))


def contato(fc: float, lf: float, d: float, t: float, fu: float, calco: float = 0.0) -> Conferencia:
    """6.3.3.3: Fc,Rd = min(1,2·lf·t·fu; 2,4·db·t·fu)/γa2, furo-padrão com a deformação limitada. `lf` é a distância livre, na direção da
    força, da borda do furo à borda da chapa ou do furo vizinho."""
    rd = min(1.2 * max(lf, 0.0) * t * fu, 2.4 * d * t * fu) / GAMA_A2 / 1e3 * reducao_do_calco(calco)
    return Conferencia("Pressão de contato no furo", "6.3.3.3", fc, rd, passos=(
        Passo("lf", lf, "mm"), Passo("db", d, "mm"), Passo("t", t, "mm"), Passo("fu", fu, "MPa"), Passo("γa2", GAMA_A2), *_do_calco(calco)))


# 6.8.4.1, Tabela 19: protensão mínima (kN) dos parafusos ASTM, por diâmetro em mm: A325 e A490
PROTENSAO = {12.7: (53, 67), 15.9: (85, 106), 16.0: (91, 114), 19.05: (125, 157), 20.0: (142, 178), 22.0: (176, 221), 22.2: (173, 217), 24.0: (205, 257),
             25.4: (227, 285), 27.0: (267, 334), 28.6: (286, 358), 30.0: (326, 408), 31.8: (363, 455), 34.9: (433, 542), 36.0: (475, 595), 38.1: (527, 660)}
ATRITO = {"Classe A: laminada, limpa, sem pintura": 0.30, "Classe B: jateada, sem pintura": 0.50, "Galvanizada a quente": 0.20}       # μ, 6.3.4.3


def protensao_de(c: ClasseParafuso) -> str:
    """A classe ASTM cuja coluna da tabela vale para o parafuso; vazio se ele não vai por atrito."""
    nome = c.protensao if c.nome in _PROPRIAS else c.nome
    return next((x for x in ("ASTM A325", "ASTM A490") if nome.startswith(x)), "")


def protensao(d: float, c: ClasseParafuso) -> float:
    """FTb, kN; `ValueError` para parafuso que a tabela não traz."""
    if d not in PROTENSAO or not protensao_de(c):
        raise ValueError(f"não há protensão tabelada para o parafuso {c.nome} de {d:.1f} mm: use ASTM A325 ou A490".replace(".", ","))
    return float(PROTENSAO[d][protensao_de(c) == "ASTM A490"])


def deslizamento(fv: float, ft: float, d: float, c: ClasseParafuso, mu: float) -> Conferencia:
    """6.3.4.4: furo-padrão, um plano, deslizamento como estado-limite de serviço. As forças de serviço são 70 % das de cálculo, `fv` e `ft`."""
    ftb = protensao(d, c)
    rk = 0.80 * mu * ftb * max(0.0, 1 - 0.7 * ft / (0.80 * ftb))
    return Conferencia("Deslizamento em serviço", "6.3.4.4", 0.7 * fv, rk, passos=(
        Passo("FTb", ftb, "kN"), Passo("μ", mu), Passo("Ft,Sk", 0.7 * ft, "kN")))


def espacamento_minimo(s: float, d: float) -> Conferencia:
    """6.3.9: 2,7·db entre centros."""
    return Conferencia("Espaçamento mínimo entre furos", "6.3.9", s, 2.7 * d, "mm", False)


def espacamento_maximo(s: float, t: float, sujeito_a_corrosao: bool = False) -> Conferencia:
    """6.3.10: 24·t ≤ 300 mm; 14·t ≤ 180 mm em aço resistente à corrosão sem pintura."""
    return Conferencia("Espaçamento máximo entre furos", "6.3.10", s, min(14 * t, 180.0) if sujeito_a_corrosao else min(24 * t, 300.0), "mm",
                       passos=(Passo("t", t, "mm"),))


_BORDA = ((12.7, 19.0), (16.0, 22.0), (19.05, 25.0), (20.0, 26.0), (22.2, 28.0), (24.0, 30.0), (25.4, 32.0), (27.0, 34.0), (28.6, 38.0),
          (30.0, 38.0), (31.8, 41.0))


def borda_minima(d: float) -> float:
    """6.3.11, Tabela 16: furo-padrão; mm."""
    for dm, e in _BORDA:
        if d <= dm + 1e-6:
            return e
    return 1.25 * d


def distancia_a_borda(e: float, d: float) -> Conferencia:
    return Conferencia("Distância mínima do furo à borda", "6.3.11", e, borda_minima(d), "mm", False, (Passo("db", d, "mm"),))


def distancia_maxima_a_borda(e: float, t: float) -> Conferencia:
    """6.3.12: 12·t ≤ 150 mm."""
    return Conferencia("Distância máxima do furo à borda", "6.3.12", e, min(12 * t, 150.0), "mm", passos=(Passo("t", t, "mm"),))


def rasgamento_em_bloco(f: float, agv: float, anv: float, ant: float, fy: float, fu: float, cts: float = 1.0) -> Conferencia:
    """6.5.6: Fr,Rd = min(0,6·fu·Anv; 0,6·fy·Agv)/γa2 + Cts·fu·Ant/γa2. Áreas em mm²."""
    rd = (min(0.6 * fu * anv, 0.6 * fy * agv) + cts * fu * ant) / GAMA_A2 / 1e3
    return Conferencia("Rasgamento em bloco", "6.5.6", f, rd, passos=(
        Passo("Agv", agv, "mm²"), Passo("Anv", anv, "mm²"), Passo("Ant", ant, "mm²"), Passo("Cts", cts), Passo("fy", fy, "MPa"), Passo("fu", fu, "MPa")))


# ------------------------------------------------------------------------------------------------ solda de filete
def filete(f: float, comprimento: float, garganta: float, teta: float, fw: float, na_parede_do_tubo: bool = False) -> Conferencia:
    """6.2.5: Fw,Rd = 0,6·fw·Aw·(1 + 0,5·sen^1,5 θ)/γw2; θ, em graus, é o ângulo da força com o eixo da solda. Na parede de um tubo carregada de frente, a
    NBR 16239 (6.1.5.5) não aceita o ganho com o ângulo."""
    aw, k = comprimento * garganta, 1.0 if na_parede_do_tubo else 1 + 0.5 * abs(math.sin(math.radians(teta))) ** 1.5
    return Conferencia("Solda de filete", "6.2.5", f, 0.6 * fw * aw * k / GAMA_W2 / 1e3, passos=(
        Passo("lw", comprimento, "mm"), Passo("a", garganta, "mm"), Passo("Aw", aw, "mm²"), Passo("θ", teta, "°"), Passo("fw", fw, "MPa"),
        Passo("γw2", GAMA_W2)))


def perna_minima(t_menor: float) -> float:
    """6.2.6.2.1, Tabela 10, pela menor espessura do metal-base; mm."""
    return 3.0 if t_menor <= 6.35 else 5.0 if t_menor <= 12.5 else 6.0 if t_menor <= 19.0 else 8.0


ALEM_DO_RASGO = 10.0                                        # mm, do fim da chapa ao fundo do rasgo do tubo


def borda_do_tubo(perna: float) -> float:
    """mm, quanto a chapa passa de cada lado do tubo, para o filete caber (D-3520)."""
    return max(15.0, 5.0 * math.ceil((perna + 5.0) / 5 - 1e-9))


def perna_maxima_na_borda(t: float) -> float:
    """6.2.6.2.2: solda ao longo da borda de uma chapa sobreposta; mm."""
    return t if t < 6.35 else t - 1.5


def conferir_perna(perna: float, t_menor: float) -> Conferencia:
    return Conferencia("Perna mínima do filete", "6.2.6.2.1", perna, perna_minima(t_menor), "mm", False, (Passo("t", t_menor, "mm"),))


def perna_maxima(perna: float, t_borda: float) -> Conferencia:
    return Conferencia("Perna máxima do filete", "6.2.6.2.2", perna, perna_maxima_na_borda(t_borda), "mm", passos=(Passo("t", t_borda, "mm"),))
