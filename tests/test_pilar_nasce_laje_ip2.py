"""IP.2 (D-1371): o pilar que nasce em laje ganha apoio no pórtico e leva a carga dele à grelha da laje.

Obra OBRA-10 (TQS V22, 07/12/2026): os P302–P307 do ático nascem na laje da cobertura; sem apoio no pórtico o ático
ficava solto (82 m no PP, γz 4,3, pilares e sapatas recusados). O PORFOR.LST do TQS avisa «Pilar 302 nasce no piso 5
mas não aparece apoiando em viga ==>> criada restrição de apoio».

Caso dos testes (oráculo à mão, antes do código): Fundação 0, Piso 1 em 3 m, Cobertura em 6 m.
- P1 (0; 0), P2 (6; 0), P5 (0; 6), P6 (6; 6), 20 × 20, da fundação ao Piso 1; P4 (6; 3), 20 × 20, da fundação à
  cobertura (passa no meio da V4 do Piso 1).
- Piso 1: vigas de borda V1 a V4 (20 × 50) no quadrado 6 × 6 m e a laje L1 (h = 12 cm) dentro dele.
- P3 (3; 3), 20 × 20, nasce na LAJE do Piso 1 (nasce_em = Laje) e vai à cobertura: um lance de 3 m.
- Cobertura: VB (3; 3)–(6; 3), 20 × 50, com 10 kN/m permanentes lançados (30 kN no eixo de 3 m).

Oráculos:
1. Construção: a base do P3 tem um vínculo só em UZ (giros e plano livres) e faixas da laje no plano (D-1050); o
   pórtico monta sem o erro de mecanismo (antes: K2-SEM-APOIO).
2. Peso próprio do lance do P3: γc · 0,20 · 0,20 · 3,00 = 25 × 0,12 = 3,0 kN (γc = 25 kN/m³, NBR 6120, tabela 1).
3. A carga do P3 na laje (pela descida) é a reação do P3 na grelha da cobertura mais o peso do lance (corpo livre do
   pilar, Beer e Johnston, *Estática*, 9.ª ed., 4.1); a força vai a uma barra de laje a até 0,50 m do centro (3; 3).
4. Equilíbrio do pórtico transferido no caso Permanente: Σ reações verticais = 30,0 kN da VB + a carga do P3 que a
   grelha do Piso 1 levou às vigas (a reação do apoio da laje no pórtico não volta para a estrutura). Tolerância 10⁻³ kN.
"""
import pytest

from estructo.analitico import cargas, grelha, portico, transferencia
from estructo.analitico import combinacoes as cm
from estructo.analitico import pilares_nascendo as pn
from estructo.analitico import mola_laje
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.vigas import processamento as pv


def _pilar(ed, nome, x, y, nasce, morre, **kw):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id, **kw)
    el.converter_pilar_antigo(ed, p)   # D-590: montado na convenção antiga
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.20
    ed.pilares.append(p)
    return p


def _caso():
    ed = Edificio("Nasce na laje", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                              Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                                                              Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, piso, cob = ed.pavimentos
    for nome, x, y in (("P1", 0.0, 0.0), ("P2", 6.0, 0.0), ("P5", 0.0, 6.0), ("P6", 6.0, 6.0)):
        _pilar(ed, nome, x, y, fund, fund)
    _pilar(ed, "P4", 6.0, 3.0, fund, piso)
    p3 = _pilar(ed, "P3", 3.0, 3.0, piso, piso, nasce_em="Laje")
    for nome, pts in (("V1", [(0.0, 0.0), (6.0, 0.0)]), ("V2", [(0.0, 6.0), (6.0, 6.0)]),
                      ("V3", [(0.0, 0.0), (0.0, 6.0)]), ("V4", [(6.0, 0.0), (6.0, 6.0)])):
        piso.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    piso.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (6.0, 0.0), (6.0, 6.0), (0.0, 6.0)], espessura=0.12))
    cob.vigas.append(el.Viga("VB", b=0.20, h=0.50, pontos=[(3.0, 3.0), (6.0, 3.0)],
                             cargas=[el.CargaAplicada("Permanente", 10.0, "parede")]))
    return proj, ed, piso, cob, p3


def _base(s, p3):
    return next(v for v in s.vinculos if any(o.elemento_id == p3.id and o.motivo == "base_pilar" for o in v.origem))


