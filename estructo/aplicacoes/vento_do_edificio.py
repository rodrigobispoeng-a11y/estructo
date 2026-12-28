"""VN.6: a calculadora de vento e o edifício metálico aberto (D-4092). Sem Qt; kN, m, graus.

`dados_do_edificio` monta a entrada da calculadora com o telhado lido das terças e a aba Vento; `vento_novo` leva de volta os dados de vento. As forças não vão
prontas: o edifício as recalcula com a geometria lançada, das terças e paredes aos pórticos (`estructo.analitico.vento_cobertura`)."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.analitico import vento_cobertura as vcb
from estructo.cargas import calculadora_vento as cv
from estructo.cargas import vento_cobertura as vc
from estructo.modelo import barras_metalicas as bm
from estructo.modelo.conjuntos_metalicos import pilares_trelicados
from estructo.modelo.vento import Vento, validar_vento

TIPOS = {vc.DUAS_AGUAS: cv.DUAS_AGUAS, vc.UMA_AGUA: cv.UMA_AGUA, vc.EM_ARCO: cv.ARCO}
CPIS = {(0.0, -0.3): cv.QUATRO, (0.0, -0.2): cv.ESTANQUE}
ORIGEM = "calculadora de vento"
MESMA_LINHA = 0.05                                       # m: pilares na mesma fila


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",").replace("-", "−")


def _maior_vao(posicoes, padrao: float) -> float:
    ordem = sorted(posicoes)
    return max([b - a for a, b in zip(ordem, ordem[1:]) if b - a > MESMA_LINHA], default=padrao)


def _entre_tercas(edificio, c, padrao: float) -> float:
    """m: a maior distância entre terças vizinhas, medida no pano."""
    dele = {p.terca_id for p in c.panos}
    linhas = sorted(((b.inicio[0] + b.fim[0]) / 2 * c.v[0] + (b.inicio[1] + b.fim[1]) / 2 * c.v[1], (b.inicio[2] + b.fim[2]) / 2)
                    for b in edificio.barras_metalicas if b.id in dele)
    return max((math.dist(a, b) for a, b in zip(linhas, linhas[1:]) if b[0] - a[0] > MESMA_LINHA), default=padrao)


def _com_vento(d: cv.DadosVento, v: Vento) -> tuple[cv.DadosVento, list[str]]:
    avisos = []
    relevo = cv.VALE if abs(v.s1 - 0.9) < 1e-9 else cv.PLANO
    if v.s1 > 1.0 or v.s1 < 1.0 and relevo == cv.PLANO:
        avisos.append(f"O S1 do edifício é {_n(v.s1)}; escolha o relevo, porque a calculadora abriu com terreno plano.")
    if not v.informado:
        avisos.append("O edifício está sem V0; vale o da calculadora.")
    aberturas = CPIS.get((round(v.cpi_max, 2), round(v.cpi_min, 2)), cv.DIGITADO)
    return replace(d, v0=v.v0 if v.informado else d.v0, relevo=relevo, categoria=v.categoria, classe=v.classe, s3=v.s3, aberturas=aberturas,
                   cpi_max=v.cpi_max, cpi_min=v.cpi_min), avisos


def dados_do_edificio(edificio) -> tuple[cv.DadosVento, str, list[str]]:
    """(a entrada, o que foi lido, avisos). Sem telhado lido, só o vento."""
    d, avisos = _com_vento(cv.DadosVento(nome=edificio.nome), edificio.vento)
    achadas, motivos = vcb.coberturas(edificio)
    if not achadas:
        return d, "", [*(motivos or ["Sem terças lançadas: digite as dimensões."]), *avisos]
    c = max(achadas, key=lambda c: (c.t1 - c.t0) * (c.s1 - c.s0))
    if len(achadas) > 1:
        avisos.append(f"O edifício tem {len(achadas)} telhados; veio o maior.")
    t0, t1, s0, s1 = c.paredes or (c.t0, c.t1, c.s0, c.s1)          # a largura da norma é entre paredes
    if c.forma == vc.EM_ARCO:                                       # a flecha e o vão da Tabela 15 são os do arco inteiro
        s0, s1 = c.s0, c.s1
    beiral = max(t0 - c.t0, c.t1 - t1, s0 - c.s0, c.s1 - s1)
    if beiral > 0.05:
        avisos.append(f"Os beirais, de até {_n(beiral)} m, ficam fora da calculadora; o cálculo do edifício os considera.")
    if c.forma == vc.DUAS_AGUAS and abs(c.inclinacoes[0] - c.inclinacoes[1]) > 1.0:
        avisos.append("As duas águas têm inclinações diferentes; a calculadora usa a maior nas duas.")
    tg, altura = math.tan(math.radians(c.theta)), c.h               # c.h vai à ponta do beiral; a calculadora mede na parede
    if c.forma == vc.DUAS_AGUAS:
        altura = max(altura, c.z - tg * (s1 - s0) / 2)
    elif c.forma == vc.UMA_AGUA:
        altura += tg * max(0.0, s0 - c.s0 if c.sobe > 0 else c.s1 - s1)
    pontos = [(p.x, p.y) for p in edificio.pilares]
    pontos += [min(b.inicio, b.fim, key=lambda p: p[2])[:2] for b in edificio.barras_metalicas if b.funcao == bm.PILAR]
    for q in pilares_trelicados(edificio)[0]:                       # de eixo a eixo: um ponto por pilar, no centro dos banzos
        pontos.append(tuple(sum(b.inicio[k] for b in q.banzos) / len(q.banzos) for k in (0, 1)))
    porticos = _maior_vao((t for t in (x * c.u[0] + y * c.u[1] for x, y in pontos) if t0 - 0.1 <= t <= t1 + 0.1), 0.0)
    if not porticos:
        avisos.append(f"Sem pilares para medir a distância entre pórticos; ficou {_n(d.entre_porticos)} m.")
    d = replace(d, tipo=TIPOS[c.forma], comprimento=round(t1 - t0, 2), largura=round(s1 - s0, 2), altura=round(altura, 2), inclinacao=round(c.theta, 1),
                flecha=round(c.flecha, 2) if c.forma == vc.EM_ARCO else d.flecha,
                entre_porticos=round(porticos or d.entre_porticos, 2),
                entre_tercas=round(_entre_tercas(edificio, c, d.entre_tercas), 2))
    return d, c.nome, avisos


@dataclass(frozen=True)
class Mudanca:
    campo: str
    antes: str
    depois: str


def _s1_maior(d: cv.DadosVento) -> float:
    """O edifício tem um S1 só; no talude e no morro, o maior ao longo da altura."""
    return max(cv.s1(d, d.altura_total * k / cv.FATIAS) for k in range(cv.FATIAS + 1))


def vento_novo(atual: Vento, r: cv.ResultadoVento) -> tuple[Vento, list[Mudanca], list[str]]:
    """O vento do edifício com os dados da calculadora, o que muda e os avisos."""
    d, avisos = r.dados, []
    s1 = _s1_maior(d)
    if d.relevo == cv.PLANO and atual.s1 > 1.0:
        s1 = atual.s1
        avisos.append(f"O S1 do edifício continua {_n(s1)}: a calculadora está com terreno plano.")
    elif d.relevo in (cv.TALUDE, cv.MORRO):
        avisos.append("O edifício tem um S1 só: vai o maior ao longo da altura, a favor da segurança.")
    novo = replace(atual, v0=d.v0, s1=round(s1, 3), categoria=d.categoria, s3=round(d.fator_s3, 3))
    if d.tipo in cv.FECHADAS:
        cpis = [c for i in r.incidencias for c in i.cpis]
        novo.classe = min(i.velocidade.classe for i in r.incidencias)              # um só no edifício: a de maior S2
        novo.cpi_max, novo.cpi_min = round(max(cpis), 2), round(min(cpis), 2)
        if len({i.velocidade.classe for i in r.incidencias}) > 1:
            avisos.append(f"A classe muda com a direção do vento; vai a {novo.classe}, de maior S2.")
        if len({i.cpis for i in r.incidencias}) > 1:
            avisos.append("O cpi muda com a direção do vento; vão o maior e o menor de todas, a favor da segurança.")
        if not (novo.cobertura and novo.paredes):
            avisos.append("O vento no telhado ou nas paredes está desligado em Dados do edifício, aba Vento.")
        if d.tipo not in TIPOS.values():
            avisos.append("O edifício só calcula telhados de uma e de duas águas e em arco; neste tipo, o telhado fica sem vento.")
        if d.tipo in cv.COM_PLATIBANDA and d.platibanda > 0.0:
            avisos.append("A platibanda não vai para o edifício, que calcula o telhado sem ela.")
    else:
        avisos.append("Este tipo não é de edificação fechada: a classe e a pressão interna do edifício não mudam.")
    if any(c.ca is not None for c in atual.casos):
        avisos.append("Há Ca digitado nos casos de vento do edifício; ele continua valendo.")
    for campo, passo in (("v0", 0.1), ("s1", 0.01), ("s3", 0.01), ("cpi_max", 0.01), ("cpi_min", 0.01)):
        if abs(getattr(novo, campo) - getattr(atual, campo)) <= 0.51 * passo:       # só o arredondamento do campo da tela: não é mudança
            setattr(novo, campo, getattr(atual, campo))
    novo.origem_v0 = atual.origem_v0 if novo.v0 == atual.v0 else ORIGEM
    if erros := validar_vento(novo):
        raise ValueError("O edifício não aceita estes dados: " + " ".join(texto for _campo, texto in erros).rstrip("."))
    campos = (("V0", "v0", 1, " m/s"), ("S1", "s1", 2, ""), ("Categoria do terreno", "categoria", None, ""), ("Classe", "classe", None, ""), ("S3", "s3", 2, ""),
              ("cpi maior", "cpi_max", 2, ""), ("cpi menor", "cpi_min", 2, ""))

    def texto(v: Vento, chave: str, casas, unidade: str) -> str:
        valor = getattr(v, chave)
        return valor if casas is None else "não informado" if chave == "v0" and not v.informado else _n(valor, casas) + unidade
    mudancas = [Mudanca(nome, texto(atual, k, casas, un), texto(novo, k, casas, un)) for nome, k, casas, un in campos if getattr(atual, k) != getattr(novo, k)]
    return novo, mudancas, avisos
