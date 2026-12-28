"""AS.9i5: a carga concentrada do steel deck no radier, nos tubulões e na interação solo-estrutura (D-4222, D-4223). Contas à mão: o equilíbrio da força
em cada posição; e a envoltória contra todas as posições, uma combinação de cada vez."""
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.analitico import carga_concentrada_piso as ccp
from estructo.analitico import combinacoes as cm
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.fundacoes import radier as ra
from estructo.fundacoes.blocos import cargas as cb
from estructo.fundacoes.blocos.contrato import Estaca
from estructo.fundacoes.interacao import bacia
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.modelo import Criterio, Vento
from estructo.modelo import elementos as el
from estructo.vigas import processamento as vp
from tests.test_barras_no_portico_met20c2 import _barra
from tests.test_portico_blocos_vizinhos_se3d import furo
from tests.test_tirantes_flexiveis_met39 import REDONDA
from tests.test_viga_mista_as9g import _piso

P, GAMA, KV = 40.0, 1.4, 20000.0
COM = " com carga concentrada"


def _com_radier(carga, modelo="VI"):
    """O piso de 12 × 5 m sobre quatro pilares, num radier de 14 × 7 m e 40 cm."""
    p, e, _a = _piso("W 310 × 28,3", viga_mista=False, carga_concentrada=carga)
    e.modelo_estrutural = modelo
    fund = e.pavimentos[0]
    for q in e.pilares:
        q.nasce_em = "Laje"
    fund.lajes.append(el.Laje("R1", contorno=[(-1.0, -1.0), (13.0, -1.0), (13.0, 6.0), (-1.0, 6.0)], espessura=0.40, base_elastica_kv=KV,
                              base_elastica_tensao_admissivel=150.0))
    p.criterios.append(Criterio("grelha_espacamento_macica", 0.50, "edifício", e.id))
    return p, e


@pytest.fixture(scope="module", params=["VI", "IV"])
def radier(request):
    p, e = _com_radier(P, request.param)
    portico = pdm.portico_resolvido(p, e)
    return p, e, portico, ra.do_edificio(p, e, portico)[0]


def test_o_solo_devolve_a_forca_em_cada_posicao(radier):
    """Na característica, com a força em qualquer posição, a soma das reações do solo cresce dela; e o centro do acréscimo é a posição dela (só no pórtico, em que
    os momentos dos pilares também descem). O equilíbrio do Modelo VI fecha a menos de 0,3 % em qualquer caso: a sobrecarga deste piso, 2,5 · 12 · 5 = 150 kN, chega ao
    solo com 150,18."""
    _p, e, portico, r = radier
    s = r.solo
    com = [c for c in s.media if COM in c]
    onde = {nome: o for nome, o in zip(ccp.nas_vigas(e, portico).nomes.values(), ccp.posicoes(e))}
    assert com
    for c in com:
        base, posicao = ccp.sem_a_posicao(c), c.split(" com ", 1)[1]
        forca = onde[posicao]
        dq = [(n.tensao[c] - n.tensao[base]) * n.area for n in s.nos]
        assert sum(dq) == pytest.approx(forca.forca, rel=3e-3 if e.modelo_estrutural == "VI" else 1e-4)
        if e.modelo_estrutural == "VI":
            assert sum(q * n.x for q, n in zip(dq, s.nos)) / sum(dq) == pytest.approx(forca.ponto[0], abs=0.10)
            assert sum(q * n.y for q, n in zip(dq, s.nos)) / sum(dq) == pytest.approx(forca.ponto[1], abs=0.10)


