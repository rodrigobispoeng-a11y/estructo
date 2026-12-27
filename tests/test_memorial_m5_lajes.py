"""M.5 (28/11/2026): a laje maciça no memorial, passo a passo pelo processamento (pedido do Eng. Rodrigo: memorial
estilo CYPE 3D com o passo que não atende apontado). A memória escreve o `LajeProcessada`, sem recalcular.

Oráculo à mão (caso de `test_fatia_laje`: laje 3,00 × 7,00 m, h = 10 cm, C30, CA-50, c = 2,5 cm):
- 17.2.2 (retângulo λ = 0,8, αc = 0,85): x = (d/0,8)·(1 − √(1 − 2·Md/(αc·fcd·b·d²))), As = Md/((d − 0,4x)·fyd),
  com Md e d da camada (o Md da grelha tem o oráculo próprio em `test_fatia_laje`);
- Tabela 19.1 e 17.3: principal As,mín = 0,15 %·10·100 = 1,50 cm²/m; negativo de borda 0,67·1,50 = 1,005 cm²/m;
- As,ef = π·Ø²/4/s.
"""
from __future__ import annotations

import math

import pytest
from test_fatia_laje import _as_mao, caso

from estructo import memoria as me
from estructo.lajes import dimensionamento as dm
from estructo.lajes import memoria_memorial as mm
from estructo.lajes import processamento as lp

pytestmark = pytest.mark.usefixtures("lajes_materiais_classe_antes_d2430",
                                      "fundacoes_materiais_classe_antes_d2430")   # D-2430: C30/CA-50 da classe

KN_TF = 9.80665


@pytest.fixture(scope="module")
def laje():
    proj, ed, ter, laje = caso(carga=2.0)
    res = lp.processar_pavimento(proj, ed, ter.id)
    lpj = res.lajes[laje.id]
    return proj, ed, ter, lpj, mm.memoria_da_laje(lpj, ter.id, ter.nome, res.lajes)


def _verif(sec):
    return next(b for b in sec.blocos if isinstance(b, me.Verificacao))


def test_secoes_e_armadura_principal_contra_a_conta_a_mao(laje):
    *_, lpj, m = laje
    assert m.elemento == "Laje L1 (Térreo)" and m.categoria == "Lajes" and m.situacao == me.ATENDE
    assert m.secoes[0].titulo == "Dados" and len(m.secoes) == 2 + len(lpj.dimensionamento.camadas)
    cortante = _verif(m.secoes[-1])                                         # D-4174: a última seção
    assert m.secoes[-1].titulo == "Força cortante" and cortante.situacao == me.ATENDE and "19.4.1" in cortante.referencia
    pr = lpj.dimensionamento.camada(dm.PRINCIPAL)
    k = 1 + lpj.dimensionamento.camadas.index(pr)
    v = _verif(m.secoes[k])
    as_calc = _as_mao(pr.md, pr.d * 100)
    as_ef = math.pi * (pr.bitola / 10) ** 2 / 4 / pr.espacamento
    assert v.solicitante == pytest.approx(max(as_calc, 0.0015 * 10 * 100), rel=1e-3)
    assert v.resistente == pytest.approx(as_ef) and v.unidade == "cm²/m"
    assert f"Md = {pr.md / KN_TF:.2f} tf·m/m".replace(".", ",") in v.calculo
    assert f"As,calc = {as_calc:.2f}".replace(".", ",") in v.calculo


def test_negativo_de_borda_minima(laje):
    *_, lpj, m = laje
    neg = lpj.dimensionamento.camada(dm.NEGATIVA_BORDA, "y0")
    k = 1 + lpj.dimensionamento.camadas.index(neg)
    v = _verif(m.secoes[k])
    assert v.solicitante == pytest.approx(max(neg.as_calc, 0.67 * 1.5)) and v.situacao == me.ATENDE
    # a origem do esforço (faixas e pico) só no Completo
    assert all(b.completo for b in m.secoes[k].blocos if isinstance(b, me.Paragrafo))


