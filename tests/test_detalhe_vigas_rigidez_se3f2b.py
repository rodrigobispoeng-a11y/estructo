"""SE.3f2b: barras, estribos, prancha e fôrma das vigas de rigidez da sapata, com as contas à mão."""
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.fundacoes.interacao import detalhe_viga_rigidez as dv
from estructo.fundacoes.interacao.vigas_rigidez import MomentoDaViga, VigaDeRigidez
from estructo.modelo import elementos as el
from estructo.modelo import sapatas as sm

B, H, L, C = 0.20, 0.80, 6.0, 0.05


def viga(md=250.0, negativo=-200.0, v=500.0, comprimento=L):
    """Pilares a 1,0 m das pontas: Md embaixo neles (parábola até a ponta), negativo no meio; V máximo junto deles e linear no vão."""
    s = np.repeat(np.linspace(0.0, comprimento, 25), 2)[1:-1]
    m = np.interp(s, [0.0, 1.0, comprimento / 2, comprimento - 1.0, comprimento], [0.0, md, negativo, md, 0.0])
    fora = np.minimum(s, comprimento - s)
    m = np.where(fora < 1.0, md * fora ** 2, m)
    q = np.interp(s, [0.0, 1.0, 1.0001, comprimento - 1.0, comprimento - 0.9999, comprimento], [0.0, 0.6 * v, -v, v, -0.6 * v, 0.0])
    return VigaDeRigidez("VR1", B, H, comprimento, 0.73, MomentoDaViga(md, 1.0, "C1", 0.0, 0.0), MomentoDaViga(negativo, comprimento / 2, "C1", 0.0, 0.0), v, "C1",
                         0.0, 0.0, s, m, m, q, q, ())


def pedida(md, d, fck=25.0):
    """cm², equilíbrio da seção retangular com o bloco 0,8x."""
    fcd, fyd = 0.85 * fck * 1000.0 / 1.4, 500.0e3 / 1.15
    x = (d - math.sqrt(d * d - 2.0 * md / (fcd * B))) / 0.8
    return md / (fyd * (d - 0.4 * x)) * 1e4


def test_barras_com_a_altura_util_delas():
    det = dv.detalhar(viga(), 25.0, 500.0, C, 2.5)
    for face, md in ((det.inferior, 250.0), (det.superior, 200.0)):
        d = H - face.d_linha / 100.0
        assert face.pedida == pytest.approx(pedida(md, d), rel=0.005) and face.pedida <= face.arranjo.area < 1.5 * face.pedida  # 2 barras por camada em 20 cm
        assert face.arranjo.camadas <= 2 and face.arranjo.ah >= face.arranjo.ah_min - 1e-9 and face.ancorada
    primeira = min(b.prof for b in det.inferior.arranjo.barras)
    assert primeira == pytest.approx(100.0 * C + det.phi_estribo / 10.0 + det.inferior.arranjo.phi / 20.0) and det.inferior.recuo == 2.5
    assert det.inferior.d_linha > det.superior.d_linha                         # a malha da sapata fica debaixo das barras


def test_ancoragem_na_ponta_curta():
    """Com o momento quase todo junto da ponta, o arranjo passa a ter mais área que a pedida para ancorar nela, ou diz que não ancora."""
    vr = viga(md=350.0)
    longe, perto = (dv.detalhar(replace(vr, m_max=m, m_min=m), 25.0, 500.0, C, 2.5).inferior
                    for m in (vr.m_max, np.where(np.minimum(vr.s, L - vr.s) < 1.0, 350.0 * np.minimum(vr.s, L - vr.s) ** 0.5, vr.m_max)))
    assert longe.pedida == pytest.approx(perto.pedida, rel=0.05)
    assert not perto.ancorada or perto.arranjo.area > longe.arranjo.area


