"""Fatia 2 de vigas (18/11/2026, escolha do Eng. Rodrigo): viga contínua com balanço e apoio em viga, de ponta a ponta.

Caso: V1 20×50 de x = 0 a 10,5 m, sobre P1 (x = 0), V2 (x = 4,5, cruzamento escolhido como apoio, D-30) e P3
(x = 9,0), com balanço de 1,5 m; V2 25×80 de 6 m entre P4 e P5 recebe a V1. Carga q = 10 kN/m na V1 (parede), sem peso
próprio nos oráculos de esforço.

Oráculos independentes (estática, sem depender da rigidez da grelha):
- balanço isostático: no eixo de P3, M = −q·a²/2 e o cortante logo à direita do apoio = q·a (a = 1,5 m); na ponta livre
  M = V = 0;
- equilíbrio vertical: a soma das reações da V1 (salto do cortante em cada apoio) = q·L (L = 10,5 m);
- a reação da V1 no apoio V2 é a carga que a V2 recebe: a soma das reações da V2 nos pilares = essa reação + o peso que
  só a V2 tem (zero aqui).
"""
from __future__ import annotations

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.vigas import armacao as am
from estructo.vigas import diagramas as dg
from estructo.vigas import processamento as pr

from test_grelha_pavimento import _pilar

Q, L, A, X_V2, X_P3 = 10.0, 10.5, 1.5, 4.5, 9.0


def caso(q=Q, peso_proprio=False):
    ed = Edificio("Fatia viga contínua", "Residencial",
                  pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    # D-1030 (29/11/2026): os oráculos das fatias de vigas e do editor são com Ø16 em todas as barras de flexão
    proj = Projeto(edificios=[ed], criterios=[Criterio("vigas_bitola_flexao_modo", "Ø16 em todas", "edifício", ed.id)])
    fund, ter = ed.pavimentos
    for nome, x, y in (("P1", 0.0, 0.0), ("P3", X_P3, 0.0), ("P4", X_V2, -3.0), ("P5", X_V2, 3.0)):
        _pilar(ed, nome, x, y, fund, fund)
    v1 = el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (L, 0.0)], sem_peso_proprio=not peso_proprio)
    v1.cargas.append(el.CargaAplicada(valor=q, descricao="parede"))
    v2 = el.Viga("V2", b=0.25, h=0.80, pontos=[(X_V2, -3.0), (X_V2, 3.0)], sem_peso_proprio=not peso_proprio)
    v1.apoios = [v2.id]                       # cruzamento: a V1 apoia na V2 (escolha do usuário, D-30)
    ter.vigas += [v1, v2]
    return proj, ed, ter, v1, v2


def _g():
    return cm.CombinacaoAnalise("G", cb.ELU, (("Permanente", 1.0),), "teste")


def test_apoios_e_trechos_da_continua():
    proj, ed, ter, v1, v2 = caso()
    proc = pr.processar_pavimento(proj, ed, ter.id, servico=False)
    ent = proc.vigas[v1.id].entrada
    assert [(a.nome, a.tipo) for a in ent.apoios] == [("P1", "pilar"), ("V2", "viga"), ("P3", "pilar")]
    d = dg.montar(proc, v1.id)
    assert d.trechos() == [(0.0, pytest.approx(X_V2)), (pytest.approx(X_V2), pytest.approx(X_P3)),
                           (pytest.approx(X_P3), pytest.approx(L))]
    assert [v.balanco for v in ent.vaos] == [False, False, True]


