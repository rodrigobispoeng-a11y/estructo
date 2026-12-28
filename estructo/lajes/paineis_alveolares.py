"""PRE.8b: verificação dos painéis alveolares pela tabela do fabricante (vão × sobrecarga). Sem Qt.

O painel é biapoiado. O vão vai de face a face dos apoios mais 0,3·h de cada lado (NBR 6118:2023, 14.6.2.4, com o limite de 0,3·h
usado inteiro). A sobrecarga reúne tudo o que não é o painel nem a capa da tabela (D-3083):

- as cargas por área da laje e a capa além da tabela;
- as paredes e as cargas concentradas ou em região, repartidas com os painéis ao lado (NBR 14861:2022, 8.5.2; D-3085), pela carga
  uniforme de mesmo momento máximo ou de mesma cortante, a maior: q = máx(8·M/(b·l²); 2·V/(b·l));
- o peso e a carga da faixa concretada no local que encosta nele, no trecho dela.

O recorte dentro do vão aumenta a carga pela razão entre a largura do painel e a que sobra. O que a tabela não cobre (ponta sem viga,
vizinho com ponta sem viga, pilar, escada, rampa, piscina ou momento sobre o painel, recorte de mais da metade da largura) sai como NÃO
VERIFICADO, com o motivo.
"""
from __future__ import annotations

import copy
import itertools
import math
from dataclasses import dataclass, field

from shapely.geometry import LineString, MultiLineString, Point, Polygon
from shapely.ops import unary_union

from estructo.modelo import alveolares as al
from estructo.modelo import tabelas_alveolares as ta
from estructo.normas import alveolares_14861 as na

GAMA = 25.0                      # kN/m³, concreto armado (NBR 6118:2023, 8.2.2)
PASSO = 0.05                     # m, pedaços da parede sobre o painel
JUNTA = 0.01                     # m: a carga sobre a junta vai metade para cada painel
ENCOSTA = 0.02                   # m, da faixa concretada no local ao painel
TOL = 1e-6
TOL_CAPA = 1e-4                  # m
TOL_APOIO = 0.005                # m
TOL_NIVEL = 0.05                 # m, do topo da viga ao fundo do painel: calço ou graute
SEM_VIGA = "ponta sem viga"
PASSA_DIRETO = "passa direto por um apoio, e a tabela do fabricante vale para o painel biapoiado"
LARGURA_LIQUIDA_MINIMA = 0.5     # da largura do painel
ENCOSTADO = 0.8                  # do menor dos dois comprimentos: a junta que reparte carga entre dois painéis
VAO_PARECIDO = 0.1               # diferença de vão, em relação ao do carregado, até a qual o vizinho ajuda
CENTRO_DO_VAO = 0.05             # do vão: a carga linear com o centro a essa distância do meio ainda é «no meio» (8.5.2 c)
NORMA_14861 = "NBR 14861:2022"


@dataclass
class VerificacaoPainel:
    """Um painel da laje, na ordem de `nervura.paineis`. Cargas em kN/m² e medidas em m. `motivo` não vazio: não verificado."""
    vao: float = 0.0
    sobrecarga: float = 0.0
    limite: float | None = None              # None: vão além da tabela
    vao_maximo: float = 0.0
    apoio: float = 0.0                       # o menor dos dois
    apoio_minimo: float = 0.0                # o maior entre o do fabricante e o da NBR 14861
    apoio_de: str = ""                       # de onde vem o apoio mínimo
    apoio_norma: float = 0.0                 # NBR 14861:2022, 7.9.2
    apoio_recomendado: float = 0.0           # metade da altura do painel (7.9.2, nota)
    concentradas: float = 0.0                # kN/m², a parte da sobrecarga que vem das paredes e cargas concentradas
    sem_repartir: str = ""                   # a carga que ficou inteira no painel e por quê
    motivo: str = ""

    @property
    def ok(self) -> bool:
        return not self.motivo and self.limite is not None and self.sobrecarga <= self.limite + TOL

    @property
    def aproveitamento(self) -> float | None:
        if self.motivo or self.limite is None:
            return None
        if not self.limite:
            return 0.0 if self.ok else None
        return self.sobrecarga / self.limite

    @property
    def apoio_curto(self) -> bool:
        """Menor que o que a tabela ou a norma pede."""
        return 0 < self.apoio < self.apoio_minimo - TOL_APOIO


