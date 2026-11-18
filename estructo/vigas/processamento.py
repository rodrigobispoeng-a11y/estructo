"""Fatia 1 (17/11/2026): processamento das vigas de um pavimento pela grelha do pavimento. Sem Qt; kN, m.

Ordem do Eng. Rodrigo (17/11/2026): viga lançada no modelador → esforços da grelha do pavimento (análise POR
PAVIMENTO, como no TQS) → dimensionamento NBR 6118:2023 com o motor do FNSvigas (fases V.1 a V.6) → armação real →
detalhe. Sem 2ª ordem, sem estabilidade global e sem pórtico nesta fase.

Cadeia (cada passo é um módulo que já existe, com os testes de oráculo dele; aqui só se ligam as pontas):
1. `analitico.grelha.gerar` + `analitico.cargas.carregar_grelha`: a grelha da planta com as cargas lançadas;
2. `analitico.combinacoes`: casos resolvidos pelo solver próprio (ADR-0009) e as combinações do projeto (S.4a);
3. `vigas.leitura.esforco_do_solver`: o `EsforcoViga` de cada viga, um diagrama por combinação (D-289);
4. `vigas.entrada.entrada_da_viga` + `vigas.dimensionamento.dimensionar_viga` (V.5): flexão, cortante, torção;
5. `vigas.armacao.armar_viga` (V.6): barras, estribos e ancoragens; `cortes` para o desenho;
6. ELS pela grelha (D-287): flecha na grelha não linear com a armadura real (`servico`), fissuração (`fissuracao`).

D-401: os esforços do solver passam a dimensionar (a D-282 os segurava até as combinações do G06, que entraram no
S.4a). O formato de dados entre tela e cálculo está em `docs/fatias/FORMATO-DADOS-ELEMENTO.md`.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.analitico import cargas, grelha
from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas import entrada as en
from estructo.vigas import leitura as lt
from estructo.vigas.central import ResultadoVigaEdificio
from estructo.vigas.esforcos import EsforcoViga


@dataclass
class VigaProcessada:
    """Tudo o que o processamento do pavimento produziu para uma viga (o registro da fatia, seção 3 do formato)."""
    viga_id: str
    nome: str
    entrada: en.VigaEntrada | None = None
    esforco: EsforcoViga | None = None
    dimensionamento: dm.ResultadoViga | None = None
    armacao: am.ArmacaoViga | None = None
    flechas: tuple = ()
    erro: str | None = None
    avisos: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.erro is None and self.dimensionamento is not None

    def resultado_central(self, pavimento_id: str) -> ResultadoVigaEdificio:
        return ResultadoVigaEdificio(pavimento_id, self.viga_id, self.dimensionamento, tuple(self.flechas), self.erro)


@dataclass
class ProcessamentoGrelha:
    """A grelha de um pavimento resolvida (snapshot com as cargas, casos e combinações) e as vigas dela."""
    pavimento_id: str
    snapshot: object
    resultados: dict
    combinacoes: list
    vigas: dict[str, VigaProcessada] = field(default_factory=dict)
    avisos: list[str] = field(default_factory=list)

    def combinacao(self, nome: str):
        return next(c for c in self.combinacoes if c.nome == nome)


def parametros_da_viga(projeto, edificio, pavimento, viga) -> dm.ParametrosViga:
    """Concreto da planta (`Edificio.fck_do_pavimento`), aço CA-50 nos dois (o modelo ainda não tem aço por elemento)
    e o cobrimento da viga, senão o do usuário para «viga/pilar», senão o nominal da Tabela 7.2 pela CAA (mesma regra
    de `pilares.dimensionamento.cobrimento_do_pilar`)."""
    from estructo.pilares.dimensionamento import cobrimento_do_pilar
    c = float(viga.cobrimento) if viga.cobrimento is not None else cobrimento_do_pilar(edificio, _SemCobrimento())
    return dm.ParametrosViga(fck=float(edificio.fck_do_pavimento(pavimento)), cobrimento=c)


class _SemCobrimento:
    cobrimento = None


def resolver_grelha(projeto, edificio, pavimento_id: str, ocorrencia: int = 1) -> ProcessamentoGrelha:
    """Passos 1 e 2: a grelha da planta com as cargas, os casos resolvidos e as combinações do projeto."""
    snap = cargas.carregar_grelha(projeto, edificio, grelha.gerar(projeto, edificio, pavimento_id, ocorrencia),
                                  pavimento_id, ocorrencia)
    if snap.erros:
        raise ValueError(f"a grelha do pavimento não monta ({snap.erros[0]})")
    resultados = cm.resolver_casos(snap)
    coef, psi = cm.coeficientes_do_projeto(projeto, edificio)
    combs, avisos = cm.combinacoes([c.id for c in snap.casos], coef, psi)
    return ProcessamentoGrelha(pavimento_id, snap, resultados, list(combs), avisos=list(avisos))


def processar_pavimento(projeto, edificio, pavimento_id: str, ocorrencia: int = 1,
                        vigas: list[str] | None = None, servico: bool = True) -> ProcessamentoGrelha:
    """Passos 1 a 6 para as vigas (não protendidas) da planta, ou só as de `vigas` (ids). Uma viga que não fecha
    fica com `erro` e não derruba as outras (VIG-01 na Central)."""
    proc = resolver_grelha(projeto, edificio, pavimento_id, ocorrencia)
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    for v in pav.vigas:
        if getattr(v, "protendida", False) or (vigas is not None and v.id not in vigas):
            continue
        vp = VigaProcessada(v.id, v.nome)
        proc.vigas[v.id] = vp
        try:
            vp.entrada = en.entrada_da_viga(edificio, pavimento_id, v.id)
            vp.esforco = lt.esforco_do_solver(proc.snapshot, proc.resultados, proc.combinacoes, v.id,
                                              ocorrencia=ocorrencia, eixo=vp.entrada.eixo)
            par = parametros_da_viga(projeto, edificio, pav, v)
            vp.dimensionamento = dm.dimensionar_viga(vp.entrada, vp.esforco, par)
            vp.armacao = am.armar_viga(vp.dimensionamento)
        except (en.ErroEntradaViga, lt.ErroLeitura, dm.ErroDimensionamento, ValueError) as erro:
            vp.erro = str(erro)
            continue
        vp.avisos += list(vp.dimensionamento.avisos) + list(am.cobertura(vp.armacao.barras, vp.dimensionamento))
        if servico:
            try:
                vp.flechas = tuple(_flechas(proc, projeto, edificio, vp, ocorrencia))
            except (ValueError, KeyError, RuntimeError) as erro:   # ELS que não fecha não desfaz o ELU: fica como aviso
                vp.avisos.append(f"flecha não calculada ({erro})")
    return proc


def _flechas(proc: ProcessamentoGrelha, projeto, edificio, vp: VigaProcessada, ocorrencia: int):
    """D-287: flecha da combinação quase permanente na grelha não linear (Branson) com a armadura real da viga."""
    from estructo.analitico import els_grelha as eg
    from estructo.vigas import servico as sv
    qp = next((c for c in proc.combinacoes if c.finalidade == cb.QUASE_PERMANENTE), None)
    if qp is None:
        raise ValueError("sem combinação quase permanente")
    arm = sv.armaduras_da_grelha(proc.snapshot, vp.viga_id, vp.armacao, vp.dimensionamento, ocorrencia=ocorrencia)
    nl = eg.resolver(proc.snapshot, qp, projeto, edificio, arm)
    return sv.flechas(sv.deformada_da_viga(nl, vp.viga_id), vp.entrada)
