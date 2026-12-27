"""Chapas e parafusos lançados na vista de trabalho (MET.25). Sem Qt.

A chapa fica no plano da vista ou encostada na face da peça que está atrás ou na frente dele; se encosta numa peça, já nasce soldada nela.
Os furos, os parafusos e os chumbadores (AS.7d) se distribuem do mesmo jeito, perpendiculares à vista: a partir de um ponto, em um retângulo ou em volta
de um centro.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.vistas_trabalho import VistaTrabalho

NO_PLANO, FACE_DA_FRENTE, FACE_DE_TRAS = "Plano da vista", "Face da frente", "Face de trás"
FUROS, PARAFUSOS, CHUMBADORES = OBJETOS = "Furos", "Parafusos", "Chumbadores"
RETANGULAR, CANTO, NO_RETANGULO, CIRCULAR = ARRANJOS = "Por um ponto, no centro", "Por um ponto, no canto", "Em um retângulo", "Polar"
DIREITA_ACIMA, ESQUERDA_ACIMA, DIREITA_ABAIXO, ESQUERDA_ABAIXO = SENTIDOS = "Direita e acima", "Esquerda e acima", "Direita e abaixo", "Esquerda e abaixo"
PELA_BORDA, PELO_PASSO = MEDIDAS_DO_RETANGULO = "Distância à borda", "Distância entre eles"
TODAS, SO_A_DA_FRENTE = QUAIS_PECAS = "Todas as encostadas", "Só a da frente"
ONDE = (NO_PLANO, FACE_DA_FRENTE, FACE_DE_TRAS)
ALCANCE = 0.80                   # m, do plano da vista à face procurada


@dataclass(frozen=True)
class ValoresDaChapa:
    espessura: float = 9.5                           # mm
    aco: str = "ASTM A36"
    onde: str = NO_PLANO
    soldar: bool = True


@dataclass(frozen=True)
class ValoresDosParafusos:
    diametro: str = '3/4"'
    classe: str = "ASTM A325"
    linhas: int = 2
    colunas: int = 2
    passo_v: float = 0.070                           # m entre linhas
    passo_h: float = 0.070                           # m entre colunas
    onde: str = NO_PLANO
    arranjo: str = RETANGULAR
    quantidade: int = 6                              # AS.7b, no polar, como os três seguintes
    circulo: float | None = 0.200                    # m, o diâmetro que passa no centro deles; None: um segundo ponto do círculo
    inicio: float = 0.0                              # °, do primeiro, a partir da horizontal da vista
    abertura: float = 360.0                          # °, do primeiro ao último; 360, a volta inteira
    borda_v: float = 0.040                           # AS.7d: m, do canto ou dos lados do retângulo à primeira linha
    borda_h: float = 0.040                           # m, à primeira coluna
    sentido: str = DIREITA_ACIMA                     # do canto
    medida: str = PELA_BORDA                         # no retângulo, a dada; a outra é a que sobra
    objeto: str = PARAFUSOS
    furo: float = 0.0                                # mm; 0 = o padrão do parafuso
    pecas: str = TODAS                               # o que se fura
    tipo: str = ps.COM_PLACA                         # do chumbador
    embutimento: float = 300.0                       # mm, do chumbador
    graute: float = 0.0                              # mm, do chumbador
    inverter: bool = False                           # a cabeça do parafuso, ou o concreto do chumbador, do outro lado

    @property
    def pontos(self) -> int:
        """Quantos cliques a distribuição pede."""
        return 2 if self.arranjo == NO_RETANGULO or self.arranjo == CIRCULAR and self.circulo is None else 1

    @property
    def largura_do_furo(self) -> float:
        """mm"""
        from estructo.aco.fabricacao import PARAFUSOS as DA_TABELA
        return self.furo or DA_TABELA[self.diametro][1]


@dataclass(frozen=True)
class Lancado:
    diferenca: cm.Diferenca
    nome: str
    texto: str                                       # o que dizer a quem lançou
    ids: tuple[str, ...] = field(default=())


def retangulo(a, b) -> list[tuple[float, float]]:
    (x0, x1), (y0, y1) = sorted((a[0], b[0])), sorted((a[1], b[1]))
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _em_pontos(pontos) -> list[tuple[float, float]]:
    """Um ponto só também serve."""
    return [tuple(pontos)] if isinstance(pontos[0], (int, float)) else [tuple(p) for p in pontos]


def _no_lado(a: float, b: float, n: int, borda: float, passo: float, medida: str) -> list[float]:
    """As `n` posições entre os lados `a` e `b`, a partir da borda dada ou, no meio, com o passo dado."""
    a, b = min(a, b), max(a, b)
    if n == 1:
        return [(a + b) / 2]
    if medida == PELO_PASSO:
        borda = (b - a - (n - 1) * passo) / 2
    passo = (b - a - 2 * borda) / (n - 1)
    if passo < 1e-4 or borda < -1e-9:
        raise cm.ComandoRecusado(f"{n} não cabem em {1000 * (b - a):.0f} mm com essa distância")
    return [a + borda + k * passo for k in range(n)]


def grade(pontos, v: ValoresDosParafusos) -> list[tuple[float, float]]:
    """AS.7d: os lugares, no plano da vista. `pontos`: o centro ou o canto; no retângulo, dois cantos opostos; no polar sem diâmetro, o centro e um
    ponto do círculo, onde fica o primeiro."""
    x, y, *_z = (pontos := _em_pontos(pontos))[0]
    if v.arranjo == CIRCULAR:
        raio, inicio = (v.circulo or 0.0) / 2, math.radians(v.inicio)
        if v.circulo is None:
            dx, dy = pontos[-1][0] - x, pontos[-1][1] - y
            raio, inicio = math.hypot(dx, dy), math.atan2(dy, dx)
        volta = abs(v.abertura - 360.0) < 1e-6
        passo = math.radians(v.abertura) / max(1, v.quantidade - (not volta))
        return [(x + raio * math.cos(inicio + k * passo), y + raio * math.sin(inicio + k * passo)) for k in range(v.quantidade)]
    if v.arranjo == NO_RETANGULO:
        outro = pontos[-1]
        xs, ys = _no_lado(x, outro[0], v.colunas, v.borda_h, v.passo_h, v.medida), _no_lado(y, outro[1], v.linhas, v.borda_v, v.passo_v, v.medida)
    elif v.arranjo == CANTO:
        h, a = (1 if v.sentido in (DIREITA_ACIMA, DIREITA_ABAIXO) else -1), (1 if v.sentido in (DIREITA_ACIMA, ESQUERDA_ACIMA) else -1)
        xs, ys = [x + h * (v.borda_h + k * v.passo_h) for k in range(v.colunas)], [y + a * (v.borda_v + k * v.passo_v) for k in range(v.linhas)]
    else:
        xs = [x + (k - (v.colunas - 1) / 2) * v.passo_h for k in range(v.colunas)]
        ys = [y + (k - (v.linhas - 1) / 2) * v.passo_v for k in range(v.linhas)]
    return [(a, b) for b in ys for a in xs]


def _face(edificio, vista: VistaTrabalho, pontos, onde: str) -> float:
    """m do plano da vista à face das peças que passam por estes pontos dele."""
    if onde == NO_PLANO:
        return 0.0
    n = np.array(vista.normal, float)
    espaco = np.array([vista.no_espaco(*q) for q in pontos], float)
    caixa = np.vstack([espaco - ALCANCE * n, espaco + ALCANCE * n])
    vizinhos = pa.prismas(edificio, perto=(caixa.min(0) - 0.01, caixa.max(0) + 0.01))
    trechos = [t for p in espaco for x in vizinhos for t in x.trechos(p, n) if t[1] > -ALCANCE and t[0] < ALCANCE]
    if not trechos:
        raise cm.ComandoRecusado("não há peça de aço nesse lugar para encostar")
    return max(t[1] for t in trechos) if onde == FACE_DA_FRENTE else min(t[0] for t in trechos)


def _amostras(contorno) -> list[tuple[float, float]]:
    """O miolo e pontos logo para dentro dos cantos e dos lados."""
    from shapely.geometry import Polygon
    g = Polygon(contorno).representative_point()
    n = len(contorno)
    borda = [*contorno, *(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in ((contorno[k], contorno[(k + 1) % n]) for k in range(n)))]
    return [(g.x, g.y), *((x + 0.05 * (g.x - x), y + 0.05 * (g.y - y)) for x, y in borda)]


def chapa(edificio, vista: VistaTrabalho, contorno, v: ValoresDaChapa) -> Lancado:
    """A diferença que cria a chapa com este contorno (m, no plano da vista) e, se ela encosta numa peça, a solda dela nessa peça."""
    from shapely.geometry import Polygon
    contorno = [(float(x), float(y)) for x, y in contorno]
    if len(contorno) < 3 or not Polygon(contorno).is_valid or Polygon(contorno).area < 1e-6:
        raise cm.ComandoRecusado("o contorno da chapa se cruza ou não tem área")
    z = _face(edificio, vista, _amostras(contorno), v.onde)
    x0, y0 = min(x for x, _y in contorno), min(y for _x, y in contorno)
    origem = tuple(round(c + z * n, 6) + 0.0 for c, n in zip(vista.no_espaco(x0, y0), vista.normal))
    if ps._area(contorno) < 0:
        contorno = contorno[::-1]
    nova = ps.ChapaMetalica(ps.proximo_nome(edificio, "chapas_metalicas"), origem=origem, u=vista.u, v=vista.v,
                            contorno=[(round(x - x0, 6), round(y - y0, 6)) for x, y in contorno], espessura=float(v.espessura), aco=v.aco,
                            posicao={FACE_DA_FRENTE: ps.FRENTE, FACE_DE_TRAS: ps.ATRAS}.get(v.onde, ps.CENTRADA))
    if min(nova.medidas) < ps.LADO_MINIMO:
        raise cm.ComandoRecusado("a chapa precisa de pelo menos 10 mm de lado")
    dif = cm.criar(edificio, nova)
    texto = f"Chapa {nova.nome}, {nova.descricao} mm"
    dona = apoio_da_chapa(edificio, nova) if v.soldar else None
    if dona is None:
        return Lancado(dif, nova.nome, texto + (", solta: não encosta em nenhuma peça." if v.soldar else "."), (nova.id,))
    ident, nome = dona
    solda = ps.SoldaMetalica(ps.proximo_nome(edificio, "soldas_metalicas"), principal=ident, secundarias=[nova.id])
    dif = cm.Diferenca(f"Criar {nova.nome} soldada em {nome}", dif.edificio_id, criados=(*dif.criados, *cm.criar(edificio, solda).criados))
    return Lancado(dif, nova.nome, f"{texto}, soldada em {nome}.", (nova.id,))


def apoio_da_chapa(edificio, nova: ps.ChapaMetalica) -> tuple[str, str] | None:
    """(id, nome) da peça em que a chapa encosta: a mais pesada, de preferência um perfil."""
    p = pa.da_chapa(nova)
    vizinhos: dict[str, list] = {}
    for x in pa.prismas(edificio, perto=(p.caixa[0] - pa.CONTATO, p.caixa[1] + pa.CONTATO)):
        if x.id != nova.id:
            vizinhos.setdefault(x.id, []).append(x)
    todas = ps.pecas(edificio)
    tocam = [i for i, xs in vizinhos.items() if pa.folga([p], xs) <= pa.CONTATO]
    dona = max(tocam, key=lambda i: (todas[i][0] != ps.CHAPA, ps.massa(edificio, *todas[i])), default=None)
    return (dona, todas[dona][1].nome) if dona is not None else None


def conferir(v: ValoresDosParafusos, pontos) -> None:
    """Os valores que não vêm do painel, que já os limita."""
    from estructo.aco.fabricacao import PARAFUSOS as DA_TABELA
    for nome, valor, opcoes in (("objeto", v.objeto, OBJETOS), ("distribuição", v.arranjo, ARRANJOS), ("sentido", v.sentido, SENTIDOS),
                                ("diâmetro", v.diametro, DA_TABELA), ("tipo de chumbador", v.tipo, ps.CHUMBADORES)):
        if valor not in opcoes:
            raise cm.ComandoRecusado(f"{nome} desconhecido: {valor}. As opções são {', '.join(opcoes)}")
    if len(pontos) != v.pontos:
        raise cm.ComandoRecusado(f"esta distribuição pede {v.pontos} ponto{'s' if v.pontos > 1 else ''}")
    numeros = [v.passo_v, v.passo_h, v.borda_v, v.borda_h, v.inicio, v.abertura, v.circulo or 0.0, *(c for p in pontos for c in p)]
    if not all(map(math.isfinite, numeros)) or not (1 <= v.linhas <= 50 and 1 <= v.colunas <= 50 and 2 <= v.quantidade <= 100 and 0.0 < v.abertura <= 360.0):
        raise cm.ComandoRecusado("linhas, colunas, quantidade ou ângulo fora do intervalo")


MINIMA = 2.7                     # diâmetros entre centros: NBR 8800:2024, 6.3.9


def mais_perto(lugares) -> float:
    """A distância entre os dois mais próximos, na unidade deles."""
    q = np.array(lugares, float)
    return float(np.linalg.norm(q[:, None] - q[None], axis=2)[np.triu_indices(len(q), 1)].min())


def menor_distancia(v: ValoresDosParafusos) -> float:
    """mm entre centros: a dos parafusos ou, sem parafuso, a que ainda não sobrepõe os furos."""
    from estructo.aco.fabricacao import PARAFUSOS as DA_TABELA
    return max(v.largura_do_furo + 0.1, MINIMA * DA_TABELA[v.diametro][0] if v.objeto == PARAFUSOS else 0.0)


def conferir_distancias(lugares, v: ValoresDosParafusos) -> str:
    """Recusa os que se sobrepõem e, no polar e no retângulo, os parafusos perto demais; nos outros, devolve o aviso."""
    from estructo.aco.fabricacao import PARAFUSOS as DA_TABELA
    if len(lugares) < 2:
        return ""
    entre = 1000.0 * mais_perto(lugares)
    if entre <= v.largura_do_furo + 0.05:
        raise cm.ComandoRecusado(f"os furos ficam a {entre:.0f} mm um do outro e se sobrepõem")
    minima = MINIMA * DA_TABELA[v.diametro][0]
    if v.objeto != PARAFUSOS or entre >= minima - 0.05:
        return ""
    texto = f"ficam a {entre:.0f} mm um do outro, menos que 2,7 diâmetros ({minima:.0f} mm)"
    if v.arranjo in (CIRCULAR, NO_RETANGULO):
        raise cm.ComandoRecusado(f"os parafusos {texto}: aumente o {'círculo' if v.arranjo == CIRCULAR else 'retângulo'}")
    return f"; {texto}"


def parafusos(edificio, vista: VistaTrabalho, pontos, v: ValoresDosParafusos) -> Lancado:
    """A diferença que cria o grupo de furos, de parafusos ou de chumbadores. `pontos`, no plano da vista, como na `grade`."""
    from estructo.aplicacoes.distribuicao_de_furos import da_vista
    lugares = grade(pontos, v)
    aviso = conferir_distancias(lugares, v)
    z = _face(edificio, vista, lugares, v.onde)
    no_espaco = [tuple(round(c + z * n, 6) + 0.0 for c, n in zip(vista.no_espaco(*q), vista.normal)) for q in lugares]
    lado = 1.0 if v.inverter and v.objeto != FUROS else -1.0
    prefixo, tipo = {FUROS: ("FU", ps.FURO), CHUMBADORES: ("CB", v.tipo)}.get(v.objeto, ("", ps.PARAFUSO))
    novo = ps.ParafusosMetalicos(ps.proximo_nome(edificio, "parafusos_metalicos", prefixo), lugares=no_espaco, direcao=tuple(lado * c + 0.0 for c in vista.normal),
                                 diametro=v.diametro, classe=v.classe, tipo=tipo, furo=v.largura_do_furo if v.objeto == FUROS else v.furo)
    novo.distribuicao = da_vista(vista, pontos, v)
    if v.objeto == CHUMBADORES:
        novo.embutimento, novo.graute = v.embutimento, v.graute
    presos = pa.pegas(edificio, novo)
    if v.objeto == FUROS and v.pecas == SO_A_DA_FRENTE:
        novo.pecas = list(dict.fromkeys(g.trechos[0][0] for g in presos if g.trechos))
        presos = pa.pegas(edificio, novo)
    vazios = sum(not g.trechos for g in presos)
    if vazios == len(presos) and v.objeto != CHUMBADORES:
        raise cm.ComandoRecusado(f"não há peça de aço nesse lugar para {'furar' if v.objeto == FUROS else 'parafusar'}")
    todas = ps.pecas(edificio)
    nomes = list(dict.fromkeys(todas[i][1].nome for g in presos for i in g.ids))
    n, um = len(lugares), len(lugares) == 1
    texto = {FUROS: f"{n} {'furo' if um else 'furos'} de {_mm(novo.furo)} mm", CHUMBADORES: f"{n} {'chumbador' if um else 'chumbadores'} {v.diametro}"
             }.get(v.objeto, f"{n} {'parafuso' if um else 'parafusos'} {v.diametro}") + (f" em {', '.join(nomes)}" if nomes else "")
    aviso += "; sem chapa: ficam soltos no lugar marcado" if not nomes else f"; {vazios} fora das peças" if vazios else \
        "; prendem uma peça só" if len(nomes) == 1 and v.objeto == PARAFUSOS else ""
    return Lancado(cm.criar(edificio, novo), novo.nome, texto + aviso + ".", (novo.id,))


def mudar_o_tipo(grupo: ps.ParafusosMetalicos, tipo: str, campos: dict | None = None) -> dict:
    """Os campos que mudam quando os furos viram parafusos ou chumbadores, ou ao contrário, nos mesmos lugares. O que vai nos furos é o maior que passa
    neles; o furo fica como estava."""
    from estructo.aco.fabricacao import PARAFUSOS as DA_TABELA
    from estructo.modelo.ligacoes_modelo import CLASSES, CLASSES_DE_CHUMBADOR
    campos = campos or {}
    furo = campos.get("furo") or grupo.largura_do_furo
    saida = {"tipo": tipo, "furo": furo}
    if tipo == ps.FURO:
        return saida
    if grupo.so_furo and "diametro" not in campos:
        cabem = [d for d, (haste, padrao, *_r) in DA_TABELA.items() if padrao <= furo + 0.01]
        if not cabem:
            raise cm.ComandoRecusado(f"nenhum parafuso da série passa em um furo de {_mm(furo)} mm")
        saida["diametro"] = max(cabem, key=lambda d: DA_TABELA[d][0])
    if abs(furo - DA_TABELA[saida.get("diametro") or campos.get("diametro") or grupo.diametro][1]) < 0.01:
        saida["furo"] = 0.0
    classes = CLASSES if tipo == ps.PARAFUSO else CLASSES_DE_CHUMBADOR
    if campos.get("classe", grupo.classe) not in classes:
        saida["classe"] = ValoresDosParafusos.classe if tipo == ps.PARAFUSO else classes[0]
    if tipo in ps.CHUMBADORES and not (campos.get("embutimento") or grupo.embutimento):
        saida["embutimento"] = ValoresDosParafusos.embutimento
    return saida


def _mm(v: float) -> str:
    return f"{round(v, 1):g}".replace(".", ",")


def medidas(a, b) -> str:
    """«300 × 200 mm», do retângulo que o traço faz."""
    return f"{round(1000 * math.fabs(b[0] - a[0]))} × {round(1000 * math.fabs(b[1] - a[1]))} mm"
