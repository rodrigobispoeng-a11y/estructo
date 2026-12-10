"""G.17a–c (pedido do Eng. Rodrigo, 16/11 e 05/12/2026): cotagem automática das plantas de fôrmas.

Oráculos à mão no edifício-exemplo (tools/exemplo_3d.py, sem eixos de locação):
- centros dos pilares em x = 0; 4,5; 9,5; 14 e em y = 0; 5; 10,5;
- fileira de baixo (y = 0): cantos 20×40 sem giro (x ±0,10), fachadas 20×50 giradas 90° (x ±0,25);
- coluna da esquerda (x = 0): cantos 20×40 (y ±0,20) e P5 20×50 sem giro (y ±0,25);
- abertura A1 do Térreo: (6,0; 6,5) a (7,0; 7,5).
Na escala 1:50 (0,05 m por mm de papel) a 1ª linha fica 12 mm abaixo/à esquerda da planta (0,60 m) e as seguintes a
cada 7 mm (0,35 m)."""
import pytest

from estructo.desenho import cotagem_automatica as ca
from estructo.desenho import cotas as ct
from estructo.modelo import Projeto
from estructo.modelo import comandos as cm

M = 0.05      # 1:50


@pytest.fixture
def cenario():
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    return ed, cm.Historico(Projeto(edificios=[ed]))


def _pav(ed, nome):
    return next(p for p in ed.pavimentos if p.nome == nome)


def _medidas(cotas, especie, ori):
    sel = [c for c in cotas if c.chave.startswith(f"{especie}|{ori}|")]
    k = 0 if ori == "horizontal" else 1
    return sorted(round(abs(c.pontos[1][k] - c.pontos[0][k]), 4) for c in sel), sel


def _em_ordem(cotas, especie, ori):
    k = 0 if ori == "horizontal" else 1
    sel = sorted((c for c in cotas if c.chave.startswith(f"{especie}|{ori}|")), key=lambda c: c.pontos[0][k])
    return [round(c.pontos[1][k] - c.pontos[0][k], 4) for c in sel]


def test_cadeias_entre_eixos_somam_a_acumulada_e_a_total(cenario):
    ed, _h = cenario
    cotas = ca.cotas_da_planta(ed, _pav(ed, "Térreo"), M, ca.ESPECIES_G17)
    assert _em_ordem(cotas, "eixos", "horizontal") == [4.5, 5.0, 4.5]
    assert _em_ordem(cotas, "eixos", "vertical") == [5.0, 5.5]
    # acumulada: do 1º alinhamento a cada um dos seguintes
    assert _em_ordem(cotas, "acumulada", "horizontal") == [4.5, 9.5, 14.0]
    assert _em_ordem(cotas, "acumulada", "vertical") == [5.0, 10.5]
    assert sum(_em_ordem(cotas, "eixos", "horizontal")) == pytest.approx(14.0)
    # faces da fileira de fora: −0,10 | 0,10 | 4,25 | 4,75 | 9,25 | 9,75 | 13,90 | 14,10
    assert _em_ordem(cotas, "faces", "horizontal") == [0.2, 4.15, 0.5, 4.5, 0.5, 4.15, 0.2]
    # coluna x = 0: −0,20 | 0,20 | 4,75 | 5,25 | 10,30 | 10,70
    assert _em_ordem(cotas, "faces", "vertical") == [0.4, 4.55, 0.5, 5.05, 0.4]
    assert _em_ordem(cotas, "total", "horizontal") == [14.2]
    assert _em_ordem(cotas, "total", "vertical") == [10.9]
    assert sum(_em_ordem(cotas, "faces", "horizontal")) == pytest.approx(14.2)
    assert sum(_em_ordem(cotas, "faces", "vertical")) == pytest.approx(10.9)


