"""D-995: a carga do pilar que nasce em viga chega à viga de transição na grelha.

Rodada FRONTEIRA da ponte TQS × Estructo (29/11/2026): o P7 nascia na V2 do Piso 1 e a grelha não recebia a carga dele.

Caso dos testes (oráculo à mão, antes do código): Fundação 0, Piso 1 em 3 m, Cobertura em 6 m.
- P1 (0; 0) e P2 (6; 0), 20 × 20, da fundação ao Piso 1; P4 (3; 4), 20 × 20, da fundação à cobertura.
- P3 (3; 0), 20 × 20, nasce na VA do Piso 1 (nasce_em = Viga) e vai à cobertura: um lance de 3 m.
- Piso 1: VA (0; 0)–(6; 0), 20 × 50. Cobertura: VB (3; 0)–(3; 4), 20 × 50, com 10 kN/m permanente lançados.
- Na cobertura a VB é simétrica entre P3 e P4 (mesma seção e o mesmo lance de 3 m abaixo, logo as mesmas molas G7):
  cada pilar recebe metade da VB. Permanente: 10 kN/m × 4,00 m (eixo) / 2 = 20,0 kN no P3.
- Peso próprio do lance do P3: γc · 0,20 · 0,20 · 3,00 = 25 × 0,12 = 3,0 kN (γc = 25 kN/m³, NBR 6120, tabela 1).
- Logo a carga do P3 na VA, caso Permanente: 20,0 kN; caso PP: 3,0 kN + metade do peso próprio da VB.
- Equilíbrio da grelha do Piso 1 no caso Permanente (a VA não tem carga lançada): Σ reações = 20,0 kN.
"""
import pytest

from estructo.analitico import pilares_nascendo as pn
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.vigas import processamento as pv

TOL = 1e-6


def _pilar(ed, nome, x, y, nasce, morre, **kw):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id, **kw)
    el.converter_pilar_antigo(ed, p)   # D-590: montado na convenção antiga
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.20
    ed.pilares.append(p)
    return p


def _caso():
    ed = Edificio("Transição", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                                                          Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, piso, cob = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, fund, fund)
    _pilar(ed, "P2", 6.0, 0.0, fund, fund)
    _pilar(ed, "P4", 3.0, 4.0, fund, piso)
    p3 = _pilar(ed, "P3", 3.0, 0.0, piso, piso, nasce_em="Viga")
    va = el.Viga("VA", b=0.20, h=0.50, pontos=[(0.0, 0.0), (6.0, 0.0)])
    piso.vigas.append(va)
    vb = el.Viga("VB", b=0.20, h=0.50, pontos=[(3.0, 0.0), (3.0, 4.0)],
                 cargas=[el.CargaAplicada("Permanente", 10.0, "parede")])
    cob.vigas.append(vb)
    return proj, ed, piso, cob, p3, va, vb


def _soma_reacoes(proc, caso):
    return sum(proc.resultados[caso].reacoes.get(v.id, proc.resultados[caso].reacoes.get(v.no, (0.0,) * 6))[2]
               for v in proc.snapshot.vinculos)


def test_o_pilar_nasce_na_viga_do_piso_1():
    proj, ed, piso, cob, p3, va, _vb = _caso()
    assert [p.nome for p in pn.nascendo_na_planta(ed, piso.id, 1)] == ["P3"]
    assert pn.nascendo_na_planta(ed, cob.id, 1) == []


def test_carga_dos_pisos_de_cima_com_a_viga_indeformavel():
    proj, ed, piso, cob, p3, _va, vb = _caso()
    de_cima = pv.resolver_grelha(proj, ed, cob.id, 1)
    carga = pn.carga_de_cima(proj, ed, p3, lambda pav, k: (de_cima.snapshot, de_cima.resultados))
    assert carga["Permanente"] == pytest.approx(20.0, abs=1e-3)        # 10 × 4 / 2, simetria
    # PP: o lance do P3 (3,0 kN) mais metade do peso próprio da VB (a soma das duas reações, por simetria)
    pp_vb = _soma_reacoes(de_cima, "PP")
    assert carga["PP"] == pytest.approx(3.0 + pp_vb / 2, abs=1e-3)


