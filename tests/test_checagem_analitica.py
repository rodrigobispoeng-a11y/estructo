"""K.6: checagem do modelo analítico sem solver (MODELO-ANALITICO seção 10; PLANEJAMENTO 6.x "checagem de
conectividade e mecanismos").

Oráculo: snapshots montados à mão, com a topologia contada no próprio teste (quantos nós, quantas barras, que grupos,
que vínculos). Nada sai do gerador; a checagem só lê o contrato.
"""
from dataclasses import replace

from estructo.analitico import checagem
from estructo.analitico import contrato as ct

LIVRE = (False,) * 6
ROTULA = (False, False, False, True, True, True)          # libera as três rotações locais
ENGASTE = (True,) * 6


def _no(ident, x, y=0.0, z=0.0, corpo="1", gl=ct.TODOS_GL):
    return ct.NoAnalitico(ident, x, y, z, gl, corpo, "P", 1, (ct.OrigemAnalitica(f"E-{ident}", 1, "no", None, 1, 1,
                                                                                 "teste"),))


def _barra(ident, i, j, *, tipo="portico", lib_i=LIVRE, lib_j=LIVRE, off_i=None, off_j=None, secao="S", mat="M",
           mola_i=None):
    return ct.BarraAnalitica(ident, tipo, i, j, (0.0, 0.0, 1.0), secao, mat, "Euler", lib_i, lib_j, mola_i, None,
                             off_i, off_j, (), "", (ct.OrigemAnalitica(f"E-{ident}", 1, "barra", None, 1, 1,
                                                                       "teste"),))


def _vinc(ident, no, restr=ENGASTE, molas=(), regra=None):
    return ct.Vinculo(ident, no, restr, molas, "", False, (ct.OrigemAnalitica(f"E-{ident}", 1, "apoio", None, 1, 1,
                                                                              "teste"),), regra)


def _snap(nos, barras, vinculos=(), offsets=(), diafragmas=(), cargas=()):
    return ct.AnalysisSnapshot(ct.VERSAO_ESQUEMA, 1, "h", "IV", "teste", (), tuple(nos), tuple(barras),
                               (ct.SecaoAnalitica("S", "Retangular", 0.1, 1e-3, 1e-3, 0.0, 0.0, 1e-3, True, ()),),
                               (ct.MaterialAnalitico("M", 30.0),), tuple(offsets), tuple(vinculos), (), (), (),
                               tuple(cargas), tuple(diafragmas))


def _codigos(diags):
    return sorted(d.codigo for d in diags)


def _portico_l():
    """Pilar engastado de 0 a 3 m e viga de 4 m no topo: 3 nós, 2 barras, 1 vínculo, um grupo apoiado."""
    nos = [_no("A", 0.0), _no("B", 0.0, z=3.0), _no("C", 4.0, z=3.0)]
    return nos, [_barra("P1", "A", "B"), _barra("V1", "B", "C")], [_vinc("VA", "A")]


def test_portico_correto_nao_tem_achado():
    nos, barras, vinc = _portico_l()
    assert checagem.checar(_snap(nos, barras, vinc)) == ()


def test_no_solto_e_erro():
    nos, barras, vinc = _portico_l()
    d = checagem.checar(_snap(nos + [_no("D", 9.0)], barras, vinc))
    assert _codigos(d) == ["K6-NO-SOLTO"]
    assert d[0].gravidade == "erro" and d[0].elemento_id == "E-D"      # ligado ao elemento físico de origem


