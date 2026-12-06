"""T.5 — leitura do DWG nativo do TQS com «Ferro Inteligente» (formato em docs/inventario/TQS-DWG-FERROS.md).

Arquivos sintéticos montados aqui (nenhum arquivo do TQS no repositório). Oráculo: os valores postos à mão em cada
campo, na disposição conferida nas vigas V1 e V8 do Mod-Padrão contra o desenho do TQS enviado pelo Eng. Rodrigo
(23/11/2026): V1 N1 2ø10 reto 620 + dobras 15 e 25 = C=660; V1 N4 30ø5 em duas faixas c/18; V8 N12 grampo 4x1 ø8.
"""

import struct

import pytest

from estructo.tqs.dwg_ferros import ErroDWGTQS, ler_dwg_tqs


def _reg(prox, tam):
    return struct.pack("<ii", prox, tam)


def _textos(base, pontos):
    """Lista de textos começando no deslocamento ``base`` do bloco."""
    fim = base + 12 + 44 * len(pontos)
    out = _reg(fim, 4) + struct.pack("<i", len(pontos))
    q = base + 12
    for x, y, h, ang in pontos:
        out += _reg(q + 44, 36) + struct.pack("<4d", x, y, h, ang) + b"\0" * 4
        q += 44
    return out


def _ferro(posicao, tipo, quantidade, mult, bitola, reto=0.0, dobras=(0.0, 0.0), baixo=False,
           secao=(0.0, 0.0), grampo=None, faixas=(), linhas=((0.0, 0.0),), variaveis=(), desl=0, esp=0.0,
           angulo=0.0, faixas_xy=(), tam_faixa=156):
    b = bytearray(0x1BC + desl)
    struct.pack_into("<i", b, 0x48, 2)
    struct.pack_into("<i", b, 0x4C, 99)  # ordem de criação, não é a posição
    struct.pack_into("<iiii", b, 0x50, tipo, posicao, quantidade, mult)
    struct.pack_into("<d", b, 0x60, bitola)
    struct.pack_into("<d", b, 0x68, esp)
    struct.pack_into("<i", b, 0x90, 1 if baixo else 0)
    struct.pack_into("<3d", b, 0x94, reto, dobras[0], 0.0)
    struct.pack_into("<d", b, 0xA4, dobras[1])
    struct.pack_into("<d", b, 0x120, secao[0])
    struct.pack_into("<d", b, 0x128, secao[1])
    if grampo:
        struct.pack_into("<i", b, 0x178, 1)
        struct.pack_into("<d", b, 0x17C, grampo[0])
        struct.pack_into("<d", b, 0x184, grampo[1])
    struct.pack_into("<ii", b, 0x1A8 + desl, 0x1B4 + desl, 4)   # desl: texto próprio do ferro antes (ARN0003V N6)
    struct.pack_into("<i", b, 0x1B8 + desl, len(variaveis))
    b = b[:0x1BC + desl] + b"".join(struct.pack("<d", c) for c in variaveis)
    todas = [(x1, y, x2, y, e) for x1, x2, y, e in faixas] + list(faixas_xy)
    b += struct.pack("<i", len(todas))
    for x1, y1, x2, y2, e in todas:
        q = len(b)
        corpo = struct.pack("<6d", x1, y1, x2, y2, x1, y1 + 26)
        corpo += _textos(q + 8 + 48, [(x1 + 99, y1 + 28, 0.2, 0.0)])
        corpo += b"\0" * (0x134 - 8 - len(corpo))
        corpo += struct.pack("<d", e) + b"\0" * 0x80          # 0x88 antes do fim, como no DWG do TQS
        if tam_faixa == 160:
            corpo += struct.pack("<i", 0)                       # V26: int32 = 0 a mais no fim (0x8C antes do fim)
        b += _reg(q + 8 + len(corpo), tam_faixa) + corpo
    b += struct.pack("<i", len(linhas))
    for x, y in linhas:
        q = len(b)
        b += _reg(q + 76, 68) + struct.pack("<5d", x, y, angulo, 0.0, 1.0) + b"\0" * 28
    b += b"\0" * 64
    return bytes(b)


def _dwg(ferros=(), extras=b""):
    ents = bytearray()
    for bloco in ferros:
        cab = bytearray(264)
        cab[0], cab[1] = 22, 0
        struct.pack_into("<H", cab, 2, 264)
        cab[8:14] = b"IPOFER"
        ents += cab + struct.pack("<i", len(bloco)) + bloco
    ents += extras
    inicio = 0x100
    d = bytearray(b"AC1006" + b"\0" * (inicio - 6))
    struct.pack_into("<ii", d, 0x14, inicio, inicio + len(ents))
    return bytes(d + ents + b"\0" * 16)


def _linha(x1, y1, x2, y2):
    return struct.pack("<BBHHH4d", 1, 4, 40, 0, 0, x1, y1, x2, y2)


def _texto(x, y, h, s):
    sb = s.encode("cp1252") + b"\0"
    return struct.pack("<BBHHH3dH", 7, 0, 34 + len(sb), 0, 0, x, y, h, len(sb)) + sb