def test_a_base_do_pilar_que_nasce_na_laje_tem_apoio_vertical_e_faixas_no_plano():
    proj, ed, piso, _cob, p3 = _caso()
    proj.criterios.append(Criterio("portico_mola_da_laje", 0.0, "edifício", ed.id))   # D-1371 sem a D-1372
    s = portico.gerar(proj, ed)
    assert s.erros == []
    v = _base(s, p3)
    assert v.restricoes == (False, False, True, False, False, False) and v.molas == ()
    no = s.no(v.no)
    assert (no.x, no.y, no.z) == pytest.approx((3.0, 3.0, 3.0))
    faixas = [b for b in s.barras if b.origem and b.origem[0].motivo == "faixa_laje_pilar_solto"
              and v.no in (b.no_i, b.no_j)]
    assert 1 <= len(faixas) <= 2
    assert any(d.codigo == "K2-NASCE-LAJE" and "D-1371" in d.mensagem for d in s.diagnosticos)


def _uz_da_carga(proj, ed, piso, carga):
    """Deslocamentos da grelha do Piso 1 com e sem a carga pontual (diferença: só o efeito dela; caminho das cargas
    lançadas, independente dos casos unitários da mola)."""
    sem = pv.resolver_grelha(proj, ed, piso.id, 1)
    piso.cargas_pontuais.append(carga)
    try:
        com = pv.resolver_grelha(proj, ed, piso.id, 1)
    finally:
        piso.cargas_pontuais.remove(carga)
    return sem, com


def test_mola_da_laje_e_a_inversa_da_flexibilidade_da_grelha_no_ponto():
    """IP.2c (D-1372). Oráculo: coeficiente de influência (Soriano, *Análise de Estruturas*, cap. 5): kz = F/δz com a
    carga lançada pelo caminho comum (CargaPontual de 10 kN no nó da laje mais perto de (3; 3), D-461) na grelha do Piso 1, e kr = M/θ com o
    momento de 10 kN·m. Estrutura linear: a diferença entre as grelhas com e sem a carga é o efeito dela. Rigidez
    integral (inercia_lajes = inercia_vigas = 1), a mesma da grelha comum."""
    proj, ed, piso, _cob, p3 = _caso()
    for chave in ("inercia_lajes", "inercia_vigas"):
        proj.criterios.append(Criterio(chave, 1.0, "edifício", ed.id))
    kz, krx, kry, no = mola_laje.molas_no_ponto(proj, ed, piso.id, 1, (3.0, 3.0))
    for comp, idx, k in ((2, 2, kz), (3, 3, krx), (4, 4, kry)):
        valores = [0.0] * 5
        valores[comp] = 10.0
        ponto = grelha.gerar(proj, ed, piso.id, 1).no(no)                       # malha de 0,30: nó em (3,15; 3,15)
        carga = el.CargaPontual("C1", pontos=[(ponto.x, ponto.y)], permanente=valores)
        sem, com = _uz_da_carga(proj, ed, piso, carga)
        caso = next(c for c in com.resultados if c != "PP" and any(
            abs(com.resultados[c].deslocamentos[no][i] - sem.resultados[c].deslocamentos[no][i]) > 1e-12
            for i in range(6)))
        delta = abs(com.resultados[caso].deslocamentos[no][idx] - sem.resultados[caso].deslocamentos[no][idx])
        assert 10.0 / delta == pytest.approx(k, rel=1e-6)
    assert kz > 0.0 and krx > 0.0 and kry > 0.0


def test_mola_da_laje_com_a_rigidez_da_analise_global():
    """IP.2g (D-1375): a mola usa a grelha com a inércia à flexão reduzida da 15.7.3 (lajes 0,3, vigas 0,4), como a
    laje do Modelo VI do TQS. Oráculo por limites (rigidez linear em EI e GJ): com a flexão toda multiplicada por f e a
    torção mantida, f·k ≤ k(f) ≤ k, porque cada termo da matriz de rigidez fica entre f vezes e uma vez o original."""
    proj, ed, piso, _cob, _p3 = _caso()
    for chave in ("inercia_lajes", "inercia_vigas"):
        proj.criterios.append(Criterio(chave, 1.0, "edifício", ed.id))
    cheio = mola_laje.molas_no_ponto(proj, ed, piso.id, 1, (3.0, 3.0))[:3]
    proj2, ed2, piso2, _c2, _p32 = _caso()
    for chave in ("inercia_lajes", "inercia_vigas"):
        proj2.criterios.append(Criterio(chave, 0.5, "edifício", ed2.id))
    meio = mola_laje.molas_no_ponto(proj2, ed2, piso2.id, 1, (3.0, 3.0))[:3]
    for k, km in zip(cheio, meio):
        assert 0.5 * k * (1 - 1e-9) <= km < k
    proj3, ed3, piso3, _c3, _p33 = _caso()                        # padrão: 0,3 e 0,4 (15.7.3)
    assert mola_laje.reducoes(proj3, ed3) == (0.3, 0.4)
    assert mola_laje.molas_no_ponto(proj3, ed3, piso3.id, 1, (3.0, 3.0))[0] < cheio[0]


