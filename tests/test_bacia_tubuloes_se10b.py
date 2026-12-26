"""SE.10b: os tubulões na bacia de recalques do edifício e na distorção angular entre fundações (D-2864).

Fuste 1,00 m, base 2,00 m, 6,00 m de comprimento, em areia uniforme: 153,153 kN (SE.6b2). Cargas nos topos dos pilares, isostáticos: a reação é a
carga. O recalque da base, o encurtamento do fuste e o efeito das vizinhas são refeitos aqui (mola, barra e Boussinesq)."""
import math

import numpy as np
import pytest

from estructo.fundacoes.blocos.contrato import Estaca
from estructo.fundacoes.interacao import bacia as ba
from estructo.fundacoes.interacao import bases, fundacoes_rasas
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.modelo import Criterio, Sapata
from estructo.modelo import elementos as el
from tests.test_bacia_edificio_se10 import APERTADOS, _coluna, _janela, recalque
from tests.test_modelo_conjunto_se7 import resolver
from tests.test_portico_blocos_vizinhos_se3d import furo
from tests.test_portico_molas_dos_blocos_p12e6 import _pilar
from tests.test_radier_vizinhas_se10c import edificio as edificio_radier
from tests.test_tubulao_interacao_se6b2 import PESO
from tests.test_tubulao_interacao_se6b2 import edificio as um_tubulao

MEDIDAS = {"fuste": 1.0, "base": 2.0, "comprimento": 6.0, "altura_base": 1.10}


def conjunto(cargas, *outros, dist=5.0, criterios=(), n=10, **medidas):
    """T1 sob P1, na origem, e a cada `dist` m o de `outros`: "T", medidas do tubulão, "S" (sapata de 5 × 5) ou "B" (bloco de uma estaca ø40)."""
    ed, _t, projeto = um_tubulao(modelo=0, furos=[furo("SP-01", 3.0, n)], **medidas)
    fund = ed.pavimentos[0]
    for i, tipo in enumerate(outros, start=1):
        x = i * dist
        p = _pilar(ed, f"P{i + 1}", x, fund)
        p.lances[0].b = p.lances[0].h = 0.40
        if tipo == "S":
            lado = [(-2.5, -2.5), (2.5, -2.5), (2.5, 2.5), (-2.5, 2.5)]
            fund.sapatas.append(Sapata(f"S{i + 1}", origem=(x, 0.0), altura=0.60, altura_borda=0.60, pilares=[p.id], contorno=lado))
        elif tipo == "B":
            fund.blocos.append(el.BlocoEstacas(f"B{i + 1}", origem=(x, 0.0), altura=0.60, contorno=[(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)],
                                               estacas=[Estaca("E", 0.0, 0.0, 0.40, comprimento=8.5)], pilares=[p.id]))
        else:
            fund.tubuloes.append(el.Tubulao(f"T{i + 1}", origem=(x, 0.0), pilares=[p.id], escavacao="Mecânica", **(MEDIDAS | (tipo if tipo != "T" else {}))))
    projeto.criterios += [Criterio(k, float(v), "edifício", ed.id) for k, v in criterios]
    return ed, projeto, mc.calcular(projeto, ed, resolver({"PP": [(0.0, q) for q in cargas], "Variável": [(0.0, 0.0)] * len(cargas)}))


def encurtamento(m, ident, n):
    """N·L/(E·A) com a carga do pilar e q·L²/(2·E·A) com o peso do fuste, 25 kN/m³; o do alargamento vai direto ao fundo."""
    ea = m.fuste(ident, 0).ea
    return (n * 6.0 + 25.0 * math.pi / 4.0 * 6.0 ** 2 / 2.0) / ea


def causado(a, n, alvo, cota):
    """Média, na base quadrada `alvo` (x, y, lado), do recalque abaixo da `cota` com `n` kN na base do apoio `a`: a deformação vertical de Boussinesq de
    100 cargas concentradas integrada até o indeslocável, na escala em que a base sozinha recalca q ÷ CRV (D-2843)."""
    [meio] = a.solo.meios
    b, k, partes = a.base, 10, 400
    t = (np.arange(k) + 0.5) / k - 0.5
    fx, fy = (g.ravel() for g in np.meshgrid(b.x + t * b.bx, b.y + t * b.by))
    s = (np.arange(8) + 0.5) / 8 - 0.5
    px, py = (g.ravel() for g in np.meshgrid(alvo[0] + s * alvo[2], alvo[1] + s * alvo[2]))
    r2 = (px[:, None] - fx) ** 2 + (py[:, None] - fy) ** 2
    z0, z1 = b.cota - cota, meio.limite - meio.prof
    dz, w = (z1 - z0) / partes, 0.0
    for z in z0 + (np.arange(partes) + 0.5) * dz:
        c = next(c for c in meio.camadas if meio.prof + z <= c.base + 1e-9)
        raio = np.sqrt(r2 + z * z)
        sz = 3.0 * z ** 3 / (2.0 * math.pi * raio ** 5)
        soma = (1.0 + c.nu) * z / (math.pi * raio ** 3)
        w += float(((1.0 + c.nu) * sz - c.nu * soma).mean()) / (1000.0 * c.es) * dz
    return w * n / b.area / (meio.medio * a.solo.kv) * b.area