@dataclass
class VerificacaoLaje:
    motivo: str = ""                         # a laje inteira sem verificação
    armacao: str = ""
    paineis: list[VerificacaoPainel] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.motivo and all(p.ok for p in self.paineis)

    @property
    def pior(self) -> VerificacaoPainel | None:
        """O que não atende ou não se verifica antes do mais solicitado."""
        return max(self.paineis, default=None, key=lambda p: (bool(p.motivo), not p.ok, p.aproveitamento or 0.0, p.vao))


def motivo_da_laje(nervura, armacao: str | None = None) -> str:
    """Por que a tabela não vale para a laje inteira; vazio quando vale."""
    t = nervura.tabela
    if t is None:
        return "sem a tabela do fabricante (vão × sobrecarga)"
    if abs(t.altura - nervura.painel.altura) > ta.TOL_ALTURA:
        return f"a tabela {ta.nome_da_tabela(t)} é de painel de {_cm(t.altura)} cm e o da laje tem {_cm(nervura.painel.altura)} cm"
    if nervura.capa < t.capa - TOL_CAPA:
        return f"a tabela {ta.nome_da_tabela(t)} pede capa de {_cm(t.capa)} cm e " + (f"a da laje tem {_cm(nervura.capa)} cm" if nervura.capa > 0.0 else "a laje é sem capa")
    if ta.armacao_da_tabela(t, nervura.armacao if armacao is None else armacao) is None:
        return "sem a armação da tabela do fabricante"
    return ""


def verificar(edificio, pavimento_id: str, laje, ocorrencia: int = 1) -> VerificacaoLaje:
    """`laje` já lida na `ocorrencia` da planta."""
    n = laje.nervura
    motivo = motivo_da_laje(n)
    if motivo:
        return VerificacaoLaje(motivo, n.armacao)
    return _com_a_armacao(solicitacoes(edificio, pavimento_id, laje, ocorrencia), n.tabela, n.armacao)


def escolher_armacao(edificio, pavimento_id: str, laje, ocorrencias=(1,)) -> str:
    """O rótulo da armação mais leve da tabela que atende todos os painéis verificáveis da laje; se nenhuma, a que chega mais perto."""
    from estructo.modelo import pavimento_tipo as pt
    if laje.nervura.tabela is None:
        return ""
    solicitados = []
    for k in ocorrencias:
        lida = pt.ler(laje, pavimento_id, k)
        if al.e_de_paineis(lida):
            solicitados += [p for p in solicitacoes(edificio, pavimento_id, lida, k) if not p.motivo]
    opcoes = []
    for a in ta.da_mais_leve(laje.nervura.tabela):
        v = _com_a_armacao(solicitados, laje.nervura.tabela, a.rotulo)
        if v.ok:
            return a.rotulo
        opcoes.append((-sum(not p.ok for p in v.paineis), min((p.limite or 0.0) - p.sobrecarga for p in v.paineis), a.rotulo))
    return max(opcoes)[2]


def _com_a_armacao(solicitados, tabela, rotulo: str) -> VerificacaoLaje:
    a = ta.armacao_da_tabela(tabela, rotulo)
    paineis = []
    for p in solicitados:
        p = copy.copy(p)
        p.limite, p.vao_maximo = ta.limite(a, p.vao), a.pontos[-1][0]
        # a metade da altura é só recomendada: vale quando o fabricante não diz o mínimo (D-3086)
        opcoes = [(p.apoio_norma, f"{NORMA_14861}, 7.9.2"),
                  (tabela.apoio_minimo, "fabricante") if tabela.apoio_minimo > 0 else (p.apoio_recomendado, f"{NORMA_14861}, 7.9.2, nota")]
        p.apoio_minimo, p.apoio_de = max(opcoes)
        paineis.append(p)
    return VerificacaoLaje("", rotulo, paineis)