def test_com_a_mola_da_laje_a_base_vira_apoio_elastico():
    """IP.2c (D-1372): a base do P3 leva as três molas da grelha (UZ, RX, RY), sem restrição rígida."""
    proj, ed, piso, _cob, p3 = _caso()
    proj.criterios.append(Criterio("portico_mola_da_laje_acoplada", 0.0, "edifício", ed.id))   # só a diagonal
    kz, krx, kry, _no = mola_laje.molas_no_ponto(proj, ed, piso.id, 1, (3.0, 3.0))
    s = portico.gerar(proj, ed)
    assert s.erros == []
    v = _base(s, p3)
    assert v.restricoes == (False,) * 6
    assert dict(v.molas) == pytest.approx({"RX": krx, "RY": kry, "UZ": kz}, rel=1e-9)
    assert any(d.codigo == "K2-NASCE-LAJE" and "D-1372" in d.mensagem for d in s.diagnosticos)
    t = transferencia.transferir_edificio(proj, ed, cargas.carregar_portico(proj, ed, s), isolar=False).portico
    r = cm.resolver_casos(t)["Permanente"]
    assert abs(r.deslocamentos[v.no][2]) < 0.05                                    # cm, não metros (IP.2d)


def test_a_laje_recebe_a_carga_do_pilar_pela_descida():
    proj, ed, piso, cob, p3 = _caso()
    assert [p.nome for p in pn.nascendo_na_planta(ed, piso.id, 1)] == ["P3"]
    assert pn.nascendo_na_planta(ed, piso.id, 1, ("Viga",)) == []
    de_cima = pv.resolver_grelha(proj, ed, cob.id, 1)
    reacao = pn.reacao_na_grelha(de_cima.snapshot, de_cima.resultados, p3.id)
    carga = pn.carga_de_cima(proj, ed, p3, lambda pav, k: (de_cima.snapshot, de_cima.resultados))
    assert carga["Permanente"] == pytest.approx(reacao["Permanente"], abs=1e-6)
    assert 0.0 < carga["Permanente"] < 30.0
    assert carga["PP"] == pytest.approx(reacao["PP"] + 3.0, abs=1e-3)          # lance: 25 × 0,2 × 0,2 × 3
    t = transferencia._com_pilares_em_laje(proj, ed, [grelha.carregada(proj, ed, piso.id, 1, 0)], isolar=False)[0]
    nas = [c for c in t.cargas_concentradas if c.origem[0].elemento_id == p3.id and c.caso == "Permanente"]
    assert len(nas) == 1 and nas[0].forca[2] == pytest.approx(-carga["Permanente"], abs=1e-3)
    barra = next(b for b in t.barras if b.id == nas[0].barra_id)
    assert barra.tipo == "grelha_laje"
    geo = cargas._Geometria(t)
    _t, _p3, d = cargas._projecao(geo, barra.id, (3.0, 3.0))
    assert d <= pn.ALCANCE_LAJE


def test_equilibrio_do_portico_com_a_carga_do_pilar_na_laje():
    proj, ed, piso, _cob, p3 = _caso()
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    t = transferencia.transferir_edificio(proj, ed, s, isolar=False).portico
    assert t.erros == []
    r = cm.resolver_casos(t)["Permanente"]
    total = sum(r.reacoes.get(v.id, r.reacoes.get(v.no, (0.0,) * 6))[2] for v in t.vinculos)
    g = transferencia._com_pilares_em_laje(proj, ed, [grelha.carregada(proj, ed, piso.id, 1, 0)], isolar=False)[0]
    na_laje = sum(-c.forca[2] for c in g.cargas_concentradas
                  if c.origem[0].elemento_id == p3.id and c.caso == "Permanente")
    assert total == pytest.approx(30.0 + na_laje, abs=1e-3)
    base = _base(t, p3)
    assert r.reacoes.get(base.id, r.reacoes.get(base.no))[2] > 0.0                # a laje empurra o pilar para cima


