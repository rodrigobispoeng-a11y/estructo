"""PRE.23: os painéis π do edifício: o vão, o apoio e as cargas de cada um e a armadura de cada peça (`painel_pi`). Sem Qt.

Painéis de mesma fôrma e capa são a mesma peça (LP1, LP2…), com uma armadura só: a que atende todos eles, nas duas posições em que a peça,
simétrica, pode ser montada (D-3345). O vão vai de meio a meio dos apoios. As paredes e as cargas concentradas ficam inteiras no painel em
que caem (D-3342); a faixa concretada no local descarrega na borda do painel em que encosta. O que o cálculo não cobre (ponta sem viga,
nervura recortada, abertura na mesa, pilar, escada, piscina ou momento sobre o painel) sai como NÃO VERIFICADO, com o motivo.

Unidades: m, kN e MPa.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from functools import lru_cache
from types import SimpleNamespace

from shapely.geometry import Point, Polygon, box

from estructo.concreto import alca_icamento as ai
from estructo.geometria import secao_pi
from estructo.lajes import junta_pi as jp
from estructo.lajes import painel_pi as pp
from estructo.lajes import paineis_alveolares as lpa
from estructo.modelo import alveolares as al
from estructo.modelo import pecas_alveolares as pal
from estructo.modelo.elementos import NATUREZAS_CARGA

GAMA = 25.0                      # kN/m³ (NBR 6118:2023, 8.2.2)
TOL = 0.005                      # m
PASSA_DIRETO = "passa direto por um apoio, e o painel π é calculado biapoiado"


@dataclass
class PainelNaLaje:
    """Um painel, na ordem de `nervura.paineis`. `motivo` não vazio: não verificado."""
    motivo: str = ""
    vao: float = 0.0
    apoio: float = 0.0                       # o menor dos dois
    caso: pp.Caso = field(default_factory=pp.Caso)
    vizinho: bool = False                    # encostado em outro painel, com a junta entre eles
    peca: object = None                      # `PecaPi`

    @property
    def ok(self) -> bool:
        return not self.motivo and self.peca is not None and self.peca.ok

    @property
    def aproveitamento(self) -> float | None:
        return self.peca.armado.pior.razao if not self.motivo and self.peca is not None and self.peca.armado is not None else None


@dataclass
class PecaPi:
    """Uma peça de fábrica com a armadura dela, ou por que não há."""
    posicao: pal.PosicaoPainel
    capa: float
    paineis: list[tuple[str, PainelNaLaje]] = field(default_factory=list)         # (nome da laje, painel), um por repetição
    armado: pp.PainelArmado | None = None
    falha: str = ""

    @property
    def nome(self) -> str:
        return self.posicao.nome

    @property
    def conectores(self) -> jp.Postos | None:
        """Os das mesas, já fora dos recortes; None sem conector que sirva."""
        c = self.armado.conector if self.armado is not None else None
        if c is None or c.espacamento <= 0.0:
            return None
        return jp.nas_bordas(self.posicao.planta, c, self.posicao.comprimento, ((0.0, 1.0), (self.posicao.largura, -1.0)))

    @property
    def motivo(self) -> str:
        """De quando nenhum painel dela se verifica."""
        return next((p.motivo for _laje, p in self.paineis if p.motivo), "") if self.armado is None and not self.falha else ""

    @property
    def ok(self) -> bool:
        return self.armado is not None and self.armado.ok

    @property
    def contraflecha(self) -> float:
        """m, na fôrma."""
        return self.armado.flecha.contraflecha if self.armado is not None else 0.0

    @property
    def texto_da_falta(self) -> str:
        if self.falha:
            return self.falha
        c = self.armado.pior
        if c.obs == pp.SEM_ALMOFADA:
            return f"{c.obs}: {_n(self.armado.dados.apoio * 100, 1)} cm"
        return f"{c.nome[0].lower()}{c.nome[1:]}: {_n(c.solicitante)} > {_n(c.resistente)} {c.unidade}"


@dataclass
class VerificacaoPi:
    """Os painéis de uma laje, para a memória, os relatórios e a Central."""
    paineis: list[PainelNaLaje] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return bool(self.paineis) and all(p.ok for p in self.paineis)

    @property
    def pior(self) -> PainelNaLaje | None:
        """O não verificado, o que não atende e o mais solicitado, nessa ordem."""
        return max(self.paineis, default=None, key=lambda p: (bool(p.motivo), not p.ok, p.aproveitamento or 0.0))

    @property
    def pecas(self) -> list[PecaPi]:
        return list({p.peca.nome: p.peca for p in self.paineis if p.peca is not None}.values())


# --- cargas de cada painel -----------------------------------------------------------------------------------------------
def solicitacoes(edificio, pavimento_id: str, laje, ocorrencia: int = 1) -> list[PainelNaLaje]:
    """`laje` já lida na `ocorrencia` da planta."""
    n = laje.nervura
    vigas = lpa._apoios(edificio, pavimento_id, laje, ocorrencia)
    impedimentos = lpa._impedimentos(edificio, pavimento_id, ocorrencia, vigas)
    plantas = [Polygon(q.contorno, q.furos) for q in n.paineis]
    faixas = [Polygon(f).buffer(0) for f in n.faixas_moldadas]
    contatos = [[p.buffer(lpa.ENCOSTA).intersection(f).area for p in plantas] for f in faixas]
    secao = secao_pi.ler(n.painel.contorno)
    medidos = [lpa._painel(k, q, n, vigas, plantas, faixas, contatos, impedimentos) for k, q in enumerate(n.paineis)]
    for x, q in zip(medidos, n.paineis):
        if x.v.motivo == lpa.PASSA_DIRETO:
            x.v.motivo = PASSA_DIRETO
        x.v.motivo = x.v.motivo if x.v.motivo and "recorte" not in x.v.motivo else _recorte(q, n, secao, x.medidas)
    soltos = [x.planta.buffer(lpa.ENCOSTA, join_style=2) for x in medidos if x.v.motivo == lpa.SEM_VIGA]
    for x in medidos:
        if not x.v.motivo and any(x.planta.intersection(s).length > 4 * lpa.ENCOSTA for s in soltos):
            x.v.motivo = "ao lado de painel com ponta sem viga, que pode descarregar nele"
    por_area = [sum(float(c.valor) for c in laje.cargas if not getattr(c, "regiao", None) and c.valor > 0 and c.natureza == natureza)
                for natureza in NATUREZAS_CARGA]
    forcas: dict[int, dict[tuple[float, float], list[float]]] = {x.indice: {} for x in medidos}

    def soma(k: int, s: float, y: float, parcela: int, kn: float) -> None:
        forcas[k].setdefault((round(s, 3), round(y, 3)), [0.0, 0.0])[parcela] += kn
    for parcela, natureza in enumerate(NATUREZAS_CARGA):
        for nome, geometria, valor, tem_momento in lpa._concentradas(edificio, pavimento_id, laje, ocorrencia, natureza):
            for k, pontos in lpa._onde_cai(medidos, geometria, valor).items():
                if tem_momento:
                    medidos[k].v.motivo = medidos[k].v.motivo or f"momento concentrado de {nome} sobre o painel"
                for x, y, kn, _partes in pontos:
                    soma(k, *_no_painel(medidos[k], n.angulo, x, y), parcela, kn)
    for i, faixa in enumerate(faixas):
        for x in medidos:
            if x.v.motivo or i not in x.faixas:
                continue
            kn = faixa.area * contatos[i][x.indice] / sum(contatos[i])
            borda = _no_painel(x, n.angulo, faixa.centroid.x, faixa.centroid.y)[1]
            y = 0.0 if borda < x.medidas.largura / 2 else x.medidas.largura
            for parcela, carga in ((0, GAMA * laje.espessura + por_area[0]), (1, por_area[1])):
                for s, f in lpa._da_faixa(faixa, kn * carga, x.medidas, x.medidas.apoios[0] / 2, 0.0):
                    soma(x.indice, s, y, parcela, f)
    saida = []
    for x in medidos:
        m = x.medidas
        caso = pp.Caso(por_area[0], por_area[1], tuple(pp.Forca(s, y, g, q) for (s, y), (g, q) in sorted(forcas[x.indice].items()) if g + q > 0.0))
        saida.append(PainelNaLaje(x.v.motivo, m.comprimento - sum(m.apoios) / 2, min(m.apoios), caso, _tem_vizinho(x.indice, plantas)))
    return saida


def _tem_vizinho(k: int, plantas) -> bool:
    perto = plantas[k].buffer(lpa.ENCOSTA, join_style=2)
    return any(i != k and perto.intersection(p).length > 1.0 for i, p in enumerate(plantas))


def _no_painel(x, angulo: float, px: float, py: float) -> tuple[float, float]:
    """(posição a partir do eixo do apoio da esquerda, distância à borda do painel)."""
    y0 = al._girado(x.planta, angulo).bounds[1]
    y = al._girado(Point(px, py), angulo).y - y0
    return x.posicao(px, py) - 0.3 * x.h + x.medidas.apoios[0] / 2, min(max(y, 0.0), x.medidas.largura)


def _recorte(q, n, secao, m) -> str:
    """Por que o recorte na planta tira o painel do cálculo; vazio quando não tira."""
    if abs(q.corte_0 - (n.painel.largura - q.corte_1)) > TOL:
        return "painel cortado de um lado só"
    local = al._girado(Polygon(q.contorno, q.furos), n.angulo)
    x0, y0, x1, y1 = local.bounds
    cortada = secao.cortada(m.largura)
    if cortada.problema:
        return cortada.problema
    for eixo in cortada.nervuras:
        if box(x0, y0 + eixo - secao.b_cima / 2, x1, y0 + eixo + secao.b_cima / 2).difference(local).area > 1e-4:
            return "a nervura do painel fica recortada: mude a direção, o lado do painel cortado ou a abertura"
    # o canto recortado no pilar fica na ponta, fora do vão que a mesa vence com a nervura
    if box(x0 + m.apoios[0] + secao.altura, y0, x1 - m.apoios[1] - secao.altura, y1).difference(local).area > 1e-4:
        return "abertura na mesa do painel, fora das pontas"
    return ""


# --- as peças ------------------------------------------------------------------------------------------------------------
def pecas(edificio, criterios=()) -> list[PecaPi]:
    """Todas as do edifício, armadas."""
    from estructo.modelo import pavimento_tipo as pt
    posicoes = pal.posicoes_do_pi(edificio)
    lidas: dict[tuple, tuple] = {}
    saida = []
    for posicao in posicoes:
        peca = PecaPi(posicao, max(posicao.capas))
        fcks = set()
        for pav_id, vez, laje_id, i in posicao.ocorrencias:
            pav = next(p for p in edificio.pavimentos if p.id == pav_id)
            if (pav_id, vez, laje_id) not in lidas:
                laje = pt.ler(next(x for x in pav.lajes if x.id == laje_id), pav_id, vez)
                lidas[pav_id, vez, laje_id] = laje.nome, solicitacoes(edificio, pav_id, laje, vez)
            nome, paineis = lidas[pav_id, vez, laje_id]
            paineis[i].peca = peca
            peca.paineis.append((nome, paineis[i]))
            fcks.add(float(edificio.fck_do_pavimento(pav)))
        verificados = [p for _nome, p in peca.paineis if not p.motivo]
        if verificados:
            peca.armado, peca.falha = _armar(_dados(edificio, criterios, posicao, peca.capa, min(fcks), verificados))
        saida.append(peca)
    _casar_conectores(saida)
    return saida


def _casar_conectores(lista: list[PecaPi]) -> None:
    """As peças de mesmo comprimento ficam com o menor dos espaçamentos: o conector de uma cai em frente ao da outra."""
    por_comprimento: dict[float, list[PecaPi]] = {}
    for p in lista:
        if p.armado is not None and p.armado.conector is not None and p.armado.conector.espacamento > 0.0:
            por_comprimento.setdefault(round(p.posicao.comprimento, 2), []).append(p)
    for iguais in por_comprimento.values():
        passo = min(p.armado.conector.espacamento for p in iguais)
        for p in iguais:                                                # o armado é guardado: não muda no lugar
            p.armado = replace(p.armado, conector=replace(p.armado.conector, espacamento=passo))


def verificar(edificio, pavimento_id: str, ocorrencia: int, criterios=()) -> dict[str, VerificacaoPi]:
    """Id da laje π → a verificação dos painéis dela nessa repetição do pavimento."""
    saida: dict[str, dict[int, PainelNaLaje]] = {}
    for peca in pecas(edificio, criterios):
        for (pav_id, vez, laje_id, i), (_nome, p) in zip(peca.posicao.ocorrencias, peca.paineis):
            if (pav_id, vez) == (pavimento_id, ocorrencia):
                saida.setdefault(laje_id, {})[i] = p
    return {k: VerificacaoPi([v[i] for i in sorted(v)]) for k, v in saida.items()}


@lru_cache(maxsize=512)
def _armar(dados: pp.DadosPainel) -> tuple[pp.PainelArmado | None, str]:
    """Guardada: o resto do edifício muda sem mudar a peça."""
    try:
        return pp.dimensionar(dados), ""
    except pp.PainelNaoAtende as erro:
        return None, str(erro)


def _dados(edificio, criterios, posicao, capa: float, fck_capa: float, paineis: list[PainelNaLaje]) -> pp.DadosPainel:
    from estructo.analitico.combinacoes import coeficientes_do_projeto
    from estructo.lajes import flecha_diferida as fd
    from estructo.lajes.hiperestatico import fator_modulo_servico
    from estructo.modelo import pre_moldado as pm
    from estructo.modelo.pecas_pre_moldadas import _criterio
    from estructo.vigas import els
    projeto = SimpleNamespace(criterios=criterios)

    def c(chave: str) -> float:
        return _criterio("pre_moldados_" + chave, edificio, criterios)
    vao = max(p.vao for p in paineis)
    casos = list(dict.fromkeys(x for p in paineis for x in _nas_duas_posicoes(p, vao, posicao.largura)))
    dif = fd.diferida_pelos_criterios(projeto, edificio)
    # sem a taxa de armadura comprimida, a favor da segurança, como na viga pré-moldada
    alfas = (dif.alfa_peso_proprio, dif.alfa_permanentes, 0.0) if dif.metodo == fd.ALFA_TQS else (fd.alfa_f(0.0, dif.t0_meses),) * 3
    psis = coeficientes_do_projeto(projeto, edificio)[1]
    caa = edificio.caa_projeto if edificio.caa_projeto in els.CAA else "II"
    return pp.DadosPainel(
        secao_pi.ler(posicao.secao.contorno).cortada(posicao.largura), posicao.comprimento, vao, min(p.apoio for p in paineis), capa,
        float(edificio.pre_moldado.laje.fck), fck_capa, pm.fck_da_fase(edificio, "laje", pm.SAQUE, criterios),
        pm.fck_da_fase(edificio, "laje", pm.LEVANTAMENTO, criterios), pm.cobrimento_da_peca(edificio, "laje") / 1000.0,
        casos[0].g, casos[0].q, casos[0].forcas, GAMA * sum(p.area for p in posicao.secao_cortada()), psis[1], psis[2],
        c("vigota_carga_construcao"), 0.0, c("dinamico"), c("gama_f"), c("gama_f_montagem"), c("ponta_gama_n"), c("hd_apoio"), els.CAA[caa],
        angulo_do_cabo=c("pi_angulo_do_cabo"), passo_do_conector=c("pi_conector"), vizinho=any(p.vizinho for p in paineis),
        alfas=alfas, fator_modulo=fator_modulo_servico(projeto, edificio), outros=tuple(casos[1:]))


def _nas_duas_posicoes(p: PainelNaLaje, vao: float, largura: float) -> list[pp.Caso]:
    """O carregamento no vão da peça, e o mesmo com ela girada de 180°."""
    folga = (vao - p.vao) / 2
    direto = tuple(pp.Forca(round(f.s + folga, 3), f.y, f.g, f.q) for f in p.caso.forcas)
    girado = tuple(sorted((pp.Forca(round(vao - f.s, 3), round(largura - f.y, 3), f.g, f.q) for f in direto), key=lambda f: (f.s, f.y)))
    return [pp.Caso(p.caso.g, p.caso.q, x) for x in (direto, girado)]


# --- avisos e textos -----------------------------------------------------------------------------------------------------
def avisos(edificio, criterios=()) -> list[tuple[str, str]]:
    from estructo.modelo.pecas_pre_moldadas import _nomes
    fora, passam, da_flecha, sem_alca, sem_conector = {}, {}, {}, {}, {}
    for peca in pecas(edificio, criterios):
        for laje, p in peca.paineis:
            if p.motivo:
                fora[f"{peca.nome} na {laje} ({p.motivo})"] = None
        if (peca.falha or peca.armado) and not peca.ok:
            passam[f"{peca.nome} ({peca.texto_da_falta})"] = None
        if peca.ok and peca.contraflecha > 0.0:
            da_flecha[f"{peca.nome} ({_n(peca.contraflecha * 100, 1)} cm)"] = None
        if peca.armado and peca.armado.sem_alca:
            sem_alca[f"{peca.nome} ({peca.armado.sem_alca})"] = None
        if peca.armado and peca.armado.conector and peca.armado.conector.espacamento <= 0.0:
            sem_conector[peca.nome] = None
        elif (postos := peca.conectores) is not None and not postos.ok:
            sem_conector[f"{peca.nome} (junto do recorte ou do furo)"] = None
    saida = []
    if fora:
        saida.append(("PRE-40", f"painéis π NÃO VERIFICADOS: {_nomes(list(fora))}."))
    if passam:
        saida.append(("PRE-41", f"painéis π que não atendem: {_nomes(list(passam))}."))
    if da_flecha:
        saida.append(("PRE-42", f"painéis π que precisam de contraflecha na fôrma: {_nomes(list(da_flecha))}."))
    if sem_alca:
        saida.append(("PRE-43", f"painéis π sem alça de barra lisa: {_nomes(list(sem_alca))}."))
    if sem_conector:
        saida.append(("PRE-44", f"painéis π em que o conector das mesas não leva a carga da montagem: {_nomes(list(sem_conector))}. "
                                "Aumente a mesa ou concrete a capa por igual nos painéis vizinhos."))
    return saida


def armadura(armado: pp.PainelArmado) -> list[tuple[str, str]]:
    """(onde, o quê) da armadura da peça inteira."""
    b, c = armado.baixo, armado.cima
    m = armado.mesa
    passos = list(dict.fromkeys(f"{_n(f.espacamento_cm, 1)}" for f in armado.faixas))
    saida = [("Embaixo, em cada nervura", f"{b.n} ø{_n(b.phi, 1)}"), ("Em cima, em cada nervura", f"{c.n} ø{_n(c.phi, 1)}"),
             ("Estribos da nervura", f"ø{_n(armado.estribo_mm, 1)} c/{' e '.join(passos)}" + (", até a capa" if armado.estribo_na_capa else "")),
             ("Tela da mesa", m.tela)]
    return saida + ([("Tela da capa, no local", m.tela_capa)] if m.tela_capa else [])


def texto_da_alca(armado: pp.PainelArmado) -> str:
    a = armado.alca
    return (f"ø{_n(a.phi, 1)} em aço liso A36, pernas de {_n(a.desce * 100, 0)} + {_n(a.perna * 100, 0)} cm com gancho" if a is not None
            else f"NÃO DIMENSIONADA: {armado.sem_alca}")


def texto_do_conector(armado: pp.PainelArmado) -> str:
    """Vazio quando o painel não tem."""
    x = armado.conector
    if x is None:
        return ""
    if x.espacamento <= 0.0:
        return "NÃO DIMENSIONADO: ele não leva a carga da montagem"
    n = len(x.posicoes(armado.dados.comprimento))
    return f"{n} em cada borda, com 2 ø{_n(jp.PHI, 1)} de {math.ceil(x.ancoragem * 100 - 1e-6)} cm a 45°"


def linhas_da_memoria(peca: PecaPi) -> list[str]:
    a = peca.armado
    d, reacao = a.dados, pp.reacao_em_servico(a.dados)
    linhas = [f"painel de {_n(d.comprimento)} m × {_n(d.secao.largura * 100, 0)} cm, altura de {_n(d.secao.altura * 100, 1)} cm, "
              + (f"mais capa de {_n(d.capa * 100, 1)} cm" if d.capa > 0.0 else "sem capa") + f"; vão entre os meios dos apoios = {_n(d.vao)} m; apoio de {_n(d.apoio * 100, 1)} cm",
              f"concreto: C{_n(d.fck, 0)} no painel ({_n(d.fck_saque, 1)} MPa no saque e {_n(d.fck_levantamento, 1)} MPa no içamento)"
              + (f" e C{_n(d.fck_capa, 0)} na capa" if d.capa > 0.0 else "") + f"; cobrimento de {_n(d.cobrimento * 1000, 0)} mm",
              "; ".join(f"{onde[0].lower()}{onde[1:]}: {o_que}" for onde, o_que in armadura(a))]
    linhas += [f"{c.nome}: {_n(c.solicitante)} ≤ {_n(c.resistente)} {c.unidade}{f' ({c.obs})' if c.obs else ''}, {100 * c.razao:.0f} %"
               if c.ok else f"{c.nome}: {_n(c.solicitante)} > {_n(c.resistente)} {c.unidade} NÃO ATENDE" for c in a.conferencias]
    return [*linhas, f"reação em serviço de {_n(reacao, 1)} kN em cada nervura; {_n(a.alca_kn, 1)} kN em cada uma das quatro alças, a "
                     f"{_n(d.distancia_da_alca)} m das pontas",
            *_da_alca(a), *_do_conector(a), *_dos_postos(peca),
            f"contraflecha na fôrma: {_n(peca.contraflecha * 100, 1)} cm" if peca.contraflecha > 0.0 else "sem contraflecha na fôrma"]


def _da_alca(a: pp.PainelArmado) -> list[str]:
    x = a.alca
    if x is None:
        return [f"alça: {texto_da_alca(a)}"]
    return [f"alça: {texto_da_alca(a)}; cabo a {_n(x.angulo, 0)}° ou mais; {_n(ai.GAMA_F, 1)} × {_n(ai.BETA, 1)} × {_n(x.carga, 1)} / sen {_n(x.angulo, 0)}° = "
            f"{_n(x.fd, 1)} ≤ {_n(x.frd, 1)} kN nas duas pernas; ancoragem de {_n(x.ancoragem * 100, 0)} cm em cada uma, no concreto do saque"]


def _do_conector(a: pp.PainelArmado) -> list[str]:
    x = a.conector
    if x is None:
        return []
    antes = "antes da capa" if a.dados.capa > 0.0 else "sem capa"
    if x.espacamento <= 0.0:
        return [f"conector entre as mesas: {_n(x.v)} kN/m {antes}, e cada um leva {_n(x.rd_vertical)} kN: não serve"]
    return [f"conector entre as mesas: {texto_do_conector(a)}, a {_n(x.espacamento)} m no máximo; {_n(x.v)} kN/m {antes}, {_n(x.vd)} ≤ "
            f"{_n(x.rd_vertical)} kN no mais carregado; ao longo da junta, {_n(x.rd_horizontal, 1)} kN em cada um"]


def _dos_postos(peca: PecaPi) -> list[str]:
    postos = peca.conectores
    if postos is None or not postos.mudou:
        return []
    rd = peca.armado.conector.rd_vertical
    return [f"conectores fora do recorte ou do furo: {len(postos.lugares)} no painel; o mais carregado leva {_n(postos.leva)} {'≤' if postos.ok else '>'} {_n(rd)} kN"
            + ("" if postos.ok else " NÃO ATENDE")]


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".rstrip("0").rstrip(".").replace(".", ",") if casas else f"{v:.0f}"
