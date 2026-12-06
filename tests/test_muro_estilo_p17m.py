"""P.17m: estilo final do detalhe do muro de arrimo, aprovado pelo Eng. Rodrigo em 16/11/2026 (versão 7).

Oráculos (regras ditas por ele, conferidas à mão):
- contorno da seção 0,20 mm e ferros 0,40 mm (05/12/2026; eram 0,35) no DXF em memória (lineweight em centésimos de mm),
  textos na pena da camada; o arquivo DXF sai sem lineweight (layer e CTB);
- hachura de solo do aterro: EARTH a 45°, cinza médio RGB (128, 128, 128) no DXF e cinza claro no PDF, em faixa em C
  de largura w = 0,3 · mín(talão, H − h); no exemplo `lint`: talão 1,85, H − h = 4,20 → w = 0,555;
- na tela, a hachura de solo cinza (ACI 8) e o texto da faixa do corrido verde (ACI 3);
- chamada com o espaçamento: Ø16 c/12,5 → «C/12.5»;
- cota do topo vinda do edifício: a do nível do muro na planta (cota da planta − dfs).
"""
import pytest

from estructo.aplicacoes import muro_desenho as md
from estructo.desenho import cores_tela as ct
from estructo.desenho import dxf_documento as dx
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import saida_folha as sf
from tests.test_muro_p6c3 import _dados


def _doc():
    return md.documento(_dados())


def test_espessura_035_no_contorno_e_nos_ferros_de_todos_os_detalhes():
    doc = _doc()
    # 05/12/2026 20h47 (Eng. Rodrigo): o contorno das seções em corte com 0,20 mm
    assert dx.espessura_do_nivel(doc, "Forma no corte") == 20
    # 05/12/2026 (Eng. Rodrigo, estilo de plotagem): os ferros da camada FERRO (cor 160) passam a 0,40 mm em todos os
    # detalhamentos de armaduras; as barras na seção (FERROLONG) ficam com 0,35
    assert dx.espessura_do_nivel(doc, "Ferros") == 40 and dx.espessura_do_nivel(doc, "Barras na seção") == 35
    # os pontos das barras corridas: contorno de 0,1 mm (pena 0,09 no DXF), regra do Eng. Rodrigo de 17/11/2026 para
    # toda barra em corte; troca do oráculo aprovada por ele em 18/11/2026
    assert dx.espessura_do_nivel(doc, "Barras cortadas") == 9
    assert dx.espessura_do_nivel(doc, "Tabela de ferros") is None
    assert dx.espessura_do_nivel(doc, "Cotas e rótulos") is None
    # 17/11/2026 (Eng. Rodrigo): vale para todos os detalhes de armadura, não para a planta de fôrmas
    outro = md.documento(_dados())
    outro.aplicacao = {**outro.aplicacao, "tipo": "sapata"}
    assert dx.espessura_do_nivel(outro, "Ferros") == 40 and dx.espessura_do_nivel(outro, "Forma") == 20
    outro.tipo = "armadura_pilar"
    assert dx.espessura_do_nivel(outro, "Estribos e grampos na seção") == 35
    assert dx.espessura_do_nivel(outro, "Pilar (seção)") == 20
    assert dx.espessura_do_nivel(outro, "Círculos das barras") is None
    assert dx.espessura_do_nivel(outro, "Textos de armação") is None
    outro.tipo = "planta_formas"
    assert dx.espessura_do_nivel(outro, "Forma") is None


