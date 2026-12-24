"""Leitor das RPUs do EAGLPRO (``RPU-<nnnn>.DAT`` + ``FOR<nnnn>.RPP``) com arquivos sintéticos.

Os arquivos são montados aqui, campo a campo, pelo formato de ``docs/inventario/TQS-RPU-DAT.md`` (nenhuma saída do TQS
no repositório). O oráculo é o próprio conteúdo gravado: o leitor tem de devolver o que o escritor pôs, achar o registro
vivo pelo índice e não pelo último gravado, e recusar arquivos incoerentes.
"""
from __future__ import annotations

import struct

import pytest

from estructo.tqs.rpu_dat import (MAGICO, NUM_VETORES, V_EXCENTRICIDADE, V_P0, V_PINF, V_X, ErroRPU, ler_auxiliar,
                                  ler_pavimento, ler_registro, ler_rpp, registros, rpus_vivas)

_CAB_ARQUIVO = 1028  # o TQS começa o 1.º registro em 1028 (cabeçalho do arquivo antes)
_TAM_REG = 724


def _registro(posicao: int, numero: int, *, npts: int, bloco: int | None = None, cabos=2, cordoalhas=4,
              forca=96.12, lado=-1, direcao=1, largura=124.77, comprimento=1304.0, folga=0) -> tuple[bytes, bytes]:
    """Devolve (cabeçalho de 724 bytes, bloco do perfil) do registro que começa em ``posicao``."""
    cab = bytearray(_TAM_REG)
    struct.pack_into("<2i", cab, 0, MAGICO, posicao - 4)
    struct.pack_into("<2i", cab, 8, numero, 501)
    struct.pack_into("<i", cab, 28, direcao)
    x0, y0 = 1816.28, 4749.94
    struct.pack_into("<8d", cab, 32, x0 + largura, y0, x0 + largura, y0 + comprimento, x0, y0 + comprimento, x0, y0)
    struct.pack_into("<3d", cab, 96, comprimento, largura, 22.0)
    tam = NUM_VETORES * 8 * npts + folga
    struct.pack_into("<4i", cab, 144, posicao + _TAM_REG if bloco is None else bloco, tam, 0, npts)
    struct.pack_into("<d", cab, 164, forca)
    struct.pack_into("<i", cab, 180, cordoalhas)
    struct.pack_into("<i", cab, 188, cabos)
    struct.pack_into("<i", cab, 240, lado)
    vet = []
    for k in range(NUM_VETORES):
        for j in range(npts):
            if k == V_X:
                vet.append(50.0 * j)
            elif k == V_EXCENTRICIDADE:
                vet.append(-1.5 * j + numero)
            elif k == V_P0:
                vet.append(55.0 - 0.1 * j)
            elif k == V_PINF:
                vet.append(49.0 - 0.1 * j)
            else:
                vet.append(1000.0 * k + j)
    return bytes(cab), struct.pack(f"<{len(vet)}d", *vet) + bytes(folga)


def _dat(regs: list[tuple[int, dict]]) -> tuple[bytes, list[int]]:
    """Grava os registros em sequência (cabeçalho + bloco contíguos); devolve os bytes e a posição de cada um."""
    buf = bytearray(_CAB_ARQUIVO)
    pos = []
    for numero, kw in regs:
        p = len(buf)
        cab, bloco = _registro(p, numero, **kw)
        buf += cab + bloco
        pos.append(p)
    return bytes(buf), pos


