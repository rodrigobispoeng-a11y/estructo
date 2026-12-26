"""PRE.12 (D-3622): a extremidade de viga pré-moldada fora do modelo, com dente Gerber ou apoiada sem recorte (NBR 9062:2017, 7.3 a 7.5).
Sem Qt.

A conta é a da viga do modelo (`vigas.ponta_pre_moldada`, D-2821 e D-2823). Aqui ficam a entrada da calculadora, as verificações e os avisos.
Unidades: m, kN, MPa e cm² de aço."""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.concreto.consolo import Verificacao, texto
from estructo.desenho.barra import pino_minimo
from estructo.vigas import ponta_pre_moldada as pt

BITOLAS_BARRAS = (10.0, 12.5, 16.0, 20.0, 25.0, 32.0)
PECAS = {"costura": "Costura horizontal", "tirante": "Tirante", "adicionais": "Laços na ponta de baixo", "estribos": "Estribos do dente",
         "suspensao": "Suspensão"}


@dataclass(frozen=True)
class DadosDente:
    nome: str = "V1"
    b: float = 0.30
    h: float = 0.70
    dente: tuple[float, float] | None = (0.25, 0.35)        # (comprimento, altura desde o topo); None = apoio sem recorte
    reacao: float = 150.0                    # kN, de cálculo, sem γn
    fracao_h: float = 0.20                   # Hd/Vd
    fck: float = 40.0
    cobrimento: float = 0.025
    estribo_mm: float = 5.0                  # da viga, por fora dos laços
    barras: tuple[int, float] = (3, 16.0)    # as de baixo que chegam à ponta
    al_d: float = 1.0                        # aℓ/d da viga; 1 é o maior valor (NBR 6118, 17.4.2.2)
    asw: float = 0.0                         # cm²/m dos estribos do cortante junto do apoio
    gama_n: float = 1.2
    s_dente: float = 0.05
    pela_norma: bool = False

    @property
    def d_viga(self) -> float:
        return self.h - self.cobrimento - (self.estribo_mm + self.barras[1] / 2.0) / 1000.0

    @property
    def rebaixo(self) -> float:
        return self.h - self.dente[1] if self.dente else 0.0


@dataclass(frozen=True)
class ResultadoDente:
    dados: DadosDente
    ponta: pt.PontaArmada
    verificacoes: tuple[Verificacao, ...]
    avisos: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return all(v.ok for v in self.verificacoes)

    @property
    def pecas(self) -> dict:
        """As armaduras que a ponta tem, na ordem das posições do detalhe."""
        return {k: getattr(self.ponta, k) for k in PECAS if getattr(self.ponta, k) is not None}


def nome_da_peca(r: ResultadoDente, chave: str) -> str:
    return "Costura vertical" if chave == "estribos" and r.dados.dente is None else PECAS[chave]


def descricao(peca) -> str:
    """«2 laços ø12,5» ou «6 ø8 c/5»."""
    if isinstance(peca, pt.Laco):
        return f"{peca.camadas} laço{'s' if peca.camadas > 1 else ''} ø{texto(peca.phi)}"
    return f"{peca.quantidade} ø{texto(peca.phi)} c/{texto(peca.espacamento_cm)}"


def calcular(d: DadosDente) -> ResultadoDente:
    """ValueError com o motivo quando a ponta não fecha com a seção."""
    if d.reacao <= 0.0:
        raise ValueError("informe a reação de cálculo da viga no apoio")
    if d.d_viga < d.h / 2.0:
        raise ValueError("a altura da viga é pequena demais para o cobrimento e as barras de baixo")
    if d.dente is not None and not 0.0 < d.dente[1] < d.h:
        raise ValueError("a altura do dente deve ser menor que a da viga")
    estribo = d.estribo_mm
    while True:                              # os laços passam por dentro do estribo mais grosso da ponta, que pode ser o da suspensão
        p = pt.dimensionar(pt.DadosPonta(d.reacao, d.b, d.b, d.h, d.d_viga, d.dente, d.fck, d.cobrimento, estribo, d.gama_n, d.fracao_h,
                                         d.s_dente, d.al_d, d.barras, asw=d.asw, pela_norma=d.pela_norma))
        grosso = max(x.phi for x in (p.estribos, p.suspensao) if x is not None)
        if grosso <= estribo:
            break
        estribo = grosso
    r = ResultadoDente(d, p, (), ())
    lista = []
    if d.dente is not None:
        lista += [Verificacao("Distância da carga, a/d", p.a / p.d, 1.0, ""),
                  Verificacao("Biela do dente", p.tau_wd, p.tau_wu, "MPa")]
    ultimo = p.costura
    lista.append(Verificacao("Altura do laço de costura de cima", 100 * ultimo.y[-1] + ultimo.phi / 20.0, 100 * (d.h - d.cobrimento) - estribo / 10.0, "cm"))
    lista += [Verificacao(nome_da_peca(r, k), x.area, p.necessarias[k], "cm²", minimo=True) for k, x in r.pecas.items()]
    return ResultadoDente(d, p, tuple(lista), tuple(_avisos(r)))


def pino_do_laco(x: pt.Laco) -> float:
    """mm, o menor pino de dobra da bitola (NBR 6118, tabela 9.1)."""
    return pino_minimo(x.phi, "60A" if x.phi < 6.0 else "50A", "longitudinal") or 0.0


def _avisos(r: ResultadoDente) -> list[str]:
    d, p, saida = r.dados, r.ponta, []
    for k, x in r.pecas.items():
        if isinstance(x, pt.Laco) and 10 * x.largura_cm < pino_do_laco(x) + 2 * x.phi - 1e-9:
            preciso = math.ceil((pino_do_laco(x) + 2 * x.phi) / 10.0 - 1e-9)
            saida.append(f"{nome_da_peca(r, k)}: o laço ø{texto(x.phi)} tem {x.largura_cm} cm de largura, e a dobra com o pino mínimo pede {preciso} cm: "
                         "alargue a viga ou ancore as barras de outro modo.")
    norma = p.necessarias["tirante_norma"]
    if p.tirante.area < norma - 1e-9:
        adotado, norma = (f"{v:.2f}".replace(".", ",") for v in (p.tirante.area, norma))
        saida.append(f"Tirante de {adotado} cm², menor que os {norma} cm² da NBR 9062:2017 (7.4 e 7.5): para usar o da norma, marque "
                     "«Pontas pela NBR 9062» nos critérios.")
    if d.dente is None and d.asw <= 0.0:
        saida.append("Informe os estribos do cortante da viga junto do apoio: a costura vertical não pode ser menor que eles.")
    if d.dente is None and p.suspensao is None and not d.pela_norma:
        saida.append("A suspensão não cabe em um quarto da altura da viga: a ponta saiu pela NBR 9062, que não a pede sem recorte.")
    if d.fracao_h < 0.16:
        saida.append("Força horizontal menor que 0,16 da reação: só com PTFE entre a viga e o apoio (NBR 9062, 7.3.9).")
    return saida
