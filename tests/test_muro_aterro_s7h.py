"""S.7h: o aterro do muro integrado com os campos do muro (P.6c8c): terrapleno inclinado β, camadas, drenagem (D-279)
e passivo do solo à frente, pelo motor do MuroCalc, o mesmo do cálculo isolado (P.6c8).

Muro do S.7c: L = 4 m, H = 3,0, h = 0,4 (Hf = 2,6), B = 2,0, a = 0,3, t = 0,2 (face do aterro em x = 0,5, talão de
1,5 m), Rankine, γ = 18, γsat = 20, γw = 10 kN/m³, φ' = 30°, sem sobrecarga. Oráculos à mão (Das, *Principles of
Foundation Engineering*, 7.ª ed., cap. 7 e 8):

1. β = 10°, com drenagem: Ka de Rankine com terrapleno inclinado,
   Ka = cos β·(cos β − √(cos²β − cos²φ'))/(cos β + √(cos²β − cos²φ')) = 0,984808·0,515930/1,453685 = 0,349520 (Das, cap. 7). No fuste, a pressão
   inteira é tomada horizontal (ω = 0 na face, D-34 do MuroCalc): E = Ka·γ·Hf²/2·L = 0,349520·18·2,6²/2·4 = 85,059 kN.
   Talão: a superfície sobe com tg β a partir da face (x = 0,5), altura média 2,6 + 0,75·tg 10° = 2,732246 m;
   W = 18·2,732246·1,5·4 = 295,08 kN.
2. Duas camadas, de cima: 1,0 m com γ = 16 e φ' = 30° (Ka1 = 1/3); 1,6 m com γ = 19 e φ' = 35° (Ka2 = tg²27,5° =
   0,270990). E/L = Ka1·16·1,0²/2 + Ka2·(16·1,0·1,6 + 19·1,6²/2) = 2,6667 + 0,270990·(25,6 + 24,32) = 16,1945 kN/m;
   na interface (y = 0,4 + 1,6 = 2,0) a pressão salta de Ka1·16 = 5,3333 para Ka2·16 = 4,3358 kPa.
   W = (16·1,0 + 19·1,6)·1,5·4 = 278,4 kN.
3. Sem drenagem eficaz (campo desmarcado; o padrão do escritório é drenagem eficaz, D-279): aterro saturado até a superfície, σ'v = (20 − 10)·z e u = 10·z;
   E = (Ka·10 + 10)·Hf²/2·L = (10/3 + 10)·2,6²/2·4 = 180,267 kN; W = 20·2,6·1,5·4 = 312 kN. Na estabilidade, a
   subpressão vai de 10·3,0 = 30 kPa no talão a 0 na ponta: U = 30·2,0/2 = 30 kN/m.
4. Passivo com 1,0 m de solo à frente: Kp = tg²60° = 3, Pp = 3·18·1,0²/2 = 27 kN/m, reduzido por 2,0: 13,5 kN/m
   (o menor φ' entre aterro e fundação, 30°). Com o S.7f (N = 103,2 kN/m, H = 27,0 kN/m, φ'base = 30°):
   FS = (103,2·tg 20° + 13,5)/27,0 = (37,5617 + 13,5)/27,0 = 1,891175.
5. β = 10° na estabilidade: o plano vertical pelo fim do talão vai até H' = 3,0 + 1,5·tg 10° = 3,264490 m; a pressão é
   Ka·γ·z paralela ao terrapleno, horizontal Ka·γ·z·cos β (Das, cap. 8). A faixa de 0 a h (z de H' − 0,4 a H'):
   ΔE = Ka·cos β·γ·(H'² − (H' − 0,4)²)/2 = 0,349520·0,984808·18·(10,656896 − 8,205303)/2 = 7,5948 kN/m.
   O H da verificação é o do plano inteiro: Eh = Ka·cos β·γ·H'²/2 = 0,344210·18·10,656896/2 = 33,0139 kN/m (o modelo
   carrega só a face, Ka·γ·Hf²/2 = 21,265 kN/m; a diferença de h para cima entra na verificação).
6. Coesão: c' = 10 kPa no aterro com Rankine e β = 0 não muda o empuxo do pórtico (desprezada, hipótese do S.7c).
7. Pavimento repetido (2 ocorrências, cotas 0 e 3, fundos em −3 e 0) com NA na cota −1,6 e drenagem eficaz: a 1ª
   ocorrência tem água (E = 95,787 kN, como no S.7c) e a 2ª fica seca (E = 81,12 kN).
8. Dente de 0,40 m sob a base, 1,0 m de solo à frente (D-31 e D-38 do MuroCalc). Passivo só abaixo da base, com o solo
   acima do topo dela como sobrecarga: q = 18·(1,0 − 0,4) = 10,8 kPa; Pp = 3·(10,8·0,4 + 18·0,4²/2) = 17,28 kN/m, por
   2,0: 8,64 kN/m. O ativo desce até o fundo do dente: H = 18/3·3,4²/2 = 34,68 kN/m (27,0 até a base).
   FS = (103,2·tg 20° + 8,64)/34,68 = (37,5617 + 8,64)/34,68 = 1,332229.
   Parcela do dente (3,4² − 3,0² = 2,56 m²): solo K·18·2,56/2 = 7,68 (Ka = 1/3) ou 11,52 (K0 = 0,5); sobrecarga de
   10 kPa: K·10·0,4 = 1,3333 ou 2,0; aterro saturado: (10/3 + 10)·2,56/2 = 17,0667 kN/m.
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import cargas, empuxo_muro as em, portico
from estructo.analitico import estabilidade_muro as est
from estructo.analitico.combinacoes import CombinacaoAnalise, combinar
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import muros as mu
from estructo.modelo.empuxo import Empuxo
from tests.test_muro_empuxo_s7c import _area as _area_casca
from tests.test_muro_empuxo_s7c import _resultantes

L, HF, TALAO = 4.0, 2.6, 1.5
R30 = math.radians(30.0)
C = CombinacaoAnalise("C", "característica", (("PP", 1.0), ("Empuxo", 1.0), ("Peso do aterro", 1.0)))


def _ka_beta(phi, beta):
    cb, cp = math.cos(beta), math.cos(phi)
    raiz = math.sqrt(cb * cb - cp * cp)
    return cb * (cb - raiz) / (cb + raiz)


def _projeto(campos_empuxo=None, **campos):
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo")])
    ce = dict(metodo="Rankine", gama=18.0, gama_sat=20.0, phi=R30, coesao=0.0, delta=math.radians(20.0),
              sobrecarga=0.0, nivel_agua=None)
    ce.update(campos_empuxo or {})
    ed.empuxo = Empuxo(**ce)
    kw = dict(drenagem_eficaz=True)
    kw.update(campos)
    m = mu.Muro(nome="M1", pontos=[(0.0, 0.0), (L, 0.0)], altura=3.0, altura_base=0.4, largura_base=2.0, ponta=0.3,
                espessura_topo=0.2, espessura_base=0.2, integrado=True, tensao_admissivel=200.0,
                atrito_base=R30, lado_aterro="Direito", **kw)
    ed.pavimentos[0].muros.append(m)
    proj = Projeto(edificios=[ed])
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert snap.erros == []
    return proj, ed, m, snap


def _verificar(proj, ed, m, snap):
    rc = combinar({c: ss.resolver_snapshot(snap, c) for c, _f in C.parcelas}, C)
    (r,) = est.reacoes_do_solo(snap, rc.deslocamentos, m)
    (v,) = est.verificar(proj, ed, snap, m, C, rc.deslocamentos)
    return r, v, {c["verificacao"]: c for c in v.checks}


def test_terrapleno_inclinado():
    beta = math.radians(10.0)
    ka = _ka_beta(R30, beta)
    assert ka == pytest.approx(0.349520, abs=2e-6)
    _p, _e, _m, s = _projeto(inclinacao_aterro=beta)
    assert _resultantes(s, em.EMPUXO)[0] == pytest.approx(ka * 18.0 * HF ** 2 / 2 * L, rel=1e-6)
    assert _resultantes(s, em.PESO_ATERRO)[1] == pytest.approx(18.0 * (HF + 0.75 * math.tan(beta)) * TALAO * L,
                                                              rel=1e-6)


def test_camadas_com_salto_na_interface():
    ka1, ka2 = 1.0 / 3.0, math.tan(math.radians(27.5)) ** 2
    camadas = [mu.CamadaAterro(1.0, 16.0, R30), mu.CamadaAterro(1.6, 19.0, math.radians(35.0))]
    _p, _e, m, s = _projeto(camadas=camadas)
    e = ka1 * 16.0 * 1.0 / 2 + ka2 * (16.0 * 1.6 + 19.0 * 1.6 ** 2 / 2)
    assert e == pytest.approx(16.1945, abs=1e-4)
    assert _resultantes(s, em.EMPUXO)[0] == pytest.approx(e * L, rel=1e-6)
    assert _resultantes(s, em.PESO_ATERRO)[1] == pytest.approx((16.0 + 19.0 * 1.6) * TALAO * L, rel=1e-6)
    # a malha corta na interface (y = 2,0 do fundo): a casca de cima tem 5,3333 kPa no pé, a de baixo 4,3358 no topo
    z_fundo = -3.0
    no = {n.id: n for n in s.nos}
    cascas = {c.id: c for c in s.cascas}
    acima, abaixo = set(), set()
    for g in s.cargas_de_superficie:
        if g.caso != em.EMPUXO:
            continue
        for n, p in zip(cascas[g.casca_id].nos, g.pressao):
            if abs(no[n].z - z_fundo - 2.0) < 1e-6:
                (acima if cascas[g.casca_id].origem[0].intervalo[0] >= 2.0 - 1e-6 else abaixo).add(round(p, 4))
    assert acima == {round(ka1 * 16.0, 4)} and abaixo == {round(ka2 * 16.0, 4)}


def test_sem_drenagem_satura_o_aterro():
    proj, ed, m, s = _projeto(drenagem_eficaz=False)
    assert _resultantes(s, em.EMPUXO)[0] == pytest.approx((10.0 / 3.0 + 10.0) * HF ** 2 / 2 * L, rel=1e-6)
    assert _resultantes(s, em.PESO_ATERRO)[1] == pytest.approx(20.0 * HF * TALAO * L, rel=1e-6)
    assert "S7-MURO-SATURADO" in {d.codigo for d in s.diagnosticos}
    _r, v, _c = _verificar(proj, ed, m, s)
    assert v.U == pytest.approx(30.0, rel=1e-12)


def test_passivo_no_deslizamento():
    proj, ed, m, s = _projeto(solo_frente=1.0, passivo=True)
    r, v, checks = _verificar(proj, ed, m, s)
    assert (r.N, v.H) == (pytest.approx(103.2, rel=1e-6), pytest.approx(27.0, rel=1e-6))
    assert checks["FS deslizamento"]["valor"] == pytest.approx(
        (r.N * math.tan(math.radians(20.0)) + 13.5) / v.H, rel=1e-9)
    assert checks["FS deslizamento"]["valor"] == pytest.approx(1.891175, rel=1e-5)
    m.passivo = False                                   # sem a opção, o mesmo do S.7f
    (v,) = est.verificar(proj, ed, s, m, C, combinar({c: ss.resolver_snapshot(s, c) for c, _f in C.parcelas},
                                                     C).deslocamentos)
    assert {c["verificacao"]: c for c in v.checks}["FS deslizamento"]["valor"] == pytest.approx(1.391175, rel=1e-5)


DENTE = dict(dente=True, dente_altura=0.4, dente_largura=0.3, dente_posicao=0.3)


def test_dente_no_deslizamento():
    """Antes de 24/12/2026 o passivo ia da superfície ao fundo do dente e o ativo parava na base: FS = 2,37."""
    proj, ed, m, s = _projeto(solo_frente=1.0, passivo=True, **DENTE)
    r, v, checks = _verificar(proj, ed, m, s)
    assert (r.N, v.H) == (pytest.approx(103.2, rel=1e-6), pytest.approx(27.0, rel=1e-6))
    assert checks["FS deslizamento"]["valor"] == pytest.approx(1.332229, rel=1e-5)
    m.passivo = False                                   # o dente sozinho não segura nada e leva o empuxo dele
    _r, _v, checks = _verificar(proj, ed, m, s)
    assert checks["FS deslizamento"]["valor"] == pytest.approx(37.5617 / 34.68, rel=1e-5)


@pytest.mark.parametrize("campos, travado, solo, sobrecarga", [
    ({}, False, 7.68, 4.0 / 3.0), ({}, True, 11.52, 2.0),
    (dict(drenagem_eficaz=False), False, 17.066667, 4.0 / 3.0)])
def test_empuxo_na_altura_do_dente(campos, travado, solo, sobrecarga):
    proj, ed, m, _s = _projeto(campos_empuxo=dict(sobrecarga=10.0), **DENTE, **campos)
    trecho = em.trecho_motor(proj, ed, m, mu.etapas_efetivas(ed, m)[-1])
    assert est.empuxo_no_dente(trecho, travado, True) == (pytest.approx(solo, rel=1e-6),
                                                          pytest.approx(sobrecarga, rel=1e-6))


def test_passivo_do_dente_igual_ao_do_muro_isolado():
    """O mesmo passivo do motor do cálculo isolado (P.6c8a)."""
    from estructo.fundacoes.muros import estabilidade as es
    proj, ed, m, _s = _projeto(solo_frente=1.0, passivo=True, **DENTE)
    trecho = es.trecho_do_muro(ed, m, mu.etapas_efetivas(ed, m)[-1], proj)
    isolado = es.me.verificar_tombamento_deslizamento(trecho)["passivo"]["Pp_usado"]
    assert est.passivo(trecho, m) == pytest.approx(8.64) == isolado


def test_faixa_da_base_com_terrapleno_inclinado():
    beta = math.radians(10.0)
    ka = _ka_beta(R30, beta)
    hp = 3.0 + 1.5 * math.tan(beta)
    de = ka * math.cos(beta) * 18.0 * (hp ** 2 - (hp - 0.4) ** 2) / 2.0
    assert de == pytest.approx(7.5948, abs=1e-4)
    proj, ed, m, s = _projeto(inclinacao_aterro=beta)
    (e_s, _m_s), _q = est.faixa_da_base(em.trecho_motor(proj, ed, m, mu.etapas_efetivas(ed, m)[-1]), 0.4, False, True)
    assert e_s == pytest.approx(de, rel=1e-6)
    # o H da verificação é o do plano inteiro (Das): o modelo carrega a face com Ka·γ·Hf²/2 = 21,265 kN/m e o resto
    # (a faixa e a diferença de h para cima) entra na verificação
    eh = ka * math.cos(beta) * 18.0 * hp ** 2 / 2.0
    assert eh == pytest.approx(33.0139, abs=1e-4)
    r, v, _c = _verificar(proj, ed, m, s)
    assert r.H == pytest.approx(ka * 18.0 * HF ** 2 / 2.0, rel=1e-5)
    assert v.H == pytest.approx(eh, rel=1e-6)


def test_coesao_desprezada_no_portico():
    ed_c = _projeto(campos_empuxo=dict(coesao=10.0))
    _p, _e, _m, s = ed_c
    assert _resultantes(s, em.EMPUXO)[0] == pytest.approx(18.0 / 3.0 * HF ** 2 / 2 * L, rel=1e-6)
    assert "S7-MURO-COESAO" in {d.codigo for d in s.diagnosticos}


def test_pavimento_repetido_mede_o_na_em_cada_ocorrencia():
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo", repeticoes=2)])
    ed.empuxo = Empuxo(metodo="Rankine", gama=18.0, gama_sat=20.0, phi=R30, coesao=0.0, delta=math.radians(20.0),
                       sobrecarga=0.0, nivel_agua=-1.6)
    m = mu.Muro(nome="M1", pontos=[(0.0, 0.0), (L, 0.0)], altura=3.0, altura_base=0.4, largura_base=2.0, ponta=0.3,
                espessura_topo=0.2, espessura_base=0.2, integrado=True, tensao_admissivel=200.0, atrito_base=R30,
                lado_aterro="Direito", drenagem_eficaz=True)
    ed.pavimentos[0].muros.append(m)
    proj = Projeto(edificios=[ed])
    assert [i.cota for i in ed.instancias()] == [0.0, 3.0]
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert s.erros == []
    cascas = {c.id: c for c in s.cascas}
    por = {}
    for g in s.cargas_de_superficie:
        if g.caso == em.EMPUXO:
            c = cascas[g.casca_id]
            a = _area_casca(s, c)
            por[c.origem[0].ocorrencia] = por.get(c.origem[0].ocorrencia, 0.0) + sum(g.pressao) / 4.0 * a
    seco = 18.0 / 3.0 * HF ** 2 / 2 * L
    molhado = (1.0 / 3.0 * (18.0 * 1.6 * 1.6 / 2 + 18.0 * 1.6 * 1.0 + 10.0 * 1.0 ** 2 / 2) + 10.0 * 1.0 ** 2 / 2) * L
    assert molhado == pytest.approx(95.787, abs=1e-3)
    assert sorted(por) == [1, 2]
    assert por[1] == pytest.approx(molhado, rel=1e-6) and por[2] == pytest.approx(seco, rel=1e-6)