def _rpp(entradas: list[dict], poligonos=(), linhas=()) -> bytes:
    out = bytearray(struct.pack("<didi", 8.23, len(entradas), 8.23, len(poligonos)))
    for pts, tipo, marca in poligonos:
        out += struct.pack("<3i", len(pts), tipo, marca)
        out += struct.pack(f"<{2 * len(pts)}d", *[v for p in pts for v in p])
        out += struct.pack("<4idii", 0, 0, 0, 0, 1.0, 0, 0)
    for e in entradas:
        eixo, extra = e["eixo"], e.get("extra", [])
        out += struct.pack("<2i", e["direcao"], len(eixo))
        out += struct.pack(f"<{2 * len(eixo)}d", *[v for p in eixo for v in p])
        out += struct.pack("<2d", e["largura"], 0.0)
        out += struct.pack("<4i", 1, int(e.get("apagada", False)), e["ponteiro"], len(extra))
        out += struct.pack(f"<{2 * len(extra)}d", *[v for p in extra for v in p])
        regioes = e.get("regioes", [0.0] * len(poligonos))
        out += struct.pack(f"<{len(regioes)}d", *regioes)
        out += struct.pack("<i", 0)
    out += struct.pack("<i", len(linhas))
    for _, (a, b) in linhas:
        out += struct.pack("<i4d", 0, *a, *b)
    out += struct.pack(f"<{len(linhas)}i", *[d for d, _ in linhas])
    return bytes(out)


def test_registro_le_campos_e_vetores_gravados():
    dat, (p,) = _dat([(7, dict(npts=5, cabos=10, cordoalhas=2, forca=240.3, lado=1, direcao=2))])
    r = ler_registro(dat, p)
    assert (r.numero, r.laje, r.direcao, r.num_cabos, r.cordoalhas_por_cabo, r.lado_ativo) == (7, 501, 2, 10, 2, 1)
    assert r.forca_total == pytest.approx(240.3)
    assert (r.comprimento, r.largura, r.altura) == pytest.approx((1304.0, 124.77, 22.0))
    assert r.num_pontos == 5
    assert r.x == pytest.approx((0.0, 50.0, 100.0, 150.0, 200.0))
    assert r.excentricidade == pytest.approx((7.0, 5.5, 4.0, 2.5, 1.0))
    assert r.p0[0] == pytest.approx(55.0) and r.p_infinito[-1] == pytest.approx(48.6)
    assert r.vetor(2) == pytest.approx((2000.0, 2001.0, 2002.0, 2003.0, 2004.0))  # vetor a vetor, passo = npts
    assert len(r.cantos) == 4 and r.cantos[1][1] - r.cantos[0][1] == pytest.approx(1304.0)


def test_bloco_com_espaco_sobrando_usa_passo_npts():
    """Uma RPU que perdeu pontos numa edição reaproveita o bloco antigo, maior (visto na OBRA-4)."""
    dat, (p,) = _dat([(33, dict(npts=4, folga=NUM_VETORES * 8))])
    r = ler_registro(dat, p)
    assert r.num_pontos == 4 and r.vetor(2) == pytest.approx((2000.0, 2001.0, 2002.0, 2003.0))


def test_vivo_e_o_do_indice_e_nao_o_ultimo_gravado():
    # RPU 1 gravada duas vezes; o índice aponta a PRIMEIRA. RPU 2 tem registro mas está apagada. RPU 3 sem registro.
    dat, pos = _dat([(1, dict(npts=3)), (2, dict(npts=3)), (1, dict(npts=4))])
    idx = ler_rpp(_rpp([
        dict(direcao=1, eixo=[(0, 0), (0, 100)], largura=120.0, ponteiro=pos[0] - 4),
        dict(direcao=2, eixo=[(0, 0), (100, 0)], largura=80.0, ponteiro=pos[1] - 4, apagada=True),
        dict(direcao=2, eixo=[(0, 0), (90, 0)], largura=60.0, ponteiro=-1, apagada=True),
    ]))
    assert [e.numero for e in idx.rpus] == [1, 2, 3]
    assert idx.rpus[1].posicao_registro is None and idx.rpus[2].posicao_registro is None
    vivas = rpus_vivas(dat, idx)
    assert [(r.numero, r.posicao, r.num_pontos) for r in vivas] == [(1, pos[0], 3)]
    assert [r.numero for r in registros(dat)] == [1, 2, 1]


