"""G.10b4: QR code do modelo 3D com as INSTRUÇÕES na folha «Perspectivas da estrutura» (prancha 001 do escritório:
QR acima de «INSTRUÇÕES: 1. Faça leitura do QR code acima; 2. Espere o modelo 3D da estrutura ser carregado», logo
acima da NOTA).

Oráculo independente: o desenho do QR (hachuras do documento) rasterizado à mão e lido por um leitor de QR de outra
biblioteca (zxing-cpp, Apache-2.0, só nos testes); medidas no papel por conta manual.
"""
from __future__ import annotations

import pytest

from estructo import perspectiva as pv
from estructo.desenho import folha as fl
from estructo.desenho import perspectivas_folha as pf
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_perspectivas_folha import _gerar, _projeto

LINK = "https://web.connect.trimble.com/projects/exemplo/viewer/3d"


def _hachuras(doc):
    return [o.anotacao for o in doc.objetos if o.nivel == pf.NIVEL_QR]


def test_qr_lido_por_outro_leitor():
    zx = pytest.importorskip("zxingcpp")
    from PIL import Image, ImageDraw
    doc = pf.documento_do_qr(LINK)
    hs = _hachuras(doc)
    assert hs and all(h.tipo == "Hachura" and h.padrao_hachura == "Sólida" and h.borda_hachura == "Sem borda"
                      and h.cor == "#000000" for h in hs)
    # rasteriza a 10 px por mm de papel, com 8 mm de papel branco em volta
    k = 10 * 1000.0 / doc.escala                  # px por m do documento
    xs = [x for h in hs for x, _ in h.pontos]
    ys = [y for h in hs for _, y in h.pontos]
    x0, y1 = min(xs), max(ys)
    lado = int((max(xs) - x0) * k) + 160
    img = Image.new("L", (lado, lado), 255)
    d = ImageDraw.Draw(img)
    for h in hs:
        d.polygon([((x - x0) * k + 80, (y1 - y) * k + 80) for x, y in h.pontos], fill=0)
    lidos = zx.read_barcodes(img)
    assert [r.text for r in lidos] == [LINK]


def test_qr_tamanho_e_instrucoes_embaixo():
    doc = pf.documento_do_qr(LINK, escala=50)
    hs = _hachuras(doc)
    m = 50 / 1000.0
    xs = [x for h in hs for x, _ in h.pontos]
    ys = [y for h in hs for _, y in h.pontos]
    # o QR sem a zona de silêncio: 30 mm de papel, canto inferior esquerdo em (0, 0)
    assert min(xs) == pytest.approx(0.0, abs=1e-9) and min(ys) == pytest.approx(0.0, abs=1e-9)
    assert (max(xs) - min(xs)) / m == pytest.approx(pf.LADO_QR_MM)
    assert (max(ys) - min(ys)) / m == pytest.approx(pf.LADO_QR_MM)
    textos = [o.anotacao for o in doc.objetos if o.nivel == pf.NIVEL_TEXTOS]
    assert [t.texto for t in textos] == list(pf.INSTRUCOES)
    assert textos[0].negrito and all(t.pontos[0][0] == 0.0 and t.pontos[0][1] < 0 for t in textos)
    assert doc.aplicacao["tipo"] == "perspectiva_nota"


def test_link_validado_e_fora_da_imagem():
    assert pv.EstiloPerspectiva(link_modelo=LINK).validar() == []
    assert pv.EstiloPerspectiva(link_modelo="ftp://x").validar()
    assert pv.EstiloPerspectiva(link_modelo="https://a b").validar()
    assert "link_modelo" not in pv.EstiloPerspectiva().para_render()


def test_folha_com_qr_acima_da_nota_e_sem_link_sem_qr():
    projeto, ed = _projeto()
    e = pv.estilo_pre_definido(pv.REFERENCIA_G10)     # a folha G.10b4: QR antigo, acima da NOTA, sem o bloco do Viewer
    e.link_modelo = LINK
    folha = _gerar(projeto, ed, CriteriosPranchas(estilo_perspectiva=e.para_dict())).novas[0]
    vistas = fl.vistas_da_folha(ed, folha.id)
    docs = {d.id: d for d in ed.documentos}
    por_nome = {docs[v.documento_id].nome: v for v in vistas}
    assert "QR code do modelo 3D" in por_nome
    assert fl.conflitos_da_folha(ed, folha) == [] and fl.fora_do_papel(ed, folha) == []
    cq = fl.caixa_no_papel(por_nome["QR code do modelo 3D"], docs[por_nome["QR code do modelo 3D"].documento_id])
    cn = fl.caixa_no_papel(por_nome["Nota das perspectivas"], docs[por_nome["Nota das perspectivas"].documento_id])
    cp = fl.caixa_no_papel(por_nome["Perspectiva do pavimento Térreo"],
                           docs[por_nome["Perspectiva do pavimento Térreo"].documento_id])
    assert cn[3] < cq[1] < cq[3] < cp[1]          # NOTA, QR com as instruções, pavimento isolado: de baixo para cima
    # sem link: sem QR
    projeto2, ed2 = _projeto()
    folha2 = _gerar(projeto2, ed2, CriteriosPranchas(
        estilo_perspectiva=pv.estilo_pre_definido(pv.REFERENCIA_G10).para_dict())).novas[0]
    nomes = {d.nome for d in ed2.documentos if d.id in {v.documento_id for v in fl.vistas_da_folha(ed2, folha2.id)}}
    assert "QR code do modelo 3D" not in nomes