# --- solicitações --------------------------------------------------------------------------------------------------------
def solicitacoes(edificio, pavimento_id: str, laje, ocorrencia: int = 1) -> list[VerificacaoPainel]:
    """O vão e a sobrecarga de cada painel, sem o limite da tabela."""
    n = laje.nervura
    vigas = _apoios(edificio, pavimento_id, laje, ocorrencia)
    concentradas = _concentradas(edificio, pavimento_id, laje, ocorrencia)
    impedimentos = _impedimentos(edificio, pavimento_id, ocorrencia, vigas)
    paineis = [Polygon(q.contorno, q.furos) for q in n.paineis]
    faixas = [Polygon(f).buffer(0) for f in n.faixas_moldadas]
    contatos = [[p.buffer(ENCOSTA).intersection(f).area for p in paineis] for f in faixas]
    uniforme = _por_area(laje)
    capa_a_mais = GAMA * max(0.0, n.capa - (n.tabela.capa if n.tabela is not None else n.capa))
    proprio = al.peso_do_painel(n.painel, GAMA) + GAMA * n.capa
    base = _concreto_do_apoio(edificio, pavimento_id, laje, ocorrencia)
    paineis_medidos = [_painel(k, q, n, vigas, paineis, faixas, contatos, impedimentos) for k, q in enumerate(n.paineis)]
    saida = [x.v for x in paineis_medidos]
    soltos = [paineis[k].buffer(ENCOSTA, join_style=2) for k, v in enumerate(saida) if v.motivo == SEM_VIGA]
    for v, p in zip(saida, paineis):                 # o suporte da ponta solta descarrega nos painéis ao lado
        if not v.motivo and any(p.intersection(x).length > 4 * ENCOSTA for x in soltos):
            v.motivo = "ao lado de painel com ponta sem viga, que pode descarregar nele"
    _carregar(paineis_medidos, concentradas, n.angulo)
    for x in paineis_medidos:
        v, m = x.v, x.medidas
        if v.motivo:
            continue
        h = n.painel.altura + n.capa
        forcas = list(x.forcas)
        for i in x.faixas:                                   # a faixa concretada no local, no trecho dela ao longo do painel
            parte = contatos[i][x.indice] / sum(contatos[i])
            forcas += _da_faixa(faixas[i], faixas[i].area * parte * (GAMA * h + uniforme), m, m.apoios[0], h)
        fator = m.largura / x.liquida
        v.concentradas = carga_equivalente(x.forcas, v.vao) / m.largura
        total = (proprio + uniforme + capa_a_mais + carga_equivalente(forcas, v.vao) / m.largura) * fator
        v.sobrecarga = total - proprio
        vao_livre = m.comprimento - sum(m.apoios)
        v.apoio_norma = na.apoio_minimo(na.GAMA_F * total * m.largura * v.vao / 2, m.largura, base[0], base[1], vao_livre, base[2])
        v.apoio_recomendado = na.apoio_recomendado(n.painel.altura)
    return saida


def _apoios(edificio, pavimento_id: str, laje, ocorrencia: int):
    """A união das vigas e muros em que o painel apoia. A viga com o topo abaixo do fundo do painel não é apoio."""
    from estructo import planta as pl
    from estructo.geometria.solidos import _desnivel_auxiliar
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo.elementos import _dfs_dos_trechos
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    fundo = _desnivel_auxiliar(edificio, pavimento_id, laje) + laje.rebaixo + laje.espessura
    baixas = set()
    for viga in pav.vigas:
        v = pt.ler(viga, pavimento_id, ocorrencia)
        desniveis = [v.dfs, v.dfs_fim if v.dfs_fim is not None else v.dfs, *_dfs_dos_trechos(v).values()]
        if _desnivel_auxiliar(edificio, pavimento_id, v) + max(desniveis) > fundo + TOL_NIVEL:
            baixas.add(viga.id)
    area = Polygon(laje.contorno).buffer(0.02)
    contornos = [Polygon(c).buffer(0) for f in pl.figuras_da_planta(edificio, pavimento_id, "Nenhum")
                 if f.camada == "ativo" and f.tipo in ("Viga", "Muro") and f.elemento_id not in baixas for c in f.contornos if len(c) >= 3]
    return unary_union([c for c in contornos if c.intersects(area)])


