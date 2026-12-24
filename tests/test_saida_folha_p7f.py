"""P.7f: saída da folha em DXF multiescala e PDF vetorial.

Oráculo à mão: documento 2 × 1 m a 1:50 (40 × 20 mm no papel) na folha A1, moldura (25, 10, 831, 584) e afastamento
mínimo de 10 mm até ela (pedido de 14/11/2026): entra com a origem (0, 0) em (25 + 10, 584 − 10 − 20) = (35, 554) mm;
no DXF da folha ele é um bloco em mm do modelo (a linha vai de (0, 0) a (2000, 1000)) inserido com escala 1/50 = 0,02
no ponto (35 − 0 × 1000 × 0,02, 554 − 0) = (35, 554), de modo que a linha cai de (35, 554) a (75, 574) mm no papel. Página do
PDF: 841 × 594 mm = 841 × 72 / 25,4 = 2383,94 pt por 594 × 72 / 25,4 = 1683,78 pt.
"""
from __future__ import annotations

import re

import pytest

from estructo.desenho import folha as fl
from estructo.desenho import saida_folha as sf
from tests.test_folha_p7a import _doc, _projeto


def _folha_com_vista(recorte=()):
    projeto, ed, folha, hist = _projeto()
    s1 = _doc("S1")
    hist.executar(fl.documento_no_projeto(ed, s1))
    hist.executar(fl.inserir_vista(ed, folha.id, s1.id))
    if recorte:
        hist.executar(fl.alterar_vista(ed, ed.vistas_folha[0].id, recorte=recorte))
    return projeto, ed, folha


def test_dxf_da_folha_multiescala(tmp_path):
    projeto, ed, folha = _folha_com_vista()
    dxf = sf.exportar_dxf(projeto, ed, folha, tmp_path / "f.dxf")
    assert dxf.header["$INSUNITS"] == 4
    msp = dxf.modelspace()
    ins = msp.query("INSERT")
    assert len(ins) == 1
    i = ins[0]
    assert (i.dxf.xscale, i.dxf.yscale) == pytest.approx((0.02, 0.02))
    assert tuple(i.dxf.insert)[:2] == pytest.approx((35.0, 554.0))
    linha = [e for e in dxf.blocks.get(i.dxf.name) if e.dxftype() == "LINE"][0]
    assert tuple(linha.dxf.end)[:2] == pytest.approx((2000.0, 1000.0))
    fim = i.matrix44().transform(linha.dxf.end)
    assert (fim.x, fim.y) == pytest.approx((75.0, 574.0))
    textos = {t.dxf.text for t in msp.query("TEXT")}
    assert {"001-SCO-LO-ARM-", "FUN-LOC-R00", "001"}   # 07/12: o código em duas linhas <= textos                  # P.7m5: a folha «001» no carimbo do escritório
    # pedido de 15/11/2026 01h38 Cuiabá (referência 004, P.7m3): a folha e o carimbo na camada TEXTARM, cor 50
    camadas = {e.dxf.layer for e in msp}
    assert "TEXTARM" in camadas and dxf.layers.get("TEXTARM").dxf.color == 50
    # a borda do papel em TEXTARM e a moldura em INDICACAO (linha vermelha da referência 004)
    molduras = [e for e in msp.query("LWPOLYLINE") if e.dxf.layer in ("TEXTARM", "INDICACAO")]
    caixas = sorted(tuple(round(v, 6) for v in (min(p[0] for p in e.get_points()), min(p[1] for p in e.get_points()),
                                                 max(p[0] for p in e.get_points()), max(p[1] for p in e.get_points())))
                    for e in molduras)
    assert caixas == [(0.0, 0.0, 841.0, 594.0), (25.0, 10.0, 831.0, 584.0)]