def test_esforcos_contra_a_estatica():
    from estructo.vigas import leitura as lt
    proj, ed, ter, v1, v2 = caso()
    proc = pr.resolver_grelha(proj, ed, ter.id)
    d = lt.esforco_do_solver(proc.snapshot, proc.resultados, [_g()], v1.id, divisoes=10).diagramas[0]
    # balanço isostático
    assert d.valor("m", X_P3, "dir") == pytest.approx(-Q * A ** 2 / 2, rel=1e-6)
    assert d.valor("v", X_P3, "dir") == pytest.approx(Q * A, rel=1e-6)
    assert d.valor("m", L) == pytest.approx(0.0, abs=1e-6) and d.valor("v", L) == pytest.approx(0.0, abs=1e-6)
    # equilíbrio vertical: reações pelos saltos do cortante
    proc2 = pr.processar_pavimento(proj, ed, ter.id, servico=False)
    dados = dg.montar(proc2, v1.id)
    g = next(n for n, _ in dados.combinacoes if n.startswith("ELU1"))
    reac = {a.nome: mx.valor for a, mx, _ in dados.reacoes([g])}
    assert sum(reac.values()) == pytest.approx(1.4 * Q * L, rel=1e-6)
    # a V2 entrega aos pilares o que recebe da V1
    d2 = dg.montar(proc2, v2.id)
    r2 = sum(mx.valor for _a, mx, _ in d2.reacoes([g]))
    assert r2 == pytest.approx(reac["V2"], rel=1e-6)


def test_dimensiona_arma_e_verifica_flecha():
    """Negativo no apoio V2 e no P3 (balanço) armado em cima, cobertura da decalada sem trecho descoberto e flecha
    não linear que converge (D-404: ciclo fissurada/íntegra resolvido pela fissuração irreversível)."""
    proj, ed, ter, v1, v2 = caso(peso_proprio=True)
    proc = pr.processar_pavimento(proj, ed, ter.id)
    vp = proc.vigas[v1.id]
    assert vp.ok, vp.erro
    sup = [b for b in vp.armacao.barras if b.face == am.SUPERIOR]
    assert any(b.s0 < X_V2 < b.s1 for b in sup) and any(b.s0 < X_P3 < b.s1 for b in sup)
    assert am.cobertura(vp.armacao.barras, vp.dimensionamento) == []
    assert vp.flechas and len(vp.flechas) == 3 and vp.flechas[2].balanco
    assert not [a for a in vp.avisos if "flecha não calculada" in a]


def test_detalhe_e_emissao(tmp_path):
    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho import arvore_detalhes as ad
    from estructo.desenho import emitir as emt
    from estructo.desenho import verificacao as vf
    from estructo.modelo import comandos as cmd
    from estructo.modelo import emissao as em
    proj, ed, ter, v1, v2 = caso(peso_proprio=True)
    hist = cmd.Historico(proj)
    res = dt.detalhar(proj, ed, ("vigas",))
    assert set(res.novos) == {"V1", "V2"}, res.resumo()
    hist.executar(res.diferenca)
    docs = [d for d in ed.documentos if d.tipo == "armadura_viga"]
    for doc in docs:
        hist.executar(vf.verificar(ed, doc.id))
    folha = em.Folha("Det. arm. vigas", "Armação de vigas", "A1", ter.id)
    ed.folhas.append(folha)
    r = ad.puxar_com_continuacao(ed, folha.id, [d.id for d in docs], max_folhas=2)
    assert not r.nao_couberam
    hist.executar(r.diferenca)
    em.salvar_folha(folha)
    saida = emt.emitir(proj, ed, [folha.id], tmp_path, "18/11/2026")
    assert not [a for a in saida.avisos if "vazia" in a], saida.avisos
    assert sorted(p[-3:].lower() for p in saida.arquivos) == ["dxf", "pdf"]


def test_els_nao_linear_com_ciclo_converge_pela_fissuracao_irreversivel():
    """D-404: com a V2 mais flexível (20×60, 8 m) a secante entrava num ciclo de período 2 (barras alternando entre
    fissurada e íntegra) e não convergia. Detectado o ciclo, a fissuração fica irreversível: converge, avisa e nenhum
    fator volta a 1 depois de cair."""
    from estructo.analitico import els_grelha as eg
    proj, ed, ter, v1, v2 = caso(peso_proprio=True)
    v2.b, v2.h, v2.pontos = 0.20, 0.60, [(X_V2, -4.0), (X_V2, 4.0)]
    for p in ed.pilares:
        if p.nome in ("P4", "P5"):
            p.x, p.y = X_V2, (-4.0 if p.nome == "P4" else 4.0)
    proc = pr.processar_pavimento(proj, ed, ter.id, servico=False)
    qp = next(c for c in proc.combinacoes if c.finalidade == cb.QUASE_PERMANENTE)
    r = eg.resolver(proc.snapshot, qp, proj, ed, {})
    assert any(a.startswith("S4C-CICLO") for a in r.avisos)
    assert all(0.0 < f <= 1.0 for f in r.fatores.values())


