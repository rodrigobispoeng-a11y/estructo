"""Janela «Dados de armadura de flexão» do ferro de laje (pedido do Eng. Rodrigo, 22/11/2026, como a do TQS). Sem Qt.

O ferro da planta de lajes (`aplicacoes.laje_desenho._ferro`) é o trecho reto com as dobras rebatidas na planta,
perpendiculares a ele, e a faixa de distribuição [início, fim, s, quantidade] cruzando-o. Aqui:
- `dados(ferro)` lê o trecho reto, as dobras de cada ponta (a 1ª perpendicular ao reto e a 2ª, «dobra dupla», paralela a
  ele, voltando para dentro), bitola, quantidade, espaçamento e as opções;
- `campos(ferro, dados)` refaz o eixo e devolve os campos para o comando `editar_ferro` (um desfazer);
- quantidade e espaçamento pela regra da faixa das lajes (`lajes.armacao`, D-141): a 1ª e a última barra a s/2 das
  faces, n = teto((L − s)/s) + 1 com L a largura da faixa; o inverso dá s = L/n, arredondado para baixo a 0,5 cm.
Medidas em cm pelo eixo do desenho (m do modelo × 100).
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class DadosFerroLaje:
    reto_cm: float
    dobra_e_cm: float = 0.0
    dobra_d_cm: float = 0.0
    dobra2_e_cm: float = 0.0
    dobra2_d_cm: float = 0.0
    quantidade: int = 1
    grupos: int = 1
    bitola: float = 8.0
    espacamento_cm: float = 0.0          # 0 = sem faixa
    nervura: bool = False
    dobra_suspensao: bool = False
    cotar_faixa: bool = True
    cotar_ponta: bool = False
    comprimento_variavel: bool = False
    alternancia: float = 0.0
    texto_adicional: str = ""

    @property
    def comprimento_total_cm(self) -> float:
        return self.reto_cm + self.dobra_e_cm + self.dobra_d_cm + self.dobra2_e_cm + self.dobra2_d_cm

    def descricao(self) -> str:
        """O resumo do TQS embaixo da janela («Dobra dupla à esquerda»...)."""
        partes = []
        for lado, d1, d2 in (("esquerda", self.dobra_e_cm, self.dobra2_e_cm), ("direita", self.dobra_d_cm,
                                                                                self.dobra2_d_cm)):
            if d1 > 0 and d2 > 0:
                partes.append(f"Dobra dupla à {lado}")
            elif d1 > 0:
                partes.append(f"Dobra à {lado}")
        return "; ".join(partes) or "Ferro reto"


def _reto(pts) -> int:
    return max(range(len(pts) - 1), key=lambda i: math.dist(pts[i], pts[i + 1]))


def dados(f) -> DadosFerroLaje:
    pts = [tuple(map(float, p)) for p in f.pontos]
    i = _reto(pts)
    cm = lambda a, b: round(math.dist(a, b) * 100, 1)        # noqa: E731
    d = DadosFerroLaje(reto_cm=cm(pts[i], pts[i + 1]))
    if i >= 1:
        d.dobra_e_cm = cm(pts[i - 1], pts[i])
    if i >= 2:
        d.dobra2_e_cm = cm(pts[i - 2], pts[i - 1])
    if i + 2 < len(pts):
        d.dobra_d_cm = cm(pts[i + 1], pts[i + 2])
    if i + 3 < len(pts):
        d.dobra2_d_cm = cm(pts[i + 2], pts[i + 3])
    d.bitola = float(f.bitola)
    if f.faixa:
        d.espacamento_cm = round(float(f.faixa[2]) * 100, 2)
        d.quantidade = int(f.faixa[3]) if len(f.faixa) > 3 else quantidade_na_faixa(f.faixa, f.faixa[2])
    else:
        d.quantidade = int(f.quantidade)
    d.grupos = int(getattr(f, "grupos", 1) or 1)
    d.nervura, d.dobra_suspensao = bool(f.nervura), bool(f.dobra_suspensao)
    d.cotar_faixa, d.cotar_ponta = bool(f.faixa_desenhada), bool(f.cotar_ponta)
    d.comprimento_variavel, d.alternancia = bool(f.comprimento_variavel), float(f.alternancia)
    d.texto_adicional = f.texto_adicional or ""
    return d


def largura_da_faixa(faixa) -> float:
    return math.dist(tuple(faixa[0]), tuple(faixa[1]))


def quantidade_na_faixa(faixa, s: float) -> int:
    """n = teto((L − s)/s) + 1 (barras a s/2 das faces; `distribuicao.quantidade`)."""
    from estructo.desenho import distribuicao as ds
    return ds.quantidade(max(largura_da_faixa(faixa) - s, 0.0), s)


def espacamento_na_faixa(faixa, n: int) -> float:
    """O s (m) que cabe n barras na faixa: s = L/n, para baixo a 0,5 cm."""
    if n < 1:
        raise ValueError("quantidade deve ser ao menos 1")
    return math.floor(largura_da_faixa(faixa) / n * 200 + 1e-9) / 200


def campos(f, d: DadosFerroLaje) -> dict:
    """Os campos novos do ferro para `editar_ferro`: o eixo refeito com o reto e as dobras de `d` (o lado das dobras é
    o das atuais; sem dobra, à esquerda do sentido do reto, o U da positiva no TQS), bitola, faixa e opções."""
    if d.reto_cm <= 0:
        raise ValueError("o trecho reto deve ter comprimento")
    if min(d.dobra_e_cm, d.dobra_d_cm, d.dobra2_e_cm, d.dobra2_d_cm) < 0:
        raise ValueError("dobras não podem ser negativas")
    if (d.dobra2_e_cm > 0 and d.dobra_e_cm <= 0) or (d.dobra2_d_cm > 0 and d.dobra_d_cm <= 0):
        raise ValueError("a dobra dupla precisa da primeira dobra")
    pts = [tuple(map(float, p)) for p in f.pontos]
    i = _reto(pts)
    a, b = pts[i], pts[i + 1]
    L = math.dist(a, b)
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (-u[1], u[0])                                   # à esquerda do sentido do reto
    for k, ponta in ((i - 1, a), (i + 2, b)):           # o lado das dobras que o ferro já tem
        if 0 <= k < len(pts):
            q = pts[k]
            if (q[0] - ponta[0]) * n[0] + (q[1] - ponta[1]) * n[1] < 0:
                n = (-n[0], -n[1])
            break
    meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    r = d.reto_cm / 100
    a = (meio[0] - u[0] * r / 2, meio[1] - u[1] * r / 2)          # o reto novo centrado no antigo
    b = (meio[0] + u[0] * r / 2, meio[1] + u[1] * r / 2)
    mais = lambda p, v, k: (p[0] + v[0] * k, p[1] + v[1] * k)       # noqa: E731
    novo = [a, b]
    if d.dobra_e_cm > 0:
        pe = mais(a, n, d.dobra_e_cm / 100)
        novo.insert(0, pe)
        if d.dobra2_e_cm > 0:
            novo.insert(0, mais(pe, u, d.dobra2_e_cm / 100))
    if d.dobra_d_cm > 0:
        pd = mais(b, n, d.dobra_d_cm / 100)
        novo.append(pd)
        if d.dobra2_d_cm > 0:
            novo.append(mais(pd, u, -d.dobra2_d_cm / 100))
    saida = {"pontos": novo, "bitola": float(d.bitola), "nervura": d.nervura, "dobra_suspensao": d.dobra_suspensao,
             "faixa_desenhada": d.cotar_faixa, "cotar_ponta": d.cotar_ponta,
             "comprimento_variavel": d.comprimento_variavel, "alternancia": float(d.alternancia),
             "texto_adicional": d.texto_adicional.strip(), "grupos": max(1, int(d.grupos)),
             "comprimento_cm": int(math.ceil(d.comprimento_total_cm - 1e-9))}
    if f.faixa:
        if d.espacamento_cm <= 0:
            raise ValueError("espaçamento deve ser positivo")
        saida["faixa"] = [list(f.faixa[0]), list(f.faixa[1]), d.espacamento_cm / 100, int(d.quantidade)]
    else:
        saida["quantidade"] = max(1, int(d.quantidade))
    return saida


# --- dividir e unir barras da planta (pedido do Eng. Rodrigo, 22/11/2026: as ferramentas de armadura do editor) -------
def traspasse_padrao_m(bitola_mm: float) -> float:
    """O traspasse da divisão: 40φ (tabela do escritório, D-422), para cima a 5 cm. Hipótese da D-517."""
    return math.ceil(40 * bitola_mm / 10 / 5 - 1e-9) * 5 / 100


def _comprimento_cm(pts) -> int:
    return int(math.ceil(sum(math.dist(a, b) for a, b in zip(pts, pts[1:])) * 100 - 1e-6))


def _faixa_no_trecho(faixa, a, b):
    """A faixa de distribuição levada para cruzar o trecho reto a–b: fica onde está se já cruza; senão, a 1/4 dele."""
    if not faixa:
        return faixa
    L = math.dist(a, b)
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    p0 = tuple(faixa[0])
    t = (p0[0] - a[0]) * u[0] + (p0[1] - a[1]) * u[1]
    if -1e-9 <= t <= L + 1e-9:
        return [list(faixa[0]), list(faixa[1]), *faixa[2:]]
    d = 0.25 * L - t                                    # a linha da faixa anda ao longo do reto
    return [[faixa[0][0] + u[0] * d, faixa[0][1] + u[1] * d], [faixa[1][0] + u[0] * d, faixa[1][1] + u[1] * d],
            *faixa[2:]]


def _limpo(f, pontos, **mais):
    from dataclasses import replace as rp
    return rp(f, pontos=pontos, comprimento_cm=_comprimento_cm(pontos), meio_chamada=None, meio_reta=None,
              vao_chamada=None, chamada=None, ganchos_no_eixo=False, pontas_gancho=[0, 0], **mais)


def dividir(f, ponto, traspasse_m: float, marca_nova: int):
    """Divide o ferro no ponto do trecho reto (projetado nele): o da esquerda vai até ponto + traspasse/2 com a dobra
    dele, o da direita começa em ponto − traspasse/2 com a outra dobra (as duas barras se sobrepõem no traspasse). O da
    direita leva `marca_nova` (a Renumerar acerta depois)."""
    pts = [tuple(map(float, p)) for p in f.pontos]
    i = _reto(pts)
    a, b = pts[i], pts[i + 1]
    L = math.dist(a, b)
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    t = (ponto[0] - a[0]) * u[0] + (ponto[1] - a[1]) * u[1]
    meio = traspasse_m / 2
    if t - meio <= 1e-6 or t + meio >= L - 1e-6:
        raise ValueError("o ponto da divisão (com o traspasse) precisa ficar dentro do trecho reto")
    fim_e = (a[0] + u[0] * (t + meio), a[1] + u[1] * (t + meio))
    ini_d = (a[0] + u[0] * (t - meio), a[1] + u[1] * (t - meio))
    esq = pts[:i + 1] + [fim_e]
    dir_ = [ini_d] + pts[i + 1:]
    return (_limpo(f, esq, faixa=_faixa_no_trecho(f.faixa, a, fim_e)),
            _limpo(f, dir_, marca=marca_nova, faixa=_faixa_no_trecho(f.faixa, ini_d, b)))


def unir(fa, fb):
    """Une dois ferros alinhados num só: do início do reto de um ao fim do reto do outro, com a dobra de fora de cada
    ponta; fica a marca, a faixa e as opções do primeiro e a maior bitola."""
    pa, pb = [tuple(map(float, p)) for p in fa.pontos], [tuple(map(float, p)) for p in fb.pontos]
    ia, ib = _reto(pa), _reto(pb)
    a0, a1 = pa[ia], pa[ia + 1]
    L = math.dist(a0, a1)
    u = ((a1[0] - a0[0]) / L, (a1[1] - a0[1]) / L)
    fora = lambda p: abs((p[0] - a0[0]) * u[1] - (p[1] - a0[1]) * u[0])       # noqa: E731
    if fora(pb[ib]) > 1e-4 or fora(pb[ib + 1]) > 1e-4:
        raise ValueError("os dois ferros precisam estar alinhados")
    t = lambda p: (p[0] - a0[0]) * u[0] + (p[1] - a0[1]) * u[1]            # noqa: E731
    pb_ord = pb if t(pb[ib]) <= t(pb[ib + 1]) else pb[::-1]
    ib = _reto(pb_ord)
    if t(pb_ord[ib]) >= t(a0):                       # fb à direita: a dobra esquerda de fa e a direita de fb
        novo = pa[:ia + 1] + pb_ord[ib + 1:]
    else:                                            # fb à esquerda
        novo = pb_ord[:ib + 1] + pa[ia + 1:]
    maior = fb if fb.bitola > fa.bitola else fa          # a bitola maior vem com o aço dela
    return _limpo(fa, novo, bitola=maior.bitola, aco=maior.aco)


# --- cota da ponta do ferro (D-516, 24/11/2026; TQS: Armaduras › Alterar dados › Cotagem da ponta do ferro) ---------
AFASTAMENTO_COTA_MM = 6.0          # mm de papel entre o ferro e a linha da cota da ponta


def ponta_mais_proxima(f, ponto):
    """A ponta do trecho reto do ferro mais perto de `ponto` e a direção do reto (unitária, de dentro para a ponta)."""
    pts = [tuple(map(float, p)) for p in f.pontos]
    i = _reto(pts)
    a, b = pts[i], pts[i + 1]
    L = math.dist(a, b)
    if math.dist(a, ponto) <= math.dist(b, ponto):
        return a, ((a[0] - b[0]) / L, (a[1] - b[1]) / L)
    return b, ((b[0] - a[0]) / L, (b[1] - a[1]) / L)


def cota_da_ponta(f, ponto_no_ferro, referencia, escala: int):
    """A cota alinhada da ponta do trecho reto (a mais perto do clique) até a referência (a face do apoio, um eixo),
    medida na direção do reto: o segundo ponto é a projeção da referência na linha do ferro. A linha da cota fica
    `AFASTAMENTO_COTA_MM` ao lado do ferro, do lado da referência. ValueError se a referência cai na ponta."""
    from estructo.modelo.elementos import DesenhoPlanta
    p, u = ponta_mais_proxima(f, ponto_no_ferro)
    t = (referencia[0] - p[0]) * u[0] + (referencia[1] - p[1]) * u[1]
    if abs(t) < 1e-4:
        raise ValueError("a referência está na ponta do ferro")
    q = (p[0] + u[0] * t, p[1] + u[1] * t)
    n = (-u[1], u[0])
    lado = (referencia[0] - p[0]) * n[0] + (referencia[1] - p[1]) * n[1]
    if lado < 0:
        n = (-n[0], -n[1])
    d = AFASTAMENTO_COTA_MM / 1000 * escala
    meio = ((p[0] + q[0]) / 2 + n[0] * d, (p[1] + q[1]) / 2 + n[1] * d)
    return DesenhoPlanta(tipo="Cota alinhada", pontos=[p, q, meio])
