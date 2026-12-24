"""D-1764 (OBRA-15, Eng. Rodrigo, 18/12/2026: «manter as armaduras passivas detalhadas do TQS»): a passiva da viga
protendida com desenho do TQS sai com as posições desse desenho (como o T.5N2 das vigas de concreto armado), com a
protensão do VigaCalc e a cobertura conferida contra a passiva calculada. A igualada no TQS usa o desenho da primeira
do grupo (o que traz o título «Va=Vb»); sem desenho do TQS, a passiva sai do cálculo (decisão de 10/12/2026)."""
from __future__ import annotations

import copy

from estructo.protensao import processamento as pp
from estructo.vigas import processamento as pr

from test_protensao_w1_processamento import _caso


def _reto(n, qtd, phi, reto, superior, x=-15.0):
    return {"n": n, "tipo": "reto", "codigo": 0, "qtd": qtd, "mult": 1, "phi": phi, "reto": reto,
            "dobra_ini": 0.0, "dobra_fim": 0.0, "superior": superior, "x": x}


def _estribo(n, L):
    return {"n": n, "tipo": "estribo", "codigo": 0, "qtd": 1 + int(L * 100 // 15), "mult": 1, "phi": 6.3,
            "faixas": [(0.0, L * 100, 15.0)], "b": 25.0, "h": 70.0, "ramos": 2}


def _desenho(iguais=()):
    # hipótese do teste: 4 ø25 embaixo (19,6 cm²) e 2 ø10 em cima, retas de face a face; estribos ø6.3 c/15
    # os cabos ficam do cálculo com a RPU do TQS por cima (D-1766); sem isso a viga sairia como armada (D-1542)
    return {"arquivo": "00040801.DWG", "iguais": list(iguais), "cabos_por_rpu": True,
            "ferros": [_reto(1, 4, 25.0, 1030.0, False), _reto(2, 2, 10.0, 1030.0, True), _estribo(3, 10.0)]}


def _posicoes(arm):
    return sorted((b.face, b.qtd, b.phi) for b in arm.barras)


def test_passiva_sai_do_desenho_do_tqs():
    proj, ed, ter, v = _caso()
    v.armadura_tqs = _desenho()
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    vp = proc.vigas[v.id]
    assert vp.erro is None and vp.protensao is not None         # os cabos continuam do VigaCalc
    assert _posicoes(vp.armacao) == [("inferior", 4, 25.0), ("superior", 2, 10.0)]
    assert vp.armacao.marcas and sorted(set(vp.armacao.marcas.values())) == [1, 2, 3]   # números do TQS
    assert any("passiva pelo desenho do TQS da viga (00040801.DWG)" in a for a in vp.avisos)
    # as barras do TQS entram na cobertura (antes «as barras resistem 0,00 kN·m» em toda a viga)
    assert all(b.mrd_barra > 0 for b in vp.armacao.barras if b.face in ("inferior", "superior"))
    assert not any("resistem 0,00" in a for a in vp.avisos)


def test_sem_desenho_do_tqs_fica_a_passiva_calculada():
    proj, ed, ter, v = _caso()
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    vp = proc.vigas[v.id]
    assert vp.erro is None and not any("D-1764" in a for a in vp.avisos)
    assert not getattr(vp.armacao, "marcas", None) or 25.0 not in {b.phi for b in vp.armacao.barras}


def test_igualada_usa_o_desenho_da_primeira_do_grupo():
    proj, ed, ter, v = _caso()
    v.titulo_tqs = "VPROT801"
    v.armadura_tqs = _desenho(["VPROT801", "VPROT802"])
    w = copy.deepcopy(v)
    w.id, w.nome, w.titulo_tqs = "v2", "V2", "VPROT802"
    w.pontos = [(0.0, 0.0), (10.0, 0.0)]
    w.armadura_tqs = {"arquivo": "00040802.DWG", "ferros": [_reto(1, 2, 12.5, 1030.0, False)]}  # desenho velho
    v.igualado = w.igualado = v.id
    ter.vigas.append(w)
    assert pp.armadura_tqs_da_protendida(ter, w) is v.armadura_tqs
    assert pp.armadura_tqs_da_protendida(ter, v) is v.armadura_tqs
    w.titulo_tqs = "VPROT803"; w.nome = "V3"                    # fora do título do grupo: o desenho dela mesma
    assert pp.armadura_tqs_da_protendida(ter, w) is w.armadura_tqs


def test_opcao_desligada_volta_a_passiva_calculada():
    from estructo.modelo import Criterio
    proj, ed, ter, v = _caso()
    v.armadura_tqs = _desenho()
    assert pp.passiva_do_tqs(proj, ed, ter, v) is True                  # padrão: ligado
    proj.criterios = [Criterio("protensao_passiva_do_tqs", False, "edifício", ed.id)]
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    vp = proc.vigas[v.id]
    assert vp.erro is None and not any("D-1764" in a for a in vp.avisos)
    assert 25.0 not in {b.phi for b in vp.armacao.barras if b.qtd == 4}


def test_igualadas_no_tqs_saem_no_detalhe_da_primeira():
    """Duas protendidas iguais em geometria, com cargas diferentes (o VigaCalc dá cabos diferentes a cada uma), igualadas
    no TQS: saem num detalhe só «V1=V2», com a tarja na segunda e o aviso de que o detalhe próprio difere."""
    from estructo.aplicacoes import vigas_do_modelo as vm
    from estructo.modelo import elementos as el
    from test_grelha_pavimento import _pilar
    proj, ed, ter, v = _caso()
    fund = ed.pavimentos[0]
    _pilar(ed, "P3", 0.0, 5.0, fund, fund, b=0.30, h=0.30)
    _pilar(ed, "P4", 10.0, 5.0, fund, fund, b=0.30, h=0.30)
    w = el.Viga("V2", b=0.25, h=0.70, pontos=[(0.0, 5.0), (10.0, 5.0)], protensao="Viga protendida",
                sem_peso_proprio=True)
    w.cargas.append(el.CargaAplicada(valor=22.0, descricao="laje"))
    w.cargas.append(el.CargaAplicada(natureza="Variável", valor=10.0, descricao="uso"))
    ter.vigas.append(w)
    v.titulo_tqs, w.titulo_tqs = "VPROT1", "VPROT2"
    v.armadura_tqs = _desenho(["VPROT1", "VPROT2"])
    w.armadura_tqs = {"arquivo": "velho.DWG", "cabos_por_rpu": True, "ferros": [_reto(1, 2, 12.5, 1030.0, False)]}
    v.igualado = w.igualado = v.id
    docs, avisos = vm.documentos(proj, ed)
    nomes = sorted(d.nome for d in docs)
    assert any("=" in n for n in nomes), nomes
    assert len(docs) == 1, nomes          # a V2 está «fora do projeto» no TQS: sem a folha própria com a tarja
    assert any("V2: igualada no TQS; sai no detalhe da primeira" in a for a in avisos)
    assert not any("não tem mais o mesmo detalhe" in a for a in avisos)
