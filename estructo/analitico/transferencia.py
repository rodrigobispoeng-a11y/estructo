"""S.3b: transferência das ações das lajes da grelha ao pórtico (ANA-02; MODELO-ANALITICO, seção 7). Sem Qt.

No Modelo IV a laje entra só na grelha do pavimento; o pórtico espacial leva vigas e pilares. A grelha resolvida dá,
em cada nó, a força e o momento que as barras de laje aplicam nele (o contrário dos esforços nas pontas delas). Esses
valores viram cargas concentradas (`CargaConcentrada`, S.3a) no pórtico, no ponto correspondente, sem levar a rigidez
da laje e sem repetir o peso das vigas (que o pórtico já recebe pelo `cargas.carregar_portico`):

- nó ligado a um vínculo da grelha (o apoio no pilar, direto ou por elo rígido G14): carga na ponta da barra do pilar
  no pórtico, na cota da grelha;
- nó de barra de viga da grelha (ou ligado a uma por elo rígido): carga na barra da mesma viga e ocorrência no pórtico
  cujo intervalo contém a abscissa do nó, no ponto do trecho deformável mais próximo dele;
- carga de outro elemento (laje, parede da K.4d, escada) aplicada na barra de viga da grelha: carga uniforme parcial
  na barra da mesma viga no pórtico, no trecho exato (S.3e, D-184: o TQS leva a carga sobre a viga ao pórtico como
  FUZLL com as distâncias ao início e ao fim; CT-D1, V26); o pedaço sem barra no pórtico (dentro do pilar), pela
  resultante concentrada;
- K.9d4: momento concentrado de uma escada na barra de viga (o da reação da escada em L, em U ou helicoidal e a torção do
  balanço): o mesmo momento na barra da viga do pórtico, no ponto mais próximo;
- parcela da carga pontual, de cobertura, de região ou de reservatório da LAJE que a grelha pôs na ponta de uma barra de
  viga (`cargas.PAPEL_DA_LAJE`): a mesma força e o mesmo momento na viga do pórtico, no ponto do nó;
- S.7d: nó com apoio no muro integrado (laje ou viga apoiada no topo do fuste, `grelha.ler_muros`): carga nodal
  (`CargaNodal`) no nó do topo do muro da mesma ocorrência no pórtico mais próximo em planta;
- S.7e2: nó com apoio no muro não integrado: a carga não vai ao pórtico; vai a `Transferencia.cargas_muros`
  (`esforcos_muro.CargaNoMuro`), carga do cálculo isolado do muro, no ponto da grelha;
- nó só de laje: a soma tem de ser nula (equilíbrio do nó); o que sobra é erro (a carga não pode sumir).
A mesma grelha (pelo hash) não se transfere duas vezes ao mesmo pórtico: erro S3-REPETIDA.

VI.10d3a (07/12/2026, OBRA-4): com `isolar=True` (o padrão de `transferir_edificio`), a grelha que não resolve
(`Bloqueado`, mecanismo, resíduo do solver) ou cuja transferência deixa erro (S3-SEM-DESTINO, S3-RESIDUO) fica de fora
sozinha: nada dela entra no pórtico, as outras grelhas entram inteiras e o pórtico leva o aviso S3-GRELHA-FORA com a
planta, a ocorrência e o motivo. Antes, uma grelha recusada derrubava a transferência de TODAS (OBRA-4: 6 de 10 plantas
recusadas e ΣFZ 39 % do TQS).

Mudar o ponto de aplicação de X para Q acrescenta o momento de transporte ΔM = (X − Q) × F (estática do corpo rígido;
Beer e Johnston, *Mecânica Vetorial para Engenheiros: Estática*, 9.ª ed., seção 3.16, sistema força-binário). Assim a
resultante e o momento total das cargas transferidas são os da laje, e o balanço (teste obrigatório do gerador,
MODELO-ANALITICO seção 7) confere os dois.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, replace

from estructo.analitico import grelha
from estructo.analitico import esforcos_muro as esm
from estructo.analitico import contrato as ct, rampas
from estructo.analitico.apoio_da_peca import MOTIVO_APOIO_DA_PECA
from estructo.analitico.cargas import MOTIVO_MOMENTO_ESCADA, PAPEL_DA_LAJE, PAPEL_NO_PILAR
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss
from estructo.modelo.requadros_na_planta import MOTIVO_APOIO as MOTIVO_NO_REQUADRO
from estructo.fundacoes.radier_estacas import tem_estaca
from estructo.normas import materiais_6118 as m6118

MOTIVO = "transferencia_grelha"
# resíduo de nó só de laje acima de TOL_RESIDUO × carga total: erro (S3-RESIDUO). VI.10b (D-1225, hipótese): a mesma
# precisão relativa que o solver aceita na solução (`nucleo.RESIDUO_RELATIVO`); antes 1e-9, abaixo do ruído da própria
# solução: numa obra real, barras de laje de 6 mm junto à face de viga (D-192) deixaram 1,9e-7 kN em nós só de laje no
# PP e bloquearam o pórtico inteiro.
TOL_RESIDUO = nu.RESIDUO_RELATIVO
TOL_RELATIVA = 1e-9           # resultante de nó abaixo disso × carga total: nada a transferir


@dataclass(frozen=True)
class Transferencia:
    portico: ct.AnalysisSnapshot
    # (pavimento, ocorrência, nível auxiliar, caso) → ((F, ΣF·y, ΣF·x) da laje na grelha, (idem) recebido pelo pórtico);
    # F para baixo, kN; momentos em kN·m, como `cargas.balanco`
    balanco: dict[tuple[str, int, int, str], tuple[tuple[float, float, float], tuple[float, float, float]]]
    diagnosticos: tuple[ct.Diagnostico, ...]
    cargas_muros: tuple = ()          # S.7e2: `esforcos_muro.CargaNoMuro` dos muros não integrados (o balanço as conta)
    # VI.10d3a: (pavimento, ocorrência, nível auxiliar, motivo) das grelhas deixadas de fora com `isolar=True`
    fora: tuple[tuple[str, int, int, str], ...] = ()


FORA = "S3-GRELHA-FORA"
# erros da própria transferência que, com `isolar`, tiram a grelha inteira do pórtico em vez de bloqueá-lo
ERROS_DA_GRELHA = frozenset({"S3-SEM-DESTINO", "S3-RESIDUO", "S3-CASO"})


def _soma(a, b):
    return tuple(x + y for x, y in zip(a, b))


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _vezes(a, k):
    return tuple(x * k for x in a)


def _vetorial(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _escalar(a, b):
    return sum(x * y for x, y in zip(a, b))


def _global(local, eixos):
    x, y, z = eixos
    return tuple(local[0] * x[k] + local[1] * y[k] + local[2] * z[k] for k in range(3))


def _parametro(snap, chave, padrao=None):
    return next((p.valor for p in snap.parametros if p.chave == chave), padrao)


ALEM_DA_PONTA = 1.0            # m: nó da grelha além da ponta da viga do pórtico, dentro do pilar (D-2125)
DESNIVEL_TOPO_MAXIMO = 3.0     # m: o topo do pilar que morre fica até um pé-direito da cota da planta (T.10h)


def topos_dos_muros(snap: ct.AnalysisSnapshot) -> dict[tuple[str, int], list[str]]:
    """S.7d: {(muro, ocorrência): nós do topo do fuste} dos muros integrados do pórtico."""
    nos = {n.id: n for n in snap.nos} if snap.cascas else {}
    por_muro = defaultdict(set)
    for c in snap.cascas:
        if c.trabalho == "muro_fuste" and c.origem:
            por_muro[(c.origem[0].elemento_id, c.origem[0].ocorrencia)] |= set(c.nos)
    saida = {}
    for chave, do_muro in por_muro.items():
        z = max(nos[n].z for n in do_muro)
        saida[chave] = sorted(n for n in do_muro if abs(nos[n].z - z) <= 1e-6)
    return saida


class _Portico:
    """Pontos de aplicação no pórtico: barras de viga por (viga, ocorrência) e nós de pilar por (pilar, cota)."""

    def __init__(self, snap: ct.AnalysisSnapshot) -> None:
        self.nos = {n.id: n for n in snap.nos}
        self.offsets = {o.id: o.vetor for o in snap.offsets}
        self.vigas = defaultdict(list)
        self.incidentes = defaultdict(list)
        for b in snap.barras:
            if b.tipo == "elo_rigido":
                continue
            self.incidentes[b.no_i].append(b)
            self.incidentes[b.no_j].append(b)
            o = b.origem[0] if b.origem else None
            if o is not None and o.motivo == "trecho_viga" and o.intervalo is not None:
                self.vigas[(o.elemento_id, o.ocorrencia)].append(b)
        self.pilar_nos = defaultdict(list)
        for n in snap.nos:
            for o in n.origem:
                if o.motivo != "vi_no_laje_lisa":        # D-2593: nó da laje no centro do pilar, sem lance
                    self.pilar_nos[o.elemento_id].append(n)
        self.topo_muro = topos_dos_muros(snap)            # S.7d

    def no_muro(self, muro_id, ocorrencia, x):
        """Nó do topo do muro mais próximo de x em planta, ou None."""
        nos = self.topo_muro.get((muro_id, ocorrencia))
        if not nos:
            return None
        return min(nos, key=lambda n: (math.hypot(self.nos[n].x - x[0], self.nos[n].y - x[1]), n))

    def ponto(self, no_id):
        n = self.nos[no_id]
        return (n.x, n.y, n.z)

    def trecho(self, b):
        """Pontas do trecho deformável (nó + offset)."""
        a = _soma(self.ponto(b.no_i), self.offsets[b.offset_i] if b.offset_i else (0.0, 0.0, 0.0))
        c = _soma(self.ponto(b.no_j), self.offsets[b.offset_j] if b.offset_j else (0.0, 0.0, 0.0))
        return a, c

    def na_viga(self, viga_id, ocorrencia, s, x):
        """(barra, posição, ponto Q) na viga do pórtico para a abscissa s e o ponto X; None se não há barra."""
        todas = self.vigas.get((viga_id, ocorrencia), ())
        candidatas = [b for b in todas if b.origem[0].intervalo[0] - 1e-6 <= s <= b.origem[0].intervalo[1] + 1e-6]
        if not candidatas and todas:
            # D-2125: o nó da grelha além da ponta da viga, dentro do pilar (apoio da D-2123 a face − 0,3·h e a laje
            # que cruza a viga lá dentro, D-2124), vai à ponta da barra mais perto, com o transporte ΔM = (X − Q) × F;
            # antes a grelha inteira da planta ficava fora do pórtico (S3-GRELHA-FORA)
            ini = min(b.origem[0].intervalo[0] for b in todas)
            fim = max(b.origem[0].intervalo[1] for b in todas)
            if ini - ALEM_DA_PONTA <= s < ini:
                s, candidatas = ini, [b for b in todas if abs(b.origem[0].intervalo[0] - ini) <= 1e-6]
            elif fim < s <= fim + ALEM_DA_PONTA:
                s, candidatas = fim, [b for b in todas if abs(b.origem[0].intervalo[1] - fim) <= 1e-6]
        if not candidatas:
            return None
        b = min(candidatas, key=lambda b: (0 if b.origem[0].intervalo[0] < s < b.origem[0].intervalo[1] else 1, b.id))
        a, c = self.trecho(b)
        comp = math.dist(a, c)
        u = _vezes(_sub(c, a), 1.0 / comp)
        pos = min(max(_escalar(_sub(x, a), u), 0.0), comp)
        return b, pos, _soma(a, _vezes(u, pos))

    def no_pilar(self, pilar_id, z):
        """(barra, posição, ponto Q) na ponta da barra do pilar que chega ao nó dele na cota z; prefere o lance de
        baixo (o pilar que sustenta a planta)."""
        opcoes = []
        for n in self.pilar_nos.get(pilar_id, ()):
            if abs(n.z - z) > 1e-6:
                continue
            for b in self.incidentes[n.id]:
                outro = self.nos[b.no_j if b.no_i == n.id else b.no_i]
                de_baixo = b.origem and b.origem[0].motivo == "lance_pilar" and outro.z < n.z
                opcoes.append((0 if de_baixo else 1, b.id, b, n.id))
        if not opcoes:
            # T.10h (VI.10, OBRA-2/OBRA-3): o pilar que morre na planta tem o nó do topo na cota levantada ou baixada
            # (`Pilar.desnivel_topo`, o topo mais alto das vigas e lajes que chegam), não na da planta. Sem nó na cota,
            # vale o nó do topo (sem lance para cima) até `DESNIVEL_TOPO_MAXIMO` dela; ΔM = (X − Q) × F leva a diferença
            topos = [n for n in self.pilar_nos.get(pilar_id, ()) if abs(n.z - z) <= DESNIVEL_TOPO_MAXIMO
                     and not any(b.origem and b.origem[0].motivo == "lance_pilar"
                                 and self.nos[b.no_j if b.no_i == n.id else b.no_i].z > n.z + 1e-6
                                 for b in self.incidentes[n.id])]
            for n in sorted(topos, key=lambda n: (abs(n.z - z), n.id))[:1]:
                for b in self.incidentes[n.id]:
                    if b.origem and b.origem[0].motivo == "lance_pilar":
                        opcoes.append((0, b.id, b, n.id))
        if not opcoes:
            return None
        _p, _i, b, no = min(opcoes, key=lambda t: t[:2])
        a, c = self.trecho(b)
        if b.no_i == no:
            return b, 0.0, a
        return b, math.dist(a, c), c


class _Corpos:
    """Nós ligados por elo rígido na grelha (união e busca). A barra rígida da peça pré-moldada não junta: o que chega ao ponto de
    apoio é carga da peça, não do pilar (PRE.6b)."""

    def __init__(self, snap: ct.AnalysisSnapshot, ignorar: str | None = None) -> None:
        fora = {ignorar, MOTIVO_APOIO_DA_PECA}
        self.pai = {n.id: n.id for n in snap.nos}
        for b in snap.barras:
            if b.tipo == "elo_rigido" and not (b.origem and b.origem[0].motivo in fora):
                self.pai[self.raiz(b.no_i)] = self.raiz(b.no_j)
        self.membros = defaultdict(list)
        for n in snap.nos:
            self.membros[self.raiz(n.id)].append(n.id)

    def raiz(self, n):
        while self.pai[n] != n:
            self.pai[n] = self.pai[self.pai[n]]
            n = self.pai[n]
        return n

    def do_no(self, n):
        return sorted(self.membros[self.raiz(n)])


def transferir(portico: ct.AnalysisSnapshot, grelhas, *, agregado: str = m6118.AGREGADO_PADRAO,
               metodo: str = "auto", isolar: bool = False, so_vigas: bool = False) -> Transferencia:
    """Resolve cada grelha (todos os casos dela) e acrescenta ao pórtico as cargas concentradas das lajes. Grelha
    bloqueada: `snapshot.Bloqueado`. Ponto sem correspondente no pórtico: diagnóstico de erro no pórtico devolvido (o
    solver não o resolve). `isolar` (VI.10d3a): a grelha que falha (exceção ou erro da transferência dela) fica de
    fora sozinha, com o aviso S3-GRELHA-FORA; `grelhas` pode trazer, no lugar da grelha, a tupla (pavimento,
    ocorrência, nível, exceção) da grelha que nem carregou. `so_vigas` (VI.3, ADR-0016): só as cargas de outros
    elementos sobre as vigas da grelha (D-184); as lajes já estão no pórtico com as cargas delas (Modelo VI)."""
    pt = _Portico(portico)
    casos_portico = {c.id for c in portico.casos}
    novas: list[ct.CargaConcentrada] = []
    novas_q: list[ct.CargaBarra] = []
    novas_n: list[ct.CargaNodal] = []
    nos_muros: list = []
    diag: list[ct.Diagnostico] = []
    balanco = {}
    rastros = []
    ja = {r[3] for r in _parametro(portico, "grelhas_transferidas", ())}
    fora = []

    def deixar_de_fora(pav, k, nivel, motivo):
        fora.append((pav, k, nivel, motivo))
        diag.append(ct.Diagnostico("aviso", FORA, f"lajes fora do pórtico (ocorrência {k}, nível {nivel}): a grelha "
                                   f"da planta não resolve ({motivo[:160]}); pilares, vigas e fundações ficam sem a "
                                   "carga dessas lajes até a grelha resolver (VI.10d3a)", pav))

    for g in grelhas:
        if isinstance(g, tuple):                          # VI.10d3a: grelha que não carregou (só com `isolar`)
            pav, k, nivel, erro = g
            deixar_de_fora(pav, k, nivel, _motivo(erro))
            continue
        pav, k = _parametro(g, "planta")
        nivel = _parametro(g, "nivel_auxiliar", 0)
        if g.hash in ja:
            diag.append(ct.Diagnostico("erro", "S3-REPETIDA", f"grelha {pav} ({k}, nível {nivel}) já "
                                       "transferida a este pórtico: as cargas dela não se somam de novo"))
            continue
        if not isolar:
            ja.add(g.hash)
            rastros.append((pav, k, nivel, g.hash))
            _transferir_grelha(g, pav, k, nivel, pt, casos_portico, novas, diag, balanco, agregado, metodo, novas_q,
                               novas_n, nos_muros, so_vigas)
            continue
        # VI.10d3a: a grelha entra inteira ou não entra; as listas próprias dela só se somam se tudo deu certo
        guardados = getattr(grelha._MESAS, "guardados", None) if portico.hash else None
        # RR.27 (16/12/2026): a mesma grelha no mesmo pórtico dá as mesmas cargas (a 2ª volta do D-2335 refaz só as
        # grelhas que a normal do pórtico muda)
        chave = ("transferencia", "grelha", portico.hash, g.hash, pav, k, nivel, agregado, metodo, so_vigas)
        if guardados is not None and chave in guardados:
            d_g, bal_g, nv, nq, nn, nm = guardados[chave]
        else:
            d_g, bal_g, nv, nq, nn, nm = [], {}, [], [], [], []
            try:
                _transferir_grelha(g, pav, k, nivel, pt, casos_portico, nv, d_g, bal_g, agregado, metodo, nq, nn,
                                   nm, so_vigas)
            except Exception as erro:                      # noqa: BLE001 (Bloqueado, Mecanismo, resíduo do solver)
                deixar_de_fora(pav, k, nivel, _motivo(erro))
                continue
            if guardados is not None:
                guardados[chave] = (d_g, bal_g, nv, nq, nn, nm)
        erros = [d for d in d_g if d.gravidade == "erro" and d.codigo in ERROS_DA_GRELHA]
        if erros:
            deixar_de_fora(pav, k, nivel, f"{erros[0].codigo}: {erros[0].mensagem}"
                           + (f" e mais {len(erros) - 1}" if len(erros) > 1 else ""))
            continue
        ja.add(g.hash)
        rastros.append((pav, k, nivel, g.hash))
        diag += d_g
        balanco.update(bal_g)
        novas += nv
        novas_q += nq
        novas_n += nn
        nos_muros += nm
    diagnosticos = tuple(sorted(set(portico.diagnosticos) | set(diag),
                                key=lambda d: (d.gravidade, d.codigo, d.elemento_id, d.mensagem)))
    anteriores = tuple(_parametro(portico, "grelhas_transferidas", ()))
    parametros = tuple(p for p in portico.parametros if p.chave != "grelhas_transferidas") + (
        ct.Parametro("grelhas_transferidas", tuple(sorted((*anteriores, *rastros))),
                     "S.3b: grelhas (pavimento, ocorrência, nível auxiliar, hash) transferidas ao pórtico (ANA-02)"),)
    ordem = ct.ordem_de_cargas(portico)                 # A2: pela geometria de quem recebe, não pelo id
    concentradas = tuple(sorted((*portico.cargas_concentradas, *novas), key=ordem))
    distribuidas = tuple(sorted((*portico.cargas, *novas_q), key=ordem))
    nodais = tuple(sorted((*portico.cargas_nodais, *novas_n), key=ordem))
    novo = replace(portico, cargas_concentradas=concentradas, cargas=distribuidas, diagnosticos=diagnosticos,
                   parametros=parametros, cargas_nodais=nodais)
    if portico.hash:                                    # PG.60: pórtico intermediário sem hash sai sem hash
        novo = ct.com_hash(novo)
    return Transferencia(novo, balanco, tuple(diag), tuple(sorted(nos_muros, key=lambda c: c.id)), tuple(fora))


def avisos_de_fora(edificio, portico: ct.AnalysisSnapshot, quem: str) -> list[str]:
    """VI.10d3a: um aviso por grelha deixada de fora (S3-GRELHA-FORA) no pórtico transferido, com o nome da planta."""
    nomes = {p.id: getattr(p, "nome", p.id) for p in edificio.pavimentos}
    return [f"{quem}: planta {nomes.get(d.elemento_id, d.elemento_id)}, {d.mensagem}"
            for d in portico.diagnosticos if d.codigo == FORA]


def _motivo(erro) -> str:
    texto = str(erro).strip() or type(erro).__name__
    return texto if isinstance(erro, ValueError) or texto.startswith(type(erro).__name__) else \
        f"{type(erro).__name__}: {texto}"


def _carregar(projeto, edificio, pav_id, k, nivel, isolar):
    if not isolar:
        return grelha.carregada(projeto, edificio, pav_id, k, nivel)
    try:
        return grelha.carregada(projeto, edificio, pav_id, k, nivel)
    except Exception as erro:                              # noqa: BLE001 (VI.10d3a: só esta planta fica de fora)
        return (pav_id, k, nivel, erro)


def _com_pilares_em_laje(projeto, edificio, grelhas: list, isolar: bool, normais: dict | None = None) -> list:
    """IP.2 (D-1371): a grelha da planta em que um pilar nasce em laje leva a carga dele (a descida das grelhas de cima
    mais o peso dos lances, `pilares_nascendo.carga_de_cima`, D-995) e a transfere ao pórtico pelas vigas que apoiam a
    laje. No pórtico a base desse pilar tem só o apoio vertical da laje (`portico.vinculo_da_base`), que não leva a carga
    adiante: sem isto as fundações perderiam a carga dos pisos de cima dele.
    VI.10b3l (D-1934, critério `grelha_transferencia_pilar_nascendo_viga`): o pilar que nasce em VIGA também carrega a
    grelha da transferência, pela descida, como a «carga estimada nas vigas de transição» do TQS (FOR0004M.GRE da
    Cobertura da OBRA-2: o P107 nasce na V124 com 9,5 tf na barra 43). A carga fica na barra da viga e não sobe ao
    pórtico (a transferência só leva as forças das barras de laje e as cargas distribuídas de outros elementos sobre a
    viga; o pórtico recebe o pilar pelo nó comum, D-20); muda só o quanto a laje leva a cada viga, porque a viga de
    transição deforma com a carga do pilar.
    VI.11z11 (D-2335): `normais` ({pilar: {caso: kN}}, `pilares_nascendo.normais_do_portico` de um pórtico já resolvido)
    dá a carga do pilar que nasce em VIGA pela normal do pórtico enrijecido, como a grelha do TQS que vai ao pórtico
    (obra-padrão, Transição: o P16 na V5 com 22,8 tf de PP no FOR0003M.GRE = normal do pórtico enrijecido; a descida
    dava 26,9 tf). O pilar que nasce em laje segue pela descida."""
    from estructo.analitico import pilares_nascendo as pn
    from estructo.analitico import vtn as vt
    from estructo import criterios as cr
    tipos = ("Laje", "Viga") if float(cr.valor_efetivo("grelha_transferencia_pilar_nascendo_viga", projeto.criterios,
                                                       edificio.norma, edificio=edificio.id).valor) >= 0.5 else ("Laje",)
    if not any(getattr(p, "nasce_em", "") in tipos for p in edificio.pilares):
        return grelhas
    # RR.23 (15/12/2026): cada grelha com a carga dos pilares sai uma vez (`carregadas`, pela grelha de origem) e os
    # casos dela se resolvem por `grelha.resolvido`, guardados pelo snapshot: a grelha de cima sem pilar nascendo é a
    # mesma que os processos de trabalho já resolveram (PG.16), e a grelha com pilar que a descida resolveu é a mesma
    # que `transferir` resolve depois. Antes cada uma se resolvia de novo (OBRA-7: ~30 s). Mesmas contas, mesma ordem.
    carregadas: dict = {}
    cache: dict = {}

    def com_carga(snap, pav_id, k):
        item = carregadas.get((pav_id, k))
        if item is None or item[0] is not snap:
            if normais and "Viga" in tipos:  # D-2335: o que nasce em viga pela normal do pórtico; em laje pela descida
                s = pn.carregar(projeto, edificio, snap, pav_id, k, resolver, normais, ("Viga",))
                s = pn.carregar(projeto, edificio, s, pav_id, k, resolver, None, ("Laje",), pela_descida=True)
            else:
                s = pn.carregar(projeto, edificio, snap, pav_id, k, resolver, None, tipos, pela_descida=True)
            item = carregadas[(pav_id, k)] = (snap, s)
        return item[1]

    def resolver(pav_id, k):
        if (pav_id, k) not in cache:
            s = com_carga(grelha.carregada(projeto, edificio, pav_id, k, 0), pav_id, k)
            if s.erros:
                raise ValueError(f"a grelha de cima não monta ({s.erros[0]})")
            cache[(pav_id, k)] = (s, vt.resolver_casos(s, lambda s_, caso: grelha.resolvido(s_, caso)))
        return cache[(pav_id, k)]
    saida = []
    for g in grelhas:
        if isinstance(g, tuple) or _parametro(g, "nivel_auxiliar", 0):
            saida.append(g)
            continue
        pav, k = _parametro(g, "planta")
        if not pn.nascendo_na_planta(edificio, pav, k, tipos) and not ("Viga" in tipos and pn.tirantes_na_planta(edificio, pav, k)):
            saida.append(g)
            continue
        try:
            s = com_carga(g, pav, k)
            if (pav, k) in cache and cache[(pav, k)][0] is not s:
                # RR.23: a mesma grelha com o hiperestático das RPUs (`_com_hiperestatico`): os outros casos são os
                # da grelha de cima já resolvida (mesma rigidez e mesmas cargas), como em `hiperestatico`
                grelha.herdar_resolvidos(cache[(pav, k)][0], s)
            saida.append(s)
        except Exception as erro:                          # noqa: BLE001 (grelha de cima que não resolve)
            if not isolar:
                raise
            saida.append((pav, k, 0, erro))
    return saida


def _com_hiperestatico(projeto, edificio, portico: ct.AnalysisSnapshot, grelhas: list) -> list:
    """VI.10b3d (D-1663): com o caso «Hiperestático de protensão» no pórtico (`hiperestatico.portico_com_hiperestatico`),
    a grelha do nível principal de cada pavimento com RPU leva o caso, e a ação das lajes chega ao pórtico como a das
    outras cargas (o «FORCAS»/«CARREG» do caso 5 no FOR0001.POR do TQS)."""
    from estructo.lajes import hiperestatico as hp
    if not any(c.id == hp.CASO for c in portico.casos):
        return grelhas
    pavs = {p.id: p for p in edificio.pavimentos if getattr(p, "rpus", None)}
    saida = []
    for g in grelhas:
        if isinstance(g, tuple) or _parametro(g, "nivel_auxiliar", 0):
            saida.append(g)
            continue
        pav, _k = _parametro(g, "planta")
        saida.append(hp.grelha_da_transferencia(projeto, edificio, g, pavs[pav]) if pav in pavs else g)
    return saida


def _rigidez_acoplada(portico: ct.AnalysisSnapshot, v) -> list | None:
    """IP.2i (D-1377): a rigidez 3 × 3 (UZ, RX, RY) da mola acoplada da laje no vínculo (k = E × coef, D-183, com o
    fator de módulo do material, D-261), ou None se o vínculo não a tem."""
    from estructo.analitico.solver.snapshot import modulos_do_material
    regra = v.mola_regra
    if regra is None or regra.regra != "laje_IP2i" or not regra.coeficientes:
        return None
    mat = next((m for m in portico.materiais if m.id == regra.material_id), None)
    if mat is None:
        return None
    e = modulos_do_material(mat)[0]                        # sem o fator do pórtico: a rigidez da grelha (o chamador multiplica)
    gls = ("UZ", "RX", "RY")
    k = [[0.0] * 3 for _ in range(3)]
    for a, b, c in regra.coeficientes:
        i, j = gls.index(a), gls.index(b)
        k[i][j] = k[j][i] = e * c
    return k


def _giros_da_laje(projeto, edificio, portico: ct.AnalysisSnapshot, grelhas: list) -> list:
    """IP.2e (D-1373): o giro que a laje carregada impõe à base do pilar que nasce nela. Com a mola da laje (D-1372) a
    base é o equivalente de Thévenin da grelha no ponto: mola k em série com o giro θ0 da laje sem o pilar (a grelha da
    planta só com as cargas dela, antes da carga do pilar). No pórtico entra como momento nodal M = k·θ0 por caso, em
    RX e RY (sem o nó do pilar a base giraria θ0; Soriano, *Análise de Estruturas*, cap. 5, superposição). Critério
    `portico_giro_da_laje` (0 desliga). IP.2k (D-1410): com `portico_recalque_da_laje` (padrão 1) entra também o
    recalque uz0 da laje carregada no ponto (força kz·uz0, ou a linha de K·u0 com a mola acoplada), como a base do
    pilar no Modelo VI do TQS, que desce com a laje (OBRA-10 P302: −29,6 mm no FOR0001.RSX); com 0, só os giros
    (hipótese D-1373)."""
    from estructo.analitico import combinacoes as cm
    from estructo.analitico import mola_laje as ml
    if float(_parametro(portico, "portico_giro_da_laje", 0.0) or 0.0) < 0.5:
        return []
    pilares = {p.id: p for p in edificio.pilares if getattr(p, "nasce_em", "") == "Laje"}
    if not pilares:
        return []
    recalque = float(_parametro(portico, "portico_recalque_da_laje", 0.0) or 0.0) >= 0.5      # IP.2k (D-1410)
    casos = {c.id for c in portico.casos}
    por_planta = {}
    for g in grelhas:
        if isinstance(g, tuple) or _parametro(g, "nivel_auxiliar", 0):
            continue
        por_planta[tuple(_parametro(g, "planta"))] = g
    resolvidas: dict = {}
    reduzidas: dict = {}
    saida = []
    for v in portico.vinculos:
        o = next((o for o in v.origem if o.motivo == "base_pilar" and o.elemento_id in pilares), None)
        molas = dict(v.molas)
        kmat = _rigidez_acoplada(portico, v)               # IP.2i (D-1377), K da grelha (sem o fator do pórtico)
        if o is None or (kmat is None and ("RX" not in molas or "RY" not in molas)):
            continue
        pilar = pilares[o.elemento_id]
        chave = (pilar.nasce_pavimento_id, o.ocorrencia)
        g = por_planta.get(chave)
        if g is None or g.erros:
            continue
        no_pt = portico.no(v.no)
        # RR.23 (15/12/2026): a grelha reduzida uma vez por planta, e o mestre posto nela; dá o mesmo snapshot (hash
        # igual) que reduzir a grelha com o mestre de cada pilar (o elo rígido não se reduz e a redução não muda nós
        # nem tipos), sem refazer a redução e o hash da grelha inteira por pilar
        if chave not in reduzidas:
            reduzidas[chave] = ml.reduzida(g, *ml.reducoes(projeto, edificio),                   # IP.2g (D-1375): rigidez da mola
                                           ml.redutores_proprios(projeto, edificio, *chave))
        # IP.2h (D-1376): o mesmo nó mestre da mola, com a mesa rígida na seção do pilar
        gm, no_g = ml.com_mestre(reduzidas[chave], (no_pt.x, no_pt.y), ml.raio_do_pilar(pilar))
        if no_g is None:
            continue
        # RR.23: guardado pela grelha (hash): os pilares sem mestre (nó de laje mais perto) resolvem a mesma
        if gm.hash not in resolvidas:
            try:
                resolvidas[gm.hash] = cm.resolver_casos(gm)
            except Exception:                              # noqa: BLE001 (grelha que não resolve: sem giro)
                resolvidas[gm.hash] = {}
        origem = (ct.OrigemAnalitica(pilar.id, 0, "carga", None, o.ocorrencia, 1, "giro_da_laje"),)
        for caso, r in resolvidas[gm.hash].items():
            if caso not in casos or no_g not in r.deslocamentos:
                continue
            d = r.deslocamentos[no_g]
            uz0 = float(d[2]) if recalque else 0.0        # IP.2k (D-1410); sem o critério, recalque fora (D-1373)
            f = (0.0, 0.0, 0.0)
            if kmat is None:
                m = (molas["RX"] * float(d[3]), molas["RY"] * float(d[4]), 0.0)
                f = (0.0, 0.0, molas.get("UZ", 0.0) * uz0)
            else:                                          # IP.2i (D-1377): K·u0 com os termos cruzados
                u0 = (uz0, float(d[3]), float(d[4]))
                # a laje dentro do pórtico (TQS) tem K e u0 com o mesmo E: K·u0 é o da grelha (o fator do pórtico some)
                ku = [sum(kmat[i][j] * u0[j] for j in range(3)) for i in range(3)]
                f, m = (0.0, 0.0, ku[0]), (ku[1], ku[2], 0.0)
            if abs(m[0]) + abs(m[1]) + abs(f[2]) > 1e-9:
                saida.append(ct.CargaNodal(ct.id_curto("GL", caso, v.no), caso, v.no, f, m, origem))
    return saida


def transferir_edificio(projeto, edificio, portico: ct.AnalysisSnapshot, *,
                        agregado: str = m6118.AGREGADO_PADRAO, metodo: str = "auto",
                        isolar: bool = True, normais: dict | None = None) -> Transferencia:
    """O pórtico carregado (`cargas.carregar_portico`) com as lajes e escadas de todas as ocorrências e níveis
    auxiliares: gera e carrega a grelha de cada planta que tem laje ou escada e transfere. O aviso K4-LAJES-PORTICO
    sai (as lajes chegaram); fica o S3-TRANSFERIDA, que diz como a carga sobre a viga chega (D-184).
    `isolar` (VI.10d3a): a grelha que falha fica de fora sozinha (S3-GRELHA-FORA, `Transferencia.fora`); com False,
    a primeira falha sobe como antes (o cálculo isolado do muro, que precisa de todas).
    `normais` (D-2335): a carga do pilar que nasce em viga na grelha pela normal de um pórtico já resolvido
    (`_com_pilares_em_laje`)."""
    # PG.74: também fora do global num contexto só, para a grelha do andar repetido ser a mesma nos dois caminhos
    with grelha.mesas_guardadas():
        return _transferir_edificio(projeto, edificio, portico, agregado, metodo, isolar, normais)


def _transferir_edificio(projeto, edificio, portico, agregado, metodo, isolar, normais) -> Transferencia:
    # PG.16: as mesmas grelhas de antes, na mesma ordem, guardadas no processamento global (`grelha.carregada`)
    grelhas = [_carregar(projeto, edificio, pav_id, k, nivel, isolar)
               for pav_id, k, nivel in grelha.grelhas_da_transferencia(edificio)]
    if getattr(edificio, "modelo_estrutural", "IV") == "VI":     # VI.2b/VI.3 (ADR-0016): lajes dentro do pórtico
        from estructo.analitico import modelo_vi
        return modelo_vi.transferir_vi(projeto, edificio, portico, grelhas, agregado=agregado, metodo=metodo,
                                       isolar=isolar)
    # RR.21: as grelhas se resolvem de novo em cada passo abaixo (mesma rigidez, outras cargas): a memória da geometria
    # e da rigidez guarda os elementos de todas durante a transferência
    # RR.22: e a memória dos textos do hash guarda os itens de todas (cada passo refaz o hash de cada grelha), com
    # folga para os itens novos dos passos (o dobro)
    from estructo.analitico.solver import nucleo
    cheias = [g for g in grelhas if not isinstance(g, tuple)]
    itens = sum(len(g.barras) + len(g.nos) + len(g.cargas) + len(g.cargas_concentradas) + len(g.engastamentos)
                + len(g.cargas_nodais) + len(g.vinculos) for g in cheias)
    with nucleo.memorias_ampliadas(sum(len(g.barras) for g in cheias)), ct.textos_ampliados(2 * itens):
        return _transferir_modelo_iv(projeto, edificio, portico, grelhas, agregado, metodo, isolar, normais)


def _guardado(nome, chave, conta):
    """RR.27 (16/12/2026): `conta()` guardada no contexto do global (`grelha.mesas_guardadas`) por `chave` (hashes do
    pórtico e das grelhas, o edifício e os critérios): a 2ª volta do pórtico (D-2335) repete o hiperestático e os
    giros das grelhas, que não dependem da normal do pórtico, com as mesmas entradas. Fora do global, a conta."""
    guardados = getattr(grelha._MESAS, "guardados", None)
    if guardados is None:
        return conta()
    k = ("transferencia", nome, chave)
    if k not in guardados:
        guardados[k] = conta()
    return guardados[k]


def _chave_grelhas(projeto, edificio, portico, grelhas) -> tuple:
    return (id(edificio), grelha._chave_criterios(projeto), portico.hash,
            tuple(g.hash if not isinstance(g, tuple) else (g[0], g[1], g[2], repr(g[3])) for g in grelhas))


def _transferir_modelo_iv(projeto, edificio, portico, grelhas, agregado, metodo, isolar,
                          normais: dict | None = None) -> Transferencia:
    grelhas = _guardado("hiperestatico", _chave_grelhas(projeto, edificio, portico, grelhas),
                        lambda: _com_hiperestatico(projeto, edificio, portico, grelhas))
    giros = _guardado("giros", _chave_grelhas(projeto, edificio, portico, grelhas),
                      lambda: _giros_da_laje(projeto, edificio, portico, grelhas))
    grelhas = _com_pilares_em_laje(projeto, edificio, grelhas, isolar, normais)
    t = transferir(portico, grelhas, agregado=agregado, metodo=metodo, isolar=isolar)
    if giros:
        nodais = tuple(sorted((*t.portico.cargas_nodais, *giros), key=ct.ordem_de_cargas(t.portico)))
        t = replace(t, portico=ct.com_hash(replace(t.portico, cargas_nodais=nodais)))
    aviso = ct.Diagnostico("aviso", "S3-TRANSFERIDA", "cargas das lajes e escadas transferidas da grelha ao pórtico "
                           "(ANA-02, S.3b); parede ou escada sobre a viga chega à viga do pórtico como carga "
                           "distribuída no trecho exato (D-184, S.3e)")
    diagnosticos = tuple(sorted({d for d in t.portico.diagnosticos if d.codigo != "K4-LAJES-PORTICO"} | {aviso},
                                key=lambda d: (d.gravidade, d.codigo, d.elemento_id, d.mensagem)))
    return replace(t, portico=ct.com_hash(replace(t.portico, diagnosticos=diagnosticos)))


def _transferir_grelha(g, pav, k, nivel, pt: _Portico, casos_portico, novas, diag, balanco, agregado, metodo,
                       novas_q, novas_n, nos_muros, so_vigas=False):
    nos = {n.id: n for n in g.nos}
    barras = {b.id: b for b in g.barras}
    corpos = _Corpos(g, ignorar=grelha.MOTIVO_CANTO_NO_DA_VIGA)
    # D-2369: elo do nó da viga ao centro do pilar (a linha da laje que corta o canto do pilar): (nó da viga, outro)
    elos_da_viga = [b for b in g.barras if b.tipo == "elo_rigido" and b.origem
                    and b.origem[0].motivo == grelha.MOTIVO_CANTO_NO_DA_VIGA]
    apoio = {v.no: v for v in g.vinculos}
    da_viga = defaultdict(list)                      # nó → barras de viga da grelha que chegam nele
    vigas_da_grelha = set()
    for b in g.barras:
        if b.tipo == "grelha_viga":
            da_viga[b.no_i].append(b)
            da_viga[b.no_j].append(b)
            vigas_da_grelha.add(b.origem[0].elemento_id)
    lajes = [b for b in g.barras if b.tipo == "grelha_laje"]
    offsets = {o.id: o.vetor for o in g.offsets}

    def ponto(no_id):
        n = nos[no_id]
        return (n.x, n.y, n.z)

    def abscissa(b, no_id):
        o = b.origem[0]
        s0, s1 = o.intervalo
        inicio = s0 if o.sentido >= 0 else s1
        fim = s1 if o.sentido >= 0 else s0
        return inicio if no_id == b.no_i else fim

    def destino(no_id):
        """('pilar', id) | ('viga', barra da grelha, nó da viga) | None."""
        membros = corpos.do_no(no_id)
        for m in membros:
            if m in apoio and apoio[m].origem[0].motivo not in (rampas.MOTIVO_APOIO_VIGA_INCLINADA, MOTIVO_NO_REQUADRO):    # D-3127, D-4510: ali a laje segue na viga
                o = apoio[m].origem[0]
                tipo = {"apoio_muro_grelha": "muro", "apoio_muro_isolado": "muro_isolado",
                        grelha.MOTIVO_BASE_ELASTICA: "solo", rampas.MOTIVO_APOIO_RAMPA: "solo"}.get(
                            o.motivo, "solo" if tem_estaca(apoio[m]) else "pilar")
                return (tipo, o.elemento_id)
        if da_viga.get(no_id):
            return ("viga", min(da_viga[no_id], key=chave_barra), no_id)
        for m in membros:
            if da_viga.get(m):
                return ("viga", min(da_viga[m], key=chave_barra), m)
        return None

    def chave_barra(b):
        """VI.10b5 (C9): no nó onde chegam duas vigas, a que recebe a carga sai da geometria da barra (pontas e
        trecho), não do id, que muda a cada importação; o id só desempata barras sobrepostas."""
        pontas = tuple(sorted((tuple(ct.arred(v) for v in ponto(b.no_i)), tuple(ct.arred(v) for v in ponto(b.no_j)))))
        return (pontas, tuple(ct.arred(v) for v in (b.origem[0].intervalo or ())), b.id)

    def do_solo_as_vigas():
        """D-3124 (FOR0003M.GRE × FOR0001.POR da OBRA-8, TQS V26, Térreo): {nó com mola do solo: (barra de viga da grelha, abscissa,
        ponto do eixo)}. No pórtico do Modelo IV o TQS soma, ao que a laje entrega à viga, a reação das molas dos nós que têm nela a viga
        mais perto do contorno, só a força. Vale para a laje sobre base elástica em que toda linha da malha termina em viga ou pilar;
        com bordo livre ou muro (radier, faixa sobre o solo) a reação fica no solo (D-2090)."""
        no_solo = {v.no: v.origem[0].elemento_id for v in g.vinculos if v.origem and v.origem[0].motivo == grelha.MOTIVO_BASE_ELASTICA}
        if so_vigas or not no_solo or float(_parametro(g, "grelha_base_elastica_volta_as_vigas", 0.0) or 0.0) < 0.5:
            return {}
        grau, da_laje = defaultdict(int), defaultdict(set)
        for b in lajes:
            for n in (b.no_i, b.no_j):
                grau[n] += 1
                da_laje[b.origem[0].elemento_id].add(n)
        saida = {}
        for laje in sorted(set(no_solo.values())):
            pontas = [destino(n) for n in sorted(da_laje[laje]) if grau[n] == 1 or da_viga.get(n)]
            if any(p is None or p[0] not in ("viga", "pilar") for p in pontas):
                continue
            vigas = {p[1].origem[0].elemento_id for p in pontas if p[0] == "viga"}
            trechos = [(b, *_trecho(g, b, offsets)) for b in g.barras if b.tipo == "grelha_viga" and b.origem[0].elemento_id in vigas]
            for no_id in (n for n, dono in no_solo.items() if dono == laje) if trechos else ():
                x, opcoes = ponto(no_id), []
                for b, a, d in trechos:
                    u = (d[0] - a[0], d[1] - a[1])
                    comp2 = u[0] ** 2 + u[1] ** 2
                    r = min(max(((x[0] - a[0]) * u[0] + (x[1] - a[1]) * u[1]) / comp2, 0.0), 1.0) if comp2 > 1e-12 else 0.0
                    q = _soma(a, _vezes(_sub(d, a), r))
                    s_i, s_j = abscissa(b, b.no_i), abscissa(b, b.no_j)
                    opcoes.append((round(math.hypot(x[0] - q[0], x[1] - q[1]), 6), chave_barra(b), b, s_i + r * (s_j - s_i), q))
                saida[no_id] = min(opcoes, key=lambda o: o[:2])[2:]
        return saida

    def aplicar(caso, alvo, x, f, m, ident, origem):
        """Carga (f, m) no ponto x da grelha levada ao pórtico; devolve (F, M) aplicados (momento sobre a origem)."""
        if alvo[0] == "solo":                                 # BE.1 (D-2090): a mola da base elástica leva ao solo
            return f, _soma(m, _vetorial(x, f))
        if alvo[0] == "muro_isolado":                         # S.7e2: carga do cálculo isolado do muro
            nos_muros.append(esm.CargaNoMuro(ct.id_curto("M", MOTIVO, caso, pav, k, nivel, ident), alvo[1], k, caso,
                                             tuple(ct.arred(v) for v in x), tuple(ct.arred(v) for v in f),
                                             tuple(ct.arred(v) for v in m), "grelha"))
            return f, _soma(m, _vetorial(x, f))
        if alvo[0] == "muro":                                 # S.7d: nó do topo do muro, carga nodal
            no = pt.no_muro(alvo[1], k, x)
            if no is None:
                diag.append(ct.Diagnostico("erro", "S3-SEM-DESTINO", f"transferência da grelha: muro {alvo[1]} "
                                           f"(ocorrência {k}) sem nós no pórtico", alvo[1]))
                return None
            q = pt.ponto(no)
            m_total = _soma(m, _vetorial(_sub(x, q), f))      # ΔM = (X − Q) × F
            novas_n.append(ct.CargaNodal(ct.id_curto("N", MOTIVO, caso, pav, k, nivel, ident), caso, no,
                                         tuple(ct.arred(v) for v in f), tuple(ct.arred(v) for v in m_total), origem))
            return f, _soma(m_total, _vetorial(q, f))
        if alvo[0] == "pilar":
            onde = pt.no_pilar(alvo[1], x[2])
            texto = f"pilar {alvo[1]} sem nó no pórtico na cota {x[2]:g} m"
        else:
            b = alvo[1]
            s = (sum(b.origem[0].intervalo) / 2 if alvo[2] is None else alvo[2] if isinstance(alvo[2], float) else abscissa(b, alvo[2]))
            onde = pt.na_viga(b.origem[0].elemento_id, k, s, x)
            texto = f"viga {b.origem[0].elemento_id} (ocorrência {k}) sem barra no pórtico na abscissa {s:g} m"
        if onde is None:
            diag.append(ct.Diagnostico("erro", "S3-SEM-DESTINO", f"transferência da grelha: {texto}",
                                       alvo[1] if alvo[0] == "pilar" else alvo[1].origem[0].elemento_id))
            return None
        barra, pos, q = onde
        m_total = _soma(m, _vetorial(_sub(x, q), f))          # ΔM = (X − Q) × F
        novas.append(ct.CargaConcentrada(ct.id_curto("C", MOTIVO, caso, pav, k, nivel, ident), caso, barra.id,
                                         ct.arred(pos), tuple(ct.arred(v) for v in f),
                                         tuple(ct.arred(v) for v in m_total), origem))
        return f, _soma(m_total, _vetorial(q, f))

    def distribuir(caso, cb, b, a, d, origem):
        """S.3e (D-184; CT-D1, TQS V26: FUZLL na barra da viga com as distâncias exatas): a carga uniforme da barra de
        viga da grelha vira carga uniforme parcial nas barras da mesma viga e ocorrência do pórtico, no pedaço que cada
        uma cobre (projeção do trecho da grelha no eixo do trecho deformável dela). Desvio entre os eixos: momento de
        transporte ΔM = (X − Q) × F concentrado no meio do pedaço. Pedaço sem barra no pórtico (dentro do pilar): a
        resultante dele, concentrada, como antes. Devolve os (F, M sobre a origem) aplicados."""
        viga_id = b.origem[0].elemento_id
        s0, s1 = sorted(b.origem[0].intervalo)
        comp_g = math.dist(a, d)
        feitos, cobertos = [], []
        for bp in sorted(pt.vigas.get((viga_id, k), ()), key=lambda x: (sorted(x.origem[0].intervalo), x.id)):
            i0, i1 = sorted(bp.origem[0].intervalo)
            if i1 <= s0 + 1e-9 or i0 >= s1 - 1e-9:
                continue
            pa_, pc_ = pt.trecho(bp)
            comp = math.dist(pa_, pc_)
            if comp <= 1e-12 or comp_g <= 1e-12:
                continue
            u = _vezes(_sub(pc_, pa_), 1.0 / comp)
            ta, td = _escalar(_sub(a, pa_), u), _escalar(_sub(d, pa_), u)
            if abs(td - ta) <= 1e-12:
                continue
            lo, hi = max(min(ta, td), 0.0), min(max(ta, td), comp)
            if hi - lo <= 1e-9:
                continue
            fator = comp_g / abs(td - ta)                      # carga por metro do eixo do pórtico
            q = _vezes(cb.q, fator)
            ident = ct.id_curto("C", MOTIVO, caso, pav, k, nivel, cb.id, bp.id)
            novas_q.append(ct.CargaBarra(ident, caso, bp.id, tuple(ct.arred(v) for v in q), origem,
                                         (ct.arred(lo), ct.arred(hi))))
            F = _vezes(q, hi - lo)
            meio_p = _soma(pa_, _vezes(u, (lo + hi) / 2))
            t_meio = ((lo + hi) / 2 - ta) / (td - ta)
            meio_g = _soma(a, _vezes(_sub(d, a), t_meio))
            dm = _vetorial(_sub(meio_g, meio_p), F)
            if max(map(abs, dm)) > 1e-12:
                novas.append(ct.CargaConcentrada(ct.id_curto("C", MOTIVO, caso, pav, k, nivel, cb.id, bp.id, "dm"),
                                                 caso, bp.id, ct.arred((lo + hi) / 2), (0.0, 0.0, 0.0),
                                                 tuple(ct.arred(v) for v in dm), origem))
            feitos.append((F, _soma(dm, _vetorial(meio_p, F))))
            cobertos.append(tuple(sorted(((lo - ta) / (td - ta), (hi - ta) / (td - ta)))))
        livres, t = [], 0.0                                  # partes do trecho da grelha sem barra no pórtico
        for c0, c1 in sorted(cobertos):
            if c0 > t + 1e-9:
                livres.append((t, c0))
            t = max(t, c1)
        if t < 1.0 - 1e-9:
            livres.append((t, 1.0))
        for j, (t0, t1) in enumerate(livres):
            x = _soma(a, _vezes(_sub(d, a), (t0 + t1) / 2))
            feito = aplicar(caso, ("viga", b, None), x, _vezes(cb.q, comp_g * (t1 - t0)), (0.0, 0.0, 0.0),
                            f"{cb.id}|{j}", origem)
            if feito:
                feitos.append(feito)
        return feitos

    do_solo = do_solo_as_vigas()

    def resumo(F, M):
        # F vertical para baixo e os momentos dela como em `cargas.balanco`: ΣF·y = −Mx, ΣF·x = My (M sobre a origem)
        return (float(-F[2]), float(-M[0]), float(M[1]))

    for c in g.casos:
        caso = c.id
        if caso not in casos_portico:
            diag.append(ct.Diagnostico("erro", "S3-CASO", f"caso {caso} da grelha não existe no pórtico"))
            continue
        forca = defaultdict(lambda: ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)))
        origem_no = defaultdict(set)
        entrada_f, entrada_m = (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
        if so_vigas:                                     # VI.3: a laje está no pórtico; sem resolver a grelha
            r = None
        elif agregado == m6118.AGREGADO_PADRAO and metodo == "auto":     # PG.16: o resultado guardado no global
            r = grelha.resolvido(g, caso)
        else:
            r = ss.resolver_snapshot(g, caso, agregado=agregado, metodo=metodo)
        for b in (lajes if r is not None else ()):
            e, eixos = r.esforcos[b.id], r.eixos[b.id]
            for no_id, fl, ml, off in ((b.no_i, e[0:3], e[3:6], b.offset_i), (b.no_j, e[6:9], e[9:12], b.offset_j)):
                f = _vezes(_global(fl, eixos), -1.0)           # a barra no nó: o contrário do esforço na ponta
                m = _vezes(_global(ml, eixos), -1.0)
                if off:
                    m = _soma(m, _vetorial(offsets[off], f))
                acc = forca[no_id]
                forca[no_id] = (_soma(acc[0], f), _soma(acc[1], m))
                o = b.origem[0]
                origem_no[no_id].add((o.elemento_id, o.elemento_revisao))
        for cc in (g.cargas_concentradas if r is not None else ()):
            # D-1675: a carga pontual sobre pilar que o pórtico já recebe no lance (D-461) não sobe de novo pela ponta
            # da barra de laje em que a grelha a pôs: sai da força do nó (com o momento do braço rígido, se houver)
            b = barras.get(cc.barra_id)
            if (cc.caso != caso or b is None or b.tipo != "grelha_laje" or not cc.origem
                    or cc.origem[0].papel != PAPEL_NO_PILAR):
                continue
            _a, _d = _trecho(g, b, offsets)
            no_id, off = ((b.no_i, b.offset_i) if cc.posicao <= math.dist(_a, _d) / 2 else (b.no_j, b.offset_j))
            if destino(no_id) is None:            # a grelha só marca a ponta no apoio; nó solto não se desconta
                continue
            m = cc.momento if not off else _soma(cc.momento, _vetorial(offsets[off], cc.forca))
            acc = forca[no_id]
            forca[no_id] = (_soma(acc[0], _vezes(cc.forca, -1.0)), _soma(acc[1], _vezes(m, -1.0)))
        for el_ in (elos_da_viga if r is not None else ()):
            # D-2369 (FOR0003M.GRE/.POR do TQS V25, Piso 1 do modelo de geometria especial): o TQS leva à viga, no nó
            # dela preso ao centro do pilar (RIGID 1015), a força de todas as barras que não são da viga (nervura 1017 e
            # o RIGID): o salto do cortante da viga, 2,02 tf no PP (FCZLL de +19,8 kN na V1 do pórtico VTN). Aqui o
            # elo não tem esforço: a força dele sai do equilíbrio do nó, F_elo = Σ esforços das barras da viga na
            # ponta − Σ forças das lajes no nó, e o centro (o outro nó do elo, apoio) recebe o contrário, com o momento
            # de transporte (X_viga − X_centro) × F_elo
            nv, no_ = (el_.no_i, el_.no_j) if da_viga.get(el_.no_i) else (el_.no_j, el_.no_i)
            fv, mv = (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
            for b in da_viga.get(nv, ()):
                e, eixos = r.esforcos[b.id], r.eixos[b.id]
                fl, ml, off = (e[0:3], e[3:6], b.offset_i) if b.no_i == nv else (e[6:9], e[9:12], b.offset_j)
                f, m = _global(fl, eixos), _global(ml, eixos)
                if off:
                    m = _soma(m, _vetorial(offsets[off], f))
                fv, mv = _soma(fv, f), _soma(mv, m)
            f_lajes, m_lajes = forca[nv]
            f_elo, m_elo = _sub(fv, f_lajes), _sub(mv, m_lajes)
            forca[nv] = (fv, mv)
            acc = forca[no_]
            m_no = _soma(m_elo, _vetorial(_sub(ponto(nv), ponto(no_)), f_elo))
            forca[no_] = (_sub(acc[0], f_elo), _sub(acc[1], m_no))
            o = el_.origem[0]
            origem_no[nv].add((o.elemento_id, o.elemento_revisao))
            origem_no[no_].add((o.elemento_id, o.elemento_revisao))
        cargas_viga = []
        for cb in g.cargas:
            if cb.caso != caso:
                continue
            b = barras[cb.barra_id]
            a, d = _trecho(g, b, offsets)
            if cb.trecho is not None:                         # S.3e: carga parcial, só no trecho (a, b) da barra
                comp = math.dist(a, d)
                u = _vezes(_sub(d, a), 1.0 / comp) if comp > 1e-12 else (0.0, 0.0, 0.0)
                a, d = _soma(a, _vezes(u, cb.trecho[0])), _soma(a, _vezes(u, cb.trecho[1]))
            comp = math.dist(a, d)
            f = _vezes(cb.q, comp)
            meio = _vezes(_soma(a, d), 0.5)
            if b.tipo == "grelha_laje":
                if not so_vigas:
                    entrada_f, entrada_m = _soma(entrada_f, f), _soma(entrada_m, _vetorial(meio, f))
            elif b.tipo == "grelha_viga" and cb.origem and cb.origem[0].elemento_id not in vigas_da_grelha:
                entrada_f, entrada_m = _soma(entrada_f, f), _soma(entrada_m, _vetorial(meio, f))
                cargas_viga.append((cb, b, a, d))
        saida_f, saida_m = (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
        total = max(abs(entrada_f[2]), 1.0)
        for no_id in sorted(forca):
            f, m = forca[no_id]
            if max(map(abs, (*f, *m))) <= TOL_RELATIVA * total:
                continue
            alvo, x = destino(no_id), ponto(no_id)
            if no_id in do_solo:                               # D-3124: a reação do solo volta à viga mais perto, só a força
                b_viga, s_viga, x = do_solo[no_id]
                alvo, m = ("viga", b_viga, s_viga), (0.0, 0.0, 0.0)
            if alvo is None:
                if max(map(abs, (*f, *m))) <= TOL_RESIDUO * total:
                    continue                          # D-1225: ruído da solução, não carga perdida
                diag.append(ct.Diagnostico("erro", "S3-RESIDUO", f"nó {no_id} só de laje com resultante "
                                           f"{f[2]:.3g} kN no caso {caso}: não transferida"))
                continue
            origem = tuple(ct.OrigemAnalitica(e, rev, "carga", None, k, 1, MOTIVO)
                           for e, rev in sorted(origem_no[no_id]))
            feito = aplicar(caso, alvo, x, f, m, no_id, origem)
            if feito:
                saida_f, saida_m = _soma(saida_f, feito[0]), _soma(saida_m, feito[1])
        for cb, b, a, d in cargas_viga:                       # D-184: distribuída no trecho exato da viga do pórtico
            origem = tuple(replace(o, papel="carga", motivo=MOTIVO) for o in cb.origem)
            for feito in distribuir(caso, cb, b, a, d, origem):
                saida_f, saida_m = _soma(saida_f, feito[0]), _soma(saida_m, feito[1])
        for cc in g.cargas_concentradas:                      # K.9d4: o momento da escada na viga, e a parcela da carga da
            b = barras.get(cc.barra_id)                       # laje na ponta da barra de viga (as das barras de laje já
            if cc.caso != caso or b is None or b.tipo != "grelha_viga":      # chegam pelos esforços nas pontas delas)
                continue
            da_laje = cc.origem[0].papel == PAPEL_DA_LAJE
            if not da_laje and cc.origem[0].motivo != MOTIVO_MOMENTO_ESCADA:
                continue
            a, d = _trecho(g, b, offsets)
            comp = math.dist(a, d)
            x = _soma(a, _vezes(_sub(d, a), cc.posicao / comp)) if comp > 1e-12 else a
            forca_cc = cc.forca if da_laje else (0.0, 0.0, 0.0)
            entrada_f, entrada_m = _soma(entrada_f, forca_cc), _soma(entrada_m, _soma(cc.momento, _vetorial(x, forca_cc)))
            no_cc = (b.no_i if cc.posicao <= comp / 2 else b.no_j) if da_laje else None
            feito = aplicar(caso, ("viga", b, no_cc), x, forca_cc, cc.momento, cc.id,
                            tuple(replace(o, papel="carga", motivo=MOTIVO) for o in cc.origem))
            if feito:
                saida_f, saida_m = _soma(saida_f, feito[0]), _soma(saida_m, feito[1])
        balanco[(pav, k, nivel, caso)] = (resumo(entrada_f, entrada_m), resumo(saida_f, saida_m))


def _trecho(g, b, offsets):
    ni, nj = g.no(b.no_i), g.no(b.no_j)
    a = _soma((ni.x, ni.y, ni.z), offsets[b.offset_i] if b.offset_i else (0.0, 0.0, 0.0))
    d = _soma((nj.x, nj.y, nj.z), offsets[b.offset_j] if b.offset_j else (0.0, 0.0, 0.0))
    return a, d