def test_ferro_reto_com_dobras_como_o_n1_da_v1():
    f = _ferro(1, 0, 2, 1, 10.0, reto=620.0, dobras=(15.0, 25.0), baixo=True, linhas=((-22.5, 367.5), (-22.5, 516)))
    des = ler_dwg_tqs(_dwg([f]))
    (n1,) = des.ferros
    assert (n1.posicao, n1.tipo, n1.quantidade, n1.bitola) == (1, "reto", 2, 10.0)
    assert n1.comprimento_total == pytest.approx(660.0)  # 620 + 15 + 25, o C= do desenho do TQS
    assert n1.dobras_para_baixo
    assert n1.linhas[0].x == pytest.approx(-22.5) and n1.linhas[0].y == pytest.approx(367.5)
    assert len(n1.linhas) == 2


def test_estribo_em_duas_faixas_como_o_n4_da_v1():
    f = _ferro(4, 2, 30, 1, 5.0, secao=(14.0, 35.0), faixas=((25.0, 290.0, 536.5, 18.0), (304.0, 564.0, 536.5, 18.0)))
    (n4,) = ler_dwg_tqs(_dwg([f])).ferros
    assert (n4.tipo, n4.quantidade, n4.bitola) == ("estribo", 30, 5.0)
    assert (n4.estribo_b, n4.estribo_h) == (14.0, 35.0)
    assert [(a.x1, a.x2, a.espacamento) for a in n4.faixas] == [(25.0, 290.0, 18.0), (304.0, 564.0, 18.0)]
    assert n4.faixas[0].comprimento == pytest.approx(265.0)
    assert len(n4.faixas[0].textos) == 1


def test_grampo_como_o_n12_da_v8():
    f = _ferro(12, 3, 1, 4, 8.0, grampo=(63.0, 9.0), linhas=((-17.5, 361.64),))
    (n12,) = ler_dwg_tqs(_dwg([f])).ferros
    assert (n12.tipo, n12.multiplicador, n12.quantidade, n12.numero_de_barras) == ("grampo", 4, 1, 4)
    assert (n12.grampo_reto, n12.grampo_dobra) == (63.0, 9.0)


def test_entidades_comuns_e_ordem_pela_posicao():
    extras = _linha(0, 0, 100, 0) + _texto(10, 20, 7.5, "2 { 10")
    des = ler_dwg_tqs(_dwg([_ferro(3, 0, 2, 1, 10.0, reto=595.0), _ferro(1, 0, 2, 1, 10.0, reto=620.0)], extras))
    assert [f.posicao for f in des.ferros] == [1, 3]
    assert des.linhas[0].x2 == 100
    assert des.textos[0].texto == "2 ø 10"  # «{» é o ø na fonte do TQS


def test_ferro_de_laje_com_comprimento_variavel_e_texto_proprio():
    """Ferro da laje com bordas inclinadas (C=VAR): 3 comprimentos antes das faixas; espaçamento c/15 em 0x68; o
    registro de 0x1A8 andando 15 bytes quando o ferro tem texto próprio (ARN0003V N6 do Mod-Padrão)."""
    f = _ferro(4, 0, 5, 1, 6.3, reto=144.0, dobras=(6.0, 6.0), variaveis=(144.0, 120.0, 96.0), desl=15, esp=15.0,
               angulo=90.0, faixas_xy=((-700.0, 10.0, -640.0, 10.0, 0.0),), linhas=((-690.0, -20.0),))
    (n4,) = ler_dwg_tqs(_dwg([f])).ferros
    assert n4.comprimentos == (144.0, 120.0, 96.0)
    assert n4.espacamento == 15.0
    assert [(a.x1, a.y1, a.x2, a.y2) for a in n4.faixas] == [(-700.0, 10.0, -640.0, 10.0)]
    assert n4.linhas[0].angulo == 90.0 and n4.linhas[0].y == -20.0


def test_faixa_de_160_bytes_da_laje_do_tqs_v26_usa_o_espacamento_do_ferro():
    """TQS V26 (ARN0006 do EST-TESTE-VALIDACAO, 29/11/2026): na laje a faixa de 160 bytes tem 0 em «próximo − 0x8C»;
    o espaçamento do desenho é o do ferro (0x68). Oráculo do desenho do TQS: N1 33 ø8 c/15, faixa de 7,5 a 492,5."""
    f = _ferro(1, 0, 33, 1, 8.0, reto=386.0, esp=15.0, tam_faixa=160,
               faixas_xy=((492.5, 57.66, 7.5, 57.66, 0.0),), linhas=((0.0, 0.0),))
    des = ler_dwg_tqs(_dwg([f]))
    assert des.avisos == []
    (n1,) = des.ferros
    assert (n1.quantidade, n1.bitola, n1.comprimento_reto, n1.espacamento) == (33, 8.0, 386.0, 15.0)
    (fa,) = n1.faixas
    assert fa.comprimento == pytest.approx(485.0)
    assert fa.espacamento == 15.0  # não o 0 de «próximo − 0x88»
    assert len(fa.textos) == 1


