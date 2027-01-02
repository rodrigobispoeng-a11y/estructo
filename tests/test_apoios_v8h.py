"""V.8h: a As de cima nos apoios da viga com degrau no topo (D-4556) e da viga protendida (D-4557).

Contas à mão (NBR 6118:2023), fora do motor:

1. ℓb de ø12,5, CA-50 (9.3.2.1 e 9.4.2.4): C25, fctd = 0,7·0,3·25^(2/3)/1,4 = 1,282 MPa; boa aderência, fbd = 2,25·1,282 = 2,885 e ℓb = 12,5/4·434,8/2,885 = 471 mm;
   má, ℓb/0,7 = 673 mm. C30: 417 e 596 mm.
2. Aderência (9.3.1): boa até 30 cm da face de baixo com h < 60 cm, ou a mais de 30 cm da face de cima com h ≥ 60 cm. Com degrau de 20 cm, c = 3 cm e estribo ø5, o eixo
   da barra baixa fica a 20 + 3 + 0,5 + 0,6 = 24,1 cm do topo alto: no trecho de 40 cm, a 15,9 cm da face de baixo (boa); no de 60 cm, a 24,1 da de cima (má).
3. Mínima da protendida (Tabela 19.1 estendida às vigas): máx(ρmín − 0,5·ρp; 0,5·ρmín)·A, C35, ρmín = 0,164 %, cordoalha de 12,7 mm com 0,987 cm². 35 × 90 e 4
   cordoalhas: 0,00164·3150 − 0,5·3,948 = 3,19 cm². 25 × 60 e 4 cordoalhas: 0,5·0,00164·1500 = 1,23 cm²."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.aplicacoes import conferencia_viga as cv
from estructo.aplicacoes import vigas_do_modelo as vm
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.protensao import processamento as pp
from estructo.protensao import vpro
from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas import flexao as fx
from estructo.vigas import processamento as pr

from test_grelha_pavimento import _pilar
from test_negativo_do_vao_no_apoio_d4453 import _barra, _dois_vaos, _res

BOA, MA = 0.471, 0.673                    # m, conta 1
MS = (0.0, 8.0, -15.0, -19.0, -15.0, 8.0, 0.0)
XS = (0.0, 2.5, 4.5, 5.0, 5.5, 7.5, 10.0)


def _edificio():
    ed = Edificio("x", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    return Projeto(edificios=[ed]), ed, *ed.pavimentos


# ------------------------------------------------ D-4556: o degrau do topo
def _degrau_antes_da_secao():
    """14/40 com o topo 20 cm mais baixo até a face esquerda do P2 (4,8 m); 14/60 a partir da face direita (5,2 m). No pilar, 14/40 com o topo alto."""
    return _dois_vaos(0.14, 0.40, ((0.0, 0.14, 0.40), (5.2, 0.14, 0.60)), ((0.0, 0.20), (4.8, 0.0)))


def test_barra_baixa_entra_um_lb_somado_por_trecho():
    """Boa aderência nos 40 cm do pilar: 0,40/0,471 = 0,849 de ℓb; o resto em má: 0,151·0,673 = 0,102 m. São 50,2 cm, 51 inteiros; antes, 48, só com a boa."""
    ent = _degrau_antes_da_secao()
    res = _res(ent, XS, MS)
    cortadas = am.degraus_do_topo([_barra(2, 12.5, 3.0, 7.0)], ent, res.parametros, res.parametros.phi_estribo, 0.03, 9.97, [], [], [])
    baixa, alta = sorted(cortadas, key=lambda b: b.s0)
    assert 0.40 + (1 - 0.40 / BOA) * MA == pytest.approx(0.502, abs=2e-3)
    assert (baixa.s0, baixa.s1) == pytest.approx((3.0, 4.8 + 0.51))
    assert alta.gancho_e > 0.0
    assert am._fracao_principal(baixa, 4.8, am._lb_porta(res)) == pytest.approx(1.0)


def test_degrau_para_o_outro_lado_e_o_espelho():
    """A mesma viga vista do outro lado: 14/60 até 4,8 m e topo 20 cm mais baixo depois de 5,2 m."""
    ent = _dois_vaos(0.14, 0.40, ((0.0, 0.14, 0.60), (4.8, 0.14, 0.40)), ((0.0, 0.0), (5.2, 0.20)))
    res = _res(ent, XS, MS)
    cortadas = am.degraus_do_topo([_barra(2, 12.5, 3.0, 7.0)], ent, res.parametros, res.parametros.phi_estribo, 0.03, 9.97, [], [], [])
    (baixa,) = [b for b in cortadas if b.s1 == 7.0]
    assert baixa.s0 == pytest.approx(5.2 - 0.51)


def test_cada_trecho_da_barra_ancora_com_a_aderencia_dele():
    """14/50, topo 16 cm mais baixo até a face direita do P2. A barra baixa está junto do topo no pilar (má) e a 29,9 cm da face de baixo depois (boa). Com a ponta 20 cm
    além, em 4,9 m: 0,30/0,673 + 0,20/0,471 = 0,870; antes, tudo como má: 0,743."""
    res = _res(_dois_vaos(0.14, 0.50, desniveis=((0.0, 0.16), (5.2, 0.0))), XS, MS)
    b = _barra(2, 12.5, 2.0, 5.4, desc=f"negativo de P2 (longo) {am.DEGRAU_DO_TOPO}")
    assert am._fracao_principal(b, 4.9, am._lb_porta(res)) == pytest.approx(0.30 / MA + 0.20 / BOA, abs=2e-3)
    # o mínimo de 0,3·ℓb continua: 10 cm em boa aderência são 0,21 de ℓb
    assert am._fracao_principal(replace(b, s1=5.3), 5.2, am._lb_porta(res)) == 0.0


def _viga(pontos, pilares, b, h, alturas, topo, q):
    """(dimensionamento, armação, documento) pelo caminho do programa."""
    proj, ed, fund, ter = _edificio()
    for i, x in enumerate(pilares, 1):
        _pilar(ed, f"P{i}", x, 0.0, fund, fund, b=0.2)
    v = el.Viga("V1", b=b, h=h, pontos=[(x, 0.0) for x in pontos],
                secoes_trecho=[{"trecho": i, "b": b, "h": a, "dfs": d} for i, (a, d) in enumerate(zip(alturas, topo, strict=True))])
    v.cargas.append(el.CargaAplicada(valor=q, descricao="p"))
    ter.vigas.append(v)
    saida, original = [], am.armar_viga

    def guarda(res, *a, **k):
        saida.append((res, original(res, *a, **k)))
        return saida[-1][1]
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(am, "armar_viga", guarda)
        docs = vm.documentos(proj, ed, pavimentos=[ter.id], servico=False)[0]
    return *saida[-1], docs[-1]


def test_balanco_rebaixado_tem_a_as_do_apoio():
    """Balanço 12/40, 20 cm mais baixo que o vão 12/60, C30: faltava aço de verdade (4,33 de 5,80 cm² no P1). Do degrau (1,40 m), 20 cm no pilar em boa aderência
    (0,20/0,417 = 0,480) e 0,520·0,596 = 0,31 m no vão em má: até 1,91 m."""
    res, arm, doc = _viga((-1.5, 0.0, 2.0), (0.0, 2.0), 0.12, 0.4, (0.4, 0.6), (0.2, 0.0), 40.0)
    (p1,) = [a for a in res.entrada.apoios if a.nome == "P1"]
    baixas = [b for b in arm.barras if b.face == am.SUPERIOR and b.s0 < p1.s0 < b.s1]
    assert {round(b.s1, 2) for b in baixas} == {1.91}
    (pede,) = [s.resultado.as_adotada for s in res.flexao_faces if s.rotulo == "Apoio P1 (esq.)"]
    assert sum(b.qtd * math.pi * b.phi ** 2 / 400 for b in baixas) >= pede
    assert am.falta_no_apoio(arm.barras, res) == ()
    assert not [x for x in cv.conferir(doc, doc.aplicacao["exigido"]) if x.atende is False]


def test_degrau_que_so_dava_aviso_falso():
    """12/40 corrida, topo 30 e 20 cm mais baixo: a barra já entrava inteira em boa aderência; o editor acusava 3,21 de 3,62 cm² no P2. Encurtada 25 cm, acusa de novo."""
    res, arm, doc = _viga((0.0, 5.0, 11.0), (0.0, 5.0, 11.0), 0.12, 0.4, (0.4, 0.4), (0.3, 0.2), 8.0)
    exigido = doc.aplicacao["exigido"]
    assert am.falta_no_apoio(arm.barras, res) == ()
    assert not [x for x in cv.conferir(doc, exigido) if x.atende is False]
    (p2,) = [a for a in res.entrada.apoios if a.nome == "P2"]
    curtas = [replace(b, s1=b.s1 - 0.25) if b.face == am.SUPERIOR and b.s0 < p2.s0 < b.s1 else b for b in arm.barras]
    assert [x for x in am.falta_no_apoio(curtas, res) if x.startswith("P2, lado esquerdo")]
    ferros = cv.vf.do_calculo(replace(arm, barras=curtas), float(doc.aplicacao["elevacao_topo"]), res.entrada, 3.0)
    assert [x for x in cv.conferir(ferros, exigido) if x.atende is False and x.descricao.startswith("Apoio P2")]


# ------------------------------------------------ D-4557: a viga protendida
def _protendida(pontos, pilares, b, h, g, q, em_viga=False, trechos=()):
    """`pilares`: (nome, x, largura). `em_viga`: o começo da viga apoia na VA, 30/70, entre dois pilares a 2,5 m."""
    proj, ed, fund, ter = _edificio()
    if em_viga:
        for nome, y in (("PA", -2.5), ("PB", 2.5)):
            _pilar(ed, nome, 0.0, y, fund, fund, b=0.3, h=0.3)
        ter.vigas.append(el.Viga("VA", b=0.3, h=0.7, pontos=[(0.0, -2.5), (0.0, 2.5)]))
    for nome, x, largura in pilares:
        _pilar(ed, nome, x, 0.0, fund, fund, b=largura, h=0.3)
    v = el.Viga("V1", b=b, h=h, pontos=[(x, 0.0) for x in pontos], protensao="Viga protendida", sem_peso_proprio=True,
                secoes_trecho=[{"trecho": i, "b": bt, "h": ht} for i, (bt, ht) in enumerate(trechos)])
    v.cargas += [el.CargaAplicada(valor=g, descricao="laje"), el.CargaAplicada(natureza="Variável", valor=q, descricao="uso")]
    ter.vigas.append(v)
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    vp = proc.vigas[v.id]
    assert vp.erro is None and vp.protensao.dimensionamento.ok_elu
    return vp


def _em_cima(barras, x: float) -> float:
    """cm² das principais de cima em x, pela distância à ponta reta sobre ℓb (C35, má aderência: 2,25·0,7·0,7·0,3·35^(2/3)/1,4 MPa)."""
    soma = 0.0
    for b in barras:
        if b.face != am.SUPERIOR or b.papel != am.PRINCIPAL or not b.s0 <= x <= b.s1:
            continue
        lb = b.phi / 4000 * (500 / 1.15) / (2.25 * 0.7 * 0.7 * 0.3 * 35 ** (2 / 3) / 1.4)
        reto = min([d / lb for d, gancho in ((x - b.s0, b.gancho_e), (b.s1 - x, b.gancho_d)) if not gancho] + [1.0])
        soma += b.qtd * math.pi * b.phi ** 2 / 400 * (reto if reto >= 0.3 else 0.0)
    return soma


@pytest.fixture(scope="module")
def continua():
    return _protendida((0.0, 7.0, 12.0, 13.5), (("P1", 0.0, 0.3), ("P2", 7.0, 0.6), ("P3", 12.0, 0.3)), 0.25, 0.6, 30.0, 15.0)


@pytest.fixture(scope="module")
def na_viga():
    return _protendida((0.0, 5.0, 16.0, 18.5), (("P2", 5.0, 0.6), ("P3", 16.0, 0.6)), 0.35, 0.9, 20.0, 15.0, em_viga=True)


def test_lado_de_apoio_leva_a_minima_da_protendida(continua):
    """P3, com Md = −62 kN·m que a ativa resiste: manda a mínima, 1,23 cm². Ficavam 2 ø8 (1,01 cm²) sem aviso."""
    res, n = continua.dimensionamento, continua.protensao.dimensionamento.n
    minima = max(0.00164 * 1500 - 0.5 * n * 0.987, 0.5 * 0.00164 * 1500)
    faces = {s.rotulo: s.resultado for s in res.flexao_faces}
    assert set(faces) >= {"Apoio P2 (esq.)", "Apoio P2 (dir.)", "Apoio P3 (esq.)", "Apoio P3 (dir.)"}
    assert all(f.as_min == pytest.approx(minima, rel=1e-3) for f in faces.values())
    assert all(s.resultado.as_min == pytest.approx(minima, rel=1e-3) for s in res.flexao_lados)
    (p3,) = [a for a in res.entrada.apoios if a.nome == "P3"]
    assert min(_em_cima(continua.armacao.barras, x) for x in (p3.s0, p3.s1)) >= minima
    assert continua.falta_no_apoio == ()


def test_lado_alto_leva_a_minima_da_secao_dele():
    """25/60 até o P2 e 35/100 depois, 5 cordoalhas. Lado baixo: 0,5·0,00164·1500 = 1,23 cm². Lado alto: 0,00164·3500 − 0,5·4,935 = 3,27 cm². Os dois lados levavam 1,23, a
    mínima da seção de referência do VigaCalc, e o P2 ficava com 1,57 cm² sem aviso."""
    vp = _protendida((0.0, 9.0, 14.0), (("P1", 0.0, 0.3), ("P2", 9.0, 0.3), ("P3", 14.0, 0.3)), 0.25, 0.6, 20.0, 5.0, trechos=((0.25, 0.6), (0.35, 1.0)))
    assert vp.protensao.dimensionamento.n == 5
    minimas = {s.rotulo: s.resultado.as_min for s in vp.dimensionamento.flexao_faces}
    assert minimas["Apoio P2 (esq.)"] == pytest.approx(1.23, abs=0.01)
    assert minimas["Apoio P2 (dir.)"] == pytest.approx(3.27, abs=0.01)
    (p2,) = [a for a in vp.entrada.apoios if a.nome == "P2"]
    assert _em_cima(vp.armacao.barras, p2.s1) >= 3.27
    assert vp.falta_no_apoio == ()
    vao = {s.rotulo: s.resultado.as_min for s in vp.dimensionamento.flexao}
    assert vao["Vão 1"] == pytest.approx(1.23, abs=0.01)


def test_minima_por_secao_na_calculadora_de_dois_cabos():
    """30/50, C25 (ρmín = 0,15 %), cabos de 1 cordoalha de 12,7 mm (0,99 cm²) e 1 de 15,2 mm (1,40 cm²): Ap = 2,39 cm². 30/50: máx(2,25 − 1,195; 1,125) = 1,125 cm².
    40/80, de uma viga do modelo de altura variável: 4,80 − 1,195 = 3,605 cm²."""
    v = vpro.viga_avulsa("V1", 1000.0, 30.0, 30.0, 30.0, 50.0, 25.0, 100.0, 20.0)
    pontos = [vpro.Ponto(5.0, 15.0), vpro.Ponto(1025.0, 15.0)]
    v.cabos = [vpro.Cabo("C1", 1, "CP190 RB 12,7", elevacao=pontos), vpro.Cabo("C2", 1, "CP190 RB 15,2", elevacao=pontos)]
    res = vpro.calcular(v)
    prot = vpro.prot_da_passiva(res)
    assert pp.minima_da_secao(prot, fx.secao(30.0, 50.0)) == pytest.approx(1.125, abs=2e-3)
    assert pp.minima_da_secao(prot, fx.secao(40.0, 80.0)) == pytest.approx(3.605, abs=2e-3)
    dim, _arm = vpro.detalhar_passiva(res)
    assert next(s for s in dim.flexao if s.rotulo == "Vão 1").resultado.as_min == pytest.approx(1.125, abs=2e-3)


def test_apoio_extremo_em_viga_nao_perde_a_minima(na_viga):
    """VA, apoio extremo em viga: o momento equivalente da passiva é quase nulo (a ativa basta) e o apoio saía como «sem negativo», com 1,01 cm² e sem aviso. Md da
    protensão passa de 2,8 kN·m (D-2352), e a mínima é 3,19 cm²."""
    res, r = na_viga.dimensionamento, na_viga.protensao.dimensionamento
    minima = 0.00164 * 3150 - 0.5 * r.n * 0.987
    assert r.n == 4 and minima == pytest.approx(3.19, abs=0.01)
    (va,) = [a for a in res.entrada.apoios if a.nome == "VA"]
    assert "Apoio VA (dir.)" in {s.rotulo for s in res.flexao_faces}
    assert _em_cima(na_viga.armacao.barras, va.s1) >= minima
    assert na_viga.falta_no_apoio == ()


def test_apoio_extremo_em_viga_com_negativo_desprezivel_segue_sem_secao(na_viga):
    sf = next(s for s in na_viga.dimensionamento.flexao if s.rotulo == "Apoio VA")
    prot, ent = na_viga.protensao, na_viga.entrada
    assert not pp._sem_momento(sf, ent, prot, 2.8)
    assert pp._sem_momento(sf, ent, prot, 1e4)
    outro = next(s for s in na_viga.dimensionamento.flexao if s.rotulo == "Apoio P3")
    assert not pp._sem_momento(outro, ent, prot, 1e4)                    # em pilar não há negativo desprezado (D-2352)


def test_barra_tirada_do_apoio_aparece_na_conferencia(continua):
    (p3,) = [a for a in continua.entrada.apoios if a.nome == "P3"]
    sem = [b for b in continua.armacao.barras if not (b.face == am.SUPERIOR and b.papel == am.PRINCIPAL and b.s0 < p3.s0 < b.s1)]
    falta = am.falta_no_apoio(sem, continua.dimensionamento)
    assert [x for x in falta if x.startswith("P3, lado esquerdo (25/60): 0,00 cm²")]


def test_apoio_volta_a_levar_a_do_lado_que_pede_mais(continua):
    """Trocada a mínima, o apoio segue o lado de maior As de cálculo, com o rótulo que a memória mostra."""
    res = continua.dimensionamento
    meio = next(s for s in res.flexao if s.rotulo == "Apoio P2")
    faces = [replace(s, resultado=replace(s.resultado, as_calc=9.0)) if s.rotulo == "Apoio P2 (esq.)" else s for s in res.flexao_faces]
    (novo,) = [s for s in dm.apoio_pelas_faces(res.entrada, list(res.flexao), faces) if s.rotulo == "Apoio P2"]
    assert novo.resultado.as_adotada == 9.0 > meio.resultado.as_adotada
    assert novo.lado_que_manda.startswith("lado esquerdo")