def test_a_grelha_do_piso_1_recebe_a_carga_do_pilar():
    proj, ed, piso, _cob, p3, va, _vb = _caso()
    proc = pv.resolver_grelha(proj, ed, piso.id, 1)
    nas = [c for c in proc.snapshot.cargas_concentradas if c.origem[0].elemento_id == p3.id]
    perm = [c for c in nas if c.caso == "Permanente"]
    assert len(perm) == 1 and perm[0].forca[2] == pytest.approx(-20.0, abs=1e-3)
    assert "K4-NASCENDO" in {d.codigo for d in proc.snapshot.diagnosticos}
    # equilíbrio: a VA não tem carga lançada; o Permanente das reações é só o do P3
    assert _soma_reacoes(proc, "Permanente") == pytest.approx(20.0, abs=1e-3)


def test_a_transferencia_ao_portico_nao_leva_a_carga_do_pilar_duas_vezes():
    """No pórtico o P3 é barra e descarrega na VA pelo nó comum; a grelha da transferência não pode ter a carga dele.
    Σ Fz do pórtico (Permanente) = só a parede da VB: 10 × 4 = 40,0 kN."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed, *_ = _caso()
    snap, res, _c, _a = pm.portico_resolvido(proj, ed, "teste")
    total = sum(r[2] for r in res["Permanente"].reacoes.values())
    assert total == pytest.approx(40.0, abs=1e-3)


# --- D-996: pórtico com a viga de transição enrijecida (MULETR do TQS) ------------------------------------------------
def test_viga_de_transicao_pela_geometria_e_nunca():
    proj, ed, piso, cob, p3, va, vb = _caso()
    assert pn.vigas_de_transicao(ed) == {(va.id, 1)}
    va.transicao = "Nunca"
    assert pn.vigas_de_transicao(ed) == set()
    va.transicao = "Pela geometria"
    vb.transicao = "Sempre"
    assert pn.vigas_de_transicao(ed) == {(va.id, 1), (vb.id, None)}


@pytest.mark.parametrize("trabalho", ["Tração e compressão", "Só tração (tirante)"])
def test_pilar_tracionado_que_nasce_em_viga_pendura_a_viga_de_baixo(trabalho):
    """D-1847 (VI.10b4f) e D-1624. Oráculo: o LDF e o FOR0001.RSX do TQS V26 da OBRA-3 R02 (conferidos à mão, números só na
    pasta privada). O P108 é «NAS TRACAO» no Superior e «MOR TRACAO» na Cobertura; a V114 do Superior lista o P108 sem
    o «R» de «recebe» («40P108») e a V316 da Cobertura com ele («3RP108»). No RSX, o caso 1 (transição × MULETR) dá na
    V114 os mesmos momentos do caso 7 (VTN, inércia normal) e na V316 três vezes os do VTN: só a de cima é transição.
    Aqui: o P3 tracionado nasce na VA do Piso 1 e morre na VB da Cobertura → a transição é a VB inteira, não a VA."""
    proj, ed, piso, cob, p3, va, vb = _caso()
    p3.trabalho = trabalho
    assert pn.vigas_de_transicao(ed) == {(vb.id, None)}
    assert pn.vigas_dos_tirantes(ed, "base") == {va.id}
    vb.transicao = "Nunca"                       # a escolha da viga continua valendo
    assert pn.vigas_de_transicao(ed) == set()
    va.transicao = "Sempre"
    assert pn.vigas_de_transicao(ed) == {(va.id, None)}


def test_pilar_comprimido_que_nasce_em_viga_continua_com_a_transicao_embaixo():
    proj, ed, piso, cob, p3, va, vb = _caso()
    p3.trabalho = "Compressão"
    assert pn.vigas_de_transicao(ed) == {(va.id, 1)}


def test_portico_enrijecido_multiplica_so_a_viga_de_transicao():
    """MULETR = 10 (padrão, como o TQS V26): Iy e Iz das barras da VA × 10 só no conjunto das cargas verticais; os
    casos horizontais e as outras barras não mudam. Mais rígida, a VA desce menos sob o P3 e ele leva mais carga."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed, piso, _cob, p3, va, vb = _caso()
    port = pm.portico_resolvido(proj, ed, "teste")
    assert port.enrijecido is not None
    snap, (s2, r2) = port[0], port.enrijecido
    antes = {b.id: dict(b.modificadores) for b in snap.barras}
    for b in s2.barras:
        o = b.origem[0] if b.origem else None
        for conj, m in b.modificadores:
            m0 = antes[b.id][conj]
            if o is not None and o.elemento_id == va.id and o.motivo == "trecho_viga" and conj == "ELU_vertical":
                assert m == pytest.approx((m0[0], m0[1] * 10.0, m0[2] * 10.0, m0[3]))
            else:
                assert m == m0
    pilar = [b for b in snap.barras if b.origem and b.origem[0].elemento_id == p3.id and b.tipo == "portico"]
    n0 = sum(port[1]["Permanente"].esforcos[b.id][0] for b in pilar)
    n1 = sum(r2["Permanente"].esforcos[b.id][0] for b in pilar)
    assert abs(n1) > abs(n0)