def _por_area(laje) -> float:
    """kN/m² na laje inteira. A carga que alivia (negativa) não conta."""
    return sum(float(c.valor) for c in laje.cargas if not getattr(c, "regiao", None) and c.valor > 0)


def _concreto_do_apoio(edificio, pavimento_id: str, laje, ocorrencia: int) -> tuple[float, float, bool]:
    """(fck em MPa, cobrimento em m, tudo pré-moldado) do pior apoio da laje, com o fck do próprio painel."""
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo import pre_moldado as pm
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    fcks, cobrimentos, no_local = [edificio.pre_moldado.laje.fck], [pm.cobrimento_da_peca(edificio, "viga") / 1000.0], False
    area = Polygon(laje.contorno).buffer(ENCOSTA)
    for viga in pav.vigas:
        v = pt.ler(viga, pavimento_id, ocorrencia)
        if len(v.pontos) < 2 or not LineString(v.pontos).buffer(v.b).intersects(area):
            continue
        da_peca = pm.fck_final_da_peca(edificio, v, "Viga")
        fcks.append(da_peca or edificio.fck_do_pavimento(pav))
        if da_peca is None:
            no_local = True
        cobrimentos.append(cobrimento_do_pilar(edificio, v))
    return float(min(fcks)), max(cobrimentos), not no_local


@dataclass
class _Painel:
    """Um painel no cálculo: a verificação, as medidas, a zona dele fora dos apoios e as forças que recebe."""
    indice: int
    planta: object
    v: VerificacaoPainel
    medidas: object
    h: float
    livre: object = None                     # o painel com 1 cm de junta, fora dos apoios
    beira: object = None                     # as faixas concretadas no local que encostam nele, fora dos apoios
    faixas: list = field(default_factory=list)
    liquida: float = 0.0
    forcas: list = field(default_factory=list)

    def posicao(self, x: float, y: float) -> float:
        """No vão teórico, a partir do apoio da esquerda."""
        m = self.medidas
        (xa, ya), (xb, yb) = m.eixo
        return ((x - xa) * (xb - xa) + (y - ya) * (yb - ya)) / m.comprimento - m.apoios[0] + 0.3 * self.h


def _painel(k, q, n, vigas, paineis, faixas, contatos, impedimentos) -> _Painel:
    m = al.medidas(q, n.angulo, vigas, al.nervuras_apoiadas(n, q))
    h = n.painel.altura + n.capa
    a, b = m.apoios
    v = VerificacaoPainel(vao=m.comprimento - a - b + 0.6 * h, apoio=min(m.apoios))
    p = _Painel(k, paineis[k], v, m, h)
    if min(m.apoios) <= 0:
        v.motivo = SEM_VIGA
        return p
    if _passa_por_apoio(q, n.angulo, vigas):
        v.motivo = PASSA_DIRETO
        return p
    # a zona do painel: ele e as faixas concretadas no local que encostam nele
    p.faixas = [i for i, c in enumerate(contatos) if c[k] > 1e-4]
    p.livre = paineis[k].buffer(JUNTA, join_style=2).difference(vigas)
    p.beira = unary_union([faixas[i].buffer(JUNTA, join_style=2) for i in p.faixas]).difference(vigas)
    achado = next((texto for texto, onde in impedimentos if paineis[k].buffer(JUNTA, join_style=2).union(p.beira).intersects(onde)), "")
    if achado:
        v.motivo = achado
        return p
    p.liquida = _largura_liquida(q, n.angulo, a, b)
    if p.liquida < LARGURA_LIQUIDA_MINIMA * m.largura:
        v.motivo = "recorte de mais da metade da largura"
    return p