def _todas(p, e, portico):
    """(análise com uma combinação para cada posição, laje, contornos dos pilares): a conta direta."""
    from estructo.geometria.solidos import caixa_do_pilar
    snap, resultados, combs = portico[:3]
    com, nas = ccp.com_os_casos(e, portico)
    mapa, resultados, _av = pdm.segunda_ordem_do_projeto(p, e, snap, resultados, combs, portico=portico)
    if e.modelo_estrutural == "VI":
        proc = SimpleNamespace(snapshot=com[0], resultados={**com[1], **resultados}, combinacoes=[mapa[c.nome][0] if c.nome in mapa else c for c in combs])
    else:
        g = vp.resolver_grelha(p, e, e.pavimentos[0].id, portico=portico)
        s, da_forca = ccp.na_grelha(p, e, e.pavimentos[0].id, g.snapshot, nas)
        proc = SimpleNamespace(snapshot=s, resultados={**g.resultados, **da_forca}, combinacoes=g.combinacoes)
    # o fator é o da sobrecarga na combinação de 1ª ordem: a de 2ª ordem é um caso só, sem parcelas
    fator = {c.nome: dict(c.parcelas).get("Variável", 0.0) for c in combs}
    novas = [cm.CombinacaoAnalise(f"{c.nome} {k}", c.finalidade, (*c.parcelas, (k, fator[c.nome]))) for c in proc.combinacoes if fator.get(c.nome)
             for k in nas.nomes]
    polis = [[tuple(q[:2]) for q in caixa_do_pilar(q, q.lances[0])] for q in e.pilares]
    return SimpleNamespace(snapshot=proc.snapshot, resultados=proc.resultados, combinacoes=[*proc.combinacoes, *novas]), e.pavimentos[0].lajes[0], polis


def test_flexao_cortante_e_recalque_contra_todas_as_posicoes(radier):
    """Sem escolher posição: cada combinação com cada uma, somada inteira."""
    p, e, portico, r = radier
    proc, laje, polis = _todas(p, e, portico)
    trechos, _v = ra.ler_esforcos(proc, laje, polis)
    assert len(trechos) == len(r.trechos) > 100
    for a, b in zip(trechos, r.trechos):
        assert a.m == pytest.approx(b.m, abs=1e-6) and a.m_freq == pytest.approx(b.m_freq, abs=1e-6)
    solo = ra.ler_solo(proc, laje, KV, 150.0, pilares=[(q.nome, (q.x, q.y)) for q in e.pilares])
    assert (r.solo.maxima, r.solo.minima, r.solo.recalque_max, r.solo.distorcao) == pytest.approx((solo.maxima, solo.minima, solo.recalque_max, solo.distorcao), rel=1e-6)
    assert r.solo.taxa == pytest.approx(solo.taxa, rel=1e-6)


def test_estacas_do_radier_contra_todas_as_posicoes():
    """Radier estaqueado: a maior e a menor carga de cada estaca, com o deslocamento da cabeça em cada posição."""
    p, e = _com_radier(P)
    e.pavimentos[0].lajes[0].estacas = [el.EstacaRadier(f"E{k}", x=q.x, y=q.y, comprimento=8.0, mola_vertical=60000.0, carga_admissivel=400.0)
                                               for k, q in enumerate(e.pilares, 1)]
    portico = pdm.portico_resolvido(p, e)
    r = ra.do_edificio(p, e, portico)[0]
    proc, laje, _polis = _todas(p, e, portico)
    assert len(r.estacas) == 4
    todas = ra.res.ler(proc, laje, [x.mola for x in r.estacas])
    for a, b in zip(r.estacas, todas):
        assert (a.carga_maxima, a.carga_minima) == pytest.approx((b.carga_maxima, b.carga_minima), rel=1e-5)
        assert COM in max(a.cargas, key=a.cargas.get) and COM in a.comb_taxa


def test_com_ela_o_radier_pede_mais(radier):
    p, e, _portico, com = radier
    sem = ra.do_edificio(*_com_radier(0.0, e.modelo_estrutural))[0]
    assert not any("concentrada" in c for c in sem.solo.media)
    assert com.solo.maxima > sem.solo.maxima and com.solo.distorcao > sem.solo.distorcao
    assert max(t.m["inferior"] for t in com.trechos) > max(t.m["inferior"] for t in sem.trechos)
    # a força em cima do pilar desce por ele: γ·P na punção
    for a, b in zip(com.puncao, sem.puncao):
        assert max(x.f for x in a.esforcos) - max(x.f for x in b.esforcos) == pytest.approx(GAMA * P, rel=0.07)