def test_linhas_de_dentro_para_fora_e_aberturas_junto_delas(cenario):
    ed, _h = cenario
    cotas = ca.cotas_da_planta(ed, _pav(ed, "Térreo"), M, ca.ESPECIES_G17)
    linha = {}
    for especie in ("faces", "eixos", "acumulada", "total"):
        ys = {round(c.pontos[2][1], 4) for c in cotas if c.chave.startswith(f"{especie}|horizontal|")}
        xs = {round(c.pontos[2][0], 4) for c in cotas if c.chave.startswith(f"{especie}|vertical|")}
        assert len(ys) == 1 and len(xs) == 1                    # cada espécie numa linha só
        linha[especie] = (ys.pop(), xs.pop())
    # planta de y = −0,20 (cantos) e x = −0,10; 12 mm e depois 7 mm a 1:50
    assert linha["faces"] == pytest.approx((-0.20 - 0.60, -0.10 - 0.60))
    assert linha["eixos"] == pytest.approx((-0.20 - 0.95, -0.10 - 0.95))
    assert linha["acumulada"] == pytest.approx((-0.20 - 1.30, -0.10 - 1.30))
    assert linha["total"] == pytest.approx((-0.20 - 1.65, -0.10 - 1.65))
    # A1 (6,0; 6,5)–(7,0; 7,5), no painel entre as faces 4,60 (V5) e 9,40 (V6) e entre 5,10 (V2) e 10,40 (V3): cadeia
    # viga–furo–viga a 4 mm (0,20 m) do furo (pedido de 05/12/2026 17h46, croqui no SH1)
    ab = [c for c in cotas if c.chave.startswith("abertura|")]
    assert _em_ordem(ab, "abertura", "horizontal") == [1.4, 1.0, 2.4]
    assert _em_ordem(ab, "abertura", "vertical") == [1.4, 1.0, 2.9]
    # o título da L4 está em (7,0; 7,75), logo acima e à direita do furo: as cadeias passam para baixo (6,5 − 0,20) e
    # para a esquerda (6,0 − 0,20)
    assert all(c.pontos[2][1] == pytest.approx(6.5 - 4 * M) for c in ab if c.orientacao == "horizontal")
    assert all(c.pontos[2][0] == pytest.approx(6.0 - 4 * M) for c in ab if c.orientacao == "vertical")
    largura = next(c for c in ab if c.orientacao == "horizontal" and all(c.ancoras))
    assert abs(largura.pontos[1][0] - largura.pontos[0][0]) == pytest.approx(1.0)


def test_cotas_sao_parametricas_e_acompanham_o_pilar(cenario):
    ed, hist = cenario
    terreo = _pav(ed, "Térreo")
    hist.executar(ca.cotar(ed, [terreo.id], M, ca.ESPECIES_G17))
    autos = [d for d in terreo.desenhos if d.cota_auto]
    assert autos and all(d.tipo == "Cota linear" and len(d.ancoras) == 2 for d in autos)
    # só o vão livre até a viga vizinha tem um ponto solto (a face da vizinha na linha da cota, D-1124)
    assert all(all(d.ancoras) for d in autos if "|vao|" not in d.cota_auto and "viga" not in d.cota_auto.split("|", 4)[-1])
    assert all(any(d.ancoras) for d in autos)
    assert all(d.nome.startswith("CT") for d in autos) and len({d.nome for d in autos}) == len(autos)
    p2 = next(p for p in ed.pilares if p.nome == "P2")       # x = 4,5, fachada (0,50 em x)
    hist.executar(cm.mover(ed, [p2.id], 0.30, 0.0))
    mapa = ct.mapa_de_ancoras(ed, terreo)
    eixo_1 = next(d for d in autos if d.cota_auto.startswith("eixos|horizontal|") and d.ancoras[1].startswith(p2.id))
    pts, perdida = ct.pontos_da_cota(eixo_1, mapa)
    assert not perdida and pts[1][0] - pts[0][0] == pytest.approx(4.8)
    assert not any(d.cota_travada for d in terreo.desenhos)         # mover o pilar não trava a cota