def test_faixa_de_160_bytes_do_estribo_do_tqs_v26_usa_o_espacamento_da_faixa():
    """Estribo de viga do V26: 0x68 do ferro = 0 e o espaçamento de cada faixa em «próximo − 0x8C». Oráculo: V1 do
    EST-ENC-CANTOS no ESTRIB.LST do TQS (c/18, c/28, c/28), conferido pela ponte em 29/11/2026."""
    f = _ferro(4, 2, 40, 1, 5.0, secao=(14.0, 40.0), esp=0.0, tam_faixa=160,
               faixas=((25.0, 115.0, 536.5, 18.0), (115.0, 300.0, 536.5, 28.0), (320.0, 500.0, 536.5, 28.0)))
    des = ler_dwg_tqs(_dwg([f]))
    assert des.avisos == []
    (n4,) = des.ferros
    assert [a.espacamento for a in n4.faixas] == [18.0, 28.0, 28.0]
    assert n4.espacamento is None


def test_faixa_de_156_continua_lendo_o_espacamento_pelo_fim():
    f = _ferro(4, 2, 30, 1, 5.0, esp=99.0, faixas=((25.0, 290.0, 536.5, 18.0),))
    (n4,) = ler_dwg_tqs(_dwg([f])).ferros
    assert n4.faixas[0].espacamento == 18.0


def test_faixa_com_tamanho_desconhecido_vira_aviso():
    des = ler_dwg_tqs(_dwg([_ferro(1, 0, 3, 1, 8.0, tam_faixa=164, faixas_xy=((0.0, 0.0, 10.0, 0.0, 5.0),))]))
    assert des.ferros == [] and "tamanho 164" in des.avisos[0]


def test_arquivo_que_nao_e_dwg_do_tqs():
    with pytest.raises(ErroDWGTQS):
        ler_dwg_tqs(b"AC1015" + b"\0" * 100)


def test_ferro_corrompido_vira_aviso_e_nao_derruba_a_leitura():
    bom = _ferro(1, 2, 3, 1, 5.0, faixas=((0.0, 10.0, 0.0, 5.0),))
    ruim = bytearray(bom)
    struct.pack_into("<ii", ruim, 0x1C0, 5, 999)  # registro da faixa com tamanho errado
    des = ler_dwg_tqs(_dwg([bytes(ruim), _ferro(2, 0, 1, 1, 8.0, reto=100.0)]))
    assert [f.posicao for f in des.ferros] == [2]
    assert des.avisos and "não lido" in des.avisos[0]


def test_entidade_propria_com_o_bit_0x80_tem_prefixo_antes_do_bloco():
    """T.10f (Rangel V108 e FOR0003/0006/0007 do Ronaldo, conferido lendo os 4 desenhos até o fim exato da seção): com
    0x80 no 8º byte do cabeçalho da entidade própria, 16 bytes («02 00 10 00 dc 00 00 00 01 00 ff ff 00 00 00 00»)
    vêm antes do tamanho do bloco. Antes o tamanho lido era 0x00100002 e o desenho inteiro caía."""
    bloco = _ferro(1, 0, 2, 1, 10.0, reto=300.0)
    cab = bytearray(264)
    cab[0], cab[7] = 22, 0x80
    struct.pack_into("<H", cab, 2, 264)
    cab[8:14] = b"IPOFER"
    prefixo = bytes.fromhex("02001000dc0000000100ffff00000000")
    ents = bytes(cab) + prefixo + struct.pack("<i", len(bloco)) + bloco + _linha(0.0, 0.0, 1.0, 0.0)
    inicio = 0x100
    d = bytearray(b"AC1006" + b"\0" * (inicio - 6))
    struct.pack_into("<ii", d, 0x14, inicio, inicio + len(ents))
    des = ler_dwg_tqs(bytes(d) + ents + b"\0" * 16)
    assert [(f.posicao, f.comprimento_reto) for f in des.ferros] == [(1, 300.0)]
    assert len(des.linhas) == 1 and not des.avisos


def test_formas_dwg_pula_o_prefixo_da_entidade_propria():
    """T.10f (FOR0003/0006/0007 do Ronaldo): a leitura da fôrma (`formas_dwg.entidades_dwg`) pula o mesmo prefixo do
    bit 0x80; a linha depois da entidade própria é lida (antes: «bloco da entidade própria incompleto»)."""
    from estructo.tqs.formas_dwg import entidades_dwg
    bloco = _ferro(1, 0, 2, 1, 10.0, reto=300.0)
    cab = bytearray(264)
    cab[0], cab[7] = 22, 0x80
    struct.pack_into("<H", cab, 2, 264)
    cab[8:14] = b"IPOFER"
    prefixo = bytes.fromhex("02001000dc0000000100ffff00000000")
    ents = bytes(cab) + prefixo + struct.pack("<i", len(bloco)) + bloco + _linha(0.0, 0.0, 1.0, 0.0)
    inicio = 0x100
    d = bytearray(b"AC1006" + b"\0" * (inicio - 6))
    struct.pack_into("<ii", d, 0x14, inicio, inicio + len(ents))
    e = entidades_dwg(bytes(d) + ents + b"\0" * 16)
    assert [x.tipo for x in e] == ["LINE"]