# --- tubulões, sapatas em malha e blocos na interação ---------------------------------------------------------------
def _com_fundacao(carga, tipo):
    p, e, _a = _piso("W 310 × 28,3", viga_mista=False, carga_concentrada=carga)
    fund = e.pavimentos[0]
    fund.sondagens.append(furo("SP-01", 3.0, 25))
    for k, q in enumerate(e.pilares, 1):
        if tipo == "tubulão":
            fund.tubuloes.append(el.Tubulao(f"T{k}", origem=(q.x, q.y), pilares=[q.id], escavacao="Mecânica", fuste=0.9, base=1.4, comprimento=6.0, altura_base=0.65))
        elif tipo == "sapata":
            fund.sapatas.append(el.Sapata(f"S{k}", origem=(q.x, q.y), contorno=[(-0.75, -0.75), (0.75, -0.75), (0.75, 0.75), (-0.75, 0.75)], altura=0.6, altura_borda=0.6,
                                          pilares=[q.id]))
        else:
            fund.blocos.append(el.BlocoEstacas(f"B{k}", origem=(q.x, q.y), pilares=[q.id], altura=0.6, contorno=[(-0.4, -0.4), (0.4, -0.4), (0.4, 0.4), (-0.4, 0.4)],
                                               estacas=[Estaca("E1", 0.0, 0.0, 0.4)]))
    return p, e


@pytest.fixture(scope="module")
def tubuloes():
    p, e = _com_fundacao(P, "tubulão")
    return p, e, mc.calcular(p, e)


def _pior_de_todas(modelo, ident, finalidade, conta):
    """O maior de `conta(deslocamentos do nó)` com uma combinação para cada posição, sem escolher."""
    casos, saida = modelo._fundacoes[mc.mbl.MINIMO][ident][1], []                                          # noqa: SLF001
    das_posicoes = [k for k in casos if k.startswith("Carga concentrada")]
    for c in modelo.combinacoes:
        f = max((g for n, g in c.parcelas if n == "Variável"), default=0.0)
        if c.finalidade == finalidade and f:
            base = sum(g * casos[k] for k, g in c.parcelas)
            saida += [conta(base + f * casos[k]) for k in das_posicoes]
    return max(saida)


def test_tubulao_recebe_o_pior_de_todas_as_posicoes(tubuloes):
    _p, _e, m = tubuloes
    assert m.modelos == (mc.mbl.MINIMO,) and len(m.tubuloes) == 4 and not m.fora
    for t in m.tubuloes:
        sub = m._fundacoes[mc.mbl.MINIMO][t.id][0].subestrutura                                            # noqa: SLF001
        for finalidade, conta in ((cb.CARACTERISTICA, lambda x: x.n[-1]), (cb.ELU, lambda x: float(np.hypot(x.mx, x.my).max()))):
            deve = _pior_de_todas(m, t.id, finalidade, lambda u: conta(sub.esforcos(u)[0]))
            # sem o peso do tubulão, que não muda com a posição
            tem = max(conta(sub.esforcos(m.deslocamentos(t.id, c.nome))[0]) for c in m.combinacoes_de(t.id) if c.finalidade == finalidade)
            assert tem == pytest.approx(deve, rel=1e-3)