def test_esquema_dos_diagramas_mostra_o_balanco():
    """Pedido de 18/11/2026: o trecho em balanço aparece explícito no esquema (barra, seção e vão de 1,50 m)."""
    proj, ed, ter, v1, v2 = caso()
    d = dg.montar(pr.processar_pavimento(proj, ed, ter.id, servico=False), v1.id)
    tr = dg.trechos_do_esquema(d)
    assert len(tr) == 3
    s0, s1, vao = tr[-1]
    assert s1 == pytest.approx(L) and vao == pytest.approx(A) and s0 < L


@pytest.mark.parametrize("nome", ["V1", "V2"])
def test_corte_e_estribo_nao_sobrepoem_o_detalhe(nome):
    """Pedido de 18/11/2026: o corte fica depois da ponta do balanço e a forma do estribo fica abaixo do corte, mesmo
    na viga alta (V2 25×80), sem tocar a elevação nem a seção."""
    from estructo.aplicacoes import viga_desenho as vd
    proj, ed, ter, v1, v2 = caso(peso_proprio=True)
    vp = pr.processar_pavimento(proj, ed, ter.id).vigas[(v1 if nome == "V1" else v2).id]
    v = vd._Viga(vp.dimensionamento, vp.armacao)
    corte = max([c for c in v.cortes if c.barras and c.estribo is not None], key=lambda c: len(c.barras))
    x0 = v.X(vp.dimensionamento.entrada.comprimento) + vd.DX_CORTE
    _xr, yb, xe = v.corte(corte, "A", x0, v.H + vd.Y_SUP + 0.1)
    assert x0 - 0.91 > v.X(vp.dimensionamento.entrada.comprimento)     # «Corte A» depois da ponta da viga
    est = next(e for e in vp.armacao.estribos if vp.armacao.marca(e) == corte.estribo)
    _y_cham, y_topo_estribo = v.forma_estribo(est, xe, yb)
    assert y_topo_estribo <= yb - vd.FOLGA_CORTE + 1e-9


def test_todos_os_trechos_de_estribo_tem_faixa_e_contam_na_tabela():
    """Pedido de 18/11/2026: a V1 tinha só a faixa do primeiro trecho de estribos (e a tabela só contava esse trecho).
    Oráculo: cada trecho da armação tem uma faixa no documento e a quantidade da marca é a soma dos trechos."""
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho import ferro_desenho as fd
    proj, ed, ter, v1, v2 = caso(peso_proprio=True)
    vp = pr.processar_pavimento(proj, ed, ter.id).vigas[v1.id]
    doc = vd.documento(vp.dimensionamento, vp.armacao, "V1")
    ferros = [o.ferro for o in doc.objetos if getattr(o, "ferro", None) is not None and o.ferro.tipo == "estribo"]
    assert len(vp.armacao.estribos) == 3
    assert sorted(fd.faixa_de(f).quantidade for f in ferros) == sorted(e.qtd for e in vp.armacao.estribos)
    assert sum(not f.forma_desenhada for f in ferros) == len(vp.armacao.estribos) - 1


