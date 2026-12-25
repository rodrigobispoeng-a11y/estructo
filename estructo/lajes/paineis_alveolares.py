"""PRE.8b: verificação dos painéis alveolares pela tabela do fabricante (vão × sobrecarga). Sem Qt.

O painel é biapoiado. O vão vai de face a face dos apoios mais 0,3·h de cada lado (NBR 6118:2023, 14.6.2.4, com o limite de 0,3·h
usado inteiro). A sobrecarga reúne tudo o que não é o painel nem a capa da tabela (D-3083):

- as cargas por área da laje e a capa além da tabela;
- as paredes e as cargas concentradas ou em região sobre o painel, sem repartir com o vizinho, pela carga uniforme de mesmo momento
  máximo ou de mesma cortante, a maior: q = máx(8·M/(b·l²); 2·V/(b·l));
- o peso e a carga da faixa concretada no local que encosta nele, no trecho dela.

O recorte dentro do vão aumenta a carga pela razão entre a largura do painel e a que sobra. O que a tabela não cobre (ponta sem viga,
vizinho com ponta sem viga, pilar, escada, rampa, piscina ou momento sobre o painel, recorte de mais da metade da largura) sai como NÃO VERIFICADO, com o motivo.
"""
from __future__ import annotations

import copy
import itertools
from dataclasses import dataclass, field

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from estructo.modelo import alveolares as al
from estructo.modelo import tabelas_alveolares as ta

GAMA = 25.0                      # kN/m³, concreto armado (NBR 6118:2023, 8.2.2)
PASSO = 0.05                     # m, pedaços da parede sobre o painel
JUNTA = 0.01                     # m: a carga sobre a junta vale para os dois painéis
ENCOSTA = 0.02                   # m, da faixa concretada no local ao painel
TOL = 1e-6
TOL_CAPA = 1e-4                  # m
TOL_APOIO = 0.005                # m
TOL_NIVEL = 0.05                 # m, do topo da viga ao fundo do painel: calço ou graute
SEM_VIGA = "ponta sem viga"
PASSA_DIRETO = "passa direto por um apoio, e a tabela do fabricante vale para o painel biapoiado"
LARGURA_LIQUIDA_MINIMA = 0.5     # da largura do painel


@dataclass
class VerificacaoPainel:
    """Um painel da laje, na ordem de `nervura.paineis`. Cargas em kN/m² e medidas em m. `motivo` não vazio: não verificado."""
    vao: float = 0.0
    sobrecarga: float = 0.0
    limite: float | None = None              # None: vão além da tabela
    vao_maximo: float = 0.0
    apoio: float = 0.0                       # o menor dos dois
    apoio_minimo: float = 0.0                # o do fabricante; 0 = não informado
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
        """Menor que o que a tabela pressupõe."""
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
        return f"a tabela {ta.nome_da_tabela(t)} pede capa de {_cm(t.capa)} cm e a da laje tem {_cm(nervura.capa)} cm"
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
        if al.e_alveolar(lida):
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
        p.limite, p.vao_maximo, p.apoio_minimo = ta.limite(a, p.vao), a.pontos[-1][0], tabela.apoio_minimo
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
    saida = [_do_painel(k, q, n, vigas, paineis, faixas, contatos, uniforme + capa_a_mais, uniforme, proprio, concentradas, impedimentos)
             for k, q in enumerate(n.paineis)]
    soltos = [paineis[k].buffer(ENCOSTA, join_style=2) for k, v in enumerate(saida) if v.motivo == SEM_VIGA]
    for v, p in zip(saida, paineis):                 # o suporte da ponta solta descarrega nos painéis ao lado
        if not v.motivo and any(p.intersection(x).length > 4 * ENCOSTA for x in soltos):
            v.motivo = "ao lado de painel com ponta sem viga, que pode descarregar nele"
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


