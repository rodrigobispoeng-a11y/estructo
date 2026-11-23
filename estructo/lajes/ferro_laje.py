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