def test_a_forca_em_cima_do_pilar_chega_ao_fundo_do_tubulao(tubuloes):
    _p, _e, m = tubuloes
    sem = mc.calcular(*_com_fundacao(0.0, "tubulão"))
    for a, b in zip(m.tubuloes, sem.tubuloes):
        assert a.nk_max - b.nk_max == pytest.approx(P, rel=0.07)
        assert a.pior.aproveitamento > b.pior.aproveitamento and a.recalque > b.recalque
        # a base sozinha recalca N/(A·CRV); as vizinhas só somam
        assert a.recalque - b.recalque >= 0.93 * P / (a.solo.kv * a.geometria.area)
        assert "carga concentrada" in a.pior.combinacao and "carga concentrada" in "".join(x.combinacao for x in m.extremos(a.id, 0))
        assert a.topo is not None
    assert not sem.com_a_forca and not sem.da_bacia
    assert m.combinacoes == sem.combinacoes                                     # as da tela são as do edifício


def test_bacia_com_a_forca(tubuloes):
    _p, _e, m = tubuloes
    b = bacia.dos_pilares(m)
    assert all("carga concentrada" in p.combinacao for p in b.pilares)
    # uma posição por fundação, em cada característica com sobrecarga
    assert 0 < len({c.nome.split(" com ", 1)[1] for c in m.da_bacia}) <= 4
    bacia.preparar(m)
    assert bacia.dos_pilares(m) is b and bacia.calcular(m).maximo >= max(p.ponto.w for p in b.pilares) * 0.5


def test_bacia_do_radier_no_portico():
    """Modelo VI: os recalques da bacia são os do próprio radier, com a força."""
    p, e = _com_radier(P)
    portico = pdm.portico_resolvido(p, e)
    b, r = bacia.dos_pilares(mc.calcular(p, e, lambda *_: portico)), ra.do_edificio(p, e, portico)[0]
    assert all(COM in x.combinacao for x in b.pilares)
    for x, q in zip(b.pilares, e.pilares):
        perto = min(r.solo.nos, key=lambda n: (n.x - q.x) ** 2 + (n.y - q.y) ** 2)
        assert x.ponto.w == pytest.approx(max(perto.recalque.values()), rel=2e-3)
    assert max(d.distorcao.beta for d in b.distorcoes) == pytest.approx(r.solo.distorcao, rel=0.02)


@pytest.mark.parametrize("tipo", ["sapata", "bloco"])
def test_bacia_com_dois_pilares_na_fundacao(tipo, monkeypatch):
    """O bloco e a sapata giram com a força em cima de um pilar só: os recalques e a distorção são os da bacia com todas as posições."""
    p, e = _piso("W 310 × 28,3", viga_mista=False, carga_concentrada=P)[:2]
    fund = e.pavimentos[0]
    fund.sondagens.append(furo("SP-01", 3.0, 25))
    for k in (0, 1):
        x = 12.0 * k
        dois = [q for q in e.pilares if abs(q.x - x) < 0.1]
        assert len(dois) == 2
        ids = [q.id for q in dois]
        if tipo == "sapata":
            fund.sapatas.append(el.Sapata(f"S{k}", origem=(x, 2.5), contorno=[(-0.75, -3.25), (0.75, -3.25), (0.75, 3.25), (-0.75, 3.25)], altura=0.6,
                                          altura_borda=0.6, pilares=ids))
        else:
            fund.blocos.append(el.BlocoEstacas(f"B{k}", origem=(x, 2.5), pilares=ids, altura=0.6, contorno=[(-0.4, -3.0), (0.4, -3.0), (0.4, 3.0), (-0.4, 3.0)],
                                               estacas=[Estaca("E1", 0.0, -2.5, 0.4), Estaca("E2", 0.0, 2.5, 0.4)]))
    m = mc.calcular(p, e, sapatas=True)
    b = bacia.dos_pilares(m)
    escolha = ccp.na_interacao
    monkeypatch.setattr(ccp, "na_interacao", lambda ed, movel, nas, combs: (
        escolha(ed, movel, nas, combs)[0], tuple(movel.repetidas([c for c in combs if c.finalidade == cb.CARACTERISTICA], list(nas.nomes)))))
    todas = mc.calcular(p, e, sapatas=True)
    t = bacia.dos_pilares(todas)
    assert len(todas.da_bacia) > 5 * len(m.da_bacia) > 0 and COM in b.pilares[0].combinacao
    assert [x.ponto.w for x in b.pilares] == pytest.approx([x.ponto.w for x in t.pilares], rel=0.005)
    assert [d.distorcao.beta for d in b.distorcoes] == pytest.approx([d.distorcao.beta for d in t.distorcoes], rel=0.03)