def test_recorte_vira_xclip(tmp_path):
    from ezdxf import xclip
    projeto, ed, folha = _folha_com_vista(recorte=(0.0, 0.0, 1.0, 1.0))
    dxf = sf.dxf_da_folha(projeto, ed, folha)
    i = dxf.modelspace().query("INSERT")[0]
    c = xclip.XClip(i)
    assert c.has_clipping_path
    assert [tuple(p) for p in c.get_block_clipping_path().vertices] == [(0, 0), (1000, 0), (1000, 1000), (0, 1000)]


def test_pdf_vetorial_do_tamanho_do_papel(tmp_path):
    projeto, ed, folha = _folha_com_vista()
    caminho = tmp_path / "f.pdf"
    sf.exportar_pdf(projeto, ed, folha, caminho)
    dados = caminho.read_bytes()
    assert dados.startswith(b"%PDF")
    caixa = re.search(rb"/MediaBox\s*\[\s*0 0 ([\d.]+) ([\d.]+)\s*\]", dados)
    assert caixa and float(caixa.group(1)) == pytest.approx(2383.94, abs=0.01)
    assert float(caixa.group(2)) == pytest.approx(1683.78, abs=0.01)
    assert b"/Subtype /Image" not in dados               # nada rasterizado


def test_tabelas_do_detalhe_nao_se_repetem_na_folha():
    # pedido de 14/11/2026 04h13 UTC: na prancha só a tabela geral; a tabela e o resumo de cada detalhe não saem
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo.modelo.pranchas import CriteriosPranchas
    from estructo_ui.janelas.sapata import dados_iniciais
    projeto, ed, folha, hist = _projeto()
    doc = sd.novo(dados_iniciais())
    assert any(o.tabela is not None for o in doc.objetos)
    hist.executar(fl.documento_no_projeto(ed, doc))
    hist.executar(fl.inserir_vista(ed, folha.id, doc.id))
    dxf = sf.dxf_da_folha(projeto, ed, folha)
    bloco = dxf.blocks.get(dxf.modelspace().query("INSERT")[0].dxf.name)
    assert not any(e.dxftype() == "TEXT" and e.dxf.text == "RESUMO DE AÇO" for e in bloco)
    na_folha = [t.dxf.text for t in dxf.modelspace().query("TEXT")]
    assert na_folha.count("RESUMO DE AÇO") == 1                   # a tabela geral da folha
    notas = {n.numero for n in doc.niveis if n.nome == "Notas"}                 # pedido de 14/11/2026: sem as notas
    assert fl.na_folha(doc).objetos == [o for o in doc.objetos if o.tabela is None and o.nivel not in notas]
    assert notas and any(o.nivel in notas for o in doc.objetos)
    assert fl.na_folha(doc, CriteriosPranchas(notas_dos_detalhes=True)).objetos == [o for o in doc.objetos if o.tabela is None]
    assert fl.na_folha(doc, CriteriosPranchas(relacao_por_elemento=True, notas_dos_detalhes=True)) is doc


def _folha_com_sapata(criterios=None):
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo_ui.janelas.sapata import dados_iniciais
    projeto, ed, folha, hist = _projeto()
    doc = sd.novo(dados_iniciais())
    hist.executar(fl.documento_no_projeto(ed, doc))
    hist.executar(fl.inserir_vista(ed, folha.id, doc.id, criterios=criterios))
    return projeto, ed, folha, doc