def test_barra_sem_ligacao_isolada_e_sem_apoio():
    """Barra E–F não toca nenhuma outra barra nem apoio: 'barra sem ligação' e o grupo dela é mecanismo."""
    nos, barras, vinc = _portico_l()
    d = checagem.checar(_snap(nos + [_no("E", 10.0), _no("F", 12.0)], barras + [_barra("X", "E", "F")], vinc))
    assert _codigos(d) == ["K6-BARRA-SEM-LIGACAO", "K6-DESCONEXO", "K6-SEM-APOIO"]
    porcod = {x.codigo: x for x in d}
    assert porcod["K6-BARRA-SEM-LIGACAO"].elemento_id == "E-X"
    assert porcod["K6-SEM-APOIO"].gravidade == "erro"
    assert porcod["K6-DESCONEXO"].gravidade == "aviso"
    assert "2 grupos" in porcod["K6-DESCONEXO"].mensagem


def test_dois_grupos_apoiados_so_avisam():
    """Dois pilares engastados sem viga entre eles: 2 grupos, ambos com apoio → só o aviso de desconexo."""
    nos = [_no("A", 0.0), _no("B", 0.0, z=3.0), _no("C", 5.0), _no("D", 5.0, z=3.0)]
    barras = [_barra("P1", "A", "B"), _barra("P2", "C", "D")]
    d = checagem.checar(_snap(nos, barras, [_vinc("VA", "A"), _vinc("VC", "C")]))
    assert _codigos(d) == ["K6-DESCONEXO"]


def test_diafragma_liga_os_grupos():
    """Os mesmos dois pilares com um diafragma (mestre M, escravos B e D) formam um grupo só."""
    nos = [_no("A", 0.0), _no("B", 0.0, z=3.0), _no("C", 5.0), _no("D", 5.0, z=3.0), _no("M", 2.5, z=3.0)]
    barras = [_barra("P1", "A", "B"), _barra("P2", "C", "D")]
    dia = ct.DiafragmaRigido("DF", "M", ("B", "D"), ("UX", "UY", "RZ"), "P", 1, "1", ())
    assert checagem.checar(_snap(nos, barras, [_vinc("VA", "A"), _vinc("VC", "C")], diafragmas=[dia])) == ()


def test_barra_de_comprimento_nulo_e_offsets_que_se_cruzam():
    """B–B' coincidentes: comprimento 0 → erro. Viga de 4 m com offsets de 2,5 m em cada ponta: trecho deformável
    4 − 2,5 − 2,5 < 0 → erro. O elo rígido de comprimento nulo é legítimo (só une os nós)."""
    nos, barras, vinc = _portico_l()
    nos2 = nos + [_no("B2", 0.0, z=3.0)]
    d = checagem.checar(_snap(nos2, barras + [_barra("Z", "B", "B2")], vinc))
    assert _codigos(d) == ["K6-BARRA-CURTA"]
    d = checagem.checar(_snap(nos2, barras + [_barra("Z", "B", "B2", tipo="elo_rigido", secao="", mat="")], vinc))
    assert d == ()
    offs = [ct.Offset("OI", "B", (2.5, 0.0, 0.0), "face_pilar", (2.5, 0.0, 3.0), "t"),
            ct.Offset("OJ", "C", (-2.5, 0.0, 0.0), "face_pilar", (1.5, 0.0, 3.0), "t")]
    barras2 = [barras[0], _barra("V1", "B", "C", off_i="OI", off_j="OJ")]
    assert _codigos(checagem.checar(_snap(nos, barras2, vinc, offsets=offs))) == ["K6-BARRA-CURTA"]


def test_pilar_ao_lado_da_ponta_da_viga_nao_e_offset_cruzado():
    """OBRA-4 (06/12/2026, V27 da fundação): a viga termina dentro de um pilar largo cujo nó fica 0,70 m AO LADO do eixo
    da viga; o offset do nó do pilar leva à ponta física da viga. Trecho deformável B → (0; 0,354; 3), de 0,354 m, quase
    perpendicular à reta entre os nós (B → P ao longo de x): não há offset que passe do outro, a barra é válida.
    Oráculo à mão: trecho = (0; 0,354; 0), eixo entre nós = (0,70; 0; 0), produto escalar 0 (90°)."""
    nos, barras, vinc = _portico_l()
    nos2 = nos + [_no("P", 0.70, z=3.0)]
    offs = [ct.Offset("OP", "P", (-0.70, 0.354, 0.0), "altura_viga", (0.0, 0.354, 3.0), "ligacao_viga_pilar")]
    barras2 = barras + [_barra("V27", "B", "P", off_j="OP")]
    vinc2 = vinc + [_vinc("VP", "P")]
    assert "K6-BARRA-CURTA" not in _codigos(checagem.checar(_snap(nos2, barras2, vinc2, offsets=offs)))