def test_ancoragem_a_mao():
    """4 ø16 em C25, ø do estribo 10: fctd = 0,7·0,3·25^(2/3)/1,4 = 1,2825 MPa; fbd = 2,25·fctd = 2,886; ℓb = (16/4)·434,78/2,886 = 60,3 cm.
    Cobrimento de 3 cm: 3 + 1 = 4,0 < 3ø = 4,8, então α = 1; de 4 cm: 5,0 ≥ 4,8 e α = 0,7 (ℓb,nec = 42,2 cm).
    Momento constante de 0,60 m da ponta para dentro e zero antes; a_l = 0,10 m e h/2 = 0,40 m. A força começa em
    x = 0,50 m, onde a barra tem 47 cm (c = 3) ou 46 cm (c = 4) de ancoragem."""
    from types import SimpleNamespace
    lb = 16.0 / 4.0 * (500.0 / 1.15) / (2.25 * 0.7 * 0.3 * 25.0 ** (2.0 / 3.0) / 1.4) / 10.0
    assert lb == pytest.approx(60.3, abs=0.1)
    s, m = np.array([0.0, 0.5999, 0.60, 5.40, 5.4001, 6.0]), np.array([0.0, 0.0, 100.0, 100.0, 0.0, 0.0])
    barras = SimpleNamespace(phi=16.0, area=4 * math.pi * 1.6 ** 2 / 4.0)

    def passa(c, fracao):
        return dv._ancorada(barras, 10.0, fracao * barras.area, s, m, 0.80, 0.10, c, 6.0, 25.0, 500.0, True)
    assert dv.alfa_do_gancho(16.0, 10.0, 0.03) == 1.0 and dv.alfa_do_gancho(16.0, 10.0, 0.04) == 0.7
    assert not passa(0.03, 0.85) and passa(0.03, 0.75)                         # 47/60,3 = 0,78 da força
    assert passa(0.04, 1.0)                                                    # 46 > 42,2


def test_armadura_dupla_com_as_barras_escolhidas():
    """20 × 50 com Md = −200: x limitado a 0,45·d; o que passa vai a As′, com σs′ pela deformação. As′ tem de caber no d′ real das duas faces."""
    vr = replace(viga(md=0.0, negativo=-200.0, v=300.0), h=0.50)
    det = dv.detalhar(vr, 25.0, 500.0, C, 2.5)
    d, dl = 0.50 - det.superior.d_linha / 100.0, det.inferior.d_linha / 100.0
    x, fcd = 0.45 * d, 0.85 * 25000.0 / 1.4
    limite = 0.8 * x * B * fcd * (d - 0.4 * x)
    sigma = min(500.0e3 / 1.15, 210.0e6 * 0.0035 * (x - dl) / x)
    comprimida = (200.0 - limite) / (sigma * (d - dl)) * 1e4
    assert det.superior.arranjo.camadas == 2 and comprimida > 2.5              # 2 ø12,5 não bastavam
    assert det.inferior.pedida == pytest.approx(comprimida, rel=0.02) and det.inferior.arranjo.area >= comprimida
    tracionada = (limite / (d - 0.4 * x) / (500.0e3 / 1.15) + comprimida * 1e-4 * sigma / (500.0e3 / 1.15)) * 1e4
    assert det.superior.arranjo.area >= tracionada * 0.999


def test_barras_da_outra_direcao():
    fora, dentro = dv.detalhar(viga(), 25.0, 500.0, C, 2.5), dv.detalhar(viga(), 25.0, 500.0, C, 2.5, acima=1.6, abaixo=1.25)
    assert (dentro.inferior.recuo, dentro.superior.recuo) == (pytest.approx(4.1), 1.25)
    assert dentro.inferior.pedida > fora.inferior.pedida


def test_estribos_em_zonas():
    """Modelo I: Asw/s = (V − Vc0)/(0,9·d·fywd), Vc0 = 0,6·fctd·bw·d; no meio do vão, a mínima. As zonas cobrem a viga sem buraco."""
    vr = viga()
    det = dv.detalhar(vr, 25.0, 500.0, C, 2.5)
    d = H - max(det.inferior.d_linha, det.superior.d_linha) / 100.0
    vc = 0.6 * 0.7 * 0.3 * 25.0 ** (2.0 / 3.0) / 1.4 * 1000.0 * B * d
    um = det.ramos * math.pi * (det.phi_estribo / 10.0) ** 2 / 4.0
    assert det.asw == pytest.approx((500.0 - vc) / (0.9 * d * 435.0e3) * 1e4, rel=0.01)
    assert len(det.zonas) == 3
    for z in det.zonas:
        dentro = [abs(q) for s, q in zip(vr.s, vr.v_max) if z.x0 < s < z.x1]
        assert um / z.s * 100.0 >= (max(dentro) - vc) / (0.9 * d * 435.0e3) * 1e4 - 1e-6
    xs = [x for z in det.zonas for x in np.linspace(z.x0, z.x1, z.n)]
    assert np.diff(xs).min() > 0.0 and np.diff(xs).max() <= max(z.s for z in det.zonas) / 100.0 + 1e-9
    assert xs[0] == pytest.approx(L - xs[-1]) and C < xs[0] < 0.20 and len(xs) == det.estribos