def test_lajes_no_memorial_pelas_grelhas_das_vigas(laje, tmp_path):
    from estructo.aplicacoes import memorias as mem
    from estructo.desenho import memorial_pdf as mp
    from estructo.modelo import emissao as em
    from estructo.vigas import processamento as vp
    from tests.test_saida_folha_p7f import _conteudo_pdf
    proj, ed, ter, _lpj, _m = laje
    g = vp.processar_pavimento(proj, ed, ter.id)
    ms = mem.memorias_de_lajes(ed, {"vigas": {ter.id: g}}, projeto=proj)
    assert [x.elemento for x in ms] == ["Laje L1 (Térreo)"]
    assert mem.memorias_de_lajes(ed, {"vigas": {ter.id: g}}) == []           # sem o projeto, não refaz
    tudo, _ = mem.memorias_do_edificio(ed, processamentos={"vigas": {ter.id: g}}, projeto=proj)
    assert "Laje L1 (Térreo)" in [x.elemento for x in tudo]
    caminho = tmp_path / "l.pdf"
    mp.gerar_pdf(proj, ed, em.Folha("Memorial", em.CONTEUDO_MEMORIAL, "A4"), ms, caminho, mp.INTERMEDIARIO)
    import re
    texto = re.sub(rb"\\([0-7]{3})", lambda x: bytes([int(x.group(1), 8)]), _conteudo_pdf(caminho)).decode(
        "cp1252", errors="replace")
    assert "Laje L1" in texto and "Armadura" in texto


def test_laje_sem_dimensionamento():
    lpj = lp.LajeProcessada("l9", "L9", erro="borda sem viga")
    m = mm.memoria_da_laje(lpj)
    assert m.situacao == me.NAO_VERIFICADO and any("borda sem viga" in p for p in m.pendencias)


def test_trelicada_vigotas_e_capa():
    """Vigota: As,treliça + adicional × máx(As,calc; As,mín) em cm² por vigota; cortante VSd × VRd1 em tf (19.4.1)."""
    from test_fatia_laje_trelicada import _duas
    proj, ed, tipo = _duas()
    res = lp.processar_pavimento(proj, ed, tipo.id)
    l1 = next(x for x in res.lajes.values() if x.nome == "L1")
    m = mm.memoria_da_laje(l1, tipo.id, tipo.nome, res.lajes)
    assert m.secoes[0].titulo == "Dados da treliçada"
    sec = next(s for s in m.secoes if s.titulo.startswith("Vigota VT1A"))
    arm, cort = [b for b in sec.blocos if isinstance(b, me.Verificacao)]
    t = l1.trelicada.tipos[0]
    vs = [v for v in l1.trelicada.vigotas if v.coord in t.coords]
    pior = max(vs, key=lambda v: v.as_necessaria)
    n, phi = t.adicional
    assert arm.resistente == pytest.approx(pior.as_trelica * 600 / 500 + n * math.pi * (phi / 10) ** 2 / 4)  # banzo CA-60
    assert arm.solicitante == pytest.approx(max(pior.as_calc, pior.as_min))
    assert cort.unidade == "tf" and cort.resistente == pytest.approx(max(vs, key=lambda v: v.v / v.vrd1).vrd1 / KN_TF)
    assert sum(1 for s in m.secoes if s.titulo.startswith("Negativ")) == len(l1.dimensionamento.camadas)


@pytest.mark.usefixtures("borda_da_nervurada_em_t_antes_d2640")
def test_nervurada_uma_secao_por_direcao():
    from test_fatia_laje_nervurada import caso as caso_nerv
    proj, ed, cob = caso_nerv()
    res = lp.processar_pavimento(proj, ed, cob.id)
    lpj = res.lajes[cob.lajes[0].id]
    m = mm.memoria_da_laje(lpj, cob.id, cob.nome, res.lajes)
    nerv = [s for s in m.secoes if s.titulo.startswith("Nervuras em")]
    assert [s.titulo[:13] for s in nerv] == ["Nervuras em y", "Nervuras em x"]
    for s, d in zip(nerv, ("y", "x")):
        vs = [b for b in s.blocos if isinstance(b, me.Verificacao)]
        assert len(vs) == 2 * len(lpj.nervurada.nervuras[d])
        assert sum(not v.detalhe for v in vs) == 2 or any(v.situacao != me.ATENDE for v in vs)  # a pior fica
        n0 = lpj.nervurada.nervuras[d][0]
        assert vs[0].resistente == pytest.approx(n0.arranjo.area) and vs[1].solicitante == pytest.approx(n0.v / KN_TF)