def test_multiplicador_1_desliga():
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.modelo import Criterio
    proj, ed, *_ = _caso()
    proj.criterios.append(Criterio("portico_transicao_multiplicador", 1.0, "edifício", ed.id))
    assert pm.portico_resolvido(proj, ed, "teste").enrijecido is None


def test_pilar_de_transicao_dimensiona_pela_envoltoria_dos_dois_porticos():
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed, piso, _cob, p3, va, vb = _caso()
    port = pm.portico_resolvido(proj, ed, "teste")
    avisos = []
    extras = pm.esforcos_da_transicao(ed, port.enrijecido, port[2], {}, avisos)
    # D-1846: todos os pilares vão à envoltória do enrijecido, como o TQS-Pilar (PARTEPL.LST da OBRA-3 R02)
    assert extras and {e.pilar for e in extras} == {p.id for p in ed.pilares} and avisos == []
    extras = [e for e in extras if e.pilar == p3.id]
    assert all(e.combinacao.endswith("(transição enrijecida)") for e in extras)
    from estructo.analitico import combinacoes as cm
    elu = [c for c in port[2] if c.finalidade == "ELU"]
    normais = [e for e in cm.esforcos_de_pilares(port[0], port[1], elu, {}) if e.pilar == p3.id]
    assert max(abs(e.N) for e in extras) > max(abs(e.N) for e in normais)