def _do_painel(k, q, n, vigas, paineis, faixas, contatos, por_area, da_faixa, proprio, concentradas, impedimentos) -> VerificacaoPainel:
    m = al.medidas(q, n.angulo, vigas)
    h = n.painel.altura + n.capa
    a, b = m.apoios
    v = VerificacaoPainel(vao=m.comprimento - a - b + 0.6 * h, apoio=min(m.apoios))
    if min(m.apoios) <= 0:
        v.motivo = SEM_VIGA
        return v
    planta = paineis[k]
    if _passa_por_apoio(q, n.angulo, vigas):
        v.motivo = PASSA_DIRETO
        return v
    # a zona do painel: ele e as faixas concretadas no local que encostam nele; a carga sobre a junta entra nos dois lados
    vizinhas = [i for i, c in enumerate(contatos) if c[k] > 1e-4]
    zona = unary_union([planta, *(faixas[i] for i in vizinhas)]).buffer(JUNTA, join_style=2)
    achado = next((texto for texto, onde in impedimentos if zona.intersects(onde)), "")
    if achado:
        v.motivo = achado
        return v
    liquida = _largura_liquida(q, n.angulo, a, b)
    if liquida < LARGURA_LIQUIDA_MINIMA * m.largura:
        v.motivo = "recorte de mais da metade da largura"
        return v
    forcas, momento = _forcas(zona, vigas, concentradas, m, a, h)
    if momento:
        v.motivo = f"momento concentrado de {momento} sobre o painel"
        return v
    for i in vizinhas:                                       # a faixa, no trecho dela ao longo do painel
        forcas += _da_faixa(faixas[i], faixas[i].area * contatos[i][k] / sum(contatos[i]) * (GAMA * h + da_faixa), m, a, h)
    equivalente = carga_equivalente(forcas, v.vao) / m.largura
    fator = m.largura / liquida
    v.sobrecarga = (proprio + por_area + equivalente) * fator - proprio
    return v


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


def _forcas(zona, vigas, concentradas, m, apoio_0: float, h: float) -> tuple[list[tuple[float, float]], str]:
    """([(posição no vão teórico, kN)], nome da carga com momento sobre o painel ou vazio)."""
    livre = zona.difference(vigas)
    (xa, ya), (xb, yb) = m.eixo
    ux, uy = (xb - xa) / m.comprimento, (yb - ya) / m.comprimento
    saida = []
    for nome, geometria, valor, tem_momento in concentradas:
        if not livre.intersects(geometria):
            continue
        if tem_momento:
            return [], nome
        if geometria.geom_type == "Point":
            pontos = [(geometria.x, geometria.y, valor)]
        else:
            pontos = [(x, y, valor * ds) for x, y, ds in _pedacos(geometria.intersection(livre))]
        saida += [((x - xa) * ux + (y - ya) * uy - apoio_0 + 0.3 * h, p) for x, y, p in pontos]
    return saida, ""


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


def _concentradas(edificio, pavimento_id: str, laje, ocorrencia: int) -> list[tuple]:
    """(nome, ponto ou linha, kN ou kN/m, tem momento) de tudo o que cai na planta e não é carga por área da laje inteira."""
    from estructo.analitico import cargas as ac
    from estructo.modelo.elementos import NATUREZAS_CARGA
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    saida = []
    for c in laje.cargas_lineares:
        if c.valor > 0 and len(c.pontos) >= 2:
            saida.append((c.descricao or "carga linear", LineString(c.pontos), float(c.valor), False))
    diag: list = []
    pontuais = [*(getattr(pav, "cargas_pontuais", None) or ()), *ac._parcelas_da_cobertura(edificio, pav, ocorrencia, diag),
                *(c for c in ac._parcelas_das_regioes(pav, ocorrencia, diag) if c.id == laje.id),
                *ac._parcelas_dos_reservatorios(edificio, pav, ocorrencia, diag)]
    for c in pontuais:
        parcelas = [c.parcela(natureza) for natureza in NATUREZAS_CARGA]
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