def test_indice_com_poligonos_desvios_e_linhas():
    dat, pos = _dat([(1, dict(npts=3))])
    eixo = [(10.0, 20.0), (300.0, 20.0), (500.0, 80.0)]
    rpp = _rpp([dict(direcao=1, eixo=eixo, largura=127.27, ponteiro=pos[0] - 4, extra=[(15.0, 25.0)],
                     regioes=[0.0, 1.0])],
               poligonos=[([(0, 0), (1, 0), (1, 1)], 2, 0), ([(5, 5), (6, 5), (6, 6), (5, 6)], 2, 1)],
               linhas=[(1, ((0.0, 1.0), (2.0, 1.0))), (2, ((3.0, 0.0), (3.0, 4.0)))])
    idx = ler_rpp(rpp)
    assert [len(p.pontos) for p in idx.poligonos] == [3, 4] and idx.poligonos[1].marca == 1
    e = idx.rpus[0]
    assert e.eixo == tuple(eixo) and e.largura == pytest.approx(127.27) and e.pontos_extra == ((15.0, 25.0),)
    assert e.nas_regioes == (0.0, 1.0)
    assert idx.linhas == ((1, ((0.0, 1.0), (2.0, 1.0))), (2, ((3.0, 0.0), (3.0, 4.0))))


def test_indice_que_aponta_registro_de_outra_rpu_e_recusado():
    dat, pos = _dat([(5, dict(npts=3))])
    idx = ler_rpp(_rpp([dict(direcao=1, eixo=[(0, 0), (0, 1)], largura=1.0, ponteiro=pos[0] - 4)]))
    with pytest.raises(ErroRPU, match="RPU 1 para um registro da RPU 5"):
        rpus_vivas(dat, idx)


def test_arquivos_corrompidos_sao_recusados():
    dat, (p,) = _dat([(1, dict(npts=3))])
    with pytest.raises(ErroRPU, match="não abre"):
        ler_registro(dat, p + 4)
    with pytest.raises(ErroRPU, match="bloco do perfil"):
        ler_registro(dat[:-8], p)
    with pytest.raises(ErroRPU, match="fim inesperado"):
        ler_rpp(_rpp([dict(direcao=1, eixo=[(0, 0), (0, 1)], largura=1.0, ponteiro=p - 4)])[:-6])
    with pytest.raises(ErroRPU, match="múltiplo de 8"):
        ler_auxiliar(b"\0" * 12)


def test_auxiliar_e_pavimento_pela_pasta(tmp_path):
    dat, pos = _dat([(1, dict(npts=3)), (2, dict(npts=2))])
    (tmp_path / "RPU-0006.DAT").write_bytes(dat)
    (tmp_path / "FOR0006.RPP").write_bytes(_rpp([
        dict(direcao=1, eixo=[(0, 0), (0, 150)], largura=120.0, ponteiro=pos[0] - 4),
        dict(direcao=2, eixo=[(0, 0), (100, 0)], largura=80.0, ponteiro=pos[1] - 4),
    ]))
    idx, vivas = ler_pavimento(tmp_path)
    assert [r.numero for r in vivas] == [1, 2] and sum(r.num_pontos for r in vivas) == 5
    primeiro, resto = ler_auxiliar(struct.pack("<3d", 15.0, 11.0, 11.0))
    assert primeiro == 15.0 and resto == (11.0, 11.0)


# --- VI.10d2b: as RPUs entram no pavimento importado -----------------------------------------------------------------

