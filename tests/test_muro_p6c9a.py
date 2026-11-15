"""P.6c9a: esforços do muro integrado (modelo global em cascas, S.7e) no formato do motor do MuroCalc.

Oráculos [C] à mão, no muro do `test_muro_esforcos_s7e` (H = 3,0; h = 0,4; B = 2,0; a = 0,3; t = 0,2 prismático;
Rankine com γ = 18 kN/m³, φ' = 30°, Ka = 1/3; q = 10 kPa; base sobre molas de Winkler, kv = 500 kN/m³; malha de
0,125 m), aqui com L = 8 m:

1. Fuste: o topo é livre, então o fuste é um balanço isostático e o M na seção y vem só das cargas acima dela, seja a
   base engastada ou sobre molas. Na combinação de teste T = 1,4·Empuxo + 1,4·Sobrecarga, com z = H − y:
   M(y) = 1,4·6·z³/6 + 1,4·(10/3)·z²/2 (tração no aterro). No engaste (y = h = 0,4; z = 2,6):
   M = 1,4·17,576 + 1,4·(10/3)·3,38 = 24,6064 + 15,7733 = 40,3797 kN·m/m.
   A envoltória é a da faixa mais carregada do muro (efeito de placa perto do engaste, S.7e: com L = 8 m, cerca de 1 %
   acima da média que a estática dá), daí a tolerância de 2,5 %.
2. Base, só o peso próprio (T0 = 1,0·PP): base rígida sobre o solo (Das, *Principles of Foundation Engineering*, 7.ª
   ed., cap. 8), σ = 33/2·(1 ± 6e/B) com e = 1,0 − (20·1,0 + 13·0,4)/33 = 0,236364: σ_ponta = 28,2 e σ_talão = 4,8 kPa;
   o peso da base 25·0,4 = 10 kPa; σ − 10 = 18,2 − 11,7·ξ. Na seção x (da ponta), com o fuste de 13 kN/m na
   superfície média x = 0,4:
   - face da ponta (x = a = 0,3): M = 18,2·0,3²/2 − 11,7·0,3³/6 = 0,81900 − 0,05265 = 0,76635 kN·m/m;
     V = 18,2·0,3 − 11,7·0,3²/2 = 5,46 − 0,5265 = 4,9335 kN/m;
   - face do talão (x = a + t = 0,5): M = 18,2·0,5²/2 − 11,7·0,5³/6 − 13·(0,5 − 0,4) = 2,275 − 0,24375 − 1,3 =
     0,73125 kN·m/m; V = 18,2·0,5 − 11,7·0,25/2 − 13 = −5,3625 kN/m.
   A envoltória sai acima do valor à mão (interpolação linear do M quase parabólico entre os centros vizinhos da
   face, efeito de placa da faixa mais carregada, cortante de borda junto às pontas livres): o teste confere o piso
   (lado da segurança, 2 a 3 % de folga) e um teto, com a malha fina e com a padrão de 0,5 m (P.6c9a: a malha da base
   passou a ter corte na face da ponta; sem ele, com 0,5 m, a ponta saía 13 % abaixo no M e 32 % no V).
3. `interpolar`, `fileiras` e as duas faces do fuste com dados sintéticos (valores à mão).
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import cargas, combinacoes as cm, portico
from estructo.analitico.esforcos_muro import EsforcoMuro
from estructo.fundacoes.blocos import cargas as cb
from estructo.fundacoes.muros import dimensionamento as dm
from estructo.fundacoes.muros import estabilidade as es
from estructo.fundacoes.muros import integrado as ig
from estructo.fundacoes.muros.motor import dimensionamento as md
from estructo.fundacoes.muros.motor import esforcos as mes
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import muros as mu
from estructo.modelo.empuxo import Empuxo

H = 3.0
M_ENGASTE = 1.4 * 2.6 ** 3 + 1.4 * 10.0 / 3.0 * 2.6 ** 2 / 2.0


def _modelo(L=8.0, tamanho=0.125):
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo")])
    ed.empuxo = Empuxo(metodo="Rankine", gama=18.0, gama_sat=20.0, phi=math.radians(30.0), coesao=0.0,
                       delta=math.radians(20.0), sobrecarga=10.0, nivel_agua=None)
    m = mu.Muro(nome="M1", pontos=[(0.0, 0.0), (L, 0.0)], altura=H, altura_base=0.4, largura_base=2.0, ponta=0.3,
                espessura_topo=0.2, espessura_base=0.2, integrado=True, tensao_admissivel=200.0,
                atrito_base=math.radians(30.0))
    ed.pavimentos[0].muros.append(m)
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("muros_malha_tamanho", tamanho, "edifício", ed.id))
    proj.criterios.append(Criterio("muros_kv", 500.0, "edifício", ed.id))
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert snap.erros == []
    return proj, ed, m, snap, cm.resolver_casos(snap)


@pytest.fixture(scope="module")
def modelo():
    return _modelo()


def _segmento(proj, ed, m):
    s = es.trecho_do_muro(ed, m, mu.etapas_efetivas(ed, m)[0], proj)
    s["materials"].update(dm._materiais(ed, m, proj))
    return s


def _combs(*parcelas):
    return [cm.CombinacaoAnalise("T", cb.ELU, tuple(parcelas)),
            cm.CombinacaoAnalise("F", cb.FREQUENTE, tuple((c, 0.5 * f) for c, f in parcelas))]


def test_fuste_no_engaste_pela_estatica(modelo):
    proj, ed, m, snap, res = modelo
    por = ig.esforcos_combinados(snap, res, _combs(("Empuxo", 1.4), ("Sobrecarga no aterro", 1.4)), m)
    assert set(por) == {"ELU", "FREQUENTE"}
    e = ig.esforcos_do_trecho(_segmento(proj, ed, m), por, com_isolado=False)
    a0 = e["fuste"]["combinacoes"]["ELU"]["amostras"][0]
    assert a0["y"] == pytest.approx(0.4)
    assert M_ENGASTE == pytest.approx(40.3797, abs=1e-4)
    assert a0["M"] == pytest.approx(M_ENGASTE, rel=0.025)
    assert a0["M"] >= M_ENGASTE * 0.995                      # a faixa mais carregada, não a média
    # V: a envoltória pega a cortante concentrada junto às pontas livres do muro (efeito de borda da placa, até uns
    # 15 % acima da faixa interna): o valor à mão é o piso e 1,2 vez ele o teto
    v_mao = 1.4 * 6.0 * 2.6 ** 2 / 2.0 + 1.4 * 10.0 / 3.0 * 2.6
    assert v_mao == pytest.approx(40.52533, abs=1e-5)
    assert v_mao * 0.995 <= a0["V"] <= 1.2 * v_mao
    for a, g in zip(e["fuste"]["combinacoes"]["ELU"]["amostras"], e["fuste"]["geometria"]):
        z = H - a["y"]
        assert a["y"] == g["y"]
        assert a["M"] == pytest.approx(1.4 * z ** 3 + 1.4 * 10.0 / 3.0 * z * z / 2.0, rel=0.03, abs=0.15)
    fr = e["fuste"]["combinacoes"]["FREQUENTE"]["amostras"][0]
    assert fr["M"] == pytest.approx(0.5 * a0["M"], rel=1e-6)   # a frequente é metade da T (linear)
    assert e["origem"] == "modelo global" and ig.HIPOTESE in e["hipoteses"]
    # o corte de barras lê o modelo global (sem o diagrama de cargas do console)
    assert e["fuste"]["cargas"] is None
    (v1, m1), (_v2, m2) = mes.esforcos_fuste_combinacao(e["fuste"], 0.4, "ELU")
    assert m1 == pytest.approx(a0["M"]) and m2 <= m1


@pytest.mark.parametrize("tamanho", [0.125, 0.5])
def test_ponta_e_talao_pela_base_rigida(modelo, tamanho):
    """O piso é o valor à mão (o lado da segurança, com 2 a 3 % de folga para a malha); o teto cobre a interpolação
    linear do M quase parabólico entre os centros das fileiras vizinhas da face (à mão, com a malha de 0,5 m: centros
    a 0,15 e 0,35 da ponta, M(0,15) = 0,198 e M(0,35) = 1,031 → 0,823 em x = 0,3, 7 % acima de 0,766, mais o efeito de
    placa da faixa mais carregada) e a cortante de borda junto às pontas livres do muro."""
    if tamanho == 0.125:
        proj, ed, m, snap, res = modelo
    else:
        proj, ed, m, snap, res = _modelo(tamanho=tamanho)
    por = ig.esforcos_combinados(snap, res, _combs(("PP", 1.0)), m)
    e = ig.esforcos_do_trecho(_segmento(proj, ed, m), por, com_isolado=False)
    ponta = e["base"]["combinacoes"]["ELU"]["ponta"]
    talao = e["base"]["combinacoes"]["ELU"]["talao"]
    assert 0.98 * 0.76635 <= ponta["M_max"] <= 1.25 * 0.76635
    assert 0.97 * 4.9335 <= ponta["V"] <= 1.2 * 4.9335
    assert 0.98 * 0.73125 <= talao["M_max"] <= 1.25 * 0.73125
    assert -1.2 * 5.3625 <= talao["V"] <= -0.97 * 5.3625
    assert e["base"]["direta"] and e["base"]["d_ponta"] > 0.3


def test_motor_dimensiona_com_os_esforcos_do_modelo(modelo):
    proj, ed, m, snap, res = modelo
    s = _segmento(proj, ed, m)
    por = ig.esforcos_combinados(snap, res, _combs(("Empuxo", 1.4), ("Sobrecarga no aterro", 1.4), ("PP", 1.4)), m)
    e = ig.esforcos_do_trecho(s, por)
    r = md.dimensionar_trecho(s, esforcos=e)
    flex = next(c for c in r["checks"] if c["verificacao"] == "Flexão — face do aterro")
    # As,nec no engaste (a seção crítica) pela flexão simples com o M à mão, dentro da tolerância do M
    g0 = e["fuste"]["geometria"][0]
    m_ = s["materials"]
    fl = md.flexao_simples(md.gamma_n_balanco(g0["t"]) * M_ENGASTE, 1.0, g0["d"], m_["fck"], m_["fyk"],
                           m_["gamma_c"], m_["gamma_s"])
    as_mao = max(fl["As"], md.rho_min(m_["fck"], m_["fyk"], m_["gamma_c"], m_["gamma_s"]) * g0["t"])
    assert flex["As_nec"] == pytest.approx(as_mao, rel=0.03)
    assert any(c["elemento"] in ("ponta", "talão") for c in r["checks"])
    assert not any(c["verificacao"] == "Flexão — face livre" for c in r["checks"])   # topo livre: só o aterro


def test_sem_elu_ou_sem_base_recusa(modelo):
    proj, ed, m, snap, res = modelo
    s = _segmento(proj, ed, m)
    por = ig.esforcos_combinados(snap, res, [cm.CombinacaoAnalise("F", cb.FREQUENTE, (("PP", 1.0),))], m)
    with pytest.raises(ig.ErroIntegrado, match="ELU"):
        ig.esforcos_do_trecho(s, por)
    por = ig.esforcos_combinados(snap, res, _combs(("PP", 1.0)), m)
    sem_base = {k: [[x for x in lista if x.parte == "fuste"] for lista in v] for k, v in por.items()}
    with pytest.raises(ig.ErroIntegrado, match="base"):
        ig.esforcos_do_trecho(s, sem_base)


# --- sintéticos ------------------------------------------------------------------------------------------------------
def _e(parte, iv, m, v=0.0, s=(0.0, 1.0), oc=1):
    return EsforcoMuro("c", oc, parte, 0, s, iv, 0.0, m, v)


def test_interpolar():
    assert ig.interpolar([1.0, 2.0, 4.0], [10.0, 20.0, 0.0], 1.5) == pytest.approx(15.0)
    assert ig.interpolar([1.0, 2.0, 4.0], [10.0, 20.0, 0.0], 3.0) == pytest.approx(10.0)
    assert ig.interpolar([1.0, 2.0, 4.0], [10.0, 20.0, 0.0], 0.5) == 10.0      # fora: o valor da ponta
    assert ig.interpolar([1.0, 2.0, 4.0], [10.0, 20.0, 0.0], 5.0) == 0.0
    assert ig.interpolar([1.0], [7.0], 9.0) == 7.0


def test_fileiras_envoltoria_das_faixas_e_combinacoes():
    a = [_e("fuste", (0.0, 1.0), 5.0, 2.0, (0, 1)), _e("fuste", (0.0, 1.0), 7.0, -3.0, (1, 2)),
         _e("fuste", (1.0, 2.0), 1.0, 1.0), _e("base", (0.0, 0.5), 9.0), _e("fuste", (0.0, 1.0), 99.0, oc=2)]
    b = [_e("fuste", (0.0, 1.0), -4.0, 2.5)]
    fs = ig.fileiras([a, b], "fuste", ocorrencia=1)
    assert fs == [ig.Fileira(0.5, 7.0, -4.0, -3.0), ig.Fileira(1.5, 1.0, 1.0, 1.0)]


def test_as_duas_faces_do_fuste(modelo):
    """Topo preso (a laje): M negativo no vão; o motor recebe uma amostra a mais com o M mínimo onde ele é negativo,
    com a FREQUENTE do mesmo lado. Fileiras sintéticas com duas faixas: uma com M = 20 − 5y (o máximo em todas as
    cotas, linear: a interpolação é exata), a outra igual a ela até y = 2 e −2 acima (o mínimo)."""
    proj, ed, m, _snap, _res = modelo
    s = _segmento(proj, ed, m)
    centros = [0.25 + 0.25 * i for i in range(12)]           # 0,25 a 3,0
    listas = []
    for k in (1.0, 0.5):
        lista = []
        for c in centros:
            iv = (c - 0.125, c + 0.125)
            lista.append(_e("fuste", iv, k * (20.0 - 5.0 * c), 1.0))
            lista.append(_e("fuste", iv, k * (-2.0 if c > 2.0 else 20.0 - 5.0 * c), 1.0, (1, 2)))
        lista.append(_e("base", (0.0, 0.3), 1.0))
        lista.append(_e("base", (0.5, 0.6), 1.0))
        listas.append([lista])
    e = ig.esforcos_do_trecho(s, {"ELU": listas[0], "FREQUENTE": listas[1]})
    am = e["fuste"]["combinacoes"]["ELU"]["amostras"]
    fr = e["fuste"]["combinacoes"]["FREQUENTE"]["amostras"]
    geo = e["fuste"]["geometria"]
    assert len(am) == len(fr) == len(geo)
    ys = [g["y"] for g in es_geo(s)]
    pos = [a for a in am[:len(ys)]]
    neg = am[len(ys):]
    assert [a["y"] for a in pos] == ys                       # a face do aterro em todas as cotas, na ordem
    for a in pos:
        assert a["M"] == pytest.approx(20.0 - 5.0 * a["y"])
    # a face livre: só onde o M mínimo é negativo (acima de y = 2,0); a partir do centro 2,25, exatamente −2
    assert all(a["y"] > 2.0 and a["M"] < 0.0 for a in neg)
    assert {round(y, 9) for y in ys if y >= 2.25} <= {round(a["y"], 9) for a in neg}
    assert all(a["M"] == pytest.approx(-2.0) for a in neg if a["y"] >= 2.25)
    for a, f in zip(am, fr):
        assert f["M"] == pytest.approx(0.5 * a["M"])
    assert any(a["M"] == pytest.approx(-2.0) for a in am)
    r = md.dimensionar_trecho(s, esforcos=e)
    assert any(c["verificacao"] == "Flexão — face livre" for c in r["checks"])


def es_geo(s):
    return mes.fuste(s)["geometria"]