def test_dxf_do_muro_com_pena_grossa_textos_finos_e_hachura_de_solo(tmp_path):
    doc = _doc()
    dxf, _rel = dx.exportar(doc, tmp_path / "muro.dxf", "cm")
    nomes = {n.numero: dx.nome_da_camada(doc, n.numero, None) for n in doc.niveis}
    msp = dxf.modelspace()
    contorno = [e for e in msp.query("LWPOLYLINE") if e.dxf.layer == nomes[md.N_SECAO]]
    assert contorno and all(e.dxf.lineweight == 20 for e in contorno)          # em memória (PDF e folha na tela)
    assert all(e.dxf.lineweight != 20 for e in msp.query("TEXT"))
    import ezdxf                                   # o arquivo sai sem lineweight (05/12/2026: layer e CTB)
    assert all(e.dxf.lineweight == -1 for e in ezdxf.readfile(str(tmp_path / "muro.dxf")).modelspace())
    solo = [h for h in msp.query("HATCH") if h.dxf.get("pattern_name") == "EARTH"]
    assert len(solo) == 1 and solo[0].rgb == (128, 128, 128) and solo[0].dxf.pattern_angle == pytest.approx(45.0)
    assert sf._e_hachura_de_solo(solo[0])
    # a faixa em C: x interno = a + t + w = 0,70 + 0,25 + 0,555 = 1,505 m (em cm no DXF)
    xs = sorted({round(v[0], 3) for v in solo[0].paths[0].vertices})
    assert xs == pytest.approx([95.0, 150.5, 280.0])


def test_hachura_de_solo_na_folha_fica_com_a_cor_propria():
    doc = _doc()
    vista = sf.dxf_da_vista(doc)
    solo = [h for h in vista.modelspace().query("HATCH") if h.dxf.get("pattern_name") == "EARTH"]
    assert len(solo) == 1 and solo[0].rgb == (128, 128, 128)
    assert sf.COR_SOLO_PDF == "#BFBFBF"


def test_cores_de_tela_do_muro():
    assert ct.aci_na_tela("muro", "Terreno e aterro", "hachura") == ct.CINZA_SOLO == 8
    assert ct.aci_na_tela("sapata", "Terreno", "hachura") == ct.VERMELHO
    assert ct.aci_na_tela("muro", "Cotas e rótulos", "texto", "17 N6 ø 6,3 C/12,5 C=CORR") == ct.VERDE
    assert ct.aci_na_tela("muro", "Cotas e rótulos", "texto", "160 N1 ø 8 C/10 C=261") == ct.AMARELO


def test_chamada_com_espacamento_sem_faixa():
    f = fdz.Ferro(pontos=[(0.0, 0.0), (1.0, 0.0)], bitola=16.0, quantidade=80, comprimento_cm=433,
                  espacamento_chamada=0.125)
    assert fdz.texto_chamada(f) == "80 N1 ø 16 C/12.5 C=433"
    assert fdz.texto_chamada(fdz.Ferro(pontos=[(0.0, 0.0), (1.0, 0.0)], bitola=16.0, quantidade=80,
                                       comprimento_cm=433)) == "80 N1 ø 16 C=433"


def test_cota_do_topo_vem_do_edificio():
    from estructo.aplicacoes import do_modelo as dmo
    from estructo.fundacoes.muros import central as mc
    from estructo.modelo import niveis
    from tests.test_muro_p6c8a import _caso
    ed, m = _caso(drenagem_eficaz=True)
    r = mc.calcular_muro(None, ed, m)
    assert dmo.dados_do_muro(m, r).cota_topo is None
    pav = next(p for p in ed.pavimentos if m in (getattr(p, "muros", None) or []))
    d = dmo.dados_do_muro(m, r, ed, pav.id)
    assert d.cota_topo == pytest.approx(niveis.cota_da_planta(ed, pav.id) - float(m.dfs))
    assert md.texto_nivel(d, float(m.altura)) == f"{d.cota_topo:+.2f}".replace(".", ",")


def test_hachura_de_solo_do_l_ext_em_gama():
    """L-EXT (sem talão): faixa em Γ pela face do fuste (x = B) e uma aba sob o aterro (formato do Rodrigo, 17/11/2026).
    Oráculo à mão: B = 1,60, a = 1,40, H = 2,50, hb = 0,30 → w = 0,3·mín(1,40; 2,20) = 0,42; c = máx(1,40; 1,26) = 1,40."""
    import dataclasses
    d = _dados()
    m = dataclasses.replace(d.muro, tipologia="L-EXT", largura_base=1.60, ponta=1.40, espessura_base=0.20,
                            espessura_topo=0.20, altura=2.50, altura_base=0.30, dente=False)
    doc = md.documento(dataclasses.replace(d, muro=m))
    solo = [o.anotacao for o in doc.objetos if o.anotacao is not None and getattr(o.anotacao, "padrao_hachura", "") == "Solo"]
    assert len(solo) == 1
    esperado = [(1.60, 0.0), (2.02, 0.0), (2.02, 2.08), (3.00, 2.08), (3.00, 2.50), (1.60, 2.50)]
    assert [tuple(round(v, 6) for v in p) for p in solo[0].pontos] == [pytest.approx(p) for p in esperado]