def test_importar_rpus_no_pavimento(tmp_path):
    from types import SimpleNamespace

    from estructo.tqs.importar_rpus import importar_rpus
    from estructo.tqs.rpu_dat import V_YCG

    dat, pos = _dat([(1, dict(npts=3, cabos=2, cordoalhas=4, lado=1)), (2, dict(npts=3))])
    (tmp_path / "RPU-0006.DAT").write_bytes(dat)
    (tmp_path / "FOR0006.RPP").write_bytes(_rpp([
        dict(direcao=2, eixo=[(100.0, 200.0), (100.0, 500.0)], largura=150.0, ponteiro=pos[0] - 4),
        dict(direcao=1, eixo=[(0, 0), (100, 0)], largura=80.0, ponteiro=pos[1] - 4, apagada=True),
    ]))
    pav = SimpleNamespace(id="p", nome="Tipo", rpus=[], rtes=[], cabos_laje=[], protendido=False)
    avisos = importar_rpus(SimpleNamespace(pavimentos=[pav]), {"p": tmp_path})
    assert len(pav.rpus) == 1 and "1 RPU(s) e 0 RTE(s) do TQS" in avisos[0]
    r = pav.rpus[0]
    assert r.nome == "RPU 1" and r.direcao == "Secundária" and r.alinhamento == "Central"
    assert r.pontos == [(1.0, 2.0), (1.0, 5.0)] and r.largura == pytest.approx(1.5)
    assert (r.numero_cabos, r.cordoalhas_por_cabo, r.ancoragem) == (2, 4, "Ativa à esquerda")
    # z = CG (vetor 40 do sintético: 40000 + j) + excentricidade (1 − 1,5 j) + altura máxima − altura do ponto (vetor 36
    # do sintético: 36000 + j, máxima 36002 → 2 − j; D-1665) = 40003 − 1,5 j; θ pela diferença central:
    # atan((40000 − 40003)/100) = −1,7184°
    assert V_YCG == 40
    assert [p[:2] for p in r.perfil] == [(0.0, 40003.0), (50.0, 40001.5), (100.0, 40000.0)]
    assert r.perfil[1][2] == pytest.approx(-1.7184, abs=1e-3)
    assert not pav.protendido and pav.cabos_laje == []   # cabos pelo «Gerar todos» do editor, depois do global


def test_importar_rpus_ilegivel_avisa_e_segue(tmp_path):
    from types import SimpleNamespace

    from estructo.tqs.importar_rpus import importar_rpus

    (tmp_path / "RPU-0006.DAT").write_bytes(b"\0" * 2000)
    (tmp_path / "FOR0006.RPP").write_bytes(b"\0" * 7)
    pav = SimpleNamespace(id="p", nome="Tipo", rpus=[], rtes=[], cabos_laje=[], protendido=False)
    avisos = importar_rpus(SimpleNamespace(pavimentos=[pav]), {"p": tmp_path})
    assert pav.rpus == [] and "não lidas" in avisos[0]


@pytest.mark.parametrize("antigo", ["vazio", "com RPUs"])
def test_importar_rpus_da_planta_que_mudou_de_numero(tmp_path, antigo):
    """D-2970 (OBRA-7: 5 das 8 plantas protendidas): o arquivo do número antigo fica na pasta; vale o da grelha."""
    from types import SimpleNamespace

    from estructo.tqs.importar_rpus import importar_rpus

    def gravar(numero, npts, cabos):
        dat, pos = _dat([(1, dict(npts=npts, cabos=cabos))])
        (tmp_path / f"RPU-{numero:04d}.DAT").write_bytes(dat)
        (tmp_path / f"FOR{numero:04d}.RPP").write_bytes(
            _rpp([dict(direcao=1, eixo=[(0, 0), (0, 300)], largura=150.0, ponteiro=pos[0] - 4)]))

    gravar(7, 3, 5)
    (tmp_path / "FOR0007M.GRE").write_bytes(b"ENGAST\n")
    gravar(8, 3, 9) if antigo == "com RPUs" else (tmp_path / "RPU-0006.DAT").write_bytes(b"")
    pav = SimpleNamespace(id="p", nome="Tipo", rpus=[], rtes=[], cabos_laje=[], protendido=False)
    avisos = importar_rpus(SimpleNamespace(pavimentos=[pav]), {"p": tmp_path})
    assert [r.numero_cabos for r in pav.rpus] == [5] and "RPU-0007.DAT" in avisos[0]


def test_so_arquivo_vazio_e_pavimento_sem_rpu(tmp_path):
    from types import SimpleNamespace

    from estructo.tqs.importar_rpus import importar_rpus
    (tmp_path / "RPU-0011.DAT").write_bytes(b"")
    pav = SimpleNamespace(id="p", nome="Telhado", rpus=[], rtes=[], cabos_laje=[], protendido=False)
    assert importar_rpus(SimpleNamespace(pavimentos=[pav]), {"p": tmp_path}) == [] and pav.rpus == []