def test_sozinho_mola_da_base_mais_encurtamento_do_fuste():
    ed, _p, m = conjunto([1200.0])
    [a], [t] = m.rasas.apoios, ed.pavimentos[0].tubuloes
    b = ba.calcular(m)
    esperado = (1200.0 + PESO) / (math.pi * a.solo.kv) + encurtamento(m, t.id, 1200.0)
    assert recalque(b) == pytest.approx({"P1": esperado}, rel=1e-6)
    [p] = b.pilares
    assert (p.ponto.tipo, p.ponto.elemento, p.ponto.z, p.limite) == (fundacoes_rasas.TUBULAO, "T1", pytest.approx(-6.0), pytest.approx(0.025))
    assert m.tubuloes[0].recalque == pytest.approx((1200.0 + PESO) / (math.pi * a.solo.kv), rel=1e-6)
    assert np.ptp(np.array(ba.contornos(m)[0]), axis=0) == pytest.approx((2.0, 2.0), rel=0.01) and b.maximo > 0.0


def test_dois_tubuloes_distorcao_com_o_efeito_um_do_outro():
    """w1 − w2 ÷ L, cada base somando o que a outra causa na cota dela; o mapa soma as duas."""
    n1, n2 = 1800.0 + PESO, 600.0 + PESO
    ed, _p, m = conjunto([1800.0, 600.0], "T")
    a1, a2 = m.rasas.apoios
    t1, t2 = ed.pavimentos[0].tubuloes
    lado = math.sqrt(math.pi)
    w1 = n1 / (math.pi * a1.solo.kv) + causado(a2, n2, (0.0, 0.0, lado), -6.0) + encurtamento(m, t1.id, 1800.0)
    w2 = n2 / (math.pi * a2.solo.kv) + causado(a1, n1, (5.0, 0.0, lado), -6.0) + encurtamento(m, t2.id, 600.0)
    b = ba.calcular(m)
    assert recalque(b) == pytest.approx({"P1": w1, "P2": w2}, rel=2e-3)
    [d] = b.distorcoes
    assert d.distorcao.beta == pytest.approx((w1 - w2) / 5.0, rel=5e-3) and not d.distorcao.mesmo_elemento
    ponto = [(b.xs[9], b.ys[4])]
    assert b.w[4, 9] == pytest.approx(float(bases.bacia([a1.base, a2.base], [a1.solo, a2.solo], [[n1, n2]], ponto)[0, 0]), rel=1e-6)


def test_sapata_ao_lado_so_o_solo_abaixo_do_fundo_do_tubulao():
    """A sapata, 5,4 m acima do fundo do tubulão, só o recalca com o que encolhe dali para baixo; ele recalca a sapata com o que causa no fundo dele. O
    recalque da verificação do tubulão conta a vizinha."""
    ed, _p, m = conjunto([900.0, 2500.0], "S")
    s, t = m.rasas.apoios
    assert (s.tipo, t.tipo) == (fundacoes_rasas.SAPATA, fundacoes_rasas.TUBULAO)
    ns, nt = 2500.0 + 25.0 * 25.0 * 0.60, 900.0 + PESO
    da_sapata = causado(s, ns, (0.0, 0.0, math.sqrt(math.pi)), -6.0)
    rasa = float(bases.bacia([s.base], [s.solo], [ns], t.base.malha()).mean())
    assert da_sapata > 1e-4 and abs(rasa - da_sapata) > 0.1 * da_sapata
    fundo = nt / (math.pi * t.solo.kv) + da_sapata
    b = ba.calcular(m, "CAR1", m.modelos[0])
    do_tubulao = causado(t, nt, (5.0, 0.0, 5.0), -6.0)
    assert recalque(b) == pytest.approx({"P1": fundo + encurtamento(m, t.id, 900.0), "P2": ns / (25.0 * s.solo.kv) + do_tubulao}, rel=5e-3)
    [e] = m.tubuloes
    assert e.recalque == pytest.approx(fundo, rel=5e-3)