def test_mudar_a_carga_troca_o_que_esta_guardado():
    from estructo import execucao_global as eg
    from estructo import memoria_global as mg
    p, e = _com_fundacao(P, "tubulão")
    vistos = set()
    for chave, valor in (("carga_concentrada", 40.0), ("carga_concentrada", 200.0), ("carga_concentrada", 0.0), ("sobrecarga", 4.0)):
        for c in e.conjuntos_metalicos:
            c.parametros[chave] = valor
        vistos.add((eg.chave_do_portico(p, e), mg.conteudo_do_modelo(p, e), mc.chave(p, e)))
    assert len({a for a, _b, _c in vistos}) == len({b for _a, b, _c in vistos}) == len({c for *_ab, c in vistos}) == 4 and None not in next(iter(vistos))


def test_com_os_casos_guarda_o_portico_enrijecido():
    p, e = _com_radier(P, "IV")
    portico = pdm.portico_resolvido(p, e)
    portico.enrijecido, portico.com_extras = (portico[0], portico[1]), True
    com = ccp.com_os_casos(e, portico)[0]
    assert com.enrijecido is portico.enrijecido and com.com_extras


@pytest.mark.parametrize("tipo", ["sapata", "bloco"])
def test_sapata_em_malha_e_bloco(tipo):
    com, sem = (mc.calcular(*_com_fundacao(c, tipo), sapatas=True) for c in (P, 0.0))
    for a, b in zip(*((m.sapatas_no_solo if tipo == "sapata" else m.elementos) for m in (com, sem))):
        if tipo == "sapata":
            assert max(c.n for c in a.casos) - max(c.n for c in b.casos) == pytest.approx(P, rel=0.07)
            assert a.pior.tensao > b.pior.tensao
        else:
            assert a.pior.nk_max - b.pior.nk_max == pytest.approx(P, rel=0.07) and "carga concentrada" in a.pior.combinacao
        assert a.recalque > b.recalque


def test_o_aviso_nao_cita_mais_a_fundacao():
    for p, e in (_com_radier(P), _com_fundacao(P, "tubulão")):
        assert ccp.quem_nao_recebe(p, e) == []


def test_fuste_do_tubulao_com_tirante_frouxo_e_a_carga_do_piso():
    """A cortante no topo do fuste é a ação da base do pilar em todas as combinações, também nas que repetem outra com a força, em que afrouxam os mesmos tirantes."""
    p, e = _com_fundacao(P, "tubulão")
    e.vento = Vento(v0=45.0)
    a, b = e.pilares[:2]
    alto = e.pavimentos[-1].cota
    _barra(e, (a.x, a.y, 0.0), (b.x, b.y, alto), perfil=REDONDA, funcao="Tirante", articulada_inicio=True, articulada_fim=True, so_tracao=True)
    p.criterios.append(Criterio("portico_molas_dos_blocos", 3.0, "edifício", e.id))
    modelo = mc.calcular(p, e)
    frouxas = set().union(*modelo._com_tirantes.values())  # noqa: SLF001
    com = [n for n in modelo.acoes_elu if COM in n and ccp.sem_a_posicao(n) in frouxas]
    assert com
    for nome, por in modelo.acoes_elu.items():
        for q, t in zip(e.pilares, modelo.tubuloes):
            if COM in nome and nome not in {c.nome for c in modelo.combinacoes_de(t.id)}:
                continue
            [fuste] = modelo.esforcos(t.id, nome)
            assert abs(fuste.vx[0]) == pytest.approx(abs(por[q.id].Vx), abs=0.05)