def test_regenerar_preserva_editada_e_nao_devolve_apagada(cenario):
    ed, hist = cenario
    terreo = _pav(ed, "Térreo")
    hist.executar(ca.cotar(ed, [terreo.id], M, ca.ESPECIES_G17))
    n = sum(1 for d in terreo.desenhos if d.cota_auto)
    total = next(d for d in terreo.desenhos if d.cota_auto.startswith("total|horizontal|"))
    apagar = next(d for d in terreo.desenhos if d.cota_auto.startswith("abertura|vertical|"))
    # o usuário arrasta a linha da total 1 m para baixo e apaga a cota da abertura
    hist.executar(cm.mover(ed, [total.id], 0.0, -1.0))
    assert total.cota_travada
    hist.executar(cm.apagar(ed, [apagar.id]))
    reg = ca.registro_da_planta(ed, terreo.id)
    assert reg is not None and reg.apagadas == [apagar.cota_auto]
    # regenerar: sem mudança no modelo, nada entra nem sai
    assert ca.cotar(ed, [terreo.id], M, ca.ESPECIES_G17).vazia
    # a coluna do eixo x = 4,5 (P2, P6, P10) anda 0,30 m: as cotas que mudam saem e entram de novo (mesma chave); a
    # total travada fica onde o usuário pôs
    coluna = [p.id for p in ed.pilares if p.nome in ("P2", "P6", "P10")]
    hist.executar(cm.mover(ed, coluna, 0.30, 0.0))
    y_total = total.pontos[2][1]
    hist.executar(ca.cotar(ed, [terreo.id], M, ca.ESPECIES_G17))
    autos = {d.cota_auto: d for d in terreo.desenhos if d.cota_auto}
    desejadas = {c.chave for c in ca.cotas_da_planta(ed, terreo, M, ca.ESPECIES_G17)}
    assert apagar.cota_auto not in autos and set(autos) == (desejadas - {apagar.cota_auto}) | {total.cota_auto}
    assert autos[total.cota_auto] is total and total.pontos[2][1] == y_total
    assert _em_ordem(ca.cotas_da_planta(ed, terreo, M, ca.ESPECIES_G17), "eixos", "horizontal") == [4.8, 4.7, 4.5]
    # Ctrl+Z desfaz o comando inteiro; o seguinte desfaz o movimento do pilar
    hist.desfazer()
    hist.desfazer()
    assert ca.cotar(ed, [terreo.id], M, ca.ESPECIES_G17).vazia


def test_pilar_apagado_tira_as_cotas_dele_menos_as_travadas(cenario):
    ed, hist = cenario
    terreo = _pav(ed, "Térreo")
    hist.executar(ca.cotar(ed, [terreo.id], M, ca.ESPECIES_G17))
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    do_p1 = [d for d in terreo.desenhos if d.cota_auto and any(a.startswith(p1.id) for a in d.ancoras)]
    assert do_p1
    travada = do_p1[0]
    hist.executar(cm.alterar(ed, travada.id, texto="PASSA"))
    assert travada.cota_travada
    hist.executar(cm.apagar(ed, [p1.id]))                # o Delete do pilar, pelo histórico
    hist.executar(ca.cotar(ed, [terreo.id], M, ca.ESPECIES_G17))
    ids = {d.id for d in terreo.desenhos}
    assert travada.id in ids and not any(d.id in ids for d in do_p1[1:])


def test_desfazer_destrava_e_esquece_a_apagada(cenario):
    ed, hist = cenario
    terreo = _pav(ed, "Térreo")
    hist.executar(ca.cotar(ed, [terreo.id], M, ca.ESPECIES_G17))
    total = next(d for d in terreo.desenhos if d.cota_auto.startswith("total|horizontal|"))
    hist.executar(cm.mover(ed, [total.id], 0.0, -1.0))
    assert total.cota_travada
    hist.desfazer()
    total = next(d for d in terreo.desenhos if d.id == total.id)
    assert not total.cota_travada
    hist.executar(cm.apagar(ed, [total.id]))
    reg = ca.registro_da_planta(ed, terreo.id)
    assert reg is not None and total.cota_auto in reg.apagadas
    hist.desfazer()
    assert ca.registro_da_planta(ed, terreo.id) is None or total.cota_auto not in \
        ca.registro_da_planta(ed, terreo.id).apagadas
    assert ca.cotar(ed, [terreo.id], M, ca.ESPECIES_G17).vazia