def test_referencias_quebradas():
    nos, barras, vinc = _portico_l()
    barras = barras + [_barra("Q", "B", "NAO-EXISTE"), _barra("R", "C", "B", secao="S9", off_i="O9", mat="M9")]
    vinc = vinc + [_vinc("VZ", "OUTRO")]
    carga = ct.CargaBarra("Q1", "PP", "SEM-BARRA", (0.0, 0.0, -1.0), ())
    d = checagem.checar(_snap(nos, barras, vinc, cargas=[carga]))
    refs = {x.mensagem for x in d if x.codigo == "K6-REFERENCIA"}
    # oráculo: Q→nó, R→seção, R→material, R→offset, VZ→nó, Q1→barra = 6 referências quebradas, todas erro
    assert refs == {"barra Q: nó j NAO-EXISTE não existe", "barra R: seção 'S9' não existe",
                    "barra R: material 'M9' não existe", "barra R: offset O9 não existe",
                    "vínculo VZ: nó OUTRO não existe", "carga Q1: barra SEM-BARRA não existe"}
    assert all(x.gravidade == "erro" for x in d if x.codigo == "K6-REFERENCIA")


def test_no_rotulado_em_todas_as_barras_e_mecanismo():
    """Viga contínua A–B–C com rótula nas duas barras em B e sem apoio de rotação em B: a rotação de B não tem
    rigidez (mecanismo previsível). Com mola na rótula, ou com só uma barra rotulada, não há achado."""
    nos = [_no("A", 0.0), _no("B", 4.0), _no("C", 8.0)]
    vinc = [_vinc("VA", "A"), _vinc("VC", "C")]
    barras = [_barra("AB", "A", "B", lib_j=ROTULA), _barra("BC", "B", "C", lib_i=ROTULA)]
    d = checagem.checar(_snap(nos, barras, vinc))
    assert _codigos(d) == ["K6-NO-ROTULADO"] and d[0].gravidade == "erro"
    assert checagem.checar(_snap(nos, [barras[0], _barra("BC", "B", "C")], vinc)) == ()
    mola = ct.MolaLigacao("P1", 1.0, 4.0)
    assert checagem.checar(_snap(nos, [barras[0], _barra("BC", "B", "C", lib_i=ROTULA, mola_i=mola)], vinc)) == ()
    # o trecho P1 (S.3f) é barra, não mola de rotação: a rótula na ponta de fora dele continua solta
    p1 = ct.MolaLigacao("P1", 1.5, 1.0, True, comprimento=0.10, inercia=1e-4)
    d = checagem.checar(_snap(nos, [barras[0], _barra("BC", "B", "C", lib_i=ROTULA, mola_i=p1)], vinc))
    assert _codigos(d) == ["K6-NO-ROTULADO"]
    # vínculo que prende as rotações de B resolve
    vinc_b = vinc + [_vinc("VB", "B", (False, False, False, True, True, True))]
    assert checagem.checar(_snap(nos, barras, vinc_b)) == ()