def test_giro_da_laje_carregada_entra_como_momento_na_base():
    """IP.2e (D-1373). Oráculo: equivalente de Thévenin da grelha no ponto (Soriano, *Análise de Estruturas*, cap. 5,
    superposição): mola k em série com o giro θ0 da laje carregada sem o pilar, igual a um momento k·θ0 no nó da base.
    θ0 sai da grelha do Piso 1 resolvida à parte (cargas dela, sem a carga do pilar); k da mola da laje (D-1372).
    Rigidez integral nas duas (inercia_lajes = inercia_vigas = 1)."""
    proj, ed, piso, _cob, p3 = _caso()
    for chave in ("inercia_lajes", "inercia_vigas"):
        proj.criterios.append(Criterio(chave, 1.0, "edifício", ed.id))
    proj.criterios.append(Criterio("portico_mola_da_laje_acoplada", 0.0, "edifício", ed.id))   # só a diagonal
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    t = transferencia.transferir_edificio(proj, ed, s, isolar=False).portico
    v = _base(t, p3)
    molas = dict(v.molas)
    g = grelha.carregada(proj, ed, piso.id, 1, 0)
    no_g = mola_laje._no_mais_perto(g, (3.0, 3.0))
    r = cm.resolver_casos(g)
    giros = {c.caso: c.momento for c in t.cargas_nodais if c.no == v.no and c.origem[0].motivo == "giro_da_laje"}
    assert giros, "a laje carregada gira no ponto (3,15; 3,15), fora do centro"
    for caso, m in giros.items():
        d = r[caso].deslocamentos[no_g]
        assert m == pytest.approx((molas["RX"] * d[3], molas["RY"] * d[4], 0.0), rel=1e-9, abs=1e-12)
    proj.criterios.append(Criterio("portico_giro_da_laje", 0.0, "edifício", ed.id))
    s0 = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    t0 = transferencia.transferir_edificio(proj, ed, s0, isolar=False).portico
    assert not [c for c in t0.cargas_nodais if c.origem[0].motivo == "giro_da_laje"]


def test_mesa_rigida_na_secao_do_pilar_enrijece_a_mola():
    """IP.2h (D-1376): como o TQS (barras rígidas do nó do pilar aos nós de laje da seção), a mola usa um nó mestre
    ligado por elos rígidos aos nós de laje a até raio + 0,05 m. Oráculo (teorema da energia, Rayleigh: vínculo a mais
    não diminui a rigidez): carga no mestre = carga no nó n da estrutura com os vínculos rígidos, então cada termo
    k (FZ, MX, MY) do mestre é ≥ o do nó n sozinho, para todo nó n ligado."""
    proj, ed, piso, _cob, _p3 = _caso()
    g = mola_laje.reduzida(grelha.gerar(proj, ed, piso.id, 1), *mola_laje.reducoes(proj, ed))
    gm, mestre = mola_laje.com_mestre(g, (3.0, 3.0), 0.30)
    ligados = [b.no_j for b in gm.barras if b.no_i == mestre]
    assert len(ligados) >= 2 and all(gm.no(n).x != 3.0 or gm.no(n).y != 3.0 for n in ligados)
    from estructo.analitico.solver import snapshot as ss
    km = mola_laje._calcular(g, piso.id, 1, (3.0, 3.0), 0.5, None, ss, 0.30)
    for n in ligados:
        p = g.no(n)
        kn = mola_laje._calcular(g, piso.id, 1, (p.x, p.y), 0.5, None, ss, 0.0)
        assert all(a >= b * (1 - 1e-9) for a, b in zip(km[:3], kn[:3]))
    assert mola_laje.raio_do_pilar(_p3) == pytest.approx(0.10)