def test_copia_de_cota_automatica_e_cota_comum_e_a_regeneracao_nao_mexe_nela(cenario):
    """Revisor (05/12/2026): a cópia herdava a chave e a regeneração apagava a cópia."""
    ed, hist = cenario
    terreo = _pav(ed, "Térreo")
    hist.executar(ca.cotar(ed, [terreo.id], M, ca.ESPECIES_G17))
    total = next(d for d in terreo.desenhos if d.cota_auto.startswith("total|horizontal|"))
    n = len(terreo.desenhos)
    hist.executar(cm.copiar(ed, [total.id], 0.0, -2.0))
    copia = terreo.desenhos[-1] if len(terreo.desenhos) == n + 1 else None
    assert copia is not None and copia.id != total.id and copia.cota_auto == "" and not copia.cota_travada
    assert total.cota_auto and not total.cota_travada
    assert ca.cotar(ed, [terreo.id], M, ca.ESPECIES_G17).vazia            # nada a refazer: a original continua, a cópia é do usuário
    hist.desfazer()
    hist.refazer()
    assert next(d for d in terreo.desenhos if d.id == copia.id).cota_auto == ""


def test_mover_a_cota_junto_com_o_pilar_trava_a_cota(cenario):
    """Revisor: cota automática movida no mesmo comando que o pilar fica onde o usuário pôs."""
    ed, hist = cenario
    terreo = _pav(ed, "Térreo")
    hist.executar(ca.cotar(ed, [terreo.id], M, ca.ESPECIES_G17))
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    cota = next(d for d in terreo.desenhos if d.cota_auto.startswith("faces|horizontal|")
                and d.ancoras[0].startswith(p1.id))
    hist.executar(cm.mover(ed, [p1.id, cota.id], 0.0, -0.5))
    assert cota.cota_travada


def test_todas_as_plantas_num_comando_e_criterios(cenario):
    ed, hist = cenario
    ids = [p.id for p in ed.pavimentos]
    hist.executar(ca.cotar(ed, ids, M, especies=("Eixos dos pilares", ca.ALINHAMENTOS_SEM_EIXOS)))
    assert len(ed.cotagens) == len(ed.pavimentos)
    for p in ed.pavimentos:
        assert {d.cota_auto.split("|")[0] for d in p.desenhos if d.cota_auto} == {"eixos"}
    hist.desfazer()
    assert ed.cotagens == [] and not any(d.cota_auto for p in ed.pavimentos for d in p.desenhos)
    from estructo import criterios as cr
    assert cr.valor_efetivo("formas_cotagem_cotar", (), ed.norma).valor == ca.ESPECIES
    assert cr.valor_efetivo("formas_cotagem_afastamento", (), ed.norma).valor == 12.0
    assert cr.valor_efetivo("formas_cotagem_passo", (), ed.norma).valor == 7.0


def test_cotagem_fora_da_assinatura_e_salva(cenario, tmp_path):
    ed, hist = cenario
    from estructo.modelo import arquivo
    from estructo.processamento import assinatura_edificio as assinatura_do_edificio
    antes = assinatura_do_edificio(ed)
    terreo = _pav(ed, "Térreo")
    hist.executar(ca.cotar(ed, [terreo.id], M, ca.ESPECIES_G17))
    hist.executar(cm.apagar(ed, [next(d.id for d in terreo.desenhos if d.cota_auto)]))
    assert assinatura_do_edificio(ed) == antes
    caminho = tmp_path / ("x" + arquivo.EXTENSAO)
    arquivo.salvar(Projeto(edificios=[ed]), caminho)
    ed2 = arquivo.abrir(caminho).edificios[0]
    assert ed2.cotagens[0].apagadas == ed.cotagens[0].apagadas
    t2 = _pav(ed2, "Térreo")
    assert sorted(d.cota_auto for d in t2.desenhos if d.cota_auto) == \
        sorted(d.cota_auto for d in terreo.desenhos if d.cota_auto)