def test_vinculos_redundantes_e_contraditorios():
    nos, barras, vinc = _portico_l()
    # dois vínculos no mesmo nó A
    d = checagem.checar(_snap(nos, barras, vinc + [_vinc("VA2", "A")]))
    assert _codigos(d) == ["K6-VINCULO-DUPLO"] and d[0].gravidade == "erro"
    # vínculo vazio (nada preso, sem mola, sem regra) em C
    d = checagem.checar(_snap(nos, barras, vinc + [_vinc("VC", "C", LIVRE)]))
    assert _codigos(d) == ["K6-VINCULO-VAZIO"] and d[0].gravidade == "aviso"
    # mola num GL já preso: a mola não faz nada
    d = checagem.checar(_snap(nos, barras, [_vinc("VA", "A", ENGASTE, (("RZ", 1000.0),))]))
    assert _codigos(d) == ["K6-VINCULO-REDUNDANTE"]
    # restrição num GL inativo do nó (grelha: só UZ, RX, RY)
    gl = (False, False, True, True, True, False)
    nos_g = [_no("A", 0.0, gl=gl), _no("B", 4.0, gl=gl)]
    d = checagem.checar(_snap(nos_g, [_barra("AB", "A", "B", tipo="grelha_viga")],
                              [_vinc("VA", "A", (True, False, True, False, False, False)), _vinc("VB", "B", (False, False, True, False, False, False))]))
    assert _codigos(d) == ["K6-VINCULO-GL-INATIVO"]


def test_diafragma_contraditorio():
    nos = [_no("A", 0.0), _no("B", 0.0, z=3.0), _no("C", 5.0), _no("D", 5.0, z=3.0, corpo="2"),
           _no("M", 2.5, z=3.0), _no("M2", 2.5, z=3.0)]
    barras = [_barra("P1", "A", "B"), _barra("P2", "C", "D")]
    vinc = [_vinc("VA", "A"), _vinc("VC", "C"), _vinc("VB", "B", (True, False, False, False, False, False))]
    d1 = ct.DiafragmaRigido("DF", "M", ("B", "D"), ("UX", "UY", "RZ"), "P", 1, "1", ())
    d2 = ct.DiafragmaRigido("DF2", "M2", ("D",), ("UX", "UY", "RZ"), "P", 1, "2", ())
    cods = _codigos(checagem.checar(_snap(nos, barras, vinc, diafragmas=[d1, d2])))
    # oráculo: B preso em UX e escravo (contraditório); D em dois mestres; D (corpo 2) no diafragma do corpo 1
    assert cods == ["K6-DIAFRAGMA-CORPOS", "K6-DIAFRAGMA-DOIS-MESTRES", "K6-DIAFRAGMA-ESCRAVO-PRESO"]


def test_nos_sobrepostos_sem_ligacao():
    """Dois pilares que chegam ao mesmo ponto (0, 0, 3) por nós distintos e sem barra entre eles."""
    nos = [_no("A", 0.0), _no("B", 0.0, z=3.0), _no("B2", 0.0, z=3.0), _no("C", 0.0, z=6.0)]
    barras = [_barra("P1", "A", "B"), _barra("P2", "B2", "C")]
    d = checagem.checar(_snap(nos, barras, [_vinc("VA", "A")]))
    assert "K6-NOS-SOBREPOSTOS" in _codigos(d)
    assert "K6-SEM-APOIO" in _codigos(d)                  # P2 não chega ao apoio


def test_anexar_soma_ao_snapshot_e_refaz_o_hash():
    nos, barras, vinc = _portico_l()
    s = ct.com_hash(_snap(nos + [_no("D", 9.0)], barras, vinc))
    s2 = checagem.anexar(s)
    assert "K6-NO-SOLTO" in _codigos(s2.diagnosticos) and s2.bloqueado and s2.hash != s.hash
    assert checagem.anexar(s2) == s2                      # idempotente
    # omitir o que o gerador já verificou
    s3 = checagem.anexar(s, omitir=("K6-NO-SOLTO",))
    assert s3 == s


def test_gerado_pelo_portico_passa_na_checagem():
    """Os geradores rodam a checagem no fim: o pórtico simples do K.2 sai sem achado do K.6."""
    from estructo.analitico import portico
    from tests.test_portico_espacial import _portico_simples
    proj, ed, *_ = _portico_simples()
    s = portico.gerar(proj, ed)
    assert not [d for d in s.diagnosticos if d.codigo.startswith("K6-")]