def _passa_por_apoio(q, angulo: float, vigas) -> bool:
    """Uma viga que o painel cruza antes da ponta, em mais de um quinto da largura (medida em vinte linhas ao longo dele: a viga oblíqua
    que toca as duas não esconde a do meio)."""
    p, v = al._girado(Polygon(q.contorno, q.furos), angulo), al._girado(vigas, angulo)
    x0, y0, x1, y1 = p.bounds
    cruzam = 0
    for i in range(20):
        linha = LineString([(x0 - 1.0, y := y0 + (i + 0.5) * (y1 - y0) / 20), (x1 + 1.0, y)])
        dele = p.intersection(linha)
        if not dele.is_empty:
            a, _y, b, _z = dele.bounds
            sobre = linha.intersection(v)
            cruzam += any(g.bounds[0] > a + 0.05 and g.bounds[2] < b - 0.05 for g in getattr(sobre, "geoms", [sobre]) if g.length > 0.01)
    return cruzam > 4


def _largura_liquida(q, angulo: float, apoio_0: float, apoio_1: float) -> float:
    """A menor largura de concreto numa seção transversal entre as faces dos apoios."""
    local = al._girado(Polygon(q.contorno, q.furos), angulo)
    x0, y0, x1, y1 = local.bounds
    de, ate = x0 + apoio_0, x1 - apoio_1
    xs = sorted({de, ate, *(x for anel in (local.exterior, *local.interiors) for x, _y in anel.coords if de < x < ate)})
    menor = y1 - y0
    for xa, xb in itertools.pairwise(xs):
        if xb - xa > 1e-3:                                   # nas duas pontas do trecho: o recorte pode ser inclinado
            for x in (xa + 5e-4, xb - 5e-4):
                menor = min(menor, local.intersection(LineString([(x, y0 - 1), (x, y1 + 1)])).length)
    return menor


def _carregar(paineis: list[_Painel], concentradas, angulo: float) -> None:
    """Põe em `forcas` de cada painel a parte dele em cada parede e carga concentrada (NBR 14861:2022, 8.5.2; D-3085)."""
    trechos, acao = [], {}                                    # acao: kN da carga inteira; a dividida em pontos soma os de mesmo nome
    for ordem, (nome, geometria, valor, tem_momento) in enumerate(concentradas):
        linha = geometria.geom_type != "Point"
        for k, pontos in _onde_cai(paineis, geometria, valor).items():
            chave = (ordem, k) if linha else nome
            trechos.append((chave, k, nome, linha, [(x, y, f) for x, y, f, _partes in pontos]))
            # na junta, a parede conta inteira para os dois painéis; o ponto já se soma pelos dois
            acao[chave] = acao.get(chave, 0.0) + sum(f * (partes if linha else 1) for _x, _y, f, partes in pontos)
            if tem_momento:
                paineis[k].v.motivo = paineis[k].v.motivo or f"momento concentrado de {nome} sobre o painel"
    if not trechos:
        return
    vizinhos = _vizinhos(paineis, angulo)
    lados_y = [al._girado(p.planta, angulo).bounds[1::2] for p in paineis]
    inteira = max(p.medidas.largura for p in paineis)
    direta: dict[int, list] = {}                              # painel → [(posição, kN)] do que cai nele e se reparte
    recebida: dict[int, float] = {}                           # painel → kN depois de repartir
    for chave, k, nome, linha, pontos in trechos:
        p = paineis[k]
        ss = [p.posicao(x, y) for x, y, _f in pontos]
        total = sum(f for _x, _y, f in pontos)
        if total <= 0:
            continue
        centro = sum(s * f for s, (_x, _y, f) in zip(ss, pontos)) / total
        extensao = max(ss) - min(ss) + PASSO if linha else 0.0
        no_meio = extensao > p.v.vao / 2 and abs(centro - p.v.vao / 2) <= CENTRO_DO_VAO * p.v.vao
        na_faixa = any(not _cobre(p.livre, Point(x, y)) for x, y, _f in pontos)
        if na_faixa or (not no_meio and acao[chave] > na.CARGA_MAXIMA):
            if not na_faixa:
                p.v.sem_repartir = f"{nome}: {acao[chave]:.0f} kN, mais que os 100 kN da repartição da {NORMA_14861}"
            p.forcas += [(s, f) for s, (_x, _y, f) in zip(ss, pontos)]
            continue
        a = math.radians(angulo)                              # a ordenada na planta girada, com os painéis na horizontal
        y_carga = sum((y * math.cos(a) - x * math.sin(a)) * f for x, y, f in pontos) / total
        borda, dentro, da_lateral = _lados(paineis, vizinhos, lados_y, k, y_carga)
        larguras = [[paineis[i].medidas.largura / inteira for i in lado] for lado in (borda, dentro)]
        do_apoio = None if no_meio else min(max(centro, 0.0), max(p.v.vao - centro, 0.0))
        partes = na.repartir(p.v.vao, da_lateral, do_apoio, *larguras)
        direta.setdefault(k, []).extend((s, f) for s, (_x, _y, f) in zip(ss, pontos))
        # lado a lado: a figura alcança só os primeiros vizinhos de cada fila
        for i, parte in itertools.chain.from_iterable(zip(fila, lado) for fila, lado in zip(([k], borda, dentro), partes)):
            paineis[i].forcas += [(paineis[i].posicao(x, y), f * parte) for x, y, f in pontos]
            recebida[i] = recebida.get(i, 0.0) + total * parte
    _ao_menos_a_media(paineis, vizinhos, direta, recebida)