def test_furo_da_laje_do_tipo_tambem_e_cotado(cenario):
    """Shaft do Tipo é furo da laje L7: (6,5; 2,0) a (7,5; 3,2) → 100 × 120, cotas paramétricas nos vértices do furo."""
    ed, hist = cenario
    tipo = _pav(ed, "Tipo")
    cotas = ca.cotas_da_planta(ed, tipo, M, ca.ESPECIES_G17)
    ab = {c.orientacao: c for c in cotas if c.chave.startswith("abertura|") and all(c.ancoras)}
    assert abs(ab["horizontal"].pontos[1][0] - ab["horizontal"].pontos[0][0]) == pytest.approx(1.0)
    assert abs(ab["vertical"].pontos[1][1] - ab["vertical"].pontos[0][1]) == pytest.approx(1.2)
    # faces das vigas do Tipo (15 cm): V5 4,575 e V6 9,425; V1 0,075 e V2 4,925 → 1,925 | 1,00 | 1,925 e 1,925 | 1,20 |
    # 1,725
    assert _em_ordem(cotas, "abertura", "horizontal") == [1.925, 1.0, 1.925]
    assert _em_ordem(cotas, "abertura", "vertical") == [1.925, 1.2, 1.725]
    mapa = ct.mapa_de_ancoras(ed, tipo)
    assert all(a in mapa and "|n4h0v" in a for c in ab.values() for a in c.ancoras)


def test_com_eixos_de_locacao_a_cadeia_e_entre_os_eixos_e_um_pilar_excentrico_aparece_nas_faces(cenario):
    """Com os eixos A–D e 1–3 (completar_modelo_de_teste), a cadeia é entre as pontas dos eixos; P2 deslocado 0,15 m
    do eixo B (faces em 4,40 e 4,90): a cadeia dos eixos não muda (4,5 / 5,0 / 4,5) e a das faces ganha o eixo B entre
    as faces do P2 (face ao eixo 0,10 e 0,40): 0,20 | 4,30 | 0,10 | 0,40 | 4,35 …"""
    ed, hist = cenario
    from tools.exemplo_3d import completar_modelo_de_teste
    completar_modelo_de_teste(ed)
    terreo = _pav(ed, "Térreo")
    p2 = next(p for p in ed.pilares if p.nome == "P2")
    p2.x += 0.15
    cotas = ca.cotas_da_planta(ed, terreo, M, ca.ESPECIES_G17)
    eixos = [c for c in cotas if c.chave.startswith("eixos|horizontal|")]
    assert all("|n2x" in a for c in eixos for a in c.ancoras)
    assert _em_ordem(cotas, "eixos", "horizontal") == [4.5, 5.0, 4.5]
    assert _em_ordem(cotas, "faces", "horizontal")[:5] == [0.2, 4.3, 0.1, 0.4, 4.35]
    face_eixo = [c for c in cotas if c.chave.startswith("faces|horizontal|") and any("|n2x" in a for a in c.ancoras)]
    assert len(face_eixo) == 2                           # só o P2 está fora do eixo