def test_pele_e_viga_sem_esforco():
    """0,10 % de bw·h por face acima de 60 cm; sem esforço, a mínima da Tabela 17.3 (0,15 %) nas duas faces."""
    det = dv.detalhar(dv.sem_esforcos("VR1", B, H, L), 25.0, 500.0, C, 2.0)
    assert det.pele.n_face * math.pi * (det.pele.phi / 10.0) ** 2 / 4.0 >= 0.001 * 20.0 * 80.0 - 1e-9 and det.pele.s <= 20.0
    assert det.inferior.pedida == det.superior.pedida == pytest.approx(0.0015 * 20.0 * 80.0) and not det.com_esforcos
    assert len(det.zonas) == 1
    assert dv.detalhar(dv.sem_esforcos("VR1", B, 0.60, L), 25.0, 500.0, C, 2.0).pele is None


def test_recusa_o_que_nao_cabe():
    with pytest.raises(ValueError, match="não resiste|não cabem|cabe"):
        dv.detalhar(viga(md=2500.0), 25.0, 500.0, C, 2.5)
    with pytest.raises(ValueError, match="biela|estribo"):
        dv.detalhar(viga(v=1500.0), 25.0, 500.0, C, 2.5)


def test_forma_acima_da_base():
    """Base 3 × 2 × 0,30. Uma viga x de 0,20 × 0,80: 2·(3,0 + 0,20)·0,50. Com outra igual em y no meio: o contorno do «+» é 2·(3 + 2)."""
    x, y = el.VigaRigidez("VR1", "x", 0.0, 0.20, 0.80), el.VigaRigidez("VR2", "y", 0.0, 0.20, 0.80)
    base = dict(altura=0.30, altura_borda=0.30, contorno=[(-1.5, -1.0), (1.5, -1.0), (1.5, 1.0), (-1.5, 1.0)])
    assert sm.forma_das_vigas_de_rigidez(el.Sapata("S1", **base)) == 0.0
    assert sm.forma_das_vigas_de_rigidez(el.Sapata("S1", vigas_rigidez=[x], **base)) == pytest.approx(2.0 * 3.2 * 0.50)
    assert sm.forma_das_vigas_de_rigidez(el.Sapata("S1", vigas_rigidez=[x, y], **base)) == pytest.approx(2.0 * 5.0 * 0.50)
    alta = el.VigaRigidez("VR2", "y", 0.0, 0.20, 1.00)
    assert sm.forma_das_vigas_de_rigidez(el.Sapata("S1", vigas_rigidez=[x, alta], **base)) == pytest.approx(5.0 + 2.0 * 2.2 * 0.20)


FLEXIVEL = [("portico_sapatas_no_solo", "flexível"), ("portico_molas_dos_blocos", 3.0)]
VIGAS = [el.VigaRigidez("VR1", "x", 0.0, 0.20, 0.80), el.VigaRigidez("VR2", "y", -0.8, 0.20, 0.60), el.VigaRigidez("VR3", "y", 0.8, 0.20, 0.60)]


def _prancha(criterios, conjunto=None, vigas=VIGAS):
    from estructo.aplicacoes import vigas_rigidez_desenho as vr
    from tests.test_sapata_portico_se3f import modelo
    ed, projeto = modelo(3.0, 2.0, altura=0.30, criterios=criterios, vigas_rigidez=list(vigas))
    m = conjunto(projeto, ed) if conjunto else None
    return ed, projeto, m, *vr.documentos(projeto, ed, {ed.pavimentos[0].sapatas[0].id: 2.0}, m)


def test_prancha_com_os_esforcos_do_conjunto():
    """As barras de baixo cobrem a As do momento do modelo conjunto; as duas vigas iguais saem num bloco só, com as quantidades em dobro."""
    from estructo.fundacoes.interacao import modelo_conjunto as mc
    from tests.test_modelo_conjunto_se7 import resolver
    ed, _p, m, [doc], avisos = _prancha(FLEXIVEL, lambda p, e: mc.calcular(p, e, resolver({"PP": [(0.0, 600.0)], "Variável": [(0.0, 150.0)]}), sapatas=True))
    [e] = m.sapatas_no_solo
    ferros = {o.ferro.marca: o.ferro for o in doc.objetos if o.ferro is not None}
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "VR1" in textos and "VR2=VR3" in textos and "2X" in textos and doc.nome == "S1 VIGAS DE RIGIDEZ"
    fundo = next(f for f in ferros.values() if f.marca == 2)
    area = fundo.quantidade * math.pi * (fundo.bitola / 10.0) ** 2 / 4.0
    d = 0.80 - m.dados_da_sapata(e.id).cobrimento - 0.02
    assert e.vigas[0].inferior.valor > 20.0 and area >= pedida(e.vigas[0].inferior.valor, d, m.dados_da_sapata(e.id).fck)
    segundas = [f for f in ferros.values() if f.marca > 4]
    assert segundas and all(f.quantidade % 2 == 0 for f in segundas)
    assert not any("VR1" in a and "mínima" in a for a in avisos)