# --- S.13b2: vigas pela envoltória do pórtico elástico e do enrijecido -----------------------------------------------
def test_viga_de_transicao_pela_envoltoria_dos_dois_porticos():
    """Com o pilar que nasce na VA, o esforço da VA pelo pórtico traz também os diagramas do pórtico enrijecido, e a
    envoltória fica com o maior deles. A VA mais rígida (×10) desce menos sob o P3 e leva mais da carga do P3 em flexão:
    o momento positivo dela no enrijecido é maior (propriedade, como o MULETR do TQS)."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed, piso, _cob, _p3, va, _vb = _caso()
    port = pm.portico_resolvido(proj, ed, "teste")
    eixo = ((0.0, 0.0), (6.0, 0.0))
    # D-2310: o padrão agora é como o TQS (sem o elástico); aqui a envoltória da S.13b2 com o elástico guardado
    e = pv.esforco_do_portico(ed, piso.id, va.id, port, eixo=eixo, elastico=True)
    enr = [d for d in e.diagramas if d.nome.endswith("(transição enrijecida)")]
    normais = [d for d in e.diagramas if not d.nome.endswith(("(transição enrijecida)", "(VTN)"))]
    assert enr and len(enr) == len(normais)
    assert max(max(d.m) for d in enr) > max(max(d.m) for d in normais)
    # sem o segundo pórtico (multiplicador 1), só os diagramas do elástico
    from estructo.modelo import Criterio
    proj.criterios.append(Criterio("portico_transicao_multiplicador", 1.0, "edifício", ed.id))
    so = pv.esforco_do_portico(ed, piso.id, va.id, pm.portico_resolvido(proj, ed, "teste"), eixo=eixo)
    assert not any(d.nome.endswith("(transição enrijecida)") for d in so.diagramas)


# --- D-1848 (VI.10b4g): o hiperestático de protensão não se resolve de novo no pórtico enrijecido ---------------------
def test_hiperestatico_de_protensao_fica_o_do_portico_elastico():
    """Oráculo (OBRA-3 R02, TQS V26, FOR0001.RSX): o TQS tem UM caso de hiperestático (caso 5), usado igual nas
    combinações do modelo com MULETR (casos 11/12) e nas do VTN (16/17); ele coincide com o pórtico sem o enrijecimento
    (P3, topo do lance a 13,95 m: TQS 2,67 tf·m; elástico 2,69; enrijecido 0,51). Logo, no enrijecido, só as cargas
    verticais (PP, permanente, variável) são resolvidas de novo; o hiperestático e os horizontais vêm do elástico."""
    from dataclasses import dataclass
    from types import SimpleNamespace as NS

    from estructo.lajes import hiperestatico as hp

    @dataclass(frozen=True)
    class Res:
        hash_snapshot: str
        nome: str
    assert {hp.CASO, hp.CASO_ATO} == pn.CASOS_SEM_ENRIJECER
    casos = [NS(id=i, conjunto_id=c) for i, c in (("PP", "ELU_vertical"), ("Variável", "ELU_vertical"),
                                                  (hp.CASO, "ELU_vertical"), ("Desaprumo 0°", "ELU_horizontal"))]
    snap, enr = NS(casos=casos), NS(hash="enr")
    resultados = {c.id: Res("elastico", c.id) for c in casos}
    resolvidos = []

    def resolver(s, caso):
        resolvidos.append(caso)
        return Res(s.hash, caso)

    saida = pn.resolver_enrijecido(snap, resultados, enr, resolver)
    assert resolvidos == ["PP", "Variável"]
    assert saida[hp.CASO].nome == hp.CASO and all(r.hash_snapshot == "enr" for r in saida.values())


# --- D-2020: com a transição enrijecida, o pórtico elástico pode sair da envoltória dos pilares ----------------------
def test_sem_o_elastico_a_envoltoria_e_a_do_tqs_pilar():
    """Oráculo (OBRA-3 R02, PILAR/0021/PARTEPL.LST do TQS-Pilar, D-1846): a envoltória dos pilares são os casos
    principais com a transição × MULETR e os do VTN, sem um terceiro pórtico elástico. Com o critério desligado, as
    combinações do elástico que o enrijecido também monta saem; as que ele não monta (P-Δ, só do elástico) ficam. Sem
    transição na envoltória, nada sai."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.modelo import Criterio
    proj, ed, _piso, _cob, _p3, _va, _vb = _caso()
    port = pm.portico_resolvido(proj, ed, "teste")
    combs = port[2]
    extras = pm.esforcos_da_transicao(ed, port.enrijecido, combs, {}, [])
    assert extras
    # padrão (não, D-2020): sai do elástico o que o enrijecido monta
    so = pm.combinacoes_do_elastico(proj, ed, combs, {}, extras)
    montadas = {e.combinacao.removesuffix(" (transição enrijecida)") for e in extras}
    assert so == [c for c in combs if c.nome not in montadas]
    assert not any(c.nome in montadas for c in so if c.finalidade == "ELU")
    # combinação que o enrijecido não monta (P-Δ) fica no elástico
    parcial = [e for e in extras if e.combinacao.removesuffix(" (transição enrijecida)") != extras[0].combinacao
               .removesuffix(" (transição enrijecida)")]
    fica = pm.combinacoes_do_elastico(proj, ed, combs, {}, parcial)
    assert [c.nome for c in fica if c.finalidade == "ELU"] == [extras[0].combinacao.removesuffix(" (transição enrijecida)")]
    # sem transição na envoltória, o elástico inteiro
    assert pm.combinacoes_do_elastico(proj, ed, combs, {}, []) == list(combs)
    # sim: o elástico inteiro continua (anterior à D-2020)
    proj.criterios.append(Criterio("pilares_envoltoria_elastico_com_transicao", True, "edifício", ed.id))
    assert pm.combinacoes_do_elastico(proj, ed, combs, {}, extras) == list(combs)