def _com_estacas():
    import dataclasses
    from estructo.modelo import muros as mu
    d = _dados()
    m = dataclasses.replace(d.muro, estacas=mu.EstacasMuro(), altura_base=0.40, dente=False)
    arr = dataclasses.replace(d.arranjo, estribo_bloco=mu.BarrasMuro(6.3, 0.20), feixe_estaca=4)
    return dataclasses.replace(d, muro=m, arranjo=arr)


def test_linhas_de_estacas_a_10_cm_das_bordas():
    """MuroCalc item 8.34a: x_front = 0,10 + Ø/2; x_back = B − 0,10 − Ø/2. B = 2,80, Ø 0,30 → 0,25 e 2,55."""
    from estructo.modelo import muros as mu
    d = _com_estacas()
    assert mu.linhas_de_estacas(d.muro) == pytest.approx((0.25, 2.55))
    assert mu.validar_estacas(d.muro, "m") == []
    import dataclasses
    # Ø 1,0: eixos a 2,80 − 0,2 − 1,0 = 1,60 m < 2 Ø = 2,0 m → recusa
    assert mu.validar_estacas(dataclasses.replace(d.muro, estacas=mu.EstacasMuro(diametro=1.0)), "m")


def test_bloco_sobre_estacas_u_nas_estacas_e_estribo_entre_elas():
    """Arranjo do Eng. Rodrigo (17/11/2026): U de baixo e de cima só no alinhamento das estacas, estribo só entre um
    conjunto de estacas e outro. Oráculo à mão, trecho de 10 m, estacas a cada 2,0 m: n = ⌊10/2⌋ = 5 estacas em 1, 3, 5,
    7, 9 m; feixe de 4 barras por estaca → 20 U de baixo e 20 de cima, a ±(Ø + a_h)/2 e ±3(Ø + a_h)/2 do eixo, com
    a_h = máx(2; 1,6; 1,2·1,9) = 2,28 cm → passo 3,88 cm. Faixa = máx(1,2·30; 3·3,88 + 1,6) = 36 cm. Estribo Ø6,3 c/20
    com e = 3 + 0,315 cm: ⌊(10 − 0,0663)/0,20⌋ + 1 = 50 estações em 0,0332 + 0,2k; caem a menos de 18 cm de cada
    estaca as de 0,8332 e 1,0332 (e as homólogas): 2 por estaca → 50 − 10 = 40."""
    from estructo.aplicacoes import muro as am
    det = am.detalhar_trecho(_com_estacas(), 10.0)
    por = {p.papel: p for p in det.posicoes}
    assert det.estacas == pytest.approx([1.0, 3.0, 5.0, 7.0, 9.0])
    assert "bloco_feixe" not in por
    esperado = [e + k * 0.0388 for e in (1, 3, 5, 7, 9) for k in (-1.5, -0.5, 0.5, 1.5)]
    for papel in ("base_inferior", "base_superior"):
        assert por[papel].forma == "U" and por[papel].quantidade == 20
        assert por[papel].estacoes == pytest.approx(esperado, abs=1e-6)
    assert por["bloco_estribo"].quantidade == 40 and por["bloco_estribo"].forma == "estribo"
    assert all(all(abs(t - e) > 0.18 for e in det.estacas) for t in por["bloco_estribo"].estacoes)
    # a base vai para dentro do estribo: o U de baixo a c + Ø do estribo + Ø/2 do fundo
    ys = [q[1] for q in por["base_inferior"].perfil]
    assert min(ys) == pytest.approx(0.03 + 0.0063 + 0.008, abs=1e-6)


def test_muro_sobre_estacas_desenha_as_estacas():
    doc = md.documento(_com_estacas())
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "ESTACA HÉLICE CONTÍNUA Ø30" in textos and "L=12m" in textos
