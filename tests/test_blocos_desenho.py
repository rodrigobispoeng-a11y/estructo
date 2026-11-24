"""Q.9b: desenho da armação do bloco no modelo do escritório (`aplicacoes.bloco_desenho`).

Oráculo: o conteúdo do modelo enviado pelo Eng. Rodrigo em 14/11/2026 (bloco de 4 estacas 135 × 135 cm, h = 60 cm),
com as posições refeitas à mão no teste do Q.9a: as chamadas das dobras, os textos das faixas na planta e no corte, os
títulos e a escala; a tabela geral da folha sai dos ferros do documento com as mesmas quantidades.
"""
import pytest

from estructo.aplicacoes import bloco_desenho as bd
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import relacao_ferros as rf
from estructo.fundacoes.blocos import armacao as ar
from tests.test_blocos_armacao import NEC, _b4


def _doc():
    b = _b4()
    return b, bd.documento(b, ar.armar(b, NEC, ar.Parametros(folgas_3d=False)), estribo_lados_cm=(44, 14))


def test_chamadas_e_faixas_do_modelo():
    _b, doc = _doc()
    ferros = [o.ferro for o in doc.objetos if o.ferro is not None]
    chamadas = sorted(fdz.texto_chamada(f, formato=fdz.FORMATO_ESCRITORIO) for f in ferros)
    assert chamadas == sorted([
        "2x3 N1 ø 6.3 C/20 C=283", "7 N2 ø 6.3 C/20 C=223", "6 N3 ø 10 C/25 C=179", "6 N3 ø 10 C/25 C=179",
        "7 N4 ø 6.3 C/20 C=225", "6 N5 ø 10 C=80", "4 N6 ø 5 C/12 C=131"])
    faixas = sorted(fdz.texto_faixa_escritorio(f) for f in ferros if f.faixa is not None)
    assert faixas == sorted(["2x3 N1 C/20", "7 N2 C/20", "6 N3 C/25", "6 N3 C/25", "7 N4 C/20", "4 N6 C/12"])
    textos = {o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"}
    assert {"B4", "(ESCALA 1:25)", "PLANTA", "CORTE  A - A", "CORTE  B - B", "2x3 N1 C/20"} <= textos
    assert {"127", "26", "48", "49", "129", "77", "44", "14"} <= textos      # medidas das dobras


def test_faixas_na_planta_fora_da_forma():
    """Paralelas a y: faixa acima da forma (y > 0,675), a superior mais perto; paralelas a x: à esquerda (x < −0,675),
    de 0,635 a 0,635 (cobrimento 4 cm)."""
    _b, doc = _doc()
    por_marca = {}
    for o in doc.objetos:
        if o.ferro is not None and o.ferro.faixa is not None:
            por_marca.setdefault(o.ferro.marca, []).append(o.ferro.faixa)
    (a4, b4, *_), = por_marca[4]
    assert a4[1] == b4[1] > 0.675 and a4[0] == pytest.approx(-0.635) and b4[0] == pytest.approx(0.635)
    (a2, b2, *_), = por_marca[2]
    assert a2[0] == b2[0] < -0.675 and a2[1] == pytest.approx(-0.635)
    ys3 = sorted(f[0][1] for f in por_marca[3] if f[0][1] == f[1][1])
    assert ys3 and ys3[0] > a4[1]                                    # a inferior por fora da superior


def test_tabela_geral_sai_dos_ferros():
    b, doc = _doc()
    pos = {p.marca: (p.quantidade, p.comprimento_cm, p.bitola_mm) for p in rf.posicoes(doc, "B4")}
    esperado = {p.marca: (p.quantidade, p.comprimento_cm, p.bitola_mm) for p in ar.armar(b, NEC, ar.Parametros(folgas_3d=False)).posicoes()}
    assert pos == esperado
    assert dd.validar(doc) == []
    assert {o.nivel for o in doc.objetos} <= {n for n, _ in bd.NIVEIS}
    assert doc.aplicacao["formato"] == fdz.FORMATO_ESCRITORIO and doc.tipo == "armadura_fundacao"


def test_exporta_dxf():
    from estructo.desenho import dxf_documento as dx
    _b, doc = _doc()
    dxf, _rel = dx.exportar(doc)
    textos = [e.dxf.text for e in dxf.modelspace() if e.dxftype() == "TEXT"]
    assert "7 N2 ø 6.3 C/20 C=223" in textos and "6 N3 C/25" in textos


def test_quantidade_com_faixa_nao_muda_sem_grupos():
    """Regressão: ferro do editor com quantidade 3 e faixa de 1,00 m a cada 0,20 m continua com 6 barras (a quantidade
    só vale sem faixa); os grupos multiplicam a faixa (pele 2x3 = 6)."""
    f = fdz.Ferro(pontos=[(0.0, 0.0), (1.0, 0.0)], quantidade=3, faixa=[(0.0, 0.0), (0.0, 1.0), 0.20])
    assert fdz.quantidade_total(f) == 6
    g = fdz.Ferro(pontos=[(0.0, 0.0), (1.0, 0.0)], grupos=2, faixa=[(0.0, 0.0), (0.0, 0.4), 0.20, 3])
    assert fdz.quantidade_total(g) == 6 and fdz.texto_faixa_escritorio(g) == "2x3 N1 C/20"
    assert fdz.de_dict({"pontos": [[0, 0], [1, 0]], "grupos": 2}).grupos == 2
    assert "grupos" in " ".join(fdz.validar_ferro(fdz.Ferro(pontos=[(0, 0), (1, 0)], grupos=0)))


def test_aplicacao_grava_os_dados_do_bloco():
    """Pedido do editor de armaduras (15/11/2026): o documento leva o bloco (`dados`) e as peças, em JSON, e o bloco
    volta igual pela leitura."""
    import json
    from estructo.fundacoes.blocos.contrato import bloco_de_dict
    b, doc = _doc()
    app = json.loads(json.dumps(doc.aplicacao))
    assert app["dados"]["nome"] == "B4" and bloco_de_dict(app["dados"]) == b
    assert [p["marca"] for p in app["pecas"]] == [p.marca for p in ar.armar(b, NEC, ar.Parametros(folgas_3d=False)).pecas]
    assert app["folgas_3d"] is False
    doc3 = bd.documento(b, ar.armar(b, NEC, ar.Parametros(folgas_3d=True)))      # D-384: o 3D sabe como foi gerada
    assert doc3.aplicacao["folgas_3d"] is True


def test_camadas_do_escritorio_na_folha():
    """Q.9e1: pilar hachurado em HACHURA (por baixo), eixos das estacas em INDICACAO, nome em TITULOS e os títulos das
    vistas em TEXTARM; nenhuma entidade fica em camada N2xx (a tabela de camadas ainda
    lista as N2xx vazias; limpar fica para o Q.9d)."""
    from estructo.desenho import saida_folha as sf
    _b, doc = _doc()
    ms = list(sf.dxf_da_vista(doc).modelspace())
    assert {e.dxf.layer for e in ms} <= {"TEXTARM", "FERRO", "LINHACOTA", "INDICACAO", "HACHURA", "TITULOS"}
    assert ms[0].dxftype() == "HATCH" and ms[0].dxf.layer == "HACHURA"
    textos = {e.dxf.text: e.dxf.layer for e in ms if e.dxftype() == "TEXT"}
    assert textos["B4"] == "TITULOS" and textos["CORTE  B - B"] == "TEXTARM"
    ind = [e for e in ms if e.dxf.layer == "INDICACAO"]
    # cruz de eixo em planta (2 linhas × 4 estacas), hachura do lastro (14 por corte) e eixo no corte (2 estacas por corte)
    assert sum(1 for e in ind if e.dxftype() == "LINE") == 2 * 4 + 2 * 14 + 2 * 2
    # lastro (3 trechos por corte) e cabeça embutida (2 estacas por corte)
    assert sum(1 for e in ind if e.dxftype() == "LWPOLYLINE") == 2 * 3 + 2 * 2
    assert len(ind) == 2 * 4 + 2 * 14 + 2 * 2 + 2 * 3 + 2 * 2


def test_tipos_de_linha_da_005():
    """Q.9e5: como a prancha 005 (pelo nome do nível, `saida_folha.tipo_de_linha_do_nivel`): estaca em planta e cabeça
    embutida tracejadas; eixos (cruz em planta e eixo no corte) em traço-ponto; estaca abaixo do bloco contínua."""
    from estructo.desenho import saida_folha as sf
    nomes = dict(bd.NIVEIS)
    assert sf.tipo_de_linha_do_nivel(nomes[bd.N_ESTACA]) == sf.LINHA_TRACEJADA
    assert sf.tipo_de_linha_do_nivel(nomes[bd.N_CABECA]) == sf.LINHA_TRACEJADA
    assert sf.tipo_de_linha_do_nivel(nomes[bd.N_EIXO_CORTE]) == "DASHDOT"
    assert sf.tipo_de_linha_do_nivel(nomes[bd.N_EIXO]) == "DASHDOT"
    assert sf.tipo_de_linha_do_nivel(nomes[bd.N_ESTACA_CORTE]) is None
    assert sf.categoria_do_nivel(nomes[bd.N_CABECA]) == sf.categoria_do_nivel(nomes[bd.N_EIXO_CORTE]) == "indicacao"
    _b, doc = _doc()
    ms = list(sf.dxf_da_vista(doc).modelspace())
    tipos = {e.dxf.get("linetype", "BYLAYER") for e in ms if e.dxf.layer == "INDICACAO" and e.dxftype() == "LWPOLYLINE"}
    assert sf.LINHA_TRACEJADA in tipos
    eixos = [e for e in ms if e.dxf.layer == "INDICACAO" and e.dxftype() == "LINE" and e.dxf.get("linetype") == "DASHDOT"]
    assert len(eixos) == 2 * 4 + 2 * 2                                      # cruz em planta e eixo no corte


def test_lastro_sob_o_corte():
    """Q.9e4: lastro de 5 cm sob o bloco nos cortes, da face do bloco à da estaca e entre as estacas, como o modelo do
    escritório, com a hachura a 45° de passo 6 cm da prancha 005. À mão, B4 (135 cm, estacas ø30 a ±37,5 cm): trechos
    de 15 (−67,5 a −52,5), 45 (−22,5 a 22,5) e 15 cm (52,5 a 67,5); linhas que nascem em la + 1, 7, 13… : 3 no trecho
    de 15 (1, 7 e 13) e 8 no de 45 (1, 7, …, 43) → 14 por corte."""
    _b, doc = _doc()
    las = [o.primitiva for o in doc.objetos if o.nivel == bd.N_LASTRO]
    rets = sorted({(round(min(x for x, _ in p.pontos), 4), round(max(x for x, _ in p.pontos), 4))
                   for p in las if p.tipo == "Polilinha"})
    larguras = sorted(round(b - a, 4) for a, b in rets)          # os dois cortes, cada um no seu lugar da folha
    assert larguras == [0.15] * 4 + [0.45] * 2
    assert sum(1 for p in las if p.tipo == "Linha") == 2 * 14
    assert all(abs(max(y for _, y in p.pontos) - min(y for _, y in p.pontos) - bd.LASTRO) < 1e-9
               for p in las if p.tipo == "Polilinha")                      # 5 cm de altura


def test_bloco_maior_desenha_as_barras_inferiores_em_planta():
    """Q.9f1 (pranchas 006/007, D-253): acima de `estacas_bloco_maior` estacas a planta mostra as barras inferiores,
    uma linha por barra. Conferência à mão no B4 (135 × 135, c = 4 cm), forçado a bloco maior com o limite 3: malha
    inferior "6 N3 ø 10 C/25" nas duas direções e nenhuma faixa = 12 linhas; eixo da barra de x0 + c + ø/2 = −0,630
    a +0,630 (reto de 127 cm externo menos um ø: 1,26 m) e as seis paralelas a x em y = −0,630 + k·1,26/5. Com o
    limite padrão (4) o B4 de 4 estacas fica no arranjo da 005, sem as linhas."""
    b = _b4()
    arm = ar.armar(b, NEC, ar.Parametros(folgas_3d=False))
    padrao = bd.documento(b, arm, estribo_lados_cm=(44, 14))
    assert not [o for o in padrao.objetos if o.nivel == bd.N_BARRA_PLANTA]
    doc = bd.documento(b, arm, estribo_lados_cm=(44, 14), estacas_bloco_maior=3)
    linhas = [o.primitiva.pontos for o in doc.objetos if o.nivel == bd.N_BARRA_PLANTA]
    assert len(linhas) == 12
    em_x = sorted(round(a[1], 4) for a, b_ in linhas if abs(a[1] - b_[1]) < 1e-9)
    em_y = sorted(round(a[0], 4) for a, b_ in linhas if abs(a[0] - b_[0]) < 1e-9)
    esperado = [round(-0.63 + k * 1.26 / 5, 4) for k in range(6)]
    assert em_x == esperado and em_y == esperado
    for a, b_ in linhas:
        assert abs(a[0] - b_[0]) + abs(a[1] - b_[1]) == pytest.approx(1.26)
    assert dict(bd.NIVEIS)[bd.N_BARRA_PLANTA] == "Barras em planta"


def test_criterio_do_bloco_maior():
    from estructo.fundacoes.blocos import criterios as cb
    assert cb.parametros().estacas_bloco_maior == 4


def test_bloco_maior_pele_em_anel_de_dois_u():
    """Q.9f2 (pranchas 006/007): no bloco maior o croqui da pele mostra o 2º U da camada (face oposta, pernas para
    baixo), deslocado 1,2 mm de papel (× 25 = 0,03 m) para a esquerda. Conferência à mão no B4 forçado a bloco maior:
    pele "2x3 N1 ø 6.3 C/20 C=283" = U 129 com pernas 77; folga da face à pele (135 − 129)/2 = 3 cm; da base do U
    de baixo ao topo do de cima, na medida nominal como o reto: 1,35 − 2·0,03 = 1,29 m (regra lida na 006: lado de
    240 com reto de 384 em 390, folga 3, anel de 234). O 2º U é só desenho: a tabela continua com 2x3 N1."""
    b = _b4()
    arm = ar.armar(b, NEC, ar.Parametros(folgas_3d=False))
    padrao = bd.documento(b, arm, estribo_lados_cm=(44, 14))
    assert not [o for o in padrao.objetos if o.nivel == bd.N_ANEL_PELE]
    doc = bd.documento(b, arm, estribo_lados_cm=(44, 14), estacas_bloco_maior=3)
    (anel,) = [o.primitiva.pontos for o in doc.objetos if o.nivel == bd.N_ANEL_PELE]
    (u1,) = [o.ferro.pontos for o in doc.objetos if o.ferro is not None and o.ferro.marca == 1]
    base = u1[1][1]
    assert anel[1][1] - base == pytest.approx(1.29)
    assert anel[1][1] - anel[0][1] == pytest.approx(0.77) and anel[2][1] - anel[3][1] == pytest.approx(0.77)
    assert anel[1][0] - u1[1][0] == pytest.approx(-0.03) and anel[2][0] - anel[1][0] == pytest.approx(1.29)
    pos = {p.marca: p.quantidade for p in rf.posicoes(doc, "B4")}
    assert pos[1] == 6
    from estructo.desenho import saida_folha as sf
    assert sf.categoria_do_nivel(dict(bd.NIVEIS)[bd.N_ANEL_PELE]) == "ferro"


def test_bloco_maior_faixas_cortadas_sem_chamada_em_uma_camada():
    """Q.9f3 (pranchas 006/007): no corte do bloco maior, as barras da faixa perpendicular ao corte aparecem
    cortadas sobre a estaca. Conferência à mão no B4 forçado a bloco maior com a faixa x de 3 cm² em y = 0,375: 4 ø10
    na largura 1,2·0,30 = 0,36 m, de 0,375 − 0,18 + 0,005 = 0,200 a 0,550, passo 0,35/3 = 0,11667 m. A faixa numa
    camada só sai sem a marca «N3» e sem o leque de chamadas, como o B10 da 006 (pedido do Eng. Rodrigo de 21/11/2026,
    padrão do BE25 em todos os blocos); a marca fica para a faixa em duas camadas (B8 da 006)."""
    b = _b4()
    nec = ar.Necessidades(as_dist_x=6.0, as_dist_y=1.0, as_face=0.5, faixas=(ar.Faixa("x", 0.375, 3.0),))
    arm = ar.armar(b, nec, ar.Parametros(folgas_3d=False))
    doc = bd.documento(b, arm, estacas_bloco_maior=3)
    assert not [o for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"
                and o.anotacao.texto == "N3"]
    circ = [o.primitiva.pontos[0] for o in doc.objetos if o.nivel == bd.N_CIRCULO and o.primitiva is not None]
    from collections import defaultdict
    por_z = defaultdict(list)
    for u, z in circ:
        por_z[round(z, 6)].append(u)
    passo = 0.35 / 3
    achou = False
    for us in por_z.values():
        us = sorted(us)
        for k in range(len(us) - 3):
            if all(abs(us[k + i + 1] - us[k + i] - passo) < 1e-6 for i in range(3)):
                achou = True
    assert achou                                       # as 4 barras da faixa, cortadas, no passo da conferência

def test_toco_do_pilar_no_corte_como_as_pranchas():
    """Q.9f3b: em todos os cortes das pranchas 005, 006 e 007 o toco do pilar tem os lados de 0,60 cm de papel
    (× 25 = 0,15 m) e o eixo do pilar sobe 0,72 cm (0,18 m) a partir do topo do bloco, no arranjo da 005 e no de bloco
    maior (medido com ezdxf na polilinha do toco e no eixo tracejado, camada TEXTARM)."""
    b = _b4()
    arm = ar.armar(b, NEC, ar.Parametros(folgas_3d=False))
    for limite in (4, 3):
        doc = bd.documento(b, arm, estribo_lados_cm=(44, 14), estacas_bloco_maior=limite)
        verticais = [o.primitiva.pontos for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Linha"
                     and abs(o.primitiva.pontos[0][0] - o.primitiva.pontos[1][0]) < 1e-9]
        lados = [p for p in verticais if any(o.primitiva is not None and o.primitiva.pontos is p and o.nivel == bd.N_FORMA
                                             for o in doc.objetos)]
        assert sorted(round(abs(p[1][1] - p[0][1]), 6) for p in lados).count(0.15) == 4
        eixos = [o.primitiva.pontos for o in doc.objetos if o.nivel == bd.N_EIXO_PILAR]
        assert [round(abs(p[1][1] - p[0][1]), 6) for p in eixos] == [0.18, 0.18]
        # interrupção (medida nas pranchas): termina nos lados, desce a 0,42 cm no meio, sobe a 0,78 e volta a 0,60,
        # com a quebra de 35 % a 65 % da largura: ±1,8 mm de papel = ±0,045 m em volta da altura dos lados
        quebras = [o.primitiva.pontos for o in doc.objetos if o.nivel == bd.N_FORMA and o.primitiva is not None
                   and o.primitiva.tipo == "Polilinha" and len(o.primitiva.pontos) == 6]
        assert len(quebras) == 2
        for pts in quebras:
            a, bb = pts[0][0], pts[-1][0]
            topo = pts[0][1]
            assert any(abs(p[0][0] - a) < 1e-9 and abs(max(p[0][1], p[1][1]) - topo) < 1e-9 for p in lados)
            assert [round((x - a) / (bb - a), 6) for x, _ in pts] == [0.0, 0.35, 0.5, 0.5, 0.65, 1.0]
            assert [round(y - topo, 6) for _, y in pts] == [0.0, 0.0, -0.045, 0.045, 0.0, 0.0]
    # na folha, o eixo do pilar vai para TEXTARM com linha tracejada (como o ESTILO_TQS_0003 das pranchas)
    from estructo.desenho import saida_folha as sf
    nome = dict(bd.NIVEIS)[bd.N_EIXO_PILAR]
    assert sf.categoria_do_nivel(nome) == "textos" and sf.tipo_de_linha_do_nivel(nome) == sf.LINHA_TRACEJADA


def test_bloco_maior_nota_de_espacamento_na_faixa_em_duas_camadas():
    """Q.9f5 (pranchas 006/007): faixa em duas camadas leva a nota de espaçamento mínimo no corte. Faixa x de 50 cm²
    no B4 = 16 ø20 em 2 camadas, 8 + 8, uma marca por camada (teste da armação); a = máx(ah = máx(2; 2,0; 2,28),
    av = máx(2; 2,0; 0,95)) = 2,28 cm, arredondado para cima a 0,5 cm: 2,5 cm. As duas marcas aparecem no corte. Faixa
    numa camada (3 cm²) não leva a nota."""
    b = _b4()

    def montar(as_cm2):
        arm = ar.armar(b, ar.Necessidades(as_dist_x=1.0, as_dist_y=1.0, faixas=(ar.Faixa("x", 0.375, as_cm2),)), ar.Parametros(folgas_3d=False))
        doc = bd.documento(b, arm, estacas_bloco_maior=3)
        return arm, [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    arm, t = montar(50.0)
    assert ["GARANTIR ESPAÇAMENTO", "(HORIZONTAL E VERTICAL)", "DE NO MÍNIMO 2.5cm", "ENTRE AS BARRAS"] == [
        x for x in t if x.startswith(("GARANTIR", "(HORIZONTAL", "DE NO MÍNIMO", "ENTRE AS"))]
    marcas = [p.marca for p in arm.pecas if p.familia == "faixa x"]
    assert len(set(marcas)) == 2 and all(f"N{m}" in t for m in marcas)
    assert not [x for x in montar(3.0)[1] if x.startswith("GARANTIR")]