def test_nos_sobrepostos_apoiados_no_mesmo_pilar_nao_avisam():
    """Grelha com G7: cada viga tem nó e vínculo próprios no pilar P (DUVIDAS, apoio das vigas no pilar). Dois nós no
    mesmo ponto, cada um com vínculo vindo do mesmo pilar, são o modelo pretendido, não um erro de ligação."""
    gl = (False, False, True, True, True, False)
    origem_p = (ct.OrigemAnalitica("PILAR", 1, "apoio", None, 1, 1, "apoio_viga_grelha"),)
    nos = [_no("A", 0.0, gl=gl), _no("B", 4.0, gl=gl), _no("B2", 4.0, gl=gl), _no("C", 4.0, y=4.0, gl=gl)]
    uz = (False, False, True, False, False, False)
    vinc = [_vinc("VA", "A", uz), _vinc("VC", "C", uz),
            replace(_vinc("VB", "B", uz), origem=origem_p), replace(_vinc("VB2", "B2", uz), origem=origem_p)]
    barras = [_barra("AB", "A", "B", tipo="grelha_viga"), _barra("B2C", "B2", "C", tipo="grelha_viga")]
    cods = _codigos(checagem.checar(_snap(nos, barras, vinc)))
    assert "K6-NOS-SOBREPOSTOS" not in cods
    assert cods == ["K6-DESCONEXO"]                        # duas vigas, cada uma apoiada: dois grupos


def test_pilar_ligado_so_pelo_diafragma_continua_sem_apoio():
    """O diafragma prende só o plano (UX, UY, RZ): o pilar C–D sem vínculo, ligado ao A–B só pelo diafragma, cai
    sem UZ nem flexão vertical; é mecanismo. Mas os grupos não são desconexos (o diafragma liga)."""
    nos = [_no("A", 0.0), _no("B", 0.0, z=3.0), _no("C", 5.0, z=1.0), _no("D", 5.0, z=3.0), _no("M", 2.5, z=3.0)]
    barras = [_barra("P1", "A", "B"), _barra("P2", "C", "D")]
    dia = ct.DiafragmaRigido("DF", "M", ("B", "D"), ("UX", "UY", "RZ"), "P", 1, "1", ())
    d = checagem.checar(_snap(nos, barras, [_vinc("VA", "A")], diafragmas=[dia]))
    assert _codigos(d) == ["K6-SEM-APOIO"] and d[0].elemento_id == "E-P2"


def test_mestre_com_barra_vinculo_ou_escravo():
    """O mestre não tem rigidez nem massa: barra, vínculo ou ser escravo de outro diafragma é erro."""
    nos = [_no("A", 0.0), _no("B", 0.0, z=3.0), _no("C", 5.0), _no("D", 5.0, z=3.0), _no("M", 2.5, z=3.0)]
    barras = [_barra("P1", "A", "B"), _barra("P2", "C", "D")]
    vinc = [_vinc("VA", "A"), _vinc("VC", "C")]
    dia = ct.DiafragmaRigido("DF", "M", ("B", "D"), ("UX", "UY", "RZ"), "P", 1, "1", ())
    # barra no mestre
    d = checagem.checar(_snap(nos, barras + [_barra("X", "M", "B")], vinc, diafragmas=[dia]))
    assert _codigos(d) == ["K6-DIAFRAGMA-MESTRE"]
    # vínculo no mestre
    d = checagem.checar(_snap(nos, barras, vinc + [_vinc("VM", "M", (False, False, True, False, False, False))],
                              diafragmas=[dia]))
    assert _codigos(d) == ["K6-DIAFRAGMA-MESTRE"]
    # mestre escravo de outro diafragma (mestre M2)
    dia2 = ct.DiafragmaRigido("DF2", "M2", ("M",), ("UX", "UY", "RZ"), "P", 1, "1", ())
    d = checagem.checar(_snap(nos + [_no("M2", 2.5, z=6.0)], barras, vinc, diafragmas=[dia, dia2]))
    assert _codigos(d) == ["K6-DIAFRAGMA-MESTRE"]