def test_prancha_sem_agregar_e_consumo_na_sapata():
    from estructo import consumo
    from estructo.aplicacoes import detalhar as dt
    from estructo.modelo import comandos as cm
    ed, projeto, _m, docs, avisos = _prancha([])
    assert len(docs) == 1 and any("armadura mínima" in a for a in avisos)
    res = dt.detalhar(projeto, ed, ("sapatas",))
    cm.aplicar(ed, res.diferenca)
    assert [d.nome for d in ed.documentos if (d.aplicacao or {}).get("tipo") == "viga_rigidez"] == ["S1 VIGAS DE RIGIDEZ"]
    linhas = [x for x in consumo.consumo_por_elemento(ed) if x.grupo == "Fundações"]
    assert [x.nome for x in linhas] == ["S1"] and linhas[0].aco > 0.0
    sapata = ed.pavimentos[0].sapatas[0]
    assert linhas[0].forma == pytest.approx(10.0 * 0.30 + sm.forma_das_vigas_de_rigidez(sapata))
    sapata.vigas_rigidez = []                                                   # sem as vigas, a prancha antiga sai ou fica avisada
    depois = dt.detalhar(projeto, ed, ("sapatas",))
    assert any("VIGAS DE RIGIDEZ" in n for n in (*depois.sem_elemento, *(e.antes.nome for e in depois.diferenca.apagados)))


def test_uma_viga_depois_de_duas_nao_soma_em_dobro():
    """O detalhe novo toma o lugar do antigo quando muda o número de vigas; a diferença no consumo é o peso das barras tiradas, somado à mão."""
    from estructo import consumo
    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho.ferro_desenho import comprimento_cm
    from estructo.modelo import comandos as cm
    ed, projeto, _m, _docs, _a = _prancha([])

    def pesos():
        cm.aplicar(ed, dt.detalhar(projeto, ed, ("sapatas",)).diferenca)
        das_vigas = [d for d in ed.documentos if (d.aplicacao or {}).get("tipo") == "viga_rigidez"]
        assert len(das_vigas) == 1
        aco = [sum(f.quantidade * comprimento_cm(f) / 100.0 * math.pi * (f.bitola / 2000.0) ** 2 * 7850.0
                   for f in {o.ferro.marca: o.ferro for o in d.objetos if o.ferro is not None}.values()) for d in das_vigas]
        [linha] = [x for x in consumo.consumo_por_elemento(ed) if x.grupo == "Fundações"]
        return linha.aco, sum(aco)
    tres = pesos()
    ed.pavimentos[0].sapatas[0].vigas_rigidez = VIGAS[:1]
    uma = pesos()
    assert tres[1] > uma[1] > 0.0
    assert tres[0] - uma[0] == pytest.approx(1.10 * (tres[1] - uma[1]), rel=0.03)   # 10 % de perdas; o aço da base não muda com a viga


def test_flexivel_sem_agregar_usa_os_esforcos(monkeypatch):
    """Com a sapata flexível e a fundação fora do pórtico, a prancha usa a interação, como a janela; na rígida, sai a mínima, escrita nas notas."""
    from estructo.aplicacoes import detalhar as dt
    from estructo.fundacoes.interacao import modelo_conjunto as mc
    from tests.test_modelo_conjunto_se7 import resolver
    original = mc.calcular
    monkeypatch.setattr(mc, "calcular", lambda p, e, sapatas=False: original(p, e, resolver({"PP": [(0.0, 600.0)], "Variável": [(0.0, 150.0)]}), sapatas=sapatas))

    def prancha(criterios):
        ed, projeto, *_ = _prancha(criterios)
        docs, avisos = dt._sapatas_e_vigas(projeto, ed)
        [doc] = [d for d in docs if d.aplicacao["tipo"] == "viga_rigidez"]
        return " ".join(o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"), avisos
    texto, avisos = prancha(FLEXIVEL[:1])
    assert "mínima" not in texto.lower() and not any("armadura mínima" in a for a in avisos)
    texto, avisos = prancha([])
    assert "(ARMADURA MÍNIMA)" in texto and "armadura mínima" in texto and any("armadura mínima" in a for a in avisos)


def test_viga_que_nao_da_para_armar_avisa():
    _e, _p, _m, docs, avisos = _prancha([], vigas=[el.VigaRigidez("VR1", "x", 0.0, 0.08, 0.80)])
    assert not docs and "vigas de rigidez sem detalhe (VR1:" in avisos[0]