def test_importar_rtes_com_a_divisao_de_esforcos(tmp_path):
    """VI.10d2c (Eng. Rodrigo, 07/12: as RTE definem a parcela dos esforços de cada RPU): a fração gravada por RPU para
    cada polígono vira a divisão em %; RTE apagada (marca 1) e RTE só com RPU apagada não entram."""
    from types import SimpleNamespace

    from estructo.modelo.protensao_lajes import consistencia
    from estructo.tqs.importar_rpus import importar_rpus

    dat, pos = _dat([(1, dict(npts=3)), (2, dict(npts=3)), (3, dict(npts=3))])
    (tmp_path / "RPU-0006.DAT").write_bytes(dat)
    quadrado = [(0.0, 0.0), (1000.0, 0.0), (1000.0, 1000.0), (0.0, 1000.0)]
    (tmp_path / "FOR0006.RPP").write_bytes(_rpp([
        dict(direcao=1, eixo=[(100.0, 200.0), (900.0, 200.0)], largura=150.0, ponteiro=pos[0] - 4,
             regioes=[0.6, 1.0, 0.0]),
        dict(direcao=1, eixo=[(100.0, 600.0), (900.0, 600.0)], largura=150.0, ponteiro=pos[1] - 4,
             regioes=[0.4, 0.0, 0.0]),
        dict(direcao=1, eixo=[(100.0, 800.0), (900.0, 800.0)], largura=150.0, ponteiro=pos[2] - 4, apagada=True,
             regioes=[0.0, 0.0, 1.0]),
    ], poligonos=[(quadrado + [quadrado[0]], 2, 0), (quadrado, 2, 1), (quadrado, 2, 0)]))
    pav = SimpleNamespace(id="p", nome="Tipo", rpus=[], rtes=[], cabos_laje=[], lajes=[], protendido=False)
    avisos = importar_rpus(SimpleNamespace(pavimentos=[pav]), {"p": tmp_path})
    assert [r.nome for r in pav.rpus] == ["RPU 1", "RPU 2"]
    assert len(pav.rtes) == 1
    t = pav.rtes[0]
    assert t.nome == "RTE 1" and len(t.contorno) == 4 and t.contorno[2] == (10.0, 10.0) and t.angulo_projecao == 0.0
    assert t.divisao == {pav.rpus[0].id: pytest.approx(60.0), pav.rpus[1].id: pytest.approx(40.0)}
    assert any("RTE 3 do TQS sem RPU viva" in a for a in avisos)
    assert "2 RPU(s) e 1 RTE(s)" in avisos[-1]
    assert not [p for p in consistencia(pav) if p[0] == "erro" and "RTE" in p[2]]


# --- VI.10d4: lado da ponta ativa (D-1268, substitui a hipótese da D-1261) ---------------------------------------------

@pytest.mark.parametrize("lado, ancoragem", [(-1, "Ativa à direita"), (1, "Ativa à esquerda")])
def test_lado_da_ponta_ativa(lado, ancoragem):
    """Oráculo (D-1268, conferido à mão na listagem de perdas do TQS, 32 RPUs de uma planta da OBRA-4): com −1 no
    cabeçalho, a acomodação começa no ÚLTIMO ponto do perfil (linha «b) n 50,000 0,210»: 50 cm de reto com perda
    k·Pi = 0,0035 × 60 = 0,210 tf/m), os ângulos «PTO1» crescem do penúltimo ponto para o primeiro e o atrito
    Pi·e^−(μΣα + k·(L − x)) reproduz o P0 da listagem a 0,01 tf fora do alcance da acomodação; nas pranchas de cabos,
    8 de 8 RPUs com as duas ancoragens reconhecíveis têm a passiva no início do eixo e a ativa no fim. O P0 maior em
    x = 0 (que levou à hipótese antiga) é o cabo curto, em que a acomodação passa do comprimento e espelha o atrito."""
    from estructo.tqs.importar_rpus import rpu_do_tqs
    from estructo.tqs.rpu_dat import ler_rpp, rpus_vivas

    dat, pos = _dat([(1, dict(npts=3, lado=lado))])
    indice = ler_rpp(_rpp([dict(direcao=1, eixo=[(0.0, 0.0), (100.0, 0.0)], largura=80.0, ponteiro=pos[0] - 4)]))
    (reg,) = rpus_vivas(dat, indice)
    assert rpu_do_tqs(indice.rpus[0], reg).ancoragem == ancoragem


