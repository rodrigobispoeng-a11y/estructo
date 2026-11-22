"""Processamento das lajes maciças de um pavimento (fatia 1 de lajes, 21/11/2026). Sem Qt.

Cadeia, como a das vigas (`vigas.processamento`): grelha do pavimento com as cargas e as combinações do projeto →
`lajes.painel` → `lajes.esforcos.momentos` (envoltória de ELU por metro) → `lajes.dimensionamento.dimensionar` →
`lajes.armacao.armar`. Laje fora do escopo (não retangular, furo, borda livre, nervurada ou treliçada) fica com
`erro` e não derruba as outras.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo import criterios as cr
from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm
from estructo.lajes import esforcos as es
from estructo.lajes import painel as pn


@dataclass
class LajeProcessada:
    laje_id: str
    nome: str
    painel: pn.Painel | None = None
    momentos: es.MomentosLaje | None = None
    dimensionamento: dm.DimensionamentoLaje | None = None
    armacao: am.ArmacaoLaje | None = None
    erro: str | None = None
    avisos: list = field(default_factory=list)
    faixas_editadas: list = field(default_factory=list)   # as do modelo (Laje.faixas_editadas)

    @property
    def ok(self) -> bool:
        return self.erro is None and self.armacao is not None


@dataclass
class ProcessamentoLajes:
    pavimento_id: str
    grelha: object
    lajes: dict = field(default_factory=dict)
    avisos: list = field(default_factory=list)


def _crit(projeto, edificio, chave, pavimento=None):
    return cr.valor_efetivo(chave, getattr(projeto, "criterios", ()) or (), edificio.norma, edificio=edificio.id,
                            pavimento=pavimento).valor


def cobrimento_da_laje(edificio) -> float:
    """m: o do usuário no edifício para «laje»; senão o nominal da Tabela 7.2 pela CAA (como `cobrimento_do_pilar`)."""
    usuario = getattr(edificio, "cobrimentos_usuario", {}).get("laje")
    if usuario is not None:
        return float(usuario) / 1000.0
    from estructo.normas.durabilidade_6118 import cobrimento_nominal
    return cobrimento_nominal(edificio.caa, "laje", edificio.norma,
                              controle_rigoroso=edificio.controle_rigoroso).valor / 1000.0


def parametros(projeto, edificio, pavimento) -> dm.ParametrosLaje:
    return dm.ParametrosLaje(
        fck=float(edificio.fck_do_pavimento(pavimento)), cobrimento=cobrimento_da_laje(edificio),
        bitolas=tuple(float(b) for b in _crit(projeto, edificio, "lajes_bitolas", pavimento.id)),
        espacamento_minimo=float(_crit(projeto, edificio, "lajes_espacamento_minimo", pavimento.id)),
        negativo_de_borda=bool(_crit(projeto, edificio, "lajes_negativo_de_borda", pavimento.id)),
        faixas_economia_minima=float(_crit(projeto, edificio, "lajes_faixas_economia_minima", pavimento.id)),
        faixas_largura_minima=float(_crit(projeto, edificio, "lajes_faixas_largura_minima", pavimento.id)))


def processar_pavimento(projeto, edificio, pavimento_id: str, ocorrencia: int = 1, proc=None,
                        lajes: list[str] | None = None) -> ProcessamentoLajes:
    """As lajes maciças da planta (ou só as de `lajes`, ids). `proc`: a grelha já resolvida
    (`vigas.processamento.resolver_grelha`), para não resolver de novo."""
    from estructo.modelo import pavimento_tipo as pt
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    from estructo.vigas import processamento as vp
    if proc is None:
        proc = vp.resolver_grelha(projeto, edificio, pavimento_id, ocorrencia)
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    res = ProcessamentoLajes(pavimento_id, proc)
    par = parametros(projeto, edificio, pav)
    lam = float(_crit(projeto, edificio, "lajes_lambda_uma_direcao", pav.id))
    malha = float(_crit(projeto, edificio, "grelha_espacamento_macica", pav.id))
    dobra = bool(_crit(projeto, edificio, "lajes_positivo_dobra_extremo", pav.id))
    submultiplo = bool(_crit(projeto, edificio, "lajes_negativo_submultiplo_usina", pav.id))
    minimo = round(float(_crit(projeto, edificio, "lajes_negativo_comprimento_minimo", pav.id)) * 100)
    pm1 = float(_crit(projeto, edificio, "lajes_faixas_pm1", pav.id))
    pm2 = float(_crit(projeto, edificio, "lajes_faixas_pm2", pav.id))
    demais = str(_crit(projeto, edificio, "lajes_faixas_demais", pav.id))
    dobra_viga = round(float(_crit(projeto, edificio, "lajes_negativo_dobra_viga", pav.id)) * 100)

    def cob_viga(v):
        return float(v.cobrimento) if getattr(v, "cobrimento", None) is not None else \
            cobrimento_do_pilar(edificio, vp._SemCobrimento())

    for laje in sorted(pav.lajes, key=lambda x: x.nome):
        if lajes is not None and laje.id not in lajes:
            continue
        lp = LajeProcessada(laje.id, laje.nome, faixas_editadas=[dict(f) for f in laje.faixas_editadas])
        res.lajes[laje.id] = lp
        if laje.tipo != "Maciça" or laje.nervura is not None:
            lp.erro = f"laje {laje.tipo.lower()} fica para a L.10"
            continue
        try:
            lp.painel = pn.painel(edificio, pav, pt.ler(laje, pav.id, ocorrencia), cob_viga, lam)
            lp.momentos = es.momentos(proc, lp.painel, malha, pm1, pm2, demais)
            lp.dimensionamento = dm.dimensionar(lp.painel, lp.momentos, par)
            lp.armacao = am.armar(lp.dimensionamento, dobra_extremo=dobra, negativo_submultiplo=submultiplo,
                                  negativo_minimo_cm=minimo, negativo_dobra_viga_cm=dobra_viga)
        except (pn.ErroPainel, ValueError) as erro:
            lp.erro = str(erro)
            continue
        lp.avisos += lp.dimensionamento.avisos + lp.armacao.avisos
    _continuidades(res, par, submultiplo, minimo,
                   float(_crit(projeto, edificio, "lajes_negativo_continuidade_fracao", pav.id)))
    _pelas_faixas(res, malha)
    return res


def _continuidades(res, par, submultiplo: bool, minimo: int, fracao: float) -> None:
    """Fatia 3 (22/11/2026): um negativo por viga comum a duas lajes processadas, na laje de nome menor; a outra só
    deixa de ter o negativo de borda daquele lado. Vizinha sem processamento: aviso (o lado fica sem negativo)."""
    feitas = set()
    for lp in sorted(res.lajes.values(), key=lambda x: x.nome):
        if lp.armacao is None:
            continue
        for lado, ap in lp.painel.apoios.items():
            if not ap.vizinha_id:
                continue
            par_id = frozenset((lp.laje_id, ap.vizinha_id))
            if par_id in feitas:
                continue
            feitas.add(par_id)
            lb = res.lajes.get(ap.vizinha_id)
            if lb is None or lb.armacao is None:
                lp.avisos.append(f"{lado}: continuidade com {ap.vizinha} sem o negativo (a vizinha não foi detalhada)")
                continue
            lado_b = pn.oposto(lado)
            cam = dm.dimensionar_continuidade(lp.painel, lado, lp.momentos.negativo.get(lado, 0.0), lb.painel, lado_b,
                                              lb.momentos.negativo.get(lado_b, 0.0), par)
            lp.dimensionamento.camadas.append(cam)
            pos = am.armar_continuidade(lp.painel, lado, lb.painel, cam, par.cobrimento, submultiplo, minimo, fracao)
            pos.marca = len(lp.armacao.posicoes) + 1
            lp.armacao.posicoes.append(pos)
            novos = [f"{cam.papel} {lado}: {a}" for a in cam.avisos] + am.avisos_corte_dobra([pos])
            lp.avisos += novos



def _pelas_faixas(res, malha: float) -> None:
    """Fatia 4 (22/11/2026): as lajes com faixas separadas ou editadas armam pelas faixas de esforços."""
    from estructo.lajes import faixas as fx
    for lp in sorted(res.lajes.values(), key=lambda x: x.nome):
        if lp.armacao is None:
            continue
        regioes = fx.desenho_da_laje(lp, malha, res.lajes)
        if any(r.laje_id == lp.laje_id and (r.editada or r.zona == "demais") for r in regioes):
            lp.avisos += am.armar_pelas_faixas(lp, regioes)