def test_ferro_na_camada_ferro_cor_160_e_hachura_do_pilar():
    """Pedidos de 14/11/2026 04h27 UTC: barras na camada FERRO, cor 160 (ACI); hachura do pilar ACI 253 com o
    contorno preto (ACI 7); os textos dos ferros ficam no nível deles. Tudo nos critérios."""
    from estructo.modelo.pranchas import CriteriosPranchas
    projeto, ed, folha, doc = _folha_com_sapata()
    # com as camadas por nível (N2xx); o padrão do escritório (P.7m3) está em test_camadas_escritorio_p7m3
    por_nivel = CriteriosPranchas(camadas_do_escritorio=False)
    dxf = sf.dxf_da_folha(projeto, ed, folha, por_nivel)
    assert dxf.layers.get("FERRO").dxf.color == 160
    bloco = list(dxf.blocks.get(dxf.modelspace().query("INSERT")[0].dxf.name))
    no_ferro = [e for e in bloco if e.dxf.layer == "FERRO"]
    assert no_ferro and all(e.dxftype() not in ("TEXT", "MTEXT") for e in no_ferro)
    assert all(e.dxf.get("color", 256) == 256 for e in no_ferro)            # a cor vem da camada
    # nada de barra fora da FERRO; a linha da faixa fica na camada «<nível> - faixa», preta (pedido de 15/11/2026)
    assert not any(e.dxf.layer.startswith(("N220", "N239", "N224")) and e.dxftype() not in ("TEXT", "MTEXT")
                   and not e.dxf.layer.endswith(" - faixa") for e in bloco)
    assert all(e.dxf.color == 7 for e in bloco if e.dxf.layer.endswith(" - faixa"))
    pilar = [e for e in bloco if e.dxf.layer.startswith("N254")]
    hachuras = [e for e in pilar if e.dxftype() == "HATCH"]
    # pedido de 15/11/2026 01h36 Cuiabá: hachura mais clara, ACI 9 como a camada HACHURA da referência 004 (era 253)
    assert hachuras and all(h.dxf.color == 9 and not h.dxf.hasattr("true_color") for h in hachuras)
    assert all(e.dxf.color == 7 for e in pilar if e.dxftype() == "LWPOLYLINE")
    c = CriteriosPranchas(camada_ferro="ARMADURA", cor_ferro=5, cor_hachura_pilar=252, camadas_do_escritorio=False)
    dxf2 = sf.dxf_da_folha(projeto, ed, folha, c)
    assert dxf2.layers.get("ARMADURA").dxf.color == 5
    bloco2 = list(dxf2.blocks.get(dxf2.modelspace().query("INSERT")[0].dxf.name))
    assert any(e.dxf.layer == "ARMADURA" for e in bloco2)
    assert all(h.dxf.color == 252 for h in bloco2 if h.dxftype() == "HATCH" and h.dxf.layer.startswith("N254"))


def test_pdf_so_ferro_e_hachura_do_pilar_em_cor(tmp_path):
    """No PDF o resto sai em preto; as barras em ACI 160 (paleta do ezdxf) e a hachura do pilar no cinza da referência
    006, RGB (235, 242, 242) (pedido de 15/11/2026 01h36 Cuiabá; antes ACI 253)."""
    from ezdxf.colors import DXF_DEFAULT_COLORS, int2rgb
    projeto, ed, folha, _ = _folha_com_sapata()
    sf.exportar_pdf(projeto, ed, folha, tmp_path / "f.pdf")
    corpo = _conteudo_pdf(tmp_path / "f.pdf")

    def rg(aci):
        r, g, b = int2rgb(DXF_DEFAULT_COLORS[aci])
        return f"{r / 255:.6g} {g / 255:.6g} {b / 255:.6g}".encode()
    cores = set(re.findall(rb"([\d.]+ [\d.]+ [\d.]+) RG", corpo))
    assert any(_mesma(c, rg(160)) for c in cores)
    pilar = f"{235 / 255:.6g} {242 / 255:.6g} {242 / 255:.6g}".encode()
    assert any(_mesma(c, pilar) for c in set(re.findall(rb"([\d.]+ [\d.]+ [\d.]+) rg", corpo)))
    faixa = f"{169 / 255:.6g} {169 / 255:.6g} {169 / 255:.6g}".encode()     # P.7m5: a faixa do carimbo, cinza
    outras = [c for c in cores if not (_mesma(c, rg(160)) or _mesma(c, pilar) or _mesma(c, faixa))]
    assert all(_mesma(c, b"0 0 0") for c in outras)