def test_vigas_internas_largura_e_vao_livre(cenario):
    """Pedido do Eng. Rodrigo (05/12/2026 17h41 Cuiabá): «cote as vigas internas também». Térreo (baldrames 20 cm nos
    eixos x = 0; 4,5; 9,5; 14 e y = 0; 5; 10,5). Oráculo à mão:
    - V2 (y = 5, interna), cadeia em x = 14/4 = 3,5: vão 0,10 → 4,90 = 4,80; largura 0,20; vão 5,10 → 10,40 = 5,30
      (a V3 é do contorno);
    - V5 (x = 4,5), cadeia em y = 10,5/3 = 3,5: vão 0,10 → 4,40 = 4,30; largura 0,20 (a V6 seguinte é interna);
    - V6 (x = 9,5): vão 4,60 → 9,40 = 4,80; largura 0,20; vão 9,60 → 13,90 = 4,30 (a V7 é do contorno);
    - V1, V3, V4, V7 (contorno): nenhuma cota de través."""
    ed, hist = cenario
    terreo = _pav(ed, "Térreo")
    nomes = {v.id: v.nome for v in terreo.vigas}
    cotas = [c for c in ca.cotas_da_planta(ed, terreo, M, ca.ESPECIES_G17) if c.chave.startswith("viga|") and "|pilares|" not in c.chave]
    por_viga = {}
    for c in cotas:
        k = 0 if c.orientacao == "horizontal" else 1
        por_viga.setdefault(nomes[c.chave.split("|")[2]], []).append((min(c.pontos[0][k], c.pontos[1][k]),
                                                                      round(abs(c.pontos[1][k] - c.pontos[0][k]), 4)))
    assert {v: [m for _p, m in sorted(x)] for v, x in por_viga.items()} == {
        "V2": [4.8, 0.2, 5.3], "V5": [4.3, 0.2], "V6": [4.8, 0.2, 4.3]}
    v2 = [c for c in cotas if nomes[c.chave.split("|")[2]] == "V2"]
    assert all(c.pontos[2][0] == pytest.approx(3.5) for c in v2)
    # a largura é paramétrica: V2 com b = 0,30 mostra 30 sem cotar de novo
    hist.executar(ca.cotar(ed, [terreo.id], M, ca.ESPECIES_G17))
    largura = next(d for d in terreo.desenhos if d.cota_auto.endswith("|largura") and nomes.get(
        d.cota_auto.split("|")[2]) == "V2")
    v2_obj = next(v for v in terreo.vigas if v.nome == "V2")
    hist.executar(cm.alterar(ed, v2_obj.id, b=0.30))
    pts, perdida = ct.pontos_da_cota(largura, ct.mapa_de_ancoras(ed, terreo))
    assert not perdida and abs(pts[1][1] - pts[0][1]) == pytest.approx(0.30)


def test_vigas_internas_face_a_face_dos_pilares(cenario):
    """Pedido do Eng. Rodrigo (05/12/2026 17h47, croqui da V6): ao lado da viga interna, de face a face dos pilares.
    V6 (x = 9,5) no Térreo: P3 20/50 girado (y −0,10 a 0,10), P7 30/60 (y 4,70 a 5,30), P11 30/60 girado (y 10,35 a
    10,65): 4,70 − 0,10 = 4,60 | 0,60 | 10,35 − 5,30 = 5,05; linha 4 mm (0,20 m) à esquerda do pilar mais largo em x
    (P11, face em 9,20) → x = 9,00. V2 (y = 5): P5 a P8 → 4,25 | 0,30 | 4,70 | 0,30 | 4,25."""
    ed, _h = cenario
    terreo = _pav(ed, "Térreo")
    nomes = {v.id: v.nome for v in terreo.vigas}
    cotas = [c for c in ca.cotas_da_planta(ed, terreo, M, ca.ESPECIES_G17) if "|pilares|" in c.chave]

    def da(viga, k):
        sel = sorted((c for c in cotas if nomes[c.chave.split("|")[2]] == viga), key=lambda c: c.pontos[0][k])
        return [round(abs(c.pontos[1][k] - c.pontos[0][k]), 4) for c in sel], sel
    v6, sel = da("V6", 1)
    assert v6 == [4.6, 0.6, 5.05] and all(c.pontos[2][0] == pytest.approx(9.0) for c in sel)
    assert all(all(c.ancoras) for c in sel)
    assert da("V2", 0)[0] == [4.25, 0.3, 4.7, 0.3, 4.25]