def test_bloco_ao_lado_a_estaca_recalca_a_base_e_a_base_a_ponta():
    _ed, _p, m = conjunto([1500.0, 300.0], "B", dist=3.0)
    [e], [a] = m.elementos, m.rasas.apoios
    molas, n = m.modelos[0], 1500.0 + PESO
    b = ba.calcular(m, "CAR1", molas)
    da_estaca = float(ba.do_terreno(m, a.base.malha(), ba.cargas(m, [("CAR1", molas)]), -6.0).mean())
    na_ponta = float(bases.bacia([a.base], [a.solo], [n], [(3.0, 0.0)], e.cota - e.comprimento)[0, 0])
    assert da_estaca > 1e-5 and na_ponta > 1e-5
    assert recalque(b) == pytest.approx({"P1": n / (math.pi * a.solo.kv) + da_estaca + encurtamento(m, a.id, 1500.0),
                                         "P2": m.recalque_em(e.id, (3.0, 0.0), "CAR1", molas) + na_ponta}, rel=1e-6)
    assert [d.distorcao.distancia for d in b.distorcoes] == pytest.approx([3.0])


def test_dois_pilares_no_mesmo_fuste_a_diferenca_e_o_giro_do_topo():
    """600 e 300 kN a 0,30 m do eixo: a diferença é o giro da cabeça do fuste vezes 0,60 m, e a média é a do eixo."""
    ed, t, projeto = um_tubulao(modelo=0, dois=True)
    m = mc.calcular(projeto, ed, resolver({"PP": [(0.0, 600.0), (0.0, 300.0)], "Variável": [(0.0, 0.0)] * 2}))
    w, giro = recalque(ba.calcular(m, "CAR1")), m.deslocamentos(t.id, "CAR1")[4]
    assert w["P1"] - w["P2"] == pytest.approx(abs(giro) * 0.60, rel=1e-6) and w["P1"] > w["P2"]
    [a] = m.rasas.apoios
    assert (w["P1"] + w["P2"]) / 2.0 == pytest.approx((900.0 + PESO) / (math.pi * a.solo.kv) + encurtamento(m, t.id, 900.0), rel=1e-6)
    [d] = ba.calcular(m, "CAR1").distorcoes
    assert d.distorcao.mesmo_elemento


def test_fator_das_molas_so_muda_a_parte_do_solo():
    ed, _p, m = conjunto([1200.0])
    _ed, _p, dobro = conjunto([1200.0], criterios=[(f"portico_molas_vertical_{k}", 2.0) for k in ("minimo", "maximo", "portico")])
    fuste = encurtamento(m, ed.pavimentos[0].tubuloes[0].id, 1200.0)
    um, outro = (recalque(ba.calcular(x))["P1"] - fuste for x in (m, dobro))
    assert outro == pytest.approx(um / 2.0, rel=1e-6)


def test_bases_em_cotas_diferentes():
    """O tubulão fundo recebe do raso só o que encolhe abaixo dele; o raso recebe o que o fundo causa na cota do próprio fundo dele."""
    _ed, _p, m = conjunto([1200.0, 1200.0], {"comprimento": 9.0})
    raso, fundo = m.rasas.apoios
    r = ba._Recalques(m, [("CAR1", m.modelos[0])])
    [[n1, n2]] = r.das_bases
    lado = math.sqrt(math.pi)
    sozinhos = np.array([n1 / (math.pi * raso.solo.kv), n2 / (math.pi * fundo.solo.kv)])
    assert r.nas_bases[0] - sozinhos == pytest.approx([causado(fundo, n2, (0.0, 0.0, lado), -9.0), causado(raso, n1, (5.0, 0.0, lado), -9.0)], rel=0.03)


def test_radier_ao_lado_do_tubulao():
    """Um recalca o outro, pela mesma conta do radier com as sapatas (SE.10c)."""
    projeto, ed = edificio_radier()
    fund = ed.pavimentos[0]
    s = fund.sapatas.pop()
    x, y = s.origem
    fund.tubuloes.append(el.Tubulao("T1", origem=(x, y), pilares=list(s.pilares), escavacao="Mecânica", **MEDIDAS))
    m = mc.calcular(projeto, ed)
    [r], t = m.rasas.radiers, m.rasas.apoios[-1]
    assert t.tipo == fundacoes_rasas.TUBULAO
    caso = ("CAR1", m.modelos[0])
    c = ba._Recalques(m, [caso])
    n = m.no_fundo(t.id, *caso)[0]
    do_radier = float(r.fonte.causado(["CAR1"], t.base.malha(), t.base.cota).mean())
    da_sapata = float(bases.bacia([m.rasas.apoios[0].base], [m.rasas.apoios[0].solo], [m.rasas.apoios[0].cargas["CAR1"][0]], t.base.malha(), t.base.cota).mean())
    assert do_radier > 1e-5
    assert c.nas_bases[0, -1] == pytest.approx(n / (t.base.area * t.solo.kv) + do_radier + da_sapata, rel=1e-6)
    assert c.nos_radiers[0].mean() > r.recalques["CAR1"].mean()