def test_grelha_com_malha_sobre_a_face_do_pilar_usa_o_apoio_g11():
    """Achado do K.6, corrigido no K.3d1 (D-91): P2 de 100 × 100 em (4, 0), faces em x = 3,5 e y = 0,5; malha de
    35 cm. A linha x = 3,5 corre sobre a face do pilar de y = 0,1 (face da V1) a 0,5; a linha y = 0,35 chega à face
    em (3,5; 0,35). Oráculo à mão: um só nó em (3,5; 0,35), com o vínculo G11 do P2. Antes eram dois nós soltos entre
    si. K.3d5g (D-1074, aprovado pelo Eng. Rodrigo em 30/11/2026, «como o TQS»): a linha x = 3,5 sobre a face do P2, que
    apoia a V1 e sai da largura dela, para no pilar como no .GRE do Piso 1 do EST-CT-D4-P2: vai até o canto (3,5; 0,5),
    que ganha o G11 do P2, e não corre mais colada à face de 0,1 a 0,5. No (3,5; 0,35) só chega a barra em X (que
    termina na face): 1 barra (eram 3, com as duas em Y da linha colada)."""
    from tests.test_cargas_k4b2 import _caso, _grelha, _pilares
    proj, ed, tipo, _laje = _caso()
    _pilares(ed)
    p2 = next(p for p in ed.pilares if p.nome == "P2")
    for lc in p2.lances:
        lc.b, lc.h = 1.0, 1.0
    g = _grelha(proj, ed, tipo)
    assert not [d for d in g.diagnosticos if d.codigo.startswith("K6-")] and not g.erros
    nos = [n for n in g.nos if abs(n.x - 3.5) < 1e-9 and abs(n.y - 0.35) < 1e-9]
    assert len(nos) == 1
    (vinc,) = [v for v in g.vinculos if v.no == nos[0].id]
    assert vinc.origem[0].elemento_id == p2.id and vinc.origem[0].motivo == "apoio_laje_grelha"
    chegam = sorted(b.origem[0].motivo for b in g.barras if nos[0].id in (b.no_i, b.no_j))
    assert chegam == ["malha_x"]
    (canto,) = [n for n in g.nos if abs(n.x - 3.5) < 1e-9 and abs(n.y - 0.5) < 1e-9]
    (vc,) = [v for v in g.vinculos if v.no == canto.id]
    assert vc.origem[0].elemento_id == p2.id and vc.origem[0].motivo == "apoio_laje_grelha"
    assert not [b for b in g.barras if b.origem[0].motivo == "malha_y" and canto.id in (b.no_i, b.no_j)
                and min(g.no(b.no_i).y, g.no(b.no_j).y) < 0.5 - 1e-9]       # nada colado à face abaixo do canto


def test_edificio_exemplo_sem_achado_k6():
    """Integração: o edifício-exemplo (pórtico e as grelhas de todas as plantas) sai sem achado do K.6."""
    from pathlib import Path

    from estructo.analitico import grelha, portico
    from estructo.modelo import arquivo
    proj = arquivo.abrir(Path(__file__).resolve().parent.parent / "exemplos" / "Edificio-exemplo-3D.estr")
    ed = proj.edificios[0]
    snaps = [portico.gerar(proj, ed)] + [grelha.gerar(proj, ed, p.id) for p in ed.pavimentos]
    assert sum(len(s.barras) for s in snaps) > 1000
    assert not [d.codigo for s in snaps for d in s.diagnosticos if d.codigo.startswith("K6-")]