def test_memorial_da_selecao_da_planta_de_lajes(laje, tmp_path):
    from estructo.desenho import emitir as emt
    from estructo.desenho.documento import DocumentoDesenho
    from estructo.vigas import processamento as vp
    proj, ed, ter, _lpj, _m = laje
    g = vp.processar_pavimento(proj, ed, ter.id)
    doc = DocumentoDesenho(tipo="armadura_laje", nome="Armaduras positivas", pavimento_id=ter.id)
    doc.aplicacao = {"tipo": "laje", "face": "inferior"}
    ed.documentos.append(doc)
    avisos = emt.memorial_da_selecao(proj, ed, [doc.id], tmp_path / "s.pdf", processamentos={"vigas": {ter.id: g}})
    assert not [a for a in avisos if "lajes sem" in a] and (tmp_path / "s.pdf").exists()
    avisos = emt.memorial_da_selecao(proj, ed, [doc.id], tmp_path / "t.pdf", processamentos={})
    assert any("lajes sem a grelha" in a for a in avisos)


def test_escada_por_arranjo_fica_nao_verificada():
    """A escada lisa é armada por arranjo, sem esforços (D-266): a memória escreve o arranjo e não a dá como atendida."""
    from estructo.aplicacoes import memorias as mem
    from estructo.desenho.documento import DocumentoDesenho
    doc = DocumentoDesenho(tipo="armadura_escada", nome="E1", pavimento_id="t")
    doc.aplicacao = {"tipo": "escada", "escada_id": "e1", "pecas": [
        {"marca": 1, "familia": "inferior", "bitola": 8.0, "espacamento": 0.15, "quantidade": 8, "comprimento_cm": 412},
        {"marca": 3, "familia": "distribuicao", "bitola": 6.3, "espacamento": 0.20, "quantidade": 20,
         "comprimento_cm": 116}]}
    m = mem.memoria_do_documento(doc)
    assert m.elemento == "Escada E1" and m.categoria == "Escadas" and m.situacao == me.NAO_VERIFICADO
    tab = next(b for b in m.secoes[0].blocos if isinstance(b, me.Tabela))
    assert tab.linhas[0][:2] == ["N1", "longitudinal inferior"] and tab.linhas[1][3] == "c/20"
    assert any("sem esforços" in p for p in m.pendencias)


def test_nervura_com_estribos_nao_sai_como_nao_atende():
    """AUD (24/12/2026): com VSd > VRd1 e estribos que atendem (19.4.2), o memorial dizia «NÃO ATENDE» no cortante da nervura, embora o
    dimensionamento e a planta a aprovassem."""
    from test_fatia_laje_nervurada import caso as caso_nerv
    proj, ed, cob = caso_nerv(carga=12.0)
    res = lp.processar_pavimento(proj, ed, cob.id)
    lpj = res.lajes[cob.lajes[0].id]
    armadas = [n for ns in lpj.nervurada.nervuras.values() for n in ns if n.estribos]
    assert armadas and all(n.ok and n.v > n.vrd1 for n in armadas)

    def do_cortante():
        m = mm.memoria_da_laje(lpj, cob.id, cob.nome, res.lajes)
        return [b for s in m.secoes if s.titulo.startswith("Nervuras em") for b in s.blocos
                if isinstance(b, me.Verificacao) and not b.nome.endswith("armadura")]
    vs = do_cortante()
    assert all(v.situacao == me.ATENDE for v in vs)
    dos_estribos = [v for v in vs if "estribos" in v.nome]
    assert len(dos_estribos) == sum(len(n.estribos) for n in armadas)
    e = armadas[0].estribos[0]
    v = next(v for v in dos_estribos if v.resistente == pytest.approx(e.asw_adotada))
    assert v.unidade == "cm²/m" and "19.4.2" in v.referencia
    # sem os estribos, volta a reprovar
    for n in armadas:
        n.estribos = []
    assert sum(v.situacao == me.NAO_ATENDE for v in do_cortante()) == len(armadas)