def _ao_menos_a_media(paineis, vizinhos, direta: dict[int, list], recebida: dict[int, float]) -> None:
    """A carga que cai em vários painéis, como a parede que atravessa a laje: somadas as repartições, o painel da borda ficaria com menos
    que o dele mesmo com todos carregados por igual. Cada um fica com pelo menos a média dos cinco em volta, até a carga que cai nele."""
    kn = {k: sum(f for _s, f in forcas) for k, forcas in direta.items()}
    for k, forcas in direta.items():
        antes, depois = _fila(paineis, vizinhos, k, -1)[:4], _fila(paineis, vizinhos, k, 1)[:4]
        a = min(len(antes), max(2, 4 - len(depois)))
        volta = [k, *antes[:a], *depois[:4 - a]]
        falta = min(kn[k], sum(kn.get(i, 0.0) for i in volta) / len(volta)) - recebida.get(k, 0.0)
        if falta > 0:
            paineis[k].forcas += [(s, f * falta / kn[k]) for s, f in forcas]


def _fila(paineis, vizinhos, k: int, lado: int) -> list[int]:
    """Os painéis de um lado que ajudam o painel `k`, do mais próximo ao mais distante, até a junta que não passa carga."""
    fila, i = [], k
    while len(fila) < len(paineis) and (i := vizinhos[i].get(lado)) is not None and \
            abs(paineis[i].v.vao - paineis[k].v.vao) <= VAO_PARECIDO * paineis[k].v.vao:
        fila.append(i)
    return fila


def _cobre(area, ponto) -> bool:
    """Com a beira: a parede lançada em cima do contorno não se perde."""
    return area.distance(ponto) <= 1e-6


def _onde_cai(paineis: list[_Painel], geometria, valor: float) -> dict[int, list[tuple[float, float, float, int]]]:
    """painel → [(x, y, kN dele, entre quantos painéis a carga se dividiu)]. Na junta, partes iguais para os painéis que ela separa; na
    faixa concretada no local, inteira para cada painel em que a faixa encosta."""
    verificaveis = [p for p in paineis if not p.v.motivo]
    if geometria.geom_type == "Point":
        pedacos = [(geometria.x, geometria.y, valor)]
    else:
        verificaveis = [p for p in verificaveis if min(p.livre.distance(geometria), p.beira.distance(geometria) if p.faixas else 1.0) <= 1e-6]
        contornos = unary_union([g.boundary for p in verificaveis for g in (p.livre, p.beira) if not g.is_empty])
        pedacos = [(x, y, valor * ds) for x, y, ds in _pedacos(_cortada(geometria, contornos))]
    saida: dict[int, list] = {}
    for x, y, f in pedacos:
        ponto = Point(x, y)
        donos, partes = [p for p in verificaveis if _cobre(p.livre, ponto)], 1
        if donos:
            partes = len(donos)
        else:
            donos = [p for p in verificaveis if p.faixas and _cobre(p.beira, ponto)]
        for p in donos:
            saida.setdefault(p.indice, []).append((x, y, f / partes, partes))
    return saida


