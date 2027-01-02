"""PRE.8 e PRE.23: as posições dos painéis pré-moldados do edifício, alveolares (LA1, LA2…) e π (LP1, LP2…): os painéis de mesma seção, planta e recortes são a mesma
peça de fábrica. Quantidade por pavimento, volume, peso e o que a fábrica ou a montagem não aceitam. Sem Qt."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache

from shapely.affinity import rotate, translate
from shapely.geometry import Polygon, box

from estructo.geometria.guardados import Chave
from estructo.modelo import alveolares as al
from estructo.modelo.elementos import SecaoPainel
from estructo.unidades import KN_POR_TF

GAMA = 25.0                  # kN/m³, concreto armado (NBR 6118, 8.2.2)
CASAS = 3                    # mm: diferença que a fábrica não distingue
TOL_APOIO = 0.005            # m
NAO_ATENDEM = ("PRE-38", "PRE-41")     # saem como erro na Central
ENTRA_NA_PECA = 1e-3         # m², área do painel dentro da viga pré-moldada que já é interferência


@dataclass
class PosicaoPainel:
    """Um painel de fábrica. `planta` (m): o comprimento em x a partir de uma ponta e a largura em y."""
    nome: str
    secao: SecaoPainel
    planta: Polygon
    corte_0: float
    corte_1: float
    onde: Counter = field(default_factory=Counter)          # id do pavimento → painéis em todas as repetições dele
    lajes: dict = field(default_factory=dict)               # (id do pavimento, nome da laje) → painéis nela, em todas as repetições
    largura_minima: float = 0.0                              # m, o critério das lajes em que entra
    capas: set = field(default_factory=set)                 # m, das lajes em que o painel entra
    tabela: str = ""                                         # «PA20 Tatu», a que verifica o painel; vazio: nenhuma (PRE.8b)
    armacao: str = ""                                        # a armação dela
    verificacoes: list = field(default_factory=list)         # (nome da laje, motivo da laje inteira, `VerificacaoPainel` ou None)

    pi: bool = False                                         # PRE.23: painel π
    ocorrencias: list = field(default_factory=list)          # (id do pavimento, repetição, id da laje, índice do painel nela)

    @property
    def quantidade(self) -> int:
        return sum(self.onde.values())

    @property
    def comprimento(self) -> float:
        return self.planta.bounds[2]

    @property
    def largura(self) -> float:
        return self.planta.bounds[3]

    @property
    def inteiro(self) -> bool:
        """Sem corte na largura nem recorte na planta."""
        return self.planta.equals_exact(box(*self.planta.bounds).normalize(), 1e-6) and self.largura > self.secao.largura - 1e-3

    @property
    def pior(self) -> tuple | None:
        """(laje, motivo, verificação) do painel que não se verifica, do que não atende ou do mais solicitado, nessa ordem."""
        return max(self.verificacoes, default=None, key=lambda v: (bool(v[1] or v[2].motivo), v[2] is not None and not v[2].ok,
                                                                   (v[2].aproveitamento if v[2] else 0.0) or 0.0))

    @property
    def volume(self) -> float:
        """m³, com os cortes, os recortes e os alvéolos reais."""
        from estructo.geometria.solidos_alveolares import malha_local
        return malha_local(tuple(self.planta.exterior.coords)[:-1], tuple(tuple(f.coords)[:-1] for f in self.planta.interiors),
                           tuple(map(tuple, self.secao.contorno)), tuple(tuple(map(tuple, a)) for a in self.secao.alveolos),
                           self.corte_0)[3]

    @property
    def peso(self) -> float:
        return GAMA * self.volume                          # kN

    def secao_cortada(self) -> list[Polygon]:
        """A seção do painel cortado no comprimento, com a borda em x = 0."""
        corpo = Polygon(self.secao.contorno, self.secao.alveolos)
        parte = corpo.intersection(box(self.corte_0, -1.0, self.corte_1, self.secao.altura + 1.0))
        return [translate(p, -self.corte_0) for p in getattr(parte, "geoms", [parte]) if p.area > 1e-6]


def posicoes(edificio) -> list[PosicaoPainel]:
    """As dos painéis alveolares, com a verificação pela tabela do fabricante."""
    return [p for p in _agrupar(edificio, verificar=True)[0] if not p.pi]


def posicoes_do_pi(edificio) -> list[PosicaoPainel]:
    """As dos painéis π; o cálculo delas é de `lajes.paineis_pi`."""
    return [p for p in _agrupar(edificio)[0] if p.pi]


def nomes(edificio, pavimento_id: str) -> dict[str, list[str]]:
    """Id da laje → a posição de cada painel dela, na ordem de `nervura.paineis`."""
    return _agrupar(edificio)[1].get(pavimento_id, {})


def _agrupar(edificio, verificar: bool = False) -> tuple[list[PosicaoPainel], dict]:
    """`verificar`: com a verificação de cada painel (PRE.8b); a planta pede só os nomes, a cada comando."""
    from estructo.lajes import paineis_alveolares as lpa
    from estructo.modelo import pavimento_tipo as pt
    from estructo.modelo.tabelas_alveolares import nome_da_tabela
    achadas: dict[tuple, PosicaoPainel] = {}
    por_pavimento: dict[str, dict[str, list[str]]] = {}
    for pav in edificio.pavimentos:
        for laje in sorted((x for x in pav.lajes if al.e_de_paineis(x)), key=lambda x: _ordem(x.nome)):
            dela = por_pavimento.setdefault(pav.id, {}).setdefault(laje.id, [])
            lidas = [(k, pt.ler(laje, pav.id, k)) for k in range(1, len(edificio.instancias_de(pav.id)) + 1)]
            lidas = [(k, x, lpa.verificar(edificio, pav.id, x, k) if verificar and not al.e_laje_pi(x) else None)
                     for k, x in lidas if al.e_de_paineis(x)]
            pi = al.e_laje_pi(laje)
            da_laje = []                             # o que é da laje sai uma vez por repetição, não por painel
            for k, x, v in (y for y in lidas if y[1].nervura.paineis):
                n = x.nervura
                da_tabela = (nome_da_tabela(n.tabela), n.armacao) if n.tabela is not None else ("", "")
                minima = al.menor_largura_do_pi(n.painel) if pi else al.criterios_guardados(n).recorte_minimo
                da_laje.append((k, n, _da_secao(n.painel), v, da_tabela, round(n.capa, 4), minima))
            for vez, i, q, n, secao, v, da_tabela, capa, minima in ((k, i, q, n, *resto) for k, n, *resto in da_laje for i, q in enumerate(n.paineis)):
                chave, planta, cortes = _forma(q, n.angulo, secao)
                # a armação faz do painel outra peça de fábrica; no π, também a capa, que muda o cálculo dele
                chave = (*chave, *da_tabela, capa if pi else None)
                p = achadas.get(chave)
                if p is None:
                    nome = f"{'LP' if pi else 'LA'}{sum(x.pi == pi for x in achadas.values()) + 1}"
                    p = achadas[chave] = PosicaoPainel(nome, n.painel, planta, *cortes, tabela=da_tabela[0], armacao=da_tabela[1], pi=pi)
                p.onde[pav.id] += 1
                p.lajes[(pav.id, laje.nome)] = p.lajes.get((pav.id, laje.nome), 0) + 1
                if pi or verificar:
                    p.ocorrencias.append((pav.id, vez, laje.id, i))
                if v is not None:
                    p.verificacoes.append((laje.nome, v.motivo, None if v.motivo else v.paineis[i]))
                p.capas.add(capa)
                p.largura_minima = max(p.largura_minima, minima)
                if vez == 1:
                    dela.append(p.nome)
    return list(achadas.values()), por_pavimento


def _ordem(nome: str) -> tuple:
    digitos = "".join(c for c in nome if c.isdigit())
    return (int(digitos) if digitos else 0, nome)


def _tupla(pontos) -> tuple:
    return tuple(map(tuple, pontos))


def _da_secao(s: SecaoPainel) -> tuple:
    return Chave((s.nome, s.fabricante, _tupla(s.contorno), tuple(map(_tupla, s.alveolos))))


def _forma(q, angulo: float, secao: tuple) -> tuple:
    """(chave, planta, cortes) do painel; o girado de 180° é o mesmo, se a seção é simétrica. `secao`: a `_da_secao`.

    MT.2i: o painel retangular só depende dos lados dele, já arredondados; o comando que muda um vão muda dezenas de painéis para uma ou duas formas."""
    reto = al._anel_reto(q.contorno) if angulo in al.RETOS and not q.furos else None
    if reto is not None:
        x0, y0, x1, y1 = al._girado_reto(reto, angulo)
        return _forma_do_reto(round(x1 - x0, CASAS), round(y1 - y0, CASAS), q.corte_0, q.corte_1, secao)
    return _forma_guardada(_tupla(q.contorno), tuple(map(_tupla, q.furos)), q.corte_0, q.corte_1, angulo, secao)


@lru_cache(maxsize=4096)
def _forma_do_reto(largura: float, comprimento: float, corte_0, corte_1, da_secao) -> tuple:
    return _forma_guardada(((0.0, 0.0), (0.0, comprimento), (largura, comprimento), (largura, 0.0)), (), corte_0, corte_1, 0.0, da_secao)


@lru_cache(maxsize=20000)
def _forma_guardada(contorno, furos, corte_0, corte_1, angulo, da_secao) -> tuple:
    """Guardada: a planta mostra as posições e se redesenha a cada comando."""
    nome, fabricante, do_corpo, alveolos = da_secao
    secao = SecaoPainel(nome, fabricante, do_corpo, alveolos)
    planta = rotate(Polygon(contorno, furos), -angulo, origin=(0, 0))
    x0, y0, x1, y1 = planta.bounds
    planta = translate(planta, -x0, -y0)
    lados = [(planta, (corte_0, corte_1))]
    if _simetrica(do_corpo, alveolos):
        girada = translate(rotate(planta, 180, origin=(0, 0)), x1 - x0, y1 - y0)
        lados.append((girada, (secao.largura - corte_1, secao.largura - corte_0)))
    opcoes = []
    for p, cortes in lados:
        p = Polygon(_mm(p.exterior.coords), [_mm(f.coords) for f in p.interiors]).normalize()
        cortes = tuple(round(c, CASAS) + 0.0 for c in cortes)
        opcoes.append(((secao.nome, secao.fabricante, round(secao.altura, 4), round(secao.area, 5), cortes, p.wkt), p, cortes))
    return min(opcoes, key=lambda o: o[0])


def _mm(anel) -> list:
    return [(round(x, CASAS) + 0.0, round(y, CASAS) + 0.0) for x, y in anel]


@lru_cache(maxsize=256)
def _simetrica(contorno, alveolos) -> bool:
    """Guardada por seção: os painéis mudam de forma a cada comando, a seção não."""
    largura = max(x for x, _y in contorno)
    corpo = Polygon(contorno, alveolos)
    espelho = Polygon([(largura - x, y) for x, y in contorno], [[(largura - x, y) for x, y in a] for a in alveolos])
    return corpo.symmetric_difference(espelho).area < 0.01 * corpo.area


def avisos(edificio, criterios=()) -> list[tuple[str, str]]:
    from estructo.lajes import paineis_pi as lpi
    alveolares, do_pi = posicoes(edificio), posicoes_do_pi(edificio)
    if not alveolares and not do_pi:
        return []
    por_pavimento = _agrupar(edificio)[1]
    curtos, dentro = _apoios(edificio, por_pavimento), _dentro_das_pecas(edificio, por_pavimento)
    saida = []
    for lista, nome, sigla in ((alveolares, "painéis alveolares", "LA"), (do_pi, "painéis π", "LP")):
        if lista:
            saida += _da_fabrica(edificio, criterios, lista, nome, *([t for t in x if t.startswith(sigla)] for x in (curtos, dentro)))
    return saida + _da_tabela(alveolares) + lpi.avisos(edificio, criterios)


def _da_fabrica(edificio, criterios, lista, nome: str, curtos, dentro) -> list[tuple[str, str]]:
    from estructo.modelo.pecas_pre_moldadas import TOL, _criterio, _nomes, _numero
    saida = []
    cmax = _criterio("pre_moldados_comprimento_maximo", edificio, criterios)
    pmax = _criterio("pre_moldados_peso_maximo", edificio, criterios)
    longos = [f"{p.nome} ({_numero(p.comprimento)} m)" for p in lista if p.comprimento > cmax + TOL]
    pesados = [f"{p.nome} ({_numero(p.peso / KN_POR_TF)} tf)" for p in lista if p.peso > pmax + 1e-6]
    if longos:
        saida.append(("PRE-31", f"{nome} mais compridos que o máximo de {_numero(cmax)} m: {_nomes(longos)}."))
    if pesados:
        saida.append(("PRE-32", f"{nome} mais pesados que o máximo de {_numero(pmax / KN_POR_TF)} tf: {_nomes(pesados)}."))
    estreitos = [f"{p.nome} ({_numero(p.largura * 100, 0)} cm)" for p in lista if p.largura < p.largura_minima - TOL]
    if curtos:
        saida.append(("PRE-33", f"{nome} com ponta sem viga embaixo ou com menos apoio que o pedido: "
                                f"{_nomes(curtos)}. Ponha uma viga na ponta, mude a direção ou preveja o suporte metálico da abertura."))
    if dentro:
        saida.append(("PRE-34", f"{nome} que entram na parte já fabricada da viga pré-moldada: "
                                f"{_nomes(dentro)}. A viga precisa de aba ou de capa com a altura da laje."))
    if estreitos:
        saida.append(("PRE-36", f"{nome} cortados abaixo da largura mínima: {_nomes(estreitos)}. Mude a direção ou o lado do "
                                "painel cortado, ou concrete a faixa no local."))
    return saida


def _da_tabela(lista) -> list[tuple[str, str]]:
    from estructo.modelo.pecas_pre_moldadas import _nomes, _numero
    lajes, paineis, passam, apoios = {}, {}, {}, {}
    for p in lista:
        for laje, motivo, v in p.verificacoes:
            if motivo:
                lajes[f"{laje} ({motivo})"] = None
                continue
            onde = f"{p.nome} na {laje}"
            if v.motivo:
                paineis[f"{onde} ({v.motivo})"] = None
            elif not v.ok:
                passam[f"{onde} ({texto_da_falta(v)})"] = None
            if v.apoio_curto:
                apoios[f"{onde} ({_numero(v.apoio * 100, 1)} cm; pede {_numero(v.apoio_minimo * 100, 1)} cm, {_quem_pede(v)})"] = None
    saida = []
    if lajes:
        saida.append(("PRE-35", f"lajes alveolares NÃO VERIFICADAS: {_nomes(list(lajes))}. Escolha a tabela em «Laje alveolar»."))
    if paineis:
        saida.append(("PRE-37", f"painéis alveolares NÃO VERIFICADOS, fora do que a tabela do fabricante cobre: {_nomes(list(paineis))}."))
    if passam:
        saida.append(("PRE-38", f"painéis alveolares que não atendem a tabela do fabricante: {_nomes(list(passam))}. Use armação mais "
                                "forte, painel mais alto ou vão menor."))
    if apoios:
        saida.append(("PRE-39", f"painéis alveolares com apoio menor que o mínimo: {_nomes(list(apoios))}."))
    return saida


def texto_do_apoio(v) -> str:
    from estructo.modelo.pecas_pre_moldadas import _numero
    nome = "recomendado" if v.apoio_de.endswith("nota") else "mínimo"
    return f"apoio de {_numero(v.apoio * 100, 1)} cm, menor que o {nome} de {_numero(v.apoio_minimo * 100, 1)} cm ({_quem_pede(v)})"


def _quem_pede(v) -> str:
    return "tabela do fabricante" if v.apoio_de == "fabricante" else v.apoio_de


def textos_da_concentrada(v) -> list[str]:
    """PRE.8c: a parte das paredes e cargas concentradas na sobrecarga do painel e o que fica fora da verificação."""
    if v.motivo or v.concentradas <= 0:
        return []
    como = f"sem repartição ({v.sem_repartir})" if v.sem_repartir else "repartidas entre os painéis pela NBR 14861:2022, 8.5.2"
    return [f"paredes e cargas concentradas: {kgf(v.concentradas)} kgf/m² neste painel, {como}",
            "conferir com o fabricante a punção, a chave entre os painéis e a flexão transversal (NBR 14861:2022, 7.6, 7.7 e 8.5.3)"]


def texto_da_falta(v) -> str:
    from estructo.modelo.pecas_pre_moldadas import _numero
    if v.limite is None:
        return f"vão de {_numero(v.vao)} m; a tabela vai até {_numero(v.vao_maximo)} m"
    return f"{kgf(v.sobrecarga)} > {kgf(v.limite)} kgf/m² no vão de {_numero(v.vao)} m"


def kgf(v: float) -> str:
    return f"{v / KN_POR_TF * 1000:.0f}"


def _apoios(edificio, por_pavimento: dict) -> list[str]:
    from shapely.ops import unary_union

    from estructo.modelo import pavimento_tipo as pt
    achados: Counter = Counter()
    for pav in edificio.pavimentos:
        dela = por_pavimento.get(pav.id, {})
        lida = al.PlantaLida(edificio, pav.id) if dela else None
        for laje in (x for x in pav.lajes if x.id in dela):
            n = pt.ler(laje, pav.id, 1).nervura
            vigas = unary_union([Polygon(c).buffer(0) for c in lida.em_volta(laje)[0]])
            pedido = al.criterios_guardados(n).apoio - TOL_APOIO
            for q, nome in zip(n.paineis, dela[laje.id]):
                if min(al.medidas(q, n.angulo, vigas, al.nervuras_apoiadas(n, q)).apoios) < pedido:
                    achados[f"{nome} na {laje.nome}"] += 1
    return list(achados)


def _dentro_das_pecas(edificio, por_pavimento: dict) -> list[str]:
    from shapely.strtree import STRtree

    from estructo.geometria import solidos as so
    from estructo.geometria.solidos_pecas import PecaNaVista, das_vigas
    faixas = [(p.pavimento_id, Polygon(c), z0, z1) for lista in das_vigas(edificio).values() for p in lista
              if isinstance(p, PecaNaVista) and p.ocorrencia == 1 for c, z0, z1 in p.faixas]
    if not faixas:
        return []
    arvore, achados = STRtree([f[1] for f in faixas]), {}
    for pav in edificio.pavimentos:
        dela = por_pavimento.get(pav.id, {})
        for laje in (x for x in pav.lajes if x.id in dela):
            paineis = [p for p in so.solidos_da_laje_na_vista(edificio, laje, pav.id) if p.tipo == "Painel" and p.ocorrencia == 1]
            for p, nome in zip(paineis, dela[laje.id]):
                planta = Polygon(p.contorno, p.furos)
                for k in arvore.query(planta):
                    do_pav, c, z0, z1 = faixas[k]
                    if do_pav == pav.id and min(z1, p.z1) - max(z0, p.z0) > 1e-3 and planta.intersection(c).area > ENTRA_NA_PECA:
                        achados[f"{nome} na {laje.nome}"] = None
                        break
    return list(achados)