def test_pontas_soltas_cotadas_ate_a_face_do_apoio():
    """Pedidos de 18/11/2026: cota só nas barras internas (que não chegam aos apoios extremos P1 e P3), uma por barra,
    da ponta mais perto até a face de PILAR mais próxima, sem atravessar outro apoio (a V2). Oráculo calculado aqui a
    partir das barras e dos apoios da armação."""
    from estructo.aplicacoes import viga_desenho as vd
    proj, ed, ter, v1, v2 = caso(peso_proprio=True)
    vp = pr.processar_pavimento(proj, ed, ter.id).vigas[v1.id]
    v = vd._Viga(vp.dimensionamento, vp.armacao)
    v.rebatidas()
    ent = vp.dimensionamento.entrada
    ap = sorted(ent.apoios, key=lambda a: a.s0)
    esperado = []
    extremos = [a for a in (ap[0], ap[-1]) if a.s0 <= 0.05 or a.s1 >= ent.comprimento - 0.05]   # P1 (P3 tem balanço)
    assert [a.nome for a in extremos] == ["P1"]
    for b in vp.armacao.barras:
        if any(a.s0 - 1e-6 <= p <= a.s1 + 1e-6 for a in extremos for p in (b.s0, b.s1)):
            continue
        ops = []
        for s in (b.s0, b.s1):
            if s < 0.05 or s > ent.comprimento - 0.05:
                continue
            for a in ap:
                if a.tipo != "pilar":
                    continue
                for f in (a.s0, a.s1):
                    lo, hi = sorted((s, f))
                    if not any(o is not a and o.s0 < hi - 1e-6 and o.s1 > lo + 1e-6 for o in ap):
                        ops.append(abs(f - s))
        if ops and round(min(ops) * 100) >= 1:
            esperado.append(round(min(ops) * 100))
    assert sorted(c[2] for c in v.cotas_pontas) == sorted(esperado)
    assert len(v.cotas_pontas) <= len(vp.armacao.barras)
    # a V2 (viga) nunca é referência: toda cota termina numa face de pilar
    faces_pilar = {round(f, 6) for a in ap if a.tipo == "pilar" for f in (a.s0, a.s1)}
    assert all(round(c[1], 6) in faces_pilar for c in v.cotas_pontas)
    cx = [(min(v.X(s), v.X(f)), max(v.X(s), v.X(f)), y) for s, f, _v, y in v.cotas_pontas]
    for i, a in enumerate(cx):
        for b in cx[i + 1:]:
            assert not (abs(a[2] - b[2]) < 0.35 and a[0] < b[1] and b[0] < a[1])


def test_elevacao_sem_face_do_pilar_no_meio_e_com_fechamento_do_balanco():
    """Pedido de 18/11/2026: viga de largura constante não tem linha vertical na face do pilar P3 (antes do balanço) e
    a ponta livre do balanço fecha com uma linha vertical da face de baixo à de cima."""
    from estructo.aplicacoes import viga_desenho as vd
    proj, ed, ter, v1, v2 = caso(peso_proprio=True)
    vp = pr.processar_pavimento(proj, ed, ter.id).vigas[v1.id]
    v = vd._Viga(vp.dimensionamento, vp.armacao)
    v.elevacao()
    m = v.d.m
    verticais = [[(p[0] / m, p[1] / m) for p in o.primitiva.pontos] for o in v.d.objetos
                 if o.primitiva is not None and o.primitiva.tipo == "Linha"
                 and abs(o.primitiva.pontos[0][0] - o.primitiva.pontos[1][0]) < 1e-9]
    p3 = next(a for a in vp.dimensionamento.entrada.apoios if a.nome == "P3")
    for x in (v.X(p3.s0), v.X(p3.s1)):                   # as faces do P3 só descem (não passam de y = 0)
        assert all(max(a[1], b[1]) <= 1e-9 for a, b in verticais if abs(a[0] - x) < 1e-6)
    xL = v.X(L)
    assert any(abs(a[0] - xL) < 1e-6 and {round(a[1], 6), round(b[1], 6)} == {0.0, round(v.H, 6)}
               for a, b in verticais)


def test_estribos_no_gabarito_pelo_criterio():
    """Pedido de 18/11/2026: opção dos critérios de detalhamento; uma linha por estribo dentro da viga, num nível próprio
    que sai na camada e na cor dos critérios de pranchas (cinza claro, ACI 9)."""
    from estructo import criterios as crt
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho import saida_folha as sf
    from estructo.modelo.pranchas import CriteriosPranchas
    assert crt.valor_efetivo("vigas_estribos_no_gabarito", (), ed_norma := caso()[1].norma).valor is False
    proj, ed, ter, v1, v2 = caso(peso_proprio=True)
    vp = pr.processar_pavimento(proj, ed, ter.id).vigas[v1.id]
    sem = vd.documento(vp.dimensionamento, vp.armacao, "V1")
    com = vd.documento(vp.dimensionamento, vp.armacao, "V1", estribos_no_gabarito=True)
    assert not [o for o in sem.objetos if o.nivel == vd.N_ESTRIBOS_GABARITO]
    n = sum(e.qtd for e in vp.armacao.estribos)
    assert len([o for o in com.objetos if o.nivel == vd.N_ESTRIBOS_GABARITO]) == n
    assert sf.categoria_do_nivel("Estribos no gabarito") == "estribos_gabarito"
    c = CriteriosPranchas()
    assert sf.camadas_do_escritorio(c)["estribos_gabarito"] == ("ESTRIBOGAB", 9)
    assert c.linha_estribos_gabarito == "Contínua" and c.cor_estribos_gabarito_pdf == "#C0C0C0"
    del ed_norma