def _cortada(linha, contornos) -> MultiLineString:
    """A linha dividida onde cruza os contornos, sem perder o trecho que corre em cima deles."""
    trechos = []
    for a, b in itertools.pairwise(linha.coords):
        reta = LineString([a, b])
        if reta.length <= 0:
            continue
        toca = reta.intersection(contornos)
        cortes = {0.0, reta.length, *(reta.project(Point(c)) for g in getattr(toca, "geoms", [toca]) for c in g.coords)}
        trechos += [LineString([reta.interpolate(s), reta.interpolate(t)]) for s, t in itertools.pairwise(sorted(cortes)) if t - s > 1e-6]
    return MultiLineString(trechos)


def _vizinhos(paineis: list[_Painel], angulo: float) -> dict[int, dict[int, int]]:
    """painel → {lado (-1 ou 1): o painel desse lado que ajuda na repartição}. A junta com abertura, faixa concretada no local, viga ou
    painel não verificado no caminho não passa carga."""
    saida: dict[int, dict[int, int]] = {p.indice: {} for p in paineis}
    alturas = [al._girado(p.planta, angulo).centroid.y for p in paineis]
    for a, b in itertools.combinations([p for p in paineis if not p.v.motivo], 2):
        curto = min(a.medidas.comprimento, b.medidas.comprimento)
        folga = a.planta.distance(b.planta)
        if folga > ENCOSTA / 2:
            continue
        faixa = a.planta.buffer(ENCOSTA, join_style=2).intersection(b.planta).area
        if faixa / (ENCOSTA - folga) < ENCOSTADO * curto:     # o comprimento encostado
            continue
        lado = 1 if alturas[b.indice] > alturas[a.indice] else -1
        saida[a.indice][lado], saida[b.indice][-lado] = b.indice, a.indice
    return saida


def _lados(paineis, vizinhos, lados_y, k: int, y: float) -> tuple[list[int], list[int], float]:
    """(os painéis para o lado da lateral mais próxima, os do outro lado, a distância da carga a essa lateral em m)."""
    lados = {}
    for lado in (-1, 1):
        fila = _fila(paineis, vizinhos, k, lado)
        de, ate = lados_y[fila[-1] if fila else k]
        lados[lado] = (fila, max(0.0, y - de if lado < 0 else ate - y))
    perto = min(lados, key=lambda lado: lados[lado][1])
    return lados[perto][0], lados[-perto][0], lados[perto][1]


def _da_faixa(faixa, carga: float, m, apoio_0: float, h: float) -> list[tuple[float, float]]:
    (xa, ya), (xb, yb) = m.eixo
    ux, uy = (xb - xa) / m.comprimento, (yb - ya) / m.comprimento
    ao_longo = [(x - xa) * ux + (y - ya) * uy for x, y in faixa.exterior.coords]
    de, ate = max(min(ao_longo), 0.0), min(max(ao_longo), m.comprimento)
    partes = max(1, int((ate - de) / PASSO + 0.999999))
    return [(de + (i + 0.5) * (ate - de) / partes - apoio_0 + 0.3 * h, carga / partes) for i in range(partes)]


def _pedacos(linhas):
    for linha in getattr(linhas, "geoms", [linhas]):
        if linha.geom_type != "LineString" or linha.length <= 0:
            continue
        partes = max(1, int(linha.length / PASSO + 0.999999))
        ds = linha.length / partes
        for i in range(partes):
            p = linha.interpolate((i + 0.5) * ds)
            yield p.x, p.y, ds