# --- VI.10d5c: seção T e Mcab gravados (D-1512) -------------------------------------------------------------------
def _reg_com(vetores: dict[int, list[float]], npts: int):
    """RegistroRPU com os vetores dados (os outros zerados)."""
    from estructo.tqs.rpu_dat import RegistroRPU
    vs = tuple(tuple(vetores.get(k, [0.0] * npts)) for k in range(NUM_VETORES))
    return RegistroRPU(0, 1, 501, 1, ((0, 0),) * 4, 1000.0, 100.0, 20.0, 4, 1, 10.0, -1, vs)


def test_secao_t_mesa_e_nervuras_a_mao():
    """Mesa 175 × 12 cm no topo, nervuras somando 42 cm com 22 − 12 = 10 cm embaixo (cm):
    A1 = 175·12 = 2100 (y = 10 + 6 = 16), A2 = 42·10 = 420 (y = 5) → A = 2520, yc = (2100·16 + 420·5)/2520 = 14,1667;
    I = 175·12³/12 + 2100·(16 − 14,1667)² + 42·10³/12 + 420·(5 − 14,1667)²
      = 25 200 + 7 058,3 + 3 500 + 35 291,7 = 71 050 cm⁴. Maciça (nervuras 0): 100 × 20 → A 2000, yc 10, I 66 666,7."""
    from estructo.tqs.rpu_dat import secao_t
    a, yc, i = secao_t(22.0, 175.0, 42.0, 12.0)
    assert a == pytest.approx(2520.0) and yc == pytest.approx(14.16667, abs=1e-4) and i == pytest.approx(71050.0, abs=1)
    assert secao_t(20.0, 100.0, 0.0, 0.0) == pytest.approx((2000.0, 10.0, 66666.667), abs=1e-3)


def test_mcab_por_metro_pelo_nucleo_do_lado_oposto_ao_cabo():
    """Mcab por metro como o EAGLPRO grava (sinal do TQS), à mão:
    maciça 100 × 20: k = I/(A·10) = 3,333 cm. P = 10 tf, b = 1 m:
      e = +5 cm → 10·(0,05 + 0,03333)/1 = +0,8333 tf·m/m; e = −5 → 10·(−0,05 − 0,03333) = −0,8333; e = 0 → −0,3333.
    T do teste anterior (b = 1,75 m), P = 50 tf: k_inf = I/(A·(h − yc)) = 71 050/(2520·7,8333) = 3,5993 cm,
      k_sup = I/(A·yc) = 71 050/(2520·14,1667) = 1,9902 cm;
      e = +3 → 50·(0,03 + 0,035993)/1,75 = 1,8855; e = −4 → 50·(−0,04 − 0,019902)/1,75 = −1,7115."""
    from estructo.tqs.rpu_dat import V_ALTURA, V_LARGURA, V_MESA, V_NERVURAS, mcab_por_metro
    r = _reg_com({V_X: [0, 1, 2], V_EXCENTRICIDADE: [5.0, -5.0, 0.0], V_PINF: [10.0] * 3, V_ALTURA: [20.0] * 3,
                  V_LARGURA: [100.0] * 3}, 3)
    assert mcab_por_metro(r) == pytest.approx((0.83333, -0.83333, -0.33333), abs=1e-4)
    t = _reg_com({V_X: [0, 1], V_EXCENTRICIDADE: [3.0, -4.0], V_P0: [50.0] * 2, V_ALTURA: [22.0] * 2,
                  V_LARGURA: [175.0] * 2, V_NERVURAS: [42.0] * 2, V_MESA: [12.0] * 2}, 2)
    assert mcab_por_metro(t, V_P0) == pytest.approx((1.8855, -1.7115), abs=2e-4)