def test_pele_da_v2_desenhada_e_na_tabela():
    """Pergunta de 18/11/2026: a V2 (h = 80 cm > 60 cm) tem pele obrigatória (17.3.5.2.3). Oráculo: 0,10 % de
    bw·h = 0,001·25·80 = 2,0 cm² por face; com ø 8 (0,503 cm²) são ⌈2,0/0,503⌉ = 4 barras por face. O detalhe tem o
    ferro com 8 barras (entra na tabela), a chamada «2x4» e as 8 barras no corte com «4x2»."""
    import math
    from estructo.aplicacoes import viga_desenho as vd
    proj, ed, ter, v1, v2 = caso(peso_proprio=True)
    vp = pr.processar_pavimento(proj, ed, ter.id).vigas[v2.id]
    assert math.ceil(0.001 * 25 * 80 / (math.pi * 0.8 ** 2 / 4)) == 4
    doc = vd.documento(vp.dimensionamento, vp.armacao, "V2")
    # (CAL.6, D-1826: o porta-estribo também é ø8 reto; a pele é o ø8 reto com as 8 barras)
    pele = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.bitola == 8.0 and o.ferro.tipo == "reto"
            and o.ferro.quantidade == 8]
    assert len(pele) == 1
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "2x4" in textos and "4x2" in textos


def test_faces_dos_pilares_intermediarios_atravessam_as_rebatidas():
    """Pedido de 18/11/2026 (exemplo V255/V256 do escritório): traço-ponto na face do pilar intermediário atravessando as
    rebatidas, na face a que mais cotas das pontas se referem (empate, a da direita), interrompido nos textos; todo
    apoio interno tem a linha, inclusive a viga V2 (pedido de 18/11/2026, 22h46 em Cuiabá)."""
    from estructo.aplicacoes import viga_desenho as vd
    proj, ed, ter, v1, v2 = caso(peso_proprio=True)
    vp = pr.processar_pavimento(proj, ed, ter.id).vigas[v1.id]
    v = vd._Viga(vp.dimensionamento, vp.armacao)
    v.rebatidas()
    v.faces(-4.0, v.H + vd.FACES_ACIMA)
    m = v.d.m
    faces = [[(p[0] / m, p[1] / m) for p in o.primitiva.pontos] for o in v.d.objetos
             if o.nivel == vd.N_FACES and o.primitiva is not None]
    xs = {round(a[0], 6) for a, b in faces}
    ap = {a.nome: a for a in vp.dimensionamento.entrada.apoios}
    n0 = sum(abs(c[1] - ap["P3"].s0) < 1e-6 for c in v.cotas_pontas)
    n1 = sum(abs(c[1] - ap["P3"].s1) < 1e-6 for c in v.cotas_pontas)
    assert n0 + n1 > 0
    f3 = ap["P3"].s0 if n0 > n1 else ap["P3"].s1
    assert round(v.X(f3), 6) in xs                       # uma linha só no P3, na face das cotas
    assert round(v.X(ap["P3"].s1 if f3 == ap["P3"].s0 else ap["P3"].s0), 6) not in xs
    assert {round(v.X(ap["V2"].s0), 6), round(v.X(ap["V2"].s1), 6)} & xs   # apoio interno em viga também
    textos = [o for o in v.ocupado if len(o) > 4 and o[4] in ("cham", "reto")]
    for (x, ya), (_x, yb) in faces:                    # nenhuma linha passa por cima de chamada ou valor
        lo, hi = sorted((ya, yb))
        assert not any(t[0] < x < t[1] and t[2] < hi and t[3] > lo for t in textos)