def carga_equivalente(forcas, vao: float) -> float:
    """kN/m: a carga uniforme que dá, no vão biapoiado, o momento máximo ou a maior reação das forças [(posição, kN)], a maior das duas."""
    forcas = sorted((min(max(s, 0.0), vao), p) for s, p in forcas if p > 0)
    if not forcas:
        return 0.0
    esquerda = sum(p * (vao - s) for s, p in forcas) / vao
    direita = sum(p for _s, p in forcas) - esquerda
    maior, passou, estatico = 0.0, 0.0, 0.0
    for s, p in forcas:
        maior = max(maior, esquerda * s - (passou * s - estatico))
        passou, estatico = passou + p, estatico + p * s
    return max(8.0 * maior / vao ** 2, 2.0 * max(esquerda, direita) / vao)


def _concentradas(edificio, pavimento_id: str, laje, ocorrencia: int, natureza: str = "") -> list[tuple]:
    """(nome, ponto ou linha, kN ou kN/m, tem momento) de tudo o que cai na planta e não é carga por área da laje inteira; com `natureza`, só
    a parcela dela."""
    from estructo.analitico import cargas as ac
    from estructo.cargas import escadas_helicoidais
    from estructo.modelo.elementos import NATUREZAS_CARGA
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    saida = []
    for c in laje.cargas_lineares:
        if c.valor > 0 and len(c.pontos) >= 2 and natureza in ("", c.natureza):
            saida.append((c.descricao or "carga linear", LineString(c.pontos), float(c.valor), False))
    diag: list = []
    pontuais = [*(getattr(pav, "cargas_pontuais", None) or ()), *ac._parcelas_da_cobertura(edificio, pav, ocorrencia, diag),
                *(c for c in ac._parcelas_das_regioes(pav, ocorrencia, diag) if c.id == laje.id),
                *ac._parcelas_dos_reservatorios(edificio, pav, ocorrencia, diag),
                *escadas_helicoidais.forcas(edificio).por_planta.get((pavimento_id, ocorrencia), ())]                 # AS.10d
    for c in pontuais:
        parcelas = [c.parcela(x) for x in NATUREZAS_CARGA if natureza in ("", x)]
        forca = sum(max(0.0, p[2]) for p in parcelas)
        momento = any(p[3] or p[4] for p in parcelas)
        if forca > 0 or momento:
            saida.append((c.nome, Point(c.ponto), forca, momento))
    return saida


def _impedimentos(edificio, pavimento_id: str, ocorrencia: int, vigas) -> list[tuple[str, object]]:
    """(motivo, onde) do que apoia na laje e a tabela não cobre: pilar que nasce nela, ponta de escada ou de rampa e piscina elevada."""
    from estructo.analitico import escadas as ae
    from estructo.analitico import rampas
    from estructo.analitico.cargas import _contornos_dos_pilares
    from estructo.piscinas.cargas_edificio import piscinas_elevadas
    saida = []
    contornos = _contornos_dos_pilares(edificio, pavimento_id)
    for p in edificio.pilares:
        if p.nasce_pavimento_id == pavimento_id and len(contornos.get(p.id, ())) >= 3:
            em_volta = Polygon(contornos[p.id]).buffer(0.05)               # o desenho da viga para na face do pilar
            if not vigas.intersects(em_volta):
                saida.append((f"o pilar {p.nome} nasce sobre o painel", em_volta))
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    elevadas = {i: p.nome for p in piscinas_elevadas(pav) for i in p.lajes}
    for x in pav.lajes:
        if x.id in elevadas and len(x.contorno) >= 3:
            saida.append((f"a piscina {elevadas[x.id]} apoia no painel", Polygon(x.contorno).buffer(0)))
    for p in [*ae.pontas(edificio), *rampas.pes_do_edificio(edificio)]:
        alvo = rampas.grelha_da_ponta(edificio, p)
        if alvo is None or tuple(alvo[:2]) != (pavimento_id, ocorrencia) or (p.fator == 0.0 and not p.patamares):
            continue
        fora = LineString(p.pontos).difference(vigas.buffer(JUNTA))
        if fora.length > 0.02:
            saida.append((f"a escada ou rampa {p.nome} apoia no painel", fora))
    return saida


def _cm(v: float) -> str:
    return f"{v * 100:.4g}".replace(".", ",")