def test_preparado_igual_a_conta_direta():
    direto, pronto = (conjunto([1500.0, 900.0, 300.0], "S", "B")[2] for _ in range(2))
    ba.preparar(pronto)
    for combinacao in (None, *(c.nome for c in ba.de_servico(pronto))):
        a, b = ba.calcular(direto, combinacao), ba.calcular(pronto, combinacao)
        assert recalque(b) == pytest.approx(recalque(a), rel=1e-12) and len(b.distorcoes) == len(a.distorcoes) == 2


# --- limites, Central, janela e relatório ---------------------------------------------------------------------------------
def test_limite_do_criterio_e_avisos():
    from estructo import avisos as av
    ed, projeto, m = conjunto([1800.0, 600.0], "T", criterios=APERTADOS)
    assert m.tubuloes[0].casos[0].verificacao.limite == pytest.approx(0.005) and "recalque" in m.tubuloes[0].situacao
    por = {}
    for a in av.montar_central(projeto, ed, {av.RECALQUES: m}, modelo=False).avisos():
        por.setdefault(a.codigo, []).append(a)
    t1 = ed.pavimentos[0].tubuloes[0]
    assert set(por) == {"REC-01", "REC-02", "REC-03"}
    [d] = por["REC-01"]
    assert (d.elemento_id, d.pavimento_id) == (t1.id, ed.pavimentos[0].id) and {a.mensagem.split(":")[0] for a in por["REC-03"]} == {"T1", "T2"}


def test_sem_as_molas_fica_fora_com_o_nome():
    from estructo import avisos as av
    ed, projeto, m = conjunto([900.0, 900.0], {"comprimento": 25.0})
    assert [a.nome for a in m.rasas.apoios] == ["T1"]
    [a] = [a for a in av.montar_central(projeto, ed, {av.RECALQUES: m}, modelo=False).avisos() if a.codigo == "REC-04"]
    assert a.mensagem.startswith("T2: fora da bacia de recalques (sem as molas") and a.elemento_id == ed.pavimentos[0].tubuloes[1].id


def test_sem_caracteristica_o_tubulao_fica_fora_com_o_motivo(monkeypatch):
    from estructo.fundacoes.blocos import cargas as cb
    from tests import test_modelo_conjunto_se7 as se7
    monkeypatch.setattr(se7, "COMBS", [c for c in se7.COMBS if c.finalidade != cb.CARACTERISTICA])
    ed, projeto, m = conjunto([900.0, 900.0], "S")
    assert not m.tubuloes and [(nome, motivo) for _i, nome, motivo in m.rasas.fora] == [("T1", "o edifício não tem combinações características")]
    _app, j = _janela(ed, projeto, m)
    assert "Nenhuma fundação ficou com as molas" in j.estado.text() and "T1: fora da bacia" in j.avisos.text()


def test_janela_com_tubulao_sapata_e_bloco():
    ed, projeto, m = conjunto([1500.0, 900.0, 300.0], "S", "B")
    _app, j = _janela(ed, projeto, m)
    assert j.abas.currentWidget() is not j.bacia and j.fundacoes.isTabVisible(1)
    j.abas.setCurrentWidget(j.bacia)
    assert sorted(_coluna(j.bacia.pilares, 1)) == ["B3 (bloco)", "S2 (sapata)", "T1 (tubulão)"]
    texto = j.bacia.texto.text()
    assert "dos tubulões (no fundo de cada um)" in texto and "o encurtamento da estaca ou do fuste do tubulão" in texto and "Fora da bacia" not in texto
    j.grab()


@pytest.mark.parametrize("outros, titulo, secao", [(("T",), "Interação solo-estrutura: tubulões", 3), (("S", "B"), "Interação solo-estrutura", 5)])
def test_relatorio(tmp_path, outros, titulo, secao):
    from pypdf import PdfReader

    from estructo.desenho import relatorio_interacao as ri
    ed, projeto, m = conjunto([1500.0, 900.0, 300.0][:len(outros) + 1], *outros)
    ri.gerar_pdf(projeto, ed, m, tmp_path / "r.pdf", "24/12/2026")
    texto = " ".join(" ".join(p.extract_text() for p in PdfReader(tmp_path / "r.pdf").pages).split())
    assert titulo in texto and f"{secao}. Bacia de recalques do edifício" in texto and "T1 (tubulão)" in texto and f"{secao - 1 - ('S' in outros)}. Tubulões" in texto and (f"{secao - 1}. Sapatas" in texto) == ("S" in outros)
    assert f"{secao + 1}. " + ("Bloco B3" if "B" in outros else "Tubulão T1") in texto and "TQS" not in texto