def test_v2_fechada_nas_extremidades_e_pele_entre_a_viga_e_os_positivos():
    """Pedidos de 18/11/2026: a V2 fecha nas faces de fora dos pilares extremos (linha da face de baixo à de cima) e a
    pele fica sempre entre a viga e a armadura positiva (linha mais perto da viga)."""
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.vigas import armacao as am
    proj, ed, ter, v1, v2 = caso(peso_proprio=True)
    vp = pr.processar_pavimento(proj, ed, ter.id).vigas[v2.id]
    v = vd._Viga(vp.dimensionamento, vp.armacao)
    v.elevacao()
    v.rebatidas()
    m = v.d.m
    ap = sorted(vp.dimensionamento.entrada.apoios, key=lambda a: a.s0)
    linhas = [[(p[0] / m, p[1] / m) for p in o.primitiva.pontos] for o in v.d.objetos
              if o.nivel == vd.N_TEXTOS and o.primitiva is not None and o.primitiva.tipo == "Linha"]
    for x in (v.X(ap[0].s0), v.X(ap[-1].s1)):
        assert any(abs(a[0] - x) < 1e-6 and abs(b[0] - x) < 1e-6 and min(a[1], b[1]) <= 1e-9
                   and max(a[1], b[1]) >= v.H - 1e-9 for a, b in linhas)
    y = {id(b): yb for b, yb, _c in v._pontas}
    pele = [y[id(b)] for b in vp.armacao.barras if b.face == am.PELE]
    pos = [y[id(b)] for b in vp.armacao.barras if b.face == am.INFERIOR]
    assert pele and pos and min(pele) > max(pos)


def test_linhas_auxiliares_passam_da_ultima_fila_de_ferros():
    """Pedido de 18/11/2026 (23h18 em Cuiabá): as linhas auxiliares passam do limite do último ferro negativo (em cima,
    acima do valor do trecho reto) e do último positivo (embaixo, abaixo da chamada)."""
    from estructo.aplicacoes import viga_desenho as vd
    proj, ed, ter, v1, v2 = caso(peso_proprio=True)
    for viga in (v1, v2):
        vp = pr.processar_pavimento(proj, ed, ter.id).vigas[viga.id]
        v = vd._Viga(vp.dimensionamento, vp.armacao)
        v.rebatidas()
        v.faces(-1.5, v.H + vd.FACES_ACIMA)
        m = v.d.m
        ys = [p[1] / m for o in v.d.objetos if o.nivel == vd.N_FACES for p in o.primitiva.pontos]
        filas = [y for _b, y, _c in v._pontas]
        assert max(ys) >= max(filas) + 0.1 + vd.T          # acima do valor do trecho reto da fila mais alta
        assert min(ys) <= min(filas) - vd.CHAMADA_INF - 0.05   # abaixo da chamada da fila mais baixa


def test_linha_auxiliar_traco_longo_traco_curto_e_ordem_das_filas():
    """Pedidos de 18/11/2026: a linha auxiliar é a do exemplo do escritório (ESTILO_TQS_0003: 5, vão 4, 1, vão 5 mm de
    papel; medida no DXF da V256), não o traço-ponto; nas filas, as barras de extremidade ficam por fora e as internas
    junto da viga (V2: N2 abaixo dos N1)."""
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho import saida_folha as sf
    assert sf.tipo_de_linha_do_nivel(dict(vd.NIVEIS)[vd.N_FACES]) == "ESTILO_TQS_0003"
    assert sf.LINHA_TQS_EIXO_PADRAO_MM == (15.0, 5.0, -4.0, 1.0, -5.0)
    proj, ed, ter, v1, v2 = caso(peso_proprio=True)
    vp = pr.processar_pavimento(proj, ed, ter.id).vigas[v2.id]
    v = vd._Viga(vp.dimensionamento, vp.armacao)
    v.rebatidas()
    y = {vp.armacao.marca(b): yb for b, yb, _c in v._pontas}
    assert y[2] < y[1]                                  # o N2 (interno, mais longo) abaixo dos N1 (de extremidade)