def _flexibilidade_lancada(proj, ed, piso, no):
    """Matriz de flexibilidade 3 × 3 (UZ para cima, RX, RY) no nó da grelha do Piso 1 pelas cargas lançadas (CargaPontual
    de 10 kN e de 10 kN·m, D-461), coluna a coluna: a diferença entre as grelhas com e sem a carga (estrutura linear)."""
    ponto = grelha.gerar(proj, ed, piso.id, 1).no(no)
    f = [[0.0] * 3 for _ in range(3)]
    for j, (comp, sinal) in enumerate(((2, -1.0), (3, 1.0), (4, 1.0))):       # FZ da carga lançada é para baixo
        valores = [0.0] * 5
        valores[comp] = 10.0
        carga = el.CargaPontual("C1", pontos=[(ponto.x, ponto.y)], permanente=valores)
        sem, com = _uz_da_carga(proj, ed, piso, carga)
        caso = next(c for c in com.resultados if c != "PP" and any(
            abs(com.resultados[c].deslocamentos[no][i] - sem.resultados[c].deslocamentos[no][i]) > 1e-12
            for i in range(6)))
        for i, idx in enumerate((2, 3, 4)):
            f[i][j] = sinal * (com.resultados[caso].deslocamentos[no][idx] - sem.resultados[caso].deslocamentos[no][idx]) / 10.0
    return f


def test_rigidez_acoplada_da_laje_e_a_inversa_da_flexibilidade_inteira():
    """IP.2i (D-1377). Oráculo: K·F = I (Soriano, *Análise de Estruturas*, cap. 5: a rigidez condensada num nó é a
    inversa da flexibilidade dele), com F medida pelas cargas lançadas (caminho independente dos casos unitários). Os
    termos cruzados existem (o P3 fica fora do centro da laje: Z e giro acoplados) e a diagonal de K passa a de 1/Fii
    (a mola só diagonal da D-1372 é mais mole)."""
    import numpy as np
    proj, ed, piso, _cob, _p3 = _caso()
    for chave in ("inercia_lajes", "inercia_vigas"):
        proj.criterios.append(Criterio(chave, 1.0, "edifício", ed.id))
    k, no = mola_laje.rigidez_no_ponto(proj, ed, piso.id, 1, (3.0, 3.0))
    f = _flexibilidade_lancada(proj, ed, piso, no)
    assert np.allclose(np.array(k) @ np.array(f), np.eye(3), atol=1e-6)
    assert np.allclose(k, np.array(k).T, rtol=1e-9)
    kz, krx, kry, _n = mola_laje.molas_no_ponto(proj, ed, piso.id, 1, (3.0, 3.0))
    assert abs(k[0][1]) + abs(k[0][2]) > 1e-3 * k[0][0]
    for kii, kd in zip((k[0][0], k[1][1], k[2][2]), (kz, krx, kry)):
        assert kii >= kd * (1 - 1e-9)


def test_base_na_rigidez_acoplada_e_giro_por_k_vezes_u0():
    """IP.2i (D-1377): com o padrão (`portico_mola_da_laje_acoplada` = 1) a base do P3 é uma mola de coeficientes (k = E ×
    coef, D-183) que devolve K com o Ecs do material do pilar; a carga da laje carregada no nó é K·(0, θx0, θy0)
    (Thévenin, Soriano cap. 5), com θ0 da grelha à parte. Aqui com o recalque fora (`portico_recalque_da_laje` = 0,
    hipótese D-1373); com ele, o teste seguinte."""
    from estructo.analitico.solver.snapshot import modulos
    proj, ed, piso, _cob, p3 = _caso()
    for chave in ("inercia_lajes", "inercia_vigas"):
        proj.criterios.append(Criterio(chave, 1.0, "edifício", ed.id))
    proj.criterios.append(Criterio("portico_recalque_da_laje", 0.0, "edifício", ed.id))
    k, _no = mola_laje.rigidez_no_ponto(proj, ed, piso.id, 1, (3.0, 3.0), raio=mola_laje.raio_do_pilar(p3))
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    t = transferencia.transferir_edificio(proj, ed, s, isolar=False).portico
    assert t.erros == []
    v = _base(t, p3)
    assert v.restricoes == (False,) * 6 and v.molas == () and v.mola_regra.regra == "laje_IP2i"
    mat = next(m for m in t.materiais if m.id == v.mola_regra.material_id)
    e = modulos(mat.fck)[0]
    gls = ("UZ", "RX", "RY")
    for a, b, c in v.mola_regra.coeficientes:
        assert e * c == pytest.approx(k[gls.index(a)][gls.index(b)], rel=1e-9)
    assert any(d.codigo == "K2-NASCE-LAJE" and "D-1377" in d.mensagem for d in t.diagnosticos)
    assert any(b.origem and b.origem[0].motivo == "faixa_laje_pilar_solto" and v.no in (b.no_i, b.no_j)
               for b in t.barras)                                               # o plano continua nas faixas
    g = grelha.carregada(proj, ed, piso.id, 1, 0)
    gm, no_g = mola_laje.com_mestre(g, (3.0, 3.0), mola_laje.raio_do_pilar(p3))
    r = cm.resolver_casos(mola_laje.reduzida(gm, *mola_laje.reducoes(proj, ed)))
    cargas_gl = {c.caso: c for c in t.cargas_nodais if c.no == v.no and c.origem[0].motivo == "giro_da_laje"}
    assert cargas_gl
    for caso, c in cargas_gl.items():
        d = r[caso].deslocamentos[no_g]
        u0 = (0.0, d[3], d[4])
        ku = [sum(k[i][j] * u0[j] for j in range(3)) for i in range(3)]
        assert c.forca == pytest.approx((0.0, 0.0, ku[0]), abs=1e-9)
        assert c.momento == pytest.approx((ku[1], ku[2], 0.0), rel=1e-9, abs=1e-12)