def _fluxo(bruto: bytes) -> bytes | None:
    import base64
    import zlib
    texto = bruto.strip()
    if not texto.endswith(b"~>"):       # EM.30: a página sai só com Flate; o arquivo da fonte embutida (M.8) também
        try:
            fluxo = zlib.decompressobj().decompress(bruto)
        except zlib.error:
            return None
        return None if fluxo[:4] == b"\x00\x01\x00\x00" else fluxo
    try:
        return zlib.decompress(base64.a85decode(texto[:-2]))
    except (ValueError, zlib.error):
        return None


def _mapas_das_fontes(pdf: bytes) -> dict[bytes, dict[int, str]]:
    """M.8 (fonte TrueType embutida): {nome do recurso (/F2+0): {código: caractere}} pelos ToUnicode do reportlab."""
    import zlib
    fluxos = {m.group(1): m.group(2) for m in re.finditer(rb"(\d+) 0 obj\s*<<(?:(?!endobj).)*?>>\s*stream\r?\n(.*?)endstream", pdf, re.DOTALL)}
    mapas = {}
    for m in re.finditer(rb"/Name /(\S+) /Subtype /TrueType.*?/ToUnicode (\d+) 0 R", pdf, re.DOTALL):
        try:                                      # o ToUnicode do reportlab vem só com Flate
            cmap = zlib.decompress(fluxos.get(m.group(2), b"").strip())
        except zlib.error:
            cmap = b""
        mapa = {}
        for bloco in re.findall(rb"beginbfchar(.*?)endbfchar", cmap, re.DOTALL):
            for cod, uni in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", bloco):
                mapa[int(cod, 16)] = bytes.fromhex(uni.decode()).decode("utf-16-be")
        for bloco in re.findall(rb"beginbfrange(.*?)endbfrange", cmap, re.DOTALL):
            for a, b, uni in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", bloco):
                for k in range(int(a, 16), int(b, 16) + 1):
                    mapa[k] = chr(int(uni, 16) + k - int(a, 16))
        mapas[m.group(1)] = mapa
    return mapas


def _literal(s: bytes) -> bytes:
    """Os bytes de uma string literal do PDF (escapes \\ooo, \\(, \\), \\\\)."""
    return re.sub(rb"\\([0-7]{1,3}|.)", lambda m: bytes([int(m.group(1), 8)]) if m.group(1)[:1].isdigit()
                  else m.group(1), s)


def _conteudo_pdf(caminho) -> bytes:
    """Os fluxos de conteúdo do reportlab (ASCII85 + Flate) decodificados. Com a fonte TrueType embutida (M.8), o texto
    de cada string volta aos caracteres pelo ToUnicode da fonte e sai em cp1252 (o que não cabe vira «?»)."""
    pdf = caminho.read_bytes()
    mapas = _mapas_das_fontes(pdf)
    saida = b""
    for bruto in re.findall(rb"stream\r?\n(.*?)endstream", pdf, re.DOTALL):
        texto = _fluxo(bruto)
        if texto is None or b"BT" not in texto and b"cm" not in texto:
            continue
        if not mapas:
            saida += texto
            continue
        fonte = [None]

        def troca(m, fonte=fonte):
            if m.group(1) is not None:
                fonte[0] = m.group(1)
                return m.group(0)
            mapa = mapas.get(fonte[0])
            if mapa is None:
                return m.group(0)
            cars = "".join(mapa.get(c, chr(c)) for c in _literal(m.group(2)))
            return b"(" + cars.encode("cp1252", errors="replace") + b")"
        saida += re.sub(rb"/(\S+) [\d.]+ Tf|\(((?:\\.|[^\\)])*)\)", troca, texto, flags=re.DOTALL)
    return saida


def _mesma(a: bytes, b: bytes) -> bool:
    return all(abs(float(x) - float(y)) < 2e-3 for x, y in zip(a.split(), b.split()))
