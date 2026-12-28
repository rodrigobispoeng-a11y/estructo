"""Vistas criadas para a prancha (MET.22g e MET.22e): elevações, cortes, plantas, perspectivas e detalhes de ligação da estrutura metálica
que o projetista pede. Sem Qt.

A vista guarda de onde se olha e a caixa de escopo (largura, altura e profundidade); o desenho sai do modelo a cada geração, então ela se
refaz quando a estrutura muda. O que passa da caixa aparece cortado no limite. Com grupo ou elementos escolhidos, só eles aparecem. A de
ligação guarda o lugar do nó e quais vistas dele vão para a folha. Medidas em m, nos eixos do edifício.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.modelo.elementos import _novo_id
from estructo.modelo.vistas_trabalho import Ponto3, escalar, vetorial

ELEVACAO, CORTE, PLANTA, PERSPECTIVA, LIGACAO = "Elevação", "Corte", "Planta", "Vista 3D", "Ligação"
TIPOS = (ELEVACAO, CORTE, PLANTA, PERSPECTIVA, LIGACAO)
SUPERIOR, FRONTAL, LATERAL, TRES_D = "Superior em corte", "Frontal", "Lateral", "Perspectiva"
DA_LIGACAO = (SUPERIOR, FRONTAL, LATERAL, TRES_D)
BASE = "base"                                # tipo de nó, ao lado dos de `metalica_cena`
PADRAO_DA_LIGACAO = {BASE: (SUPERIOR, LATERAL, TRES_D), "terça": (FRONTAL, LATERAL, TRES_D)}         # na base, a lateral é a que tem as cotas dos chumbadores
PADRAO = (SUPERIOR, FRONTAL, TRES_D)
ISOMETRICAS = {"Isométrica SO": (-135.0, 35.264), "Isométrica SE": (-45.0, 35.264), "Isométrica NE": (45.0, 35.264),
               "Isométrica NO": (135.0, 35.264)}             # o canto da planta de onde se olha
FRENTE, DIREITA, TRAS, ESQUERDA = "Frente", "Direita", "Trás", "Esquerda"
LADOS = {FRENTE: (1.0, 0.0, 0.0), DIREITA: (0.0, 1.0, 0.0), TRAS: (-1.0, 0.0, 0.0), ESQUERDA: (0.0, -1.0, 0.0)}     # a horizontal da vista
ESCALAS = (5, 10, 15, 20, 25, 30, 40, 50, 75, 100, 125, 150, 200, 250, 500)
FOLGA = 0.30                                 # m em volta dos elementos, na caixa que os acompanha
MEDIDAS = (6.0, 6.0, 6.0)
Z: Ponto3 = (0.0, 0.0, 1.0)


@dataclass
class VistaDesenho:
    nome: str = ""
    tipo: str = ELEVACAO
    centro: Ponto3 = (0.0, 0.0, 0.0)           # da caixa; na ligação, o lugar do nó
    u: Ponto3 = (1.0, 0.0, 0.0)                # horizontal da vista
    v: Ponto3 = Z                              # vertical da vista
    largura: float = MEDIDAS[0]
    altura: float = MEDIDAS[1]
    profundidade: float = MEDIDAS[2]
    acompanha: bool = False                    # a caixa segue os elementos da vista
    grupo_id: str = ""
    elementos: list[str] = field(default_factory=list)       # sem grupo nem elementos: tudo o que a caixa pega
    azimute: float = ISOMETRICAS["Isométrica SO"][0]         # graus: de onde se olha a vista 3D
    elevacao: float = ISOMETRICAS["Isométrica SO"][1]
    escala: int = 0                            # 0: a que couber na folha
    no: str = ""                               # tipo do nó da ligação
    vistas: list[str] = field(default_factory=list)          # da ligação
    emitir: bool = True
    id: str = field(default_factory=_novo_id)

    @property
    def normal(self) -> Ponto3:
        """Aponta para quem olha."""
        return vetorial(self.u, self.v)

    @property
    def caixa(self) -> tuple[Ponto3, ...]:
        """Os oito cantos da caixa de escopo."""
        n = self.normal
        return tuple(tuple(c + a * self.largura / 2 * u + b * self.altura / 2 * v + k * self.profundidade / 2 * w
                           for c, u, v, w in zip(self.centro, self.u, self.v, n))
                     for a in (-1, 1) for b in (-1, 1) for k in (-1, 1))

    @property
    def angulo(self) -> float:
        """Graus da horizontal da vista com o eixo X, em planta."""
        return math.degrees(math.atan2(self.u[1], self.u[0]))

    def dentro(self, p) -> bool:
        d = [a - b for a, b in zip(p, self.centro)]
        return all(abs(escalar(d, e)) <= m / 2 + 1e-9 for e, m in ((self.u, self.largura), (self.v, self.altura), (self.normal, self.profundidade)))


def horizontal(graus: float) -> Ponto3:
    a = math.radians(graus)
    return (round(math.cos(a), 12) + 0.0, round(math.sin(a), 12) + 0.0, 0.0)


def em_volta(vista: VistaDesenho, pontos, folga: float = FOLGA) -> VistaDesenho:
    """A vista com a caixa em volta dos pontos (m), na direção em que ela olha. Sem pontos, a mesma."""
    pontos = [tuple(map(float, p)) for p in pontos]
    if not pontos:
        return vista
    eixos = (vista.u, vista.v, vista.normal)
    faixas = [(min(q), max(q)) for q in ([escalar(p, e) for p in pontos] for e in eixos)]
    centro = tuple(sum((a + b) / 2 * e[k] for (a, b), e in zip(faixas, eixos)) for k in range(3))
    largura, altura, profundidade = (b - a + 2 * folga for a, b in faixas)
    return replace(vista, centro=centro, largura=largura, altura=altura, profundidade=profundidade)


def virada(vista: VistaDesenho, u: Ponto3) -> VistaDesenho:
    """A mesma caixa vista de outro lado: a largura e a profundidade acompanham o giro de 90°."""
    if vista.tipo == PLANTA:
        return replace(vista, u=u, v=vetorial(Z, u))
    troca = abs(escalar(vista.u, u)) < 0.5
    largura, profundidade = (vista.profundidade, vista.largura) if troca else (vista.largura, vista.profundidade)
    return replace(vista, u=u, v=Z, largura=largura, profundidade=profundidade)


def com_tipo(vista: VistaDesenho, tipo: str) -> VistaDesenho:
    """Troca o tipo sem mudar a região: a planta olha de cima, então a altura vira profundidade e vice-versa."""
    if (vista.tipo == PLANTA) == (tipo == PLANTA):
        return replace(vista, tipo=tipo)
    v = vetorial(Z, vista.u) if tipo == PLANTA else Z
    return replace(vista, tipo=tipo, v=v, altura=vista.profundidade, profundidade=vista.altura)


def do_eixo(edificio, plano, tipo: str = ELEVACAO, profundidade: float = 1.0) -> VistaDesenho:
    """A vista de um eixo de locação ou alinhamento: a caixa cobre a obra ao longo dele, com `profundidade` centrada no plano. `plano`: uma
    `VistaTrabalho` vertical."""
    pontos = _extensao(edificio)
    v = VistaDesenho(tipo=tipo, u=plano.u, v=Z, centro=plano.origem, nome=f"{tipo} {'dos' if plano.nome.startswith('Pilares') else 'do'} {plano.nome[:1].lower()}{plano.nome[1:]}")
    v = em_volta(v, pontos, 1.0)
    fora = escalar([a - b for a, b in zip(plano.origem, v.centro)], v.normal)
    return replace(v, centro=tuple(c + fora * n for c, n in zip(v.centro, v.normal)), profundidade=profundidade)


def da_regiao(edificio, a, b, tipo: str = ELEVACAO, u: Ponto3 = (1.0, 0.0, 0.0)) -> VistaDesenho:
    """A região marcada em planta por dois cantos (m), com toda a altura da obra."""
    zs = [p[2] for p in _extensao(edificio)] or [0.0, 6.0]
    v = VistaDesenho(tipo=PLANTA if tipo == PLANTA else ELEVACAO, u=u, v=vetorial(Z, u) if tipo == PLANTA else Z)
    v = em_volta(v, [(x, y, z) for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (min(zs), max(zs))], 0.0)
    return replace(v, tipo=tipo, altura=v.altura + 2.0 if tipo != PLANTA else v.altura)


def _extensao(edificio) -> list[Ponto3]:
    """Pontos que cobrem a estrutura: pilares, vigas e barras."""
    from estructo.modelo.barras_metalicas import linha
    cotas = {p.id: p.cota for p in edificio.pavimentos}
    zs = list(cotas.values()) or [0.0]
    pontos = [(p.x, p.y, z) for p in edificio.pilares for z in (min(zs), max(zs))]
    pontos += [(x, y, pav.cota) for pav in edificio.pavimentos for viga in pav.vigas for x, y in viga.pontos]
    pontos += [tuple(q) for b in edificio.barras_metalicas for q in linha(b)]
    return pontos


def os_da_vista(edificio, vista: VistaDesenho) -> frozenset | None:
    """Os elementos que aparecem na vista. None: tudo o que a caixa pega (vista de eixo ou de região)."""
    if vista.grupo_id:
        from estructo.modelo.organizador import elementos_do_grupo
        grupo = next((g for g in edificio.grupos_3d if g.id == vista.grupo_id), None)
        return elementos_do_grupo(edificio, grupo) if grupo is not None else frozenset()
    return frozenset(vista.elementos) if vista.elementos else None


def padrao_da_ligacao(no: str) -> list[str]:
    return list(PADRAO_DA_LIGACAO.get(no, PADRAO))


def nome_livre(vistas, base: str) -> str:
    usados = {v.nome.strip().casefold() for v in vistas}
    if base.casefold() not in usados:
        return base
    n = 2
    while f"{base} {n}".casefold() in usados:
        n += 1
    return f"{base} {n}"


# --- com o edifício ---------------------------------------------------------------------------------------------------
def transformar(vista: VistaDesenho, ponto, vetor) -> None:
    """`ponto` e `vetor` levam (x, y) do edifício para o lugar novo (mover, girar)."""
    vista.centro = (*ponto(vista.centro[:2]), vista.centro[2])
    vista.u, vista.v = (*vetor(vista.u[:2]), vista.u[2]), (*vetor(vista.v[:2]), vista.v[2])
    x, y = vetor((1.0, 0.0))
    vista.azimute = (vista.azimute + math.degrees(math.atan2(y, x)) + 180.0) % 360.0 - 180.0


# --- arquivo ----------------------------------------------------------------------------------------------------------
def construir_vista_de_desenho(dados: dict, construir) -> VistaDesenho:
    dados = {**dados, **{c: tuple(dados[c]) for c in ("centro", "u", "v") if isinstance(dados.get(c), list)}}
    return construir(VistaDesenho, dados, "vista")


def _numero(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def validar_vistas_de_desenho(vistas) -> list[str]:
    erros, vistos = [], set()
    for v in vistas:
        nome = v.nome.strip() if isinstance(v.nome, str) else ""
        if not nome:
            erros.append("Vista da prancha sem nome.")
        elif nome.casefold() in vistos:
            erros.append(f"Duas vistas da prancha com o nome {nome}.")
        vistos.add(nome.casefold())
        nome = nome or "Vista da prancha"
        if v.tipo not in TIPOS:
            erros.append(f"{nome}: tipo de vista desconhecido.")
        if not all(isinstance(p, tuple) and len(p) == 3 and all(map(_numero, p)) for p in (v.centro, v.u, v.v)) or \
                abs(escalar(v.u, v.u) - 1) > 1e-6 or abs(escalar(v.v, v.v) - 1) > 1e-6 or abs(escalar(v.u, v.v)) > 1e-6:
            erros.append(f"{nome}: direção inválida.")
        if not all(_numero(m) and m > 0 for m in (v.largura, v.altura, v.profundidade)):
            erros.append(f"{nome}: largura, altura e profundidade da caixa têm de ser maiores que zero.")
        if not (_numero(v.azimute) and _numero(v.elevacao) and abs(v.elevacao) <= 90):
            erros.append(f"{nome}: ângulo da vista 3D inválido.")
        if not isinstance(v.escala, int) or isinstance(v.escala, bool) or v.escala < 0:
            erros.append(f"{nome}: escala inválida.")
        if not all(isinstance(c, list) and all(isinstance(x, str) for x in c) for c in (v.elementos, v.vistas)) or \
                not all(isinstance(x, str) for x in (v.grupo_id, v.no, v.id)) or not all(isinstance(x, bool) for x in (v.acompanha, v.emitir)):
            erros.append(f"{nome}: campos com tipo errado.")
        elif v.tipo == LIGACAO and (not v.vistas or set(v.vistas) - set(DA_LIGACAO)):
            erros.append(f"{nome}: escolha ao menos uma vista da ligação.")
    return erros