def test_recalque_da_laje_entra_na_base_por_k_vezes_u0():
    """IP.2k (D-1410). Oráculo: equivalente de Thévenin da grelha no ponto com o vetor inteiro u0 = (uz0, θx0, θy0) da
    laje carregada sem o pilar (Soriano, *Análise de Estruturas*, cap. 5, superposição): carga nodal K·u0, agora com a
    parcela do recalque. Conferência independente pela superposição: a diferença para o caso só com os giros (critério 0)
    é K·(uz0, 0, 0), e a base do P3 desce mais no pórtico, com a laje (peso próprio da L1), como a base do pilar no
    Modelo VI do TQS (OBRA-10, FOR0001.RSX: P302 −29,6 mm)."""
    proj, ed, piso, _cob, p3 = _caso()
    for chave in ("inercia_lajes", "inercia_vigas"):
        proj.criterios.append(Criterio(chave, 1.0, "edifício", ed.id))
    k, _no = mola_laje.rigidez_no_ponto(proj, ed, piso.id, 1, (3.0, 3.0), raio=mola_laje.raio_do_pilar(p3))
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    t = transferencia.transferir_edificio(proj, ed, s, isolar=False).portico
    assert t.erros == []
    v = _base(t, p3)
    g = grelha.carregada(proj, ed, piso.id, 1, 0)
    gm, no_g = mola_laje.com_mestre(g, (3.0, 3.0), mola_laje.raio_do_pilar(p3))
    r = cm.resolver_casos(mola_laje.reduzida(gm, *mola_laje.reducoes(proj, ed)))
    com = {c.caso: c for c in t.cargas_nodais if c.no == v.no and c.origem[0].motivo == "giro_da_laje"}
    assert com
    for caso, c in com.items():
        d = r[caso].deslocamentos[no_g]
        ku = [sum(k[i][j] * u0 for j, u0 in enumerate((d[2], d[3], d[4]))) for i in range(3)]
        assert c.forca == pytest.approx((0.0, 0.0, ku[0]), rel=1e-9, abs=1e-12)
        assert c.momento == pytest.approx((ku[1], ku[2], 0.0), rel=1e-9, abs=1e-12)
    assert r["PP"].deslocamentos[no_g][2] < 0.0
    proj.criterios.append(Criterio("portico_recalque_da_laje", 0.0, "edifício", ed.id))
    s0 = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    t0 = transferencia.transferir_edificio(proj, ed, s0, isolar=False).portico
    sem = {c.caso: c for c in t0.cargas_nodais if c.no == v.no and c.origem[0].motivo == "giro_da_laje"}
    for caso, c in com.items():
        uz0 = r[caso].deslocamentos[no_g][2]
        dif = [a - b for a, b in zip((*c.forca, *c.momento), (*sem[caso].forca, *sem[caso].momento))]
        assert dif == pytest.approx([0.0, 0.0, k[0][0] * uz0, k[1][0] * uz0, k[2][0] * uz0, 0.0], rel=1e-9, abs=1e-12)
    uz_com = cm.resolver_casos(t)["PP"].deslocamentos[v.no][2]
    uz_sem = cm.resolver_casos(t0)["PP"].deslocamentos[v.no][2]
    assert uz_com < uz_sem                                                  # a base desce mais com o recalque
